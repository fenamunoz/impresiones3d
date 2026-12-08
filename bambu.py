import json
import re
from datetime import date, datetime
from html import escape

import pandas as pd
import streamlit as st
from conexion import db_pedidos, leer_supabase
from constantes import PAGINA_BAMBU
from utilidades import nombre_color, numero_seguro
from vista_pedidos import preparar_producto


def id_diseno(link):
    texto = str(link).strip()
    if texto.isdigit():
        return texto
    match = re.search(r"makerworld\.com/(?:[\w-]+/)?models?/(\d+)", texto, re.I)
    return match[1] if match else None


def fecha_bambu(valor):
    try:
        return pd.to_datetime(valor, utc=True).tz_convert("America/Santiago").date() if valor else None
    except (ValueError, TypeError, OverflowError):
        return None


def saldos_placas(archivo, registros, vinculos):
    from collections import Counter

    pesos = {str(t["id"]): numero_seguro(t.get("weight")) for t in archivo}
    cantidades = Counter(vinculos.values())
    saldos = {
        r["id"]: numero_seguro(r["gramos"]) if r.get("gramos") is not None else None for r in registros
    }
    for clave, i in vinculos.items():
        peso = pesos.get(clave)
        if saldos.get(i) is None or not peso or peso < 0:
            saldos[i] = None
        else:
            saldos[i] = round(saldos[i] - peso, 4)
    return cantidades, saldos


def resumen_placas(i, cantidades, saldos):
    n = cantidades[i]
    saldo = saldos[i]
    if saldo is None:
        texto = "saldo desconocido"
    elif saldo < 0:
        texto = f"{abs(saldo):.2f} g de exceso"
    else:
        texto = f"{saldo:.2f} g disponibles"
    return f"{n} placa{'s' if n != 1 else ''} · {texto}"


def cruzar_bambu(tareas, registros, vinculos, saldos):
    from collections import defaultdict

    def nombre(texto):
        return " ".join(re.findall(r"\w+", str(texto or "").casefold().replace("_", " ")))

    por_diseno = defaultdict(dict)
    por_nombre = defaultdict(dict)
    por_id = {r["id"]: r for r in registros}
    for r in registros:
        diseno = id_diseno(r["link"])
        if diseno and int(diseno):
            por_diseno[diseno][r["id"]] = r
        if modelo := nombre(r["modelo"]):
            por_nombre[modelo][r["id"]] = r
    # Una placa confirmada permite reconocer las demás aunque el modelo se haya renombrado.
    for t in tareas:
        registro = por_id.get(vinculos.get(str(t["id"])))
        if registro:
            diseno = str(t.get("designId"))
            if diseno.isdigit() and int(diseno):
                por_diseno[diseno][registro["id"]] = registro
            if titulo := nombre(t.get("title")):
                por_nombre[titulo][registro["id"]] = registro

    resultado = dict(vinculos)
    # Reservas temporales para evitar sugerir el mismo saldo a varias placas.
    disponibles = saldos.copy()
    pendientes = []
    for t in tareas:
        clave = str(t["id"])
        if clave in vinculos:
            continue
        candidatos = {
            **por_nombre.get(nombre(t.get("title")), {}),
            **por_diseno.get(str(t.get("designId")), {}),
        }
        peso = numero_seguro(t.get("weight"))
        exacta = any(saldos[i] is not None and abs(saldos[i] - peso) <= 0.5 for i in candidatos)
        prioridad = (str(t.get("status")) != "2", not exacta, -peso, clave)
        pendientes.append((prioridad, t, candidatos))

    for _, t, candidatos in sorted(pendientes, key=lambda fila: fila[0]):
        peso = numero_seguro(t.get("weight"))
        aptos = [
            r
            for i, r in candidatos.items()
            if disponibles[i] is not None and disponibles[i] > 0 and disponibles[i] + 0.5 >= peso
        ]
        if aptos:
            elegido = ordenar_impresiones_bambu(t, aptos, disponibles)[0]["id"]
            resultado[str(t["id"])] = elegido
            if str(t.get("status")) == "2":
                disponibles[elegido] = round(disponibles[elegido] - peso, 4)
    return resultado


def ordenar_impresiones_bambu(tarea, registros, saldos):
    fechas = {fecha_bambu(tarea.get(campo)) for campo in ("startTime", "endTime")} - {None}
    peso = numero_seguro(tarea.get("weight"))

    def prioridad(registro):
        try:
            fecha = date.fromisoformat(str(registro["fecha"])[:10])
        except ValueError:
            fecha = None
        dias = (
            min((abs((fecha - otra).days) for otra in fechas), default=float("inf"))
            if fecha
            else float("inf")
        )
        saldo = saldos[registro["id"]]
        cabe = saldo is not None and saldo > 0 and saldo + 0.5 >= peso
        diferencia = abs(saldo - peso) if saldo is not None and peso else float("inf")
        mismo = bool(id_diseno(registro["link"]) == str(tarea.get("designId")))
        return (not cabe, not mismo, diferencia, dias, -registro["id"])

    return sorted(registros, key=prioridad)


