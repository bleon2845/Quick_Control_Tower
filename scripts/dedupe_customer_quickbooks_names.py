"""Unifica variantes de name_customer que duplican filas en Finances."""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv

load_dotenv(_ROOT / ".env")
load_dotenv(_ROOT / ".env", encoding="latin-1")

from sqlalchemy import text

from services.database import engine
from services.finance_assigned_bdm_catalog import parse_assigned_bdm_assignments
from services.finance_customer_name_normalize import canonicalize_customer_name
from services.secrets_env import describe_database_url

_NAME_NORM_SQL = (
    "regexp_replace(upper(btrim(replace(name_customer, chr(160), ' '))), "
    "'[^A-Z0-9]+', ' ', 'g')"
)

_FACT_TABLES: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("quickbooks_customer_analytics", ("year", "month"), "amount"),
    (
        "quickbooks_customer_bl_analytics",
        ("business_line", "year", "month"),
        "amount",
    ),
    ("quickbooks_newcustomer_by_bdm", ("year", "month"), "amount"),
    (
        "quickbooks_newcustomer_bl_distribution",
        ("year", "month"),
        "new_customer_amount",
    ),
)


def _norm_key(name: str) -> str:
    collapsed = canonicalize_customer_name(name)
    return re.sub(r"[^A-Z0-9]+", " ", collapsed.upper()).strip()


def _score(name: str, assigned: str, official: set[str]) -> tuple:
    canon = canonicalize_customer_name(name)
    return (
        1 if name == canon else 0,
        1 if canon in official or name in official else 0,
        1 if str(assigned or "").strip() else 0,
        0 if "\u00a0" in name else 1,
        -name.count("  "),
    )


def _merge_catalog(conn, variants: list[dict[str, str]], canonical: str) -> None:
    keep = next((row for row in variants if row["name_customer"] == canonical), None)
    assigned = next(
        (row["assigned_bdm"] for row in variants if str(row["assigned_bdm"] or "").strip()),
        "",
    )
    bdm = ""
    for row in variants:
        value = str(row["bdm"] or "").strip()
        if value and value.upper() not in {"CORPORATIVO", "RENTA", "DESCARTAR"}:
            bdm = value
            break
    if not bdm:
        bdm = str((keep or variants[0])["bdm"] or "").strip() or "CORPORATIVO"

    names = [row["name_customer"] for row in variants]
    if keep is None:
        conn.execute(
            text(
                """
                UPDATE customer_quickbooks
                SET name_customer = :canonical
                WHERE name_customer = :current
                """
            ),
            {"canonical": canonical, "current": names[0]},
        )
        names[0] = canonical

    conn.execute(
        text(
            """
            UPDATE customer_quickbooks
            SET bdm = :bdm,
                assigned_bdm = CASE
                    WHEN btrim(coalesce(assigned_bdm, '')) <> '' THEN assigned_bdm
                    ELSE :assigned
                END,
                updated_at = now()
            WHERE name_customer = :canonical
            """
        ),
        {"bdm": bdm, "assigned": assigned, "canonical": canonical},
    )
    for name in names:
        if name == canonical:
            continue
        conn.execute(
            text("DELETE FROM customer_quickbooks WHERE name_customer = :name"),
            {"name": name},
        )


def _merge_fact(
    conn,
    table: str,
    extra_cols: tuple[str, ...],
    amount_col: str,
    names: list[str],
    canonical_name: str,
    canonical_bdm: str,
    canonical_assigned: str,
) -> int:
    placeholders = ", ".join(f":n{i}" for i in range(len(names)))
    params = {f"n{i}": name for i, name in enumerate(names)}
    rows = conn.execute(
        text(
            f"""
            SELECT *
            FROM {table}
            WHERE name_customer IN ({placeholders})
            """
        ),
        params,
    ).mappings().all()
    if not rows:
        return 0

    grouped: dict[tuple, float] = defaultdict(float)
    extras: dict[tuple, dict] = {}
    for row in rows:
        key = tuple(row[col] for col in extra_cols)
        grouped[key] += float(row.get(amount_col) or 0)
        extras[key] = dict(row)

    conn.execute(
        text(f"DELETE FROM {table} WHERE name_customer IN ({placeholders})"),
        params,
    )

    sample = extras[next(iter(extras))]
    insert_cols = [col for col in sample.keys() if col != "updated_at"]
    for key, amount in grouped.items():
        payload = dict(sample)
        payload.update(dict(zip(extra_cols, key, strict=True)))
        payload["name_customer"] = canonical_name
        payload["bdm"] = canonical_bdm
        payload["assigned_bdm"] = canonical_assigned
        payload[amount_col] = amount
        col_sql = ", ".join(insert_cols)
        val_sql = ", ".join(f":{col}" for col in insert_cols)
        conn.execute(
            text(
                f"""
                INSERT INTO {table} ({col_sql}, updated_at)
                VALUES ({val_sql}, now())
                """
            ),
            {col: payload[col] for col in insert_cols},
        )
    return len(rows)


