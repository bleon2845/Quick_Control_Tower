"""Suma de alertas del dashboard. Cada conteo ya viene de su tabla."""

from __future__ import annotations


def alert_count(pending_review: int, missing_bdm: int, negative_income: int) -> int:
    return int(pending_review) + int(missing_bdm) + int(negative_income)
