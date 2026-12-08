from html import escape
import base64
import re
import json
from supabase import create_client, Client
from io import BytesIO
from datetime import date, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import requests
import streamlit as st


# =========================================================
# CONFIGURACIÓN GENERAL
# =========================================================

st.set_page_config(
    page_title="Impresiones 3D",
    page_icon="🖨️",
    layout="wide"
)

FONDO = "Fondo común"
PERSONAS = ["Mauri", "Fabi", "Beto", "Pame", "Feña"]
DESTINOS = PERSONAS + ["Todos", "Venta"]

MATERIALES_FILAMENTO = [
    "PLA", "PLA+", "PETG", "TPU", "ABS", "ASA", "PC", "PA", "PVA", "OTRO"
]
STOCK_BAJO_G = 200


CELESTE_UI = "#38BDF8"
CELESTE_UI_CLARO = "#7DD3FC"
CELESTE_UI_HOVER = "#0EA5E9"
AZUL = "#3B82F6"
VERDE = "#22C55E"

CATEGORIAS_GASTO = [
    "Filamento / insumos",
    "Mantención",
    "Repuestos",
    "Herramientas",
    "Envíos",
    "Electricidad extra",
    "Otros"
]

TIPOS_REPARTO = [
    "Fondo común",
    "Dividir entre los 5",
    "Personas específicas",
    "Una persona"
]


# =========================================================
# ESTILO
# =========================================================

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
    unsafe_allow_html=True
)


# =========================================================
# FORMATO
# =========================================================

def formatear_clp(valor):
    try:
        numero = int(round(float(valor)))
    except Exception:
        numero = 0
    return "$" + f"{numero:,}".replace(",", ".")


def parsear_clp(texto):
    numeros = re.sub(r"[^\d]", "", str(texto or ""))
    return int(numeros) if numeros else 0


def numero_seguro(valor):
    if pd.isna(valor):
        return 0.0
    return float(valor)


def separar_duracion(horas_decimal):
    """Convierte horas decimales a horas y minutos enteros."""
    total_minutos = int(round(numero_seguro(horas_decimal) * 60))
    horas = total_minutos // 60
    minutos = total_minutos % 60
    return horas, minutos


def cambiar_velocidad_impresion(link):
    horas = f"nueva_imp_horas_{link}"
    minutos = f"nueva_imp_minutos_{link}"
    base = f"duracion_normal_{link}"
    if st.session_state[f"modo_rapido_{link}"]:
        normal = st.session_state[horas] * 60 + st.session_state[minutos]
        st.session_state[base] = normal
        duracion = max(1, round(normal / 1.66)) if normal else 0
    else:
        duracion = st.session_state[base]
    st.session_state[horas], st.session_state[minutos] = divmod(duracion, 60)


def formatear_duracion(horas_decimal):
    """Ej.: 2.9 -> '2 horas, 54 minutos'."""
    horas, minutos = separar_duracion(horas_decimal)
    texto_horas = f"{horas} hora" if horas == 1 else f"{horas} horas"
    texto_minutos = (
        f"{minutos} minuto" if minutos == 1 else f"{minutos} minutos"
    )
    return f"{texto_horas}, {texto_minutos}"


def formatear_campo_clp(clave):
    """Formatea un text_input monetario al perder foco / presionar Enter."""
    valor = parsear_clp(st.session_state.get(clave, "0"))
    st.session_state[clave] = formatear_clp(valor)


# =========================================================
# COLORES DE FILAMENTO
# =========================================================

PALETA = {
    "NEGRO": (0, 0, 0),
    "BLANCO": (255, 255, 255),
    "GRIS": (128, 128, 128),
    "ROJO": (220, 38, 38),
    "NARANJO": (249, 115, 22),
    "AMARILLO": (250, 204, 21),
    "VERDE": (34, 197, 94),
    "CELESTE": (56, 189, 248),
    "AZUL": (37, 99, 235),
    "MORADO": (126, 34, 206),
    "VIOLETA": (139, 92, 246),
    "ROSADO": (236, 72, 153),
    "CAFÉ": (120, 72, 48),
    "BEIGE": (220, 205, 170)
}


def nombre_color(codigo):
    if not codigo:
        return "SIN COLOR"

    codigo = "#" + codigo.strip().upper().removeprefix("#")
    if re.fullmatch(r"#[0-9A-F]{8}", codigo):
        codigo = codigo[:7]

    if not re.match(r"^#[0-9A-F]{6}$", codigo):
        return "SIN COLOR"

    r = int(codigo[1:3], 16)
    g = int(codigo[3:5], 16)
    b = int(codigo[5:7], 16)

    mejor_nombre = "SIN COLOR"
    mejor_distancia = None

    for nombre, rgb in PALETA.items():
        distancia = (
            (r - rgb[0]) ** 2
            + (g - rgb[1]) ** 2
            + (b - rgb[2]) ** 2
        )

        if mejor_distancia is None or distancia < mejor_distancia:
            mejor_distancia = distancia
            mejor_nombre = nombre

    return mejor_nombre


GENERICO = "GENÉRICO"


def muestra_color(nombre):
    tonos = {**PALETA, "ROSA": PALETA["ROSADO"], "NARANJA": PALETA["NARANJO"],
             "PLATEADO": (192, 192, 192), "DORADO": (212, 175, 55),
             "TURQUESA": (64, 224, 208), "FUCSIA": (255, 0, 160)}
    palabras = str(nombre).upper().split()
    rgb = next((tonos[p] for p in palabras if p in tonos), None)
    return "transparent" if rgb is None else "#%02x%02x%02x" % rgb


def stock_por_color(inventario):
    if inventario.empty:
        return {}
    return inventario.groupby(["material", "color"])["gramos_disponibles"].sum().to_dict()


def familia_filamento(material):
    return "PLA" if material in ("PLA", "PLA+") else material


def marcar_filamento(clave, opcion):
    st.session_state[clave] = opcion


def elegir_filamento(stock, clave, material="", color=""):
    tipos = ["PLA", *sorted({familia_filamento(m) for m, _ in stock} - {"PLA", GENERICO}), GENERICO]
    inicial = familia_filamento(material)
    tipo = st.selectbox("Material", tipos, index=tipos.index(inicial) if inicial in tipos else 0,
                        format_func=lambda t: "PLA / PLA+" if t == "PLA" else t, key=f"{clave}_tipo")
    otro = "Escribir otro color…"
    if tipo == GENERICO:
        colores = sorted(set(PALETA) | {c for _, c in stock} | ({color} if color else set()))
        opciones = [(GENERICO, c) for c in colores] + [(GENERICO, otro)]
    else:
        opciones = sorted(((m, c) for (m, c), g in stock.items() if familia_filamento(m) == tipo and g > 0),
                          key=lambda opcion: (opcion[1], opcion[0]))
    if not opciones:
        st.caption("Material agotado. Puedes elegir Genérico para registrar el consumo.")
        return tipo, ""

    seleccion = f"{clave}_{tipo}_seleccion"
    if seleccion not in st.session_state:
        coincidencias = [op for op in opciones if op[1] == color]
        if not coincidencias and color:
            coincidencias = [op for op in opciones if op[1].startswith(color + " ")]
        if (material, color) in coincidencias:
            st.session_state[seleccion] = (material, color)
        elif len(coincidencias) == 1:
            st.session_state[seleccion] = coincidencias[0]
    actual = st.session_state.get(seleccion)
    st.caption("Color disponible" if tipo != GENERICO else "Color utilizado")
    for i, opcion in enumerate(opciones):
        if i % 3 == 0:
            columnas = st.columns(3)
        m, c = opcion
        with columnas[i % 3]:
            if c == otro:
                etiqueta = otro
            else:
                swatch = muestra_color(c)
                st.markdown(f'<span style="display:inline-block;width:14px;height:14px;border:1px solid #999;'
                            f'border-radius:2px;background:{swatch}"></span> {escape(c)}', unsafe_allow_html=True)
                etiqueta = "Elegir" if tipo == GENERICO else f"{m} · {stock[opcion]:,.0f} g".replace(",", ".")
            st.button(("✓ " if actual == opcion else "") + etiqueta, key=f"{seleccion}_{m}_{c}",
                      type="primary" if actual == opcion else "secondary", help=c,
                      on_click=marcar_filamento, args=(seleccion, opcion))
    if actual not in opciones:
        return tipo, ""
    m, c = actual
    if c == otro:
        c = st.text_input("Nombre del color", key=f"{clave}_nuevo").strip().upper()
    return m, c


# =========================================================
# BASE DE DATOS — SUPABASE
# =========================================================

@st.cache_resource
def conectar_db() -> Client:
    """Crea y reutiliza la conexión a Supabase usando Secrets de Streamlit."""
    try:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]
    except Exception as exc:
        raise RuntimeError(
            "Faltan SUPABASE_URL y/o SUPABASE_KEY en los Secrets de Streamlit."
        ) from exc

    return create_client(url, key)


def _a_float(valor):
    """Convierte valores de pandas/numpy a float nativo para enviarlos a Supabase."""
    if valor is None or pd.isna(valor):
        return 0.0
    return float(valor)


def _a_int(valor):
    """Convierte ids de pandas/numpy a int nativo."""
    return int(valor)


# =========================================================
# CONFIGURACIÓN DE COSTOS
# =========================================================

CONFIG_DEFAULT = {
    "precio_filamento_kg": 20000,
    "precio_impresora": 1000000,
    "vida_util_horas": 5000,
    "consumo_impresora_w": 150,
    "precio_kwh": 250
}


def leer_supabase(consulta, en_operacion=False):
    import logging
    import time
    import httpx
    from postgrest.exceptions import APIError

    for intento, espera in enumerate((1, 2, 4, None), 1):
        try:
            return consulta.execute()
        except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError,
                APIError) as error:
            codigo = str(getattr(error, "code", "red"))
            if isinstance(error, APIError) and codigo not in {
                "408", "429", "500", "502", "503", "504", "520", "522", "524",
                "PGRST000", "PGRST001", "PGRST002", "PGRST003"
            }:
                raise
            logging.getLogger(__name__).warning(
                "Lectura Supabase fallida, intento %d/4 (%s)", intento, codigo)
            if espera is None:
                if en_operacion:
                    raise
                st.warning("No pudimos cargar los datos después de 4 intentos. "
                           "Espera unos segundos y vuelve a cargar la página. "
                           "Si estabas guardando algo, revisa el historial antes de repetirlo.")
                st.stop()
                raise
            time.sleep(espera)


def cargar_configuracion():
    config = CONFIG_DEFAULT.copy()

    respuesta = (
        leer_supabase(conectar_db()
        .table("configuracion")
        .select("clave,valor"))
    )

    for fila in (respuesta.data or []):
        config[fila["clave"]] = fila["valor"]

    return config


def guardar_configuracion(config):
    filas = [
        {"clave": clave, "valor": float(valor)}
        for clave, valor in config.items()
    ]

    (
        conectar_db()
        .table("configuracion")
        .upsert(filas, on_conflict="clave")
        .execute()
    )


config_guardada = cargar_configuracion()


# =========================================================
# MAKERWORLD
# =========================================================

def obtener_datos_makerworld(url):
    model_match = re.search(r"/models/(\d+)", url)

    if not model_match:
        raise ValueError("No pude encontrar el ID del modelo.")

    model_id = model_match.group(1)

    instance_match = re.search(r"profileId-(\d+)", url)
    instance_id = instance_match.group(1) if instance_match else None

    api_url = (
        f"https://api.bambulab.com/"
        f"v1/design-service/design/{model_id}"
    )

    respuesta = requests.get(
        api_url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json"
        },
        timeout=20
    )

    if respuesta.status_code != 200:
        raise ValueError(
            f"MakerWorld respondió con error {respuesta.status_code}"
        )

    data = respuesta.json()
    design = data.get("design", data)

    nombre_modelo = design.get("title", "Modelo sin nombre")
    instances = design.get("instances", [])

    if not instances:
        raise ValueError("MakerWorld no entregó perfiles.")

    instancia = None

    if instance_id:
        for item in instances:
            if str(item.get("id")) == str(instance_id):
                instancia = item
                break

        if instancia is None:
            raise ValueError(
                "Encontré el modelo, pero no el perfil indicado en el link."
            )
    else:
        for item in instances:
            if item.get("isDefault"):
                instancia = item
                break

        if instancia is None:
            instancia = instances[0]

    nombre_perfil = instancia.get("title", "Perfil sin nombre")
    segundos = int(instancia.get("prediction", 0) or 0)
    horas = segundos / 3600
    peso = float(instancia.get("weight", 0) or 0)

    filamentos = []

    for filamento in instancia.get("instanceFilaments", []):
        tipo = filamento.get("type", "Desconocido").upper()
        gramos = float(filamento.get("usedG", 0) or 0)
        codigo = str(filamento.get("color") or "").upper()
        color = nombre_color(codigo)

        filamentos.append({
            "Material": tipo,
            "Gramos": gramos,
            "Color": color
        })

    if not filamentos and peso > 0:
        filamentos.append({
            "Material": "DESCONOCIDO",
            "Gramos": peso,
            "Color": "SIN COLOR"
        })

    return {
        "modelo": nombre_modelo,
        "perfil": nombre_perfil,
        "horas": horas,
        "peso": peso,
        "filamentos": filamentos
    }


# =========================================================
# CRUD IMPRESIONES
# =========================================================

def guardar_impresion(
    fecha,
    persona,
    link,
    modelo,
    perfil,
    horas,
    gramos,
    materiales,
    costo_material,
    costo_electricidad,
    costo_depreciacion,
    costo_total,
    precio_venta,
    ganancia,
    producto_activo=None, unidades=1, necesidades=None, tarea_bambu=None
):
    fila = {
        "fecha": fecha,
        "persona": persona,
        "link": link,
        "modelo": modelo,
        "perfil": perfil,
        "horas": _a_float(horas),
        "gramos": _a_float(gramos),
        "materiales": materiales,
        "costo_material": _a_float(costo_material),
        "costo_electricidad": _a_float(costo_electricidad),
        "costo_depreciacion": _a_float(costo_depreciacion),
        "costo_total": _a_float(costo_total),
        "precio_venta": _a_float(precio_venta),
        "ganancia": _a_float(ganancia)
    }

    if tarea_bambu:
        consumos = [dict(material=m,color=c,gramos=float(g)) for (m,c),g in (necesidades or {}).items()]
        respuesta = db_pedidos().rpc("registrar_bambu",dict(p_tarea=tarea_bambu,
            p_producto=producto_activo["id"] if producto_activo else None,
            p_unidades=unidades,p_fila=fila,p_consumos=consumos)).execute()
        return int(respuesta.data)
    if producto_activo:
        consumos = [dict(material=m, color=c, gramos=g) for (m,c),g in (necesidades or {}).items()]
        respuesta = db_pedidos().rpc("imprimir_pedido_con_link", dict(
            p_solicitud=producto_activo["solicitud"], p_producto=producto_activo["id"],
            p_unidades=unidades, p_fila=fila, p_consumos=consumos)).execute()
        return int(respuesta.data)

    respuesta = conectar_db().table("impresiones").insert(fila).execute()

    if not respuesta.data:
        raise RuntimeError("No se pudo guardar la impresión en Supabase.")

    return int(respuesta.data[0]["id"])


def actualizar_impresion(
    registro_id,
    fecha,
    persona,
    modelo,
    horas,
    gramos,
    costo_total,
    precio_venta,
    ganancia
):
    cambios = {
        "fecha": fecha,
        "persona": persona,
        "modelo": modelo,
        "horas": _a_float(horas),
        "gramos": _a_float(gramos),
        "costo_total": _a_float(costo_total),
        "precio_venta": _a_float(precio_venta),
        "ganancia": _a_float(ganancia)
    }

    (
        conectar_db()
        .table("impresiones")
        .update(cambios)
        .eq("id", _a_int(registro_id))
        .execute()
    )


def cambiar_pago_venta(registro_id, precio, pagado, vinculada=False):
    db = db_pedidos() if vinculada else conectar_db()
    respuesta = (
        db.table("impresiones")
        .update({"pago_validado": not pagado})
        .eq("id", int(registro_id))
        .eq("persona", "Venta")
        .eq("precio_venta", float(precio))
        .eq("pago_validado", pagado)
        .execute()
    )
    return bool(respuesta.data)


def eliminar_impresion(registro_id):
    (
        conectar_db()
        .table("impresiones")
        .delete()
        .eq("id", _a_int(registro_id))
        .execute()
    )


# =========================================================
# INVENTARIO DE FILAMENTO
# =========================================================

def cargar_inventario():
    respuesta = (
        leer_supabase(conectar_db()
        .table("inventario_filamento")
        .select("*")
        .order("fecha_compra", desc=False)
        .order("id", desc=False))
    )

    columnas = [
        "id", "fecha_compra", "material", "color", "marca",
        "rollos_comprados", "gramos_por_rollo", "gramos_iniciales",
        "gramos_disponibles", "precio_total", "nota", "created_at"
    ]
    df = pd.DataFrame(respuesta.data or [], columns=columnas)
    if not df.empty:
        df["fecha_compra"] = pd.to_datetime(df["fecha_compra"])
    return df


def precio_promedio_compras(inventario, hasta):
    if inventario.empty:
        return None
    precios = pd.to_numeric(inventario["precio_total"], errors="coerce")
    gramos = pd.to_numeric(inventario["gramos_iniciales"], errors="coerce")
    compras = precios.gt(0) & gramos.gt(0) & inventario["fecha_compra"].dt.date.le(hasta)
    if not compras.any():
        return None
    return precios[compras].sum() * 1000 / gramos[compras].sum()


def cargar_movimientos_inventario(limite=300):
    respuesta = (
        leer_supabase(conectar_db()
        .table("movimientos_inventario")
        .select("*")
        .order("id", desc=True)
        .limit(limite))
    )
    columnas = [
        "id", "fecha", "tipo", "inventario_id", "impresion_id",
        "material", "color", "cantidad_g", "detalle"
    ]
    df = pd.DataFrame(respuesta.data or [], columns=columnas)
    if not df.empty and "fecha" in df.columns:
        df["fecha"] = pd.to_datetime(df["fecha"])
    return df


def agregar_filamento(
    fecha_compra,
    material,
    color,
    rollos,
    gramos_por_rollo,
    precio_total=0,
    marca="",
    nota=""
):
    material = str(material).strip().upper()
    color = str(color).strip().upper()
    total_g = _a_float(rollos) * _a_float(gramos_por_rollo)

    fila = {
        "fecha_compra": fecha_compra,
        "material": material,
        "color": color,
        "marca": str(marca or "").strip(),
        "rollos_comprados": _a_float(rollos),
        "gramos_por_rollo": _a_float(gramos_por_rollo),
        "gramos_iniciales": total_g,
        "gramos_disponibles": total_g,
        "precio_total": _a_float(precio_total),
        "nota": str(nota or "").strip()
    }

    respuesta = (
        conectar_db()
        .table("inventario_filamento")
        .insert(fila)
        .execute()
    )

    if not respuesta.data:
        raise RuntimeError("No se pudo agregar el filamento al inventario.")

    inventario_id = int(respuesta.data[0]["id"])

    conectar_db().table("movimientos_inventario").insert({
        "tipo": "compra",
        "inventario_id": inventario_id,
        "impresion_id": None,
        "material": material,
        "color": color,
        "cantidad_g": total_g,
        "detalle": f"Compra de {rollos:g} rollo(s)"
    }).execute()

    return inventario_id


def ajustar_stock_inventario(inventario_id, nuevo_stock_g, detalle="Ajuste manual"):
    inventario = cargar_inventario()
    fila = inventario[inventario["id"] == int(inventario_id)]
    if fila.empty:
        raise ValueError("No encontré ese lote de filamento.")

    fila = fila.iloc[0]
    stock_anterior = numero_seguro(fila["gramos_disponibles"])
    nuevo_stock_g = max(0.0, _a_float(nuevo_stock_g))
    diferencia = nuevo_stock_g - stock_anterior

    (
        conectar_db()
        .table("inventario_filamento")
        .update({"gramos_disponibles": nuevo_stock_g})
        .eq("id", int(inventario_id))
        .execute()
    )

    if abs(diferencia) > 1e-9:
        conectar_db().table("movimientos_inventario").insert({
            "tipo": "ajuste",
            "inventario_id": int(inventario_id),
            "impresion_id": None,
            "material": str(fila["material"]),
            "color": str(fila["color"]),
            "cantidad_g": diferencia,
            "detalle": str(detalle or "Ajuste manual")
        }).execute()


def stock_disponible(material, color, inventario_df=None):
    if inventario_df is None:
        inventario_df = cargar_inventario()
    if inventario_df.empty:
        return 0.0

    material = str(material).strip().upper()
    color = str(color).strip().upper()
    mask = (
        inventario_df["material"].fillna("").str.upper().eq(material)
        & inventario_df["color"].fillna("").str.upper().eq(color)
    )
    return float(inventario_df.loc[mask, "gramos_disponibles"].fillna(0).sum())


def agrupar_necesidades_inventario(materiales_df):
    necesidades = {}
    if materiales_df is None or materiales_df.empty:
        return necesidades

    for _, fila in materiales_df.iterrows():
        material = str(fila.get("Material", "")).strip().upper()
        color = str(fila.get("Color", "")).strip().upper()
        total = numero_seguro(fila.get("Total a descontar", 0))
        if material and color and total > 0:
            clave = (material, color)
            necesidades[clave] = necesidades.get(clave, 0.0) + total
    return necesidades


