"""Falla si YMS usa tokens cabina-th-* o roots Cabina con th-bg/th-tx."""

from __future__ import annotations

import unittest
from pathlib import Path

YMS_ROOT = Path(__file__).resolve().parents[1] / "web" / "src" / "features" / "yms"
FORBIDDEN = "cabina-th-"


class YmsDesignTokenTests(unittest.TestCase):
    def test_no_cabina_th_tokens(self) -> None:
        hits: list[str] = []
        for path in YMS_ROOT.rglob("*"):
            if path.suffix not in {".ts", ".tsx"}:
                continue
            text = path.read_text(encoding="utf-8")
            if FORBIDDEN in text:
                rel = path.relative_to(YMS_ROOT.parent.parent.parent)
                for index, line in enumerate(text.splitlines(), start=1):
                    if FORBIDDEN in line:
                        hits.append(f"{rel}:{index}: {line.strip()}")
        self.assertEqual(hits, [], "tokens cabina-th-* inválidos:\n" + "\n".join(hits))

    def test_cabina_page_roots_use_cabina_surface(self) -> None:
        hits: list[str] = []
        for path in YMS_ROOT.rglob("*"):
            if path.suffix not in {".ts", ".tsx"}:
                continue
            text = path.read_text(encoding="utf-8")
            rel = path.relative_to(YMS_ROOT.parent.parent.parent)
            for index, line in enumerate(text.splitlines(), start=1):
                if 'data-theme="cabina"' not in line:
                    continue
                if "bg-cabina-bg" not in line or "text-cabina-t1" not in line:
                    hits.append(f"{rel}:{index}: falta bg-cabina-bg/text-cabina-t1 → {line.strip()}")
                if "bg-th-bg" in line or "text-th-tx" in line:
                    hits.append(f"{rel}:{index}: th en raíz Cabina → {line.strip()}")
        self.assertEqual(
            hits,
            [],
            "raíces data-theme=cabina inválidas:\n" + "\n".join(hits),
        )


if __name__ == "__main__":
    unittest.main()
