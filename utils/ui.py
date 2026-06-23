from pathlib import Path
import base64
import html as html_module
from textwrap import dedent
from typing import Any, Callable

import pandas as pd
import streamlit as st

QCT_PLATFORM_BADGE = "Enterprise Analytics Platform"

# Inyectado en apply_global_styles y en cada render_finance_dataframe (p. ej. @st.fragment).
_FINANCE_TABLE_CSS = """
        .qct-fin-table-wrap {
            overflow-x: auto;
            margin: 0.25rem 0 1rem 0;
            background: #111111;
            border-radius: 0;
            border: none;
            padding: 0;
        }
        table.qct-fin-table {
            width: 100%;
            border-collapse: collapse;
            font-family: 'Gobold', Arial, sans-serif;
            font-size: 0.92rem;
            border-radius: 0;
        }
        table.qct-fin-table thead th {
            background-color: #FDD402 !important;
            color: #111111 !important;
            font-weight: 700 !important;
            padding: 10px 12px;
            border: 1px solid #111111 !important;
            border-bottom: 2px solid #111111 !important;
            white-space: nowrap;
            border-radius: 0 !important;
        }
        table.qct-fin-table tbody td {
            background-color: #1A1A1A !important;
            color: #F5F5F5 !important;
            padding: 8px 12px;
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            border-radius: 0 !important;
        }
        table.qct-fin-table tbody td.qct-fin-pos {
            color: #4ade80 !important;
            font-weight: 700 !important;
        }
        table.qct-fin-table tbody td.qct-fin-neg {
            color: #ff5c5c !important;
            font-weight: 700 !important;
        }
        table.qct-fin-table tbody td.qct-fin-neutral {
            color: #FDD402 !important;
            font-weight: 700 !important;
        }
        table.qct-fin-table tbody tr:hover td {
            background-color: rgba(253, 212, 2, 0.08) !important;
        }
        table.qct-fin-table .qct-fin-left {
            text-align: left !important;
            min-width: 12rem;
            font-weight: 700;
        }
        table.qct-fin-table .qct-fin-right {
            text-align: right !important;
        }
        table.qct-fin-table thead th.qct-fin-left {
            text-align: left !important;
        }
        table.qct-fin-table thead th.qct-fin-right {
            text-align: right !important;
        }
        table.qct-fin-table thead th.qct-fin-center {
            text-align: center !important;
        }
        .qct-fin-table-wrap.qct-fin-compact {
            display: inline-block;
            max-width: 100%;
        }
        .qct-fin-table-wrap.qct-fin-compact table.qct-fin-table {
            width: max-content;
            table-layout: auto;
        }
        .qct-fin-table-wrap.qct-fin-compact table.qct-fin-table th,
        .qct-fin-table-wrap.qct-fin-compact table.qct-fin-table td {
            white-space: nowrap;
            padding: 8px 14px;
        }
        table.qct-fin-table tbody tr.qct-fin-total-row td {
            background-color: #FDD402 !important;
            color: #111111 !important;
            font-weight: 700 !important;
            border-color: #111111 !important;
        }
"""


ASSETS_DIR = Path("assets")
LOGO_PATH = ASSETS_DIR / "quick_logo.png"
GOBOLD_FONT_PATH = ASSETS_DIR / "fonts" / "gobold" / "Gobold Regular.otf"


def _encode_file_to_base64(file_path: Path) -> str | None:
    if not file_path.exists():
        return None
    return base64.b64encode(file_path.read_bytes()).decode("utf-8")

