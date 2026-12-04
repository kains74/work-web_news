#!/usr/bin/python3
"""Host-side fixed update action. Runs outside Docker under deployment user."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile
from datetime import datetime, timezone
import re
import sys

BASE = Path.cwd()
ROOT = BASE / ".update-state"
OUT = ROOT / "status"
REQUEST = ROOT / "requests" / "request"
STATE = OUT / "state.json"
LOG = OUT / "output.log"
PHASES = {
    "git": (5, "Получение кода из Git", "git"),
    "config": (15, "Проверка конфигурации", "git"),
    "api": (25, "Сборка Python API и тесты", "api"),
    "web": (60, "Сборка Svelte и Nginx", "web"),
    "deploy": (85, "Запуск обновлённых контейнеров", "deploy"),
    "health": (95, "Проверка состояния контейнеров", "deploy"),
}
COMPONENTS = ["git", "api", "web", "deploy"]
LABELS = {"git": "Git / конфигурация", "api": "Python API", "web": "Svelte / Nginx", "deploy": "Docker / healthcheck"}

def now():
    return datetime.now(timezone.utc).isoformat()

def initial():
    return {"state":"idle", "percent":0, "stage":"Ожидание", "started_at":None, "finished_at":None,
            "components":[{"name":LABELS[x],"status":"pending"} for x in COMPONENTS]}

def write(state):
    fd, name = tempfile.mkstemp(prefix=".state-", dir=OUT)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            json.dump(state,stream,ensure_ascii=False)
        os.chmod(name,0o644)
        os.replace(name,STATE)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    (OUT / "heartbeat").touch()

def read():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (FileNotFoundError,ValueError):
        return initial()

def clear_request():
    # Never open or interpret request contents; only unlink fixed marker.
    try:
        REQUEST.unlink()
    except FileNotFoundError:
        pass

def set_phase(state,key):
    percent,label,component = PHASES[key]
    if percent < state["percent"]:
        return
    state["percent"],state["stage"]=percent,label
    current=COMPONENTS.index(component)
    for i,c in enumerate(state["components"]):
        c["status"]="done" if i<current else "running" if i==current else "pending"
    write(state)

def complete(state,success):
    state["state"]="success" if success else "failed"
    state["finished_at"]=now()
    state["stage"]="Обновление завершено" if success else "Ошибка обновления — проверьте журнал"
    if success:
        state["percent"]=100
        for c in state["components"]:
            c["status"]="done"
    else:
        for c in state["components"]:
            if c["status"]=="running":
                c["status"]="failed"
    write(state)

def main():
    with (OUT / "agent.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        state=read()
        if state.get("state")=="running":
            # Previous oneshot interrupted, e.g. timeout or host reboot.
            clear_request()
            complete(state,False)
            return
        if not os.path.lexists(REQUEST):
            write(state)
            return
        state=initial()
        state.update(state="running",started_at=now(),stage="Запуск обновления",percent=1)
        # Publish running state before consuming marker.
        write(state)
        try:
            clear_request()
            with LOG.open("w",encoding="utf-8",buffering=1) as log:
                log.write("=== " + now() + " / update_dev.sh ===\n")
                env=dict(os.environ,GIT_TERMINAL_PROMPT="0",BUILDKIT_PROGRESS="plain",NEWS_UPDATE_FROM_AGENT="1")
                # No command, branch, URL, arguments or paths are accepted from the web request.
                process=subprocess.Popen(["/bin/bash",str(BASE / "update_dev.sh")],cwd=BASE,env=env,
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace")
                assert process.stdout is not None
                for line in process.stdout:
                    match=re.fullmatch(r"::NEWS_UPDATE::(\d+)\|([a-z]+)\s*",line)
                    if match and match.group(2) in PHASES:
                        set_phase(state,match.group(2))
                    else:
                        log.write(line)
                code=process.wait()
                log.write("\nExit code: " + str(code) + "\n")
            complete(state,code==0)
        except Exception as exc:
            # Logs are available to ServerAdmin only; avoid dumping environment.
            with LOG.open("a",encoding="utf-8") as log:
                log.write("\nAgent error: " + str(exc) + "\n")
            complete(state,False)

if __name__=="__main__":
    main()
