"""Estado de on-time, in-full y atraso. Sin bandas de cliente, 95 y 99."""

from __future__ import annotations

from typing import Literal, Mapping

ComplianceStatus = Literal["positive", "warning", "negative"]

DEFAULT_YELLOW_FROM = 95.0
DEFAULT_GREEN_FROM = 99.0


def _finite(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def compliance_status(
    value: object,
    *,
    yellow_from: float = DEFAULT_YELLOW_FROM,
    green_from: float = DEFAULT_GREEN_FROM,
) -> ComplianceStatus | None:
    """Vacío no es negativo. Verde desde green_from, amarillo desde yellow_from."""
    number = _finite(value)
    if number is None:
        return None
    if number >= green_from:
        return "positive"
    if number >= yellow_from:
        return "warning"
    return "negative"


def quantity_received_status(value: object) -> ComplianceStatus | None:
    """Cantidad recibida. Bandas fijas: >= 95 positivo, >= 90 aviso, por debajo negativo.

    No usa las bandas de on-time e in-full. Vacío no tiene estado.
    """
    number = _finite(value)
    if number is None:
        return None
    if number >= 95:
        return "positive"
    if number >= 90:
        return "warning"
    return "negative"


def late_status(
    late_pct: object,
    *,
    yellow_from: float = DEFAULT_YELLOW_FROM,
    green_from: float = DEFAULT_GREEN_FROM,
) -> ComplianceStatus | None:
    """El atraso se lee como 100 − late %."""
    number = _finite(late_pct)
    if number is None:
        return None
    return compliance_status(100.0 - number, yellow_from=yellow_from, green_from=green_from)


def compliance_status_fields(
    summary: Mapping[str, object],
    *,
    yellow_from: float = DEFAULT_YELLOW_FROM,
    green_from: float = DEFAULT_GREEN_FROM,
) -> dict[str, ComplianceStatus | None]:
    """Estados junto al porcentaje ya calculado. No sustituye los campos actuales."""
    return {
        "onTimeStatus": compliance_status(summary.get("on_time_pct"), yellow_from=yellow_from, green_from=green_from),
        "onTimeNetStatus": compliance_status(
            summary.get("on_time_net_pct"), yellow_from=yellow_from, green_from=green_from
        ),
        "inFullStatus": compliance_status(summary.get("in_full_pct"), yellow_from=yellow_from, green_from=green_from),
        "inFullNetStatus": compliance_status(
            summary.get("in_full_net_pct"), yellow_from=yellow_from, green_from=green_from
        ),
        "lateStatus": late_status(summary.get("late_pct"), yellow_from=yellow_from, green_from=green_from),
        "lateNetStatus": late_status(summary.get("late_net_pct"), yellow_from=yellow_from, green_from=green_from),
    }
