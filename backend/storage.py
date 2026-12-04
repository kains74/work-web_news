"""Temporary JSON adapter compatible with PHP MVP 0.2."""
import fcntl
import json
import os
import re
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from contextlib import contextmanager

DATA_DIR = Path(os.environ.get("NEWS_DATA_DIR", "/var/lib/news"))
NEWS_TZ = ZoneInfo(os.environ.get("NEWS_TIMEZONE", "Asia/Yekaterinburg"))

def today():
    return datetime.now(NEWS_TZ).date().isoformat()

def normalize_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return today()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return today()

def default_sources():
    return [
        {"id": 1, "name": "Технологии", "enabled": True},
        {"id": 2, "name": "Наука", "enabled": True},
        {"id": 3, "name": "Экономика", "enabled": False},
    ]

def default_news():
    groups = [
        ["Новые возможности искусственного интеллекта", "Как меняется цифровая медицина", "Исследования в области энергетики", "Автоматизация повседневных задач", "Перспективы космических исследований", "Городские технологии будущего", "Современные методы анализа данных", "Развитие цифровых сервисов"],
        ["Цифровые инструменты для образования", "Новые подходы к хранению энергии", "Как развиваются умные города", "Технологии обработки больших данных"],
        ["Исследования в области робототехники", "Развитие современных коммуникаций", "Инструменты для научных исследований", "Перспективы автоматизации производства"],
    ]
    rows = []
    for offset, titles in enumerate(groups):
        day = (date.fromisoformat(today()) - timedelta(days=offset)).isoformat()
        for i, title in enumerate(titles):
            status = "pending" if i == len(titles)-1 else "withdrawn" if i == len(titles)-2 else "published"
            rows.append({"id": len(rows)+1, "date": day, "title": title, "source": "Наука" if i%2 else "Технологии",
                         "time": f"{12-i:02d}:00", "text": f"Демонстрационная новость: {title}. В этом материале рассматриваются возможные направления развития технологий и их применение на практике. Исследователи и разработчики уделяют внимание качеству данных, удобству использования и надёжности решений.\n\nЭтот текст предназначен для проверки интерфейса. После подключения серверного API здесь появится настоящий материал и его аудиодорожка.",
                         "audio_url": None, "status": status, "published_at": None})
    return rows

@contextmanager
def locked(name):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with (DATA_DIR / f"{name}.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield DATA_DIR / f"{name}.json"
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)

def read_rows(path, default):
    if not path.exists() or path.stat().st_size == 0:
        rows = default()
        atomic_write(path, rows)
        return rows
    with path.open(encoding="utf-8") as stream:
        rows = json.load(stream)
    if not isinstance(rows, list):
        raise ValueError("Invalid JSON storage")
    return rows

def atomic_write(path, rows):
    fd, tmp = tempfile.mkstemp(prefix=path.stem+"-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(rows, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

class InvalidTransition(Exception):
    pass

def get_news(day, include_unpublished=False):
    with locked("news") as path:
        rows = read_rows(path, default_news)
        return sorted([n for n in rows if n["date"] == day and (include_unpublished or n["status"] == "published")],
                      key=lambda n: (n["time"], n["id"]), reverse=True)

def change_news(news_id, day, operation):
    with locked("news") as path:
        rows = read_rows(path, default_news)
        row = next((n for n in rows if n["id"] == news_id and n["date"] == day), None)
        if row is None:
            raise KeyError(news_id)
        if operation == "publish" and row["status"] in ("pending", "withdrawn"):
            row["status"] = "published"
            row["published_at"] = datetime.now(timezone.utc).isoformat()
        elif operation == "withdraw" and row["status"] == "published":
            row["status"] = "withdrawn"
        else:
            raise InvalidTransition()
        atomic_write(path, rows)
        return row

def get_sources():
    with locked("sources") as path:
        return read_rows(path, default_sources)

def change_source(source_id, enabled):
    with locked("sources") as path:
        rows = read_rows(path, default_sources)
        row = next((s for s in rows if s["id"] == source_id), None)
        if row is None:
            raise KeyError(source_id)
        row["enabled"] = enabled
        atomic_write(path, rows)
        return row

def published_news():
    with locked("news") as path:
        return sorted([n for n in read_rows(path, default_news) if n["status"] == "published"],
                      key=lambda n: (n["date"], n["time"], n["id"]), reverse=True)
