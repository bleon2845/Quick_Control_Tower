"""
Export sample ETL extract used by Transport (service tracking).

Writes flat CSVs (one column per field) for:
  - Primus: primus_shipments_analytics rows refreshed today (dashboard source)
  - Primus: primus_shipments rows refreshed today (raw ETL upsert)
  - QuickApp: bi_smart_services_report_all rows synced today (payload flattened)

Usage (from repo / api container):
  python scripts/export_transport_etl_sample.py
  python scripts/export_transport_etl_sample.py --as-of 2026-11-09
"""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from services.database import engine

_ROOT = Path(__file__).resolve().parents[1]
_OUT_DIR = _ROOT / "data"


def _parse_day(raw: str | None) -> date:
    if not raw:
        return date.today()
    return date.fromisoformat(raw)


def _json_cell(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def _flatten_payload(df: pd.DataFrame, payload_col: str = "row_payload") -> pd.DataFrame:
    if payload_col not in df.columns or df.empty:
        return df
    payloads = []
    for raw in df[payload_col].tolist():
        if isinstance(raw, dict):
            payloads.append(raw)
        elif isinstance(raw, str) and raw.strip():
            try:
                payloads.append(json.loads(raw))
            except json.JSONDecodeError:
                payloads.append({})
        else:
            payloads.append({})
    flat = pd.json_normalize(payloads)
    flat.columns = [f"payload.{c}" for c in flat.columns]
    base = df.drop(columns=[payload_col]).reset_index(drop=True)
    return pd.concat([base, flat], axis=1)


def _write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Ensure every cell is a scalar column; serialize nested leftovers.
    out = df.copy()
    # Deduplicate column labels if any collided.
    if out.columns.duplicated().any():
        renamed: list[str] = []
        seen: dict[str, int] = {}
        for name in map(str, out.columns):
            n = seen.get(name, 0)
            seen[name] = n + 1
            renamed.append(name if n == 0 else f"{name}__{n}")
        out.columns = renamed
    for col in list(out.columns):
        series = out[col]
        if not isinstance(series, pd.Series):
            continue
        if series.dtype == object:
            out[col] = series.map(
                lambda v: json.dumps(v, ensure_ascii=False, default=str)
                if isinstance(v, (dict, list))
                else ("" if v is None or (isinstance(v, float) and pd.isna(v)) else v)
            )
    out.to_csv(path, index=False, encoding="utf-8-sig")


def export_for_day(as_of: date) -> dict[str, object]:
    stamp = as_of.isoformat()
    report: dict[str, object] = {
        "as_of": stamp,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "files": [],
    }

    with engine.connect() as conn:
        analytics = pd.read_sql(
            text(
                """
                SELECT *
                FROM primus_shipments_analytics
                WHERE db_updated_at::date = :d
                ORDER BY track_book_date DESC NULLS LAST, bol_id
                """
            ),
            conn,
            params={"d": as_of},
        )
        shipments = pd.read_sql(
            text(
                """
                SELECT *
                FROM primus_shipments
                WHERE COALESCE(db_updated_at, synced_at)::date = :d
                ORDER BY book_date DESC NULLS LAST, bol_id
                """
            ),
            conn,
            params={"d": as_of},
        )
        qa_services = pd.read_sql(
            text(
                """
                SELECT id, fecha_solicitud, services_lines_name, estado,
                       invoicing_status, synced_at, row_payload
                FROM bi_smart_services_report_all
                WHERE synced_at::date = :d
                ORDER BY fecha_solicitud DESC NULLS LAST, id
                """
            ),
            conn,
            params={"d": as_of},
        )

    # Drop heavy nested payload from shipments as a JSON string column (still one field).
    if "payload" in shipments.columns:
        shipments["payload"] = shipments["payload"].map(_json_cell)

    qa_flat = _flatten_payload(qa_services, "row_payload")

    files = [
        (
            f"transport_etl_primus_analytics_synced_{stamp}.csv",
            analytics,
            "primus_shipments_analytics (dashboard Transport; rows refreshed by ETL that day)",
        ),
        (
            f"transport_etl_primus_shipments_synced_{stamp}.csv",
            shipments,
            "primus_shipments (raw Primus upsert that day)",
        ),
        (
            f"transport_etl_quickapp_services_synced_{stamp}.csv",
            qa_flat,
            "bi_smart_services_report_all (QuickApp services; base cols + flattened row_payload)",
        ),
    ]

    for name, frame, note in files:
        path = _OUT_DIR / name
        _write_csv(frame, path)
        report["files"].append(
            {
                "file": str(path.relative_to(_ROOT)).replace("\\", "/"),
                "rows": int(len(frame)),
                "columns": list(frame.columns),
                "column_count": int(len(frame.columns)),
                "note": note,
            }
        )
        print(f"Wrote {path} rows={len(frame)} cols={len(frame.columns)}")

    meta_path = _OUT_DIR / f"transport_etl_extract_readme_{stamp}.json"
    meta_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {meta_path}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: today server date)")
    args = parser.parse_args()
    export_for_day(_parse_day(args.as_of))


if __name__ == "__main__":
    main()
