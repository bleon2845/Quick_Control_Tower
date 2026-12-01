"""Bounded multipart upload helpers (QCT-2026-05)."""

from __future__ import annotations

import tempfile
from typing import Final

from fastapi import HTTPException, Request, UploadFile, status

# Default 25 MiB — matches remediation guidance in the EH report.
DEFAULT_MAX_UPLOAD_BYTES: Final[int] = 25 * 1024 * 1024
_SPOOL_MAX_SIZE: Final[int] = 10 * 1024 * 1024
_READ_CHUNK: Final[int] = 1024 * 1024


def max_upload_bytes_from_mb(raw_mb: str | int | None, *, default_mb: int = 25) -> int:
    try:
        mb = int(raw_mb) if raw_mb is not None else default_mb
    except (TypeError, ValueError):
        mb = default_mb
    mb = max(1, min(mb, 100))
    return mb * 1024 * 1024


def reject_oversized_content_length(request: Request, *, max_bytes: int) -> None:
    """Fail fast when Content-Length is present and exceeds the limit."""
    raw = request.headers.get("content-length")
    if raw is None:
        return
    try:
        length = int(raw)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Content-Length header",
        ) from None
    if length > max_bytes:
        # Literal 413: Starlette renamed this constant; pinned FastAPI still
        # lacks HTTP_413_CONTENT_TOO_LARGE and the old name warns on newer ones.
        raise HTTPException(
            status_code=413,
            detail=f"Payload too large (max {max_bytes // (1024 * 1024)} MB)",
        )


async def read_upload_limited(
    upload: UploadFile,
    *,
    max_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
    request: Request | None = None,
) -> bytes:
    """
    Stream an UploadFile into a SpooledTemporaryFile and return bytes.

    Aborts with HTTP 413 as soon as the cumulative size exceeds ``max_bytes``,
    so a multi-GB body cannot fill worker RAM.
    """
    if request is not None:
        reject_oversized_content_length(request, max_bytes=max_bytes)

    total = 0
    with tempfile.SpooledTemporaryFile(max_size=_SPOOL_MAX_SIZE) as spool:
        while True:
            chunk = await upload.read(_READ_CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"File too large (max {max_bytes // (1024 * 1024)} MB)",
                )
            spool.write(chunk)
        spool.seek(0)
        return spool.read()
