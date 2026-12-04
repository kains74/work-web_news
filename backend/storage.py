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
from urllib.parse import urlsplit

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

def get_news(day, include_unpublished=False, sort="source"):
    with locked("news") as path:
        rows = [n for n in read_rows(path, default_news)
                if n["date"] == day and (include_unpublished or n["status"] == "published")]
    return order_news(rows, sort)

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
    return enrich_news(row, get_sources())

# Source list order is the authoritative 1-based priority. The two
# ordered lists are independent per source; unlisted values sort last.
DEMO_TOPICS = {
    "Технологии": ["Медицина", "Технологии", "Наука", "Экономика", "Образование"],
    "Наука": ["Наука", "Медицина", "Технологии", "Образование", "Экономика"],
    "Экономика": ["Экономика", "Технологии", "Наука"],
}
DEMO_AUTHORS = ["Автор 1 (демо)", "Автор 2 (демо)"]
DEMO_ARTICLES = {
    "Новые возможности искусственного интеллекта": "Технологии",
    "Как меняется цифровая медицина": "Медицина",
    "Исследования в области энергетики": "Наука",
    "Автоматизация повседневных задач": "Технологии",
    "Перспективы космических исследований": "Наука",
    "Городские технологии будущего": "Технологии",
    "Современные методы анализа данных": "Технологии",
    "Развитие цифровых сервисов": "Технологии",
    "Цифровые инструменты для образования": "Образование",
    "Новые подходы к хранению энергии": "Наука",
    "Как развиваются умные города": "Технологии",
    "Технологии обработки больших данных": "Технологии",
    "Исследования в области робототехники": "Наука",
    "Развитие современных коммуникаций": "Технологии",
    "Инструменты для научных исследований": "Наука",
    "Перспективы автоматизации производства": "Экономика",
}

def normalized(value):
    return value.strip().lower() if isinstance(value, str) else ""

def validate_labels(values, max_items=100):
    if len(values) > max_items:
        raise ValueError(f"Не более {max_items} значений в списке")
    result, seen = [], set()
    for value in values:
        value = value.strip()
        if not value or len(value) > 120:
            raise ValueError("Значение должно содержать 1–120 символов")
        key = normalized(value)
        if key in seen:
            raise ValueError("Повторяющиеся значения недопустимы")
        seen.add(key)
        result.append(value)
    return result

def validate_source_url(value):
    value = value.strip()
    if not value:
        return None
    if len(value) > 2048 or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value) or "\\" in value:
        raise ValueError("Укажите корректный URL ресурса (http:// или https://)")
    try:
        parts = urlsplit(value)
        host = parts.hostname
        port = parts.port
        if (parts.scheme.lower() not in ("http", "https") or not host or
                parts.username is not None or parts.password is not None or
                any(c in host for c in "%/\\?#@") or parts.netloc.endswith(":") or
                (port is not None and port == 0)):
            raise ValueError()
    except ValueError:
        raise ValueError("Укажите корректный URL ресурса (http:// или https://)") from None
    return value

def safe_source_url(value):
    if not isinstance(value, str):
        return None
    try:
        return validate_source_url(value)
    except ValueError:
        return None

class DuplicateSource(Exception):
    pass

def source_url_key(value):
    url = safe_source_url(value)
    if url is None:
        return None
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    port = parts.port or (443 if scheme == "https" else 80)
    # Do not lowercase paths or queries: different feeds can share a host.
    return (scheme, parts.hostname.lower(), port, parts.path or "/", parts.query, parts.fragment)

def source_aliases(row):
    return [row["name"], *row.get("legacy_names", [])]

def source_addresses(row):
    return [row["url"], *source_aliases(row)]

def validate_source_name(value):
    value = value.strip()
    if not value or len(value) > 2048 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("Название источника должно содержать 1–2048 символов без управляющих символов")
    return value

def ensure_unique_source_name(rows, name, exclude_id=None):
    if source_url_key(name) is not None:
        ensure_unique_source_url(rows, name, exclude_id)
        return
    key = normalized(name)
    for row in rows:
        if row["id"] == exclude_id:
            continue
        if any(source_url_key(alias) is None and normalized(alias) == key for alias in source_aliases(row)):
            raise DuplicateSource("Название источника уже используется, в том числе в ранее собранных новостях")

def remember_source_alias(row, value):
    if value and value not in row["legacy_names"]:
        row["legacy_names"].append(value)

def ensure_unique_source_url(rows, url, exclude_id=None):
    key = source_url_key(url)
    if key is None:
        return
    for row in rows:
        if row["id"] == exclude_id:
            continue
        # Reserve legacy names that are URLs too, so existing articles keep
        # their source association when an administrator edits a resource URL.
        if any(key == source_url_key(value) for value in source_addresses(row)):
            raise DuplicateSource("Источник с таким URL уже существует или используется в прежних новостях")

