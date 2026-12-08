import json

import pandas as pd
from constantes import FONDO, PERSONAS
from pedidos import anticipos_abiertos, pedidos_guardados
from registros import cargar_gastos, cargar_impresiones, cargar_pagos
from utilidades import numero_seguro


def personas_reparto_gasto(fila):
    tipo = fila["tipo_reparto"]

    if tipo == "Fondo común":
        return []

    if tipo == "Dividir entre los 5":
        return PERSONAS.copy()

    try:
        personas = json.loads(fila["personas"] or "[]")
    except Exception:
        personas = []

    return [p for p in personas if p in PERSONAS]


def filtrar_cobros_historial(datos, estado, orden):
    filas = datos.copy()
    ventas = filas["persona"].eq("Venta")
    filas["estado_pago"] = "—"
    filas.loc[ventas, "estado_pago"] = "Pendiente"
    filas.loc[ventas & filas["pago_validado"].eq(True), "estado_pago"] = "Validado"
    if filas["producto_pedido_id"].notna().any():
        cobrados = {
            p["id"]
            for ped in pedidos_guardados(detalle=True)
            if ped["fecha_pago"]
            for p in ped["productos_pedido"]
        }
        filas.loc[filas["producto_pedido_id"].isin(cobrados), "estado_pago"] = "Pedido · Pagado"
    if estado == "Pendiente de pago":
        filas = filas.loc[filas["estado_pago"].eq("Pendiente")]
    elif estado == "Pagado":
        filas = filas.loc[filas["estado_pago"].isin(["Validado", "Pedido · Pagado"])]
    if orden != "Por fecha":
        filas = filas.sort_values("id", key=pd.to_numeric, ascending=orden == "ID ascendente")
    return filas


def filtrar_historial(datos, tipo, persona, desde, hasta):
    if datos.empty:
        return datos
    incluir = pd.Series(True, index=datos.index)
    if desde or hasta:
        fechas = datos["fecha"].dt.date
        if desde:
            incluir &= fechas >= desde
        if hasta:
            incluir &= fechas <= hasta
    if persona:
        if tipo == "💸 Gastos":
            incluir &= datos["pagado_por"].eq(persona) | datos.apply(
                lambda fila: persona in personas_reparto_gasto(fila), axis=1
            )
        else:
            coincide = datos["persona"].eq(persona)
            if tipo == "💳 Pagos":
                coincide |= datos["destinatario"].eq(persona)
            incluir &= coincide
    return datos.loc[incluir]


def efectos_gastos_por_persona(gastos_df):
    """
    Devuelve para cada persona:
    - cargo: parte de gastos que le corresponde asumir.
    - adelanto: gasto pagado directamente por esa persona.
    """
    efectos = {persona: {"cargo": 0.0, "adelanto": 0.0} for persona in PERSONAS}

    if gastos_df.empty:
        return efectos

    for _, fila in gastos_df.iterrows():
        monto = numero_seguro(fila["monto"])
        pagado_por = fila["pagado_por"]
        participantes = personas_reparto_gasto(fila)

        if participantes:
            parte = monto / len(participantes)

            for persona in participantes:
                efectos[persona]["cargo"] += parte

        if pagado_por in PERSONAS:
            efectos[pagado_por]["adelanto"] += monto

    return efectos


def consumos_por_socio(impresiones):
    """Convierte costos una vez y reparte el consumo común entre los socios."""
    costos = pd.to_numeric(impresiones["costo_total"], errors="coerce").fillna(0)
    destinos = impresiones["persona"]
    cuota = costos[destinos.eq("Todos")].sum() / len(PERSONAS)
    return {p: costos[destinos.eq(p)].sum() + cuota for p in PERSONAS}


def total_ventas_cobradas(impresiones):
    cobradas = impresiones["persona"].eq("Venta") & impresiones["pago_validado"].eq(True)
    return impresiones.loc[cobradas, "precio_venta"].sum()


def calcular_saldo_caja(impresiones_df=None, pagos_df=None, gastos_df=None, pedidos=None):
    if impresiones_df is None:
        impresiones_df = cargar_impresiones()
    if pagos_df is None:
        pagos_df = cargar_pagos()
    if gastos_df is None:
        gastos_df = cargar_gastos()

    pagos_totales = pagos_df.loc[pagos_df["destinatario"] == FONDO, "monto"].sum()

    pedidos = pedidos_guardados(detalle=True) if pedidos is None else pedidos
    ventas_totales = (
        total_ventas_cobradas(impresiones_df)
        + anticipos_abiertos(pedidos)
        + sum(p["total"] for p in pedidos if p["fecha_pago"])
    )

    egresos_caja = (
        gastos_df[gastos_df["pagado_por"] == "Caja común"]["monto"].sum() if not gastos_df.empty else 0
    )

    return float(pagos_totales + ventas_totales - egresos_caja)
