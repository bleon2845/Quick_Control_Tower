"""Orchestrate dashboard snapshot refresh (transform-only)."""

from __future__ import annotations

import logging
import time
from typing import Any, Literal

from sqlalchemy.engine import Engine

from api.app.services.finance.snapshot_service import build_all_finance_snapshots
from api.app.services.kpi.inbound_snapshot_service import build_all_inbound_snapshots
from api.app.services.kpi.outbound_snapshot_service import build_all_outbound_snapshots
from api.app.services.snapshot.store import write_run_finish, write_run_start
from services.database import get_engine
from services.etl.mintsoft_asn_analytics_transform import refresh_mintsoft_asn_analytics
from services.etl.mintsoft_orders_analytics_transform import refresh_mintsoft_orders_analytics
from services.finance_analytics_refresh import refresh_all_quickbooks_derived_analytics_from_scratch
from services.finance_primus_analytics import refresh_primus_analytics
from services.finance_quickapp_analytics import refresh_quickapp_analytics_for_period
from services.finance_quickapp_service_classification import (
    refresh_quickapp_service_classification_for_period,
)
from services.finance_view_context import load_last_analysis_period
from services.kpi_mv import refresh_kpi_materialized_views

logger = logging.getLogger("qct.snapshot.builder")

ModuleChoice = Literal["finance", "inbound", "outbound", "all"]


def _refresh_finance_analytics(
    *,
    eng: Engine,
    period: tuple[int, int] | None,
    verbose: bool,
) -> dict[str, Any]:
    from services.finance_db import load_primus_dataframe
    from services.finance_multisuser import build_services_summary_from_database

    steps: dict[str, Any] = {}
    t0 = time.perf_counter()
    counts = refresh_all_quickbooks_derived_analytics_from_scratch(eng=eng)
    steps["quickbooks_analytics"] = {
        "rows": counts.get("quickbooks_analytics", 0),
        "durationMs": round((time.perf_counter() - t0) * 1000, 2),
    }
    if verbose:
        logger.info(f"  quickbooks_analytics: {steps['quickbooks_analytics']['rows']:,} rows")

    t0 = time.perf_counter()
    primus_df = load_primus_dataframe(eng=eng)
    primus_rows = refresh_primus_analytics(primus_df, eng=eng) if not primus_df.empty else 0
    steps["primus_analytics"] = {
        "rows": primus_rows,
        "durationMs": round((time.perf_counter() - t0) * 1000, 2),
    }
    if verbose:
        logger.info(f"  primus_analytics: {primus_rows:,} rows")

    target = period or load_last_analysis_period(eng=eng)
    if target is not None:
        year, month = target
        t0 = time.perf_counter()
        try:
            validation = build_services_summary_from_database(year=year, month=month, eng=eng)
            qa_rows = 0
            qc_rows = 0
            if validation is not None and validation.matrix is not None:
                qa_rows = refresh_quickapp_analytics_for_period(
                    validation.bi_smart_used_in_matrix,
                    year=year,
                    month=month,
                    eng=eng,
                )
                qc_rows = refresh_quickapp_service_classification_for_period(
                    validation.bi_smart_month_raw,
                    year=year,
                    month=month,
                    eng=eng,
                )
            steps["quickapp"] = {
                "year": year,
                "month": month,
                "analyticsRows": qa_rows,
                "classificationRows": qc_rows,
                "durationMs": round((time.perf_counter() - t0) * 1000, 2),
            }
            if verbose:
                logger.info(
                    f"  quickapp {month}/{year}: analytics={qa_rows}, classification={qc_rows}"
                )
        except Exception as exc:
            steps["quickapp"] = {"year": year, "month": month, "error": str(exc)}
            if verbose:
                logger.info(f"  quickapp refresh skipped: {exc}")

    return steps


def _refresh_inbound_analytics(*, eng: Engine, verbose: bool) -> dict[str, Any]:
    t0 = time.perf_counter()
    rows = refresh_mintsoft_asn_analytics(eng, verbose=verbose)
    duration = round((time.perf_counter() - t0) * 1000, 2)
    if verbose:
        logger.info(f"  mintsoft_asn_analytics: {rows:,} rows ({duration}ms)")
    t0 = time.perf_counter()
    refresh_kpi_materialized_views(eng=eng)
    mv_duration = round((time.perf_counter() - t0) * 1000, 2)
    if verbose:
        logger.info(f"  materialized views refreshed ({mv_duration}ms)")
    return {"asn_analytics_rows": rows, "durationMs": duration, "mvDurationMs": mv_duration}


