"""Casos de uso YMS con handlers reales (solo test-db)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.application.commands.create_confirmed_appointment import (
    CreateConfirmedAppointment,
    CreateConfirmedAppointmentHandler,
)
from qct.modules.yms.application.commands.request_appointment import (
    RequestAppointment,
    RequestAppointmentHandler,
)
from qct.modules.yms.application.queries.get_dock_board import GetDockBoard, GetDockBoardHandler
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.domain.errors import DockNotAvailable
from qct.modules.yms.domain.status import AppointmentStatus
from qct.modules.yms.infrastructure.read_models.appointment_read_model import (
    SqlAppointmentReadModel,
)
from qct.modules.yms.infrastructure.read_models.catalog_read_model import SqlCatalogReadModel
from qct.modules.yms.infrastructure.repositories.appointment_repository import (
    SqlAppointmentRepository,
)
from tests.integration.db import execute_sql_file
from tests.unit.yms.fakes import sample_client

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"
pytestmark = pytest.mark.integration

_AT = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)
_NOW = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)


def _apply(engine: Engine, names: tuple[str, ...]) -> None:
    for name in names:
        execute_sql_file(engine, _SCRIPTS / name)


def _bootstrap(engine: Engine) -> tuple[int, int, int, int]:
    _apply(
        engine,
        (
            "042_app_auth.sql",
            "071_app_user_features.sql",
            "133_yms_schema.sql",
            "134_yms_feature_catalog.sql",
            "135_yms_dock_kind_and_closures.sql",
            "137_yms_configure_href.sql",
            "138_yms_config_audit.sql",
        ),
    )
    with engine.begin() as conn:
        site_id = conn.execute(
            text(
                """
                INSERT INTO yms.site (code, name, mode)
                VALUES ('MIA-FF', 'Miami Fulfillment', 'mintsoft_wms')
                RETURNING id
                """
            )
        ).scalar_one()
        dock_id = conn.execute(
            text(
                """
                INSERT INTO yms.dock (site_id, code, name, direction, sort_order)
                VALUES (:site_id, 'D-01', 'Dock 1', 'inbound', 1)
                RETURNING id
                """
            ),
            {"site_id": site_id},
        ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO yms.operating_window (site_id, weekday, opens_at, closes_at)
                VALUES (:site_id, 3, :opens, :closes)
                """
            ),
            {"site_id": site_id, "opens": time(6, 0), "closes": time(18, 0)},
        )
        client_a = conn.execute(
            text(
                "INSERT INTO yms.client (shortname, name) VALUES ('LANDERS', 'Landers') RETURNING id"
            )
        ).scalar_one()
        client_b = conn.execute(
            text(
                "INSERT INTO yms.client (shortname, name) VALUES ('INCAMETAL', 'Incametal') RETURNING id"
            )
        ).scalar_one()
    return int(site_id), int(dock_id), int(client_a), int(client_b)


