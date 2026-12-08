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
    DirectionNotEnabled,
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


def test_post_appointments_is_removed(app: FastAPI) -> None:
    _auth(app)
    response = TestClient(app).post(
        "/api/yms/appointments",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-03T15:00:00Z",
            "duration_minutes": 60,
            "references": [{"type": "asn", "value": "26000038"}],
            "receiving_type": "return",
            "suggested_dock_id": 1,
        },
    )
    assert response.status_code in (404, 405)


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
            "references": [{"type": "asn", "value": "26000038"}],
            "receiving_type": "return",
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
            "references": [{"type": "asn", "value": "26000038"}],
            "receiving_type": "return",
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
            "references": [{"type": "asn", "value": "26000038"}],
            "receiving_type": "return",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "version_conflict",
        "message": "Someone changed this appointment. Reload.",
    }

    from qct.modules.yms.domain.errors import DockNotAvailable, InvalidTransition

    monkeypatch.setattr(
        yms_http,
        "request_appointment_handler",
        _raise_handler(
            DockNotAvailable("dock 1 is busy with APT-26-09999", busy_with="APT-26-09999")
        ),
    )
    response = TestClient(app).post(
        "/api/yms/requests",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-03T15:00:00Z",
            "duration_minutes": 60,
            "references": [{"type": "asn", "value": "26000038"}],
            "receiving_type": "return",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "dock_busy",
        "message": "dock 1 is busy with APT-26-09999",
        "numbers": ["APT-26-09999"],
    }

    monkeypatch.setattr(
        yms_http,
        "request_appointment_handler",
        _raise_handler(InvalidTransition("cannot reject from confirmed")),
    )
    response = TestClient(app).post(
        "/api/yms/requests",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-03T15:00:00Z",
            "duration_minutes": 60,
            "references": [{"type": "asn", "value": "26000038"}],
            "receiving_type": "return",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "invalid_transition",
        "message": "cannot reject from confirmed",
    }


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
            "references": [{"type": "asn", "value": "26000038"}],
            "receiving_type": "return",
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
                "references": [{"type": "asn", "value": "26000038"}],
                "receiving_type": "return",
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
            "min_appointment_minutes": 30,
            "duration_step_minutes": 30,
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
            "min_appointment_minutes": 30,
            "duration_step_minutes": 30,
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


def _features(*items: tuple[str, bool]) -> dict:
    return {
        "full_access": False,
        "items": [
            {"page_key": "yms", "feature_key": key, "can_read": True, "can_write": write}
            for key, write in items
        ],
    }


def _staff_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=False, client_id=None, client=None, hide_docks=False
        ),
    )


def test_me_staff_is_not_client(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(app, features=_features(("view_board", True), ("modify", True)))
    _staff_scope(monkeypatch)
    response = TestClient(app).get("/api/yms/me")
    assert response.status_code == 200
    assert response.json() == {
        "is_client": False,
        "client_id": None,
        "shortname": None,
        "name": None,
        "enabled_actions": ["modify", "view_board"],
    }


def test_me_client_returns_resolved_scope(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(
        app,
        user_type="client",
        client_shortname="LANDERS",
        features=_features(("view_board", False), ("create_request", True), ("update_driver", True)),
    )
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=True,
            client_id=10,
            client=SimpleNamespace(id=10, shortname="LANDERS", name="Landers"),
            hide_docks=True,
        ),
    )
    body = TestClient(app).get("/api/yms/me").json()
    assert body["is_client"] is True
    assert (body["client_id"], body["shortname"], body["name"]) == (10, "LANDERS", "Landers")
    assert body["enabled_actions"] == ["create_request", "update_driver", "view_board"]


def test_me_full_access_lists_all_active_yms_features(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features={"full_access": True, "items": []})
    _staff_scope(monkeypatch)
    monkeypatch.setattr(
        yms_http,
        "list_feature_catalog",
        lambda assignable_only=False: [
            {"page_key": "yms", "feature_key": "view_board"},
            {"page_key": "yms", "feature_key": "approve"},
            {"page_key": "yms", "feature_key": "reject"},
            {"page_key": "warehouse", "feature_key": "overview"},
        ],
    )
    body = TestClient(app).get("/api/yms/me").json()
    assert body["enabled_actions"] == ["approve", "reject", "view_board"]


