"""Errores base de la plataforma."""

from __future__ import annotations


class QctError(Exception):
    """Error base de Quick Control Tower."""


class ConfigurationError(QctError):
    """La configuración falta o no es válida."""


class UnitOfWorkError(QctError):
    """La unidad de trabajo no está abierta o no pudo cerrarse."""
