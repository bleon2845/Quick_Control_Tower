"""Finance analysis pipeline (Next.js settings / API)."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy.exc import OperationalError

from api.app.services.finance.analysis_errors import (
    FinanceAnalysisPipelineError,
    humanize_analysis_error,
)
from api.app.services.finance.response_cache import invalidate_finance_response_cache
from api.app.services.finance.snapshot_service import build_finance_snapshots_for_period
from api.app.services.finance.session_store import (
    clear_system_file_uploads,
    get_session,
    save_session,
    session_files_ready,
)
from services.finance_analysis_pipeline import (
    STATUS_RUNNING,
    FinanceAnalysisPipelineTracker,
    refresh_quickbooks_derived_with_tracker,
)
from services.finance_business_line import run_finance_analysis
from services.finance_customer_analysis import enrich_consolidated_with_customers
from services.finance_db import (
    finance_table_has_rows,
    load_primus_dataframe,
    sync_primus_snapshot,
    sync_quickbooks_register,
)
from services.finance_multisuser import quickapp_analytics_source_frame
from services.finance_primus_analytics import (
    load_primus_analytics_dataframe,
    refresh_primus_analytics,
)
from services.finance_primus_parser import (
    build_primus_validation_detail,
    summarize_primus_for_income_matrix,
    summarize_primus_ftl_for_income_matrix,
)
from services.etl.sync_run_log import PIPELINE_FINANCE_PRIMUS_FILE, register_etl_sync
from services.finance_primus_from_api import (
    load_finance_primus_dataframe_from_open,
    sync_finance_primus_from_open,
)
from services.finance_quickapp_analytics import (
    load_quickapp_analytics_dataframe,
    refresh_quickapp_analytics_for_period,
)
from services.finance_quickapp_service_classification import (
    load_quickapp_service_classification_dataframe,
    refresh_quickapp_service_classification_for_period,
)
from services.finance_register_db import (
    load_consolidated_register_from_db,
    split_register_by_entity,
)
from services.finance_register_income import filter_register_for_period
from services.finance_services_summary import (
    analysis_fecha_solicitud_through_date,
    diagnose_budget_compliance_numeric_issues,
    run_services_summary,
)
from services.finance_analytics_persist import finance_db_operational_hint


def _finance_db_error_message(error: Exception) -> str:
    if isinstance(error, OperationalError):
        return finance_db_operational_hint(error)
    return str(error)


def _step_label(tracker: FinanceAnalysisPipelineTracker, step_key: str) -> str:
    for step in tracker.steps:
        if step.key == step_key:
            return step.label
    return step_key


def _persist_pipeline_failure(
    session,
    tracker: FinanceAnalysisPipelineTracker,
    *,
    user_id: int,
    step_key: str,
    error: Exception,
    year: int,
    month: int,
) -> FinanceAnalysisPipelineError:
    step = tracker._get_step(step_key)  # noqa: SLF001
    if step.status == STATUS_RUNNING:
        tracker.fail(step_key, error)

    tracker.finalize()
    payload = tracker.to_session_payload()
    session.last_pipeline = payload
    save_session(user_id)

    message, hint = humanize_analysis_error(error)
    diagnostics: dict[str, object] = {}
    if step_key == "budget_compliance" or "could not convert string to float" in str(error):
        try:
            diagnostics = diagnose_budget_compliance_numeric_issues(
                year=year,
                month=month,
            )
        except Exception:
            diagnostics = {}

    detail_parts = [message]
    if diagnostics.get("issues"):
        detail_parts.append("Datos detectados: " + "; ".join(diagnostics["issues"]))  # type: ignore[arg-type]
    if hint:
        detail_parts.append(f"Ubicación: {hint}")

    return FinanceAnalysisPipelineError(
        "\n".join(detail_parts),
        step_key=step_key,
        step_label=_step_label(tracker, step_key),
        pipeline=payload,
        hint=hint,
        diagnostics=diagnostics,
    )


def _consolidated_from_session_or_db(user_id: int) -> pd.DataFrame:
    session = get_session(user_id)
    if session.blue_jay is not None and session.quick_logistics is not None:
        return run_finance_analysis(session.blue_jay, session.quick_logistics)

    db_register = load_consolidated_register_from_db()
    if db_register.empty:
        return db_register
    blue_jay, quick_logistics = split_register_by_entity(db_register)
    if blue_jay.empty and quick_logistics.empty:
        return db_register
    return run_finance_analysis(blue_jay, quick_logistics)


def analysis_inputs_ready(user_id: int) -> bool:
    if session_files_ready(get_session(user_id)):
        return True
    try:
        # Primus es opcional (API/ETL diario); solo QuickBooks es obligatorio en BD.
        return finance_table_has_rows("quickbooks")
    except Exception:
        return False


def run_finance_analysis_pipeline(
    user_id: int,
    *,
    year: int,
    month: int,
    period_label: str,
    sync_full_file: bool = False,
    on_progress: Any = None,
) -> dict[str, Any]:
    if not analysis_inputs_ready(user_id):
        raise ValueError(
            "Upload Blue Jay and Quick Logistics files, "
            "or ensure the QuickBooks register exists in PostgreSQL. "
            "Primus is optional (synced from API)."
        )

    session = get_session(user_id)
    pipeline_tracker = FinanceAnalysisPipelineTracker(
        period_label=period_label,
        triggered_by="api_analysis",
        on_state=on_progress,
    )
    log_lines: list[str] = []
    pipeline_tracker.on_line = log_lines.append

    qb_sync = None
    inserted_qb = 0
    primus_aprobado = 0.0
    primus_en_ejecucion = 0.0
    primus_ftl_aprobado = 0.0
    primus_ftl_en_ejecucion = 0.0
    primus_detail = None
    enriched = pd.DataFrame()
    customer_missing: list[str] = []

    try:
        pipeline_tracker.start("consolidate")
        consolidated = _consolidated_from_session_or_db(user_id)
        if consolidated.empty:
            pipeline_tracker.fail(
                "consolidate",
                "No QuickBooks register in session or database.",
            )
            pipeline_tracker.finalize()
            payload = pipeline_tracker.to_session_payload()
            session.last_pipeline = payload
            save_session(user_id)
            raise ValueError(
                "No QuickBooks register in session or database. "
                "Upload Blue Jay and Quick Logistics files, or sync quickbooks first."
            )
        pipeline_tracker.complete("consolidate", rows=len(consolidated))
    except ValueError:
        raise
    except FinanceAnalysisPipelineError:
        raise
    except Exception as error:
        raise _persist_pipeline_failure(
            session,
            pipeline_tracker,
            user_id=user_id,
            step_key="consolidate",
            error=error,
            year=year,
            month=month,
        ) from error

    try:
        pipeline_tracker.start("enrich_customers")
        enriched, customer_missing, customer_summary, _customer_bl_summary = (
            enrich_consolidated_with_customers(
                consolidated,
                year=year,
                month=month,
            )
        )
        pipeline_tracker.complete("enrich_customers", rows=len(enriched))
    except Exception as error:
        raise _persist_pipeline_failure(
            session,
            pipeline_tracker,
            user_id=user_id,
            step_key="enrich_customers",
            error=error,
            year=year,
            month=month,
        ) from error

    pipeline_tracker.start("quickbooks")
    using_session_registers = session_files_ready(session)
    try:
        if using_session_registers:
            qb_source = enriched if sync_full_file else filter_register_for_period(
                enriched,
                year=year,
                month=month,
            )
            qb_sync = sync_quickbooks_register(qb_source, on_progress=log_lines.append)
            inserted_qb = qb_sync.inserted
            pipeline_tracker.complete("quickbooks", rows=inserted_qb)
        else:
            inserted_qb = 0
            pipeline_tracker.skip(
                "quickbooks",
                reason="Using existing quickbooks snapshot from database",
            )
    except Exception as db_error:
        inserted_qb = 0
        pipeline_tracker.fail("quickbooks", _finance_db_error_message(db_error))
        pipeline_tracker.skip_remaining(
            (
                "quickbooks_analytics",
                "quickbooks_customer_analytics",
                "quickbooks_customer_bl_analytics",
                "quickbooks_commercial_ytd",
                "quickbooks_newcustomer_by_bdm",
                "quickbooks_newcustomer_summary_by_bdm",
                "quickbooks_newcustomer_bl_distribution",
                "quickbooks_customer_inactive_bl_snapshot",
            ),
            reason="Skipped — quickbooks sync failed",
        )
    else:
        if using_session_registers:
            if sync_full_file and qb_sync is not None:
                analytics_periods = qb_sync.affected_periods
            else:
                analytics_periods = frozenset({(year, month)})
        else:
            analytics_periods = frozenset({(year, month)})
        try:
            refresh_quickbooks_derived_with_tracker(
                pipeline_tracker,
                affected_periods=analytics_periods,
                analysis_period=(year, month),
                from_scratch=bool(sync_full_file and using_session_registers),
            )
        except Exception as db_error:
            log_lines.append(
                "QuickBooks saved; could not refresh all analytics tables: "
                f"{_finance_db_error_message(db_error)}"
            )

    pipeline_tracker.start("primus")
    primus_raw = pd.DataFrame()
    try:
        if session.primus is not None and not session.primus.empty:
            # Override manual opcional (reemplazo completo del snapshot finance).
            synced = sync_primus_snapshot(session.primus)
            primus_raw = session.primus
            pipeline_tracker.complete("primus", rows=synced)
            try:
                register_etl_sync(
                    PIPELINE_FINANCE_PRIMUS_FILE,
                    status="success",
                    rows_upserted=int(synced or 0),
                    triggered_by="api_analysis",
                    batch_id=pipeline_tracker.batch_id,
                )
            except Exception:
                pass
        else:
            # Fuente preferida: tabla de abiertos (API). No cuenta como update Primus.
            try:
                sync_finance_primus_from_open()
                primus_raw = load_finance_primus_dataframe_from_open(
                    fallback_year=year,
                    fallback_month=month,
                )
                if primus_raw.empty:
                    pipeline_tracker.skip(
                        "primus",
                        reason="No Primus file uploaded; no open Primus rows",
                    )
                    pipeline_tracker.skip(
                        "primus_analytics",
                        reason="Skipped — no Primus rows",
                    )
                else:
                    pipeline_tracker.skip(
                        "primus",
                        reason="No Primus file uploaded; snapshot comes from scheduler/API",
                    )
            except Exception as api_error:
                # Fallback: snapshot finance previo si existe.
                primus_raw = load_primus_dataframe()
                if primus_raw.empty:
                    pipeline_tracker.skip(
                        "primus",
                        reason=f"No Primus file uploaded; open sync unavailable ({api_error})",
                    )
                    pipeline_tracker.skip(
                        "primus_analytics",
                        reason="Skipped — no Primus rows",
                    )
                else:
                    pipeline_tracker.skip(
                        "primus",
                        reason=(
                            "No Primus file uploaded; using existing snapshot "
                            f"({api_error})"
                        ),
                    )
    except Exception as db_error:
        pipeline_tracker.fail("primus", _finance_db_error_message(db_error))
        pipeline_tracker.skip(
            "primus_analytics",
            reason="Skipped — primus load failed",
        )
    else:
        if not primus_raw.empty:
            pipeline_tracker.start("primus_analytics")
            try:
                analytics_rows = refresh_primus_analytics(primus_raw)
                pipeline_tracker.complete("primus_analytics", rows=analytics_rows)
            except Exception as db_error:
                pipeline_tracker.fail(
                    "primus_analytics",
                    _finance_db_error_message(db_error),
                )
            try:
                primus_aprobado, primus_en_ejecucion = summarize_primus_for_income_matrix(
                    primus_raw
                )
                primus_ftl_aprobado, primus_ftl_en_ejecucion = (
                    summarize_primus_ftl_for_income_matrix(primus_raw)
                )
                primus_detail = build_primus_validation_detail(primus_raw)
            except Exception as error:
                raise _persist_pipeline_failure(
                    session,
                    pipeline_tracker,
                    user_id=user_id,
                    step_key="primus",
                    error=error,
                    year=year,
                    month=month,
                ) from error

    try:
        pipeline_tracker.start("budget_compliance")
        result = run_services_summary(
            year=year,
            month=month,
            primus_aprobado=primus_aprobado,
            primus_en_ejecucion=primus_en_ejecucion,
            primus_ftl_aprobado=primus_ftl_aprobado,
            primus_ftl_en_ejecucion=primus_ftl_en_ejecucion,
            primus_detail=primus_detail,
            consolidated_register=enriched,
        )
        result.customer_missing = customer_missing
        result.customer_month_summary = customer_summary
        try:
            result.primus_analytics = load_primus_analytics_dataframe()
        except Exception:
            result.primus_analytics = None
        try:
            analytics_source = quickapp_analytics_source_frame(result)
            refresh_quickapp_analytics_for_period(
                analytics_source,
                year=year,
                month=month,
            )
            refresh_quickapp_service_classification_for_period(
                result.bi_smart_month_raw,
                year=year,
                month=month,
                batch_size=1000,
            )
            result.quickapp_analytics = load_quickapp_analytics_dataframe(
                year=year,
                month=month,
            )
            result.quickapp_service_classification = (
                load_quickapp_service_classification_dataframe(
                    year=year,
                    month=month,
                )
            )
            result.quickapp_fecha_solicitud_through = analysis_fecha_solicitud_through_date()
        except Exception as db_error:
            log_lines.append(
                "Budget Compliance ready; could not refresh QuickApp tables: "
                f"{_finance_db_error_message(db_error)}"
            )
            result.quickapp_analytics = None
            result.quickapp_service_classification = None
        pipeline_tracker.complete(
            "budget_compliance",
            rows=len(result.matrix) if result.matrix is not None else 0,
        )
    except Exception as error:
        raise _persist_pipeline_failure(
            session,
            pipeline_tracker,
            user_id=user_id,
            step_key="budget_compliance",
            error=error,
            year=year,
            month=month,
        ) from error

    pipeline_tracker.finalize()
    payload = pipeline_tracker.to_session_payload()
    session.last_pipeline = payload
    clear_system_file_uploads(session)
    save_session(user_id)
    invalidate_finance_response_cache()

    try:
        build_finance_snapshots_for_period(year, month)
    except Exception:
        log_lines.append("Dashboard snapshots could not be refreshed for this period.")

    return {
        "ok": True,
        "insertedQuickbooks": inserted_qb,
        "pipeline": payload,
        "log": log_lines,
        "customerMissingCount": len(customer_missing),
    }