def validate_source_details(value):
    value = value.strip()
    if len(value) > 2000:
        raise ValueError("Поле «Подробнее» не должно превышать 2000 символов")
    return value

def normalize_sources(rows):
    for i, row in enumerate(rows):
        row["priority"] = i + 1
        if "url" not in row:
            row["url"] = safe_source_url(row.get("page_url")) or safe_source_url(row["name"])
        else:
            row["url"] = safe_source_url(row["url"])
        # Additive read-model aliases only; no invented parser identity or kind.
        row["page_url"] = row["url"]
        row.setdefault("legacy_names", [])
        row.setdefault("key", None)
        row.setdefault("kind", None)
        row.setdefault("details", "")
        if "topics" not in row:
            row["topics"] = list(DEMO_TOPICS.get(row["name"], []))
        if "authors" not in row:
            row["authors"] = list(DEMO_AUTHORS) if row["name"] in DEMO_TOPICS else []
    return rows

def read_sources(path):
    rows = read_rows(path, default_sources)
    # Backward-compatible enrichment of old JSON, without replacing IDs or flags.
    # The enriched fields become persistent on the next administrative write.
    return normalize_sources(rows)

def get_sources():
    with locked("sources") as path:
        return read_sources(path)

def create_source(url, topics, authors, enabled=True, details="", name=None):
    url = validate_source_url(url)
    if not url:
        raise ValueError("Укажите URL ресурса")
    name = validate_source_name(name) if name is not None else url
    topics, authors = validate_labels(topics), validate_labels(authors)
    details = validate_source_details(details)
    if not enabled and not details:
        raise ValueError("Укажите причину отключения в поле «Подробнее»")
    with locked("sources") as path:
        rows = read_sources(path)
        get_topic_priorities(rows)
        if len(rows) >= 10000:
            raise ValueError("Достигнуто максимальное количество источников")
        ensure_unique_source_url(rows, url)
        ensure_unique_source_name(rows, name)
        row = {"id": max((s["id"] for s in rows), default=0) + 1,
               "name": name, "url": url, "enabled": enabled,
               "priority": len(rows) + 1, "topics": topics, "authors": authors,
               "details": details}
        rows.append(row)
        normalize_sources(rows)
        atomic_write(path, rows)
        return row, rows

def change_source(source_id, enabled, details=None):
    with locked("sources") as path:
        rows = read_sources(path)
        get_topic_priorities(rows)
        row = next((s for s in rows if s["id"] == source_id), None)
        if row is None:
            raise KeyError(source_id)
        if not enabled:
            reason = validate_source_details(details or "")
            if not reason:
                raise ValueError("Укажите причину отключения в поле «Подробнее»")
            row["details"] = reason
        # Re-enabling deliberately preserves the last reason.
        row["enabled"] = enabled
        atomic_write(path, rows)
        return row

def configure_source(source_id, topics, authors, url=None, details=None, name=None):
    topics, authors = validate_labels(topics), validate_labels(authors)
    with locked("sources") as path:
        rows = read_sources(path)
        get_topic_priorities(rows)
        row = next((s for s in rows if s["id"] == source_id), None)
        if row is None:
            raise KeyError(source_id)
        if url is not None:
            new_url = validate_source_url(url)
            if new_url != row["url"]:
                ensure_unique_source_url(rows, new_url, exclude_id=source_id)
                remember_source_alias(row, row["url"])
            row["url"] = new_url
            row["page_url"] = new_url
        if name is not None:
            new_name = validate_source_name(name)
            if new_name != row["name"]:
                ensure_unique_source_name(rows, new_name, exclude_id=source_id)
                remember_source_alias(row, row["name"])
                row["name"] = new_name
        if details is not None:
            reason = validate_source_details(details)
            if not row["enabled"] and not reason:
                raise ValueError("Укажите причину отключения в поле «Подробнее»")
            row["details"] = reason
        row.update(topics=topics, authors=authors)
        atomic_write(path, rows)
        return row

def reorder_sources(ids):
    with locked("sources") as path:
        rows = read_sources(path)
        get_topic_priorities(rows)
        by_id = {s["id"]: s for s in rows}
        if len(ids) != len(rows) or set(ids) != set(by_id):
            raise ValueError("Список источников изменился или содержит повторения. Обновите страницу.")
        rows = normalize_sources([by_id[i] for i in ids])
        atomic_write(path, rows)
        return rows

