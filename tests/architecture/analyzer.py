"""Architecture boundary scanner.

Pure AST and filename analysis. It does not import the application and does not
open a database connection. Scan roots are ``qct/``, ``api/``, ``services/`` and
``scripts/`` when those directories exist.
"""

from __future__ import annotations

import ast
import os
import re
from dataclasses import dataclass
from pathlib import Path

SCAN_ROOTS = ("qct", "api", "services", "scripts")
EXCLUDED_DIRS = {
    "venv",
    ".venv",
    "pgdata",
    "node_modules",
    "__pycache__",
    "logs",
    "data",
    "mailpit-data",
    "redis-data",
    "job-uploads",
    ".git",
}
LAYERS = {"domain", "application", "infrastructure", "interface"}
FORBIDDEN_DOMAIN_MODULES = {
    "fastapi",
    "sqlalchemy",
    "pandas",
    "redis",
    "requests",
    "anthropic",
}
FROZEN_MIGRATION_NUMBERS = frozenset(
    {"031", "043", "044", "050", "051", "059", "070", "071", "072", "074"}
)
MIGRATION_NAME = re.compile(r"^(\d+)_.*\.sql$", re.IGNORECASE)

_DDL_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bcreate\s+(?:unique\s+)?index\b", re.IGNORECASE), "CREATE INDEX"),
    (
        re.compile(
            r"\bcreate\s+(?:temp(?:orary)?\s+|unlogged\s+)?table\b",
            re.IGNORECASE,
        ),
        "CREATE TABLE",
    ),
    (re.compile(r"\bcreate\s+schema\b", re.IGNORECASE), "CREATE SCHEMA"),
    (
        re.compile(r"\bcreate\s+(?:or\s+replace\s+)?materialized\s+view\b", re.IGNORECASE),
        "CREATE MATERIALIZED VIEW",
    ),
    (
        re.compile(r"\bcreate\s+(?:or\s+replace\s+)?view\b", re.IGNORECASE),
        "CREATE VIEW",
    ),
    (re.compile(r"\bcreate\s+sequence\b", re.IGNORECASE), "CREATE SEQUENCE"),
    (
        re.compile(r"\bcreate\s+type\s+[\"']?[A-Za-z_][\w.]*[\"']?\s+as\b", re.IGNORECASE),
        "CREATE TYPE",
    ),
    (re.compile(r"\balter\s+table\b", re.IGNORECASE), "ALTER TABLE"),
    (re.compile(r"\bdrop\s+table\b", re.IGNORECASE), "DROP TABLE"),
    (re.compile(r"\bdrop\s+index\b", re.IGNORECASE), "DROP INDEX"),
    (re.compile(r"\bdrop\s+schema\b", re.IGNORECASE), "DROP SCHEMA"),
    (
        re.compile(r"\bdrop\s+materialized\s+view\b", re.IGNORECASE),
        "DROP MATERIALIZED VIEW",
    ),
    (re.compile(r"\bdrop\s+view\b", re.IGNORECASE), "DROP VIEW"),
    (re.compile(r"\btruncate\s+(?:table\b|only\b|[a-z_\"][\w.]*)", re.IGNORECASE), "TRUNCATE"),
)
_SQL_STATEMENT = re.compile(
    r"\b(?:select|insert|update|delete|merge)\b[\s\S]{0,200}\b(?:from|into|set|values|where|join)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, order=True)
class Finding:
    rule: str
    path: str
    element: str

    def format(self) -> str:
        return f"{self.rule} | {self.path} | {self.element}"


def analyze(root: Path) -> set[Finding]:
    """Return every boundary violation under the scan roots of ``root``."""
    findings: set[Finding] = set()
    migration_files: list[tuple[str, int]] = []
    for base_name in SCAN_ROOTS:
        base = root / base_name
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [name for name in dirnames if name not in EXCLUDED_DIRS]
            directory = Path(dirpath)
            for filename in filenames:
                path = directory / filename
                relative = path.relative_to(root).as_posix()
                if filename.endswith(".py"):
                    findings.update(_analyze_python(path, relative))
                elif base_name == "scripts":
                    match = MIGRATION_NAME.match(filename)
                    if match:
                        migration_files.append((relative, int(match.group(1))))
    findings.update(_duplicate_migrations(migration_files))
    return findings


def _analyze_python(path: Path, relative: str) -> set[Finding]:
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        source = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {Finding("syntax", relative, "SyntaxError")}
    findings: set[Finding] = set()
    imports = _imported_modules(tree)
    layer = _layer(relative)
    if layer == "domain":
        findings.update(_domain_imports(relative, imports))
    if layer == "application":
        findings.update(_application_boundary(relative, tree, imports))
    findings.update(_module_internals(relative, tree))
    if _is_core(relative):
        findings.update(_core_imports(relative, imports))
    if _references_create_engine(tree) and not _is_core_db(relative):
        findings.add(Finding("create_engine", relative, "create_engine"))
    for element in _ddl_elements_in_tree(tree):
        findings.add(Finding("ddl", relative, element))
    findings.update(_legacy_api_imports(relative, imports))
    findings.update(_services_imports_api(relative, imports))
    return findings


def _layer(relative: str) -> str | None:
    parts = tuple(relative.split("/"))
    if len(parts) >= 4 and parts[0] == "qct" and parts[1] == "modules" and parts[3] in LAYERS:
        return parts[3]
    if (
        len(parts) >= 4
        and parts[0] == "services"
        and parts[1] == "automations"
        and parts[3] in LAYERS
    ):
        return parts[3]
    return None


def _is_core(relative: str) -> bool:
    parts = relative.split("/")
    return len(parts) >= 3 and parts[0] == "qct" and parts[1] == "core"


def _is_core_db(relative: str) -> bool:
    parts = relative.split("/")
    return len(parts) >= 4 and parts[0] == "qct" and parts[1] == "core" and parts[2] == "db"


def _is_new_code(relative: str) -> bool:
    parts = relative.split("/")
    if parts and parts[0] == "qct":
        return True
    return _layer(relative) is not None


def _is_http_interface(relative: str) -> bool:
    parts = relative.split("/")
    return len(parts) >= 2 and parts[-2] == "interface" and parts[-1] == "http.py"


def _imported_modules(tree: ast.AST) -> list[str]:
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.append(node.module)
    return modules


def _top_module(module: str) -> str:
    return module.split(".", 1)[0]


def _domain_imports(relative: str, imports: list[str]) -> set[Finding]:
    findings: set[Finding] = set()
    for module in imports:
        top = _top_module(module)
        if top in FORBIDDEN_DOMAIN_MODULES:
            findings.add(Finding("domain_import", relative, top))
    return findings


def _application_boundary(relative: str, tree: ast.AST, imports: list[str]) -> set[Finding]:
    findings: set[Finding] = set()
    for module in imports:
        top = _top_module(module)
        if top in FORBIDDEN_DOMAIN_MODULES:
            findings.add(Finding("application_boundary", relative, top))
        if module == "qct.core" or module.startswith("qct.core."):
            element = "qct.core.db" if module == "qct.core.db" or module.startswith("qct.core.db.") else "qct.core"
            findings.add(Finding("application_boundary", relative, element))
    if any(_SQL_STATEMENT.search(value) or _ddl_elements(value) for value in _code_strings(tree)):
        findings.add(Finding("application_boundary", relative, "sql"))
    return findings


def _module_internals(relative: str, tree: ast.AST) -> set[Finding]:
    current = _own_module(relative)
    if current is None:
        return set()
    findings: set[Finding] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                element = _illegal_cross_module(alias.name, current)
                if element:
                    findings.add(Finding("module_internal_import", relative, element))
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            findings.update(_illegal_from_import(node, relative, current))
    return findings


def _own_module(relative: str) -> str | None:
    parts = relative.split("/")
    if len(parts) >= 3 and parts[0] == "qct" and parts[1] == "modules":
        return parts[2]
    return None


def _illegal_cross_module(module: str, current: str) -> str | None:
    prefix = "qct.modules."
    if not module.startswith(prefix):
        return None
    rest = module[len(prefix):]
    other = rest.split(".", 1)[0]
    if not other or other == current:
        return None
    allowed = f"qct.modules.{other}.api"
    if module == allowed or module.startswith(allowed + "."):
        return None
    return module


def _illegal_from_import(node: ast.ImportFrom, relative: str, current: str) -> set[Finding]:
    module = node.module or ""
    direct = _illegal_cross_module(module, current)
    if direct is None and not module.startswith("qct.modules."):
        return set()
    other = module[len("qct.modules."):].split(".", 1)[0] if module.startswith("qct.modules.") else ""
    if not other or other == current:
        return set()
    allowed = f"qct.modules.{other}.api"
    if module == allowed or module.startswith(allowed + "."):
        return set()
    if module == f"qct.modules.{other}":
        findings: set[Finding] = set()
        for alias in node.names:
            if alias.name != "api":
                findings.add(
                    Finding("module_internal_import", relative, f"qct.modules.{other}.{alias.name}")
                )
        return findings
    if direct:
        return {Finding("module_internal_import", relative, direct)}
    return set()


def _core_imports(relative: str, imports: list[str]) -> set[Finding]:
    findings: set[Finding] = set()
    for module in imports:
        if module == "qct.modules" or module.startswith("qct.modules."):
            findings.add(Finding("core_import", relative, "qct.modules"))
        elif _top_module(module) == "api":
            findings.add(Finding("core_import", relative, "api"))
        elif _top_module(module) == "services":
            findings.add(Finding("core_import", relative, "services"))
    return findings


def _services_imports_api(relative: str, imports: list[str]) -> set[Finding]:
    if not relative.startswith("services/"):
        return set()
    findings: set[Finding] = set()
    for module in imports:
        if _top_module(module) == "api":
            findings.add(Finding("services_imports_api", relative, module))
    return findings


def _legacy_api_imports(relative: str, imports: list[str]) -> set[Finding]:
    if not _is_new_code(relative):
        return set()
    findings: set[Finding] = set()
    http = _is_http_interface(relative)
    for module in imports:
        if _top_module(module) != "api":
            continue
        if http and module == "api.app.dependencies":
            continue
        findings.add(Finding("legacy_api_import", relative, module))
    return findings


def _references_create_engine(tree: ast.AST) -> bool:
    sqlalchemy_names: set[str] = set()
    engine_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "sqlalchemy" or alias.name.startswith("sqlalchemy."):
                    sqlalchemy_names.add(alias.asname or alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.module and (
            node.module == "sqlalchemy" or node.module.startswith("sqlalchemy.")
        ):
            for alias in node.names:
                if alias.name == "create_engine":
                    engine_names.add(alias.asname or alias.name)
    if engine_names:
        return True
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr != "create_engine":
            continue
        if _rooted_at(node.func.value, sqlalchemy_names):
            return True
    return False


def _rooted_at(node: ast.AST, names: set[str]) -> bool:
    current = node
    while isinstance(current, ast.Attribute):
        current = current.value
    return isinstance(current, ast.Name) and current.id in names


def _docstring_ids(tree: ast.AST) -> set[int]:
    skipped: set[int] = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if not isinstance(body, list) or not body:
            continue
        first = body[0]
        if isinstance(first, ast.Expr) and isinstance(first.value, (ast.Constant, ast.JoinedStr)):
            if isinstance(first.value, ast.Constant) and not isinstance(first.value.value, str):
                continue
            skipped.add(id(first.value))
    return skipped


def _code_strings(tree: ast.AST) -> list[str]:
    skipped = _docstring_ids(tree)
    values: list[str] = []
    for node in ast.walk(tree):
        if id(node) in skipped:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            values.append(node.value)
        elif isinstance(node, ast.JoinedStr):
            parts: list[str] = []
            for value in node.values:
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    parts.append(value.value)
                else:
                    parts.append(" ")
            values.append("".join(parts))
    return values


def _ddl_elements(value: str) -> set[str]:
    found: set[str] = set()
    materialized = False
    for pattern, element in _DDL_PATTERNS:
        if not pattern.search(value):
            continue
        if element == "CREATE VIEW" and "CREATE MATERIALIZED VIEW" in found:
            continue
        if element == "DROP VIEW" and "DROP MATERIALIZED VIEW" in found:
            continue
        if element == "CREATE MATERIALIZED VIEW":
            materialized = True
        found.add(element)
    if materialized:
        found.discard("CREATE VIEW")
    if "DROP MATERIALIZED VIEW" in found:
        found.discard("DROP VIEW")
    return found


def _ddl_elements_in_tree(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for value in _code_strings(tree):
        found.update(_ddl_elements(value))
    return found


def _duplicate_migrations(files: list[tuple[str, int]]) -> set[Finding]:
    grouped: dict[int, list[str]] = {}
    for relative, number in files:
        grouped.setdefault(number, []).append(relative)
    findings: set[Finding] = set()
    for number, paths in grouped.items():
        if len(paths) < 2:
            continue
        element = f"{number:03d}" if number < 1000 else str(number)
        for relative in paths:
            findings.add(Finding("migration_duplicate", relative, element))
    return findings
