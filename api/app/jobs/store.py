"""Redis (or in-memory) job records, locks, and FIFO queues."""

from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Protocol
from uuid import uuid4

from api.app.jobs.schema import (
    JOB_TTL_SECONDS,
    QUEUE_ANALYTICS,
    QUEUE_UPLOADS,
    JobProgress,
    JobRecord,
    JobStatus,
)

logger = logging.getLogger("qct.jobs")

_KEY_PREFIX = "qct:job:"
_QUEUE_PREFIX = "qct:queue:"
_LOCK_PREFIX = "qct:job:lock:"
_USER_PREFIX = "qct:job:user:"
_QUEUES = (QUEUE_ANALYTICS, QUEUE_UPLOADS)


class QueueUnavailableError(RuntimeError):
    """Raised when Redis is required but not reachable."""


class JobConflictError(RuntimeError):
    """Raised when another incompatible job is already active for the user."""

    def __init__(self, message: str, *, existing: JobRecord | None = None) -> None:
        super().__init__(message)
        self.existing = existing


class JobStore(Protocol):
    def create(self, record: JobRecord) -> None: ...
    def get(self, job_id: str) -> JobRecord | None: ...
    def save(self, record: JobRecord) -> None: ...
    def enqueue(self, queue: str, job_id: str) -> None: ...
    def dequeue(self, timeout: float = 5) -> str | None: ...
    def acquire_lock(self, user_id: int, group: str, job_id: str) -> str | None: ...
    def steal_lock(self, user_id: int, group: str, job_id: str) -> None: ...
    def release_lock(self, user_id: int, group: str, job_id: str) -> None: ...
    def get_lock(self, user_id: int, group: str) -> str | None: ...
    def list_user_jobs(self, user_id: int) -> list[JobRecord]: ...
    def ping(self) -> bool: ...


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_job_id() -> str:
    return uuid4().hex


def _queue_key(queue: str) -> str:
    return f"{_QUEUE_PREFIX}{queue}"


def _job_key(job_id: str) -> str:
    return f"{_KEY_PREFIX}{job_id}"


def _lock_key(user_id: int, group: str) -> str:
    return f"{_LOCK_PREFIX}{user_id}:{group}"


def _user_key(user_id: int) -> str:
    return f"{_USER_PREFIX}{user_id}"


