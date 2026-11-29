"""Umbrales de GP y participación. El dominio no lee el entorno."""

from __future__ import annotations

import os

from qct.modules.transport.domain.thresholds import (
    DEFAULT_GP_HEALTHY,
    DEFAULT_SHARE_NEUTRAL,
    DEFAULT_SHARE_POSITIVE,
)


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        number = float(raw)
    except ValueError:
        return default
    if number != number:
        return default
    return number


def gp_healthy_pct() -> float:
    return _float_env("QCT_TRANSPORT_GP_HEALTHY_PCT", DEFAULT_GP_HEALTHY)


def share_positive_pct() -> float:
    return _float_env("QCT_TRANSPORT_SHARE_POSITIVE_PCT", DEFAULT_SHARE_POSITIVE)


def share_neutral_pct() -> float:
    return _float_env("QCT_TRANSPORT_SHARE_NEUTRAL_PCT", DEFAULT_SHARE_NEUTRAL)
