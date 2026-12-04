"""Relaciones que YMS exige en runtime (sin DDL)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import require_relations

YMS: tuple[str, ...] = (
    "yms.site",
    "yms.dock",
    "yms.operating_window",
    "yms.site_closure",
    "yms.config_change_log",
    "yms.reason_code",
    "yms.client",
    "yms.client_contact",
    "yms.appointment",
    "yms.appointment_reference",
    "yms.appointment_status_log",
    "yms.appointment_schedule_change",
    "yms.appointment_number_counter",
)

ALL_YMS_REQUIREMENT_GROUPS: tuple[tuple[str, ...], ...] = (YMS,)


def require_yms_relations(engine: Engine, relations: Sequence[str] | None = None) -> None:
    """Atajo tipado: delega en ``qct.core.db.schema_guard.require_relations``."""
    require_relations(engine, relations if relations is not None else YMS)
