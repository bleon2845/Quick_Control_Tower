from pathlib import Path
import base64
import streamlit as st
from textwrap import dedent


ASSETS_DIR = Path("assets")
LOGO_PATH = ASSETS_DIR / "quick_logo.png"
GOBOLD_FONT_PATH = ASSETS_DIR / "fonts" / "gobold" / "Gobold Regular.otf"


def _encode_file_to_base64(file_path: Path) -> str | None:
    if not file_path.exists():
        return None
    return base64.b64encode(file_path.read_bytes()).decode("utf-8")

def apply_global_styles() -> None:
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
            color: var(--quick-yellow);
            font-size: 2.6rem;
            margin: 0;
            line-height: 1.05;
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
            border-radius: 16px;
            border: 1px solid rgba(253, 212, 2, 0.15);
            padding: 4px;
        }}

        div[data-testid="stDataFrame"] thead tr th {{
            background-color: #FDD402 !important;
            color: #111111 !important;
            font-family: 'Gobold', 'Arial', sans-serif !important;
            font-weight: 700 !important;
            border-bottom: 2px solid #111111 !important;
        }}

        div[data-testid="stDataFrame"] tbody tr td {{
            background-color: #1A1A1A !important;
            color: #F5F5F5 !important;
            font-family: 'Gobold', 'Arial', sans-serif !important;
            border-bottom: 1px solid rgba(255,255,255,0.05) !important;
        }}

        div[data-testid="stDataFrame"] tbody tr:hover td {{
            background-color: rgba(253, 212, 2, 0.08) !important;
        }}

        [data-testid="stDataEditor"] {{
            background: #111111 !important;
            border-radius: 16px;
            border: 1px solid rgba(253, 212, 2, 0.15);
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
            padding:10px 12px;
            text-align:center;
            border:1px solid rgba(253,212,2,0.18);
            box-shadow: 0 10px 25px rgba(0,0,0,0.35);
            transition: all 0.25s ease-in-out;

            height: 100px;
            width: 250px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;

        }}

        .qct-kpi-card-compact{{
            background: linear-gradient(145deg, #111111, #1a1a1a);
            border-radius:18px;
            padding:10px 12px;
            text-align:center;
            border:1px solid rgba(253,212,2,0.18);
            box-shadow: 0 10px 25px rgba(0,0,0,0.35);
            transition: all 0.25s ease-in-out;

            height: 100px;
            width: calc(100% -8px);
            margin: 4px 4px;

            display: flex;
            flex-direction: column;
            justify-content: space-between;

        }}

        .qct-kpi-card-compact .qct-kpi-value{{
            font-size: 30px;
        }}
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

def hero_banner(title: str, subtitle: str, badge: str) -> None:
    st.markdown(
        f"""
        <div class="qct-hero">
            <div class="qct-badge">{badge}</div>
            <h1 class="qct-hero-title">{title}</h1>
            <p class="qct-hero-subtitle">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True
    )

def section_title(title: str) -> None:
    st.markdown(f'<div class="qct-section-title">{title}</div>', unsafe_allow_html=True)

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

def page_header(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="qct-page-header">
            <h1 class="qct-page-title">{title}</h1>
            <div class="qct-page-subtitle">{subtitle}</div>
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

def total_orders_card(fill_rate, dispatched_orders, total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">FILL RATE</div>
        <div class="qct-kpi-value">{fill_rate}%</div>
        <div class="qct-kpi-sub">% órdenes despachadas</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{dispatched_orders} despachadas de {total_orders} órdenes</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def cancelled_orders_card(cancellation_rate, cancelled_orders, total_orders):

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">CANCELLATION RATE</div>
        <div class="qct-kpi-value">{cancellation_rate}%</div>
        <div class="qct-kpi-sub">% órdenes canceladas</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{cancelled_orders} canceladas de {total_orders} órdenes</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def value_stream_map_card(
    picking_avg,
    picking_median,
    packed_avg,
    packed_median,
    dispatch_avg,
    dispatch_median,
):
    st.markdown(
        f"""
        <div class="qct-vsm-wrapper">
            <div class="qct-vsm-flow">
                <div class="qct-vsm-card">
                    <div class="qct-vsm-icon">📋</div>
                    <div class="qct-vsm-title">Time Picking</div>
                    <div class="qct-vsm-main">{picking_avg}d</div>
                    <div class="qct-vsm-sub-muted">Inicio del Flujo -> Picking</div>
                </div>
                <div class="qct-vsm-arrow-block">
                    <div class="qct-vsm-arrow qct-vsm-arrow-green"></div>
                </div>
                <div class="qct-vsm-card">
                    <div class="qct-vsm-icon">📦</div>
                    <div class="qct-vsm-title">Time Stage</div>
                    <div class="qct-vsm-main" style="color:#3b82f6;">{packed_avg}d</div>
                    <div class="qct-vsm-sub-muted">Tiempo en Muelle</div>
                </div>
                <div class="qct-vsm-arrow-block">
                    <div class="qct-vsm-arrow qct-vsm-arrow-red"></div>
                </div>
                <div class="qct-vsm-card">
                    <div class="qct-vsm-icon">🚚</div>
                    <div class="qct-vsm-title">Process Complete</div>
                    <div class="qct-vsm-main" style="color:#f59e0b;">{dispatch_avg}d</div>
                    <div class="qct-vsm-sub-muted">Inicio del Flujo -> Despacho</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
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


def cumple_otif_card(percentage, avg_lines_per_order, avg_units_per_order, orders_count, total_orders):

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">OTIF CUMPLE</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% pedidos que cumplen</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">
            {orders_count} órdenes de {total_orders}
        </div>
        <div class="qct-kpi-sub">
            Promedio {avg_lines_per_order} líneas · {avg_units_per_order} uds/orden
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def incumple_otif_card(percentage, avg_lines_per_order, avg_units_per_order, orders_count, total_orders):

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">OTIF INCUMPLE</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% pedidos que incumplen</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">
            {orders_count} órdenes de {total_orders}
        </div>
        <div class="qct-kpi-sub">
            Promedio {avg_lines_per_order} líneas · {avg_units_per_order} uds/orden
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def days_receiving_card(avg_days, median_days):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">RECEIVING TIME</div>
        <div class="qct-kpi-value">{avg_days}</div>
        <div class="qct-kpi-sub">Days Receiving</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">Mediana: {median_days} días</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def ontime_cumple_card(percentage, orders_count, total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">ONTIME CUMPLE</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% ASN cumplidas</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{orders_count} ASN de {total_orders}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def ontime_incumple_card(percentage, orders_count, total_orders):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">ONTIME INCUMPLE</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% ASN incumplidas</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{orders_count} ASN de {total_orders}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def pending_receiving_card(pending_units, pending_pct):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">UNITS PENDING</div>
        <div class="qct-kpi-value">{pending_units}</div>
        <div class="qct-kpi-sub">unidades pendientes</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{pending_pct}% pendiente por recibir</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def dispatch_total_card(title, value, subtitle=""):
    html = f"""
    <div class="qct-kpi-card qct-kpi-card-compact">
        <div class="qct-kpi-title">{title}</div>
        <div class="qct-kpi-value">{value}</div>
        <div class="qct-kpi-sub">{subtitle}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def pending_orders_card(pending_orders, total_orders, percentage):
    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">PENDING ORDERS</div>
        <div class="qct-kpi-value">{percentage}%</div>
        <div class="qct-kpi-sub">% órdenes pendientes</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{pending_orders} pendientes de {total_orders} órdenes</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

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

