"""Aplica ``data/customer_quickbooks_template.csv`` a ``customer_quickbooks``.

Usa el mismo upsert del catálogo (Finances → Customers) y reconstruye
analytics dependientes de BDM + snapshot del dashboard.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv

try:
    load_dotenv(_ROOT / ".env")
except UnicodeDecodeError:
    load_dotenv(_ROOT / ".env", encoding="cp1252")

from sqlalchemy import text

from services.database import engine
from services.finance_analytics_refresh import refresh_bdm_dependent_analytics_from_scratch
from services.finance_customer_name_normalize import customer_name_lookup_key
from services.finance_customer_quickbooks import (
    load_customer_name_spelling_lookup,
    parse_customer_file,
    upsert_customer_rows,
    validate_customer_df,
)
from services.secrets_env import describe_database_url

DEFAULT_FILE = _ROOT / "data" / "customer_quickbooks_template.csv"
ACTOR = "customer_quickbooks_template.csv"


def _load_catalog_pairs() -> list[tuple[str, str, str]]:
    sql = text(
        "SELECT name_customer, bdm, assigned_bdm FROM customer_quickbooks"
    )
    with engine.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return [
        (
            str(row["name_customer"] or "").strip(),
            str(row["bdm"] or "").strip(),
            str(row["assigned_bdm"] or "").strip(),
        )
        for row in rows
        if str(row["name_customer"] or "").strip()
    ]


def _assigned_counts() -> Counter[str]:
    return Counter(assigned or "(empty)" for _, _, assigned in _load_catalog_pairs())


def preview(path: Path) -> dict[str, object]:
    content = path.read_bytes()
    frame = parse_customer_file(content, filename=path.name)
    ok, errors = validate_customer_df(frame)
    if not ok:
        raise ValueError("\n".join(errors))

    existing = load_customer_name_spelling_lookup()
    file_keys: set[str] = set()
    would_update = 0
    would_insert = 0
    assignment_changes = 0
    current = {
        customer_name_lookup_key(name): (bdm, assigned)
        for name, bdm, assigned in _load_catalog_pairs()
    }
    for _, row in frame.iterrows():
        name = str(row.get("NAME CUSTOMER") or "").strip()
        bdm = str(row.get("BDM") or "").strip()
        assigned = str(row.get("ASSIGNED BDM") or "").strip()
        key = customer_name_lookup_key(name)
        if not key:
            continue
        file_keys.add(key)
        if key in existing:
            would_update += 1
            prev = current.get(key)
            if prev and (prev[0] != bdm or prev[1] != assigned):
                assignment_changes += 1
        else:
            would_insert += 1
    db_only = [
        name
        for name, _, _ in _load_catalog_pairs()
        if customer_name_lookup_key(name) not in file_keys
    ]
    return {
        "file_rows": len(frame),
        "would_update": would_update,
        "would_insert": would_insert,
        "assignment_changes": assignment_changes,
        "db_only": db_only,
        "assigned_before": dict(_assigned_counts()),
    }


def apply(path: Path) -> dict[str, object]:
    content = path.read_bytes()
    frame = parse_customer_file(content, filename=path.name)
    ok, errors = validate_customer_df(frame)
    if not ok:
        raise ValueError("\n".join(errors))
    updated = upsert_customer_rows(frame, actor=ACTOR)
    counts = refresh_bdm_dependent_analytics_from_scratch()
    try:
        from api.app.services.finance.response_cache import invalidate_finance_response_cache

        invalidate_finance_response_cache()
    except Exception as exc:
        print(f"Finance cache invalidate skipped: {exc}", flush=True)
    return {"upserted": updated, "analytics": counts, "assigned_after": dict(_assigned_counts())}


def rebuild_snapshots() -> int:
    from services.etl.sync_finance_dashboard_snapshots import run_sync

    return run_sync(triggered_by="customer_template")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-snapshots", action="store_true")
    args = parser.parse_args()
    path = Path(args.file)
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        return 1

    print("target:", describe_database_url(), flush=True)
    print("file:", path, flush=True)
    stats = preview(path)
    print(f"file_rows={stats['file_rows']}", flush=True)
    print(f"would_update={stats['would_update']}", flush=True)
    print(f"would_insert={stats['would_insert']}", flush=True)
    print(f"assignment_changes={stats['assignment_changes']}", flush=True)
    print(f"in_db_not_in_file={len(stats['db_only'])}", flush=True)
    print("assigned_bdm before:", stats["assigned_before"], flush=True)
    if args.dry_run:
        return 0

    result = apply(path)
    print(f"upserted={result['upserted']}", flush=True)
    print("analytics:", result["analytics"], flush=True)
    print("assigned_bdm after:", result["assigned_after"], flush=True)
    if not args.skip_snapshots:
        n = rebuild_snapshots()
        print(f"finance_snapshots={n}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