def validar_stock(necesidades, inventario_df=None):
    if inventario_df is None:
        inventario_df = cargar_inventario()

    faltantes = []
    for (material, color), necesario in necesidades.items():
        disponible = stock_disponible(material, color, inventario_df)
        if disponible + 1e-9 < necesario:
            faltantes.append({
                "Material": material,
                "Color": color,
                "Necesario": necesario,
                "Disponible": disponible,
                "Faltan": necesario - disponible
            })
    return faltantes


def descontar_inventario(necesidades, impresion_id):
    inventario = cargar_inventario()

    # Validamos todo antes de tocar un solo gramo.
    faltantes = validar_stock(necesidades, inventario)
    if faltantes:
        detalle = "; ".join(
            f"{f['Material']} {f['Color']}: faltan {f['Faltan']:.0f} g"
            for f in faltantes
        )
        raise ValueError("Stock insuficiente. " + detalle)

    for (material, color), cantidad in necesidades.items():
        restante = float(cantidad)
        lotes = inventario[
            inventario["material"].fillna("").str.upper().eq(material)
            & inventario["color"].fillna("").str.upper().eq(color)
            & (inventario["gramos_disponibles"].fillna(0) > 0)
        ].sort_values(["fecha_compra", "id"])

        for _, lote in lotes.iterrows():
            if restante <= 1e-9:
                break

            disponible = numero_seguro(lote["gramos_disponibles"])
            usar = min(disponible, restante)
            nuevo_stock = disponible - usar

            (
                conectar_db()
                .table("inventario_filamento")
                .update({"gramos_disponibles": nuevo_stock})
                .eq("id", int(lote["id"]))
                .execute()
            )

            conectar_db().table("movimientos_inventario").insert({
                "tipo": "impresion",
                "inventario_id": int(lote["id"]),
                "impresion_id": int(impresion_id),
                "material": material,
                "color": color,
                "cantidad_g": -usar,
                "detalle": f"Consumo impresión #{impresion_id}"
            }).execute()

            restante -= usar


def devolver_stock_impresion(impresion_id):
    respuesta = (
        leer_supabase(conectar_db()
        .table("movimientos_inventario")
        .select("*")
        .eq("impresion_id", int(impresion_id))
        .eq("tipo", "impresion"))
    )

    movimientos = respuesta.data or []
    for mov in movimientos:
        cantidad = abs(_a_float(mov.get("cantidad_g", 0)))
        inventario_id = mov.get("inventario_id")
        if not inventario_id or cantidad <= 0:
            continue

        lote_resp = (
            leer_supabase(conectar_db()
            .table("inventario_filamento")
            .select("gramos_disponibles")
            .eq("id", int(inventario_id)), en_operacion=True)
        )
        if not lote_resp.data:
            continue

        stock_actual = _a_float(lote_resp.data[0]["gramos_disponibles"])
        (
            conectar_db()
            .table("inventario_filamento")
            .update({"gramos_disponibles": stock_actual + cantidad})
            .eq("id", int(inventario_id))
            .execute()
        )

        conectar_db().table("movimientos_inventario").insert({
            "tipo": "devolucion",
            "inventario_id": int(inventario_id),
            "impresion_id": int(impresion_id),
            "material": mov.get("material", ""),
            "color": mov.get("color", ""),
            "cantidad_g": cantidad,
            "detalle": f"Devolución por eliminar impresión #{impresion_id}"
        }).execute()


# =========================================================
# CRUD PAGOS
# =========================================================

def guardar_pagos(fecha, montos, destinatario, nota):
    filas = [
        {"fecha": fecha, "persona": persona, "monto": _a_float(monto),
         "destinatario": destinatario, "nota": nota}
        for persona, monto in montos.items()
    ]
    conectar_db().table("pagos").insert(filas).execute()


def actualizar_pago(registro_id, fecha, persona, monto, nota, destinatario):
    cambios = {
        "fecha": fecha,
        "persona": persona,
        "monto": _a_float(monto),
        "nota": nota,
        "destinatario": destinatario
    }
    (
        conectar_db()
        .table("pagos")
        .update(cambios)
        .eq("id", _a_int(registro_id))
        .execute()
    )


def eliminar_pago(registro_id):
    (
        conectar_db()
        .table("pagos")
        .delete()
        .eq("id", _a_int(registro_id))
        .execute()
    )


# =========================================================
# CRUD GASTOS
# =========================================================

def guardar_gasto(
    fecha,
    concepto,
    categoria,
    monto,
    pagado_por,
    tipo_reparto,
    personas,
    nota
):
    fila = {
        "fecha": fecha,
        "concepto": concepto,
        "categoria": categoria,
        "monto": _a_float(monto),
        "pagado_por": pagado_por,
        "tipo_reparto": tipo_reparto,
        "personas": json.dumps(personas, ensure_ascii=False),
        "nota": nota
    }
    conectar_db().table("gastos").insert(fila).execute()


def actualizar_gasto(
    registro_id,
    fecha,
    concepto,
    categoria,
    monto,
    pagado_por,
    tipo_reparto,
    personas,
    nota
):
    cambios = {
        "fecha": fecha,
        "concepto": concepto,
        "categoria": categoria,
        "monto": _a_float(monto),
        "pagado_por": pagado_por,
        "tipo_reparto": tipo_reparto,
        "personas": json.dumps(personas, ensure_ascii=False),
        "nota": nota
    }
    (
        conectar_db()
        .table("gastos")
        .update(cambios)
        .eq("id", _a_int(registro_id))
        .execute()
    )


def eliminar_gasto(registro_id):
    (
        conectar_db()
        .table("gastos")
        .delete()
        .eq("id", _a_int(registro_id))
        .execute()
    )


# =========================================================
# CARGAR DATOS
# =========================================================

def _dataframe_supabase(tabla, columnas):
    respuesta = (
        leer_supabase(conectar_db()
        .table(tabla)
        .select("*")
        .order("fecha", desc=True)
        .order("id", desc=True))
    )

    datos = respuesta.data or []
    df = pd.DataFrame(datos, columns=columnas)

    if not df.empty and "fecha" in df.columns:
        df["fecha"] = pd.to_datetime(df["fecha"])

    return df


def cargar_impresiones():
    impresiones = _dataframe_supabase(
        "impresiones",
        [
            "id", "fecha", "persona", "link", "modelo", "perfil",
            "horas", "gramos", "materiales", "costo_material",
            "costo_electricidad", "costo_depreciacion", "costo_total",
            "precio_venta", "ganancia", "pago_validado", "producto_pedido_id", "unidades_pedido"
        ]
    )
    precios = pd.to_numeric(impresiones["precio_venta"], errors="coerce").fillna(0)
    costos = pd.to_numeric(impresiones["costo_total"], errors="coerce").fillna(0)
    impresiones["ganancia"] = (precios - costos).mask(impresiones["persona"].eq("Todos"), 0)
    return impresiones


def cargar_pagos():
    pagos = _dataframe_supabase(
        "pagos",
        ["id", "fecha", "persona", "destinatario", "monto", "nota"]
    )
    pagos["destinatario"] = pagos["destinatario"].fillna(FONDO)
    return pagos


def cargar_gastos():
    return _dataframe_supabase(
        "gastos",
        [
            "id", "fecha", "concepto", "categoria", "monto",
            "pagado_por", "tipo_reparto", "personas", "nota"
        ]
    )


# =========================================================
# LÓGICA DE GASTOS
# =========================================================

def personas_reparto_gasto(fila):
    tipo = fila["tipo_reparto"]

    if tipo == "Fondo común":
        return []

    if tipo == "Dividir entre los 5":
        return PERSONAS.copy()

    try:
        personas = json.loads(fila["personas"] or "[]")
    except Exception:
        personas = []

    return [p for p in personas if p in PERSONAS]


def filtrar_cobros_historial(datos, estado, orden):
    filas = datos.copy()
    ventas = filas["persona"].eq("Venta")
    filas["estado_pago"] = "—"
    filas.loc[ventas, "estado_pago"] = "Pendiente"
    filas.loc[ventas & filas["pago_validado"].eq(True), "estado_pago"] = "Validado"
    if filas["producto_pedido_id"].notna().any():
        cobrados = {p["id"] for ped in pedidos_guardados(detalle=True) if ped["fecha_pago"]
                    for p in ped["productos_pedido"]}
        filas.loc[filas["producto_pedido_id"].isin(cobrados), "estado_pago"] = "Pedido · Pagado"
    if estado == "Pendiente de pago":
        filas = filas.loc[filas["estado_pago"].eq("Pendiente")]
    elif estado == "Pagado":
        filas = filas.loc[filas["estado_pago"].isin(["Validado", "Pedido · Pagado"])]
    if orden != "Por fecha":
        filas = filas.sort_values("id", key=pd.to_numeric, ascending=orden == "ID ascendente")
    return filas


def filtrar_historial(datos, tipo, persona, desde, hasta):
    if datos.empty:
        return datos
    incluir = pd.Series(True, index=datos.index)
    if desde or hasta:
        fechas = datos["fecha"].dt.date
        if desde:
            incluir &= fechas >= desde
        if hasta:
            incluir &= fechas <= hasta
    if persona:
        if tipo == "💸 Gastos":
            incluir &= datos["pagado_por"].eq(persona) | datos.apply(
                lambda fila: persona in personas_reparto_gasto(fila), axis=1
            )
        else:
            coincide = datos["persona"].eq(persona)
            if tipo == "💳 Pagos":
                coincide |= datos["destinatario"].eq(persona)
            incluir &= coincide
    return datos.loc[incluir]


def efectos_gastos_por_persona(gastos_df):
    """
    Devuelve para cada persona:
    - cargo: parte de gastos que le corresponde asumir.
    - adelanto: gasto pagado directamente por esa persona.
    """
    efectos = {
        persona: {
            "cargo": 0.0,
            "adelanto": 0.0
        }
        for persona in PERSONAS
    }

    if gastos_df.empty:
        return efectos

    for _, fila in gastos_df.iterrows():
        monto = numero_seguro(fila["monto"])
        pagado_por = fila["pagado_por"]
        participantes = personas_reparto_gasto(fila)

        if participantes:
            parte = monto / len(participantes)

            for persona in participantes:
                efectos[persona]["cargo"] += parte

        if pagado_por in PERSONAS:
            efectos[pagado_por]["adelanto"] += monto

    return efectos


def consumo_por_socio(impresiones, persona):
    costos = pd.to_numeric(impresiones["costo_total"], errors="coerce").fillna(0)
    personal = costos[impresiones["persona"].eq(persona)].sum()
    comun = costos[impresiones["persona"].eq("Todos")].sum()
    return personal + comun / len(PERSONAS)


PAGINA_PEDIDOS = "🛍️ Pedidos y ventas"


@st.cache_resource
def db_pedidos():
    clave = st.secrets.get("SUPABASE_SERVICE_ROLE_KEY") or st.secrets["SUPABASE_KEY"]
    publica = clave.startswith("sb_publishable_")
    if clave.count(".") == 2:
        try:
            contenido = clave.split(".")[1]
            publica = json.loads(base64.urlsafe_b64decode(contenido + "=" * (-len(contenido) % 4))).get("role") == "anon"
        except (ValueError, UnicodeError):
            pass
    if publica:
        st.error("Para consultar los pedidos, agrega SUPABASE_SERVICE_ROLE_KEY en los Secrets de Streamlit.")
        st.stop()
    return create_client(st.secrets["SUPABASE_URL"], clave)


def pedidos_guardados(detalle=False):
    campos = "id,cliente,destino,fecha,fecha_prometida,total,fecha_pago"
    if detalle:
        campos += ",productos_pedido(id,nombre,link,indicaciones,cantidad,precio_unitario,anticipadas,fecha_anticipo,impresiones(id,fecha,modelo,unidades_pedido,costo_total,precio_venta,pago_validado,fecha_cobro),entregas_pedido(fecha,cantidad))"
    filas = []
    while True:
        pagina = leer_supabase(db_pedidos().table("pedidos_venta").select(campos).order("id", desc=True).range(len(filas), len(filas)+499)).data
        filas.extend(pagina)
        if len(pagina) < 500:
            return filas


def anticipos_abiertos(pedidos):
    return sum((p.get("anticipadas") or 0) * (p.get("precio_unitario") or 0)
               for pedido in pedidos if pedido["destino"] == "Venta" and not pedido["fecha_pago"]
               for p in pedido["productos_pedido"])


def saldo_pedido(pedido):
    cobrado = anticipos_abiertos([pedido])
    pendiente = 0
    sin_precio = False
    for p in pedido["productos_pedido"]:
        restantes = p["cantidad"] - (p.get("anticipadas") or 0)
        for i in p["impresiones"]:
            restantes -= i["unidades_pedido"]
            if i["pago_validado"]:
                cobrado += i["precio_venta"] or 0
            else:
                pendiente += i["precio_venta"] or 0
                sin_precio |= i["precio_venta"] is None
        if restantes > 0:
            pendiente += restantes * (p.get("precio_unitario") or 0)
            sin_precio |= p.get("precio_unitario") is None
    return cobrado, pendiente, sin_precio


def anticipar(p, cantidad, anular=False):
    try:
        ok = db_pedidos().rpc("pago_anticipado_producto", dict(
            p_id=p["id"], p_precio=int(p["precio_unitario"]), p_unidades=int(cantidad),
            p_anular=anular)).execute().data
    except Exception:
        st.error("No se pudo confirmar el anticipo. Recarga y revisa el estado antes de repetirlo.")
        return
    st.session_state["mensaje"] = (("Anticipo desmarcado." if anular else "Anticipo registrado.")
                                   if ok else "El producto cambió. Revisa el precio y las unidades.")
    st.rerun()


def ventas_por_pedido(impresiones, pedidos):
    legacy = {p["id"] for pedido in pedidos if pedido["fecha_pago"] for p in pedido["productos_pedido"]}
    ventas = impresiones.loc[impresiones["persona"].eq("Venta") & ~impresiones["producto_pedido_id"].isin(legacy)].copy()
    filas = []
    for pedido in pedidos:
        if pedido["destino"] != "Venta" or not pedido["fecha_pago"]:
            continue
        costo = sum(float(i["costo_total"] or 0) for p in pedido["productos_pedido"] for i in p["impresiones"])
        total = pedido["total"]
        filas.append(dict(id=pedido["id"], fecha=pd.Timestamp(pedido["fecha"]), persona="Venta",
                          modelo=f"Pedido #{pedido['id']} · {pedido['cliente']}", precio_venta=total,
                          costo_total=costo, ganancia=None if total is None else total-costo,
                          pago_validado=bool(pedido["fecha_pago"])))
    return pd.concat([ventas, pd.DataFrame(filas)], ignore_index=True) if filas else ventas


def hoy_chile():
    return datetime.now(ZoneInfo("America/Santiago")).date()


def guardar_precio_fila(clave, registro, es_impresion=False):
    campo = "precio_venta" if es_impresion else "precio_unitario"
    anterior = registro.get(campo)
    nuevo = st.session_state[clave]
    cambios = {campo: nuevo}
    if es_impresion:
        cambios[campo] = nuevo or 0
        cambios["ganancia"] = cambios[campo] - numero_seguro(registro["costo_total"])
    tabla = "impresiones" if es_impresion else "productos_pedido"
    try:
        consulta = db_pedidos().table(tabla).update(cambios).eq("id", registro["id"])
        consulta = consulta.is_(campo, "null") if anterior is None else consulta.eq(campo, anterior)
        if es_impresion:
            consulta = consulta.eq("pago_validado", False).eq("costo_total", registro["costo_total"])
        if consulta.execute().data:
            return
        st.warning("La fila cambió. Revisa su precio actualizado.")
    except Exception:
        st.error("No se pudo confirmar el precio. Revisa el valor antes de continuar.")
    st.session_state.pop(clave, None)


def preparar_producto(pedido, producto, pendientes):
    st.session_state["producto_activo"] = dict(id=producto["id"], pedido=pedido["id"], cliente=pedido["cliente"],
        nombre=producto["nombre"], indicaciones=producto.get("indicaciones") or "", precio_unitario=producto.get("precio_unitario"), anticipadas=producto.get("anticipadas", 0), total=pedido["total"], fecha_pago=pedido["fecha_pago"], destino=pedido["destino"], link=producto["link"], pendientes=pendientes, solicitud=str(uuid4()))
    st.session_state["pagina_activa"] = "➕ Nueva impresión"
    st.session_state["destino"] = pedido["destino"]
    for clave in ("resultado", "materiales_plan", "link_calculado"):
        st.session_state.pop(clave, None)


def salir_del_producto():
    for clave in ("producto_activo", "resultado", "materiales_plan", "link_calculado"):
        st.session_state.pop(clave, None)
    st.session_state["pagina_activa"] = PAGINA_PEDIDOS


def clave_cliente(texto):
    return " ".join(str(texto or "").casefold().split())


def pedido_completo(pedido):
    productos = pedido["productos_pedido"]
    for p in productos:
        if sum(i["unidades_pedido"] for i in p["impresiones"]) < p["cantidad"]:
            return False
        if pedido["destino"] == "Venta":
            if sum(e["cantidad"] for e in p["entregas_pedido"]) < p["cantidad"]:
                return False
            if not pedido["fecha_pago"] and any(not i["pago_validado"] for i in p["impresiones"]):
                return False
    return bool(productos)


def orden_pedido(p):
    return (pedido_completo(p), clave_cliente(p.get("cliente") or p["destino"]), -p["id"])


def enviar_cambio_producto(datos, precio=None):
    if precio is not None and datos["p_accion"] == "agregar":
        return db_pedidos().rpc("agregar_producto_con_precio", dict(datos, p_precio=int(precio))).execute()
    return db_pedidos().rpc("editar_link_pedido", datos).execute()


def completar_ampliacion():
    estado = st.session_state
    lote = estado["ampliacion_pedido"]
    n = lote["pedido"]
    while lote["filas"]:
        fila, solicitud = lote["filas"][0]
        try:
            enviar_cambio_producto(dict(p_pedido=n, p_accion="agregar",
                p_producto=None, p_anterior=None, p_link=fila["link"], p_nombre=fila["nombre"],
                p_cantidad=fila["cantidad"], p_nota=fila["indicaciones"], p_solicitud=solicitud), fila.get("precio_unitario"))
        except Exception:
            st.warning(f"Pedido #{n} · {lote['hechas']} filas confirmadas. No se pudo confirmar la siguiente. Revisa el pedido antes de reintentar.")
            return
        lote["filas"].pop(0)
        lote["hechas"] += 1
    estado.pop("ampliacion_pedido", None)
    estado.pop("borrador_pedido", None)
    estado["mensaje"] = f"Pedido #{n} actualizado. Se agregaron {lote['hechas']} productos."
    st.rerun()


