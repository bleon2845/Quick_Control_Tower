"""Ejecuta la extracción de ASN abiertos.

No agenda trabajo. El scheduler solo debe encolar este módulo.
"""

from __future__ import annotations

import os
import sys


def main() -> int:
    os.environ.setdefault("QCT_PROCESS", "worker-etl")
    from qct.modules.warehouse.api import load_open_asn_extract
    from qct.modules.warehouse.domain.open_asn import OpenAsnError

    try:
        result = load_open_asn_extract()
    except OpenAsnError as error:
        print(str(error), file=sys.stderr)
        return 1
    load = result.load
    print(
        "ASN abiertos: "
        f"{load.lines} líneas de {load.clients} clientes. "
        f"Descartadas por estado: {load.dropped_closed}. "
        f"Clientes sin respuesta: {len(result.failed_clients)}."
    )
    return 1 if result.failed_clients else 0


if __name__ == "__main__":
    raise SystemExit(main())