def test_handlers_request_confirm_and_client_board(fresh_db: Engine) -> None:
    site_id, dock_id, client_a, client_b = _bootstrap(fresh_db)
    company_scope = ClientScope(False, None, None)

    uow = SqlUnitOfWork(engine=fresh_db)
    request_handler = RequestAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )
    req = request_handler(
        RequestAppointment(
            site_id=site_id,
            client_id=client_a,
            start_at=_AT + timedelta(hours=2),
            duration_minutes=60,
            references=(),
            notify_emails=("a@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            expected_pallets=None,
            expected_cartons=None,
            actor_user_id=1,
            scope=company_scope,
            now=_NOW,
        )
    )
    assert req.status is AppointmentStatus.REQUESTED

    uow2 = SqlUnitOfWork(engine=fresh_db)
    confirm_handler = CreateConfirmedAppointmentHandler(
        uow2, SqlAppointmentRepository(uow2), SqlCatalogReadModel(uow2)
    )
    confirmed = confirm_handler(
        CreateConfirmedAppointment(
            site_id=site_id,
            client_id=client_b,
            start_at=_AT,
            duration_minutes=60,
            suggested_dock_id=dock_id,
            references=(),
            notify_emails=(),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            expected_pallets=None,
            expected_cartons=None,
            actor_user_id=2,
            scope=company_scope,
            now=_NOW,
        )
    )
    assert confirmed.status is AppointmentStatus.CONFIRMED
    assert confirmed.suggested_dock_id == dock_id

    uow3 = SqlUnitOfWork(engine=fresh_db)
    board_handler = GetDockBoardHandler(
        uow3, SqlCatalogReadModel(uow3), SqlAppointmentReadModel(uow3)
    )
    client_scope = ClientScope(
        True,
        client_a,
        sample_client(client_id=client_a, shortname="LANDERS"),
    )
    board = board_handler(
        GetDockBoard(
            site_id=site_id,
            day=date(2026, 12, 3),
            scope=client_scope,
            now=_NOW,
        )
    )
    numbers = {row.number for row in board.appointments}
    assert req.number in numbers
    assert confirmed.number not in numbers
    assert board.docks == ()
    assert all(row.suggested_dock_id is None and row.dock_id is None for row in board.appointments)


def test_live_overtime_independent_of_board_day(fresh_db: Engine) -> None:
    site_id, dock_id, client_a, _ = _bootstrap(fresh_db)
    yesterday = datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc)
    with fresh_db.begin() as conn:
        appt_id = conn.execute(
            text(
                """
                INSERT INTO yms.appointment (
                    number, site_id, client_id, direction, status,
                    start_at, end_at, suggested_dock_id, dock_id,
                    source, version, last_event_at, docked_at
                ) VALUES (
                    'APT-26-00091', :site_id, :client_id, 'inbound', 'at_dock',
                    :start_at, :end_at, :dock_id, :dock_id,
                    'manual', 1, :start_at, :start_at
                )
                RETURNING id
                """
            ),
            {
                "site_id": site_id,
                "client_id": client_a,
                "dock_id": dock_id,
                "start_at": yesterday,
                "end_at": yesterday + timedelta(hours=1),
            },
        ).scalar_one()
        del appt_id

    now = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)
    uow = SqlUnitOfWork(engine=fresh_db)
    handler = GetDockBoardHandler(
        uow, SqlCatalogReadModel(uow), SqlAppointmentReadModel(uow)
    )
    today_board = handler(
        GetDockBoard(
            site_id=site_id,
            day=date(2026, 12, 3),
            scope=ClientScope(False, None, None),
            now=now,
        )
    )
    assert today_board.is_today is True
    assert today_board.docks[0].live_state.value == "over_time"
    assert today_board.kpis.over_time_count == 1

    tomorrow_board = handler(
        GetDockBoard(
            site_id=site_id,
            day=date(2026, 12, 4),
            scope=ClientScope(False, None, None),
            now=now,
        )
    )
    assert tomorrow_board.is_today is False
    assert tomorrow_board.docks[0].live_state.value == "over_time"
    assert tomorrow_board.kpis.over_time_count == 1


