"""Scope de cliente, allowed_actions y comandos con fakes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from qct.modules.yms.application.actions import filter_allowed_actions
from qct.modules.yms.application.commands.create_confirmed_appointment import (
    CreateConfirmedAppointment,
    CreateConfirmedAppointmentHandler,
)
from qct.modules.yms.application.commands.request_appointment import (
    RequestAppointment,
    RequestAppointmentHandler,
)
from qct.modules.yms.application.scope import (
    ClientScope,
    YmsActor,
    YmsClientNotConfigured,
    YmsForbidden,
    force_client_id,
    redact_board_appointment,
    require_company,
    resolve_client_scope,
)
from qct.modules.yms.domain.errors import ClientRequired
from qct.modules.yms.domain.appointment import AppointmentReference, ReferenceType
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection
from qct.modules.yms.domain.errors import DockNotAvailable, InvalidSlot, OutsideOperatingWindow
from qct.modules.yms.domain.history import ActorKind, StatusChange
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus
from tests.unit.yms.conftest_helpers import AT0
from tests.unit.yms.fakes import (
    FakeAppointmentRepo,
    FakeCatalog,
    FakeUnitOfWork,
    sample_client,
    sample_dock,
    sample_site,
    weekday_window,
)

NOW = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)  # 09:00 ET Thursday


def test_client_scope_not_configured() -> None:
    catalog = FakeCatalog(clients_rows=[sample_client()])
    actor = YmsActor(1, "client", None, {})
    with pytest.raises(YmsClientNotConfigured):
        resolve_client_scope(actor, catalog)
    actor2 = YmsActor(1, "client", "UNKNOWN", {})
    with pytest.raises(YmsClientNotConfigured):
        resolve_client_scope(actor2, catalog)


def test_force_client_id_and_hide_docks() -> None:
    client = sample_client()
    scope = ClientScope(True, client.id, client)
    assert force_client_id(scope, 999) == client.id
    with pytest.raises(YmsForbidden):
        require_company(scope, action="list docks")
    company = ClientScope(False, None, None)
    assert force_client_id(company, 10) == 10
    with pytest.raises(ClientRequired):
        force_client_id(company, None)


def test_redact_appointment_hides_docks() -> None:
    from qct.modules.yms.application.dto import BoardAppointmentRow
    from qct.modules.yms.domain.appointment import AppointmentSource

    row = BoardAppointmentRow(
        number="APT-26-00001",
        status=AppointmentStatus.CONFIRMED,
        start_at=NOW,
        end_at=NOW + timedelta(hours=1),
        suggested_dock_id=5,
        dock_id=5,
        client_id=10,
        client_shortname="LANDERS",
        client_name="Landers",
        references=(),
        reschedule_count=0,
        arrived_late=False,
        arrived_at=None,
        docked_at=None,
        completed_at=None,
        direction=Direction.INBOUND,
        source=AppointmentSource.MANUAL,
    )
    redacted = redact_board_appointment(row)
    assert redacted.suggested_dock_id is None
    assert redacted.dock_id is None


def test_filter_allowed_actions_by_feature_and_revert() -> None:
    features = {
        "full_access": False,
        "items": [
            {"page_key": "yms", "feature_key": "approve_reject", "can_read": True, "can_write": True},
            {"page_key": "yms", "feature_key": "revert_status", "can_read": True, "can_write": True},
            {"page_key": "yms", "feature_key": "cancel", "can_read": True, "can_write": False},
        ],
    }
    history = (
        StatusChange(
            from_status=None,
            to_status=AppointmentStatus.REQUESTED,
            action=AppointmentAction.CREATE,
            reason_code=None,
            comment=None,
            occurred_at=NOW,
            actor_kind=ActorKind.USER,
            actor_ref="1",
        ),
        StatusChange(
            from_status=AppointmentStatus.REQUESTED,
            to_status=AppointmentStatus.CONFIRMED,
            action=AppointmentAction.CONFIRM,
            reason_code=None,
            comment=None,
            occurred_at=NOW + timedelta(minutes=1),
            actor_kind=ActorKind.USER,
            actor_ref="1",
        ),
    )
    actions = filter_allowed_actions(AppointmentStatus.CONFIRMED, history, features)
    assert "confirm" not in actions  # not allowed from confirmed
    assert "check_in" not in actions  # no feature
    assert "cancel" not in actions  # can_read without can_write
    assert "revert" in actions

    no_revert = filter_allowed_actions(
        AppointmentStatus.CONFIRMED,
        history,
        {"full_access": False, "items": []},
    )
    assert no_revert == ()


def _catalog_ready() -> FakeCatalog:
    return FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3)],
        clients_rows=[sample_client()],
    )


def test_request_outside_window_and_past() -> None:
    catalog = _catalog_ready()
    repo = FakeAppointmentRepo()
    handler = RequestAppointmentHandler(FakeUnitOfWork(), repo, catalog)
    scope = ClientScope(False, None, None)
    past = RequestAppointment(
        site_id=1,
        client_id=10,
        start_at=NOW - timedelta(hours=2),
        duration_minutes=60,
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
        actor_user_id=7,
        scope=scope,
        now=NOW,
    )
    with pytest.raises(InvalidSlot):
        handler(past)

    closed = RequestAppointment(
        site_id=1,
        client_id=10,
        start_at=datetime(2026, 12, 3, 23, 0, tzinfo=timezone.utc),  # 18:00 ET = close
        duration_minutes=60,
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
        actor_user_id=7,
        scope=scope,
        now=NOW,
    )
    with pytest.raises(OutsideOperatingWindow):
        handler(closed)


def test_create_confirmed_dock_busy() -> None:
    catalog = _catalog_ready()
    dock = Dock(
        id=1,
        site_id=1,
        code="D-01",
        name="Dock 1",
        direction=DockDirection.INBOUND,
        is_active=True,
    )
    start = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)
    slot = Slot(start_utc=start, end_utc=start + timedelta(hours=1))
    repo = FakeAppointmentRepo(
        docks={1: dock},
        booked=(
            BookedSlot(
                dock_id=1,
                slot=slot,
                status=AppointmentStatus.CONFIRMED,
                appointment_number="APT-26-00001",
            ),
        ),
    )
    handler = CreateConfirmedAppointmentHandler(FakeUnitOfWork(), repo, catalog)
    command = CreateConfirmedAppointment(
        site_id=1,
        client_id=10,
        start_at=start,
        duration_minutes=60,
        suggested_dock_id=1,
        references=(AppointmentReference(ReferenceType.ASN, "1"),),
        notify_emails=("a@b.com",),
        notes=None,
        carrier=None,
        vehicle_type=None,
        container_or_trailer=None,
        plate=None,
        driver_name=None,
        driver_phone=None,
        expected_pallets=None,
        expected_cartons=None,
        actor_user_id=7,
        scope=ClientScope(False, None, None),
        now=NOW,
    )
    with pytest.raises(DockNotAvailable):
        handler(command)


def test_create_confirmed_forbidden_for_client() -> None:
    catalog = _catalog_ready()
    repo = FakeAppointmentRepo()
    handler = CreateConfirmedAppointmentHandler(FakeUnitOfWork(), repo, catalog)
    client = sample_client()
    with pytest.raises(YmsForbidden):
        handler(
            CreateConfirmedAppointment(
                site_id=1,
                client_id=10,
                start_at=datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc),
                duration_minutes=60,
                suggested_dock_id=1,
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
                actor_user_id=7,
                scope=ClientScope(True, client.id, client),
                now=NOW,
            )
        )


def test_request_happy_path() -> None:
    catalog = _catalog_ready()
    repo = FakeAppointmentRepo()
    handler = RequestAppointmentHandler(FakeUnitOfWork(), repo, catalog)
    result = handler(
        RequestAppointment(
            site_id=1,
            client_id=10,
            start_at=datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc),
            duration_minutes=60,
            references=(),
            notify_emails=("ops@example.com",),
            notes=None,
            carrier=None,
            vehicle_type=None,
            container_or_trailer=None,
            plate=None,
            driver_name=None,
            driver_phone=None,
            expected_pallets=None,
            expected_cartons=None,
            actor_user_id=42,
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert result.number.startswith("APT-26-")
    assert result.status is AppointmentStatus.REQUESTED
    assert result.suggested_dock_id is None
    stored = repo.by_number[result.number]
    assert stored.status is AppointmentStatus.REQUESTED