def _refresh_outbound_analytics(*, eng: Engine, verbose: bool) -> dict[str, Any]:
    t0 = time.perf_counter()
    rows = refresh_mintsoft_orders_analytics(eng, refresh_all=True, verbose=verbose)
    duration = round((time.perf_counter() - t0) * 1000, 2)
    if verbose:
        logger.info(f"  mintsoft_orders_analytics: {rows:,} rows ({duration}ms)")
    t0 = time.perf_counter()
    refresh_kpi_materialized_views(eng=eng)
    mv_duration = round((time.perf_counter() - t0) * 1000, 2)
    if verbose:
        logger.info(f"  materialized views refreshed ({mv_duration}ms)")
    return {"orders_analytics_rows": rows, "durationMs": duration, "mvDurationMs": mv_duration}


def refresh_module_snapshots(
    module: ModuleChoice,
    *,
    dry_run: bool = False,
    verbose: bool = False,
    period: tuple[int, int] | None = None,
    months_back: int | None = None,
    eng: Engine | None = None,
) -> dict[str, Any]:
    db = eng or get_engine()
    run_id = 0 if dry_run else write_run_start(module=module, eng=db)
    started = time.perf_counter()
    steps: dict[str, Any] = {"module": module, "dryRun": dry_run}

    try:
        if module in ("finance", "all"):
            if verbose or dry_run:
                logger.info("[finance] analytics refresh…")
            if dry_run:
                steps["finance"] = {"skipped": True, "reason": "dry-run"}
            else:
                analytics_steps = _refresh_finance_analytics(
                    eng=db, period=period, verbose=verbose
                )
                if verbose:
                    logger.info("[finance] building snapshots…")
                snapshot_results = build_all_finance_snapshots(
                    periods=[period] if period else None,
                    months_back=None if period else months_back,
                    eng=db,
                )
                steps["finance"] = {
                    "analytics": analytics_steps,
                    "snapshots": snapshot_results,
                }
                if verbose:
                    logger.info(f"[finance] snapshots written: {len(snapshot_results)}")

        if module in ("inbound", "all"):
            if verbose or dry_run:
                logger.info("[inbound] analytics refresh…")
            if dry_run:
                steps["inbound"] = {"skipped": True, "reason": "dry-run"}
            else:
                analytics_steps = _refresh_inbound_analytics(eng=db, verbose=verbose)
                if verbose:
                    logger.info("[inbound] building snapshots…")
                snapshot_results = build_all_inbound_snapshots(eng=db)
                steps["inbound"] = {
                    "analytics": analytics_steps,
                    "snapshots": snapshot_results,
                }
                if verbose:
                    logger.info(f"[inbound] snapshot sets: {len(snapshot_results)}")

        if module in ("outbound", "all"):
            if verbose or dry_run:
                logger.info("[outbound] analytics refresh…")
            if dry_run:
                steps["outbound"] = {"skipped": True, "reason": "dry-run"}
            else:
                analytics_steps = _refresh_outbound_analytics(eng=db, verbose=verbose)
                if verbose:
                    logger.info("[outbound] building snapshots…")
                snapshot_results = build_all_outbound_snapshots(eng=db)
                steps["outbound"] = {
                    "analytics": analytics_steps,
                    "snapshots": snapshot_results,
                }
                if verbose:
                    logger.info(f"[outbound] snapshot sets: {len(snapshot_results)}")

        steps["totalDurationMs"] = round((time.perf_counter() - started) * 1000, 2)
        if not dry_run:
            write_run_finish(run_id, status="ok", steps_json=steps, eng=db)
        steps["runId"] = run_id
        return steps
    except Exception as exc:
        logger.exception("Snapshot refresh failed for %s", module)
        if not dry_run and run_id:
            write_run_finish(run_id, status="error", steps_json=steps, error=str(exc), eng=db)
        raise
