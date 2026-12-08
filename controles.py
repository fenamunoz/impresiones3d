import pandas as pd
import streamlit as st


def filas_editables(tabla, registros, tipo, editar):
    anchos = [0.55] + [1.8 if c in ("Concepto", "Nota") else 1 for c in tabla.columns]
    with st.container(border=True):
        for columna, titulo in zip(st.columns(anchos)[1:], tabla.columns):
            columna.write(titulo)
        for indice, fila in tabla.iterrows():
            celdas = st.columns(anchos, vertical_alignment="center")
            registro = registros.loc[indice]
            identificador = int(registro["id"])
            if celdas[0].button(
                "✏️", key=f"abrir_{tipo}_{identificador}", help=f"Editar {tipo} #{identificador}"
            ):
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
