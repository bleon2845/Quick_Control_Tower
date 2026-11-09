"""Finance file uploads and database update actions."""

from __future__ import annotations

from typing import Any, Literal

import pandas as pd

from api.app.services.finance.session_store import (
    FinanceUploadSession,
    append_session_message,
    clear_analysis_outputs,
    clear_downstream_from_blue_jay,
    clear_downstream_from_quick,
    clear_system_file_uploads,
    dedupe_session_messages,
    get_session,
    save_session,
    session_files_ready,
)
from services.finance_analytics_refresh import (
    refresh_all_quickbooks_derived_analytics_from_scratch,
    refresh_bdm_dependent_analytics_from_scratch,
)
from services.finance_budget import (
    build_budget_template_csv,
    parse_budget_file,
    upsert_budget_rows,
    validate_budget_df,
)
from services.finance_customer_quickbooks import (
    build_customer_template_csv,
    parse_customer_file,
    upsert_customer_rows,
    validate_customer_df,
)
from services.finance_db import finance_table_has_rows
from services.finance_register_parser import parse_finance_register
from services.finance_primus_parser import parse_primus_file
from services.finance_quickbooks_newcustomer_by_bdm import (
    build_newcustomer_by_bdm_template_csv,
    parse_newcustomer_by_bdm_file,
    upsert_newcustomer_by_bdm_upload_rows,
    validate_newcustomer_by_bdm_upload_df,
)
from services.finance_view_context import finance_db_has_view_data
from services.finance_warehouse_tariff import (
    build_warehouse_tariff_template_csv,
    parse_warehouse_tariff_file,
    upsert_warehouse_tariff_rows,
    validate_warehouse_tariff_df,
    warehouse_tariff_row_count,
)

UploadKind = Literal[
    "blue_jay",
    "quick_logistics",
    "primus",
    "budget",
    "customer",
    "newcustomer",
    "warehouse_tariff",
]

TemplateKind = Literal["budget", "customer", "newcustomer", "warehouse_tariff"]


def _session_row_count(frame: pd.DataFrame | None) -> int:
    return len(frame) if frame is not None else 0


def _actor_email(user_id: int) -> str:
    from services.app_auth_store import find_user_by_id

    user = find_user_by_id(user_id)
    return str(getattr(user, "email", "") or "").strip()


def _warehouse_status(count_fn: Any) -> dict[str, Any]:
    try:
        rows = int(count_fn() or 0)
    except Exception:
        rows = 0
    return {"loaded": rows > 0, "rows": rows}


def _upload_status(session: FinanceUploadSession) -> dict[str, Any]:
    return {
        "blueJay": {"loaded": session.blue_jay is not None, "rows": _session_row_count(session.blue_jay)},
        "quickLogistics": {
            "loaded": session.quick_logistics is not None,
            "rows": _session_row_count(session.quick_logistics),
        },
        "primus": {"loaded": session.primus is not None, "rows": _session_row_count(session.primus)},
        "budgetPending": {
            "loaded": session.budget_pending is not None,
            "rows": _session_row_count(session.budget_pending),
        },
        "customerPending": {
            "loaded": session.customer_pending is not None,
            "rows": _session_row_count(session.customer_pending),
        },
        "newcustomerPending": {
            "loaded": session.newcustomer_pending is not None,
            "rows": _session_row_count(session.newcustomer_pending),
        },
        "warehouseTariff": _warehouse_status(warehouse_tariff_row_count),
        "sessionFilesReady": session_files_ready(session),
    }


def _persist_upload_status(user_id: int, session: FinanceUploadSession) -> dict[str, Any]:
    save_session(user_id)
    return _upload_status(session)


def clear_system_uploads(user_id: int) -> dict[str, Any]:
    session = get_session(user_id)
    clear_system_file_uploads(session)
    return {"ok": True, **_persist_upload_status(user_id, session)}