def etiqueta_impresion_bambu(registro, cantidades, saldos):
    return (
        f"#{registro['id']} · {resumen_placas(registro['id'], cantidades, saldos)} · "
        f"{registro['modelo'] or 'Sin nombre'} · "
        f"{registro['persona'] or 'Sin destinatario'} · {registro['fecha'] or 'Sin fecha'} · "
        f"{numero_seguro(registro['gramos']):g} g"
    )


def confirmar_placa(clave, registro_id, quitar=False):
    tabla = db_pedidos().table("bambu_vinculos")
    try:
        if quitar:
            tabla.delete().eq("tarea", clave).eq("impresion", registro_id).execute()
            mensaje = f"Placa desvinculada de #{registro_id}."
        else:
            tabla.insert({"tarea": clave, "impresion": registro_id}).execute()
            mensaje = f"Placa vinculada a #{registro_id}."
    except Exception as error:
        if "bambu_vinculos_impresion_key" in str(error):
            mensaje = "Ejecuta bambu_placas.sql en Supabase para vincular varias placas."
        else:
            mensaje = "Revisa el vínculo actualizado. No se pudo confirmar el cambio."
        st.session_state["error_placa"] = mensaje
    else:
        st.session_state["aviso_bambu"] = mensaje
    st.session_state.pop("editar_placa", None)


def editar_placa(clave, modo):
    st.session_state["editar_placa"] = (clave, modo)


def mostrar_registro_placa(columna, registro, cantidades, saldos):
    titulo = escape(str(registro["modelo"] or "Sin nombre"))
    diseno = id_diseno(registro["link"])
    if diseno and int(diseno):
        titulo = f"[{titulo}](https://makerworld.com/en/models/{diseno})"
    columna.markdown(f"**#{registro['id']} · {titulo}**")
    columna.caption(
        f"{registro['persona']} · {registro['fecha']} · {numero_seguro(registro['gramos']):g} g · "
        + resumen_placas(registro["id"], cantidades, saldos)
    )


def portada_bambu(t):
    from urllib.parse import urlsplit

    for campo in ("cover", "coverUrl", "thumbnail", "thumbnailUrl", "designCover"):
        valor = t.get(campo)
        if isinstance(valor, dict):
            valor = valor.get("url")
        if not isinstance(valor, str):
            continue
        try:
            url = urlsplit(valor.strip())
            if url.scheme == "https" and url.hostname and not url.username and not url.password:
                return valor.strip()
        except ValueError:
            continue
    return ""


