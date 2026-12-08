import json

import pandas as pd
from conexion import _a_float, _a_int, conectar_db, leer_supabase
from constantes import FONDO


def guardar_pagos(fecha, montos, destinatario, nota):
    filas = [
        {
            "fecha": fecha,
            "persona": persona,
            "monto": _a_float(monto),
            "destinatario": destinatario,
            "nota": nota,
        }
        for persona, monto in montos.items()
    ]
    conectar_db().table("pagos").insert(filas).execute()


def actualizar_pago(registro_id, fecha, persona, monto, nota, destinatario):
    cambios = {
        "fecha": fecha,
        "persona": persona,
        "monto": _a_float(monto),
        "nota": nota,
        "destinatario": destinatario,
    }
    (conectar_db().table("pagos").update(cambios).eq("id", _a_int(registro_id)).execute())


def eliminar_pago(registro_id):
    (conectar_db().table("pagos").delete().eq("id", _a_int(registro_id)).execute())


def guardar_gasto(fecha, concepto, categoria, monto, pagado_por, tipo_reparto, personas, nota):
    fila = {
        "fecha": fecha,
        "concepto": concepto,
        "categoria": categoria,
        "monto": _a_float(monto),
        "pagado_por": pagado_por,
        "tipo_reparto": tipo_reparto,
        "personas": json.dumps(personas, ensure_ascii=False),
        "nota": nota,
    }
    conectar_db().table("gastos").insert(fila).execute()


def actualizar_gasto(
    registro_id, fecha, concepto, categoria, monto, pagado_por, tipo_reparto, personas, nota
):
    cambios = {
        "fecha": fecha,
        "concepto": concepto,
        "categoria": categoria,
        "monto": _a_float(monto),
        "pagado_por": pagado_por,
        "tipo_reparto": tipo_reparto,
        "personas": json.dumps(personas, ensure_ascii=False),
        "nota": nota,
    }
    (conectar_db().table("gastos").update(cambios).eq("id", _a_int(registro_id)).execute())


def eliminar_gasto(registro_id):
    (conectar_db().table("gastos").delete().eq("id", _a_int(registro_id)).execute())


def _dataframe_supabase(tabla, columnas):
    respuesta = leer_supabase(
        conectar_db().table(tabla).select("*").order("fecha", desc=True).order("id", desc=True)
    )

    datos = respuesta.data or []
    df = pd.DataFrame(datos, columns=columnas)

    if not df.empty and "fecha" in df.columns:
        df["fecha"] = pd.to_datetime(df["fecha"])

    return df


def cargar_impresiones():
    impresiones = _dataframe_supabase(
        "impresiones",
        [
            "id",
            "fecha",
            "persona",
            "link",
            "modelo",
            "perfil",
            "horas",
            "gramos",
            "materiales",
            "costo_material",
            "costo_electricidad",
            "costo_depreciacion",
            "costo_total",
            "precio_venta",
            "ganancia",
            "pago_validado",
            "producto_pedido_id",
            "unidades_pedido",
        ],
    )
    precios = pd.to_numeric(impresiones["precio_venta"], errors="coerce").fillna(0)
    costos = pd.to_numeric(impresiones["costo_total"], errors="coerce").fillna(0)
    impresiones["ganancia"] = (precios - costos).mask(impresiones["persona"].eq("Todos"), 0)
    return impresiones


def cargar_pagos():
    pagos = _dataframe_supabase("pagos", ["id", "fecha", "persona", "destinatario", "monto", "nota"])
    pagos["destinatario"] = pagos["destinatario"].fillna(FONDO)
    return pagos


def cargar_gastos():
    return _dataframe_supabase(
        "gastos",
        [
            "id",
            "fecha",
            "concepto",
            "categoria",
            "monto",
            "pagado_por",
            "tipo_reparto",
            "personas",
            "nota",
        ],
    )
