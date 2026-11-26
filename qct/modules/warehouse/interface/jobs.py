"""Extrae los ASN abiertos y, después, abre la transacción para guardarlos."""

from __future__ import annotations

from datetime import datetime, timezone

from qct.modules.warehouse.application.commands.load_open_asn import LoadOpenAsn, LoadOpenAsnHandler
from qct.modules.warehouse.application.dto import OpenAsnExtractResult, OpenAsnFetch, OpenAsnLoadResult
from qct.modules.warehouse.application.ports import OpenAsnSource
from qct.modules.warehouse.domain.open_asn import OpenAsnError


def run_open_asn_extract(source: OpenAsnSource, handler: LoadOpenAsnHandler) -> OpenAsnExtractResult:
    client_ids = list(source.client_ids())
    fetches: list[OpenAsnFetch] = []
    failed: list[int] = []
    for client_id in client_ids:
        try:
            fetches.append(source.fetch(client_id))
        except OpenAsnError:
            failed.append(client_id)
    if not fetches:
        if failed:
            raise OpenAsnError("Mintsoft no respondió para ningún cliente.")
        return OpenAsnExtractResult(
            load=OpenAsnLoadResult(clients=0, lines=0, dropped_closed=0),
            failed_clients=(),
        )
    load = handler(
        LoadOpenAsn(
            fetches=tuple(fetches),
            extracted_at=datetime.now(timezone.utc),
        )
    )
    return OpenAsnExtractResult(load=load, failed_clients=tuple(failed))
