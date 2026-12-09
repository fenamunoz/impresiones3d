import re
from datetime import date
from uuid import uuid4

import pandas as pd
import streamlit as st

from conexion import db_pedidos
from constantes import PAGINA_PEDIDOS, PERSONAS
from impresiones import cambiar_pago_venta
from interfaz import ayuda_ui, coincide_ui, ver_cliente_ui
from pedidos import (
    anticipar,
    guardar_precio_fila,
    hoy_chile,
    pedidos_guardados,
    saldo_pedido,
)
from utilidades import formatear_clp


def preparar_producto(pedido, producto, pendientes):
    st.session_state["producto_activo"] = dict(
        id=producto["id"],
        pedido=pedido["id"],
        cliente=pedido["cliente"],
        nombre=producto["nombre"],
        indicaciones=producto.get("indicaciones") or "",
        precio_unitario=producto.get("precio_unitario"),
        anticipadas=producto.get("anticipadas", 0),
        total=pedido["total"],
        fecha_pago=pedido["fecha_pago"],
        destino=pedido["destino"],
        link=producto["link"],
        pendientes=pendientes,
        solicitud=str(uuid4()),
    )
    st.session_state["pagina_activa"] = "➕ Nueva impresión"
    st.session_state["destino"] = pedido["destino"]
    for clave in ("resultado", "materiales_plan", "link_calculado"):
        st.session_state.pop(clave, None)


def salir_del_producto():
    for clave in ("producto_activo", "resultado", "materiales_plan", "link_calculado"):
        st.session_state.pop(clave, None)
    st.session_state["pagina_activa"] = PAGINA_PEDIDOS


def clave_cliente(texto):
    return " ".join(str(texto or "").casefold().split())


def pedido_completo(pedido):
    productos = pedido["productos_pedido"]
    for p in productos:
        if sum(i["unidades_pedido"] for i in p["impresiones"]) < p["cantidad"]:
            return False
        if pedido["destino"] == "Venta":
            if sum(e["cantidad"] for e in p["entregas_pedido"]) < p["cantidad"]:
                return False
            if not pedido["fecha_pago"] and any(not i["pago_validado"] for i in p["impresiones"]):
                return False
    return bool(productos)


def orden_pedido(p):
    return (pedido_completo(p), -int(p["id"]))


def enviar_cambio_producto(datos, precio=None):
    if precio is not None and datos["p_accion"] == "agregar":
        return (
            db_pedidos().rpc("agregar_producto_con_precio", dict(datos, p_precio=int(precio))).execute()
        )
    return db_pedidos().rpc("editar_link_pedido", datos).execute()


def completar_ampliacion():
    estado = st.session_state
    lote = estado["ampliacion_pedido"]
    n = lote["pedido"]
    while lote["filas"]:
        fila, solicitud = lote["filas"][0]
        try:
            enviar_cambio_producto(
                dict(
                    p_pedido=n,
                    p_accion="agregar",
                    p_producto=None,
                    p_anterior=None,
                    p_link=fila["link"],
                    p_nombre=fila["nombre"],
                    p_cantidad=fila["cantidad"],
                    p_nota=fila["indicaciones"],
                    p_solicitud=solicitud,
                ),
                fila.get("precio_unitario"),
            )
        except Exception:
            st.warning(
                f"Pedido #{n} · {lote['hechas']} filas confirmadas. No se pudo confirmar la siguiente. Revisa el pedido antes de reintentar."
            )
            return
        lote["filas"].pop(0)
        lote["hechas"] += 1
    estado.pop("ampliacion_pedido", None)
    estado.pop("borrador_pedido", None)
    estado["mensaje"] = f"Pedido #{n} actualizado. Se agregaron {lote['hechas']} productos."
    st.rerun()


