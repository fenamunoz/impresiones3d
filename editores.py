import json

import pandas as pd
import streamlit as st
from conexion import db_pedidos
from constantes import CATEGORIAS_GASTO, DESTINOS, FONDO, PERSONAS, TIPOS_REPARTO
from cuentas import calcular_saldo_caja
from impresiones import actualizar_impresion, eliminar_impresion
from inventario import devolver_stock_impresion
from registros import actualizar_gasto, actualizar_pago, eliminar_gasto, eliminar_pago
from utilidades import (
    GENERICO,
    formatear_clp,
    numero_seguro,
    parsear_clp,
    separar_duracion,
)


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
                st.caption(
                    f"Genérico · {fila.get('Color', '')} · {gramos:g} g de modelo · sin descuento de stock"
                )
    e1, e2 = st.columns(2)

    with e1:
        editar_fecha = st.date_input(
            "Fecha",
            value=registro["fecha"].date(),
            format="DD/MM/YYYY",
            key=f"editar_imp_fecha_{id_impresion}",
        )

        editar_persona = st.selectbox(
            "Persona",
            DESTINOS,
            index=DESTINOS.index(registro["persona"]),
            disabled=vinculada,
            key=f"editar_imp_persona_{id_impresion}",
        )

        editar_modelo = st.text_input(
            "Modelo", value=str(registro["modelo"]), key=f"editar_imp_modelo_{id_impresion}"
        )

        horas_actuales, minutos_actuales = separar_duracion(registro["horas"])

        editar_tiempo_horas_col, editar_tiempo_minutos_col = st.columns(2)

        with editar_tiempo_horas_col:
            editar_horas_enteras = st.number_input(
                "Horas",
                min_value=0,
                value=horas_actuales,
                step=1,
                key=f"editar_imp_horas_{id_impresion}",
            )

        with editar_tiempo_minutos_col:
            editar_minutos = st.number_input(
                "Minutos",
                min_value=0,
                max_value=59,
                value=minutos_actuales,
                step=1,
                key=f"editar_imp_minutos_{id_impresion}",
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
            key=f"editar_imp_gramos_{id_impresion}",
        )
        st.caption(
            "El consumo de material y la purga quedan amarrados al inventario "
            "y no se editan desde el historial."
        )

        editar_costo_texto = st.text_input(
            "Costo total ($)",
            value=formatear_clp(registro["costo_total"]),
            key=f"editar_imp_costo_{id_impresion}",
        )
        editar_costo = parsear_clp(editar_costo_texto)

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
            st.caption(
                f"Costo compartido: {formatear_clp(editar_costo / len(PERSONAS))} por persona (aprox.)."
            )
        else:
            editar_precio_venta_texto = st.text_input(
                "Precio venta ($)",
                value=formatear_clp(registro["precio_venta"]),
                key=f"editar_imp_venta_{id_impresion}",
                disabled=vinculada and bool(registro["pago_validado"]),
                help="Si acordaron otro precio final, ingrésalo aquí, guarda y valida el pago en la fila de la venta.",
            )
            editar_precio_venta = parsear_clp(editar_precio_venta_texto)
            editar_ganancia = editar_precio_venta - editar_costo
        st.metric("Ganancia (precio de venta menos costo)", formatear_clp(editar_ganancia))

    guardar_col, eliminar_col = st.columns(2)

    with guardar_col:
        if st.button("💾 Guardar cambios", type="primary", use_container_width=True):
            actualizar_impresion(
                id_impresion,
                editar_fecha.isoformat(),
                editar_persona,
                editar_modelo,
                editar_horas,
                editar_gramos,
                editar_costo,
                editar_precio_venta,
                editar_ganancia,
            )

            st.session_state["mensaje"] = "Impresión actualizada ✅"

            st.rerun()

    with eliminar_col:
        if st.button(
            "🗑️ Eliminar impresión", use_container_width=True, key=f"pedir_eliminar_imp_{id_impresion}"
        ):
            st.session_state["confirmar_eliminar_imp_id"] = id_impresion

        if st.session_state.get("confirmar_eliminar_imp_id") == id_impresion:
            st.warning("¿Seguro que quieres eliminar esta impresión? Esta acción no se puede deshacer.")

            confirmar_col, cancelar_col = st.columns(2)

            with confirmar_col:
                if st.button(
                    "Sí, eliminar",
                    type="primary",
                    use_container_width=True,
                    key=f"confirmar_eliminar_imp_{id_impresion}",
                ):
                    if vinculada:
                        try:
                            db_pedidos().rpc(
                                "quitar_impresion_pedido", {"p_impresion": id_impresion}
                            ).execute()
                        except Exception as exc:
                            st.error(f"No se pudo quitar la impresión. {exc}")
                            return
                    else:
                        devolver_stock_impresion(id_impresion)
                        eliminar_impresion(id_impresion)
                    st.session_state.pop("confirmar_eliminar_imp_id", None)
                    st.session_state["mensaje"] = (
                        "Impresión eliminada y filamento devuelto al inventario 🗑️🧵"
                    )
                    st.rerun()

            with cancelar_col:
                if st.button(
                    "Cancelar", use_container_width=True, key=f"cancelar_eliminar_imp_{id_impresion}"
                ):
                    st.session_state.pop("confirmar_eliminar_imp_id", None)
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
            key=f"editar_pago_fecha_{id_pago}",
        )

        editar_persona_pago = st.selectbox(
            "Persona",
            PERSONAS,
            index=PERSONAS.index(registro_pago["persona"]),
            key=f"editar_pago_persona_{id_pago}",
        )

        destinos = [FONDO, *PERSONAS]
        editar_destinatario = st.selectbox(
            "Recibió",
            destinos,
            index=destinos.index(registro_pago["destinatario"]),
            key=f"editar_destinatario_{id_pago}",
        )

    with p2:
        editar_monto_pago_texto = st.text_input(
            "Monto ($)", value=formatear_clp(registro_pago["monto"]), key=f"editar_pago_monto_{id_pago}"
        )
        editar_monto_pago = parsear_clp(editar_monto_pago_texto)

        nota_actual = "" if pd.isna(registro_pago["nota"]) else str(registro_pago["nota"])

        editar_nota_pago = st.text_input("Nota", value=nota_actual, key=f"editar_pago_nota_{id_pago}")

    pago_guardar_col, pago_eliminar_col = st.columns(2)

    with pago_guardar_col:
        if st.button(
            "💾 Guardar cambios del pago",
            disabled=editar_destinatario == editar_persona_pago or editar_monto_pago <= 0,
            type="primary",
            use_container_width=True,
        ):
            actualizar_pago(
                id_pago,
                editar_fecha_pago.isoformat(),
                editar_persona_pago,
                editar_monto_pago,
                editar_nota_pago,
                editar_destinatario,
            )

            st.session_state["mensaje"] = "Pago actualizado ✅"

            st.rerun()

    with pago_eliminar_col:
        if st.button("🗑️ Eliminar pago", use_container_width=True, key=f"pedir_eliminar_pago_{id_pago}"):
            st.session_state["confirmar_eliminar_pago_id"] = id_pago

        if st.session_state.get("confirmar_eliminar_pago_id") == id_pago:
            st.warning("¿Seguro que quieres eliminar este pago? Esta acción no se puede deshacer.")

            confirmar_pago_col, cancelar_pago_col = st.columns(2)

            with confirmar_pago_col:
                if st.button(
                    "Sí, eliminar",
                    type="primary",
                    use_container_width=True,
                    key=f"confirmar_eliminar_pago_{id_pago}",
                ):
                    eliminar_pago(id_pago)
                    st.session_state.pop("confirmar_eliminar_pago_id", None)
                    st.session_state["mensaje"] = "Pago eliminado 🗑️"
                    st.rerun()

            with cancelar_pago_col:
                if st.button(
                    "Cancelar", use_container_width=True, key=f"cancelar_eliminar_pago_{id_pago}"
                ):
                    st.session_state.pop("confirmar_eliminar_pago_id", None)
                    st.rerun()
    if st.button("Cerrar sin guardar"):
        st.rerun()


