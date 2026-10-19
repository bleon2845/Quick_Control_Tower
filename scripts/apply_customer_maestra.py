"""Aplica ``data/Mestra 2.xlsx`` a ``customer_quickbooks``.

BDM ANTERIOR → ``bdm``. BDM ASIGNADO → ``assigned_bdm``.
Las columnas de perfil se agregan al catálogo. No pisa el nombre ya guardado.
"""

from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv

load_dotenv(_ROOT / ".env")
load_dotenv(_ROOT / ".env", encoding="latin-1")

import pandas as pd
from sqlalchemy import text

from services.database import engine
from services.finance_assigned_bdm_catalog import backfill_assigned_bdm_on_finance_tables
from services.finance_customer_name_normalize import (
    build_customer_name_canonical_map,
    canonicalize_customer_name,
    customer_name_lookup_key,
    normalize_commercial_bdm_name,
)
from services.finance_customer_quickbooks import ensure_customer_quickbooks_schema
from services.secrets_env import describe_database_url

EXCEL_TO_DB = {
    "CLIENTE": "name_customer",
    "BDM ANTERIOR": "bdm",
    "BDM ASIGNADO": "assigned_bdm",
    "PERFIL DEL CLIENTE": "customer_profile",
    "INDUSTRIA": "industry",
    "PAIS ORIGEN": "origin_country",
    "IDIOMA": "customer_language",
    "REGION": "region",
}

UPDATE_SQL = text(
    """
    UPDATE customer_quickbooks
    SET
        bdm = :bdm,
        assigned_bdm = :assigned_bdm,
        customer_profile = :customer_profile,
        industry = :industry,
        origin_country = :origin_country,
        customer_language = :customer_language,
        region = :region,
        updated_at = now()
    WHERE name_customer = :name_customer
    """
)

INSERT_SQL = text(
    """
    INSERT INTO customer_quickbooks (
        name_customer, bdm, assigned_bdm,
        customer_profile, industry, origin_country, customer_language, region,
        updated_at
    )
    VALUES (
        :name_customer, :bdm, :assigned_bdm,
        :customer_profile, :industry, :origin_country, :customer_language, :region,
        now()
    )
    """
)


