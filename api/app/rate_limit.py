"""Rate limiting for authentication endpoints (QCT-2026-03).

SlowAPI's ``@limiter.limit`` wrapper can leave ``from __future__ import annotations``
as unresolved ForwardRefs (``__globals__`` of the wrapper lacks route-local names).
FastAPI then treats body models as query params → 422 \"Field required\".

``limit_auth`` evaluates type hints onto the wrapper so FastAPI sees real types.
"""

from __future__ import annotations

import functools
import inspect
import typing
from collections.abc import Callable
from typing import Any, TypeVar

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

F = TypeVar("F", bound=Callable[..., Any])


def client_ip_key(request: Request) -> str:
    """Prefer X-Forwarded-For (first hop) when behind a reverse proxy."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return get_remote_address(request)


# In-memory by default (single API worker). For multi-replica, point REDIS_URL
# and switch storage_uri to that Redis URL.
# headers_enabled=False: FastAPI endpoints return models/dicts; SlowAPI cannot
# inject X-RateLimit-* headers into those objects without breaking responses.
limiter = Limiter(
    key_func=client_ip_key,
    storage_uri="memory://",
    headers_enabled=False,
)

# Limits from QCT-2026-03 / remediation §6–§7
AUTH_LOGIN_LIMIT = "10/15minutes"
AUTH_VERIFY_LIMIT = "20/15minutes"
AUTH_FORGOT_PASSWORD_LIMIT = "5/hour"
AUTH_RESET_PASSWORD_LIMIT = "10/15minutes"
AUTH_SETUP_PASSWORD_LIMIT = "10/15minutes"
PUBLIC_QUOTE_SUBMIT_LIMIT = "20/hour"
PUBLIC_QUOTE_LOOKUP_LIMIT = "120/minute"


def limit_auth(rate: str) -> Callable[[F], F]:
    """Apply SlowAPI limit and re-attach resolved annotations for FastAPI."""

    def decorator(func: F) -> F:
        wrapped = limiter.limit(rate)(func)
        functools.update_wrapper(wrapped, func)
        try:
            hints = typing.get_type_hints(func, include_extras=True)
        except Exception:
            hints = {}
        if hints:
            wrapped.__annotations__ = hints
        try:
            sig = inspect.signature(func)
            params = [
                param.replace(annotation=hints.get(name, param.annotation))
                for name, param in sig.parameters.items()
            ]
            ret = hints.get("return", sig.return_annotation)
            wrapped.__signature__ = inspect.Signature(params, return_annotation=ret)
        except Exception:
            wrapped.__signature__ = inspect.signature(func)
        return wrapped  # type: ignore[return-value]

    return decorator
