"""Transacción por caso de uso."""

from __future__ import annotations

from sqlalchemy.engine import Connection, Engine

from qct.core.db.engine import get_engine
from qct.core.errors import UnitOfWorkError


class SqlUnitOfWork:
    """Abre una transacción, confirma al salir y revierte si hubo error."""

    def __init__(self, engine: Engine | None = None) -> None:
        self._engine = engine
        self._connection: Connection | None = None
        self._transaction = None

    def __enter__(self) -> SqlUnitOfWork:
        if self._connection is not None:
            self._abort_open_connection()
            raise UnitOfWorkError("La unidad de trabajo ya está abierta.")
        engine = self._engine if self._engine is not None else get_engine()
        connection = engine.connect()
        try:
            self._transaction = connection.begin()
        except Exception:
            connection.close()
            raise
        self._connection = connection
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if self._connection is None:
            return None
        try:
            if self._transaction is not None:
                if exc_type is None:
                    self._transaction.commit()
                else:
                    self._transaction.rollback()
        finally:
            self._release()
        return None

    @property
    def connection(self) -> Connection:
        if self._connection is None:
            raise UnitOfWorkError("No hay una transacción abierta.")
        return self._connection

    def publish(self, event: object) -> None:
        """El Outbox todavía no existe: no se guarda ni se envía el evento."""
        raise UnitOfWorkError("No hay Outbox. publish() no envía el evento.")

    def _abort_open_connection(self) -> None:
        try:
            if self._transaction is not None:
                self._transaction.rollback()
        finally:
            self._release()

    def _release(self) -> None:
        connection = self._connection
        self._connection = None
        self._transaction = None
        if connection is not None:
            connection.close()
