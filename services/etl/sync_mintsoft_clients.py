"""
Sincroniza el catálogo Mintsoft ``GET /api/Client`` → tabla ``mintsoft_client``.
"""

from __future__ import annotations

import time
from typing import Any

import pandas as pd
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from services.api.client_list import fetch_all_clients
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.sync_run_log import PIPELINE_MINTSOFT_CLIENTS, register_etl_sync
from services.warehouse_schema_requirements import MINTSOFT_CLIENT, require_warehouse_relations


def _sql_value(val: object) -> object:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    return val


def _normalize_active_flag(val: object) -> str | None:
    """Mintsoft ``Active`` → ``Y`` / ``N``."""
    val = _sql_value(val)
    if val is None:
        return None
    if isinstance(val, bool):
        return "Y" if val else "N"
    s = str(val).strip().upper()
    if s in ("Y", "YES", "TRUE", "1"):
        return "Y"
    if s in ("N", "NO", "FALSE", "0"):
        return "N"
    return s


def _row_to_db_params(row: dict[str, Any]) -> dict[str, Any]:
    mid = row.get("ID")
    if mid is None:
        raise ValueError("Cliente sin campo ID")

    last_upd = row.get("LastUpdated")
    if last_upd is not None and not (isinstance(last_upd, float) and pd.isna(last_upd)):
        last_upd = pd.to_datetime(last_upd, utc=True, errors="coerce")
        if pd.isna(last_upd):
            last_upd = None
        else:
            last_upd = last_upd.to_pydatetime()

    return {
        "mintsoft_id": int(mid),
        "short_name": _sql_value(row.get("ShortName")),
        "name": _sql_value(row.get("Name")),
        "code": _sql_value(row.get("Code")),
        "brand_name": _sql_value(row.get("BrandName")),
        "contact_name": _sql_value(row.get("ContactName")),
        "contact_number": _sql_value(row.get("ContactNumber")),
        "contact_email": _sql_value(row.get("ContactEmail")),
        "address_line1": _sql_value(row.get("AddressLine1")),
        "address_line2": _sql_value(row.get("AddressLine2")),
        "address_line3": _sql_value(row.get("AddressLine3")),
        "town": _sql_value(row.get("Town")),
        "county": _sql_value(row.get("County")),
        "postcode": _sql_value(row.get("Postcode")),
        "ppi_number": _sql_value(row.get("PPINumber")),
        "vat_number": _sql_value(row.get("VATNumber")),
        "eori_number": _sql_value(row.get("EORINumber")),
        "ukims_number": _sql_value(row.get("UKIMSNumber")),
        "voec_number": _sql_value(row.get("VOECNumber")),
        "default_mid_code": _sql_value(row.get("DefaultMIDCode")),
        "vat_exempt": _sql_value(row.get("VatExempt")),
        "ni_eori_number": _sql_value(row.get("NIREORINumber")),
        "ioss_number": _sql_value(row.get("IOSSNumber")),
        "country_id": _sql_value(row.get("CountryId")),
        "currency_id": _sql_value(row.get("CurrencyId")),
        "packaging_instructions": _sql_value(row.get("PackagingInstructions")),
        "active": _normalize_active_flag(row.get("Active")),
        "on_stop": _sql_value(row.get("OnStop")),
        "accounting_integration_type": _sql_value(row.get("AccountingIntegrationType")),
        "customer_registration_number": _sql_value(row.get("CustomerRegistrationNumber")),
        "last_updated": _sql_value(last_upd),
        "last_updated_by_user": _sql_value(row.get("LastUpdatedByUser")),
        "payload": dumps_jsonb(row),
    }


_UPSERT_SQL = text(
    """
    INSERT INTO mintsoft_client (
        mintsoft_id, short_name, name, code, brand_name,
        contact_name, contact_number, contact_email,
        address_line1, address_line2, address_line3,
        town, county, postcode,
        ppi_number, vat_number, eori_number, ukims_number, voec_number,
        default_mid_code, vat_exempt, ni_eori_number, ioss_number,
        country_id, currency_id, packaging_instructions,
        active, on_stop, accounting_integration_type,
        customer_registration_number, last_updated, last_updated_by_user,
        payload, db_updated_at
    )
    VALUES (
        :mintsoft_id, :short_name, :name, :code, :brand_name,
        :contact_name, :contact_number, :contact_email,
        :address_line1, :address_line2, :address_line3,
        :town, :county, :postcode,
        :ppi_number, :vat_number, :eori_number, :ukims_number, :voec_number,
        :default_mid_code, :vat_exempt, :ni_eori_number, :ioss_number,
        :country_id, :currency_id, :packaging_instructions,
        :active, :on_stop, :accounting_integration_type,
        :customer_registration_number, :last_updated, :last_updated_by_user,
        CAST(:payload AS jsonb), now()
    )
    ON CONFLICT (mintsoft_id)
    DO UPDATE SET
        short_name = EXCLUDED.short_name,
        name = EXCLUDED.name,
        code = EXCLUDED.code,
        brand_name = EXCLUDED.brand_name,
        contact_name = EXCLUDED.contact_name,
        contact_number = EXCLUDED.contact_number,
        contact_email = EXCLUDED.contact_email,
        address_line1 = EXCLUDED.address_line1,
        address_line2 = EXCLUDED.address_line2,
        address_line3 = EXCLUDED.address_line3,
        town = EXCLUDED.town,
        county = EXCLUDED.county,
        postcode = EXCLUDED.postcode,
        ppi_number = EXCLUDED.ppi_number,
        vat_number = EXCLUDED.vat_number,
        eori_number = EXCLUDED.eori_number,
        ukims_number = EXCLUDED.ukims_number,
        voec_number = EXCLUDED.voec_number,
        default_mid_code = EXCLUDED.default_mid_code,
        vat_exempt = EXCLUDED.vat_exempt,
        ni_eori_number = EXCLUDED.ni_eori_number,
        ioss_number = EXCLUDED.ioss_number,
        country_id = EXCLUDED.country_id,
        currency_id = EXCLUDED.currency_id,
        packaging_instructions = EXCLUDED.packaging_instructions,
        active = EXCLUDED.active,
        on_stop = EXCLUDED.on_stop,
        accounting_integration_type = EXCLUDED.accounting_integration_type,
        customer_registration_number = EXCLUDED.customer_registration_number,
        last_updated = EXCLUDED.last_updated,
        last_updated_by_user = EXCLUDED.last_updated_by_user,
        payload = EXCLUDED.payload,
        db_updated_at = now()
    """
)


