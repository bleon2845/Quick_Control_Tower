"""
Planificador en proceso para ejecutar los ETL de forma periódica.

Requisitos previos:
  - Mismo entorno que el resto del proyecto (venv) con dependencias instaladas.
  - pip install -r requirements-etl.txt   (APScheduler)
  - Variables de entorno o `.env` en la raíz del repo: DATABASE_URL, credenciales Bigin.

Ejecución desde la raíz del repositorio:
    python -m services.etl.scheduler.scheduler

Horario por defecto (cron, hora local del servidor = UTC; negocio Colombia = UTC−5):
  - sync_mintsoft_clients: lunes 03:00 UTC = domingo 22:00 Colombia
  - sync_primus_finance_daily: 06:15 UTC (diario) = 01:15 Colombia
  - sync_quickbooks_qbo: 06:00 UTC (diario) = 01:00 Colombia
  - sync_mintsoft_asn: 12:30, 17:30, 22:30 UTC = 07:30, 12:30, 17:30 Colombia
  - sync_mintsoft_orders: cada hora :00 entre 11:00 y 23:00 UTC = 06:00–18:00 Colombia
    → sync_mintsoft_orders_new: subprocess inmediato si orders OK; follow-up :15 si no cerró
    → sync_outbound_dashboard_snapshots: subprocess propio :05 UTC (11:05–23:05)
      tras el primer orders OK del día Colombia (omite si ya hay success o si pisa ASN/:00)
    → send_warehouse_hourly_email: :20 y :45 UTC (11–23), lunes a viernes,
      un correo por corte nuevo, solo con QCT_WAREHOUSE_EMAIL_ENABLED=true
  - sync_services_report_all: 01:00 UTC = 20:00 Colombia del día anterior
  - sync_quickapp_quotes: 06:20 UTC (diario) = 01:20 Colombia (después de Primus; no encadenado a BI Smart)
  - sync_primus_quotes: 06:22 UTC (diario) = 01:22 Colombia (Transport Quotes LTL/FTL)
  - sync_warehouse_storage: 06:25 UTC (diario) = 01:25 Colombia (después de QBO/Primus/QuickApp)
  - sync_bigin_deals: 06:30, 10:00, 18:30, 23:30 UTC
    = 01:30, 05:00, 13:30, 18:30 Colombia
    (no comparte :00 con mintsoft_orders 11:00–23:00 UTC)
  - sync_bigin_activities: +5 min respecto a deals
    = 06:35, 10:05, 18:35, 23:35 UTC
    = 01:35, 05:05, 13:35, 18:35 Colombia
  - sync_finance_dashboard_snapshots: 10:20 UTC (diario) = 05:20 Colombia
    (tras Bigin 10:00/10:05; antes de orders 11:00; corre aunque algún ETL haya fallado)
  - sync_easypost_weekly_rates: PAUSADO
  - automation import_documents (Outlook → ASN → BL): cada 30 min a :10 y :40,
    solo con QCT_IMPORT_DOCUMENTS_ENABLED=true

Cada job llama a ``run_sync`` con su bootstrap DDL (Bigin: scripts 001–008;
Mintsoft clientes: 009; ASN: 012; log ETL: 011) y luego extract/load.
"""

from __future__ import annotations

import gc
import logging
import os
import subprocess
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

from services.etl.sync_mintsoft_clients import run_sync as sync_mintsoft_clients
from services.etl.sync_mintsoft_orders import run_sync as sync_mintsoft_orders
from services.etl.sync_easypost_weekly_rates import run_sync as sync_easypost_weekly_rates
from services.etl.sync_primus_finance_daily import run_sync as sync_primus_finance_daily
from services.etl.sync_services_report_all import run_sync as sync_services_report_all
from services.etl.sync_quickapp_quotes import run_sync as sync_quickapp_quotes
from services.etl.sync_quickbooks_qbo import run_sync as sync_quickbooks_qbo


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


_ORDERS_NEW_SUBPROCESS_TIMEOUT_S = 15 * 60
_ASN_SUBPROCESS_TIMEOUT_S = 15 * 60
_BIGIN_SUBPROCESS_TIMEOUT_S = 12 * 60
_WAREHOUSE_STORAGE_SUBPROCESS_TIMEOUT_S = 15 * 60
_PRIMUS_QUOTES_SUBPROCESS_TIMEOUT_S = 12 * 60
_FINANCE_DASHBOARD_SNAPSHOTS_TIMEOUT_S = 30 * 60
_OUTBOUND_DASHBOARD_SNAPSHOTS_TIMEOUT_S = 12 * 60
_IMPORT_DOCUMENTS_TIMEOUT_S = 20 * 60
_WAREHOUSE_HOURLY_EMAIL_TIMEOUT_S = 5 * 60


def _run_etl_subprocess(
    logger: logging.Logger,
    *,
    job_name: str,
    module: str,
    pipeline: str,
    timeout_s: int,
) -> None:
    """Hijo con timeout: un hang HTTP no deja el job preso (`max_instances=1`)."""
    from services.etl.sync_run_log import record_unfinished_etl_failure

    logger.info("Iniciando job: %s (subprocess)", job_name)
    env = {**os.environ, "ETL_TRIGGERED_BY": "scheduler"}
    try:
        completed = subprocess.run(
            [sys.executable, "-m", module],
            cwd=str(_PROJECT_ROOT),
            env=env,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        logger.error("Job fallido: %s timeout after %ss", job_name, timeout_s)
        record_unfinished_etl_failure(
            pipeline,
            error_message=f"Interrupted: subprocess timeout after {timeout_s}s",
            triggered_by="scheduler",
        )
        return
    except Exception:
        logger.exception("Job fallido: %s (no se pudo lanzar)", job_name)
        record_unfinished_etl_failure(
            pipeline,
            error_message="Interrupted: scheduler could not start subprocess",
            triggered_by="scheduler",
        )
        return

    if completed.returncode != 0:
        logger.error("Job fallido: %s exit=%s", job_name, completed.returncode)
        record_unfinished_etl_failure(
            pipeline,
            error_message=f"Interrupted: subprocess exited with code {completed.returncode}",
            triggered_by="scheduler",
        )
        return
    logger.info("Job finalizado OK: %s", job_name)


def _run_mintsoft_orders_new_job(logger: logging.Logger) -> None:
    """Lanza orders_new en otro proceso para que un OOM no mate al scheduler."""
    from services.etl.sync_run_log import PIPELINE_MINTSOFT_ORDERS_NEW

    _run_etl_subprocess(
        logger,
        job_name="sync_mintsoft_orders_new",
        module="services.etl.sync_mintsoft_orders_new",
        pipeline=PIPELINE_MINTSOFT_ORDERS_NEW,
        timeout_s=_ORDERS_NEW_SUBPROCESS_TIMEOUT_S,
    )


def _run_mintsoft_orders_new_follow_up_job(logger: logging.Logger) -> None:
    """Reintenta orders_new si orders cerró OK y el hijo no dejó success."""
    from services.etl.sync_run_log import (
        PIPELINE_MINTSOFT_ORDERS,
        PIPELINE_MINTSOFT_ORDERS_NEW,
        fetch_recent_runs,
        orders_new_follow_up_needed,
    )

    latest_orders = fetch_recent_runs(limit=1, pipeline=PIPELINE_MINTSOFT_ORDERS)
    latest_new = fetch_recent_runs(limit=1, pipeline=PIPELINE_MINTSOFT_ORDERS_NEW)
    if not orders_new_follow_up_needed(
        latest_orders=latest_orders[0] if latest_orders else None,
        latest_orders_new=latest_new[0] if latest_new else None,
    ):
        logger.info(
            "orders_new follow-up omitido: cadena ya completa o mintsoft_orders no OK"
        )
        return
    logger.warning(
        "orders_new follow-up: mintsoft_orders OK sin orders_new success posterior"
    )
    _run_mintsoft_orders_new_job(logger)


def _run_deals_job(logger: logging.Logger) -> None:
    from services.etl.sync_run_log import PIPELINE_BIGIN_DEALS

    _run_etl_subprocess(
        logger,
        job_name="sync_bigin_deals",
        module="services.etl.sync_bigin_deals",
        pipeline=PIPELINE_BIGIN_DEALS,
        timeout_s=_BIGIN_SUBPROCESS_TIMEOUT_S,
    )


def _run_activities_job(logger: logging.Logger) -> None:
    from services.etl.sync_run_log import PIPELINE_BIGIN_ACTIVITIES

    _run_etl_subprocess(
        logger,
        job_name="sync_bigin_activities",
        module="services.etl.sync_bigin_activities",
        pipeline=PIPELINE_BIGIN_ACTIVITIES,
        timeout_s=_BIGIN_SUBPROCESS_TIMEOUT_S,
    )


def _run_mintsoft_clients_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_mintsoft_clients")
    try:
        sync_mintsoft_clients(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_mintsoft_clients")
    except Exception:
        logger.exception("Job fallido: sync_mintsoft_clients")


def _run_mintsoft_asn_job(logger: logging.Logger) -> None:
    from services.etl.sync_run_log import PIPELINE_MINTSOFT_ASN

    _run_etl_subprocess(
        logger,
        job_name="sync_mintsoft_asn",
        module="services.etl.sync_mintsoft_asn",
        pipeline=PIPELINE_MINTSOFT_ASN,
        timeout_s=_ASN_SUBPROCESS_TIMEOUT_S,
    )


def _run_primus_finance_daily_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_primus_finance_daily")
    try:
        sync_primus_finance_daily(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_primus_finance_daily")
    except Exception:
        logger.exception("Job fallido: sync_primus_finance_daily")


def _run_quickbooks_qbo_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_quickbooks_qbo")
    try:
        sync_quickbooks_qbo(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_quickbooks_qbo")
    except Exception:
        logger.exception("Job fallido: sync_quickbooks_qbo")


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
        logger.warning(
            "sync_mintsoft_orders_new NO se ejecuta: depende de sync_mintsoft_orders (falló)."
        )
        return

    gc.collect()
    _run_mintsoft_orders_new_job(logger)


def _run_outbound_dashboard_snapshots_job(logger: logging.Logger) -> None:
    """JSON Outbound diario a :05: solo el primer orders OK, fuera del RSS de orders."""
    from services.etl.sync_outbound_dashboard_snapshots import (
        outbound_dashboard_snapshots_needed,
    )
    from services.etl.sync_run_log import PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS

    should_run, reason = outbound_dashboard_snapshots_needed()
    if not should_run:
        logger.info("outbound dashboard snapshots omitido: %s", reason)
        return

    _run_etl_subprocess(
        logger,
        job_name="sync_outbound_dashboard_snapshots",
        module="services.etl.sync_outbound_dashboard_snapshots",
        pipeline=PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
        timeout_s=_OUTBOUND_DASHBOARD_SNAPSHOTS_TIMEOUT_S,
    )


def _run_warehouse_hourly_email_job(logger: logging.Logger) -> None:
    """Correo Warehouse por hora: solo si hay un corte de orders_new nuevo sin enviar."""
    from services.etl.send_warehouse_hourly_email import warehouse_email_needed
    from services.etl.sync_run_log import PIPELINE_WAREHOUSE_HOURLY_EMAIL

    try:
        should_send, reason = warehouse_email_needed()
    except Exception:
        logger.exception("warehouse hourly email: no se pudo evaluar")
        return
    if not should_send:
        logger.info("warehouse hourly email omitido: %s", reason)
        return

    _run_etl_subprocess(
        logger,
        job_name="send_warehouse_hourly_email",
        module="services.etl.send_warehouse_hourly_email",
        pipeline=PIPELINE_WAREHOUSE_HOURLY_EMAIL,
        timeout_s=_WAREHOUSE_HOURLY_EMAIL_TIMEOUT_S,
    )


def _run_primus_quotes_job(logger: logging.Logger) -> None:
    from services.etl.sync_run_log import PIPELINE_PRIMUS_QUOTES

    _run_etl_subprocess(
        logger,
        job_name="sync_primus_quotes",
        module="services.etl.sync_primus_quotes",
        pipeline=PIPELINE_PRIMUS_QUOTES,
        timeout_s=_PRIMUS_QUOTES_SUBPROCESS_TIMEOUT_S,
    )


def _run_finance_dashboard_snapshots_job(logger: logging.Logger) -> None:
    from services.etl.sync_run_log import PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS

    _run_etl_subprocess(
        logger,
        job_name="sync_finance_dashboard_snapshots",
        module="services.etl.sync_finance_dashboard_snapshots",
        pipeline=PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
        timeout_s=_FINANCE_DASHBOARD_SNAPSHOTS_TIMEOUT_S,
    )


def _run_warehouse_storage_job(logger: logging.Logger) -> None:
    from services.etl.sync_run_log import PIPELINE_WAREHOUSE_STORAGE

    _run_etl_subprocess(
        logger,
        job_name="sync_warehouse_storage",
        module="services.etl.sync_warehouse_storage",
        pipeline=PIPELINE_WAREHOUSE_STORAGE,
        timeout_s=_WAREHOUSE_STORAGE_SUBPROCESS_TIMEOUT_S,
    )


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


def _import_documents_enabled() -> bool:
    return (os.environ.get("QCT_IMPORT_DOCUMENTS_ENABLED") or "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def _run_import_documents_job(logger: logging.Logger) -> None:
    """Automatización de documentos de importación (Outlook → ASN → BL).

    Corre en un proceso hijo con timeout. Sus resultados y errores quedan en
    ``automation_run`` / ``automation_import_mail``, no en el log de ETL.
    """
    job_name = "import_documents"
    logger.info("Iniciando job: %s (subprocess)", job_name)
    env = {**os.environ, "ETL_TRIGGERED_BY": "scheduler"}
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "services.automations.import_documents"],
            cwd=str(_PROJECT_ROOT),
            env=env,
            timeout=_IMPORT_DOCUMENTS_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        logger.error("Job fallido: %s timeout after %ss", job_name, _IMPORT_DOCUMENTS_TIMEOUT_S)
        return
    except Exception:
        logger.exception("Job fallido: %s (no se pudo lanzar)", job_name)
        return
    if completed.returncode != 0:
        logger.error("Job fallido: %s exit=%s", job_name, completed.returncode)
        return
    logger.info("Job finalizado OK: %s", job_name)


def _run_services_report_all_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_services_report_all")
    try:
        sync_services_report_all(triggered_by="scheduler")
        logger.info("Job finalizado OK: sync_services_report_all")
    except Exception:
        logger.exception("Job fallido: sync_services_report_all")


def main() -> None:
    logger = _setup_logging()

    scheduler = BlockingScheduler()

    # Domingo 22:00 Colombia = lunes 03:00 UTC (UTC−5).
    scheduler.add_job(
        lambda: _run_mintsoft_clients_job(logger),
        trigger="cron",
        day_of_week="mon",
        hour=3,
        minute=0,
        id="mintsoft_sync_clients",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    # 07:30 / 12:30 / 17:30 Colombia = 12:30 / 17:30 / 22:30 UTC.
    scheduler.add_job(
        lambda: _run_mintsoft_asn_job(logger),
        trigger="cron",
        hour="12,17,22",
        minute=30,
        id="mintsoft_sync_asn",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    # 06:00–18:00 Colombia = 11:00–23:00 UTC, cada hora en punto.
    scheduler.add_job(
        lambda: _run_mintsoft_orders_job(logger),
        trigger="cron",
        hour="11-23",
        minute=0,
        id="mintsoft_sync_orders",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    # Si el hijo murió tras orders OK, reintenta a :15 sin doble pull si ya hay success.
    scheduler.add_job(
        lambda: _run_mintsoft_orders_new_follow_up_job(logger),
        trigger="cron",
        hour="11-23",
        minute=15,
        id="mintsoft_sync_orders_new_follow_up",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    # Vistas Outbound a :05: el padre ya soltó pandas de orders (evita SIGKILL -9 en 1G).
    scheduler.add_job(
        lambda: _run_outbound_dashboard_snapshots_job(logger),
        trigger="cron",
        hour="11-23",
        minute=5,
        id="outbound_dashboard_snapshots",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    # Correo Warehouse por hora (:20 tras orders_new; :45 recoge un sync tardío).
    # Lunes a viernes. Solo envía con QCT_WAREHOUSE_EMAIL_ENABLED=true y un corte nuevo.
    scheduler.add_job(
        lambda: _run_warehouse_hourly_email_job(logger),
        trigger="cron",
        day_of_week="mon-fri",
        hour="11-23",
        minute="20,45",
        id="warehouse_hourly_email",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    # 20:00 Colombia = 01:00 UTC del día siguiente (servicios BI Smart).
    scheduler.add_job(
        lambda: _run_services_report_all_job(logger),
        trigger="cron",
        hour=1,
        minute=0,
        id="bi_smart_services_report_all",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    # 01:00 Colombia = 06:00 UTC. QBO P&L, luego Primus 06:15, QuickApp 06:20, Bigin 06:30.
    scheduler.add_job(
        lambda: _run_quickbooks_qbo_job(logger),
        trigger="cron",
        hour=6,
        minute=0,
        id="quickbooks_qbo",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    # 01:15 Colombia = 06:15 UTC.
    scheduler.add_job(
        lambda: _run_primus_finance_daily_job(logger),
        trigger="cron",
        hour=6,
        minute=15,
        id="primus_finance_daily",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    # 01:20 Colombia = 06:20 UTC. Quotes QuickApp después de QBO y Primus.
    scheduler.add_job(
        lambda: _run_quickapp_quotes_job(logger),
        trigger="cron",
        hour=6,
        minute=20,
        id="quickapp_quotes",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    # 01:22 Colombia = 06:22 UTC. Primus cost quotes (Transport LTL/FTL).
    scheduler.add_job(
        lambda: _run_primus_quotes_job(logger),
        trigger="cron",
        hour=6,
        minute=22,
        id="primus_quotes",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    # 01:25 Colombia = 06:25 UTC. Storage snapshot after QBO/Primus/QuickApp.
    scheduler.add_job(
        lambda: _run_warehouse_storage_job(logger),
        trigger="cron",
        hour=6,
        minute=25,
        id="warehouse_storage",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    # EasyPost semanal: pausado (reactivación: descomentar add_job domingo 00:00).
    # scheduler.add_job(
    #     lambda: _run_easypost_weekly_rates_job(logger),
    #     trigger="cron",
    #     day_of_week="sun",
    #     hour=0,
    #     minute=0,
    #     id="easypost_weekly_rates",
    #     max_instances=1,
    #     coalesce=True,
    #     replace_existing=True,
    # )

    # Bigin: fuera de mintsoft_orders (11:00–23:00 UTC en punto).
    # Slot Finances 01:30 Colombia = 06:30 UTC (antes 23:00 Colombia / 04:00 UTC).
    scheduler.add_job(
        lambda: _run_deals_job(logger),
        trigger="cron",
        hour=6,
        minute=30,
        id="bigin_sync_deals_finance_morning",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    scheduler.add_job(
        lambda: _run_deals_job(logger),
        trigger="cron",
        hour=10,
        minute=0,
        id="bigin_sync_deals",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    scheduler.add_job(
        lambda: _run_deals_job(logger),
        trigger="cron",
        hour="18,23",
        minute=30,
        id="bigin_sync_deals_hh30",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    scheduler.add_job(
        lambda: _run_activities_job(logger),
        trigger="cron",
        hour=6,
        minute=35,
        id="bigin_sync_activities_finance_morning",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    scheduler.add_job(
        lambda: _run_activities_job(logger),
        trigger="cron",
        hour=10,
        minute=5,
        id="bigin_sync_activities",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    scheduler.add_job(
        lambda: _run_activities_job(logger),
        trigger="cron",
        hour="18,23",
        minute=35,
        id="bigin_sync_activities_hh35",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=300,
    )
    # 05:20 Colombia = 10:20 UTC. Tras Bigin 10:00/10:05, antes de orders 11:00.
    scheduler.add_job(
        lambda: _run_finance_dashboard_snapshots_job(logger),
        trigger="cron",
        hour=10,
        minute=20,
        id="finance_dashboard_snapshots",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        misfire_grace_time=600,
    )

    # Documentos de importación (Outlook): cada 30 min a :10 y :40, fuera de los :00 de orders.
    if _import_documents_enabled():
        scheduler.add_job(
            lambda: _run_import_documents_job(logger),
            trigger="cron",
            minute="10,40",
            id="automation_import_documents",
            max_instances=1,
            coalesce=True,
            replace_existing=True,
            misfire_grace_time=300,
        )
        logger.info("Automatización import_documents activa: cada 30 min (:10, :40)")
    else:
        logger.info("Automatización import_documents inactiva (QCT_IMPORT_DOCUMENTS_ENABLED)")

    logger.info(
        "Scheduler iniciado: mintsoft clients lun 03:00 UTC (dom 22:00 Colombia); "
        "ASN 12:30,17:30,22:30 UTC (07:30,12:30,17:30 Colombia); "
        "orders cada hora :00 entre 11:00–23:00 UTC (06:00–18:00 Colombia, → orders_new subprocess si OK, follow-up :15); "
        "outbound dashboard snapshots :05 UTC 1×/día tras el primer orders OK; "
        "warehouse hourly email :20/:45 UTC (11–23) si hay corte nuevo; "
        "primus finance daily 06:15 UTC (01:15 Colombia); "
        "quickbooks QBO P&L 06:00 UTC (01:00 Colombia); "
        "quickapp quotes 06:20 UTC (01:20 Colombia); "
        "primus quotes 06:22 UTC (01:22 Colombia); "
        "warehouse storage 06:25 UTC (01:25 Colombia); "
        "bi_smart services 01:00 UTC (20:00 Colombia día anterior); "
        "bigin deals 06:30/10:00/18:30/23:30 UTC "
        "(01:30/05:00/13:30/18:30 Colombia, fuera de orders :00); "
        "bigin activities +5 min; "
        "finance dashboard snapshots 10:20 UTC (05:20 Colombia); "
        "easypost rates PAUSADO "
        "(Ctrl+C). Logs en %s",
        _PROJECT_ROOT / "logs" / "scheduler.log",
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler detenido.")


if __name__ == "__main__":
    main()
