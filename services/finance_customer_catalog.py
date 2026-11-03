"""CRUD del catálogo ``customer_quickbooks`` (Settings de Finances)."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from services.database import engine
from services.finance_customer_name_normalize import (
    canonicalize_customer_name,
    customer_name_lookup_key,
    normalize_commercial_bdm_name,
    build_customer_name_canonical_map,
)
from services.finance_customer_quickbooks import (
    catalog_conflicts_for_names,
    ensure_customer_quickbooks_schema,
    load_customer_name_spelling_lookup,
)

logger = logging.getLogger(__name__)

CATALOG_FIELD_KEYS: tuple[str, ...] = (
    "name_customer",
    "bdm",
    "assigned_bdm",
    "customer_profile",
    "industry",
    "origin_country",
    "customer_language",
    "region",
)

_SELECT_SQL = """
    SELECT
        name_customer,
        bdm,
        assigned_bdm,
        customer_profile,
        industry,
        origin_country,
        customer_language,
        region,
        created_at,
        created_by,
        updated_at,
        updated_by
    FROM customer_quickbooks
"""


class CustomerCatalogError(ValueError):
    """Payload o conflicto de catálogo."""


def _cell(value: object) -> str:
    return " ".join(str(value or "").replace("\xa0", " ").split())


def _iso(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    text_value = str(value).strip()
    return text_value or None


def _actor(value: object) -> str:
    return _cell(value)


def normalize_catalog_payload(
    payload: dict[str, Any],
    *,
    require_all: bool = True,
) -> dict[str, str]:
    raw_name = _cell(payload.get("name_customer") or payload.get("nameCustomer"))
    fields = {
        "name_customer": canonicalize_customer_name(raw_name),
        "bdm": _cell(payload.get("bdm")),
        "assigned_bdm": _cell(payload.get("assigned_bdm") or payload.get("assignedBdm")),
        "customer_profile": _cell(
            payload.get("customer_profile") or payload.get("customerProfile")
        ),
        "industry": _cell(payload.get("industry")),
        "origin_country": _cell(
            payload.get("origin_country") or payload.get("originCountry")
        ),
        "customer_language": _cell(
            payload.get("customer_language") or payload.get("customerLanguage")
        ),
        "region": _cell(payload.get("region")),
    }
    if require_all:
        missing = [key for key in CATALOG_FIELD_KEYS if not fields[key]]
        if missing:
            raise CustomerCatalogError(
                "All customer fields are required: " + ", ".join(missing)
            )
    elif not fields["name_customer"]:
        raise CustomerCatalogError("name_customer is required.")
    commercial = [fields["bdm"], fields["assigned_bdm"]]
    bdm_map = build_customer_name_canonical_map(commercial)
    fields["bdm"] = normalize_commercial_bdm_name(fields["bdm"], canonical_map=bdm_map)
    fields["assigned_bdm"] = normalize_commercial_bdm_name(
        fields["assigned_bdm"], canonical_map=bdm_map
    )
    return fields


def _row_to_dict(row: Any) -> dict[str, Any]:
    mapping = dict(row)
    return {
        "nameCustomer": str(mapping.get("name_customer") or "").strip(),
        "bdm": str(mapping.get("bdm") or "").strip(),
        "assignedBdm": str(mapping.get("assigned_bdm") or "").strip(),
        "customerProfile": str(mapping.get("customer_profile") or "").strip(),
        "industry": str(mapping.get("industry") or "").strip(),
        "originCountry": str(mapping.get("origin_country") or "").strip(),
        "customerLanguage": str(mapping.get("customer_language") or "").strip(),
        "region": str(mapping.get("region") or "").strip(),
        "createdAt": _iso(mapping.get("created_at")),
        "createdBy": str(mapping.get("created_by") or "").strip(),
        "updatedAt": _iso(mapping.get("updated_at")),
        "updatedBy": str(mapping.get("updated_by") or "").strip(),
    }


def _distinct_sorted(values: list[str]) -> list[str]:
    unique = sorted({item for item in values if item}, key=str.casefold)
    return unique


def list_customer_catalog(
    *,
    customer: str = "",
    bdm: str = "",
    assigned_bdm: str = "",
    eng: Engine | None = None,
) -> dict[str, Any]:
    ensure_customer_quickbooks_schema(eng)
    db = eng or engine
    with db.connect() as conn:
        rows = conn.execute(text(_SELECT_SQL + " ORDER BY name_customer")).mappings().all()
    records = [_row_to_dict(row) for row in rows]
    customer_filter = _cell(customer)
    bdm_filter = _cell(bdm)
    assigned_filter = _cell(assigned_bdm)
    filtered = [
        row
        for row in records
        if (not customer_filter or row["nameCustomer"] == customer_filter)
        and (not bdm_filter or row["bdm"] == bdm_filter)
        and (not assigned_filter or row["assignedBdm"] == assigned_filter)
    ]
    return {
        "rows": filtered,
        "totalRows": len(filtered),
        "filters": {
            "customers": _distinct_sorted([row["nameCustomer"] for row in records]),
            "bdms": _distinct_sorted([row["bdm"] for row in records]),
            "assignedBdms": _distinct_sorted([row["assignedBdm"] for row in records]),
        },
    }


def _assert_name_available(
    name: str,
    *,
    existing_lookup: dict[str, str],
    ignore_name: str | None = None,
) -> None:
    ignore_key = (
        customer_name_lookup_key(canonicalize_customer_name(ignore_name))
        if ignore_name
        else ""
    )
    lookup = dict(existing_lookup)
    if ignore_key:
        lookup.pop(ignore_key, None)
    conflicts = catalog_conflicts_for_names([name], lookup)
    if conflicts:
        raise CustomerCatalogError(
            f"Customer already exists: {conflicts[0]!r}."
        )


def create_customer_catalog_row(
    payload: dict[str, Any],
    *,
    actor: str,
    eng: Engine | None = None,
) -> dict[str, Any]:
    ensure_customer_quickbooks_schema(eng)
    fields = normalize_catalog_payload(payload)
    db = eng or engine
    existing = load_customer_name_spelling_lookup(eng=db)
    _assert_name_available(fields["name_customer"], existing_lookup=existing)
    actor_label = _actor(actor)
    sql = text(
        """
        INSERT INTO customer_quickbooks (
            name_customer, bdm, assigned_bdm,
            customer_profile, industry, origin_country, customer_language, region,
            created_at, created_by, updated_at, updated_by
        )
        VALUES (
            :name_customer, :bdm, :assigned_bdm,
            :customer_profile, :industry, :origin_country, :customer_language, :region,
            now(), :actor, now(), :actor
        )
        """
    )
    try:
        with db.begin() as conn:
            conn.execute(sql, {**fields, "actor": actor_label})
    except IntegrityError as exc:
        raise CustomerCatalogError(
            f"Customer already exists: {fields['name_customer']!r}."
        ) from exc
    listed = list_customer_catalog(customer=fields["name_customer"], eng=db)
    rows = listed.get("rows") or []
    _sync_finance_tables_from_catalog(eng=db)
    return rows[0] if rows else {**_public_from_fields(fields, actor_label)}


def update_customer_catalog_row(
    original_name: str,
    payload: dict[str, Any],
    *,
    actor: str,
    eng: Engine | None = None,
) -> dict[str, Any]:
    ensure_customer_quickbooks_schema(eng)
    original = canonicalize_customer_name(_cell(original_name))
    if not original:
        raise CustomerCatalogError("originalNameCustomer is required.")
    fields = normalize_catalog_payload(payload, require_all=False)
    db = eng or engine
    existing = load_customer_name_spelling_lookup(eng=db)
    current_key = customer_name_lookup_key(original)
    stored_name = existing.get(current_key)
    if not stored_name:
        raise CustomerCatalogError(f"Customer not found: {original!r}.")
    _assert_name_available(
        fields["name_customer"],
        existing_lookup=existing,
        ignore_name=stored_name,
    )
    actor_label = _actor(actor)
    sql = text(
        """
        UPDATE customer_quickbooks
        SET
            name_customer = :name_customer,
            bdm = :bdm,
            assigned_bdm = :assigned_bdm,
            customer_profile = :customer_profile,
            industry = :industry,
            origin_country = :origin_country,
            customer_language = :customer_language,
            region = :region,
            updated_at = now(),
            updated_by = :actor
        WHERE name_customer = :original_name
        """
    )
    try:
        with db.begin() as conn:
            result = conn.execute(
                sql,
                {**fields, "actor": actor_label, "original_name": stored_name},
            )
            if int(result.rowcount or 0) == 0:
                raise CustomerCatalogError(f"Customer not found: {original!r}.")
    except IntegrityError as exc:
        raise CustomerCatalogError(
            f"Customer already exists: {fields['name_customer']!r}."
        ) from exc
    listed = list_customer_catalog(customer=fields["name_customer"], eng=db)
    rows = listed.get("rows") or []
    _sync_finance_tables_from_catalog(eng=db)
    return rows[0] if rows else {**_public_from_fields(fields, actor_label)}


def _sync_finance_tables_from_catalog(*, eng: Engine | None = None) -> None:
    """Copia BDM / Assigned BDM del catálogo a las tablas de Customer Summary."""
    try:
        from services.finance_assigned_bdm_catalog import backfill_assigned_bdm_on_finance_tables

        backfill_assigned_bdm_on_finance_tables(eng=eng)
    except Exception:
        logger.exception("Failed to sync assigned BDM from customer catalog")


def _public_from_fields(fields: dict[str, str], actor: str) -> dict[str, Any]:
    return {
        "nameCustomer": fields["name_customer"],
        "bdm": fields["bdm"],
        "assignedBdm": fields["assigned_bdm"],
        "customerProfile": fields["customer_profile"],
        "industry": fields["industry"],
        "originCountry": fields["origin_country"],
        "customerLanguage": fields["customer_language"],
        "region": fields["region"],
        "createdAt": None,
        "createdBy": actor,
        "updatedAt": None,
        "updatedBy": actor,
    }
