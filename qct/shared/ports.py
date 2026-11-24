"""Contratos neutros. Este módulo no importa SQLAlchemy."""

from __future__ import annotations

from typing import Protocol


class UnitOfWork(Protocol):
    def __enter__(self) -> UnitOfWork: ...

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None: ...

    def publish(self, event: object) -> None: ...
