"""Daily dashboard snapshot refresh (transform-only, no external APIs)."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(_ROOT / ".env")
except ImportError:
    pass

from api.app.services.snapshot.builder import refresh_module_snapshots
from services.secrets_env import get_database_url


def _parse_period(value: str | None) -> tuple[int, int] | None:
    if not value:
        return None
    parts = value.strip().split("-")
    if len(parts) != 2:
        raise ValueError("Period must be YYYY-MM")
    return int(parts[0]), int(parts[1])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Refresh analytics tables and dashboard snapshots (PostgreSQL only).",
    )
    parser.add_argument(
        "--module",
        action="append",
        choices=["finance", "inbound", "outbound", "all"],
        help="Module to refresh (repeatable). Default: all",
    )
    parser.add_argument("--dry-run", action="store_true", help="List steps without writing")
    parser.add_argument("--verbose", action="store_true", help="Progress output")
    parser.add_argument(
        "--period",
        metavar="YYYY-MM",
        help="Finance period for analytics/snapshots (default: all discovered)",
    )
    args = parser.parse_args()

    if not get_database_url():
        print("DATABASE_URL is not set.")
        return 1

    modules = args.module or ["all"]
    period = _parse_period(args.period)
    started = time.perf_counter()

    try:
        for module in modules:
            print(f"=== {module} ===")
            result = refresh_module_snapshots(
                module,  # type: ignore[arg-type]
                dry_run=args.dry_run,
                verbose=args.verbose,
                period=period,
            )
            if args.verbose:
                print(f"  run_id={result.get('runId')} duration={result.get('totalDurationMs')}ms")
    except Exception as exc:
        print(f"Error: {exc}")
        return 1

    total = round(time.perf_counter() - started, 2)
    print(f"Done in {total}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