def nuevo_pedido(lista_pedidos):
    lote = st.session_state.get("ampliacion_pedido")
    if lote:
        st.info(
            f"Pedido #{lote['pedido']} · {lote['hechas']} filas confirmadas. Faltan por confirmar "
            + ", ".join(f["nombre"] for f, _ in lote["filas"])
        )
        if st.button("Reintentar filas pendientes"):
            completar_ampliacion()
        if st.button("Cerrar sin continuar", help="Los productos ya guardados permanecen en el pedido."):
            st.session_state.pop("ampliacion_pedido", None)
            st.session_state.pop("borrador_pedido", None)
            st.rerun()
        return
    solicitud = st.session_state["borrador_pedido"]
    tipo = st.radio("Guardar como", ["Venta", "Para mí / el equipo"], horizontal=True)
    personal = tipo != "Venta"
    destino = st.selectbox("¿Para quién?", PERSONAS + ["Todos"]) if personal else "Venta"
    cliente = destino if personal else st.text_input("Nombre del cliente", key=f"cliente_{solicitud}")
    coincidencias = {
        p["id"]: p
        for p in lista_pedidos
        if p["destino"] == destino
        and clave_cliente(cliente)
        and clave_cliente(p["cliente"]) == clave_cliente(cliente)
    }
    anteriores = {n: p for n, p in coincidencias.items() if not p["fecha_pago"]}
    elegido = None
    if anteriores:

        def opcion(n):
            if n == 0:
                return "Crear un pedido nuevo"
            p = anteriores[n]
            estado = "Completo" if pedido_completo(p) else "Pendiente"
            resumen = ", ".join(x["nombre"] for x in p["productos_pedido"]) or "Sin productos"
            return f"Agregar al #{n} · {p['cliente']} · {p['fecha']} · {estado} · {resumen}"

        elegido = st.radio(
            "Ya hay pedidos con este nombre. ¿Dónde guardamos los productos?",
            [0, *anteriores],
            format_func=opcion,
            key=f"destino_{solicitud}_{destino}_{clave_cliente(cliente)}",
        )
    if len(anteriores) < len(coincidencias):
        st.caption("Los pedidos antiguos cerrados con un pago global no admiten filas nuevas.")
    if elegido:
        ayuda_ui(
            "Se conservan las fechas y los pagos del pedido anterior. Agrega solo los productos nuevos."
        )
    fecha = (
        None
        if personal or elegido
        else st.date_input("Entrega acordada (opcional)", value=None, format="DD/MM/YYYY")
    )
    ayuda_ui(
        "Pega un link o escribe el ID numérico del modelo de MakerWorld por fila. Puedes dejar la cantidad vacía si es una unidad."
    )
    tabla = pd.DataFrame([dict(Link="", Producto="", Cantidad=1, Indicaciones="")])
    columnas = {"Cantidad": st.column_config.NumberColumn(min_value=1, step=1)}
    if not personal:
        tabla.insert(3, "Precio", pd.Series([pd.NA], dtype="Int64"))
        columnas["Precio"] = st.column_config.NumberColumn(
            "Precio unitario ($)", min_value=0, step=1, format="$%d"
        )
        st.caption("Precio en pesos por unidad. Déjalo vacío si aún no lo defines.")
    productos = st.data_editor(
        tabla,
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        key=f"productos_{solicitud}_{personal}",
        column_config=columnas,
    )
    if not personal and "Precio" in productos:
        subtotal = sum(
            int(v) * (1 if pd.isna(c) else int(c))
            for v, c in zip(productos["Precio"], productos["Cantidad"])
            if pd.notna(v)
        )
        st.caption("Subtotal de las filas con precio · " + formatear_clp(subtotal))
    guardar, cancelar = st.columns([1, 3])
    if cancelar.button("Cancelar", key=f"cancelar_pedido_{solicitud}"):
        st.session_state.pop("borrador_pedido", None)
        st.rerun()
    if guardar.button(
        f"Agregar al #{elegido}" if elegido else "Guardar pedido",
        type="primary",
        key=f"guardar_pedido_{solicitud}",
    ):
        filas = []
        for _, fila in productos.astype(object).where(productos.notna(), "").iterrows():
            link, nombre, nota = (str(fila[c]).strip() for c in ("Link", "Producto", "Indicaciones"))
            precio = None if personal or fila.get("Precio", "") == "" else fila["Precio"]
            if precio is not None and (precio < 0 or int(precio) != precio):
                st.error("Ingresa el precio en pesos enteros, desde $0.")
                return
            if not (link or nombre or nota or precio is not None):
                continue
            link = normalizar_link_modelo(link)
            if not link:
                st.error("Cada producto necesita un link completo que empiece con https:// o http://.")
                return
            cantidad = fila["Cantidad"] or 1
            if float(cantidad) != int(cantidad) or cantidad < 1:
                st.error("La cantidad debe ser un número entero mayor que cero.")
                return
            filas.append(
                dict(
                    link=link,
                    nombre=nombre or f"Producto {len(filas) + 1}",
                    indicaciones=nota,
                    cantidad=int(cantidad),
                    precio_unitario=None if precio is None else int(precio),
                )
            )
        if not cliente.strip() or not filas:
            st.error("Escribe el nombre del cliente y agrega al menos un link.")
            return
        if elegido:
            st.session_state["ampliacion_pedido"] = dict(
                pedido=elegido, hechas=0, filas=[(fila, str(uuid4())) for fila in filas]
            )
            completar_ampliacion()
            st.rerun()
            return
        try:
            resultado = (
                db_pedidos()
                .rpc(
                    "crear_pedido_con_precios"
                    if any(f["precio_unitario"] is not None for f in filas)
                    else "crear_pedido_venta",
                    dict(
                        p_solicitud=solicitud,
                        p_cliente=cliente.strip(),
                        p_destino=destino,
                        p_fecha=fecha.isoformat() if fecha else None,
                        p_total=None,
                        p_productos=filas,
                    ),
                )
                .execute()
            )
        except Exception as exc:
            st.error(f"No se pudo confirmar el pedido. Puedes reintentar. {exc}")
            return
        st.session_state.pop("borrador_pedido", None)
        st.session_state["mensaje"] = f"Pedido #{resultado.data} guardado."
        st.rerun()


