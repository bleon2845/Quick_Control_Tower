"""
Planificador en proceso para ejecutar los ETL de forma periódica.

Requisitos previos:
  - Mismo entorno que el resto del proyecto (venv) con dependencias instaladas.
  - pip install -r requirements-etl.txt   (APScheduler)
  - Variables de entorno o `.env` en la raíz del repo: DATABASE_URL, credenciales Bigin.

Ejecución desde la raíz del repositorio:
    python -m services.etl.scheduler.scheduler

Horario por defecto (cron, hora local del servidor):
  - sync_mintsoft_clients: 00:00 (diario)
  - sync_primus_finance_daily: 06:00 (diario) — extract historial + shipments/Brokerage + Finances mes
  - sync_mintsoft_asn: 07:30, 12:30, 15:30, 19:30
  - sync_mintsoft_orders: cada hora en punto (:00) entre 05:00 y 21:00
    → sync_mintsoft_orders_new: inmediatamente después, solo si sync_mintsoft_orders terminó OK
  - sync_services_report_all: 22:00 (diario)
    → sync_quickapp_quotes: inmediatamente después, solo si sync_services_report_all terminó OK
  - sync_easypost_weekly_rates: domingos 00:00
  - sync_bigin_deals / sync_bigin_activities: PAUSADOS (pendiente definir cambios)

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
from services.etl.sync_mintsoft_orders_new import run_sync as sync_mintsoft_orders_new
from services.etl.sync_easypost_weekly_rates import run_sync as sync_easypost_weekly_rates
from services.etl.sync_primus_finance_daily import run_sync as sync_primus_finance_daily
from services.etl.sync_services_report_all import run_sync as sync_services_report_all
from services.etl.sync_quickapp_quotes import run_sync as sync_quickapp_quotes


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


def _run_primus_finance_daily_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_primus_finance_daily")
    try:
        sync_primus_finance_daily(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_primus_finance_daily")
    except Exception:
        logger.exception("Job fallido: sync_primus_finance_daily")


def _run_easypost_weekly_rates_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_easypost_weekly_rates")
    try:
        sync_easypost_weekly_rates(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_easypost_weekly_rates")
    except Exception:
        logger.exception("Job fallido: sync_easypost_weekly_rates")


def _run_mintsoft_orders_new_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job dependiente: sync_mintsoft_orders_new")
    try:
        sync_mintsoft_orders_new(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_mintsoft_orders_new")
    except Exception:
        logger.exception("Job fallido: sync_mintsoft_orders_new")


def _run_mintsoft_orders_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_mintsoft_orders")
    try:
        sync_mintsoft_orders(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_mintsoft_orders")
    except Exception:
        logger.exception("Job fallido: sync_mintsoft_orders")
        logger.warning(
            "sync_mintsoft_orders_new NO se ejecuta: depende de sync_mintsoft_orders (falló)."
        )
        return

    _run_mintsoft_orders_new_job(logger)


def _run_quickapp_quotes_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_quickapp_quotes")
    try:
        from datetime import date

        today = date.today()
        sync_quickapp_quotes(
            year=today.year,
            month=today.month,
            triggered_by="scheduler",
        )
        logger.info("Job finalizado OK: sync_quickapp_quotes")
    except Exception:
        logger.exception("Job fallido: sync_quickapp_quotes")


def _run_services_report_all_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_services_report_all")
    try:
        sync_services_report_all(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_services_report_all")
    except Exception:
        logger.exception("Job fallido: sync_services_report_all")
        logger.warning(
            "sync_quickapp_quotes NO se ejecuta: depende de sync_services_report_all (falló)."
        )
        return

    _run_quickapp_quotes_job(logger)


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
        hour="7,12,15,19",
        minute=30,
        id="mintsoft_sync_asn",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    # Cada hora en punto entre 05:00 y 21:00 (hora local del servidor).
    scheduler.add_job(
        lambda: _run_mintsoft_orders_job(logger),
        trigger="cron",
        hour="5-21",
        minute=0,
        id="mintsoft_sync_orders",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    # 22:00 → services_report_all; al terminar OK → quickapp_quotes.
    scheduler.add_job(
        lambda: _run_services_report_all_job(logger),
        trigger="cron",
        hour=22,
        minute=0,
        id="bi_smart_services_report_all",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_primus_finance_daily_job(logger),
        trigger="cron",
        hour=6,
        minute=0,
        id="primus_finance_daily",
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

    # Bigin deals/activities: pausados mientras se definen cambios.
    # scheduler.add_job(
    #     lambda: _run_deals_job(logger),
    #     trigger="cron",
    #     minute="0,15,30,45",
    #     id="bigin_sync_deals",
    #     max_instances=1,
    #     coalesce=True,
    #     replace_existing=True,
    # )
    # scheduler.add_job(
    #     lambda: _run_activities_job(logger),
    #     trigger="cron",
    #     minute="5,20,35,50",
    #     id="bigin_sync_activities",
    #     max_instances=1,
    #     coalesce=True,
    #     replace_existing=True,
    # )

    logger.info(
        "Scheduler iniciado: mintsoft clients 00:00; "
        "ASN 07:30,12:30,15:30,19:30; "
        "orders cada hora :00 entre 05:00–21:00 (→ orders_new si OK); "
        "primus finance daily 06:00 (extract→shipments→finances mes); "
        "bi_smart services 22:00 (→ quickapp_quotes si OK); "
        "easypost rates dom 00:00; "
        "bigin deals/activities PAUSADOS "
        "(Ctrl+C). Logs en %s",
        _PROJECT_ROOT / "logs" / "scheduler.log",
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler detenido.")


if __name__ == "__main__":
    main()
