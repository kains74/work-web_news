"""DEV-only REST API; replace after production contract agreement."""
import hmac
import os
import secrets
from typing import Literal
from fastapi import FastAPI, HTTPException, Request, Depends
from pydantic import BaseModel, StrictBool, Field
from starlette.middleware.sessions import SessionMiddleware
import storage
import accounts
import updater

app = FastAPI(title="PULS DEV API", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SessionMiddleware,
                   secret_key=accounts.session_secret(),
                   session_cookie="puls_session", same_site="strict",
                   https_only=os.environ.get("COOKIE_SECURE") == "1",
                   max_age=None)

@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response

def session_info(request: Request):
    actor = accounts.current(request.session.get("uid"), request.session.get("version"))
    if not actor:
        request.session.clear()
    if not request.session.get("csrf"):
        request.session["csrf"] = secrets.token_urlsafe(32)
    return {"role": actor["role"] if actor else None,
            "user": accounts.public(actor) if actor else None,
            "csrf": request.session["csrf"], "today": storage.today()}

def require_user(request: Request):
    actor = accounts.current(request.session.get("uid"), request.session.get("version"))
    if not actor:
        raise HTTPException(401, "Требуется авторизация")
    return actor

def require_admin(actor: dict = Depends(require_user)):
    if actor["role"] not in ("Admin", "ServerAdmin"):
        raise HTTPException(403, "Доступ запрещён")
    return actor

def require_server_admin(actor: dict = Depends(require_user)):
    if actor["role"] != "ServerAdmin":
        raise HTTPException(403, "Доступ запрещён")
    return actor

@app.exception_handler(accounts.Denied)
async def denied(request: Request, exc: accounts.Denied):
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": str(exc)}, status_code=403)

@app.exception_handler(accounts.Conflict)
async def conflict(request: Request, exc: accounts.Conflict):
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": str(exc)}, status_code=409)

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
    details: str | None = Field(default=None, max_length=2000)

class SourceConfig(BaseModel):
    name: str | None = Field(default=None, max_length=2048)
    topics: list[str] = Field(max_length=100)
    authors: list[str] = Field(max_length=100)
    url: str | None = Field(default=None, max_length=2048)
    details: str | None = Field(default=None, max_length=2000)

class SourceCreate(BaseModel):
    name: str | None = Field(default=None, max_length=2048)
    url: str = Field(min_length=1, max_length=2048)
    topics: list[str] = Field(default_factory=list, max_length=100)
    authors: list[str] = Field(default_factory=list, max_length=100)
    enabled: StrictBool = True
    details: str = Field(default="", max_length=2000)

class SourceOrder(BaseModel):
    ids: list[int] = Field(max_length=10000)

class TopicPriorityOrder(BaseModel):
    topics: list[str] = Field(max_length=storage.MAX_TOPIC_PRIORITIES)

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/session")
def session(request: Request):
    return session_info(request)

@app.post("/api/login", dependencies=[Depends(csrf)])
def login(body: Login, request: Request):
    actor = accounts.authenticate(body.login, body.password)
    if not actor:
        raise HTTPException(400, "Неверный логин или пароль")
    request.session.clear()
    request.session.update({"uid": actor["id"], "version": actor["version"], "csrf": secrets.token_urlsafe(32)})
    return session_info(request)

@app.post("/api/logout", dependencies=[Depends(csrf)])
def logout(request: Request):
    request.session.clear()
    return session_info(request)

@app.get("/api/news")
def news(date: str | None = None, include_unpublished: bool = False, sort: Literal["source", "topic"] = "source", actor: dict = Depends(require_user)):
    if include_unpublished and actor["role"] not in ("Admin", "ServerAdmin"):
        raise HTTPException(403, "Доступ запрещён")
    day = storage.normalize_date(date)
    return {"date": day, "items": storage.get_news(day, include_unpublished, sort), "favorite_ids": accounts.favorite_ids(actor)}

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
    rows = storage.get_sources()
    return {"items": rows, "topic_priorities": storage.get_topic_priorities(rows)}