def normalizar_link_modelo(texto):
    link = texto.strip()
    if re.fullmatch(r"[0-9]+", link):
        return f"https://makerworld.com/en/models/{link}"
    return link if re.fullmatch(r"https?://[^/\s]+(?:/[^\s]*)?", link, re.I) else None


def alternar_edicion_pedido(pedido_id):
    estado = st.session_state
    estado["cliente_en_edicion"] = None if estado.get("cliente_en_edicion") == pedido_id else pedido_id
    estado["sesion_edicion"] = str(uuid4())
    estado.pop("fila_por_quitar", None)
    estado.pop("pedido_nuevo_producto", None)


def aplicar_fila_pedido(
    pedido, accion, producto=None, link=None, nombre="", cantidad=1, nota="", precio=None
):
    if accion != "quitar":
        link = normalizar_link_modelo(link or "")
        if not link or (accion == "agregar" and not nombre.strip()):
            st.error("Revisa el nombre y el link o ID de MakerWorld.")
            return
    elif (
        pedido["fecha_pago"]
        or producto.get("anticipadas")
        or producto["impresiones"]
        or producto["entregas_pedido"]
    ):
        st.warning("Esta fila tiene movimientos o el pedido está cerrado.")
        return
    datos = dict(
        p_pedido=pedido["id"],
        p_accion=accion,
        p_producto=producto["id"] if producto else None,
        p_anterior=producto["link"] if producto else None,
        p_link=link,
        p_nombre=nombre.strip(),
        p_cantidad=cantidad,
        p_nota=nota.strip(),
    )
    # Conserva el identificador si se reintenta la misma operación tras un corte.
    clave = ("solicitud_fila", tuple(datos.values()))
    solicitudes = st.session_state.setdefault("solicitudes_edicion", {})
    solicitud = solicitudes.setdefault(clave, str(uuid4()))
    try:
        enviar_cambio_producto(dict(datos, p_solicitud=solicitud), precio)
    except Exception:
        st.error("No se pudo confirmar el cambio. Revisa el pedido antes de volver a intentarlo.")
        return
    solicitudes.pop(clave, None)
    st.session_state.pop("fila_por_quitar", None)
    if accion == "agregar":
        st.session_state.pop("pedido_nuevo_producto", None)
    st.session_state["mensaje"] = {
        "agregar": "Producto agregado.",
        "cambiar": "Link actualizado.",
        "quitar": "Producto eliminado.",
    }[accion]
    st.rerun()


def editar_cliente_pedido(pedido, base):
    n = int(pedido["id"])
    anterior = pedido["cliente"]
    with st.form(f"{base}_cliente", border=False):
        campo, boton = st.columns([4, 1.5], vertical_alignment="bottom")
        nombre = campo.text_input("Nombre del cliente", value=anterior,
                                  key=f"{base}_nombre_cliente",
                                  help=f"Solo se cambiará el nombre del pedido #{n}.")
        guardar = boton.form_submit_button("Guardar nombre")
    if not guardar:
        return
    nuevo = " ".join(nombre.split())
    if not nuevo:
        st.warning("Escribe el nombre del cliente.")
        return
    if nuevo == anterior:
        st.caption("El nombre sigue igual.")
        return
    try:
        filas = (db_pedidos().table("pedidos_venta").update({"cliente": nuevo})
                 .eq("id", n).eq("destino", "Venta").eq("cliente", anterior).execute().data)
    except Exception:
        st.error("No se pudo confirmar el cambio. Actualiza la página y revisa el pedido.")
        return
    if not filas:
        st.warning("El pedido cambió mientras lo editabas. Actualiza la página para revisarlo.")
        return
    estado = st.session_state
    if estado.get("ped_ui_cliente"):
        estado["ped_ui_cliente"] = nuevo
    if estado.get("buscar_ui_ped"):
        estado["_buscar_renombrado"] = f"#{n}"
    activo = estado.get("producto_activo")
    if activo and activo.get("pedido") == n:
        activo["cliente"] = nuevo
    abiertos = estado.setdefault("ped_ui_abiertos", [])
    grupo_nuevo = (pedido_completo(pedido), False, clave_cliente(nuevo))
    if grupo_nuevo not in abiertos:
        abiertos.append(grupo_nuevo)
    estado.pop("cliente_en_edicion", None)
    estado["mensaje"] = f"Nombre actualizado en el pedido #{n}."
    st.rerun()


