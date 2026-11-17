"""Apply DDL from scripts/ so sync works on empty RDS databases."""

from __future__ import annotations
from pathlib import Path
from sqlalchemy import Engine, text

from services.etl.sync_run_log import ensure_etl_log_schema


# PROJECT ROOT ========================================================
def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]

# SQL STATEMENTS ======================================================
def _sql_statements(sql: str) -> list[str]:
    """Split DDL on ';'. Full-line ``--`` comments are removed first so ``;`` inside comments cannot break parsing."""
    kept: list[str] = []
    for line in sql.splitlines():
        if line.strip().startswith("--"):
            continue
        kept.append(line)
    body = "\n".join(kept)
    statements: list[str] = []
    for raw in body.split(";"):
        stmt = raw.strip()
        if stmt:
            statements.append(stmt)
    return statements

# ENSURE BIGIN SCHEMA ================================================
def ensure_bigin_schema(engine: Engine) -> None:
    """Create Bigin DDL objects if missing (deals + activities; idempotent)."""
    ensure_etl_log_schema(engine)
    scripts_dir = _project_root() / "scripts"
    for fname in (
        "001_bigin_deals.sql",
        "003_bigin_activity.sql",
        "005_bigin_deal_stage_history.sql",
        "006_bigin_deal_analytics.sql",
        "007_bigin_deal_drop_unused_columns.sql",
        "008_bigin_deal_analytics_business_line.sql",
        "074_bigin_deal_probability_history.sql",
        "075_bigin_deal_lifecycle.sql",
    ):
        path = scripts_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


def ensure_mintsoft_schema(engine: Engine) -> None:
    """Create Mintsoft client catalog DDL if missing (idempotent)."""
    ensure_etl_log_schema(engine)
    scripts_dir = _project_root() / "scripts"
    for fname in (
        "009_mintsoft_client.sql",
    ):
        path = scripts_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


def ensure_mintsoft_asn_schema(engine: Engine) -> None:
    """Create Mintsoft ASN list DDL if missing (idempotent)."""
    ensure_etl_log_schema(engine)
    scripts_dir = _project_root() / "scripts"
    for fname in (
        "012_mintsoft_asn_list.sql",
        "013_mintsoft_asn_list_columns.sql",
        "014_mintsoft_asn_list_indexes.sql",
        "015_mintsoft_asn_analytics.sql",
        "053_inbound_monthly_kpi_layers.sql",
    ):
        path = scripts_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            conn.execute(text("SET lock_timeout = '90s'"))
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


def ensure_mintsoft_orders_schema(engine: Engine) -> None:
    """Create Mintsoft orders list DDL if missing (idempotent)."""
    ensure_etl_log_schema(engine)
    scripts_dir = _project_root() / "scripts"
    for fname in (
        "016_mintsoft_orders_list.sql",
        "017_mintsoft_orders_list_indexes.sql",
        "018_mintsoft_orders_namevalues_list.sql",
        "019_mintsoft_orders_analytics.sql",
        "051_outbound_monthly_kpi_layers.sql",
    ):
        path = scripts_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            conn.execute(text("SET lock_timeout = '90s'"))
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


