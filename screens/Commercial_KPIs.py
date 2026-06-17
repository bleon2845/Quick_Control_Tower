from __future__ import annotations

import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.colors import qualitative
import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, OperationalError, ProgrammingError

import utils.ui as ui
from utils.auth import require_company_user, require_login
from services.commercial_kpi_matrix import (
    MONTH_OPTIONS_ENGLISH,
    apply_calendar_filters,
    build_closed_won_lost_cards,
    build_deals_created_rollup,
    build_funnel_stage_cards,
    build_owner_line_count_pivot,
    build_sales_ranking_by_owner,
    deals_created_pivot_and_totals,
    enrich_deals_for_display,
    load_analytics_minimal_sql,
    prepare_closed_won_lost_pool,
    prepare_open_funnel_pool,
    prepare_closed_deals_ranked,
    prepare_priority_work_open,
    split_open_closed,
    style_line_pivot_red_heatmap,
)
from services.secrets_env import get_database_url

st.set_page_config(
    page_title="Commercial KPIs | Quick Control Tower",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

require_login()
require_company_user()
ui.apply_global_styles()

ui.page_header(
    title="Commercial KPIs",
    subtitle="Operational funnel, sales ranking, business lines and deals created over time",
)


def _analytics_engine(database_url: str):
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=2,
        max_overflow=2,
        pool_reset_on_return="rollback",
        connect_args={"connect_timeout": 15},
    )

# Cache analytics engine
@st.cache_resource(show_spinner=False)
def _cached_analytics_engine(database_url: str):
    return _analytics_engine(database_url)

# Read analytics table from database    
def _read_analytics_table(eng) -> pd.DataFrame:
    def _query(conn, *, include_optional: bool) -> pd.DataFrame:
        conn.execute(text("SET statement_timeout = '90s'"))
        df = pd.read_sql(
            text(load_analytics_minimal_sql(include_optional=include_optional)),
            conn,
        )
        conn.commit()
        return df

    try:
        with eng.connect() as conn:
            return _query(conn, include_optional=True)
    except ProgrammingError as exc:
        err = str(exc).lower()
        if "account_name" in err or "probability" in err or "does not exist" in err:
            with eng.connect() as conn:
                return _query(conn, include_optional=False)
        raise

# Cache analytics table
@st.cache_data(ttl=120, show_spinner=False)
def _load_analytics_cached(database_url: str) -> pd.DataFrame:
    eng = _cached_analytics_engine(database_url)
    return _read_analytics_table(eng)

# Year, month and day options
def _year_month_day_options(df: pd.DataFrame) -> tuple[list[str], tuple[str, ...], list[str]]:
    years = ["Todos"]
    if not df.empty and "created_time" in df.columns:
        s = pd.to_datetime(df["created_time"], utc=True, errors="coerce").dropna()
        if not s.empty:
            ylist = sorted(s.dt.year.unique().tolist())
            years = ["Todos"] + [str(y) for y in ylist]
    months = MONTH_OPTIONS_ENGLISH
    days = ["Todos"] + [str(d) for d in range(1, 32)]
    return years, months, days

# Filter date row
def _filter_date_row(prefix: str, years: list[str], months: tuple[str, ...], days: list[str]) -> tuple[str, str, str]:
    c1, c2, c3 = st.columns(3)
    with c1:
        y = st.selectbox("Year", years, key=f"{prefix}_year")
    with c2:
        m = st.selectbox("Month", months, key=f"{prefix}_month")
    with c3:
        d = st.selectbox("Day", days, key=f"{prefix}_day")
    return y, m, d

# Escape string
def _esc(x: object) -> str:
    return html.escape(str(x), quote=True)

# Funnel owner lines HTML
def _funnel_owner_lines_html(owners: list[tuple[str, float]]) -> str:
    if not owners:
        return '<div class="qct-funnel-card-owners"><div class="qct-owner-line muted">Without Distribution</div></div>'
    lines = "".join(
        f'<div class="qct-owner-line">{_esc(name)} · <strong>{p}%</strong></div>'
        for name, p in owners[:10]
    )
    return f'<div class="qct-funnel-card-owners">{lines}</div>'

# Funnel card front HTML
def _funnel_card_front_html(card: dict) -> str:
    title = _esc(card["stage"])
    cnt = int(card["count"])
    pct = float(card["pct_of_pool"])
    owners_html = _funnel_owner_lines_html(list(card.get("owners") or []))
    return (
        f'<div class="qct-funnel-card">'
        f'<div class="qct-funnel-card-head">{title}</div>'
        f'<div class="qct-funnel-card-metric">{cnt}</div>'
        f'<div class="qct-funnel-card-sub">{pct}% Total Deals</div>'
        f"{owners_html}</div>"
    )

