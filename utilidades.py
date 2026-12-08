import re

import pandas as pd
import streamlit as st

from interfaz import detalle_ui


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
    horas, minutos = separar_duracion(horas_decimal)
    return " ".join(
        x for x in (f"{horas} h" if horas else "", f"{minutos} min" if minutos or not horas else "") if x
    )


def gramos_ui(valor):
    if pd.isna(valor) or str(valor).strip() == "":
        return "—"
    try:
        return f"{float(valor):.6f}".rstrip("0").rstrip(".").replace(".", ",")
    except (TypeError, ValueError):
        return "—"


def formatear_campo_clp(clave):
    """Formatea un text_input monetario al perder foco / presionar Enter."""
    valor = parsear_clp(st.session_state.get(clave, "0"))
    st.session_state[clave] = formatear_clp(valor)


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
    "BEIGE": (220, 205, 170),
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
        distancia = (r - rgb[0]) ** 2 + (g - rgb[1]) ** 2 + (b - rgb[2]) ** 2

        if mejor_distancia is None or distancia < mejor_distancia:
            mejor_distancia = distancia
            mejor_nombre = nombre

    return mejor_nombre


GENERICO = "GENÉRICO"


def muestra_color(nombre):
    tonos = {
        **PALETA,
        "ROSA": PALETA["ROSADO"],
        "NARANJA": PALETA["NARANJO"],
        "PLATEADO": (192, 192, 192),
        "DORADO": (212, 175, 55),
        "TURQUESA": (64, 224, 208),
        "FUCSIA": (255, 0, 160),
    }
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


def elegir_filamento(stock, clave, material="", color="", inventario_actual=None):
    tipos = ["PLA", *sorted({familia_filamento(m) for m, _ in stock} - {"PLA", GENERICO}), GENERICO]
    inicial = familia_filamento(material)
    tipo = st.selectbox(
        "Material",
        tipos,
        index=tipos.index(inicial) if inicial in tipos else 0,
        format_func=lambda t: "PLA / PLA+" if t == "PLA" else t,
        key=f"{clave}_tipo",
    )
    otro = "Escribir otro color…"
    if tipo == GENERICO:
        colores = sorted(set(PALETA) | {c for _, c in stock} | ({color} if color else set()))
        opciones = [(GENERICO, c) for c in colores] + [(GENERICO, otro)]
    else:
        opciones = sorted(
            ((m, c) for (m, c), g in stock.items() if familia_filamento(m) == tipo and g > 0),
            key=lambda opcion: (opcion[1], opcion[0]),
        )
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
                with st.container(horizontal=True, vertical_alignment="center", gap="xxsmall"):
                    st.markdown(
                        f'<span style="display:inline-block;width:14px;height:14px;border:1px solid #999;border-radius:2px;background:{swatch}"></span>',
                        unsafe_allow_html=True,
                        width="content",
                    )
                    if tipo == GENERICO:
                        st.text(c)
                    elif st.button(
                        c,
                        type="tertiary",
                        key=f"color_lote_{seleccion}_{m}_{c}",
                        help="Ver lotes en inventario",
                    ):
                        inv = inventario_actual
                        detalle_ui(f"{m} · {c}", inv.loc[(inv["color"] == c) & (inv["material"] == m)])
                etiqueta = "Elegir" if tipo == GENERICO else f"{m} · {gramos_ui(stock[opcion])} g"
            st.button(
                ("✓ " if actual == opcion else "") + etiqueta,
                key=f"{seleccion}_{m}_{c}",
                type="primary" if actual == opcion else "secondary",
                help=c,
                on_click=marcar_filamento,
                args=(seleccion, opcion),
            )
    if actual not in opciones:
        return tipo, ""
    m, c = actual
    if c == otro:
        c = st.text_input("Nombre del color", key=f"{clave}_nuevo").strip().upper()
    return m, c
