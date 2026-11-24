"""Start the local InvoiceIQ workspace with Docker Compose and uv."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def main():
    if not os.environ.get("DATABASE_URL"):
        subprocess.run(
            ["docker", "compose", "up", "-d", "--wait", "db"], cwd=ROOT, check=True
        )
    subprocess.run(["uv", "sync", "--locked"], cwd=BACKEND, check=True)
    python = (
        BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    subprocess.run(
        [python, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True
    )
    children = []
    try:
        for args in [
            ["app.worker"],
            ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8125"],
        ]:
            children.append(subprocess.Popen([python, "-m", *args], cwd=BACKEND))
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    sys.exit(main())
