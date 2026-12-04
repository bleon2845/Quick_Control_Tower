"""Quick Control Tower — FastAPI application entry point."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from api.app.config import get_settings, warn_insecure_cookie_if_needed
from api.app.cors import cors_middleware_kwargs
from api.app.middleware.gzip import SelectiveGZipMiddleware
from api.app.middleware.max_body_size import MaxBodySizeMiddleware
from api.app.middleware.timing import TimingMiddleware
from api.app.rate_limit import limiter
from api.app.routers.admin_users import router as admin_users_router
from api.app.routers.auth import router as auth_router
from api.app.routers.brokerage import router as brokerage_router
from api.app.routers.dashboards import router as dashboards_router
from api.app.routers.commercial import router as commercial_router
from api.app.routers.finance import router as finance_router
from api.app.routers.kpi import router as kpi_router
from api.app.routers.kpi_in_full import router as kpi_in_full_router
from api.app.routers.kpi_on_time import router as kpi_on_time_router
from api.app.routers.operational_overview import router as operational_overview_router
from api.app.routers.public_quotes import router as public_quotes_router
from api.app.routers.rates import router as rates_router
from api.app.routers.etl_status import router as etl_status_router
from api.app.routers.automations import router as automations_router
from api.app.routers.jobs import router as jobs_router
from api.app.routers.snapshots import router as snapshots_router
from api.app.routers.warehouse_locations import router as warehouse_locations_router
from qct.modules.warehouse.interface.http import router as warehouse_asn_open_router
from qct.modules.yms.interface.http import router as yms_router
from services.public_freight_quotes import ensure_public_freight_quote_schema

logger = logging.getLogger(__name__)
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url=f"{settings.api_prefix}/docs",
    openapi_url=f"{settings.api_prefix}/openapi.json",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(CORSMiddleware, **cors_middleware_kwargs(settings))

app.add_middleware(SelectiveGZipMiddleware, minimum_size=500)
app.add_middleware(TimingMiddleware)
app.add_middleware(MaxBodySizeMiddleware, max_body_bytes=settings.max_upload_bytes)

app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(admin_users_router, prefix=settings.api_prefix)
app.include_router(dashboards_router, prefix=settings.api_prefix)
app.include_router(commercial_router, prefix=settings.api_prefix)
app.include_router(brokerage_router, prefix=settings.api_prefix)
app.include_router(finance_router, prefix=settings.api_prefix)
app.include_router(jobs_router, prefix=settings.api_prefix)
app.include_router(etl_status_router, prefix=settings.api_prefix)
app.include_router(automations_router, prefix=settings.api_prefix)
app.include_router(kpi_router, prefix=settings.api_prefix)
app.include_router(kpi_in_full_router, prefix=settings.api_prefix)
app.include_router(kpi_on_time_router, prefix=settings.api_prefix)
app.include_router(operational_overview_router, prefix=settings.api_prefix)
app.include_router(rates_router, prefix=settings.api_prefix)
app.include_router(snapshots_router, prefix=settings.api_prefix)
app.include_router(public_quotes_router, prefix=settings.api_prefix)
app.include_router(warehouse_locations_router, prefix=settings.api_prefix)
app.include_router(warehouse_asn_open_router, prefix=settings.api_prefix)
app.include_router(yms_router, prefix=settings.api_prefix)


@app.on_event("startup")
def _security_startup_checks() -> None:
    warn_insecure_cookie_if_needed(settings)
    try:
        ensure_public_freight_quote_schema()
    except Exception:
        logger.exception("Public quote tables were not initialized")


def _database_config_detail(exc: Exception) -> str | None:
    message = str(exc)
    if "DATABASE_URL" in message:
        return (
            "DATABASE_URL no está configurada. Añádala en el archivo .env en la raíz del proyecto "
            "(postgresql+psycopg2://usuario:contraseña@host:5432/usa_operation). "
            "Reinicie uvicorn después de guardar."
        )
    return None


@app.exception_handler(RuntimeError)
async def runtime_error_handler(_request: Request, exc: RuntimeError) -> JSONResponse:
    detail = _database_config_detail(exc)
    if detail:
        return JSONResponse(status_code=503, content={"detail": detail})
    return JSONResponse(status_code=500, content={"detail": str(exc) or "Internal server error"})


@app.exception_handler(OperationalError)
async def database_operational_error_handler(
    _request: Request,
    exc: OperationalError,
) -> JSONResponse:
    del exc
    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                "No se pudo conectar a PostgreSQL. Revise DATABASE_URL en .env "
                "(usuario, contraseña, host, VPN/red) y reinicie la API."
            )
        },
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "qct-api"}


@app.get(f"{settings.api_prefix}/health")
def api_health() -> dict[str, str]:
    return {"status": "ok", "service": "qct-api"}
