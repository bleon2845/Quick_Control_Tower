"""Une puertos e implementaciones."""

from __future__ import annotations

from qct.modules.quotes.application.commands.submit_client_quote_request import SubmitClientQuoteRequestHandler
from qct.modules.quotes.infrastructure.gateways.legacy_freight_quotes import LegacyFreightQuoteRequests


def client_quote_request_handler() -> SubmitClientQuoteRequestHandler:
    return SubmitClientQuoteRequestHandler(LegacyFreightQuoteRequests())