class MemoryJobStore:
    """Process-local store for tests. Not shared across API and worker."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._queues: dict[str, list[str]] = {QUEUE_ANALYTICS: [], QUEUE_UPLOADS: []}
        self._locks: dict[str, str] = {}
        self._users: dict[int, list[str]] = {}
        self._cond = threading.Condition()

    def ping(self) -> bool:
        return True

    def create(self, record: JobRecord) -> None:
        self.save(record)
        ids = self._users.setdefault(record.user_id, [])
        if record.id not in ids:
            ids.append(record.id)

    def get(self, job_id: str) -> JobRecord | None:
        record = self._jobs.get(job_id)
        if record is None:
            return None
        return JobRecord.from_dict(record.to_dict())

    def save(self, record: JobRecord) -> None:
        record.updated_at = utc_now()
        self._jobs[record.id] = JobRecord.from_dict(record.to_dict())

    def enqueue(self, queue: str, job_id: str) -> None:
        with self._cond:
            self._queues.setdefault(queue, []).append(job_id)
            self._cond.notify_all()

    def dequeue(self, timeout: float = 5) -> str | None:
        deadline = time.time() + max(0.0, timeout)
        with self._cond:
            while True:
                for queue in _QUEUES:
                    items = self._queues.get(queue) or []
                    if items:
                        return items.pop(0)
                remaining = deadline - time.time()
                if remaining <= 0:
                    return None
                self._cond.wait(timeout=remaining)

    def acquire_lock(self, user_id: int, group: str, job_id: str) -> str | None:
        key = _lock_key(user_id, group)
        existing = self._locks.get(key)
        if existing:
            return existing
        self._locks[key] = job_id
        return None

    def steal_lock(self, user_id: int, group: str, job_id: str) -> None:
        self._locks[_lock_key(user_id, group)] = job_id

    def release_lock(self, user_id: int, group: str, job_id: str) -> None:
        key = _lock_key(user_id, group)
        if self._locks.get(key) == job_id:
            del self._locks[key]

    def get_lock(self, user_id: int, group: str) -> str | None:
        return self._locks.get(_lock_key(user_id, group))

    def list_user_jobs(self, user_id: int) -> list[JobRecord]:
        jobs = [self.get(job_id) for job_id in self._users.get(user_id, [])]
        return [job for job in jobs if job is not None]


class RedisJobStore:
    def __init__(self, client: Any) -> None:
        self._client = client

    def ping(self) -> bool:
        return bool(self._client.ping())

    def create(self, record: JobRecord) -> None:
        self.save(record)
        self._client.sadd(_user_key(record.user_id), record.id)
        self._client.expire(_user_key(record.user_id), JOB_TTL_SECONDS)

    def get(self, job_id: str) -> JobRecord | None:
        raw = self._client.get(_job_key(job_id))
        if not raw:
            return None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
        if not isinstance(data, dict):
            return None
        return JobRecord.from_dict(data)

    def save(self, record: JobRecord) -> None:
        record.updated_at = utc_now()
        self._client.setex(_job_key(record.id), JOB_TTL_SECONDS, json.dumps(record.to_dict()))

    def enqueue(self, queue: str, job_id: str) -> None:
        self._client.rpush(_queue_key(queue), job_id)

    def dequeue(self, timeout: float = 5) -> str | None:
        keys = [_queue_key(queue) for queue in _QUEUES]
        item = self._client.blpop(keys, timeout=int(max(1, timeout)))
        if not item:
            return None
        _key, job_id = item
        return str(job_id)

    def acquire_lock(self, user_id: int, group: str, job_id: str) -> str | None:
        key = _lock_key(user_id, group)
        acquired = self._client.set(key, job_id, nx=True, ex=JOB_TTL_SECONDS)
        if acquired:
            return None
        existing = self._client.get(key)
        return str(existing) if existing else None

    def steal_lock(self, user_id: int, group: str, job_id: str) -> None:
        self._client.set(_lock_key(user_id, group), job_id, ex=JOB_TTL_SECONDS)

    def release_lock(self, user_id: int, group: str, job_id: str) -> None:
        key = _lock_key(user_id, group)
        current = self._client.get(key)
        if current == job_id:
            self._client.delete(key)

    def get_lock(self, user_id: int, group: str) -> str | None:
        value = self._client.get(_lock_key(user_id, group))
        return str(value) if value else None

    def list_user_jobs(self, user_id: int) -> list[JobRecord]:
        ids = self._client.smembers(_user_key(user_id)) or []
        jobs: list[JobRecord] = []
        for job_id in ids:
            record = self.get(str(job_id))
            if record is not None:
                jobs.append(record)
        jobs.sort(key=lambda item: item.created_at, reverse=True)
        return jobs


_store: JobStore | None = None


def reset_job_store_for_tests(store: JobStore | None = None) -> None:
    global _store
    _store = store


def _connect_redis() -> Any | None:
    try:
        from api.app.config import get_settings

        url = get_settings().redis_url
        if not url:
            return None
        import redis

        client = redis.from_url(url, decode_responses=True)
        client.ping()
        return client
    except Exception as exc:
        logger.warning("Job queue Redis unavailable (%s)", exc)
        return None


def get_job_store() -> JobStore:
    global _store
    if _store is not None:
        return _store
    client = _connect_redis()
    if client is None:
        raise QueueUnavailableError("Job queue is not configured (REDIS_URL).")
    _store = RedisJobStore(client)
    logger.info("Job queue using Redis")
    return _store


def ping_queue() -> bool:
    try:
        return get_job_store().ping()
    except Exception:
        return False


def require_store() -> JobStore:
    return get_job_store()


def mark_status(job_id: str, status: JobStatus, **changes: Any) -> JobRecord | None:
    store = get_job_store()
    record = store.get(job_id)
    if record is None:
        return None
    record.status = status
    if status == "running" and not record.started_at:
        record.started_at = utc_now()
    if status in {"succeeded", "failed"}:
        record.finished_at = utc_now()
    for key, value in changes.items():
        setattr(record, key, value)
    store.save(record)
    return record


def update_progress(job_id: str, progress: JobProgress) -> None:
    store = get_job_store()
    record = store.get(job_id)
    if record is None:
        return
    record.progress = progress
    store.save(record)
