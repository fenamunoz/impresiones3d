import json
import re
from datetime import date

import pandas as pd
import streamlit as st

from bambu import fecha_bambu, salir_bambu
from constantes import DESTINOS, PERSONAS
from controles import marcar_purga_manual, seleccionar_destino
from impresiones import eliminar_impresion, guardar_impresion
from interfaz import ayuda_ui, indicador_ui
from inventario import (
    agrupar_necesidades_inventario,
    cargar_inventario,
    descontar_inventario,
    stock_disponible,
    validar_stock,
)
from makerworld import obtener_datos_makerworld
from pedidos import hoy_chile
from utilidades import (
    GENERICO,
    PALETA,
    cambiar_velocidad_impresion,
    elegir_filamento,
    formatear_clp,
    formatear_duracion,
    gramos_ui,
    numero_seguro,
    separar_duracion,
    stock_por_color,
)
from vista_pedidos import salir_del_producto


def mostrar_nueva(
    inventario_referencia,
    precio_filamento_kg,
    precio_impresora,
    vida_util_horas,
    consumo_impresora_w,
    precio_kwh,
):
    st.subheader("Nueva impresión")

    trabajo = st.session_state.get("bambu_activo")
    if trabajo:
        st.info(
            f"Bambu Lab · {gramos_ui(trabajo.get('weight'))} g informados. Revisa colores, gramos y tiempo estimado. Purga adicional inicial 0 %."
        )
        if str(trabajo.get("status")) != "2":
            st.warning(
                "Trabajo sin éxito confirmado. Corrige el consumo y la duración antes de guardar."
            )
        st.button("Volver a Bambu Lab", on_click=salir_bambu)
    activo = st.session_state.get("producto_activo")
    if trabajo and "_pedido_revisado" in trabajo:
        activo = trabajo["_pedido_revisado"]
        st.session_state["producto_activo"] = activo
        st.session_state["destino"] = activo["destino"]
    unidades = 1
    if activo:
        st.info(f"Pedido #{activo['pedido']} · {activo['cliente']} · {activo['nombre']}")
        if activo.get("indicaciones"):
            st.text(f"Indicaciones del pedido: {activo['indicaciones']}")
        if not trabajo:
            st.button("Volver al pedido", on_click=salir_del_producto)
        unidades = st.number_input(
            "Unidades de este producto que salen de esta impresión",
            min_value=1,
            max_value=activo.get("anticipadas") or activo["pendientes"],
            key=f"unidades_{activo['solicitud']}",
        )
        st.caption("Ingresa el tiempo y los gramos totales de esta tanda.")
    link = st.text_input(
        value=activo["link"]
        if activo
        else (st.session_state.get("link_calculado", "") if trabajo else ""),
        disabled=bool(activo),
        key=f"link_{activo['solicitud']}" if activo else "link_modelo",
        label="Link del modelo",
        placeholder="Pega aquí el link de MakerWorld...",
    )

    st.write("**¿Para quién es?**")

    if "destino" not in st.session_state:
        st.session_state["destino"] = None

    columnas_personas = st.columns(len(DESTINOS))
    precio_venta = 0

    for columna, nombre in zip(columnas_personas, DESTINOS):
        with columna:
            seleccionado = st.session_state["destino"] == nombre

            st.button(
                nombre,
                type="primary" if seleccionado else "secondary",
                use_container_width=True,
                key=f"persona_{nombre}",
                disabled=bool(activo),
                on_click=seleccionar_destino,
                args=(nombre,),
            )

            if not activo and nombre == "Venta" and st.session_state["destino"] == "Venta":
                precio_venta = st.number_input(
                    "Precio de venta",
                    min_value=0,
                    value=0,
                    step=1000,
                    label_visibility="collapsed",
                    key="precio_venta_inline",
                )

    venta = None
    if not activo and st.session_state.get("destino") == "Venta":
        from ventas_ui import venta_nueva
        venta = venta_nueva(trabajo)
        if venta is None:
            return
        if not precio_venta:
            st.caption("Ingresa el precio de venta debajo de Venta.")
        if trabajo and not re.match(r"^https?://",link.strip(),re.I):
            st.info("Agrega el link del modelo arriba para crear el pedido.")

    if activo and activo.get("destino") == "Venta":
        precio_venta = st.number_input(
            "Monto de venta de esta impresión ($)",
            min_value=0,
            step=100,
            value=int(activo.get("precio_unitario") or 0) * unidades,
            disabled=bool(activo.get("anticipadas")),
            key=f"precio_imp_{activo['solicitud']}_{unidades}",
            help="Monto de toda esta tanda, incluidas las unidades que seleccionaste.",
        )
        if activo.get("anticipadas"):
            st.caption("Pago anticipado. Esta tanda quedará pagada automáticamente.")
        if activo.get("fecha_pago"):
            ayuda_ui("Este pedido ya se cobró completo. El precio queda como detalle de la impresión.")

    destino = st.session_state["destino"]

    if trabajo:
        st.session_state["link_calculado"] = link.strip()
    elif st.button("Calcular", type="primary"):
        if not link:
            st.error("Primero pega un link de MakerWorld.")

        elif destino is None:
            st.error("Selecciona para quién es la impresión.")

        else:
            try:
                with st.spinner("Leyendo MakerWorld..."):
                    resultado = obtener_datos_makerworld(link)

                st.session_state["resultado"] = resultado
                st.session_state["link_calculado"] = link

                plan = []
                indicaciones = (activo or {}).get("indicaciones", "").strip()
                solicitado = re.sub(r"^COLOR\s*:\s*", "", indicaciones.upper()).strip()
                solicitado = {"ROSA": "ROSADO", "NARANJA": "NARANJO"}.get(solicitado, solicitado)
                colores_inv = (
                    set(inventario_referencia["color"])
                    if inventario_referencia is not None and not inventario_referencia.empty
                    else set()
                )
                es_color = solicitado in (set(PALETA) | colores_inv)
                for filamento in resultado["filamentos"]:
                    material_original = str(filamento.get("Material", "PLA")).upper()
                    color_original = str(filamento.get("Color", "SIN COLOR")).upper()
                    plan.append(
                        {
                            "Material": "PLA",
                            "Color": (
                                solicitado
                                if es_color and len(resultado["filamentos"]) == 1
                                else ""
                                if indicaciones
                                else color_original
                            ),
                            "Material original": material_original,
                            "Color original": color_original,
                            "Gramos modelo": numero_seguro(filamento.get("Gramos", 0)),
                            "Purga extra": 0.0,
                        }
                    )
                st.session_state["materiales_plan"] = pd.DataFrame(plan)
                st.session_state["materiales_editor_version"] = (
                    st.session_state.get("materiales_editor_version", 0) + 1
                )
                # Nueva impresión: volvemos a la purga automática sugerida.
                st.session_state["purga_manual"] = False
                st.session_state.pop("purga_pct", None)
                st.session_state.pop("purga_sugerida_anterior", None)

            except Exception as error:
                st.error(f"No pude leer el modelo: {error}")

    if "resultado" in st.session_state:
        resultado = st.session_state["resultado"]
        destino_actual = destino
        precio_venta_actual = precio_venta

        st.divider()
        st.subheader(resultado["modelo"])
        st.caption(f"Perfil: {resultado['perfil']}")
        st.write("## Datos de impresión")

        horas_iniciales, minutos_iniciales = separar_duracion(resultado["horas"])

        inventario_actual = (
            inventario_referencia if inventario_referencia is not None else cargar_inventario()
        )
        plan_df = st.session_state.get("materiales_plan", pd.DataFrame()).copy()

        # Conservamos siempre la referencia original de MakerWorld para que,
        # aunque el usuario cambie los colores, pueda ver qué estaba reemplazando.
        # También cubre sesiones abiertas antes de esta versión de la app.
        if not plan_df.empty:
            originales_mw = pd.DataFrame(resultado.get("filamentos", []))
            if "Material original" not in plan_df.columns:
                plan_df["Material original"] = [
                    str(originales_mw.iloc[i].get("Material", "PLA")).upper()
                    if i < len(originales_mw)
                    else str(plan_df.iloc[i].get("Material", "PLA")).upper()
                    for i in range(len(plan_df))
                ]
            if "Color original" not in plan_df.columns:
                plan_df["Color original"] = [
                    str(originales_mw.iloc[i].get("Color", "SIN COLOR")).upper()
                    if i < len(originales_mw)
                    else str(plan_df.iloc[i].get("Color", "SIN COLOR")).upper()
                    for i in range(len(plan_df))
                ]

        if plan_df.empty:
            st.error("MakerWorld no entregó materiales para esta impresión.")
        else:
            # ---------------------------------------------------------
            stock = stock_por_color(inventario_actual)
            version = st.session_state.get("materiales_editor_version", 0)
            col_tiempo, col_colores, col_total = st.columns([1.1, 2.7, 1.25], vertical_alignment="top")

            col_horas, col_minutos = col_tiempo.columns(2)
            with col_horas:
                st.caption("⏱️ Horas")
                horas_editadas = st.number_input(
                    "Horas",
                    min_value=0,
                    value=horas_iniciales,
                    step=1,
                    key=f"nueva_imp_horas_{st.session_state['link_calculado']}",
                    label_visibility="collapsed",
                )

            with col_minutos:
                st.caption("Minutos")
                minutos_editados = st.number_input(
                    "Minutos",
                    min_value=0,
                    max_value=59,
                    value=minutos_iniciales,
                    step=1,
                    key=f"nueva_imp_minutos_{st.session_state['link_calculado']}",
                    label_visibility="collapsed",
                )

            link_modelo = st.session_state["link_calculado"]
            rapido = col_tiempo.toggle(
                "⚡ Velocidad ridículamente rápido",
                key=f"modo_rapido_{link_modelo}",
                on_change=cambiar_velocidad_impresion,
                args=(link_modelo,),
                help="Estima la duración al 166 %. Puedes ajustar los minutos mostrados antes de guardar.",
            )
            tiempo_editado = horas_editadas + minutos_editados / 60
            if rapido:
                normal = st.session_state[f"duracion_normal_{link_modelo}"]
                col_tiempo.caption(f"Tiempo en modo normal: {formatear_duracion(normal / 60)}")

            with col_colores:
                st.caption("🧵 Colores / filamentos")
                filas_reales = []
                quitar = None
                for i, fila in enumerate(plan_df.to_dict("records")):
                    clave = f"filamento_{version}_{i}"
                    original = fila.get("Color original") or "Sin especificar"
                    st.caption(
                        f"Filamento {i + 1} · Origen: {original} ({fila.get('Material original', '')})"
                    )
                    material, color = elegir_filamento(
                        stock, clave, fila["Material"], fila["Color"], inventario_actual
                    )
                    gramos = st.number_input(
                        "Gramos del modelo",
                        min_value=0.0,
                        value=numero_seguro(fila["Gramos modelo"]),
                        key=clave + "_g",
                    )
                    filas_reales.append(
                        {**fila, "Material": material, "Color": color, "Gramos modelo": gramos}
                    )
                    if len(plan_df) > 1 and st.button("Quitar filamento", key=clave + "_quitar"):
                        quitar = i
                agregar = st.button("Añadir filamento")
                if quitar is not None or agregar:
                    if agregar:
                        filas_reales.append(
                            {
                                "Material": "",
                                "Color": "",
                                "Material original": "",
                                "Color original": "",
                                "Gramos modelo": 0.0,
                            }
                        )
                    else:
                        filas_reales.pop(quitar)
                    st.session_state["materiales_plan"] = pd.DataFrame(filas_reales)
                    st.session_state["materiales_editor_version"] = version + 1
                    st.rerun()
            materiales_reales = pd.DataFrame(filas_reales)
            filas_sin_color = sum(not fila["Color"] for fila in filas_reales)

            # ---------------------------------------------------------
            # Purga automática: 5% si finalmente se usa un solo color,
            # 10% si se usan dos o más. Siempre editable.
            # ---------------------------------------------------------
            seleccionados_validos = (
                materiales_reales[
                    (materiales_reales["Material"].astype(str).str.len() > 0)
                    & (materiales_reales["Color"].astype(str).str.len() > 0)
                ]
                if not materiales_reales.empty
                else pd.DataFrame()
            )

            combinaciones_usadas = (
                seleccionados_validos[["Material", "Color"]].drop_duplicates()
                if not seleccionados_validos.empty
                else pd.DataFrame()
            )

            purga_sugerida = 5.0 if len(combinaciones_usadas) <= 1 else 10.0

            if "purga_manual" not in st.session_state:
                st.session_state["purga_manual"] = False

            sugerida_anterior = st.session_state.get("purga_sugerida_anterior")
            if "purga_pct" not in st.session_state or (
                not st.session_state.get("purga_manual", False) and sugerida_anterior != purga_sugerida
            ):
                st.session_state["purga_pct"] = purga_sugerida

            st.session_state["purga_sugerida_anterior"] = purga_sugerida

            peso_modelo = (
                float(materiales_reales["Gramos modelo"].fillna(0).sum())
                if not materiales_reales.empty
                else 0.0
            )

            purga_pct = st.session_state.get("purga_pct", purga_sugerida)
            purga_total = peso_modelo * purga_pct / 100
            consumo_total = peso_modelo + purga_total

            # Separamos el costo del material que queda en la pieza del costo
            # correspondiente a la purga. El costo_material total sigue incluyendo ambos.
            costo_material_modelo = peso_modelo / 1000 * precio_filamento_kg
            costo_purga = purga_total / 1000 * precio_filamento_kg
            costo_material = costo_material_modelo + costo_purga

            costo_electricidad = tiempo_editado * consumo_impresora_w / 1000 * precio_kwh
            costo_depreciacion = tiempo_editado * precio_impresora / vida_util_horas
            costo_total = costo_material + costo_electricidad + costo_depreciacion

            # La purga vive junto a la elección de colores, porque forma parte
            # de la decisión de material. A la derecha dejamos solo el costo total.
            with col_colores:
                purga_col, consumo_col = st.columns([1.05, 1.35])
                with purga_col:
                    st.number_input(
                        "Purga estimada (%)",
                        min_value=0.0,
                        max_value=300.0,
                        step=1.0,
                        key="purga_pct",
                        on_change=marcar_purga_manual,
                        help=(
                            f"Sugerencia automática actual: {purga_sugerida:.0f}% "
                            "(5% un color / 10% multicolor). Puedes editarla."
                        ),
                    )
                with consumo_col:
                    st.caption("Consumo de filamento")
                    st.markdown(
                        f"**{gramos_ui(peso_modelo)} g modelo + "
                        f"{gramos_ui(purga_total)} g purga = {gramos_ui(consumo_total)} g**"
                    )

            with col_total:
                st.caption("💰 Costo total")
                st.markdown(f"## {formatear_clp(costo_total)}")

            # El number_input puede haber cambiado en esta misma ejecución;
            # recalculamos con el valor definitivo.
            purga_pct = numero_seguro(st.session_state.get("purga_pct", purga_sugerida))
            purga_total = peso_modelo * purga_pct / 100
            consumo_total = peso_modelo + purga_total

            # Repartimos la purga proporcionalmente entre los colores elegidos.
            if not materiales_reales.empty:
                materiales_reales["Purga extra"] = 0.0
                if peso_modelo > 0:
                    materiales_reales["Purga extra"] = (
                        materiales_reales["Gramos modelo"] / peso_modelo * purga_total
                    )
                materiales_reales["Total a descontar"] = (
                    materiales_reales["Gramos modelo"] + materiales_reales["Purga extra"]
                )

                materiales_reales.loc[materiales_reales["Material"] == GENERICO, "Total a descontar"] = (
                    0.0
                )

            necesidades = agrupar_necesidades_inventario(materiales_reales)
            faltantes = validar_stock(necesidades, inventario_actual)

            # ---------------------------------------------------------
            with st.expander("🎨 Usar un solo color para toda la impresión"):
                material_unico, color_unico = elegir_filamento(
                    stock, f"unico_{version}", inventario_actual=inventario_actual
                )
                if st.button("Aplicar a todos", disabled=not color_unico):
                    nuevo_plan = materiales_reales.copy()
                    nuevo_plan["Material"] = material_unico
                    nuevo_plan["Color"] = color_unico
                    st.session_state["materiales_plan"] = nuevo_plan
                    st.session_state["materiales_editor_version"] = version + 1
                    st.rerun()

            # Revisión compacta de stock.
            # ---------------------------------------------------------
            if filas_sin_color:
                st.warning(
                    "⚠️ Selecciona un color disponible para todas las filas antes "
                    "de guardar la impresión."
                )

            if necesidades:
                resumen_stock = []
                for (material, color), necesario in necesidades.items():
                    disponible = stock_disponible(material, color, inventario_actual)
                    resumen_stock.append(
                        {
                            "Color": f"{color} ({material})",
                            "Necesario": necesario,
                            "Disponible": disponible,
                            "Quedaría": disponible - necesario,
                        }
                    )

                with st.expander("📦 Revisar stock después de esta impresión", expanded=bool(faltantes)):
                    st.dataframe(
                        pd.DataFrame(resumen_stock),
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Necesario": st.column_config.NumberColumn(format="%.0f g"),
                            "Disponible": st.column_config.NumberColumn(format="%.0f g"),
                            "Quedaría": st.column_config.NumberColumn(format="%.0f g"),
                        },
                    )

            if faltantes:
                for f in faltantes:
                    st.error(
                        f"⚠️ No alcanza {f['Color']} ({f['Material']}): "
                        f"necesitas {f['Necesario']:.0f} g y hay "
                        f"{f['Disponible']:.0f} g. Faltan {f['Faltan']:.0f} g."
                    )

            # El desglose queda disponible sin ocupar espacio permanentemente.
            with st.expander("💰 Ver desglose de costos"):
                d1, d2, d3, d4 = st.columns(4)
                with d1:
                    if indicador_ui(
                        st,
                        "🧵 Material del modelo",
                        formatear_clp(costo_material_modelo),
                        "nuevo_costo_material_modelo",
                    ):
                        st.caption(
                            f"{gramos_ui(peso_modelo)} g × {formatear_clp(precio_filamento_kg)}/kg"
                        )
                with d2:
                    if indicador_ui(
                        st,
                        "⚡ Electricidad",
                        formatear_clp(costo_electricidad),
                        "nuevo_costo_electricidad",
                    ):
                        st.caption(
                            f"{formatear_duracion(tiempo_editado)} · {consumo_impresora_w} W · {formatear_clp(precio_kwh)}/kWh"
                        )
                with d3:
                    if indicador_ui(
                        st,
                        "🖨️ Depreciación",
                        formatear_clp(costo_depreciacion),
                        "nuevo_costo_depreciacion",
                    ):
                        st.caption(
                            f"{formatear_clp(precio_impresora)} / {vida_util_horas} h × {formatear_duracion(tiempo_editado)}"
                        )
                with d4:
                    if indicador_ui(
                        st, "🗑️ Costo de purga", formatear_clp(costo_purga), "nuevo_costo_purga"
                    ):
                        st.caption(
                            f"{gramos_ui(purga_total)} g × {formatear_clp(precio_filamento_kg)}/kg"
                        )

            ganancia = 0 if destino_actual == "Todos" else precio_venta_actual - costo_total
            if destino_actual == "Todos":
                st.caption(
                    f"Costo compartido entre los cinco: {formatear_clp(costo_total / len(PERSONAS))} por persona (aprox.)."
                )
            if not activo or destino_actual == "Venta":
                if indicador_ui(st, "📈 Ganancia estimada", formatear_clp(ganancia), "nuevo_ganancia"):
                    st.caption(
                        f"Venta {formatear_clp(precio_venta_actual)} − costo {formatear_clp(costo_total)}"
                    )

            st.divider()
            fecha_impresion = st.date_input(
                "Fecha",
                value=(fecha_bambu(trabajo.get("startTime")) or hoy_chile())
                if trabajo
                else date.today(),
                format="DD/MM/YYYY",
            )

            if st.button(
                (f"💾 Guardar y marcar {unidades} u. impresas en pedido #{activo['pedido']}"
                 if trabajo and activo else "💾 Guardar impresión"),
                type="primary",
                disabled=(
                    bool(faltantes)
                    or (venta is not None and (not precio_venta_actual or not re.match(r"^https?://",st.session_state.get("link_calculado",""),re.I)))
                    or not destino_actual
                    or (bool(trabajo) and tiempo_editado <= 0)
                    or peso_modelo <= 0
                    or filas_sin_color > 0
                ),
            ):
                # Revalidamos justo antes de guardar por si otra persona usó stock.
                inventario_ultimo = cargar_inventario()
                faltantes_ultimo = validar_stock(necesidades, inventario_ultimo)

                if faltantes_ultimo:
                    st.error("El stock cambió antes de guardar. Revisa nuevamente el inventario.")
                else:
                    materiales_json = json.dumps(
                        materiales_reales.fillna("").to_dict(orient="records"), ensure_ascii=False
                    )

                    try:
                        impresion_id = guardar_impresion(
                            fecha_impresion.isoformat(),
                            destino_actual,
                            st.session_state["link_calculado"],
                            resultado["modelo"],
                            resultado["perfil"],
                            tiempo_editado,
                            peso_modelo,
                            materiales_json,
                            costo_material,
                            costo_electricidad,
                            costo_depreciacion,
                            costo_total,
                            precio_venta_actual,
                            ganancia,
                            venta=venta,
                            producto_activo=activo,
                            unidades=unidades,
                            necesidades=necesidades,
                            tarea_bambu=str(trabajo["id"]) if trabajo else None,
                        )

                    except Exception as exc:
                        st.error(
                            f"No se pudo confirmar la impresión. Revisa el pedido antes de reintentar. {exc}"
                        )
                        st.stop()
                    try:
                        if necesidades and not activo and not trabajo and not venta:
                            descontar_inventario(necesidades, impresion_id)
                    except Exception:
                        # Si falla el descuento, quitamos la impresión recién creada
                        # para no dejar un registro que no consumió inventario.
                        eliminar_impresion(impresion_id)
                        raise

                    st.session_state["mensaje"] = (
                        f"Impresión #{impresion_id} guardada para {destino_actual} "
                        + ("· stock actualizado ✅" if necesidades else "· sin descuento de stock ✅")
                    )

                    if venta:
                        st.session_state.pop("_venta_uuid", None)
                        st.session_state["mensaje"] += f" · Pedido creado para {venta['cliente']}"
                    if trabajo and activo:
                        st.session_state["mensaje"] += (
                            f" · Pedido #{activo['pedido']} · {activo['nombre']} · {unidades} u. impresas"
                        )
                    if trabajo:
                        st.session_state["volver_bambu"] = True
                    elif activo:
                        st.session_state.pop("producto_activo", None)
                        st.session_state["volver_a_pedidos"] = True
                    for clave in ["resultado", "materiales_plan"]:
                        st.session_state.pop(clave, None)
                    st.rerun()
