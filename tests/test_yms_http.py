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
    assert "Reload" in response.json()["detail"]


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
    ):
        response = client.post("/api/yms/requests", json={**base, **patch})
        assert response.status_code == 422, patch
    missing = {key: value for key, value in base.items() if key != "receiving_type"}
    assert client.post("/api/yms/requests", json=missing).status_code == 422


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