def source_for(news, sources):
    source_key = news.get("source_key")
    if isinstance(source_key, str) and source_key:
        return next((s for s in sources if s.get("key") == source_key), None)
    source_id = news.get("source_id")
    if source_id is not None:
        return next((s for s in sources if s["id"] == source_id), None)
    # URL identity must preserve path/query case (e.g. /Feed vs /feed).
    # Check the explicitly supplied URL first, then a legacy source URL.
    for raw in (news.get("source_url"), news.get("source")):
        key = source_url_key(raw)
        if key is not None:
            matched = next((s for s in sources if any(key == source_url_key(value) for value in source_addresses(s))), None)
            if matched:
                return matched
    if source_url_key(news.get("source")) is not None:
        return None
    return next((s for s in sources if any(source_url_key(alias) is None and normalized(alias) == normalized(news.get("source")) for alias in source_aliases(s))), None)

def enrich_news(news, sources):
    row = dict(news)
    source = source_for(row, sources)
    if source:
        row["source_id"] = source["id"]
        row["source"] = source["name"]
        row["source_url"] = source["url"]
        row["source_key"] = source.get("key")
    else:
        row.setdefault("source_id", None)
        row["source_url"] = safe_source_url(row.get("source_url")) or safe_source_url(row.get("source"))
    row.setdefault("source_key", None)
    row.setdefault("external_id", None)
    row["original_url"] = safe_source_url(row.get("original_url"))
    row.setdefault("transcript_url", None)
    # Never reinterpret the existing portal publication timestamp as the
    # publication time on the original resource. These are separate dates.
    row.setdefault("source_published_on", row.get("published_on"))
    row.setdefault("source_published_at", None)
    # Only the known synthetic fixtures get synthetic author/topic metadata.
    # Do not infer attribution for real articles, and never overwrite provided fields.
    demo_topic = DEMO_ARTICLES.get(row.get("title"))
    is_demo = demo_topic is not None and row.get("text", "").startswith("Демонстрационная новость: ")
    row.setdefault("topic", demo_topic if is_demo else None)
    row.setdefault("author", DEMO_AUTHORS[((row["id"]-1) // 2) % len(DEMO_AUTHORS)] if is_demo else None)
    return row

MAX_TOPIC_PRIORITIES = 1000

def initial_topic_priorities(sources):
    # Snapshot the previous derived order once, preserving existing preferences.
    result, seen = [], set()
    for source in sources:
        for topic in source["topics"]:
            key = normalized(topic)
            if key and key not in seen:
                seen.add(key)
                result.append(topic.strip())
    return result

def get_topic_priorities(sources=None):
    # Source data is obtained before taking this lock; never reverse the lock order.
    if sources is None:
        sources = get_sources()
    with locked("topic_priorities") as path:
        # An explicit empty list is a valid persisted setting, not a missing file.
        return read_rows(path, lambda: initial_topic_priorities(sources))

def set_topic_priorities(values):
    values = validate_labels(values, max_items=MAX_TOPIC_PRIORITIES)
    with locked("topic_priorities") as path:
        atomic_write(path, values)
    return values

def topic_alpha_key(key):
    # Deterministic Russian alphabetical ordering, independent of host locale:
    # Е < Ё < Ж; normalized() already strips spaces and ignores case.
    return tuple(ord("е") * 2 + 1 if c == "ё" else ord(c) * 2 for c in key)

def topic_priority_key(ranks, value):
    key = normalized(value)
    return (ranks.get(key, len(ranks)), not bool(key), topic_alpha_key(key))

def rank_map(values):
    return {normalized(value): i for i, value in enumerate(values)}

def rank_of(ranks, value):
    key = normalized(value)
    return (ranks.get(key, len(ranks)), not bool(key), key)

def order_news(rows, sort="source"):
    sources = get_sources()
    global_topics = rank_map(get_topic_priorities(sources)) if sort == "topic" else {}
    source_by_id = {s["id"]: s for s in sources}
    def priority(row):
        source = source_by_id.get(row.get("source_id"))
        source_rank = (source["priority"] if source else len(sources)+1,
                       not bool(normalized(row.get("source"))), normalized(row.get("source")))
        topic_rank = rank_of(rank_map(source["topics"]) if source else {}, row.get("topic"))
        author_rank = rank_of(rank_map(source["authors"]) if source else {}, row.get("author"))
        if sort == "topic":
            return (topic_priority_key(global_topics, row.get("topic")), source_rank, author_rank)
        return (source_rank, topic_rank, author_rank)
    enriched = [enrich_news(n, sources) for n in rows]
    # Stable sort: newest date/time/ID wins only after the configured priorities.
    enriched.sort(key=lambda n: (n["date"], n["time"], n["id"]), reverse=True)
    return sorted(enriched, key=priority)

def published_news(sort="source"):
    with locked("news") as path:
        rows = [n for n in read_rows(path, default_news) if n["status"] == "published"]
    return order_news(rows, sort)
