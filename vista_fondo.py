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
    with st.expander("Transferencias Itaú · Prueba de lectura"):
        _prueba_itau()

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


def _texto_itau(msg):
    from html.parser import HTMLParser
    class Visible(HTMLParser):
        def __init__(self):
            super().__init__()
            self.partes = []
            self.oculto = 0
        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "head"):
                self.oculto += 1
        def handle_endtag(self, tag):
            if tag in ("script", "style", "head"):
                self.oculto = max(0, self.oculto - 1)
        def handle_data(self, data):
            if not self.oculto:
                self.partes.append(data)
    for tipo in ("plain", "html"):
        parte = msg.get_body(preferencelist=(tipo,))
        if parte is None:
            continue
        try:
            texto = parte.get_content()
            if tipo == "html":
                lector = Visible()
                lector.feed(texto)
                texto = " ".join(lector.partes)
            datos = _extraer_itau(texto)
            if datos:
                return datos
        except (ValueError, UnicodeError, LookupError, TypeError):
            continue
    return None


def _extraer_itau(texto):
    import re
    import unicodedata
    from datetime import datetime
    t = "".join(c for c in unicodedata.normalize("NFD", texto.casefold())
                if not unicodedata.combining(c))
    t = " ".join(t.split())
    if t.count("datos de la cuenta de origen") != 1:
        return None
    inicio, resto = t.split("datos de la cuenta de origen")
    origen, sep, destino = resto.partition("datos de la cuenta de destino")
    if not sep or "nombre" not in origen or "cuenta de destino" not in destino:
        return None
    ids = re.findall(r"numero de transaccion\s*:?\s*([0-9]{4,24})\b", inicio)
    fechas = re.findall(r"(\d{2}/\d{2}/\d{4})\s*[-–]?\s*(\d{2}:\d{2}:\d{2})", inicio)
    montos = re.findall(r"\bmonto\s*:?\s*\$\s*([0-9][0-9.]*)(?![\d.,])", destino)
    if not len(ids) == len(fechas) == len(montos) == 1:
        return None
    if not re.fullmatch(r"(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)", montos[0]):
        return None
    valor = int(montos[0].replace(".", ""))
    fecha = datetime.strptime(" ".join(fechas[0]), "%d/%m/%Y %H:%M:%S")
    return (ids[0], fecha, valor) if valor > 0 else None


def _leer_itau(correo, clave):
    import imaplib
    import ssl
    from email import policy
    from email.parser import BytesParser
    from datetime import datetime, timedelta, timezone
    desde = datetime.now(timezone.utc) - timedelta(days=30)
    mes = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[desde.month-1]
    fecha = f"{desde.day:02d}-{mes}-{desde.year}"
    encontrados = {}
    dudosos = set()
    with imaplib.IMAP4_SSL("imap.gmail.com", 993, ssl_context=ssl.create_default_context(), timeout=12) as buzon:
        buzon.login(correo, clave)
        if buzon.select("INBOX", readonly=True)[0] != "OK":
            raise RuntimeError()
        estado, lista = buzon.uid("search", None, "SINCE", fecha, "OR", "TEXT",
                                   '"transferencias@itau.cl"', "SUBJECT", '"PRUEBA ITAU 3D"')
        if estado != "OK":
            raise RuntimeError()
        ids = lista[0].split()[-20:]
        omitidos = 0
        for uid in reversed(ids):
            estado, partes = buzon.uid("fetch", uid, "(BODY.PEEK[]<0.524289>)")
            raw = next((x[1] for x in partes if isinstance(x, tuple)), None) if estado == "OK" else None
            if not raw or len(raw) > 524288:
                omitidos += 1
                continue
            try:
                msg = BytesParser(policy=policy.default).parsebytes(raw)
                datos = _texto_itau(msg)
                prueba = "PRUEBA ITAU 3D" in str(msg.get("Subject", "")).upper()
            except Exception:
                datos = None
            if not datos:
                omitidos += 1
                continue
            numero, cuando, monto = datos
            llave = (prueba, numero)
            if llave in encontrados and encontrados[llave] != (cuando, monto):
                dudosos.add(llave)
            encontrados[llave] = (cuando, monto)
    return [(k[0], *v) for k, v in encontrados.items() if k not in dudosos], omitidos + len(dudosos), len(ids)


def _prueba_itau():
    import hmac
    import imaplib
    st.caption("Solo lectura · Hasta 20 correos coincidentes de los últimos 30 días en Recibidos. No registra pagos ni guarda correos.")
    cfg = st.secrets.get("gmail", {})
    acceso = str(cfg.get("acceso", "")).strip()
    correo = str(cfg.get("correo", "")).strip()
    clave = "".join(str(cfg.get("clave", "")).split())
    if not correo or not clave or len(acceso) < 16 or acceso.replace(" ", "") == clave:
        st.info("Revisa correo, clave y acceso en [gmail]. Usa un código de acceso distinto de la clave y de al menos 16 caracteres.")
        return
    with st.form("prueba_itau", clear_on_submit=True):
        codigo = st.text_input("Código de acceso del equipo", type="password",
                               help="Usa el código que definiste en acceso. Nunca ingreses tu contraseña de Gmail.")
        pulsado = st.form_submit_button("Probar lectura")
    if not pulsado:
        return
    if not hmac.compare_digest(codigo.strip().encode(), acceso.encode()):
        st.warning("Código incorrecto.")
        return
    try:
        with st.spinner("Consultando Gmail…"):
            filas, omitidos, total = _leer_itau(correo, clave)
    except imaplib.IMAP4.abort:
        st.error("Se interrumpió la conexión con Gmail. Intenta nuevamente.")
        return
    except imaplib.IMAP4.error:
        st.error("Gmail rechazó el acceso o la consulta. Revisa el correo y la contraseña de aplicación en Secrets.")
        return
    except OSError:
        st.error("No se pudo conectar con Gmail por IMAP seguro. Revisa la conexión del servidor.")
        return
    except Exception:
        st.error("No se pudo completar la consulta. No se modificaron los pagos.")
        return
    st.success(f"Gmail conectado · {total} correos encontrados · {len(filas)} comprobantes únicos reconocidos")
    if not total:
        st.caption("Revisa que el correo esté en Recibidos y que el asunto de prueba sea PRUEBA ITAU 3D.")
    if omitidos:
        st.warning(f"{omitidos} casos con formato incompleto, tamaño excesivo o datos contradictorios.")
    for prueba, cuando, valor in filas:
        tipo = "Prueba" if prueba else "Por verificar"
        st.write(f"**{tipo}** · {cuando:%d/%m/%Y %H:%M} · {formatear_clp(valor)}")
    st.caption("El correo por sí solo no acredita un abono. Verifica la cartola antes de validar un pago.")
