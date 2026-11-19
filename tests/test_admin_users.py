"""Tests for admin user validation helpers."""

from __future__ import annotations

import unittest
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
