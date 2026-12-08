import streamlit as st
from constantes import CELESTE_UI, CELESTE_UI_CLARO


def aplicar_estilos():
    st.markdown(
        f"""
    <style>

    :root {{
        --primary-color: {CELESTE_UI};
    }}

    /* =====================================================
       BOTONES PRINCIPALES — CELESTE
       ===================================================== */

    button[data-testid="stBaseButton-primary"] {{
        background-color: {CELESTE_UI} !important;
        border-color: {CELESTE_UI} !important;
        color: #0F172A !important;
        box-shadow: none !important;
    }}

    button[data-testid="stBaseButton-primary"]:hover {{
        background-color: {CELESTE_UI_CLARO} !important;
        border-color: {CELESTE_UI_CLARO} !important;
        color: #0F172A !important;
    }}

    button[data-testid="stBaseButton-primary"]:focus,
    button[data-testid="stBaseButton-primary"]:focus-visible {{
        outline: none !important;
        box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.35) !important;
        border-color: {CELESTE_UI} !important;
    }}

    /* =====================================================
       PESTAÑAS — CELESTE, SIN ROJO/FUCSIA
       ===================================================== */

    [data-testid="stTabs"] [role="tab"],
    [data-baseweb="tab"] {{
        border-color: transparent !important;
        outline: none !important;
        box-shadow: none !important;
    }}

    [data-testid="stTabs"] [role="tab"][aria-selected="true"],
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] p,
    [data-baseweb="tab"][aria-selected="true"],
    [data-baseweb="tab"][aria-selected="true"] p {{
        color: {CELESTE_UI_CLARO} !important;
        border-color: transparent !important;
        outline: none !important;
        box-shadow: none !important;
    }}

    [data-testid="stTabs"] [role="tab"]:hover,
    [data-testid="stTabs"] [role="tab"]:hover p,
    [data-baseweb="tab"]:hover,
    [data-baseweb="tab"]:hover p {{
        color: {CELESTE_UI_CLARO} !important;
    }}

    [data-testid="stTabs"] [role="tab"]:focus,
    [data-testid="stTabs"] [role="tab"]:focus-visible,
    [data-baseweb="tab"]:focus,
    [data-baseweb="tab"]:focus-visible {{
        outline: none !important;
        box-shadow: none !important;
        border-color: transparent !important;
    }}

    /* Indicador activo: cubrimos las variantes de Streamlit/BaseWeb */
    [data-testid="stTabs"] [data-baseweb="tab-highlight"],
    [data-baseweb="tab-highlight"],
    div[data-baseweb="tab-list"] > div:last-child {{
        background-color: {CELESTE_UI} !important;
        border-color: {CELESTE_UI} !important;
    }}

    [data-testid="stTabs"] [role="tab"][aria-selected="true"],
    div[data-baseweb="tab-list"] button[aria-selected="true"] {{
        border-bottom-color: {CELESTE_UI} !important;
    }}

    /* Línea base neutra de las pestañas */
    [data-testid="stTabs"] [data-baseweb="tab-border"],
    [data-baseweb="tab-border"] {{
        background-color: #2B313B !important;
        border-color: #2B313B !important;
    }}

    /* =====================================================
       INPUTS / SELECTS / TEXTAREA — FOCO CELESTE
       ===================================================== */

    div[data-baseweb="input"]:focus-within,
    div[data-baseweb="base-input"]:focus-within,
    div[data-baseweb="select"]:focus-within,
    div[data-baseweb="textarea"]:focus-within,
    textarea:focus,
    input:focus {{
        border-color: {CELESTE_UI} !important;
        box-shadow: 0 0 0 1px {CELESTE_UI} !important;
        outline: none !important;
    }}

    /* =====================================================
       BOTÓN DEL SIDEBAR CERRADO — PÍLDORA CELESTE
       ===================================================== */

    [data-testid="stSidebarCollapsedControl"] {{
        width: 235px !important;
        min-width: 235px !important;
        height: 42px !important;
        padding: 0 12px !important;
        display: flex !important;
        align-items: center !important;
        gap: 8px !important;
        background: rgba(56, 189, 248, 0.13) !important;
        border: 1px solid rgba(125, 211, 252, 0.55) !important;
        border-radius: 10px !important;
        color: white !important;
        overflow: visible !important;
    }}

    [data-testid="stSidebarCollapsedControl"]::after {{
        content: "Configuración de costos";
        color: white !important;
        font-size: 0.90rem !important;
        font-weight: 600 !important;
        white-space: nowrap !important;
        display: inline-block !important;
    }}

    [data-testid="stSidebarCollapsedControl"]:hover {{
        background: rgba(56, 189, 248, 0.23) !important;
        border-color: {CELESTE_UI_CLARO} !important;
    }}

    [data-testid="stSidebarCollapsedControl"] button {{
        width: auto !important;
        min-width: 0 !important;
        padding: 0 !important;
        border: none !important;
        background: transparent !important;
        box-shadow: none !important;
        color: white !important;
    }}

    [data-testid="stSidebarCollapsedControl"] button:focus,
    [data-testid="stSidebarCollapsedControl"] button:focus-visible {{
        outline: none !important;
        box-shadow: none !important;
    }}

    </style>
    """,
        unsafe_allow_html=True,
    )