def test_me_client_not_configured_is_403(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    from qct.modules.yms.application.scope import YmsClientNotConfigured

    _auth(app, user_type="client")

    def boom(_actor: object) -> None:
        raise YmsClientNotConfigured("yms client not configured for this user")

    monkeypatch.setattr(yms_http, "resolve_actor_scope", boom)
    response = TestClient(app).get("/api/yms/me")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "yms_client_not_configured"


def test_schema_missing_message(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    from qct.core.db.schema_guard import SchemaMissingError

    _auth(app)

    def boom(_actor: object) -> None:
        raise SchemaMissingError(["yms.site"])

    monkeypatch.setattr(yms_http, "resolve_actor_scope", boom)
    response = TestClient(app).get("/api/yms/me")
    assert response.status_code == 503
    assert response.json()["detail"] == "YMS schema is missing. Apply the pending YMS migrations."


def test_request_validation_rules(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(app, features=_features(("create_request", True)))
    _staff_scope(monkeypatch)
    base = {
        "site_id": 1,
        "client_id": 10,
        "start_at": "2026-12-07T15:00:00Z",
        "duration_minutes": 60,
        "references": [{"type": "asn", "value": "1"}],
        "receiving_type": "normal",
        "material_type": "pallets",
        "expected_pallets": 2,
    }
    client = TestClient(app)
    for patch in (
        {"references": []},
        {"references": [{"type": "booking", "value": "B1"}]},
        {"receiving_type": "other"},
        {"material_type": "boxes"},
        {"duration_minutes": 5},
        {"vehicle_type": "Pickup"},
        {"vehicle_type": "Van"},
    ):
        response = client.post("/api/yms/requests", json={**base, **patch})
        assert response.status_code == 422, patch
    missing = {key: value for key, value in base.items() if key != "receiving_type"}
    assert client.post("/api/yms/requests", json=missing).status_code == 422


def test_request_accepts_vehicle_type_code_and_null(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_features(("create_request", True)))
    _staff_scope(monkeypatch)
    captured: list[object] = []

    def factory():
        def handler(cmd: object) -> CreateAppointmentResult:
            captured.append(cmd)
            return CreateAppointmentResult(
                number="APT-26-00001",
                status=AppointmentStatus.REQUESTED,
                start_at=datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc),
                end_at=datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc),
                site_id=1,
                client_id=10,
                suggested_dock_id=None,
                version=1,
                site_timezone="America/New_York",
            )

        return handler

    monkeypatch.setattr(yms_http, "request_appointment_handler", factory)
    client = TestClient(app)
    base = {
        "site_id": 1,
        "client_id": 10,
        "start_at": "2026-12-07T15:00:00Z",
        "duration_minutes": 60,
        "references": [{"type": "asn", "value": "26000038"}],
        "receiving_type": "return",
    }
    ok = client.post("/api/yms/requests", json={**base, "vehicle_type": "dry_van_53"})
    assert ok.status_code == 201, ok.text
    assert captured[-1].vehicle_type == "dry_van_53"  # type: ignore[attr-defined]
    null_ok = client.post("/api/yms/requests", json={**base, "vehicle_type": None})
    assert null_ok.status_code == 201, null_ok.text
    assert captured[-1].vehicle_type is None  # type: ignore[attr-defined]


def test_detail_returns_legacy_vehicle_type(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qct.modules.yms.application.dto import AppointmentDetailResult, AppointmentDetailRow
    from qct.modules.yms.domain.cargo import ReceivingType
    from qct.modules.yms.domain.status import AppointmentAction

    _auth(app)
    _staff_scope(monkeypatch)
    detail = AppointmentDetailRow(
        number="APT-26-00050",
        status=AppointmentStatus.CONFIRMED,
        site_id=1,
        client_id=10,
        client_shortname="LANDERS",
        client_name="Landers",
        direction=Direction.INBOUND,
        start_at=datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc),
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

    def factory():
        return lambda _query: AppointmentDetailResult(
            detail=detail,
            state_durations=(),
            allowed_actions=(AppointmentAction.CANCEL,),
            site_timezone="America/New_York",
        )

    monkeypatch.setattr(yms_http, "get_appointment_handler", factory)
    response = TestClient(app).get("/api/yms/appointments/APT-26-00050")
    assert response.status_code == 200, response.text
    assert response.json()["vehicle_type"] == "Van"


def test_board_includes_plate_and_vehicle_type(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import date as date_cls

    from qct.modules.yms.application.dto import BoardAppointmentRow, DockBoardResult
    from qct.modules.yms.domain.board_kpis import BoardKpis

    _auth(app)
    _staff_scope(monkeypatch)
    start = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    row = BoardAppointmentRow(
        number="APT-26-00200",
        status=AppointmentStatus.CONFIRMED,
        start_at=start,
        end_at=start + timedelta(hours=1),
        suggested_dock_id=1,
        dock_id=None,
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
        plate="XYZ999",
        vehicle_type="container_40",
    )

    def board_factory():
        return lambda _query: DockBoardResult(
            site_id=1,
            site_timezone="America/New_York",
            site_late_tolerance_minutes=15,
            site_no_show_after_minutes=30,
            day=date_cls(2026, 12, 7),
            is_today=False,
            window_start_utc=None,
            window_end_utc=None,
            docks=(),
            request_lane=(),
            appointments=(row,),
            kpis=BoardKpis(
                appointments_today=1,
                pending_requests=0,
                at_dock_now=0,
                completed_today=0,
                late_count=0,
                over_time_count=0,
            ),
            closure_reason=None,
        )

    monkeypatch.setattr(yms_http, "get_dock_board_handler", board_factory)
    response = TestClient(app).get("/api/yms/board", params={"site_id": 1, "date": "2026-12-07"})
    assert response.status_code == 200, response.text
    appt = response.json()["appointments"][0]
    assert appt["plate"] == "XYZ999"
    assert appt["vehicle_type"] == "container_40"


def test_board_includes_current_appointment(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import date as date_cls

    from qct.modules.yms.application.dto import (
        BoardAppointmentRow,
        DockBoardDockView,
        DockBoardResult,
    )
    from qct.modules.yms.domain.board_kpis import BoardKpis
    from qct.modules.yms.domain.dock import DockDirection, DockKind
    from qct.modules.yms.domain.dock_live import DockLiveState

    _auth(app)
    _staff_scope(monkeypatch)
    start = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)
    current = BoardAppointmentRow(
        number="APT-26-00050",
        status=AppointmentStatus.AT_DOCK,
        start_at=start,
        end_at=start + timedelta(hours=1),
        suggested_dock_id=1,
        dock_id=1,
        client_id=10,
        client_shortname="LANDERS",
        client_name="Landers",
        references=(),
        reschedule_count=0,
        arrived_late=False,
        arrived_at=start,
        docked_at=start,
        completed_at=None,
        direction=Direction.INBOUND,
        source=AppointmentSource.MANUAL,
        plate="GATE99",
        vehicle_type="dry_van_53",
    )

    def board_factory():
        return lambda _query: DockBoardResult(
            site_id=1,
            site_timezone="America/New_York",
            site_late_tolerance_minutes=15,
            site_no_show_after_minutes=30,
            day=date_cls(2026, 12, 7),
            is_today=True,
            window_start_utc=None,
            window_end_utc=None,
            docks=(
                DockBoardDockView(
                    id=1,
                    code="D1",
                    name="Dock 1",
                    direction=DockDirection.INBOUND,
                    is_active=True,
                    out_of_service_note=None,
                    live_state=DockLiveState.IN_OPERATION,
                    current_number=current.number,
                    next_number=None,
                    minutes_in_operation=40,
                    appointments=(),
                    kind=DockKind.DOCK,
                    current_appointment=current,
                ),
            ),
            request_lane=(),
            appointments=(),
            kpis=BoardKpis(
                appointments_today=0,
                pending_requests=0,
                at_dock_now=1,
                completed_today=0,
                late_count=0,
                over_time_count=0,
            ),
            closure_reason=None,
        )

    monkeypatch.setattr(yms_http, "get_dock_board_handler", board_factory)
    response = TestClient(app).get("/api/yms/board", params={"site_id": 1, "date": "2026-12-07"})
    assert response.status_code == 200, response.text
    dock = response.json()["docks"][0]
    assert dock["current_appointment"] is not None
    assert dock["current_appointment"]["number"] == "APT-26-00050"
    assert dock["current_appointment"]["plate"] == "GATE99"
    assert dock["appointments"] == []


def test_request_passes_cargo_to_command(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(app, features=_features(("create_request", True)))
    _staff_scope(monkeypatch)
    captured: list[object] = []

    def factory():
        def handler(cmd: object) -> CreateAppointmentResult:
            captured.append(cmd)
            return CreateAppointmentResult(
                number="APT-26-00001",
                status=AppointmentStatus.REQUESTED,
                start_at=datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc),
                end_at=datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc),
                site_id=1,
                client_id=10,
                suggested_dock_id=None,
                version=1,
                site_timezone="America/New_York",
            )

        return handler

    monkeypatch.setattr(yms_http, "request_appointment_handler", factory)
    response = TestClient(app).post(
        "/api/yms/requests",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-07T15:00:00Z",
            "duration_minutes": 60,
            "references": [{"type": "po", "value": "PO-9"}],
            "receiving_type": "normal",
            "material_type": "cartons",
            "expected_cartons": 12,
        },
    )
    assert response.status_code == 201, response.text
    cmd = captured[0]
    assert cmd.receiving_type.value == "normal"  # type: ignore[attr-defined]
    assert cmd.material_type.value == "cartons"  # type: ignore[attr-defined]
    assert cmd.quantity == 12  # type: ignore[attr-defined]


def test_slots_ends_smoke(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(app, features=_features(("create_request", False)))
    _staff_scope(monkeypatch)
    end = datetime(2026, 12, 7, 15, 30, tzinfo=timezone.utc)

    def factory():
        return lambda _query: (end,)

    monkeypatch.setattr(yms_http, "get_available_ends_handler", factory)
    response = TestClient(app).get(
        "/api/yms/slots/ends",
        params={"site_id": 1, "date": "2026-12-07", "start_at": "2026-12-07T15:00:00Z"},
    )
    assert response.status_code == 200
    assert response.json() == [{"end_at": "2026-12-07T15:30:00Z"}]
    assert "total;dur=" in response.headers.get("Server-Timing", "")


def test_board_slots_and_ends_include_server_timing(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import date as date_cls

    from qct.modules.yms.application.dto import DockBoardResult
    from qct.modules.yms.domain.board_kpis import BoardKpis

    _auth(app)
    _staff_scope(monkeypatch)

    def board_factory():
        return lambda _query: DockBoardResult(
            site_id=1,
            site_timezone="America/New_York",
            site_late_tolerance_minutes=15,
            site_no_show_after_minutes=30,
            day=date_cls(2026, 12, 7),
            is_today=False,
            window_start_utc=None,
            window_end_utc=None,
            docks=(),
            request_lane=(),
            appointments=(),
            kpis=BoardKpis(
                appointments_today=0,
                pending_requests=0,
                at_dock_now=0,
                completed_today=0,
                late_count=0,
                over_time_count=0,
            ),
            closure_reason="Holiday",
        )

    monkeypatch.setattr(yms_http, "get_dock_board_handler", board_factory)
    monkeypatch.setattr(
        yms_http,
        "get_available_slots_handler",
        lambda: (lambda _q: ()),
    )
    monkeypatch.setattr(
        yms_http,
        "get_available_ends_handler",
        lambda: (lambda _q: ()),
    )

    board = TestClient(app).get("/api/yms/board", params={"site_id": 1, "date": "2026-12-07"})
    slots = TestClient(app).get(
        "/api/yms/slots",
        params={"site_id": 1, "date": "2026-12-07", "duration_minutes": 30},
    )
    ends = TestClient(app).get(
        "/api/yms/slots/ends",
        params={"site_id": 1, "date": "2026-12-07", "start_at": "2026-12-07T15:00:00Z"},
    )
    assert board.status_code == 200, board.text
    assert slots.status_code == 200, slots.text
    assert ends.status_code == 200, ends.text
    for response in (board, slots, ends):
        assert "total;dur=" in response.headers.get("Server-Timing", "")


def test_slots_ends_requires_create_request(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(app, features=_features(("view_board", False)))
    _staff_scope(monkeypatch)
    response = TestClient(app).get(
        "/api/yms/slots/ends",
        params={"site_id": 1, "date": "2026-12-07", "start_at": "2026-12-07T15:00:00Z"},
    )
    assert response.status_code == 403


def _driver_detail() -> AppointmentDetailResult:
    now = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)
    raw = AppointmentDetailRow(
        number="APT-26-00060",
        status=AppointmentStatus.REQUESTED,
        site_id=1,
        client_id=10,
        client_shortname="LANDERS",
        client_name="Landers",
        direction=Direction.INBOUND,
        start_at=now,
        end_at=now + timedelta(hours=1),
        suggested_dock_id=None,
        dock_id=None,
        references=(),
        notify_emails=(),
        notes=None,
        carrier=None,
        vehicle_type=None,
        container_or_trailer=None,
        plate="ABC123",
        driver_name="Ann",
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
        version=2,
        status_history=(),
        schedule_history=(),
    )
    return AppointmentDetailResult(
        detail=raw,
        state_durations=(),
        allowed_actions=(),
        site_timezone="America/New_York",
    )


def test_patch_driver_returns_refetched_detail(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_features(("create_request", True)))
    _staff_scope(monkeypatch)
    captured: list[object] = []

    def update_factory():
        def handler(cmd: object) -> None:
            captured.append(cmd)

        return handler

    monkeypatch.setattr(yms_http, "update_driver_handler", update_factory)
    monkeypatch.setattr(
        yms_http, "get_appointment_handler", lambda: (lambda _q: _driver_detail())
    )
    response = TestClient(app).patch(
        "/api/yms/appointments/APT-26-00060/driver",
        json={"driver_name": " Ann ", "driver_phone": "", "plate": "ABC123", "version": 1},
    )
    assert response.status_code == 200, response.text
    assert response.json()["version"] == 2
    cmd = captured[0]
    assert cmd.driver_name == "Ann"  # type: ignore[attr-defined]
    assert cmd.driver_phone is None  # type: ignore[attr-defined]
    assert cmd.expected_version == 1  # type: ignore[attr-defined]


def test_patch_driver_permission_and_conflicts(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qct.modules.yms.application.scope import YmsForbidden
    from qct.modules.yms.domain.errors import InvalidTransition

    _auth(app, features=_features(("view_board", False)))
    _staff_scope(monkeypatch)
    payload = {"driver_name": "A", "driver_phone": None, "plate": None, "version": 1}
    url = "/api/yms/appointments/APT-26-00060/driver"
    for exc, code in (
        (YmsForbidden("update_driver write required"), 403),
        (VersionConflict("x"), 409),
        (InvalidTransition("driver can only be updated in requested or confirmed"), 409),
        (AppointmentNotFound("missing"), 404),
    ):
        monkeypatch.setattr(yms_http, "update_driver_handler", _raise_handler(exc))
        assert TestClient(app).patch(url, json=payload).status_code == code
    del payload["version"]
    assert TestClient(app).patch(url, json=payload).status_code == 422


def test_tolerances_require_duration_fields(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(app, features=_configure_write_features())
    _staff_scope(monkeypatch)
    response = TestClient(app).put(
        "/api/yms/sites/1/settings/tolerances",
        json={
            "late_tolerance_minutes": 20,
            "no_show_after_minutes": 40,
            "min_appointment_minutes": 10,
            "duration_step_minutes": 30,
            "expected_updated_at": "2026-12-01T12:00:00Z",
        },
    )
    assert response.status_code == 422

def test_office_write_routes_return_detail(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    _auth(app, features=_features(
        ("approve", True), ("reject", True), ("cancel", True),
        ("reschedule", True), ("modify", True), ("view_board", True),
    ))
    _staff_scope(monkeypatch)
    captured: list[tuple[str, object]] = []

    def _noop_factory(name: str):
        def factory():
            def handler(cmd: object) -> None:
                captured.append((name, cmd))
            return handler
        return factory

    monkeypatch.setattr(yms_http, "approve_appointment_handler", _noop_factory("approve"))
    monkeypatch.setattr(yms_http, "reject_appointment_handler", _noop_factory("reject"))
    monkeypatch.setattr(yms_http, "cancel_appointment_handler", _noop_factory("cancel"))
    monkeypatch.setattr(yms_http, "reschedule_appointment_handler", _noop_factory("reschedule"))
    monkeypatch.setattr(yms_http, "modify_appointment_handler", _noop_factory("modify"))
    monkeypatch.setattr(
        yms_http, "get_appointment_handler", lambda: (lambda _q: _driver_detail())
    )

    client = TestClient(app)
    number = "APT-26-00060"
    assert client.post(
        f"/api/yms/appointments/{number}/approve",
        json={"version": 1, "suggested_dock_id": 3, "comment": " ok "},
    ).status_code == 200
    assert captured[-1][0] == "approve"
    assert captured[-1][1].suggested_dock_id == 3  # type: ignore[attr-defined]
    assert captured[-1][1].comment == "ok"  # type: ignore[attr-defined]
    assert captured[-1][1].expected_version == 1  # type: ignore[attr-defined]

    assert client.post(
        f"/api/yms/appointments/{number}/reject",
        json={"version": 1, "reason_code": "capacity", "comment": None},
    ).status_code == 200
    assert client.post(
        f"/api/yms/appointments/{number}/cancel",
        json={"version": 1, "reason_code": "capacity"},
    ).status_code == 200
    assert client.post(
        f"/api/yms/appointments/{number}/reschedule",
        json={
            "version": 1,
            "start_at": "2026-12-03T17:00:00Z",
            "duration_minutes": 60,
            "reason_code": "capacity",
            "suggested_dock_id": 2,
        },
    ).status_code == 200
    assert client.patch(
        f"/api/yms/appointments/{number}",
        json={"version": 1, "carrier": "Acme", "quantity": 12},
    ).status_code == 200
    modify_cmd = next(cmd for name, cmd in captured if name == "modify")
    assert "carrier" in modify_cmd.fields_set  # type: ignore[attr-defined]
    assert "quantity" in modify_cmd.fields_set  # type: ignore[attr-defined]
    assert modify_cmd.carrier == "Acme"  # type: ignore[attr-defined]
    assert modify_cmd.quantity == 12  # type: ignore[attr-defined]


def test_dock_options_route(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    from qct.modules.yms.application.dto import DockOptionView

    _auth(app, features=_features(("approve", True)))
    _staff_scope(monkeypatch)

    def factory():
        def handler(_q: object) -> tuple:
            return (
                DockOptionView(
                    dock_id=1,
                    code="D-01",
                    kind="dock",
                    direction="inbound",
                    is_active=True,
                    out_of_service_note=None,
                    can_serve=True,
                    available=True,
                    busy_with=None,
                ),
            )
        return handler

    monkeypatch.setattr(yms_http, "get_dock_options_handler", factory)
    response = TestClient(app).get("/api/yms/appointments/APT-26-00060/dock-options")
    assert response.status_code == 200
    body = response.json()
    assert body[0]["dock_id"] == 1
    assert body[0]["available"] is True


def test_client_forbidden_on_office_routes(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    from qct.modules.yms.application.scope import YmsForbidden

    _auth(
        app,
        user_type="client",
        client_shortname="LANDERS",
        features=_features(
            ("approve", True), ("reject", True), ("reschedule", True),
            ("modify", True), ("view_board", True),
        ),
    )
    monkeypatch.setattr(
        yms_http,
        "resolve_actor_scope",
        lambda _actor: SimpleNamespace(
            is_client=True, client_id=10, client=None, hide_docks=True
        ),
    )
    for name in (
        "approve_appointment_handler",
        "reject_appointment_handler",
        "reschedule_appointment_handler",
        "modify_appointment_handler",
        "check_in_appointment_handler",
        "dock_in_appointment_handler",
        "complete_appointment_handler",
        "mark_no_show_appointment_handler",
        "revert_appointment_handler",
        "get_dock_options_handler",
    ):
        monkeypatch.setattr(yms_http, name, _raise_handler(YmsForbidden("clients cannot")))

    client = TestClient(app)
    number = "APT-26-00060"
    assert client.post(
        f"/api/yms/appointments/{number}/approve",
        json={"version": 1, "suggested_dock_id": 1},
    ).status_code == 403
    assert client.post(
        f"/api/yms/appointments/{number}/reject",
        json={"version": 1, "reason_code": "capacity"},
    ).status_code == 403
    assert client.post(
        f"/api/yms/appointments/{number}/reschedule",
        json={
            "version": 1,
            "start_at": "2026-12-03T17:00:00Z",
            "duration_minutes": 60,
            "reason_code": "capacity",
        },
    ).status_code == 403
    assert client.patch(
        f"/api/yms/appointments/{number}",
        json={"version": 1, "carrier": "X"},
    ).status_code == 403
    assert client.post(
        f"/api/yms/appointments/{number}/check-in",
        json={"version": 1},
    ).status_code == 403
    assert client.post(
        f"/api/yms/appointments/{number}/dock-in",
        json={"version": 1, "dock_id": 1},
    ).status_code == 403
    assert client.post(
        f"/api/yms/appointments/{number}/complete",
        json={"version": 1},
    ).status_code == 403
    assert client.post(
        f"/api/yms/appointments/{number}/no-show",
        json={"version": 1, "reason_code": "capacity"},
    ).status_code == 403
    assert client.post(
        f"/api/yms/appointments/{number}/revert",
        json={"version": 1, "reason_code": "capacity"},
    ).status_code == 403
    assert client.get(f"/api/yms/appointments/{number}/dock-options").status_code == 403


def test_create_direction_default_and_outbound_422(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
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
                }
            ],
        },
    )
    _staff_scope(monkeypatch)
    captured: list[object] = []

    def factory():
        def handler(cmd: object) -> CreateAppointmentResult:
            captured.append(cmd)
            if cmd.direction is Direction.OUTBOUND:  # type: ignore[attr-defined]
                raise DirectionNotEnabled("outbound not enabled")
            return CreateAppointmentResult(
                number="APT-26-00001",
                status=AppointmentStatus.REQUESTED,
                start_at=datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc),
                end_at=datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc),
                site_id=1,
                client_id=10,
                suggested_dock_id=1,
                version=1,
                site_timezone="America/New_York",
            )

        return handler

    monkeypatch.setattr(yms_http, "request_appointment_handler", factory)
    payload = {
        "site_id": 1,
        "client_id": 10,
        "start_at": "2026-12-07T15:00:00Z",
        "duration_minutes": 60,
        "references": [{"type": "asn", "value": "26000038"}],
        "receiving_type": "return",
    }
    ok = TestClient(app).post("/api/yms/requests", json=payload)
    assert ok.status_code == 201, ok.text
    assert captured[-1].direction is Direction.INBOUND  # type: ignore[attr-defined]
    assert ok.json()["suggested_dock_id"] == 1

    bad = TestClient(app).post(
        "/api/yms/requests", json={**payload, "direction": "outbound"}
    )
    assert bad.status_code == 422


def test_slots_and_ends_pass_direction(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_features(("create_request", True)))
    _staff_scope(monkeypatch)
    captured: list[object] = []

    def slots_factory():
        def handler(query: object) -> tuple:
            captured.append(("slots", query))
            return ()

        return handler

    def ends_factory():
        def handler(query: object) -> tuple:
            captured.append(("ends", query))
            return ()

        return handler

    monkeypatch.setattr(yms_http, "get_available_slots_handler", slots_factory)
    monkeypatch.setattr(yms_http, "get_available_ends_handler", ends_factory)

    client = TestClient(app)
    assert (
        client.get(
            "/api/yms/slots",
            params={"site_id": 1, "date": "2026-12-07", "duration_minutes": 60},
        ).status_code
        == 200
    )
    assert captured[-1][0] == "slots"
    assert captured[-1][1].direction is Direction.INBOUND  # type: ignore[attr-defined]

    assert (
        client.get(
            "/api/yms/slots",
            params={
                "site_id": 1,
                "date": "2026-12-07",
                "duration_minutes": 60,
                "direction": "outbound",
            },
        ).status_code
        == 200
    )
    assert captured[-1][1].direction is Direction.OUTBOUND  # type: ignore[attr-defined]

    assert (
        client.get(
            "/api/yms/slots/ends",
            params={
                "site_id": 1,
                "date": "2026-12-07",
                "start_at": "2026-12-07T15:00:00Z",
                "direction": "inbound",
            },
        ).status_code
        == 200
    )
    assert captured[-1][0] == "ends"
    assert captured[-1][1].direction is Direction.INBOUND  # type: ignore[attr-defined]


def test_create_no_dock_available_409(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(app, features=_features(("create_request", True)))
    _staff_scope(monkeypatch)
    monkeypatch.setattr(
        yms_http,
        "request_appointment_handler",
        _raise_handler(DockNotAvailable("No docks are free at that time.")),
    )
    response = TestClient(app).post(
        "/api/yms/requests",
        json={
            "site_id": 1,
            "client_id": 10,
            "start_at": "2026-12-07T15:00:00Z",
            "duration_minutes": 60,
            "references": [{"type": "asn", "value": "26000038"}],
            "receiving_type": "return",
        },
    )
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "no_dock_available"
    assert detail["message"] == "No docks are free at that time."


def test_yard_write_routes_return_detail(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _auth(
        app,
        features=_features(
            ("check_in", True),
            ("dock_in", True),
            ("complete", True),
            ("mark_no_show", True),
            ("revert_status", True),
            ("view_board", True),
        ),
    )
    _staff_scope(monkeypatch)
    captured: list[tuple[str, object]] = []

    def _noop_factory(name: str):
        def factory():
            def handler(cmd: object) -> None:
                captured.append((name, cmd))

            return handler

        return factory

    monkeypatch.setattr(yms_http, "check_in_appointment_handler", _noop_factory("check_in"))
    monkeypatch.setattr(yms_http, "dock_in_appointment_handler", _noop_factory("dock_in"))
    monkeypatch.setattr(yms_http, "complete_appointment_handler", _noop_factory("complete"))
    monkeypatch.setattr(
        yms_http, "mark_no_show_appointment_handler", _noop_factory("no_show")
    )
    monkeypatch.setattr(yms_http, "revert_appointment_handler", _noop_factory("revert"))
    monkeypatch.setattr(
        yms_http, "get_appointment_handler", lambda: (lambda _q: _driver_detail())
    )

    client = TestClient(app)
    number = "APT-26-00060"
    assert (
        client.post(
            f"/api/yms/appointments/{number}/check-in",
            json={"version": 1, "observed_plate": " XYZ ", "comment": " ok "},
        ).status_code
        == 200
    )
    assert captured[-1][0] == "check_in"
    assert captured[-1][1].observed_plate == "XYZ"  # type: ignore[attr-defined]
    assert captured[-1][1].comment == "ok"  # type: ignore[attr-defined]

    assert (
        client.post(
            f"/api/yms/appointments/{number}/dock-in",
            json={"version": 1, "dock_id": 2},
        ).status_code
        == 200
    )
    assert captured[-1][1].dock_id == 2  # type: ignore[attr-defined]

    assert (
        client.post(
            f"/api/yms/appointments/{number}/complete",
            json={"version": 1},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/yms/appointments/{number}/no-show",
            json={"version": 1, "reason_code": "capacity"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/yms/appointments/{number}/revert",
            json={"version": 1, "reason_code": "capacity"},
        ).status_code
        == 200
    )

    purpose_captured: list[object] = []

    def dock_opts_factory():
        def handler(query: object) -> tuple:
            purpose_captured.append(query)
            return ()

        return handler

    monkeypatch.setattr(yms_http, "get_dock_options_handler", dock_opts_factory)
    assert (
        client.get(
            f"/api/yms/appointments/{number}/dock-options",
            params={"purpose": "dock_in"},
        ).status_code
        == 200
    )
    assert purpose_captured[-1].purpose == "dock_in"  # type: ignore[attr-defined]
