"""HTTP YMS: features, privacidad de cliente y mapeo de errores."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.app import dependencies
from api.app.config import get_settings
from qct.modules.yms.application.dto import (
    AppointmentDetailResult,
    AppointmentDetailRow,
    CreateAppointmentResult,
)
from qct.modules.yms.application.scope import redact_detail
from qct.modules.yms.domain.appointment import AppointmentSource
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.errors import (
    ActiveAppointmentsConflict,
    AppointmentNotFound,
    ClosureNotFound,
    ConfigVersionConflict,
    DockNotAvailable,
    DockNotFound,
    InvalidSlot,
    SiteClosed,
    VersionConflict,
)
from qct.modules.yms.domain.history import ActorKind, ScheduleChange, StatusChange
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus
from qct.modules.yms.interface import http as yms_http
from qct.modules.yms.interface.http import router as yms_router


@pytest.fixture
def app() -> Iterator[FastAPI]:
    application = FastAPI()
    application.include_router(yms_router, prefix="/api")
    application.dependency_overrides[get_settings] = lambda: SimpleNamespace(
        auth_disabled=False,
        cookie_name="qct_access_token",
    )
    yield application
    application.dependency_overrides.clear()


def _auth(
    app: FastAPI,
    *,
    user_type: str = "company",
    features: dict | None = None,
    client_shortname: str | None = None,
) -> None:
    user = SimpleNamespace(
        id=1,
        user_type=user_type,
        email="u@example.com",
        client_shortname=client_shortname,
    )
    app.dependency_overrides[dependencies.get_optional_auth_context] = lambda: SimpleNamespace(
        user=user, token="t"
    )
    payload = features if features is not None else {"full_access": True, "items": []}
    app.dependency_overrides[dependencies.get_effective_features] = lambda: payload
    dependencies._effective_features_for_user = lambda _uid: payload  # type: ignore[method-assign]


def _raise_handler(exc: Exception):
    def factory():
        def handler(_cmd: object) -> object:
            raise exc

        return handler

    return factory


def test_sites_forbidden_without_feature(app: FastAPI) -> None:
    _auth(app, features={"full_access": False, "items": []})
    response = TestClient(app).get("/api/yms/sites")
    assert response.status_code == 403


def test_client_cannot_create_confirmed(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(
        app,
        user_type="client",
        client_shortname="LANDERS",
        features={
            "full_access": False,
            "items": [
                {
                    "page_key": "yms",
                    "feature_key": "view_board",
                    "can_read": True,
                    "can_write": False,
                },
                {
                    "page_key": "yms",
                    "feature_key": "create_request",
                    "can_read": True,
                    "can_write": True,
                },
            ],
        },
    )
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(is_client=True, client_id=10, client=None, hide_docks=True),
    )
    response = TestClient(app).post(
        "/api/yms/appointments",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-03T15:00:00Z",
            "duration_minutes": 60,
            "suggested_dock_id": 1,
        },
    )
    assert response.status_code == 403


def test_appointment_not_found_is_404(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(app)
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(is_client=False, client_id=None, client=None, hide_docks=False),
    )
    monkeypatch.setattr(
        yms_http,
        "get_appointment_handler",
        _raise_handler(AppointmentNotFound("missing")),
    )
    response = TestClient(app).get("/api/yms/appointments/APT-26-00001")
    assert response.status_code == 404


def test_error_mapping_422_409(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    features = {
        "full_access": False,
        "items": [
            {
                "page_key": "yms",
                "feature_key": "create_request",
                "can_read": True,
                "can_write": True,
            },
            {
                "page_key": "yms",
                "feature_key": "create_confirmed",
                "can_read": True,
                "can_write": True,
            },
            {
                "page_key": "yms",
                "feature_key": "view_board",
                "can_read": True,
                "can_write": False,
            },
        ],
    }
    _auth(app, features=features)
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(is_client=False, client_id=None, client=None, hide_docks=False),
    )
    monkeypatch.setattr(
        yms_http,
        "request_appointment_handler",
        _raise_handler(InvalidSlot("bad")),
    )
    response = TestClient(app).post(
        "/api/yms/requests",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-03T15:00:00Z",
            "duration_minutes": 60,
        },
    )
    assert response.status_code == 422

    monkeypatch.setattr(
        yms_http,
        "request_appointment_handler",
        _raise_handler(SiteClosed("Site closed on 2026-12-25: Christmas Day")),
    )
    response = TestClient(app).post(
        "/api/yms/requests",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-25T15:00:00Z",
            "duration_minutes": 60,
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "Site closed on 2026-12-25: Christmas Day"

    monkeypatch.setattr(
        yms_http,
        "request_appointment_handler",
        _raise_handler(VersionConflict("x")),
    )
    response = TestClient(app).post(
        "/api/yms/requests",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-03T15:00:00Z",
            "duration_minutes": 60,
        },
    )
    assert response.status_code == 409
    assert "Reload" in response.json()["detail"]

    monkeypatch.setattr(
        yms_http,
        "create_confirmed_appointment_handler",
        _raise_handler(DockNotAvailable("busy")),
    )
    response = TestClient(app).post(
        "/api/yms/appointments",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-03T15:00:00Z",
            "duration_minutes": 60,
            "suggested_dock_id": 1,
        },
    )
    assert response.status_code == 409


def test_start_at_requires_timezone(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(
        app,
        features={
            "full_access": False,
            "items": [
                {
                    "page_key": "yms",
                    "feature_key": "create_request",
                    "can_read": True,
                    "can_write": True,
                },
                {
                    "page_key": "yms",
                    "feature_key": "view_board",
                    "can_read": True,
                    "can_write": False,
                },
            ],
        },
    )
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(is_client=False, client_id=None, client=None, hide_docks=False),
    )
    response = TestClient(app).post(
        "/api/yms/requests",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-07T15:00:00",
            "duration_minutes": 60,
        },
    )
    assert response.status_code == 422

    captured: list[datetime] = []

    def factory():
        def handler(cmd: object) -> CreateAppointmentResult:
            captured.append(cmd.start_at)  # type: ignore[attr-defined]
            return CreateAppointmentResult(
                number="APT-26-00001",
                status=AppointmentStatus.REQUESTED,
                start_at=cmd.start_at.astimezone(timezone.utc),  # type: ignore[attr-defined]
                end_at=cmd.start_at.astimezone(timezone.utc) + timedelta(hours=1),  # type: ignore[attr-defined]
                site_id=1,
                client_id=10,
                suggested_dock_id=None,
                version=1,
                site_timezone="America/New_York",
            )

        return handler

    monkeypatch.setattr(yms_http, "request_appointment_handler", factory)
    for raw, expected_utc in (
        ("2026-12-07T15:00:00Z", datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)),
        ("2026-12-07T10:00:00-05:00", datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)),
    ):
        captured.clear()
        ok = TestClient(app).post(
            "/api/yms/requests",
            json={
                "site_id": 1,
                "client_id": 10,
                "start_at": raw,
                "duration_minutes": 60,
            },
        )
        assert ok.status_code == 201, ok.text
        assert captured[0].astimezone(timezone.utc) == expected_utc


def _json_forbidden_keys(payload: object, forbidden: set[str]) -> list[str]:
    hits: list[str] = []

    def walk(node: object, path: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                here = f"{path}.{key}" if path else key
                if key in forbidden and value is not None:
                    hits.append(here)
                walk(value, here)
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, f"{path}[{index}]")

    walk(payload, "")
    return hits


def test_client_detail_hides_docks_and_actor_ref(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(
        app,
        user_type="client",
        client_shortname="LANDERS",
        features={
            "full_access": False,
            "items": [
                {
                    "page_key": "yms",
                    "feature_key": "view_board",
                    "can_read": True,
                    "can_write": False,
                }
            ],
        },
    )
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(is_client=True, client_id=10, client=None, hide_docks=True),
    )
    now = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)
    raw = AppointmentDetailRow(
        number="APT-26-00050",
        status=AppointmentStatus.CONFIRMED,
        site_id=1,
        client_id=10,
        client_shortname="LANDERS",
        client_name="Landers",
        direction=Direction.INBOUND,
        start_at=now,
        end_at=now + timedelta(hours=1),
        suggested_dock_id=7,
        dock_id=7,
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
        source=AppointmentSource.MANUAL,
        source_ref=None,
        arrived_late=False,
        arrived_at=None,
        docked_at=None,
        completed_at=None,
        captured_plate=None,
        plate_confidence=None,
        reschedule_count=1,
        version=2,
        status_history=(
            StatusChange(
                from_status=None,
                to_status=AppointmentStatus.CONFIRMED,
                action=AppointmentAction.CREATE,
                reason_code=None,
                comment="internal note",
                occurred_at=now,
                actor_kind=ActorKind.USER,
                actor_ref="user:99",
            ),
        ),
        schedule_history=(
            ScheduleChange(
                previous_start=now,
                previous_end=now + timedelta(hours=1),
                new_start=now + timedelta(hours=2),
                new_end=now + timedelta(hours=3),
                previous_suggested_dock_id=7,
                reason_code="other",
                comment="moved",
                occurred_at=now,
                actor_kind=ActorKind.USER,
                actor_ref="user:99",
            ),
        ),
    )

    def factory():
        def handler(_cmd: object) -> AppointmentDetailResult:
            return AppointmentDetailResult(
                detail=redact_detail(raw),
                state_durations=(),
                allowed_actions=(),
                site_timezone="America/New_York",
            )

        return handler

    monkeypatch.setattr(yms_http, "get_appointment_handler", factory)
    response = TestClient(app).get("/api/yms/appointments/APT-26-00050")
    assert response.status_code == 200
    hits = _json_forbidden_keys(
        response.json(),
        {"suggested_dock_id", "dock_id", "actor_ref", "previous_suggested_dock_id"},
    )
    assert hits == []


def test_client_other_appointment_404(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(
        app,
        user_type="client",
        client_shortname="LANDERS",
        features={
            "full_access": False,
            "items": [
                {
                    "page_key": "yms",
                    "feature_key": "view_board",
                    "can_read": True,
                    "can_write": False,
                }
            ],
        },
    )
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(is_client=True, client_id=10, client=None, hide_docks=True),
    )
    monkeypatch.setattr(
        yms_http,
        "get_appointment_handler",
        _raise_handler(AppointmentNotFound("hidden")),
    )
    response = TestClient(app).get("/api/yms/appointments/APT-26-00099")
    assert response.status_code == 404


def _configure_read_features() -> dict:
    return {
        "full_access": False,
        "items": [
            {
                "page_key": "yms",
                "feature_key": "view_board",
                "can_read": True,
                "can_write": False,
            },
            {
                "page_key": "yms",
                "feature_key": "configure",
                "can_read": True,
                "can_write": False,
            },
        ],
    }


def _configure_write_features() -> dict:
    return {
        "full_access": False,
        "items": [
            {
                "page_key": "yms",
                "feature_key": "view_board",
                "can_read": True,
                "can_write": False,
            },
            {
                "page_key": "yms",
                "feature_key": "configure",
                "can_read": True,
                "can_write": True,
            },
        ],
    }


def test_settings_forbidden_without_configure(app: FastAPI) -> None:
    _auth(
        app,
        features={
            "full_access": False,
            "items": [
                {
                    "page_key": "yms",
                    "feature_key": "view_board",
                    "can_read": True,
                    "can_write": False,
                }
            ],
        },
    )
    response = TestClient(app).get("/api/yms/sites/1/settings")
    assert response.status_code == 403


def test_settings_read_only_cannot_write(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_configure_read_features())
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=False, client_id=None, client=None, hide_docks=False
        ),
    )
    response = TestClient(app).put(
        "/api/yms/sites/1/settings/tolerances",
        json={
            "late_tolerance_minutes": 20,
            "no_show_after_minutes": 40,
            "expected_updated_at": "2026-12-01T12:00:00Z",
        },
    )
    assert response.status_code == 403


def test_settings_client_blocked_by_require_company(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(
        app,
        user_type="client",
        client_shortname="LANDERS",
        features=_configure_write_features(),
    )
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=True, client_id=10, client=None, hide_docks=True
        ),
    )

    def factory():
        from qct.modules.yms.application.scope import YmsForbidden

        def handler(_cmd: object) -> object:
            raise YmsForbidden("clients cannot view site settings")

        return handler

    monkeypatch.setattr(yms_http, "get_site_settings_handler", factory)
    response = TestClient(app).get("/api/yms/sites/1/settings")
    assert response.status_code == 403


def test_settings_active_appointments_409(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_configure_write_features())
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=False, client_id=None, client=None, hide_docks=False
        ),
    )
    monkeypatch.setattr(
        yms_http,
        "update_weekly_hours_handler",
        _raise_handler(ActiveAppointmentsConflict(("APT-26-00001", "APT-26-00002"))),
    )
    days = [
        {
            "weekday": day,
            "is_working": day < 5,
            "opens_at": "08:00" if day < 5 else None,
            "closes_at": "15:00" if day < 5 else None,
        }
        for day in range(7)
    ]
    response = TestClient(app).put(
        "/api/yms/sites/1/settings/weekly-hours",
        json={
            "days": days,
            "expected_updated_at": "2026-12-01T12:00:00Z",
            "confirm": False,
        },
    )
    assert response.status_code == 409
    body = response.json()["detail"]
    assert body["code"] == "active_appointments"
    assert body["numbers"] == ["APT-26-00001", "APT-26-00002"]


def test_settings_config_version_conflict(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_configure_write_features())
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=False, client_id=None, client=None, hide_docks=False
        ),
    )
    monkeypatch.setattr(
        yms_http,
        "update_site_tolerances_handler",
        _raise_handler(ConfigVersionConflict()),
    )
    response = TestClient(app).put(
        "/api/yms/sites/1/settings/tolerances",
        json={
            "late_tolerance_minutes": 20,
            "no_show_after_minutes": 40,
            "expected_updated_at": "2026-12-01T12:00:00Z",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Someone changed this configuration. Reload."


def test_settings_dock_and_closure_not_found_404(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_configure_write_features())
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=False, client_id=None, client=None, hide_docks=False
        ),
    )
    monkeypatch.setattr(
        yms_http,
        "update_dock_settings_handler",
        _raise_handler(DockNotFound("dock 99 not found")),
    )
    response = TestClient(app).patch(
        "/api/yms/sites/1/settings/docks/99",
        json={
            "name": "X",
            "kind": "dock",
            "direction": "inbound",
            "sort_order": 1,
            "is_active": True,
            "out_of_service_note": None,
            "expected_updated_at": "2026-12-01T12:00:00Z",
            "confirm": False,
        },
    )
    assert response.status_code == 404

    monkeypatch.setattr(
        yms_http,
        "remove_closure_handler",
        _raise_handler(ClosureNotFound("closure 99 not found")),
    )
    response = TestClient(app).request(
        "DELETE",
        "/api/yms/sites/1/settings/closures/99",
        json={"expected_updated_at": "2026-12-01T12:00:00Z"},
    )
    assert response.status_code == 404


def test_settings_import_holidays_active_appointments_409(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_configure_write_features())
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=False, client_id=None, client=None, hide_docks=False
        ),
    )
    monkeypatch.setattr(
        yms_http,
        "import_us_holidays_handler",
        _raise_handler(ActiveAppointmentsConflict(("APT-26-00088",))),
    )
    response = TestClient(app).post(
        "/api/yms/sites/1/settings/us-holidays",
        json={
            "year": 2026,
            "dates": ["2026-12-25"],
            "expected_updated_at": "2026-12-01T12:00:00Z",
            "confirm": False,
        },
    )
    assert response.status_code == 409
    body = response.json()["detail"]
    assert body["code"] == "active_appointments"
    assert body["numbers"] == ["APT-26-00088"]
