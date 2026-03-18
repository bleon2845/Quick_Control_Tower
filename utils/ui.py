from pathlib import Path
import base64
import streamlit as st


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