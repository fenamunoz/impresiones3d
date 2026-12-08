from calendar import monthrange
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import streamlit as st

from constantes import AZUL, FONDO, PERSONAS, VERDE
from cuentas import (
    calcular_saldo_caja,
    consumos_por_socio,
    efectos_gastos_por_persona,
    personas_reparto_gasto,
    total_ventas_cobradas,
)
from interfaz import (
    ayuda_ui,
    coincide_ui,
    detalle_ui,
    indicador_ui,
    navegar_ui,
    ver_cliente_ui,
    ver_persona_ui,
)
from pedidos import anticipos_abiertos, pedidos_guardados, ventas_por_pedido
from registros import cargar_gastos, cargar_impresiones, cargar_pagos
from utilidades import formatear_clp


def mostrar_resumen():
    st.subheader("📊 Resumen general", anchor=False)
    st.caption("Caja, ventas, producción y cuentas de socios en un solo lugar.")
    _estilos_dashboard()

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

    st.subheader("💼 Caja común", anchor=False)
    st.caption("Saldos acumulados · no afectados por el filtro de período")

    columnas = st.columns(5)
    for col, (titulo, valor, clave) in zip(
        columnas,
        [
            ("Saldo en caja", saldo_caja, "caja"),
            ("Por cobrar a socios", por_cobrar_total, "debe"),
            ("A favor de socios", a_favor_total, "favor"),
            ("Ventas cobradas", ingresos_ventas_totales, "ventas"),
            ("Gastos acumulados", gastos_totales, "gastos"),
        ],
    ):
        tarjeta = (
            col.container(key="tarjeta_favor_cuotas", border=True, gap="xxsmall")
            if clave == "favor" else col
        )
        if indicador_ui(tarjeta, titulo, formatear_clp(valor), "caja_" + clave):
            if clave in ("debe", "favor"):
                lista = [
                    {"Persona": n, "Saldo": formatear_clp(abs(v))}
                    for n, v in saldos_socios.items()
                    if (v > 0 if clave == "debe" else v < 0)
                ]
                detalle_ui(titulo, pd.DataFrame(lista))
            elif clave == "gastos":
                detalle_ui(titulo, gastos)
            else:
                conceptos = {
                    "Impresiones cobradas": total_ventas_cobradas(impresiones),
                    "Anticipos abiertos": anticipos_abiertos(pedidos),
                    "Pedidos con cobro global": sum(p["total"] for p in pedidos if p["fecha_pago"]),
                }
                if clave == "caja":
                    conceptos["Pagos al fondo"] = pagos.loc[
                        pagos["destinatario"] == FONDO, "monto"
                    ].sum()
                    conceptos["Gastos de caja"] = -gastos.loc[
                        gastos["pagado_por"] == "Caja común", "monto"
                    ].sum()
                detalle_ui(
                    titulo,
                    pd.DataFrame(
                        [{"Concepto": k, "Monto": formatear_clp(v)} for k, v in conceptos.items()]
                    ),
                )
        if clave == "favor":
            with tarjeta:
                _cuotas_impresora_ui()
    st.divider()

    # -----------------------------------------------------
    # FILTRO DE PERÍODO
    # -----------------------------------------------------

    with st.expander("Filtrar actividad por período", icon=":material/filter_alt:"):
        periodo = st.selectbox(
            "Periodo",
            ["Todo", "Este mes", "Mes pasado", "Últimos 30 días", "Personalizado"],
            key="resumen_periodo",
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
                fecha_inicio = st.date_input(
                    "Desde", key="resumen_desde", value=hoy.replace(day=1), format="DD/MM/YYYY"
                )

            with f2:
                fecha_fin = st.date_input("Hasta", key="resumen_hasta", value=hoy, format="DD/MM/YYYY")

    if fecha_inicio and fecha_fin:
        if fecha_inicio > fecha_fin:
            st.warning("Revisa las fechas del período.")
            return
        st.caption(f"{fecha_inicio:%d/%m/%Y} – {fecha_fin:%d/%m/%Y}")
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

    st.subheader("📈 Actividad del período", anchor=False)
    ayuda_ui(
        "Las ventas se agrupan por fecha de impresión o pedido y estado de pago actual. Los anticipos abiertos se incluyen en caja."
    )
    pagadas = ventas_periodo["pago_validado"].fillna(False).eq(True)
    cobradas, pendientes = ventas_periodo.loc[pagadas], ventas_periodo.loc[~pagadas]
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
    monto_pagado = cobradas["precio_venta"].sum()
    monto_pendiente = pendientes["precio_venta"].sum()
    monto_anticipos = sum(x["Monto"] for x in anticipos)
    monto_cobrado = monto_pagado + monto_anticipos

    col_pagadas, col_anticipos, col_total, col_pendiente, col_gastos = st.columns(5)
    if indicador_ui(col_pagadas, "Ventas pagadas", formatear_clp(monto_pagado), "periodo_Pagado"):
        seleccionar_ventas_ui("Pagado")
    if indicador_ui(col_anticipos, "Anticipos por imprimir", formatear_clp(monto_anticipos), "periodo_anticipos"):
        st.session_state["ver_anticipos"] = not st.session_state.get("ver_anticipos", False)
    if indicador_ui(col_total, "Total cobrado de ventas", formatear_clp(monto_cobrado), "periodo_total_cobrado"):
        detalle_ui("Total cobrado de ventas", pd.DataFrame([
            {"Concepto": "Ventas pagadas", "Monto": formatear_clp(monto_pagado)},
            {"Concepto": "Anticipos por imprimir", "Monto": formatear_clp(monto_anticipos)},
            {"Concepto": "Total cobrado", "Monto": formatear_clp(monto_cobrado)},
        ]))
    if indicador_ui(col_pendiente, "Pendiente de cobro", formatear_clp(monto_pendiente), "periodo_Pendiente de pago"):
        seleccionar_ventas_ui("Pendiente de pago")
    if indicador_ui(col_gastos, "Gastos e insumos", formatear_clp(gastos_periodo["monto"].sum()), "periodo_Gastos"):
        detalle_ui("Gastos e insumos", gastos_periodo)

    if st.session_state.get("ver_anticipos"):
        with st.container(border=True):
            st.markdown("**Detalle de anticipos por imprimir**")
            if not anticipos:
                st.caption("No hay anticipos abiertos en el período.")
            for n, anticipo in enumerate(anticipos):
                c, d, e = st.columns([1, 3, 1])
                nombre = anticipo["Cliente"]
                c.button(nombre, key=f"ant_{n}", type="tertiary", on_click=ver_cliente_ui, args=(nombre,))
                d.text(f"{anticipo['Producto']} · {anticipo['Fecha']}")
                e.text(formatear_clp(anticipo["Monto"]))

    if ventas_periodo[["precio_venta", "costo_total"]].isna().any().any():
        st.caption("Totales parciales por datos faltantes de precio o costo.")
    total_periodo = ventas_periodo["precio_venta"].sum()
    if total_periodo > 0 and 0 <= monto_pagado <= total_periodo:
        avance = float(monto_pagado / total_periodo)
        st.progress(avance, text=f"{avance:.1%} cobrado de las ventas registradas (sin anticipos abiertos)")

    total_ventas = ventas_periodo["precio_venta"].sum() if not ventas_periodo.empty else 0

    costo_ventas = ventas_periodo["costo_total"].sum() if not ventas_periodo.empty else 0

    ganancia_ventas = ventas_periodo["ganancia"].sum() if not ventas_periodo.empty else 0

    cantidad_ventas = len(ventas_periodo)

    st.write("#### Resultado de ventas")
    for col, (titulo, valor) in zip(
        st.columns(4),
        [
            ("Ventas", str(cantidad_ventas)),
            ("Monto vendido", formatear_clp(total_ventas)),
            ("Costo de ventas", formatear_clp(costo_ventas)),
            ("Ganancia", formatear_clp(ganancia_ventas)),
        ],
    ):
        if indicador_ui(col, titulo, valor, "ventas_" + titulo):
            seleccionar_ventas_ui("Todos")
    if ventas_periodo.empty:
        st.info("No hay ventas en el período seleccionado.")
    elif st.session_state.get("resumen_detalle"):
        st.button(
            "Ocultar detalle ×",
            type="tertiary",
            on_click=st.session_state.update,
            args=({"resumen_detalle": False},),
        )
        consulta = st.text_input(
            "Buscar venta", placeholder="ID, modelo o cliente", key="buscar_ui_ventas"
        )
        filtro_cobro = st.segmented_control(
            "Estado de pago",
            ["Todos", "Pagado", "Pendiente de pago"],
            default=None if "resumen_estado_venta" in st.session_state else "Todos",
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
        if consulta.strip() and not detalle.empty:
            detalle = detalle.loc[
                detalle.apply(
                    lambda r: coincide_ui(consulta, [r["id"]], [r["modelo"], r["cliente_venta"]]), axis=1
                )
            ]
        if not detalle.empty and (
            detalle["precio_venta"].isna().any() or detalle["costo_total"].isna().any()
        ):
            st.warning("Totales parciales. Hay ventas sin precio o costo.")
        if detalle.empty:
            st.info("No hay ventas que coincidan con los filtros.")
        else:
            st.caption(
                f"{len(detalle)} registros · Costo {formatear_clp(detalle['costo_total'].sum())} · Margen {formatear_clp(detalle['precio_venta'].sum() - detalle['costo_total'].sum())}"
            )
            _mostrar_filas_ventas(detalle)

    st.write("#### Costos de producción de todas las impresiones")
    ayuda_ui(
        "Incluye ventas, impresiones personales y trabajos para Todos, según la fecha de impresión."
    )
    componentes = {
        "Material consumido": "costo_material",
        "Electricidad": "costo_electricidad",
        "Depreciación": "costo_depreciacion",
        "Costo registrado": "costo_total",
    }
    for columna, (nombre, campo) in zip(st.columns(4), componentes.items()):
        if indicador_ui(
            columna,
            nombre,
            formatear_clp(pd.to_numeric(impresiones_periodo[campo], errors="coerce").sum()),
            "prod_" + campo,
        ):
            detalle_ui(nombre, impresiones_periodo[["id", "fecha", "persona", "modelo", campo]])
    _graficos_actividad(cobradas, pendientes, impresiones_periodo, componentes)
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

    st.subheader("👥 Cuenta de cada uno", anchor=False)
    columnas = st.columns(len(PERSONAS))

    for i, persona in enumerate(PERSONAS):
        fila = df_resumen[df_resumen["Persona"] == persona].iloc[0]

        saldo_acumulado = fila["Saldo acumulado"]

        with columnas[i], st.container(border=True):
            st.button(
                f"**{persona}**",
                type="tertiary",
                key=f"socio_{persona}",
                on_click=ver_persona_ui,
                args=(persona,),
                help="Abrir historial personal",
            )
            cargos = fila["Consumido periodo"] + fila["Gastos periodo"] + fila["Recibido periodo"]
            abonos = fila["Pagado periodo"] + fila["Adelantos periodo"]
            st.progress(
                min(1.0, max(0.0, float(abonos / cargos))) if cargos > 0 else 0.0,
                text=f"{formatear_clp(abonos)} de {formatear_clp(cargos)}"
                if cargos > 0
                else "Sin cargos del período",
            )
            etiqueta = (
                "Debe " if saldo_acumulado > 0 else "A favor " if saldo_acumulado < 0 else "Al día"
            )
            if saldo_acumulado:
                etiqueta += formatear_clp(abs(saldo_acumulado))
            if st.button(
                etiqueta, key=f"cuenta_{persona}", type="tertiary", help="Ver movimientos acumulados"
            ):
                cuenta_ui(persona, impresiones, gastos, pagos, saldo_acumulado)
    ayuda_ui(
        "La barra compara pagos y adelantos con los cargos del período. El saldo considera todo el historial. Selecciona el saldo para ver sus movimientos."
    )
    # -----------------------------------------------------
    # GRÁFICO SUPERPUESTO
    # -----------------------------------------------------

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
        .mark_bar(color=AZUL, size=48, opacity=0.80, cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(
            x=alt.X(
                "Persona:N",
                sort=PERSONAS,
                title=None,
                axis=alt.Axis(labelAngle=0),
            ),
            y=alt.Y(
                "Cargo periodo:Q",
                title="Monto ($)",
                axis=alt.Axis(format="~s", gridOpacity=0.22),
            ),
            tooltip=["Persona:N", alt.Tooltip("Cargo periodo:Q", title="Cargos", format=",.0f")],
        )
    )

    barras_pago = (
        alt.Chart(base)
        .mark_bar(color=VERDE, size=30, opacity=0.95, cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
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
        .mark_text(dy=-10, fill="#ffffff", fontSize=14, fontWeight="bold")
        .encode(x=alt.X("Persona:N", sort=PERSONAS), y=alt.Y("AlturaTexto:Q"), text="Texto:N")
    )

    grafico = _grafico_blanco((barras_costo + barras_pago + etiquetas).properties(height=320))

    with st.container(border=True):
        st.markdown("**Cargos y pagos por socio**")
        st.caption(":blue[●] Cargos del período  ·  :green[●] Pagos y adelantos  ·  Etiquetas: diferencia del período")
        st.altair_chart(grafico, width="stretch", theme=None)



def _calendario_cuotas(hoy):
    """Seis vencimientos mensuales desde octubre de 2026; no confirma pagos."""
    fechas = []
    for i in range(6):
        mes_indice = 2026 * 12 + 9 + i
        anio, mes_cero = divmod(mes_indice, 12)
        mes = mes_cero + 1
        fechas.append(date(anio, mes, monthrange(anio, mes)[1]))
    futuras = [fecha for fecha in fechas if fecha >= hoy]
    return fechas, futuras


def _cuotas_impresora_ui():
    """Calendario compacto e informativo; no crea cargos ni registra pagos."""
    hoy = datetime.now(ZoneInfo("America/Santiago")).date()
    fechas, futuras = _calendario_cuotas(hoy)
    cuota_socio = 51666
    transcurridas = len(fechas) - len(futuras)
    meses = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")
    segmentos = "".join(
        f'<div style="flex:1;min-width:0;text-align:center" title="Cuota {i} · {fecha:%d/%m/%Y}">'
        f'<div style="height:6px;border-radius:3px;background:{"#60a5fa" if fecha < hoy else "#fb923c" if fecha == hoy else "#525252"}"></div>'
        f'<div style="font-size:.72rem;margin-top:3px;white-space:nowrap">{meses[fecha.month - 1]}</div>'
        f'<div style="font-size:.67rem;opacity:.75;white-space:nowrap">{fecha:%d/%m}</div></div>'
        for i, fecha in enumerate(fechas, 1)
    )
    if futuras:
        proxima = futuras[0]
        dias = (proxima - hoy).days
        aviso = "Vence hoy" if dias == 0 else "Falta 1 día" if dias == 1 else f"Faltan {dias} días"
        siguiente = (
            f'<div style="font-size:.78rem;opacity:.8">Próxima cuota · N° {transcurridas + 1}</div>'
            f'<div style="font-size:1.3rem;font-weight:700;line-height:1.15">{proxima:%d/%m/%Y}</div>'
            f'<div style="color:#fb923c;font-size:.8rem">{aviso}</div>'
        )
    else:
        siguiente = '<div style="font-size:.9rem;font-weight:700">Calendario finalizado</div>'
    with st.popover("Ver detalle cuotas de la impresora"):
        st.html(f"""
        <div style="font-family:inherit;line-height:1.3;display:flex;flex-direction:column;gap:10px;min-width:0">
          <div>
            <div style="font-size:.95rem;font-weight:600">🖨️ Cuotas de la impresora</div>
            <div style="font-size:1.4rem;font-weight:700;margin-top:3px">{transcurridas} de {len(fechas)} cuotas</div>
            <div style="font-size:.75rem;opacity:.75">Vencimientos transcurridos según calendario</div>
          </div>
          <div style="display:flex;gap:4px">{segmentos}</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;border-top:1px solid rgba(148,163,184,.25);padding-top:8px">
            <div><div style="font-size:.75rem;opacity:.8">Cuota mensual por socio</div>
              <div style="font-size:1.05rem;font-weight:700">{formatear_clp(cuota_socio)}</div></div>
            <div><div style="font-size:.75rem;opacity:.8">Monto futuro por socio</div>
              <div style="font-size:1.05rem;font-weight:700">{formatear_clp(cuota_socio * len(futuras))}</div></div>
          </div>
          <div style="font-size:.78rem">Cuotas por vencer: <strong>{len(futuras)}</strong></div>
          <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px;border-top:1px solid rgba(148,163,184,.25);padding-top:8px">
            <div>{siguiente}</div>
            <div style="font-size:.75rem;opacity:.8">Última cuota<br><strong>{fechas[-1]:%d/%m/%Y}</strong></div>
          </div>
          <div style="font-size:.72rem;opacity:.8">Solo calendario. Registra tus pagos manualmente en «Registrar pago».</div>
        </div>
        """)


def _estilos_dashboard():
    # Solo afecta a los indicadores del Resumen. Conserva sus callbacks.
    st.html("""<style>
    [class*="st-key-indicador_caja_"] button,
    [class*="st-key-indicador_periodo_"] button,
    [class*="st-key-indicador_ventas_"] button,
    [class*="st-key-indicador_prod_"] button {
        min-height: 90px; width: 100%; padding: .65rem .45rem;
        border: 1px solid rgba(148,163,184,.28); border-radius: 12px;
        background: rgba(148,163,184,.045); white-space: normal;
    }
    [class*="st-key-indicador_caja_"] button strong,
    [class*="st-key-indicador_periodo_"] button strong,
    [class*="st-key-indicador_ventas_"] button strong,
    [class*="st-key-indicador_prod_"] button strong {
        font-size: clamp(1rem,1.6vw,1.55rem); line-height: 1.35;
        font-variant-numeric: tabular-nums;
    }
    [class*="st-key-indicador_caja_caja"] button {border-top: 3px solid #60a5fa;}
    [class*="st-key-indicador_caja_debe"] button,
    [class*="st-key-indicador_periodo_Pendiente"] button {border-top: 3px solid #fb923c;}
    [class*="st-key-indicador_caja_favor"] button,
    [class*="st-key-indicador_caja_ventas"] button,
    [class*="st-key-indicador_periodo_total_cobrado"] button,
    [class*="st-key-indicador_periodo_Pagado"] button {border-top: 3px solid #22c55e;}
    [class*="st-key-indicador_caja_gastos"] button {border-top: 3px solid #a78bfa;}
    [class*="st-key-indicador_periodo_Gastos"] button {border-top: 3px solid #ef4444;}
    [class*="st-key-indicador_periodo_anticipos"] button {border-top: 3px solid #60a5fa;}
    .st-key-tarjeta_favor_cuotas {
        border: 1px solid rgba(148,163,184,.28);
        border-top: 3px solid #22c55e;
        border-radius: 12px;
        background: rgba(148,163,184,.045);
    }
    .st-key-tarjeta_favor_cuotas [class*="st-key-indicador_caja_favor"] button {
        border: 0; background: transparent; min-height: 64px;
        padding: .2rem .1rem;
    }
    .st-key-tarjeta_favor_cuotas [data-testid="stPopover"] {width: 100%;}
    .st-key-tarjeta_favor_cuotas [data-testid="stPopoverButton"] {
        width: 100%; border: 0; background: transparent; color: #93c5fd;
        padding: .15rem .1rem; min-height: 28px; white-space: normal;
    }
    .st-key-tarjeta_favor_cuotas [data-testid="stPopoverButton"] p {
        font-size: .76rem; line-height: 1.2;
    }
    </style>""")


def _datos_graficos(cobradas, pendientes, impresiones, componentes):
    """Usa los mismos datos filtrados que las tarjetas; no consulta la BD."""
    cobros = pd.DataFrame([
        {"Estado": "Pagado", "Monto": float(cobradas["precio_venta"].sum())},
        {"Estado": "Pendiente", "Monto": float(pendientes["precio_venta"].sum())},
    ])
    costos = pd.DataFrame([
        {"Concepto": nombre, "Monto": float(pd.to_numeric(impresiones[campo], errors="coerce").sum())}
        for nombre, campo in componentes.items() if campo != "costo_total"
    ])
    for df in (cobros, costos):
        df["Monto CLP"] = df["Monto"].map(formatear_clp)
    return cobros, costos


def _grafico_blanco(grafico):
    return (grafico.configure_view(stroke=None)
            .configure_axis(labelColor="white", titleColor="white", labelFont="Source Sans",
                            titleFont="Source Sans", labelFontSize=12,
                            titleFontSize=12, gridColor="#374151", domainColor="#6b7280",
                            tickColor="#6b7280")
            .configure_legend(labelColor="white", titleColor="white", labelFont="Source Sans",
                              titleFont="Source Sans", labelFontSize=13)
            .configure_title(color="white", font="Source Sans")
            .configure_text(color="#ffffff", font="Source Sans")
            .configure(background="transparent", font="Source Sans"))


def _graficos_actividad(cobradas, pendientes, impresiones, componentes):
    cobros, costos = _datos_graficos(cobradas, pendientes, impresiones, componentes)
    col_cobros, col_costos = st.columns(2)
    with col_cobros, st.container(border=True):
        st.markdown("**Estado de cobro de ventas**")
        st.caption("Según el estado de pago actual de las ventas del período.")
        total = float(cobros["Monto"].sum())
        pagado = float(cobros.loc[cobros["Estado"] == "Pagado", "Monto"].iloc[0])
        pendiente = float(cobros.loc[cobros["Estado"] == "Pendiente", "Monto"].iloc[0])
        colores = alt.Color("Estado:N", scale=alt.Scale(
            domain=["Pagado", "Pendiente"], range=["#22c55e", "#fb923c"]), legend=None)
        tooltip = ["Estado:N", alt.Tooltip("Monto CLP:N", title="Monto")]
        grafico_col, montos_col = st.columns([1.15, 1], vertical_alignment="center", gap="small")
        with grafico_col:
            if total > 0 and cobros["Monto"].ge(0).all():
                anillo = alt.Chart(cobros).mark_arc(innerRadius=54, outerRadius=83).encode(
                    theta=alt.Theta("Monto:Q", stack=True), color=colores, tooltip=tooltip)
                centro = pd.DataFrame({"Porcentaje": [f"{pagado / total:.0%}"], "Etiqueta": ["cobrado"]})
                cifra = alt.Chart(centro).mark_text(fill="#ffffff", fontSize=30, fontWeight="bold", dy=-9).encode(text="Porcentaje:N")
                texto = alt.Chart(centro).mark_text(fill="#ffffff", fontSize=14, dy=17).encode(text="Etiqueta:N")
                st.altair_chart(_grafico_blanco((anillo + cifra + texto).properties(height=220)), width="stretch", theme=None)
            elif cobros["Monto"].ne(0).any():
                barras = alt.Chart(cobros).mark_bar(cornerRadiusEnd=4).encode(
                    y=alt.Y("Estado:N", title=None, sort=["Pagado", "Pendiente"]),
                    x=alt.X("Monto:Q", title="Monto ($)"), color=colores, tooltip=tooltip)
                st.altair_chart(_grafico_blanco(barras.properties(height=220)), width="stretch", theme=None)
            else:
                st.info("Sin montos de ventas para el período.")
        with montos_col:
            st.markdown(":green[●] **Pagado**")
            st.subheader(f"{formatear_clp(pagado)}", anchor=False)
            st.markdown(":orange[●] **Pendiente**")
            st.subheader(f"{formatear_clp(pendiente)}", anchor=False)
        st.caption("Total de ventas registradas: " + formatear_clp(total))

    with col_costos, st.container(border=True):
        st.markdown("**Composición del costo de producción**")
        st.caption("Todas las impresiones: ventas, personales y para Todos.")
        orden = list(costos["Concepto"])
        if costos["Monto"].ne(0).any():
            barras = alt.Chart(costos).mark_bar(size=34, cornerRadiusEnd=5).encode(
                y=alt.Y("Concepto:N", title=None, sort=orden, axis=alt.Axis(labelLimit=160)),
                x=alt.X("Monto:Q", title="Monto ($)", axis=alt.Axis(format="~s", gridOpacity=.22)),
                color=alt.Color("Concepto:N", scale=alt.Scale(domain=orden, range=["#60a5fa", "#fbbf24", "#a78bfa"]), legend=None),
                tooltip=["Concepto:N", alt.Tooltip("Monto CLP:N", title="Monto")])
            st.altair_chart(_grafico_blanco(barras.properties(height=260)), width="stretch", theme=None)
        else:
            st.info("Sin costos de producción para el período.")
        st.caption("Suma de componentes: " + formatear_clp(costos["Monto"].sum()))


def _abrir_venta_historial(identificador):
    navegar_ui(
        "📋 Historial", {"impresion_destacada": identificador, "historial_activo": "🖨️ Impresiones"}
    )


def _mostrar_filas_ventas(detalle):
    anchos = [0.42, 0.5, 1.2, 4.1, 1.3, 1, 1, 1.5]
    titulos = ["ID", "Fecha", "Modelo", "Precio de venta", "Costo", "Ganancia", "Pago"]
    with st.container(border=True, gap="xxsmall"):
        for celda, titulo in zip(st.columns(anchos, gap="small")[1:], titulos):
            celda.markdown(f"**{titulo}**")
        for _, fila in detalle.iterrows():
            identificador = int(fila["id"])
            celdas = st.columns(anchos, gap="small", vertical_alignment="center")
            global_ui = bool(fila.get("es_pedido_global", False))
            cliente = fila.get("cliente_venta", "")
            cliente = str(cliente).strip() if pd.notna(cliente) else ""
            modelo = str(fila["modelo"])
            celdas[0].button(
                "↗",
                type="tertiary",
                key=f"ir_venta_{global_ui}_{identificador}",
                help="Ver pedido" if global_ui else f"Ver impresión #{identificador} en Historial",
                on_click=ver_cliente_ui if global_ui else _abrir_venta_historial,
                args=(cliente, identificador) if global_ui else (identificador,),
            )
            fecha = fila["fecha"]
            valores = [
                identificador,
                fecha.strftime("%d/%m/%Y") if pd.notna(fecha) else "—",
                modelo,
                *(
                    formatear_clp(fila[k]) if pd.notna(fila[k]) else "—"
                    for k in ("precio_venta", "costo_total", "ganancia")
                ),
                fila["Pago"],
            ]
            for indice, (celda, valor) in enumerate(zip(celdas[1:], valores)):
                if indice == 2 and cliente:
                    celda.button(
                        f"{modelo} ({cliente})",
                        key=f"cli_{global_ui}_{identificador}",
                        type="tertiary",
                        on_click=ver_cliente_ui,
                        args=(cliente,),
                        help="Ver pedidos del cliente",
                    )
                else:
                    celda.text(str(valor))


def seleccionar_ventas_ui(estado):
    st.session_state.update(resumen_detalle=True, resumen_estado_venta=estado, buscar_ui_ventas="")


@st.dialog("Cuenta personal", width="large")
def cuenta_ui(persona, impresiones, gastos, pagos, saldo):
    st.subheader(f"{persona} · Saldo acumulado {formatear_clp(saldo)}", anchor=False)
    ayuda_ui(
        "Los pagos se aplican al saldo general. Cada impresión para Todos se divide entre los socios."
    )
    filas = []
    for _, r in impresiones[impresiones["persona"].isin([persona, "Todos"])].iterrows():
        parte = len(PERSONAS) if r["persona"] == "Todos" else 1
        filas.append(
            (
                r["fecha"],
                f"#{r['id']} · {r['modelo']}" + (" · Todos" if parte > 1 else ""),
                r["costo_total"] / parte,
                0,
            )
        )
    for _, r in gastos.iterrows():
        grupo = personas_reparto_gasto(r)
        cargo = r["monto"] / len(grupo) if persona in grupo else 0
        abono = r["monto"] if r["pagado_por"] == persona else 0
        if cargo or abono:
            filas.append((r["fecha"], r["concepto"], cargo, abono))
    for _, r in pagos.iterrows():
        if persona in (r["persona"], r["destinatario"]):
            filas.append(
                (
                    r["fecha"],
                    f"{r['persona']} → {r['destinatario']}",
                    r["monto"] if persona == r["destinatario"] else 0,
                    r["monto"] if persona == r["persona"] else 0,
                )
            )
    detalle_ui_df = pd.DataFrame(filas, columns=["Fecha", "Movimiento", "Cargo", "Abono"]).sort_values(
        "Fecha", ascending=False
    )
    st.dataframe(detalle_ui_df, hide_index=True, width="stretch")
