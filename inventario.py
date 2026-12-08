import pandas as pd
from conexion import _a_float, conectar_db, leer_supabase
from utilidades import numero_seguro


def cargar_inventario():
    respuesta = leer_supabase(
        conectar_db()
        .table("inventario_filamento")
        .select("*")
        .order("fecha_compra", desc=False)
        .order("id", desc=False)
    )

    columnas = [
        "id",
        "fecha_compra",
        "material",
        "color",
        "marca",
        "rollos_comprados",
        "gramos_por_rollo",
        "gramos_iniciales",
        "gramos_disponibles",
        "precio_total",
        "nota",
        "created_at",
    ]
    df = pd.DataFrame(respuesta.data or [], columns=columnas)
    if not df.empty:
        df["fecha_compra"] = pd.to_datetime(df["fecha_compra"])
    return df


def precio_promedio_compras(inventario, hasta):
    if inventario.empty:
        return None
    precios = pd.to_numeric(inventario["precio_total"], errors="coerce")
    gramos = pd.to_numeric(inventario["gramos_iniciales"], errors="coerce")
    compras = precios.gt(0) & gramos.gt(0) & inventario["fecha_compra"].dt.date.le(hasta)
    if not compras.any():
        return None
    return precios[compras].sum() * 1000 / gramos[compras].sum()


def cargar_movimientos_inventario(limite=300):
    respuesta = leer_supabase(
        conectar_db().table("movimientos_inventario").select("*").order("id", desc=True).limit(limite)
    )
    columnas = [
        "id",
        "fecha",
        "tipo",
        "inventario_id",
        "impresion_id",
        "material",
        "color",
        "cantidad_g",
        "detalle",
    ]
    df = pd.DataFrame(respuesta.data or [], columns=columnas)
    if not df.empty and "fecha" in df.columns:
        df["fecha"] = pd.to_datetime(df["fecha"])
    return df


def agregar_filamento(
    fecha_compra, material, color, rollos, gramos_por_rollo, precio_total=0, marca="", nota=""
):
    material = str(material).strip().upper()
    color = str(color).strip().upper()
    total_g = _a_float(rollos) * _a_float(gramos_por_rollo)

    fila = {
        "fecha_compra": fecha_compra,
        "material": material,
        "color": color,
        "marca": str(marca or "").strip(),
        "rollos_comprados": _a_float(rollos),
        "gramos_por_rollo": _a_float(gramos_por_rollo),
        "gramos_iniciales": total_g,
        "gramos_disponibles": total_g,
        "precio_total": _a_float(precio_total),
        "nota": str(nota or "").strip(),
    }

    respuesta = conectar_db().table("inventario_filamento").insert(fila).execute()

    if not respuesta.data:
        raise RuntimeError("No se pudo agregar el filamento al inventario.")

    inventario_id = int(respuesta.data[0]["id"])

    conectar_db().table("movimientos_inventario").insert(
        {
            "tipo": "compra",
            "inventario_id": inventario_id,
            "impresion_id": None,
            "material": material,
            "color": color,
            "cantidad_g": total_g,
            "detalle": f"Compra de {rollos:g} rollo(s)",
        }
    ).execute()

    return inventario_id


def ajustar_stock_inventario(inventario_id, nuevo_stock_g, detalle="Ajuste manual"):
    inventario = cargar_inventario()
    fila = inventario[inventario["id"] == int(inventario_id)]
    if fila.empty:
        raise ValueError("No encontré ese lote de filamento.")

    fila = fila.iloc[0]
    stock_anterior = numero_seguro(fila["gramos_disponibles"])
    nuevo_stock_g = max(0.0, _a_float(nuevo_stock_g))
    diferencia = nuevo_stock_g - stock_anterior

    (
        conectar_db()
        .table("inventario_filamento")
        .update({"gramos_disponibles": nuevo_stock_g})
        .eq("id", int(inventario_id))
        .execute()
    )

    if abs(diferencia) > 1e-9:
        conectar_db().table("movimientos_inventario").insert(
            {
                "tipo": "ajuste",
                "inventario_id": int(inventario_id),
                "impresion_id": None,
                "material": str(fila["material"]),
                "color": str(fila["color"]),
                "cantidad_g": diferencia,
                "detalle": str(detalle or "Ajuste manual"),
            }
        ).execute()


