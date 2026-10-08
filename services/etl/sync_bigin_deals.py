import pandas as pd

from sqlalchemy import text

from services.api.bigin_deals import deals_to_dataframe
from services.database import engine
from services.etl.bigin_deal_analytics_transform import (
    refresh_bigin_deal_analytics,
    strip_excluded_from_payload_dict,
)
from services.etl.json_safe import dumps_jsonb
from services.etl.schema_bootstrap import ensure_bigin_schema
from services.etl.sync_run_log import PIPELINE_BIGIN_DEALS, register_etl_sync


def _sql_value(val: object) -> object:
    """Turn pandas NaT/NaN into None so PostgreSQL receives NULL, not the literal 'NaT'."""
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    return val


def _norm_stage_str(val: object) -> str:
    if val is None:
        return ""
    try:
        if pd.isna(val):
            return ""
    except TypeError:
        pass
    return str(val).strip()


_UPSERT_SQL = text(
    """
            INSERT INTO bigin_deal (

                zoho_id,
                owner_name,
                modified_time,
                description,
                created_time,
                amount,
                stage_modified_time,
                probability,
                closing_date,
                contact_name,
                last_activity_time,
                deal_name,
                stage,
                account_name,
                payload

            )

            VALUES (

                :zoho_id,
                :owner_name,
                :modified_time,
                :description,
                :created_time,
                :amount,
                :stage_modified_time,
                :probability,
                :closing_date,
                :contact_name,
                :last_activity_time,
                :deal_name,
                :stage,
                :account_name,
                CAST(:payload AS jsonb)

            )

            ON CONFLICT (zoho_id)

            DO UPDATE SET

                owner_name = EXCLUDED.owner_name,
                modified_time = EXCLUDED.modified_time,
                description = EXCLUDED.description,
                created_time = EXCLUDED.created_time,
                amount = EXCLUDED.amount,
                stage_modified_time = EXCLUDED.stage_modified_time,
                probability = EXCLUDED.probability,
                closing_date = EXCLUDED.closing_date,
                contact_name = EXCLUDED.contact_name,
                last_activity_time = EXCLUDED.last_activity_time,
                deal_name = EXCLUDED.deal_name,
                stage = EXCLUDED.stage,
                account_name = EXCLUDED.account_name,
                payload = EXCLUDED.payload,
                db_updated_at = now()
            """
)

_INSERT_HISTORY_SQL = text(
    """
    INSERT INTO bigin_deal_stage_history (zoho_id, stage, stage_modified_time)
    VALUES (:zoho_id, :stage, :stage_modified_time)
    """
)

_INSERT_PROB_HISTORY_SQL = text(
    """
    INSERT INTO bigin_deal_probability_history (
        zoho_id, probability_pct, previous_probability_pct, stage, event_type
    )
    VALUES (
        :zoho_id, :probability_pct, :previous_probability_pct, :stage, :event_type
    )
    """
)


def _norm_probability_pct(val: object) -> float | None:
    """Normaliza Probability Bigin a porcentaje 0–100 (None si vacío)."""
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    try:
        n = float(val)
    except (TypeError, ValueError):
        return None
    if 0 <= n <= 1.0001:
        n = n * 100.0
    return round(n, 2)


def _is_won_stage(stage: object) -> bool:
    s = _norm_stage_str(stage).casefold()
    return s in {"cerrado ganado", "closed won"}


def _is_lost_stage(stage: object) -> bool:
    s = _norm_stage_str(stage).casefold()
    return s in {"cerrado perdido", "closed lost"}


def _probs_equal(a: float | None, b: float | None) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(a - b) < 0.51