def _merge_inactive(
    conn,
    names: list[str],
    canonical_name: str,
    canonical_bdm: str,
    canonical_assigned: str,
) -> int:
    placeholders = ", ".join(f":n{i}" for i in range(len(names)))
    params = {f"n{i}": name for i, name in enumerate(names)}
    rows = conn.execute(
        text(
            f"""
            SELECT *
            FROM quickbooks_customer_inactive_bl_snapshot
            WHERE name_customer IN ({placeholders})
            """
        ),
        params,
    ).mappings().all()
    if not rows:
        return 0

    by_bl: dict[str, dict] = {}
    for row in rows:
        bl = str(row["business_line"] or "").strip()
        current = by_bl.get(bl)
        if current is None or float(row["prior_month_amount"] or 0) > float(
            current["prior_month_amount"] or 0
        ):
            by_bl[bl] = dict(row)

    conn.execute(
        text(
            f"""
            DELETE FROM quickbooks_customer_inactive_bl_snapshot
            WHERE name_customer IN ({placeholders})
            """
        ),
        params,
    )
    for payload in by_bl.values():
        payload["name_customer"] = canonical_name
        payload["bdm"] = canonical_bdm
        payload["assigned_bdm"] = canonical_assigned
        conn.execute(
            text(
                """
                INSERT INTO quickbooks_customer_inactive_bl_snapshot (
                    name_customer, bdm, assigned_bdm, business_line,
                    analysis_year, analysis_month, prior_month_amount, updated_at
                )
                VALUES (
                    :name_customer, :bdm, :assigned_bdm, :business_line,
                    :analysis_year, :analysis_month, :prior_month_amount, now()
                )
                """
            ),
            payload,
        )
    return len(rows)


def _align_facts_to_catalog(conn) -> int:
    tables = (
        "quickbooks_customer_analytics",
        "quickbooks_customer_bl_analytics",
        "quickbooks_newcustomer_by_bdm",
        "quickbooks_newcustomer_bl_distribution",
        "quickbooks_customer_inactive_bl_snapshot",
    )
    updated = 0
    for table in tables:
        result = conn.execute(
            text(
                f"""
                UPDATE {table} AS t
                SET name_customer = c.name_customer
                FROM customer_quickbooks AS c
                WHERE {_NAME_NORM_SQL.replace("name_customer", "t.name_customer")}
                    = {_NAME_NORM_SQL.replace("name_customer", "c.name_customer")}
                  AND t.name_customer IS DISTINCT FROM c.name_customer
                """
            )
        )
        updated += int(result.rowcount or 0)
    return updated


def main() -> None:
    print("target:", describe_database_url())
    official = {canonicalize_customer_name(name) for name, _ in parse_assigned_bdm_assignments()}
    with engine.begin() as conn:
        catalog = conn.execute(
            text(
                "SELECT name_customer, bdm, assigned_bdm FROM customer_quickbooks"
            )
        ).mappings().all()
        groups: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in catalog:
            item = {
                "name_customer": str(row["name_customer"] or ""),
                "bdm": str(row["bdm"] or ""),
                "assigned_bdm": str(row["assigned_bdm"] or ""),
            }
            groups[_norm_key(item["name_customer"])].append(item)

        duplicates = {key: rows for key, rows in groups.items() if len(rows) > 1}
        print(f"duplicate_groups={len(duplicates)}")
        for key, rows in sorted(duplicates.items()):
            names = [row["name_customer"] for row in rows]
            canonical = canonicalize_customer_name(
                max(rows, key=lambda row: _score(row["name_customer"], row["assigned_bdm"], official))[
                    "name_customer"
                ]
            )
            print(f"  {key!r} -> {canonical!r} from {names}")
            _merge_catalog(conn, rows, canonical)
            catalog_row = conn.execute(
                text(
                    """
                    SELECT name_customer, bdm, assigned_bdm
                    FROM customer_quickbooks
                    WHERE name_customer = :name
                    """
                ),
                {"name": canonical},
            ).mappings().one()
            for table, extra_cols, amount_col in _FACT_TABLES:
                moved = _merge_fact(
                    conn,
                    table,
                    extra_cols,
                    amount_col,
                    names,
                    catalog_row["name_customer"],
                    catalog_row["bdm"],
                    catalog_row["assigned_bdm"],
                )
                print(f"    {table}: {moved} rows")
            moved = _merge_inactive(
                conn,
                names,
                catalog_row["name_customer"],
                catalog_row["bdm"],
                catalog_row["assigned_bdm"],
            )
            print(f"    inactive: {moved} rows")

        conn.execute(
            text(
                f"""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_quickbooks_name_norm
                ON customer_quickbooks (({_NAME_NORM_SQL}))
                """
            )
        )
        aligned = _align_facts_to_catalog(conn)
        print(f"fact_names_aligned={aligned}")

    with engine.connect() as conn:
        remaining = conn.execute(
            text(
                f"""
                SELECT {_NAME_NORM_SQL} AS key, COUNT(*) AS n
                FROM customer_quickbooks
                GROUP BY 1
                HAVING COUNT(*) > 1
                """
            )
        ).all()
        analytics_dupes = conn.execute(
            text(
                f"""
                SELECT {_NAME_NORM_SQL} AS key, COUNT(DISTINCT name_customer) AS n
                FROM quickbooks_customer_analytics
                GROUP BY 1
                HAVING COUNT(DISTINCT name_customer) > 1
                """
            )
        ).all()
        print("catalog_dupes_left=", remaining)
        print("analytics_name_variants_left=", analytics_dupes)
        print(
            "customer_quickbooks=",
            conn.execute(text("SELECT COUNT(*) FROM customer_quickbooks")).scalar(),
        )


if __name__ == "__main__":
    main()
