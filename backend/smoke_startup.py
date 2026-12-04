"""Build-time smoke test of the final API image as the runtime user."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request


def main():
    if os.geteuid() != 33:
        raise RuntimeError("API smoke test must run as www-data (UID 33)")
    for path in Path(__file__).resolve().parent.glob("*.py"):
        if not os.access(path, os.R_OK) or os.access(path, os.W_OK):
            raise RuntimeError(f"Incorrect runtime source permissions: {path.name}")
    if not os.access("/var/lib/news", os.W_OK | os.X_OK):
        raise RuntimeError("Runtime data directory is not writable")
    with tempfile.TemporaryDirectory(prefix="news-startup-") as data:
        env = dict(os.environ, NEWS_DATA_DIR=data, SESSION_SECRET="", COOKIE_SECURE="0")
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=Path(__file__).resolve().parent,
            env=env,
        )
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError(f"Uvicorn startup failed: exit code {server.returncode}")
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=2) as response:
                        if response.status != 200 or json.load(response) != {"status": "ok"}:
                            raise RuntimeError("Unexpected API health response")
                    if server.poll() is not None:
                        raise RuntimeError("Uvicorn exited during the smoke test")
                    print("[smoke] Uvicorn and /api/health OK as www-data", flush=True)
                    return
                except OSError:
                    time.sleep(0.25)
            raise RuntimeError("API startup health check timed out")
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


if __name__ == "__main__":
    main()
