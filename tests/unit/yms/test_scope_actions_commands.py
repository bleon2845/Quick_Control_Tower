"""Scope de cliente, allowed_actions y comandos con fakes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from qct.modules.yms.application.actions import ACTION_FEATURE, feature_for_action, filter_allowed_actions
from qct.modules.yms.application.commands.cancel_appointment import (
    CancelAppointment,
    CancelAppointmentHandler,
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
from qct.modules.yms.domain.appointment import AppointmentReference, ReferenceType
from qct.modules.yms.domain.cargo import ReceivingType
from qct.modules.yms.domain.errors import AppointmentNotFound, ClientRequired
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.errors import InvalidSlot, InvalidTransition, OutsideOperatingWindow
from qct.modules.yms.domain.history import ActorKind, StatusChange
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus
from tests.unit.yms.conftest_helpers import make_confirmed, make_request
from qct.modules.yms.application.dto import ReasonCodeRow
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
            {"page_key": "yms", "feature_key": "approve", "can_read": True, "can_write": True},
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
    assert "reject" not in actions
    assert "check_in" not in actions  # no feature
    assert "cancel" not in actions  # can_read without can_write
    assert "revert" in actions

    no_revert = filter_allowed_actions(
        AppointmentStatus.CONFIRMED,
        history,
        {"full_access": False, "items": []},
    )
    assert no_revert == ()


def test_confirm_and_reject_are_split_by_feature() -> None:
    history = ()
    approve_only = {
        "full_access": False,
        "items": [{"page_key": "yms", "feature_key": "approve", "can_read": True, "can_write": True}],
    }
    reject_only = {
        "full_access": False,
        "items": [{"page_key": "yms", "feature_key": "reject", "can_read": True, "can_write": True}],
    }
    assert filter_allowed_actions(AppointmentStatus.REQUESTED, history, approve_only) == ("confirm",)
    assert filter_allowed_actions(AppointmentStatus.REQUESTED, history, reject_only) == ("reject",)


def test_every_appointment_action_has_a_feature_mapping() -> None:
    for action in AppointmentAction:
        assert action in ACTION_FEATURE
        assert feature_for_action(action)


def _catalog_ready() -> FakeCatalog:
    return FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3)],
        clients_rows=[sample_client()],
    )


def _seed_repo_docks(repo: FakeAppointmentRepo) -> FakeAppointmentRepo:
    from tests.unit.yms.conftest_helpers import make_dock

    repo.docks[1] = make_dock(dock_id=1)
    return repo


def test_request_outside_window_and_past() -> None:
    catalog = _catalog_ready()
    repo = _seed_repo_docks(FakeAppointmentRepo())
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
        receiving_type=ReceivingType.RETURN,
        material_type=None,
        quantity=None,
        direction=Direction.INBOUND,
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
        receiving_type=ReceivingType.RETURN,
        material_type=None,
        quantity=None,
        direction=Direction.INBOUND,
        actor_user_id=7,
        scope=scope,
        now=NOW,
    )
    with pytest.raises(OutsideOperatingWindow):
        handler(closed)


def test_request_happy_path() -> None:
    catalog = _catalog_ready()
    repo = _seed_repo_docks(FakeAppointmentRepo())
    handler = RequestAppointmentHandler(FakeUnitOfWork(), repo, catalog)
    result = handler(
        RequestAppointment(
            site_id=1,
            client_id=10,
            start_at=datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc),
            duration_minutes=60,
            references=(AppointmentReference(ReferenceType.ASN, "26000038"),),
            notify_emails=("ops@example.com",),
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
            actor_user_id=42,
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert result.number.startswith("APT-26-")
    assert result.status is AppointmentStatus.REQUESTED
    assert result.suggested_dock_id == 1
    stored = repo.by_number[result.number]
    assert stored.status is AppointmentStatus.REQUESTED
    assert stored.suggested_dock_id == 1


def _cancel_catalog() -> FakeCatalog:
    return FakeCatalog(
        reasons=[
            ReasonCodeRow(
                action="cancel",
                code="client_request",
                label_en="Client request",
                label_es="Solicitud del cliente",
                sort_order=1,
                is_active=True,
            )
        ]
    )


def _cancel_cmd(number: str, version: int, **overrides: object) -> CancelAppointment:
    values: dict[str, object] = dict(
        number=number,
        expected_version=version,
        reason_code="client_request",
        comment=None,
        actor_user_id=7,
        scope=ClientScope(False, None, None),
        features={"full_access": False, "items": [{"page_key": "yms", "feature_key": "cancel", "can_read": True, "can_write": True}]},
        now=NOW + timedelta(hours=1),
    )
    values.update(overrides)
    return CancelAppointment(**values)  # type: ignore[arg-type]


def test_client_cancel_rules() -> None:
    repo = FakeAppointmentRepo()
    catalog = _cancel_catalog()
    requested, change = make_request(number="APT-26-00401", client_id=10)
    repo.add(requested, change)
    confirmed, c2 = make_confirmed(number="APT-26-00402")
    repo.add(confirmed, c2)
    other, c3 = make_request(number="APT-26-00403", client_id=99)
    repo.add(other, c3)
    handler = CancelAppointmentHandler(FakeUnitOfWork(), repo, catalog)

    handler(
        _cancel_cmd(
            "APT-26-00401",
            1,
            scope=ClientScope(True, 10, sample_client(client_id=10)),
        )
    )
    assert repo.by_number["APT-26-00401"].status is AppointmentStatus.CANCELLED

    with pytest.raises(InvalidTransition):
        handler(
            _cancel_cmd(
                "APT-26-00402",
                confirmed.version,
                scope=ClientScope(True, 10, sample_client(client_id=10)),
            )
        )

    with pytest.raises(AppointmentNotFound):
        handler(
            _cancel_cmd(
                "APT-26-00403",
                1,
                scope=ClientScope(True, 10, sample_client(client_id=10)),
            )
        )

    with pytest.raises(YmsForbidden):
        handler(
            _cancel_cmd(
                "APT-26-00401",
                2,
                scope=ClientScope(True, 10, sample_client(client_id=10)),
                features={"full_access": False, "items": []},
            )
        )


def test_client_cancel_other_client_is_404_before_feature() -> None:
    """Ownership is checked before cancel feature (no feature → still 404)."""
    repo = FakeAppointmentRepo()
    other, change = make_request(number="APT-26-00410", client_id=99)
    repo.add(other, change)
    handler = CancelAppointmentHandler(FakeUnitOfWork(), repo, _cancel_catalog())

    with pytest.raises(AppointmentNotFound):
        handler(
            _cancel_cmd(
                "APT-26-00410",
                1,
                scope=ClientScope(True, 10, sample_client(client_id=10)),
                features={"full_access": False, "items": []},
            )
        )
