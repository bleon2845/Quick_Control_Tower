"""Consultas de catálogo YMS."""

from __future__ import annotations

from datetime import date

from sqlalchemy import text

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.application.dto import (
    ClientContactRow,
    ClientRow,
    DockRow,
    OperatingWindowRow,
    ReasonCodeRow,
    SiteClosureRow,
    SiteRow,
)
from qct.modules.yms.domain.dock import DockDirection, DockKind
from qct.modules.yms.domain.site import SiteMode

_SITES = text(
    """
    SELECT id, code, name, timezone, mode,
           late_tolerance_minutes, no_show_after_minutes, is_active
    FROM yms.site
    WHERE deleted_at IS NULL
      AND (:active_only = FALSE OR is_active = TRUE)
    ORDER BY code
    """
)

_DOCKS = text(
    """
    SELECT id, site_id, code, name, direction, is_active, out_of_service_note,
           sort_order, kind
    FROM yms.dock
    WHERE site_id = :site_id
    ORDER BY CASE WHEN kind = 'ramp' THEN 1 ELSE 0 END, sort_order, code
    """
)

_WINDOWS = text(
    """
    SELECT site_id, weekday, opens_at, closes_at
    FROM yms.operating_window
    WHERE site_id = :site_id
    ORDER BY weekday
    """
)

_CLOSURES = text(
    """
    SELECT site_id, closed_on, reason, source
    FROM yms.site_closure
    WHERE site_id = :site_id
      AND closed_on >= :from_day
      AND closed_on <= :to_day
    ORDER BY closed_on
    """
)

_CLIENTS = text(
    """
    SELECT id, shortname, name, mintsoft_client_id, is_active
    FROM yms.client
    WHERE deleted_at IS NULL
      AND (:active_only = FALSE OR is_active = TRUE)
    ORDER BY lower(shortname)
    """
)

_CLIENT_BY_SHORTNAME = text(
    """
    SELECT id, shortname, name, mintsoft_client_id, is_active
    FROM yms.client
    WHERE deleted_at IS NULL
      AND lower(shortname) = lower(:shortname)
    LIMIT 1
    """
)

_CONTACTS = text(
    """
    SELECT id, client_id, email, name, notify
    FROM yms.client_contact
    WHERE client_id = :client_id
    ORDER BY email
    """
)

_REASONS = text(
    """
    SELECT action, code, label_en, label_es, sort_order, is_active
    FROM yms.reason_code
    WHERE action = :action
      AND is_active = TRUE
    ORDER BY sort_order, code
    """
)


class SqlCatalogReadModel:
    def __init__(self, uow: SqlUnitOfWork) -> None:
        self._uow = uow

    def sites(self, *, active_only: bool = True) -> tuple[SiteRow, ...]:
        rows = self._uow.connection.execute(_SITES, {"active_only": active_only}).all()
        return tuple(
            SiteRow(
                id=int(row.id),
                code=str(row.code),
                name=str(row.name),
                timezone=str(row.timezone),
                mode=SiteMode(row.mode),
                late_tolerance_minutes=int(row.late_tolerance_minutes),
                no_show_after_minutes=int(row.no_show_after_minutes),
                is_active=bool(row.is_active),
            )
            for row in rows
        )

    def docks(self, site_id: int) -> tuple[DockRow, ...]:
        rows = self._uow.connection.execute(_DOCKS, {"site_id": site_id}).all()
        return tuple(
            DockRow(
                id=int(row.id),
                site_id=int(row.site_id),
                code=str(row.code),
                name=str(row.name),
                direction=DockDirection(row.direction),
                is_active=bool(row.is_active),
                out_of_service_note=row.out_of_service_note,
                sort_order=int(row.sort_order),
                kind=DockKind(row.kind),
            )
            for row in rows
        )

    def operating_windows(self, site_id: int) -> tuple[OperatingWindowRow, ...]:
        rows = self._uow.connection.execute(_WINDOWS, {"site_id": site_id}).all()
        return tuple(
            OperatingWindowRow(
                site_id=int(row.site_id),
                weekday=int(row.weekday),
                opens_at=row.opens_at,
                closes_at=row.closes_at,
            )
            for row in rows
        )

    def closures(
        self, site_id: int, from_day: date, to_day: date
    ) -> tuple[SiteClosureRow, ...]:
        rows = self._uow.connection.execute(
            _CLOSURES,
            {"site_id": site_id, "from_day": from_day, "to_day": to_day},
        ).all()
        return tuple(
            SiteClosureRow(
                site_id=int(row.site_id),
                closed_on=row.closed_on,
                reason=str(row.reason),
                source=str(row.source),
            )
            for row in rows
        )

    def clients(self, *, active_only: bool = True) -> tuple[ClientRow, ...]:
        rows = self._uow.connection.execute(_CLIENTS, {"active_only": active_only}).all()
        return tuple(self._client_row(row) for row in rows)

    def client_by_shortname(self, shortname: str) -> ClientRow | None:
        row = self._uow.connection.execute(
            _CLIENT_BY_SHORTNAME, {"shortname": shortname}
        ).first()
        return None if row is None else self._client_row(row)

    def client_contacts(self, client_id: int) -> tuple[ClientContactRow, ...]:
        rows = self._uow.connection.execute(_CONTACTS, {"client_id": client_id}).all()
        return tuple(
            ClientContactRow(
                id=int(row.id),
                client_id=int(row.client_id),
                email=str(row.email),
                name=row.name,
                notify=bool(row.notify),
            )
            for row in rows
        )

    def reason_codes(self, action: str) -> tuple[ReasonCodeRow, ...]:
        rows = self._uow.connection.execute(_REASONS, {"action": action}).all()
        return tuple(
            ReasonCodeRow(
                action=str(row.action),
                code=str(row.code),
                label_en=str(row.label_en),
                label_es=str(row.label_es),
                sort_order=int(row.sort_order),
                is_active=bool(row.is_active),
            )
            for row in rows
        )

    @staticmethod
    def _client_row(row: object) -> ClientRow:
        return ClientRow(
            id=int(row.id),
            shortname=str(row.shortname),
            name=str(row.name),
            mintsoft_client_id=row.mintsoft_client_id,
            is_active=bool(row.is_active),
        )