def upsert_deals(df: pd.DataFrame) -> int:

    if df.empty:
        print("There are no deals to insert")
        return 0

    rows_upserted = 0

    with engine.begin() as conn:

        for _, row in df.iterrows():

            zid = _sql_value(row.get("zoho_id"))
            new_stage = row.get("stage")
            new_smt = row.get("stage_modified_time")
            new_prob = _norm_probability_pct(row.get("probability"))

            prev = conn.execute(
                text("SELECT stage, probability FROM bigin_deal WHERE zoho_id = :z"),
                {"z": zid},
            ).fetchone()
            old_stage = prev[0] if prev else None
            old_prob = _norm_probability_pct(prev[1]) if prev else None
            is_new = prev is None

            if _norm_stage_str(old_stage) != _norm_stage_str(new_stage):
                conn.execute(
                    _INSERT_HISTORY_SQL,
                    {
                        "zoho_id": zid,
                        "stage": _sql_value(new_stage),
                        "stage_modified_time": _sql_value(new_smt),
                    },
                )

            # Probability / closed transition history (BUSINESS PROSPECTING).
            if is_new and new_prob is not None and not (
                _is_won_stage(new_stage) or _is_lost_stage(new_stage)
            ):
                conn.execute(
                    _INSERT_PROB_HISTORY_SQL,
                    {
                        "zoho_id": zid,
                        "probability_pct": new_prob,
                        "previous_probability_pct": None,
                        "stage": _sql_value(new_stage),
                        "event_type": "set",
                    },
                )
            elif not is_new and not _probs_equal(old_prob, new_prob):
                conn.execute(
                    _INSERT_PROB_HISTORY_SQL,
                    {
                        "zoho_id": zid,
                        "probability_pct": new_prob,
                        "previous_probability_pct": old_prob,
                        "stage": _sql_value(new_stage),
                        "event_type": "change",
                    },
                )

            became_won = _is_won_stage(new_stage) and not _is_won_stage(old_stage)
            became_lost = _is_lost_stage(new_stage) and not _is_lost_stage(old_stage)
            if became_won:
                conn.execute(
                    _INSERT_PROB_HISTORY_SQL,
                    {
                        "zoho_id": zid,
                        "probability_pct": new_prob,
                        "previous_probability_pct": old_prob,
                        "stage": _sql_value(new_stage),
                        "event_type": "closed_won",
                    },
                )
            elif became_lost:
                conn.execute(
                    _INSERT_PROB_HISTORY_SQL,
                    {
                        "zoho_id": zid,
                        "probability_pct": new_prob,
                        "previous_probability_pct": old_prob,
                        "stage": _sql_value(new_stage),
                        "event_type": "closed_lost",
                    },
                )

            params = {
                "zoho_id": zid,
                "owner_name": _sql_value(row.get("owner_name")),
                "modified_time": _sql_value(row.get("modified_time")),
                "description": _sql_value(row.get("description")),
                "created_time": _sql_value(row.get("created_time")),
                "amount": _sql_value(row.get("amount")),
                "stage_modified_time": _sql_value(row.get("stage_modified_time")),
                "probability": _sql_value(row.get("probability")),
                "closing_date": _sql_value(row.get("closing_date")),
                "contact_name": _sql_value(row.get("contact_name")),
                "last_activity_time": _sql_value(row.get("last_activity_time")),
                "deal_name": _sql_value(row.get("deal_name")),
                "stage": _sql_value(row.get("stage")),
                "account_name": _sql_value(row.get("account_name")),
                "payload": row.get("payload"),
            }

            conn.execute(_UPSERT_SQL, params)

            rows_upserted += 1

    return rows_upserted


def truncate_bigin_deal_tables() -> None:
    """Vacía analytics, historiales y deals (orden seguro; sin FKs entre ellas)."""
    ensure_bigin_schema(engine)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE bigin_deal_analytics"))
        conn.execute(text("TRUNCATE TABLE bigin_deal_lifecycle"))
        conn.execute(text("TRUNCATE TABLE bigin_deal_probability_history RESTART IDENTITY"))
        conn.execute(text("TRUNCATE TABLE bigin_deal_stage_history RESTART IDENTITY"))
        conn.execute(text("TRUNCATE TABLE bigin_deal"))
    print(
        "TRUNCATE OK: bigin_deal_analytics, bigin_deal_lifecycle, "
        "bigin_deal_probability_history, bigin_deal_stage_history, bigin_deal"
    )