@st.dialog("✏️ Editar gasto", width="large")
def editar_gasto_desde_fila(registro_gasto):
    id_gasto = int(registro_gasto["id"])
    st.caption(f"Gasto #{id_gasto}")
    try:
        personas_actuales = json.loads(registro_gasto["personas"] or "[]")
    except Exception:
        personas_actuales = []

    eg1, eg2 = st.columns(2)

    with eg1:
        editar_fecha_gasto = st.date_input(
            "Fecha",
            value=registro_gasto["fecha"].date(),
            format="DD/MM/YYYY",
            key=f"editar_gasto_fecha_{id_gasto}",
        )

        editar_concepto_gasto = st.text_input(
            "Concepto", value=str(registro_gasto["concepto"]), key=f"editar_gasto_concepto_{id_gasto}"
        )

        editar_categoria_gasto = st.selectbox(
            "Categoría",
            CATEGORIAS_GASTO,
            index=(
                CATEGORIAS_GASTO.index(registro_gasto["categoria"])
                if registro_gasto["categoria"] in CATEGORIAS_GASTO
                else 0
            ),
            key=f"editar_gasto_categoria_{id_gasto}",
        )

        editar_monto_gasto = st.number_input(
            "Monto ($)",
            min_value=0.0,
            value=numero_seguro(registro_gasto["monto"]),
            step=1000.0,
            key=f"editar_gasto_monto_{id_gasto}",
        )

    with eg2:
        opciones_pagador = ["Caja común"] + PERSONAS

        editar_pagado_por = st.selectbox(
            "Pagado por",
            opciones_pagador,
            index=(
                opciones_pagador.index(registro_gasto["pagado_por"])
                if registro_gasto["pagado_por"] in opciones_pagador
                else 0
            ),
            key=f"editar_gasto_pagador_{id_gasto}",
        )

        editar_tipo_reparto = st.selectbox(
            "Reparto",
            TIPOS_REPARTO,
            index=(
                TIPOS_REPARTO.index(registro_gasto["tipo_reparto"])
                if registro_gasto["tipo_reparto"] in TIPOS_REPARTO
                else 0
            ),
            key=f"editar_gasto_reparto_{id_gasto}",
        )

        if editar_tipo_reparto == "Fondo común":
            editar_personas_gasto = []

        elif editar_tipo_reparto == "Dividir entre los 5":
            editar_personas_gasto = PERSONAS.copy()

        elif editar_tipo_reparto == "Personas específicas":
            editar_personas_gasto = st.multiselect(
                "Personas",
                PERSONAS,
                default=[p for p in personas_actuales if p in PERSONAS],
                key=f"editar_gasto_personas_{id_gasto}",
            )

        else:
            default_unica = (
                personas_actuales[0]
                if personas_actuales and personas_actuales[0] in PERSONAS
                else PERSONAS[0]
            )

            persona_unica_editar = st.selectbox(
                "Persona",
                PERSONAS,
                index=PERSONAS.index(default_unica),
                key=f"editar_gasto_persona_unica_{id_gasto}",
            )

            editar_personas_gasto = [persona_unica_editar]

        editar_nota_gasto = st.text_input(
            "Nota",
            value=("" if pd.isna(registro_gasto["nota"]) else str(registro_gasto["nota"])),
            key=f"editar_gasto_nota_{id_gasto}",
        )

    gasto_guardar_col, gasto_eliminar_col = st.columns(2)

    with gasto_guardar_col:
        if st.button("💾 Guardar cambios del gasto", type="primary", use_container_width=True):
            saldo_disponible_edicion = calcular_saldo_caja()

            if registro_gasto["pagado_por"] == "Caja común":
                saldo_disponible_edicion += numero_seguro(registro_gasto["monto"])

            if editar_pagado_por == "Caja común" and editar_monto_gasto > saldo_disponible_edicion:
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
                    editar_nota_gasto,
                )

                st.session_state["mensaje"] = "Gasto actualizado ✅"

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