def pagina_nube(cursor):
    from urllib.parse import urlencode

    parametros = {"limit": 100}
    if cursor:
        parametros["after"] = cursor
    from urllib import request

    class SinRedireccion(request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    req = request.Request(
        "https://api.bambulab.com/v1/user-service/my/tasks?" + urlencode(parametros),
        headers={
            "Authorization": "Bearer " + st.secrets["BAMBU_TOKEN"].strip(),
            "Accept": "application/json",
            "User-Agent": "Impresiones3D-Diagnostico/2.0",
        },
    )
    with request.build_opener(SinRedireccion()).open(req, timeout=18) as resp:
        respuesta = json.load(resp)
        filas = respuesta["hits"]
    campos = (
        "id",
        "title",
        "plateIndex",
        "designId",
        "weight",
        "costTime",
        "status",
        "startTime",
        "endTime",
        "amsDetailMapping",
    )
    trabajos = {}
    for t in filas:
        if not t.get("id"):
            raise ValueError("Falta identificador")
        datos = {k: t.get(k) for k in campos}
        datos["amsDetailMapping"] = [
            {
                k: m[k]
                for k in ("filamentType", "material", "filamentColor", "targetColor", "weight")
                if k in m
            }
            for m in t.get("amsDetailMapping") or []
            if isinstance(m, dict)
        ]
        datos["_portada"] = portada_bambu(t)
        trabajos[str(t["id"])] = datos
    return list(trabajos.values()), respuesta.get("total"), respuesta.get("nextAfter")


@st.cache_data(ttl=180, show_spinner=False)
def sincronizar_bambu():
    from datetime import timezone

    db = db_pedidos()
    portadas = {}
    vistos = set()
    cursor = None
    total = None
    while True:
        instante = datetime.now(timezone.utc).isoformat()
        filas, cantidad, siguiente = pagina_nube(cursor)
        if total is None and isinstance(cantidad, int):
            total = cantidad
        if not filas:
            return len(vistos), total is None or len(vistos) >= total, portadas
        ids = {str(t["id"]) for t in filas}
        if not ids - vistos:
            return len(vistos), False, portadas
        for t in filas:
            foto = t.pop("_portada", "")
            if foto:
                portadas[str(t["id"])] = foto
        lote = [dict(tarea=str(t["id"]), datos=t, consultado=instante) for t in filas]
        db.rpc("archivar_bambu", {"lote": lote}).execute()
        vistos.update(ids)
        if total is not None and len(vistos) >= total:
            return len(vistos), True, portadas
        cursor = str(siguiente or filas[-1]["id"])


def leer_archivo_bambu(db):
    tareas = []
    ultimo = None
    while True:
        consulta = db.table("bambu_historial").select("tarea,datos,descartada").order("tarea").limit(500)
        if ultimo is not None:
            consulta = consulta.gt("tarea", ultimo)
        pagina = leer_supabase(consulta).data
        if not pagina:
            break
        tareas.extend(dict(r["datos"], descartada=r["descartada"]) for r in pagina)
        ultimo = pagina[-1]["tarea"]
    return sorted(tareas, key=lambda t: str(t.get("startTime") or ""), reverse=True)


def estado_bambu(t):
    return {"2": "Finalizada", "3": "Cancelada o fallida", "1": "En curso"}.get(
        str(t.get("status")), "Revisar estado"
    )


def filtrar_bambu(tareas, desde, hasta, estado, modelo):
    resultado = []
    for t in tareas:
        fecha = fecha_bambu(t.get("startTime"))
        if desde and (not fecha or fecha < desde):
            continue
        if hasta and (not fecha or fecha > hasta):
            continue
        if estado != "Todos" and estado_bambu(t) != estado:
            continue
        if modelo.strip().casefold() in str(t.get("title") or "").casefold():
            resultado.append(t)
    return resultado


def preparar_bambu(t, opcion):
    estado = st.session_state
    estado.pop("producto_activo", None)
    estado["destino"] = None
    if opcion:
        preparar_producto(*opcion)
    else:
        estado["pagina_activa"] = "➕ Nueva impresión"
    diseno = str(t.get("designId"))
    url = "https://makerworld.com/en/models/" + diseno if diseno.isdigit() and int(diseno) > 0 else ""
    enlace = opcion[1]["link"] if opcion else url
    estado["bambu_activo"] = t
    estado["link_calculado"] = enlace
    estado["resultado"] = dict(
        modelo=t.get("title") or "Bambu Lab",
        perfil=f"Bambu Lab · Placa {t.get('plateIndex')}",
        horas=numero_seguro(t.get("costTime")) / 3600,
    )
    plan = []
    for m in t.get("amsDetailMapping") or []:
        if not isinstance(m, dict):
            continue
        material = str(m.get("filamentType") or m.get("material") or "").upper()
        codigo = str(m.get("targetColor") or m.get("filamentColor") or "").upper()
        color = {"FFFFFF": "BLANCO", "161616": "NEGRO", "F95D73": "ROSADO", "F330F9": "FUCSIA"}.get(
            codigo.lstrip("#")[:6], nombre_color(codigo)
        )
        plan.append(
            {
                "Material": material,
                "Color": color,
                "Material original": material,
                "Color original": codigo,
                "Gramos modelo": max(0.0, float(numero_seguro(m.get("weight")))),
                "Purga extra": 0.0,
            }
        )
    if not plan:
        plan = [
            {
                "Material": "",
                "Color": "",
                "Material original": "",
                "Color original": "",
                "Gramos modelo": 0.0,
                "Purga extra": 0.0,
            }
        ]
    if len(plan) == 1 and not plan[0]["Gramos modelo"]:
        plan[0]["Gramos modelo"] = float(numero_seguro(t.get("weight")))
    estado["materiales_plan"] = pd.DataFrame(plan)
    estado["materiales_editor_version"] = estado.get("materiales_editor_version", 0) + 1
    estado["purga_manual"] = True
    estado["purga_pct"] = 0.0
    estado.pop("precio_venta_inline", None)


def salir_bambu():
    for k in (
        "bambu_activo",
        "producto_activo",
        "resultado",
        "materiales_plan",
        "link_calculado",
        "destino",
        "purga_manual",
        "purga_pct",
    ):
        st.session_state.pop(k, None)
    st.session_state["pagina_activa"] = PAGINA_BAMBU
