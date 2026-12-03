"""Errores al persistir payloads en esquemas raw (sin DDL)."""

from __future__ import annotations


class RawStoreError(RuntimeError):
    """Falló el guardado en ``raw.*``. Aborta la corrida ETL (no se ignora)."""
