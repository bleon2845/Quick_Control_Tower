"""Agenda de muelles de un sitio para un día local."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.dto import (
    DockBoardDockView,
    DockBoardResult,
)
from qct.modules.yms.application.ports import AppointmentReadModel, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, redact_board_for_client
from qct.modules.yms.domain.board_kpis import BoardAppointmentKpiInput, board_kpis
from qct.modules.yms.domain.dock import Dock, DockDirection, DockKind
from qct.modules.yms.domain.dock_live import DockAppointmentSnapshot, dock_live_status
from qct.modules.yms.domain.errors import SiteNotFound
from qct.modules.yms.domain.operating_window import OperatingWindow, day_operating_bounds
from qct.modules.yms.domain.site_closure import SiteClosure
from qct.modules.yms.domain.site_time import local_day_bounds
from qct.modules.yms.domain.status import AppointmentStatus
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class GetDockBoard:
    site_id: int
    day: date
    scope: ClientScope
    now: datetime


class GetDockBoardHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        catalog: CatalogReadModel,
        appointments: AppointmentReadModel,
    ) -> None:
        self._uow = uow
        self._catalog = catalog
        self._appointments = appointments

    def __call__(self, query: GetDockBoard) -> DockBoardResult:
        now = query.now.astimezone(timezone.utc)
        with self._uow:
            site = self._catalog.site_by_id(query.site_id)
            if site is None:
                raise SiteNotFound(f"site {query.site_id} not found")

            tz = ZoneInfo(site.timezone)
            day_start, day_end = local_day_bounds(query.day, tz)
            is_today = query.day == now.astimezone(tz).date()
            windows = tuple(
                OperatingWindow(row.weekday, row.opens_at, row.closes_at)
                for row in self._catalog.operating_windows(site.id)
            )
            closure_rows = self._catalog.closures(site.id, query.day, query.day)
            closures = tuple(
                SiteClosure(closed_on=row.closed_on, reason=row.reason)
                for row in closure_rows
            )
            closure_reason = next(
                (row.reason for row in closure_rows if row.closed_on == query.day),
                None,
            )
            window_start_utc, window_end_utc = day_operating_bounds(
                query.day, windows, tz, closures
            )
            client_id = query.scope.client_id if query.scope.is_client else None
            rows = self._appointments.board(
                query.site_id, day_start, day_end, client_id
            )
            live_rows = self._appointments.live_on_site(query.site_id, now)
            dock_rows = self._catalog.docks(query.site_id)

            live_snapshots = tuple(
                DockAppointmentSnapshot(
                    number=row.number,
                    status=row.status,
                    start_utc=row.start_at,
                    end_utc=row.end_at,
                    suggested_dock_id=row.suggested_dock_id,
                    dock_id=row.dock_id,
                    docked_at=row.docked_at,
                )
                for row in live_rows
            )

            live_by_number = {row.number: row for row in live_rows}

            docks: list[DockBoardDockView] = []
            for dock_row in dock_rows:
                kind = DockKind(dock_row.kind)
                dock = Dock(
                    id=dock_row.id,
                    site_id=dock_row.site_id,
                    code=dock_row.code,
                    name=dock_row.name,
                    direction=DockDirection(dock_row.direction),
                    is_active=dock_row.is_active,
                    out_of_service_note=dock_row.out_of_service_note,
                    kind=kind,
                )
                live = dock_live_status(dock, live_snapshots, now)
                dock_appts = tuple(
                    row
                    for row in rows
                    if (row.dock_id if row.dock_id is not None else row.suggested_dock_id)
                    == dock.id
                )
                current_appointment = None
                if live.current_number is not None:
                    current_appointment = live_by_number.get(live.current_number)
                if current_appointment is None:
                    current_appointment = next(
                        (
                            row
                            for row in live_rows
                            if row.status is AppointmentStatus.AT_DOCK
                            and row.dock_id == dock.id
                        ),
                        None,
                    )
                docks.append(
                    DockBoardDockView(
                        id=dock.id,
                        code=dock.code,
                        name=dock.name,
                        direction=dock.direction,
                        is_active=dock.is_active,
                        out_of_service_note=dock.out_of_service_note,
                        live_state=live.state,
                        current_number=live.current_number,
                        next_number=live.next_number,
                        minutes_in_operation=live.minutes_in_operation,
                        appointments=dock_appts,
                        kind=kind,
                        current_appointment=current_appointment,
                    )
                )

            docks.sort(key=lambda item: item.kind is DockKind.RAMP)

            request_lane = tuple(
                row
                for row in rows
                if row.status is AppointmentStatus.REQUESTED
                and row.suggested_dock_id is None
                and row.dock_id is None
            )
            day_kpis = board_kpis(
                tuple(
                    BoardAppointmentKpiInput(
                        status=row.status,
                        end_utc=row.end_at,
                        arrived_late=row.arrived_late,
                    )
                    for row in rows
                ),
                now,
            )
            overtime_source = live_rows
            if query.scope.is_client:
                overtime_source = tuple(
                    row
                    for row in live_rows
                    if row.client_id == query.scope.client_id
                )
            over_time = sum(
                1
                for row in overtime_source
                if row.status is AppointmentStatus.AT_DOCK and now > row.end_at
            )
            if is_today:
                physical_source = overtime_source
                at_dock_now = len(
                    {
                        row.dock_id
                        for row in physical_source
                        if row.status is AppointmentStatus.AT_DOCK
                        and row.dock_id is not None
                    }
                )
                kpis = replace(
                    day_kpis,
                    at_dock_now=at_dock_now,
                    over_time_count=over_time,
                )
            else:
                kpis = replace(day_kpis, over_time_count=over_time)
            result = DockBoardResult(
                site_id=site.id,
                site_timezone=site.timezone,
                site_late_tolerance_minutes=site.late_tolerance_minutes,
                site_no_show_after_minutes=site.no_show_after_minutes,
                day=query.day,
                is_today=is_today,
                window_start_utc=window_start_utc,
                window_end_utc=window_end_utc,
                docks=tuple(docks),
                request_lane=request_lane,
                appointments=rows,
                kpis=kpis,
                closure_reason=closure_reason,
            )
            if query.scope.hide_docks:
                return redact_board_for_client(result)
            return result
