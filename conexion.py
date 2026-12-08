import base64
import json

import pandas as pd
import streamlit as st
from supabase import Client, create_client


@st.cache_resource
def conectar_db() -> Client:
    """Crea y reutiliza la conexión a Supabase usando Secrets de Streamlit."""
    try:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]
    except Exception as exc:
        raise RuntimeError("Faltan SUPABASE_URL y/o SUPABASE_KEY en los Secrets de Streamlit.") from exc

    return create_client(url, key)


def _a_float(valor):
    """Convierte valores de pandas/numpy a float nativo para enviarlos a Supabase."""
    if valor is None or pd.isna(valor):
        return 0.0
    return float(valor)


def _a_int(valor):
    """Convierte ids de pandas/numpy a int nativo."""
    return int(valor)


CONFIG_DEFAULT = {
    "precio_filamento_kg": 20000,
    "precio_impresora": 1000000,
    "vida_util_horas": 5000,
    "consumo_impresora_w": 150,
    "precio_kwh": 250,
}


def leer_supabase(consulta, en_operacion=False):
    import logging
    import time

    import httpx
    from postgrest.exceptions import APIError

    for intento, espera in enumerate((1, 2, 4, None), 1):
        try:
            return consulta.execute()
        except (
            httpx.TimeoutException,
            httpx.NetworkError,
            httpx.RemoteProtocolError,
            APIError,
        ) as error:
            codigo = str(getattr(error, "code", "red"))
            if isinstance(error, APIError) and codigo not in {
                "408",
                "429",
                "500",
                "502",
                "503",
                "504",
                "520",
                "522",
                "524",
                "PGRST000",
                "PGRST001",
                "PGRST002",
                "PGRST003",
            }:
                raise
            logging.getLogger(__name__).warning(
                "Lectura Supabase fallida, intento %d/4 (%s)", intento, codigo
            )
            if espera is None:
                if en_operacion:
                    raise
                st.warning(
                    "No pudimos cargar los datos después de 4 intentos. "
                    "Espera unos segundos y vuelve a cargar la página. "
                    "Si estabas guardando algo, revisa el historial antes de repetirlo."
                )
                st.stop()
                raise
            time.sleep(espera)


def cargar_configuracion():
    config = CONFIG_DEFAULT.copy()

    respuesta = leer_supabase(conectar_db().table("configuracion").select("clave,valor"))

    for fila in respuesta.data or []:
        config[fila["clave"]] = fila["valor"]

    return config


def guardar_configuracion(config):
    filas = [{"clave": clave, "valor": float(valor)} for clave, valor in config.items()]

    (conectar_db().table("configuracion").upsert(filas, on_conflict="clave").execute())


@st.cache_resource
def db_pedidos():
    clave = st.secrets.get("SUPABASE_SERVICE_ROLE_KEY") or st.secrets["SUPABASE_KEY"]
    publica = clave.startswith("sb_publishable_")
    if clave.count(".") == 2:
        try:
            contenido = clave.split(".")[1]
            publica = (
                json.loads(base64.urlsafe_b64decode(contenido + "=" * (-len(contenido) % 4))).get("role")
                == "anon"
            )
        except (ValueError, UnicodeError):
            pass
    if publica:
        st.error(
            "Para consultar los pedidos, agrega SUPABASE_SERVICE_ROLE_KEY en los Secrets de Streamlit."
        )
        st.stop()
    return create_client(st.secrets["SUPABASE_URL"], clave)