# Funnel card back HTML
def _funnel_card_back_html(card: dict) -> str:
    title = _esc(card["stage"])
    amt = float(card.get("amount_in_stage") or 0.0)
    pct_pool = float(card.get("pct_amount_of_pool") or 0.0)
    owners_html = _funnel_owner_lines_html(list(card.get("owners_amount") or []))
    return (
        f'<div class="qct-funnel-card">'
        f'<div class="qct-funnel-card-head">{title}</div>'
        f'<div class="qct-funnel-card-metric">${amt:,.0f}</div>'
        f'<div class="qct-funnel-card-sub">{pct_pool}% Total Amount</div>'
        f"{owners_html}</div>"
    )


_FUNNEL_CARD_HEIGHT = 200


def _render_funnel_flip_cards(cards: list[dict], *, root_id: str) -> None:
    """Flip CSS on click; cards are equal height/width distributed across the full width."""
    if not cards:
        return
    rid = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in root_id)
    scenes: list[str] = []
    for card in cards:
        front = _funnel_card_front_html(card)
        back = _funnel_card_back_html(card)
        scenes.append(
            f'<div class="flip-scene" title="Clic para ver amount / conteo">'
            f'<div class="flip-inner">'
            f'<div class="flip-face flip-front">{front}</div>'
            f'<div class="flip-face flip-back">{back}</div>'
            f"</div></div>"
        )
    row_html = "".join(scenes)
    h = _FUNNEL_CARD_HEIGHT
    doc = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 0; background: transparent; font-family: Arial, sans-serif; }}
  .funnel-root {{
    display: flex;
    gap: 12px;
    align-items: stretch;
    width: 100%;
    margin: 0;
    padding: 0;
  }}
  .flip-scene {{
    flex: 1 1 0;
    width: 0;
    height: {h}px;
    perspective: 1100px;
    cursor: pointer;
    position: relative;
  }}
  .flip-inner {{
    position: absolute;
    inset: 0;
    transform-style: preserve-3d;
    transition: transform 0.22s ease;
  }}
  .funnel-root.is-flipped .flip-inner {{
    transform: rotateY(180deg);
  }}
  .flip-face {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    backface-visibility: hidden;
    -webkit-backface-visibility: hidden;
    overflow: hidden;
  }}
  .flip-back {{ transform: rotateY(180deg); }}
  .qct-funnel-card {{
    border: 1px solid rgba(253,212,2,0.28);
    border-radius: 12px;
    padding: 14px 12px;
    background: linear-gradient(165deg,#1B1B1B 0%,#141414 100%);
    height: 100%;
    display: flex;
    flex-direction: column;
    transition: transform 0.22s ease, box-shadow 0.22s ease;
    box-shadow: 0 8px 20px rgba(0,0,0,0.35);
  }}
  .flip-scene:hover .qct-funnel-card {{
    transform: translateY(-4px);
    box-shadow: 0 14px 32px rgba(0,0,0,0.48);
  }}
  .qct-funnel-card-head {{
    color: #FDD402;
    font-weight: 800;
    font-size: 0.88rem;
    letter-spacing: 0.03em;
    margin-bottom: 10px;
    line-height: 1.25;
    flex-shrink: 0;
  }}
  .qct-funnel-card-metric {{
    color: #FFFFFF;
    font-weight: 900;
    font-size: 1.85rem;
    line-height: 1;
    flex-shrink: 0;
  }}
  .qct-funnel-card-sub {{
    font-size: 0.82rem;
    color: #999;
    margin: 8px 0 10px;
    flex-shrink: 0;
  }}
  .qct-funnel-card-owners {{
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    border-top: 1px solid rgba(255,255,255,0.08);
    padding-top: 8px;
  }}
  .qct-owner-line {{
    font-size: 0.78rem;
    color: #D9D9D9;
    padding: 2px 0;
  }}
  .qct-owner-line strong {{ color: #FDD402; }}
  .qct-owner-line.muted {{ color: #666; }}
</style></head>
<body>
  <div class="funnel-root" id="{rid}">{row_html}</div>
  <script>
    (function () {{
      var root = document.getElementById("{rid}");
      if (!root) return;
      root.addEventListener("click", function () {{
        root.classList.toggle("is-flipped");
      }});
    }})();
  </script>
</body></html>"""
    components.html(doc, height=h + 4, scrolling=False)


def _medal_circle_html(rank: int) -> str:
    if rank == 1:
        bg = "linear-gradient(155deg,#f5e6a8,#c9a227)"
        br = "#7a6218"
        tc = "#111"
    elif rank == 2:
        bg = "linear-gradient(155deg,#f2f2f2,#a8a8a8)"
        br = "#5a5a5a"
        tc = "#111"
    elif rank == 3:
        bg = "linear-gradient(155deg,#e8b090,#a86a3a)"
        br = "#5c3d22"
        tc = "#111"
    else:
        bg = "linear-gradient(155deg,#3a3a3a,#222)"
        br = "#444"
        tc = "#F0F0F0"
    return (
        f"<div style='min-width:46px;width:46px;height:46px;border-radius:50%;background:{bg};"
        f"display:flex;align-items:center;justify-content:center;font-weight:900;color:{tc};font-size:1.05rem;"
        f"border:2px solid {br};box-shadow:0 2px 10px rgba(0,0,0,0.45);'>{rank}</div>"
    )


def _render_medal_leaderboard(
    ranking: pd.DataFrame,
    *,
    deals_label: str,
    empty_msg: str,
) -> None:
    if ranking.empty:
        st.info(empty_msg)
        return
    for _, row in ranking.head(12).iterrows():
        rk = int(row["rank"])
        amt = float(row["total_amount"])
        cnt = int(row["deal_count"])
        owner = str(row["owner_name"])
        medal = _medal_circle_html(rk)
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:16px;padding:12px 16px;margin:8px 0;
                background:linear-gradient(90deg,#1B1B1B 0%,#151515 100%);
                border:1px solid rgba(253,212,2,0.32);border-radius:12px;">
                <div style="flex-shrink:0;">{medal}</div>
                <div style="flex:1;min-width:0;">
                    <div style="color:#FFFFFF;font-weight:800;font-size:1.08rem;">{owner}</div>
                    <div style="color:#B0B0B0;font-size:0.86rem;margin-top:2px;">{cnt} {deals_label}</div>
                </div>
                <div style="text-align:right;flex-shrink:0;">
                    <div style="color:#FDD402;font-weight:900;font-size:1.28rem;letter-spacing:0.02em;">${amt:,.0f}</div>
                    <div style="color:#888;font-size:0.78rem;">Total Amount</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _plot_created_lines(rollup: pd.DataFrame, *, title: str) -> None:
    if rollup.empty:
        st.info("No data to plot with the current filters.")
        return
    pivot, totals_df = deals_created_pivot_and_totals(rollup)
    if pivot.empty or totals_df.empty:
        st.info("No data to plot with the current filters.")
        return
    x = totals_df["period_start"]
    lab = totals_df["period_label"].astype(str).tolist()
    cd = np.asarray(lab, dtype=object).reshape(-1, 1)
    mx = max(
        int(totals_df["total_deals"].max()),
        int(np.nanmax(pivot.to_numpy())) if pivot.size else 0,
        1,
    )
    tickvals = list(range(0, mx + 1))
    pal = tuple(qualitative.Plotly) + tuple(qualitative.Safe)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Total Deals",
            x=x,
            y=totals_df["total_deals"],
            marker=dict(color="rgba(253, 212, 2, 0.5)", line=dict(width=0)),
            customdata=cd,
            hovertemplate="%{customdata[0]}<br>Total Deals: %{y}<extra></extra>",
        )
    )
    for i, owner in enumerate(pivot.columns):
        c = pal[i % len(pal)]
        fig.add_trace(
            go.Scatter(
                name=str(owner),
                x=pivot.index,
                y=pivot[owner].astype(int),
                mode="lines+markers",
                line=dict(width=2.2, color=c),
                marker=dict(size=10, color=c),
                customdata=cd,
                hovertemplate="%{customdata[0]}<br>%{fullData.name}: %{y}<extra></extra>",
            )
        )
    fig.update_layout(
        template="plotly_dark",
        title=dict(text=title, font=dict(color="#F5F5F5", size=16)),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#111111",
        font=dict(color="#F5F5F5", family="Arial"),
        barmode="overlay",
        bargap=0.25,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(0,0,0,0)",
        ),
        xaxis=dict(gridcolor="rgba(253,212,2,0.12)", title=dict(text="Time")),
        yaxis=dict(
            gridcolor="rgba(253,212,2,0.12)",
            title=dict(text="Deals Created"),
            tickmode="array",
            tickvals=tickvals,
            range=[0, mx + 0.15],
        ),
    )
    st.plotly_chart(fig, use_container_width=True)


def _verification_columns() -> list[str]:
    return [
        "zoho_id",
        "owner_name",
        "deal_name",
        "business_line_normalized",
        "stage",
        "amount",
        "account_name",
        "probability",
        "created_time",
        "stage_modified_time",
        "days_open",
        "days_to_close",
    ]


FREQ_LABEL_TO_CODE = {"Day": "D", "Week": "W", "Month": "M", "Year": "Y"}


# --- Principal: PostgreSQL ---
db_url = get_database_url()
if not db_url:
    st.warning(
        "No `DATABASE_URL` configured (environment variables or `.streamlit/secrets.toml`). "
        "Commercial views require PostgreSQL with `bigin_deal_analytics` populated by ETL."
    )
else:
    load_error: str | None = None
    try:
        with st.spinner("Loading `bigin_deal_analytics`…"):
            raw = _load_analytics_cached(db_url)
    except OperationalError as exc:
        load_error = "connection"
        raw = pd.DataFrame()
        err_s = str(exc).lower()
        st.error(
            f"No could read `bigin_deal_analytics` (connection closed or unstable): {exc}"
        )
        if "timeout" in err_s or "querycanceled" in err_s:
            st.warning(
                "The query was cancelled or waited too long. Usually happens if an **ALTER/migration** "
                "or the **sync** have the table locked, or there are `idle in transaction` sessions "
                "from Streamlit. Close Streamlit, run `python scripts/diag_bigin_analytics.py` "
                "and terminate the sessions in PostgreSQL before retrying."
            )
        else:
            st.caption(
                "Restart Streamlit and check that `.streamlit/secrets.toml` uses the same "
                "`DATABASE_URL` that the terminal. Do not run the sync in parallel with the dashboard."
            )
        if st.button("Retry load", key="retry_analytics_load"):
            _load_analytics_cached.clear()
            _cached_analytics_engine.clear()
            st.rerun()
    except (DBAPIError, Exception) as exc:
        load_error = "query"
        raw = pd.DataFrame()
        st.error(f"No could read `bigin_deal_analytics`: {exc}")

    if load_error is None and raw.empty:
        st.info(
            "The `bigin_deal_analytics` table is empty. Run "
            "`python -m services.etl.sync_bigin_deals` to populate it."
        )
    elif load_error is None:
        
        years, months, days = _year_month_day_options(raw)

        # Open Operation
        ui.section_title("Open Operation")
        y_o, m_o, d_o = _filter_date_row("op", years, months, days)
        df_o = apply_calendar_filters(raw, year=y_o, month=m_o, day=d_o, stages=None)
        open_part, _ = split_open_closed(df_o)
        pool_open = prepare_open_funnel_pool(open_part)
        if pool_open.empty and not open_part.empty:
            st.warning(
                "There are open deals, but none matches the four stages of the funnel. "
                "Check the values of `stage` in the database."
            )
        cards_open = build_funnel_stage_cards(pool_open)
        _render_funnel_flip_cards(cards_open, root_id="funnel_open_flip")

        ui.section_title("Ranking by Amount — Open Deals")
        rank_open = build_sales_ranking_by_owner(open_part)
        _render_medal_leaderboard(
            rank_open,
            deals_label="Open Deals",
            empty_msg="No Open Deals with the current filters.",
        )

        ui.section_title("Priority Work")
        pri_tbl = prepare_priority_work_open(open_part)
        if pri_tbl.empty:
            st.info("No Open Deals with reported probability to show in this section.")
        else:
            disp = pri_tbl.rename(
                columns={
                    "account_name": "Account",
                    "deal_name": "Deal",
                    "owner_name": "Comercial",
                    "amount": "Amount",
                    "business_line": "Línea de negocio",
                    "days_open": "Días abiertos",
                    "probability_pct": "Probability %",
                }
            )
            st.dataframe(disp, use_container_width=True, hide_index=True, height=min(520, 80 + 28 * len(disp)))

        ui.section_title("Business Line Table — Open Funnel")
        pivot_o = build_owner_line_count_pivot(pool_open)
        if pivot_o.empty:
            st.info("No rows for the table")
        else:
            try:
                st.dataframe(
                    style_line_pivot_red_heatmap(pivot_o),
                    use_container_width=True,
                    height=min(520, 80 + 32 * len(pivot_o)),
                )
            except Exception:
                st.dataframe(pivot_o, use_container_width=True, height=min(520, 80 + 32 * len(pivot_o)))

        ui.section_title("Deals Created by Commercial")
        freq_label = st.radio(
            "Temporal View",
            options=list(FREQ_LABEL_TO_CODE.keys()),
            horizontal=True,
            key="op_freq",
        )
        roll_o = build_deals_created_rollup(pool_open, freq=FREQ_LABEL_TO_CODE[freq_label])
        _plot_created_lines(roll_o, title="Deals Created — Open Operation")

        if st.button("Show / hide open deals details", key="toggle_detail_open"):
            st.session_state["show_detail_open"] = not st.session_state.get("show_detail_open", False)
        if st.session_state.get("show_detail_open", False):
            vo = enrich_deals_for_display(open_part)
            vcols = [c for c in _verification_columns() if c in vo.columns]
            show_o = vo[vcols] if not vo.empty else vo
            st.dataframe(show_o, use_container_width=True, height=420)

        st.markdown("---")

        # ----- Cierres -----
        ui.section_title("Closed Deals (Won / Lost)")
        y_c, m_c, d_c = _filter_date_row("cl", years, months, days)
        df_c = apply_calendar_filters(raw, year=y_c, month=m_c, day=d_c, stages=None)
        _, closed_part = split_open_closed(df_c)
        pool_closed = prepare_closed_won_lost_pool(closed_part)
        if pool_closed.empty and not closed_part.empty:
            st.warning(
                "There are closed deals that are not «Closed Won» / «Closed Lost» (nor equivalents in English); "
                "do not enter these cards."
            )

        cards_cl = build_closed_won_lost_cards(pool_closed)
        _render_funnel_flip_cards(cards_cl, root_id="funnel_closed_flip")

        ui.section_title("Ranking by Amount — Closed Deals")
        rank_closed = build_sales_ranking_by_owner(closed_part)
        _render_medal_leaderboard(
            rank_closed,
            deals_label="Closed Deals",
            empty_msg="No Closed Deals with the current filters.",
        )

        ui.section_title("Accounts — Closed Deals Won")
        won_df = prepare_closed_deals_ranked(pool_closed, won=True)
        if won_df.empty:
            st.info("No rows of closed deals won with the current filters.")
        else:
            st.dataframe(
                won_df.rename(
                    columns={
                        "account_name": "Account",
                        "business_line": "Línea de negocio",
                        "owner_name": "Comercial",
                        "deal_name": "Deal",
                        "amount": "Amount",
                    }
                ),
                use_container_width=True,
                hide_index=True,
                height=min(520, 80 + 26 * len(won_df)),
            )

        ui.section_title("Accounts — Closed Deals Lost")
        lost_df = prepare_closed_deals_ranked(pool_closed, won=False)
        if lost_df.empty:
            st.info("No rows of closed deals lost with the current filters.")
        else:
            st.dataframe(
                lost_df.rename(
                    columns={
                        "account_name": "Account",
                        "business_line": "Línea de negocio",
                        "owner_name": "Comercial",
                        "deal_name": "Deal",
                        "amount": "Amount",
                    }
                ),
                use_container_width=True,
                hide_index=True,
                height=min(520, 80 + 26 * len(lost_df)),
            )

        ui.section_title("Business Line Table — Closed Deals")
        pivot_c = build_owner_line_count_pivot(pool_closed)
        if pivot_c.empty:
            st.info("No rows for the table with the current filters.")
        else:
            try:
                st.dataframe(
                    style_line_pivot_red_heatmap(pivot_c),
                    use_container_width=True,
                    height=min(520, 80 + 32 * len(pivot_c)),
                )
            except Exception:
                st.dataframe(pivot_c, use_container_width=True, height=min(520, 80 + 32 * len(pivot_c)))

        ui.section_title("Deals Created by Commercial")
        freq_c = st.radio(
            "Temporal View",
            options=list(FREQ_LABEL_TO_CODE.keys()),
            horizontal=True,
            key="cl_freq",
        )
        roll_c = build_deals_created_rollup(pool_closed, freq=FREQ_LABEL_TO_CODE[freq_c])
        _plot_created_lines(roll_c, title="Deals Created — Closed Deals (Won + Lost)")

        if st.button("Show / hide closed deals details", key="toggle_detail_closed"):
            st.session_state["show_detail_closed"] = not st.session_state.get("show_detail_closed", False)
        if st.session_state.get("show_detail_closed", False):
            vc = enrich_deals_for_display(closed_part)
            vcols = [c for c in _verification_columns() if c in vc.columns]
            show_c = vc[vcols] if not vc.empty else vc
            st.caption("`days_to_close` = creación → `stage_modified_time`.")
            st.dataframe(show_c, use_container_width=True, height=420)