def nuevo_pedido(lista_pedidos):
    lote = st.session_state.get("ampliacion_pedido")
    if lote:
        st.info(f"Pedido #{lote['pedido']} · {lote['hechas']} filas confirmadas. Faltan por confirmar " +
                ", ".join(f["nombre"] for f, _ in lote["filas"]))
        if st.button("Reintentar filas pendientes"):
            completar_ampliacion()
        if st.button("Cerrar sin continuar", help="Los productos ya guardados permanecen en el pedido."):
            st.session_state.pop("ampliacion_pedido", None)
            st.session_state.pop("borrador_pedido", None)
            st.rerun()
        return
    solicitud = st.session_state["borrador_pedido"]
    tipo = st.radio("Guardar como", ["Venta", "Para mí / el equipo"], horizontal=True)
    personal = tipo != "Venta"
    destino = st.selectbox("¿Para quién?", PERSONAS + ["Todos"]) if personal else "Venta"
    cliente = destino if personal else st.text_input("Nombre del cliente", key=f"cliente_{solicitud}")
    coincidencias = {p["id"]: p for p in lista_pedidos if p["destino"] == destino
                     and clave_cliente(cliente) and clave_cliente(p["cliente"]) == clave_cliente(cliente)}
    anteriores = {n: p for n, p in coincidencias.items() if not p["fecha_pago"]}
    elegido = None
    if anteriores:
        def opcion(n):
            if n == 0:
                return "Crear un pedido nuevo"
            p = anteriores[n]
            estado = "Completo" if pedido_completo(p) else "Pendiente"
            resumen = ", ".join(x["nombre"] for x in p["productos_pedido"]) or "Sin productos"
            return f"Agregar al #{n} · {p['cliente']} · {p['fecha']} · {estado} · {resumen}"
        elegido = st.radio("Ya hay pedidos con este nombre. ¿Dónde guardamos los productos?",
                           [0, *anteriores], format_func=opcion,
                           key=f"destino_{solicitud}_{destino}_{clave_cliente(cliente)}")
    if len(anteriores) < len(coincidencias):
        st.caption("Los pedidos antiguos cerrados con un pago global no admiten filas nuevas.")
    if elegido:
        st.caption("Se conservan las fechas y los pagos del pedido anterior. Agrega solo los productos nuevos.")
    fecha = None if personal or elegido else st.date_input("Entrega acordada (opcional)", value=None, format="DD/MM/YYYY")
    st.caption("Pega un link o escribe el ID numérico del modelo de MakerWorld por fila. Puedes dejar la cantidad vacía si es una unidad.")
    tabla = pd.DataFrame([dict(Link="", Producto="", Cantidad=1, Indicaciones="")])
    columnas = {"Cantidad": st.column_config.NumberColumn(min_value=1, step=1)}
    if not personal:
        tabla.insert(3, "Precio", pd.Series([pd.NA], dtype="Int64"))
        columnas["Precio"] = st.column_config.NumberColumn("Precio unitario ($)", min_value=0, step=1, format="$%d")
        st.caption("Precio en pesos por unidad. Déjalo vacío si aún no lo defines.")
    productos = st.data_editor(tabla, num_rows="dynamic", hide_index=True, use_container_width=True,
                               key=f"productos_{solicitud}_{personal}", column_config=columnas)
    if not personal and "Precio" in productos:
        subtotal = sum(int(v) * (1 if pd.isna(c) else int(c)) for v, c in zip(productos["Precio"], productos["Cantidad"]) if pd.notna(v))
        st.caption("Subtotal de las filas con precio · " + formatear_clp(subtotal))
    guardar, cancelar = st.columns([1, 3])
    if cancelar.button("Cancelar", key=f"cancelar_pedido_{solicitud}"):
        st.session_state.pop("borrador_pedido", None)
        st.rerun()
    if guardar.button(f"Agregar al #{elegido}" if elegido else "Guardar pedido", type="primary", key=f"guardar_pedido_{solicitud}"):
        filas = []
        for _, fila in productos.astype(object).where(productos.notna(), "").iterrows():
            link, nombre, nota = (str(fila[c]).strip() for c in ("Link", "Producto", "Indicaciones"))
            precio = None if personal or fila.get("Precio", "") == "" else fila["Precio"]
            if precio is not None and (precio < 0 or int(precio) != precio):
                st.error("Ingresa el precio en pesos enteros, desde $0.")
                return
            if not (link or nombre or nota or precio is not None):
                continue
            link = normalizar_link_modelo(link)
            if not link:
                st.error("Cada producto necesita un link completo que empiece con https:// o http://.")
                return
            cantidad = fila["Cantidad"] or 1
            if float(cantidad) != int(cantidad) or cantidad < 1:
                st.error("La cantidad debe ser un número entero mayor que cero.")
                return
            filas.append(dict(link=link, nombre=nombre or f"Producto {len(filas)+1}", indicaciones=nota, cantidad=int(cantidad), precio_unitario=None if precio is None else int(precio)))
        if not cliente.strip() or not filas:
            st.error("Escribe el nombre del cliente y agrega al menos un link.")
            return
        if elegido:
            st.session_state["ampliacion_pedido"] = dict(pedido=elegido, hechas=0,
                filas=[(fila, str(uuid4())) for fila in filas])
            completar_ampliacion()
            st.rerun()
            return
        try:
            resultado = db_pedidos().rpc("crear_pedido_con_precios" if any(f["precio_unitario"] is not None for f in filas) else "crear_pedido_venta", dict(p_solicitud=solicitud, p_cliente=cliente.strip(), p_destino=destino,
                p_fecha=fecha.isoformat() if fecha else None, p_total=None, p_productos=filas)).execute()
        except Exception as exc:
            st.error(f"No se pudo confirmar el pedido. Puedes reintentar. {exc}")
            return
        st.session_state.pop("borrador_pedido", None)
        st.session_state["mensaje"] = f"Pedido #{resultado.data} guardado."
        st.rerun()


def normalizar_link_modelo(texto):
    link = texto.strip()
    if re.fullmatch(r"[0-9]+", link):
        return f"https://makerworld.com/en/models/{link}"
    return link if re.fullmatch(r"https?://[^/\s]+(?:/[^\s]*)?", link, re.I) else None


def alternar_edicion_pedido(cliente):
    estado = st.session_state
    estado["cliente_en_edicion"] = None if estado.get("cliente_en_edicion") == cliente else cliente
    estado["sesion_edicion"] = str(uuid4())
    estado.pop("fila_por_quitar", None)
    estado.pop("pedido_nuevo_producto", None)


def aplicar_fila_pedido(pedido, accion, producto=None, link=None, nombre="", cantidad=1, nota="", precio=None):
    if accion != "quitar":
        link = normalizar_link_modelo(link or "")
        if not link or (accion == "agregar" and not nombre.strip()):
            st.error("Revisa el nombre y el link o ID de MakerWorld.")
            return
    elif pedido["fecha_pago"] or producto.get("anticipadas") or producto["impresiones"] or producto["entregas_pedido"]:
        st.warning("Esta fila tiene movimientos o el pedido está cerrado.")
        return
    datos = dict(p_pedido=pedido["id"], p_accion=accion,
                 p_producto=producto["id"] if producto else None,
                 p_anterior=producto["link"] if producto else None,
                 p_link=link, p_nombre=nombre.strip(), p_cantidad=cantidad, p_nota=nota.strip())
    # Conserva el identificador si se reintenta la misma operación tras un corte.
    clave = ("solicitud_fila", tuple(datos.values()))
    solicitudes = st.session_state.setdefault("solicitudes_edicion", {})
    solicitud = solicitudes.setdefault(clave, str(uuid4()))
    try:
        enviar_cambio_producto(dict(datos, p_solicitud=solicitud), precio)
    except Exception:
        st.error("No se pudo confirmar el cambio. Revisa el pedido antes de volver a intentarlo.")
        return
    solicitudes.pop(clave, None)
    st.session_state.pop("fila_por_quitar", None)
    if accion == "agregar":
        st.session_state.pop("pedido_nuevo_producto", None)
    st.session_state["mensaje"] = {"agregar": "Producto agregado.", "cambiar": "Link actualizado.",
                                   "quitar": "Producto eliminado."}[accion]
    st.rerun()


def editar_filas_pedido(pedido, productos):
    estado = st.session_state
    n = pedido["id"]
    base = f"fila_{estado['sesion_edicion']}_{n}"
    anchos = [2.4, 4, 1.2, 1]
    for col, titulo in zip(st.columns(anchos), ("Producto", "Link o ID de MakerWorld", "", "")):
        if titulo:
            col.markdown(f"**{titulo}**")
    for p, _, _ in productos:
        pid = p["id"]
        clave = f"{base}_{pid}"
        producto, url, guardar, borrar = st.columns(anchos, vertical_alignment="center")
        producto.write(f"**{p['nombre']}** × {p['cantidad']}" + (f" · {p['indicaciones']}" if p['indicaciones'] else ""))
        link = url.text_input("Link del producto", value=p["link"], key=f"{clave}_url_{p['link']}",
                              label_visibility="collapsed")
        if guardar.button("Guardar", key=clave+"_guardar"):
            if link.strip() != p["link"]:
                aplicar_fila_pedido(pedido, "cambiar", p, link)
            else:
                st.info("El link sigue igual.")
        bloqueada = bool(pedido["fecha_pago"] or p.get("anticipadas") or p["impresiones"] or p["entregas_pedido"])
        if borrar.button("🗑️", key=clave+"_borrar", disabled=bloqueada,
                         help="Solo puedes eliminar productos sin impresiones ni entregas de pedidos abiertos." if bloqueada else "Eliminar fila"):
            estado["fila_por_quitar"] = clave
        if estado.get("fila_por_quitar") == clave and not bloqueada:
            aviso, confirmar, cancelar = st.columns([4, 1.5, 1.2], vertical_alignment="center")
            aviso.write(f"¿Eliminar {p['nombre']} de este pedido?")
            if confirmar.button("Sí, eliminar", key=clave+"_si"):
                aplicar_fila_pedido(pedido, "quitar", p)
            if cancelar.button("Cancelar", key=clave+"_no"):
                estado.pop("fila_por_quitar", None)
                st.rerun()
    if pedido["fecha_pago"]:
        st.caption("Pedido cerrado. Solo se pueden modificar los links.")
        return
    if estado.get("pedido_nuevo_producto") != n:
        if st.button("＋ Agregar producto", key=base+"_agregar"):
            estado["pedido_nuevo_producto"] = n
            estado["id_fila_nueva"] = str(uuid4())
            st.rerun()
        return
    nueva = base + estado["id_fila_nueva"]
    precio = None
    if pedido["destino"] == "Venta":
        producto, url, unidades, importe, indicaciones = st.columns([2.4, 3.5, 1.3, 2, 2])
        precio = importe.number_input("Precio unitario ($)", min_value=0, step=1, value=None, placeholder="Por definir", key=nueva+"_precio")
    else:
        producto, url, unidades, indicaciones = st.columns([2.4, 3.5, 1.3, 2])
    nombre = producto.text_input("Producto", key=nueva+"_nombre")
    link = url.text_input("Link o ID de MakerWorld", key=nueva+"_link")
    cantidad = unidades.number_input("Cantidad", min_value=1, value=1, step=1, key=nueva+"_cantidad")
    nota = indicaciones.text_input("Indicaciones", key=nueva+"_nota")
    guardar, cancelar = st.columns([1, 4])
    if guardar.button("Guardar fila", key=nueva+"_guardar", type="primary"):
        aplicar_fila_pedido(pedido, "agregar", link=link, nombre=nombre, cantidad=cantidad, nota=nota, precio=precio)
    if cancelar.button("Cancelar", key=nueva+"_cancelar"):
        estado.pop("pedido_nuevo_producto", None)
        st.rerun()


def registrar_entrega_fila(pid, entregados, cantidad, fecha):
    clave = f"operacion_entrega_{pid}_{entregados}"
    solicitud = st.session_state.setdefault(clave, str(uuid4()))
    db_pedidos().rpc("entregar_producto_pedido", dict(p_solicitud=solicitud,
        p_producto=pid, p_unidades=cantidad, p_fecha=fecha.isoformat())).execute()
    st.session_state["mensaje"] = "Entrega registrada."
    st.rerun()


def registrar_pago_fila(imp):
    actualizado = cambiar_pago_venta(imp["id"], imp["precio_venta"], False, vinculada=True)
    st.session_state["mensaje"] = "Pago actualizado." if actualizado else "La impresión cambió. Revisa su estado."
    st.rerun()


def mostrar_pedidos():
    st.subheader(PAGINA_PEDIDOS)
    nuevo, tipo, estado_filtro = st.columns([1.2, 1.2, 2.4], vertical_alignment="bottom")
    if nuevo.button("➕ Guardar pedido o modelo", type="primary", disabled=bool(st.session_state.get("borrador_pedido"))):
        st.session_state["borrador_pedido"] = str(uuid4())
    grupo = tipo.selectbox("Tipo de registro", ["Todos", "Ventas", "Para mí / el equipo"])
    filtro = estado_filtro.radio("Mostrar", ["Todos", "Por imprimir", "Por entregar", "Por cobrar"], horizontal=True)
    lista_pedidos = pedidos_guardados(detalle=True)
    if st.session_state.get("borrador_pedido"):
        with st.container(border=True):
            st.markdown("**Nuevo pedido o modelo**")
            nuevo_pedido(lista_pedidos)
    encontrados = 0
    persona_anterior = None
    def nombre_cliente(pedido):
        return str(pedido.get("cliente") or pedido["destino"]).strip() or "Sin nombre"

    for pedido in sorted(lista_pedidos, key=orden_pedido):
        personal = pedido["destino"] != "Venta"
        if (personal and (grupo == "Ventas" or filtro in ("Por entregar", "Por cobrar"))) or (not personal and grupo == "Para mí / el equipo"):
            continue
        productos = []
        for p in sorted(pedido["productos_pedido"], key=lambda p: p["id"]):
            impresos = sum(i["unidades_pedido"] for i in p["impresiones"])
            entregados = sum(e["cantidad"] for e in p["entregas_pedido"])
            if filtro == "Por imprimir" and impresos >= p["cantidad"]:
                continue
            if filtro == "Por entregar" and entregados >= impresos:
                continue
            if filtro == "Por cobrar" and impresos + p.get("anticipadas", 0) >= p["cantidad"] and not any(not i["pago_validado"] for i in p["impresiones"]):
                continue
            productos.append((p, impresos, entregados))
        if (not productos and filtro != "Todos") or (filtro == "Por cobrar" and pedido["fecha_pago"]):
            continue
        encontrados += 1
        n = pedido["id"]
        nombre = nombre_cliente(pedido)
        completo = pedido_completo(pedido)
        grupo_cliente = (completo, clave_cliente(nombre))
        editando = st.session_state.get("cliente_en_edicion") == grupo_cliente
        if grupo_cliente != persona_anterior:
            if completo and (persona_anterior is None or not persona_anterior[0]):
                st.divider()
                st.markdown("### ✅ Completados")
            lapiz, persona = st.columns([1.4, 14], vertical_alignment="center")
            lapiz.button("Listo" if editando else "✏️", key=f"editar_persona_{n}",
                         help="Salir de edición" if editando else "Editar productos y links",
                         on_click=alternar_edicion_pedido, args=(grupo_cliente,))
            persona.subheader(nombre)
            persona_anterior = grupo_cliente
        with st.container(border=True):
            titulo = "Guardado" if personal else "Pedido"
            fechas = st
            fecha_pedido = date.fromisoformat(pedido["fecha"]).strftime("%d/%m/%Y")
            detalle_fecha = f"Guardado el {fecha_pedido}" if personal else f"Pedido el {fecha_pedido}"
            if not personal:
                entrega = pedido["fecha_prometida"]
                detalle_fecha += " · Entrega " + (date.fromisoformat(entrega).strftime("%d/%m/%Y") if entrega else "por definir")
            fechas.caption(f"{titulo} #{n} · {detalle_fecha}")
            if editando:
                editar_filas_pedido(pedido, productos)
                continue
            if not productos:
                st.caption("Pedido sin productos. Usa el lápiz junto al nombre para agregar uno.")
            anchos = [3, 1.3, 1, 1.5, 1.65, 1.25]
            if productos:
                for col, titulo_col in zip(st.columns(anchos), ("Producto", "Precio", "Impreso", "Entregado", "Pagado", "Acciones")):
                    col.markdown(f"**{titulo_col}**")
            for p, impresos, entregados in productos:
                pid = p["id"]
                total = p["cantidad"]
                pendientes = total - impresos
                disponibles = impresos - entregados
                filas = p["impresiones"]
                anticipadas = p.get("anticipadas", 0)
                pagadas = anticipadas + sum(i["unidades_pedido"] for i in filas if i["pago_validado"])
                producto, importe, avance, entrega_col, pago_col, opciones = st.columns(anchos, vertical_alignment="center")
                producto.write(f"**{p['nombre']}** × {total}" + (f" · {p['indicaciones']}" if p['indicaciones'] else ""))
                def progreso(cantidad):
                    return "✅" if cantidad == total else (f"{cantidad}/{total}" if total > 1 else "Pendiente")
                avance.write(progreso(impresos))
                if personal:
                    entrega_col.write("—")
                    pago_col.write("—")
                else:
                    if disponibles > 0:
                        etiqueta = "Entregar" if total == 1 else f"Entregar {disponibles} · {entregados}/{total}"
                        if entrega_col.button(etiqueta, key=f"rapido_ent_{pid}_{entregados}_{impresos}",
                                              help="Registra hoy todas las unidades impresas pendientes. Para una entrega parcial usa Gestionar."):
                            registrar_entrega_fila(pid, entregados, disponibles, hoy_chile())
                    else:
                        entrega_col.write(progreso(entregados))
                    por_pagar = [i for i in filas if not i["pago_validado"]]
                    if pendientes and not anticipadas and not pedido["fecha_pago"]:
                        if p.get("precio_unitario"):
                            monto_anticipo = formatear_clp(pendientes * p["precio_unitario"])
                            if pago_col.button(f"✓ Confirmar {monto_anticipo}", key=f"ant_{pid}_{pendientes}_{p['precio_unitario']}",
                                               help=f"Confirmar pago anticipado de {pendientes} unidad(es) sin imprimir"):
                                anticipar(p, pendientes)
                        else:
                            pago_col.caption("Falta precio" if p.get("precio_unitario") is None else "Sin cargo")
                    if pendientes and not anticipadas and not por_pagar and not pedido["fecha_pago"]:
                        pass
                    elif pedido["fecha_pago"] or not por_pagar:
                        pago_col.write(progreso(total if pedido["fecha_pago"] else pagadas))
                    elif len(por_pagar) == 1 and por_pagar[0]["precio_venta"]:
                        imp_pago = por_pagar[0]
                        texto = "Confirmar" if total == 1 else f"Confirmar · {pagadas}/{total}"
                        if pago_col.button("✓ " + texto, key=f"rapido_pago_{imp_pago['id']}_{imp_pago['precio_venta']}",
                                           help="Registrar pago de " + formatear_clp(imp_pago["precio_venta"])):
                            registrar_pago_fila(imp_pago)
                    elif len(por_pagar) > 1:
                        with pago_col.popover(f"Cobros · {pagadas}/{total}"):
                            for item in por_pagar:
                                label = formatear_clp(item["precio_venta"]) if item["precio_venta"] else "Falta precio"
                                if st.button(f"Confirmar #{item['id']} · {label}", key=f"rapido_pago_{item['id']}_{item['precio_venta']}",
                                             disabled=not item["precio_venta"]):
                                    registrar_pago_fila(item)
                    else:
                        pago_col.caption("Falta precio")
                if personal:
                    importe.write("—")
                elif pedido["fecha_pago"]:
                    importe.write(formatear_clp(pedido["total"]) if len(pedido["productos_pedido"]) == 1 else "Pago global")
                elif (pendientes and p.get("precio_unitario") is None) or any(not i["precio_venta"] for i in filas):
                    importe.write("Por definir")
                else:
                    monto = sum(i["precio_venta"] for i in filas) + pendientes * (p.get("precio_unitario") or 0)
                    importe.write(formatear_clp(monto))
                with opciones.popover("Gestionar"):
                    st.markdown(f"**{p['nombre']}**")
                    st.link_button("Abrir modelo ↗", p["link"])
                    if pendientes:
                        if anticipadas:
                            st.caption(f"Pago anticipado · {anticipadas} u. · {p.get('fecha_anticipo')}")
                            if st.button("Desmarcar anticipo", key=f"anular_ant_{pid}_{anticipadas}"):
                                anticipar(p, anticipadas, True)
                        elif not personal and not pedido["fecha_pago"]:
                            clave_precio = f"unitario_{pid}_{p.get('precio_unitario')}"
                            st.number_input("Precio por unidad pendiente ($)", min_value=0, step=100, value=p.get("precio_unitario"),
                                            key=clave_precio, on_change=guardar_precio_fila, args=(clave_precio, p),
                                            placeholder="Por definir")
                        st.button("Preparar impresión", key=f"preparar_{pid}",
                                  on_click=preparar_producto, args=(pedido, p, pendientes))
                    if not personal and not pedido["fecha_pago"]:
                        for imp in sorted(p["impresiones"], key=lambda i: i["id"]):
                            pagada = bool(imp["pago_validado"])
                            if filtro == "Por cobrar" and pagada:
                                continue
                            iid = int(imp["id"])
                            precio = int(imp["precio_venta"] or 0)
                            linea = importe_imp = boton = st
                            estado_pago = ("Pagada" if pagada else "Pendiente de cobro") if precio else "Precio por definir"
                            fecha_cobro = f" · {imp['fecha_cobro']}" if pagada and imp.get("fecha_cobro") else ""
                            linea.caption(f"Impresión #{iid} · {estado_pago}{fecha_cobro}")
                            clave_imp = f"importe_imp_{iid}_{precio}_{pagada}"
                            importe_imp.number_input("Monto impresión ($)", value=precio, min_value=0, step=100,
                                                     key=clave_imp, disabled=pagada, on_change=guardar_precio_fila,
                                                     args=(clave_imp, imp, True))
                            if boton.button("Desmarcar pago" if pagada else "Marcar pagada", key=f"cobro_imp_{iid}_{pagada}",
                                            disabled=not precio and not pagada):
                                actualizado = cambiar_pago_venta(iid, precio, pagada, vinculada=True)
                                st.session_state["mensaje"] = "Pago actualizado." if actualizado else "La impresión cambió. Revisa su estado."
                                st.rerun()
                    if disponibles and not personal:
                        with st.container():
                            st.markdown("**Registrar entrega**")
                            cantidad = st.number_input("Unidades a entregar", min_value=1, max_value=disponibles,
                                                       value=disponibles, key=f"entrega_{pid}_{entregados}")
                            fecha = st.date_input("Fecha de entrega", value=hoy_chile(), key=f"fecha_entrega_{pid}")
                            if st.button("Confirmar entrega", key=f"entregar_{pid}"):
                                registrar_entrega_fila(pid, entregados, cantidad, fecha)
                    if impresos:
                        with st.container():
                            st.markdown("**Historial**")
                            for i in p["impresiones"]:
                                st.text(f"{i['fecha']} · Impresión #{i['id']} · {i['modelo']} · {i['unidades_pedido']} u.")
                            for e in p["entregas_pedido"]:
                                st.text(f"{e['fecha']} · Entrega · {e['cantidad']} u.")
            if personal:
                continue
            if pedido["fecha_pago"]:
                st.caption(f"✓ Pagado · {formatear_clp(pedido['total'])} · {pedido['fecha_pago']}")
            else:
                cobrado, pendiente, sin_precio = saldo_pedido(pedido)
                st.caption(f"Cobrado {formatear_clp(cobrado)} · Por cobrar {formatear_clp(pendiente)}" +
                           (" · Hay precios por definir" if sin_precio else ""))
    if not encontrados:
        st.info("No hay pedidos en esta vista.")


def total_ventas_cobradas(impresiones):
    cobradas = impresiones["persona"].eq("Venta") & impresiones["pago_validado"].eq(True)
    return impresiones.loc[cobradas, "precio_venta"].sum()


