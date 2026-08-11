"""Reject requests whose Content-Length exceeds the configured upload ceiling (QCT-2026-05).

Implemented as pure ASGI middleware — not BaseHTTPMiddleware — so JSON request
bodies (e.g. /api/auth/login) are not consumed/emptied before route handlers.
"""

from __future__ import annotations

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from api.app.uploads import DEFAULT_MAX_UPLOAD_BYTES


class MaxBodySizeMiddleware:
    """ASGI guard analogous to client_max_size (Content-Length header only)."""

    def __init__(self, app: ASGIApp, max_body_bytes: int = DEFAULT_MAX_UPLOAD_BYTES) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        raw = headers.get("content-length")
        if raw is not None:
            try:
                length = int(raw)
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content={"detail": "Invalid Content-Length header"},
                )
                await response(scope, receive, send)
                return
            if length > self.max_body_bytes:
                response = JSONResponse(
                    status_code=413,
                    content={
                        "detail": (
                            f"Payload too large (max {self.max_body_bytes // (1024 * 1024)} MB)"
                        )
                    },
                )
                await response(scope, receive, send)
                return

        await self.app(scope, receive, send)