def build_uploads_status(user_id: int) -> dict[str, Any]:
    session = get_session(user_id)
    dedupe_session_messages(session)
    db_ready = False
    try:
        # Primus ya no es obligatorio: basta QuickBooks (BJ+QL) en BD.
        db_ready = finance_table_has_rows("quickbooks")
    except Exception:
        db_ready = False

    return {
        **_persist_upload_status(user_id, session),
        "analysisInputsReady": session_files_ready(session) or db_ready,
        "dbSnapshotsReady": db_ready,
        "dbHasViewData": finance_db_has_view_data(),
        "lastPipeline": session.last_pipeline,
        "messages": list(session.messages),
    }


def upload_finance_file(
    user_id: int,
    kind: UploadKind,
    *,
    file_bytes: bytes,
    filename: str,
) -> dict[str, Any]:
    session = get_session(user_id)
    session.messages.clear()

    if kind == "blue_jay":
        try:
            result = parse_finance_register(file_bytes, filename=filename)
        except ValueError as error:
            session.blue_jay = None
            raise ValueError(str(error)) from error
        session.blue_jay = result.dataframe
        clear_downstream_from_blue_jay(session)
        return {"ok": True, "rows": len(result.dataframe), **_persist_upload_status(user_id, session)}

    if kind == "quick_logistics":
        if session.blue_jay is None:
            raise ValueError("Load Blue Jay Trucking file first.")
        try:
            result = parse_finance_register(file_bytes, filename=filename)
        except ValueError as error:
            session.quick_logistics = None
            raise ValueError(str(error)) from error
        session.quick_logistics = result.dataframe
        clear_downstream_from_quick(session)
        return {"ok": True, "rows": len(result.dataframe), **_persist_upload_status(user_id, session)}

    if kind == "primus":
        # Opcional: override manual; ya no exige Quick Logistics previo.
        try:
            primus_df = parse_primus_file(file_bytes, filename=filename)
        except Exception as error:
            session.primus = None
            raise ValueError(str(error)) from error
        session.primus = primus_df
        clear_analysis_outputs(session)
        return {"ok": True, "rows": len(primus_df), **_persist_upload_status(user_id, session)}

    if kind == "budget":
        raw = parse_budget_file(file_bytes, filename=filename)
        ok, errors = validate_budget_df(raw)
        if not ok:
            session.budget_pending = None
            raise ValueError("; ".join(errors))
        session.budget_pending = raw
        return {"ok": True, "rows": len(raw), **_persist_upload_status(user_id, session)}

    if kind == "customer":
        raw = parse_customer_file(file_bytes, filename=filename)
        ok, errors = validate_customer_df(raw)
        if not ok:
            session.customer_pending = None
            raise ValueError("\n".join(errors))
        session.customer_pending = raw
        return {"ok": True, "rows": len(raw), **_persist_upload_status(user_id, session)}

    if kind == "warehouse_tariff":
        raw = parse_warehouse_tariff_file(file_bytes, filename=filename)
        ok, errors = validate_warehouse_tariff_df(raw)
        if not ok:
            raise ValueError("\n".join(errors))
        result = upsert_warehouse_tariff_rows(raw)
        append_session_message(
            session,
            f"Warehouse tariff updated: {int(result['rows']):,} row(s) for {len(result['clients'])} client(s).",
        )
        from api.app.services.finance.response_cache import invalidate_finance_response_cache

        invalidate_finance_response_cache()
        return {
            "ok": True,
            "rows": int(result["rows"]),
            "inserted": int(result["inserted"]),
            "clients": result["clients"],
            **_persist_upload_status(user_id, session),
        }

    raw = parse_newcustomer_by_bdm_file(file_bytes, filename=filename)
    ok, errors = validate_newcustomer_by_bdm_upload_df(raw)
    if not ok:
        session.newcustomer_pending = None
        raise ValueError("; ".join(errors))
    session.newcustomer_pending = raw
    return {"ok": True, "rows": len(raw), **_persist_upload_status(user_id, session)}


