"""vehicle_type cerrado en entrada + plate/vehicle_type en tablero."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from qct.modules.yms.application.dto import (
    AppointmentDetailResult,
    AppointmentDetailRow,
    BoardAppointmentRow,
)
from qct.modules.yms.application.queries.get_dock_board import GetDockBoard, GetDockBoardHandler
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.domain.appointment import AppointmentSource
from qct.modules.yms.domain.cargo import ReceivingType
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus
from qct.modules.yms.domain.vehicle_types import VEHICLE_TYPE_CODES, is_vehicle_type_code
from qct.modules.yms.infrastructure.read_models.appointment_read_model import _BOARD_SELECT
from qct.modules.yms.interface.schemas import AppointmentDetailOut, CreateAppointmentIn
from tests.unit.yms.fakes import (
    FakeCatalog,
    FakeUnitOfWork,
    sample_client,
    sample_dock,
    sample_site,
    weekday_window,
)
from tests.unit.yms.test_live_board import FakeApptReads, NOW, _row

_BASE_CREATE = {
    "site_id": 1,
    "client_id": 10,
    "start_at": "2026-12-07T15:00:00Z",
    "duration_minutes": 60,
    "references": [{"type": "asn", "value": "26000038"}],
    "receiving_type": "return",
}


def test_vehicle_type_codes_are_closed() -> None:
    assert VEHICLE_TYPE_CODES == (
        "dry_van_53",
        "reefer",
        "container_20",
        "container_40",
        "flatbed",
        "sprinter_van",
    )
    assert is_vehicle_type_code(None) is True
    assert is_vehicle_type_code("dry_van_53") is True
    assert is_vehicle_type_code("Pickup") is False
    assert is_vehicle_type_code("Van") is False


def test_create_appointment_in_accepts_code_and_null() -> None:
    ok = CreateAppointmentIn.model_validate({**_BASE_CREATE, "vehicle_type": "reefer"})
    assert ok.vehicle_type == "reefer"
    assert CreateAppointmentIn.model_validate({**_BASE_CREATE, "vehicle_type": None}).vehicle_type is None
    assert CreateAppointmentIn.model_validate(_BASE_CREATE).vehicle_type is None


def test_create_appointment_in_rejects_free_text() -> None:
    with pytest.raises(ValidationError):
        CreateAppointmentIn.model_validate({**_BASE_CREATE, "vehicle_type": "Pickup"})


def test_detail_out_keeps_legacy_vehicle_type_string() -> None:
    """Salida sigue siendo str | None: datos viejos se leen sin 422."""
    row = AppointmentDetailRow(
        number="APT-26-00050",
        status=AppointmentStatus.CONFIRMED,
        site_id=1,
        client_id=10,
        client_shortname="LANDERS",
        client_name="Landers",
        direction=Direction.INBOUND,
        start_at=NOW,
        end_at=NOW + timedelta(hours=1),
        suggested_dock_id=1,
        dock_id=None,
        references=(),
        notify_emails=(),
        notes=None,
        carrier=None,
        vehicle_type="Van",
        container_or_trailer=None,
        plate="ABC123",
        driver_name=None,
        driver_phone=None,
        expected_pallets=None,
        expected_cartons=None,
        source=AppointmentSource.MANUAL,
        source_ref=None,
        arrived_late=False,
        arrived_at=None,
        docked_at=None,
        completed_at=None,
        captured_plate=None,
        plate_confidence=None,
        reschedule_count=0,
        version=1,
        status_history=(),
        schedule_history=(),
        receiving_type=ReceivingType.RETURN,
        material_type=None,
    )
    out = AppointmentDetailOut.from_result(
        AppointmentDetailResult(
            detail=row,
            state_durations=(),
            allowed_actions=(AppointmentAction.CANCEL,),
            site_timezone="America/New_York",
        )
    )
    assert out.vehicle_type == "Van"
    assert out.plate == "ABC123"


def test_board_sql_select_includes_plate_and_vehicle_type() -> None:
    assert "a.plate" in _BOARD_SELECT
    assert "a.vehicle_type" in _BOARD_SELECT


def test_board_returns_plate_and_vehicle_type_for_staff() -> None:
    start = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)
    own = replace(
        _row("APT-26-00100", AppointmentStatus.CONFIRMED, start, dock_id=1),
        plate="LOS789",
        vehicle_type="sprinter_van",
    )
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3), weekday_window(1, 4)],
        clients_rows=[sample_client()],
    )
    handler = GetDockBoardHandler(FakeUnitOfWork(), catalog, FakeApptReads((own,), ()))
    board = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 4),
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert len(board.appointments) == 1
    assert board.appointments[0].plate == "LOS789"
    assert board.appointments[0].vehicle_type == "sprinter_van"


def test_client_board_excludes_other_client_plate() -> None:
    start = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)
    own = replace(
        _row("APT-OWN", AppointmentStatus.CONFIRMED, start, client_id=10),
        plate="OWN111",
        vehicle_type="reefer",
    )
    other = replace(
        _row(
            "APT-OTHER",
            AppointmentStatus.CONFIRMED,
            start + timedelta(hours=1),
            client_id=99,
            client_shortname="OTHER",
            client_name="Other Co",
        ),
        plate="SECRET",
        vehicle_type="flatbed",
    )
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3), weekday_window(1, 4)],
        clients_rows=[sample_client()],
    )
    handler = GetDockBoardHandler(
        FakeUnitOfWork(), catalog, FakeApptReads((own, other), ())
    )
    board = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 4),
            scope=ClientScope(True, 10, sample_client()),
            now=NOW,
        )
    )
    numbers = {row.number for row in board.appointments}
    assert "APT-OWN" in numbers
    assert "APT-OTHER" not in numbers
    assert all(row.plate != "SECRET" for row in board.appointments)
    assert board.docks == ()