def transform_deals(df: pd.DataFrame) -> pd.DataFrame:

    if df.empty:
        return df

    rename_map = {
        "id": "zoho_id",
        "Deal_Name": "deal_name",
        "Stage": "stage",
        "Amount": "amount",
        "Probability": "probability",
        "Closing_Date": "closing_date",
        "Created_Time": "created_time",
        "Modified_Time": "modified_time",
        "Stage_Modified_Time": "stage_modified_time",
        "Description": "description",
        "Last_Activity_Time": "last_activity_time",
        "Account_Name": "account_name",
        "Contact_Name": "contact_name",
        "Owner": "owner_name",
    }

    df = df.rename(columns=rename_map)

    datetime_cols = [
        "created_time",
        "modified_time",
        "stage_modified_time",
        "last_activity_time",
    ]

    for col in datetime_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")

    if "closing_date" in df.columns:
        df["closing_date"] = pd.to_datetime(df["closing_date"], errors="coerce").dt.date

    if "amount" in df.columns:
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce")

    if "probability" in df.columns:
        df["probability"] = pd.to_numeric(df["probability"], errors="coerce")

    drop_api = [
        "Pipeline",
        "Sub_Pipeline",
        "Modified_By",
        "Created_By",
        "Tag",
        "Record_Creation_Source_ID__s",
        "pipeline",
        "sub_pipeline",
        "modified_by",
        "created_by",
        "tag",
        "record_creation_source_id__s",
    ]
    for c in drop_api:
        if c in df.columns:
            df = df.drop(columns=[c], errors="ignore")

    payloads = []
    for _, row in df.iterrows():
        raw = row.to_dict()
        clean = strip_excluded_from_payload_dict(raw)
        payloads.append(dumps_jsonb(clean))

    df["payload"] = payloads

    return df


def run_full_resync(*, triggered_by: str = "manual_full_resync") -> None:
    """Limpia tablas Bigin de deals y vuelve a poblar desde la API (full pull)."""
    print("\n=== FULL RESYNC Bigin deals (TRUNCATE + extract/load) ===\n")
    truncate_bigin_deal_tables()
    run_sync(triggered_by=triggered_by)


def run_sync(*, triggered_by: str = "manual"):

    try:

        print("\nEnsuring PostgreSQL schema (Bigin deals + activities)...\n")
        ensure_bigin_schema(engine)

        print("\nEXTRACTING DEALS (full pull, sin filtro incremental)...\n")

        raw_df = deals_to_dataframe()

        print(raw_df.head())

        print("\nTRANSFORMING...\n")

        clean_df = transform_deals(raw_df)

        print(clean_df.head())

        print("\nUPSERTING TO POSTGRESQL (all stages; history row on Stage change)...\n")

        rows = upsert_deals(clean_df)

        print("\nRefreshing bigin_deal_analytics...\n")
        n_an = refresh_bigin_deal_analytics(engine)
        print(f"Analytics rows written: {n_an}")

        print("\nRefreshing bigin_deal_lifecycle...\n")
        from services.etl.bigin_deal_lifecycle_transform import refresh_bigin_deal_lifecycle

        n_life = refresh_bigin_deal_lifecycle(engine)
        print(f"Lifecycle rows written: {n_life}")

        try:
            from api.app.services.commercial.data_service import invalidate_commercial_data_cache
            from api.app.services.commercial.response_cache import invalidate_commercial_response_cache

            invalidate_commercial_data_cache()
            invalidate_commercial_response_cache()
            print("Commercial API cache invalidated after Bigin analytics refresh")
        except Exception as cache_exc:
            print(f"Commercial cache invalidation skipped: {cache_exc}")

        register_etl_sync(
            PIPELINE_BIGIN_DEALS,
            status="success",
            rows_upserted=rows,
            triggered_by=triggered_by,
        )

        print(f"\nSYNC SUCCESS - ROWS: {rows}")

        with engine.connect() as conn:
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            n_table = conn.execute(text("SELECT count(*) FROM public.bigin_deal")).scalar()
        print(
            f"Verificación en el servidor al que apunta DATABASE_URL: "
            f"base de datos={db_name!r}, filas en public.bigin_deal={n_table}"
        )

    except Exception as e:

        register_etl_sync(
            PIPELINE_BIGIN_DEALS,
            status="error",
            error_message=str(e),
            triggered_by=triggered_by,
        )

        raise e


if __name__ == "__main__":
    import os
    import sys

    triggered_by = os.environ.get("ETL_TRIGGERED_BY", "manual").strip() or "manual"
    if len(sys.argv) > 1 and sys.argv[1] in {"--full-resync", "full-resync"}:
        run_full_resync()
    else:
        run_sync(triggered_by=triggered_by)
