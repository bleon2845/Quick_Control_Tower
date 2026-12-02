"""Comprueba que existan relaciones en PostgreSQL. No crea ni altera nada."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import text
from sqlalchemy.engine import Engine

_verified: set[str] = set()


class SchemaMissingError(RuntimeError):
    """Falta una tabla, vista u otro objeto que las migraciones deberían haber creado."""


def reset_schema_guard_cache() -> None:
    """Vacía la caché de proceso. Las pruebas la llaman al limpiar la base."""
    _verified.clear()


def require_relations(engine: Engine, relations: Sequence[str]) -> None:
    """Exige que cada relación exista (``to_regclass``). Cachea aciertos en memoria.

    ``relations`` usa nombres calificados (``public.mintsoft_asn_list``) o
    sin esquema (se asume ``public``).
    """
    needed = [_normalize_relation(name) for name in relations]
    pending = [name for name in needed if name not in _verified]
    if not pending:
        return

    with engine.connect() as connection:
        for name in pending:
            found = connection.execute(
                text("SELECT to_regclass(:name)"),
                {"name": name},
            ).scalar()
            if found is None:
                raise SchemaMissingError(
                    f"Falta {name}. Aplica las migraciones con scripts/migrate.py --apply."
                )
            _verified.add(name)


def _normalize_relation(name: str) -> str:
    raw = name.strip()
    if not raw:
        raise ValueError("require_relations: nombre de relación vacío")
    if "." in raw:
        schema, object_name = raw.split(".", 1)
        return f"{schema.strip()}.{object_name.strip()}"
    return f"public.{raw}"
