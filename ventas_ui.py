from uuid import uuid4
import hmac
import pandas as pd
import streamlit as st
from conexion import db_pedidos
from pedidos import pedidos_guardados, hoy_chile
from utilidades import formatear_clp
from vista_pedidos import normalizar_link_modelo, preparar_producto


def pendientes_venta():
    filas = {}
    for ped in pedidos_guardados(detalle=True):
        if ped["destino"] != "Venta":
            continue
        for prod in ped["productos_pedido"]:
            quedan = prod["cantidad"] - sum(i["unidades_pedido"] for i in prod["impresiones"])
            if quedan > 0:
                filas[prod["id"]] = (ped, prod, quedan)
    return filas


def etiqueta(op):
    ped, prod, n = op
    pagada = " · anticipo" if prod.get("anticipadas") else (" · pagado" if ped["fecha_pago"] else "")
    return f"#{ped['id']} · {ped['cliente']} · {prod['nombre']} · {n} por imprimir{pagada} · fila {prod['id']}"


def preparar_venta(op, trabajo):
    if trabajo:
        from vista_bambu import revisar_pedido_bambu
        revisar_pedido_bambu(trabajo, op)
    else:
        preparar_producto(*op)


def venta_nueva(trabajo):
    modo = st.radio("Pedido de venta", ["Pedido existente", "Crear pedido"], horizontal=True,
                    key="modo_nueva_venta")
    if modo == "Pedido existente":
        opciones = pendientes_venta()
        if not opciones:
            st.caption("No hay productos de venta pendientes. Selecciona Crear pedido.")
            return None
        eleccion = st.selectbox("Cliente y producto", list(opciones), index=None,
                                format_func=lambda i: etiqueta(opciones[i]), key="producto_nueva_venta")
        if eleccion is not None:
            st.button("Usar este pedido", on_click=preparar_venta, args=(opciones[eleccion], trabajo),
                      help="Carga los datos del producto antes de ajustar el consumo.")
        return None
    clave = "venta_cliente_" + (str(trabajo["id"]) if trabajo else "manual")
    cliente = st.text_input("Nombre del cliente", key=clave).strip()
    if not cliente:
        st.caption("Escribe el cliente para crear el pedido al guardar la impresión.")
        return None
    return dict(cliente=cliente, solicitud=st.session_state.setdefault("_venta_uuid",str(uuid4())))


