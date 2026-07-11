"""Quick Control Tower — FastAPI application entry point."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.middleware.gzip import GZipMiddleware

from api.app.config import get_settings
from api.app.middleware.timing import TimingMiddleware
from api.app.routers.admin_users import router as admin_users_router
from api.app.routers.auth import router as auth_router
from api.app.routers.dashboards import router as dashboards_router
from api.app.routers.commercial import router as commercial_router
from api.app.routers.finance import router as finance_router
from api.app.routers.kpi import router as kpi_router
from api.app.routers.operational_overview import router as operational_overview_router
from api.app.routers.rates import router as rates_router
from api.app.routers.snapshots import router as snapshots_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url=f"{settings.api_prefix}/docs",
    openapi_url=f"{settings.api_prefix}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # Dev: Next.js may use alternate ports or LAN IP (Network URL in next dev)
    allow_origin_regex=(
        r"http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}):\d+"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(TimingMiddleware)

app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(admin_users_router, prefix=settings.api_prefix)
app.include_router(dashboards_router, prefix=settings.api_prefix)
app.include_router(commercial_router, prefix=settings.api_prefix)
app.include_router(finance_router, prefix=settings.api_prefix)
app.include_router(kpi_router, prefix=settings.api_prefix)
app.include_router(operational_overview_router, prefix=settings.api_prefix)
app.include_router(rates_router, prefix=settings.api_prefix)
app.include_router(snapshots_router, prefix=settings.api_prefix)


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
