from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from conexion import db_pedidos, leer_supabase
from utilidades import numero_seguro


def pedidos_guardados(detalle=False):
    campos = "id,cliente,destino,fecha,fecha_prometida,total,fecha_pago"
    if detalle:
        campos += ",productos_pedido(id,nombre,link,indicaciones,cantidad,precio_unitario,anticipadas,fecha_anticipo,impresiones(id,fecha,modelo,unidades_pedido,costo_total,precio_venta,pago_validado,fecha_cobro),entregas_pedido(fecha,cantidad))"
    filas = []
    while True:
        pagina = leer_supabase(
            db_pedidos()
            .table("pedidos_venta")
            .select(campos)
            .order("id", desc=True)
            .range(len(filas), len(filas) + 499)
        ).data
        filas.extend(pagina)
        if len(pagina) < 500:
            return filas


def anticipos_abiertos(pedidos):
    return sum(
        (p.get("anticipadas") or 0) * (p.get("precio_unitario") or 0)
        for pedido in pedidos
        if pedido["destino"] == "Venta" and not pedido["fecha_pago"]
        for p in pedido["productos_pedido"]
    )


def saldo_pedido(pedido):
    cobrado = anticipos_abiertos([pedido])
    pendiente = 0
    sin_precio = False
    for p in pedido["productos_pedido"]:
        restantes = p["cantidad"] - (p.get("anticipadas") or 0)
        for i in p["impresiones"]:
            restantes -= i["unidades_pedido"]
            if i["pago_validado"]:
                cobrado += i["precio_venta"] or 0
            else:
                pendiente += i["precio_venta"] or 0
                sin_precio |= i["precio_venta"] is None
        if restantes > 0:
            pendiente += restantes * (p.get("precio_unitario") or 0)
            sin_precio |= p.get("precio_unitario") is None
    return cobrado, pendiente, sin_precio


def anticipar(p, cantidad, anular=False):
    try:
        ok = (
            db_pedidos()
            .rpc(
                "pago_anticipado_producto",
                dict(
                    p_id=p["id"],
                    p_precio=int(p["precio_unitario"]),
                    p_unidades=int(cantidad),
                    p_anular=anular,
                ),
            )
            .execute()
            .data
        )
    except Exception:
        st.error("No se pudo confirmar el anticipo. Recarga y revisa el estado antes de repetirlo.")
        return
    st.session_state["mensaje"] = (
        ("Anticipo desmarcado." if anular else "Anticipo registrado.")
        if ok
        else "El producto cambió. Revisa el precio y las unidades."
    )
    st.rerun()


def ventas_por_pedido(impresiones, pedidos):
    legacy = {p["id"] for pedido in pedidos if pedido["fecha_pago"] for p in pedido["productos_pedido"]}
    ventas = impresiones.loc[
        impresiones["persona"].eq("Venta") & ~impresiones["producto_pedido_id"].isin(legacy)
    ].copy()
    ventas["es_pedido_global"] = False
    clientes = {p["id"]: ped["cliente"] for ped in pedidos for p in ped["productos_pedido"]}
    ventas["cliente_venta"] = ventas["producto_pedido_id"].map(clientes).fillna("")
    filas = []
    for pedido in pedidos:
        if pedido["destino"] != "Venta" or not pedido["fecha_pago"]:
            continue
        costo = sum(
            float(i["costo_total"] or 0) for p in pedido["productos_pedido"] for i in p["impresiones"]
        )
        total = pedido["total"]
        filas.append(
            dict(
                id=pedido["id"],
                es_pedido_global=True,
                cliente_venta=pedido["cliente"],
                fecha=pd.Timestamp(pedido["fecha"]),
                persona="Venta",
                modelo=f"Pedido #{pedido['id']} · {pedido['cliente']}",
                precio_venta=total,
                costo_total=costo,
                ganancia=None if total is None else total - costo,
                pago_validado=bool(pedido["fecha_pago"]),
            )
        )
    return pd.concat([ventas, pd.DataFrame(filas)], ignore_index=True) if filas else ventas


def hoy_chile():
    return datetime.now(ZoneInfo("America/Santiago")).date()


def guardar_precio_fila(clave, registro, es_impresion=False):
    campo = "precio_venta" if es_impresion else "precio_unitario"
    anterior = registro.get(campo)
    nuevo = st.session_state[clave]
    cambios = {campo: nuevo}
    if es_impresion:
        cambios[campo] = nuevo or 0
        cambios["ganancia"] = cambios[campo] - numero_seguro(registro["costo_total"])
    tabla = "impresiones" if es_impresion else "productos_pedido"
    try:
        consulta = db_pedidos().table(tabla).update(cambios).eq("id", registro["id"])
        consulta = consulta.is_(campo, "null") if anterior is None else consulta.eq(campo, anterior)
        if es_impresion:
            consulta = consulta.eq("pago_validado", False).eq("costo_total", registro["costo_total"])
        if consulta.execute().data:
            return
        st.warning("La fila cambió. Revisa su precio actualizado.")
    except Exception:
        st.error("No se pudo confirmar el precio. Revisa el valor antes de continuar.")
    st.session_state.pop(clave, None)
