"""Casos de uso YMS con handlers reales (solo test-db)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.application.commands.request_appointment import (
    RequestAppointment,
    RequestAppointmentHandler,
)
from qct.modules.yms.application.queries.get_dock_board import GetDockBoard, GetDockBoardHandler
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.domain.appointment import AppointmentReference, ReferenceType
from qct.modules.yms.domain.cargo import ReceivingType
from qct.modules.yms.domain.dock import Direction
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
            "139_yms_deactivate_create_confirmed.sql",
            "140_yms_site_duration_and_cargo.sql",
            "142_yms_split_approve_reject_and_driver.sql",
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
                INSERT INTO yms.dock (site_id, code, name, direction, sort_order)
                VALUES (:site_id, 'D-02', 'Dock 2', 'inbound', 2)
                """
            ),
            {"site_id": site_id},
        )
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


def test_two_requests_same_slot_get_distinct_docks(fresh_db: Engine) -> None:
    site_id, dock_id, client_a, client_b = _bootstrap(fresh_db)
    company = ClientScope(False, None, None)
    uow = SqlUnitOfWork(engine=fresh_db)
    handler = RequestAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )
    start = _AT + timedelta(hours=3)
    first = handler(
        RequestAppointment(
            site_id=site_id,
            client_id=client_a,
            start_at=start,
            duration_minutes=60,
            references=(AppointmentReference(ReferenceType.ASN, "ASN-D1"),),
            notify_emails=("a@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            receiving_type=ReceivingType.RETURN,
            material_type=None,
            quantity=None,
            direction=Direction.INBOUND,
            actor_user_id=1,
            scope=company,
            now=_NOW,
        )
    )
    second = handler(
        RequestAppointment(
            site_id=site_id,
            client_id=client_b,
            start_at=start,
            duration_minutes=60,
            references=(AppointmentReference(ReferenceType.ASN, "ASN-D2"),),
            notify_emails=("b@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            receiving_type=ReceivingType.RETURN,
            material_type=None,
            quantity=None,
            direction=Direction.INBOUND,
            actor_user_id=1,
            scope=company,
            now=_NOW,
        )
    )
    assert first.suggested_dock_id == dock_id
    assert second.suggested_dock_id is not None
    assert second.suggested_dock_id != first.suggested_dock_id
    with fresh_db.connect() as conn:
        codes = {
            row.suggested_dock_id: row.code
            for row in conn.execute(
                text(
                    """
                    SELECT a.suggested_dock_id, d.code
                    FROM yms.appointment a
                    JOIN yms.dock d ON d.id = a.suggested_dock_id
                    WHERE a.number IN (:n1, :n2)
                    """
                ),
                {"n1": first.number, "n2": second.number},
            )
        }
    assert codes[first.suggested_dock_id] == "D-01"
    assert codes[second.suggested_dock_id] == "D-02"


def test_handlers_request_and_client_board(fresh_db: Engine) -> None:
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
            references=(AppointmentReference(ReferenceType.ASN, "26000038"),),
            notify_emails=("a@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            receiving_type=ReceivingType.RETURN,
            material_type=None,
            quantity=None,
            direction=Direction.INBOUND,
            actor_user_id=1,
            scope=company_scope,
            now=_NOW,
        )
    )
    assert req.status is AppointmentStatus.REQUESTED
    assert req.suggested_dock_id == dock_id

    confirmed_number = "APT-26-00099"
    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO yms.appointment (
                    number, site_id, client_id, direction, status,
                    start_at, end_at, suggested_dock_id,
                    source, version, last_event_at
                ) VALUES (
                    :number, :site_id, :client_id, 'inbound', 'confirmed',
                    :start_at, :end_at, :dock_id,
                    'manual', 1, :start_at
                )
                """
            ),
            {
                "number": confirmed_number,
                "site_id": site_id,
                "client_id": client_b,
                "dock_id": dock_id,
                "start_at": _AT,
                "end_at": _AT + timedelta(hours=1),
            },
        )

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
    assert confirmed_number not in numbers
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

def test_approve_and_reschedule_confirmed_with_conflict(fresh_db: Engine) -> None:
    from qct.modules.yms.application.commands.approve_appointment import (
        ApproveAppointment,
        ApproveAppointmentHandler,
    )
    from qct.modules.yms.application.commands.reschedule_appointment import (
        RescheduleAppointment,
        RescheduleAppointmentHandler,
    )
    from qct.modules.yms.domain.errors import DockNotAvailable

    site_id, dock_id, client_a, client_b = _bootstrap(fresh_db)
    company = ClientScope(False, None, None)
    features = {"full_access": True, "items": []}

    uow = SqlUnitOfWork(engine=fresh_db)
    request_handler = RequestAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )
    first = request_handler(
        RequestAppointment(
            site_id=site_id,
            client_id=client_a,
            start_at=_AT + timedelta(hours=2),
            duration_minutes=60,
            references=(AppointmentReference(ReferenceType.ASN, "ASN-A1"),),
            notify_emails=("a@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            receiving_type=ReceivingType.RETURN,
            material_type=None,
            quantity=None,
            direction=Direction.INBOUND,
            actor_user_id=1,
            scope=company,
            now=_NOW,
        )
    )
    assert first.suggested_dock_id == dock_id
    ApproveAppointmentHandler(uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow))(
        ApproveAppointment(
            number=first.number,
            suggested_dock_id=dock_id,
            comment="ok",
            expected_version=first.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=_AT + timedelta(minutes=5),
        )
    )

    second = request_handler(
        RequestAppointment(
            site_id=site_id,
            client_id=client_b,
            start_at=_AT + timedelta(hours=2),
            duration_minutes=60,
            references=(AppointmentReference(ReferenceType.ASN, "ASN-B1"),),
            notify_emails=("b@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            receiving_type=ReceivingType.RETURN,
            material_type=None,
            quantity=None,
            direction=Direction.INBOUND,
            actor_user_id=1,
            scope=company,
            now=_NOW,
        )
    )
    assert second.suggested_dock_id is not None
    assert second.suggested_dock_id != first.suggested_dock_id
    with pytest.raises(DockNotAvailable):
        ApproveAppointmentHandler(uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow))(
            ApproveAppointment(
                number=second.number,
                suggested_dock_id=dock_id,
                comment=None,
                expected_version=second.version,
                actor_user_id=1,
                scope=company,
                features=features,
                now=_AT + timedelta(minutes=10),
            )
        )

    # Reprogramar la primera a otro hueco libre y comprobar schedule_change + status_log.
    new_start = _AT + timedelta(hours=4)
    RescheduleAppointmentHandler(uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow))(
        RescheduleAppointment(
            number=first.number,
            start_at=new_start,
            duration_minutes=60,
            reason_code="client_request",
            comment="moved",
            suggested_dock_id=dock_id,
            expected_version=first.version + 1,
            actor_user_id=1,
            scope=company,
            features=features,
            now=_AT + timedelta(minutes=15),
        )
    )
    with fresh_db.connect() as conn:
        status_actions = [
            row[0]
            for row in conn.execute(
                text(
                    """
                    SELECT sl.action
                    FROM yms.appointment_status_log sl
                    JOIN yms.appointment a ON a.id = sl.appointment_id
                    WHERE a.number = :n
                    ORDER BY sl.occurred_at, sl.id
                    """
                ),
                {"n": first.number},
            )
        ]
        assert "confirm" in status_actions
        assert "reschedule" in status_actions
        schedule_n = conn.execute(
            text(
                """
                SELECT count(*)
                FROM yms.appointment_schedule_change sc
                JOIN yms.appointment a ON a.id = sc.appointment_id
                WHERE a.number = :n
                """
            ),
            {"n": first.number},
        ).scalar_one()
        assert schedule_n == 1
        # Tras liberar el hueco original, la segunda puede aprobarse.
    ApproveAppointmentHandler(uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow))(
        ApproveAppointment(
            number=second.number,
            suggested_dock_id=dock_id,
            comment=None,
            expected_version=second.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=_AT + timedelta(minutes=20),
        )
    )

def test_yard_flow_check_in_dock_in_complete_and_revert(fresh_db: Engine) -> None:
    from qct.modules.yms.application.commands.approve_appointment import (
        ApproveAppointment,
        ApproveAppointmentHandler,
    )
    from qct.modules.yms.application.commands.check_in_appointment import (
        CheckInAppointment,
        CheckInAppointmentHandler,
    )
    from qct.modules.yms.application.commands.complete_appointment import (
        CompleteAppointment,
        CompleteAppointmentHandler,
    )
    from qct.modules.yms.application.commands.dock_in_appointment import (
        DockInAppointment,
        DockInAppointmentHandler,
    )
    from qct.modules.yms.application.commands.revert_appointment import (
        RevertAppointment,
        RevertAppointmentHandler,
    )
    from qct.modules.yms.domain.errors import DockNotAvailable

    site_id, dock_id, client_a, client_b = _bootstrap(fresh_db)
    company = ClientScope(False, None, None)
    features = {"full_access": True, "items": []}
    uow = SqlUnitOfWork(engine=fresh_db)
    catalog = SqlCatalogReadModel(uow)
    repo = SqlAppointmentRepository(uow)
    request_handler = RequestAppointmentHandler(uow, repo, catalog)

    def _load(number: str):
        with uow:
            return repo.get(number)

    start = _AT + timedelta(hours=1)
    created = request_handler(
        RequestAppointment(
            site_id=site_id,
            client_id=client_a,
            start_at=start,
            duration_minutes=60,
            references=(AppointmentReference(ReferenceType.ASN, "ASN-YARD-1"),),
            notify_emails=("a@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            receiving_type=ReceivingType.RETURN,
            material_type=None,
            quantity=None,
            direction=Direction.INBOUND,
            actor_user_id=1,
            scope=company,
            now=_NOW,
        )
    )
    ApproveAppointmentHandler(uow, repo, catalog)(
        ApproveAppointment(
            number=created.number,
            suggested_dock_id=created.suggested_dock_id or dock_id,
            comment=None,
            expected_version=created.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=_AT + timedelta(minutes=5),
        )
    )
    confirmed, _ = _load(created.number)
    CheckInAppointmentHandler(uow, repo, catalog)(
        CheckInAppointment(
            number=created.number,
            observed_plate="GATE1",
            comment=None,
            expected_version=confirmed.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=start + timedelta(minutes=5),
        )
    )
    arrived, _ = _load(created.number)
    DockInAppointmentHandler(uow, repo, catalog)(
        DockInAppointment(
            number=created.number,
            dock_id=dock_id,
            comment=None,
            expected_version=arrived.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=start + timedelta(minutes=10),
        )
    )
    at_dock, history = _load(created.number)
    assert at_dock.status is AppointmentStatus.AT_DOCK
    assert at_dock.dock_id == dock_id

    # Second appointment cannot dock_in while the first is at_dock.
    other = request_handler(
        RequestAppointment(
            site_id=site_id,
            client_id=client_b,
            start_at=start + timedelta(hours=2),
            duration_minutes=60,
            references=(AppointmentReference(ReferenceType.ASN, "ASN-YARD-2"),),
            notify_emails=("b@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            receiving_type=ReceivingType.RETURN,
            material_type=None,
            quantity=None,
            direction=Direction.INBOUND,
            actor_user_id=1,
            scope=company,
            now=_NOW,
        )
    )
    ApproveAppointmentHandler(uow, repo, catalog)(
        ApproveAppointment(
            number=other.number,
            suggested_dock_id=other.suggested_dock_id or dock_id,
            comment=None,
            expected_version=other.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=_AT + timedelta(minutes=6),
        )
    )
    other_conf, _ = _load(other.number)
    CheckInAppointmentHandler(uow, repo, catalog)(
        CheckInAppointment(
            number=other.number,
            observed_plate=None,
            comment=None,
            expected_version=other_conf.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=start + timedelta(hours=2, minutes=5),
        )
    )
    other_arr, _ = _load(other.number)
    with pytest.raises(DockNotAvailable):
        DockInAppointmentHandler(uow, repo, catalog)(
            DockInAppointment(
                number=other.number,
                dock_id=dock_id,
                comment=None,
                expected_version=other_arr.version,
                actor_user_id=1,
                scope=company,
                features=features,
                now=start + timedelta(hours=2, minutes=10),
            )
        )

    RevertAppointmentHandler(uow, repo, catalog)(
        RevertAppointment(
            number=created.number,
            reason_code="user_error",
            comment=None,
            expected_version=at_dock.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=start + timedelta(minutes=15),
        )
    )
    reverted, _ = _load(created.number)
    assert reverted.status is AppointmentStatus.ARRIVED
    assert reverted.dock_id is None

    DockInAppointmentHandler(uow, repo, catalog)(
        DockInAppointment(
            number=created.number,
            dock_id=dock_id,
            comment=None,
            expected_version=reverted.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=start + timedelta(minutes=20),
        )
    )
    at_dock2, _ = _load(created.number)
    CompleteAppointmentHandler(uow, repo, catalog)(
        CompleteAppointment(
            number=created.number,
            comment=None,
            expected_version=at_dock2.version,
            actor_user_id=1,
            scope=company,
            features=features,
            now=start + timedelta(minutes=50),
        )
    )
    done, _ = _load(created.number)
    assert done.status is AppointmentStatus.COMPLETED

    with fresh_db.connect() as conn:
        actions = [
            row[0]
            for row in conn.execute(
                text(
                    """
                    SELECT sl.action
                    FROM yms.appointment_status_log sl
                    JOIN yms.appointment a ON a.id = sl.appointment_id
                    WHERE a.number = :n
                    ORDER BY sl.occurred_at, sl.id
                    """
                ),
                {"n": created.number},
            )
        ]
    assert actions == [
        "create",
        "confirm",
        "check_in",
        "dock_in",
        "revert",
        "dock_in",
        "complete",
    ]
