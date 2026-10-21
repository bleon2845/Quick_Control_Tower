"""Recálculo coordinado de tablas analytics derivadas de ``quickbooks``."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_analytics_persist import ProgressCallback
from services.finance_quickbooks_analytics import refresh_quickbooks_analytics
from services.finance_quickbooks_customer_analytics import (
    build_customer_analytics_long_from_quickbooks,
    refresh_customer_analytics_for_periods,
    save_customer_analytics_long,
)
from services.finance_quickbooks_commercial_ytd import (
    build_commercial_ytd_long_from_quickbooks,
    refresh_commercial_ytd_for_periods,
    save_commercial_ytd_long,
)
from services.finance_quickbooks_newcustomer_by_bdm import (
    refresh_newcustomer_by_bdm_from_scratch,
)
from services.finance_quickbooks_newcustomer_summary import (
    refresh_newcustomer_summary_from_scratch,
)
from services.finance_quickbooks_customer_bl_analytics import (
    build_customer_bl_analytics_long_from_quickbooks,
    refresh_customer_bl_analytics_for_periods,
    save_customer_bl_analytics_long,
)


def discover_quickbooks_periods(
    *,
    eng: Engine | None = None,
) -> frozenset[tuple[int, int]]:
    """Devuelve los pares (año, mes) distintos presentes en ``quickbooks``."""
    db = eng or engine
    sql = text(
        """
        SELECT DISTINCT
            EXTRACT(YEAR FROM date)::int AS year,
            EXTRACT(MONTH FROM date)::int AS month
        FROM quickbooks
        WHERE date IS NOT NULL
        ORDER BY 1, 2
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).all()
    except Exception:
        return frozenset()
    return frozenset((int(year), int(month)) for year, month in rows)


def refresh_all_quickbooks_derived_analytics(
    *,
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    eng: Engine | None = None,
    on_progress: ProgressCallback | None = None,
) -> dict[str, int]:
    """
    Recalcula ``quickbooks_analytics``, ``quickbooks_customer_analytics`` y
    ``quickbooks_customer_bl_analytics`` para los meses indicados, leyendo
    el histórico actual en ``quickbooks``.
    """
    periods = frozenset((int(y), int(m)) for y, m in affected_periods)
    if not periods:
        return {
            "quickbooks_analytics": 0,
            "quickbooks_customer_analytics": 0,
            "quickbooks_customer_bl_analytics": 0,
            "quickbooks_commercial_ytd": 0,
            "quickbooks_newcustomer_by_bdm": 0,
            "quickbooks_newcustomer_summary_by_bdm": 0,
            "quickbooks_customer_inactive_bl_snapshot": 0,
        }

    if on_progress is not None:
        on_progress(
            f"Refreshing analytics for {len(periods)} month(s)…"
        )

    qb_count = refresh_quickbooks_analytics(
        affected_periods=periods,
        eng=eng,
    )
    if on_progress is not None:
        on_progress("Refreshing customer analytics…")

    customer_count = refresh_customer_analytics_for_periods(
        periods,
        eng=eng,
    )
    if on_progress is not None:
        on_progress("Refreshing customer BL analytics…")

    customer_bl_count = refresh_customer_bl_analytics_for_periods(
        periods,
        eng=eng,
    )
    if on_progress is not None:
        on_progress("Refreshing commercial YTD analytics…")

    commercial_count = refresh_commercial_ytd_for_periods(
        periods,
        eng=eng,
    )
    if on_progress is not None:
        on_progress("Refreshing inactive customer snapshot…")
    from services.finance_customer_inactive_bl import (
        inactive_snapshot_periods_for_sync,
        refresh_customer_inactive_bl_snapshot_for_periods,
    )

    inactive_count = refresh_customer_inactive_bl_snapshot_for_periods(
        inactive_snapshot_periods_for_sync(periods, eng=eng),
        eng=eng,
    )
    return {
        "quickbooks_analytics": qb_count,
        "quickbooks_customer_analytics": customer_count,
        "quickbooks_customer_bl_analytics": customer_bl_count,
        "quickbooks_commercial_ytd": commercial_count,
        "quickbooks_newcustomer_by_bdm": 0,
        "quickbooks_customer_inactive_bl_snapshot": inactive_count,
    }


