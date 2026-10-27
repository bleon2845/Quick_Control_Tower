"""Business Line heatmap: deal count + amount per BDM × BL."""

from __future__ import annotations

import pandas as pd

from services.commercial_kpi_matrix import (
    build_owner_line_heatmap,
    build_owner_line_heatmap_export,
)


def test_owner_line_heatmap_count_and_amount():
    pool = pd.DataFrame(
        [
            {"owner_name": "Alice", "business_line_normalized": "FTL", "amount": 1000},
            {"owner_name": "Alice", "business_line_normalized": "FTL", "amount": 500},
            {"owner_name": "Alice", "business_line_normalized": "LTL", "amount": 200},
            {"owner_name": "Bob", "business_line_normalized": "LOCAL", "amount": 300},
        ]
    )
    matrix = build_owner_line_heatmap(pool)
    assert matrix["owners"][0] == "Alice"
    assert "FTL" in matrix["businessLines"]
    ftl = matrix["businessLines"].index("FTL")
    ltl = matrix["businessLines"].index("LTL")
    local = matrix["businessLines"].index("LOCAL")
    assert matrix["counts"][0][ftl] == 2
    assert matrix["amounts"][0][ftl] == 1500
    assert matrix["counts"][0][ltl] == 1
    assert matrix["amounts"][0][ltl] == 200
    bob = matrix["owners"].index("Bob")
    assert matrix["counts"][bob][local] == 1
    assert matrix["amounts"][bob][local] == 300


def test_owner_line_heatmap_empty():
    matrix = build_owner_line_heatmap(pd.DataFrame())
    assert matrix["owners"] == []
    assert matrix["counts"] == []
    assert "LOCAL" in matrix["businessLines"]


def test_owner_line_heatmap_export_has_amount_columns():
    matrix = {
        "owners": ["Alice"],
        "businessLines": ["FTL", "LTL"],
        "counts": [[2, 1]],
        "amounts": [[1500.0, 200.0]],
    }
    df = build_owner_line_heatmap_export(matrix)
    assert list(df.columns) == ["Comercial", "FTL", "FTL Amount", "LTL", "LTL Amount"]
    assert int(df.loc[0, "FTL"]) == 2
    assert float(df.loc[0, "FTL Amount"]) == 1500.0
