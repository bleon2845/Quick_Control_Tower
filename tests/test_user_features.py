"""Unit tests for Phase B feature access helpers."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, text

from services.user_features import (
    CLIENT_DEFAULT_FEATURES,
    feature_allows,
    href_allows,
    replace_user_features,
    resolve_effective_features,
)


class UserFeaturesTests(unittest.TestCase):
    def test_admin_full_access(self) -> None:
        payload = resolve_effective_features(
            user_type="company",
            profile_key="company_admin",
            user_id=None,
        )
        self.assertTrue(payload["full_access"])
        self.assertEqual(payload["items"], [])
        self.assertTrue(feature_allows(payload, "finances", "dashboard"))
        self.assertTrue(feature_allows(payload, "settings", "users", write=True))

    def test_client_defaults(self) -> None:
        payload = resolve_effective_features(
            user_type="client",
            profile_key="client_viewer",
            user_id=None,
        )
        self.assertFalse(payload["full_access"])
        self.assertEqual(len(payload["items"]), len(CLIENT_DEFAULT_FEATURES))
        self.assertTrue(feature_allows(payload, "customer_kpi", "inbound"))
        self.assertFalse(feature_allows(payload, "customer_kpi", "settings", write=True))
        self.assertFalse(feature_allows(payload, "finances", "dashboard"))
        self.assertTrue(href_allows(payload, "/platform/customer-kpi/inbound"))
        self.assertFalse(href_allows(payload, "/platform/finances/dashboard"))

    @patch("services.user_features.get_user_feature_rows")
    def test_client_uses_explicit_yms_rows_when_present(self, mock_rows) -> None:
        mock_rows.return_value = [
            {"page_key": "yms", "feature_key": "cancel", "can_read": True, "can_write": True, "href": "/platform/warehouse/yms"},
            {"page_key": "yms", "feature_key": "approve", "can_read": True, "can_write": True, "href": "/platform/warehouse/yms"},
        ]
        payload = resolve_effective_features(
            user_type="client",
            profile_key="client_viewer",
            user_id=7,
        )
        keys = {(item["page_key"], item["feature_key"]) for item in payload["items"]}
        self.assertIn(("customer_kpi", "inbound"), keys)
        self.assertIn(("customer_kpi", "outbound"), keys)
        self.assertIn(("yms", "cancel"), keys)
        self.assertNotIn(("yms", "view_board"), keys)
        self.assertNotIn(("yms", "approve"), keys)

    @patch("services.user_features.get_user_feature_rows")
    def test_client_with_all_yms_rows_off_has_no_yms(self, mock_rows) -> None:
        mock_rows.return_value = [
            {"page_key": "yms", "feature_key": "view_board", "can_read": False, "can_write": False, "href": "/platform/warehouse/yms"},
            {"page_key": "yms", "feature_key": "create_request", "can_read": False, "can_write": False, "href": "/platform/warehouse/yms/new"},
            {"page_key": "yms", "feature_key": "update_driver", "can_read": False, "can_write": False, "href": "/platform/warehouse/yms"},
            {"page_key": "yms", "feature_key": "cancel", "can_read": False, "can_write": False, "href": "/platform/warehouse/yms"},
        ]
        payload = resolve_effective_features(
            user_type="client",
            profile_key="client_viewer",
            user_id=9,
        )
        yms_items = [item for item in payload["items"] if item["page_key"] == "yms"]
        self.assertEqual(yms_items, [])

    @patch("services.user_features.get_user_feature_rows")
    def test_client_ignores_non_whitelisted_yms_rows(self, mock_rows) -> None:
        mock_rows.return_value = [
            {"page_key": "yms", "feature_key": "approve", "can_read": True, "can_write": True, "href": "/platform/warehouse/yms"},
            {"page_key": "yms", "feature_key": "view_board", "can_read": True, "can_write": False, "href": "/platform/warehouse/yms"},
        ]
        payload = resolve_effective_features(
            user_type="client",
            profile_key="client_viewer",
            user_id=11,
        )
        yms_keys = {(item["page_key"], item["feature_key"]) for item in payload["items"] if item["page_key"] == "yms"}
        self.assertEqual(yms_keys, {("yms", "view_board")})

    def test_analyst_without_rows(self) -> None:
        payload = resolve_effective_features(
            user_type="company",
            profile_key="company_analyst",
            user_id=None,
        )
        self.assertFalse(payload["full_access"])
        self.assertEqual(payload["items"], [])
        self.assertFalse(feature_allows(payload, "rates", "rates"))

    def test_feature_allows_write_requires_flag(self) -> None:
        features = {
            "full_access": False,
            "items": [
                {
                    "page_key": "brokerage",
                    "feature_key": "quotes",
                    "can_read": True,
                    "can_write": False,
                    "href": "/platform/brokerage/quotes",
                }
            ],
        }
        self.assertTrue(feature_allows(features, "brokerage", "quotes"))
        self.assertFalse(feature_allows(features, "brokerage", "quotes", write=True))

    def test_replace_user_features_persists_explicit_client_yms_rows(self) -> None:
        engine = create_engine("sqlite+pysqlite:///:memory:")
        with engine.begin() as conn:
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
            for feature_key, allow_write in (
                ("view_board", False),
                ("create_request", True),
                ("update_driver", True),
                ("cancel", True),
            ):
                conn.execute(
                    text(
                        """
                        INSERT INTO app_feature_catalog
                            (page_key, feature_key, allow_write, admin_only, is_active)
                        VALUES ('yms', :feature_key, :allow_write, FALSE, TRUE)
                        """
                    ),
                    {"feature_key": feature_key, "allow_write": allow_write},
                )
            replace_user_features(
                7,
                [
                    {"pageKey": "yms", "featureKey": "view_board", "canRead": True, "canWrite": False},
                    {"pageKey": "yms", "featureKey": "update_driver", "canRead": True, "canWrite": True},
                ],
                conn=conn,
                preserve_admin_only=False,
                client_yms_mode=True,
            )
            rows = conn.execute(
                text(
                    """
                    SELECT feature_key, can_read, can_write
                    FROM app_user_feature_access
                    WHERE user_id = 7
                    ORDER BY feature_key
                    """
                )
            ).all()
        self.assertEqual(
            rows,
            [
                ("cancel", 0, 0),
                ("create_request", 0, 0),
                ("update_driver", 1, 1),
                ("view_board", 1, 0),
            ],
        )


if __name__ == "__main__":
    unittest.main()
