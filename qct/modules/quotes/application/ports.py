"""Lo que el caso de uso necesita para guardar una solicitud de cliente."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from qct.modules.quotes.application.commands.submit_client_quote_request import SubmitClientQuoteRequest


class ClientQuoteRequests(Protocol):
    def add(
        self,
        command: SubmitClientQuoteRequest,
        *,
        source_ip: str | None,
        now: datetime,
    ) -> str: ...
