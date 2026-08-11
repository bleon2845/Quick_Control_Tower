"""Request timing middleware — X-Response-Time header + structured logs.

Pure ASGI (not BaseHTTPMiddleware) to avoid emptying request bodies.
"""

from __future__ import annotations

import logging
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("qct.api.timing")


class TimingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = time.perf_counter()
        status_code = 0
        path = scope.get("path") or ""
        method = scope.get("method") or ""

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message.get("status") or 0)
                elapsed_ms = (time.perf_counter() - start) * 1000
                headers = list(message.get("headers") or [])
                headers.append((b"x-response-time", f"{elapsed_ms:.1f}ms".encode("latin-1")))
                message = {**message, "headers": headers}
                if path.startswith("/api/kpi"):
                    logger.info(
                        "kpi_request method=%s path=%s status=%s duration_ms=%.1f",
                        method,
                        path,
                        status_code,
                        elapsed_ms,
                    )
            await send(message)

        await self.app(scope, receive, send_wrapper)
