"""Duración mínima/paso, horas finales, referencias, carga y conductor (YMS F1)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from qct.modules.yms.application.commands.request_appointment import (
    RequestAppointment,
    RequestAppointmentHandler,
)
from qct.modules.yms.application.commands.update_driver import UpdateDriver, UpdateDriverHandler
from qct.modules.yms.application.queries.get_available_slots import (
    GetAvailableSlots,
    GetAvailableSlotsHandler,
)
from qct.modules.yms.application.scope import ClientScope, YmsForbidden
from qct.modules.yms.domain.appointment import (
    Appointment,
    AppointmentReference,
    ReferenceType,
)
from qct.modules.yms.domain.available_ends import available_end_times
from qct.modules.yms.domain.cargo import MaterialType, ReceivingType, normalize_cargo
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.duration import (
    duration_options,
    validate_appointment_duration,
    validate_site_duration_config,
)
from qct.modules.yms.domain.errors import (
    InvalidConfig,
    InvalidSlot,
    InvalidTransition,
    VersionConflict,
)
from qct.modules.yms.domain.history import ActorKind
from qct.modules.yms.domain.operating_window import OperatingWindow
from tests.unit.yms.conftest_helpers import AT0, TZ, make_confirmed, make_dock, make_request
from tests.unit.yms.fakes import (
    FakeAppointmentRepo,
    FakeCatalog,
    FakeUnitOfWork,
    sample_client,
    sample_dock,
    sample_site,
    weekday_window,
)

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)  # jueves 07:00 ET
START = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)  # 10:00 ET
WRITE = {
    "full_access": False,
    "items": [
        {"page_key": "yms", "feature_key": "update_driver", "can_write": True},
    ],
}
CLIENT_WRITE = {
    "full_access": False,
    "items": [{"page_key": "yms", "feature_key": "update_driver", "can_write": True}],
}
MODIFY_ONLY = {
    "full_access": False,
    "items": [{"page_key": "yms", "feature_key": "modify", "can_write": True}],
}


# --- duración -----------------------------------------------------------------


def test_duration_min_and_step() -> None:
    validate_appointment_duration(30, min_appointment_minutes=30, duration_step_minutes=30)
    validate_appointment_duration(90, min_appointment_minutes=30, duration_step_minutes=30)
    validate_appointment_duration(75, min_appointment_minutes=45, duration_step_minutes=15 * 2)
    with pytest.raises(InvalidSlot):
        validate_appointment_duration(15, min_appointment_minutes=30, duration_step_minutes=30)
    with pytest.raises(InvalidSlot):
        validate_appointment_duration(45, min_appointment_minutes=30, duration_step_minutes=30)
    with pytest.raises(InvalidSlot):
        validate_appointment_duration(60, min_appointment_minutes=45, duration_step_minutes=30)


@pytest.mark.parametrize("value", [0, 10, 20, 40])
def test_site_duration_config_rejects_non_multiples_of_15(value: int) -> None:
    with pytest.raises(InvalidConfig):
        validate_site_duration_config(value, 30)
    with pytest.raises(InvalidConfig):
        validate_site_duration_config(30, value)


def test_duration_options() -> None:
    assert duration_options(
        min_appointment_minutes=30, duration_step_minutes=30, max_minutes=120
    ) == (30, 60, 90, 120)
    assert duration_options(
        min_appointment_minutes=60, duration_step_minutes=15, max_minutes=30
    ) == ()


# --- horas finales ------------------------------------------------------------


def test_available_end_times_respect_min_step_and_window() -> None:
    windows = (OperatingWindow(3, datetime(2000, 1, 1, 6).time(), datetime(2000, 1, 1, 12).time()),)
    ends = available_end_times(
        windows=windows,
        docks=(make_dock(),),
        booked=(),
        day=datetime(2026, 12, 3).date(),
        start_utc=START,
        tz=TZ,
        now=NOW,
        min_appointment_minutes=30,
        duration_step_minutes=30,
    )
    assert ends[0] == START + timedelta(minutes=30)
    assert all((end - START) % timedelta(minutes=30) == timedelta(0) for end in ends)
    assert ends[-1] == datetime(2026, 12, 3, 17, 0, tzinfo=timezone.utc)  # 12:00 ET


def test_available_end_times_empty_on_closure_day() -> None:
    from qct.modules.yms.domain.site_closure import SiteClosure

    ends = available_end_times(
        windows=(OperatingWindow(3, datetime(2000, 1, 1, 6).time(), datetime(2000, 1, 1, 18).time()),),
        docks=(make_dock(),),
        booked=(),
        day=datetime(2026, 12, 3).date(),
        start_utc=START,
        tz=TZ,
        now=NOW,
        min_appointment_minutes=30,
        duration_step_minutes=30,
        closures=(SiteClosure(closed_on=datetime(2026, 12, 3).date(), reason="x"),),
    )
    assert ends == ()


# --- referencias --------------------------------------------------------------


def test_request_requires_at_least_one_reference() -> None:
    with pytest.raises(InvalidConfig, match="at least one reference"):
        Appointment.request(
            number="APT-26-00100",
            site_id=1,
            client_id=1,
            slot=make_request()[0].slot,
            references=(),
            suggested_dock_id=1,
            at=AT0,
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )


def test_booking_is_not_a_reference_type() -> None:
    assert {item.value for item in ReferenceType} == {"asn", "po", "bl", "container"}


# --- carga --------------------------------------------------------------------


def test_normal_cargo_requires_material_and_quantity() -> None:
    pallets = normalize_cargo(ReceivingType.NORMAL, material_type=MaterialType.PALLETS, quantity=4)
    assert (pallets.expected_pallets, pallets.expected_cartons) == (4, None)
    cartons = normalize_cargo(ReceivingType.NORMAL, material_type=MaterialType.CARTONS, quantity=9)
    assert (cartons.expected_pallets, cartons.expected_cartons) == (None, 9)
    with pytest.raises(InvalidConfig):
        normalize_cargo(ReceivingType.NORMAL, material_type=None, quantity=1)
    with pytest.raises(InvalidConfig):
        normalize_cargo(ReceivingType.NORMAL, material_type=MaterialType.PALLETS, quantity=0)


def test_return_cargo_discards_material_and_quantity() -> None:
    cargo = normalize_cargo(ReceivingType.RETURN, material_type=MaterialType.PALLETS, quantity=5)
    assert cargo.material_type is None
    assert cargo.expected_pallets is None and cargo.expected_cartons is None


# --- casos de uso -------------------------------------------------------------


def _catalog() -> FakeCatalog:
    return FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3)],
        clients_rows=[sample_client()],
    )


def _repo() -> FakeAppointmentRepo:
    repo = FakeAppointmentRepo()
    repo.docks[1] = make_dock(dock_id=1)
    return repo


def _command(**overrides: object) -> RequestAppointment:
    values: dict[str, object] = dict(
        site_id=1,
        client_id=10,
        start_at=START,
        duration_minutes=60,
        references=(AppointmentReference(ReferenceType.PO, "PO-1"),),
        notify_emails=(),
        notes=None,
        carrier=None,
        vehicle_type=None,
        container_or_trailer=None,
        plate=None,
        driver_name=None,
        driver_phone=None,
        receiving_type=ReceivingType.NORMAL,
        material_type=MaterialType.PALLETS,
        quantity=3,
        direction=Direction.INBOUND,
        actor_user_id=1,
        scope=ClientScope(False, None, None),
        now=NOW,
    )
    values.update(overrides)
    return RequestAppointment(**values)  # type: ignore[arg-type]


def test_request_stores_cargo_fields() -> None:
    repo = _repo()
    result = RequestAppointmentHandler(FakeUnitOfWork(), repo, _catalog())(_command())
    stored = repo.by_number[result.number]
    assert stored.receiving_type is ReceivingType.NORMAL
    assert stored.material_type is MaterialType.PALLETS
    assert (stored.expected_pallets, stored.expected_cartons) == (3, None)
    assert stored.suggested_dock_id == 1


def test_request_return_clears_cargo() -> None:
    repo = _repo()
    result = RequestAppointmentHandler(FakeUnitOfWork(), repo, _catalog())(
        _command(receiving_type=ReceivingType.RETURN, material_type=None, quantity=None)
    )
    stored = repo.by_number[result.number]
    assert stored.receiving_type is ReceivingType.RETURN
    assert stored.material_type is None
    assert stored.expected_pallets is None


def test_request_rejects_duration_outside_site_rules() -> None:
    handler = RequestAppointmentHandler(FakeUnitOfWork(), _repo(), _catalog())
    with pytest.raises(InvalidSlot):
        handler(_command(duration_minutes=45))
    with pytest.raises(InvalidSlot):
        handler(_command(duration_minutes=15))


def test_slots_reject_invalid_duration() -> None:
    handler = GetAvailableSlotsHandler(FakeUnitOfWork(), _catalog(), FakeAppointmentRepo())
    with pytest.raises(InvalidSlot):
        handler(
            GetAvailableSlots(
                site_id=1,
                day=START.date(),
                duration_minutes=45,
                scope=ClientScope(False, None, None),
                now=NOW,
            )
        )


# --- conductor ----------------------------------------------------------------


def _driver_cmd(number: str, version: int, **overrides: object) -> UpdateDriver:
    values: dict[str, object] = dict(
        number=number,
        driver_name="Ann",
        driver_phone="305",
        plate="ABC123",
        expected_version=version,
        actor_user_id=5,
        scope=ClientScope(False, None, None),
        features=WRITE,
        now=AT0 + timedelta(hours=1),
    )
    values.update(overrides)
    return UpdateDriver(**values)  # type: ignore[arg-type]


def test_driver_update_in_requested_and_confirmed() -> None:
    repo = FakeAppointmentRepo()
    requested, change = make_request(number="APT-26-00201")
    repo.add(requested, change)
    confirmed, c2 = make_confirmed(number="APT-26-00202")
    repo.add(confirmed, c2)
    handler = UpdateDriverHandler(FakeUnitOfWork(), repo, _catalog())
    for number in ("APT-26-00201", "APT-26-00202"):
        before = repo.by_number[number].version
        result = handler(_driver_cmd(number, before))
        assert result.version == before + 1
        assert repo.by_number[number].driver_name == "Ann"
        assert repo.by_number[number].plate == "ABC123"


def test_driver_update_blocked_after_checkin_and_on_stale_version() -> None:
    repo = FakeAppointmentRepo()
    confirmed, change = make_confirmed(number="APT-26-00203")
    repo.add(confirmed, change)
    handler = UpdateDriverHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(VersionConflict):
        handler(_driver_cmd("APT-26-00203", 9))

    arrived, _ = confirmed.check_in(at=AT0 + timedelta(minutes=5), actor_kind=ActorKind.USER, actor_ref="u")
    repo.by_number["APT-26-00203"] = arrived
    with pytest.raises(InvalidTransition):
        handler(_driver_cmd("APT-26-00203", arrived.version))


def test_driver_update_requires_write_feature() -> None:
    repo = FakeAppointmentRepo()
    requested, change = make_request(number="APT-26-00204")
    repo.add(requested, change)
    handler = UpdateDriverHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(YmsForbidden):
        handler(_driver_cmd("APT-26-00204", 1, features={"full_access": False, "items": []}))
    # Staff and client both need update_driver.
    with pytest.raises(YmsForbidden):
        handler(_driver_cmd("APT-26-00204", 1, features=MODIFY_ONLY))
    assert requested.direction is Direction.INBOUND


def test_driver_update_client_owner_with_create_request() -> None:
    repo = FakeAppointmentRepo()
    requested, change = make_request(number="APT-26-00205", client_id=7)
    repo.add(requested, change)
    handler = UpdateDriverHandler(FakeUnitOfWork(), repo, _catalog())
    client = sample_client(client_id=7)
    result = handler(
        _driver_cmd(
            "APT-26-00205",
            1,
            scope=ClientScope(True, 7, client),
            features=CLIENT_WRITE,
        )
    )
    assert result.version == 2
    assert repo.by_number["APT-26-00205"].driver_name == "Ann"


def test_driver_update_other_client_is_404_before_feature() -> None:
    from qct.modules.yms.domain.errors import AppointmentNotFound

    repo = FakeAppointmentRepo()
    other, change = make_request(number="APT-26-00206", client_id=99)
    repo.add(other, change)
    handler = UpdateDriverHandler(FakeUnitOfWork(), repo, _catalog())

    with pytest.raises(AppointmentNotFound):
        handler(
            _driver_cmd(
                "APT-26-00206",
                1,
                scope=ClientScope(True, 7, sample_client(client_id=7)),
                features={"full_access": False, "items": []},
            )
        )

    with pytest.raises(AppointmentNotFound):
        handler(
            _driver_cmd(
                "APT-26-00206",
                1,
                scope=ClientScope(True, 7, sample_client(client_id=7)),
                features=CLIENT_WRITE,
            )
        )
