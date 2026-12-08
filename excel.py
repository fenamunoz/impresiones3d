from io import BytesIO

import pandas as pd
import streamlit as st
from utilidades import formatear_duracion


def excel_de_sesion(impresiones, pagos, gastos):
    """Conserva solo la última exportación de esta sesión, incluidos los datos anidados."""
    from hashlib import sha256
    from pickle import dumps

    firma = sha256(dumps((impresiones, pagos, gastos), protocol=5)).digest()
    anterior = st.session_state.get("_excel_historial")
    if anterior is not None and anterior[0] == firma:
        return anterior[1], None
    archivo, error = crear_excel_historial(impresiones, pagos, gastos)
    if archivo is not None:
        st.session_state["_excel_historial"] = (firma, archivo)
    return archivo, error


def crear_excel_historial(impresiones_df, pagos_df, gastos_df):
    salida = BytesIO()

    try:
        with pd.ExcelWriter(salida, engine="xlsxwriter") as writer:
            hojas = {
                "Impresiones": impresiones_df.copy(),
                "Pagos": pagos_df.copy(),
                "Gastos": gastos_df.copy(),
            }

            for nombre, df in hojas.items():
                if not df.empty and "fecha" in df.columns:
                    df["fecha"] = df["fecha"].dt.strftime("%d/%m/%Y")

                if nombre == "Impresiones" and not df.empty and "horas" in df.columns:
                    df["Duración"] = df["horas"].apply(formatear_duracion)
                    df = df.drop(columns=["horas"])

                df.to_excel(writer, sheet_name=nombre, index=False)

                worksheet = writer.sheets[nombre]
                worksheet.freeze_panes(1, 0)
                worksheet.autofilter(0, 0, max(len(df), 1), max(len(df.columns) - 1, 0))

                for i, columna in enumerate(df.columns):
                    largo = max(
                        len(str(columna)) + 2,
                        min(35, max([len(str(v)) for v in df[columna].head(200)] + [0]) + 2),
                    )
                    worksheet.set_column(i, i, largo)

        salida.seek(0)
        return salida.getvalue(), None

    except ModuleNotFoundError:
        return None, (
            "Para descargar Excel instala XlsxWriter una sola vez con: python -m pip install XlsxWriter"
        )
