from datetime import date

import pandas as pd
import streamlit as st

from constantes import CATEGORIAS_GASTO, FONDO, PERSONAS, TIPOS_REPARTO
from cuentas import calcular_saldo_caja
from interfaz import ayuda_ui, detalle_ui, indicador_ui
from registros import cargar_gastos, cargar_impresiones, cargar_pagos, guardar_gasto
from utilidades import formatear_clp


def mostrar_fondo():
    st.subheader("💰 Fondo común")

    impresiones_fondo = cargar_impresiones()
    pagos_fondo = cargar_pagos()
    gastos_fondo = cargar_gastos()
    saldo_fondo_actual = calcular_saldo_caja(impresiones_fondo, pagos_fondo, gastos_fondo)

    if indicador_ui(
        st, "Saldo disponible en fondo común", formatear_clp(saldo_fondo_actual), "saldo_fondo"
    ):
        aportes = pagos_fondo.loc[pagos_fondo["destinatario"] == FONDO, "monto"].sum()
        gastos = gastos_fondo.loc[gastos_fondo["pagado_por"] == "Caja común", "monto"].sum()
        detalle_ui(
            "Fondo común",
            pd.DataFrame(
                {
                    "Concepto": ["Aportes", "Ventas y anticipos", "Gastos de caja"],
                    "Monto": [aportes, saldo_fondo_actual + gastos - aportes, -gastos],
                }
            ),
        )

    ayuda_ui(
        "Registra compras, mantenciones, repuestos u otros gastos. "
        "Si el fondo común no alcanza, la app no permitirá cargar el gasto "
        "a la caja: tendrás que repartirlo o registrar aportes primero."
    )

    g1, g2 = st.columns(2)

    with g1:
        concepto_gasto = st.text_input("Concepto", placeholder="Ej: Mantención impresora")

        categoria_gasto = st.selectbox("Categoría", CATEGORIAS_GASTO)

    with g2:
        monto_gasto = st.number_input("Monto ($)", min_value=0, value=0, step=1000)

        fecha_gasto = st.date_input("Fecha", value=date.today(), format="DD/MM/YYYY", key="fecha_gasto")

    st.write("**¿Quién pagó?**")

    pagado_por = st.radio(
        "Quién pagó", ["Caja común"] + PERSONAS, horizontal=True, label_visibility="collapsed"
    )

    fondo_insuficiente = pagado_por == "Caja común" and monto_gasto > saldo_fondo_actual

    if fondo_insuficiente:
        st.warning(
            "⚠️ No hay saldo suficiente en el fondo común para pagar este gasto. "
            "Debes dividirlo entre todos (o entre las personas que corresponda) "
            "y/o registrar aportes al fondo primero."
        )

    tipo_reparto = st.selectbox("¿Cómo se reparte?", TIPOS_REPARTO)

    personas_gasto = []

    if tipo_reparto == "Dividir entre los 5":
        personas_gasto = PERSONAS.copy()

        st.info("Se dividirá en partes iguales entre Mauri, Fabi, Beto, Pame y Feña.")

    elif tipo_reparto == "Personas específicas":
        personas_gasto = st.multiselect("¿Entre quiénes?", PERSONAS)

    elif tipo_reparto == "Una persona":
        persona_unica = st.selectbox("¿A quién corresponde?", PERSONAS)
        personas_gasto = [persona_unica]

    elif tipo_reparto == "Fondo común":
        st.info(
            "Este gasto no genera deuda individual. "
            "Si lo pagó una persona, quedará como un adelanto "
            "a favor de esa persona."
        )

    if personas_gasto and monto_gasto > 0:
        parte = monto_gasto / len(personas_gasto)

        st.caption("Parte por persona: " + formatear_clp(parte))

    nota_gasto = st.text_input("Nota", placeholder="Opcional")

    if st.button("💾 Guardar gasto", type="primary"):
        if not concepto_gasto.strip():
            st.error("Escribe un concepto para el gasto.")

        elif monto_gasto <= 0:
            st.error("El monto debe ser mayor a $0.")

        elif fondo_insuficiente:
            st.error(
                "No puedes cargar este gasto al fondo común porque no alcanza. "
                "Debes dividirlo entre todos (o entre quienes corresponda) "
                "o registrar aportes antes."
            )

        elif tipo_reparto == "Personas específicas" and not personas_gasto:
            st.error("Selecciona al menos una persona.")

        else:
            guardar_gasto(
                fecha_gasto.isoformat(),
                concepto_gasto.strip(),
                categoria_gasto,
                monto_gasto,
                pagado_por,
                tipo_reparto,
                personas_gasto,
                nota_gasto,
            )

            st.session_state["mensaje"] = f"Gasto '{concepto_gasto}' guardado ✅"

            st.rerun()
