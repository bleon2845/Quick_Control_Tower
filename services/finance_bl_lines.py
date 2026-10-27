"""Líneas de negocio (BL) del resumen financiero — nombres canónicos sin prefijo INGRESO."""

from __future__ import annotations

BL_TRANSFER = "TRANSFER"
BL_DEDICATED = "DEDICATED"
BL_DRAYAGE = "DRAYAGE"
BL_LTL = "LTL"
BL_FTL = "FTL"
BL_WH_QUICK = "WH QUICK"

# Transport Mode filter + Quotes cards: Primus LTL/FTL + QuickApp Dedicated/Transfer/Drayage.
TRANSPORT_QUOTE_LINES: tuple[str, ...] = (
    BL_LTL,
    BL_FTL,
    BL_DEDICATED,
    BL_TRANSFER,
    BL_DRAYAGE,
)

INCOME_ROWS: tuple[str, ...] = (
    BL_TRANSFER,
    BL_DEDICATED,
    BL_DRAYAGE,
    BL_LTL,
    BL_FTL,
    BL_WH_QUICK,
)

# Valores históricos en BD, plantillas y archivos cargados antes del cambio de nomenclatura.
LEGACY_BL_TO_CANONICAL: dict[str, str] = {
    "INGRESO TRANSFER": BL_TRANSFER,
    "INGRESO DEDICATED": BL_DEDICATED,
    "INGRESO DRAYAGE": BL_DRAYAGE,
    "INGRESO INTERSTATE LTL": BL_LTL,
    "INGRESO INTERSTATE FTL": BL_FTL,
    "INGRESO BODEGA QUICK": BL_WH_QUICK,
}


from services.finance_business_line import (
    BUSINESS_LINE_DEDICATED,
    BUSINESS_LINE_DRAYAGE,
    BUSINESS_LINE_FTL,
    BUSINESS_LINE_LTL,
    BUSINESS_LINE_TRANSFER,
    BUSINESS_LINE_WAREHOUSE_QUICK,
)

_DISPLAY_BL_TO_CANONICAL: dict[str, str] = {
    BUSINESS_LINE_TRANSFER: BL_TRANSFER,
    BUSINESS_LINE_DEDICATED: BL_DEDICATED,
    BUSINESS_LINE_DRAYAGE: BL_DRAYAGE,
    BUSINESS_LINE_LTL: BL_LTL,
    BUSINESS_LINE_FTL: BL_FTL,
    BUSINESS_LINE_WAREHOUSE_QUICK: BL_WH_QUICK,
}


def normalize_bl_name(bl: str | None) -> str:
    """Devuelve el nombre canónico de BL; si ya es canónico, lo deja igual."""
    key = str(bl or "").strip()
    if not key:
        return key
    return LEGACY_BL_TO_CANONICAL.get(key, key)


def canonical_bl_name(bl: str | None) -> str:
    """Mapea nombres legacy, canónicos y de QuickBooks a la BL de ingreso."""
    key = str(bl or "").strip()
    if not key:
        return key
    if key in INCOME_ROWS:
        return key
    legacy = LEGACY_BL_TO_CANONICAL.get(key)
    if legacy:
        return legacy
    if key in _DISPLAY_BL_TO_CANONICAL:
        return _DISPLAY_BL_TO_CANONICAL[key]
    upper_key = key.upper()
    for display, canonical in _DISPLAY_BL_TO_CANONICAL.items():
        if display.upper() == upper_key or canonical.upper() == upper_key:
            return canonical
    return normalize_bl_name(key)


def migrate_legacy_bl_in_database(*, eng=None) -> int:
    """Actualiza filas ``budget`` y ``quickbooks_analytics`` con nombres antiguos."""
    from sqlalchemy import text

    from services.database import engine

    db = eng or engine
    updated = 0
    with db.begin() as conn:
        for legacy, canonical in LEGACY_BL_TO_CANONICAL.items():
            for table in ("budget", "quickbooks_analytics"):
                result = conn.execute(
                    text(
                        f"""
                        UPDATE {table}
                        SET bl = :canonical
                        WHERE bl = :legacy
                        """
                    ),
                    {"legacy": legacy, "canonical": canonical},
                )
                updated += int(result.rowcount or 0)
    return updated
