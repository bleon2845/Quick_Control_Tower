import streamlit as st
from utils.ui import apply_global_styles, render_sidebar_brand, hero_banner, section_title, feature_card

st.set_page_config(
    page_title="Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_global_styles()
render_sidebar_brand()

hero_banner(
    title="Quick Control Tower",
    subtitle=(
        "Plataforma corporativa para centralizar analítica operativa, financiera, "
        "comercial y automatización de datos empresariales."
    ),
    badge="Enterprise Analytics Platform"
)

st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

col1, col2, col3, col4 = st.columns(4)

with col1:
    feature_card(
        title="KPIs Ejecutivos",
        description="Visualiza indicadores críticos de operación, rentabilidad, productividad y servicio."
    )

with col2:
    feature_card(
        title="Automatización",
        description="Centraliza procesos ETL, carga de archivos y transformación de datos en un solo entorno."
    )

with col3:
    feature_card(
        title="Datos Centralizados",
        description="Conecta ERP, WMS, CRM, Excel y múltiples fuentes hacia una arquitectura escalable."
    )

with col4:
    feature_card(
        title="Escalabilidad Futura",
        description="Diseñado para evolucionar a FastAPI, React, Next.js, machine learning y cloud."
    )

st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

section_title("Visión General")

left, right = st.columns([1.35, 1])

with left:
    st.markdown(
        """
        <div class="qct-panel">
            <h3 class="qct-panel-title">Plataforma de control empresarial</h3>
            <p class="qct-text">
                <strong>Quick Control Tower</strong> está concebida como una plataforma interna de alto impacto
                para integrar datos, monitorear el desempeño operativo y soportar decisiones estratégicas.
            </p>
            <p class="qct-text">
                La arquitectura inicial en Streamlit permitirá acelerar la entrega de valor, mientras que la lógica
                quedará preparada para evolucionar hacia una arquitectura desacoplada con backend y frontend separados.
            </p>
            <ul class="qct-list">
                <li>Análisis operativo</li>
                <li>Seguimiento financiero</li>
                <li>Monitoreo comercial</li>
                <li>Automatización de carga y transformación de datos</li>
                <li>Base para alertas, predicción y machine learning</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True
    )

with right:
    st.markdown(
        """
        <div class="qct-highlight-box">
            <div class="qct-highlight-label">Estado del sistema</div>
            <div class="qct-highlight-title">Arquitectura inicial lista</div>
            <div class="qct-highlight-text">
                Home corporativo, identidad visual, estructura multipágina y módulo inicial de carga de CSV
                para operación.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

section_title("Módulos Iniciales")

m1, m2 = st.columns(2)

with m1:
    st.markdown(
        """
        <div class="qct-panel">
            <h3 class="qct-panel-title">Home</h3>
            <p class="qct-text">
                Punto de entrada ejecutivo de la plataforma, con visión general, branding y navegación central.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

with m2:
    st.markdown(
        """
        <div class="qct-panel">
            <h3 class="qct-panel-title">Status Operation</h3>
            <p class="qct-text">
                Módulo inicial para cargar archivos CSV, validar estructura y visualizar datos operativos rápidamente.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)

st.info(
    "Siguiente evolución recomendada: separar servicios de datos, autenticación, logging y capa ETL "
    "en módulos backend reutilizables."
)