def calcular_saldo_caja(impresiones_df=None, pagos_df=None, gastos_df=None, pedidos=None):
    if impresiones_df is None:
        impresiones_df = cargar_impresiones()
    if pagos_df is None:
        pagos_df = cargar_pagos()
    if gastos_df is None:
        gastos_df = cargar_gastos()

    pagos_totales = pagos_df.loc[pagos_df["destinatario"] == FONDO, "monto"].sum()

    pedidos = pedidos_guardados(detalle=True) if pedidos is None else pedidos
    ventas_totales = total_ventas_cobradas(impresiones_df) + anticipos_abiertos(pedidos) + sum(p["total"] for p in pedidos if p["fecha_pago"])

    egresos_caja = (
        gastos_df[
            gastos_df["pagado_por"] == "Caja común"
        ]["monto"].sum()
        if not gastos_df.empty
        else 0
    )

    return float(pagos_totales + ventas_totales - egresos_caja)


def crear_excel_historial(impresiones_df, pagos_df, gastos_df):
    salida = BytesIO()

    try:
        with pd.ExcelWriter(salida, engine="xlsxwriter") as writer:
            hojas = {
                "Impresiones": impresiones_df.copy(),
                "Pagos": pagos_df.copy(),
                "Gastos": gastos_df.copy()
            }

            for nombre, df in hojas.items():
                if not df.empty and "fecha" in df.columns:
                    df["fecha"] = df["fecha"].dt.strftime("%d/%m/%Y")

                if nombre == "Impresiones" and not df.empty and "horas" in df.columns:
                    df["Duración"] = df["horas"].apply(formatear_duracion)
                    df = df.drop(columns=["horas"])

                df.to_excel(
                    writer,
                    sheet_name=nombre,
                    index=False
                )

                worksheet = writer.sheets[nombre]
                worksheet.freeze_panes(1, 0)
                worksheet.autofilter(
                    0, 0, max(len(df), 1), max(len(df.columns) - 1, 0)
                )

                for i, columna in enumerate(df.columns):
                    largo = max(
                        len(str(columna)) + 2,
                        min(35, max(
                            [len(str(v)) for v in df[columna].head(200)] + [0]
                        ) + 2)
                    )
                    worksheet.set_column(i, i, largo)

        salida.seek(0)
        return salida.getvalue(), None

    except ModuleNotFoundError:
        return None, (
            "Para descargar Excel instala XlsxWriter una sola vez con: "
            "python -m pip install XlsxWriter"
        )


# =========================================================
# CALLBACKS
# =========================================================

@st.dialog("✏️ Editar impresión", width="large")
def editar_impresion_desde_fila(registro):
    vinculada = pd.notna(registro.get("producto_pedido_id"))
    id_impresion = int(registro["id"])
    st.caption(f"Impresión #{id_impresion} · {registro['persona']} · {registro['modelo']}")
    detalle = registro.get("materiales")
    if isinstance(detalle, str):
        try:
            detalle = json.loads(detalle)
        except ValueError:
            detalle = []
    if isinstance(detalle, list):
        for fila in detalle:
            if isinstance(fila, dict) and fila.get("Material") == GENERICO:
                gramos = numero_seguro(fila.get("Gramos modelo"))
                st.caption(f"Genérico · {fila.get('Color', '')} · {gramos:g} g de modelo · sin descuento de stock")
    e1, e2 = st.columns(2)

    with e1:
        editar_fecha = st.date_input(
            "Fecha",
            value=registro["fecha"].date(),
            format="DD/MM/YYYY",
            key=f"editar_imp_fecha_{id_impresion}"
        )

        editar_persona = st.selectbox(
            "Persona",
            DESTINOS,
            index=DESTINOS.index(
                registro["persona"]
            ),
            disabled=vinculada, key=f"editar_imp_persona_{id_impresion}"
        )

        editar_modelo = st.text_input(
            "Modelo",
            value=str(registro["modelo"]),
            key=f"editar_imp_modelo_{id_impresion}"
        )

        horas_actuales, minutos_actuales = separar_duracion(
            registro["horas"]
        )

        editar_tiempo_horas_col, editar_tiempo_minutos_col = st.columns(2)

        with editar_tiempo_horas_col:
            editar_horas_enteras = st.number_input(
                "Horas",
                min_value=0,
                value=horas_actuales,
                step=1,
                key=f"editar_imp_horas_{id_impresion}"
            )

        with editar_tiempo_minutos_col:
            editar_minutos = st.number_input(
                "Minutos",
                min_value=0,
                max_value=59,
                value=minutos_actuales,
                step=1,
                key=f"editar_imp_minutos_{id_impresion}"
            )

        editar_horas = editar_horas_enteras + editar_minutos / 60

    with e2:
        editar_gramos = numero_seguro(registro["gramos"])
        st.number_input(
            "Gramos del modelo",
            min_value=0.0,
            value=editar_gramos,
            step=1.0,
            disabled=True,
            key=f"editar_imp_gramos_{id_impresion}"
        )
        st.caption(
            "El consumo de material y la purga quedan amarrados al inventario "
            "y no se editan desde el historial."
        )

        editar_costo_texto = st.text_input(
            "Costo total ($)",
            value=formatear_clp(
                registro["costo_total"]
            ),
            key=f"editar_imp_costo_{id_impresion}"
        )
        editar_costo = parsear_clp(
            editar_costo_texto
        )

        if vinculada and editar_persona != "Venta":
            editar_precio_venta = 0
            editar_ganancia = 0 if editar_persona == "Todos" else -editar_costo
            if editar_persona != "Venta":
                st.caption("Modelo guardado para uso personal o del equipo.")
            else:
                st.caption("El precio y el pago se registran en Pedidos y ventas.")
        elif editar_persona == "Todos":
            editar_precio_venta = 0
            editar_ganancia = 0
            st.caption(f"Costo compartido: {formatear_clp(editar_costo / len(PERSONAS))} por persona (aprox.).")
        else:
            editar_precio_venta_texto = st.text_input(
                "Precio venta ($)", value=formatear_clp(registro["precio_venta"]),
                key=f"editar_imp_venta_{id_impresion}", disabled=vinculada and bool(registro["pago_validado"]),
                help="Si acordaron otro precio final, ingrésalo aquí, guarda y valida el pago en la fila de la venta.",
            )
            editar_precio_venta = parsear_clp(editar_precio_venta_texto)
            editar_ganancia = editar_precio_venta - editar_costo
        st.metric("Ganancia (precio de venta menos costo)", formatear_clp(editar_ganancia))

    guardar_col, eliminar_col = st.columns(2)

    with guardar_col:
        if st.button(
            "💾 Guardar cambios",
            type="primary",
            use_container_width=True
        ):
            actualizar_impresion(
                id_impresion,
                editar_fecha.isoformat(),
                editar_persona,
                editar_modelo,
                editar_horas,
                editar_gramos,
                editar_costo,
                editar_precio_venta,
                editar_ganancia
            )

            st.session_state["mensaje"] = (
                "Impresión actualizada ✅"
            )

            st.rerun()

    with eliminar_col:
        if st.button(
            "🗑️ Eliminar impresión",
            use_container_width=True,
            key=f"pedir_eliminar_imp_{id_impresion}"
        ):
            st.session_state[
                "confirmar_eliminar_imp_id"
            ] = id_impresion

        if (
            st.session_state.get(
                "confirmar_eliminar_imp_id"
            )
            == id_impresion
        ):
            st.warning(
                "¿Seguro que quieres eliminar esta impresión? "
                "Esta acción no se puede deshacer."
            )

            confirmar_col, cancelar_col = st.columns(2)

            with confirmar_col:
                if st.button(
                    "Sí, eliminar",
                    type="primary",
                    use_container_width=True,
                    key=f"confirmar_eliminar_imp_{id_impresion}"
                ):
                    if vinculada:
                        try:
                            db_pedidos().rpc("quitar_impresion_pedido", {"p_impresion": id_impresion}).execute()
                        except Exception as exc:
                            st.error(f"No se pudo quitar la impresión. {exc}")
                            return
                    else:
                        devolver_stock_impresion(id_impresion)
                        eliminar_impresion(id_impresion)
                    st.session_state.pop(
                        "confirmar_eliminar_imp_id",
                        None
                    )
                    st.session_state["mensaje"] = (
                        "Impresión eliminada y filamento devuelto al inventario 🗑️🧵"
                    )
                    st.rerun()

            with cancelar_col:
                if st.button(
                    "Cancelar",
                    use_container_width=True,
                    key=f"cancelar_eliminar_imp_{id_impresion}"
                ):
                    st.session_state.pop(
                        "confirmar_eliminar_imp_id",
                        None
                    )
                    st.rerun(scope="fragment")


@st.dialog("✏️ Editar pago", width="large")
def editar_pago_desde_fila(registro_pago):
    id_pago = int(registro_pago["id"])
    st.caption(f"Pago #{id_pago}")
    p1, p2 = st.columns(2)

    with p1:
        editar_fecha_pago = st.date_input(
            "Fecha",
            value=registro_pago["fecha"].date(),
            format="DD/MM/YYYY",
            key=f"editar_pago_fecha_{id_pago}"
        )

        editar_persona_pago = st.selectbox(
            "Persona",
            PERSONAS,
            index=PERSONAS.index(
                registro_pago["persona"]
            ),
            key=f"editar_pago_persona_{id_pago}"
        )

        destinos = [FONDO, *PERSONAS]
        editar_destinatario = st.selectbox(
            "Recibió", destinos, index=destinos.index(registro_pago["destinatario"]),
            key=f"editar_destinatario_{id_pago}"
        )

    with p2:
        editar_monto_pago_texto = st.text_input(
            "Monto ($)",
            value=formatear_clp(
                registro_pago["monto"]
            ),
            key=f"editar_pago_monto_{id_pago}"
        )
        editar_monto_pago = parsear_clp(
            editar_monto_pago_texto
        )

        nota_actual = (
            ""
            if pd.isna(registro_pago["nota"])
            else str(registro_pago["nota"])
        )

        editar_nota_pago = st.text_input(
            "Nota",
            value=nota_actual,
            key=f"editar_pago_nota_{id_pago}"
        )

    pago_guardar_col, pago_eliminar_col = st.columns(2)

    with pago_guardar_col:
        if st.button(
            "💾 Guardar cambios del pago",
            disabled=editar_destinatario == editar_persona_pago or editar_monto_pago <= 0,
            type="primary",
            use_container_width=True
        ):
            actualizar_pago(
                id_pago,
                editar_fecha_pago.isoformat(),
                editar_persona_pago,
                editar_monto_pago,
                editar_nota_pago,
                editar_destinatario
            )

            st.session_state["mensaje"] = (
                "Pago actualizado ✅"
            )

            st.rerun()

    with pago_eliminar_col:
        if st.button(
            "🗑️ Eliminar pago",
            use_container_width=True,
            key=f"pedir_eliminar_pago_{id_pago}"
        ):
            st.session_state[
                "confirmar_eliminar_pago_id"
            ] = id_pago

        if (
            st.session_state.get(
                "confirmar_eliminar_pago_id"
            )
            == id_pago
        ):
            st.warning(
                "¿Seguro que quieres eliminar este pago? "
                "Esta acción no se puede deshacer."
            )

            confirmar_pago_col, cancelar_pago_col = st.columns(2)

            with confirmar_pago_col:
                if st.button(
                    "Sí, eliminar",
                    type="primary",
                    use_container_width=True,
                    key=f"confirmar_eliminar_pago_{id_pago}"
                ):
                    eliminar_pago(id_pago)
                    st.session_state.pop(
                        "confirmar_eliminar_pago_id",
                        None
                    )
                    st.session_state["mensaje"] = (
                        "Pago eliminado 🗑️"
                    )
                    st.rerun()

            with cancelar_pago_col:
                if st.button(
                    "Cancelar",
                    use_container_width=True,
                    key=f"cancelar_eliminar_pago_{id_pago}"
                ):
                    st.session_state.pop(
                        "confirmar_eliminar_pago_id",
                        None
                    )
                    st.rerun()
    if st.button("Cerrar sin guardar"):
        st.rerun()


@st.dialog("✏️ Editar gasto", width="large")
def editar_gasto_desde_fila(registro_gasto):
    id_gasto = int(registro_gasto["id"])
    st.caption(f"Gasto #{id_gasto}")
    try:
        personas_actuales = json.loads(
            registro_gasto["personas"] or "[]"
        )
    except Exception:
        personas_actuales = []

    eg1, eg2 = st.columns(2)

    with eg1:
        editar_fecha_gasto = st.date_input(
            "Fecha",
            value=registro_gasto["fecha"].date(),
            format="DD/MM/YYYY",
            key=f"editar_gasto_fecha_{id_gasto}"
        )

        editar_concepto_gasto = st.text_input(
            "Concepto",
            value=str(
                registro_gasto["concepto"]
            ),
            key=f"editar_gasto_concepto_{id_gasto}"
        )

        editar_categoria_gasto = st.selectbox(
            "Categoría",
            CATEGORIAS_GASTO,
            index=(
                CATEGORIAS_GASTO.index(
                    registro_gasto["categoria"]
                )
                if registro_gasto["categoria"]
                in CATEGORIAS_GASTO
                else 0
            ),
            key=f"editar_gasto_categoria_{id_gasto}"
        )

        editar_monto_gasto = st.number_input(
            "Monto ($)",
            min_value=0.0,
            value=numero_seguro(
                registro_gasto["monto"]
            ),
            step=1000.0,
            key=f"editar_gasto_monto_{id_gasto}"
        )

    with eg2:
        opciones_pagador = ["Caja común"] + PERSONAS

        editar_pagado_por = st.selectbox(
            "Pagado por",
            opciones_pagador,
            index=(
                opciones_pagador.index(
                    registro_gasto["pagado_por"]
                )
                if registro_gasto["pagado_por"]
                in opciones_pagador
                else 0
            ),
            key=f"editar_gasto_pagador_{id_gasto}"
        )

        editar_tipo_reparto = st.selectbox(
            "Reparto",
            TIPOS_REPARTO,
            index=(
                TIPOS_REPARTO.index(
                    registro_gasto["tipo_reparto"]
                )
                if registro_gasto["tipo_reparto"]
                in TIPOS_REPARTO
                else 0
            ),
            key=f"editar_gasto_reparto_{id_gasto}"
        )

        if editar_tipo_reparto == "Fondo común":
            editar_personas_gasto = []

        elif editar_tipo_reparto == "Dividir entre los 5":
            editar_personas_gasto = PERSONAS.copy()

        elif editar_tipo_reparto == "Personas específicas":
            editar_personas_gasto = st.multiselect(
                "Personas",
                PERSONAS,
                default=[
                    p for p in personas_actuales
                    if p in PERSONAS
                ],
                key=f"editar_gasto_personas_{id_gasto}"
            )

        else:
            default_unica = (
                personas_actuales[0]
                if personas_actuales
                and personas_actuales[0] in PERSONAS
                else PERSONAS[0]
            )

            persona_unica_editar = st.selectbox(
                "Persona",
                PERSONAS,
                index=PERSONAS.index(
                    default_unica
                ),
                key=f"editar_gasto_persona_unica_{id_gasto}"
            )

            editar_personas_gasto = [
                persona_unica_editar
            ]

        editar_nota_gasto = st.text_input(
            "Nota",
            value=(
                ""
                if pd.isna(registro_gasto["nota"])
                else str(registro_gasto["nota"])
            ),
            key=f"editar_gasto_nota_{id_gasto}"
        )

    gasto_guardar_col, gasto_eliminar_col = st.columns(2)

    with gasto_guardar_col:
        if st.button(
            "💾 Guardar cambios del gasto",
            type="primary",
            use_container_width=True
        ):
            saldo_disponible_edicion = calcular_saldo_caja(
                impresiones, pagos, gastos
            )

            if registro_gasto["pagado_por"] == "Caja común":
                saldo_disponible_edicion += numero_seguro(
                    registro_gasto["monto"]
                )

            if (
                editar_pagado_por == "Caja común"
                and editar_monto_gasto > saldo_disponible_edicion
            ):
                st.error(
                    "No hay saldo suficiente en el fondo común para guardar "
                    "este cambio. Debes dividir el gasto o registrar aportes primero."
                )
            else:
                actualizar_gasto(
                    id_gasto,
                    editar_fecha_gasto.isoformat(),
                    editar_concepto_gasto,
                    editar_categoria_gasto,
                    editar_monto_gasto,
                    editar_pagado_por,
                    editar_tipo_reparto,
                    editar_personas_gasto,
                    editar_nota_gasto
                )

                st.session_state["mensaje"] = (
                    "Gasto actualizado ✅"
                )

                st.rerun()

    with gasto_eliminar_col:
        if st.button("🗑️ Eliminar gasto", use_container_width=True):
            st.session_state["confirmar_eliminar_gasto_id"] = id_gasto
        if st.session_state.get("confirmar_eliminar_gasto_id") == id_gasto:
            st.warning("¿Eliminar este gasto definitivamente?")
            if st.button("Sí, eliminar"):
                eliminar_gasto(id_gasto)
                st.session_state.pop("confirmar_eliminar_gasto_id", None)
                st.session_state["mensaje"] = "Gasto eliminado"
                st.rerun()

    if st.button("Cerrar sin guardar"):
        st.rerun()


def filas_editables(tabla, registros, tipo, editar):
    anchos = [0.55] + [1.8 if c in ("Concepto", "Nota") else 1 for c in tabla.columns]
    with st.container(border=True):
        for columna, titulo in zip(st.columns(anchos)[1:], tabla.columns):
            columna.write(titulo)
        for indice, fila in tabla.iterrows():
            celdas = st.columns(anchos, vertical_alignment="center")
            registro = registros.loc[indice]
            identificador = int(registro["id"])
            if celdas[0].button("✏️", key=f"abrir_{tipo}_{identificador}", help=f"Editar {tipo} #{identificador}"):
                st.session_state.pop(f"confirmar_eliminar_{tipo}_id", None)
                editar(registro)
            for celda, valor in zip(celdas[1:], fila):
                celda.text("" if pd.isna(valor) else str(valor))


def seleccionar_destino(nombre):
    st.session_state["destino"] = nombre


def elegir_receptor_pago(nombre):
    actual = st.session_state.get("receptor_elegido")
    st.session_state["receptor_elegido"] = None if actual == nombre else nombre


def alternar_persona_pago(nombre):
    seleccionadas = st.session_state.get("personas_pago", [])
    seleccionadas = list(seleccionadas)

    if nombre in seleccionadas:
        seleccionadas.remove(nombre)
    else:
        seleccionadas.append(nombre)

    st.session_state["personas_pago"] = seleccionadas


def marcar_purga_manual():
    """Marca que el porcentaje de purga fue editado manualmente."""
    st.session_state["purga_manual"] = True


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:
    st.header("⚙️ Configuración de costos")
    st.caption("Los montos quedan guardados.")

    texto_filamento = st.text_input(
        "Filamento ($/kg)",
        value=formatear_clp(
            config_guardada["precio_filamento_kg"]
        ),
        key="cfg_filamento"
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
        "Valor impresora",
        value=formatear_clp(
            config_guardada["precio_impresora"]
        ),
        key="cfg_impresora"
    )
    precio_impresora = parsear_clp(texto_impresora)

    vida_util_horas = st.number_input(
        "Vida útil impresora (h)",
        min_value=1,
        value=int(config_guardada["vida_util_horas"]),
        step=500
    )

    consumo_impresora_w = st.number_input(
        "Consumo promedio (W)",
        min_value=0,
        value=int(config_guardada["consumo_impresora_w"]),
        step=10
    )

    texto_kwh = st.text_input(
        "Electricidad ($/kWh)",
        value=formatear_clp(
            config_guardada["precio_kwh"]
        ),
        key="cfg_kwh"
    )
    precio_kwh = parsear_clp(texto_kwh)

    if st.button(
        "💾 Guardar configuración",
        type="primary",
        use_container_width=True
    ):
        guardar_configuracion({
            "precio_filamento_kg": precio_filamento_kg,
            "precio_impresora": precio_impresora,
            "vida_util_horas": vida_util_horas,
            "consumo_impresora_w": consumo_impresora_w,
            "precio_kwh": precio_kwh
        })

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

st.title("🖨️ Impresiones 3D")
st.caption("Control de impresiones, costos, caja y pagos")


# =========================================================
# NAVEGACIÓN
# =========================================================

PAGINA_BAMBU = "🖨️ Bambu Lab"


def id_diseno(link):
    texto = str(link).strip()
    if texto.isdigit():
        return texto
    match = re.search(r"makerworld\.com/(?:[\w-]+/)?models?/(\d+)", texto, re.I)
    return match[1] if match else None


def fecha_bambu(valor):
    try:
        return pd.to_datetime(valor, utc=True).tz_convert("America/Santiago").date() if valor else None
    except (ValueError, TypeError, OverflowError):
        return None


def saldos_placas(archivo, registros, vinculos):
    from collections import Counter
    pesos = {str(t["id"]): numero_seguro(t.get("weight")) for t in archivo}
    cantidades = Counter(vinculos.values())
    saldos = {r["id"]: numero_seguro(r["gramos"]) if r.get("gramos") is not None else None
              for r in registros}
    for clave, i in vinculos.items():
        peso = pesos.get(clave)
        if saldos.get(i) is None or not peso or peso < 0:
            saldos[i] = None
        else:
            saldos[i] = round(saldos[i] - peso, 4)
    return cantidades, saldos


