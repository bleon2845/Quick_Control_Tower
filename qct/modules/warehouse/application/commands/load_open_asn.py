"""Sustituye la extracción abierta de los clientes que respondieron."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from qct.modules.warehouse.application.dto import OpenAsnFetch, OpenAsnLoadResult
from qct.modules.warehouse.application.ports import OpenAsnRepository
from qct.modules.warehouse.domain.open_asn import is_open_status
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class LoadOpenAsn:
    fetches: tuple[OpenAsnFetch, ...]
    extracted_at: datetime


class LoadOpenAsnHandler:
    def __init__(self, uow: UnitOfWork, repository: OpenAsnRepository) -> None:
        self._uow = uow
        self._repository = repository

    def __call__(self, command: LoadOpenAsn) -> OpenAsnLoadResult:
        cleaned: list[OpenAsnFetch] = []
        dropped = 0
        for fetch in command.fetches:
            kept = tuple(
                line
                for line in fetch.lines
                if line.client_id == fetch.client_id and is_open_status(line.status_name)
            )
            dropped += len(fetch.lines) - len(kept)
            cleaned.append(OpenAsnFetch(fetch.client_id, kept, fetch.complete))
        if not cleaned:
            return OpenAsnLoadResult(clients=0, lines=0, dropped_closed=dropped)
        with self._uow:
            stored = self._repository.save(tuple(cleaned), command.extracted_at)
        return OpenAsnLoadResult(clients=len(cleaned), lines=stored, dropped_closed=dropped)
