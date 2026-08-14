"""
Backfill Primus YTD (año calendario → hoy).

Pobla ``primus_quotes``, ``primus_shipments`` y ``primus_shipments_analytics``
por chunks mensuales. El job diario (ultimos N dias) sigue igual despues.

Ejecución:
  python -m services.etl.sync_primus_ytd_backfill
  python -m services.etl.sync_primus_ytd_backfill --year 2026
  python -m services.etl.sync_primus_ytd_backfill --shipments-only
  python -m services.etl.sync_primus_ytd_backfill --quotes-only
"""

from __future__ import annotations

import argparse
import os
import time
from datetime import date
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_env() -> None:
    """Carga `.env` con encodings tolerantes (Windows) antes de secrets/Primus."""
    path = _PROJECT_ROOT / ".env"
    if not path.is_file():
        return
    raw = path.read_bytes()
    content = None
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            content = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if content is None:
        content = raw.decode("utf-8", errors="replace")

    database_urls: list[str] = []
    for line in content.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, val = s.split("=", 1)
        key = key.strip()
        val = val.strip().strip("\"'")
        if not key:
            continue
        if key == "DATABASE_URL":
            if val:
                database_urls.append(val)
            continue
        os.environ[key] = val

    if database_urls:
        # Fuera de Compose, `@db` no resuelve; preferir URL remota/host real.
        preferred = next(
            (u for u in reversed(database_urls) if "@db:" not in u and "@db/" not in u),
            database_urls[-1],
        )
        os.environ["DATABASE_URL"] = preferred


_load_env()

from services.api.primus_dates import iter_month_chunks, ytd_date_range
from services.database import engine
from services.etl.primus_shipments_analytics_transform import (
    refresh_all_primus_shipments_analytics,
)
from services.etl.schema_bootstrap import ensure_primus_api_schema
from services.etl.sync_primus_quotes import run_sync as sync_primus_quotes
from services.etl.sync_primus_shipments import run_sync as sync_primus_shipments
from services.etl.sync_run_log import PIPELINE_PRIMUS_YTD_BACKFILL, register_etl_sync
from services.secrets_env import describe_database_url, get_database_url


def run_backfill(
    *,
    year: int | None = None,
    include_quotes: bool = True,
    include_shipments: bool = True,
    triggered_by: str = "manual",
) -> dict[str, Any]:
    if not include_quotes and not include_shipments:
        raise ValueError("Debe incluir quotes y/o shipments")

    t0 = time.perf_counter()
    date_from, date_to = ytd_date_range(year=year)
    chunks = list(iter_month_chunks(date_from, date_to))
    db_url = get_database_url()
    if not db_url:
        raise RuntimeError("DATABASE_URL no configurada tras cargar .env")

    print("\n=== PRIMUS YTD BACKFILL ===", flush=True)
    print(f"Rango: {date_from} -> {date_to} ({len(chunks)} mes(es))", flush=True)
    print(f"DB: {describe_database_url(db_url)}", flush=True)
    print(f"Quotes: {include_quotes} | Shipments+analytics: {include_shipments}\n", flush=True)

    try:
        print("Asegurando esquema Primus…", flush=True)
        ensure_primus_api_schema(engine)
        print("Esquema OK", flush=True)

        quotes_total = 0
        shipments_total = 0

        for i, (chunk_from, chunk_to) in enumerate(chunks, start=1):
            print(f"\n--- Chunk {i}/{len(chunks)}: {chunk_from} -> {chunk_to} ---")
            if include_quotes:
                quotes_total += sync_primus_quotes(
                    triggered_by=triggered_by,
                    date_from=chunk_from,
                    date_to=chunk_to,
                )
            if include_shipments:
                shipments_total += sync_primus_shipments(
                    triggered_by=triggered_by,
                    date_from=chunk_from,
                    date_to=chunk_to,
                )

        analytics_rows = 0
        if include_shipments:
            print("\nREFRESCANDO analytics completo (todas las filas)…\n")
            analytics_rows = refresh_all_primus_shipments_analytics()

        elapsed = time.perf_counter() - t0
        result = {
            "dateFrom": date_from.isoformat(),
            "dateTo": date_to.isoformat(),
            "chunks": len(chunks),
            "quotesUpserted": quotes_total,
            "shipmentsUpserted": shipments_total,
            "analyticsRows": analytics_rows,
            "elapsedSec": round(elapsed, 1),
        }
        register_etl_sync(
            PIPELINE_PRIMUS_YTD_BACKFILL,
            status="success",
            rows_upserted=shipments_total + quotes_total,
            triggered_by=triggered_by,
        )
        print(
            "\n=== BACKFILL OK ===\n"
            f"quotes={quotes_total}; shipments={shipments_total}; "
            f"analytics={analytics_rows}; chunks={len(chunks)}; "
            f"total {elapsed:.1f}s\n"
        )
        return result

    except Exception as exc:
        register_etl_sync(
            PIPELINE_PRIMUS_YTD_BACKFILL,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Backfill Primus YTD (quotes + shipments)")
    p.add_argument(
        "--year",
        type=int,
        default=None,
        help="Año calendario a cargar (default: año actual o PRIMUS_BACKFILL_YEAR)",
    )
    p.add_argument(
        "--quotes-only",
        action="store_true",
        help="Solo backfill de primus_quotes",
    )
    p.add_argument(
        "--shipments-only",
        action="store_true",
        help="Solo backfill de primus_shipments (+ analytics)",
    )
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    if args.quotes_only and args.shipments_only:
        raise SystemExit("Usa solo uno de --quotes-only / --shipments-only")
    include_quotes = not args.shipments_only
    include_shipments = not args.quotes_only
    run_backfill(
        year=args.year,
        include_quotes=include_quotes,
        include_shipments=include_shipments,
        triggered_by="manual",
    )


if __name__ == "__main__":
    main()