def commit_budget_update(user_id: int) -> dict[str, Any]:
    session = get_session(user_id)
    if session.budget_pending is None:
        raise ValueError("No budget file pending. Upload a budget file first.")
    pending = session.budget_pending
    updated = upsert_budget_rows(pending)
    session.budget_pending = None
    clear_analysis_outputs(session)
    append_session_message(session, f"Budget database updated: {updated:,} record(s).")

    from services.finance_quickbooks_analytics import refresh_quickbooks_analytics
    from api.app.services.finance.response_cache import invalidate_finance_response_cache

    affected: set[tuple[int, int]] = set()
    if pending is not None and not pending.empty:
        for _, row in pending.iterrows():
            try:
                affected.add((int(row["YEAR"]), int(row["MONTH"])))
            except (KeyError, TypeError, ValueError):
                continue
    try:
        refresh_quickbooks_analytics(affected_periods=affected or None)
    except Exception:
        pass
    try:
        invalidate_finance_response_cache()
    except Exception:
        pass
    return {"ok": True, "updated": updated, **_persist_upload_status(user_id, session)}


def commit_customer_update(user_id: int) -> dict[str, Any]:
    session = get_session(user_id)
    if session.customer_pending is None:
        raise ValueError("No customer file pending. Upload a customer file first.")
    ok, errors = validate_customer_df(session.customer_pending)
    if not ok:
        raise ValueError("\n".join(errors))
    updated = upsert_customer_rows(session.customer_pending, actor=_actor_email(user_id))
    bdm_counts = refresh_bdm_dependent_analytics_from_scratch()
    session.customer_pending = None
    clear_analysis_outputs(session)
    new_added = int(bdm_counts.get("quickbooks_newcustomer_by_bdm") or 0)
    append_session_message(
        session,
        f"Customer database updated: {updated:,} record(s). "
        f"Commercial YTD rebuilt: {bdm_counts['quickbooks_commercial_ytd']:,} rows."
        + (
            f" New customers added: {new_added:,}."
            if new_added
            else ""
        ),
    )
    return {
        "ok": True,
        "updated": updated,
        "commercialYtdRows": bdm_counts["quickbooks_commercial_ytd"],
        "newCustomersAdded": new_added,
        **_persist_upload_status(user_id, session),
    }


def commit_newcustomer_update(user_id: int) -> dict[str, Any]:
    session = get_session(user_id)
    if session.newcustomer_pending is None:
        raise ValueError("No new-customer file pending. Upload a file first.")
    updated = upsert_newcustomer_by_bdm_upload_rows(session.newcustomer_pending)
    session.newcustomer_pending = None
    clear_analysis_outputs(session)
    append_session_message(session, f"New customer database updated: {updated:,} record(s).")
    return {"ok": True, "updated": updated, **_persist_upload_status(user_id, session)}


def refresh_qb_analytics_from_scratch() -> dict[str, Any]:
    counts = refresh_all_quickbooks_derived_analytics_from_scratch()
    return {"ok": True, "counts": {k: int(v) for k, v in counts.items()}}


def refresh_warehouse_asn_pallets(
    *,
    only_missing: bool = False,
    year: int,
    month: int,
) -> dict[str, Any]:
    from services.etl.mintsoft_asn_pallets import refresh_asn_pallet_fields
    from services.finance_warehouse_storage import refresh_warehouse_storage_snapshot
    from api.app.services.finance.response_cache import invalidate_finance_response_cache

    result = refresh_asn_pallet_fields(
        only_missing=only_missing,
        verbose=True,
        year=year,
        month=month,
    )
    storage = refresh_warehouse_storage_snapshot(verbose=True)
    invalidate_finance_response_cache()
    return {**result, "storage": storage}


def get_template_bytes(kind: TemplateKind) -> tuple[bytes, str]:
    if kind == "budget":
        return build_budget_template_csv(), "budget_template.csv"
    if kind == "customer":
        return build_customer_template_csv(), "customer_quickbooks_template.csv"
    if kind == "warehouse_tariff":
        return build_warehouse_tariff_template_csv(), "warehouse_tariff_template.csv"
    return build_newcustomer_by_bdm_template_csv(), "newcustomer_by_bdm_template.csv"