def refresh_all_quickbooks_derived_analytics_from_scratch(
    *,
    eng: Engine | None = None,
    on_progress: ProgressCallback | None = None,
) -> dict[str, int]:
    """
    Reconstruye por completo las tablas analytics desde ``quickbooks``.

    Útil cuando ``quickbooks`` ya tiene histórico pero las tablas derivadas
    quedaron desactualizadas (p. ej. sync interrumpido o carga manual).
    """
    periods = discover_quickbooks_periods(eng=eng)
    if on_progress is not None:
        on_progress(
            f"Rebuilding quickbooks_analytics from {len(periods)} month(s) in quickbooks…"
        )

    qb_count = refresh_quickbooks_analytics(affected_periods=None, eng=eng)

    if on_progress is not None:
        on_progress("Applying assigned BDM catalog…")
    from services.finance_assigned_bdm_catalog import apply_assigned_bdm_catalog

    apply_assigned_bdm_catalog(eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_customer_analytics…")

    customer_df = build_customer_analytics_long_from_quickbooks(eng=eng)
    customer_count = save_customer_analytics_long(customer_df, eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_customer_bl_analytics…")

    customer_bl_df = build_customer_bl_analytics_long_from_quickbooks(eng=eng)
    customer_bl_count = save_customer_bl_analytics_long(customer_bl_df, eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_commercial_ytd…")

    commercial_df = build_commercial_ytd_long_from_quickbooks(eng=eng)
    commercial_count = save_commercial_ytd_long(commercial_df, eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_newcustomer_by_bdm…")

    newcustomer_count = refresh_newcustomer_by_bdm_from_scratch(eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_newcustomer_summary_by_bdm…")

    summary_count = refresh_newcustomer_summary_from_scratch(eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_newcustomer_bl_distribution…")

    from services.finance_newcustomer_bl_distribution import (
        refresh_newcustomer_bl_distribution_from_scratch,
    )

    bl_distribution_count = refresh_newcustomer_bl_distribution_from_scratch(eng=eng)

    if on_progress is not None:
        on_progress("Refreshing inactive customer snapshot…")
    from services.finance_customer_inactive_bl import (
        inactive_snapshot_periods_for_sync,
        refresh_customer_inactive_bl_snapshot_for_periods,
    )

    inactive_count = refresh_customer_inactive_bl_snapshot_for_periods(
        inactive_snapshot_periods_for_sync(eng=eng),
        eng=eng,
    )

    return {
        "quickbooks_analytics": qb_count,
        "quickbooks_customer_analytics": customer_count,
        "quickbooks_customer_bl_analytics": customer_bl_count,
        "quickbooks_commercial_ytd": commercial_count,
        "quickbooks_newcustomer_by_bdm": newcustomer_count,
        "quickbooks_newcustomer_summary_by_bdm": summary_count,
        "quickbooks_newcustomer_bl_distribution": bl_distribution_count,
        "quickbooks_customer_inactive_bl_snapshot": inactive_count,
        "periods_discovered": len(periods),
    }


def refresh_bdm_dependent_analytics_from_scratch(
    *,
    eng: Engine | None = None,
    on_progress: ProgressCallback | None = None,
) -> dict[str, int]:
    """
    Reconstruye tablas que dependen del catálogo ``customer_quickbooks`` (BDM).

    Usar tras actualizar clientes/BDM sin volver a cargar QuickBooks.

    No ejecuta el reemplazo completo de nuevos clientes (ese flujo es solo
    ``Update New Customer Database`` / rebuild desde QuickBooks). Si la fuente
    de nuevos clientes es manual, no toca esas tablas. Si es QuickBooks, solo
    agrega filas faltantes detectadas en analytics.
    """
    if on_progress is not None:
        on_progress("Applying assigned BDM catalog…")
    from services.finance_assigned_bdm_catalog import apply_assigned_bdm_catalog

    apply_assigned_bdm_catalog(eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_customer_analytics…")

    customer_df = build_customer_analytics_long_from_quickbooks(eng=eng)
    customer_count = save_customer_analytics_long(customer_df, eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_customer_bl_analytics…")

    customer_bl_df = build_customer_bl_analytics_long_from_quickbooks(eng=eng)
    customer_bl_count = save_customer_bl_analytics_long(customer_bl_df, eng=eng)

    if on_progress is not None:
        on_progress("Rebuilding quickbooks_commercial_ytd…")

    commercial_df = build_commercial_ytd_long_from_quickbooks(eng=eng)
    commercial_count = save_commercial_ytd_long(commercial_df, eng=eng)

    from services.finance_newcustomer_source import is_newcustomer_manual_source
    from services.finance_quickbooks_newcustomer_by_bdm import (
        sync_missing_newcustomers_from_analytics,
    )
    from services.finance_quickbooks_newcustomer_summary import (
        refresh_newcustomer_summary_for_periods,
    )
    from services.finance_newcustomer_bl_distribution import (
        refresh_newcustomer_bl_distribution_for_periods,
    )

    newcustomer_count = 0
    summary_count = 0
    bl_distribution_count = 0

    if is_newcustomer_manual_source(eng=eng):
        if on_progress is not None:
            on_progress(
                "Skipping new-customer tables (manual source; use Update New Customer Database)."
            )
    else:
        if on_progress is not None:
            on_progress("Syncing missing new customers from analytics…")

        newcustomer_count, affected_periods = sync_missing_newcustomers_from_analytics(
            eng=eng
        )

        if affected_periods:
            if on_progress is not None:
                on_progress("Refreshing new-customer summary for affected months…")
            summary_count = refresh_newcustomer_summary_for_periods(
                affected_periods,
                eng=eng,
            )
            if on_progress is not None:
                on_progress("Refreshing new-customer BL distribution for affected months…")
            bl_distribution_count = refresh_newcustomer_bl_distribution_for_periods(
                affected_periods,
                eng=eng,
            )

    if on_progress is not None:
        on_progress("Refreshing inactive customer snapshot…")
    from services.finance_customer_inactive_bl import (
        inactive_snapshot_periods_for_sync,
        refresh_customer_inactive_bl_snapshot_for_periods,
    )

    inactive_count = refresh_customer_inactive_bl_snapshot_for_periods(
        inactive_snapshot_periods_for_sync(eng=eng),
        eng=eng,
    )

    return {
        "quickbooks_customer_analytics": customer_count,
        "quickbooks_customer_bl_analytics": customer_bl_count,
        "quickbooks_commercial_ytd": commercial_count,
        "quickbooks_newcustomer_by_bdm": newcustomer_count,
        "quickbooks_newcustomer_summary_by_bdm": summary_count,
        "quickbooks_newcustomer_bl_distribution": bl_distribution_count,
        "quickbooks_customer_inactive_bl_snapshot": inactive_count,
    }
