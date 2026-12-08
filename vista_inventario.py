from datetime import date

import streamlit as st

from constantes import MATERIALES_FILAMENTO, STOCK_BAJO_G
from interfaz import ayuda_ui, detalle_ui, indicador_ui
from inventario import (
    agregar_filamento,
    ajustar_stock_inventario,
    cargar_inventario,
    cargar_movimientos_inventario,
)
from utilidades import gramos_ui, muestra_color, numero_seguro, stock_por_color


@st.dialog("🔧 Ajustar stock")
def editar_stock_directo(lotes, material, color, clave):
    st.subheader(f"{material} · {color}")
    saldos = {int(r["id"]): numero_seguro(r["gramos_disponibles"]) for _, r in lotes.iterrows()}
    lote = next(iter(saldos))
    if len(saldos) > 1:
        st.caption(
            f"Total disponible entre los {len(saldos)} lotes · {gramos_ui(sum(saldos.values()))} g"
        )
        lote = st.selectbox(
            "Lote que quieres ajustar",
            list(saldos),
            format_func=lambda n: f"Lote #{n} · {gramos_ui(saldos[n])} g",
            key=f"lote_directo_{clave}",
        )
    with st.form(f"stock_directo_{clave}_{lote}"):
        gramos = st.number_input(
            "Stock real del lote (g)", min_value=0.0, value=float(saldos[lote]), step=1.0, format="%.2f"
        )
        motivo = st.text_input("Motivo", placeholder="Ej. pesamos el rollo / merma")
        a, b = st.columns(2)
        guardar = a.form_submit_button("Guardar", type="primary")
        cancelar = b.form_submit_button("Cancelar")
    if cancelar:
        st.rerun()
    elif guardar:
        ajustar_stock_inventario(lote, gramos, motivo)
        st.session_state["mensaje"] = f"Stock actualizado · {material} {color} · lote #{lote} ✅"
        st.rerun()


def mostrar_inventario(inventario_referencia):
    st.subheader("🧵 Inventario de filamento")
    ayuda_ui(
        "Registra los rollos que compran. Las impresiones descuentan automáticamente "
        "el consumo real (modelo + purga) desde los lotes más antiguos."
    )

    inventario = inventario_referencia if inventario_referencia is not None else cargar_inventario()

    total_disponible = inventario["gramos_disponibles"].fillna(0).sum() if not inventario.empty else 0
    total_inicial = inventario["gramos_iniciales"].fillna(0).sum() if not inventario.empty else 0

    i1, i3 = st.columns(2)
    with i1:
        if indicador_ui(st, "Stock disponible", gramos_ui(total_disponible) + " g", "stock"):
            detalle_ui("Lotes disponibles", inventario.loc[inventario["gramos_disponibles"] > 0])
    with i3:
        consumido_hist = max(0.0, total_inicial - total_disponible)
        if indicador_ui(st, "Consumido / ajustado", gramos_ui(consumido_hist) + " g", "usado"):
            detalle_ui(
                "Consumo y ajustes",
                inventario.assign(
                    consumo_g=inventario["gramos_iniciales"] - inventario["gramos_disponibles"]
                ),
            )

    st.divider()
    st.write("### ➕ Agregar compra de filamento")

    c1, c2, c3 = st.columns(3)
    with c1:
        inv_material = st.selectbox("Material", MATERIALES_FILAMENTO, key="inv_material")
        inv_color = st.text_input("Color", placeholder="Ej: Negro / Blanco / Burgundy", key="inv_color")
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
        "Precio total de la compra (opcional)", min_value=0, value=0, step=1000, key="inv_precio"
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
                inv_fecha.isoformat(),
                inv_material,
                inv_color,
                inv_rollos,
                inv_gramos_rollo,
                inv_precio,
                inv_marca,
                inv_nota,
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
            muestra = (
                f'<span style="display:inline-block;width:0.9em;height:0.9em;border:1px solid #999;'
                f'border-radius:2px;background-color:{muestra_color(color)}"></span>'
            )
            with columnas[0].container(horizontal=True, vertical_alignment="center", gap="xxsmall"):
                st.markdown(muestra, unsafe_allow_html=True, width="content")
                if st.button(
                    color, type="tertiary", key=f"lotes_{color}", help="Ver lotes de este color"
                ):
                    detalle_ui(color, inventario.loc[inventario["color"] == color])
            for columna, material in zip(columnas[1:], tipos):
                cantidad = stock.get((material, color))
                if cantidad is None:
                    columna.write("—")
                    continue
                aviso = "⚠️ " if cantidad <= STOCK_BAJO_G else ""
                texto = f"{aviso}{gramos_ui(cantidad)} g"
                if columna.button(
                    texto, key=f"stock_{material}_{color}", help=f"Editar stock de {material} {color}"
                ):
                    from uuid import uuid4

                    lotes = inventario[
                        (inventario["material"] == material) & (inventario["color"] == color)
                    ]
                    editar_stock_directo(lotes, material, color, uuid4().hex)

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
            "Fecha",
            "Tipo",
            "Material",
            "Color",
            "Movimiento (g)",
            "Impresión",
            "Detalle",
        ]
        tabla_mov["Movimiento (g)"] = tabla_mov["Movimiento (g)"].map(gramos_ui)
        st.dataframe(
            tabla_mov,
            use_container_width=True,
            hide_index=True,
        )
