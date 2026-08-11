"""Generate hashed pip requirements locks for Docker --require-hashes (QCT-2026-15).

Prefer Python 3.11 (same as Docker images). On hosts with a newer Python where
pip-compile fails, use:

  docker run --rm -v "${PWD}:/app" -w /app python:3.11-slim-bookworm \\
    bash -c "pip install -q pip-tools && python scripts/generate_pip_hashes.py"

Writes:
  api/requirements.lock
  requirements.lock
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _compile(src: Path, dest: Path) -> None:
    cmd = [
        sys.executable,
        "-m",
        "piptools",
        "compile",
        "--generate-hashes",
        "--allow-unsafe",
        "--resolver=backtracking",
        "--output-file",
        str(dest),
        str(src),
    ]
    print("Running:", " ".join(cmd))
    subprocess.check_call(cmd, cwd=ROOT)


def _has_piptools() -> bool:
    try:
        import piptools  # noqa: F401

        return True
    except ImportError:
        return False


def main() -> int:
    if shutil.which("pip-compile") is None and not _has_piptools():
        print("Install pip-tools first: pip install pip-tools", file=sys.stderr)
        return 1
    _compile(ROOT / "api" / "requirements.txt", ROOT / "api" / "requirements.lock")
    _compile(ROOT / "requirements.txt", ROOT / "requirements.lock")
    print("Wrote hashed locks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
