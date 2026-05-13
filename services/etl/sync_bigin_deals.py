import json
import pandas as pd

from sqlalchemy import text

from services.api.bigin_deals import deals_to_dataframe
from services.database import engine
from services.etl.schema_bootstrap import ensure_bigin_schema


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


# CLEANING / TRANSFORMATION ========================================================
def transform_deals(df: pd.DataFrame) -> pd.DataFrame:

    if df.empty:
        return df

    # RENAME COLUMNS
    rename_map = {
        "id": "zoho_id",
        "Deal_Name": "deal_name",
        "Stage": "stage",
        "Pipeline": "pipeline",
        "Sub_Pipeline": "sub_pipeline",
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
        "Modified_By": "modified_by",
        "Owner": "owner_name"
    }

    df = df.rename(columns=rename_map)

    # DATE COLUMNS
    datetime_cols = [
        "created_time",
        "modified_time",
        "stage_modified_time",
        "last_activity_time"
    ]

    for col in datetime_cols:

        if col in df.columns:
            df[col] = pd.to_datetime(
                df[col],
                errors="coerce"
            )

    if "closing_date" in df.columns:

        df["closing_date"] = pd.to_datetime(
            df["closing_date"],
            errors="coerce"
        ).dt.date

    # NUMERIC COLUMNS
    if "amount" in df.columns:
        df["amount"] = pd.to_numeric(
            df["amount"],
            errors="coerce"
        )

    if "probability" in df.columns:
        df["probability"] = pd.to_numeric(
            df["probability"],
            errors="coerce"
        )

    # PAYLOAD JSON
    payloads = []

    for _, row in df.iterrows():

        payload = row.to_dict()

        payloads.append(json.dumps(payload, default=str))

    df["payload"] = payloads

    return df


# UPSERT POSTGRESQL ========================================================
def upsert_deals(df: pd.DataFrame):

    if df.empty:
        print("There are no deals to insert")
        return 0

    rows_upserted = 0

    with engine.begin() as conn:

        for _, row in df.iterrows():

            query = text("""

            INSERT INTO bigin_deal (

                zoho_id,
                owner_name,
                modified_time,
                description,
                created_time,
                amount,
                stage_modified_time,
                probability,
                sub_pipeline,
                closing_date,
                contact_name,
                last_activity_time,
                pipeline,
                modified_by,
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
                :sub_pipeline,
                :closing_date,
                :contact_name,
                :last_activity_time,
                :pipeline,
                :modified_by,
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
                sub_pipeline = EXCLUDED.sub_pipeline,
                closing_date = EXCLUDED.closing_date,
                contact_name = EXCLUDED.contact_name,
                last_activity_time = EXCLUDED.last_activity_time,
                pipeline = EXCLUDED.pipeline,
                modified_by = EXCLUDED.modified_by,
                deal_name = EXCLUDED.deal_name,
                stage = EXCLUDED.stage,
                account_name = EXCLUDED.account_name,
                payload = EXCLUDED.payload,
                db_updated_at = now()

            """)

            conn.execute(
                query,
                {
                    "zoho_id": _sql_value(row.get("zoho_id")),
                    "owner_name": _sql_value(row.get("owner_name")),
                    "modified_time": _sql_value(row.get("modified_time")),
                    "description": _sql_value(row.get("description")),
                    "created_time": _sql_value(row.get("created_time")),
                    "amount": _sql_value(row.get("amount")),
                    "stage_modified_time": _sql_value(row.get("stage_modified_time")),
                    "probability": _sql_value(row.get("probability")),
                    "sub_pipeline": _sql_value(row.get("sub_pipeline")),
                    "closing_date": _sql_value(row.get("closing_date")),
                    "contact_name": _sql_value(row.get("contact_name")),
                    "last_activity_time": _sql_value(row.get("last_activity_time")),
                    "pipeline": _sql_value(row.get("pipeline")),
                    "modified_by": _sql_value(row.get("modified_by")),
                    "deal_name": _sql_value(row.get("deal_name")),
                    "stage": _sql_value(row.get("stage")),
                    "account_name": _sql_value(row.get("account_name")),
                    "payload": row.get("payload"),
                },
            )

            rows_upserted += 1

    return rows_upserted


# LOG EXECUTION ========================================================
def register_sync(status, rows_upserted=0, error_message=None):

    with engine.begin() as conn:

        conn.execute(text("""

            INSERT INTO bigin_sync_deals_run (

                finished_at,
                status,
                rows_upserted,
                error_message,
                triggered_by
            )

            VALUES (

                now(),
                :status,
                :rows_upserted,
                :error_message,
                'manual'
            )

        """), {

            "status": status,
            "rows_upserted": rows_upserted,
            "error_message": error_message
        })


# MAIN ETL ========================================================
def run_sync():

    try:

        print("\nEnsuring PostgreSQL schema (bigin_deal, bigin_sync_deals_run)...\n")
        ensure_bigin_schema(engine)

        print("\nEXTRACTING DEALS...\n")

        raw_df = deals_to_dataframe()

        print(raw_df.head())

        print("\nTRANSFORMING...\n")

        clean_df = transform_deals(raw_df)

        print(clean_df.head())

        print("\nUPSERTING TO POSTGRESQL...\n")

        rows = upsert_deals(clean_df)

        register_sync(
            status="success",
            rows_upserted=rows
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

        register_sync(
            status="error",
            error_message=str(e)
        )

        raise e


if __name__ == "__main__":

    run_sync()