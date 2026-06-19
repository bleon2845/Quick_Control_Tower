"""Seguimiento visual y registro en ``etl_sync_run`` del pipeline Analysis (Finances)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4

from services.etl.sync_run_log import (
    PIPELINE_FINANCE_ANALYSIS,
    register_etl_sync,
)

STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_COMPLETED = "completed"
STATUS_ERROR = "error"
STATUS_SKIPPED = "skipped"

_UI_ICONS: dict[str, str] = {
    STATUS_PENDING: "⬜",
    STATUS_RUNNING: "⏳",
    STATUS_COMPLETED: "✅",
    STATUS_ERROR: "❌",
    STATUS_SKIPPED: "⏭️",
}


@dataclass(frozen=True)
class FinanceAnalysisStepDef:
    key: str
    label: str
    pipeline: str
    log_to_etl: bool = True


FINANCE_ANALYSIS_STEP_DEFS: tuple[FinanceAnalysisStepDef, ...] = (
    FinanceAnalysisStepDef(
        "consolidate",
        "Consolidate registers & Business Line",
        f"{PIPELINE_FINANCE_ANALYSIS}_consolidate",
        log_to_etl=False,
    ),
    FinanceAnalysisStepDef(
        "enrich_customers",
        "Enrich with customer catalog",
        f"{PIPELINE_FINANCE_ANALYSIS}_enrich_customers",
        log_to_etl=False,
    ),
    FinanceAnalysisStepDef(
        "quickbooks",
        "quickbooks",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks",
    ),
    FinanceAnalysisStepDef(
        "quickbooks_analytics",
        "quickbooks_analytics",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks_analytics",
    ),
    FinanceAnalysisStepDef(
        "quickbooks_customer_analytics",
        "quickbooks_customer_analytics",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks_customer_analytics",
    ),
    FinanceAnalysisStepDef(
        "quickbooks_customer_bl_analytics",
        "quickbooks_customer_bl_analytics",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks_customer_bl_analytics",
    ),
    FinanceAnalysisStepDef(
        "quickbooks_commercial_ytd",
        "quickbooks_commercial_ytd",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks_commercial_ytd",
    ),
    FinanceAnalysisStepDef(
        "quickbooks_newcustomer_by_bdm",
        "quickbooks_newcustomer_by_bdm",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks_newcustomer_by_bdm",
    ),
    FinanceAnalysisStepDef(
        "quickbooks_newcustomer_summary_by_bdm",
        "quickbooks_newcustomer_summary_by_bdm",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks_newcustomer_summary_by_bdm",
    ),
    FinanceAnalysisStepDef(
        "quickbooks_newcustomer_bl_distribution",
        "quickbooks_newcustomer_bl_distribution",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks_newcustomer_bl_distribution",
    ),
    FinanceAnalysisStepDef(
        "quickbooks_customer_inactive_bl_snapshot",
        "quickbooks_customer_inactive_bl_snapshot",
        f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks_customer_inactive_bl_snapshot",
    ),
    FinanceAnalysisStepDef(
        "primus",
        "primus",
        f"{PIPELINE_FINANCE_ANALYSIS}_primus",
    ),
    FinanceAnalysisStepDef(
        "primus_analytics",
        "primus_analytics",
        f"{PIPELINE_FINANCE_ANALYSIS}_primus_analytics",
    ),
    FinanceAnalysisStepDef(
        "quotes_consolidated",
        "quotes_consolidated",
        f"{PIPELINE_FINANCE_ANALYSIS}_quotes_consolidated",
    ),
    FinanceAnalysisStepDef(
        "budget_compliance",
        "Budget Compliance view",
        f"{PIPELINE_FINANCE_ANALYSIS}_budget_compliance",
        log_to_etl=False,
    ),
)

_STEP_DEF_BY_KEY: dict[str, FinanceAnalysisStepDef] = {
    step.key: step for step in FINANCE_ANALYSIS_STEP_DEFS
}


@dataclass
class FinanceAnalysisStepState:
    key: str
    label: str
    pipeline: str
    log_to_etl: bool
    status: str = STATUS_PENDING
    rows_upserted: int = 0
    error_message: str | None = None
    started_at: str | None = None
    finished_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def format_pipeline_step_line(step: FinanceAnalysisStepState) -> str:
    icon = _UI_ICONS.get(step.status, "⬜")
    status_label = step.status
    if step.status == STATUS_COMPLETED:
        status_label = "completed"
    parts = [f"{icon} **{step.label}** — {status_label}"]
    if step.status in (STATUS_COMPLETED, STATUS_ERROR) and step.rows_upserted:
        parts.append(f"({step.rows_upserted:,} rows)")
    if step.error_message:
        parts.append(f"— {step.error_message}")
    return " ".join(parts)


class FinanceAnalysisPipelineTracker:
    """Estado del pipeline Analysis: UI en vivo + persistencia por tabla en ``etl_sync_run``."""

    def __init__(
        self,
        *,
        period_label: str,
        triggered_by: str = "streamlit_analysis",
        batch_id: str | None = None,
        on_line: Callable[[str], None] | None = None,
        log_to_database: bool = True,
    ) -> None:
        self.period_label = period_label
        self.triggered_by = triggered_by
        self.batch_id = str(batch_id or uuid4())
        self.on_line = on_line
        self.log_to_database = log_to_database
        self.started_at = _utc_now_iso()
        self.finished_at: str | None = None
        self.steps: list[FinanceAnalysisStepState] = [
            FinanceAnalysisStepState(
                key=step_def.key,
                label=step_def.label,
                pipeline=step_def.pipeline,
                log_to_etl=step_def.log_to_etl,
            )
            for step_def in FINANCE_ANALYSIS_STEP_DEFS
        ]
        self._step_index: dict[str, int] = {
            step.key: index for index, step in enumerate(self.steps)
        }

    def _emit(self, message: str) -> None:
        if self.on_line is not None:
            self.on_line(message)

    def _get_step(self, key: str) -> FinanceAnalysisStepState:
        index = self._step_index.get(key)
        if index is None:
            raise KeyError(f"Unknown finance analysis step: {key}")
        return self.steps[index]

    def _persist_step(self, step: FinanceAnalysisStepState) -> None:
        if not self.log_to_database or not step.log_to_etl:
            return
        if step.status not in (STATUS_COMPLETED, STATUS_ERROR):
            return
        etl_status = "success" if step.status == STATUS_COMPLETED else "error"
        try:
            register_etl_sync(
                step.pipeline,
                status=etl_status,
                rows_upserted=int(step.rows_upserted or 0),
                error_message=step.error_message,
                triggered_by=self.triggered_by,
                batch_id=self.batch_id,
            )
        except Exception:
            pass

    def start(self, key: str) -> None:
        step = self._get_step(key)
        step.status = STATUS_RUNNING
        step.started_at = _utc_now_iso()
        step.error_message = None
        self._emit(f"⏳ **{step.label}** — running…")

    def complete(self, key: str, *, rows: int = 0) -> None:
        step = self._get_step(key)
        step.status = STATUS_COMPLETED
        step.rows_upserted = int(rows or 0)
        step.finished_at = _utc_now_iso()
        self._persist_step(step)
        self._emit(format_pipeline_step_line(step))

    def fail(self, key: str, error: Exception | str) -> None:
        step = self._get_step(key)
        step.status = STATUS_ERROR
        step.error_message = str(error)
        step.finished_at = _utc_now_iso()
        self._persist_step(step)
        self._emit(format_pipeline_step_line(step))

    def skip(self, key: str, *, reason: str | None = None) -> None:
        step = self._get_step(key)
        step.status = STATUS_SKIPPED
        step.error_message = reason
        step.finished_at = _utc_now_iso()
        self._persist_step(step)
        self._emit(format_pipeline_step_line(step))

    def skip_remaining(self, keys: tuple[str, ...], *, reason: str) -> None:
        for key in keys:
            step = self._get_step(key)
            if step.status == STATUS_PENDING:
                self.skip(key, reason=reason)

    def finalize(self) -> None:
        self.finished_at = _utc_now_iso()
        if not self.log_to_database:
            return
        has_error = any(step.status == STATUS_ERROR for step in self.steps)
        total_rows = sum(step.rows_upserted for step in self.steps)
        try:
            register_etl_sync(
                PIPELINE_FINANCE_ANALYSIS,
                status="error" if has_error else "success",
                rows_upserted=total_rows,
                error_message=(
                    "; ".join(
                        f"{step.label}: {step.error_message}"
                        for step in self.steps
                        if step.status == STATUS_ERROR and step.error_message
                    )
                    or None
                ),
                triggered_by=self.triggered_by,
                batch_id=self.batch_id,
            )
        except Exception:
            pass

    def to_session_payload(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "period_label": self.period_label,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "steps": [step.to_dict() for step in self.steps],
        }

    @staticmethod
    def from_session_payload(payload: dict[str, Any]) -> list[FinanceAnalysisStepState]:
        raw_steps = payload.get("steps") or []
        return [
            FinanceAnalysisStepState(
                key=str(item.get("key") or ""),
                label=str(item.get("label") or ""),
                pipeline=str(item.get("pipeline") or ""),
                log_to_etl=bool(item.get("log_to_etl", True)),
                status=str(item.get("status") or STATUS_PENDING),
                rows_upserted=int(item.get("rows_upserted") or 0),
                error_message=item.get("error_message"),
                started_at=item.get("started_at"),
                finished_at=item.get("finished_at"),
            )
            for item in raw_steps
        ]


def refresh_quickbooks_derived_with_tracker(
    tracker: FinanceAnalysisPipelineTracker,
    *,
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    from_scratch: bool = False,
) -> dict[str, int]:
    """Recalcula tablas analytics QB paso a paso, actualizando el tracker."""
    from services.finance_quickbooks_analytics import refresh_quickbooks_analytics
    from services.finance_quickbooks_customer_analytics import (
        build_customer_analytics_long_from_quickbooks,
        refresh_customer_analytics_for_periods,
        save_customer_analytics_long,
    )
    from services.finance_quickbooks_customer_bl_analytics import (
        build_customer_bl_analytics_long_from_quickbooks,
        refresh_customer_bl_analytics_for_periods,
        save_customer_bl_analytics_long,
    )
    from services.finance_quickbooks_commercial_ytd import (
        build_commercial_ytd_long_from_quickbooks,
        refresh_commercial_ytd_for_periods,
        save_commercial_ytd_long,
    )
    from services.finance_quickbooks_newcustomer_by_bdm import (
        refresh_newcustomer_by_bdm_for_periods,
        refresh_newcustomer_by_bdm_from_scratch,
    )
    from services.finance_quickbooks_newcustomer_summary import (
        refresh_newcustomer_summary_for_periods,
        refresh_newcustomer_summary_from_scratch,
    )
    from services.finance_newcustomer_bl_distribution import (
        refresh_newcustomer_bl_distribution_for_periods,
        refresh_newcustomer_bl_distribution_from_scratch,
    )
    from services.finance_customer_inactive_bl import (
        refresh_customer_inactive_bl_snapshot_for_periods,
    )
    from services.finance_newcustomer_source import is_newcustomer_manual_source

    periods = frozenset((int(y), int(m)) for y, m in affected_periods)
    counts: dict[str, int] = {}

    if from_scratch:
        step_calls: tuple[tuple[str, Callable[[], int]], ...] = (
            (
                "quickbooks_analytics",
                lambda: refresh_quickbooks_analytics(affected_periods=None),
            ),
            (
                "quickbooks_customer_analytics",
                lambda: save_customer_analytics_long(
                    build_customer_analytics_long_from_quickbooks()
                ),
            ),
            (
                "quickbooks_customer_bl_analytics",
                lambda: save_customer_bl_analytics_long(
                    build_customer_bl_analytics_long_from_quickbooks()
                ),
            ),
            (
                "quickbooks_commercial_ytd",
                lambda: save_commercial_ytd_long(
                    build_commercial_ytd_long_from_quickbooks()
                ),
            ),
            (
                "quickbooks_newcustomer_by_bdm",
                lambda: refresh_newcustomer_by_bdm_from_scratch(),
            ),
            (
                "quickbooks_newcustomer_summary_by_bdm",
                lambda: refresh_newcustomer_summary_from_scratch(),
            ),
            (
                "quickbooks_newcustomer_bl_distribution",
                lambda: refresh_newcustomer_bl_distribution_from_scratch(),
            ),
            (
                "quickbooks_customer_inactive_bl_snapshot",
                lambda: refresh_customer_inactive_bl_snapshot_for_periods(periods),
            ),
        )
    else:
        step_calls_list: list[tuple[str, Callable[[], int]]] = [
            (
                "quickbooks_analytics",
                lambda: refresh_quickbooks_analytics(affected_periods=periods),
            ),
            (
                "quickbooks_customer_analytics",
                lambda: refresh_customer_analytics_for_periods(periods),
            ),
            (
                "quickbooks_customer_bl_analytics",
                lambda: refresh_customer_bl_analytics_for_periods(periods),
            ),
            (
                "quickbooks_commercial_ytd",
                lambda: refresh_commercial_ytd_for_periods(periods),
            ),
        ]
        manual_newcustomers = is_newcustomer_manual_source()
        if not manual_newcustomers:
            step_calls_list.extend(
                [
                    (
                        "quickbooks_newcustomer_by_bdm",
                        lambda: refresh_newcustomer_by_bdm_for_periods(periods),
                    ),
                    (
                        "quickbooks_newcustomer_summary_by_bdm",
                        lambda: refresh_newcustomer_summary_for_periods(periods),
                    ),
                    (
                        "quickbooks_newcustomer_bl_distribution",
                        lambda: refresh_newcustomer_bl_distribution_for_periods(periods),
                    ),
                ]
            )
        step_calls_list.append(
            (
                "quickbooks_customer_inactive_bl_snapshot",
                lambda: refresh_customer_inactive_bl_snapshot_for_periods(periods),
            )
        )
        step_calls = tuple(step_calls_list)

    for step_key, refresh_fn in step_calls:
        tracker.start(step_key)
        try:
            row_count = int(refresh_fn() or 0)
            counts[step_key] = row_count
            tracker.complete(step_key, rows=row_count)
        except Exception as error:
            counts[step_key] = 0
            tracker.fail(step_key, error)

    if not from_scratch and is_newcustomer_manual_source():
        for step_key in (
            "quickbooks_newcustomer_by_bdm",
            "quickbooks_newcustomer_summary_by_bdm",
            "quickbooks_newcustomer_bl_distribution",
        ):
            tracker.skip(
                step_key,
                reason="Skipped — manual new-customer upload is active",
            )

    return counts
