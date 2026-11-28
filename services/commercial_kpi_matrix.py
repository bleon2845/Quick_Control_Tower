"""
Matrices comerciales (owner Ã lÃ­nea de negocio) desde `bigin_deal_analytics`.
"""

from __future__ import annotations

import calendar
import unicodedata
from typing import Literal

import numpy as np
import pandas as pd

from qct.modules.commercial.api import (
    REP_TARGET,
    deals_won_pct,
    monthly_owner_rates,
    normalize_probability_column,
)
from services.bigin_business_line import BUSINESS_LINE_COLUMNS


def _norm_stage_str(val: object) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return ""
    return " ".join(str(val).split()).strip()


def _fold_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


# Embudo abierto Bigin (orden operativo actual).
_OPEN_FUNNEL_STAGE_DEFINITIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "CONTACT",
        (
            "CONTACT",
            "Contact",
            "Contacts",
        ),
    ),
    (
        "PROSPECTING",
        (
            "PROSPECTING",
            "Prospecting",
            "Prospect",
        ),
    ),
    (
        "LOGISTICS COMPANIES QUOTES",
        (
            "LOGISTICS COMPANIES QUOTES",
            "Logistics Companies Quotes",
            "Logistics companies quotes",
        ),
    ),
    (
        "SHIPPERS QUOTES",
        (
            "SHIPPERS QUOTES",
            "SHIPPER QUOTES",
            "Shippers Quotes",
            "Shipper Quotes",
        ),
    ),
)

OPEN_FUNNEL_STAGES_DISPLAY: tuple[str, ...] = (
    "CONTACT",
    "PROSPECTING",
    "LOGISTICS COMPANIES QUOTES",
    "SHIPPERS QUOTES",
)


def _open_funnel_fold_lookup() -> dict[str, str]:
    m: dict[str, str] = {}
    for canon, variants in _OPEN_FUNNEL_STAGE_DEFINITIONS:
        for v in variants:
            m[_fold_accents(" ".join(v.split()).casefold())] = canon
    return m


_OPEN_FUNNEL_FOLD_LOOKUP: dict[str, str] = _open_funnel_fold_lookup()


def match_open_funnel_stage(stage_val: object) -> str | None:
    s = _norm_stage_str(stage_val)
    if not s:
        return None
    return _OPEN_FUNNEL_FOLD_LOOKUP.get(_fold_accents(s.casefold()))


WON_STAGES: frozenset[str] = frozenset(
    {"Cerrado ganado", "Closed Won", "CLOSED WON"}
)
LOST_STAGES: frozenset[str] = frozenset(
    {"Cerrado perdido", "Closed Lost", "CLOSED LOST"}
)

CLOSED_STAGES: frozenset[str] = frozenset(
    {
        "Cerrado ganado",
        "Cerrado perdido",
        "Closed Won",
        "Closed Lost",
        "CLOSED WON",
        "CLOSED LOST",
    }
)

_CLOSED_STAGE_KEYS_FOLD: frozenset[str] = frozenset(
    _fold_accents(s.casefold()) for s in CLOSED_STAGES
)
_WON_KEYS_FOLD: frozenset[str] = frozenset(_fold_accents(s.casefold()) for s in WON_STAGES)
_LOST_KEYS_FOLD: frozenset[str] = frozenset(_fold_accents(s.casefold()) for s in LOST_STAGES)

MONTH_OPTIONS_ENGLISH: tuple[str, ...] = ("Todos",) + tuple(calendar.month_name[i] for i in range(1, 13))


_ANALYTICS_BASE_COLS: tuple[str, ...] = (
    "zoho_id",
    "owner_name",
    "deal_name",
    "business_line_normalized",
    "stage",
    "amount",
    "created_time",
    "modified_time",
    "stage_modified_time",
)
_ANALYTICS_OPTIONAL_COLS: tuple[str, ...] = ("account_name", "probability", "closing_date")


def load_analytics_minimal_sql(*, include_optional: bool = True) -> str:
    cols = list(_ANALYTICS_BASE_COLS)
    if include_optional:
        cols.extend(_ANALYTICS_OPTIONAL_COLS)
    return f"SELECT {', '.join(cols)} FROM bigin_deal_analytics"


def apply_calendar_filters(
    df: pd.DataFrame,
    *,
    year: str,
    month: str,
    day: str,
    stages: list[str] | None,
) -> pd.DataFrame:
    """Filtra por aÃ±o/mes/dÃ­a de `created_time` (UTC) y opcionalmente por lista de `stage`."""
    if df.empty:
        return df
    out = df.copy()
    out["_ct"] = pd.to_datetime(out["created_time"], utc=True, errors="coerce")
    if year != "Todos":
        out = out[out["_ct"].dt.year == int(year)]
    if month != "Todos":
        month_num = list(calendar.month_name).index(month)
        out = out[out["_ct"].dt.month == month_num]
    if day != "Todos":
        out = out[out["_ct"].dt.day == int(day)]
    if stages:
        out = out[out["stage"].astype(str).isin(stages)]
    return out.drop(columns=["_ct"], errors="ignore")