@app.post("/api/topics/order", dependencies=[Depends(require_admin), Depends(csrf)])
def topic_order(body: TopicPriorityOrder):
    try:
        return {"topics": storage.set_topic_priorities(body.topics)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.post("/api/sources", dependencies=[Depends(require_admin), Depends(csrf)], status_code=201)
def source_create(body: SourceCreate):
    try:
        item, items = storage.create_source(body.url, body.topics, body.authors, body.enabled, body.details, body.name)
        return {"item": item, "items": items}
    except storage.DuplicateSource as exc:
        raise HTTPException(409, str(exc))
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.post("/api/sources/{source_id}/status", dependencies=[Depends(require_admin), Depends(csrf)])
def source_status(source_id: int, body: SourceChange):
    try:
        return {"item": storage.change_source(source_id, body.enabled, body.details)}
    except KeyError:
        raise HTTPException(404, "Источник не найден")
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.post("/api/sources/order", dependencies=[Depends(require_admin), Depends(csrf)])
def source_order(body: SourceOrder):
    try:
        return {"items": storage.reorder_sources(body.ids)}
    except ValueError as exc:
        raise HTTPException(409, str(exc))

@app.post("/api/sources/{source_id}/config", dependencies=[Depends(require_admin), Depends(csrf)])
def source_config(source_id: int, body: SourceConfig):
    try:
        return {"item": storage.configure_source(source_id, body.topics, body.authors, body.url, body.details, body.name)}
    except storage.DuplicateSource as exc:
        raise HTTPException(409, str(exc))
    except KeyError:
        raise HTTPException(404, "Источник не найден")
    except ValueError as exc:
        raise HTTPException(400, str(exc))

class UserCreate(BaseModel):
    login: str = Field(min_length=3, max_length=64)
    role: Literal["User", "Admin", "ServerAdmin"]
    password: str = Field(min_length=12, max_length=256)

class UserEdit(BaseModel):
    role: Literal["User", "Admin", "ServerAdmin"]
    enabled: StrictBool
    password: str | None = Field(default=None, min_length=12, max_length=256)

class FavoriteChange(BaseModel):
    enabled: StrictBool

@app.get("/api/users")
def users(actor: dict = Depends(require_admin)):
    return {"items": accounts.list_users(actor)}

@app.post("/api/users", dependencies=[Depends(csrf)])
def create_user(body: UserCreate, actor: dict = Depends(require_admin)):
    try:
        return {"item": accounts.create_user(actor, body.login, body.role, body.password)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.post("/api/users/{user_id}", dependencies=[Depends(csrf)])
def edit_user(user_id: str, body: UserEdit, request: Request, actor: dict = Depends(require_admin)):
    try:
        item, version = accounts.edit_user(actor, user_id, body.role, body.enabled, body.password)
        if user_id == actor["id"]:
            request.session["version"] = version
        return {"item": item}
    except KeyError:
        raise HTTPException(404, "Пользователь не найден")
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.get("/api/favorites")
def favorites(sort: Literal["source", "topic"] = "source", actor: dict = Depends(require_user)):
    ids = accounts.favorite_ids(actor)
    return {"items": [n for n in storage.published_news(sort) if n["id"] in ids], "favorite_ids": ids}

@app.post("/api/favorites/{news_id}", dependencies=[Depends(csrf)])
def favorite(news_id: int, body: FavoriteChange, sort: Literal["source", "topic"] = "source", actor: dict = Depends(require_user)):
    try:
        ids = accounts.set_favorite(actor, news_id, body.enabled)
        return {"items": [n for n in storage.published_news(sort) if n["id"] in ids], "favorite_ids": ids}
    except KeyError:
        raise HTTPException(404, "Новость не опубликована или не найдена")

@app.get("/api/server/update", dependencies=[Depends(require_server_admin)])
def update_status():
    return updater.status()

@app.post("/api/server/update", dependencies=[Depends(require_server_admin), Depends(csrf)])
def start_update():
    try:
        return updater.start()
    except updater.Unavailable as exc:
        raise HTTPException(503, str(exc))
    except updater.AlreadyRunning as exc:
        raise HTTPException(409, str(exc))