def editar_filas_pedido(pedido, productos):
    estado = st.session_state
    n = pedido["id"]
    base = f"fila_{estado['sesion_edicion']}_{n}"
    if pedido["destino"] == "Venta":
        editar_cliente_pedido(pedido, base)
    anchos = [2.4, 4, 1.2, 1]
    for col, titulo in zip(st.columns(anchos), ("Producto", "Link o ID de MakerWorld", "", "")):
        if titulo:
            col.markdown(f"**{titulo}**")
    for p, _, _ in productos:
        pid = p["id"]
        clave = f"{base}_{pid}"
        producto, url, guardar, borrar = st.columns(anchos, vertical_alignment="center")
        producto.write(
            f"**{p['nombre']}** × {p['cantidad']}"
            + (f" · {p['indicaciones']}" if p["indicaciones"] else "")
        )
        link = url.text_input(
            "Link del producto",
            value=p["link"],
            key=f"{clave}_url_{p['link']}",
            label_visibility="collapsed",
        )
        if guardar.button("Guardar", key=clave + "_guardar"):
            if link.strip() != p["link"]:
                aplicar_fila_pedido(pedido, "cambiar", p, link)
            else:
                st.info("El link sigue igual.")
        bloqueada = bool(
            pedido["fecha_pago"] or p.get("anticipadas") or p["impresiones"] or p["entregas_pedido"]
        )
        if borrar.button(
            "🗑️",
            key=clave + "_borrar",
            disabled=bloqueada,
            help="Solo puedes eliminar productos sin impresiones ni entregas de pedidos abiertos."
            if bloqueada
            else "Eliminar fila",
        ):
            estado["fila_por_quitar"] = clave
        if estado.get("fila_por_quitar") == clave and not bloqueada:
            aviso, confirmar, cancelar = st.columns([4, 1.5, 1.2], vertical_alignment="center")
            aviso.write(f"¿Eliminar {p['nombre']} de este pedido?")
            if confirmar.button("Sí, eliminar", key=clave + "_si"):
                aplicar_fila_pedido(pedido, "quitar", p)
            if cancelar.button("Cancelar", key=clave + "_no"):
                estado.pop("fila_por_quitar", None)
                st.rerun()
    if pedido["fecha_pago"]:
        st.caption("Pedido cerrado. Puedes corregir los links y el nombre del cliente en ventas.")
        return
    if estado.get("pedido_nuevo_producto") != n:
        if st.button("＋ Agregar producto", key=base + "_agregar"):
            estado["pedido_nuevo_producto"] = n
            estado["id_fila_nueva"] = str(uuid4())
            st.rerun()
        return
    nueva = base + estado["id_fila_nueva"]
    precio = None
    if pedido["destino"] == "Venta":
        producto, url, unidades, importe, indicaciones = st.columns([2.4, 3.5, 1.3, 2, 2])
        precio = importe.number_input(
            "Precio unitario ($)",
            min_value=0,
            step=1,
            value=None,
            placeholder="Por definir",
            key=nueva + "_precio",
        )
    else:
        producto, url, unidades, indicaciones = st.columns([2.4, 3.5, 1.3, 2])
    nombre = producto.text_input("Producto", key=nueva + "_nombre")
    link = url.text_input("Link o ID de MakerWorld", key=nueva + "_link")
    cantidad = unidades.number_input("Cantidad", min_value=1, value=1, step=1, key=nueva + "_cantidad")
    nota = indicaciones.text_input("Indicaciones", key=nueva + "_nota")
    guardar, cancelar = st.columns([1, 4])
    if guardar.button("Guardar fila", key=nueva + "_guardar", type="primary"):
        aplicar_fila_pedido(
            pedido, "agregar", link=link, nombre=nombre, cantidad=cantidad, nota=nota, precio=precio
        )
    if cancelar.button("Cancelar", key=nueva + "_cancelar"):
        estado.pop("pedido_nuevo_producto", None)
        st.rerun()


def registrar_entrega_fila(pid, entregados, cantidad, fecha):
    clave = f"operacion_entrega_{pid}_{entregados}"
    solicitud = st.session_state.setdefault(clave, str(uuid4()))
    db_pedidos().rpc(
        "entregar_producto_pedido",
        dict(p_solicitud=solicitud, p_producto=pid, p_unidades=cantidad, p_fecha=fecha.isoformat()),
    ).execute()
    st.session_state["mensaje"] = "Entrega registrada."
    st.rerun()


def registrar_pago_fila(imp):
    actualizado = cambiar_pago_venta(imp["id"], imp["precio_venta"], False, vinculada=True)
    st.session_state["mensaje"] = (
        "Pago actualizado." if actualizado else "La impresión cambió. Revisa su estado."
    )
    st.rerun()