def apply_global_styles() -> None:
    st.session_state.pop("_qct_finance_table_css_loaded", None)
    font_b64 = _encode_file_to_base64(GOBOLD_FONT_PATH)

    font_face = ""
    if font_b64:
        font_face = f"""
        @font-face {{
            font-family: 'Gobold';
            src: url("data:font/otf;base64,{font_b64}") format("opentype");
            font-weight: normal;
            font-style: normal;
        }}
        """

    st.markdown(
        f"""
        <style>
        {font_face}

        :root {{
            --quick-yellow: #FDD402;
            --quick-yellow-soft: #ffe96a;
            --quick-black: #111111;
            --quick-dark: #0A0A0A;
            --quick-dark-soft: #151515;
            --quick-dark-card: #1B1B1B;
            --quick-dark-border: rgba(253, 212, 2, 0.16);
            --quick-white: #FFFFFF;
            --quick-text: #F5F5F5;
            --quick-text-soft: #D9D9D9;
        }}

        html, body, [class*="css"] {{
            font-family: 'Gobold', 'Arial', sans-serif !important;
            color: var(--quick-text) !important;
            background: #0A0A0A !important;
        }}

        [data-testid="stAppViewContainer"] {{
            background: #0A0A0A !important;
        }}

        [data-testid="stMain"] {{
            background: transparent !important;
        }}

        [data-testid="stHeader"] {{
            background: rgba(0, 0, 0, 0) !important;
        }}

        .stApp {{
            background:
                radial-gradient(circle at top right, rgba(253, 212, 2, 0.10), transparent 20%),
                radial-gradient(circle at bottom left, rgba(253, 212, 2, 0.08), transparent 22%),
                linear-gradient(135deg, #050505 0%, #0B0B0B 40%, #111111 100%) !important;
            color: var(--quick-text) !important;
        }}

        [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #000000 0%, #111111 100%);
            border-right: 1px solid rgba(253, 212, 2, 0.18);
        }}

        [data-testid="stSidebar"] * {{
            color: #F5F5F5 !important;
        }}

        /* ===== SIDEBAR INPUTS ===== */

        [data-testid="stSidebar"] .stMarkdown,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] div {{
            color: #F5F5F5 !important;
        }}

        [data-testid="stSidebar"] .stSelectbox label,
        [data-testid="stSidebar"] .stFileUploader label {{
            color: #F5F5F5 !important;
            font-weight: 600 !important;
        }}

        [data-testid="stSidebar"] [data-baseweb="select"] > div {{
            background: #111111 !important;
            color: #F5F5F5 !important;
            border: 1px solid rgba(253, 212, 2, 0.18) !important;
            border-radius: 12px !important;
        }}

        [data-testid="stSidebar"] [data-baseweb="select"] span {{
            color: #F5F5F5 !important;
        }}

        [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] {{
            color: #F5F5F5 !important;
        }}

        [data-testid="stSidebar"] input,
        [data-testid="stSidebar"] textarea,
        [data-testid="stSidebar"] select {{
            color: #F5F5F5 !important;
        }}

        /* ===== SIDEBAR NAVIGATION ===== */

        [data-testid="stSidebarNav"] a {{
            background: transparent !important;
            color: #F5F5F5 !important;
            border-radius: 12px !important;
            transition: all 0.2s ease-in-out !important;
            padding-top: 0.35rem !important;
            padding-bottom: 0.35rem !important;
        }}

        [data-testid="stSidebarNav"] a:hover {{
            background-color: #FDD402 !important;
            color: #111111 !important;
        }}

        [data-testid="stSidebarNav"] a:hover * {{
            color: #111111 !important;
        }}

        [data-testid="stSidebarNav"] a[aria-current="page"] {{
            background-color: #FDD402 !important;
            color: #111111 !important;
            font-weight: 700 !important;
            box-shadow: 0 4px 12px rgba(253, 212, 2, 0.20);
        }}

        [data-testid="stSidebarNav"] a[aria-current="page"] * {{
            color: #111111 !important;
        }}

        [data-testid="stSidebarNav"] a svg {{
            fill: currentColor !important;
        }}

        .block-container {{
            padding-top: 2rem;
            padding-bottom: 2rem;
        }}

        .qct-hero {{
            background: linear-gradient(135deg, rgba(17,17,17,0.98) 0%, rgba(28,28,28,0.95) 100%);
            border: 1px solid rgba(253, 212, 2, 0.22);
            border-radius: 24px;
            padding: 32px 34px;
            box-shadow: 0 18px 45px rgba(0, 0, 0, 0.28);
            position: relative;
            overflow: hidden;
            margin-bottom: 18px;
        }}

        .qct-hero::after {{
            content: "";
            position: absolute;
            top: -40px;
            right: -40px;
            width: 180px;
            height: 180px;
            background: radial-gradient(circle, rgba(253,212,2,0.30) 0%, rgba(253,212,2,0.02) 70%);
            border-radius: 50%;
        }}

        .qct-badge {{
            display: inline-block;
            background: var(--quick-yellow);
            color: var(--quick-black);
            font-size: 0.78rem;
            letter-spacing: 0.08rem;
            padding: 8px 14px;
            border-radius: 999px;
            margin-bottom: 14px;
            font-weight: 700;
        }}

        .qct-hero-title {{
            color: var(--quick-white);
            font-size: 2.6rem;
            margin: 0;
            line-height: 1.05;
            font-weight: 700;
        }}

        .qct-hero-subtitle {{
            color: #F4F4F4;
            font-size: 1.02rem;
            margin-top: 10px;
            max-width: 900px;
            line-height: 1.6;
        }}

        .qct-section-title {{
            font-size: 1.25rem;
            color: var(--quick-yellow);
            margin-top: 0.6rem;
            margin-bottom: 0.9rem;
            font-weight: 700;
        }}

        .qct-card {{
            background: rgba(24, 24, 24, 0.92);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(253, 212, 2, 0.14);
            border-radius: 20px;
            padding: 20px;
            min-height: 165px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.20);
        }}

        .qct-card-title {{
            font-size: 1rem;
            margin-bottom: 0.55rem;
            color: var(--quick-yellow);
        }}

        .qct-card-text {{
            font-size: 0.93rem;
            color: var(--quick-text-soft);
            line-height: 1.55;
        }}

        .qct-panel {{
            background: rgba(20, 20, 20, 0.88);
            border: 1px solid rgba(253, 212, 2, 0.14);
            border-radius: 20px;
            padding: 22px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
        }}

        .qct-panel-title {{
            margin-top: 0;
            color: var(--quick-yellow);
            font-size: 1.1rem;
        }}

        .qct-text {{
            font-size: 0.95rem;
            line-height: 1.65;
            color: var(--quick-text-soft);
        }}

        .qct-list {{
            color: var(--quick-text-soft);
            line-height: 1.75;
            padding-left: 1.2rem;
        }}

        .qct-highlight-box {{
            height: 100%;
            background: linear-gradient(180deg, #FDD402 0%, #FFE45E 100%);
            border-radius: 22px;
            padding: 24px;
            border: 1px solid rgba(17, 17, 17, 0.1);
            box-shadow: 0 12px 28px rgba(17,17,17,0.10);
        }}

        .qct-highlight-label {{
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.08rem;
            color: #333333;
            margin-bottom: 10px;
        }}

        .qct-highlight-title {{
            font-size: 1.6rem;
            color: #111111;
            margin-bottom: 12px;
            line-height: 1.15;
        }}

        .qct-highlight-text {{
            color: #1C1C1C;
            line-height: 1.6;
            font-size: 0.95rem;
        }}

        .qct-page-header {{
            background: rgba(18, 18, 18, 0.92);
            border: 1px solid rgba(253, 212, 2, 0.14);
            border-radius: 22px;
            padding: 22px 24px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
            margin-bottom: 18px;
        }}

        .qct-page-title {{
            margin: 0;
            color: var(--quick-yellow);
            font-size: 2rem;
        }}

        .qct-page-subtitle {{
            margin-top: 8px;
            color: var(--quick-text-soft);
            font-size: 0.95rem;
        }}

        .qct-stat {{
            background: rgba(20, 20, 20, 0.92);
            border: 1px solid rgba(253, 212, 2, 0.14);
            border-radius: 18px;
            padding: 18px 20px;
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.15);
        }}

        .qct-stat-label {{
            font-size: 0.84rem;
            color: var(--quick-text-soft);
            text-transform: uppercase;
            letter-spacing: 0.06rem;
        }}

        .qct-stat-value {{
            font-size: 1.7rem;
            color: var(--quick-yellow);
            margin-top: 6px;
        }}

        .qct-empty-state {{
            background: rgba(18, 18, 18, 0.90);
            border: 1px dashed rgba(253, 212, 2, 0.22);
            border-radius: 20px;
            padding: 48px 24px;
            text-align: center;
        }}

        .qct-empty-state-title {{
            font-size: 1.4rem;
            color: var(--quick-yellow);
            margin-bottom: 8px;
        }}

        .qct-empty-state-text {{
            font-size: 0.95rem;
            color: var(--quick-text-soft);
        }}

        .stButton > button {{
            background: var(--quick-yellow) !important;
            color: var(--quick-black) !important;
            border: 1px solid var(--quick-yellow) !important;
            border-radius: 12px !important;
            padding: 0.6rem 1.2rem !important;
            font-weight: 700 !important;
            box-shadow: 0 8px 20px rgba(0,0,0,0.18);
        }}

        .stDownloadButton > button {{
            background: var(--quick-yellow) !important;
            color: var(--quick-black) !important;
            border: 1px solid var(--quick-yellow) !important;
            border-radius: 12px !important;
            padding: 0.6rem 1.2rem !important;
            font-weight: 700 !important;
        }}

        .stFileUploader {{
            background: rgba(20, 20, 20, 0.92);
            border-radius: 18px;
            padding: 10px;
            border: 1px solid rgba(253, 212, 2, 0.14);
            color: var(--quick-text) !important;
        }}

        .stAlert {{
            background: rgba(20, 20, 20, 0.95) !important;
            color: #F5F5F5 !important;
            border: 1px solid rgba(253, 212, 2, 0.12) !important;
        }}

        div[data-testid="stDataFrame"] {{
            background: #111111 !important;
            border-radius: 0 !important;
            border: 1px solid rgba(253, 212, 2, 0.35) !important;
            padding: 0 !important;
        }}

        div[data-testid="stDataFrame"] thead tr th {{
            background-color: #FDD402 !important;
            color: #111111 !important;
            font-family: 'Gobold', 'Arial', sans-serif !important;
            font-weight: 700 !important;
            border: 1px solid #111111 !important;
            border-bottom: 2px solid #111111 !important;
            border-radius: 0 !important;
        }}

        div[data-testid="stDataFrame"] tbody tr td {{
            background-color: #1A1A1A !important;
            color: #F5F5F5 !important;
            font-family: 'Gobold', 'Arial', sans-serif !important;
            border: 1px solid rgba(255,255,255,0.08) !important;
            border-radius: 0 !important;
        }}

        div[data-testid="stDataFrame"] thead tr th:first-child,
        div[data-testid="stDataFrame"] tbody tr td:first-child {{
            text-align: left !important;
        }}

        div[data-testid="stDataFrame"] thead tr th:not(:first-child),
        div[data-testid="stDataFrame"] tbody tr td:not(:first-child) {{
            text-align: right !important;
        }}

        div[data-testid="stDataFrame"] tbody tr:hover td {{
            background-color: rgba(253, 212, 2, 0.08) !important;
        }}

        [data-testid="stDataEditor"] {{
            background: #111111 !important;
            border-radius: 0 !important;
            border: 1px solid rgba(253, 212, 2, 0.35) !important;
        }}

        [data-testid="stDataEditor"] thead tr th {{
            background-color: #FDD402 !important;
            color: #111111 !important;
            font-family: 'Gobold', 'Arial', sans-serif !important;
            font-weight: 700 !important;
        }}

        [data-testid="stDataEditor"] tbody tr td {{
            background-color: #1A1A1A !important;
            color: #F5F5F5 !important;
            font-family: 'Gobold', 'Arial', sans-serif !important;
        }}

        .qct-kpi-card{{
            background: linear-gradient(145deg, #111111, #1a1a1a);
            border-radius:18px;
            padding:22px;
            text-align:center;
            border:1px solid rgba(253,212,2,0.18);
            box-shadow: 0 10px 25px rgba(0,0,0,0.35);
            transition: all 0.25s ease-in-out;

            height: 280px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }}

        .qct-kpi-card:hover{{
            transform: translateY(-4px);
            box-shadow: 0 16px 35px rgba(0,0,0,0.45);
        }}

        .qct-funnel-card{{
            border:1px solid rgba(253,212,2,0.28);
            border-radius:12px;
            padding:14px 12px;
            background:linear-gradient(165deg,#1B1B1B 0%,#141414 100%);
            min-height:200px;
            transition: all 0.25s ease-in-out;
            box-shadow: 0 8px 20px rgba(0,0,0,0.35);
        }}
        .qct-funnel-card:hover{{
            transform: translateY(-4px);
            box-shadow: 0 14px 32px rgba(0,0,0,0.48);
        }}

        .qct-kpi-title{{
            font-size:12px;
            color:#aaa;
            letter-spacing:1.5px;
            text-transform:uppercase;
        }}

        .qct-kpi-value{{
            font-size:42px;
            font-weight:800;
            color:#FDD402;
        }}

        .qct-kpi-sub{{
            font-size:13px;
            color:#bbb;
            margin-top:6px;
        }}

        .qct-vsm-wrapper{{
            background: rgba(20, 20, 20, 0.88);
            border: 1px solid rgba(253, 212, 2, 0.14);
            border-radius: 22px;
            padding: 26px 22px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
        }}

        .qct-vsm-flow{{
            display:flex;
            align-items:center;
            justify-content:space-between;
            gap:18px;
            margin-bottom:22px;
        }}

        .qct-vsm-card{{
            flex:1;
            min-height:160px;
            background: rgba(255,255,255,0.03);
            border: 1px solid rgba(255,255,255,0.08);
            border-radius:16px;
            padding:22px 18px;
            text-align:center;
            display:flex;
            flex-direction:column;
            justify-content:center;
        }}

        .qct-vsm-card.qct-vsm-card--outbound-metrics{{
            min-height:220px;
            justify-content:flex-start;
            padding-top:18px;
        }}

        .qct-vsm-icon{{
            font-size:28px;
            margin-bottom:10px;
        }}

        .qct-vsm-title{{
            font-size:1.05rem;
            color:#F5F5F5;
            font-weight:700;
            margin-bottom:8px;
        }}

        .qct-vsm-main{{
            font-size:2rem;
            font-weight:800;
            color:#FDD402;
            line-height:1.1;
        }}

        .qct-vsm-sub{{
            font-size:0.95rem;
            color:#B8B8B8;
            margin-top:8px;
        }}

        .qct-vsm-sub-muted{{
            font-size:0.88rem;
            color:#8B8B8B;
            margin-top:4px;
        }}

        .qct-vsm-arrow-block{{
            min-width:105px;
            display:flex;
            flex-direction:column;
            align-items:center;
            justify-content:center;
            gap:8px;
        }}

        .qct-vsm-pill{{
            font-size:0.95rem;
            font-weight:700;
            padding:4px 12px;
            border-radius:10px;
            display:inline-block;
        }}

        .qct-vsm-pill-green{{
            background: rgba(34,197,94,0.12);
            color:#22c55e;
        }}

        .qct-vsm-pill-red{{
            background: rgba(239,68,68,0.12);
            color:#ef4444;
        }}

        .qct-vsm-arrow-label{{
            font-size:0.9rem;
            font-weight:700;
        }}

        .qct-vsm-arrow-label-green{{
            color:#22c55e;
        }}

        .qct-vsm-arrow-label-red{{
            color:#ef4444;
        }}

        .qct-vsm-arrow{{
            width:100%;
            height:2px;
            position:relative;
        }}

        .qct-vsm-arrow::after{{
            content:"";
            position:absolute;
            right:-1px;
            top:-4px;
            border-top:5px solid transparent;
            border-bottom:5px solid transparent;
        }}

        .qct-vsm-arrow-green{{
            background:#22c55e;
        }}

        .qct-vsm-arrow-green::after{{
            border-left:8px solid #22c55e;
        }}

        .qct-vsm-arrow-red{{
            background:#ef4444;
        }}

        .qct-vsm-arrow-red::after{{
            border-left:8px solid #ef4444;
        }}

        .qct-vsm-bar-wrap{{
            margin-top:8px;
            background: rgba(255,255,255,0.03);
            border: 1px solid rgba(255,255,255,0.08);
            border-radius:14px;
            padding:18px 18px 14px 18px;
        }}

        .qct-vsm-bar-row{{
            display:flex;
            align-items:center;
            gap:14px;
        }}

        .qct-vsm-bar-label{{
            min-width:140px;
            font-size:0.96rem;
            color:#F5F5F5;
            font-weight:700;
        }}

        .qct-vsm-bar{{
            flex:1;
            height:12px;
            border-radius:999px;
            overflow:hidden;
            background:#242424;
            display:flex;
        }}

        .qct-vsm-bar-green{{
            background:#22c55e;
            height:100%;
        }}

        .qct-vsm-bar-red{{
            background:#ef4444;
            height:100%;
        }}

        .qct-vsm-bar-value{{
            min-width:56px;
            text-align:right;
            font-size:0.95rem;
            font-weight:700;
        }}

        .qct-vsm-bar-value-green{{
            color:#22c55e;
        }}

        .qct-vsm-bar-value-red{{
            color:#ef4444;
        }}

        .qct-kpi-card-compact{{
            background: linear-gradient(145deg, #111111, #1a1a1a);
            border-radius:18px;
            padding:12px 12px 10px;
            text-align:center;
            border:1px solid rgba(253,212,2,0.18);
            box-shadow: 0 10px 25px rgba(0,0,0,0.35);
            transition: all 0.25s ease-in-out;
            min-height: auto;
            height: auto;
            width: calc(100% - 8px);
            margin: 4px 4px;
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
            gap: 4px;
            box-sizing: border-box;
        }}

        .qct-kpi-card-compact.qct-kpi-card-uniform{{
            min-height: 96px;
            height: 96px;
            justify-content: center;
        }}

        .qct-kpi-card-compact .qct-kpi-value{{
            font-size: 30px;
            line-height: 1.05;
            margin: 0;
        }}

        .qct-kpi-card-compact .qct-kpi-sub{{
            margin-top: 0;
            margin-bottom: 0;
            line-height: 1.35;
            padding-bottom: 0;
        }}

        .qct-product-rank-list {{
            display: flex;
            flex-direction: column;
            gap: 18px;
            margin: 8px 0 4px 0;
        }}

        .qct-product-rank-item {{
            display: grid;
            grid-template-columns: 56px minmax(200px, 280px) 1fr;
            gap: 22px;
            align-items: stretch;
            padding: 18px 22px;
            border-radius: 20px;
            background: linear-gradient(135deg, rgba(22, 22, 22, 0.96) 0%, rgba(14, 14, 14, 0.98) 100%);
            border: 1px solid rgba(253, 212, 2, 0.14);
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.28);
            transition: border-color 0.2s ease, transform 0.2s ease;
        }}

        .qct-product-rank-item:hover {{
            border-color: rgba(253, 212, 2, 0.32);
            transform: translateY(-1px);
        }}

        .qct-product-rank-item--featured {{
            border-color: rgba(253, 212, 2, 0.42);
            box-shadow:
                0 0 0 1px rgba(253, 212, 2, 0.08),
                0 16px 40px rgba(0, 0, 0, 0.35),
                inset 0 1px 0 rgba(255, 255, 255, 0.04);
        }}

        .qct-product-rank-badge {{
            display: flex;
            align-items: center;
            justify-content: center;
            align-self: center;
            width: 48px;
            height: 48px;
            border-radius: 14px;
            background: rgba(253, 212, 2, 0.12);
            border: 1px solid rgba(253, 212, 2, 0.35);
            color: var(--quick-yellow);
            font-size: 1.15rem;
            font-weight: 800;
            letter-spacing: 0.02em;
        }}

        .qct-product-rank-item--featured .qct-product-rank-badge {{
            background: linear-gradient(145deg, rgba(253, 212, 2, 0.28), rgba(253, 212, 2, 0.08));
            color: #111111;
        }}

        .qct-product-rank-media {{
            position: relative;
            min-height: 200px;
            border-radius: 16px;
            overflow: hidden;
            background:
                radial-gradient(circle at 30% 20%, rgba(253, 212, 2, 0.08), transparent 55%),
                #0f0f0f;
            border: 1px solid rgba(255, 255, 255, 0.06);
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        .qct-product-rank-item--featured .qct-product-rank-media {{
            min-height: 220px;
        }}

        .qct-product-rank-media img {{
            width: 100%;
            height: 100%;
            min-height: 200px;
            object-fit: contain;
            object-position: center;
            padding: 14px;
            display: block;
        }}

        .qct-product-rank-placeholder {{
            display: none;
            align-items: center;
            justify-content: center;
            width: 100%;
            height: 100%;
            min-height: 200px;
            color: rgba(253, 212, 2, 0.55);
            font-size: 2.4rem;
            font-weight: 800;
            letter-spacing: 0.08em;
        }}

        .qct-product-rank-body {{
            display: flex;
            flex-direction: column;
            justify-content: center;
            gap: 14px;
            min-width: 0;
        }}

        .qct-product-rank-eyebrow {{
            font-size: 0.72rem;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            color: rgba(253, 212, 2, 0.75);
            font-weight: 700;
        }}

        .qct-product-rank-sku {{
            font-size: clamp(1.35rem, 2.2vw, 1.85rem);
            line-height: 1.15;
            color: var(--quick-white);
            font-weight: 800;
            word-break: break-word;
        }}

        .qct-product-rank-metrics {{
            display: grid;
            grid-template-columns: repeat(2, minmax(140px, 1fr));
            gap: 14px;
            margin-top: 4px;
        }}

        .qct-product-rank-metric {{
            padding: 14px 16px;
            border-radius: 14px;
            background: rgba(0, 0, 0, 0.35);
            border: 1px solid rgba(255, 255, 255, 0.06);
        }}

        .qct-product-rank-metric-label {{
            font-size: 0.72rem;
            letter-spacing: 0.1em;
            text-transform: uppercase;
            color: var(--quick-text-soft);
            margin-bottom: 6px;
            font-weight: 600;
        }}

        .qct-product-rank-metric-value {{
            font-size: clamp(1.6rem, 2.5vw, 2.15rem);
            line-height: 1;
            color: var(--quick-yellow);
            font-weight: 800;
        }}

        @media (max-width: 900px) {{
            .qct-product-rank-item {{
                grid-template-columns: 48px 1fr;
                grid-template-rows: auto auto;
            }}
            .qct-product-rank-media {{
                grid-column: 1 / -1;
            }}
            .qct-product-rank-badge {{
                grid-row: 1;
            }}
            .qct-product-rank-body {{
                grid-column: 2;
            }}
        }}

        .qct-product-rank-placeholder-native {{
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 90px;
            border-radius: 16px;
            background: #0f0f0f;
            border: 1px solid rgba(255, 255, 255, 0.06);
            color: rgba(253, 212, 2, 0.55);
            font-size: 1.6rem;
            font-weight: 800;
            letter-spacing: 0.08em;
        }}

        .qct-product-rank-compact-marker {{
            display: none;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(
            .qct-product-rank-compact-marker
        ) {{
            padding: 14px 12px 16px 12px;
            background: linear-gradient(
                165deg,
                rgba(26, 26, 26, 0.98) 0%,
                rgba(10, 10, 10, 0.99) 100%
            );
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(
            .qct-product-rank-compact-marker--featured
        ) {{
            border-color: rgba(253, 212, 2, 0.5) !important;
            box-shadow:
                0 0 0 1px rgba(253, 212, 2, 0.12),
                0 12px 28px rgba(0, 0, 0, 0.35) !important;
        }}

        .qct-product-rank-compact-header {{
            display: flex;
            justify-content: center;
            margin-bottom: 12px;
        }}

        .qct-product-rank-compact-badge {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-width: 56px;
            height: 56px;
            padding: 0 16px;
            border-radius: 16px;
            background: rgba(253, 212, 2, 0.1);
            border: 1px solid rgba(253, 212, 2, 0.32);
            color: var(--quick-yellow);
            font-size: 1.45rem;
            font-weight: 800;
            letter-spacing: 0.02em;
            line-height: 1;
        }}

        .qct-product-rank-compact-badge--featured {{
            background: linear-gradient(
                145deg,
                rgba(253, 212, 2, 0.95) 0%,
                rgba(253, 212, 2, 0.55) 100%
            );
            color: #111111;
            border-color: rgba(253, 212, 2, 0.85);
            box-shadow: 0 6px 18px rgba(253, 212, 2, 0.28);
        }}

        .qct-product-rank-compact-badge--silver {{
            background: linear-gradient(145deg, rgba(200, 200, 200, 0.22), rgba(120, 120, 120, 0.12));
            border-color: rgba(200, 200, 200, 0.35);
            color: #e8e8e8;
        }}

        .qct-product-rank-compact-badge--bronze {{
            background: linear-gradient(145deg, rgba(205, 140, 70, 0.25), rgba(120, 80, 40, 0.12));
            border-color: rgba(205, 140, 70, 0.4);
            color: #e8c89a;
        }}

        .qct-product-rank-compact-media-start {{
            display: none;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(
            .qct-product-rank-compact-marker
        ) [data-testid="stImage"] {{
            display: flex !important;
            align-items: center;
            justify-content: center;
            min-height: 118px;
            padding: 10px;
            border-radius: 14px;
            background:
                radial-gradient(circle at 30% 20%, rgba(253, 212, 2, 0.07), transparent 55%),
                #0c0c0c;
            border: 1px solid rgba(255, 255, 255, 0.08);
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(
            .qct-product-rank-compact-marker
        ) [data-testid="stImage"] img {{
            max-height: 108px !important;
            width: auto !important;
            max-width: 100%;
            margin: 0 auto;
            object-fit: contain;
        }}

        .qct-product-rank-compact-sku {{
            font-size: 1.12rem;
            line-height: 1.2;
            color: var(--quick-white);
            font-weight: 800;
            margin-bottom: 5px;
            word-break: break-word;
        }}

        .qct-product-rank-compact-desc {{
            font-size: 0.82rem;
            line-height: 1.35;
            color: var(--quick-text-soft);
            font-weight: 500;
            margin-bottom: 12px;
            word-break: break-word;
            min-height: 2.5em;
        }}

        .qct-product-rank-compact-stat {{
            margin-bottom: 8px;
            padding: 8px 10px;
            border-radius: 10px;
            background: rgba(0, 0, 0, 0.28);
            border: 1px solid rgba(255, 255, 255, 0.05);
        }}

        .qct-product-rank-compact-stat-label {{
            font-size: 0.64rem;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: rgba(217, 217, 217, 0.8);
            font-weight: 600;
            margin-bottom: 3px;
        }}

        .qct-product-rank-compact-stat-value {{
            font-size: 1.22rem;
            line-height: 1.1;
            color: var(--quick-yellow);
            font-weight: 800;
        }}

        .qct-product-rank-placeholder-compact {{
            display: flex;
            align-items: center;
            justify-content: center;
            width: 100%;
            min-height: 118px;
            border-radius: 14px;
            background: #0c0c0c;
            border: 1px solid rgba(255, 255, 255, 0.08);
            color: rgba(253, 212, 2, 0.55);
            font-size: 1.4rem;
            font-weight: 800;
            letter-spacing: 0.06em;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(
            .qct-product-rank-native-card--featured
        ) {{
            border-color: rgba(253, 212, 2, 0.45) !important;
            box-shadow:
                0 0 0 1px rgba(253, 212, 2, 0.1),
                0 14px 36px rgba(0, 0, 0, 0.32) !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(
            .qct-product-rank-native-marker
        ) {{
            margin-bottom: 14px;
            background: linear-gradient(
                135deg,
                rgba(22, 22, 22, 0.96) 0%,
                rgba(14, 14, 14, 0.98) 100%
            );
        }}

        {_FINANCE_TABLE_CSS}
        </style>
        """,
        unsafe_allow_html=True,
    )

