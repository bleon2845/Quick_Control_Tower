"""Escritura de configuración de sitio YMS."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.application.dto import DockRow, SiteClosureRow, SiteRow
from qct.modules.yms.domain.config_impact import ActiveAppointmentImpact
from qct.modules.yms.domain.dock import DockDirection, DockKind
from qct.modules.yms.domain.errors import (
    ClosureAlreadyExists,
    ClosureNotFound,
    ConfigVersionConflict,
    DockCodeExists,
    DockNotFound,
    SiteNotFound,
)
from qct.modules.yms.domain.operating_window import OperatingWindow
from qct.modules.yms.domain.site import SiteMode

_LOCK_SITE = text(
    """
    SELECT id, code, name, timezone, mode,
           late_tolerance_minutes, no_show_after_minutes,
              min_appointment_minutes, duration_step_minutes, is_active, updated_at
    FROM yms.site
    WHERE id = :site_id AND deleted_at IS NULL
    FOR UPDATE
    """
)

_TOUCH_SITE = text(
    """
    UPDATE yms.site
    SET updated_at = now(), updated_by = :actor_ref
    WHERE id = :site_id AND deleted_at IS NULL
    RETURNING id, code, name, timezone, mode,
              late_tolerance_minutes, no_show_after_minutes,
              min_appointment_minutes, duration_step_minutes, is_active, updated_at
    """
)

_UPDATE_TOLERANCES = text(
    """
    UPDATE yms.site
    SET late_tolerance_minutes = :late_tolerance_minutes,
        no_show_after_minutes = :no_show_after_minutes,
        min_appointment_minutes = :min_appointment_minutes,
        duration_step_minutes = :duration_step_minutes,
        updated_at = now(),
        updated_by = :actor_ref
    WHERE id = :site_id AND deleted_at IS NULL
    RETURNING id, code, name, timezone, mode,
              late_tolerance_minutes, no_show_after_minutes,
              min_appointment_minutes, duration_step_minutes, is_active, updated_at
    """
)

_DELETE_WINDOWS = text(
    "DELETE FROM yms.operating_window WHERE site_id = :site_id"
)

_INSERT_WINDOW = text(
    """
    INSERT INTO yms.operating_window (site_id, weekday, opens_at, closes_at, updated_at, updated_by)
    VALUES (:site_id, :weekday, :opens_at, :closes_at, now(), :actor_ref)
    """
)

_INSERT_CLOSURE = text(
    """
    INSERT INTO yms.site_closure (site_id, closed_on, reason, source, created_by)
    VALUES (:site_id, :closed_on, :reason, :source, :actor_ref)
    RETURNING id, site_id, closed_on, reason, source, created_at, created_by
    """
)

_DELETE_CLOSURE = text(
    """
    DELETE FROM yms.site_closure
    WHERE id = :closure_id AND site_id = :site_id
    RETURNING id, site_id, closed_on, reason, source, created_at, created_by
    """
)

_INSERT_DOCK = text(
    """
    INSERT INTO yms.dock (
        site_id, code, name, direction, kind, sort_order, is_active, updated_by
    ) VALUES (
        :site_id, :code, :name, :direction, :kind, :sort_order, TRUE, :actor_ref
    )
    RETURNING id, site_id, code, name, direction, is_active, out_of_service_note,
              sort_order, kind, updated_at
    """
)

_UPDATE_DOCK = text(
    """
    UPDATE yms.dock
    SET name = :name,
        kind = :kind,
        direction = :direction,
        sort_order = :sort_order,
        is_active = :is_active,
        out_of_service_note = :out_of_service_note,
        updated_at = now(),
        updated_by = :actor_ref
    WHERE id = :dock_id AND site_id = :site_id
    RETURNING id, site_id, code, name, direction, is_active, out_of_service_note,
              sort_order, kind, updated_at
    """
)

_LOG = text(
    """
    INSERT INTO yms.config_change_log (
        site_id, section, previous_value, new_value, occurred_at, actor_ref
    ) VALUES (
        :site_id, :section, CAST(:previous_value AS jsonb), CAST(:new_value AS jsonb),
        :occurred_at, :actor_ref
    )
    """
)

_FUTURE_ACTIVE = text(
    """
    SELECT number, start_at, end_at, suggested_dock_id
    FROM yms.appointment
    WHERE site_id = :site_id
      AND deleted_at IS NULL
      AND status IN ('requested', 'confirmed')
      AND end_at > :now
    ORDER BY start_at, number
    """
)


class SqlSiteSettingsRepository:
    def __init__(self, uow: SqlUnitOfWork) -> None:
        self._uow = uow

    def lock_site(self, site_id: int) -> SiteRow:
        row = self._uow.connection.execute(_LOCK_SITE, {"site_id": site_id}).first()
        if row is None:
            raise SiteNotFound(f"site {site_id} not found")
        return self._site_row(row)

    def assert_site_version(
        self, site_id: int, expected_updated_at: datetime
    ) -> SiteRow:
        site = self.lock_site(site_id)
        if site.updated_at is None:
            raise ConfigVersionConflict()
        current = site.updated_at.astimezone(timezone.utc)
        expected = expected_updated_at.astimezone(timezone.utc)
        # Compare at millisecond precision (JSON/ISO round-trips).
        if abs((current - expected).total_seconds()) > 0.001:
            raise ConfigVersionConflict()
        return site

    def replace_operating_windows(
        self,
        site_id: int,
        windows: tuple[OperatingWindow, ...],
        *,
        actor_ref: str,
    ) -> None:
        self._uow.connection.execute(_DELETE_WINDOWS, {"site_id": site_id})
        for window in windows:
            self._uow.connection.execute(
                _INSERT_WINDOW,
                {
                    "site_id": site_id,
                    "weekday": window.weekday,
                    "opens_at": window.opens_at,
                    "closes_at": window.closes_at,
                    "actor_ref": actor_ref,
                },
            )

    def update_tolerances(
        self,
        site_id: int,
        *,
        late_tolerance_minutes: int,
        no_show_after_minutes: int,
        min_appointment_minutes: int,
        duration_step_minutes: int,
        actor_ref: str,
    ) -> SiteRow:
        row = self._uow.connection.execute(
            _UPDATE_TOLERANCES,
            {
                "site_id": site_id,
                "late_tolerance_minutes": late_tolerance_minutes,
                "no_show_after_minutes": no_show_after_minutes,
                "min_appointment_minutes": min_appointment_minutes,
                "duration_step_minutes": duration_step_minutes,
                "actor_ref": actor_ref,
            },
        ).first()
        if row is None:
            raise SiteNotFound(f"site {site_id} not found")
        return self._site_row(row)

    def add_closure(
        self,
        site_id: int,
        *,
        closed_on: date,
        reason: str,
        source: str,
        actor_ref: str,
    ) -> SiteClosureRow:
        try:
            row = self._uow.connection.execute(
                _INSERT_CLOSURE,
                {
                    "site_id": site_id,
                    "closed_on": closed_on,
                    "reason": reason,
                    "source": source,
                    "actor_ref": actor_ref,
                },
            ).one()
        except IntegrityError as exc:
            raise ClosureAlreadyExists(
                f"closure already exists on {closed_on.isoformat()}"
            ) from exc
        return self._closure_row(row)

    def remove_closure(self, site_id: int, closure_id: int) -> SiteClosureRow:
        row = self._uow.connection.execute(
            _DELETE_CLOSURE, {"site_id": site_id, "closure_id": closure_id}
        ).first()
        if row is None:
            raise ClosureNotFound(f"closure {closure_id} not found")
        return self._closure_row(row)

    def add_closures_bulk(
        self,
        site_id: int,
        items: tuple[tuple[date, str], ...],
        *,
        source: str,
        actor_ref: str,
    ) -> int:
        inserted = 0
        for closed_on, reason in items:
            try:
                self._uow.connection.execute(
                    _INSERT_CLOSURE,
                    {
                        "site_id": site_id,
                        "closed_on": closed_on,
                        "reason": reason,
                        "source": source,
                        "actor_ref": actor_ref,
                    },
                )
                inserted += 1
            except IntegrityError:
                continue
        return inserted

    def create_dock(
        self,
        site_id: int,
        *,
        code: str,
        name: str,
        kind: DockKind,
        direction: DockDirection,
        sort_order: int,
        actor_ref: str,
    ) -> DockRow:
        try:
            row = self._uow.connection.execute(
                _INSERT_DOCK,
                {
                    "site_id": site_id,
                    "code": code,
                    "name": name,
                    "kind": kind.value,
                    "direction": direction.value,
                    "sort_order": sort_order,
                    "actor_ref": actor_ref,
                },
            ).one()
        except IntegrityError as exc:
            raise DockCodeExists(f"dock code {code!r} already exists") from exc
        return self._dock_row(row)

    def update_dock(
        self,
        site_id: int,
        dock_id: int,
        *,
        name: str,
        kind: DockKind,
        direction: DockDirection,
        sort_order: int,
        is_active: bool,
        out_of_service_note: str | None,
        actor_ref: str,
    ) -> DockRow:
        row = self._uow.connection.execute(
            _UPDATE_DOCK,
            {
                "site_id": site_id,
                "dock_id": dock_id,
                "name": name,
                "kind": kind.value,
                "direction": direction.value,
                "sort_order": sort_order,
                "is_active": is_active,
                "out_of_service_note": out_of_service_note,
                "actor_ref": actor_ref,
            },
        ).first()
        if row is None:
            raise DockNotFound(f"dock {dock_id} not found for site {site_id}")
        return self._dock_row(row)

    def touch_site(self, site_id: int, *, actor_ref: str) -> SiteRow:
        row = self._uow.connection.execute(
            _TOUCH_SITE, {"site_id": site_id, "actor_ref": actor_ref}
        ).first()
        if row is None:
            raise SiteNotFound(f"site {site_id} not found")
        return self._site_row(row)

    def log_change(
        self,
        site_id: int,
        *,
        section: str,
        previous_value: dict,
        new_value: dict,
        actor_ref: str,
        occurred_at: datetime,
    ) -> None:
        self._uow.connection.execute(
            _LOG,
            {
                "site_id": site_id,
                "section": section,
                "previous_value": json.dumps(previous_value),
                "new_value": json.dumps(new_value),
                "actor_ref": actor_ref,
                "occurred_at": occurred_at.astimezone(timezone.utc),
            },
        )

    def future_active_appointments(
        self, site_id: int, *, now: datetime
    ) -> tuple[ActiveAppointmentImpact, ...]:
        rows = self._uow.connection.execute(
            _FUTURE_ACTIVE,
            {"site_id": site_id, "now": now.astimezone(timezone.utc)},
        ).all()
        return tuple(
            ActiveAppointmentImpact(
                number=str(row.number),
                start_utc=row.start_at.astimezone(timezone.utc),
                end_utc=row.end_at.astimezone(timezone.utc),
                suggested_dock_id=row.suggested_dock_id,
            )
            for row in rows
        )

    @staticmethod
    def _site_row(row: object) -> SiteRow:
        return SiteRow(
            id=int(row.id),
            code=str(row.code),
            name=str(row.name),
            timezone=str(row.timezone),
            mode=SiteMode(row.mode),
            late_tolerance_minutes=int(row.late_tolerance_minutes),
            no_show_after_minutes=int(row.no_show_after_minutes),
            min_appointment_minutes=int(row.min_appointment_minutes),
            duration_step_minutes=int(row.duration_step_minutes),
            is_active=bool(row.is_active),
            updated_at=row.updated_at,
        )

    @staticmethod
    def _closure_row(row: object) -> SiteClosureRow:
        return SiteClosureRow(
            id=int(row.id),
            site_id=int(row.site_id),
            closed_on=row.closed_on,
            reason=str(row.reason),
            source=str(row.source),
            created_at=row.created_at,
            created_by=row.created_by,
        )

    @staticmethod
    def _dock_row(row: object) -> DockRow:
        return DockRow(
            id=int(row.id),
            site_id=int(row.site_id),
            code=str(row.code),
            name=str(row.name),
            direction=DockDirection(row.direction),
            is_active=bool(row.is_active),
            out_of_service_note=row.out_of_service_note,
            sort_order=int(row.sort_order),
            kind=DockKind(row.kind),
            updated_at=row.updated_at,
        )
