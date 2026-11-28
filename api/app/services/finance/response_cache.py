"""JSON response cache for finance endpoints — Redis or in-memory.

La clave sale de response_cache_key e incluye FINANCE_PAYLOAD_VERSION.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable

from api.app.services.bounded_ttl_memory import BoundedTtlMemory
from api.app.services.finance.cache_keys import response_cache_key
from api.app.services.kpi.observability import record_cache_access

logger = logging.getLogger("qct.finance.cache")

# Data is rebuilt after the 05:20 Colombia snapshot job; 6h covers until ~11:20.
DEFAULT_TTL_SECONDS = 6 * 60 * 60

_memory = BoundedTtlMemory()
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
        logger.info("Finance response cache using Redis")
    except Exception as exc:
        logger.info("Finance response cache using in-memory fallback (%s)", exc)
        _redis_client = None
    return _redis_client


def get_cached_json(key: str) -> dict[str, Any] | list[Any] | None:
    redis = _get_redis()
    if redis is not None:
        try:
            raw = redis.get(key)
            if raw:
                record_cache_access(layer="response", hit=True)
                return json.loads(raw)
        except Exception:
            logger.exception("Redis get failed for %s", key)
            return None

    raw = _memory.get(key)
    if raw is None:
        return None
    record_cache_access(layer="response", hit=True)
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

    _memory.set(key, raw, ttl=ttl)


def invalidate_finance_response_cache() -> None:
    redis = _get_redis()
    if redis is not None:
        try:
            for key in redis.scan_iter(match="finance:*"):
                redis.delete(key)
        except Exception:
            logger.exception("Redis invalidate failed")
    _memory.clear()


def with_finance_cache(
    *,
    section: str,
    params_hash: str,
    refresh_token: str,
    builder: Callable[[], dict[str, Any]],
    ttl: int = DEFAULT_TTL_SECONDS,
) -> dict[str, Any]:
    key = response_cache_key(section, params_hash, refresh_token)
    cached = get_cached_json(key)
    if cached is not None:
        if isinstance(cached, dict):
            return {**cached, "cached": True}
        return cached

    record_cache_access(layer="response", hit=False)
    result = builder()
    if isinstance(result, dict) and not result.get("error") and not result.get("empty"):
        set_cached_json(key, result, ttl=ttl)
    return result
