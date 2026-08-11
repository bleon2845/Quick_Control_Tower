"""QCT-2026-05: upload size limits reject oversized bodies."""

from __future__ import annotations

from io import BytesIO

import pytest
from fastapi import FastAPI, File, Request, UploadFile
from fastapi.testclient import TestClient
from starlette.datastructures import Headers, UploadFile as StarletteUploadFile

from api.app.middleware.max_body_size import MaxBodySizeMiddleware
from api.app.uploads import DEFAULT_MAX_UPLOAD_BYTES, max_upload_bytes_from_mb, read_upload_limited


@pytest.mark.asyncio
async def test_read_upload_limited_accepts_small_file() -> None:
    data = b"hello-world"
    upload = StarletteUploadFile(file=BytesIO(data), filename="t.csv")
    out = await read_upload_limited(upload, max_bytes=1024)
    assert out == data


@pytest.mark.asyncio
async def test_read_upload_limited_rejects_over_max() -> None:
    data = b"x" * 2048
    upload = StarletteUploadFile(file=BytesIO(data), filename="big.bin")
    with pytest.raises(Exception) as exc:
        await read_upload_limited(upload, max_bytes=1024)
    assert getattr(exc.value, "status_code", None) == 413


@pytest.mark.asyncio
async def test_read_upload_limited_rejects_content_length() -> None:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": "/upload",
        "raw_path": b"/upload",
        "root_path": "",
        "scheme": "http",
        "query_string": b"",
        "headers": [(b"content-length", b"999999")],
        "client": ("127.0.0.1", 12345),
        "server": ("test", 80),
    }
    request = Request(scope)
    upload = StarletteUploadFile(file=BytesIO(b"x"), filename="t.bin")
    with pytest.raises(Exception) as exc:
        await read_upload_limited(upload, max_bytes=100, request=request)
    assert getattr(exc.value, "status_code", None) == 413


def test_max_body_middleware_rejects_large_content_length() -> None:
    app = FastAPI()
    app.add_middleware(MaxBodySizeMiddleware, max_body_bytes=1024)

    @app.post("/echo")
    async def echo(file: UploadFile = File(...)) -> dict[str, int]:
        body = await file.read()
        return {"n": len(body)}

    client = TestClient(app)
    # Content-Length alone triggers middleware before the route runs.
    res = client.post(
        "/echo",
        content=b"x" * 10,
        headers={"content-length": "5000", "content-type": "application/octet-stream"},
    )
    assert res.status_code == 413


def test_max_body_middleware_preserves_json_body() -> None:
    """Regression: BaseHTTPMiddleware emptied JSON bodies (login Field required)."""
    app = FastAPI()
    app.add_middleware(MaxBodySizeMiddleware, max_body_bytes=1024)

    @app.post("/login")
    async def login(payload: dict[str, str]) -> dict[str, str]:
        return {"email": payload["email"], "password": payload["password"]}

    client = TestClient(app)
    res = client.post("/login", json={"email": "a@b.co", "password": "secret"})
    assert res.status_code == 200
    assert res.json() == {"email": "a@b.co", "password": "secret"}


def test_max_upload_bytes_from_mb_clamped() -> None:
    assert max_upload_bytes_from_mb(25) == DEFAULT_MAX_UPLOAD_BYTES
    assert max_upload_bytes_from_mb(0) == 1 * 1024 * 1024
    assert max_upload_bytes_from_mb(999) == 100 * 1024 * 1024
