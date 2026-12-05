"""Tests for admin user validation helpers."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.app.dependencies import require_users_admin
from api.app.routers.admin_users import router as admin_users_router
from services.admin_users import ASSIGNABLE_PROFILES, _profile_user_type


class AdminUsersValidationTests(unittest.TestCase):
    def test_assignable_profiles_phase_a(self) -> None:
        self.assertEqual(
            ASSIGNABLE_PROFILES,
            ("company_admin", "company_analyst", "client_viewer"),
        )
        self.assertNotIn("company_viewer", ASSIGNABLE_PROFILES)

    def test_profile_user_type_mapping(self) -> None:
        self.assertEqual(_profile_user_type("company_admin"), "company")
        self.assertEqual(_profile_user_type("company_analyst"), "company")
        self.assertEqual(_profile_user_type("client_viewer"), "client")

    @patch("services.admin_users.list_active_clients")
    def test_validate_client_shortname(self, mock_clients) -> None:
        from services.admin_users import validate_client_shortname

        mock_clients.return_value = [
            type("C", (), {"short_name": "LANDERS", "name": None, "dashboard_count": 1})()
        ]
        self.assertTrue(validate_client_shortname("landers"))
        self.assertFalse(validate_client_shortname("UNKNOWN"))

    @patch("services.admin_users.issue_auth_code", return_value="123456")
    @patch("services.admin_users.list_users")
    def test_resend_user_invite_rejects_activated_user(self, mock_list, mock_issue) -> None:
        from datetime import datetime, timezone

        from services.admin_users import resend_user_invite

        mock_list.return_value = [
            type(
                "U",
                (),
                {
                    "id": 7,
                    "is_active": True,
                    "last_login_at": datetime.now(timezone.utc),
                },
            )()
        ]
        with self.assertRaises(ValueError) as ctx:
            resend_user_invite(7)
        self.assertIn("already activated", str(ctx.exception))
        mock_issue.assert_not_called()

    @patch("services.admin_users.issue_auth_code", return_value="123456")
    @patch("services.admin_users.list_users")
    def test_resend_user_invite_issues_code_for_pending_user(self, mock_list, mock_issue) -> None:
        from services.admin_users import resend_user_invite

        pending = type("U", (), {"id": 8, "is_active": True, "last_login_at": None})()
        mock_list.return_value = [pending]
        record, code = resend_user_invite(8)
        self.assertIs(record, pending)
        self.assertEqual(code, "123456")
        mock_issue.assert_called_once_with(8, purpose="invite", eng=None)

    @patch("api.app.routers.admin_users.ensure_admin_users_schema")
    @patch("api.app.routers.admin_users._fetch_profile_by_id")
    def test_admin_router_rejects_disallowed_yms_feature_for_client(
        self, mock_profile, mock_bootstrap
    ) -> None:
        del mock_bootstrap
        mock_profile.return_value = type("P", (), {"name": "client_viewer"})()
        app = FastAPI()
        app.include_router(admin_users_router, prefix="/api")
        app.dependency_overrides[require_users_admin] = lambda: type(
            "Auth", (), {"user": type("U", (), {"id": 1})()}
        )()
        response = TestClient(app).patch(
            "/api/admin/users/7",
            json={
                "profileId": 3,
                "features": [
                    {
                        "pageKey": "yms",
                        "featureKey": "approve",
                        "canRead": True,
                        "canWrite": True,
                    }
                ],
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("approve", response.json()["detail"])

    def test_create_client_viewer_without_features_leaves_no_yms_rows(self) -> None:
        from sqlalchemy import create_engine, event, text
        from sqlalchemy.pool import StaticPool

        from services.admin_users import create_user_with_invite
        from services.user_features import get_user_feature_rows, resolve_effective_features

        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def _sqlite_now(dbapi_conn, _connection_record) -> None:  # noqa: ANN001
            dbapi_conn.create_function("now", 0, lambda: "2026-01-01T00:00:00Z")

        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE app_profiles (
                        id INTEGER PRIMARY KEY,
                        name TEXT NOT NULL,
                        is_active BOOLEAN NOT NULL DEFAULT 1
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        email TEXT NOT NULL,
                        password_hash TEXT NOT NULL,
                        user_type TEXT NOT NULL,
                        client_shortname TEXT,
                        profile_id INTEGER,
                        first_name TEXT,
                        last_name TEXT,
                        is_active BOOLEAN NOT NULL DEFAULT 1,
                        last_login_at TEXT,
                        created_at TEXT,
                        updated_at TEXT
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_user_feature_access (
                        user_id INTEGER NOT NULL,
                        page_key TEXT NOT NULL,
                        feature_key TEXT NOT NULL,
                        can_read BOOLEAN NOT NULL,
                        can_write BOOLEAN NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_feature_catalog (
                        page_key TEXT NOT NULL,
                        feature_key TEXT NOT NULL,
                        href TEXT,
                        allow_write BOOLEAN NOT NULL,
                        admin_only BOOLEAN NOT NULL,
                        is_active BOOLEAN NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text("INSERT INTO app_profiles (id, name, is_active) VALUES (3, 'client_viewer', 1)")
            )

        profile = type(
            "P",
            (),
            {
                "id": 3,
                "name": "client_viewer",
                "display_name_es": "Cliente",
                "display_name_en": "Client",
            },
        )()
        fake_record = type(
            "U",
            (),
            {
                "id": 1,
                "email": "client@example.com",
                "first_name": "Ana",
                "last_name": "Client",
                "user_type": "client",
                "client_shortname": "LANDERS",
                "is_active": True,
                "profile_id": 3,
                "profile_name": "client_viewer",
                "profile_display_es": "Cliente",
                "profile_display_en": "Client",
                "last_login_at": None,
                "created_at": None,
                "features": (),
            },
        )()

        with (
            patch("services.admin_users.find_user_by_email", return_value=None),
            patch("services.admin_users._validate_user_fields", return_value=("client", "LANDERS")),
            patch("services.admin_users._resolve_profile", return_value=profile),
            patch("services.admin_users.hash_password", return_value="hash"),
            patch("services.admin_users.issue_auth_code", return_value="123456"),
            patch("services.admin_users.list_users", return_value=[fake_record]),
            patch(
                "services.admin_users.list_active_clients",
                return_value=[
                    type("C", (), {"short_name": "LANDERS", "name": "Landers", "dashboard_count": 1})()
                ],
            ),
            patch("services.admin_users.engine", engine),
        ):
            record, _code, _warning = create_user_with_invite(
                email="client@example.com",
                first_name="Ana",
                last_name="Client",
                profile_id=3,
                client_shortname="LANDERS",
                features=None,
                eng=engine,
            )

        self.assertEqual(record.id, 1)
        self.assertEqual(get_user_feature_rows(1, engine=engine), [])
        resolved = resolve_effective_features(
            user_type="client",
            profile_key="client_viewer",
            user_id=1,
            engine=engine,
        )
        keys = {(item["page_key"], item["feature_key"]) for item in resolved["items"]}
        self.assertIn(("yms", "view_board"), keys)
        self.assertIn(("yms", "create_request"), keys)
        self.assertIn(("yms", "update_driver"), keys)
        self.assertNotIn(("yms", "cancel"), keys)

    def test_update_client_features_none_same_profile_keeps_rows(self) -> None:
        from sqlalchemy import create_engine, event, text
        from sqlalchemy.pool import StaticPool

        from services.admin_users import update_user

        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def _sqlite_now(dbapi_conn, _connection_record) -> None:  # noqa: ANN001
            dbapi_conn.create_function("now", 0, lambda: "2026-01-01T00:00:00Z")

        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE app_profiles (
                        id INTEGER PRIMARY KEY,
                        name TEXT NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_users (
                        id INTEGER PRIMARY KEY,
                        email TEXT NOT NULL,
                        user_type TEXT NOT NULL,
                        client_shortname TEXT,
                        profile_id INTEGER,
                        is_active BOOLEAN NOT NULL DEFAULT 1,
                        first_name TEXT,
                        last_name TEXT,
                        updated_at TEXT
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_feature_catalog (
                        page_key TEXT NOT NULL,
                        feature_key TEXT NOT NULL,
                        allow_write BOOLEAN NOT NULL,
                        admin_only BOOLEAN NOT NULL,
                        is_active BOOLEAN NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_user_feature_access (
                        user_id INTEGER NOT NULL,
                        page_key TEXT NOT NULL,
                        feature_key TEXT NOT NULL,
                        can_read BOOLEAN NOT NULL,
                        can_write BOOLEAN NOT NULL
                    )
                    """
                )
            )
            conn.execute(text("INSERT INTO app_profiles (id, name) VALUES (3, 'client_viewer')"))
            conn.execute(
                text(
                    """
                    INSERT INTO app_users
                        (id, email, user_type, client_shortname, profile_id, is_active, first_name, last_name)
                    VALUES (7, 'c@example.com', 'client', 'LANDERS', 3, 1, 'Ana', 'Client')
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO app_feature_catalog
                        (page_key, feature_key, allow_write, admin_only, is_active)
                    VALUES ('yms', 'cancel', 1, 0, 1)
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO app_user_feature_access
                        (user_id, page_key, feature_key, can_read, can_write)
                    VALUES (7, 'yms', 'cancel', 1, 1)
                    """
                )
            )

        profile = type("P", (), {"id": 3, "name": "client_viewer"})()
        fake_record = type(
            "U",
            (),
            {
                "id": 7,
                "email": "c@example.com",
                "first_name": "Ana",
                "last_name": "Client",
                "user_type": "client",
                "client_shortname": "LANDERS",
                "is_active": True,
                "profile_id": 3,
                "profile_name": "client_viewer",
                "profile_display_es": "Cliente",
                "profile_display_en": "Client",
                "last_login_at": None,
                "created_at": None,
                "features": (),
            },
        )()

        with (
            patch("services.admin_users._resolve_profile", return_value=profile),
            patch("services.admin_users.list_users", return_value=[fake_record]),
            patch("services.admin_users.engine", engine),
        ):
            update_user(7, first_name="Ana", features=None, eng=engine)

        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    """
                    SELECT feature_key, can_read, can_write
                    FROM app_user_feature_access
                    WHERE user_id = 7
                    """
                )
            ).all()
        self.assertEqual(rows, [("cancel", 1, 1)])

    def test_update_analyst_to_client_viewer_features_none_clears_rows(self) -> None:
        from sqlalchemy import create_engine, event, text
        from sqlalchemy.pool import StaticPool

        from services.admin_users import update_user
        from services.user_features import get_user_feature_rows, resolve_effective_features

        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def _sqlite_now(dbapi_conn, _connection_record) -> None:  # noqa: ANN001
            dbapi_conn.create_function("now", 0, lambda: "2026-01-01T00:00:00Z")

        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE app_profiles (
                        id INTEGER PRIMARY KEY,
                        name TEXT NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_users (
                        id INTEGER PRIMARY KEY,
                        email TEXT NOT NULL,
                        user_type TEXT NOT NULL,
                        client_shortname TEXT,
                        profile_id INTEGER,
                        is_active BOOLEAN NOT NULL DEFAULT 1,
                        first_name TEXT,
                        last_name TEXT,
                        updated_at TEXT
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_user_feature_access (
                        user_id INTEGER NOT NULL,
                        page_key TEXT NOT NULL,
                        feature_key TEXT NOT NULL,
                        can_read BOOLEAN NOT NULL,
                        can_write BOOLEAN NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE app_feature_catalog (
                        page_key TEXT NOT NULL,
                        feature_key TEXT NOT NULL,
                        href TEXT,
                        allow_write BOOLEAN NOT NULL,
                        admin_only BOOLEAN NOT NULL,
                        is_active BOOLEAN NOT NULL
                    )
                    """
                )
            )
            conn.execute(text("INSERT INTO app_profiles (id, name) VALUES (2, 'company_analyst')"))
            conn.execute(text("INSERT INTO app_profiles (id, name) VALUES (3, 'client_viewer')"))
            conn.execute(
                text(
                    """
                    INSERT INTO app_users
                        (id, email, user_type, client_shortname, profile_id, is_active, first_name, last_name)
                    VALUES (8, 'a@example.com', 'company', NULL, 2, 1, 'Bob', 'Analyst')
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO app_user_feature_access
                        (user_id, page_key, feature_key, can_read, can_write)
                    VALUES (8, 'yms', 'approve', 1, 1)
                    """
                )
            )

        client_profile = type("P", (), {"id": 3, "name": "client_viewer"})()
        fake_record = type(
            "U",
            (),
            {
                "id": 8,
                "email": "a@example.com",
                "first_name": "Bob",
                "last_name": "Analyst",
                "user_type": "client",
                "client_shortname": "LANDERS",
                "is_active": True,
                "profile_id": 3,
                "profile_name": "client_viewer",
                "profile_display_es": "Cliente",
                "profile_display_en": "Client",
                "last_login_at": None,
                "created_at": None,
                "features": (),
            },
        )()

        with (
            patch(
                "services.admin_users._validate_user_fields",
                return_value=("client", "LANDERS"),
            ),
            patch("services.admin_users._resolve_profile", return_value=client_profile),
            patch("services.admin_users.list_users", return_value=[fake_record]),
            patch("services.admin_users.engine", engine),
        ):
            update_user(
                8,
                profile_id=3,
                client_shortname="LANDERS",
                features=None,
                eng=engine,
            )

        self.assertEqual(get_user_feature_rows(8, engine=engine), [])
        resolved = resolve_effective_features(
            user_type="client",
            profile_key="client_viewer",
            user_id=8,
            engine=engine,
        )
        keys = {(item["page_key"], item["feature_key"]) for item in resolved["items"]}
        self.assertIn(("yms", "view_board"), keys)
        self.assertIn(("yms", "create_request"), keys)
        self.assertIn(("yms", "update_driver"), keys)
        self.assertNotIn(("yms", "cancel"), keys)
        self.assertNotIn(("yms", "approve"), keys)


if __name__ == "__main__":
    unittest.main()