def upsert_clients(rows: list[dict[str, Any]]) -> tuple[int, list[int]]:
    """Upsert por fila API. Devuelve (cantidad, mintsoft_id vistos en esta corrida)."""
    if not rows:
        return 0, []
    n = 0
    seen_ids: list[int] = []
    with engine.begin() as conn:
        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                params = _row_to_db_params(row)
            except ValueError:
                continue
            conn.execute(_UPSERT_SQL, params)
            seen_ids.append(int(params["mintsoft_id"]))
            n += 1
    return n, seen_ids


def deactivate_clients_not_in_api(
    seen_ids: list[int],
    eng: Engine | None = None,
) -> int:
    """
    Clientes que ya no vienen en ``GET /api/Client`` → ``active = 'N'``.

    La API solo devolvió ``seen_ids`` en esta corrida; el resto con ``Y`` queda obsoleto.
    """
    if not seen_ids:
        return 0
    db = eng or engine
    stmt = (
        text(
            """
            UPDATE mintsoft_client
            SET active = 'N',
                db_updated_at = now()
            WHERE mintsoft_id NOT IN :seen_ids
              AND upper(trim(coalesce(active, ''))) = 'Y'
            """
        ).bindparams(bindparam("seen_ids", expanding=True))
    )
    with db.begin() as conn:
        result = conn.execute(stmt, {"seen_ids": seen_ids})
        return int(result.rowcount or 0)


def get_all_client_ids_from_db(eng: Engine | None = None) -> list[int]:
    """Todos los ``mintsoft_id`` en ``mintsoft_client``."""
    db = eng or engine
    with db.connect() as conn:
        result = conn.execute(
            text(
                """
                SELECT mintsoft_id
                FROM mintsoft_client
                ORDER BY mintsoft_id
                """
            )
        )
        return [int(r[0]) for r in result.fetchall()]


def get_active_client_ids_from_db(eng: Engine | None = None) -> list[int]:
    """IDs de clientes con ``active = 'Y'`` (consulta rápida en PostgreSQL)."""
    db = eng or engine
    with db.connect() as conn:
        result = conn.execute(
            text(
                """
                SELECT mintsoft_id
                FROM mintsoft_client
                WHERE upper(trim(coalesce(active, ''))) = 'Y'
                ORDER BY mintsoft_id
                """
            )
        )
        return [int(r[0]) for r in result.fetchall()]


def run_sync(*, triggered_by: str = "manual") -> int:
    try:
        t0 = time.perf_counter()
        print("\nComprobando esquema PostgreSQL (mintsoft_client)…\n")
        require_warehouse_relations(engine, MINTSOFT_CLIENT)

        print("\nEXTRAYENDO CLIENTES (GET /api/Client)…\n")
        t_api = time.perf_counter()
        clients = fetch_all_clients()
        api_elapsed = time.perf_counter() - t_api
        print(f"Clientes recibidos de la API: {len(clients)}")
        print(f"Tiempo API clients: {api_elapsed:.1f}s ({api_elapsed / 60:.2f} min)")

        print("\nUPSERT en mintsoft_client…\n")
        t_db = time.perf_counter()
        rows, seen_ids = upsert_clients(clients)

        print("Marcando active='N' en clientes que no vinieron en esta respuesta API…\n")
        deactivated = deactivate_clients_not_in_api(seen_ids)
        db_elapsed = time.perf_counter() - t_db
        total_elapsed = time.perf_counter() - t0

        register_etl_sync(
            PIPELINE_MINTSOFT_CLIENTS,
            status="success",
            rows_upserted=rows,
            triggered_by=triggered_by,
        )

        active_n = len(get_active_client_ids_from_db())
        print(
            f"\nSYNC CLIENTS OK — upsert API: {rows}; "
            f"desactivados en BD (ausentes en API): {deactivated}; "
            f"activos (active=Y) ahora: {active_n}; "
            f"BD {db_elapsed:.1f}s ({db_elapsed / 60:.2f} min); "
            f"total {total_elapsed:.1f}s ({total_elapsed / 60:.2f} min)"
        )

        with engine.connect() as conn:
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            n_table = conn.execute(text("SELECT count(*) FROM public.mintsoft_client")).scalar()
        print(
            f"Verificación: base={db_name!r}, filas en public.mintsoft_client={n_table}"
        )
        return rows

    except Exception as exc:
        register_etl_sync(
            PIPELINE_MINTSOFT_CLIENTS,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


if __name__ == "__main__":
    run_sync()
