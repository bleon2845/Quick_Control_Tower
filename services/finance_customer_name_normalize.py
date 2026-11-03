"""Normalización de nombres de cliente y comerciales (BDM)."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

import pandas as pd

# Alias explícitos de comerciales (variantes conocidas → canónico).
BDM_EXPLICIT_ALIASES: dict[str, str] = {
    "JUA ROJAS": "JUAN ROJAS",
}

# Variantes de cliente que deben unificarse en Finances (espacio vs coma, etc.).
CUSTOMER_NAME_ALIASES: dict[str, str] = {
    "TAGGART INTERNATIONAL LTD": "TAGGART INTERNATIONAL,LTD",
    "BIONATUR PLASTIC BAGS": "BIONATUR PLASTIC BAGS LLC",
}


def _clean_name(name: object) -> str:
    return " ".join(str(name or "").replace("\u00a0", " ").upper().split())


def customer_name_lookup_key(name: object) -> str:
    """Clave estable para match de catálogo (mayúsculas, sin puntuación)."""
    collapsed = canonicalize_customer_name(name)
    return re.sub(r"[^A-Z0-9]+", " ", collapsed.upper()).strip()


def canonicalize_customer_name(name: object) -> str:
    """Unifica espacios/NBSP y alias conocidos sin cambiar el resto de nombres."""
    collapsed = " ".join(str(name or "").replace("\u00a0", " ").split())
    if not collapsed:
        return ""
    alias = CUSTOMER_NAME_ALIASES.get(collapsed.upper())
    if alias:
        return alias
    return collapsed


def _names_similar(left: str, right: str) -> bool:
    if left == right:
        return True
    if SequenceMatcher(None, left, right).ratio() >= 0.88:
        return True

    left_parts = left.split()
    right_parts = right.split()
    if len(left_parts) < 2 or len(right_parts) < 2:
        return False
    if left_parts[-1] != right_parts[-1]:
        return False

    first_left = left_parts[0]
    first_right = right_parts[0]
    if first_left == first_right:
        return True
    if first_left.startswith(first_right) or first_right.startswith(first_left):
        return abs(len(first_left) - len(first_right)) <= 2
    return False


def _pick_canonical_name(names: set[str]) -> str:
    return max(names, key=lambda value: (len(value), value))


def build_customer_name_canonical_map(names: list[str]) -> dict[str, str]:
    """Agrupa variantes (p. ej. JUA ROJAS / JUAN ROJAS) y elige el nombre más completo."""
    cleaned = {_clean_name(name) for name in names if _clean_name(name)}
    if not cleaned:
        return {}

    groups: list[set[str]] = []
    for name in sorted(cleaned, key=lambda value: (-len(value), value)):
        matched = False
        for group in groups:
            if any(_names_similar(name, member) for member in group):
                group.add(name)
                matched = True
                break
        if not matched:
            groups.append({name})

    canonical_map: dict[str, str] = {}
    for group in groups:
        canonical = _pick_canonical_name(group)
        for name in group:
            canonical_map[name] = canonical
    return canonical_map


def _resolve_canonical_name(
    value: object,
    canonical_map: dict[str, str],
    *,
    explicit_aliases: dict[str, str] | None = None,
) -> str:
    cleaned = _clean_name(value)
    aliases = explicit_aliases or {}
    if cleaned in aliases:
        return aliases[cleaned]
    return canonical_map.get(cleaned, cleaned)


def normalize_commercial_bdm_name(
    value: object,
    *,
    canonical_map: dict[str, str] | None = None,
) -> str:
    """Normaliza nombre de comercial (BDM); p. ej. JUA ROJAS → JUAN ROJAS."""
    cleaned = _clean_name(value)
    if not cleaned:
        return ""
    if cleaned in BDM_EXPLICIT_ALIASES:
        return BDM_EXPLICIT_ALIASES[cleaned]
    if canonical_map:
        return canonical_map.get(cleaned, cleaned)
    return cleaned


def _apply_name_column_normalization(
    df: pd.DataFrame,
    *,
    name_column: str,
    explicit_aliases: dict[str, str] | None = None,
) -> pd.DataFrame:
    if name_column not in df.columns:
        return df
    working = df.copy()
    raw_names = working[name_column].astype(str).tolist()
    canonical_map = build_customer_name_canonical_map(raw_names)
    working[name_column] = working[name_column].map(
        lambda value: _resolve_canonical_name(
            value,
            canonical_map,
            explicit_aliases=explicit_aliases,
        )
    )
    return working


def _consolidate_normalized_rows(df: pd.DataFrame) -> pd.DataFrame:
    group_cols = [
        col
        for col in ("name_customer", "bdm", "year", "month", "business_line")
        if col in df.columns
    ]
    if not group_cols:
        return df

    if "new_customers_count" in df.columns:
        working = df.copy()
        working["new_customers_count"] = pd.to_numeric(
            working["new_customers_count"],
            errors="coerce",
        ).fillna(0)
        agg: dict[str, str] = {"new_customers_count": "sum"}
        if "amount" in working.columns:
            working["amount"] = pd.to_numeric(working["amount"], errors="coerce").fillna(0)
            agg["amount"] = "sum"
        for col in ("customers_pct_mom", "amount_pct_mom", "assigned_bdm"):
            if col in working.columns:
                agg[col] = "first"
        return working.groupby(group_cols, as_index=False, dropna=False).agg(agg)

    if "amount" in df.columns:
        working = df.copy()
        working["amount"] = pd.to_numeric(working["amount"], errors="coerce").fillna(0)
        agg = {"amount": "sum"}
        if "assigned_bdm" in working.columns:
            agg["assigned_bdm"] = "first"
        return working.groupby(group_cols, as_index=False, dropna=False).agg(agg)

    return df.drop_duplicates(group_cols).reset_index(drop=True)


def normalize_customer_names_in_df(
    df: pd.DataFrame,
    *,
    name_column: str = "name_customer",
) -> pd.DataFrame:
    """Unifica nombres similares y consolida montos duplicados."""
    if df.empty or name_column not in df.columns:
        return df

    working = _apply_name_column_normalization(df, name_column=name_column)
    return _consolidate_normalized_rows(working)


def _preferred_customer_display_name(names: list[str]) -> str:
    cleaned = [canonicalize_customer_name(name) for name in names]
    cleaned = [name for name in cleaned if name]
    if not cleaned:
        return ""
    mixed = [name for name in cleaned if any(ch.islower() for ch in name)]
    return mixed[0] if mixed else cleaned[0]


def _unify_customer_name_spellings(df: pd.DataFrame) -> pd.DataFrame:
    if "name_customer" not in df.columns:
        return df
    working = df.copy()
    preferred: dict[str, str] = {}
    for raw in working["name_customer"].tolist():
        canon = canonicalize_customer_name(raw)
        key = customer_name_lookup_key(canon)
        if not key:
            continue
        preferred[key] = _preferred_customer_display_name(
            [preferred.get(key, ""), canon]
        )
    working["name_customer"] = working["name_customer"].map(
        lambda value: preferred.get(
            customer_name_lookup_key(value),
            canonicalize_customer_name(value),
        )
    )
    return working


def normalize_newcustomer_records_df(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza cliente y BDM, consolidando filas duplicadas."""
    if df.empty:
        return df

    working = _unify_customer_name_spellings(df)
    if "bdm" in working.columns:
        bdm_map = build_customer_name_canonical_map(
            working["bdm"].astype(str).tolist()
        )
        for alias, canonical in BDM_EXPLICIT_ALIASES.items():
            bdm_map[alias] = canonical
        working["bdm"] = working["bdm"].map(
            lambda value: _resolve_canonical_name(
                value,
                bdm_map,
                explicit_aliases=BDM_EXPLICIT_ALIASES,
            )
        )
    return _consolidate_normalized_rows(working)