def stock_disponible(material, color, inventario_df=None):
    if inventario_df is None:
        inventario_df = cargar_inventario()
    if inventario_df.empty:
        return 0.0

    material = str(material).strip().upper()
    color = str(color).strip().upper()
    mask = inventario_df["material"].fillna("").str.upper().eq(material) & inventario_df["color"].fillna(
        ""
    ).str.upper().eq(color)
    return float(inventario_df.loc[mask, "gramos_disponibles"].fillna(0).sum())


def agrupar_necesidades_inventario(materiales_df):
    necesidades = {}
    if materiales_df is None or materiales_df.empty:
        return necesidades

    for _, fila in materiales_df.iterrows():
        material = str(fila.get("Material", "")).strip().upper()
        color = str(fila.get("Color", "")).strip().upper()
        total = numero_seguro(fila.get("Total a descontar", 0))
        if material and color and total > 0:
            clave = (material, color)
            necesidades[clave] = necesidades.get(clave, 0.0) + total
    return necesidades


def validar_stock(necesidades, inventario_df=None):
    if inventario_df is None:
        inventario_df = cargar_inventario()

    faltantes = []
    for (material, color), necesario in necesidades.items():
        disponible = stock_disponible(material, color, inventario_df)
        if disponible + 1e-9 < necesario:
            faltantes.append(
                {
                    "Material": material,
                    "Color": color,
                    "Necesario": necesario,
                    "Disponible": disponible,
                    "Faltan": necesario - disponible,
                }
            )
    return faltantes


def descontar_inventario(necesidades, impresion_id):
    inventario = cargar_inventario()

    # Validamos todo antes de tocar un solo gramo.
    faltantes = validar_stock(necesidades, inventario)
    if faltantes:
        detalle = "; ".join(
            f"{f['Material']} {f['Color']}: faltan {f['Faltan']:.0f} g" for f in faltantes
        )
        raise ValueError("Stock insuficiente. " + detalle)

    for (material, color), cantidad in necesidades.items():
        restante = float(cantidad)
        lotes = inventario[
            inventario["material"].fillna("").str.upper().eq(material)
            & inventario["color"].fillna("").str.upper().eq(color)
            & (inventario["gramos_disponibles"].fillna(0) > 0)
        ].sort_values(["fecha_compra", "id"])

        for _, lote in lotes.iterrows():
            if restante <= 1e-9:
                break

            disponible = numero_seguro(lote["gramos_disponibles"])
            usar = min(disponible, restante)
            nuevo_stock = disponible - usar

            (
                conectar_db()
                .table("inventario_filamento")
                .update({"gramos_disponibles": nuevo_stock})
                .eq("id", int(lote["id"]))
                .execute()
            )

            conectar_db().table("movimientos_inventario").insert(
                {
                    "tipo": "impresion",
                    "inventario_id": int(lote["id"]),
                    "impresion_id": int(impresion_id),
                    "material": material,
                    "color": color,
                    "cantidad_g": -usar,
                    "detalle": f"Consumo impresión #{impresion_id}",
                }
            ).execute()

            restante -= usar


def devolver_stock_impresion(impresion_id):
    respuesta = leer_supabase(
        conectar_db()
        .table("movimientos_inventario")
        .select("*")
        .eq("impresion_id", int(impresion_id))
        .eq("tipo", "impresion")
    )

    movimientos = respuesta.data or []
    for mov in movimientos:
        cantidad = abs(_a_float(mov.get("cantidad_g", 0)))
        inventario_id = mov.get("inventario_id")
        if not inventario_id or cantidad <= 0:
            continue

        lote_resp = leer_supabase(
            conectar_db()
            .table("inventario_filamento")
            .select("gramos_disponibles")
            .eq("id", int(inventario_id)),
            en_operacion=True,
        )
        if not lote_resp.data:
            continue

        stock_actual = _a_float(lote_resp.data[0]["gramos_disponibles"])
        (
            conectar_db()
            .table("inventario_filamento")
            .update({"gramos_disponibles": stock_actual + cantidad})
            .eq("id", int(inventario_id))
            .execute()
        )

        conectar_db().table("movimientos_inventario").insert(
            {
                "tipo": "devolucion",
                "inventario_id": int(inventario_id),
                "impresion_id": int(impresion_id),
                "material": mov.get("material", ""),
                "color": mov.get("color", ""),
                "cantidad_g": cantidad,
                "detalle": f"Devolución por eliminar impresión #{impresion_id}",
            }
        ).execute()
