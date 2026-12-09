"""Estado de las migraciones SQL.

Por defecto no aplica nada y no se conecta a un host que no sea local.
Aplicar, baseline y check exigen --confirm-host con el host real de DATABASE_URL.

Cada migración gestionada (112+) y su fila en el registro van en su propia
transacción. El archivo se envía completo, sin partirlo por punto y coma.
Si una falla, las anteriores quedan aplicadas.

Un archivo con la marca `-- qct:no-transaction` se ejecuta fuera de una
transacción. Sirve para CREATE INDEX CONCURRENTLY. Solo puede contener
una sentencia: el punto y coma dentro de comillas, dollar-quoting o
comentarios no cuenta. El registro se inserta después, en otra transacción.

El registro se identifica por filename (script 117). Los números < 112 pueden
repetirse. Desde 112 en adelante el número debe ser único en disco.

--baseline registra los archivos anteriores a 112 sin ejecutar su SQL.
--check compara objetos CREATE del repo con la base en solo lectura.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_ROOT_PATH = str(_ROOT)
if _ROOT_PATH not in sys.path:
    sys.path.insert(0, _ROOT_PATH)

import argparse
import hashlib
import re
from dataclasses import dataclass

from sqlalchemy import text

from qct.core.db.engine import database_host, get_engine

_SCRIPTS = _ROOT / "scripts"
_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "db"})
# Los archivos anteriores crean el esquema legado y no se vuelven a ejecutar.
_FIRST_MANAGED_NUMBER = 112
_NO_TRANSACTION = "-- qct:no-transaction"
_CREATE_OBJECT_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?"
    r"(?P<kind>SCHEMA|TABLE|VIEW|MATERIALIZED\s+VIEW)"
    r"(?:\s+IF\s+NOT\s+EXISTS)?"
    r"\s+(?P<name>[a-zA-Z_][\w.]*)",
    re.IGNORECASE,
)
# Comentarios SQL: se quitan antes de buscar CREATE (un "CREATE SCHEMA IF NOT EXISTS"
# dentro de un comentario no anuncia ningún objeto).
_SQL_COMMENT_RE = re.compile(r"/\*.*?\*/|--[^\n]*", re.DOTALL)
# Objetos permanentes del inventario sin CREATE en scripts (schema, name, kind).
_INVENTORY_EXTRA_RELATIONS: frozenset[tuple[str, str, str]] = frozenset()

# PostgreSQL siempre tiene el esquema public; ningún script hace CREATE SCHEMA public.
_ALWAYS_EXPECTED_RELATIONS: frozenset[tuple[str, str, str]] = frozenset(
    {("public", "public", "SCHEMA")}
)

# Retirados a propósito: método viejo del script 045, reemplazado por las capas
# 051_outbound / 053_inbound. services/kpi_mv.py solo usa las mv_* si faltan esas
# capas; no deben crearse ni exigirse en --check.
_RETIRED_RELATIONS: frozenset[tuple[str, str, str]] = frozenset(
    {
        ("public", "mv_inbound_monthly_kpi", "MATERIALIZED VIEW"),
        ("public", "mv_inbound_monthly_ontime", "MATERIALIZED VIEW"),
        ("public", "mv_outbound_monthly_kpi", "MATERIALIZED VIEW"),
        ("public", "mv_outbound_monthly_ontime", "MATERIALIZED VIEW"),
    }
)

# Relaciones movidas a capas (126–132, 143). Los CREATE del repo anuncian el objeto en
# public; --check espera el destino (TABLE o VIEW) y VIEW de compat en public.
# (origen_schema, origen_name, destino_schema, destino_name, vista_public, kind)
_MOVED_LAYER_RELATIONS: tuple[tuple[str, str, str, str, str, str], ...] = (
    ("public", "mintsoft_asn_list", "staging", "mintsoft_asn_line", "mintsoft_asn_list", "TABLE"),
    (
        "public",
        "mintsoft_asn_analytics",
        "analytics",
        "asn_line",
        "mintsoft_asn_analytics",
        "TABLE",
    ),
    (
        "public",
        "mintsoft_orders_list",
        "staging",
        "mintsoft_order_line",
        "mintsoft_orders_list",
        "TABLE",
    ),
    (
        "public",
        "mintsoft_orders_namevalues_list",
        "staging",
        "mintsoft_order_namevalue",
        "mintsoft_orders_namevalues_list",
        "TABLE",
    ),
    (
        "public",
        "mintsoft_orders_analytics",
        "analytics",
        "order_line",
        "mintsoft_orders_analytics",
        "TABLE",
    ),
    (
        "public",
        "mintsoft_orders_new",
        "analytics",
        "overview_order_line",
        "mintsoft_orders_new",
        "TABLE",
    ),
    (
        "public",
        "operational_overview_snapshot_run",
        "analytics",
        "overview_snapshot_run",
        "operational_overview_snapshot_run",
        "TABLE",
    ),
    (
        "public",
        "operational_overview_snapshot_section",
        "analytics",
        "overview_snapshot_section",
        "operational_overview_snapshot_section",
        "TABLE",
    ),
    (
        "public",
        "operational_overview_snapshot_order",
        "analytics",
        "overview_snapshot_order",
        "operational_overview_snapshot_order",
        "TABLE",
    ),
    (
        "public",
        "operational_overview_snapshot_status",
        "analytics",
        "overview_snapshot_status",
        "operational_overview_snapshot_status",
        "TABLE",
    ),
    (
        "public",
        "inbound_monthly_kpi_archive",
        "analytics",
        "inbound_monthly_kpi_archive",
        "inbound_monthly_kpi_archive",
        "TABLE",
    ),
    (
        "public",
        "inbound_monthly_kpi_recent",
        "analytics",
        "inbound_monthly_kpi_recent",
        "inbound_monthly_kpi_recent",
        "TABLE",
    ),
    (
        "public",
        "inbound_monthly_ontime_archive",
        "analytics",
        "inbound_monthly_ontime_archive",
        "inbound_monthly_ontime_archive",
        "TABLE",
    ),
    (
        "public",
        "inbound_monthly_ontime_recent",
        "analytics",
        "inbound_monthly_ontime_recent",
        "inbound_monthly_ontime_recent",
        "TABLE",
    ),
    (
        "public",
        "outbound_monthly_kpi_archive",
        "analytics",
        "outbound_monthly_kpi_archive",
        "outbound_monthly_kpi_archive",
        "TABLE",
    ),
    (
        "public",
        "outbound_monthly_kpi_recent",
        "analytics",
        "outbound_monthly_kpi_recent",
        "outbound_monthly_kpi_recent",
        "TABLE",
    ),
    (
        "public",
        "outbound_monthly_ontime_archive",
        "analytics",
        "outbound_monthly_ontime_archive",
        "outbound_monthly_ontime_archive",
        "TABLE",
    ),
    (
        "public",
        "outbound_monthly_ontime_recent",
        "analytics",
        "outbound_monthly_ontime_recent",
        "outbound_monthly_ontime_recent",
        "TABLE",
    ),
    (
        "public",
        "outbound_monthly_ontime_overrides",
        "warehouse",
        "outbound_ontime_override",
        "outbound_monthly_ontime_overrides",
        "TABLE",
    ),
    (
        "public",
        "kpi_in_full_novedad",
        "warehouse",
        "in_full_issue",
        "kpi_in_full_novedad",
        "TABLE",
    ),
    (
        "public",
        "kpi_in_full_order",
        "warehouse",
        "in_full_order",
        "kpi_in_full_order",
        "VIEW",
    ),
    (
        "public",
        "kpi_on_time_novedad",
        "warehouse",
        "on_time_issue",
        "kpi_on_time_novedad",
        "TABLE",
    ),
    (
        "public",
        "warehouse_location",
        "warehouse",
        "location",
        "warehouse_location",
        "TABLE",
    ),
    (
        "public",
        "warehouse_storage_location",
        "analytics",
        "storage_location_snapshot",
        "warehouse_storage_location",
        "TABLE",
    ),
    (
        "public",
        "primus_api_extract",
        "raw",
        "primus_api_extract",
        "primus_api_extract",
        "TABLE",
    ),
    (
        "public",
        "primus_shipments",
        "staging",
        "primus_shipment",
        "primus_shipments",
        "TABLE",
    ),
    (
        "public",
        "primus_quotes",
        "staging",
        "primus_quote",
        "primus_quotes",
        "TABLE",
    ),
    (
        "public",
        "quickapp_quotes",
        "staging",
        "quickapp_quote",
        "quickapp_quotes",
        "TABLE",
    ),
    (
        "public",
        "primus_shipments_analytics",
        "analytics",
        "shipment",
        "primus_shipments_analytics",
        "TABLE",
    ),
    (
        "public",
        "primus_shipments_open",
        "analytics",
        "shipment_open",
        "primus_shipments_open",
        "TABLE",
    ),
    (
        "public",
        "primus_shipments_closed",
        "analytics",
        "shipment_closed",
        "primus_shipments_closed",
        "TABLE",
    ),
    (
        "public",
        "primus_brokerage_sync_meta",
        "transport",
        "sync_meta",
        "primus_brokerage_sync_meta",
        "TABLE",
    ),
)


class RegistryMissing(Exception):
    """La tabla del registro todavía no existe."""


class RegistryReadError(Exception):
    """La lectura del registro falló por algo distinto a una tabla ausente."""


class MigrationFileError(Exception):
    """El archivo no se puede aplicar."""


@dataclass(frozen=True)
class MigrationFile:
    number: int
    path: Path

    @property
    def checksum(self) -> str:
        return file_checksum(self.path)

    @property
    def filename(self) -> str:
        return self.path.name


@dataclass(frozen=True)
class PreparedMigration:
    number: int
    path: Path
    checksum: str
    body: str
    no_transaction: bool


@dataclass(frozen=True)
class RegistryEntry:
    number: int
    filename: str
    checksum: str


def migration_files() -> list[MigrationFile]:
    """Archivos `NNN_*.sql` ordenados por número y nombre."""
    found: list[MigrationFile] = []
    for path in _SCRIPTS.glob("[0-9][0-9][0-9]_*.sql"):
        found.append(MigrationFile(int(path.name[:3]), path))
    return sorted(found, key=lambda item: (item.number, item.path.name))


def file_checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def duplicate_managed_numbers(files: list[MigrationFile] | None = None) -> list[str]:
    """Números >= 112 que aparecen más de una vez. Esos archivos no se pueden gestionar."""
    items = files if files is not None else migration_files()
    by_number: dict[int, list[str]] = {}
    for item in items:
        if item.number < _FIRST_MANAGED_NUMBER:
            continue
        by_number.setdefault(item.number, []).append(item.filename)
    lines: list[str] = []
    for number, names in sorted(by_number.items()):
        if len(names) > 1:
            lines.append(f"{number:03d} repetido: {', '.join(names)}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Muestra o aplica migraciones SQL.")
    parser.add_argument("--apply", action="store_true", help="Aplica las migraciones pendientes.")
    parser.add_argument(
        "--confirm-host",
        default="",
        help="Host real de DATABASE_URL. Obligatorio con --apply, --baseline y --check.",
    )
    parser.add_argument(
        "--baseline",
        action="store_true",
        help="Registra scripts <112 sin ejecutar su SQL (applied_by=baseline).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compara objetos CREATE del repo con la base (solo lectura).",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Muestra el estado. Es el comportamiento por defecto.",
    )
    args = parser.parse_args(argv)
    modes = sum(bool(x) for x in (args.apply, args.baseline, args.check))
    if modes > 1:
        print("Usa solo una de --apply, --baseline o --check.", file=sys.stderr)
        return 2

    needs_confirm = args.apply or args.baseline or args.check
    if needs_confirm and not args.confirm_host.strip():
        print(
            "Para aplicar, baseline o check hace falta --confirm-host <host> "
            "y debe coincidir con el host real.",
            file=sys.stderr,
        )
        return 2

    host = database_host()
    if needs_confirm:
        confirmed = args.confirm_host.strip().casefold()
        if not host or confirmed != host:
            print(
                f"El host confirmado {args.confirm_host.strip()!r} no coincide con {host or 'sin host'!r}.",
                file=sys.stderr,
            )
            return 2
        if args.apply:
            return apply_pending()
        if args.baseline:
            return run_baseline()
        return run_check()
    return print_status(host)


def print_status(host: str) -> int:
    files = migration_files()
    print(f"Migraciones en disco: {len(files)}.")
    dupes = duplicate_managed_numbers(files)
    for line in dupes:
        print(line, file=sys.stderr)
    if host not in _LOCAL_HOSTS:
        shown = host or "sin host"
        print(f"No se consulta la base: el host es {shown!r}. Nada se aplicó.")
        for item in files:
            print(f"{item.number:03d} {item.path.name} {_migration_state(item, {}, consulted=False)}")
        return 1 if dupes else 0
    print(f"Host local {host}. Nada se aplicó.")
    try:
        registry = load_registry(get_engine(process="migrator"))
    except RegistryMissing:
        print("La tabla ops.schema_migration no existe.")
        for item in files:
            print(f"{item.number:03d} {item.path.name} {_migration_state(item, {}, consulted=True)}")
        return 1 if dupes else 0
    except RegistryReadError as error:
        print(f"No se aplica nada. {error}", file=sys.stderr)
        return 1
    mismatches = checksum_mismatches(files, registry)
    for item in files:
        print(f"{item.number:03d} {item.path.name} {_migration_state(item, registry, consulted=True)}")
    for line in mismatches:
        print(line)
    for line in dupes:
        print(line)
    return 1 if mismatches or dupes else 0


def _migration_state(
    item: MigrationFile,
    registry: dict[str, RegistryEntry],
    *,
    consulted: bool,
) -> str:
    if item.number < _FIRST_MANAGED_NUMBER:
        if not consulted:
            return "histórica, sin registrar"
        stored = registry.get(item.filename)
        if stored is None:
            return "histórica, sin registrar"
        if stored.checksum != item.checksum:
            return "checksum distinto"
        return "histórica, registrada"
    if not consulted:
        return "sin consultar"
    stored = registry.get(item.filename)
    if stored is None:
        # También puede estar registrada solo por número en filas viejas sin filename match
        return "pendiente"
    if stored.checksum != item.checksum:
        return "checksum distinto"
    return "aplicada"


def checksum_mismatches(
    files: list[MigrationFile],
    registry: dict[str, RegistryEntry],
) -> list[str]:
    """Archivos ya registrados cuyo contenido ya no coincide."""
    lines: list[str] = []
    for item in files:
        stored = registry.get(item.filename)
        if stored is not None and stored.checksum != item.checksum:
            lines.append(f"{item.number:03d} {item.path.name} checksum distinto")
    return lines


def load_registry(engine: object) -> dict[str, RegistryEntry]:
    """Lee filas del registro indexadas por filename."""
    try:
        with engine.connect() as connection:  # type: ignore[attr-defined]
            result = connection.execute(
                text("SELECT number, filename, checksum FROM ops.schema_migration")
            )
            found: dict[str, RegistryEntry] = {}
            for row in result:
                entry = RegistryEntry(
                    number=_row_number(row),
                    filename=_row_filename(row),
                    checksum=_row_checksum(row),
                )
                found[entry.filename] = entry
            return found
    except Exception as error:
        if _is_missing_registry(error):
            raise RegistryMissing("La tabla ops.schema_migration no existe.") from error
        raise RegistryReadError(f"No se pudo leer ops.schema_migration: {error}") from error


def apply_pending() -> int:
    """Aplica cada archivo pendiente (>=112) en su propia transacción."""
    files = migration_files()
    dupes = duplicate_managed_numbers(files)
    if dupes:
        for line in dupes:
            print(line, file=sys.stderr)
        print("No se aplica nada.", file=sys.stderr)
        return 1
    engine = get_engine(process="migrator")
    try:
        registry = load_registry(engine)
    except RegistryMissing:
        registry = {}
    except RegistryReadError as error:
        print(f"No se aplica nada. {error}", file=sys.stderr)
        return 1
    mismatches = checksum_mismatches(files, registry)
    if mismatches:
        for line in mismatches:
            print(line, file=sys.stderr)
        print("No se aplica nada.", file=sys.stderr)
        return 1
    registered_numbers = {
        entry.number
        for entry in registry.values()
        if entry.number >= _FIRST_MANAGED_NUMBER
    }
    applied = 0
    for item in files:
        if item.number < _FIRST_MANAGED_NUMBER:
            continue
        if item.filename in registry or item.number in registered_numbers:
            continue
        try:
            apply_one(engine, parse_migration(item))
        except Exception as error:
            print(
                f"Se detuvo en {item.path.name}. Las anteriores quedan aplicadas. {error}",
                file=sys.stderr,
            )
            return 1
        registered_numbers.add(item.number)
        applied += 1
        print(f"{item.number:03d} {item.filename} aplicada")
    if applied:
        print(f"Aplicadas: {applied}.")
    else:
        print("No había migraciones pendientes.")
    return 0


def run_baseline() -> int:
    """Registra scripts <112 sin ejecutar SQL."""
    engine = get_engine(process="migrator")
    try:
        registry = load_registry(engine)
    except RegistryMissing:
        print(
            "ops.schema_migration no existe. Aplica 112 (y 117) antes del baseline.",
            file=sys.stderr,
        )
        return 1
    except RegistryReadError as error:
        print(f"No se registra nada. {error}", file=sys.stderr)
        return 1

    files = [item for item in migration_files() if item.number < _FIRST_MANAGED_NUMBER]
    inserted = 0
    for item in files:
        stored = registry.get(item.filename)
        if stored is not None:
            if stored.checksum != item.checksum:
                print(
                    f"{item.number:03d} {item.filename} ya está registrado con otro checksum.",
                    file=sys.stderr,
                )
                print("No se registra nada más.", file=sys.stderr)
                return 1
            continue
        try:
            with engine.begin() as connection:  # type: ignore[attr-defined]
                connection.execute(
                    text(
                        "INSERT INTO ops.schema_migration "
                        "(number, filename, checksum, applied_by) "
                        "VALUES (:number, :filename, :checksum, 'baseline')"
                    ),
                    {
                        "number": item.number,
                        "filename": item.filename,
                        "checksum": item.checksum,
                    },
                )
        except Exception as error:
            print(f"Se detuvo en {item.filename}. {error}", file=sys.stderr)
            return 1
        registry[item.filename] = RegistryEntry(item.number, item.filename, item.checksum)
        inserted += 1
        print(f"{item.number:03d} {item.filename} baseline")
    print(f"Baseline: {inserted} filas nuevas, {len(files) - inserted} ya estaban.")
    return 0


def expected_check_relations() -> set[tuple[str, str, str]]:
    """Objetos que --check exige: CREATE del repo + extras − retirados + public."""
    expected = expected_relations_from_scripts()
    expected |= _INVENTORY_EXTRA_RELATIONS
    expected |= _ALWAYS_EXPECTED_RELATIONS
    expected -= _RETIRED_RELATIONS
    for old_schema, old_name, new_schema, new_name, view_name, kind in _MOVED_LAYER_RELATIONS:
        expected.discard((old_schema, old_name, kind))
        expected.add((new_schema, new_name, kind))
        expected.add(("public", view_name, "VIEW"))
    return expected


def run_check() -> int:
    """Compara objetos CREATE del repo con la base. No escribe."""
    engine = get_engine(process="migrator")
    expected = expected_check_relations()

    print(
        "Nota: --check no revisa columnas agregadas con ALTER ni índices sueltos; "
        "solo esquemas, tablas, vistas y vistas materializadas CREATE del repo "
        "y del inventario permanente."
    )

    with engine.connect() as connection:  # type: ignore[attr-defined]
        trans = connection.begin()
        try:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            present = catalog_relations(connection)
            pending = pending_managed(connection)
        finally:
            trans.rollback()

    missing = sorted(expected - present)
    extra = sorted(present - expected)
    print(f"Objetos esperados: {len(expected)}. En la base: {len(present & expected)}.")
    if missing:
        print("Faltan:")
        for schema, name, kind in missing:
            print(f"  - {kind} {schema}.{name}")
    else:
        print("No faltan objetos CREATE del repo.")
    if extra:
        print("Sobran en la base (no listados por CREATE del repo/inventario):")
        for schema, name, kind in extra:
            print(f"  - {kind} {schema}.{name}")
    else:
        print("No sobran objetos en los esquemas revisados.")
    if pending is None:
        print("Migraciones >=112 pendientes: registro ausente (todas pendientes).")
    elif pending:
        print("Migraciones >=112 pendientes:")
        for line in pending:
            print(f"  - {line}")
    else:
        print("Migraciones >=112 pendientes: ninguna.")
    print("No se escribió nada.")
    return 0


def pending_managed(connection: object) -> list[str] | None:
    """Lista filenames >=112 pendientes, o None si no hay registro."""
    try:
        result = connection.execute(  # type: ignore[attr-defined]
            text("SELECT number, filename, checksum FROM ops.schema_migration")
        )
        registry = {
            _row_filename(row): RegistryEntry(
                _row_number(row), _row_filename(row), _row_checksum(row)
            )
            for row in result
        }
    except Exception as error:
        if _is_missing_registry(error):
            return None
        raise
    pending: list[str] = []
    for item in migration_files():
        if item.number < _FIRST_MANAGED_NUMBER:
            continue
        if item.filename not in registry:
            pending.append(item.filename)
    return pending


def expected_relations_from_scripts() -> set[tuple[str, str, str]]:
    """Tuplas (schema, name, kind) anunciadas por CREATE en scripts/."""
    found: set[tuple[str, str, str]] = set()
    for path in _SCRIPTS.glob("[0-9][0-9][0-9]_*.sql"):
        body = _SQL_COMMENT_RE.sub(" ", path.read_text(encoding="utf-8"))
        for match in _CREATE_OBJECT_RE.finditer(body):
            kind = re.sub(r"\s+", " ", match.group("kind").upper())
            raw_name = match.group("name")
            if "." in raw_name:
                schema, name = raw_name.split(".", 1)
            elif kind == "SCHEMA":
                schema, name = raw_name, raw_name
            else:
                schema, name = "public", raw_name
            found.add((schema.casefold(), name.casefold(), kind))
    return found


def catalog_relations(connection: object) -> set[tuple[str, str, str]]:
    """Objetos actuales en esquemas de usuario."""
    rows = connection.execute(  # type: ignore[attr-defined]
        text(
            """
            SELECT n.nspname AS schema_name, 'SCHEMA' AS kind, n.nspname AS object_name
            FROM pg_namespace n
            WHERE n.nspname NOT LIKE 'pg\\_%' ESCAPE '\\'
              AND n.nspname <> 'information_schema'
            UNION ALL
            SELECT n.nspname, CASE c.relkind
                WHEN 'r' THEN 'TABLE'
                WHEN 'p' THEN 'TABLE'
                WHEN 'v' THEN 'VIEW'
                WHEN 'm' THEN 'MATERIALIZED VIEW'
                ELSE c.relkind::text
            END, c.relname
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.relkind IN ('r', 'p', 'v', 'm')
              AND n.nspname NOT LIKE 'pg\\_%' ESCAPE '\\'
              AND n.nspname <> 'information_schema'
            """
        )
    )
    found: set[tuple[str, str, str]] = set()
    for row in rows:
        mapping = getattr(row, "_mapping", None)
        if mapping is not None:
            schema = str(mapping["schema_name"])
            kind = str(mapping["kind"])
            name = str(mapping["object_name"])
        else:
            schema, kind, name = str(row[0]), str(row[1]), str(row[2])
        if kind not in {"SCHEMA", "TABLE", "VIEW", "MATERIALIZED VIEW"}:
            continue
        found.add((schema.casefold(), name.casefold(), kind))
    return found


def parse_migration(item: MigrationFile) -> PreparedMigration:
    body = item.path.read_text(encoding="utf-8")
    marker = any(line.strip() == _NO_TRANSACTION for line in body.splitlines())
    count = len(sql_statements(body))
    if count == 0:
        raise MigrationFileError(f"{item.path.name} no tiene sentencias.")
    if marker and count != 1:
        raise MigrationFileError(
            f"{item.path.name} usa la marca de una sola sentencia y tiene {count}."
        )
    return PreparedMigration(
        number=item.number,
        path=item.path,
        checksum=item.checksum,
        body=body,
        no_transaction=marker,
    )


def sql_statements(script: str) -> list[str]:
    """Separa sentencias. Ignora `;` dentro de comillas, dollar-quoting y comentarios."""
    statements: list[str] = []
    start = 0
    index = 0
    length = len(script)
    while index < length:
        char = script[index]
        nxt = script[index + 1] if index + 1 < length else ""
        if char == "-" and nxt == "-":
            newline = script.find("\n", index + 2)
            index = length if newline < 0 else newline + 1
            continue
        if char == "/" and nxt == "*":
            index = _skip_block_comment(script, index + 2)
            continue
        if char == "'":
            index = _skip_quoted(script, index + 1, "'")
            continue
        if char == '"':
            index = _skip_quoted(script, index + 1, '"')
            continue
        if char == "$":
            delimiter = _dollar_delimiter(script, index)
            if delimiter is not None:
                index = _skip_dollar(script, index + len(delimiter), delimiter)
                continue
        if char == ";":
            _collect_statement(script, start, index, statements)
            start = index + 1
        index += 1
    _collect_statement(script, start, length, statements)
    return statements


def _collect_statement(script: str, start: int, end: int, statements: list[str]) -> None:
    piece = script[start:end]
    if _has_code(piece):
        statements.append(piece.strip())


def _has_code(piece: str) -> bool:
    index = 0
    length = len(piece)
    while index < length:
        char = piece[index]
        nxt = piece[index + 1] if index + 1 < length else ""
        if char.isspace():
            index += 1
            continue
        if char == "-" and nxt == "-":
            newline = piece.find("\n", index + 2)
            index = length if newline < 0 else newline + 1
            continue
        if char == "/" and nxt == "*":
            index = _skip_block_comment(piece, index + 2)
            continue
        return True
    return False


def _skip_block_comment(script: str, index: int) -> int:
    depth = 1
    length = len(script)
    while index < length and depth:
        if script.startswith("/*", index):
            depth += 1
            index += 2
            continue
        if script.startswith("*/", index):
            depth -= 1
            index += 2
            continue
        index += 1
    return index


def _skip_quoted(script: str, index: int, quote: str) -> int:
    length = len(script)
    while index < length:
        if script[index] == quote:
            if index + 1 < length and script[index + 1] == quote:
                index += 2
                continue
            return index + 1
        index += 1
    return index


def _dollar_delimiter(script: str, start: int) -> str | None:
    if script[start] != "$":
        return None
    length = len(script)
    index = start + 1
    if index < length and script[index] == "$":
        return "$$"
    if index >= length or not (script[index].isalpha() or script[index] == "_"):
        return None
    index += 1
    while index < length and (script[index].isalnum() or script[index] == "_"):
        index += 1
    if index < length and script[index] == "$":
        return script[start : index + 1]
    return None


def _skip_dollar(script: str, index: int, delimiter: str) -> int:
    closing = script.find(delimiter, index)
    if closing < 0:
        return len(script)
    return closing + len(delimiter)


def apply_one(engine: object, migration: PreparedMigration) -> None:
    if migration.no_transaction:
        _apply_without_transaction(engine, migration)
        return
    with engine.begin() as connection:  # type: ignore[attr-defined]
        execute_literal(connection, migration.body)
        _insert_registry(connection, migration)


def _apply_without_transaction(engine: object, migration: PreparedMigration) -> None:
    autocommit = engine.execution_options(isolation_level="AUTOCOMMIT")  # type: ignore[attr-defined]
    with autocommit.connect() as connection:
        execute_literal(connection, migration.body)
    try:
        with engine.begin() as connection:  # type: ignore[attr-defined]
            _insert_registry(connection, migration)
    except Exception as error:
        raise MigrationFileError(
            f"{migration.path.name} se ejecutó y no quedó registrada. "
            "La sentencia ya está en la base; no se reintenta sola."
        ) from error


def execute_literal(connection: object, script: str) -> None:
    """Envía el script completo. Un `%` llega como texto, no como parámetro."""
    connection.exec_driver_sql(  # type: ignore[attr-defined]
        script,
        execution_options={"no_parameters": True},
    )


def _insert_registry(connection: object, migration: PreparedMigration) -> None:
    connection.execute(  # type: ignore[attr-defined]
        text(
            "INSERT INTO ops.schema_migration (number, filename, checksum, applied_by) "
            "VALUES (:number, :filename, :checksum, CURRENT_USER)"
        ),
        {
            "number": migration.number,
            "filename": migration.path.name,
            "checksum": migration.checksum,
        },
    )


def _row_number(row: object) -> int:
    mapping = getattr(row, "_mapping", None)
    if mapping is not None and "number" in mapping:
        return int(mapping["number"])
    if hasattr(row, "number"):
        return int(row.number)
    return int(tuple(row)[0])  # type: ignore[arg-type]


def _row_filename(row: object) -> str:
    mapping = getattr(row, "_mapping", None)
    if mapping is not None and "filename" in mapping:
        return str(mapping["filename"])
    if hasattr(row, "filename"):
        return str(row.filename)
    values = tuple(row)  # type: ignore[arg-type]
    if len(values) >= 2:
        # SELECT number, filename, checksum
        return str(values[1])
    return str(values[0])


def _row_checksum(row: object) -> str:
    mapping = getattr(row, "_mapping", None)
    if mapping is not None and "checksum" in mapping:
        return str(mapping["checksum"])
    if hasattr(row, "checksum"):
        return str(row.checksum)
    values = tuple(row)  # type: ignore[arg-type]
    if len(values) >= 3:
        return str(values[2])
    return str(values[-1])


def _is_missing_registry(error: BaseException) -> bool:
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if _pgcode(current) == "42P01":
            return True
        message = str(current).casefold()
        if "schema_migration" in message and (
            "does not exist" in message or "no existe" in message
        ):
            return True
        current = current.__cause__
    return False


def _pgcode(error: BaseException) -> str | None:
    code = getattr(error, "pgcode", None)
    if code:
        return str(code)
    origin = getattr(error, "orig", None)
    if origin is None:
        return None
    nested = getattr(origin, "pgcode", None)
    return str(nested) if nested else None


if __name__ == "__main__":
    sys.exit(main())
