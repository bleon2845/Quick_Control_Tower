"""JSON response cache — Redis when configured, in-memory fallback."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable, Literal

from api.app.services.kpi.cache_keys import response_cache_key
from api.app.services.kpi.observability import record_cache_access

DatasetKey = Literal["inbound", "outbound"]

logger = logging.getLogger("qct.kpi.cache")

DEFAULT_TTL_SECONDS = 300

_memory: dict[str, tuple[float, str]] = {}
_redis_client: Any | None = None
_redis_checked = False


def _get_redis() -> Any | None:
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

        client = redis.from_url(url, decode_responses=True)
        client.ping()
        _redis_client = client
        logger.info("KPI response cache using Redis")
    except Exception as exc:
        logger.info("KPI response cache using in-memory fallback (%s)", exc)
        _redis_client = None
    return _redis_client


def get_cached_json(key: str) -> dict[str, Any] | list[Any] | None:
    redis = _get_redis()
    if redis is not None:
        try:
            raw = redis.get(key)
            if raw:
                return json.loads(raw)
        except Exception:
            logger.exception("Redis get failed for %s", key)
            return None

    entry = _memory.get(key)
    if entry is None:
        return None
    expires_at, raw = entry
    if time.monotonic() > expires_at:
        _memory.pop(key, None)
        return None
    return json.loads(raw)


def set_cached_json(key: str, payload: Any, *, ttl: int = DEFAULT_TTL_SECONDS) -> None:
    raw = json.dumps(payload, default=str)
    redis = _get_redis()
    if redis is not None:
        try:
            redis.setex(key, ttl, raw)
            return
        except Exception:
            logger.exception("Redis set failed for %s", key)

    _memory[key] = (time.monotonic() + ttl, raw)


def invalidate_response_cache(dataset: DatasetKey | None = None) -> None:
    redis = _get_redis()
    prefix = f"kpi:{dataset}:" if dataset else "kpi:"

    if redis is not None:
        try:
            for key in redis.scan_iter(match=f"{prefix}*"):
                redis.delete(key)
        except Exception:
            logger.exception("Redis invalidate failed")

    if dataset is None:
        _memory.clear()
        return

    for key in list(_memory):
        if key.startswith(prefix):
            _memory.pop(key, None)


def with_response_cache(
    *,
    dataset: DatasetKey,
    section: str,
    params_hash: str,
    refresh_token: str,
    builder: Callable[[], dict[str, Any]],
    ttl: int = DEFAULT_TTL_SECONDS,
) -> dict[str, Any]:
    key = response_cache_key(dataset, section, params_hash, refresh_token)
    cached = get_cached_json(key)
    if cached is not None:
        record_cache_access(layer="response", hit=True)
        if isinstance(cached, dict):
            cached = {**cached, "cached": True}
        return cached

    record_cache_access(layer="response", hit=False)
    result = builder()
    if isinstance(result, dict) and not result.get("error") and not result.get("empty"):
        set_cached_json(key, result, ttl=ttl)
    return result
