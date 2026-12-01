"""Load primus_shipments_analytics with TTL cache."""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, text

from api.app.services.kpi.data_cache import get_cached_analytics, invalidate_analytics_cache
from services.secrets_env import get_database_url

logger = logging.getLogger("qct.brokerage.data")

# El marco de Primus no guarda el JSON del panel. La versión del contrato
# (TRANSPORT_PAYLOAD_VERSION) no cambia esta clave.
DATASET_KEY = "brokerage"

_ANALYTICS_SQL = """
SELECT
    bol_id,
    bol_number,
    bol_document_url,
    shipment_mode,
    shipper_name,
    shipper_city,
    shipper_state,
    consignee_name,
    consignee_city,
    consignee_state,
    vendor_name,
    vendor_cost,
    user_name,
    status,
    etapa,
    linea,
    third_party_name,
    lane,
    bill_to_amount,
    cost_amount,
    cost_source,
    total_weight,
    total_pieces,
    track_book_date,
    pickup_date_estimated,
    delivery_date_estimated,
    track_last_status_internal,
    track_last_status_external,
    invoice_amount,
    customer_quote_amount,
    cost_quote_amount,
    profit_usd_actual,
    profit_usd_estimated,
    db_updated_at,
    etapa_entered_at
FROM primus_shipments_analytics
"""


def get_brokerage_refresh_token() -> str:
    url = get_database_url()
    if not url:
        return "no-db"
    try:
        eng = create_engine(url, pool_pre_ping=True)
        with eng.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT COUNT(*)::text || '-' || COALESCE(MAX(db_updated_at)::text, '') "
                    "FROM primus_shipments_analytics"
                )
            ).scalar()
            return str(row or "empty")
    except Exception:
        logger.exception("Failed to read brokerage refresh token")
        return "error"


def invalidate_brokerage_data_cache() -> None:
    invalidate_analytics_cache(DATASET_KEY)


def _enrich_client_bdm(df: pd.DataFrame) -> pd.DataFrame:
    """Attach catalog BDM / Assigned BDM from customer_quickbooks via client name."""
    if df is None or df.empty:
        return df
    out = df.copy()
    if "third_party_name" not in out.columns:
        out["bdm"] = ""
        out["assigned_bdm"] = ""
        return out
    try:
        from services.finance_customer_quickbooks import (
            load_customer_assigned_bdm_lookup,
            load_customer_bdm_lookup,
            lookup_catalog_value,
        )

        bdm_lookup = load_customer_bdm_lookup()
        assigned_lookup = load_customer_assigned_bdm_lookup()
    except Exception:
        logger.exception("Failed to load customer BDM catalog for brokerage")
        out["bdm"] = ""
        out["assigned_bdm"] = ""
        return out

    out["bdm"] = out["third_party_name"].map(
        lambda v: lookup_catalog_value(bdm_lookup, v) if pd.notna(v) else ""
    )
    out["assigned_bdm"] = out["third_party_name"].map(
        lambda v: lookup_catalog_value(assigned_lookup, v) if pd.notna(v) else ""
    )
    return out


def _load_full_analytics() -> pd.DataFrame:
    url = get_database_url()
    if not url:
        return pd.DataFrame()
    eng = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=2,
        max_overflow=0,
    )
    try:
        with eng.connect() as conn:
            conn.execute(text("SET statement_timeout = '90s'"))
            try:
                df = pd.read_sql(text(_ANALYTICS_SQL), conn)
            except Exception:
                # Tabla sin columnas brokerage / etapa_entered_at aún: leer subset mínimo.
                logger.warning("Brokerage analytics columns missing; loading base columns")
                df = pd.read_sql(
                    text(
                        """
                        SELECT
                            bol_id, bol_number, shipment_mode, shipper_name, shipper_state,
                            consignee_name, consignee_state, vendor_name, vendor_cost,
                            user_name, status, track_book_date, pickup_date_estimated,
                            delivery_date_estimated, track_last_status_internal,
                            invoice_amount, customer_quote_amount, cost_quote_amount,
                            db_updated_at
                        FROM primus_shipments_analytics
                        """
                    ),
                    conn,
                )
            conn.commit()
            return _enrich_client_bdm(df)
    except Exception:
        logger.exception("Failed to load primus_shipments_analytics")
        return pd.DataFrame()
    finally:
        eng.dispose()


def load_brokerage_analytics() -> pd.DataFrame:
    return get_cached_analytics(
        DATASET_KEY,
        loader=_load_full_analytics,
        refresh_token_fn=get_brokerage_refresh_token,
    )


def build_brokerage_data_status() -> dict[str, Any]:
    df = load_brokerage_analytics()
    return {
        "rowCount": int(len(df)),
        "refreshToken": get_brokerage_refresh_token(),
    }