def vincular_existente(pedido, producto, pendientes):
    pid = producto["id"]
    if not st.checkbox("Vincular impresión existente", key=f"vincular_existente_{pid}"):
        return
    try:
        db = db_pedidos()
        opciones = {}
        while True:
            pagina = (db.table("impresiones").select("id,fecha,modelo,precio_venta,pago_validado")
                      .eq("persona", pedido["destino"]).is_("producto_pedido_id", "null")
                      .order("id", desc=True).range(len(opciones), len(opciones)+499).execute().data)
            antes = len(opciones)
            opciones.update({i["id"]: i for i in pagina})
            if len(pagina) < 500 or len(opciones) == antes:
                break
    except Exception:
        st.error("No se pudieron consultar las impresiones. Vuelve a intentar.")
        return
    if not opciones:
        st.caption("No hay impresiones sin pedido para este destino.")
        return

    def etiqueta(i):
        r = opciones[i]
        return f"#{i} · {r['fecha']} · {r['modelo']}"

    iid = st.selectbox("Impresión sin pedido", list(opciones), index=None,
                       format_func=etiqueta, key=f"elegir_imp_{pid}", placeholder="Busca por ID o modelo")
    if iid is None:
        return
    fila = opciones[iid]
    anticipo = producto.get("anticipadas") or 0
    limite = min(pendientes, anticipo or pendientes)
    unidades = st.number_input("Unidades impresas", min_value=1, max_value=limite,
                               value=1, key=f"vinc_u_{pid}_{iid}_{limite}")
    st.caption(f"Pedido #{pedido['id']} · {pedido['cliente']} · {producto['nombre']} · "
               f"{unidades} de {pendientes} pendientes. No se descontará stock.")
    if pedido["destino"] == "Venta":
        precio = fila["precio_venta"]
        st.caption("Precio de la impresión · " + (formatear_clp(precio) if precio else "Por definir"))
        if (anticipo or pedido["fecha_pago"]) and fila["pago_validado"]:
            st.warning("Ambos registros tienen pago. Revisa los cobros antes de vincular.")
            return
        if anticipo:
            if not producto.get("precio_unitario") or (precio and precio != unidades * producto["precio_unitario"]):
                st.warning("El monto de la impresión debe coincidir con las unidades anticipadas.")
                return
            st.caption("Se aplicará el anticipo ya registrado.")
    if st.button(f"Confirmar vínculo con #{iid}", key=f"confirmar_vinc_{pid}_{iid}"):
        try:
            db.rpc("vincular_impresion_pedido", dict(p_pedido=pedido["id"], p_producto=pid,
                   p_impresion=iid, p_unidades=int(unidades))).execute()
        except Exception as exc:
            if "PGRST202" in str(exc):
                st.error("Ejecuta vincular_impresion.sql en Supabase.")
            else:
                st.error("No se confirmó el vínculo. Actualiza y revisa el destino, las unidades y los pagos.")
            return
        st.session_state["aviso_vinculo"] = (
            f"Impresión #{iid} vinculada al pedido #{pedido['id']} · {producto['nombre']} · "
            f"{unidades} u. impresas."
        )
        st.rerun()


def alternar_grupo(clave):
    abiertos = list(st.session_state.get("ped_ui_abiertos", []))
    if clave in abiertos:
        abiertos.remove(clave)
    else:
        abiertos.append(clave)
    st.session_state["ped_ui_abiertos"] = abiertos


def resumen_unidades(filas, personal):
    total = hechas = entregadas = 0
    for pedido, _ in filas:
        for p in pedido["productos_pedido"]:
            total += p["cantidad"]
            hechas += sum(i["unidades_pedido"] for i in p["impresiones"])
            entregadas += sum(e["cantidad"] for e in p["entregas_pedido"])
    if not total:
        return "Sin productos"
    texto = f"Impreso {hechas}/{total}"
    return texto if personal else texto + f" · Entregado {entregadas}/{total}"


def resumen_cobros(filas):
    cobrado = pendiente = 0
    falta = False
    for pedido, _ in filas:
        if pedido["fecha_pago"]:
            cobrado += pedido["total"] or 0
        else:
            pagado, saldo, indefinido = saldo_pedido(pedido)
            cobrado += pagado
            pendiente += saldo
            falta |= indefinido
    if pendiente:
        return f"Por cobrar {formatear_clp(pendiente)}" + (" + por definir" if falta else "")
    return "Precio por definir" if falta else f"Pagado {formatear_clp(cobrado)}"


