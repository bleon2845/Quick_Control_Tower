"""Contrato puro del scroll automático de la grilla YMS (espejo de timeline-scroll.ts)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCROLL_TS = ROOT / "web" / "src" / "features" / "yms" / "model" / "timeline-scroll.ts"


def timeline_auto_scroll_key(site_id: int, date: str, scale: str) -> str:
    return f"{site_id}|{date}|{scale}"


def should_run_timeline_auto_scroll(last_key: str | None, next_key: str, track_width: int) -> bool:
    return track_width > 0 and last_key != next_key


def timeline_auto_scroll_left(
    *,
    is_today: bool,
    now_offset_px: float | None,
    viewport_width: float,
    label_width: float,
) -> float:
    if is_today and now_offset_px is not None:
        return max(0.0, label_width + now_offset_px - viewport_width / 3)
    return 0.0


def preserve_scroll_left_on_px_change(
    scroll_left: float, previous_px_per_min: float, next_px_per_min: float
) -> float:
    if previous_px_per_min <= 0 or next_px_per_min <= 0 or previous_px_per_min == next_px_per_min:
        return scroll_left
    return scroll_left * (next_px_per_min / previous_px_per_min)


class YmsTimelineScrollTests(unittest.TestCase):
    def test_source_defines_helpers(self) -> None:
        src = SCROLL_TS.read_text(encoding="utf-8")
        self.assertIn("shouldRunTimelineAutoScroll", src)
        self.assertIn("timelineAutoScrollKey", src)
        self.assertIn("preserveScrollLeftOnPxChange", src)
        self.assertRegex(src, re.compile(r"trackWidth\s*>\s*0"))

    def test_auto_scroll_runs_once_per_site_date_scale(self) -> None:
        key = timeline_auto_scroll_key(1, "2026-12-04", "30")
        self.assertTrue(should_run_timeline_auto_scroll(None, key, 800))
        self.assertFalse(should_run_timeline_auto_scroll(key, key, 800))
        # Re-render / refetch with same key must not scroll again.
        self.assertFalse(should_run_timeline_auto_scroll(key, key, 900))
        other = timeline_auto_scroll_key(1, "2026-12-05", "30")
        self.assertTrue(should_run_timeline_auto_scroll(key, other, 800))

    def test_auto_scroll_waits_for_track_width(self) -> None:
        key = timeline_auto_scroll_key(2, "2026-12-04", "15")
        self.assertFalse(should_run_timeline_auto_scroll(None, key, 0))

    def test_today_places_now_near_first_third(self) -> None:
        left = timeline_auto_scroll_left(
            is_today=True,
            now_offset_px=300,
            viewport_width=900,
            label_width=108,
        )
        self.assertEqual(left, 108 + 300 - 300)

    def test_other_day_starts_at_opening(self) -> None:
        left = timeline_auto_scroll_left(
            is_today=False,
            now_offset_px=300,
            viewport_width=900,
            label_width=108,
        )
        self.assertEqual(left, 0)

    def test_resize_preserves_relative_scroll(self) -> None:
        self.assertEqual(preserve_scroll_left_on_px_change(200, 2.0, 4.0), 400)
        self.assertEqual(preserve_scroll_left_on_px_change(200, 2.0, 2.0), 200)


if __name__ == "__main__":
    unittest.main()
