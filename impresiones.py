from conexion import _a_float, _a_int, conectar_db, db_pedidos


def guardar_impresion(
    fecha,
    persona,
    link,
    modelo,
    perfil,
    horas,
    gramos,
    materiales,
    costo_material,
    costo_electricidad,
    costo_depreciacion,
    costo_total,
    precio_venta,
    ganancia,
    producto_activo=None,
    unidades=1,
    necesidades=None,
    tarea_bambu=None,
    venta=None,
):
    fila = {
        "fecha": fecha,
        "persona": persona,
        "link": link,
        "modelo": modelo,
        "perfil": perfil,
        "horas": _a_float(horas),
        "gramos": _a_float(gramos),
        "materiales": materiales,
        "costo_material": _a_float(costo_material),
        "costo_electricidad": _a_float(costo_electricidad),
        "costo_depreciacion": _a_float(costo_depreciacion),
        "costo_total": _a_float(costo_total),
        "precio_venta": _a_float(precio_venta),
        "ganancia": _a_float(ganancia),
    }

    if persona == "Venta" and not producto_activo:
        if not venta or not venta["cliente"].strip():
            raise ValueError("Selecciona un pedido o ingresa el cliente.")
        consumos = [dict(material=m, color=c, gramos=float(g)) for (m,c),g in (necesidades or {}).items()]
        respuesta = db_pedidos().rpc("venta_nueva_3d", dict(
            p_solicitud=venta["solicitud"], p_cliente=venta["cliente"], p_tarea=tarea_bambu,
            p_fila=fila, p_consumos=consumos)).execute()
        return int(respuesta.data)
    if tarea_bambu:
        consumos = [
            dict(material=m, color=c, gramos=float(g)) for (m, c), g in (necesidades or {}).items()
        ]
        parametros = dict(
            p_tarea=tarea_bambu, p_producto=None, p_unidades=int(unidades),
            p_fila=fila, p_consumos=consumos,
        )
        funcion = "registrar_bambu"
        if producto_activo is not None:
            funcion = "guardar_bambu_pedido"
            parametros.update(p_producto=int(producto_activo["id"]),
                              p_pedido=int(producto_activo["pedido"]))
        respuesta = db_pedidos().rpc(funcion, parametros).execute()
        return int(respuesta.data)
    if producto_activo:
        consumos = [dict(material=m, color=c, gramos=g) for (m, c), g in (necesidades or {}).items()]
        respuesta = (
            db_pedidos()
            .rpc(
                "imprimir_pedido_con_link",
                dict(
                    p_solicitud=producto_activo["solicitud"],
                    p_producto=producto_activo["id"],
                    p_unidades=unidades,
                    p_fila=fila,
                    p_consumos=consumos,
                ),
            )
            .execute()
        )
        return int(respuesta.data)

    respuesta = conectar_db().table("impresiones").insert(fila).execute()

    if not respuesta.data:
        raise RuntimeError("No se pudo guardar la impresión en Supabase.")

    return int(respuesta.data[0]["id"])


def actualizar_impresion(
    registro_id, fecha, persona, modelo, horas, gramos, costo_total, precio_venta, ganancia
):
    cambios = {
        "fecha": fecha,
        "persona": persona,
        "modelo": modelo,
        "horas": _a_float(horas),
        "gramos": _a_float(gramos),
        "costo_total": _a_float(costo_total),
        "precio_venta": _a_float(precio_venta),
        "ganancia": _a_float(ganancia),
    }

    (conectar_db().table("impresiones").update(cambios).eq("id", _a_int(registro_id)).execute())


def cambiar_pago_venta(registro_id, precio, pagado, vinculada=False):
    db = db_pedidos() if vinculada else conectar_db()
    respuesta = (
        db.table("impresiones")
        .update({"pago_validado": not pagado})
        .eq("id", int(registro_id))
        .eq("persona", "Venta")
        .eq("precio_venta", float(precio))
        .eq("pago_validado", pagado)
        .execute()
    )
    return bool(respuesta.data)


def eliminar_impresion(registro_id):
    (conectar_db().table("impresiones").delete().eq("id", _a_int(registro_id)).execute())