def mostrar_pedidos():
    st.subheader(PAGINA_PEDIDOS)
    st.caption("Vista por cliente · P2")
    if "_buscar_renombrado" in st.session_state:
        st.session_state["buscar_ui_ped"] = st.session_state.pop("_buscar_renombrado")
    if aviso := st.session_state.pop("aviso_vinculo", None):
        st.success(aviso)
    nuevo, buscar = st.columns([1, 2], vertical_alignment="bottom")
    consulta = buscar.text_input(
        "Buscar", placeholder="ID, modelo, cliente o persona", key="buscar_ui_ped"
    )
    cliente_ui = st.session_state.get("ped_ui_cliente")
    if cliente_ui:
        if st.button(f"{cliente_ui} · Ver todos los pedidos ×", type="tertiary"):
            st.session_state.pop("ped_ui_cliente", None)
            st.session_state.pop("pedido_ui", None)
            st.rerun()
    if nuevo.button(
        "➕ Guardar pedido o modelo",
        type="primary",
        disabled=bool(st.session_state.get("borrador_pedido")),
    ):
        st.session_state["borrador_pedido"] = str(uuid4())
    with st.expander("Filtros", icon=":material/filter_alt:"):
        tipo, estado_filtro = st.columns([1, 2])
        grupo = tipo.selectbox(
            "Tipo de registro", ["Todos", "Ventas", "Para mí / el equipo"], key="ped_ui_tipo"
        )
        filtro = estado_filtro.radio(
            "Mostrar",
            ["Todos", "Por imprimir", "Por entregar", "Por cobrar"],
            horizontal=True,
            key="ped_ui_estado",
        )
    lista_pedidos = pedidos_guardados(detalle=True)
    if st.session_state.get("borrador_pedido"):
        with st.container(border=True):
            st.markdown("**Nuevo pedido o modelo**")
            nuevo_pedido(lista_pedidos)
    agrupados = {}
    completados_visibles = False

    def nombre_cliente(pedido):
        return str(pedido.get("cliente") or pedido["destino"]).strip() or "Sin nombre"

    for pedido in sorted(lista_pedidos, key=orden_pedido):
        if cliente_ui and clave_cliente(nombre_cliente(pedido)) != clave_cliente(cliente_ui):
            continue
        if (
            st.session_state.get("pedido_ui") is not None
            and pedido["id"] != st.session_state["pedido_ui"]
        ):
            continue
        prods = pedido["productos_pedido"]
        if not coincide_ui(
            consulta,
            [pedido["id"]] + [i["id"] for p in prods for i in p["impresiones"]],
            [nombre_cliente(pedido), pedido["destino"]]
            + [p["nombre"] for p in prods]
            + [i.get("modelo") for p in prods for i in p["impresiones"]],
        ):
            continue
        personal = pedido["destino"] != "Venta"
        if (personal and (grupo == "Ventas" or filtro in ("Por entregar", "Por cobrar"))) or (
            not personal and grupo == "Para mí / el equipo"
        ):
            continue
        productos = []
        for p in sorted(pedido["productos_pedido"], key=lambda p: p["id"]):
            impresos = sum(i["unidades_pedido"] for i in p["impresiones"])
            entregados = sum(e["cantidad"] for e in p["entregas_pedido"])
            if filtro == "Por imprimir" and impresos >= p["cantidad"]:
                continue
            if filtro == "Por entregar" and entregados >= impresos:
                continue
            if (
                filtro == "Por cobrar"
                and impresos + p.get("anticipadas", 0) >= p["cantidad"]
                and not any(not i["pago_validado"] for i in p["impresiones"])
            ):
                continue
            productos.append((p, impresos, entregados))
        if (not productos and filtro != "Todos") or (filtro == "Por cobrar" and pedido["fecha_pago"]):
            continue
        clave = (pedido_completo(pedido), personal, clave_cliente(nombre_cliente(pedido)))
        agrupados.setdefault(clave, []).append((pedido, productos))

    for (completo, personal, cliente), filas in agrupados.items():
        if completo and not completados_visibles:
            st.divider()
            st.markdown("### ✅ Completados")
            completados_visibles = True
        nombre = nombre_cliente(filas[0][0])
        if st.session_state.get("pedido_ui") is not None:
            st.markdown(f"**{nombre}**")
        else:
            clave_grupo = (completo, personal, cliente)
            abierto = clave_grupo in st.session_state.get("ped_ui_abiertos", [])
            cab, conteo, avance, importe = st.columns([3.5, 1.5, 2.5, 2.6], vertical_alignment="center")
            cab.button(
                ("▾ " if abierto else "▸ ") + nombre, type="tertiary",
                key=f"grupo_ped_{filas[0][0]['id']}", on_click=alternar_grupo,
                args=(clave_grupo,), help="Ocultar detalle" if abierto else "Ver detalle",
            )
            conteo.caption("1 pedido" if len(filas) == 1 else f"{len(filas)} pedidos")
            avance.caption(resumen_unidades(filas, personal))
            if not personal:
                importe.caption(resumen_cobros(filas))
            if not abierto:
                continue
        for pedido, productos in filas:
            n = pedido["id"]
            editando = st.session_state.get("cliente_en_edicion") == n
            with st.container(border=True):
                titulo = "Guardado" if personal else "Pedido"
                lapiz, fechas = st.columns([1, 18], vertical_alignment="center")
                lapiz.button(
                    "Listo" if editando else "✏️", type="tertiary",
                    key=f"editar_persona_{n}",
                    help="Salir de edición" if editando else "Editar cliente, productos y links",
                    on_click=alternar_edicion_pedido, args=(n,),
                )
                fecha_pedido = date.fromisoformat(pedido["fecha"]).strftime("%d/%m/%Y")
                detalle_fecha = f"Guardado el {fecha_pedido}" if personal else f"Pedido el {fecha_pedido}"
                if not personal:
                    entrega = pedido["fecha_prometida"]
                    detalle_fecha += " · Entrega " + (
                        date.fromisoformat(entrega).strftime("%d/%m/%Y") if entrega else "por definir"
                    )
                fechas.caption(f"{titulo} #{n} · {detalle_fecha}")
                if editando:
                    editar_filas_pedido(pedido, productos)
                    continue
                if not productos:
                    st.caption("Pedido sin productos. Usa el lápiz junto al número para agregar uno.")
                anchos = [3, 1.3, 1, 1.5, 1.65, 1.25]
                if productos:
                    for col, titulo_col in zip(
                        st.columns(anchos),
                        ("Producto", "Precio", "Impreso", "Entregado", "Pagado", "Acciones"),
                    ):
                        col.markdown(f"**{titulo_col}**")
                for p, impresos, entregados in productos:
                    pid = p["id"]
                    total = p["cantidad"]
                    pendientes = total - impresos
                    disponibles = impresos - entregados
                    filas = p["impresiones"]
                    anticipadas = p.get("anticipadas", 0)
                    pagadas = anticipadas + sum(i["unidades_pedido"] for i in filas if i["pago_validado"])
                    producto, importe, avance, entrega_col, pago_col, opciones = st.columns(
                        anchos, vertical_alignment="center"
                    )
                    producto.write(
                        f"**{p['nombre']}** × {total}"
                        + (f" · {p['indicaciones']}" if p["indicaciones"] else "")
                    )
    
                    def progreso(cantidad):
                        return (
                            "✅"
                            if cantidad == total
                            else (f"{cantidad}/{total}" if total > 1 else "Pendiente")
                        )
    
                    avance.write("✅ Impreso" if impresos >= total else progreso(impresos))
                    if personal:
                        entrega_col.write("—")
                        pago_col.write("—")
                    else:
                        if disponibles > 0:
                            etiqueta = (
                                "Entregar"
                                if total == 1
                                else f"Entregar {disponibles} · {entregados}/{total}"
                            )
                            if entrega_col.button(
                                etiqueta,
                                key=f"rapido_ent_{pid}_{entregados}_{impresos}",
                                help="Registra hoy todas las unidades impresas pendientes. Para una entrega parcial usa Gestionar.",
                            ):
                                registrar_entrega_fila(pid, entregados, disponibles, hoy_chile())
                        else:
                            entrega_col.write(progreso(entregados))
                        por_pagar = [i for i in filas if not i["pago_validado"]]
                        if pendientes and not anticipadas and not pedido["fecha_pago"]:
                            if p.get("precio_unitario"):
                                monto_anticipo = formatear_clp(pendientes * p["precio_unitario"])
                                if pago_col.button(
                                    f"✓ Confirmar {monto_anticipo}",
                                    key=f"ant_{pid}_{pendientes}_{p['precio_unitario']}",
                                    help=f"Confirmar pago anticipado de {pendientes} unidad(es) sin imprimir",
                                ):
                                    anticipar(p, pendientes)
                            else:
                                pago_col.caption(
                                    "Falta precio" if p.get("precio_unitario") is None else "Sin cargo"
                                )
                        if pendientes and not anticipadas and not por_pagar and not pedido["fecha_pago"]:
                            pass
                        elif pedido["fecha_pago"] or not por_pagar:
                            pago_col.write(progreso(total if pedido["fecha_pago"] else pagadas))
                        elif len(por_pagar) == 1 and por_pagar[0]["precio_venta"]:
                            imp_pago = por_pagar[0]
                            texto = "Confirmar" if total == 1 else f"Confirmar · {pagadas}/{total}"
                            if pago_col.button(
                                "✓ " + texto,
                                key=f"rapido_pago_{imp_pago['id']}_{imp_pago['precio_venta']}",
                                help="Registrar pago de " + formatear_clp(imp_pago["precio_venta"]),
                            ):
                                registrar_pago_fila(imp_pago)
                        elif len(por_pagar) > 1:
                            with pago_col.popover(f"Cobros · {pagadas}/{total}"):
                                for item in por_pagar:
                                    label = (
                                        formatear_clp(item["precio_venta"])
                                        if item["precio_venta"]
                                        else "Falta precio"
                                    )
                                    if st.button(
                                        f"Confirmar #{item['id']} · {label}",
                                        key=f"rapido_pago_{item['id']}_{item['precio_venta']}",
                                        disabled=not item["precio_venta"],
                                    ):
                                        registrar_pago_fila(item)
                        else:
                            pago_col.caption("Falta precio")
                    if personal:
                        importe.write("—")
                    elif pedido["fecha_pago"]:
                        importe.write(
                            formatear_clp(pedido["total"])
                            if len(pedido["productos_pedido"]) == 1
                            else "Pago global"
                        )
                    elif (pendientes and p.get("precio_unitario") is None) or any(
                        not i["precio_venta"] for i in filas
                    ):
                        importe.write("Por definir")
                    else:
                        monto = sum(i["precio_venta"] for i in filas) + pendientes * (
                            p.get("precio_unitario") or 0
                        )
                        importe.write(formatear_clp(monto))
                    with opciones.popover("Gestionar"):
                        st.markdown(f"**{p['nombre']}**")
                        st.link_button("Abrir modelo ↗", p["link"])
                        if pendientes > 0:
                            vincular_existente(pedido, p, pendientes)
                            if anticipadas:
                                st.caption(f"Pago anticipado · {anticipadas} u. · {p.get('fecha_anticipo')}")
                                if st.button("Desmarcar anticipo", key=f"anular_ant_{pid}_{anticipadas}"):
                                    anticipar(p, anticipadas, True)
                            elif not personal and not pedido["fecha_pago"]:
                                clave_precio = f"unitario_{pid}_{p.get('precio_unitario')}"
                                st.number_input(
                                    "Precio por unidad pendiente ($)",
                                    min_value=0,
                                    step=100,
                                    value=p.get("precio_unitario"),
                                    key=clave_precio,
                                    on_change=guardar_precio_fila,
                                    args=(clave_precio, p),
                                    placeholder="Por definir",
                                )
                            st.button(
                                "Preparar impresión",
                                key=f"preparar_{pid}",
                                on_click=preparar_producto,
                                args=(pedido, p, pendientes),
                            )
                        if not personal and not pedido["fecha_pago"]:
                            for imp in sorted(p["impresiones"], key=lambda i: i["id"]):
                                pagada = bool(imp["pago_validado"])
                                if filtro == "Por cobrar" and pagada:
                                    continue
                                iid = int(imp["id"])
                                precio = int(imp["precio_venta"] or 0)
                                linea = importe_imp = boton = st
                                estado_pago = (
                                    ("Pagada" if pagada else "Pendiente de cobro")
                                    if precio
                                    else "Precio por definir"
                                )
                                fecha_cobro = (
                                    f" · {imp['fecha_cobro']}" if pagada and imp.get("fecha_cobro") else ""
                                )
                                linea.caption(f"Impresión #{iid} · {estado_pago}{fecha_cobro}")
                                clave_imp = f"importe_imp_{iid}_{precio}_{pagada}"
                                importe_imp.number_input(
                                    "Monto impresión ($)",
                                    value=precio,
                                    min_value=0,
                                    step=100,
                                    key=clave_imp,
                                    disabled=pagada,
                                    on_change=guardar_precio_fila,
                                    args=(clave_imp, imp, True),
                                )
                                if boton.button(
                                    ":green[**✓**]" if pagada else ":orange[**○**]",
                                    type="tertiary",
                                    help="Desmarcar pago" if pagada else "Marcar pagada",
                                    key=f"cobro_imp_{iid}_{pagada}",
                                    disabled=not precio and not pagada,
                                ):
                                    actualizado = cambiar_pago_venta(iid, precio, pagada, vinculada=True)
                                    st.session_state["mensaje"] = (
                                        "Pago actualizado."
                                        if actualizado
                                        else "La impresión cambió. Revisa su estado."
                                    )
                                    st.rerun()
                        if disponibles and not personal:
                            with st.container():
                                st.markdown("**Registrar entrega**")
                                cantidad = st.number_input(
                                    "Unidades a entregar",
                                    min_value=1,
                                    max_value=disponibles,
                                    value=disponibles,
                                    key=f"entrega_{pid}_{entregados}",
                                )
                                fecha = st.date_input(
                                    "Fecha de entrega", value=hoy_chile(), key=f"fecha_entrega_{pid}"
                                )
                                if st.button("Confirmar entrega", key=f"entregar_{pid}"):
                                    registrar_entrega_fila(pid, entregados, cantidad, fecha)
                        if impresos:
                            with st.container():
                                st.markdown("**Historial**")
                                for i in p["impresiones"]:
                                    st.text(
                                        f"{i['fecha']} · Impresión #{i['id']} · {i['modelo']} · {i['unidades_pedido']} u."
                                    )
                                for e in p["entregas_pedido"]:
                                    st.text(f"{e['fecha']} · Entrega · {e['cantidad']} u.")
                if personal:
                    continue
                if pedido["fecha_pago"]:
                    st.caption(f"✓ Pagado · {formatear_clp(pedido['total'])} · {pedido['fecha_pago']}")
                else:
                    cobrado, pendiente, sin_precio = saldo_pedido(pedido)
                    st.caption(
                        f"Cobrado {formatear_clp(cobrado)} · Por cobrar {formatear_clp(pendiente)}"
                        + (" · Hay precios por definir" if sin_precio else "")
                    )
    if not agrupados:
        st.info("No hay pedidos en esta vista.")
