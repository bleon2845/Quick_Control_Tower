"""Contrato puro de casilla de muelle y KPIs (espejo de dock-tile.ts)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCK_TILE_TS = ROOT / "web" / "src" / "features" / "yms" / "model" / "dock-tile.ts"
DOCK_TILE_TSX = (
    ROOT / "web" / "src" / "features" / "yms" / "components" / "DockTile.tsx"
)


def short_appt_number(number: str) -> str:
    trimmed = number.strip()
    idx = trimmed.rfind("-")
    return trimmed[idx + 1 :] if idx >= 0 else trimmed


def figure_for(state: str, vehicle_type: str | None) -> str | None:
    if state == "reserved":
        return "ghost"
    if state in ("in_operation", "over_time"):
        return "van" if vehicle_type == "sprinter_van" else "truck"
    return None


def minutes_over_from_end(end_at: str | None, now_ms: int) -> int | None:
    if not end_at:
        return None
    # ISO Z → epoch ms (espejo de Date.parse)
    from datetime import datetime, timezone

    end = datetime.fromisoformat(end_at.replace("Z", "+00:00")).astimezone(timezone.utc)
    end_ms = int(end.timestamp() * 1000)
    if now_ms <= end_ms:
        return None
    return max(0, (now_ms - end_ms) // 60_000)


def find_appt(dock: dict, number: str | None) -> dict | None:
    if not number:
        return None
    for item in dock["appointments"]:
        if item["number"] == number:
            return item
    current = dock.get("current_appointment")
    if current and current.get("number") == number:
        return current
    return None


def dock_tile_view(dock: dict, is_today: bool, now_ms: int | None = None) -> dict:
    if not dock["is_active"]:
        return {"state": "out_of_service", "figure": None, "current": None, "next": None}
    if not is_today:
        return {"state": "neutral", "figure": None, "current": None, "next": None}
    state = dock["live_state"]
    current = find_appt(dock, dock["current_number"]) or dock.get("current_appointment")
    nxt = find_appt(dock, dock["next_number"])
    if now_ms is None:
        from time import time

        now_ms = int(time() * 1000)
    minutes_over = (
        minutes_over_from_end(None if current is None else current.get("end_at"), now_ms)
        if state == "over_time"
        else None
    )
    return {
        "state": state,
        "figure": figure_for(state, None if current is None else current.get("vehicle_type")),
        "current": None
        if current is None
        else {
            "number": current["number"],
            "clientShort": current["client_shortname"],
            "plate": current.get("plate"),
            "minutes": dock["minutes_in_operation"],
            "minutesOver": minutes_over,
        },
        "next": None
        if nxt is None
        else {"number": nxt["number"], "startAt": nxt["start_at"]},
    }


def board_kpis(board: dict) -> dict:
    active = [d for d in board["docks"] if d["is_active"]]
    serviceable = [d for d in active if d["live_state"] != "out_of_service"]
    busy = [d for d in serviceable if d["live_state"] in ("in_operation", "over_time")]
    divisor = len(serviceable)
    return {
        "appointmentsToday": board["kpis"]["appointments_today"],
        "pendingRequests": board["kpis"]["pending_requests"],
        "inYard": sum(1 for a in board["appointments"] if a["status"] == "arrived"),
        "atDock": board["kpis"]["at_dock_now"],
        "free": sum(1 for d in active if d["live_state"] == "free"),
        "reserved": sum(1 for d in board["docks"] if d["live_state"] == "reserved"),
        "completed": board["kpis"]["completed_today"],
        "occupancyPct": 0 if divisor == 0 else round(100 * len(busy) / divisor),
    }


def _dock(**kwargs: object) -> dict:
    base = {
        "is_active": True,
        "live_state": "free",
        "current_number": None,
        "next_number": None,
        "minutes_in_operation": None,
        "appointments": [],
        "current_appointment": None,
    }
    base.update(kwargs)
    return base


class YmsDockTileTests(unittest.TestCase):
    def test_source_exports(self) -> None:
        src = DOCK_TILE_TS.read_text(encoding="utf-8")
        self.assertIn("dockTileView", src)
        self.assertIn("boardKpis", src)
        self.assertIn("shortApptNumber", src)
        self.assertIn("minutesOver", src)
        self.assertIn("current_appointment", src)
        self.assertRegex(src, re.compile(r"sprinter_van"))

    def test_short_appt_number(self) -> None:
        self.assertEqual(short_appt_number("APT-26-00050"), "00050")
        self.assertEqual(short_appt_number("YMS-0123"), "0123")
        self.assertEqual(short_appt_number("00051"), "00051")
        self.assertEqual(short_appt_number("  APT-26-00050  "), "00050")

    def test_in_operation_van_and_truck(self) -> None:
        van = dock_tile_view(
            _dock(
                live_state="in_operation",
                current_number="YMS-1",
                minutes_in_operation=12,
                appointments=[
                    {
                        "number": "YMS-1",
                        "client_shortname": "CER",
                        "plate": "AAA",
                        "vehicle_type": "sprinter_van",
                        "start_at": "2026-12-07T18:00:00Z",
                        "end_at": "2026-12-07T19:00:00Z",
                    }
                ],
            ),
            True,
            now_ms=1_765_123_200_000,
        )
        self.assertEqual(van["figure"], "van")
        truck = dock_tile_view(
            _dock(
                live_state="in_operation",
                current_number="YMS-2",
                appointments=[
                    {
                        "number": "YMS-2",
                        "client_shortname": "CER",
                        "plate": None,
                        "vehicle_type": "dry_van_53",
                        "start_at": "2026-12-07T18:00:00Z",
                        "end_at": "2026-12-07T19:00:00Z",
                    }
                ],
            ),
            True,
            now_ms=1_765_123_200_000,
        )
        self.assertEqual(truck["figure"], "truck")

    def test_reserved_ghost(self) -> None:
        view = dock_tile_view(
            _dock(
                live_state="reserved",
                next_number="YMS-9",
                appointments=[
                    {
                        "number": "YMS-9",
                        "client_shortname": "CER",
                        "plate": None,
                        "vehicle_type": None,
                        "start_at": "2026-12-07T19:00:00Z",
                        "end_at": "2026-12-07T20:00:00Z",
                    }
                ],
            ),
            True,
            now_ms=1_765_123_200_000,
        )
        self.assertEqual(view["figure"], "ghost")
        self.assertEqual(view["next"]["number"], "YMS-9")

    def test_over_time_minutes_over(self) -> None:
        # end 16:00Z, now 16:25Z → +25
        end = "2026-12-07T16:00:00Z"
        now_ms = int(
            __import__("datetime")
            .datetime(2026, 12, 7, 16, 25, tzinfo=__import__("datetime").timezone.utc)
            .timestamp()
            * 1000
        )
        view = dock_tile_view(
            _dock(
                live_state="over_time",
                current_number="YMS-3",
                minutes_in_operation=90,
                appointments=[
                    {
                        "number": "YMS-3",
                        "client_shortname": "CER",
                        "plate": "XYZ",
                        "vehicle_type": None,
                        "start_at": "2026-12-07T15:00:00Z",
                        "end_at": end,
                    }
                ],
            ),
            True,
            now_ms=now_ms,
        )
        self.assertEqual(view["state"], "over_time")
        self.assertEqual(view["figure"], "truck")
        self.assertEqual(view["current"]["minutes"], 90)
        self.assertEqual(view["current"]["minutesOver"], 25)

    def test_current_appointment_outside_day_list(self) -> None:
        view = dock_tile_view(
            _dock(
                live_state="in_operation",
                current_number="APT-26-00050",
                minutes_in_operation=40,
                appointments=[],
                current_appointment={
                    "number": "APT-26-00050",
                    "client_shortname": "LANDERS",
                    "plate": "ABC123",
                    "vehicle_type": "dry_van_53",
                    "start_at": "2026-12-06T18:00:00Z",
                    "end_at": "2026-12-06T19:00:00Z",
                },
            ),
            True,
            now_ms=1_765_123_200_000,
        )
        self.assertEqual(view["current"]["number"], "APT-26-00050")
        self.assertEqual(view["current"]["clientShort"], "LANDERS")
        self.assertEqual(view["current"]["plate"], "ABC123")
        self.assertEqual(view["figure"], "truck")

    def test_inactive_dock(self) -> None:
        view = dock_tile_view(_dock(is_active=False, live_state="free"), True)
        self.assertEqual(view["state"], "out_of_service")
        self.assertIsNone(view["figure"])

    def test_other_day_neutral(self) -> None:
        view = dock_tile_view(_dock(live_state="in_operation"), False)
        self.assertEqual(view["state"], "neutral")
        self.assertIsNone(view["figure"])

    def test_dock_tile_omits_neutral_from_aria(self) -> None:
        src = DOCK_TILE_TSX.read_text(encoding="utf-8")
        self.assertIn('tile.state === "neutral"', src)
        self.assertIn("stateLabel", src)
        # No debe caer al literal "neutral" vía ?? tile.state sin el guard.
        self.assertRegex(
            src,
            re.compile(
                r'tile\.state\s*===\s*"neutral"\s*\?\s*null\s*:\s*\(labels\.live\[tile\.state\]\s*\?\?\s*tile\.state\)'
            ),
        )

    def test_occupancy_ignores_out_of_service(self) -> None:
        kpis = board_kpis(
            {
                "kpis": {
                    "appointments_today": 2,
                    "pending_requests": 1,
                    "at_dock_now": 1,
                    "completed_today": 0,
                },
                "appointments": [{"status": "arrived"}, {"status": "confirmed"}],
                "docks": [
                    _dock(live_state="in_operation"),
                    _dock(live_state="free"),
                    _dock(is_active=True, live_state="out_of_service"),
                    _dock(is_active=False, live_state="out_of_service"),
                ],
            }
        )
        self.assertEqual(kpis["occupancyPct"], 50)
        self.assertEqual(kpis["free"], 1)
        self.assertEqual(kpis["inYard"], 1)

    def test_occupancy_divisor_zero(self) -> None:
        kpis = board_kpis(
            {
                "kpis": {
                    "appointments_today": 0,
                    "pending_requests": 0,
                    "at_dock_now": 0,
                    "completed_today": 0,
                },
                "appointments": [],
                "docks": [_dock(is_active=False)],
            }
        )
        self.assertEqual(kpis["occupancyPct"], 0)


if __name__ == "__main__":
    unittest.main()
