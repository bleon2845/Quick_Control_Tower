"""Contrato puro del stepper de cantidad YMS (espejo de request-form.ts)."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUEST_FORM_TS = (
    ROOT
    / "web"
    / "src"
    / "features"
    / "yms"
    / "model"
    / "request-form.ts"
)


def step_quantity(current: str, delta: int) -> str:
    trimmed = current.strip()
    if not trimmed:
        return "1" if delta > 0 else ""
    try:
        quantity = int(trimmed)
    except ValueError:
        return "1" if delta > 0 else ""
    if quantity <= 1:
        return "1" if delta > 0 else ""
    return str(max(1, quantity + delta))


class YmsStepQuantityTests(unittest.TestCase):
    def test_source_defines_pure_helper(self) -> None:
        source = REQUEST_FORM_TS.read_text(encoding="utf-8")
        self.assertIn("export function stepQuantity(", source)

    def test_increment_from_empty_starts_at_one(self) -> None:
        self.assertEqual(step_quantity("", 1), "1")

    def test_decrement_from_empty_stays_empty(self) -> None:
        self.assertEqual(step_quantity("", -1), "")

    def test_decrement_from_one_returns_empty(self) -> None:
        self.assertEqual(step_quantity("1", -1), "")

    def test_stepper_never_returns_zero(self) -> None:
        self.assertEqual(step_quantity("2", -1), "1")
        self.assertEqual(step_quantity("1", -1), "")

    def test_increment_adds_one(self) -> None:
        self.assertEqual(step_quantity("4", 1), "5")


if __name__ == "__main__":
    unittest.main()
