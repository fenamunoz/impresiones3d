from html import escape
from unicodedata import combining, normalize

import streamlit as st

from constantes import PAGINA_PEDIDOS

FILTROS_UI = (
    "historial_",
    "persona_filtro_",
    "resumen_",
    "bam_desde",
    "bam_hasta",
    "bam_estado",
    "bam_modelo",
    "vista_bambu",
    "buscar_ui_",
    "ped_ui_",
    "impresion_destacada",
    "color_ui",
    "pedido_ui",
)


def filtros_actuales():
    return {k: st.session_state[k] for k in st.session_state if k.startswith(FILTROS_UI)}


def navegar_ui(pagina, cambios=None):
    estado = st.session_state
    actual = estado.get("pagina_activa") or estado.get("_ultima")
    if actual:
        estado["_ruta"] = (estado.get("_ruta", []) + [(actual, filtros_actuales())])[-25:]
    estado["pagina_activa"] = estado["_ultima"] = pagina
    estado.update(cambios or {})


def volver_ui():
    estado = st.session_state
    pagina, filtros = estado["_ruta"].pop()
    for k in filtros_actuales():
        if k not in filtros:
            estado.pop(k, None)
    estado.update(filtros)
    estado["pagina_activa"] = estado["_ultima"] = pagina


def recordar_ui(inicial):
    estado = st.session_state
    actual = estado.get("pagina_activa") or inicial
    anterior = estado.get("_ultima")
    if anterior and anterior != actual:
        estado["_ruta"] = (estado.get("_ruta", []) + [(anterior, filtros_actuales())])[-25:]
        estado.pop("pedido_ui", None)
    estado["_ultima"] = actual
    for k, v in filtros_actuales().items():
        estado[k] = v
    if estado.get("_ruta"):
        st.button("← Volver", type="tertiary", on_click=volver_ui, help=estado["_ruta"][-1][0])


def ver_persona_ui(nombre):
    navegar_ui(
        "📋 Historial",
        {
            "historial_activo": "🖨️ Impresiones",
            "persona_filtro_🖨️ Impresiones": nombre,
            "historial_desde": None,
            "historial_hasta": None,
            "historial_estado_cobro": "Todos",
            "buscar_ui_hist": "",
            "impresion_destacada": None,
        },
    )


def ver_cliente_ui(nombre, pedido=None):
    navegar_ui(
        PAGINA_PEDIDOS,
        {
            "ped_ui_tipo": "Todos",
            "ped_ui_estado": "Todos",
            "buscar_ui_ped": "",
            "ped_ui_cliente": nombre,
            "pedido_ui": pedido,
        },
    )


def texto_ui(valor):
    return "".join(c for c in normalize("NFD", str(valor).casefold()) if not combining(c)).strip()


def coincide_ui(busqueda, ids, textos):
    q = texto_ui(busqueda).lstrip("#")
    if q.isdigit():
        return any(q == str(i) for i in ids) or (
            not str(busqueda).strip().startswith("#") and any(q in texto_ui(t) for t in textos if t)
        )
    return not q or any(q in texto_ui(t) for t in textos if t)


def ayuda_ui(texto):
    st.markdown(
        f'<span title="{escape(texto, quote=True)}" tabindex="0" style="cursor:help;color:#88bce9">ⓘ</span>',
        unsafe_allow_html=True,
    )


def transferencia_ui():
    with st.sidebar.container(border=True):
        st.markdown(":material/account_balance: **Datos para transferir**")
        datos = st.secrets.get("transferencias", {})
        if not datos.get("cuenta"):
            st.caption("Falta configurar la cuenta de ventas en Secrets.")
            return
        campos = [
            ("titular", "Titular"),
            ("rut", "RUT"),
            ("banco", "Banco"),
            ("tipo", "Tipo"),
            ("cuenta", "Cuenta"),
            ("correo", "Correo"),
        ]
        st.code(
            "\n".join(f"{titulo}: {datos[k]}" for k, titulo in campos if datos.get(k)),
            language=None,
            wrap_lines=True,
        )


def indicador_ui(col, titulo, valor, clave):
    return col.button(
        f"{titulo}  \n**{valor}**",
        key="indicador_" + clave,
        type="tertiary",
        help="Ver detalle",
        width="stretch",
    )


@st.dialog("Detalle", width="large")
def detalle_ui(titulo, tabla):
    st.subheader(titulo)
    if tabla.empty:
        st.info("Sin movimientos.")
    else:
        st.dataframe(tabla, hide_index=True, width="stretch")
