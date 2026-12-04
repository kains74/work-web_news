"""DEV account storage, server-authoritative roles and personal favorites."""
import hashlib
import hmac
import os
import re
import secrets
import uuid
from datetime import datetime, timezone
import storage

ROLES = ("User", "Admin", "ServerAdmin")

class Denied(Exception):
    pass

class Conflict(Exception):
    pass

def password_hash(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return salt.hex() + ":" + digest.hex()

def password_ok(password, encoded):
    try:
        salt, digest = encoded.split(":")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000)
        return hmac.compare_digest(actual.hex(), digest)
    except (ValueError, AttributeError):
        return False

def new_account(login, role, password, enabled=True):
    return {"id": uuid.uuid4().hex, "login": login, "role": role, "enabled": enabled,
            "password_hash": password_hash(password), "version": 1, "favorites": [],
            "created_at": datetime.now(timezone.utc).isoformat()}

def load_accounts(path):
    rows = storage.read_rows(path, list)
    changed = False
    # Bootstrap once only; env changes never reset existing accounts.
    for login, role, var in (("Admin", "Admin", "ADMIN_PASSWORD"), ("User", "User", "USER_PASSWORD"),
                             ("ServerAdmin", "ServerAdmin", "SERVER_ADMIN_PASSWORD")):
        password = os.environ.get(var, "")
        if login == "ServerAdmin" and len(password) < 12:
            continue
        if password and not any(a["login"].casefold() == login.casefold() for a in rows):
            rows.append(new_account(login, role, password))
            changed = True
    if changed:
        storage.atomic_write(path, rows)
    return rows

def session_secret():
    with storage.locked("session_key") as path:
        # Reuse across deploys, unless an explicit environment override is used.
        explicit = os.environ.get("SESSION_SECRET", "")
        if explicit:
            return explicit
        rows = storage.read_rows(path, lambda: [secrets.token_urlsafe(48)])
        if len(rows) != 1 or not isinstance(rows[0], str) or len(rows[0]) < 32:
            raise RuntimeError("Invalid session key")
        return rows[0]

def public(account):
    return {key: account[key] for key in ("id", "login", "role", "enabled", "created_at")}

def current(account_id, version):
    if not isinstance(account_id, str) or not isinstance(version, int):
        return None
    with storage.locked("users") as path:
        rows = load_accounts(path)
        return next((a for a in rows if a["id"] == account_id and a["enabled"] and a["version"] == version), None)

def authenticate(login, password):
    with storage.locked("users") as path:
        rows = load_accounts(path)
        account = next((a for a in rows if a["login"].casefold() == login.casefold()), None)
        if account and account["enabled"] and password_ok(password, account["password_hash"]):
            return account
        return None

def actor_in(rows, actor):
    found = next((a for a in rows if a["id"] == actor["id"] and a["version"] == actor["version"] and a["enabled"]), None)
    if not found:
        raise Denied("Сессия устарела")
    return found

def list_users(actor):
    with storage.locked("users") as path:
        rows = load_accounts(path)
        a = actor_in(rows, actor)
        if a["role"] not in ("Admin", "ServerAdmin"):
            raise Denied("Доступ запрещён")
        return sorted([public(u) for u in rows], key=lambda u: u["login"].casefold())

def validate_password(password):
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        raise ValueError("Новый пароль должен содержать от 12 до 256 символов")

def check_role(actor, role, target=None):
    if actor["role"] not in ("Admin", "ServerAdmin"):
        raise Denied("Доступ запрещён")
    if actor["role"] != "ServerAdmin" and (role == "ServerAdmin" or (target and target["role"] == "ServerAdmin")):
        raise Denied("Управлять серверными администраторами может только администратор сервера")

def create_user(actor, login, role, password):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,64}", login):
        raise ValueError("Логин: 3–64 латинских символа, цифры, точка, дефис или подчёркивание")
    validate_password(password)
    with storage.locked("users") as path:
        rows = load_accounts(path)
        a = actor_in(rows, actor)
        check_role(a, role)
        if login.casefold() in ("admin", "user", "serveradmin") or any(u["login"].casefold() == login.casefold() for u in rows):
            raise Conflict("Логин уже занят или зарезервирован")
        row = new_account(login, role, password)
        rows.append(row)
        storage.atomic_write(path, rows)
        return public(row)

def edit_user(actor, user_id, role, enabled, password=None):
    if password is not None:
        validate_password(password)
    with storage.locked("users") as path:
        rows = load_accounts(path)
        a = actor_in(rows, actor)
        row = next((u for u in rows if u["id"] == user_id), None)
        if row is None:
            raise KeyError(user_id)
        check_role(a, role, row)
        if row["id"] == a["id"] and (role != row["role"] or not enabled):
            raise Conflict("Нельзя отключить себя или изменить собственную роль")
        if row["role"] == "ServerAdmin" and row["enabled"] and (not enabled or role != "ServerAdmin"):
            if not any(u["id"] != row["id"] and u["enabled"] and u["role"] == "ServerAdmin" for u in rows):
                raise Conflict("Нельзя отключить или понизить последнего администратора сервера")
        # Keep one enabled administrative account even before ServerAdmin bootstrap.
        if row["role"] in ("Admin", "ServerAdmin") and row["enabled"] and (not enabled or role == "User"):
            if not any(u["id"] != row["id"] and u["enabled"] and u["role"] in ("Admin", "ServerAdmin") for u in rows):
                raise Conflict("Нельзя отключить последнего администратора")
        changed = role != row["role"] or enabled != row["enabled"] or password is not None
        if changed:
            row["role"], row["enabled"] = role, enabled
            if password is not None:
                row["password_hash"] = password_hash(password)
            row["version"] += 1
            storage.atomic_write(path, rows)
        return public(row), row["version"]

def favorite_ids(actor):
    with storage.locked("users") as path:
        rows = load_accounts(path)
        return list(actor_in(rows, actor)["favorites"])

def set_favorite(actor, news_id, enabled):
    # Read published items under the news lock before changing personal data.
    if enabled and not any(n["id"] == news_id for n in storage.published_news()):
        raise KeyError(news_id)
    with storage.locked("users") as path:
        rows = load_accounts(path)
        row = actor_in(rows, actor)
        ids = row["favorites"]
        if enabled and news_id not in ids:
            ids.append(news_id)
        elif not enabled and news_id in ids:
            ids.remove(news_id)
        storage.atomic_write(path, rows)
        return list(ids)
