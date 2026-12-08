from datetime import date

import streamlit as st
from constantes import FONDO, PERSONAS
from controles import alternar_persona_pago, elegir_receptor_pago
from registros import guardar_pagos
from utilidades import formatear_campo_clp, formatear_clp, parsear_clp


def mostrar_pago():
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
                    args=(persona,),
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
                args=(persona,),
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
                    persona, key=clave, on_change=formatear_campo_clp, args=(clave,), placeholder="$0"
                )

                montos_pago[persona] = parsear_clp(texto_monto)

        fecha_pago = st.date_input("Fecha", value=date.today(), format="DD/MM/YYYY", key="fecha_pago")

        nota_pago = st.text_input(
            "Nota", placeholder="Ej: aporte al fondo común / transferencia septiembre"
        )

        if st.button("Registrar pagos / aportes", disabled=destinatario is None, type="primary"):
            montos_validos = {persona: monto for persona, monto in montos_pago.items() if monto > 0}

            if not montos_validos:
                st.error("Ingresa al menos un monto mayor a $0.")

            else:
                guardar_pagos(fecha_pago.isoformat(), montos_validos, destinatario, nota_pago)

                total = sum(montos_validos.values())
                nombres = ", ".join(montos_validos.keys())

                st.session_state["mensaje"] = (
                    f"Pagos a {destinatario} registrados por {formatear_clp(total)} ({nombres}) ✅"
                )

                # La limpieza se hace en la próxima ejecución, antes de
                # volver a crear los campos de monto.
                st.session_state["reset_montos_pago"] = True

                st.rerun()

    else:
        st.info("Selecciona al menos una persona.")
