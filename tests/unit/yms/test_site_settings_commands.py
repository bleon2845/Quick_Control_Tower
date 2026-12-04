"""Casos de uso de configuración de sitio con fakes."""

from __future__ import annotations

from datetime import date, datetime, time, timezone

import pytest

from qct.modules.yms.application.commands.add_closure import AddClosure, AddClosureHandler
from qct.modules.yms.application.commands.import_us_holidays import (
    ImportUsHolidays,
    ImportUsHolidaysHandler,
)
from qct.modules.yms.application.commands.remove_closure import RemoveClosure, RemoveClosureHandler
from qct.modules.yms.application.commands.update_dock_settings import UpdateDock, UpdateDockHandler
from qct.modules.yms.application.commands.update_weekly_hours import (
    UpdateWeeklyHours,
    UpdateWeeklyHoursHandler,
)
from qct.modules.yms.application.dto import SiteClosureRow
from qct.modules.yms.application.scope import ClientScope, YmsForbidden
from qct.modules.yms.domain.config_impact import ActiveAppointmentImpact
from qct.modules.yms.domain.dock import DockDirection, DockKind
from qct.modules.yms.domain.errors import (
    ActiveAppointmentsConflict,
    ClosureNotFound,
    ConfigVersionConflict,
    DockNotFound,
    InvalidConfig,
    OutOfServiceNoteRequired,
)
from qct.modules.yms.domain.us_holidays import us_federal_holidays
from qct.modules.yms.domain.weekly_hours import WeekdayHoursDraft
from tests.unit.yms.fakes import (
    FakeCatalog,
    FakeSiteSettingsRepository,
    FakeUnitOfWork,
    sample_dock,
    sample_site,
    weekday_window,
)

NOW = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
EXPECTED = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
COMPANY = ClientScope(False, None, None)
CLIENT = ClientScope(True, 10, None)


def _week_drafts(*, opens: str = "08:00", closes: str = "15:00") -> tuple[WeekdayHoursDraft, ...]:
    oh, om = map(int, opens.split(":"))
    ch, cm = map(int, closes.split(":"))
    return tuple(
        WeekdayHoursDraft(
            weekday=day,
            is_working=day < 5,
            opens_at=time(oh, om) if day < 5 else None,
            closes_at=time(ch, cm) if day < 5 else None,
        )
        for day in range(7)
    )


def test_client_cannot_update_weekly_hours() -> None:
    catalog = FakeCatalog(sites_rows=[sample_site()])
    settings = FakeSiteSettingsRepository(catalog)
    handler = UpdateWeeklyHoursHandler(FakeUnitOfWork(), catalog, settings)
    with pytest.raises(YmsForbidden):
        handler(
            UpdateWeeklyHours(
                site_id=1,
                drafts=_week_drafts(),
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=CLIENT,
                now=NOW,
            )
        )


def test_weekly_hours_conflict_then_confirm() -> None:
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        windows=[weekday_window(1, day) for day in range(5)],
    )
    settings = FakeSiteSettingsRepository(
        catalog,
        active=[
            ActiveAppointmentImpact(
                number="APT-26-00099",
                start_utc=datetime(2026, 12, 3, 20, 0, tzinfo=timezone.utc),  # 15:00 ET
                end_utc=datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc),
                suggested_dock_id=1,
            )
        ],
    )
    handler = UpdateWeeklyHoursHandler(FakeUnitOfWork(), catalog, settings)
    cmd = UpdateWeeklyHours(
        site_id=1,
        drafts=_week_drafts(closes="15:00"),
        expected_updated_at=EXPECTED,
        confirm=False,
        actor_user_id=7,
        scope=COMPANY,
        now=NOW,
    )
    with pytest.raises(ActiveAppointmentsConflict) as exc:
        handler(cmd)
    assert exc.value.numbers == ("APT-26-00099",)

    updated_at = handler(
        UpdateWeeklyHours(
            site_id=1,
            drafts=_week_drafts(closes="15:00"),
            expected_updated_at=EXPECTED,
            confirm=True,
            actor_user_id=7,
            scope=COMPANY,
            now=NOW,
        )
    )
    assert updated_at > EXPECTED
    assert any(log["section"] == "weekly_hours" for log in settings.logs)
    assert {row.weekday for row in catalog.windows} == {0, 1, 2, 3, 4}


