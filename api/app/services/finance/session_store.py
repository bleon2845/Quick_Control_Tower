"""Finance upload session store — memory + optional Redis TTL (QCT-2026-17)."""

from __future__ import annotations

import logging
import pickle
import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

logger = logging.getLogger("qct.finance.session")

SESSION_TTL_SECONDS = 24 * 60 * 60
MAX_MEMORY_SESSIONS = 64
_REDIS_KEY_PREFIX = "qct:finance:session:"


@dataclass
class FinanceUploadSession:
    blue_jay: pd.DataFrame | None = None
    quick_logistics: pd.DataFrame | None = None
    primus: pd.DataFrame | None = None
    budget_pending: pd.DataFrame | None = None
    customer_pending: pd.DataFrame | None = None
    newcustomer_pending: pd.DataFrame | None = None
    last_pipeline: dict | None = None
    messages: list[str] = field(default_factory=list)


@dataclass
class _Entry:
    session: FinanceUploadSession
    expires_at: float
    last_access: float


_sessions: dict[int, _Entry] = {}
_redis_client: Any | None = None
_redis_checked = False


def _now() -> float:
    return time.time()


def _get_redis() -> Any | None:
    """Binary Redis client for pickled DataFrame sessions."""
    global _redis_client, _redis_checked
    if _redis_checked:
        return _redis_client
    _redis_checked = True
    try:
        from api.app.config import get_settings

        url = get_settings().redis_url
        if not url:
            return None
        import redis

        client = redis.from_url(url, decode_responses=False)
        client.ping()
        _redis_client = client
        logger.info("Finance upload sessions using Redis (TTL %ss)", SESSION_TTL_SECONDS)
    except Exception as exc:
        logger.info("Finance upload sessions using in-memory only (%s)", exc)
        _redis_client = None
    return _redis_client


def _redis_key(user_id: int) -> str:
    return f"{_REDIS_KEY_PREFIX}{user_id}"


def _purge_expired() -> None:
    now = _now()
    expired = [uid for uid, entry in _sessions.items() if entry.expires_at <= now]
    for uid in expired:
        del _sessions[uid]
    while len(_sessions) > MAX_MEMORY_SESSIONS:
        oldest = min(_sessions.items(), key=lambda item: item[1].last_access)
        del _sessions[oldest[0]]


def _redis_load(user_id: int) -> FinanceUploadSession | None:
    client = _get_redis()
    if client is None:
        return None
    try:
        raw = client.get(_redis_key(user_id))
        if not raw:
            return None
        session = pickle.loads(raw)
        if isinstance(session, FinanceUploadSession):
            return session
    except Exception:
        logger.exception("Failed to load finance session from Redis for user %s", user_id)
    return None


def save_session(user_id: int) -> None:
    """Persist the in-memory session to Redis when configured."""
    entry = _sessions.get(user_id)
    if entry is None:
        return
    entry.expires_at = _now() + SESSION_TTL_SECONDS
    entry.last_access = _now()
    client = _get_redis()
    if client is None:
        return
    try:
        client.setex(_redis_key(user_id), SESSION_TTL_SECONDS, pickle.dumps(entry.session))
    except Exception:
        logger.exception("Failed to save finance session to Redis for user %s", user_id)


def get_session(user_id: int) -> FinanceUploadSession:
    """Return the upload session for ``user_id``.

    When Redis is configured it is the source of truth: API and worker are
    separate processes, so a stale in-memory copy must not hide (or overwrite)
    a session the worker just saved.
    """
    _purge_expired()
    now = _now()
    loaded = _redis_load(user_id)
    if loaded is not None:
        _sessions[user_id] = _Entry(
            session=loaded,
            expires_at=now + SESSION_TTL_SECONDS,
            last_access=now,
        )
        return loaded

    entry = _sessions.get(user_id)
    if entry is not None and entry.expires_at > now:
        entry.last_access = now
        entry.expires_at = now + SESSION_TTL_SECONDS
        return entry.session

    session = FinanceUploadSession()
    _sessions[user_id] = _Entry(
        session=session,
        expires_at=now + SESSION_TTL_SECONDS,
        last_access=now,
    )
    return session


def reset_session_store_for_tests() -> None:
    global _redis_client, _redis_checked
    _sessions.clear()
    _redis_client = None
    _redis_checked = False


def clear_downstream_from_blue_jay(session: FinanceUploadSession) -> None:
    session.quick_logistics = None
    session.primus = None
    session.last_pipeline = None


def clear_downstream_from_quick(session: FinanceUploadSession) -> None:
    session.primus = None
    session.last_pipeline = None


def clear_analysis_outputs(session: FinanceUploadSession) -> None:
    session.last_pipeline = None


def clear_system_file_uploads(session: FinanceUploadSession) -> None:
    """Quita Blue Jay / Quick Logistics / Primus de la sesión (Settings loaders)."""
    session.blue_jay = None
    session.quick_logistics = None
    session.primus = None


def session_files_ready(session: FinanceUploadSession) -> bool:
    """Blue Jay + Quick Logistics are required; Primus upload is optional (API/ETL)."""
    return (
        session.blue_jay is not None
        and not session.blue_jay.empty
        and session.quick_logistics is not None
        and not session.quick_logistics.empty
    )


def dedupe_session_messages(session: FinanceUploadSession) -> None:
    session.messages = list(dict.fromkeys(session.messages))


def append_session_message(session: FinanceUploadSession, message: str) -> None:
    session.messages = [entry for entry in session.messages if entry != message]
    session.messages.append(message)
