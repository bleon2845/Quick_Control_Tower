"""Consulta las líneas abiertas que ya están en el módulo."""

from __future__ import annotations

from dataclasses import dataclass

from qct.modules.warehouse.application.dto import OpenAsnLineView
from qct.modules.warehouse.application.ports import OpenAsnReadModel
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class ListOpenAsn:
    client_id: int | None
    limit: int


class ListOpenAsnHandler:
    def __init__(self, uow: UnitOfWork, read_model: OpenAsnReadModel) -> None:
        self._uow = uow
        self._read_model = read_model

    def __call__(self, query: ListOpenAsn) -> tuple[OpenAsnLineView, ...]:
        limit = min(max(query.limit, 1), 2000)
        with self._uow:
            return tuple(self._read_model.list_lines(query.client_id, limit))
