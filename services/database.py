"""SQLAlchemy engine con inicialización perezosa (no falla al importar sin DATABASE_URL)."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from services.secrets_env import get_database_url, normalize_database_url

_engine: Engine | None = None
_engine_url: str | None = None


def get_engine() -> Engine:
    """Devuelve el engine global; lanza si ``DATABASE_URL`` no está configurada."""
    global _engine, _engine_url
    url = get_database_url()
    if not url:
        raise RuntimeError(
            "DATABASE_URL not configured. Set it in the environment or "
            ".env or config/secrets.toml (see DEPLOY.md)."
        )
    normalized = normalize_database_url(url)
    if _engine is None or _engine_url != normalized:
        if _engine is not None:
            _engine.dispose()
        _engine = create_engine(
            normalized,
            pool_pre_ping=True,
            pool_recycle=1800,
            connect_args={"connect_timeout": 30},
        )
        _engine_url = normalized
    return _engine


class _EngineProxy:
    """Compatibilidad con ``from services.database import engine``."""

    def connect(self, *args, **kwargs):
        return get_engine().connect(*args, **kwargs)

    def begin(self, *args, **kwargs):
        return get_engine().begin(*args, **kwargs)

    def execute(self, *args, **kwargs):
        return get_engine().execute(*args, **kwargs)

    def __getattr__(self, name: str):
        return getattr(get_engine(), name)


engine = _EngineProxy()
