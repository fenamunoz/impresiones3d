from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st
from constantes import AZUL, PERSONAS, VERDE
from cuentas import (
    calcular_saldo_caja,
    consumos_por_socio,
    efectos_gastos_por_persona,
    total_ventas_cobradas,
)
from pedidos import anticipos_abiertos, pedidos_guardados, ventas_por_pedido
from registros import cargar_gastos, cargar_impresiones, cargar_pagos
from utilidades import formatear_clp


def mostrar_resumen():
    st.subheader("📊 Resumen")

    impresiones = cargar_impresiones()
    pagos = cargar_pagos()
    gastos = cargar_gastos()

    # -----------------------------------------------------
    # CAJA ACUMULADA
    # -----------------------------------------------------

    pedidos = pedidos_guardados(detalle=True)
    ingresos_ventas_totales = (
        total_ventas_cobradas(impresiones)
        + anticipos_abiertos(pedidos)
        + sum(p["total"] for p in pedidos if p["fecha_pago"])
    )

    saldo_caja = calcular_saldo_caja(impresiones, pagos, gastos, pedidos)

    efectos_gastos_total = efectos_gastos_por_persona(gastos)

    # Por cobrar y a favor de socios se calculan con todo el historial
    por_cobrar_total = 0
    a_favor_total = 0
    saldos_socios = {}

    consumos_personal = consumos_por_socio(impresiones)
    for persona in PERSONAS:
        consumo_personal = consumos_personal[persona]

        pago_personal = pagos[pagos["persona"] == persona]["monto"].sum() if not pagos.empty else 0

        cargo_gastos = efectos_gastos_total[persona]["cargo"]

        adelanto_gastos = efectos_gastos_total[persona]["adelanto"]

        saldo_persona = (
            consumo_personal
            + cargo_gastos
            + pagos.loc[pagos["destinatario"] == persona, "monto"].sum()
            - pago_personal
            - adelanto_gastos
        )

        saldos_socios[persona] = saldo_persona
        if saldo_persona > 0:
            por_cobrar_total += saldo_persona
        elif saldo_persona < 0:
            a_favor_total += abs(saldo_persona)

    gastos_totales = gastos["monto"].sum() if not gastos.empty else 0

    st.write("### 💼 Caja común")

    caja1, caja2, caja3, caja4, caja5 = st.columns(5)

    with caja1:
        st.metric("💰 Saldo en caja", formatear_clp(saldo_caja))

    with caja2:
        st.metric("💳 Por cobrar a socios", formatear_clp(por_cobrar_total))

    with caja3:
        st.metric("↩️ A favor de socios", formatear_clp(a_favor_total))

    with caja4:
        st.metric("🛍️ Ventas cobradas", formatear_clp(ingresos_ventas_totales))

    with caja5:
        st.metric("💸 Gastos acumulados", formatear_clp(gastos_totales))

    st.caption(
        "Saldo en caja = pagos al fondo + ventas cobradas - gastos "
        "pagados directamente desde la caja común."
    )

    st.divider()

    # -----------------------------------------------------
    # FILTRO DE PERÍODO
    # -----------------------------------------------------

    periodo = st.selectbox(
        "Periodo", ["Todo", "Este mes", "Mes pasado", "Últimos 30 días", "Personalizado"]
    )

    hoy = date.today()
    fecha_inicio = None
    fecha_fin = None

    if periodo == "Este mes":
        fecha_inicio = date(hoy.year, hoy.month, 1)
        fecha_fin = hoy

    elif periodo == "Mes pasado":
        primer_dia_mes = date(hoy.year, hoy.month, 1)
        ultimo_dia_anterior = primer_dia_mes - timedelta(days=1)
        fecha_inicio = date(ultimo_dia_anterior.year, ultimo_dia_anterior.month, 1)
        fecha_fin = ultimo_dia_anterior

    elif periodo == "Últimos 30 días":
        fecha_inicio = hoy - timedelta(days=29)
        fecha_fin = hoy

    elif periodo == "Personalizado":
        f1, f2 = st.columns(2)

        with f1:
            fecha_inicio = st.date_input("Desde", value=hoy.replace(day=1), format="DD/MM/YYYY")

        with f2:
            fecha_fin = st.date_input("Hasta", value=hoy, format="DD/MM/YYYY")

    impresiones_periodo = impresiones.copy()
    pagos_periodo = pagos.copy()
    gastos_periodo = gastos.copy()

    if fecha_inicio is not None and fecha_fin is not None:
        if not impresiones_periodo.empty:
            impresiones_periodo = impresiones_periodo[
                (impresiones_periodo["fecha"].dt.date >= fecha_inicio)
                & (impresiones_periodo["fecha"].dt.date <= fecha_fin)
            ]

        if not pagos_periodo.empty:
            pagos_periodo = pagos_periodo[
                (pagos_periodo["fecha"].dt.date >= fecha_inicio)
                & (pagos_periodo["fecha"].dt.date <= fecha_fin)
            ]

        if not gastos_periodo.empty:
            gastos_periodo = gastos_periodo[
                (gastos_periodo["fecha"].dt.date >= fecha_inicio)
                & (gastos_periodo["fecha"].dt.date <= fecha_fin)
            ]

    ventas_periodo = ventas_por_pedido(impresiones, pedidos)
    if fecha_inicio and fecha_fin and not ventas_periodo.empty:
        ventas_periodo = ventas_periodo[ventas_periodo["fecha"].dt.date.between(fecha_inicio, fecha_fin)]

    st.write("### Desglose del período")
    st.caption(
        "Las ventas se agrupan por fecha de impresión o pedido y estado de pago actual. "
        "Los anticipos abiertos se incluyen en la caja acumulada."
    )
    pagadas = ventas_periodo["pago_validado"].fillna(False).eq(True)
    cobradas = ventas_periodo.loc[pagadas]
    pendientes = ventas_periodo.loc[~pagadas]
    col_pagadas, col_pendientes, col_gastos = st.columns(3)
    for columna, titulo, grupo in [
        (col_pagadas, "Ventas pagadas", cobradas),
        (col_pendientes, "Ventas pendientes de pago", pendientes),
    ]:
        with columna.container(border=True):
            precios = pd.to_numeric(grupo["precio_venta"], errors="coerce")
            costos = pd.to_numeric(grupo["costo_total"], errors="coerce")
            st.metric(titulo, formatear_clp(precios.sum()))
            st.caption(f"{len(grupo)} registros · Costo de venta {formatear_clp(costos.sum())}")
            if precios.isna().any() or costos.isna().any():
                st.caption("Totales parciales por datos faltantes de precio o costo.")
            else:
                st.write(f"**Margen bruto** · {formatear_clp(precios.sum() - costos.sum())}")

    categorias = gastos_periodo["categoria"].fillna("Sin categoría").replace("", "Sin categoría")
    por_categoria = gastos_periodo.groupby(categorias)["monto"].sum().sort_values(ascending=False)
    with col_gastos.container(border=True):
        st.metric("Gastos e insumos", formatear_clp(gastos_periodo["monto"].sum()))
        st.write(
            f"**Filamento / insumos** · {formatear_clp(por_categoria.get('Filamento / insumos', 0))}"
        )
        for categoria, monto in por_categoria.items():
            if categoria != "Filamento / insumos":
                st.write(f"{categoria} · {formatear_clp(monto)}")

    st.write("#### Costos de producción de todas las impresiones")
    st.caption(
        "Incluye ventas, impresiones personales y trabajos para Todos, según la fecha de impresión."
    )
    componentes = {
        "Material consumido": "costo_material",
        "Electricidad": "costo_electricidad",
        "Depreciación": "costo_depreciacion",
        "Costo registrado": "costo_total",
    }
    for columna, (nombre, campo) in zip(st.columns(4), componentes.items()):
        columna.metric(
            nombre, formatear_clp(pd.to_numeric(impresiones_periodo[campo], errors="coerce").sum())
        )
    costos_registrados = pd.to_numeric(impresiones_periodo["costo_total"], errors="coerce").fillna(0)
    destinos = impresiones_periodo["persona"]
    ventas_imp = destinos.eq("Venta").fillna(False)
    comunes_imp = destinos.eq("Todos").fillna(False)
    st.caption(
        f"Ventas · {formatear_clp(costos_registrados[ventas_imp].sum())}   |   "
        f"Personales · {formatear_clp(costos_registrados[~(ventas_imp | comunes_imp)].sum())}   |   "
        f"Todos · {formatear_clp(costos_registrados[comunes_imp].sum())}"
    )
    st.divider()

    efectos_periodo = efectos_gastos_por_persona(gastos_periodo)

    resumen = []

    consumos_periodo = consumos_por_socio(impresiones_periodo)
    for persona in PERSONAS:
        consumido_periodo = consumos_periodo[persona]

        pagado_periodo = (
            pagos_periodo[pagos_periodo["persona"] == persona]["monto"].sum()
            if not pagos_periodo.empty
            else 0
        )

        cargo_gasto_periodo = efectos_periodo[persona]["cargo"]

        adelanto_periodo = efectos_periodo[persona]["adelanto"]

        recibido_periodo = pagos_periodo.loc[pagos_periodo["destinatario"] == persona, "monto"].sum()
        movimiento_periodo = (
            consumido_periodo
            + cargo_gasto_periodo
            + recibido_periodo
            - pagado_periodo
            - adelanto_periodo
        )

        saldo_acumulado = saldos_socios[persona]

        resumen.append(
            {
                "Persona": persona,
                "Consumido periodo": consumido_periodo,
                "Gastos periodo": cargo_gasto_periodo,
                "Pagado periodo": pagado_periodo,
                "Recibido periodo": recibido_periodo,
                "Adelantos periodo": adelanto_periodo,
                "Movimiento periodo": movimiento_periodo,
                "Saldo acumulado": saldo_acumulado,
            }
        )

    df_resumen = pd.DataFrame(resumen)

    # -----------------------------------------------------
    # TARJETAS PERSONAS
    # -----------------------------------------------------

    st.write("### 👥 Cuenta de cada uno")
    st.caption(
        "El período muestra impresiones, gastos repartidos, "
        "pagos y adelantos. El consumo incluye un quinto de las impresiones para Todos. El saldo total considera todo el historial."
    )

    columnas = st.columns(len(PERSONAS))

    for i, persona in enumerate(PERSONAS):
        fila = df_resumen[df_resumen["Persona"] == persona].iloc[0]

        saldo_acumulado = fila["Saldo acumulado"]

        with columnas[i]:
            st.write(f"### {persona}")

            st.metric("Impresiones", formatear_clp(fila["Consumido periodo"]))

            st.metric("Gastos comunes", formatear_clp(fila["Gastos periodo"]))

            st.metric(
                "Pagado / adelantado", formatear_clp(fila["Pagado periodo"] + fila["Adelantos periodo"])
            )

            if fila["Recibido periodo"]:
                st.metric("Recibido de socios", formatear_clp(fila["Recibido periodo"]))

            if saldo_acumulado > 0:
                st.error("Saldo total: Debe " + formatear_clp(saldo_acumulado))

            elif saldo_acumulado < 0:
                st.success("Saldo total: A favor " + formatear_clp(abs(saldo_acumulado)))

            else:
                st.success("Saldo total: Al día ✅")

    # -----------------------------------------------------
    # GRÁFICO SUPERPUESTO
    # -----------------------------------------------------

    st.write("### 📊 Costo vs pagos del período")
    st.caption(
        "Azul = cargos del período (impresiones, gastos y pagos recibidos de socios). "
        "Verde = pagos y adelantos."
    )

    base = df_resumen.copy()

    base["Cargo periodo"] = base["Consumido periodo"] + base["Gastos periodo"] + base["Recibido periodo"]

    base["Pago efectivo periodo"] = base["Pagado periodo"] + base["Adelantos periodo"]

    base["AlturaTexto"] = base[["Cargo periodo", "Pago efectivo periodo"]].max(axis=1)

    def texto_movimiento(fila):
        valor = fila["Cargo periodo"] - fila["Pago efectivo periodo"]

        if valor > 0:
            return "Debe " + formatear_clp(valor)

        if valor < 0:
            return "A favor " + formatear_clp(abs(valor))

        return "Al día"

    base["Texto"] = base.apply(texto_movimiento, axis=1)

    barras_costo = (
        alt.Chart(base)
        .mark_bar(color=AZUL, size=68, opacity=0.80, cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(
            x=alt.X(
                "Persona:N",
                sort=PERSONAS,
                title=None,
                axis=alt.Axis(labelColor="white", titleColor="white", labelAngle=0),
            ),
            y=alt.Y(
                "Cargo periodo:Q",
                title="Monto ($)",
                axis=alt.Axis(labelColor="white", titleColor="white", gridColor="#374151"),
            ),
            tooltip=["Persona:N", alt.Tooltip("Cargo periodo:Q", title="Cargos", format=",.0f")],
        )
    )

    barras_pago = (
        alt.Chart(base)
        .mark_bar(color=VERDE, size=42, opacity=0.95, cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(
            x=alt.X("Persona:N", sort=PERSONAS),
            y=alt.Y("Pago efectivo periodo:Q"),
            tooltip=[
                "Persona:N",
                alt.Tooltip("Pago efectivo periodo:Q", title="Pagos + adelantos", format=",.0f"),
            ],
        )
    )

    etiquetas = (
        alt.Chart(base)
        .mark_text(dy=-10, color="white", fontSize=13, fontWeight="bold")
        .encode(x=alt.X("Persona:N", sort=PERSONAS), y=alt.Y("AlturaTexto:Q"), text="Texto:N")
    )

    grafico = (barras_costo + barras_pago + etiquetas).properties(height=360)

    st.altair_chart(grafico, use_container_width=True)

    # -----------------------------------------------------
    # VENTAS DEL PERÍODO
    # -----------------------------------------------------

    st.write("### 🛍️ Ventas")

    anticipos = [
        dict(
            Cliente=ped["cliente"],
            Producto=p["nombre"],
            Fecha=p["fecha_anticipo"],
            Monto=p["anticipadas"] * p["precio_unitario"],
        )
        for ped in pedidos
        for p in ped["productos_pedido"]
        if p.get("anticipadas")
        and (
            not fecha_inicio
            or not fecha_fin
            or fecha_inicio <= date.fromisoformat(p["fecha_anticipo"]) <= fecha_fin
        )
    ]
    if anticipos:
        st.write(
            "**Anticipos por imprimir · " + formatear_clp(sum(x["Monto"] for x in anticipos)) + "**"
        )
        st.caption("Ya incluidos en caja. Se incorporan a las ventas al imprimir.")
        st.dataframe(pd.DataFrame(anticipos), hide_index=True)
    st.caption(
        "Cada impresión aparece con su precio y estado de cobro. Los pedidos cobrados completos antes de este cambio conservan su registro original."
    )

    total_ventas = ventas_periodo["precio_venta"].sum() if not ventas_periodo.empty else 0

    costo_ventas = ventas_periodo["costo_total"].sum() if not ventas_periodo.empty else 0

    ganancia_ventas = ventas_periodo["ganancia"].sum() if not ventas_periodo.empty else 0

    cantidad_ventas = len(ventas_periodo)

    v1, v2, v3, v4 = st.columns(4)

    with v1:
        st.metric("Ventas", cantidad_ventas)

    with v2:
        st.metric("Monto vendido", formatear_clp(total_ventas))

    with v3:
        st.metric("Costo", formatear_clp(costo_ventas))

    with v4:
        st.metric("Ganancia", formatear_clp(ganancia_ventas))

    st.write("#### Detalle de ventas")
    if ventas_periodo.empty:
        st.info("No hay ventas en el período seleccionado.")
    else:
        cobrado = total_ventas_cobradas(ventas_periodo)
        cobros, por_cobrar = st.columns(2)
        with cobros.container(border=True):
            st.metric("🟢 Cobrado de las ventas", formatear_clp(cobrado))
        with por_cobrar.container(border=True):
            st.metric("🟠 Pendiente de cobro", formatear_clp(total_ventas - cobrado))
        if total_ventas > 0 and 0 <= cobrado <= total_ventas:
            avance = float(cobrado / total_ventas)
            st.progress(avance, text=f"{avance:.1%} cobrado de {formatear_clp(total_ventas)} vendidos")
        filtro_cobro = st.segmented_control(
            "Estado de pago",
            ["Todos", "Pagado", "Pendiente de pago"],
            default="Todos",
            key="resumen_estado_venta",
        )
        detalle = ventas_periodo.sort_values(["fecha", "id"], ascending=False).copy()
        detalle["Pago"] = (
            detalle["pago_validado"]
            .eq(True)
            .fillna(False)
            .map({True: "Pagado", False: "Pendiente de pago"})
        )
        if filtro_cobro in ("Pagado", "Pendiente de pago"):
            detalle = detalle.loc[detalle["Pago"].eq(filtro_cobro)]
        if detalle.empty:
            st.info("No hay ventas con ese estado en el período seleccionado.")
        if not detalle.empty:
            st.caption("Selecciona una fila para ver la impresión en Historial.")
        st.dataframe(
            detalle[["id", "fecha", "modelo", "precio_venta", "costo_total", "ganancia", "Pago"]],
            column_config={
                "id": "ID",
                "fecha": st.column_config.DateColumn("Fecha", format="DD/MM/YYYY"),
                "modelo": "Modelo",
                "precio_venta": st.column_config.NumberColumn("Precio de venta", format="$ %d"),
                "costo_total": st.column_config.NumberColumn("Costo", format="$ %d"),
                "ganancia": st.column_config.NumberColumn("Ganancia", format="$ %d"),
            },
            hide_index=True,
            use_container_width=True,
            key="ventas_para_historial",
            selection_mode="single-row",
            on_select=lambda: _abrir_venta_historial(detalle["id"].tolist()),
        )


def _abrir_venta_historial(ids):
    filas = st.session_state["ventas_para_historial"]["selection"]["rows"]
    if filas and 0 <= filas[0] < len(ids):
        st.session_state["impresion_destacada"] = int(ids[filas[0]])
        st.session_state["pagina_activa"] = "📋 Historial"
