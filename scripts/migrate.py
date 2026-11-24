"""Estado de las migraciones SQL.

Por defecto no aplica nada y no se conecta a un host que no sea local.
Aplicar exige --apply y --confirm-host con el host real de DATABASE_URL.

Cada migración gestionada y su fila en el registro van en su propia
transacción. El archivo se envía completo, sin partirlo por punto y coma.
Si una falla, las anteriores quedan aplicadas.

Un archivo con la marca `-- qct:no-transaction` se ejecuta fuera de una
transacción. Sirve para CREATE INDEX CONCURRENTLY. Solo puede contener
una sentencia: el punto y coma dentro de comillas, dollar-quoting o
comentarios no cuenta. El registro se inserta después, en otra transacción.

Las migraciones históricas no se marcan como aplicadas. El alta inicial queda
propuesta en docs/architecture/target-architecture.md y no se ejecuta aquí.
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
from dataclasses import dataclass

from sqlalchemy import text

from qct.core.db.engine import database_host, get_engine

_SCRIPTS = _ROOT / "scripts"
_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "db"})
# Los archivos anteriores crean el esquema legado y no se vuelven a ejecutar.
_FIRST_MANAGED_NUMBER = 112
_NO_TRANSACTION = "-- qct:no-transaction"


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


@dataclass(frozen=True)
class PreparedMigration:
    number: int
    path: Path
    checksum: str
    body: str
    no_transaction: bool


def migration_files() -> list[MigrationFile]:
    """Archivos `NNN_*.sql` ordenados por número y nombre."""
    found: list[MigrationFile] = []
    for path in _SCRIPTS.glob("[0-9][0-9][0-9]_*.sql"):
        found.append(MigrationFile(int(path.name[:3]), path))
    return sorted(found, key=lambda item: (item.number, item.path.name))


def file_checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Muestra o aplica migraciones SQL.")
    parser.add_argument("--apply", action="store_true", help="Aplica las migraciones pendientes.")
    parser.add_argument(
        "--confirm-host",
        default="",
        help="Host real de DATABASE_URL. Obligatorio junto con --apply.",
    )
    parser.add_argument(
        "--baseline",
        action="store_true",
        help="Reservado. No marca las migraciones históricas.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Muestra el estado. Es el comportamiento por defecto.",
    )
    args = parser.parse_args(argv)
    if args.baseline:
        print(
            "El alta histórica no está implementada. No se insertó ni se ejecutó nada.",
            file=sys.stderr,
        )
        return 2
    if args.apply and not args.confirm_host.strip():
        print(
            "Para aplicar hace falta --confirm-host <host> y debe coincidir con el host real.",
            file=sys.stderr,
        )
        return 2
    host = database_host()
    if args.apply:
        confirmed = args.confirm_host.strip().casefold()
        if not host or confirmed != host:
            print(
                f"El host confirmado {args.confirm_host.strip()!r} no coincide con {host or 'sin host'!r}.",
                file=sys.stderr,
            )
            return 2
        return apply_pending()
    return print_status(host)


def print_status(host: str) -> int:
    files = migration_files()
    print(f"Migraciones en disco: {len(files)}.")
    if host not in _LOCAL_HOSTS:
        shown = host or "sin host"
        print(f"No se consulta la base: el host es {shown!r}. Nada se aplicó.")
        for item in files:
            print(f"{item.number:03d} {item.path.name} {_migration_state(item, {}, consulted=False)}")
        return 0
    print(f"Host local {host}. Nada se aplicó.")
    try:
        registry = load_registry(get_engine(process="migrator"))
    except RegistryMissing:
        print("La tabla ops.schema_migration no existe.")
        for item in files:
            print(f"{item.number:03d} {item.path.name} {_migration_state(item, {}, consulted=True)}")
        return 0
    except RegistryReadError as error:
        print(f"No se aplica nada. {error}", file=sys.stderr)
        return 1
    mismatches = checksum_mismatches(files, registry)
    for item in files:
        print(f"{item.number:03d} {item.path.name} {_migration_state(item, registry, consulted=True)}")
    for line in mismatches:
        print(line)
    return 1 if mismatches else 0


def _migration_state(
    item: MigrationFile,
    registry: dict[int, str],
    *,
    consulted: bool,
) -> str:
    if item.number < _FIRST_MANAGED_NUMBER:
        return "histórica, sin registrar"
    if not consulted:
        return "sin consultar"
    stored = registry.get(item.number)
    if stored is None:
        return "pendiente"
    if stored != item.checksum:
        return "checksum distinto"
    return "aplicada"


def checksum_mismatches(files: list[MigrationFile], registry: dict[int, str]) -> list[str]:
    """Archivos ya registrados cuyo contenido ya no coincide."""
    lines: list[str] = []
    for item in files:
        if item.number < _FIRST_MANAGED_NUMBER:
            continue
        stored = registry.get(item.number)
        if stored is not None and stored != item.checksum:
            lines.append(f"{item.number:03d} {item.path.name} checksum distinto")
    return lines


def load_registry(engine: object) -> dict[int, str]:
    """Lee número y checksum. Distingue tabla ausente de cualquier otro fallo."""
    try:
        with engine.connect() as connection:  # type: ignore[attr-defined]
            result = connection.execute(
                text("SELECT number, checksum FROM ops.schema_migration")
            )
            found: dict[int, str] = {}
            for row in result:
                found[_row_number(row)] = _row_checksum(row)
            return found
    except Exception as error:
        if _is_missing_registry(error):
            raise RegistryMissing("La tabla ops.schema_migration no existe.") from error
        raise RegistryReadError(f"No se pudo leer ops.schema_migration: {error}") from error


def apply_pending() -> int:
    """Aplica cada archivo pendiente en su propia transacción."""
    engine = get_engine(process="migrator")
    try:
        registry = load_registry(engine)
    except RegistryMissing:
        registry = {}
    except RegistryReadError as error:
        print(f"No se aplica nada. {error}", file=sys.stderr)
        return 1
    files = migration_files()
    mismatches = checksum_mismatches(files, registry)
    if mismatches:
        for line in mismatches:
            print(line, file=sys.stderr)
        print("No se aplica nada.", file=sys.stderr)
        return 1
    for item in files:
        if item.number < _FIRST_MANAGED_NUMBER or item.number in registry:
            continue
        try:
            apply_one(engine, parse_migration(item))
        except Exception as error:
            print(
                f"Se detuvo en {item.path.name}. Las anteriores quedan aplicadas. {error}",
                file=sys.stderr,
            )
            return 1
    return 0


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


def _row_checksum(row: object) -> str:
    mapping = getattr(row, "_mapping", None)
    if mapping is not None and "checksum" in mapping:
        return str(mapping["checksum"])
    if hasattr(row, "checksum"):
        return str(row.checksum)
    return str(tuple(row)[1])  # type: ignore[arg-type]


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