def split_open_closed(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    if df.empty:
        return df.copy(), df.copy()
    sk = df["stage"].map(lambda v: _fold_accents(_norm_stage_str(v).casefold()))
    closed_mask = sk.isin(_CLOSED_STAGE_KEYS_FOLD)
    return df[~closed_mask].copy(), df[closed_mask].copy()


def _days_open_series(df: pd.DataFrame) -> pd.Series:
    now = pd.Timestamp.now(tz="UTC").normalize()
    ct = pd.to_datetime(df["created_time"], utc=True, errors="coerce")
    return (now - ct.dt.normalize()).dt.days


def _days_to_close_series(df: pd.DataFrame) -> pd.Series:
    ct = pd.to_datetime(df["created_time"], utc=True, errors="coerce")
    sm = pd.to_datetime(df["stage_modified_time"], utc=True, errors="coerce")
    return (sm.dt.normalize() - ct.dt.normalize()).dt.days


def build_owner_line_matrix(
    df: pd.DataFrame,
    *,
    days_mode: Literal["open", "closed"],
) -> pd.DataFrame:
    """
    Filas: un comercial por fila + TOTAL + fila de promedios por columna.
    Columnas: lÃ­neas de negocio + TOTAL + AVG_DAYS (por fila: promedio dÃ­as del comercial).
    """
    line_cols = list(BUSINESS_LINE_COLUMNS)

    if df.empty:
        return pd.DataFrame(columns=["OWNER"] + line_cols + ["TOTAL", "AVG_DAYS"])

    d = df.copy()
    d["owner_name"] = d["owner_name"].fillna("(sin owner)").astype(str).str.strip()
    d["owner_name"] = d["owner_name"].replace("", "(sin owner)")
    d["bl"] = d["business_line_normalized"].fillna("OTHER").astype(str).str.upper()
    d["bl"] = d["bl"].where(d["bl"].isin(line_cols), "OTHER")

    pivot = d.groupby(["owner_name", "bl"], dropna=False).size().unstack(fill_value=0)
    for c in line_cols:
        if c not in pivot.columns:
            pivot[c] = 0

    display_cols = list(line_cols)
    if "OTHER" in pivot.columns:
        if pivot["OTHER"].sum() > 0:
            display_cols = line_cols + ["OTHER"]
        else:
            pivot = pivot.drop(columns=["OTHER"], errors="ignore")

    pivot = pivot[[c for c in display_cols if c in pivot.columns]]

    for c in display_cols:
        pivot[c] = pivot[c].fillna(0).astype(int)

    pivot["TOTAL"] = pivot.sum(axis=1).astype(int)
    pivot = pivot.sort_index()

    if days_mode == "open":
        d["_days_metric"] = _days_open_series(d)
    else:
        d["_days_metric"] = _days_to_close_series(d)

    avg_owner = d.groupby("owner_name", dropna=False)["_days_metric"].mean().reindex(pivot.index)
    pivot["AVG_DAYS"] = avg_owner.round(1)

    out = pivot.reset_index().rename(columns={"owner_name": "OWNER"})

    total_row: dict[str, object] = {"OWNER": "TOTAL"}
    for c in display_cols:
        if c in pivot.columns:
            total_row[c] = int(pivot[c].sum())
    total_row["TOTAL"] = int(pivot["TOTAL"].sum())
    total_row["AVG_DAYS"] = (
        round(d["_days_metric"].mean(), 1) if d["_days_metric"].notna().any() else None
    )

    prom_row: dict[str, object] = {"OWNER": "PROMEDIO DÃAS (por columna)"}
    for c in display_cols:
        if c not in pivot.columns:
            prom_row[c] = None
            continue
        sub = d.loc[d["bl"] == c, "_days_metric"]
        prom_row[c] = round(sub.mean(), 1) if sub.notna().any() else None
    prom_row["TOTAL"] = None
    prom_row["AVG_DAYS"] = (
        round(d["_days_metric"].mean(), 1) if d["_days_metric"].notna().any() else None
    )

    out = pd.concat([out, pd.DataFrame([total_row]), pd.DataFrame([prom_row])], ignore_index=True)

    count_cols = [c for c in display_cols if c in out.columns] + ["TOTAL"]
    out[count_cols] = out[count_cols].astype(object)
    n_owner = len(pivot)
    for idx in range(n_owner):
        for col in count_cols:
            v = pd.to_numeric(out.loc[idx, col], errors="coerce")
            out.loc[idx, col] = int(v) if pd.notna(v) else 0
    ti = n_owner
    if ti < len(out):
        for col in count_cols:
            v = pd.to_numeric(out.loc[ti, col], errors="coerce")
            out.loc[ti, col] = int(v) if pd.notna(v) else 0
    pi = n_owner + 1
    if pi < len(out):
        for col in count_cols:
            out.loc[pi, col] = prom_row.get(col)

    return out


def style_commercial_matrix(df: pd.DataFrame) -> object:
    """Estilo corporativo oscuro + acentos amarillos en encabezados."""
    if df.empty:
        return df
    styler = df.style.set_properties(
        **{
            "background-color": "#1B1B1B",
            "color": "#F5F5F5",
            "border": "1px solid rgba(253, 212, 2, 0.18)",
            "text-align": "center",
            "font-size": "13px",
        }
    ).set_properties(
        subset=["OWNER"],
        **{
            "text-align": "left",
            "font-weight": "600",
        },
    )
    styler = styler.set_table_styles(
        [
            {
                "selector": "thead th",
                "props": [
                    ("background-color", "#111111"),
                    ("color", "#FDD402"),
                    ("font-weight", "700"),
                    ("border", "1px solid rgba(253, 212, 2, 0.35)"),
                    ("padding", "10px 8px"),
                ],
            },
            {
                "selector": "tbody tr:nth-last-child(-n+2) td",
                "props": [
                    ("background-color", "#0f0f0f"),
                    ("font-weight", "600"),
                ],
            },
        ]
    )
    return styler.hide(axis="index")


def enrich_deals_for_display(df: pd.DataFrame) -> pd.DataFrame:
    """
    AÃ±ade columnas verificables: ``days_open`` (hasta hoy UTC) y ``days_to_close``
    (solo filas en etapa cerrada; resto ``pd.NA``).
    """
    if df.empty:
        return df
    x = df.copy()
    now = pd.Timestamp.now(tz="UTC").normalize()
    ct = pd.to_datetime(x["created_time"], utc=True, errors="coerce")
    sm = pd.to_datetime(x["stage_modified_time"], utc=True, errors="coerce")
    x["days_open"] = (now - ct.dt.normalize()).dt.days
    x["days_to_close"] = np.nan
    sk = x["stage"].map(lambda v: _fold_accents(_norm_stage_str(v).casefold()))
    closed_m = sk.isin(_CLOSED_STAGE_KEYS_FOLD)
    delta_close = (sm.dt.normalize() - ct.dt.normalize()).dt.days
    x.loc[closed_m, "days_to_close"] = delta_close.loc[closed_m]
    for col in ("amount",):
        if col in x.columns:
            x[col] = pd.to_numeric(x[col], errors="coerce")
    return x


def build_sales_ranking_by_owner(df: pd.DataFrame) -> pd.DataFrame:
    """
    Ranking por comercial: 1) mayor suma de ``amount``, 2) mayor cantidad de deals.
    Columnas: ``rank``, ``owner_name``, ``total_amount``, ``deal_count``.
    """
    cols = ["rank", "owner_name", "total_amount", "deal_count"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    d = df.copy()
    d["owner_name"] = d["owner_name"].fillna("(sin owner)").astype(str).str.strip()
    d["owner_name"] = d["owner_name"].replace("", "(sin owner)")
    d["amount"] = pd.to_numeric(d.get("amount"), errors="coerce").fillna(0.0)
    g = (
        d.groupby("owner_name", dropna=False)
        .agg(total_amount=("amount", "sum"), deal_count=("zoho_id", "count"))
        .reset_index()
    )
    g = g.sort_values(
        by=["total_amount", "deal_count"], ascending=[False, False]
    ).reset_index(drop=True)
    g.insert(0, "rank", range(1, len(g) + 1))
    return g


def build_pipeline_by_owner(
    open_df: pd.DataFrame,
    won_df: pd.DataFrame,
    lost_df: pd.DataFrame | None = None,
) -> dict[str, object]:
    """
    Pipeline por comercial: Total Amount (open + won + lost) vs Won.
    Incluye rankings, % Amount, % Deals y Avg Days Won.
    """
    lost_df = lost_df if lost_df is not None else pd.DataFrame()

    def _agg(df: pd.DataFrame, prefix: str) -> pd.DataFrame:
        if df.empty:
            return pd.DataFrame(columns=["owner_name", f"{prefix}_deals", f"{prefix}_amount"])
        d = df.copy()
        d["owner_name"] = d["owner_name"].fillna("(sin owner)").astype(str).str.strip()
        d["owner_name"] = d["owner_name"].replace("", "(sin owner)")
        d["amount"] = pd.to_numeric(d.get("amount"), errors="coerce").fillna(0.0)
        id_col = "zoho_id" if "zoho_id" in d.columns else d.columns[0]
        g = (
            d.groupby("owner_name", dropna=False)
            .agg(**{f"{prefix}_deals": (id_col, "count"), f"{prefix}_amount": ("amount", "sum")})
            .reset_index()
        )
        return g

    def _avg_days_won_by_owner(df: pd.DataFrame) -> dict[str, float | None]:
        if df.empty:
            return {}
        d = df.copy()
        d["owner_name"] = d["owner_name"].fillna("(sin owner)").astype(str).str.strip()
        d["owner_name"] = d["owner_name"].replace("", "(sin owner)")
        created = pd.to_datetime(d.get("created_time"), utc=True, errors="coerce")
        closed = pd.to_datetime(d.get("stage_modified_time"), utc=True, errors="coerce")
        if "closing_date" in d.columns:
            cd = pd.to_datetime(d["closing_date"], utc=True, errors="coerce")
            closed = closed.fillna(cd)
        d["_days_won"] = (closed - created).dt.total_seconds() / 86400.0
        d = d.loc[d["_days_won"].notna() & (d["_days_won"] >= 0)]
        if d.empty:
            return {}
        means = d.groupby("owner_name", dropna=False)["_days_won"].mean()
        return {str(k): round(float(v), 1) for k, v in means.items()}

    empty_totals = {
        "openDeals": 0,
        "openAmount": 0.0,
        "wonDeals": 0,
        "wonAmount": 0.0,
        "lostDeals": 0,
        "lostAmount": 0.0,
        "totalDeals": 0,
        "totalAmount": 0.0,
        "conversionPct": 0.0,
        "dealsConversionPct": 0.0,
        "avgDaysWon": None,
        # Compat aliases for existing UI bindings.
        "closedDeals": 0,
        "closedAmount": 0.0,
        "pipelineAmount": 0.0,
    }

    open_g = _agg(open_df, "open")
    won_g = _agg(won_df, "won")
    lost_g = _agg(lost_df, "lost")
    avg_days_map = _avg_days_won_by_owner(won_df)
    if open_g.empty and won_g.empty and lost_g.empty:
        return {"rows": [], "totals": empty_totals}

    merged = open_g
    for part in (won_g, lost_g):
        merged = pd.merge(merged, part, on="owner_name", how="outer")

    for c in ("open_deals", "won_deals", "lost_deals"):
        if c not in merged.columns:
            merged[c] = 0
        merged[c] = merged[c].fillna(0).astype(int)
    for c in ("open_amount", "won_amount", "lost_amount"):
        if c not in merged.columns:
            merged[c] = 0.0
        merged[c] = pd.to_numeric(merged[c], errors="coerce").fillna(0.0)

    merged["total_deals"] = merged["open_deals"] + merged["won_deals"] + merged["lost_deals"]
    merged["total_amount"] = merged["open_amount"] + merged["won_amount"] + merged["lost_amount"]
    # % Amount = won amount / total amount
    merged["conversion_pct"] = merged.apply(
        lambda r: round(float(r["won_amount"]) / float(r["total_amount"]) * 100.0, 1)
        if float(r["total_amount"]) > 0
        else 0.0,
        axis=1,
    )
    # % Deals = won deals / total deals
    merged["deals_conversion_pct"] = merged.apply(
        lambda r: deals_won_pct(float(r["won_deals"]), float(r["total_deals"])),
        axis=1,
    )

    # Rankings: 1 = most deals created (total); 1 = most won deals.
    by_created = merged.sort_values(
        by=["total_deals", "total_amount"], ascending=[False, False]
    ).reset_index(drop=True)
    created_rank = {str(r["owner_name"]): i + 1 for i, r in by_created.iterrows()}
    by_won = merged.sort_values(
        by=["won_deals", "won_amount"], ascending=[False, False]
    ).reset_index(drop=True)
    won_rank = {str(r["owner_name"]): i + 1 for i, r in by_won.iterrows()}

    merged = merged.sort_values(
        by=["total_amount", "won_amount", "open_amount"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    rows: list[dict[str, object]] = []
    for _, r in merged.iterrows():
        name = str(r["owner_name"])
        rows.append(
            {
                "ownerName": name,
                "openDeals": int(r["open_deals"]),
                "openAmount": float(r["open_amount"]),
                "wonDeals": int(r["won_deals"]),
                "wonAmount": float(r["won_amount"]),
                "lostDeals": int(r["lost_deals"]),
                "lostAmount": float(r["lost_amount"]),
                "totalDeals": int(r["total_deals"]),
                "totalAmount": float(r["total_amount"]),
                "conversionPct": float(r["conversion_pct"]),
                "dealsConversionPct": float(r["deals_conversion_pct"]),
                "avgDaysWon": avg_days_map.get(name),
                "rankCreated": int(created_rank.get(name, 0)),
                "rankWon": int(won_rank.get(name, 0)),
                # Compat aliases.
                "closedDeals": int(r["won_deals"]),
                "closedAmount": float(r["won_amount"]),
                "pipelineTotal": float(r["total_amount"]),
            }
        )

    open_amount = float(merged["open_amount"].sum())
    won_amount = float(merged["won_amount"].sum())
    lost_amount = float(merged["lost_amount"].sum())
    total_amount = open_amount + won_amount + lost_amount
    open_deals = int(merged["open_deals"].sum())
    won_deals = int(merged["won_deals"].sum())
    lost_deals = int(merged["lost_deals"].sum())
    total_deals = open_deals + won_deals + lost_deals
    team_avg_days = None
    if avg_days_map:
        vals = [v for v in avg_days_map.values() if v is not None]
        if vals:
            team_avg_days = round(float(sum(vals) / len(vals)), 1)
    return {
        "rows": rows,
        "totals": {
            "openDeals": open_deals,
            "openAmount": open_amount,
            "wonDeals": won_deals,
            "wonAmount": won_amount,
            "lostDeals": lost_deals,
            "lostAmount": lost_amount,
            "totalDeals": total_deals,
            "totalAmount": total_amount,
            "conversionPct": round((won_amount / total_amount) * 100.0, 1) if total_amount > 0 else 0.0,
            "dealsConversionPct": deals_won_pct(won_deals, total_deals),
            "avgDaysWon": team_avg_days,
            "closedDeals": won_deals,
            "closedAmount": won_amount,
            "pipelineAmount": total_amount,
        },
    }


def rank_display_token(rank: int) -> str:
    if rank == 1:
        return "1st"
    if rank == 2:
        return "2nd"
    if rank == 3:
        return "3rd"
    return f"#{rank}"


def prepare_open_funnel_pool(open_df: pd.DataFrame) -> pd.DataFrame:
    """Solo filas cuya ``stage`` coincide con una de las cuatro del embudo."""
    if open_df.empty:
        return open_df
    d = open_df.copy()
    d["_funnel_stage"] = d["stage"].map(match_open_funnel_stage)
    return d.loc[d["_funnel_stage"].notna()].copy()


def build_funnel_stage_cards(pool: pd.DataFrame) -> list[dict[str, object]]:
    """
    Una entrada por etapa en ``OPEN_FUNNEL_STAGES_DISPLAY``:
    ``count``, ``pct_of_pool`` (% sobre total de deals en el pool),
    ``owners``: lista ``(nombre, pct_dentro_de_la_etapa)`` por **conteo**;
    ``amount_in_stage``, ``pct_amount_of_pool``, ``owners_amount``: misma lÃ³gica por **amount**.
    """
    empty_owners: list[tuple[str, float]] = []
    empty_amt: list[tuple[str, float]] = []
    if pool.empty:
        return [
            {
                "stage": lab,
                "count": 0,
                "pct_of_pool": 0.0,
                "owners": list(empty_owners),
                "amount_in_stage": 0.0,
                "pct_amount_of_pool": 0.0,
                "owners_amount": list(empty_amt),
            }
            for lab in OPEN_FUNNEL_STAGES_DISPLAY
        ]
    total = len(pool)
    amt_pool = float(pd.to_numeric(pool.get("amount"), errors="coerce").fillna(0.0).sum())
    cards: list[dict[str, object]] = []
    for lab in OPEN_FUNNEL_STAGES_DISPLAY:
        part = pool.loc[pool["_funnel_stage"] == lab]
        cnt = int(len(part))
        pct = round((cnt / total) * 100.0, 1) if total else 0.0
        if cnt == 0:
            owners: list[tuple[str, float]] = []
        else:
            on = part["owner_name"].fillna("(sin owner)").astype(str).str.strip()
            on = on.replace("", "(sin owner)")
            p2 = part.assign(_ow=on)
            g = p2.groupby("_ow", dropna=False).size().sort_values(ascending=False)
            owners = [(str(name), round(float(n) / cnt * 100.0, 1)) for name, n in g.items()]
        part_amt = pd.to_numeric(part.get("amount"), errors="coerce").fillna(0.0)
        amount_stage = float(part_amt.sum())
        pct_amt = round((amount_stage / amt_pool) * 100.0, 1) if amt_pool > 0 else 0.0
        if amount_stage > 0 and cnt > 0:
            on2 = part["owner_name"].fillna("(sin owner)").astype(str).str.strip()
            on2 = on2.replace("", "(sin owner)")
            p3 = part.assign(_ow=on2, _am=part_amt)
            ga = p3.groupby("_ow", dropna=False)["_am"].sum().sort_values(ascending=False)
            owners_amount = [
                (str(name), round(float(v) / amount_stage * 100.0, 1)) for name, v in ga.items()
            ]
        else:
            owners_amount = []
        cards.append(
            {
                "stage": lab,
                "count": cnt,
                "pct_of_pool": pct,
                "owners": owners,
                "amount_in_stage": amount_stage,
                "pct_amount_of_pool": pct_amt,
                "owners_amount": owners_amount,
            }
        )
    return cards


def prepare_closed_won_lost_pool(closed_df: pd.DataFrame) -> pd.DataFrame:
    """Solo ganados o perdidos (etiqueta canÃ³nica en ``_bucket``)."""
    if closed_df.empty:
        return closed_df
    d = closed_df.copy()
    sk = d["stage"].map(lambda v: _fold_accents(_norm_stage_str(v).casefold()))
    d["_bucket"] = ""
    d.loc[sk.isin(_WON_KEYS_FOLD), "_bucket"] = "Cerrado ganado"
    d.loc[sk.isin(_LOST_KEYS_FOLD), "_bucket"] = "Cerrado perdido"
    return d.loc[d["_bucket"] != ""].copy()


def build_closed_won_lost_cards(pool: pd.DataFrame) -> list[dict[str, object]]:
    """Tarjetas Won Deals / Lost Deals (mismo shape que Business Prospecting)."""
    bucket_to_label = (
        ("Cerrado ganado", "Won Deals"),
        ("Cerrado perdido", "Lost Deals"),
    )
    empty_owners: list[dict[str, object]] = []
    if pool.empty:
        return [
            {
                "stage": label,
                "count": 0,
                "pct_of_pool": 0.0,
                "owners": list(empty_owners),
                "amount_in_stage": 0.0,
                "pct_amount_of_pool": 0.0,
                "owners_amount": list(empty_owners),
            }
            for _, label in bucket_to_label
        ]
    total = len(pool)
    amt_pool = float(pd.to_numeric(pool.get("amount"), errors="coerce").fillna(0.0).sum())
    cards: list[dict[str, object]] = []
    for bucket, label in bucket_to_label:
        part = pool.loc[pool["_bucket"] == bucket]
        cnt = int(len(part))
        pct = round((cnt / total) * 100.0, 1) if total else 0.0
        if cnt == 0:
            owners: list[dict[str, object]] = []
            owners_amount: list[dict[str, object]] = []
            amount_stage = 0.0
            pct_amt = 0.0
        else:
            on = part["owner_name"].fillna("(sin owner)").astype(str).str.strip()
            on = on.replace("", "(sin owner)")
            p2 = part.assign(_ow=on)
            g = p2.groupby("_ow", dropna=False).size().sort_values(ascending=False)
            owners = [
                {
                    "name": str(name),
                    "pct": round(float(n) / cnt * 100.0, 1),
                    "count": int(n),
                }
                for name, n in g.items()
            ]
            part_amt = pd.to_numeric(part.get("amount"), errors="coerce").fillna(0.0)
            amount_stage = float(part_amt.sum())
            pct_amt = round((amount_stage / amt_pool) * 100.0, 1) if amt_pool > 0 else 0.0
            p3 = part.assign(_ow=on, _am=part_amt)
            ga = p3.groupby("_ow", dropna=False)["_am"].sum().sort_values(ascending=False)
            owners_amount = (
                [
                    {
                        "name": str(name),
                        "pct": round(float(v) / amount_stage * 100.0, 1),
                        "amount": float(v),
                    }
                    for name, v in ga.items()
                ]
                if amount_stage > 0
                else []
            )
        cards.append(
            {
                "stage": label,
                "count": cnt,
                "pct_of_pool": pct,
                "owners": owners,
                "amount_in_stage": amount_stage,
                "pct_amount_of_pool": pct_amt,
                "owners_amount": owners_amount,
            }
        )
    return cards


def _display_business_line(name: str) -> str:
    return "MULTILINE" if name == "MULTILINEA" else name


def _owner_line_count_amount_pivots(pool: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Count and amount pivots: rows = owner, columns = business line (canonical)."""
    line_cols = list(BUSINESS_LINE_COLUMNS)
    empty = pd.DataFrame(index=pd.Index([], name="owner_name"))
    if pool.empty:
        return empty, empty

    d = pool.copy()
    d["owner_name"] = d["owner_name"].fillna("(sin owner)").astype(str).str.strip()
    d["owner_name"] = d["owner_name"].replace("", "(sin owner)")
    d["bl"] = d["business_line_normalized"].fillna("OTHER").astype(str).str.upper()
    d["bl"] = d["bl"].where(d["bl"].isin(line_cols), "OTHER")
    if "amount" in d.columns:
        d["amount"] = pd.to_numeric(d["amount"], errors="coerce").fillna(0.0)
    else:
        d["amount"] = 0.0

    counts = d.groupby(["owner_name", "bl"], dropna=False).size().unstack(fill_value=0)
    amounts = d.groupby(["owner_name", "bl"], dropna=False)["amount"].sum().unstack()
    amounts = amounts.fillna(0.0)

    display_cols = list(line_cols)
    if "OTHER" in counts.columns and int(counts["OTHER"].sum()) > 0:
        display_cols = line_cols + ["OTHER"]

    counts = counts.reindex(columns=display_cols, fill_value=0).fillna(0).astype(int)
    amounts = amounts.reindex(index=counts.index, columns=display_cols, fill_value=0.0).fillna(0.0)
    order = counts.sum(axis=1).sort_values(ascending=False).index
    return counts.reindex(order), amounts.reindex(order)


def build_owner_line_count_pivot(pool: pd.DataFrame) -> pd.DataFrame:
    """
    Filas = comercial (nombre limpio, sin prefijos), columnas = líneas de negocio + opcional OTHER.
    Solo conteos (sin filas TOTAL del otro matrix).
    """
    line_cols = list(BUSINESS_LINE_COLUMNS)
    display = [_display_business_line(c) for c in line_cols]
    counts, _amounts = _owner_line_count_amount_pivots(pool)
    if counts.empty:
        return pd.DataFrame(columns=["Comercial"] + display + ["OTHER"])
    pivot = counts.reset_index().rename(columns={"owner_name": "Comercial"})
    rename = {c: _display_business_line(c) for c in pivot.columns if c != "Comercial"}
    return pivot.rename(columns=rename)


def build_owner_line_heatmap(pool: pd.DataFrame) -> dict[str, object]:
    """BDM × Business Line heatmap: deal counts and total amount per cell."""
    line_cols = list(BUSINESS_LINE_COLUMNS)
    default_bls = [_display_business_line(c) for c in line_cols]
    counts, amounts = _owner_line_count_amount_pivots(pool)
    if counts.empty:
        return {
            "owners": [],
            "businessLines": default_bls,
            "counts": [],
            "amounts": [],
        }
    display_bls = [_display_business_line(str(c)) for c in counts.columns]
    return {
        "owners": [str(v) for v in counts.index.tolist()],
        "businessLines": display_bls,
        "counts": counts.astype(int).values.tolist(),
        "amounts": [[round(float(v), 2) for v in row] for row in amounts.values.tolist()],
    }


def build_owner_line_heatmap_export(matrix: dict[str, object]) -> pd.DataFrame:
    """CSV rows: Comercial + count and amount per business line."""
    owners = list(matrix.get("owners") or [])
    bls = [str(c) for c in list(matrix.get("businessLines") or [])]
    counts = list(matrix.get("counts") or [])
    amounts = list(matrix.get("amounts") or [])
    rows: list[dict[str, object]] = []
    for i, owner in enumerate(owners):
        row: dict[str, object] = {"Comercial": owner}
        count_row = counts[i] if i < len(counts) else []
        amount_row = amounts[i] if i < len(amounts) else []
        for j, bl in enumerate(bls):
            row[bl] = int(count_row[j]) if j < len(count_row) else 0
            raw_amt = amount_row[j] if j < len(amount_row) else 0
            row[f"{bl} Amount"] = round(float(raw_amt or 0), 2)
        rows.append(row)
    if not rows:
        cols = ["Comercial"]
        for bl in bls:
            cols.extend([bl, f"{bl} Amount"])
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows)


def _week_label_created(ts: pd.Timestamp) -> str:
    if pd.isna(ts):
        return ""
    ts = pd.Timestamp(ts)
    monday = ts - pd.Timedelta(days=int(ts.weekday()))
    ic = monday.isocalendar()
    return f"{ic.week}W - {calendar.month_name[monday.month]} {monday.year}"


def build_deals_created_rollup(
    df: pd.DataFrame,
    *,
    freq: Literal["D", "W", "M", "Y"],
) -> pd.DataFrame:
    """
    Formato largo: ``period_start`` (datetime UTC, ordenable), ``period_label`` (texto),
    ``owner_name``, ``deal_count``. Agrupa por ``created_time``.
    """
    cols = ["period_start", "period_label", "owner_name", "deal_count"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    d = df.copy()
    d["owner_name"] = d["owner_name"].fillna("(sin owner)").astype(str).str.strip()
    d["owner_name"] = d["owner_name"].replace("", "(sin owner)")
    d["ct"] = pd.to_datetime(d["created_time"], utc=True, errors="coerce")
    d = d.loc[d["ct"].notna()]
    if d.empty:
        return pd.DataFrame(columns=cols)

    if freq == "D":
        d["period_start"] = d["ct"].dt.normalize()
        d["period_label"] = d["period_start"].dt.strftime("%Y-%m-%d")
    elif freq == "M":
        d["period_start"] = pd.to_datetime(d["ct"].dt.strftime("%Y-%m-01"), utc=True)
        d["period_label"] = d["ct"].dt.strftime("%Y-%m")
    elif freq == "Y":
        d["period_start"] = pd.to_datetime(d["ct"].dt.strftime("%Y-01-01"), utc=True)
        d["period_label"] = d["ct"].dt.strftime("%Y")
    else:
        d["period_start"] = (d["ct"] - pd.to_timedelta(d["ct"].dt.weekday, unit="D")).dt.normalize()
        d["period_label"] = d["period_start"].map(_week_label_created)

    out = (
        d.groupby(["period_start", "period_label", "owner_name"], dropna=False)
        .size()
        .reset_index(name="deal_count")
    )
    return out.sort_values("period_start")


def deals_created_pivot_and_totals(
    rollup: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    A partir del rollup largo, devuelve:

    - ``pivot``: Ã­ndice ``period_start``, columnas = comercial, valores = conteos **enteros**
      con **0** donde no hubo deals (lÃ­neas continuas en el tiempo).
    - ``totals_df``: columnas ``period_start``, ``period_label``, ``total_deals`` (suma por periodo).
    """
    empty_p = pd.DataFrame()
    empty_t = pd.DataFrame(columns=["period_start", "period_label", "total_deals"])
    if rollup.empty:
        return empty_p, empty_t
    r = rollup.groupby(["period_start", "owner_name"], as_index=False).agg(
        deal_count=("deal_count", "sum"),
        period_label=("period_label", "first"),
    )
    periods = sorted(r["period_start"].unique())
    owners = sorted(r["owner_name"].unique())
    if not periods or not owners:
        return empty_p, empty_t
    lab_map = r.groupby("period_start", sort=False)["period_label"].first().reindex(periods)
    idx = pd.MultiIndex.from_product([periods, owners], names=["period_start", "owner_name"])
    counts = (
        r.set_index(["period_start", "owner_name"])["deal_count"]
        .reindex(idx, fill_value=0)
        .astype(int)
    )
    pivot = counts.unstack("owner_name")
    totals = pivot.sum(axis=1).astype(int)
    totals_df = pd.DataFrame(
        {
            "period_start": periods,
            "period_label": lab_map.fillna("").astype(str).tolist(),
            "total_deals": totals.values,
        }
    )
    return pivot, totals_df


_MONTH_LABELS_ES: tuple[str, ...] = (
    "",
    "Ene",
    "Feb",
    "Mar",
    "Abr",
    "May",
    "Jun",
    "Jul",
    "Ago",
    "Sep",
    "Oct",
    "Nov",
    "Dic",
)


def _close_time_series(df: pd.DataFrame) -> pd.Series:
    """Prefer closing_date → stage_modified_time → created_time (UTC)."""
    if df.empty:
        return pd.Series(dtype="datetime64[ns, UTC]")
    if "closing_date" in df.columns:
        cd = pd.to_datetime(df["closing_date"], utc=True, errors="coerce")
    else:
        cd = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
    sm = pd.to_datetime(df.get("stage_modified_time"), utc=True, errors="coerce")
    ct = pd.to_datetime(df.get("created_time"), utc=True, errors="coerce")
    return cd.fillna(sm).fillna(ct)


def apply_close_calendar_filters(
    df: pd.DataFrame,
    *,
    year: str,
    month: str,
    day: str,
) -> pd.DataFrame:
    """Filtra por fecha de cierre (no ``created_time``)."""
    if df.empty:
        return df
    return _filter_by_datetime(df, _close_time_series(df), year=year, month=month, day=day)


def closed_won_lost_in_calendar(
    raw: pd.DataFrame,
    *,
    year: str,
    month: str,
    day: str,
) -> pd.DataFrame:
    """
    Pool Won/Lost cuyo **cierre** cae en el calendario (year/month/day).
    Usar para tarjetas Won/Lost, Pipeline won, Deals Monthly % Won, tablas won/lost.
    """
    if raw.empty:
        return raw.iloc[0:0].copy()
    _, closed = split_open_closed(raw)
    if closed.empty:
        return closed
    closed = apply_close_calendar_filters(closed, year=year, month=month, day=day)
    return prepare_closed_won_lost_pool(closed)


def build_deals_rollup_by_close(
    df: pd.DataFrame,
    *,
    freq: Literal["D", "W", "M", "Y"] = "M",
) -> pd.DataFrame:
    """Como ``build_deals_created_rollup`` pero agrupando por fecha de cierre."""
    if df.empty:
        return pd.DataFrame(columns=["period_start", "period_label", "owner_name", "deal_count"])
    d = df.copy()
    d["created_time"] = _close_time_series(d)
    return build_deals_created_rollup(d, freq=freq)


def _filter_by_datetime(
    df: pd.DataFrame,
    dt: pd.Series,
    *,
    year: str,
    month: str,
    day: str,
) -> pd.DataFrame:
    if df.empty:
        return df
    mask = dt.notna()
    out = df.loc[mask].copy()
    dtx = dt.loc[mask]
    if year != "Todos":
        keep = dtx.dt.year == int(year)
        out = out.loc[keep]
        dtx = dtx.loc[keep]
    if month != "Todos":
        month_num = list(calendar.month_name).index(month)
        keep = dtx.dt.month == month_num
        out = out.loc[keep]
        dtx = dtx.loc[keep]
    if day != "Todos":
        keep = dtx.dt.day == int(day)
        out = out.loc[keep]
    return out


def build_monthly_gestion_by_owner(
    raw: pd.DataFrame,
    *,
    year: str,
    month: str,
    day: str,
    target_per_owner: int = REP_TARGET,
) -> dict[str, object]:
    """
    Gestión comercial mensual: deals creados vs cerrados (won) por mes y comercial.

    - Creados: ``created_time`` en el calendario Open.
    - Cerrados: Cerrado ganado por fecha de cierre (stage_modified / closing_date).
    """
    empty: dict[str, object] = {
        "periods": [],
        "periodLabels": [],
        "targetPerOwner": int(target_per_owner),
        "owners": [],
    }
    if raw.empty:
        return empty

    created_src = apply_calendar_filters(
        raw, year=year, month=month, day=day, stages=None
    )
    closed_pool = prepare_closed_won_lost_pool(raw)
    won = (
        closed_pool.loc[closed_pool["_bucket"] == "Cerrado ganado"].copy()
        if not closed_pool.empty and "_bucket" in closed_pool.columns
        else closed_pool.iloc[0:0].copy()
    )
    if not won.empty:
        close_dt = _close_time_series(won)
        won = _filter_by_datetime(won, close_dt, year=year, month=month, day=day)

    created_rollup = build_deals_created_rollup(created_src, freq="M")
    # Closed rollup: temporarily map close time into created_time for reuse.
    if won.empty:
        closed_rollup = pd.DataFrame(
            columns=["period_start", "period_label", "owner_name", "deal_count"]
        )
    else:
        won_for_rollup = won.copy()
        won_for_rollup["created_time"] = _close_time_series(won_for_rollup)
        closed_rollup = build_deals_created_rollup(won_for_rollup, freq="M")

    if created_rollup.empty and closed_rollup.empty:
        return empty

    created_pivot, created_totals = deals_created_pivot_and_totals(created_rollup)
    closed_pivot, closed_totals = deals_created_pivot_and_totals(closed_rollup)

    period_starts = sorted(
        set(
            ([] if created_totals.empty else created_totals["period_start"].tolist())
            + ([] if closed_totals.empty else closed_totals["period_start"].tolist())
        )
    )
    # Year-fixed histórico: always Jan–Dec of the selected year (zeros where no activity).
    if year != "Todos" and month == "Todos":
        y = int(year)
        period_starts = [
            pd.Timestamp(year=y, month=m, day=1, tz="UTC") for m in range(1, 13)
        ]
    if not period_starts:
        return empty

    label_map: dict[object, str] = {}
    for totals in (created_totals, closed_totals):
        if totals.empty:
            continue
        for _, r in totals.iterrows():
            label_map[r["period_start"]] = str(r["period_label"])

    period_labels_raw: list[str] = []
    period_labels_short: list[str] = []
    for ps in period_starts:
        lab = label_map.get(ps) or pd.Timestamp(ps).strftime("%Y-%m")
        period_labels_raw.append(str(lab))
        try:
            ts = pd.Timestamp(ps)
            period_labels_short.append(_MONTH_LABELS_ES[int(ts.month)])
        except Exception:
            period_labels_short.append(str(lab)[-3:] if lab else "")

    owners = sorted(
        set(
            ([] if created_pivot.empty else [str(c) for c in created_pivot.columns])
            + ([] if closed_pivot.empty else [str(c) for c in closed_pivot.columns])
        )
    )

    owner_rows: list[dict[str, object]] = []
    for owner in owners:
        created_vals: list[int] = []
        closed_vals: list[int] = []
        for ps in period_starts:
            if not created_pivot.empty and owner in created_pivot.columns and ps in created_pivot.index:
                created_vals.append(int(created_pivot.at[ps, owner]))
            else:
                created_vals.append(0)
            if not closed_pivot.empty and owner in closed_pivot.columns and ps in closed_pivot.index:
                closed_vals.append(int(closed_pivot.at[ps, owner]))
            else:
                closed_vals.append(0)
        created_total = int(sum(created_vals))
        closed_total = int(sum(closed_vals))
        rates = monthly_owner_rates(created_vals, closed_vals)
        owner_rows.append(
            {
                "name": owner,
                "created": created_vals,
                "closed": closed_vals,
                "createdTotal": created_total,
                "closedTotal": closed_total,
                "conversionPct": rates["conversionPct"],
                "wonPct": rates["wonPct"],
                "annualWonPct": rates["annualWonPct"],
            }
        )

    # Prefer owners with activity, sorted by created desc.
    owner_rows.sort(
        key=lambda r: (-int(r["createdTotal"]), -int(r["closedTotal"]), str(r["name"]))
    )

    return {
        "periods": period_labels_raw,
        "periodLabels": period_labels_short,
        "targetPerOwner": int(target_per_owner),
        "owners": owner_rows,
    }


def probability_as_percent_series(s: pd.Series | None) -> pd.Series:
    """Normaliza ``Probability`` a 0–100 con la escala de la columna completa."""
    if s is None:
        return pd.Series(dtype=float)
    values = pd.to_numeric(s, errors="coerce")
    normalized = normalize_probability_column(values.tolist())
    return pd.Series(
        [float("nan") if value is None else float(value) for value in normalized],
        index=values.index,
        dtype=float,
    )


def apply_probability_filter(df: pd.DataFrame, probability: str) -> pd.DataFrame:
    """Filtra por probabilidad de ganancia (porcentaje). ``Todos`` = sin filtro."""
    if df.empty:
        return df
    key = str(probability or "Todos").strip()
    if not key or key.casefold() in {"todos", "all"}:
        return df
    try:
        target = float(key.replace("%", "").strip())
    except ValueError:
        return df
    if "probability" not in df.columns:
        return df.iloc[0:0].copy()
    pct = probability_as_percent_series(df["probability"])
    # Match rounded whole percents (50, 75, 90) with small float tolerance.
    mask = pct.notna() & ((pct - target).abs() < 0.51)
    return df.loc[mask].copy()


def distinct_open_probability_options(df: pd.DataFrame) -> list[str]:
    """Opciones de filtro (``Todos`` + % enteros presentes en deals abiertos)."""
    options = ["Todos"]
    if df.empty or "probability" not in df.columns:
        return options
    open_part, _ = split_open_closed(df)
    if open_part.empty:
        return options
    pct = probability_as_percent_series(open_part["probability"]).dropna()
    if pct.empty:
        return options
    vals = sorted({int(round(float(v))) for v in pct.tolist()})
    return options + [str(v) for v in vals]


def prepare_priority_work_open(open_df: pd.DataFrame, *, limit: int | None = None) -> pd.DataFrame:
    """
    Deals abiertos ordenados por probabilidad (prioridad).
    Solo ``business_line`` (normalizado ETL); no se expone ``deal_name`` (duplicaba BL).
    """
    cols = [
        "account_name",
        "owner_name",
        "amount",
        "business_line",
        "days_open",
        "probability_pct",
        "stage",
        "created_time",
    ]
    if open_df.empty:
        return pd.DataFrame(columns=cols)
    d = open_df.copy()
    d["probability_pct"] = probability_as_percent_series(d.get("probability"))
    # Incluir también deals sin probabilidad (pct vacío) para reporte completo ETL.
    now = pd.Timestamp.now(tz="UTC").normalize()
    ct = pd.to_datetime(d["created_time"], utc=True, errors="coerce")
    d["days_open"] = (now - ct.dt.normalize()).dt.days
    d["amount"] = pd.to_numeric(d.get("amount"), errors="coerce")
    d["business_line"] = (
        d.get("business_line_normalized", pd.Series("", index=d.index)).fillna("—").astype(str)
    )
    d["account_name"] = d.get("account_name", pd.Series("", index=d.index)).fillna("(sin cuenta)").astype(str)
    d["owner_name"] = d.get("owner_name", pd.Series("", index=d.index)).fillna("(sin owner)").astype(str)
    d["stage"] = d.get("stage", pd.Series("", index=d.index)).fillna("").astype(str)
    d = d.sort_values(
        ["probability_pct", "amount"],
        ascending=[False, False],
        na_position="last",
    )
    if limit is not None:
        d = d.head(int(limit))
    out_cols = [c for c in cols if c in d.columns]
    return d[out_cols].reset_index(drop=True)


def prepare_closed_deals_ranked(pool: pd.DataFrame, *, won: bool) -> pd.DataFrame:
    """Detalle de deals cerrados ganados o perdidos, orden por ``amount`` descendente."""
    cols = ["account_name", "business_line", "owner_name", "amount", "deal_name"]
    if pool.empty or "_bucket" not in pool.columns:
        return pd.DataFrame(columns=cols)
    lab = "Cerrado ganado" if won else "Cerrado perdido"
    p = pool.loc[pool["_bucket"] == lab].copy()
    if p.empty:
        return pd.DataFrame(columns=cols)
    p["amount"] = pd.to_numeric(p.get("amount"), errors="coerce").fillna(0.0)
    p["business_line"] = (
        p.get("business_line_normalized", pd.Series("", index=p.index)).fillna("â").astype(str)
    )
    p["account_name"] = p.get("account_name", pd.Series("", index=p.index)).fillna("(sin cuenta)").astype(str)
    p["deal_name"] = p.get("deal_name", pd.Series("", index=p.index)).fillna("(sin nombre)").astype(str)
    p["owner_name"] = p.get("owner_name", pd.Series("", index=p.index)).fillna("(sin owner)").astype(str)
    p = p.sort_values("amount", ascending=False).head(80)
    return p[cols].reset_index(drop=True)


def style_line_pivot_red_heatmap(pivot: pd.DataFrame) -> object:
    """Gradiente rojo en columnas numÃ©ricas (lÃ­neas de negocio)."""
    if pivot.empty:
        return pivot
    num_cols = [c for c in pivot.columns if c != "Comercial"]
    if not num_cols:
        return pivot
    return (
        pivot.style.background_gradient(cmap="Reds", subset=num_cols, axis=None)
        .set_properties(
            **{
                "background-color": "#1B1B1B",
                "color": "#F5F5F5",
                "border": "1px solid rgba(253, 212, 2, 0.14)",
            }
        )
        .set_table_styles(
            [
                {
                    "selector": "thead th",
                    "props": [
                        ("background-color", "#111"),
                        ("color", "#FDD402"),
                        ("font-weight", "700"),
                    ],
                }
            ]
        )
        .hide(axis="index")
    )

PROSPECTING_PROBABILITY_BUCKETS: tuple[int, ...] = (50, 75, 90)


def _bucket_probability_pct(val: object) -> int | None:
    """Mapea probabilidad a 50 / 75 / 90 (estándares de Business Prospecting)."""
    s = probability_as_percent_series(pd.Series([val]))
    if s.empty or pd.isna(s.iloc[0]):
        return None
    p = float(s.iloc[0])
    for b in PROSPECTING_PROBABILITY_BUCKETS:
        if abs(p - b) < 0.51:
            return b
    nearest = min(PROSPECTING_PROBABILITY_BUCKETS, key=lambda b: abs(p - b))
    if abs(p - nearest) <= 5.0:
        return nearest
    return None


def build_prospecting_probability_cards(
    open_df: pd.DataFrame,
    *,
    sync_deltas: dict[int, int] | None = None,
) -> list[dict[str, object]]:
    """
    Tarjetas 50% / 75% / 90% (misma forma que funnel flip cards) + syncDelta.
    ``owners`` incluye conteo por comercial; ``owners_amount`` incluye amount por comercial.
    """
    sync_deltas = sync_deltas or {}
    empty_owners: list[dict[str, object]] = []
    labels = [f"{b}%" for b in PROSPECTING_PROBABILITY_BUCKETS]
    if open_df.empty:
        return [
            {
                "stage": lab,
                "count": 0,
                "pct_of_pool": 0.0,
                "owners": list(empty_owners),
                "amount_in_stage": 0.0,
                "pct_amount_of_pool": 0.0,
                "owners_amount": list(empty_owners),
                "sync_delta": int(sync_deltas.get(b, 0)),
            }
            for lab, b in zip(labels, PROSPECTING_PROBABILITY_BUCKETS)
        ]

    d = open_df.copy()
    d["_prob_bucket"] = d.get("probability", pd.Series(index=d.index)).map(_bucket_probability_pct)
    d = d.loc[d["_prob_bucket"].notna()].copy()
    total = len(d)
    amt_pool = float(pd.to_numeric(d.get("amount"), errors="coerce").fillna(0.0).sum())
    cards: list[dict[str, object]] = []
    for b, lab in zip(PROSPECTING_PROBABILITY_BUCKETS, labels):
        part = d.loc[d["_prob_bucket"] == b]
        cnt = int(len(part))
        pct = round((cnt / total) * 100.0, 1) if total else 0.0
        if cnt == 0:
            owners: list[dict[str, object]] = []
            owners_amount: list[dict[str, object]] = []
            amount_stage = 0.0
            pct_amt = 0.0
        else:
            on = part["owner_name"].fillna("(sin owner)").astype(str).str.strip().replace("", "(sin owner)")
            p2 = part.assign(_ow=on)
            g = p2.groupby("_ow", dropna=False).size().sort_values(ascending=False)
            owners = [
                {
                    "name": str(name),
                    "pct": round(float(n) / cnt * 100.0, 1),
                    "count": int(n),
                }
                for name, n in g.items()
            ]
            part_amt = pd.to_numeric(part.get("amount"), errors="coerce").fillna(0.0)
            amount_stage = float(part_amt.sum())
            pct_amt = round((amount_stage / amt_pool) * 100.0, 1) if amt_pool > 0 else 0.0
            p3 = part.assign(_ow=on, _am=part_amt)
            ga = p3.groupby("_ow", dropna=False)["_am"].sum().sort_values(ascending=False)
            owners_amount = (
                [
                    {
                        "name": str(name),
                        "pct": round(float(v) / amount_stage * 100.0, 1),
                        "amount": float(v),
                    }
                    for name, v in ga.items()
                ]
                if amount_stage > 0
                else []
            )
        cards.append(
            {
                "stage": lab,
                "count": cnt,
                "pct_of_pool": pct,
                "owners": owners,
                "amount_in_stage": amount_stage,
                "pct_amount_of_pool": pct_amt,
                "owners_amount": owners_amount,
                "sync_delta": int(sync_deltas.get(b, 0)),
            }
        )
    return cards


def build_probability_by_date_chart(
    open_df: pd.DataFrame,
    closed_df: pd.DataFrame | None = None,
    *,
    year: str,
    month: str,
    day: str,
    freq: Literal["D", "W", "M"] = "D",
) -> dict[str, object]:
    """
    Barras agrupadas: periodos × conteo 50% / 75% / 90% (open) + Won / Lost (cierre).
    Colores: 50% yellowLight, 75% yellow, 90% green; Won emerald; Lost red.
    """
    colors = {
        "50%": "#FFE96A",
        "75%": "#FDD402",
        "90%": "#A9FD02",
        "Won": "#34D399",
        "Lost": "#F87171",
    }
    empty = {
        "periods": [],
        "series": [{"name": n, "data": [], "color": c} for n, c in colors.items()],
    }

    def _period_label(ts: pd.Series) -> pd.Series:
        if freq == "M":
            return ts.dt.strftime("%Y-%m")
        if freq == "W":
            monday = (ts - pd.to_timedelta(ts.dt.weekday, unit="D")).dt.normalize()
            return monday.map(_week_label_created)
        return ts.dt.strftime("%Y-%m-%d")

    open_f = apply_calendar_filters(open_df, year=year, month=month, day=day, stages=None)
    closed_f = (
        apply_close_calendar_filters(closed_df, year=year, month=month, day=day)
        if closed_df is not None and not closed_df.empty
        else pd.DataFrame()
    )

    frames: list[pd.DataFrame] = []
    if not open_f.empty:
        d = open_f.copy()
        d["_series"] = d.get("probability", pd.Series(index=d.index)).map(
            lambda v: f"{b}%" if (b := _bucket_probability_pct(v)) is not None else None
        )
        d["ct"] = pd.to_datetime(d["created_time"], utc=True, errors="coerce")
        d = d.loc[d["_series"].notna() & d["ct"].notna()].copy()
        if not d.empty:
            d["_period"] = _period_label(d["ct"])
            frames.append(d[["_period", "_series"]])

    if not closed_f.empty:
        c = closed_f.copy()
        c["ct"] = _close_time_series(c)
        sk = c["stage"].map(lambda v: _fold_accents(_norm_stage_str(v).casefold()))
        c["_series"] = None
        c.loc[sk.isin(_WON_KEYS_FOLD), "_series"] = "Won"
        c.loc[sk.isin(_LOST_KEYS_FOLD), "_series"] = "Lost"
        c = c.loc[c["_series"].notna() & c["ct"].notna()].copy()
        if not c.empty:
            c["_period"] = _period_label(c["ct"])
            frames.append(c[["_period", "_series"]])

    if not frames:
        return empty

    all_rows = pd.concat(frames, ignore_index=True)
    periods = sorted(all_rows["_period"].unique().tolist())
    series = []
    for name, color in colors.items():
        part = all_rows.loc[all_rows["_series"] == name]
        counts = part.groupby("_period").size() if not part.empty else pd.Series(dtype=int)
        series.append(
            {
                "name": name,
                "data": [int(counts.get(p, 0)) for p in periods],
                "color": color,
            }
        )
    return {"periods": periods, "series": series}


def build_summary_deals_cards(df: pd.DataFrame) -> dict[str, object]:
    """KPIs Summary Deals: count, total amount, avg days to close (won)."""
    if df.empty:
        return {
            "dealCount": 0,
            "totalAmount": 0.0,
            "avgWonDays": None,
        }
    d = df.copy()
    amount = float(pd.to_numeric(d.get("amount"), errors="coerce").fillna(0.0).sum())
    count = int(len(d))
    sk = d["stage"].map(lambda v: _fold_accents(_norm_stage_str(v).casefold()))
    won = d.loc[sk.isin(_WON_KEYS_FOLD)].copy()
    avg_won = None
    if not won.empty:
        created = pd.to_datetime(won.get("created_time"), utc=True, errors="coerce")
        closed = pd.to_datetime(won.get("stage_modified_time"), utc=True, errors="coerce")
        if "closing_date" in won.columns:
            cd = pd.to_datetime(won["closing_date"], utc=True, errors="coerce")
            closed = closed.fillna(cd)
        days = (closed - created).dt.total_seconds() / 86400.0
        days = days.dropna()
        days = days[days >= 0]
        if not days.empty:
            avg_won = round(float(days.mean()), 1)
    return {
        "dealCount": count,
        "totalAmount": amount,
        "avgWonDays": avg_won,
    }