def resumen_placas(i, cantidades, saldos):
    n = cantidades[i]
    saldo = saldos[i]
    if saldo is None:
        texto = "saldo desconocido"
    elif saldo < 0:
        texto = f"{abs(saldo):.2f} g de exceso"
    else:
        texto = f"{saldo:.2f} g disponibles"
    return f"{n} placa{'s' if n != 1 else ''} · {texto}"


def cruzar_bambu(tareas, registros, vinculos, saldos):
    from collections import defaultdict

    def nombre(texto):
        return " ".join(re.findall(r"\w+", str(texto or "").casefold().replace("_", " ")))

    por_diseno = defaultdict(dict)
    por_nombre = defaultdict(dict)
    por_id = {r["id"]: r for r in registros}
    for r in registros:
        diseno = id_diseno(r["link"])
        if diseno and int(diseno):
            por_diseno[diseno][r["id"]] = r
        if nombre(r["modelo"]):
            por_nombre[nombre(r["modelo"])][r["id"]] = r
    # Una placa confirmada permite reconocer las demás aunque el modelo se haya renombrado.
    for t in tareas:
        registro = por_id.get(vinculos.get(str(t["id"])))
        if registro:
            diseno = str(t.get("designId"))
            if diseno.isdigit() and int(diseno):
                por_diseno[diseno][registro["id"]] = registro
            if nombre(t.get("title")):
                por_nombre[nombre(t["title"])][registro["id"]] = registro

    resultado = dict(vinculos)
    # Reservas temporales para evitar sugerir el mismo saldo a varias placas.
    disponibles = saldos.copy()
    pendientes = []
    for t in tareas:
        clave = str(t["id"])
        if clave in vinculos:
            continue
        candidatos = {**por_nombre.get(nombre(t.get("title")), {}),
                      **por_diseno.get(str(t.get("designId")), {})}
        peso = numero_seguro(t.get("weight"))
        exacta = any(saldos[i] is not None and abs(saldos[i] - peso) <= 0.5 for i in candidatos)
        prioridad = (str(t.get("status")) != "2", not exacta, -peso, clave)
        pendientes.append((prioridad, t, candidatos))

    for _, t, candidatos in sorted(pendientes, key=lambda fila: fila[0]):
        peso = numero_seguro(t.get("weight"))
        aptos = [r for i, r in candidatos.items() if disponibles[i] is not None
                 and disponibles[i] > 0 and disponibles[i] + 0.5 >= peso]
        if aptos:
            elegido = ordenar_impresiones_bambu(t, aptos, disponibles)[0]["id"]
            resultado[str(t["id"])] = elegido
            if str(t.get("status")) == "2":
                disponibles[elegido] = round(disponibles[elegido] - peso, 4)
    return resultado


def ordenar_impresiones_bambu(tarea, registros, saldos):
    fechas = {fecha_bambu(tarea.get(campo)) for campo in ("startTime", "endTime")} - {None}
    peso = numero_seguro(tarea.get("weight"))

    def prioridad(registro):
        try:
            fecha = date.fromisoformat(str(registro["fecha"])[:10])
        except ValueError:
            fecha = None
        dias = min((abs((fecha - otra).days) for otra in fechas), default=float("inf")) if fecha else float("inf")
        saldo = saldos[registro["id"]]
        cabe = saldo is not None and saldo > 0 and saldo + 0.5 >= peso
        diferencia = abs(saldo - peso) if saldo is not None and peso else float("inf")
        mismo = bool(id_diseno(registro["link"]) == str(tarea.get("designId")))
        return (not cabe, not mismo, diferencia, dias, -registro["id"])

    return sorted(registros, key=prioridad)


def etiqueta_impresion_bambu(registro, cantidades, saldos):
    return (f"#{registro['id']} · {resumen_placas(registro['id'], cantidades, saldos)} · "
            f"{registro['modelo'] or 'Sin nombre'} · "
            f"{registro['persona'] or 'Sin destinatario'} · {registro['fecha'] or 'Sin fecha'} · "
            f"{numero_seguro(registro['gramos']):g} g")


def confirmar_placa(clave, registro_id, quitar=False):
    tabla = db_pedidos().table("bambu_vinculos")
    try:
        if quitar:
            tabla.delete().eq("tarea", clave).eq("impresion", registro_id).execute()
            mensaje = f"Placa desvinculada de #{registro_id}."
        else:
            tabla.insert({"tarea": clave, "impresion": registro_id}).execute()
            mensaje = f"Placa vinculada a #{registro_id}."
    except Exception as error:
        if "bambu_vinculos_impresion_key" in str(error):
            mensaje = "Ejecuta bambu_placas.sql en Supabase para vincular varias placas."
        else:
            mensaje = "Revisa el vínculo actualizado. No se pudo confirmar el cambio."
        st.session_state["error_placa"] = mensaje
    else:
        st.session_state["aviso_bambu"] = mensaje
    st.session_state.pop("editar_placa", None)


def editar_placa(clave, modo):
    st.session_state["editar_placa"] = (clave, modo)


def mostrar_registro_placa(columna, registro, cantidades, saldos):
    titulo = escape(str(registro["modelo"] or "Sin nombre"))
    diseno = id_diseno(registro["link"])
    if diseno and int(diseno):
        titulo = f"[{titulo}](https://makerworld.com/en/models/{diseno})"
    columna.markdown(f"**#{registro['id']} · {titulo}**")
    columna.caption(f"{registro['persona']} · {registro['fecha']} · {numero_seguro(registro['gramos']):g} g · "
                    + resumen_placas(registro["id"], cantidades, saldos))


def portada_bambu(t):
    from urllib.parse import urlsplit
    for campo in ("cover", "coverUrl", "thumbnail", "thumbnailUrl", "designCover"):
        valor = t.get(campo)
        if isinstance(valor, dict):
            valor = valor.get("url")
        if not isinstance(valor, str):
            continue
        try:
            url = urlsplit(valor.strip())
            if url.scheme == "https" and url.hostname and not url.username and not url.password:
                return valor.strip()
        except ValueError:
            continue
    return ""


