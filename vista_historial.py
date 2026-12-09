from datetime import date
from html import escape

import streamlit as st

from constantes import FONDO, PERSONAS
from controles import filas_editables
from cuentas import filtrar_cobros_historial, filtrar_historial
from editores import (
    editar_gasto_desde_fila,
    editar_impresion_desde_fila,
    editar_pago_desde_fila,
)
from excel import excel_de_sesion
from impresiones import cambiar_pago_venta
from interfaz import coincide_ui, ver_persona_ui, ver_cliente_ui
from pedidos import pedidos_guardados
from registros import cargar_gastos, cargar_impresiones, cargar_pagos
from utilidades import formatear_clp, formatear_duracion, gramos_ui


def mostrar_historial():
    st.subheader("📋 Historial")
    st.caption("Acceso a pedidos · H2")

    impresiones = cargar_impresiones()
    pagos = cargar_pagos()
    gastos = cargar_gastos()

    excel_bytes, excel_error = excel_de_sesion(impresiones, pagos, gastos)

    if excel_bytes is not None:
        st.download_button(
            "⬇️ Descargar historial en Excel",
            data=excel_bytes,
            file_name=f"historial_impresiones3d_{date.today().strftime('%Y-%m-%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    elif excel_error:
        st.info(excel_error)

    HISTORIALES = ["🖨️ Impresiones", "💳 Pagos", "💸 Gastos"]

    historial_activo = st.segmented_control(
        "Tipo de historial",
        HISTORIALES,
        default=None if "historial_activo" in st.session_state else HISTORIALES[0],
        key="historial_activo",
        label_visibility="collapsed",
    )

    if historial_activo is None:
        historial_activo = HISTORIALES[0]

    por_producto = {}
    if historial_activo == HISTORIALES[0] and not impresiones.empty and impresiones["producto_pedido_id"].notna().any():
        por_producto = {
            prod["id"]: (ped["id"], ped.get("cliente") or ped["destino"])
            for ped in pedidos_guardados(detalle=True)
            for prod in ped["productos_pedido"]
        }
    destacada = st.session_state.get("impresion_destacada")
    if historial_activo != HISTORIALES[0]:
        st.session_state.pop("impresion_destacada", None)
        destacada = None
    if destacada is not None:
        st.write(f"**Impresión #{destacada} · Desde Resumen**")
        st.button(
            "Ver todo el historial", on_click=st.session_state.pop, args=("impresion_destacada", None)
        )
        visibles = impresiones.loc[impresiones["id"].eq(destacada)].copy()
        visibles = filtrar_cobros_historial(visibles, "Todos", "Por fecha")
        if visibles.empty:
            st.warning("Esta impresión ya no está disponible.")
            return
    else:
        tablas = dict(zip(HISTORIALES, (impresiones, pagos, gastos)))
        extras = {"🖨️ Impresiones": ["Todos", "Venta"], "💳 Pagos": [FONDO], "💸 Gastos": ["Caja común"]}
        consulta = st.text_input(
            "Buscar", placeholder="ID, modelo, cliente o persona", key="buscar_ui_hist"
        )
        with st.expander("Filtros", icon=":material/filter_alt:"):
            filtro_persona, filtro_desde, filtro_hasta = st.columns(3)
            persona_filtro = filtro_persona.selectbox(
                "Persona",
                [None, *PERSONAS, *extras[historial_activo]],
                format_func=lambda valor: valor or "Sin filtro",
                key=f"persona_filtro_{historial_activo}",
            )
            desde = filtro_desde.date_input(
                "Desde", value=None, format="DD/MM/YYYY", key="historial_desde"
            )
            hasta = filtro_hasta.date_input(
                "Hasta", value=None, format="DD/MM/YYYY", key="historial_hasta"
            )
            if desde and hasta and desde > hasta:
                st.info("Elige una fecha final igual o posterior a la inicial.")
                st.stop()
            visibles = filtrar_historial(
                tablas[historial_activo], historial_activo, persona_filtro, desde, hasta
            )
            if historial_activo == "🖨️ Impresiones":
                cobro, orden = st.columns(2)
                estado_cobro = cobro.selectbox(
                    "Estado de pago",
                    ["Todos", "Pendiente de pago", "Pagado"],
                    key="historial_estado_cobro",
                )
                orden_imp = orden.selectbox(
                    "Ordenar por",
                    ["Por fecha", "ID ascendente", "ID descendente"],
                    key="historial_orden_imp",
                )
                visibles = filtrar_cobros_historial(visibles, estado_cobro, orden_imp)
        if consulta.strip() and not visibles.empty:
            clientes = {k: v[1] for k, v in por_producto.items()}
            visibles = visibles.loc[
                visibles.apply(
                    lambda r: coincide_ui(
                        consulta,
                        [r["id"]],
                        [
                            str(r.get(k, ""))
                            for k in ("modelo", "persona", "destinatario", "pagado_por", "concepto")
                        ]
                        + [clientes.get(r.get("producto_pedido_id"), "")],
                    ),
                    axis=1,
                )
            ]
        if visibles.empty and not tablas[historial_activo].empty:
            st.info("No hay registros que coincidan con estos filtros.")
            st.stop()

    # -----------------------------------------------------
    # HISTORIAL IMPRESIONES
    # -----------------------------------------------------

    if historial_activo == "🖨️ Impresiones":
        from ventas_ui import revisar_ventas
        revisar_ventas(impresiones)
        if visibles.empty:
            st.info("Todavía no hay impresiones guardadas.")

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
                    "ganancia",
                ]
            ].copy()

            tabla_impresiones["fecha"] = tabla_impresiones["fecha"].dt.strftime("%d/%m/%Y")

            tabla_impresiones["horas"] = tabla_impresiones["horas"].apply(formatear_duracion)

            tabla_impresiones["costo_total"] = tabla_impresiones["costo_total"].apply(formatear_clp)

            tabla_impresiones["precio_venta"] = tabla_impresiones["precio_venta"].apply(formatear_clp)

            tabla_impresiones["ganancia"] = tabla_impresiones["ganancia"].apply(formatear_clp)

            tabla_impresiones["gramos"] = tabla_impresiones["gramos"].map(gramos_ui)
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
                "Pago",
            ]

            tabla_impresiones.insert(1, "Pedido", "")
            anchos = [0.58, 0.53, 0.85, 1.1, 0.87, 2.45, 1.18, 0.8, 0.9, 1.1, 1, 0.85]
            with st.container(border=True):
                encabezados = st.columns(anchos, gap="small")
                for columna, nombre in zip(encabezados[1:], tabla_impresiones.columns):
                    columna.markdown(f"**{nombre}**")

                for indice, fila in tabla_impresiones.iterrows():
                    celdas = st.columns(anchos, gap="small", vertical_alignment="center")
                    if celdas[0].button(
                        "✏️",
                        type="tertiary",
                        key=f"abrir_impresion_{int(fila['ID'])}",
                        help=f"Editar impresión #{fila['ID']} · {fila['Modelo']}",
                    ):
                        st.session_state.pop("confirmar_eliminar_imp_id", None)
                        editar_impresion_desde_fila(visibles.loc[indice])
                    enlace = str(visibles.loc[indice].get("link", "")).strip()
                    for pos, (celda, valor) in enumerate(zip(celdas[1:-1], fila.iloc[:-1]), 1):
                        if pos == 2:
                            destino = por_producto.get(visibles.at[indice, "producto_pedido_id"])
                            if destino:
                                numero, cliente = destino
                                celda.button(
                                    f":blue[**#{numero}**]", type="tertiary",
                                    key=f"ir_pedido_hist_{int(fila['ID'])}",
                                    help=f"Abrir pedido #{numero} · {cliente}",
                                    on_click=ver_cliente_ui, args=(cliente, numero),
                                )
                            else:
                                celda.caption("—")
                        elif pos == 4 and valor in PERSONAS + ["Todos", "Venta"]:
                            celda.button(
                                str(valor),
                                type="tertiary",
                                key=f"persona_hist_{fila['ID']}",
                                on_click=ver_persona_ui,
                                args=(valor,),
                            )
                        elif pos == 5 and enlace.lower().startswith(("https://", "http://")):
                            celda.markdown(
                                f'<a href="{escape(enlace, quote=True)}" target="_blank" '
                                'rel="noopener noreferrer" title="Abrir modelo en otra pestaña" '
                                'style="color:#65b5ff !important; text-decoration:underline">'
                                f"{escape(str(valor))}</a>",
                                unsafe_allow_html=True,
                            )
                        else:
                            celda.text(str(valor))

                    pago = celdas[-1]
                    if fila["Pago"] == "—" or fila["Pago"].startswith("Pedido ·"):
                        pago.text(fila["Pago"])
                        continue

                    id_venta = int(fila["ID"])
                    precio = visibles.at[indice, "precio_venta"]
                    pagado = fila["Pago"] == "Validado"
                    if pago.button(
                        ":green[**✓**]" if pagado else ":orange[**○**]",
                        type="tertiary",
                        key=f"pago_venta_{id_venta}_{precio}_{pagado}",
                        disabled=bool(vinculadas.loc[indice]) and not precio and not pagado,
                        help=f"{'Desmarcar' if pagado else 'Confirmar'} el cobro de {fila['Precio venta']} por {fila['Modelo']}",
                        use_container_width=True,
                    ):
                        try:
                            actualizado = cambiar_pago_venta(
                                id_venta, precio, pagado, vinculada=bool(vinculadas.loc[indice])
                            )
                        except Exception:
                            st.error(
                                "No se pudo confirmar el pago. Actualiza el historial antes de reintentar."
                            )
                        else:
                            if actualizado:
                                estado = "desmarcado" if pagado else "validado"
                                st.session_state["mensaje"] = f"Pago de {fila['Precio venta']} {estado}."
                            else:
                                st.session_state["mensaje"] = (
                                    "La venta ya cambió. Revisa su estado en el historial."
                                )
                            st.rerun()

    # -----------------------------------------------------
    # HISTORIAL PAGOS
    # -----------------------------------------------------

    if historial_activo == "💳 Pagos":
        if visibles.empty:
            st.info("Todavía no hay pagos registrados.")

        else:
            tabla_pagos = visibles[["id", "fecha", "persona", "destinatario", "monto", "nota"]].copy()

            tabla_pagos["fecha"] = tabla_pagos["fecha"].dt.strftime("%d/%m/%Y")

            tabla_pagos["monto"] = tabla_pagos["monto"].apply(formatear_clp)

            tabla_pagos.columns = ["ID", "Fecha", "Pagó", "Recibió", "Monto", "Nota"]

            filas_editables(tabla_pagos, visibles, "pago", editar_pago_desde_fila)

    # -----------------------------------------------------
    # HISTORIAL GASTOS
    # -----------------------------------------------------

    if historial_activo == "💸 Gastos":
        if visibles.empty:
            st.info("Todavía no hay gastos registrados.")

        else:
            tabla_gastos = visibles[
                ["id", "fecha", "concepto", "categoria", "monto", "pagado_por", "tipo_reparto", "nota"]
            ].copy()

            tabla_gastos["fecha"] = tabla_gastos["fecha"].dt.strftime("%d/%m/%Y")

            tabla_gastos["monto"] = tabla_gastos["monto"].apply(formatear_clp)

            tabla_gastos.columns = [
                "ID",
                "Fecha",
                "Concepto",
                "Categoría",
                "Monto",
                "Pagado por",
                "Reparto",
                "Nota",
            ]

            filas_editables(tabla_gastos, visibles, "gasto", editar_gasto_desde_fila)
