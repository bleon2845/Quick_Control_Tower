"""Puerta pública del módulo warehouse."""

from __future__ import annotations

from qct.modules.warehouse.application.dto import OpenAsnExtractResult
from qct.modules.warehouse.interface.jobs import run_open_asn_extract
from qct.modules.warehouse.wiring import load_open_asn_handler, open_asn_gateway


def load_open_asn_extract() -> OpenAsnExtractResult:
    """Extrae los ASN abiertos y los guarda. La HTTP queda fuera de la transacción."""
    return run_open_asn_extract(open_asn_gateway(), load_open_asn_handler())
