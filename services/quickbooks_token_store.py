"""Persistencia del refresh token QBO rotado por Intuit."""

from __future__ import annotations

from dataclasses import replace

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.quickbooks_config import QuickbooksCompany


def ensure_quickbooks_oauth_token_schema(*, eng: Engine | None = None) -> None:
    from services.etl.schema_bootstrap import ensure_quickbooks_oauth_token_schema as _ensure

    _ensure(eng or engine)


def load_stored_refresh_token(company_key: str, *, eng: Engine | None = None) -> str | None:
    db = eng or engine
    try:
        ensure_quickbooks_oauth_token_schema(eng=db)
        with db.connect() as conn:
            value = conn.execute(
                text(
                    """
                    SELECT refresh_token
                    FROM quickbooks_oauth_token
                    WHERE company_key = :company_key
                    """
                ),
                {"company_key": company_key},
            ).scalar()
    except Exception:
        return None
    token = str(value or "").strip()
    return token or None


def persist_refresh_token(
    *,
    company_key: str,
    realm_id: str,
    refresh_token: str,
    eng: Engine | None = None,
) -> None:
    token = (refresh_token or "").strip()
    if not token:
        return
    db = eng or engine
    ensure_quickbooks_oauth_token_schema(eng=db)
    with db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO quickbooks_oauth_token (
                    company_key, realm_id, refresh_token, updated_at
                )
                VALUES (
                    :company_key, :realm_id, :refresh_token, now()
                )
                ON CONFLICT (company_key) DO UPDATE SET
                    realm_id = EXCLUDED.realm_id,
                    refresh_token = EXCLUDED.refresh_token,
                    updated_at = now()
                """
            ),
            {
                "company_key": company_key,
                "realm_id": realm_id,
                "refresh_token": token,
            },
        )


def seed_refresh_token_if_absent(company: QuickbooksCompany, *, eng: Engine | None = None) -> None:
    """Inserta el token de ``.env`` solo si la compañía aún no tiene fila."""
    token = (company.env_refresh_token or company.refresh_token or "").strip()
    if not token:
        return
    db = eng or engine
    ensure_quickbooks_oauth_token_schema(eng=db)
    with db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO quickbooks_oauth_token (
                    company_key, realm_id, refresh_token, updated_at
                )
                VALUES (
                    :company_key, :realm_id, :refresh_token, now()
                )
                ON CONFLICT (company_key) DO NOTHING
                """
            ),
            {
                "company_key": company.key,
                "realm_id": company.realm_id,
                "refresh_token": token,
            },
        )


def resolve_company_refresh_tokens(
    companies: tuple[QuickbooksCompany, ...],
    *,
    eng: Engine | None = None,
) -> tuple[QuickbooksCompany, ...]:
    """Prefiere el refresh token persistido; el de ``.env`` queda como fallback de reconnect."""
    resolved: list[QuickbooksCompany] = []
    for company in companies:
        try:
            seed_refresh_token_if_absent(company, eng=eng)
            stored = load_stored_refresh_token(company.key, eng=eng)
        except Exception:
            stored = None
        if stored and stored != company.refresh_token:
            resolved.append(replace(company, refresh_token=stored))
        else:
            resolved.append(company)
    return tuple(resolved)
