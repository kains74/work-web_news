"""DEV-only REST API; replace after production contract agreement."""
import hmac
import os
import secrets
from typing import Literal
from fastapi import FastAPI, HTTPException, Request, Depends
from pydantic import BaseModel, StrictBool, Field
from starlette.middleware.sessions import SessionMiddleware
import storage

app = FastAPI(title="PULS DEV API", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SessionMiddleware,
                   secret_key=os.environ.get("SESSION_SECRET") or secrets.token_urlsafe(48),
                   session_cookie="puls_session", same_site="strict",
                   https_only=os.environ.get("COOKIE_SECURE") == "1",
                   max_age=None)

@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response

def session_info(request: Request):
    if not request.session.get("csrf"):
        request.session["csrf"] = secrets.token_urlsafe(32)
    role = request.session.get("role")
    return {"role": role if role in ("Admin", "User") else None,
            "csrf": request.session["csrf"], "today": storage.today()}

def require_user(request: Request):
    role = request.session.get("role")
    if role not in ("Admin", "User"):
        raise HTTPException(401, "Требуется авторизация")
    return role

def require_admin(role: str = Depends(require_user)):
    if role != "Admin":
        raise HTTPException(403, "Доступ запрещён")
    return role

def csrf(request: Request):
    token = request.session.get("csrf", "")
    provided = request.headers.get("X-CSRF-Token", "")
    if not token or not hmac.compare_digest(token.encode(), provided.encode()):
        raise HTTPException(403, "Недействительный CSRF-токен. Обновите страницу.")

class Login(BaseModel):
    login: str = Field(max_length=128)
    password: str = Field(max_length=1024)

class Moderation(BaseModel):
    date: str
    operation: Literal["publish", "withdraw"]

class SourceChange(BaseModel):
    enabled: StrictBool

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/session")
def session(request: Request):
    return session_info(request)

@app.post("/api/login", dependencies=[Depends(csrf)])
def login(body: Login, request: Request):
    key = {"Admin": "ADMIN_PASSWORD", "User": "USER_PASSWORD"}.get(body.login)
    expected = os.environ.get(key, "") if key else ""
    if not expected or not hmac.compare_digest(expected.encode(), body.password.encode()):
        raise HTTPException(400, "Неверный логин или пароль")
    request.session.clear()
    request.session.update({"role": body.login, "csrf": secrets.token_urlsafe(32)})
    return session_info(request)

@app.post("/api/logout", dependencies=[Depends(csrf)])
def logout(request: Request):
    request.session.clear()
    return session_info(request)

@app.get("/api/news")
def news(date: str | None = None, include_unpublished: bool = False, role: str = Depends(require_user)):
    if include_unpublished and role != "Admin":
        raise HTTPException(403, "Доступ запрещён")
    day = storage.normalize_date(date)
    return {"date": day, "items": storage.get_news(day, include_unpublished)}

@app.post("/api/news/{news_id}/status", dependencies=[Depends(require_admin), Depends(csrf)])
def moderate(news_id: int, body: Moderation):
    if storage.normalize_date(body.date) != body.date:
        raise HTTPException(400, "Некорректная дата")
    try:
        return {"item": storage.change_news(news_id, body.date, body.operation)}
    except KeyError:
        raise HTTPException(404, "Новость не найдена")
    except storage.InvalidTransition:
        raise HTTPException(409, "Статус уже изменился. Проверьте актуальный список.")

@app.get("/api/sources", dependencies=[Depends(require_admin)])
def sources():
    return {"items": storage.get_sources()}

@app.post("/api/sources/{source_id}/status", dependencies=[Depends(require_admin), Depends(csrf)])
def source_status(source_id: int, body: SourceChange):
    try:
        return {"item": storage.change_source(source_id, body.enabled)}
    except KeyError:
        raise HTTPException(404, "Источник не найден")
