"""Puerta pública de los cálculos de tarifas."""

from __future__ import annotations

from qct.modules.rates.domain.progress import progress_percent

RATES_PAYLOAD_VERSION = "progress-1"

__all__ = ["RATES_PAYLOAD_VERSION", "progress_payload", "progress_percent"]


def progress_payload(done: int, total: int, message: str | None = None) -> dict[str, int | str]:
    """Hechos, total y el porcentaje. El mensaje solo viaja cuando viene."""
    payload: dict[str, int | str] = {
        "done": done,
        "total": total,
        "pct": progress_percent(done, total),
    }
    if message:
        payload["message"] = message
    return payload
