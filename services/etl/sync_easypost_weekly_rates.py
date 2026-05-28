"""
Cotización semanal de la base maestra EasyPost (domingos 00:00 vía scheduler).

Ejecución manual:
  python -m services.etl.sync_easypost_weekly_rates
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv

    load_dotenv(_PROJECT_ROOT / ".env")
except ImportError:
    pass

from services.database import engine
from services.easypost_rates_service import run_weekly_master_quotes
from services.etl.schema_bootstrap import ensure_easypost_schema
from services.etl.sync_run_log import PIPELINE_EASYPOST_WEEKLY_RATES, register_etl_sync

logger = logging.getLogger(__name__)

DEFAULT_CARRIER = "FedEx"


def run_sync(*, triggered_by: str = "manual", carrier_filter: str = DEFAULT_CARRIER) -> dict:
    ensure_easypost_schema(engine)
    try:
        result = run_weekly_master_quotes(carrier_filter=carrier_filter, eng=engine)
        register_etl_sync(
            PIPELINE_EASYPOST_WEEKLY_RATES,
            status="success",
            rows_upserted=result["quote_row_count"],
            triggered_by=triggered_by,
            eng=engine,
        )
        return result
    except Exception as exc:
        register_etl_sync(
            PIPELINE_EASYPOST_WEEKLY_RATES,
            status="error",
            rows_upserted=0,
            error_message=str(exc),
            triggered_by=triggered_by,
            eng=engine,
        )
        raise


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
        stream=sys.stdout,
    )
    result = run_sync(triggered_by="cli")
    logger.info("OK: %s", result)


if __name__ == "__main__":
    main()
