"""Único punto que crea engines. La creación es perezosa."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url

from qct.core.config import get_config_value, get_database_url
from qct.core.errors import ConfigurationError


@dataclass(frozen=True)
class _Pool:
    name: str
    pool_size: int
    max_overflow: int
    statement_timeout_ms: int | None = None
    lock_timeout: str | None = None


# pool_size, max_overflow y tiempos según la sección 8.7.
# migrator no corta sentencias; sí limita la espera de un candado.
_PROCESS_POOLS: dict[str, _Pool] = {
    "api": _Pool("api", 5, 5, 30_000),
    "worker-default": _Pool("worker-default", 2, 2, 5 * 60 * 1000),
    "worker-agents": _Pool("worker-agents", 3, 2, 30_000),
    "worker-etl": _Pool("worker-etl", 2, 1, 15 * 60 * 1000),
    "scheduler": _Pool("scheduler", 2, 1, 15 * 60 * 1000),
    "migrator": _Pool("migrator", 1, 0, None, "5s"),
}

_engine: Engine | None = None
_engine_url: str | None = None
_engine_process: str | None = None


def database_host(url: str | None = None) -> str:
    """Host de la URL configurada, en minúsculas."""
    resolved = url if url is not None else get_database_url()
    if not resolved:
        return ""
    try:
        return (make_url(resolved).host or "").casefold()
    except Exception:
        return ""


def normalize_database_url(url: str) -> str:
    """Exige `sslmode=require` cuando el host es RDS."""
    try:
        parsed = make_url(url)
    except Exception:
        return url
    host = (parsed.host or "").casefold()
    query = dict(parsed.query)
    if "amazonaws.com" in host and "sslmode" not in query:
        parsed = parsed.update_query_dict({**query, "sslmode": "require"})
        return parsed.render_as_string(hide_password=False)
    return url


def process_pool(process: str | None = None) -> _Pool:
    """Devuelve el pool del proceso. Sin argumento usa `QCT_PROCESS` o `api`."""
    name = (process if process is not None else get_config_value("QCT_PROCESS") or "api").casefold()
    try:
        return _PROCESS_POOLS[name]
    except KeyError as error:
        allowed = ", ".join(sorted(_PROCESS_POOLS))
        raise ConfigurationError(
            f"QCT_PROCESS={name!r} no tiene pool. Valores: {allowed}."
        ) from error


def _connect_args(pool: _Pool) -> dict[str, object]:
    args: dict[str, object] = {"connect_timeout": 30}
    options: list[str] = []
    if pool.statement_timeout_ms is not None:
        options.append(f"-c statement_timeout={pool.statement_timeout_ms}")
    if pool.lock_timeout is not None:
        options.append(f"-c lock_timeout={pool.lock_timeout}")
    if options:
        args["options"] = " ".join(options)
    return args


def get_engine(process: str | None = None) -> Engine:
    """Crea el engine del proceso la primera vez que alguien lo pide."""
    global _engine, _engine_url, _engine_process
    url = get_database_url()
    if not url:
        raise ConfigurationError(
            "DATABASE_URL no está configurada. Defínela en el entorno, .env o config/secrets.toml."
        )
    normalized = normalize_database_url(url)
    pool = process_pool(process)
    if _engine is None or _engine_url != normalized or _engine_process != pool.name:
        if _engine is not None:
            _engine.dispose()
        _engine = create_engine(
            normalized,
            pool_size=pool.pool_size,
            max_overflow=pool.max_overflow,
            pool_pre_ping=True,
            pool_recycle=1800,
            connect_args=_connect_args(pool),
        )
        _engine_url = normalized
        _engine_process = pool.name
    return _engine


def reset_engine_cache() -> None:
    """Suelta el engine cacheado. No abre una conexión."""
    global _engine, _engine_url, _engine_process
    engine = _engine
    _engine = None
    _engine_url = None
    _engine_process = None
    dispose = getattr(engine, "dispose", None)
    if dispose is not None:
        dispose()