def pagina_nube(cursor):
    from urllib.parse import urlencode
    parametros = {"limit":100}
    if cursor:
        parametros["after"] = cursor
    from urllib import request
    class SinRedireccion(request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    req = request.Request("https://api.bambulab.com/v1/user-service/my/tasks?"+urlencode(parametros),
                          headers={"Authorization":"Bearer "+st.secrets["BAMBU_TOKEN"].strip(),
                                   "Accept":"application/json","User-Agent":"Impresiones3D-Diagnostico/2.0"})
    with request.build_opener(SinRedireccion()).open(req,timeout=18) as resp:
        respuesta = json.load(resp)
        filas = respuesta["hits"]
    campos = ("id","title","plateIndex","designId","weight","costTime","status","startTime","endTime","amsDetailMapping")
    trabajos = {}
    for t in filas:
        if not t.get("id"):
            raise ValueError("Falta identificador")
        datos = {k:t.get(k) for k in campos}
        datos["amsDetailMapping"] = [
            {k:m[k] for k in ("filamentType","material","filamentColor","targetColor","weight") if k in m}
            for m in t.get("amsDetailMapping") or [] if isinstance(m,dict)]
        datos["_portada"] = portada_bambu(t)
        trabajos[str(t["id"])] = datos
    return list(trabajos.values()), respuesta.get("total"), respuesta.get("nextAfter")


@st.cache_data(ttl=180,show_spinner=False)
def sincronizar_bambu():
    from datetime import datetime, timezone
    db = db_pedidos()
    portadas = {}
    vistos = set()
    cursor = None
    total = None
    while True:
        instante = datetime.now(timezone.utc).isoformat()
        filas, cantidad, siguiente = pagina_nube(cursor)
        if total is None and isinstance(cantidad,int):
            total = cantidad
        if not filas:
            return len(vistos), total is None or len(vistos)>=total, portadas
        ids = {str(t["id"]) for t in filas}
        if not ids - vistos:
            return len(vistos), False, portadas
        for t in filas:
            foto = t.pop("_portada", "")
            if foto:
                portadas[str(t["id"])] = foto
        lote = [dict(tarea=str(t["id"]),datos=t,consultado=instante) for t in filas]
        db.rpc("archivar_bambu",{"lote":lote}).execute()
        vistos.update(ids)
        if total is not None and len(vistos)>=total:
            return len(vistos), True, portadas
        cursor = str(siguiente or filas[-1]["id"])


def leer_archivo_bambu(db):
    tareas = []
    ultimo = None
    while True:
        consulta = db.table("bambu_historial").select("tarea,datos,descartada").order("tarea").limit(500)
        if ultimo is not None:
            consulta = consulta.gt("tarea",ultimo)
        pagina = leer_supabase(consulta).data
        if not pagina:
            break
        tareas.extend(dict(r["datos"], descartada=r["descartada"]) for r in pagina)
        ultimo = pagina[-1]["tarea"]
    return sorted(tareas,key=lambda t:str(t.get("startTime") or ""),reverse=True)


def estado_bambu(t):
    return {"2":"Finalizada","3":"Cancelada o fallida","1":"En curso"}.get(str(t.get("status")),"Revisar estado")


def filtrar_bambu(tareas,desde,hasta,estado,modelo):
    resultado = []
    for t in tareas:
        fecha = fecha_bambu(t.get("startTime"))
        if desde and (not fecha or fecha<desde):
            continue
        if hasta and (not fecha or fecha>hasta):
            continue
        if estado!="Todos" and estado_bambu(t)!=estado:
            continue
        if modelo.strip().casefold() in str(t.get("title") or "").casefold():
            resultado.append(t)
    return resultado


def preparar_bambu(t, opcion):
    estado = st.session_state
    estado.pop("producto_activo", None)
    estado["destino"] = None
    if opcion:
        preparar_producto(*opcion)
    else:
        estado["pagina_activa"] = "➕ Nueva impresión"
    diseno = str(t.get("designId"))
    url = "https://makerworld.com/en/models/"+diseno if diseno.isdigit() and int(diseno)>0 else ""
    enlace = opcion[1]["link"] if opcion else url
    estado["bambu_activo"] = t
    estado["link_calculado"] = enlace
    estado["resultado"] = dict(modelo=t.get("title") or "Bambu Lab", perfil=f"Bambu Lab · Placa {t.get('plateIndex')}",
                               horas=numero_seguro(t.get("costTime"))/3600)
    plan = []
    for m in t.get("amsDetailMapping") or []:
        if not isinstance(m,dict):
            continue
        material = str(m.get("filamentType") or m.get("material") or "").upper()
        codigo = str(m.get("targetColor") or m.get("filamentColor") or "").upper()
        color = {"FFFFFF":"BLANCO","161616":"NEGRO","F95D73":"ROSADO","F330F9":"FUCSIA"}.get(codigo.lstrip("#")[:6],nombre_color(codigo))
        plan.append({"Material":material,"Color":color,"Material original":material,"Color original":codigo,
                     "Gramos modelo":max(0.,float(numero_seguro(m.get("weight")))), "Purga extra":0.})
    if not plan:
        plan = [{"Material":"","Color":"","Material original":"","Color original":"","Gramos modelo":0.,"Purga extra":0.}]
    if len(plan)==1 and not plan[0]["Gramos modelo"]:
        plan[0]["Gramos modelo"] = float(numero_seguro(t.get("weight")))
    estado["materiales_plan"] = pd.DataFrame(plan)
    estado["materiales_editor_version"] = estado.get("materiales_editor_version",0)+1
    estado["purga_manual"] = True
    estado["purga_pct"] = 0.0
    estado.pop("precio_venta_inline",None)


def salir_bambu():
    for k in ("bambu_activo","producto_activo","resultado","materiales_plan","link_calculado","destino","purga_manual","purga_pct"):
        st.session_state.pop(k,None)
    st.session_state["pagina_activa"] = PAGINA_BAMBU


def mostrar_bambu():
    st.subheader(PAGINA_BAMBU)
    db = db_pedidos()
    portadas = {}
    if st.button("Actualizar historial"):
        sincronizar_bambu.clear()
    if st.secrets.get("BAMBU_TOKEN"):
        try:
            with st.spinner("Sincronizando trabajos de Bambu…"):
                cantidad, completo, portadas = sincronizar_bambu()
            if not completo:
                st.warning(f"Bambu devolvió {cantidad} trabajos distintos y detuvo la paginación. Puede faltar historial anterior.")
        except Exception as exc:
            st.warning("Revisa BAMBU_TOKEN. Se muestra el historial guardado." if getattr(exc,"code",0) in (401,403)
                       else "Sincronización incompleta. Se muestran los trabajos guardados. Puedes reintentar con Actualizar historial.")
    else:
        st.info("Configura BAMBU_TOKEN para sincronizar. Se muestra el historial guardado.")
    try:
        archivo = leer_archivo_bambu(db)
        descartadas = [t for t in archivo if t["descartada"]]
        tareas = [t for t in archivo if not t["descartada"]]
        vinculos = {}
        while True:
            inicio = len(vinculos)
            pagina = leer_supabase(db.table("bambu_vinculos").select("tarea,impresion").order("tarea").range(inicio,inicio+499)).data
            vinculos.update({str(r["tarea"]): int(r["impresion"]) for r in pagina})
            if len(pagina)<500 or len(vinculos)==inicio:
                break
    except Exception:
        st.error("Revisa que bambu_descartes.sql esté instalado en Supabase.")
        return
    registros = []
    while True:
        inicio = len(registros)
        bloque = leer_supabase(db.table("impresiones").select("id,fecha,persona,modelo,link,gramos")
                               .order("id",desc=True).range(inicio,inicio+499)).data
        registros.extend(bloque)
        if len(bloque) < 500:
            break
    pedidos = pedidos_guardados(detalle=True)
    cantidades, saldos = saldos_placas(archivo, registros, vinculos)
    asociados = cruzar_bambu(tareas, registros, vinculos, saldos)
    por_id = {r["id"]: r for r in registros}
    opciones = {}
    for ped in pedidos:
        for p in ped["productos_pedido"]:
            quedan = p["cantidad"]-sum(i["unidades_pedido"] for i in p["impresiones"])
            if quedan>0:
                opciones[p["id"]] = (ped,p,quedan)
    conocidos = {}
    disponibles = list(opciones)
    for t in sorted(tareas, key=lambda item: str(item.get("status"))=="3"):
        clave = str(t["id"])
        if clave in asociados:
            continue
        for pid in disponibles:
            if id_diseno(opciones[pid][1]["link"]) == str(t.get("designId")):
                conocidos[clave] = pid
                disponibles.remove(pid)
                break
    pendientes = [t for t in tareas if str(t["id"]) not in vinculos]
    coincidencias = [t for t in pendientes if str(t["id"]) in asociados]
    vistas = {
        "Pendientes de registrar": pendientes,
        "Coincidencias por revisar": coincidencias,
        "Vinculadas": [t for t in tareas if str(t["id"]) in vinculos],
        "Todas": tareas,
        "Descartadas": descartadas,
    }
    vista = st.radio("Mostrar", list(vistas), horizontal=True, key="vista_bambu")
    st.caption(f"{len(pendientes)} pendientes · {len(coincidencias)} con coincidencia por revisar · Horario de Chile")
    if error := st.session_state.pop("error_placa", None):
        st.error(error)
    if aviso := st.session_state.pop("aviso_bambu", None):
        st.success(aviso)
    inicio, fin, situacion, buscar = st.columns([1,1,1.3,1.7])
    desde = inicio.date_input("Desde",value=None,format="DD/MM/YYYY",key="bam_desde")
    hasta = fin.date_input("Hasta",value=None,format="DD/MM/YYYY",key="bam_hasta")
    estado_filtro = situacion.selectbox("Estado",["Todos","Finalizada","En curso","Cancelada o fallida","Revisar estado"],key="bam_estado")
    modelo = buscar.text_input("Modelo",placeholder="Buscar por nombre",key="bam_modelo")
    if desde and hasta and desde>hasta:
        st.warning("La fecha inicial debe ser anterior o igual a la final.")
        return
    restaurar = vista=="Descartadas"
    visibles = filtrar_bambu(vistas[vista], desde, hasta, estado_filtro, modelo)
    if aviso := st.session_state.pop("aviso_descartes",None):
        st.success(aviso)
    if not visibles:
        st.info("Sin trabajos para esta selección.")
        return
    paginas = (len(visibles)+24)//25
    pagina = st.selectbox("Página",range(1,paginas+1),format_func=lambda x:f"{x} de {paginas} · {len(visibles)} trabajos") if paginas>1 else 1
    filas = visibles[(pagina-1)*25:pagina*25]
    estado_ui = st.session_state
    version = estado_ui.get("version_descartes",0)
    prefijo = f"lote_bam_{version}_{vista}_{pagina}_"
    def marcar_filas(valor):
        for fila in filas:
            estado_ui[prefijo+str(fila["id"])] = valor
    seleccion = [str(t["id"]) for t in filas if estado_ui.get(prefijo+str(t["id"]))]
    accion_lote = "Recuperar" if restaurar else "Descartar"
    def marcar_canceladas():
        for fila in filas:
            estado_ui[prefijo+str(fila["id"])] = str(fila.get("status")) == "3"

    todo, canceladas, limpiar, aplicar = st.columns([1,1.4,1,1.5])
    total_canceladas = sum(str(f.get("status")) == "3" for f in filas)
    canceladas.button(f"🔴 Seleccionar cancelados ({total_canceladas})", on_click=marcar_canceladas,
                       disabled=not total_canceladas, help="Solo cancelados o fallidos de esta página")
    todo.button("Seleccionar página",on_click=marcar_filas,args=(True,))
    limpiar.button("Limpiar selección",on_click=marcar_filas,args=(False,))
    if aplicar.button(f"{accion_lote} selección ({len(seleccion)})",disabled=not seleccion):
        estado_ui["confirmar_bam"] = (restaurar, seleccion)
    def confirmar_fila(clave):
        estado_ui["confirmar_bam"] = (restaurar, [clave])
    solicitud = estado_ui.get("confirmar_bam")
    if solicitud:
        recuperar, ids = solicitud
        elegidas = [t for t in filas if str(t["id"]) in ids]
        if recuperar!=restaurar or len(elegidas)!=len(ids):
            estado_ui.pop("confirmar_bam",None)
        else:
            with st.container(border=True):
                st.write(f"**¿{accion_lote.lower().capitalize()} estos trabajos para todo el equipo?**")
                for fila in elegidas:
                    st.text(f"{fila.get('startTime')} · {fila.get('title')} · Placa {fila.get('plateIndex')}")
                si, cancelar = st.columns(2)
                if cancelar.button("Cancelar",key="cancelar_bam"):
                    estado_ui.pop("confirmar_bam",None)
                    st.rerun()
                if si.button("Confirmar recuperación" if restaurar else "Confirmar descarte",type="primary",key="ok_bam"):
                    try:
                        db.table("bambu_historial").update({"descartada":not restaurar}).in_("tarea",ids).execute()
                    except Exception:
                        st.error("No se pudo confirmar el cambio. Actualiza el historial para revisar.")
                    else:
                        estado_ui.pop("confirmar_bam",None)
                        estado_ui["version_descartes"] = version+1
                        estado_ui["aviso_descartes"] = ("Trabajos recuperados" if restaurar else "Trabajos descartados")+f" · {len(ids)}"
                        st.rerun()
            return
    for t in filas:
        k = str(t["id"])
        d = str(t.get("designId"))
        fecha = fecha_bambu(t.get("startTime"))
        estado = estado_bambu(t)
        with st.container(border=True):
            foto = portadas.get(k)
            anchos = [0.35, 3.4, 3.6, 1.25, 1, 1.1, 0.65]
            if foto:
                anchos[:3] = [0.86, 0.25, 3.45, 2.79]
            columnas = list(st.columns(anchos, vertical_alignment="center"))
            if foto:
                from html import escape as escapar_url
                columnas.pop(0).markdown(
                    f'<img src="{escapar_url(foto, quote=True)}" alt="" loading="lazy" '
                    'referrerpolicy="no-referrer" style="width:100%;max-width:84px;background:#d9dce1;'
                    'aspect-ratio:1;object-fit:contain;border-radius:8px;display:block">',
                    unsafe_allow_html=True)
            check, info, destino, aceptar, nueva, cambiar, boton = columnas
            check.checkbox(f"Seleccionar {k}", key=prefijo+k, label_visibility="collapsed")
            boton.button("↩️" if restaurar else "🗑️", key="descartar_"+k, help=accion_lote,
                         on_click=confirmar_fila, args=(k,))
            titulo = escape(str(t.get("title") or "Sin título"))
            if d.isdigit() and int(d)>0:
                titulo = f"[{titulo}](https://makerworld.com/en/models/{d})"
            info.markdown(f"**{titulo}** · Placa {t.get('plateIndex')}")
            if str(t.get("status")) == "3":
                estado = f"🔴 :red[**{estado}**]"
            info.markdown(f"{estado} · {fecha or '—'} · {t.get('weight')} g · "
                          f"{formatear_duracion(numero_seguro(t.get('costTime'))/3600)}")
            actual = vinculos.get(k)
            modo = estado_ui.get("editar_placa")
            if actual is not None:
                if actual in por_id:
                    mostrar_registro_placa(destino, por_id[actual], cantidades, saldos)
                else:
                    destino.write(f"Vinculada a #{actual}")
                if not restaurar:
                    if modo == (k, "quitar"):
                        aceptar.button("Confirmar", key=f"quitar_{k}_{actual}", on_click=confirmar_placa,
                                       args=(k, actual, True), help="Quitar solo esta placa")
                        nueva.button("Cancelar", key=f"cerrar_{k}", on_click=editar_placa, args=(None, None))
                    else:
                        aceptar.button("Desvincular", key=f"soltar_{k}", on_click=editar_placa, args=(k, "quitar"))
                continue
            if restaurar:
                continue
            elegido = asociados.get(k)
            pedido = conocidos.get(k)
            if modo == (k, "buscar"):
                opciones_fila = [("imp", r["id"]) for r in ordenar_impresiones_bambu(t, registros, saldos)]
                opciones_fila.extend(("ped", i) for i in opciones)
                def etiqueta(opcion):
                    tipo, i = opcion
                    if tipo == "imp":
                        return etiqueta_impresion_bambu(por_id[i], cantidades, saldos)
                    ped, producto, _ = opciones[i]
                    return f"Pedido #{ped['id']} · {opciones[i][2]} u. pendientes · {ped['cliente']} · {producto['nombre']} · fila {i}"
                seleccion_fila = destino.selectbox("Impresión o pedido", opciones_fila, index=None,
                    key=f"buscar_{k}", format_func=etiqueta, label_visibility="collapsed",
                    placeholder="Buscar impresión o pedido")
                elegido = pedido = None
                if seleccion_fila:
                    tipo, valor = seleccion_fila
                    if tipo == "imp":
                        elegido = valor
                        saldo = saldos[elegido]
                        if saldo is not None and numero_seguro(t.get("weight")) > saldo + 0.5:
                            destino.caption("🔴 Esta placa supera los gramos disponibles.")
                    else:
                        pedido = valor
                cambiar.button("Volver", key=f"volver_{k}", on_click=editar_placa, args=(None, None))
            else:
                if elegido is not None:
                    mostrar_registro_placa(destino, por_id[elegido], cantidades, saldos)
                elif pedido is not None:
                    ped, producto, _ = opciones[pedido]
                    destino.write(f"Pedido #{ped['id']} · {producto['nombre']}")
                    destino.caption(f"{ped['cliente']} · Consumo pendiente")
                else:
                    destino.caption("Sin coincidencia")
                cambiar.button("Buscar" if elegido is None and pedido is None else "Cambiar",
                               key=f"cambiar_{k}", on_click=editar_placa, args=(k, "buscar"))
            if elegido is not None:
                aceptar.button("Confirmar", key=f"fijar_{k}_{elegido}", type="primary",
                               on_click=confirmar_placa, args=(k, elegido),
                               help="Vincular esta placa al registro existente sin descontar material otra vez")
            elif pedido is not None:
                aceptar.button("Revisar", key=f"pedido_{k}_{pedido}", on_click=preparar_bambu,
                               args=(t, opciones[pedido]))
            nueva.button("Nueva", key=f"nueva_{k}", on_click=preparar_bambu, args=(t, None),
                         help="Abrir el formulario de una nueva impresión")



PAGINAS = [
    PAGINA_BAMBU,
    "➕ Nueva impresión",
    PAGINA_PEDIDOS,
    "🧵 Inventario",
    "📋 Historial",
    "💳 Registrar pago",
    "💰 Fondo común",
    "📊 Resumen"
]

if st.session_state.pop("volver_bambu",False):
    salir_bambu()
if st.session_state.pop("volver_a_pedidos", False):
    st.session_state["pagina_activa"] = PAGINA_PEDIDOS

pagina_activa = st.segmented_control(
    "Navegación",
    PAGINAS,
    default=PAGINAS[0],
    key="pagina_activa",
    label_visibility="collapsed"
)

if pagina_activa is None:
    pagina_activa = PAGINAS[0]


# =========================================================
# NUEVA IMPRESIÓN
# =========================================================

if pagina_activa != "➕ Nueva impresión" and st.session_state.get("bambu_activo"):
    for campo in ("bambu_activo","resultado","producto_activo","materiales_plan","link_calculado","purga_manual","purga_pct","destino"):
        st.session_state.pop(campo,None)

if pagina_activa == PAGINA_BAMBU:
    mostrar_bambu()

if pagina_activa == PAGINA_PEDIDOS:
    mostrar_pedidos()


if pagina_activa == "➕ Nueva impresión":
    st.subheader("Nueva impresión")

    trabajo = st.session_state.get("bambu_activo")
    if trabajo:
        st.info(f"Bambu Lab · {trabajo.get('weight')} g informados. Revisa colores, gramos y tiempo estimado. Purga adicional inicial 0 %.")
        if str(trabajo.get("status")) != "2":
            st.warning("Trabajo sin éxito confirmado. Corrige el consumo y la duración antes de guardar.")
        st.button("Volver a Bambu Lab",on_click=salir_bambu)
    activo = st.session_state.get("producto_activo")
    unidades = 1
    if activo:
        st.info(f"Pedido #{activo['pedido']} · {activo['cliente']} · {activo['nombre']}")
        if activo.get("indicaciones"):
            st.text(f"Indicaciones del pedido: {activo['indicaciones']}")
        if not trabajo:
            st.button("Volver al pedido", on_click=salir_del_producto)
        unidades = st.number_input("Unidades de este producto que salen de esta impresión",
                                   min_value=1, max_value=activo.get("anticipadas") or activo["pendientes"], key=f"unidades_{activo['solicitud']}")
        st.caption("Ingresa el tiempo y los gramos totales de esta tanda.")
    link = st.text_input(
        value=activo["link"] if activo else (st.session_state.get("link_calculado","") if trabajo else ""), disabled=bool(activo),
        key=f"link_{activo['solicitud']}" if activo else "link_modelo",
        label="Link del modelo",
        placeholder="Pega aquí el link de MakerWorld..."
    )

    st.write("**¿Para quién es?**")

    if "destino" not in st.session_state:
        st.session_state["destino"] = None

    columnas_personas = st.columns(len(DESTINOS))
    precio_venta = 0

    for columna, nombre in zip(columnas_personas, DESTINOS):
        with columna:
            seleccionado = st.session_state["destino"] == nombre

            st.button(
                nombre,
                type="primary" if seleccionado else "secondary",
                use_container_width=True,
                key=f"persona_{nombre}",
                disabled=bool(activo),
                on_click=seleccionar_destino,
                args=(nombre,)
            )

            if (
                not activo and nombre == "Venta"
                and st.session_state["destino"] == "Venta"
            ):
                precio_venta = st.number_input(
                    "Precio de venta",
                    min_value=0,
                    value=0,
                    step=1000,
                    label_visibility="collapsed",
                    key="precio_venta_inline"
                )

    if activo and activo.get("destino") == "Venta":
        precio_venta = st.number_input("Monto de venta de esta impresión ($)", min_value=0, step=100,
            value=int(activo.get("precio_unitario") or 0) * unidades,
            disabled=bool(activo.get("anticipadas")), key=f"precio_imp_{activo['solicitud']}_{unidades}", help="Monto de toda esta tanda, incluidas las unidades que seleccionaste.")
        if activo.get("anticipadas"):
            st.caption("Pago anticipado. Esta tanda quedará pagada automáticamente.")
        if activo.get("fecha_pago"):
            st.caption("Este pedido ya se cobró completo. El precio queda como detalle de la impresión.")

    destino = st.session_state["destino"]

    if trabajo:
        st.session_state["link_calculado"] = link.strip()
    elif st.button("Calcular", type="primary"):
        if not link:
            st.error("Primero pega un link de MakerWorld.")

        elif destino is None:
            st.error("Selecciona para quién es la impresión.")

        else:
            try:
                with st.spinner("Leyendo MakerWorld..."):
                    resultado = obtener_datos_makerworld(link)

                st.session_state["resultado"] = resultado
                st.session_state["link_calculado"] = link

                plan = []
                indicaciones = (activo or {}).get("indicaciones", "").strip()
                solicitado = re.sub(r"^COLOR\s*:\s*", "", indicaciones.upper()).strip()
                solicitado = {"ROSA": "ROSADO", "NARANJA": "NARANJO"}.get(solicitado, solicitado)
                colores_inv = set(inventario_referencia["color"]) if inventario_referencia is not None and not inventario_referencia.empty else set()
                es_color = solicitado in (set(PALETA) | colores_inv)
                for filamento in resultado["filamentos"]:
                    material_original = str(
                        filamento.get("Material", "PLA")
                    ).upper()
                    color_original = str(
                        filamento.get("Color", "SIN COLOR")
                    ).upper()
                    plan.append({
                        "Material": "PLA",
                        "Color": (solicitado if es_color and len(resultado["filamentos"]) == 1 else
                                  "" if indicaciones else color_original),
                        "Material original": material_original,
                        "Color original": color_original,
                        "Gramos modelo": numero_seguro(filamento.get("Gramos", 0)),
                        "Purga extra": 0.0
                    })
                st.session_state["materiales_plan"] = pd.DataFrame(plan)
                st.session_state["materiales_editor_version"] = (
                    st.session_state.get("materiales_editor_version", 0) + 1
                )
                # Nueva impresión: volvemos a la purga automática sugerida.
                st.session_state["purga_manual"] = False
                st.session_state.pop("purga_pct", None)
                st.session_state.pop("purga_sugerida_anterior", None)

            except Exception as error:
                st.error(f"No pude leer el modelo: {error}")

    if "resultado" in st.session_state:
        resultado = st.session_state["resultado"]
        destino_actual = destino
        precio_venta_actual = precio_venta

        st.divider()
        st.subheader(resultado["modelo"])
        st.caption(f"Perfil: {resultado['perfil']}")
        st.write("## Datos de impresión")

        horas_iniciales, minutos_iniciales = separar_duracion(resultado["horas"])

        inventario_actual = inventario_referencia if inventario_referencia is not None else cargar_inventario()
        plan_df = st.session_state.get("materiales_plan", pd.DataFrame()).copy()

        # Conservamos siempre la referencia original de MakerWorld para que,
        # aunque el usuario cambie los colores, pueda ver qué estaba reemplazando.
        # También cubre sesiones abiertas antes de esta versión de la app.
        if not plan_df.empty:
            originales_mw = pd.DataFrame(resultado.get("filamentos", []))
            if "Material original" not in plan_df.columns:
                plan_df["Material original"] = [
                    str(originales_mw.iloc[i].get("Material", "PLA")).upper()
                    if i < len(originales_mw) else str(plan_df.iloc[i].get("Material", "PLA")).upper()
                    for i in range(len(plan_df))
                ]
            if "Color original" not in plan_df.columns:
                plan_df["Color original"] = [
                    str(originales_mw.iloc[i].get("Color", "SIN COLOR")).upper()
                    if i < len(originales_mw) else str(plan_df.iloc[i].get("Color", "SIN COLOR")).upper()
                    for i in range(len(plan_df))
                ]

        if plan_df.empty:
            st.error("MakerWorld no entregó materiales para esta impresión.")
        else:
            # ---------------------------------------------------------
            stock = stock_por_color(inventario_actual)
            version = st.session_state.get("materiales_editor_version", 0)
            col_tiempo, col_colores, col_total = st.columns(
                [1.1, 2.7, 1.25],
                vertical_alignment="top"
            )

            col_horas, col_minutos = col_tiempo.columns(2)
            with col_horas:
                st.caption("⏱️ Horas")
                horas_editadas = st.number_input(
                    "Horas",
                    min_value=0,
                    value=horas_iniciales,
                    step=1,
                    key=f"nueva_imp_horas_{st.session_state['link_calculado']}",
                    label_visibility="collapsed"
                )

            with col_minutos:
                st.caption("Minutos")
                minutos_editados = st.number_input(
                    "Minutos",
                    min_value=0,
                    max_value=59,
                    value=minutos_iniciales,
                    step=1,
                    key=f"nueva_imp_minutos_{st.session_state['link_calculado']}",
                    label_visibility="collapsed"
                )

            link_modelo = st.session_state["link_calculado"]
            rapido = col_tiempo.toggle(
                "⚡ Velocidad ridículamente rápido",
                key=f"modo_rapido_{link_modelo}",
                on_change=cambiar_velocidad_impresion,
                args=(link_modelo,),
                help="Estima la duración al 166 %. Puedes ajustar los minutos mostrados antes de guardar.",
            )
            tiempo_editado = horas_editadas + minutos_editados / 60
            if rapido:
                normal = st.session_state[f"duracion_normal_{link_modelo}"]
                col_tiempo.caption(f"Tiempo en modo normal: {formatear_duracion(normal / 60)}")

            with col_colores:
                st.caption("🧵 Colores / filamentos")
                filas_reales = []
                quitar = None
                for i, fila in enumerate(plan_df.to_dict("records")):
                    clave = f"filamento_{version}_{i}"
                    original = fila.get("Color original") or "Sin especificar"
                    st.caption(f"Filamento {i + 1} · Origen: {original} ({fila.get('Material original', '')})")
                    material, color = elegir_filamento(stock, clave, fila["Material"], fila["Color"])
                    gramos = st.number_input("Gramos del modelo", min_value=0.0,
                                             value=numero_seguro(fila["Gramos modelo"]), key=clave + "_g")
                    filas_reales.append({**fila, "Material": material, "Color": color, "Gramos modelo": gramos})
                    if len(plan_df) > 1 and st.button("Quitar filamento", key=clave + "_quitar"):
                        quitar = i
                agregar = st.button("Añadir filamento")
                if quitar is not None or agregar:
                    if agregar:
                        filas_reales.append({"Material": "", "Color": "", "Material original": "",
                                             "Color original": "", "Gramos modelo": 0.0})
                    else:
                        filas_reales.pop(quitar)
                    st.session_state["materiales_plan"] = pd.DataFrame(filas_reales)
                    st.session_state["materiales_editor_version"] = version + 1
                    st.rerun()
            materiales_reales = pd.DataFrame(filas_reales)
            filas_sin_color = sum(not fila["Color"] for fila in filas_reales)

            # ---------------------------------------------------------
            # Purga automática: 5% si finalmente se usa un solo color,
            # 10% si se usan dos o más. Siempre editable.
            # ---------------------------------------------------------
            seleccionados_validos = materiales_reales[
                (materiales_reales["Material"].astype(str).str.len() > 0)
                & (materiales_reales["Color"].astype(str).str.len() > 0)
            ] if not materiales_reales.empty else pd.DataFrame()

            combinaciones_usadas = (
                seleccionados_validos[["Material", "Color"]]
                .drop_duplicates()
                if not seleccionados_validos.empty
                else pd.DataFrame()
            )

            purga_sugerida = 5.0 if len(combinaciones_usadas) <= 1 else 10.0

            if "purga_manual" not in st.session_state:
                st.session_state["purga_manual"] = False

            sugerida_anterior = st.session_state.get("purga_sugerida_anterior")
            if (
                "purga_pct" not in st.session_state
                or (
                    not st.session_state.get("purga_manual", False)
                    and sugerida_anterior != purga_sugerida
                )
            ):
                st.session_state["purga_pct"] = purga_sugerida

            st.session_state["purga_sugerida_anterior"] = purga_sugerida

            peso_modelo = (
                float(materiales_reales["Gramos modelo"].fillna(0).sum())
                if not materiales_reales.empty else 0.0
            )

            purga_pct = st.session_state.get("purga_pct", purga_sugerida)
            purga_total = peso_modelo * purga_pct / 100
            consumo_total = peso_modelo + purga_total

            # Separamos el costo del material que queda en la pieza del costo
            # correspondiente a la purga. El costo_material total sigue incluyendo ambos.
            costo_material_modelo = peso_modelo / 1000 * precio_filamento_kg
            costo_purga = purga_total / 1000 * precio_filamento_kg
            costo_material = costo_material_modelo + costo_purga

            costo_electricidad = (
                tiempo_editado * consumo_impresora_w / 1000 * precio_kwh
            )
            costo_depreciacion = (
                tiempo_editado * precio_impresora / vida_util_horas
            )
            costo_total = costo_material + costo_electricidad + costo_depreciacion

            # La purga vive junto a la elección de colores, porque forma parte
            # de la decisión de material. A la derecha dejamos solo el costo total.
            with col_colores:
                purga_col, consumo_col = st.columns([1.05, 1.35])
                with purga_col:
                    purga_pct_widget = st.number_input(
                        "Purga estimada (%)",
                        min_value=0.0,
                        max_value=300.0,
                        step=1.0,
                        key="purga_pct",
                        on_change=marcar_purga_manual,
                        help=(
                            f"Sugerencia automática actual: {purga_sugerida:.0f}% "
                            "(5% un color / 10% multicolor). Puedes editarla."
                        )
                    )
                with consumo_col:
                    st.caption("Consumo de filamento")
                    st.markdown(
                        f"**{peso_modelo:.0f} g modelo + "
                        f"{purga_total:.0f} g purga = {consumo_total:.0f} g**"
                    )

            with col_total:
                st.caption("💰 Costo total")
                st.markdown(f"## {formatear_clp(costo_total)}")

            # El number_input puede haber cambiado en esta misma ejecución;
            # recalculamos con el valor definitivo.
            purga_pct = numero_seguro(st.session_state.get("purga_pct", purga_sugerida))
            purga_total = peso_modelo * purga_pct / 100
            consumo_total = peso_modelo + purga_total

            # Repartimos la purga proporcionalmente entre los colores elegidos.
            if not materiales_reales.empty:
                materiales_reales["Purga extra"] = 0.0
                if peso_modelo > 0:
                    materiales_reales["Purga extra"] = (
                        materiales_reales["Gramos modelo"] / peso_modelo * purga_total
                    )
                materiales_reales["Total a descontar"] = (
                    materiales_reales["Gramos modelo"]
                    + materiales_reales["Purga extra"]
                )

                materiales_reales.loc[materiales_reales["Material"] == GENERICO, "Total a descontar"] = 0.0

            necesidades = agrupar_necesidades_inventario(materiales_reales)
            faltantes = validar_stock(necesidades, inventario_actual)

            # ---------------------------------------------------------
            with st.expander("🎨 Usar un solo color para toda la impresión"):
                material_unico, color_unico = elegir_filamento(stock, f"unico_{version}")
                if st.button("Aplicar a todos", disabled=not color_unico):
                    nuevo_plan = materiales_reales.copy()
                    nuevo_plan["Material"] = material_unico
                    nuevo_plan["Color"] = color_unico
                    st.session_state["materiales_plan"] = nuevo_plan
                    st.session_state["materiales_editor_version"] = version + 1
                    st.rerun()

            # Revisión compacta de stock.
            # ---------------------------------------------------------
            if filas_sin_color:
                st.warning(
                    "⚠️ Selecciona un color disponible para todas las filas antes "
                    "de guardar la impresión."
                )

            if necesidades:
                resumen_stock = []
                for (material, color), necesario in necesidades.items():
                    disponible = stock_disponible(material, color, inventario_actual)
                    resumen_stock.append({
                        "Color": f"{color} ({material})",
                        "Necesario": necesario,
                        "Disponible": disponible,
                        "Quedaría": disponible - necesario
                    })

                with st.expander(
                    "📦 Revisar stock después de esta impresión",
                    expanded=bool(faltantes)
                ):
                    st.dataframe(
                        pd.DataFrame(resumen_stock),
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Necesario": st.column_config.NumberColumn(format="%.0f g"),
                            "Disponible": st.column_config.NumberColumn(format="%.0f g"),
                            "Quedaría": st.column_config.NumberColumn(format="%.0f g")
                        }
                    )

            if faltantes:
                for f in faltantes:
                    st.error(
                        f"⚠️ No alcanza {f['Color']} ({f['Material']}): "
                        f"necesitas {f['Necesario']:.0f} g y hay "
                        f"{f['Disponible']:.0f} g. Faltan {f['Faltan']:.0f} g."
                    )

            # El desglose queda disponible sin ocupar espacio permanentemente.
            with st.expander("💰 Ver desglose de costos"):
                d1, d2, d3, d4 = st.columns(4)
                with d1:
                    st.metric(
                        "🧵 Material del modelo",
                        formatear_clp(costo_material_modelo)
                    )
                with d2:
                    st.metric("⚡ Electricidad", formatear_clp(costo_electricidad))
                with d3:
                    st.metric("🖨️ Depreciación", formatear_clp(costo_depreciacion))
                with d4:
                    st.metric(
                        "🗑️ Costo de purga",
                        formatear_clp(costo_purga)
                    )

            ganancia = 0 if destino_actual == "Todos" else precio_venta_actual - costo_total
            if destino_actual == "Todos":
                st.caption(f"Costo compartido entre los cinco: {formatear_clp(costo_total / len(PERSONAS))} por persona (aprox.).")
            if not activo or destino_actual == "Venta":
                st.metric("📈 Ganancia estimada", formatear_clp(ganancia))

            st.divider()
            fecha_impresion = st.date_input(
                "Fecha", value=(fecha_bambu(trabajo.get("startTime")) or hoy_chile()) if trabajo else date.today(), format="DD/MM/YYYY"
            )

            if st.button(
                "💾 Guardar impresión",
                type="primary",
                disabled=(
                    bool(faltantes) or not destino_actual or (bool(trabajo) and tiempo_editado<=0)
                    or peso_modelo <= 0
                    or filas_sin_color > 0
                )
            ):
                # Revalidamos justo antes de guardar por si otra persona usó stock.
                inventario_ultimo = cargar_inventario()
                faltantes_ultimo = validar_stock(necesidades, inventario_ultimo)

                if faltantes_ultimo:
                    st.error(
                        "El stock cambió antes de guardar. Revisa nuevamente el inventario."
                    )
                else:
                    materiales_json = json.dumps(
                        materiales_reales.fillna("").to_dict(orient="records"),
                        ensure_ascii=False
                    )

                    try:
                        impresion_id = guardar_impresion(
                            fecha_impresion.isoformat(),
                            destino_actual,
                            st.session_state["link_calculado"],
                            resultado["modelo"],
                            resultado["perfil"],
                            tiempo_editado,
                            peso_modelo,
                            materiales_json,
                            costo_material,
                            costo_electricidad,
                            costo_depreciacion,
                            costo_total,
                            precio_venta_actual,
                            ganancia,
                            producto_activo=activo, unidades=unidades, necesidades=necesidades,
                            tarea_bambu=str(trabajo["id"]) if trabajo else None
                        )

                    except Exception as exc:
                        st.error(f"No se pudo confirmar la impresión. Revisa el pedido antes de reintentar. {exc}")
                        st.stop()
                    try:
                        if necesidades and not activo and not trabajo:
                            descontar_inventario(necesidades, impresion_id)
                    except Exception:
                        # Si falla el descuento, quitamos la impresión recién creada
                        # para no dejar un registro que no consumió inventario.
                        eliminar_impresion(impresion_id)
                        raise

                    st.session_state["mensaje"] = (
                        f"Impresión #{impresion_id} guardada para {destino_actual} "
                        + ("· stock actualizado ✅" if necesidades else "· sin descuento de stock ✅")
                    )

                    if trabajo:
                        st.session_state["volver_bambu"] = True
                    elif activo:
                        st.session_state.pop("producto_activo", None)
                        st.session_state["volver_a_pedidos"] = True
                    for clave in ["resultado", "materiales_plan"]:
                        st.session_state.pop(clave, None)
                    st.rerun()


