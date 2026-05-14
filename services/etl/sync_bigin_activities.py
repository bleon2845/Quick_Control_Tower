import re

import pandas as pd
from sqlalchemy import text

from services.api.bigin_activities import (
    activities_to_dataframe,
    get_promoted_activity_field_mapping,
    transform_activities,
)
from services.database import engine
from services.etl.schema_bootstrap import ensure_bigin_schema
from services.secrets_env import get_config_value


def _sql_value(val: object) -> object:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    return val


_DEFAULT_FROZEN_STATUSES = (
    "Completed",
    "Completado",
    "Cancelled",
    "Cancelado",
    "Canceled",
    "Closed",
    "Cerrado",
    "Not Held",
    "No realizado",
)


def get_frozen_activity_status_values() -> list[str]:
    raw = get_config_value("BIGIN_ACTIVITY_FROZEN_STATUSES")
    if raw:
        return [s.strip() for s in raw.split(",") if s.strip()]
    return list(_DEFAULT_FROZEN_STATUSES)


def ensure_promoted_activity_columns(engine, sql_columns: list[str]) -> None:
    """Add nullable text columns for promoted Zoho fields (idempotent)."""
    for col in sql_columns:
        if not re.match(r"^[a-z][a-z0-9_]*$", col):
            raise ValueError(f"Nombre de columna no válido para PostgreSQL: {col!r}")
    if not sql_columns:
        return
    with engine.begin() as conn:
        for col in sql_columns:
            conn.execute(text(f"ALTER TABLE bigin_activity ADD COLUMN IF NOT EXISTS {col} text"))


def _upsert_statement(
    frozen_statuses: list[str], promo_sql_cols: list[str]
) -> tuple[object, dict[str, str]]:
    not_in_sql = ""
    extra_params: dict[str, str] = {}
    if frozen_statuses:
        parts = [f":_fs_{i}" for i in range(len(frozen_statuses))]
        not_in_sql = (
            "\n            WHERE bigin_activity.status IS NULL\n"
            f"               OR bigin_activity.status NOT IN ({', '.join(parts)})\n"
        )
        extra_params = {f"_fs_{i}": frozen_statuses[i] for i in range(len(frozen_statuses))}

    promo_cols_sql = ""
    promo_vals_sql = ""
    promo_set_sql = ""
    if promo_sql_cols:
        promo_cols_sql = ",\n                " + ",\n                ".join(promo_sql_cols)
        promo_vals_sql = ",\n                " + ",\n                ".join(f":{c}" for c in promo_sql_cols)
        promo_set_sql = ",\n                " + ",\n                ".join(
            f"{c} = EXCLUDED.{c}" for c in promo_sql_cols
        )

    stmt = f"""
            INSERT INTO bigin_activity (

                activity_module,
                zoho_id,
                subject,
                status,
                owner_name,
                priority,
                created_time,
                modified_time,
                start_time,
                end_time,
                description{promo_cols_sql},
                payload

            )

            VALUES (

                :activity_module,
                :zoho_id,
                :subject,
                :status,
                :owner_name,
                :priority,
                :created_time,
                :modified_time,
                :start_time,
                :end_time,
                :description{promo_vals_sql},
                CAST(:payload AS jsonb)

            )

            ON CONFLICT (activity_module, zoho_id)

            DO UPDATE SET

                subject = EXCLUDED.subject,
                status = EXCLUDED.status,
                owner_name = EXCLUDED.owner_name,
                priority = EXCLUDED.priority,
                created_time = EXCLUDED.created_time,
                modified_time = EXCLUDED.modified_time,
                start_time = EXCLUDED.start_time,
                end_time = EXCLUDED.end_time,
                description = EXCLUDED.description{promo_set_sql},
                payload = EXCLUDED.payload,
                db_updated_at = now()
            {not_in_sql}
            """
    return text(stmt), extra_params


def upsert_activities(df: pd.DataFrame, promo_sql_cols: list[str]) -> int:

    if df.empty:
        print("No hay actividades para insertar")
        return 0

    frozen = get_frozen_activity_status_values()
    query, frozen_params = _upsert_statement(frozen, promo_sql_cols)

    rows_upserted = 0

    with engine.begin() as conn:

        for _, row in df.iterrows():

            params = {
                "activity_module": _sql_value(row.get("activity_module")),
                "zoho_id": _sql_value(str(row.get("zoho_id"))) if row.get("zoho_id") is not None else None,
                "subject": _sql_value(row.get("subject")),
                "status": _sql_value(row.get("status")),
                "owner_name": _sql_value(row.get("owner_name")),
                "priority": _sql_value(row.get("priority")),
                "created_time": _sql_value(row.get("created_time")),
                "modified_time": _sql_value(row.get("modified_time")),
                "start_time": _sql_value(row.get("start_time")),
                "end_time": _sql_value(row.get("end_time")),
                "description": _sql_value(row.get("description")),
                "payload": row.get("payload"),
                **frozen_params,
            }
            for c in promo_sql_cols:
                params[c] = _sql_value(row.get(c))

            conn.execute(query, params)

            rows_upserted += 1

    return rows_upserted


def register_sync(status, rows_upserted=0, error_message=None):

    with engine.begin() as conn:

        conn.execute(
            text(
                """
            INSERT INTO bigin_sync_activities_run (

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

        """
            ),
            {
                "status": status,
                "rows_upserted": rows_upserted,
                "error_message": error_message,
            },
        )


def run_sync():

    try:

        print("\nAsegurando esquema PostgreSQL (incl. bigin_activity, bigin_sync_activities_run)…\n")
        ensure_bigin_schema(engine)

        promoted_mapping = get_promoted_activity_field_mapping()
        promo_sql_cols = [sql for _, sql in promoted_mapping]
        print(
            "Columnas Zoho promovidas a la tabla (BIGIN_ACTIVITY_PROMOTED_COLUMNS; vacío = defaults en código):\n"
            f"  {promo_sql_cols}\n"
        )
        ensure_promoted_activity_columns(engine, promo_sql_cols)

        print("\nEXTRAYENDO ACTIVIDADES (Calls, Tasks, Events por defecto)…\n")

        raw_df = activities_to_dataframe()

        print(raw_df.head())

        print("\nTRANSFORMANDO…\n")

        clean_df = transform_activities(raw_df)

        print(clean_df.head())

        frozen = get_frozen_activity_status_values()
        print(
            "\nUPSERT en PostgreSQL "
            f"(filas con status congelado no se actualizan: {frozen})…\n"
        )

        rows = upsert_activities(clean_df, promo_sql_cols)

        register_sync(status="success", rows_upserted=rows)

        print(f"\nSYNC ACTIVITIES OK — filas procesadas (sentencias upsert): {rows}")

        with engine.connect() as conn:
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            n_table = conn.execute(text("SELECT count(*) FROM public.bigin_activity")).scalar()
        print(
            f"Verificación: base de datos={db_name!r}, "
            f"filas en public.bigin_activity={n_table}"
        )

    except Exception as e:

        register_sync(status="error", error_message=str(e))

        raise e


if __name__ == "__main__":

    run_sync()