def _fold(value: object) -> str:
    raw = " ".join(str(value or "").replace("\xa0", " ").split()).upper()
    nfd = unicodedata.normalize("NFD", raw)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def _cell(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return " ".join(str(value).replace("\xa0", " ").split())


def read_maestra(path: Path) -> pd.DataFrame:
    raw = pd.read_excel(path)
    rename: dict[str, str] = {}
    for col in raw.columns:
        key = _fold(col)
        if key in EXCEL_TO_DB:
            rename[col] = EXCEL_TO_DB[key]
    missing = [label for label in EXCEL_TO_DB if EXCEL_TO_DB[label] not in rename.values()]
    if missing:
        found = ", ".join(repr(c) for c in raw.columns)
        raise ValueError(f"Missing Excel columns {missing}. Found: {found}")
    frame = raw.rename(columns=rename).loc[:, list(EXCEL_TO_DB.values())].copy()
    for col in frame.columns:
        frame[col] = frame[col].map(_cell)
    return frame


def _load_catalog() -> list[dict[str, str]]:
    sql = text("SELECT name_customer, bdm, assigned_bdm FROM customer_quickbooks")
    with engine.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return [
        {
            "name_customer": str(row["name_customer"] or "").strip(),
            "bdm": str(row["bdm"] or "").strip(),
            "assigned_bdm": str(row["assigned_bdm"] or "").strip(),
        }
        for row in rows
        if str(row["name_customer"] or "").strip()
    ]


def apply_maestra(path: Path, *, insert_missing: bool) -> dict[str, object]:
    ensure_customer_quickbooks_schema(seed_assigned_bdm=False)
    excel = read_maestra(path)
    catalog = _load_catalog()
    by_key: dict[str, list[dict[str, str]]] = {}
    for row in catalog:
        by_key.setdefault(customer_name_lookup_key(row["name_customer"]), []).append(row)

    commercial = excel["bdm"].tolist() + excel["assigned_bdm"].tolist()
    bdm_map = build_customer_name_canonical_map(commercial)

    updates: list[dict[str, str]] = []
    inserts: list[dict[str, str]] = []
    cannot_update: list[dict[str, str]] = []
    ambiguous: list[dict[str, str]] = []
    discard: list[str] = []
    seen_excel: set[str] = set()

    for excel_row in excel.to_dict(orient="records"):
        name = canonicalize_customer_name(excel_row["name_customer"])
        key = customer_name_lookup_key(name)
        payload = {
            "name_customer": name,
            "bdm": normalize_commercial_bdm_name(excel_row["bdm"], canonical_map=bdm_map),
            "assigned_bdm": normalize_commercial_bdm_name(
                excel_row["assigned_bdm"], canonical_map=bdm_map
            ),
            "customer_profile": excel_row["customer_profile"],
            "industry": excel_row["industry"],
            "origin_country": excel_row["origin_country"],
            "customer_language": excel_row["customer_language"],
            "region": excel_row["region"],
        }
        if not name or not payload["bdm"] or not payload["assigned_bdm"]:
            cannot_update.append(
                {"name": name or excel_row["name_customer"], "reason": "missing required fields"}
            )
            continue
        if key in seen_excel:
            cannot_update.append({"name": name, "reason": "duplicate in Excel"})
            continue
        seen_excel.add(key)
        if payload["assigned_bdm"].upper() == "DESCARTAR":
            discard.append(name)

        hits = by_key.get(key, [])
        if len(hits) == 1:
            payload["name_customer"] = hits[0]["name_customer"]
            updates.append(payload)
        elif len(hits) > 1:
            ambiguous.append(
                {
                    "name": name,
                    "reason": "ambiguous match: "
                    + ", ".join(item["name_customer"] for item in hits),
                }
            )
        elif insert_missing:
            inserts.append(payload)
        else:
            cannot_update.append({"name": name, "reason": "not in customer_quickbooks"})

    excel_keys = seen_excel
    db_only = [
        row["name_customer"]
        for row in catalog
        if customer_name_lookup_key(row["name_customer"]) not in excel_keys
    ]

    with engine.begin() as conn:
        for record in updates:
            conn.execute(UPDATE_SQL, record)
        for record in inserts:
            conn.execute(INSERT_SQL, record)

    backfilled = backfill_assigned_bdm_on_finance_tables()

    return {
        "excel_rows": len(excel),
        "updated": len(updates),
        "inserted": len(inserts),
        "cannot_update": cannot_update + ambiguous,
        "discard": discard,
        "db_only": db_only,
        "backfilled": backfilled,
        "inserted_names": [row["name_customer"] for row in inserts],
        "updated_names": [row["name_customer"] for row in updates],
    }


def _write_report(report_path: Path, excel_path: Path, result: dict[str, object]) -> None:
    lines = [
        f"source: {excel_path}",
        f"target: {describe_database_url()}",
        f"excel_rows: {result['excel_rows']}",
        f"updated: {result['updated']}",
        f"inserted: {result['inserted']}",
        f"cannot_update: {len(result['cannot_update'])}",
        f"in_db_not_in_excel: {len(result['db_only'])}",
        f"assigned_bdm=DESCARTAR: {len(result['discard'])}",
        f"analytics_assigned_backfill_rows: {result['backfilled']}",
        "",
        "== Inserted (Excel not in DB) ==",
    ]
    inserted_names = result["inserted_names"]
    if isinstance(inserted_names, list) and inserted_names:
        lines.extend(str(name) for name in inserted_names)
    else:
        lines.append("(none)")
    lines += ["", "== Cannot update =="]
    cannot = result["cannot_update"]
    if isinstance(cannot, list) and cannot:
        for item in cannot:
            if isinstance(item, dict):
                lines.append(f"{item.get('name')}: {item.get('reason')}")
            else:
                lines.append(str(item))
    else:
        lines.append("(none)")
    lines += ["", "== Assigned BDM DESCARTAR =="]
    discard = result["discard"]
    if isinstance(discard, list) and discard:
        lines.extend(str(name) for name in discard)
    else:
        lines.append("(none)")
    lines += ["", "== In customer_quickbooks but not in Excel =="]
    db_only = result["db_only"]
    if isinstance(db_only, list) and db_only:
        lines.extend(str(name) for name in db_only)
    else:
        lines.append("(none)")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--file",
        default=str(_ROOT / "data" / "Mestra 2.xlsx"),
        help="Ruta del Excel maestra",
    )
    parser.add_argument(
        "--no-insert",
        action="store_true",
        help="No insertar clientes del Excel que no estén en la tabla",
    )
    args = parser.parse_args()
    excel_path = Path(args.file)
    if not excel_path.is_file():
        print(f"Excel not found: {excel_path}", file=sys.stderr)
        return 1
    print("target:", describe_database_url())
    result = apply_maestra(excel_path, insert_missing=not args.no_insert)
    report_path = _ROOT / "reports" / "customer_maestra_mestra2.txt"
    _write_report(report_path, excel_path, result)
    print(f"excel_rows={result['excel_rows']}")
    print(f"updated={result['updated']}")
    print(f"inserted={result['inserted']}")
    print(f"cannot_update={len(result['cannot_update'])}")
    print(f"in_db_not_in_excel={len(result['db_only'])}")
    print(f"assigned_bdm_DESCARTAR={len(result['discard'])}")
    print(f"report={report_path}")
    inserted_names = result["inserted_names"]
    if isinstance(inserted_names, list) and inserted_names:
        print("inserted_names:")
        for name in inserted_names:
            print(f"  {name}")
    cannot = result["cannot_update"]
    if isinstance(cannot, list) and cannot:
        print("cannot_update:")
        for item in cannot:
            if isinstance(item, dict):
                print(f"  {item.get('name')}: {item.get('reason')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