# =========================================================
# INVENTARIO
# =========================================================

if pagina_activa == "🧵 Inventario":
    st.subheader("🧵 Inventario de filamento")
    st.caption(
        "Registra los rollos que compran. Las impresiones descuentan automáticamente "
        "el consumo real (modelo + purga) desde los lotes más antiguos."
    )

    inventario = inventario_referencia if inventario_referencia is not None else cargar_inventario()

    total_disponible = (
        inventario["gramos_disponibles"].fillna(0).sum()
        if not inventario.empty else 0
    )
    total_inicial = (
        inventario["gramos_iniciales"].fillna(0).sum()
        if not inventario.empty else 0
    )

    i1, i2, i3 = st.columns(3)
    with i1:
        st.metric("Stock disponible", f"{total_disponible / 1000:.2f} kg")
    with i2:
        st.metric("Equivalente", f"{total_disponible / 1000:.2f} rollos de 1 kg")
    with i3:
        consumido_hist = max(0.0, total_inicial - total_disponible)
        st.metric("Consumido / ajustado", f"{consumido_hist / 1000:.2f} kg")

    st.divider()
    st.write("### ➕ Agregar compra de filamento")

    c1, c2, c3 = st.columns(3)
    with c1:
        inv_material = st.selectbox("Material", MATERIALES_FILAMENTO, key="inv_material")
        inv_color = st.text_input(
            "Color", placeholder="Ej: Negro / Blanco / Burgundy", key="inv_color"
        )
    with c2:
        inv_rollos = st.number_input(
            "Cantidad de rollos", min_value=1, value=1, step=1, key="inv_rollos"
        )
        inv_gramos_rollo = st.number_input(
            "Gramos por rollo", min_value=1, value=1000, step=50, key="inv_gramos_rollo"
        )
    with c3:
        inv_marca = st.text_input("Marca (opcional)", key="inv_marca")
        inv_fecha = st.date_input(
            "Fecha de compra", value=date.today(), format="DD/MM/YYYY", key="inv_fecha"
        )

    inv_precio = st.number_input(
        "Precio total de la compra (opcional)", min_value=0, value=0, step=1000,
        key="inv_precio"
    )
    inv_nota = st.text_input("Nota (opcional)", key="inv_nota")

    total_compra_g = inv_rollos * inv_gramos_rollo
    st.info(
        f"Se agregarán **{inv_rollos} rollo(s)** = **{total_compra_g / 1000:.2f} kg** "
        f"de {inv_material} {inv_color.strip().upper() if inv_color.strip() else '—'}."
    )

    if st.button("📦 Agregar al inventario", type="primary"):
        if not inv_color.strip():
            st.error("Escribe el color del filamento.")
        else:
            agregar_filamento(
                inv_fecha.isoformat(), inv_material, inv_color, inv_rollos,
                inv_gramos_rollo, inv_precio, inv_marca, inv_nota
            )
            st.session_state["mensaje"] = (
                f"Agregados {inv_rollos} rollo(s) de {inv_material} "
                f"{inv_color.strip().upper()} al inventario ✅"
            )
            st.rerun()

    st.divider()
    st.write("### 📦 Stock actual")

    if inventario.empty:
        st.info("Todavía no hay rollos registrados.")
    else:
        stock = stock_por_color(inventario)
        tipos = sorted({m for m, c in stock})
        anchos = [1.4] + [1] * len(tipos)
        encabezados = st.columns(anchos)
        for columna, titulo in zip(encabezados, ["Color", *tipos]):
            columna.write(titulo)
        for color in sorted({c for m, c in stock}):
            columnas = st.columns(anchos)
            muestra = (f'<span style="display:inline-block;width:0.9em;height:0.9em;border:1px solid #999;'
                       f'border-radius:2px;background-color:{muestra_color(color)}"></span>')
            columnas[0].markdown(f"{muestra} {escape(color)}", unsafe_allow_html=True)
            for columna, material in zip(columnas[1:], tipos):
                cantidad = stock.get((material, color))
                if cantidad is None:
                    columna.write("—")
                    continue
                aviso = "⚠️ " if cantidad <= STOCK_BAJO_G else ""
                texto = f"{aviso}{cantidad:,.0f} g".replace(",", ".")
                if columna.button(texto, key=f"stock_{material}_{color}", help=f"Ver lotes de {material} {color}"):
                    st.session_state["filtro_lotes"] = (material, color)

        filtro = st.session_state.get("filtro_lotes")
        lotes = inventario
        if filtro and filtro in stock:
            material, color = filtro
            lotes = inventario[(inventario["material"] == material) & (inventario["color"] == color)]
            st.caption(f"{material} · {color} · {len(lotes)} lote(s)")
            if st.button("Ver todos los lotes"):
                st.session_state.pop("filtro_lotes", None)
                st.rerun()
        with st.expander("🔧 Ajustar stock de un lote", expanded=bool(filtro)):
            opciones_lotes = {}
            for _, lote in lotes.iterrows():
                etiqueta = (
                    f"Lote #{int(lote['id'])} | {lote['material']} {lote['color']} | "
                    f"{numero_seguro(lote['gramos_disponibles']):.0f} g disponibles"
                )
                opciones_lotes[etiqueta] = int(lote["id"])

            etiqueta_lote = st.selectbox("Lote", list(opciones_lotes.keys()))
            lote_id = opciones_lotes[etiqueta_lote]
            lote_sel = inventario[inventario["id"] == lote_id].iloc[0]
            nuevo_stock = st.number_input(
                "Stock real disponible (g)",
                min_value=0.0,
                value=numero_seguro(lote_sel["gramos_disponibles"]),
                step=1.0,
                key=f"ajuste_stock_{lote_id}"
            )
            motivo_ajuste = st.text_input(
                "Motivo", placeholder="Ej: pesamos el rollo / merma / corrección"
            )
            if st.button("Guardar ajuste de stock"):
                ajustar_stock_inventario(lote_id, nuevo_stock, motivo_ajuste)
                st.session_state["mensaje"] = "Stock ajustado ✅"
                st.rerun()

    st.divider()
    st.write("### 🧾 Movimientos recientes")
    movimientos = cargar_movimientos_inventario()
    if movimientos.empty:
        st.info("Todavía no hay movimientos de inventario.")
    else:
        tabla_mov = movimientos.copy()
        tabla_mov["fecha"] = tabla_mov["fecha"].dt.strftime("%d/%m/%Y %H:%M")
        tabla_mov = tabla_mov[
            ["fecha", "tipo", "material", "color", "cantidad_g", "impresion_id", "detalle"]
        ]
        tabla_mov.columns = [
            "Fecha", "Tipo", "Material", "Color", "Movimiento (g)", "Impresión", "Detalle"
        ]
        st.dataframe(
            tabla_mov,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Movimiento (g)": st.column_config.NumberColumn(format="%+.0f g")
            }
        )


# =========================================================
# RESUMEN
# =========================================================

if pagina_activa == "📊 Resumen":
    st.subheader("📊 Resumen")

    impresiones = cargar_impresiones()
    pagos = cargar_pagos()
    gastos = cargar_gastos()

    # -----------------------------------------------------
    # CAJA ACUMULADA
    # -----------------------------------------------------

    pedidos = pedidos_guardados(detalle=True)
    ingresos_ventas_totales = total_ventas_cobradas(impresiones) + anticipos_abiertos(pedidos) + sum(p["total"] for p in pedidos if p["fecha_pago"])

    saldo_caja = calcular_saldo_caja(impresiones, pagos, gastos, pedidos)

    efectos_gastos_total = efectos_gastos_por_persona(
        gastos
    )

    # Por cobrar y a favor de socios se calculan con todo el historial
    por_cobrar_total = 0
    a_favor_total = 0

    for persona in PERSONAS:
        consumo_personal = consumo_por_socio(impresiones, persona)

        pago_personal = (
            pagos[
                pagos["persona"] == persona
            ]["monto"].sum()
            if not pagos.empty
            else 0
        )

        cargo_gastos = efectos_gastos_total[
            persona
        ]["cargo"]

        adelanto_gastos = efectos_gastos_total[
            persona
        ]["adelanto"]

        saldo_persona = (
            consumo_personal
            + cargo_gastos
            + pagos.loc[pagos["destinatario"] == persona, "monto"].sum()
            - pago_personal
            - adelanto_gastos
        )

        if saldo_persona > 0:
            por_cobrar_total += saldo_persona
        elif saldo_persona < 0:
            a_favor_total += abs(saldo_persona)

    gastos_totales = (
        gastos["monto"].sum()
        if not gastos.empty
        else 0
    )

    st.write("### 💼 Caja común")

    caja1, caja2, caja3, caja4, caja5 = st.columns(5)

    with caja1:
        st.metric(
            "💰 Saldo en caja",
            formatear_clp(saldo_caja)
        )

    with caja2:
        st.metric(
            "💳 Por cobrar a socios",
            formatear_clp(por_cobrar_total)
        )

    with caja3:
        st.metric(
            "↩️ A favor de socios",
            formatear_clp(a_favor_total)
        )

    with caja4:
        st.metric(
            "🛍️ Ventas cobradas",
            formatear_clp(ingresos_ventas_totales)
        )

    with caja5:
        st.metric(
            "💸 Gastos acumulados",
            formatear_clp(gastos_totales)
        )

    st.caption(
        "Saldo en caja = pagos al fondo + ventas cobradas - gastos "
        "pagados directamente desde la caja común."
    )

    st.divider()

    # -----------------------------------------------------
    # FILTRO DE PERÍODO
    # -----------------------------------------------------

    periodo = st.selectbox(
        "Periodo",
        [
            "Todo",
            "Este mes",
            "Mes pasado",
            "Últimos 30 días",
            "Personalizado"
        ]
    )

    hoy = date.today()
    fecha_inicio = None
    fecha_fin = None

    if periodo == "Este mes":
        fecha_inicio = date(
            hoy.year,
            hoy.month,
            1
        )
        fecha_fin = hoy

    elif periodo == "Mes pasado":
        primer_dia_mes = date(
            hoy.year,
            hoy.month,
            1
        )
        ultimo_dia_anterior = (
            primer_dia_mes
            - timedelta(days=1)
        )
        fecha_inicio = date(
            ultimo_dia_anterior.year,
            ultimo_dia_anterior.month,
            1
        )
        fecha_fin = ultimo_dia_anterior

    elif periodo == "Últimos 30 días":
        fecha_inicio = hoy - timedelta(days=29)
        fecha_fin = hoy

    elif periodo == "Personalizado":
        f1, f2 = st.columns(2)

        with f1:
            fecha_inicio = st.date_input(
                "Desde",
                value=hoy.replace(day=1),
                format="DD/MM/YYYY"
            )

        with f2:
            fecha_fin = st.date_input(
                "Hasta",
                value=hoy,
                format="DD/MM/YYYY"
            )

    impresiones_periodo = impresiones.copy()
    pagos_periodo = pagos.copy()
    gastos_periodo = gastos.copy()

    if (
        fecha_inicio is not None
        and fecha_fin is not None
    ):
        if not impresiones_periodo.empty:
            impresiones_periodo = impresiones_periodo[
                (
                    impresiones_periodo["fecha"].dt.date
                    >= fecha_inicio
                )
                &
                (
                    impresiones_periodo["fecha"].dt.date
                    <= fecha_fin
                )
            ]

        if not pagos_periodo.empty:
            pagos_periodo = pagos_periodo[
                (
                    pagos_periodo["fecha"].dt.date
                    >= fecha_inicio
                )
                &
                (
                    pagos_periodo["fecha"].dt.date
                    <= fecha_fin
                )
            ]

        if not gastos_periodo.empty:
            gastos_periodo = gastos_periodo[
                (
                    gastos_periodo["fecha"].dt.date
                    >= fecha_inicio
                )
                &
                (
                    gastos_periodo["fecha"].dt.date
                    <= fecha_fin
                )
            ]

    ventas_periodo = ventas_por_pedido(impresiones, pedidos)
    if fecha_inicio and fecha_fin and not ventas_periodo.empty:
        ventas_periodo = ventas_periodo[ventas_periodo["fecha"].dt.date.between(fecha_inicio, fecha_fin)]

    st.write("### Desglose del período")
    st.caption("Las ventas se agrupan por fecha de impresión o pedido y estado de pago actual. "
               "Los anticipos abiertos se incluyen en la caja acumulada.")
    pagadas = ventas_periodo["pago_validado"].fillna(False).eq(True)
    cobradas = ventas_periodo.loc[pagadas]
    pendientes = ventas_periodo.loc[~pagadas]
    col_pagadas, col_pendientes, col_gastos = st.columns(3)
    for columna, titulo, grupo in [
        (col_pagadas, "Ventas pagadas", cobradas),
        (col_pendientes, "Ventas pendientes de pago", pendientes),
    ]:
        with columna.container(border=True):
            precios = pd.to_numeric(grupo["precio_venta"], errors="coerce")
            costos = pd.to_numeric(grupo["costo_total"], errors="coerce")
            st.metric(titulo, formatear_clp(precios.sum()))
            st.caption(f"{len(grupo)} registros · Costo de venta {formatear_clp(costos.sum())}")
            if precios.isna().any() or costos.isna().any():
                st.caption("Totales parciales por datos faltantes de precio o costo.")
            else:
                st.write(f"**Margen bruto** · {formatear_clp(precios.sum() - costos.sum())}")

    categorias = gastos_periodo["categoria"].fillna("Sin categoría").replace("", "Sin categoría")
    por_categoria = gastos_periodo.groupby(categorias)["monto"].sum().sort_values(ascending=False)
    with col_gastos.container(border=True):
        st.metric("Gastos e insumos", formatear_clp(gastos_periodo["monto"].sum()))
        st.write(f"**Filamento / insumos** · {formatear_clp(por_categoria.get('Filamento / insumos', 0))}")
        for categoria, monto in por_categoria.items():
            if categoria != "Filamento / insumos":
                st.write(f"{categoria} · {formatear_clp(monto)}")

    st.write("#### Costos de producción de todas las impresiones")
    st.caption("Incluye ventas, impresiones personales y trabajos para Todos, según la fecha de impresión.")
    componentes = {"Material consumido": "costo_material", "Electricidad": "costo_electricidad",
                   "Depreciación": "costo_depreciacion", "Costo registrado": "costo_total"}
    for columna, (nombre, campo) in zip(st.columns(4), componentes.items()):
        columna.metric(nombre, formatear_clp(pd.to_numeric(impresiones_periodo[campo], errors="coerce").sum()))
    costos_registrados = pd.to_numeric(impresiones_periodo["costo_total"], errors="coerce").fillna(0)
    destinos = impresiones_periodo["persona"]
    ventas_imp = destinos.eq("Venta").fillna(False)
    comunes_imp = destinos.eq("Todos").fillna(False)
    st.caption(f"Ventas · {formatear_clp(costos_registrados[ventas_imp].sum())}   |   "
               f"Personales · {formatear_clp(costos_registrados[~(ventas_imp | comunes_imp)].sum())}   |   "
               f"Todos · {formatear_clp(costos_registrados[comunes_imp].sum())}")
    st.divider()

    efectos_periodo = efectos_gastos_por_persona(
        gastos_periodo
    )

    resumen = []

    for persona in PERSONAS:
        consumido_periodo = consumo_por_socio(impresiones_periodo, persona)

        pagado_periodo = (
            pagos_periodo[
                pagos_periodo["persona"] == persona
            ]["monto"].sum()
            if not pagos_periodo.empty
            else 0
        )

        cargo_gasto_periodo = efectos_periodo[
            persona
        ]["cargo"]

        adelanto_periodo = efectos_periodo[
            persona
        ]["adelanto"]

        recibido_periodo = pagos_periodo.loc[pagos_periodo["destinatario"] == persona, "monto"].sum()
        movimiento_periodo = (
            consumido_periodo
            + cargo_gasto_periodo
            + recibido_periodo
            - pagado_periodo
            - adelanto_periodo
        )

        consumido_total = consumo_por_socio(impresiones, persona)

        pagado_total = (
            pagos[
                pagos["persona"] == persona
            ]["monto"].sum()
            if not pagos.empty
            else 0
        )

        cargo_gasto_total = efectos_gastos_total[
            persona
        ]["cargo"]

        adelanto_total = efectos_gastos_total[
            persona
        ]["adelanto"]

        saldo_acumulado = (
            consumido_total
            + cargo_gasto_total
            + pagos.loc[pagos["destinatario"] == persona, "monto"].sum()
            - pagado_total
            - adelanto_total
        )

        resumen.append({
            "Persona": persona,
            "Consumido periodo": consumido_periodo,
            "Gastos periodo": cargo_gasto_periodo,
            "Pagado periodo": pagado_periodo,
            "Recibido periodo": recibido_periodo,
            "Adelantos periodo": adelanto_periodo,
            "Movimiento periodo": movimiento_periodo,
            "Saldo acumulado": saldo_acumulado
        })

    df_resumen = pd.DataFrame(resumen)

    # -----------------------------------------------------
    # TARJETAS PERSONAS
    # -----------------------------------------------------

    st.write("### 👥 Cuenta de cada uno")
    st.caption(
        "El período muestra impresiones, gastos repartidos, "
        "pagos y adelantos. El consumo incluye un quinto de las impresiones para Todos. El saldo total considera todo el historial."
    )

    columnas = st.columns(len(PERSONAS))

    for i, persona in enumerate(PERSONAS):
        fila = df_resumen[
            df_resumen["Persona"] == persona
        ].iloc[0]

        saldo_acumulado = fila["Saldo acumulado"]

        with columnas[i]:
            st.write(f"### {persona}")

            st.metric(
                "Impresiones",
                formatear_clp(
                    fila["Consumido periodo"]
                )
            )

            st.metric(
                "Gastos comunes",
                formatear_clp(
                    fila["Gastos periodo"]
                )
            )

            st.metric(
                "Pagado / adelantado",
                formatear_clp(
                    fila["Pagado periodo"]
                    + fila["Adelantos periodo"]
                )
            )

            if fila["Recibido periodo"]:
                st.metric("Recibido de socios", formatear_clp(fila["Recibido periodo"]))

            if saldo_acumulado > 0:
                st.error(
                    "Saldo total: Debe "
                    + formatear_clp(
                        saldo_acumulado
                    )
                )

            elif saldo_acumulado < 0:
                st.success(
                    "Saldo total: A favor "
                    + formatear_clp(
                        abs(saldo_acumulado)
                    )
                )

            else:
                st.success(
                    "Saldo total: Al día ✅"
                )

    # -----------------------------------------------------
    # GRÁFICO SUPERPUESTO
    # -----------------------------------------------------

    st.write("### 📊 Costo vs pagos del período")
    st.caption(
        "Azul = cargos del período (impresiones, gastos y pagos recibidos de socios). "
        "Verde = pagos y adelantos."
    )

    base = df_resumen.copy()

    base["Cargo periodo"] = (
        base["Consumido periodo"]
        + base["Gastos periodo"]
        + base["Recibido periodo"]
    )

    base["Pago efectivo periodo"] = (
        base["Pagado periodo"]
        + base["Adelantos periodo"]
    )

    base["AlturaTexto"] = base[
        ["Cargo periodo", "Pago efectivo periodo"]
    ].max(axis=1)

    def texto_movimiento(fila):
        valor = (
            fila["Cargo periodo"]
            - fila["Pago efectivo periodo"]
        )

        if valor > 0:
            return "Debe " + formatear_clp(valor)

        if valor < 0:
            return "A favor " + formatear_clp(
                abs(valor)
            )

        return "Al día"

    base["Texto"] = base.apply(
        texto_movimiento,
        axis=1
    )

    barras_costo = (
        alt.Chart(base)
        .mark_bar(
            color=AZUL,
            size=68,
            opacity=0.80,
            cornerRadiusTopLeft=5,
            cornerRadiusTopRight=5
        )
        .encode(
            x=alt.X(
                "Persona:N",
                sort=PERSONAS,
                title=None,
                axis=alt.Axis(
                    labelColor="white",
                    titleColor="white",
                    labelAngle=0
                )
            ),
            y=alt.Y(
                "Cargo periodo:Q",
                title="Monto ($)",
                axis=alt.Axis(
                    labelColor="white",
                    titleColor="white",
                    gridColor="#374151"
                )
            ),
            tooltip=[
                "Persona:N",
                alt.Tooltip(
                    "Cargo periodo:Q",
                    title="Cargos",
                    format=",.0f"
                )
            ]
        )
    )

    barras_pago = (
        alt.Chart(base)
        .mark_bar(
            color=VERDE,
            size=42,
            opacity=0.95,
            cornerRadiusTopLeft=5,
            cornerRadiusTopRight=5
        )
        .encode(
            x=alt.X(
                "Persona:N",
                sort=PERSONAS
            ),
            y=alt.Y(
                "Pago efectivo periodo:Q"
            ),
            tooltip=[
                "Persona:N",
                alt.Tooltip(
                    "Pago efectivo periodo:Q",
                    title="Pagos + adelantos",
                    format=",.0f"
                )
            ]
        )
    )

    etiquetas = (
        alt.Chart(base)
        .mark_text(
            dy=-10,
            color="white",
            fontSize=13,
            fontWeight="bold"
        )
        .encode(
            x=alt.X(
                "Persona:N",
                sort=PERSONAS
            ),
            y=alt.Y(
                "AlturaTexto:Q"
            ),
            text="Texto:N"
        )
    )

    grafico = (
        barras_costo
        + barras_pago
        + etiquetas
    ).properties(
        height=360
    )

    st.altair_chart(
        grafico,
        use_container_width=True
    )

    # -----------------------------------------------------
    # VENTAS DEL PERÍODO
    # -----------------------------------------------------

    st.write("### 🛍️ Ventas")

    anticipos = [dict(Cliente=ped["cliente"], Producto=p["nombre"], Fecha=p["fecha_anticipo"],
                      Monto=p["anticipadas"] * p["precio_unitario"])
                 for ped in pedidos for p in ped["productos_pedido"] if p.get("anticipadas")
                 and (not fecha_inicio or not fecha_fin or fecha_inicio <= date.fromisoformat(p["fecha_anticipo"]) <= fecha_fin)]
    if anticipos:
        st.write("**Anticipos por imprimir · " + formatear_clp(sum(x["Monto"] for x in anticipos)) + "**")
        st.caption("Ya incluidos en caja. Se incorporan a las ventas al imprimir.")
        st.dataframe(pd.DataFrame(anticipos), hide_index=True)
    st.caption("Cada impresión aparece con su precio y estado de cobro. Los pedidos cobrados completos antes de este cambio conservan su registro original.")

    total_ventas = (
        ventas_periodo["precio_venta"].sum()
        if not ventas_periodo.empty
        else 0
    )

    costo_ventas = (
        ventas_periodo["costo_total"].sum()
        if not ventas_periodo.empty
        else 0
    )

    ganancia_ventas = (
        ventas_periodo["ganancia"].sum()
        if not ventas_periodo.empty
        else 0
    )

    cantidad_ventas = len(ventas_periodo)

    v1, v2, v3, v4 = st.columns(4)

    with v1:
        st.metric(
            "Ventas",
            cantidad_ventas
        )

    with v2:
        st.metric(
            "Monto vendido",
            formatear_clp(total_ventas)
        )

    with v3:
        st.metric(
            "Costo",
            formatear_clp(costo_ventas)
        )

    with v4:
        st.metric(
            "Ganancia",
            formatear_clp(ganancia_ventas)
        )

    st.write("#### Detalle de ventas")
    if ventas_periodo.empty:
        st.info("No hay ventas en el período seleccionado.")
    else:
        cobrado = total_ventas_cobradas(ventas_periodo)
        cobros, por_cobrar = st.columns(2)
        with cobros.container(border=True):
            st.metric("🟢 Cobrado de las ventas", formatear_clp(cobrado))
        with por_cobrar.container(border=True):
            st.metric("🟠 Pendiente de cobro", formatear_clp(total_ventas - cobrado))
        if total_ventas > 0 and 0 <= cobrado <= total_ventas:
            avance = float(cobrado / total_ventas)
            st.progress(avance, text=f"{avance:.1%} cobrado de {formatear_clp(total_ventas)} vendidos")
        filtro_cobro = st.segmented_control(
            "Estado de pago", ["Todos", "Pagado", "Pendiente de pago"],
            default="Todos", key="resumen_estado_venta"
        )
        detalle = ventas_periodo.sort_values(["fecha", "id"], ascending=False).copy()
        detalle["Pago"] = detalle["pago_validado"].eq(True).fillna(False).map(
            {True: "Pagado", False: "Pendiente de pago"}
        )
        if filtro_cobro in ("Pagado", "Pendiente de pago"):
            detalle = detalle.loc[detalle["Pago"].eq(filtro_cobro)]
        if detalle.empty:
            st.info("No hay ventas con ese estado en el período seleccionado.")
        st.dataframe(
            detalle[["id", "fecha", "modelo", "precio_venta", "costo_total", "ganancia", "Pago"]],
            column_config={
                "id": "ID",
                "fecha": st.column_config.DateColumn("Fecha", format="DD/MM/YYYY"),
                "modelo": "Modelo",
                "precio_venta": st.column_config.NumberColumn("Precio de venta", format="$ %d"),
                "costo_total": st.column_config.NumberColumn("Costo", format="$ %d"),
                "ganancia": st.column_config.NumberColumn("Ganancia", format="$ %d"),
            },
            hide_index=True,
            use_container_width=True,
        )


