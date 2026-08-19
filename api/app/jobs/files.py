"""Persist uploaded files for the worker (shared volume / local disk)."""

from __future__ import annotations

import re
from pathlib import Path

from services.secrets_env import get_config_value

_ROOT = Path(__file__).resolve().parents[3]
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
_UNWRITABLE = (
    "Upload directory is not writable. The job-uploads volume must be owned by "
    "UID 10001 (named volume in compose.yml). Do not bind-mount a root-owned host folder."
)


def upload_dir() -> Path:
    raw = (get_config_value("QCT_JOB_UPLOAD_DIR") or "").strip()
    path = Path(raw) if raw else _ROOT / "data" / "job-uploads"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RuntimeError(_UNWRITABLE) from exc
    return path


def safe_filename(name: str) -> str:
    base = Path(name or "").name.strip() or "upload.bin"
    cleaned = _UNSAFE.sub("_", base).strip("._") or "upload.bin"
    return cleaned[:180]


def save_upload_bytes(job_id: str, filename: str, content: bytes) -> Path:
    path = upload_dir() / f"{job_id}__{safe_filename(filename)}"
    try:
        path.write_bytes(content)
    except OSError as exc:
        raise RuntimeError(_UNWRITABLE) from exc
    return path


def delete_upload(path: str | Path | None) -> None:
    if not path:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass
