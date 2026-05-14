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
  - sync_bigin_deals: minutos 0, 15, 30, 45
  - sync_bigin_activities: minutos 5, 20, 35, 50 (misma cadencia, desfasado)
Cada job llama a ``run_sync``, que ejecuta ``ensure_bigin_schema`` (scripts 001–007:
``bigin_deal``, ``bigin_deal_stage_history``, ``bigin_deal_analytics``, actividades, etc.)
y luego el extract/load correspondiente.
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
        sync_deals()
        logger.info("Job finalizado OK: sync_bigin_deals")
    except Exception:
        logger.exception("Job fallido: sync_bigin_deals")


def _run_activities_job(logger: logging.Logger) -> None:
    logger.info("Iniciando job: sync_bigin_activities")
    try:
        sync_activities()
        logger.info("Job finalizado OK: sync_bigin_activities")
    except Exception:
        logger.exception("Job fallido: sync_bigin_activities")


def main() -> None:
    logger = _setup_logging()

    scheduler = BlockingScheduler()

    # Cada 15 minutos (hora local del proceso); actividades 5 min después de cada ventana de deals.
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
        "Scheduler iniciado: deals en :00,:15,:30,:45; activities en :05,:20,:35,:50 "
        "(Ctrl+C para detener). Logs en %s",
        _PROJECT_ROOT / "logs" / "scheduler.log",
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler detenido.")


if __name__ == "__main__":
    main()
