"""GZip responses except SSE streams (gzip buffers/breaks EventSource)."""

from __future__ import annotations

from starlette.middleware.gzip import GZipMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send


def should_skip_gzip(path: str) -> bool:
    return "/stream" in path


class SelectiveGZipMiddleware:
    """GZip JSON/HTML, but never SSE (`/stream`) responses."""

    def __init__(self, app: ASGIApp, minimum_size: int = 500) -> None:
        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=minimum_size)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and should_skip_gzip(str(scope.get("path") or "")):
            await self.app(scope, receive, send)
            return
        await self.gzip(scope, receive, send)
