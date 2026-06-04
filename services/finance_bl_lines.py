"""Líneas de negocio (BL) del resumen financiero — nombres canónicos sin prefijo INGRESO."""

from __future__ import annotations

BL_TRANSFER = "TRANSFER"
BL_DEDICATED = "DEDICATED"
BL_DRAYAGE = "DRAYAGE"
BL_LTL = "LTL"
BL_FTL = "FTL"
BL_WH_QUICK = "WH QUICK"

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


def normalize_bl_name(bl: str | None) -> str:
    """Devuelve el nombre canónico de BL; si ya es canónico, lo deja igual."""
    key = str(bl or "").strip()
    if not key:
        return key
    return LEGACY_BL_TO_CANONICAL.get(key, key)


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