def ensure_mintsoft_orders_new_schema(engine: Engine) -> None:
    """Crea o migra ``mintsoft_orders_new`` (columnas Operational Overview)."""
    ensure_etl_log_schema(engine)
    scripts_dir = _project_root() / "scripts"
    with engine.connect() as conn:
        columns = {
            str(row[0])
            for row in conn.execute(
                text(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'mintsoft_orders_new'
                    """
                )
            ).fetchall()
        }
    expected = {
        "CLIENT_ID",
        "ORDER_ID",
        "ORDER_ITEM_ID",
        "CLIENTSHORTNAME",
        "ORDERNUMBER",
        "ORDER_STATUS_NAME",
        "ITEM_SKU",
        "ITEM_QUANTITY",
        "ATNEWDATE",
        "ORDERDATE",
        "PICKINGSTARTTIME",
        "PICKINGFINISHTIME",
        "PICKINGUSER",
        "REQUIREDDELIVERYDATE",
        "REQUIREDDESPATCHDATE",
        "DESPATCHDATE",
        "DESPATCHEDBYUSER",
        "LASTUPDATED",
        "WAITINGTIME",
        "PICKINGTIME",
        "PACKINGTIME",
        "PRIORITY",
    }
    operational_metric_cols = {"WAITINGTIME", "PICKINGTIME", "PACKINGTIME", "PRIORITY"}
    if columns and not operational_metric_cols.issubset(columns):
        path_metrics = scripts_dir / "060_mintsoft_orders_new_operational_metrics.sql"
        if path_metrics.is_file():
            body_metrics = path_metrics.read_text(encoding="utf-8")
            with engine.begin() as conn:
                conn.execute(text("SET lock_timeout = '90s'"))
                for stmt in _sql_statements(body_metrics):
                    conn.execute(text(stmt))
            with engine.connect() as conn:
                columns = {
                    str(row[0])
                    for row in conn.execute(
                        text(
                            """
                            SELECT column_name
                            FROM information_schema.columns
                            WHERE table_schema = 'public'
                              AND table_name = 'mintsoft_orders_new'
                            """
                        )
                    ).fetchall()
                }
    if columns and "LASTUPDATED" not in columns:
        path_add = scripts_dir / "057_mintsoft_orders_new_add_lastupdated.sql"
        if path_add.is_file():
            body_add = path_add.read_text(encoding="utf-8")
            with engine.begin() as conn:
                conn.execute(text("SET lock_timeout = '90s'"))
                for stmt in _sql_statements(body_add):
                    conn.execute(text(stmt))
            with engine.connect() as conn:
                columns = {
                    str(row[0])
                    for row in conn.execute(
                        text(
                            """
                            SELECT column_name
                            FROM information_schema.columns
                            WHERE table_schema = 'public'
                              AND table_name = 'mintsoft_orders_new'
                            """
                        )
                    ).fetchall()
                }
    if columns and columns != expected:
        fname = "056_mintsoft_orders_new_rebuild.sql"
    elif not columns:
        fname = "055_mintsoft_orders_new.sql"
    else:
        with engine.connect() as conn:
            item_sku_type = conn.execute(
                text(
                    """
                    SELECT data_type
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'mintsoft_orders_new'
                      AND column_name = 'ITEM_SKU'
                    """
                )
            ).scalar()
        if item_sku_type and str(item_sku_type).lower() in {"text", "character varying"}:
            path_sku = scripts_dir / "058_mintsoft_orders_new_item_sku_numeric.sql"
            if path_sku.is_file():
                body_sku = path_sku.read_text(encoding="utf-8")
                with engine.begin() as conn:
                    conn.execute(text("SET lock_timeout = '90s'"))
                    for stmt in _sql_statements(body_sku):
                        conn.execute(text(stmt))
        return
    path = scripts_dir / fname
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text("SET lock_timeout = '90s'"))
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def ensure_mintsoft_orders_download_validation_schema(engine: Engine) -> None:
    """Crea tabla plana de validación de descarga Orders (columnas filtrables + api_page)."""
    ensure_etl_log_schema(engine)
    path = _project_root() / "scripts" / "050_mintsoft_orders_download_validation.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text("SET lock_timeout = '90s'"))
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def ensure_mintsoft_asn_download_validation_schema(engine: Engine) -> None:
    """Crea tabla plana de validación de descarga ASN (columnas filtrables + api_client_seq)."""
    ensure_etl_log_schema(engine)
    path = _project_root() / "scripts" / "052_mintsoft_asn_download_validation.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text("SET lock_timeout = '90s'"))
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def ensure_mintsoft_orders_analytics_only(engine: Engine) -> None:
    """Solo crea ``mintsoft_orders_analytics`` si no existe."""
    ensure_etl_log_schema(engine)
    with engine.connect() as conn:
        exists = conn.execute(
            text(
                """
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'mintsoft_orders_analytics'
                """
            )
        ).scalar()
    if exists:
        return
    scripts_dir = _project_root() / "scripts"
    path = scripts_dir / "019_mintsoft_orders_analytics.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text("SET lock_timeout = '90s'"))
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def ensure_easypost_schema(engine: Engine) -> None:
    """Create EasyPost master rates and quote tables if missing (idempotent)."""
    ensure_etl_log_schema(engine)
    scripts_dir = _project_root() / "scripts"
    for fname in (
        "020_easypost_rates.sql",
        "021_easypost_rate_quotes.sql",
        "022_easypost_rate_quotes_master_index.sql",
    ):
        path = scripts_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


def ensure_primus_api_schema(engine: Engine) -> None:
    """Create Primus API ETL tables (quotes + shipments) if missing (idempotent)."""
    ensure_etl_log_schema(engine)
    scripts_dir = _project_root() / "scripts"
    for fname in (
        "062_primus_quotes.sql",
        "063_primus_shipments.sql",
        "074_primus_shipments_cost_quote_idx.sql",
        "064_primus_shipments_analytics.sql",
        "065_primus_shipments_analytics_brokerage.sql",
        "068_primus_api_extract.sql",
        "069_primus_shipments_open_closed.sql",
    ):
        path = scripts_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


def ensure_primus_open_closed_schema(engine: Engine) -> None:
    """Create open/closed partition tables if missing."""
    ensure_etl_log_schema(engine)
    path = _project_root() / "scripts" / "069_primus_shipments_open_closed.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def ensure_primus_api_extract_schema(engine: Engine) -> None:
    """Create append-only Primus API extract history table if missing."""
    ensure_etl_log_schema(engine)
    path = _project_root() / "scripts" / "068_primus_api_extract.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def ensure_quickbooks_qbo_extract_test_schema(engine: Engine) -> None:
    """Create the QBO extract test table if missing (idempotent)."""
    ensure_etl_log_schema(engine)
    path = _project_root() / "scripts" / "067_quickbooks_qbo_extract_test.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))
    compare_path = _project_root() / "scripts" / "080_quickbooks_qbo_extract_compare.sql"
    if compare_path.is_file():
        compare_body = compare_path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            for stmt in _sql_statements(compare_body):
                conn.execute(text(stmt))


def _migrate_bi_smart_fecha_solicitud(conn) -> None:
    """Renombra source_created_at → fecha_solicitud en tablas creadas antes del cambio."""
    rows = conn.execute(
        text(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'bi_smart_services_report_all'
            """
        )
    ).fetchall()
    columns = {str(row[0]) for row in rows}
    if "source_created_at" in columns and "fecha_solicitud" not in columns:
        conn.execute(
            text(
                """
                ALTER TABLE bi_smart_services_report_all
                    RENAME COLUMN source_created_at TO fecha_solicitud
                """
            )
        )
    conn.execute(text("DROP INDEX IF EXISTS idx_bi_smart_services_report_all_created_at"))
    rows_after = conn.execute(
        text(
            """
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'bi_smart_services_report_all'
              AND column_name = 'fecha_solicitud'
            LIMIT 1
            """
        )
    ).first()
    if rows_after is not None:
        conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_bi_smart_services_report_all_fecha_solicitud
                    ON bi_smart_services_report_all (fecha_solicitud DESC NULLS LAST)
                """
            )
        )


def ensure_bi_smart_services_report_schema(engine: Engine) -> None:
    """Create destination table for BI Smart services extract (idempotent)."""
    from services.finance_quickapp_analytics import ensure_quickapp_analytics_schema

    ensure_etl_log_schema(engine)
    ensure_quickapp_analytics_schema(engine)
    scripts_dir = _project_root() / "scripts"
    for fname in (
        "024_bi_smart_services_report_all.sql",
        "025_budget.sql",
        "108_bi_smart_services_report_gp.sql",
    ):
        path = scripts_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))
            _migrate_bi_smart_fecha_solicitud(conn)


def ensure_app_auth_schema(engine: Engine) -> None:
    """Application users and one-time auth codes (login 2FA, password reset)."""
    from services.app_auth_store import ensure_app_auth_schema as _ensure_auth

    _ensure_auth(engine)


def ensure_finance_registers_schema(engine: Engine) -> None:
    """Tablas finance: quickbooks, primus, analytics y catálogo de clientes."""
    from services.finance_db import ensure_finance_registers_schema as _ensure
    from services.finance_customer_quickbooks import ensure_customer_quickbooks_schema
    from services.finance_quickbooks_analytics import ensure_quickbooks_analytics_schema
    from services.finance_quickbooks_customer_analytics import (
        ensure_quickbooks_customer_analytics_schema,
    )
    from services.finance_quickbooks_customer_bl_analytics import (
        ensure_quickbooks_customer_bl_analytics_schema,
    )
    from services.finance_primus_analytics import ensure_primus_analytics_schema
    from services.finance_newcustomer_bl_distribution import (
        ensure_newcustomer_bl_distribution_schema,
    )
    from services.finance_newcustomer_source import ensure_newcustomer_source_schema
    from services.finance_quickapp_quotes import ensure_quickapp_quotes_schema
    from services.finance_quickapp_quotes_analytics import (
        ensure_quickapp_quotes_analytics_schema,
    )
    from services.finance_holidays import (
        ensure_finance_holidays_schema,
        seed_finance_holidays_from_constants,
    )
    from services.finance_warehouse_schema import ensure_warehouse_billing_schema

    _ensure(engine)
    ensure_finance_holidays_schema(engine)
    seed_finance_holidays_from_constants(eng=engine)
    ensure_quickbooks_analytics_schema(engine)
    ensure_primus_analytics_schema(engine)
    ensure_newcustomer_bl_distribution_schema(engine)
    ensure_newcustomer_source_schema(engine)
    ensure_quickapp_quotes_schema(engine)
    ensure_quickapp_quotes_analytics_schema(engine)
    ensure_quickbooks_customer_analytics_schema(engine)
    ensure_quickbooks_customer_bl_analytics_schema(engine)
    ensure_customer_quickbooks_schema(engine)
    ensure_quickbooks_oauth_token_schema(engine)
    ensure_warehouse_billing_schema(engine)


def ensure_quickbooks_oauth_token_schema(engine: Engine) -> None:
    """Refresh tokens QBO persistidos (rotación Intuit)."""
    path = _project_root() / "scripts" / "082_quickbooks_oauth_token.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def ensure_kpi_in_full_schema(engine: Engine) -> None:
    """Crea ``kpi_in_full_novedad`` si falta (novedades IN FULL, PK orden+SKU)."""
    from services.kpi_in_full import ensure_kpi_in_full_schema as _ensure

    _ensure(engine)


def ensure_kpi_on_time_schema(engine: Engine) -> None:
    """Crea ``kpi_on_time_novedad`` si falta (justificaciones On Time)."""
    from services.kpi_on_time import ensure_kpi_on_time_schema as _ensure

    _ensure(engine)


def ensure_mintsoft_asn_analytics_only(engine: Engine) -> None:
    """Solo crea ``mintsoft_asn_analytics`` si no existe (evita DDL pesado en cada refresh)."""
    ensure_etl_log_schema(engine)
    with engine.connect() as conn:
        exists = conn.execute(
            text(
                """
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'mintsoft_asn_analytics'
                """
            )
        ).scalar()
    if exists:
        return
    scripts_dir = _project_root() / "scripts"
    path = scripts_dir / "015_mintsoft_asn_analytics.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text("SET lock_timeout = '90s'"))
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))