def test_weekly_hours_version_conflict() -> None:
    catalog = FakeCatalog(sites_rows=[sample_site()])
    settings = FakeSiteSettingsRepository(catalog)
    handler = UpdateWeeklyHoursHandler(FakeUnitOfWork(), catalog, settings)
    with pytest.raises(ConfigVersionConflict):
        handler(
            UpdateWeeklyHours(
                site_id=1,
                drafts=_week_drafts(),
                expected_updated_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )


def test_add_closure_conflict() -> None:
    catalog = FakeCatalog(sites_rows=[sample_site()])
    settings = FakeSiteSettingsRepository(
        catalog,
        active=[
            ActiveAppointmentImpact(
                number="APT-26-00001",
                start_utc=datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc),
                end_utc=datetime(2026, 12, 10, 16, 0, tzinfo=timezone.utc),
                suggested_dock_id=1,
            )
        ],
    )
    handler = AddClosureHandler(FakeUnitOfWork(), settings)
    with pytest.raises(ActiveAppointmentsConflict):
        handler(
            AddClosure(
                site_id=1,
                closed_on=date(2026, 12, 10),
                reason="Inventory",
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )


def test_deactivate_dock_requires_note_and_confirm() -> None:
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
    )
    settings = FakeSiteSettingsRepository(
        catalog,
        active=[
            ActiveAppointmentImpact(
                number="APT-26-00002",
                start_utc=datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc),
                end_utc=datetime(2026, 12, 10, 16, 0, tzinfo=timezone.utc),
                suggested_dock_id=1,
            )
        ],
    )
    handler = UpdateDockHandler(FakeUnitOfWork(), catalog, settings)
    with pytest.raises(OutOfServiceNoteRequired):
        handler(
            UpdateDock(
                site_id=1,
                dock_id=1,
                name="Dock 1",
                kind=DockKind.DOCK,
                direction=DockDirection.INBOUND,
                sort_order=1,
                is_active=False,
                out_of_service_note=None,
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )
    with pytest.raises(ActiveAppointmentsConflict):
        handler(
            UpdateDock(
                site_id=1,
                dock_id=1,
                name="Dock 1",
                kind=DockKind.DOCK,
                direction=DockDirection.INBOUND,
                sort_order=1,
                is_active=False,
                out_of_service_note="Maintenance",
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )
    dock, _ = handler(
        UpdateDock(
            site_id=1,
            dock_id=1,
            name="Dock 1",
            kind=DockKind.DOCK,
            direction=DockDirection.INBOUND,
            sort_order=1,
            is_active=False,
            out_of_service_note="Maintenance",
            expected_updated_at=EXPECTED,
            confirm=True,
            actor_user_id=1,
            scope=COMPANY,
            now=NOW,
        )
    )
    assert dock.is_active is False
    assert dock.out_of_service_note == "Maintenance"


def _active_on_dock() -> ActiveAppointmentImpact:
    return ActiveAppointmentImpact(
        number="APT-26-00077",
        start_utc=datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc),
        end_utc=datetime(2026, 12, 10, 16, 0, tzinfo=timezone.utc),
        suggested_dock_id=1,
    )


def test_update_dock_outbound_and_ramp_conflict() -> None:
    catalog = FakeCatalog(sites_rows=[sample_site()], docks_rows=[sample_dock()])
    settings = FakeSiteSettingsRepository(catalog, active=[_active_on_dock()])
    handler = UpdateDockHandler(FakeUnitOfWork(), catalog, settings)
    with pytest.raises(ActiveAppointmentsConflict):
        handler(
            UpdateDock(
                site_id=1,
                dock_id=1,
                name="Dock 1",
                kind=DockKind.DOCK,
                direction=DockDirection.OUTBOUND,
                sort_order=1,
                is_active=True,
                out_of_service_note=None,
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )
    with pytest.raises(ActiveAppointmentsConflict):
        handler(
            UpdateDock(
                site_id=1,
                dock_id=1,
                name="Dock 1",
                kind=DockKind.RAMP,
                direction=DockDirection.INBOUND,
                sort_order=1,
                is_active=True,
                out_of_service_note=None,
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )
    dock, _ = handler(
        UpdateDock(
            site_id=1,
            dock_id=1,
            name="Dock 1",
            kind=DockKind.RAMP,
            direction=DockDirection.OUTBOUND,
            sort_order=1,
            is_active=True,
            out_of_service_note=None,
            expected_updated_at=EXPECTED,
            confirm=True,
            actor_user_id=1,
            scope=COMPANY,
            now=NOW,
        )
    )
    assert dock.kind is DockKind.RAMP
    assert dock.direction is DockDirection.OUTBOUND


def test_update_dock_not_found() -> None:
    catalog = FakeCatalog(sites_rows=[sample_site()], docks_rows=[])
    settings = FakeSiteSettingsRepository(catalog)
    handler = UpdateDockHandler(FakeUnitOfWork(), catalog, settings)
    with pytest.raises(DockNotFound):
        handler(
            UpdateDock(
                site_id=1,
                dock_id=99,
                name="Missing",
                kind=DockKind.DOCK,
                direction=DockDirection.INBOUND,
                sort_order=1,
                is_active=True,
                out_of_service_note=None,
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )


def test_import_us_holidays_rejects_past_date() -> None:
    catalog = FakeCatalog(sites_rows=[sample_site()])
    settings = FakeSiteSettingsRepository(catalog)
    handler = ImportUsHolidaysHandler(FakeUnitOfWork(), settings)
    past = next(
        item.observed_on
        for item in us_federal_holidays(2026)
        if item.observed_on < date(2026, 12, 3)
    )
    with pytest.raises(InvalidConfig, match="past"):
        handler(
            ImportUsHolidays(
                site_id=1,
                year=2026,
                dates=(past,),
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )


def test_import_us_holidays_conflict_then_confirm() -> None:
    catalog = FakeCatalog(sites_rows=[sample_site()])
    day = date(2026, 12, 25)
    settings = FakeSiteSettingsRepository(
        catalog,
        active=[
            ActiveAppointmentImpact(
                number="APT-26-00055",
                start_utc=datetime(2026, 12, 25, 15, 0, tzinfo=timezone.utc),
                end_utc=datetime(2026, 12, 25, 16, 0, tzinfo=timezone.utc),
                suggested_dock_id=1,
            )
        ],
    )
    handler = ImportUsHolidaysHandler(FakeUnitOfWork(), settings)
    with pytest.raises(ActiveAppointmentsConflict) as exc:
        handler(
            ImportUsHolidays(
                site_id=1,
                year=2026,
                dates=(day,),
                expected_updated_at=EXPECTED,
                confirm=False,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )
    assert exc.value.numbers == ("APT-26-00055",)
    inserted, _ = handler(
        ImportUsHolidays(
            site_id=1,
            year=2026,
            dates=(day,),
            expected_updated_at=EXPECTED,
            confirm=True,
            actor_user_id=1,
            scope=COMPANY,
            now=NOW,
        )
    )
    assert inserted == 1


def test_remove_closure_not_found_and_past() -> None:
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        closures_rows=[
            SiteClosureRow(
                id=1,
                site_id=1,
                closed_on=date(2026, 11, 1),
                reason="Past",
                source="manual",
            )
        ],
    )
    settings = FakeSiteSettingsRepository(catalog)
    handler = RemoveClosureHandler(FakeUnitOfWork(), settings)
    with pytest.raises(ClosureNotFound):
        handler(
            RemoveClosure(
                site_id=1,
                closure_id=99,
                expected_updated_at=EXPECTED,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )
    with pytest.raises(InvalidConfig, match="past"):
        handler(
            RemoveClosure(
                site_id=1,
                closure_id=1,
                expected_updated_at=EXPECTED,
                actor_user_id=1,
                scope=COMPANY,
                now=NOW,
            )
        )
