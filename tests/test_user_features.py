"""Unit tests for Phase B feature access helpers."""

from __future__ import annotations

import unittest

from services.user_features import (
    CLIENT_DEFAULT_FEATURES,
    feature_allows,
    href_allows,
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


if __name__ == "__main__":
    unittest.main()