# =========================================================
# REGISTRAR PAGO
# =========================================================

if pagina_activa == "💳 Registrar pago":
    st.subheader("💳 Registrar pago / aporte")

    destino_pago = st.radio("¿A quién le pagaste?", [FONDO, "A un integrante"], horizontal=True)
    destinatario = FONDO
    if destino_pago == "A un integrante":
        st.write("**¿Quién recibió el pago?**")
        destinatario = st.session_state.get("receptor_elegido")
        for columna, persona in zip(st.columns(len(PERSONAS)), PERSONAS):
            with columna:
                st.button(
                    persona,
                    type="primary" if persona == destinatario else "secondary",
                    use_container_width=True,
                    key=f"receptor_pago_{persona}",
                    on_click=elegir_receptor_pago,
                    args=(persona,)
                )
    else:
        st.session_state.pop("receptor_elegido", None)

    if "personas_pago" not in st.session_state:
        st.session_state["personas_pago"] = ["Feña"]

    # Si acabamos de guardar pagos, limpiamos los montos ANTES de crear
    # los widgets. Streamlit no permite modificar el valor de un widget
    # después de que ese widget ya fue instanciado en la misma ejecución.
    if st.session_state.pop("reset_montos_pago", False):
        for persona in PERSONAS:
            st.session_state[f"monto_pago_{persona}"] = "$0"

    st.write("**¿Quiénes pagan o aportan?**")

    if destinatario in st.session_state["personas_pago"]:
        st.session_state["personas_pago"].remove(destinatario)

    botones_pago = st.columns(5)

    for columna, persona in zip(botones_pago, PERSONAS):
        with columna:
            seleccionado = persona in st.session_state["personas_pago"]

            st.button(
                persona,
                type="primary" if seleccionado else "secondary",
                use_container_width=True,
                key=f"pago_persona_{persona}",
                disabled=persona == destinatario,
                on_click=alternar_persona_pago,
                args=(persona,)
            )

    personas_pago = st.session_state["personas_pago"]

    if personas_pago:
        st.write("**Monto por persona**")
        columnas_montos = st.columns(len(personas_pago))
        montos_pago = {}

        for columna, persona in zip(columnas_montos, personas_pago):
            with columna:
                clave = f"monto_pago_{persona}"

                if clave not in st.session_state:
                    st.session_state[clave] = "$0"

                texto_monto = st.text_input(
                    persona,
                    key=clave,
                    on_change=formatear_campo_clp,
                    args=(clave,),
                    placeholder="$0"
                )

                montos_pago[persona] = parsear_clp(texto_monto)

        fecha_pago = st.date_input(
            "Fecha",
            value=date.today(),
            format="DD/MM/YYYY",
            key="fecha_pago"
        )

        nota_pago = st.text_input(
            "Nota",
            placeholder="Ej: aporte al fondo común / transferencia septiembre"
        )

        if st.button(
            "Registrar pagos / aportes",
            disabled=destinatario is None,
            type="primary"
        ):
            montos_validos = {
                persona: monto
                for persona, monto in montos_pago.items()
                if monto > 0
            }

            if not montos_validos:
                st.error("Ingresa al menos un monto mayor a $0.")

            else:
                guardar_pagos(fecha_pago.isoformat(), montos_validos, destinatario, nota_pago)

                total = sum(montos_validos.values())
                nombres = ", ".join(montos_validos.keys())

                st.session_state["mensaje"] = (
                    f"Pagos a {destinatario} registrados por {formatear_clp(total)} "
                    f"({nombres}) ✅"
                )

                # La limpieza se hace en la próxima ejecución, antes de
                # volver a crear los campos de monto.
                st.session_state["reset_montos_pago"] = True

                st.rerun()

    else:
        st.info("Selecciona al menos una persona.")


# =========================================================
# FONDO COMÚN
# =========================================================

if pagina_activa == "💰 Fondo común":
    st.subheader("💰 Fondo común")

    impresiones_fondo = cargar_impresiones()
    pagos_fondo = cargar_pagos()
    gastos_fondo = cargar_gastos()
    saldo_fondo_actual = calcular_saldo_caja(
        impresiones_fondo, pagos_fondo, gastos_fondo
    )

    st.metric(
        "💰 Saldo disponible en fondo común",
        formatear_clp(saldo_fondo_actual)
    )

    st.caption(
        "Registra compras, mantenciones, repuestos u otros gastos. "
        "Si el fondo común no alcanza, la app no permitirá cargar el gasto "
        "a la caja: tendrás que repartirlo o registrar aportes primero."
    )

    g1, g2 = st.columns(2)

    with g1:
        concepto_gasto = st.text_input(
            "Concepto",
            placeholder="Ej: Mantención impresora"
        )

        categoria_gasto = st.selectbox(
            "Categoría",
            CATEGORIAS_GASTO
        )

    with g2:
        monto_gasto = st.number_input(
            "Monto ($)",
            min_value=0,
            value=0,
            step=1000
        )

        fecha_gasto = st.date_input(
            "Fecha",
            value=date.today(),
            format="DD/MM/YYYY",
            key="fecha_gasto"
        )

    st.write("**¿Quién pagó?**")

    pagado_por = st.radio(
        "Quién pagó",
        ["Caja común"] + PERSONAS,
        horizontal=True,
        label_visibility="collapsed"
    )

    fondo_insuficiente = (
        pagado_por == "Caja común"
        and monto_gasto > saldo_fondo_actual
    )

    if fondo_insuficiente:
        st.warning(
            "⚠️ No hay saldo suficiente en el fondo común para pagar este gasto. "
            "Debes dividirlo entre todos (o entre las personas que corresponda) "
            "y/o registrar aportes al fondo primero."
        )

    tipo_reparto = st.selectbox(
        "¿Cómo se reparte?",
        TIPOS_REPARTO
    )

    personas_gasto = []

    if tipo_reparto == "Dividir entre los 5":
        personas_gasto = PERSONAS.copy()

        st.info(
            "Se dividirá en partes iguales entre "
            "Mauri, Fabi, Beto, Pame y Feña."
        )

    elif tipo_reparto == "Personas específicas":
        personas_gasto = st.multiselect(
            "¿Entre quiénes?",
            PERSONAS
        )

    elif tipo_reparto == "Una persona":
        persona_unica = st.selectbox(
            "¿A quién corresponde?",
            PERSONAS
        )
        personas_gasto = [persona_unica]

    elif tipo_reparto == "Fondo común":
        st.info(
            "Este gasto no genera deuda individual. "
            "Si lo pagó una persona, quedará como un adelanto "
            "a favor de esa persona."
        )

    if personas_gasto and monto_gasto > 0:
        parte = monto_gasto / len(personas_gasto)

        st.caption(
            "Parte por persona: "
            + formatear_clp(parte)
        )

    nota_gasto = st.text_input(
        "Nota",
        placeholder="Opcional"
    )

    if st.button(
        "💾 Guardar gasto",
        type="primary"
    ):
        if not concepto_gasto.strip():
            st.error(
                "Escribe un concepto para el gasto."
            )

        elif monto_gasto <= 0:
            st.error(
                "El monto debe ser mayor a $0."
            )

        elif fondo_insuficiente:
            st.error(
                "No puedes cargar este gasto al fondo común porque no alcanza. "
                "Debes dividirlo entre todos (o entre quienes corresponda) "
                "o registrar aportes antes."
            )

        elif (
            tipo_reparto == "Personas específicas"
            and not personas_gasto
        ):
            st.error(
                "Selecciona al menos una persona."
            )

        else:
            guardar_gasto(
                fecha_gasto.isoformat(),
                concepto_gasto.strip(),
                categoria_gasto,
                monto_gasto,
                pagado_por,
                tipo_reparto,
                personas_gasto,
                nota_gasto
            )

            st.session_state["mensaje"] = (
                f"Gasto '{concepto_gasto}' guardado ✅"
            )

            st.rerun()


# =========================================================
# HISTORIAL
# =========================================================

if pagina_activa == "📋 Historial":
    st.subheader("📋 Historial")

    impresiones = cargar_impresiones()
    pagos = cargar_pagos()
    gastos = cargar_gastos()

    excel_bytes, excel_error = crear_excel_historial(
        impresiones, pagos, gastos
    )

    if excel_bytes is not None:
        st.download_button(
            "⬇️ Descargar historial en Excel",
            data=excel_bytes,
            file_name=f"historial_impresiones3d_{date.today().strftime('%Y-%m-%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    elif excel_error:
        st.info(excel_error)

    HISTORIALES = [
        "🖨️ Impresiones",
        "💳 Pagos",
        "💸 Gastos"
    ]

    historial_activo = st.segmented_control(
        "Tipo de historial",
        HISTORIALES,
        default=HISTORIALES[0],
        key="historial_activo",
        label_visibility="collapsed"
    )

    if historial_activo is None:
        historial_activo = HISTORIALES[0]

    tablas = dict(zip(HISTORIALES, (impresiones, pagos, gastos)))
    extras = {"🖨️ Impresiones": ["Todos", "Venta"], "💳 Pagos": [FONDO], "💸 Gastos": ["Caja común"]}
    filtro_persona, filtro_desde, filtro_hasta = st.columns(3)
    persona_filtro = filtro_persona.selectbox(
        "Persona", [None, *PERSONAS, *extras[historial_activo]],
        format_func=lambda valor: valor or "Sin filtro", key=f"persona_filtro_{historial_activo}",
    )
    desde = filtro_desde.date_input("Desde", value=None, format="DD/MM/YYYY", key="historial_desde")
    hasta = filtro_hasta.date_input("Hasta", value=None, format="DD/MM/YYYY", key="historial_hasta")
    if desde and hasta and desde > hasta:
        st.info("Elige una fecha final igual o posterior a la inicial.")
        st.stop()
    visibles = filtrar_historial(tablas[historial_activo], historial_activo, persona_filtro, desde, hasta)
    if historial_activo == "🖨️ Impresiones":
        cobro, orden = st.columns(2)
        estado_cobro = cobro.selectbox("Estado de pago", ["Todos", "Pendiente de pago", "Pagado"],
                                       key="historial_estado_cobro")
        orden_imp = orden.selectbox("Ordenar por", ["Por fecha", "ID ascendente", "ID descendente"],
                                    key="historial_orden_imp")
        visibles = filtrar_cobros_historial(visibles, estado_cobro, orden_imp)
    if visibles.empty and not tablas[historial_activo].empty:
        st.info("No hay registros que coincidan con estos filtros.")
        st.stop()

    # -----------------------------------------------------
    # HISTORIAL IMPRESIONES
    # -----------------------------------------------------

    if historial_activo == "🖨️ Impresiones":
        if visibles.empty:
            st.info(
                "Todavía no hay impresiones guardadas."
            )

        else:
            tabla_impresiones = visibles[
                [
                    "id",
                    "fecha",
                    "persona",
                    "modelo",
                    "horas",
                    "gramos",
                    "costo_total",
                    "precio_venta",
                    "ganancia"
                ]
            ].copy()

            tabla_impresiones["fecha"] = (
                tabla_impresiones["fecha"]
                .dt.strftime("%d/%m/%Y")
            )

            tabla_impresiones["horas"] = (
                tabla_impresiones["horas"]
                .apply(formatear_duracion)
            )

            tabla_impresiones["costo_total"] = (
                tabla_impresiones["costo_total"]
                .apply(formatear_clp)
            )

            tabla_impresiones["precio_venta"] = (
                tabla_impresiones["precio_venta"]
                .apply(formatear_clp)
            )

            tabla_impresiones["ganancia"] = (
                tabla_impresiones["ganancia"]
                .apply(formatear_clp)
            )

            tabla_impresiones["pago"] = visibles["estado_pago"]
            vinculadas = visibles["producto_pedido_id"].notna()
            tabla_impresiones.columns = [
                "ID",
                "Fecha",
                "Persona",
                "Modelo",
                "Duración",
                "Gramos",
                "Costo",
                "Precio venta",
                "Ganancia",
                "Pago"
            ]

            anchos = [0.65, 0.45, 1, 0.85, 2.7, 1.55, 0.65, 0.95, 1, 1, 1.4]
            with st.container(border=True):
                encabezados = st.columns(anchos, gap="small")
                for columna, nombre in zip(encabezados[1:], tabla_impresiones.columns):
                    columna.markdown(f"**{nombre}**")

                for indice, fila in tabla_impresiones.iterrows():
                    celdas = st.columns(anchos, gap="small", vertical_alignment="center")
                    if celdas[0].button(
                        "✏️", key=f"abrir_impresion_{int(fila['ID'])}",
                        help=f"Editar impresión #{fila['ID']} · {fila['Modelo']}",
                    ):
                        st.session_state.pop("confirmar_eliminar_imp_id", None)
                        editar_impresion_desde_fila(visibles.loc[indice])
                    for celda, valor in zip(celdas[1:-1], fila.iloc[:-1]):
                        celda.text(str(valor))

                    pago = celdas[-1]
                    if fila["Pago"] == "—" or fila["Pago"].startswith("Pedido ·"):
                        pago.text(fila["Pago"])
                        continue

                    id_venta = int(fila["ID"])
                    precio = visibles.at[indice, "precio_venta"]
                    pagado = fila["Pago"] == "Validado"
                    if pago.button(
                        "✓ Pagado · Desmarcar" if pagado else "Validar pago",
                        key=f"pago_venta_{id_venta}_{precio}_{pagado}",
                        disabled=bool(vinculadas.loc[indice]) and not precio and not pagado,
                        help=f"{'Desmarcar' if pagado else 'Confirmar'} el cobro de {fila['Precio venta']} por {fila['Modelo']}",
                        use_container_width=True,
                    ):
                        try:
                            actualizado = cambiar_pago_venta(id_venta, precio, pagado, vinculada=bool(vinculadas.loc[indice]))
                        except Exception:
                            st.error("No se pudo confirmar el pago. Actualiza el historial antes de reintentar.")
                        else:
                            if actualizado:
                                estado = "desmarcado" if pagado else "validado"
                                st.session_state["mensaje"] = f"Pago de {fila['Precio venta']} {estado}."
                            else:
                                st.session_state["mensaje"] = "La venta ya cambió. Revisa su estado en el historial."
                            st.rerun()

    # -----------------------------------------------------
    # HISTORIAL PAGOS
    # -----------------------------------------------------

    if historial_activo == "💳 Pagos":
        if visibles.empty:
            st.info(
                "Todavía no hay pagos registrados."
            )

        else:
            tabla_pagos = visibles[
                [
                    "id",
                    "fecha",
                    "persona",
                    "destinatario",
                    "monto",
                    "nota"
                ]
            ].copy()

            tabla_pagos["fecha"] = (
                tabla_pagos["fecha"]
                .dt.strftime("%d/%m/%Y")
            )

            tabla_pagos["monto"] = (
                tabla_pagos["monto"]
                .apply(formatear_clp)
            )

            tabla_pagos.columns = [
                "ID",
                "Fecha",
                "Pagó",
                "Recibió",
                "Monto",
                "Nota"
            ]

            filas_editables(tabla_pagos, visibles, "pago", editar_pago_desde_fila)

    # -----------------------------------------------------
    # HISTORIAL GASTOS
    # -----------------------------------------------------

    if historial_activo == "💸 Gastos":
        if visibles.empty:
            st.info(
                "Todavía no hay gastos registrados."
            )

        else:
            tabla_gastos = visibles[
                [
                    "id",
                    "fecha",
                    "concepto",
                    "categoria",
                    "monto",
                    "pagado_por",
                    "tipo_reparto",
                    "nota"
                ]
            ].copy()

            tabla_gastos["fecha"] = (
                tabla_gastos["fecha"]
                .dt.strftime("%d/%m/%Y")
            )

            tabla_gastos["monto"] = (
                tabla_gastos["monto"]
                .apply(formatear_clp)
            )

            tabla_gastos.columns = [
                "ID",
                "Fecha",
                "Concepto",
                "Categoría",
                "Monto",
                "Pagado por",
                "Reparto",
                "Nota"
            ]

            filas_editables(tabla_gastos, visibles, "gasto", editar_gasto_desde_fila)

