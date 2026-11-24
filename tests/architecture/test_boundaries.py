"""Boundary checks for the target architecture.

Each rule has a failing fixture and a passing fixture under tmp_path.
The repository scan must match legacy_exceptions.txt exactly.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from analyzer import FROZEN_MIGRATION_NUMBERS, Finding, analyze

_REPO = _HERE.parents[1]
_EXCEPTIONS = _HERE / "legacy_exceptions.txt"

_ENGINE_SOURCE = """
from sqlalchemy import create_engine as ce
import sqlalchemy

def build():
    return sqlalchemy.create_engine("sqlite://"), ce("sqlite://")
"""


def _write(root: Path, relative: str, source: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def _of(root: Path, rule: str) -> set[Finding]:
    return {item for item in analyze(root) if item.rule == rule}


def _load_exceptions() -> set[Finding]:
    findings: set[Finding] = set()
    for raw in _EXCEPTIONS.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        rule, path, element = [part.strip() for part in line.split("|")]
        findings.add(Finding(rule, path, element))
    return findings


def test_domain_forbidden_import_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/quotes/domain/quote.py",
        "import fastapi\nimport pandas\nimport redis\nimport requests\nimport anthropic\n"
        "from sqlalchemy.orm import Session\n",
    )
    _write(tmp_path, "services/automations/demo/domain/box.py", "import pandas\n")
    found = _of(tmp_path, "domain_import")
    quote = "qct/modules/quotes/domain/quote.py"
    for element in ("fastapi", "pandas", "redis", "requests", "anthropic", "sqlalchemy"):
        assert Finding("domain_import", quote, element) in found
    assert Finding("domain_import", "services/automations/demo/domain/box.py", "pandas") in found


def test_domain_clean_import_passes(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/quotes/domain/quote.py",
        "from dataclasses import dataclass\nfrom qct.shared.ports import UnitOfWork\n",
    )
    assert _of(tmp_path, "domain_import") == set()


def test_application_sql_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/quotes/application/commands/create_local_quote.py",
        'QUERY = "SELECT id FROM quotes.freight_quote"\n',
    )
    found = _of(tmp_path, "application_boundary")
    assert Finding(
        "application_boundary",
        "qct/modules/quotes/application/commands/create_local_quote.py",
        "sql",
    ) in found


def test_application_external_client_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "services/automations/demo/application/run.py",
        "import requests\n",
    )
    found = _of(tmp_path, "application_boundary")
    assert Finding(
        "application_boundary",
        "services/automations/demo/application/run.py",
        "requests",
    ) in found


def test_application_core_import_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/quotes/application/commands/create_local_quote.py",
        "from qct.core.db.unit_of_work import SqlUnitOfWork\n",
    )
    found = _of(tmp_path, "application_boundary")
    assert Finding(
        "application_boundary",
        "qct/modules/quotes/application/commands/create_local_quote.py",
        "qct.core.db",
    ) in found


def test_application_shared_port_passes(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/quotes/application/commands/create_local_quote.py",
        "from qct.shared.ports import UnitOfWork\n",
    )
    assert _of(tmp_path, "application_boundary") == set()


def test_module_internal_import_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/finance/application/commands/bill.py",
        "from qct.modules.quotes.domain.quote import LocalQuote\n",
    )
    found = _of(tmp_path, "module_internal_import")
    assert Finding(
        "module_internal_import",
        "qct/modules/finance/application/commands/bill.py",
        "qct.modules.quotes.domain.quote",
    ) in found


def test_module_api_import_passes(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/finance/application/commands/bill.py",
        "from qct.modules.quotes.api import create_local_quote\n"
        "from qct.modules.quotes import api\n",
    )
    assert _of(tmp_path, "module_internal_import") == set()


def test_core_import_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/core/http/client.py",
        "import qct.modules.quotes.api\n"
        "from api.app.main import app\n"
        "from services.database import get_engine\n",
    )
    found = _of(tmp_path, "core_import")
    path = "qct/core/http/client.py"
    assert Finding("core_import", path, "qct.modules") in found
    assert Finding("core_import", path, "api") in found
    assert Finding("core_import", path, "services") in found


def test_core_import_passes(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/core/db/unit_of_work.py",
        "import sqlalchemy\nfrom qct.shared.ports import UnitOfWork\n",
    )
    assert _of(tmp_path, "core_import") == set()


def test_create_engine_alias_and_attribute_fail(tmp_path: Path) -> None:
    _write(tmp_path, "services/new_engine.py", _ENGINE_SOURCE)
    found = _of(tmp_path, "create_engine")
    assert Finding("create_engine", "services/new_engine.py", "create_engine") in found


def test_create_engine_inside_core_db_passes(tmp_path: Path) -> None:
    _write(tmp_path, "qct/core/db/engine.py", _ENGINE_SOURCE)
    assert _of(tmp_path, "create_engine") == set()


def test_ddl_in_python_fails(tmp_path: Path) -> None:
    _write(tmp_path, "services/new_schema.py", 'STMT = "CREATE TABLE demo (id int)"\n')
    found = _of(tmp_path, "ddl")
    assert Finding("ddl", "services/new_schema.py", "CREATE TABLE") in found


def test_select_without_ddl_passes(tmp_path: Path) -> None:
    _write(tmp_path, "services/read_only.py", 'STMT = "SELECT id FROM demo"\n')
    assert _of(tmp_path, "ddl") == set()


def test_duplicate_migration_from_112_fails(tmp_path: Path) -> None:
    _write(tmp_path, "scripts/112_a.sql", "-- a\n")
    _write(tmp_path, "scripts/112_b.sql", "-- b\n")
    found = _of(tmp_path, "migration_duplicate")
    assert Finding("migration_duplicate", "scripts/112_a.sql", "112") in found
    assert Finding("migration_duplicate", "scripts/112_b.sql", "112") in found


def test_unique_migration_from_112_passes(tmp_path: Path) -> None:
    _write(tmp_path, "scripts/112_one.sql", "-- one\n")
    _write(tmp_path, "scripts/113_two.sql", "-- two\n")
    assert _of(tmp_path, "migration_duplicate") == set()


def test_legacy_api_import_outside_http_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/quotes/interface/jobs.py",
        "from api.app.dependencies import require_page_access\n",
    )
    found = _of(tmp_path, "legacy_api_import")
    assert Finding(
        "legacy_api_import",
        "qct/modules/quotes/interface/jobs.py",
        "api.app.dependencies",
    ) in found


def test_legacy_api_other_module_in_http_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/quotes/interface/http.py",
        "from api.app.services.quotes import list_quotes\n",
    )
    found = _of(tmp_path, "legacy_api_import")
    assert Finding(
        "legacy_api_import",
        "qct/modules/quotes/interface/http.py",
        "api.app.services.quotes",
    ) in found


def test_legacy_api_dependencies_in_http_passes(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "qct/modules/quotes/interface/http.py",
        "from api.app.dependencies import require_page_access\n",
    )
    _write(
        tmp_path,
        "services/automations/demo/interface/http.py",
        "from api.app.dependencies import require_page_access\n",
    )
    assert _of(tmp_path, "legacy_api_import") == set()


def test_services_import_of_api_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "services/etl/new_sync.py",
        "from api.app.services.finance.snapshot_service import build\n",
    )
    found = _of(tmp_path, "services_imports_api")
    assert Finding(
        "services_imports_api",
        "services/etl/new_sync.py",
        "api.app.services.finance.snapshot_service",
    ) in found


def test_services_without_api_import_passes(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "services/etl/local_job.py",
        "from services.database import get_engine\n",
    )
    assert _of(tmp_path, "services_imports_api") == set()


def test_scanner_ignores_cursor_venv_and_data(tmp_path: Path) -> None:
    _write(tmp_path, ".cursor/rules/bad.py", "from sqlalchemy import create_engine\n")
    _write(tmp_path, "api/venv/hidden.py", "from sqlalchemy import create_engine\n")
    _write(tmp_path, "services/data/hidden.py", 'SQL = "CREATE TABLE t (id int)"\n')
    _write(tmp_path, "scripts/logs/112_a.sql", "-- a\n")
    _write(tmp_path, "scripts/logs/112_b.sql", "-- b\n")
    assert analyze(tmp_path) == set()


def test_repository_matches_exception_list() -> None:
    found = analyze(_REPO)
    listed = _load_exceptions()
    unexpected = sorted(found - listed)
    stale = sorted(listed - found)
    assert not unexpected and not stale, (
        "violaciones nuevas:\n"
        + "\n".join(item.format() for item in unexpected)
        + "\nexcepciones sin violación:\n"
        + "\n".join(item.format() for item in stale)
    )


def test_migration_exceptions_stay_historical() -> None:
    numbers = {
        item.element
        for item in _load_exceptions()
        if item.rule == "migration_duplicate"
    }
    assert numbers <= FROZEN_MIGRATION_NUMBERS
    fresh = [
        item
        for item in analyze(_REPO)
        if item.rule == "migration_duplicate" and int(item.element) >= 112
    ]
    assert fresh == []
