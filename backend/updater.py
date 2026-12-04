"""Fixed-operation host update bridge. No shell or Docker socket in the API."""
import json
import os
import time
from pathlib import Path

ROOT = Path(os.environ.get("NEWS_UPDATE_DIR", "/var/lib/news-update"))

class Unavailable(Exception):
    pass

class AlreadyRunning(Exception):
    pass

def status():
    output = ROOT / "status"
    requests = ROOT / "requests"
    data = {"state": "idle", "percent": 0, "stage": "Ожидание", "log": "",
            "available": False, "started_at": None, "finished_at": None, "components": []}
    try:
        with (output / "state.json").open(encoding="utf-8") as stream:
            data.update(json.load(stream))
        heartbeat = (output / "heartbeat").stat().st_mtime
        # During a build the state is running even if the timer cannot run.
        data["available"] = (time.time() - heartbeat < 30 or data["state"] == "running") and os.access(requests, os.W_OK)
        if (requests / "request").exists() and data["state"] != "running":
            data.update(state="queued", percent=0, stage="Ожидание агента", started_at=None, finished_at=None, log="")
        elif data["state"] != "queued":
            try:
                with (output / "output.log").open("rb") as stream:
                    stream.seek(max(0, os.fstat(stream.fileno()).st_size - 96_000))
                    data["log"] = stream.read(96_000).decode("utf-8", errors="replace")
            except FileNotFoundError:
                pass
    except (OSError, ValueError, TypeError):
        data["available"] = False
    return data

def start():
    state = status()
    if not state["available"]:
        raise Unavailable("Агент обновления на сервере не установлен или недоступен")
    if state["state"] in ("running", "queued"):
        raise AlreadyRunning("Обновление уже запущено")
    try:
        fd = os.open(ROOT / "requests" / "request", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o660)
        os.close(fd)
    except FileExistsError:
        raise AlreadyRunning("Обновление уже запущено")
    except OSError as exc:
        raise Unavailable("Не удалось передать запрос агенту") from exc
    return status()