def test_live_on_site_upcoming_confirmed_sets_next_number(fresh_db: Engine) -> None:
    site_id, dock_id, client_a, _ = _bootstrap(fresh_db)
    now = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
    start = now + timedelta(hours=3)
    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO yms.appointment (
                    number, site_id, client_id, direction, status,
                    start_at, end_at, suggested_dock_id,
                    source, version, last_event_at
                ) VALUES (
                    'APT-26-00100', :site_id, :client_id, 'inbound', 'confirmed',
                    :start_at, :end_at, :dock_id,
                    'manual', 1, :start_at
                )
                """
            ),
            {
                "site_id": site_id,
                "client_id": client_a,
                "dock_id": dock_id,
                "start_at": start,
                "end_at": start + timedelta(hours=1),
            },
        )

    uow = SqlUnitOfWork(engine=fresh_db)
    with uow:
        live = SqlAppointmentReadModel(uow).live_on_site(site_id, now)
    assert any(row.number == "APT-26-00100" for row in live)

    uow_board = SqlUnitOfWork(engine=fresh_db)
    board = GetDockBoardHandler(
        uow_board, SqlCatalogReadModel(uow_board), SqlAppointmentReadModel(uow_board)
    )(
        GetDockBoard(
            site_id=site_id,
            day=date(2026, 12, 3),
            scope=ClientScope(False, None, None),
            now=now,
        )
    )
    assert board.docks[0].live_state.value == "free"
    assert board.docks[0].next_number == "APT-26-00100"


def test_concurrent_create_confirmed_one_wins(fresh_db: Engine) -> None:
    site_id, dock_id, client_a, _ = _bootstrap(fresh_db)
    url = fresh_db.url
    engine_a = create_engine(url, poolclass=NullPool)
    engine_b = create_engine(url, poolclass=NullPool)
    errors: list[BaseException] = []
    results: list[str] = []

    def _run(engine: Engine) -> None:
        try:
            uow = SqlUnitOfWork(engine=engine)
            handler = CreateConfirmedAppointmentHandler(
                uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
            )
            out = handler(
                CreateConfirmedAppointment(
                    site_id=site_id,
                    client_id=client_a,
                    start_at=_AT,
                    duration_minutes=60,
                    suggested_dock_id=dock_id,
                    references=(),
                    notify_emails=(),
                    notes=None,
                    carrier=None,
                    vehicle_type=None,
                    container_or_trailer=None,
                    plate=None,
                    driver_name=None,
                    driver_phone=None,
                    expected_pallets=None,
                    expected_cartons=None,
                    actor_user_id=9,
                    scope=ClientScope(False, None, None),
                    now=_NOW,
                )
            )
            results.append(out.number)
        except BaseException as exc:  # noqa: BLE001 — capturar para el otro hilo
            errors.append(exc)

    import threading

    t1 = threading.Thread(target=_run, args=(engine_a,))
    t2 = threading.Thread(target=_run, args=(engine_b,))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)
    engine_a.dispose()
    engine_b.dispose()

    assert len(results) == 1
    assert any(isinstance(exc, DockNotAvailable) for exc in errors)


def test_site_settings_weekly_hours_and_audit(fresh_db: Engine) -> None:
    from qct.modules.yms.application.commands.update_weekly_hours import (
        UpdateWeeklyHours,
        UpdateWeeklyHoursHandler,
    )
    from qct.modules.yms.application.queries.get_site_settings import (
        GetSiteSettings,
        GetSiteSettingsHandler,
    )
    from qct.modules.yms.domain.weekly_hours import WeekdayHoursDraft
    from qct.modules.yms.infrastructure.repositories.site_settings_repository import (
        SqlSiteSettingsRepository,
    )

    site_id, _dock_id, _client_a, _client_b = _bootstrap(fresh_db)
    with fresh_db.begin() as conn:
        updated_at = conn.execute(
            text("SELECT updated_at FROM yms.site WHERE id = :id"),
            {"id": site_id},
        ).scalar_one()
        # _bootstrap already seeds weekday 3; replace the week for the settings flow.
        conn.execute(
            text("DELETE FROM yms.operating_window WHERE site_id = :site_id"),
            {"site_id": site_id},
        )
        conn.execute(
            text(
                """
                INSERT INTO yms.operating_window (site_id, weekday, opens_at, closes_at)
                VALUES
                  (:site_id, 0, '08:00', '15:00'),
                  (:site_id, 1, '08:00', '15:00'),
                  (:site_id, 2, '08:00', '15:00'),
                  (:site_id, 3, '08:00', '15:00'),
                  (:site_id, 4, '08:00', '15:00')
                """
            ),
            {"site_id": site_id},
        )

    uow = SqlUnitOfWork(engine=fresh_db)
    settings = SqlSiteSettingsRepository(uow)
    catalog = SqlCatalogReadModel(uow)
    drafts = tuple(
        WeekdayHoursDraft(
            weekday=day,
            is_working=day < 5,
            opens_at=time(9, 0) if day < 5 else None,
            closes_at=time(14, 0) if day < 5 else None,
        )
        for day in range(7)
    )
    new_updated = UpdateWeeklyHoursHandler(uow, catalog, settings)(
        UpdateWeeklyHours(
            site_id=site_id,
            drafts=drafts,
            expected_updated_at=updated_at,
            confirm=False,
            actor_user_id=42,
            scope=ClientScope(False, None, None),
            now=_NOW,
        )
    )
    loaded = GetSiteSettingsHandler(uow, catalog)(
        GetSiteSettings(
            site_id=site_id,
            scope=ClientScope(False, None, None),
            now=_NOW,
        )
    )
    assert loaded.site.updated_at == new_updated
    assert {(w.weekday, w.opens_at, w.closes_at) for w in loaded.windows} == {
        (day, time(9, 0), time(14, 0)) for day in range(5)
    }
    assert loaded.last_changes["weekly_hours"] is not None
    assert loaded.last_changes["weekly_hours"].actor_ref == "42"

    with fresh_db.connect() as conn:
        n = conn.execute(
            text("SELECT count(*) FROM yms.config_change_log WHERE site_id = :id"),
            {"id": site_id},
        ).scalar_one()
        assert n == 1
