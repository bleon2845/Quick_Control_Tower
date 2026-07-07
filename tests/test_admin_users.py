"""Tests for admin user validation helpers."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from services.admin_users import ASSIGNABLE_PROFILES, _profile_user_type


class AdminUsersValidationTests(unittest.TestCase):
    def test_assignable_profiles_include_admin_and_client(self) -> None:
        self.assertIn("company_admin", ASSIGNABLE_PROFILES)
        self.assertIn("client_viewer", ASSIGNABLE_PROFILES)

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


if __name__ == "__main__":
    unittest.main()
