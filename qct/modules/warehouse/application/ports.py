"""Puertos del módulo warehouse para ASN abiertos."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, Sequence

from qct.modules.warehouse.application.dto import OpenAsnFetch, OpenAsnLineView, ReceivingSourceLine


class OpenAsnRepository(Protocol):
    def save(self, fetches: Sequence[OpenAsnFetch], extracted_at: datetime) -> int: ...


class OpenAsnReadModel(Protocol):
    def list_lines(self, client_id: int | None, limit: int) -> Sequence[OpenAsnLineView]: ...


class ReceivingReadModel(Protocol):
    def list_receiving_lines(self, client_id: int | None, limit: int) -> Sequence[ReceivingSourceLine]: ...


class OpenAsnSource(Protocol):
    def client_ids(self) -> Sequence[int]: ...

    def fetch(self, client_id: int) -> OpenAsnFetch: ...
