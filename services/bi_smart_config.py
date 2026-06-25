"""Configuración de conexión a BI Smart (fuente de servicios)."""

from __future__ import annotations

from sqlalchemy.engine import URL, make_url

from services.secrets_env import get_config_value, get_database_url, require_config


def _build_url_from_parts() -> str | None:
    host = get_config_value("BI_SMART_DB_HOST")
    if not host:
        return None
    username = get_config_value("BI_SMART_DB_USER")
    password = get_config_value("BI_SMART_DB_PASSWORD")
    database = get_config_value("BI_SMART_DB_NAME", default="bi_smart")
    port_raw = get_config_value("BI_SMART_DB_PORT")
    port = int(port_raw) if port_raw else None
    return str(
        URL.create(
            drivername="postgresql+psycopg2",
            username=username or None,
            password=password or None,
            host=host,
            port=port,
            database=database or "bi_smart",
        )
    )


def get_bi_smart_database_url() -> str | None:
    """
    URL de BI Smart.

    Prioridad:
    1) BI_SMART_DATABASE_URL explícita
    2) Partes BI_SMART_DB_* (HOST/PORT/USER/PASSWORD/NAME)
    3) DATABASE_URL con el nombre de base reemplazado por ``bi_smart``
    """
    explicit = get_config_value("BI_SMART_DATABASE_URL")
    if explicit:
        return explicit

    by_parts = _build_url_from_parts()
    if by_parts:
        return by_parts

    main_url = get_database_url()
    if not main_url:
        return None

    parsed = make_url(main_url)
    return str(parsed.set(database="bi_smart"))

def require_bi_smart_database_url() -> str:
    url = get_bi_smart_database_url()
    if not url:
        require_config("DATABASE_URL")
        raise RuntimeError(
            "No se pudo resolver la URL de BI Smart. Configure BI_SMART_DATABASE_URL "
            "o BI_SMART_DB_HOST/USER/PASSWORD/NAME/PORT, o DATABASE_URL."
        )
    return url
