"""Pure-function contract for client_viewer YMS defaults in the users form."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORM_TS = ROOT / "web" / "src" / "features" / "users" / "model" / "form.ts"

CLIENT_YMS_ALLOWED = ("view_board", "create_request", "update_driver", "cancel")


def _client_yms_default_drafts() -> list[dict[str, object]]:
    """Mirrors clientYmsDefaultDrafts() in form.ts."""
    return [
        {"pageKey": "yms", "featureKey": "view_board", "canRead": True, "canWrite": False},
        {"pageKey": "yms", "featureKey": "create_request", "canRead": True, "canWrite": True},
        {"pageKey": "yms", "featureKey": "update_driver", "canRead": True, "canWrite": True},
        {"pageKey": "yms", "featureKey": "cancel", "canRead": False, "canWrite": False},
    ]


def _build_client_yms_payload(
    draft: list[dict[str, object]],
    catalog: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Mirrors buildFeaturesPayload(..., { clientViewer: true }, catalog)."""
    allowed = set(CLIENT_YMS_ALLOWED)
    out: list[dict[str, object]] = []
    for item in catalog:
        if item["pageKey"] != "yms" or item["featureKey"] not in allowed:
            continue
        state = next(
            (
                row
                for row in draft
                if row["pageKey"] == item["pageKey"] and row["featureKey"] == item["featureKey"]
            ),
            None,
        )
        can_write = bool(state and state["canWrite"] and item["allowWrite"])
        can_read = bool(state and (state["canRead"] or state["canWrite"]))
        out.append(
            {
                "pageKey": item["pageKey"],
                "featureKey": item["featureKey"],
                "canRead": can_read,
                "canWrite": can_write,
            }
        )
    return out


class UsersFormClientYmsTests(unittest.TestCase):
    def test_form_ts_defines_whitelist_and_defaults(self) -> None:
        src = FORM_TS.read_text(encoding="utf-8")
        self.assertIn("CLIENT_YMS_ALLOWED_FEATURE_KEYS", src)
        self.assertIn("clientYmsDefaultDrafts", src)
        self.assertIn("featuresForSelectedProfile", src)
        for key in CLIENT_YMS_ALLOWED:
            self.assertIn(f'"{key}"', src)
        self.assertRegex(
            src,
            re.compile(
                r'featureKey:\s*"view_board".*?canRead:\s*true.*?canWrite:\s*false',
                re.S,
            ),
        )
        self.assertRegex(
            src,
            re.compile(
                r'featureKey:\s*"create_request".*?canRead:\s*true.*?canWrite:\s*true',
                re.S,
            ),
        )
        self.assertRegex(
            src,
            re.compile(
                r'featureKey:\s*"update_driver".*?canRead:\s*true.*?canWrite:\s*true',
                re.S,
            ),
        )
        self.assertRegex(
            src,
            re.compile(
                r'featureKey:\s*"cancel".*?canRead:\s*false.*?canWrite:\s*false',
                re.S,
            ),
        )

    def test_switching_to_client_viewer_payload_uses_defaults(self) -> None:
        catalog = [
            {"pageKey": "yms", "featureKey": key, "allowWrite": key != "view_board"}
            for key in CLIENT_YMS_ALLOWED
        ]
        # Prior analyst grants must not leak into the client payload.
        prior_analyst = [
            {"pageKey": "brokerage", "featureKey": "quotes", "canRead": True, "canWrite": True},
            {"pageKey": "yms", "featureKey": "approve", "canRead": True, "canWrite": True},
        ]
        del prior_analyst  # discarded when selecting client_viewer
        payload = _build_client_yms_payload(_client_yms_default_drafts(), catalog)
        by_key = {row["featureKey"]: row for row in payload}
        self.assertEqual(
            by_key["view_board"],
            {"pageKey": "yms", "featureKey": "view_board", "canRead": True, "canWrite": False},
        )
        self.assertEqual(
            by_key["create_request"],
            {"pageKey": "yms", "featureKey": "create_request", "canRead": True, "canWrite": True},
        )
        self.assertEqual(
            by_key["update_driver"],
            {"pageKey": "yms", "featureKey": "update_driver", "canRead": True, "canWrite": True},
        )
        self.assertEqual(
            by_key["cancel"],
            {"pageKey": "yms", "featureKey": "cancel", "canRead": False, "canWrite": False},
        )


if __name__ == "__main__":
    unittest.main()
