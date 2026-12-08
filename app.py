from datetime import date, datetime
from pathlib import Path
from subprocess import check_output, SubprocessError, DEVNULL
from zoneinfo import ZoneInfo

import streamlit as st

from bambu import salir_bambu
from conexion import cargar_configuracion, guardar_configuracion
from constantes import PAGINA_BAMBU, PAGINA_PEDIDOS
from estilos import aplicar_estilos
from interfaz import recordar_ui, transferencia_ui
from inventario import cargar_inventario, precio_promedio_compras
from utilidades import formatear_clp, parsear_clp
from vista_bambu import mostrar_bambu
from vista_fondo import mostrar_fondo
from vista_historial import mostrar_historial
from vista_inventario import mostrar_inventario
from vista_nueva import mostrar_nueva
from vista_pago import mostrar_pago
from vista_pedidos import mostrar_pedidos
from vista_resumen import mostrar_resumen

st.set_page_config(page_title="Impresiones 3D", page_icon="🖨️", layout="wide", initial_sidebar_state="expanded")


def mostrar_version_app():
    """Muestra el commit del repositorio local que utiliza Streamlit."""
    st.sidebar.divider()
    st.sidebar.caption("↻ Última actualización del código")
    try:
        salida = check_output(
            ["git", "log", "-1", "--format=%cI|%h", "HEAD"],
            cwd=Path(__file__).resolve().parent,
            text=True,
            stderr=DEVNULL,
            timeout=3,
        ).strip()
        fecha_iso, version = salida.split("|", 1)
        fecha = datetime.fromisoformat(fecha_iso).astimezone(ZoneInfo("America/Santiago"))
        st.sidebar.caption(f"{fecha:%d/%m/%Y · %H:%M} h (Chile)")
        st.sidebar.caption(f"Versión: {version}")
    except (OSError, SubprocessError, ValueError, KeyError):
        st.sidebar.caption("Fecha de versión no disponible.")


aplicar_estilos()
st.html("""<style>
/* Ocultar solo los enlaces de anclaje automaticos de encabezados. */
[data-testid="stHeaderActionElements"] a,
[data-testid="stHeadingWithActionElements"] a[href^="#"] {
    display: none !important;
}

/* Tipografia uniforme: conserva Source Sans, la fuente nativa de Streamlit.
   No se modifican las fuentes de los iconos ni el tamano de los titulos. */
:root { --app-text-font: "Source Sans", "Source Sans Pro", sans-serif; }
[data-testid="stAppViewContainer"], [data-testid="stSidebar"],
[data-testid="stDialog"], [data-testid="stPopoverBody"] {
    font-family: var(--app-text-font);
}
pre, code, pre span,
[data-testid="stText"], [data-testid="stText"] pre,
[data-testid="stText"] span,
[data-testid="stCode"] pre, [data-testid="stCode"] code,
[data-testid="stCode"] pre span {
    font-family: var(--app-text-font) !important;
}
[class*="st-key-indicador_"] button {height:auto; padding:.42rem .5rem; white-space:normal}
[class*="st-key-indicador_"] button strong {font-size:1.3rem; line-height:1.35}
[class*="st-key-pago_venta_"] button p, [class*="st-key-cobro_imp_"] button p {font-size:1.25rem}
</style>""")

