"""
Planificador en proceso para ejecutar los ETL de Bigin de forma periódica.

Requisitos previos:
  - Mismo entorno que el resto del proyecto (venv) con dependencias instaladas.
  - pip install -r requirements-etl.txt   (APScheduler)
  - Variables de entorno o .env en la raíz del repo: DATABASE_URL, credenciales Bigin
    (ver .streamlit/secrets.toml.example). Sin Streamlit, priorizar variables de entorno.

Ejecución desde la raíz del repositorio:
  python -m services.etl.scheduler.scheduler

Horario por defecto (cron, hora local del servidor):
  - sync_mintsoft_clients: 00:00 (diario)
  - sync_mintsoft_asn: minutos 0, 30 (cada 30 min)
  - sync_mintsoft_orders: cada 15 min (:00,:15,:30,:45)
  - sync_bigin_deals: minutos 0, 15, 30, 45
  - sync_bigin_activities: minutos 5, 20, 35, 50 (misma cadencia, desfasado)
  - sync_mintsoft_product_cartons: domingos 02:00
Cada job llama a ``run_sync`` con su bootstrap DDL (Bigin: scripts 001–008;
Mintsoft clientes: 009; ASN: 012; log ETL: 011) y luego extract/load.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Raíz del repo (…/Quick_Control_Tower)
_PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Cargar .env antes de importar módulos que leen DATABASE_URL al importar.
try:
    from dotenv import load_dotenv

    load_dotenv(_PROJECT_ROOT / ".env")
except ImportError:
    pass

from apscheduler.schedulers.blocking import BlockingScheduler

from services.etl.sync_bigin_activities import run_sync as sync_activities
from services.etl.sync_bigin_deals import run_sync as sync_deals
from services.etl.sync_mintsoft_asn import run_sync as sync_mintsoft_asn
from services.etl.sync_mintsoft_clients import run_sync as sync_mintsoft_clients
from services.etl.sync_mintsoft_orders import run_sync as sync_mintsoft_orders
from services.etl.sync_mintsoft_product_cartons import run_sync as sync_mintsoft_product_cartons
from services.etl.sync_easypost_weekly_rates import run_sync as sync_easypost_weekly_rates
from services.etl.sync_services_report_all import run_sync as sync_services_report_all
from services.etl.sync_quotations_quickapp import run_sync as sync_quotations_quickapp


def _setup_logging() -> logging.Logger:
    log_dir = _PROJECT_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "scheduler.log"

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for h in root.handlers[:]:
        root.removeHandler(h)

    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(name)s - %(message)s")
    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=5_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(fmt)
    root.addHandler(file_handler)
    root.addHandler(stream_handler)

    return logging.getLogger("qct.scheduler")


def _run_deals_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_bigin_deals")
    try:
        sync_deals(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_bigin_deals")
    except Exception:
        logger.exception("Job fallido: sync_bigin_deals")


def _run_activities_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_bigin_activities")
    try:
        sync_activities(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_bigin_activities")
    except Exception:
        logger.exception("Job fallido: sync_bigin_activities")


def _run_mintsoft_clients_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_mintsoft_clients")
    try:
        sync_mintsoft_clients(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_mintsoft_clients")
    except Exception:
        logger.exception("Job fallido: sync_mintsoft_clients")


def _run_mintsoft_asn_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_mintsoft_asn")
    try:
        sync_mintsoft_asn(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_mintsoft_asn")
    except Exception:
        logger.exception("Job fallido: sync_mintsoft_asn")


def _run_mintsoft_product_cartons_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_mintsoft_product_cartons")
    try:
        sync_mintsoft_product_cartons(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_mintsoft_product_cartons")
    except Exception:
        logger.exception("Job fallido: sync_mintsoft_product_cartons")


def _run_easypost_weekly_rates_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_easypost_weekly_rates")
    try:
        sync_easypost_weekly_rates(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_easypost_weekly_rates")
    except Exception:
        logger.exception("Job fallido: sync_easypost_weekly_rates")


def _run_mintsoft_orders_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_mintsoft_orders")
    try:
        sync_mintsoft_orders(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_mintsoft_orders")
    except Exception:
        logger.exception("Job fallido: sync_mintsoft_orders")


def _run_services_report_all_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_services_report_all")
    try:
        sync_services_report_all(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_services_report_all")
    except Exception:
        logger.exception("Job fallido: sync_services_report_all")


def _run_quotations_quickapp_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_quotations_quickapp")
    try:
        from datetime import date

        today = date.today()
        sync_quotations_quickapp(
            year=today.year,
            month=today.month,
            triggered_by="scheduler",
        )
        logger.info("Job finalizado OK: sync_quotations_quickapp")
    except Exception:
        logger.exception("Job fallido: sync_quotations_quickapp")


def main() -> None:
    logger = _setup_logging()

    scheduler = BlockingScheduler()

    scheduler.add_job(
        lambda: _run_mintsoft_clients_job(logger),
        trigger="cron",
        hour=0,
        minute=0,
        id="mintsoft_sync_clients",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_mintsoft_asn_job(logger),
        trigger="cron",
        minute="0,30",
        id="mintsoft_sync_asn",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_mintsoft_orders_job(logger),
        trigger="cron",
        minute="0,15,30,45",
        id="mintsoft_sync_orders",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_services_report_all_job(logger),
        trigger="cron",
        hour=5,
        minute=0,
        id="bi_smart_services_report_all",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_quotations_quickapp_job(logger),
        trigger="cron",
        hour=5,
        minute=5,
        id="quotes_quickapp",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )

    # Cada 15 minutos (hora local del proceso); actividades 5 min después de cada ventana de deals.
    scheduler.add_job(
        lambda: _run_mintsoft_product_cartons_job(logger),
        trigger="cron",
        day_of_week="sun",
        hour=2,
        minute=0,
        id="mintsoft_sync_product_cartons",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_easypost_weekly_rates_job(logger),
        trigger="cron",
        day_of_week="sun",
        hour=0,
        minute=0,
        id="easypost_weekly_rates",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_deals_job(logger),
        trigger="cron",
        minute="0,15,30,45",
        id="bigin_sync_deals",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_activities_job(logger),
        trigger="cron",
        minute="5,20,35,50",
        id="bigin_sync_activities",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )

    logger.info(
        "Scheduler iniciado: mintsoft clients 00:00; ASN :00,:30; orders cada 15 min; "
        "bi_smart services 05:00; quotes_quickapp 05:05; "
        "mintsoft product cartons dom 02:00; "
        "easypost rates dom 00:00; deals :00,:15,:30,:45; activities :05,:20,:35,:50 "
        "(Ctrl+C). Logs en %s",
        _PROJECT_ROOT / "logs" / "scheduler.log",
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler detenido.")


if __name__ == "__main__":
    main()