def revisar_ventas(datos):
    if datos.empty:
        return
    ventas = datos.loc[datos["persona"].eq("Venta") & datos["producto_pedido_id"].isna()]
    if ventas.empty:
        return
    if not st.toggle(f"Regularizar ventas sin pedido · {len(ventas)}", key="regularizar_ventas"):
        return
    with st.container(border=True):
        opciones = pendientes_venta()
        st.caption("Primero revisa los productos pendientes. Una coincidencia de nombre o precio no confirma la venta.")
        with st.expander(f"Productos pendientes en pedidos existentes · {len(opciones)}"):
            for op in opciones.values():
                st.text(etiqueta(op))
        registros = {int(r["id"]): r for _, r in ventas.iterrows()}
        def titulo(i):
            r = registros[i]
            estado = "Pagada" if r["pago_validado"] else "Sin pago registrado"
            return f"#{i} · {r['fecha']:%d/%m/%Y} · {r['modelo']} · {formatear_clp(r['precio_venta'])} · {estado}"
        ids = st.multiselect("Impresiones del mismo cliente", sorted(registros, reverse=True),
                             format_func=titulo, key="ventas_sueltas")
        if not ids:
            return
        clave = "_".join(map(str,sorted(ids)))
        coincidencias = [op for op in opciones.values() if any(
            (str(registros[i]["link"] or "").strip() == op[1]["link"] or
             str(registros[i]["modelo"]).strip().casefold() == op[1]["nombre"].strip().casefold())
            for i in ids)]
        for op in coincidencias:
            st.warning("Posible coincidencia · " + etiqueta(op))
        modo = st.radio("¿Ya existe el pedido?", ["Vincular a uno existente","Crear pedido desde Historial"],
                        index=None, key="accion_"+clave)
        if not modo:
            return
        if modo.startswith("Vincular"):
            if len(ids)!=1:
                st.info("Vincula una impresión por vez al producto correspondiente.")
                return
            if not opciones:
                st.info("No quedan productos pendientes de impresión.")
                return
            pid = st.selectbox("Producto", list(opciones), index=None, format_func=lambda i: etiqueta(opciones[i]),
                               key="elegir_"+clave)
            if pid is None:
                return
            ped, prod, n = opciones[pid]
            anticipo = prod.get("anticipadas") or 0
            if (anticipo or ped["fecha_pago"]) and registros[ids[0]]["pago_validado"]:
                st.warning("Ambos registros tienen pago. Comprueba si es el mismo abono antes de unirlos.")
                return
            unidades = st.number_input("Unidades impresas",1,min(anticipo or n,n),1,key=f"u_{clave}_{pid}")
            if anticipo:
                st.info("Se usará el anticipo registrado sin generar un segundo ingreso.")
            if st.button("Confirmar vínculo",key="unir_"+clave):
                try:
                    db_pedidos().rpc("vincular_impresion_pedido",dict(p_pedido=ped["id"],p_producto=pid,
                        p_impresion=ids[0],p_unidades=int(unidades))).execute()
                except Exception:
                    st.error("Revisa las unidades, el anticipo y el precio de la impresión antes de reintentar.")
                    return
                st.session_state["mensaje"]=f"Impresión #{ids[0]} vinculada al pedido #{ped['id']}."
                st.rerun()
            return
        cliente = st.text_input("Cliente",key="cli_"+clave).strip()
        hoy = hoy_chile()
        ya_pagada = any(registros[i]["pago_validado"] for i in ids)
        cobrar = False
        if ya_pagada:
            st.info("Se conservarán los pagos registrados. Para ingresar un cobro nuevo selecciona solo impresiones impagas.")
        else:
            cobrar = st.checkbox("Registrar transferencia ya recibida", key="pago_"+clave)
        filas = []
        for i in ids:
            r = registros[i]
            st.text(titulo(i))
            link = normalizar_link_modelo(str(r["link"] or ""))
            if not link:
                link = normalizar_link_modelo(st.text_input(f"Link o ID de MakerWorld para #{i}", key=f"link_hist_{i}"))
            previo = 0 if pd.isna(r["precio_venta"]) else int(r["precio_venta"])
            precio = previo
            if cobrar and not precio:
                precio = st.number_input(f"Precio de #{i} ($)",min_value=0,step=100,key=f"venta_monto_{i}")
            filas.append(dict(id=i,antes=previo,precio=precio,link=link,pagado=bool(r["pago_validado"])))
        total = sum(f["precio"] for f in filas)
        st.write(f"**Total de las impresiones · {formatear_clp(total)}**")
        entrega = None
        if st.checkbox("Ya se entregaron todas",key="ent_"+clave):
            entrega = st.date_input("Fecha de entrega",value=hoy,max_value=hoy,key="fecha_ent_"+clave)
        fecha = monto = ref = None
        valido = bool(cliente) and all(f["link"] for f in filas)
        if cobrar:
            fecha = st.date_input("Fecha del abono",value=hoy,max_value=hoy,key="abono_"+clave)
            monto = st.number_input("Monto recibido ($)",min_value=0,step=100,key="monto_"+clave)
            ref = st.text_input("Número de transacción Itaú",key="ref_"+clave).strip()
            if monto != total or not all(f["precio"]>0 for f in filas):
                st.warning("La suma de los precios debe coincidir con el abono. Revisa las impresiones seleccionadas.")
                valido = False
            valido = valido and ref.isascii() and ref.isdigit() and 4<=len(ref)<=24
            confirmado = st.checkbox("Verifiqué el abono en la cartola y que no se ingresó como anticipo ni aporte.",key=f"ok_{clave}_{fecha}_{monto}_{ref}")
            valido = valido and confirmado
        st.caption("Se crea un producto por impresión. Se conservan costos, fechas de impresión, placas y stock.")
        if cobrar:
            with st.form("cobrar_hist_"+clave, clear_on_submit=True):
                codigo = st.text_input("Código de acceso para registrar la transferencia", type="password")
                guardar = st.form_submit_button("Crear pedido y registrar cobro", disabled=not valido)
            if guardar:
                acceso = str(st.secrets.get("gmail", {}).get("acceso", "")).strip()
                if len(acceso) < 16 or not hmac.compare_digest(acceso.encode(), codigo.strip().encode()):
                    st.error("Revisa el código de acceso del equipo.")
                    return
        else:
            guardar = st.button("Crear pedido", key="crear_hist_"+clave, disabled=not valido, type="primary")
        if guardar:
            try:
                pedido = db_pedidos().rpc("pedido_desde_historial_3d",dict(p_cliente=cliente,p_filas=filas,
                    p_entrega=entrega.isoformat() if entrega else None,p_cobro=fecha.isoformat() if fecha else None,
                    p_monto=monto,p_referencia=ref)).execute().data
            except Exception as exc:
                mensaje = str(getattr(exc,"message",""))
                if mensaje.startswith(("Transferencia ya","La venta cambió","Revisa el precio","La entrega es","Una impresión","El monto no")):
                    st.error(mensaje)
                else:
                    st.error("No se confirmó el pedido. Actualiza Historial y revisa si se guardó antes de repetir.")
                return
            st.session_state["mensaje"]=f"Pedido #{pedido} creado para {cliente}." + (f" Pago registrado por {formatear_clp(total)}." if cobrar else "")
            st.rerun()
