"""Configuración QuickBooks Online (extracción de prueba)."""

from __future__ import annotations

from dataclasses import dataclass

from services.finance_business_line import ENTITY_BLUE_JAY, ENTITY_QUICK_LOGISTICS
from services.secrets_env import get_config_value

COMPANY_BLUE_JAY = "blue_jay"
COMPANY_QUICK_LOGISTICS = "quick_logistics"

REPORT_PROFIT_AND_LOSS = "ProfitAndLoss"
REPORT_PROFIT_AND_LOSS_DETAIL = "ProfitAndLossDetail"
SUPPORTED_REPORTS = frozenset({REPORT_PROFIT_AND_LOSS, REPORT_PROFIT_AND_LOSS_DETAIL})

_DEFAULT_ENVIRONMENT = "production"
_DEFAULT_MINOR_VERSION = "75"
_DEFAULT_ACCOUNTING_METHOD = "Accrual"
_PRODUCTION_API_BASE = "https://quickbooks.api.intuit.com"
_SANDBOX_API_BASE = "https://sandbox-quickbooks.api.intuit.com"
_TOKEN_URL = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"


@dataclass(frozen=True)
class QuickbooksCompany:
    key: str
    entity: str
    realm_id: str
    refresh_token: str
    env_refresh_token: str = ""


@dataclass(frozen=True)
class QuickbooksSettings:
    client_id: str
    client_secret: str
    environment: str
    api_base_url: str
    token_url: str
    minor_version: str
    accounting_method: str
    companies: tuple[QuickbooksCompany, ...]


def _required(env_key: str) -> str:
    value = (get_config_value(env_key) or "").strip()
    if not value:
        raise RuntimeError(
            f"Missing required configuration: {env_key}. "
            "Set it in `.env` (QB_CLIENT_ID / QB_CLIENT_SECRET and "
            "realm + refresh token per company)."
        )
    return value


def _optional(env_key: str, default: str) -> str:
    return (get_config_value(env_key, default=default) or default).strip()


def _company_or_none(
    *,
    key: str,
    entity: str,
    realm_env: str,
    token_env: str,
) -> QuickbooksCompany | None:
    realm_id = (get_config_value(realm_env) or "").strip()
    refresh_token = (get_config_value(token_env) or "").strip()
    if not realm_id and not refresh_token:
        return None
    if not realm_id or not refresh_token:
        missing = realm_env if not realm_id else token_env
        raise RuntimeError(
            f"Compañía QuickBooks {entity!r} incompleta: falta {missing}."
        )
    return QuickbooksCompany(
        key=key,
        entity=entity,
        realm_id=realm_id,
        refresh_token=refresh_token,
        env_refresh_token=refresh_token,
    )


def load_quickbooks_settings() -> QuickbooksSettings:
    """Carga credenciales QBO. No se evalúa al importar el API."""
    environment = _optional("QB_ENVIRONMENT", _DEFAULT_ENVIRONMENT).lower()
    if environment not in {"production", "sandbox"}:
        raise RuntimeError(
            "QB_ENVIRONMENT debe ser 'production' o 'sandbox'."
        )
    api_base = _SANDBOX_API_BASE if environment == "sandbox" else _PRODUCTION_API_BASE

    companies = tuple(
        company
        for company in (
            _company_or_none(
                key=COMPANY_BLUE_JAY,
                entity=ENTITY_BLUE_JAY,
                realm_env="QB_BLUE_JAY_REALM_ID",
                token_env="QB_BLUE_JAY_REFRESH_TOKEN",
            ),
            _company_or_none(
                key=COMPANY_QUICK_LOGISTICS,
                entity=ENTITY_QUICK_LOGISTICS,
                realm_env="QB_QUICK_LOGISTICS_REALM_ID",
                token_env="QB_QUICK_LOGISTICS_REFRESH_TOKEN",
            ),
        )
        if company is not None
    )
    if not companies:
        raise RuntimeError(
            "Configura al menos una compañía QBO: "
            "QB_BLUE_JAY_REALM_ID + QB_BLUE_JAY_REFRESH_TOKEN y/o "
            "QB_QUICK_LOGISTICS_REALM_ID + QB_QUICK_LOGISTICS_REFRESH_TOKEN."
        )

    return QuickbooksSettings(
        client_id=_required("QB_CLIENT_ID"),
        client_secret=_required("QB_CLIENT_SECRET"),
        environment=environment,
        api_base_url=api_base,
        token_url=_TOKEN_URL,
        minor_version=_optional("QB_MINOR_VERSION", _DEFAULT_MINOR_VERSION),
        accounting_method=_optional(
            "QB_ACCOUNTING_METHOD", _DEFAULT_ACCOUNTING_METHOD
        ),
        companies=companies,
    )


def resolve_companies(
    settings: QuickbooksSettings,
    company_key: str | None = None,
) -> tuple[QuickbooksCompany, ...]:
    if not company_key:
        return settings.companies
    key = company_key.strip().lower()
    matched = tuple(c for c in settings.companies if c.key == key)
    if not matched:
        available = ", ".join(c.key for c in settings.companies) or "(ninguna)"
        raise RuntimeError(
            f"Compañía QBO desconocida o no configurada: {company_key!r}. "
            f"Disponibles: {available}."
        )
    return matched