def render_sidebar_brand() -> None:
    st.sidebar.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    if LOGO_PATH.exists():
        st.sidebar.image(str(LOGO_PATH), use_container_width=True)

    st.sidebar.markdown(
        """
        <div style="margin-top:8px; margin-bottom:18px;">
            <div style="font-size:1.2rem; color:#FDD402; font-weight:700;">Quick Control Tower</div>
            <div style="font-size:0.85rem; color:#E8E8E8;">Enterprise Data & Analytics Platform</div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.sidebar.markdown("---")
    st.sidebar.caption("Corporate Intelligence • Automation • Analytics")

    try:
        from utils.auth import render_logout_button

        render_logout_button()
    except ImportError:
        pass


def page_header(title: str, subtitle: str) -> None:
    """Encabezado corporativo unificado (mismo diseño que Home)."""
    safe_title = html_module.escape(title)
    safe_subtitle = html_module.escape(subtitle)
    safe_badge = html_module.escape(QCT_PLATFORM_BADGE)
    st.markdown(
        f"""
        <div class="qct-hero">
            <div class="qct-badge">{safe_badge}</div>
            <h1 class="qct-hero-title">{safe_title}</h1>
            <p class="qct-hero-subtitle">{safe_subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def hero_banner(title: str, subtitle: str, badge: str | None = None) -> None:
    """Alias de ``page_header``; el slogan corporativo es siempre el mismo."""
    page_header(title, subtitle)

def section_title(title: str) -> None:
    st.markdown(f'<div class="qct-section-title">{title}</div>', unsafe_allow_html=True)


def _inject_finance_table_styles() -> None:
    """Reinyecta CSS en cada rerun (Streamlit reconstruye el DOM; no usar session_state)."""
    st.markdown(f"<style>{_FINANCE_TABLE_CSS}</style>", unsafe_allow_html=True)


def finance_growth_cell_class(value: object) -> str:
    """Clase CSS para celdas de crecimiento % (verde/rojo/amarillo)."""
    text = str(value or "").strip()
    if not text or text == "—":
        return ""
    try:
        pct = float(text.replace("%", "").replace("+", ""))
    except ValueError:
        return ""
    if pct < 0:
        return "qct-fin-neg"
    if pct > 0:
        return "qct-fin-pos"
    return "qct-fin-neutral"


def _render_csv_download_row(
    df: pd.DataFrame,
    *,
    label: str,
    file_name: str,
    key: str,
) -> None:
    """Fila de descarga CSV (mismo layout que Budget Compliance)."""
    from utils.formatters import finance_table_for_csv_export

    if df is None or df.empty:
        return
    export_df = finance_table_for_csv_export(df)
    dl_col, _ = st.columns([1.4, 5])
    with dl_col:
        st.download_button(
            label=label,
            data=export_df.to_csv(index=False).encode("utf-8-sig"),
            file_name=file_name,
            mime="text/csv",
            key=key,
        )


def render_exportable_dataframe(
    df: pd.DataFrame,
    *,
    label_column: str | None = None,
    use_finance_table: bool = False,
    use_container_width: bool = True,
    download_label: str | None = None,
    download_file_name: str | None = None,
    download_key: str | None = None,
    download_df: pd.DataFrame | None = None,
    show_download: bool | None = None,
) -> None:
    """Tabla exportable; ``st.dataframe`` incluye descarga nativa (sin botón CSV extra)."""
    if df is None or df.empty:
        st.info("No data to display.")
        return

    if show_download is None:
        show_download = use_finance_table or bool(
            download_label and download_file_name and download_key
        )
    if show_download and download_label and download_file_name and download_key:
        csv_source = download_df if download_df is not None else df
        _render_csv_download_row(
            csv_source,
            label=download_label,
            file_name=download_file_name,
            key=download_key,
        )
    if use_finance_table:
        render_finance_dataframe(
            df,
            label_column=label_column or "BL",
            use_container_width=use_container_width,
        )
    else:
        st.dataframe(df, use_container_width=use_container_width, hide_index=True)


def render_finance_dataframe(
    df: pd.DataFrame,
    *,
    label_column: str = "BL",
    use_container_width: bool = True,
    compact: bool = False,
    column_cell_style: dict[str, Callable[[object], str]] | None = None,
    column_cell_class: dict[str, Callable[[object], str]] | None = None,
    download_label: str | None = None,
    download_file_name: str | None = None,
    download_key: str | None = None,
    download_df: pd.DataFrame | None = None,
) -> None:
    """Tabla financiera unificada (mismo formato que Budget Compliance)."""
    if df is None or df.empty:
        st.info("No data to display.")
        return

    if download_label and download_file_name and download_key:
        _render_csv_download_row(
            download_df if download_df is not None else df,
            label=download_label,
            file_name=download_file_name,
            key=download_key,
        )

    _inject_finance_table_styles()

    def _cell_class(column: str) -> str:
        if str(column) == label_column:
            return "qct-fin-left"
        return "qct-fin-right"

    wrap_class = "qct-fin-table-wrap qct-fin-compact" if compact else "qct-fin-table-wrap"
    parts: list[str] = [f'<div class="{wrap_class}"><table class="qct-fin-table">']
    parts.append("<thead><tr>")
    for col in df.columns:
        parts.append(
            f'<th class="{_cell_class(col)}">{html_module.escape(str(col))}</th>'
        )
    parts.append("</tr></thead><tbody>")

    for _, row in df.iterrows():
        row_label = row.get(label_column) if label_column in df.columns else None
        row_attr = ""
        if row_label is not None and str(row_label).strip().upper() == "TOTAL":
            row_attr = ' class="qct-fin-total-row"'
        parts.append(f"<tr{row_attr}>")
        for col in df.columns:
            value = row[col]
            if value is None or (isinstance(value, float) and pd.isna(value)):
                text = "0"
            else:
                text = html_module.escape(str(value))
            extra_style = ""
            if column_cell_style and col in column_cell_style:
                style_fn = column_cell_style[col]
                if callable(style_fn):
                    extra = style_fn(value)
                    if extra:
                        extra_style = f' style="{extra}"'
            cell_classes = _cell_class(col)
            if column_cell_class and col in column_cell_class:
                class_fn = column_cell_class[col]
                if callable(class_fn):
                    growth_class = class_fn(value)
                    if growth_class:
                        cell_classes = f"{cell_classes} {growth_class}"
            parts.append(f'<td class="{cell_classes}"{extra_style}>{text}</td>')
        parts.append("</tr>")

    parts.append("</tbody></table></div>")
    width_style = "width:100%;" if use_container_width else ""
    st.markdown(
        f'<div style="{width_style}">{"".join(parts)}</div>',
        unsafe_allow_html=True,
    )


def render_quotes_status_summary_table(rows: list[Any]) -> None:
    """Tabla HTML Won / Pending por BL (mismo estilo que Budget Compliance)."""
    from services.finance_quotes import format_quotes_status_summary_cell

    if not rows:
        st.info("No quotes data to display.")
        return

    _inject_finance_table_styles()
    sub_headers = ("QTY", "$ USD", "PROFIT", "% PROFIT")
    status_titles = ("WON", "PENDING", "LOST")

    parts: list[str] = [
        '<div class="qct-fin-table-wrap"><table class="qct-fin-table">',
        "<thead>",
        '<tr><th rowspan="2" class="qct-fin-center">BL</th>',
    ]
    for title in status_titles:
        parts.append(
            f'<th colspan="4" class="qct-fin-center">{html_module.escape(title)}</th>'
        )
    parts.append("</tr><tr>")
    for _title in status_titles:
        for sub in sub_headers:
            parts.append(
                f'<th class="qct-fin-center">{html_module.escape(sub)}</th>'
            )
    parts.append("</tr></thead><tbody>")

    for row in rows:
        row_attr = ' class="qct-fin-total-row"' if row.is_total else ""
        parts.append(f"<tr{row_attr}>")
        parts.append(
            f'<td class="qct-fin-left">{html_module.escape(str(row.bl_label))}</td>'
        )
        for cell in (row.won, row.pending, row.lost):
            qty, usd, profit, pct = format_quotes_status_summary_cell(cell)
            parts.extend(
                [
                    f'<td class="qct-fin-right">{html_module.escape(qty)}</td>',
                    f'<td class="qct-fin-right">{html_module.escape(usd)}</td>',
                    f'<td class="qct-fin-right">{html_module.escape(profit)}</td>',
                    f'<td class="qct-fin-right">{html_module.escape(pct)}</td>',
                ]
            )
        parts.append("</tr>")

    parts.append("</tbody></table></div>")
    st.markdown(
        f'<div style="width:100%;">{"".join(parts)}</div>',
        unsafe_allow_html=True,
    )


def feature_card(title: str, description: str) -> None:
    st.markdown(
        f"""
        <div class="qct-card">
            <div class="qct-card-title">{title}</div>
            <div class="qct-card-text">{description}</div>
        </div>
        """,
        unsafe_allow_html=True
    )

def stat_card(label: str, value: str) -> None:
    st.markdown(
        f"""
        <div class="qct-stat">
            <div class="qct-stat-label">{label}</div>
            <div class="qct-stat-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True
    )

def value_stream_map_outbound_card(
    time_start_operation: dict,
    time_picking: dict,
    time_stage: dict,
    time_process_complete: dict,
):
    def render_time_block(metrics: dict) -> str:
        avg_days = float(metrics.get("avg_days", 0) or 0)
        avg_hours = float(metrics.get("avg_hours", 0) or 0)
        median_days = float(metrics.get("median_days", 0) or 0)
        median_hours = float(metrics.get("median_hours", 0) or 0)
        return (
            f'<div class="qct-vsm-sub-muted"><strong>Average</strong></div>'
            f'<div class="qct-vsm-sub-muted">{avg_days:.2f} Days</div>'
            f'<div class="qct-vsm-sub-muted">{avg_hours:.2f} Hours</div>'
        )

    st.markdown(
        dedent(
            f"""
            <div class="qct-vsm-wrapper">
                <div class="qct-vsm-flow">
                    <div class="qct-vsm-card qct-vsm-card--outbound-metrics">
                        <div class="qct-vsm-icon">🕒</div>
                        <div class="qct-vsm-title">Operation Start Time</div>
                        {render_time_block(time_start_operation)}
                    </div>
                    <div class="qct-vsm-arrow-block">
                        <div class="qct-vsm-arrow qct-vsm-arrow-green"></div>
                    </div>
                    <div class="qct-vsm-card qct-vsm-card--outbound-metrics">
                        <div class="qct-vsm-icon">📋</div>
                        <div class="qct-vsm-title">Picking Time</div>
                        {render_time_block(time_picking)}
                    </div>
                    <div class="qct-vsm-arrow-block">
                        <div class="qct-vsm-arrow qct-vsm-arrow-green"></div>
                    </div>
                    <div class="qct-vsm-card qct-vsm-card--outbound-metrics">
                        <div class="qct-vsm-icon">📦</div>
                        <div class="qct-vsm-title">Stage Time</div>
                        {render_time_block(time_stage)}
                    </div>
                    <div class="qct-vsm-arrow-block">
                        <div class="qct-vsm-arrow qct-vsm-arrow-red"></div>
                    </div>
                    <div class="qct-vsm-card qct-vsm-card--outbound-metrics">
                        <div class="qct-vsm-icon">🚚</div>
                        <div class="qct-vsm-title">Total Processing Time</div>
                        {render_time_block(time_process_complete)}
                    </div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def dispatch_total_card(title, value, subtitle="", *, uniform: bool = False):
    sub_html = (
        f'<div class="qct-kpi-sub">{subtitle}</div>' if str(subtitle or "").strip() else ""
    )
    uniform_class = " qct-kpi-card-uniform" if uniform else ""
    html = f"""
    <div class="qct-kpi-card qct-kpi-card-compact{uniform_class}">
        <div class="qct-kpi-title">{title}</div>
        <div class="qct-kpi-value">{value}</div>
        {sub_html}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def finance_accent_metric_card(
    *,
    title: str,
    value: str,
    accent_color: str,
    lines: list[str],
    uniform: bool = False,
) -> None:
    line_html = "".join(f'<div class="qct-kpi-sub">{line}</div>' for line in lines if line)
    divider_html = (
        '<div style="height:1px;background:#333;margin:8px 0;"></div>'
        if line_html
        else ""
    )
    uniform_class = " qct-kpi-card-uniform" if uniform else ""
    html = f"""
    <div class="qct-kpi-card qct-kpi-card-compact{uniform_class}" style="border-top: 3px solid {accent_color};">
        <div class="qct-kpi-title">{title}</div>
        <div class="qct-kpi-value" style="color: {accent_color};">{value}</div>
        {divider_html}
        {line_html}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def finance_bdm_participation_card(
    *,
    bdm: str,
    participation_pct: float,
    total_amount: str,
    avg_monthly: str,
    accent_color: str,
) -> None:
    finance_accent_metric_card(
        title=bdm,
        value=f"{participation_pct:.1f}%",
        accent_color=accent_color,
        lines=[
            "YTD participation",
            f"Total: {total_amount}",
            f"Avg. monthly: {avg_monthly}",
        ],
    )

# function to calculate the total number of orders in inbound
def total_orders_inbound_card(total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">TOTAL ORDERS</div>
        <div class="qct-kpi-value">{total_orders}</div>
        <div class="qct-kpi-sub">TOTAL ASN</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">ASN ORDERS COMPLETED</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

# function to calculate the total number of orders
def total_orders_outbound_card(total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">TOTAL ORDERS</div>
        <div class="qct-kpi-value">{total_orders}</div>
        <div class="qct-kpi-sub">TOTAL ORDERS</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">ORDERS DESPATCHED</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

# function to calculate the percentage of orders that are on time
def on_time_orders_card(percentage, orders_count, total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">ON TIME</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% ORDERS ON TIME</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{orders_count} ORDERS OF {total_orders}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

# function to calculate the percentage of orders that are late
def late_orders_card(percentage, orders_count, total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">LATE</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% ORDERS LATE</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{orders_count} ORDERS OF {total_orders}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

# function to calculate the percentage of orders that are on time based on the cutoff time
def on_time_cutoff_orders_card(percentage, orders_count, total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">ON-TIME CUTOFF ORDERS</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% ORDERS ON TIME</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{orders_count} ORDERS OF {total_orders}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

# function to calculate the percentage of orders that are late based on the cutoff time
def late_cutoff_orders_card(percentage, orders_count, total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">LATE CUTOFF ORDERS</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% ORDERS LATE</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{orders_count} ORDERS OF {total_orders}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def render_product_ranking_cards(
    ranked_df,
    *,
    title: str = "Top received products",
    subtitle: str | None = None,
    max_items: int = 3,
    image_width: int = 120,
) -> None:
    """Top SKUs en una fila: imagen + datos apilados al lado."""
    from html import escape

    from utils.formatters import format_number

    if ranked_df is None or getattr(ranked_df, "empty", True):
        return

    top_df = ranked_df.head(max_items)
    if top_df.empty:
        return

    st.markdown(f"#### {escape(title)}")
    if subtitle:
        st.caption(subtitle)

    row_cols = st.columns(max_items, gap="medium")
    for col, (rank, (_, row)) in zip(row_cols, enumerate(top_df.iterrows(), start=1)):
        image_url = str(row.get("IMAGE_URL") or "").strip()
        sku = str(row.get("SKU") or "—").strip()
        product_name = str(row.get("PRODUCT_NAME") or "").strip()
        units = format_number(row.get("UNITS_RECEIVED", 0))
        asns = format_number(row.get("ASN_COUNT", 0))
        sku_esc = escape(sku)
        product_name_esc = escape(product_name) if product_name else "—"
        initials = escape((sku[:3] if sku else "—").upper())
        featured_class = (
            "qct-product-rank-compact-marker--featured" if rank == 1 else ""
        )
        if rank == 1:
            badge_class = "qct-product-rank-compact-badge--featured"
        elif rank == 2:
            badge_class = "qct-product-rank-compact-badge--silver"
        else:
            badge_class = "qct-product-rank-compact-badge--bronze"

        with col:
            with st.container(border=True):
                st.markdown(
                    f'<div class="qct-product-rank-compact-marker {featured_class}"></div>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"""
                    <div class="qct-product-rank-compact-header">
                        <div class="qct-product-rank-compact-badge {badge_class}">#{rank}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                img_col, info_col = st.columns(
                    [1, 1.15],
                    gap="medium",
                    vertical_alignment="top",
                )
                with img_col:
                    st.markdown(
                        '<div class="qct-product-rank-compact-media-start"></div>',
                        unsafe_allow_html=True,
                    )
                    if image_url:
                        st.image(image_url, width=image_width)
                    else:
                        st.markdown(
                            f'<div class="qct-product-rank-placeholder-compact">{initials}</div>',
                            unsafe_allow_html=True,
                        )
                with info_col:
                    st.markdown(
                        f"""
                        <div class="qct-product-rank-compact-sku">{sku_esc}</div>
                        <div class="qct-product-rank-compact-desc">{product_name_esc}</div>
                        <div class="qct-product-rank-compact-stat">
                            <div class="qct-product-rank-compact-stat-label">Units received</div>
                            <div class="qct-product-rank-compact-stat-value">{units}</div>
                        </div>
                        <div class="qct-product-rank-compact-stat">
                            <div class="qct-product-rank-compact-stat-label">Inbound ASNs</div>
                            <div class="qct-product-rank-compact-stat-value">{asns}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