config_guardada = cargar_configuracion()
with st.sidebar.container(border=True):
    st.markdown(":material/settings: **Configuración de costos**")
    texto_filamento = st.text_input(
        "Filamento ($/kg)",
        value=formatear_clp(config_guardada["precio_filamento_kg"]),
        key="cfg_filamento",
    )
    precio_filamento_kg = parsear_clp(texto_filamento)

    try:
        inventario_referencia = cargar_inventario()
    except Exception:
        inventario_referencia = None
        st.caption("Promedio de compras no disponible en este momento.")
    else:
        promedio = precio_promedio_compras(inventario_referencia, date.today())
        if promedio is None:
            st.caption("Promedio de compras: sin compras con precio registrado.")
        else:
            st.caption(
                f"Promedio de compras: **{formatear_clp(promedio)}/kg**",
                help="Total pagado dividido por los kilos comprados hasta hoy. Incluye rollos agotados y omite compras sin precio.",
            )

    texto_impresora = st.text_input(
        "Valor impresora", value=formatear_clp(config_guardada["precio_impresora"]), key="cfg_impresora"
    )
    precio_impresora = parsear_clp(texto_impresora)

    vida_util_horas = st.number_input(
        "Vida útil impresora (h)", min_value=1, value=int(config_guardada["vida_util_horas"]), step=500
    )

    consumo_impresora_w = st.number_input(
        "Consumo promedio (W)", min_value=0, value=int(config_guardada["consumo_impresora_w"]), step=10
    )

    texto_kwh = st.text_input(
        "Electricidad ($/kWh)", value=formatear_clp(config_guardada["precio_kwh"]), key="cfg_kwh"
    )
    precio_kwh = parsear_clp(texto_kwh)

    if st.button("💾 Guardar configuración", type="primary", use_container_width=True):
        guardar_configuracion(
            {
                "precio_filamento_kg": precio_filamento_kg,
                "precio_impresora": precio_impresora,
                "vida_util_horas": vida_util_horas,
                "consumo_impresora_w": consumo_impresora_w,
                "precio_kwh": precio_kwh,
            }
        )

        st.success("Configuración guardada ✅")


# =========================================================
# MENSAJES
# =========================================================

if "mensaje" in st.session_state:
    st.success(st.session_state["mensaje"])
    del st.session_state["mensaje"]


# =========================================================
# ENCABEZADO
# =========================================================

st.title("🖨️ Impresiones 3D", anchor=False)
st.caption("Control de impresiones, costos, caja y pagos")
PAGINAS = [
    PAGINA_BAMBU,
    "➕ Nueva impresión",
    PAGINA_PEDIDOS,
    "🧵 Inventario",
    "📋 Historial",
    "💳 Registrar pago",
    "💰 Fondo común",
    "📊 Resumen",
]

if st.session_state.pop("volver_bambu", False):
    salir_bambu()
if st.session_state.pop("volver_a_pedidos", False):
    st.session_state["pagina_activa"] = PAGINA_PEDIDOS

transferencia_ui()
mostrar_version_app()
recordar_ui(PAGINAS[0])
pagina_activa = st.segmented_control(
    "Navegación",
    PAGINAS,
    default=None if "pagina_activa" in st.session_state else PAGINAS[0],
    key="pagina_activa",
    label_visibility="collapsed",
)

if pagina_activa is None:
    pagina_activa = PAGINAS[0]


# =========================================================
# NUEVA IMPRESIÓN
# =========================================================

if pagina_activa != "➕ Nueva impresión" and st.session_state.get("bambu_activo"):
    for campo in (
        "bambu_activo",
        "resultado",
        "producto_activo",
        "materiales_plan",
        "link_calculado",
        "purga_manual",
        "purga_pct",
        "destino",
    ):
        st.session_state.pop(campo, None)

if pagina_activa == PAGINA_BAMBU:
    mostrar_bambu()

if pagina_activa == PAGINA_PEDIDOS:
    mostrar_pedidos()


if pagina_activa == "➕ Nueva impresión":
    mostrar_nueva(
        inventario_referencia,
        precio_filamento_kg,
        precio_impresora,
        vida_util_horas,
        consumo_impresora_w,
        precio_kwh,
    )


if pagina_activa == "🧵 Inventario":
    mostrar_inventario(inventario_referencia)


if pagina_activa == "📊 Resumen":
    mostrar_resumen()


if pagina_activa == "💳 Registrar pago":
    mostrar_pago()


if pagina_activa == "💰 Fondo común":
    mostrar_fondo()


if pagina_activa != "📋 Historial":
    st.session_state.pop("impresion_destacada", None)

if pagina_activa == "📋 Historial":
    mostrar_historial()
