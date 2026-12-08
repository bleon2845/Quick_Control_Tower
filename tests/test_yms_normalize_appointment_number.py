"""Contrato puro de normalización de número de cita (espejo TS)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NORMALIZE_TS = (
    ROOT
    / "web"
    / "src"
    / "features"
    / "yms"
    / "model"
    / "normalize-appointment-number.ts"
)


def normalize_appointment_number(raw: str, site_year: int) -> str | None:
    cleaned = re.sub(r"\s+", "", raw.strip().upper())
    if not cleaned:
        return None

    yy = f"{site_year % 100:02d}"

    full = re.fullmatch(r"APT-(\d{2})-(\d+)", cleaned)
    if full:
        seq = int(full.group(2))
        if seq < 1 or seq > 99_999:
            return None
        return f"APT-{full.group(1)}-{seq:05d}"

    prefixed = re.fullmatch(r"APT-?(\d+)", cleaned)
    if prefixed:
        seq = int(prefixed.group(1))
        if seq < 1 or seq > 99_999:
            return None
        return f"APT-{yy}-{seq:05d}"

    if cleaned.isdigit():
        seq = int(cleaned)
        if seq < 1 or seq > 99_999:
            return None
        return f"APT-{yy}-{seq:05d}"

    return None


class YmsNormalizeAppointmentNumberTests(unittest.TestCase):
    def test_source_exports_helper(self) -> None:
        src = NORMALIZE_TS.read_text(encoding="utf-8")
        self.assertIn("export function normalizeAppointmentNumber", src)

    def test_full_and_short_forms(self) -> None:
        self.assertEqual(
            normalize_appointment_number("APT-26-00050", 2026),
            "APT-26-00050",
        )
        self.assertEqual(normalize_appointment_number("00050", 2026), "APT-26-00050")
        self.assertEqual(normalize_appointment_number("50", 2026), "APT-26-00050")
        self.assertEqual(normalize_appointment_number("apt-26-50", 2026), "APT-26-00050")
        self.assertEqual(normalize_appointment_number("APT50", 2026), "APT-26-00050")

    def test_uses_site_year_for_digits(self) -> None:
        self.assertEqual(normalize_appointment_number("7", 2025), "APT-25-00007")

    def test_rejects_invalid(self) -> None:
        self.assertIsNone(normalize_appointment_number("", 2026))
        self.assertIsNone(normalize_appointment_number("   ", 2026))
        self.assertIsNone(normalize_appointment_number("ABC", 2026))
        self.assertIsNone(normalize_appointment_number("0", 2026))
        self.assertIsNone(normalize_appointment_number("100000", 2026))


if __name__ == "__main__":
    unittest.main()
