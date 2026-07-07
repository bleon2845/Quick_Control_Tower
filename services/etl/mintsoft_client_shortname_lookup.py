"""Resuelve ``client_short_name`` desde ``mintsoft_client`` cuando la API no lo envía."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine as default_engine


def load_mintsoft_client_shortname_lookup(eng: Engine | None = None) -> dict[int, str]:
    db = eng or default_engine
    sql = text(
        """
        SELECT mintsoft_id, short_name
        FROM mintsoft_client
        WHERE short_name IS NOT NULL
          AND TRIM(short_name) <> ''
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql).fetchall()
    lookup: dict[int, str] = {}
    for mintsoft_id, short_name in rows:
        if mintsoft_id is None:
            continue
        name = str(short_name).strip()
        if name:
            lookup[int(mintsoft_id)] = name
    return lookup


def resolve_client_short_name(
    client_id: int | None,
    api_value: Any,
    *,
    lookup: dict[int, str],
) -> str | None:
    """Prefiere valor API; si viene vacío/null, usa ``mintsoft_client.short_name``."""
    if api_value is not None:
        text_val = str(api_value).strip()
        if text_val:
            return text_val
    if client_id is None:
        return None
    return lookup.get(int(client_id))


_BACKFILL_ORDERS_LIST_SQL = text(
    """
    UPDATE mintsoft_orders_list AS o
    SET
        client_short_name = c.short_name,
        row_payload = CASE
            WHEN o.row_payload IS NOT NULL THEN
                o.row_payload || jsonb_build_object('CLIENTSHORTNAME', to_jsonb(c.short_name))
            ELSE o.row_payload
        END,
        db_updated_at = now()
    FROM mintsoft_client AS c
    WHERE c.mintsoft_id = o.client_id
      AND c.short_name IS NOT NULL
      AND TRIM(c.short_name) <> ''
      AND (o.client_short_name IS NULL OR TRIM(o.client_short_name) = '')
    """
)

_BACKFILL_VALIDATION_SQL = text(
    """
    UPDATE mintsoft_orders_download_validation AS v
    SET client_short_name = c.short_name
    FROM mintsoft_client AS c
    WHERE c.mintsoft_id = v.client_id
      AND c.short_name IS NOT NULL
      AND TRIM(c.short_name) <> ''
      AND (v.client_short_name IS NULL OR TRIM(v.client_short_name) = '')
    """
)


def backfill_orders_list_client_short_names(eng: Engine | None = None) -> int:
    db = eng or default_engine
    with db.begin() as conn:
        result = conn.execute(_BACKFILL_ORDERS_LIST_SQL)
        return int(result.rowcount or 0)


def backfill_validation_client_short_names(eng: Engine | None = None) -> int:
    db = eng or default_engine
    with db.begin() as conn:
        result = conn.execute(_BACKFILL_VALIDATION_SQL)
        return int(result.rowcount or 0)


_BACKFILL_ORDERS_NEW_SQL = text(
    """
    UPDATE mintsoft_orders_new AS v
    SET client_short_name = c.short_name
    FROM mintsoft_client AS c
    WHERE c.mintsoft_id = v.client_id
      AND c.short_name IS NOT NULL
      AND TRIM(c.short_name) <> ''
      AND (v.client_short_name IS NULL OR TRIM(v.client_short_name) = '')
    """
)


def backfill_orders_new_client_short_names(eng: Engine | None = None) -> int:
    db = eng or default_engine
    with db.begin() as conn:
        result = conn.execute(_BACKFILL_ORDERS_NEW_SQL)
        return int(result.rowcount or 0)


_BACKFILL_ASN_VALIDATION_SQL = text(
    """
    UPDATE mintsoft_asn_download_validation AS v
    SET client_short_name = c.short_name
    FROM mintsoft_client AS c
    WHERE c.mintsoft_id = v.client_id
      AND c.short_name IS NOT NULL
      AND TRIM(c.short_name) <> ''
      AND (v.client_short_name IS NULL OR TRIM(v.client_short_name) = '')
    """
)


def backfill_asn_validation_client_short_names(eng: Engine | None = None) -> int:
    db = eng or default_engine
    with db.begin() as conn:
        result = conn.execute(_BACKFILL_ASN_VALIDATION_SQL)
        return int(result.rowcount or 0)
