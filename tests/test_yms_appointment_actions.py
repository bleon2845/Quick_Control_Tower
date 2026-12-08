"""Contrato puro de acciones YMS (espejo de appointment-actions.ts)."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTIONS_TS = (
    ROOT
    / "web"
    / "src"
    / "features"
    / "yms"
    / "model"
    / "appointment-actions.ts"
)

OFFICE_ACTIONS = ("confirm", "modify", "reschedule", "reject", "cancel")
OFFICE_SECONDARY = ("modify", "reschedule", "reject", "cancel")
YARD_ACTIONS = ("check_in", "dock_in", "complete", "mark_no_show")


def visible_office_actions(allowed_actions: list[str]) -> list[str]:
    allowed = set(allowed_actions)
    return [action for action in OFFICE_ACTIONS if action in allowed]


def primary_action(status: str, allowed: list[str]) -> str | None:
    by_status = {
        "confirmed": "check_in",
        "arrived": "dock_in",
        "at_dock": "complete",
        "requested": "confirm",
    }
    action = by_status.get(status)
    if action is None or action not in allowed:
        return None
    return action


def visible_actions(allowed: list[str], status: str) -> list[str]:
    allowed_set = set(allowed)
    ordered: list[str] = []
    primary = primary_action(status, allowed)
    if primary:
        ordered.append(primary)
    for action in OFFICE_SECONDARY:
        if action in allowed_set:
            ordered.append(action)
    if "mark_no_show" in allowed_set:
        ordered.append("mark_no_show")
    if "revert" in allowed_set:
        ordered.append("revert")
    return ordered


def reason_needs_comment(code: str | None) -> bool:
    return code == "other"


def action_error_kind(status: int, code: str | None) -> str:
    if status != 409:
        return "other"
    if code == "version_conflict":
        return "version"
    if code == "dock_busy":
        return "dock_busy"
    if code == "invalid_transition":
        return "transition"
    return "other"


class YmsAppointmentActionTests(unittest.TestCase):
    def test_source_defines_pure_helpers(self) -> None:
        src = ACTIONS_TS.read_text(encoding="utf-8")
        self.assertIn("OFFICE_ACTIONS", src)
        self.assertIn("YARD_ACTIONS", src)
        self.assertIn("visibleOfficeActions", src)
        self.assertIn("primaryAction", src)
        self.assertIn("visibleActions", src)
        self.assertIn("reasonNeedsComment", src)
        self.assertIn("actionErrorKind", src)

    def test_actions_are_filtered_and_ordered(self) -> None:
        self.assertEqual(
            visible_office_actions(["cancel", "check_in", "confirm", "reject", "modify"]),
            ["confirm", "modify", "reject", "cancel"],
        )

    def test_unknown_and_duplicate_actions_are_omitted(self) -> None:
        self.assertEqual(
            visible_office_actions(["confirm", "unknown", "confirm"]),
            ["confirm"],
        )

    def test_primary_action_by_status(self) -> None:
        allowed = ["confirm", "check_in", "dock_in", "complete", "modify"]
        self.assertEqual(primary_action("requested", allowed), "confirm")
        self.assertEqual(primary_action("confirmed", allowed), "check_in")
        self.assertEqual(primary_action("arrived", allowed), "dock_in")
        self.assertEqual(primary_action("at_dock", allowed), "complete")
        self.assertIsNone(primary_action("completed", allowed))
        self.assertIsNone(primary_action("confirmed", ["modify"]))

    def test_visible_actions_order(self) -> None:
        self.assertEqual(
            visible_actions(
                [
                    "revert",
                    "mark_no_show",
                    "cancel",
                    "check_in",
                    "modify",
                    "reject",
                    "reschedule",
                ],
                "confirmed",
            ),
            [
                "check_in",
                "modify",
                "reschedule",
                "reject",
                "cancel",
                "mark_no_show",
                "revert",
            ],
        )

    def test_visible_actions_requested_primary_is_confirm(self) -> None:
        self.assertEqual(
            visible_actions(["confirm", "reject", "modify"], "requested"),
            ["confirm", "modify", "reject"],
        )

    def test_only_other_reason_requires_comment(self) -> None:
        self.assertTrue(reason_needs_comment("other"))
        self.assertFalse(reason_needs_comment("capacity"))
        self.assertFalse(reason_needs_comment(None))

    def test_action_error_kind(self) -> None:
        self.assertEqual(action_error_kind(409, "version_conflict"), "version")
        self.assertEqual(action_error_kind(409, "dock_busy"), "dock_busy")
        self.assertEqual(action_error_kind(409, "invalid_transition"), "transition")
        self.assertEqual(action_error_kind(409, "active_appointments"), "other")
        self.assertEqual(action_error_kind(409, None), "other")
        self.assertEqual(action_error_kind(422, "version_conflict"), "other")
        self.assertEqual(action_error_kind(500, None), "other")

    def test_yard_actions_constant(self) -> None:
        self.assertEqual(YARD_ACTIONS, ("check_in", "dock_in", "complete", "mark_no_show"))


if __name__ == "__main__":
    unittest.main()
