"""Aplica el catálogo ASSIGNED BDM contra DATABASE_URL y reporta el match."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv

load_dotenv(_ROOT / ".env")
load_dotenv(_ROOT / ".env", encoding="latin-1")

from sqlalchemy import text

from services.database import engine
from services.finance_assigned_bdm_catalog import (
    apply_assigned_bdm_catalog,
    assignment_match_key,
    parse_assigned_bdm_assignments,
)
from services.secrets_env import describe_database_url


def main() -> None:
    print("target:", describe_database_url())
    assignments = parse_assigned_bdm_assignments()
    with engine.connect() as conn:
        existing = [
            str(row[0]).strip()
            for row in conn.execute(
                text("SELECT name_customer FROM customer_quickbooks")
            )
            if str(row[0] or "").strip()
        ]
    existing_keys = {assignment_match_key(name): name for name in existing}
    matched = [
        (name, bdm, existing_keys[assignment_match_key(name)])
        for name, bdm in assignments
        if assignment_match_key(name) in existing_keys
    ]
    missing = [
        (name, bdm)
        for name, bdm in assignments
        if assignment_match_key(name) not in existing_keys
    ]
    print(f"catalog_rows={len(assignments)}")
    print(f"customer_quickbooks={len(existing)}")
    print(f"matched={len(matched)}")
    print(f"not_in_catalog={len(missing)}")

    counts = apply_assigned_bdm_catalog()
    print("apply:", counts)

    sql = text(
        """
        SELECT
            COUNT(*) AS n,
            COUNT(*) FILTER (WHERE btrim(coalesce(assigned_bdm, '')) <> '') AS with_assigned,
            COUNT(*) FILTER (WHERE btrim(coalesce(assigned_bdm, '')) = '') AS empty_assigned
        FROM customer_quickbooks
        """
    )
    with engine.connect() as conn:
        row = conn.execute(sql).mappings().one()
        print(
            "customer_quickbooks after:",
            dict(row),
        )
        dist = conn.execute(
            text(
                """
                SELECT assigned_bdm, COUNT(*) AS n
                FROM customer_quickbooks
                WHERE btrim(coalesce(assigned_bdm, '')) <> ''
                GROUP BY assigned_bdm
                ORDER BY n DESC
                """
            )
        ).mappings().all()
        print("assigned_bdm distribution:")
        for item in dist:
            print(f"  {item['assigned_bdm']}: {item['n']}")

        for table in (
            "quickbooks_customer_analytics",
            "quickbooks_customer_bl_analytics",
            "quickbooks_newcustomer_by_bdm",
            "quickbooks_newcustomer_bl_distribution",
            "quickbooks_customer_inactive_bl_snapshot",
        ):
            try:
                stats = conn.execute(
                    text(
                        f"""
                        SELECT
                            COUNT(*) AS n,
                            COUNT(*) FILTER (
                                WHERE btrim(coalesce(assigned_bdm, '')) <> ''
                            ) AS with_assigned
                        FROM {table}
                        """
                    )
                ).mappings().one()
            except Exception as exc:
                print(f"{table}: {exc}")
                continue
            print(f"{table}: n={stats['n']} with_assigned={stats['with_assigned']}")


if __name__ == "__main__":
    main()
