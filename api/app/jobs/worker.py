"""Background worker: consume Finance jobs from Redis.

Run from the repo root:

    python -m api.app.jobs.worker

Requires REDIS_URL and the same DATABASE_URL as the API.
"""

from __future__ import annotations

import logging
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(_PROJECT_ROOT / ".env")
except ImportError:
    pass


def _setup_logging() -> logging.Logger:
    log_dir = _PROJECT_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "job-worker.log"

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for handler in root.handlers[:]:
        root.removeHandler(handler)

    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(name)s - %(message)s")
    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=5_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(fmt)
    root.addHandler(file_handler)
    root.addHandler(stream_handler)
    return logging.getLogger("qct.jobs.worker")


def main() -> None:
    logger = _setup_logging()
    from api.app.jobs.files import upload_dir
    from api.app.jobs.processor import process_job
    from api.app.jobs.store import QueueUnavailableError, get_job_store

    upload_dir()
    backoff = 1.0
    logger.info("Finance job worker started")
    while True:
        try:
            store = get_job_store()
            job_id = store.dequeue(timeout=5)
            backoff = 1.0
        except QueueUnavailableError:
            logger.error("REDIS_URL is not set or Redis is unreachable. Retrying…")
            time.sleep(min(30.0, backoff))
            backoff = min(30.0, backoff * 2)
            continue
        except Exception:
            logger.exception("Queue poll failed")
            time.sleep(min(30.0, backoff))
            backoff = min(30.0, backoff * 2)
            continue
        if not job_id:
            continue
        try:
            process_job(job_id)
        except Exception:
            logger.exception("Unhandled worker error for job %s", job_id)


if __name__ == "__main__":
    main()
