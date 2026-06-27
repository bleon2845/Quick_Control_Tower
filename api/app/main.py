"""Quick Control Tower — FastAPI application entry point."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

from api.app.config import get_settings
from api.app.middleware.timing import TimingMiddleware
from api.app.routers.auth import router as auth_router
from api.app.routers.dashboards import router as dashboards_router
from api.app.routers.kpi import router as kpi_router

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
    # Dev: Next.js may use 3001/3002 if 3000 is busy (OneDrive / multiple npm run dev)
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(TimingMiddleware)

app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(dashboards_router, prefix=settings.api_prefix)
app.include_router(kpi_router, prefix=settings.api_prefix)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "qct-api"}


@app.get(f"{settings.api_prefix}/health")
def api_health() -> dict[str, str]:
    return {"status": "ok", "service": "qct-api"}
