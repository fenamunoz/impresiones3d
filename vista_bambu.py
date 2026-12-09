from html import escape

import streamlit as st

from bambu import (
    confirmar_placa,
    cruzar_bambu,
    editar_placa,
    estado_bambu,
    etiqueta_impresion_bambu,
    fecha_bambu,
    filtrar_bambu,
    id_diseno,
    leer_archivo_bambu,
    mostrar_registro_placa,
    ordenar_impresiones_bambu,
    preparar_bambu,
    saldos_placas,
    sincronizar_bambu,
)
from conexion import db_pedidos, leer_supabase
from constantes import PAGINA_BAMBU
from pedidos import pedidos_guardados
from utilidades import formatear_duracion, gramos_ui, numero_seguro


def revisar_pedido_bambu(tarea, opcion):
    preparar_bambu(tarea, opcion)
    # El pedido viaja con esta placa aunque Streamlit reconstruya los controles.
    producto = dict(st.session_state["producto_activo"])
    st.session_state["bambu_activo"] = dict(tarea, _pedido_revisado=producto)


def sugerir_pedidos(tareas, asociados, opciones):
    """Cada producto disponible se sugiere una vez. Las canceladas van al final."""
    from collections import defaultdict, deque

    por_diseno = defaultdict(deque)
    for pid, (_, producto, _) in opciones.items():
        diseno = id_diseno(producto["link"])
        if diseno:
            por_diseno[diseno].append(pid)
    conocidos = {}
    for t in sorted(tareas, key=lambda item: str(item.get("status")) == "3"):
        clave = str(t["id"])
        candidatos = por_diseno.get(str(t.get("designId")))
        if clave not in asociados and candidatos:
            conocidos[clave] = candidatos.popleft()
    return conocidos


def mostrar_bambu():
    st.subheader(PAGINA_BAMBU)
    db = db_pedidos()
    portadas = {}
    if st.button("Actualizar historial"):
        sincronizar_bambu.clear()
    if st.secrets.get("BAMBU_TOKEN"):
        try:
            with st.spinner("Sincronizando trabajos de Bambu…"):
                cantidad, completo, portadas = sincronizar_bambu()
            if not completo:
                st.warning(
                    f"Bambu devolvió {cantidad} trabajos distintos y detuvo la paginación. Puede faltar historial anterior."
                )
        except Exception as exc:
            st.warning(
                "Revisa BAMBU_TOKEN. Se muestra el historial guardado."
                if getattr(exc, "code", 0) in (401, 403)
                else "Sincronización incompleta. Se muestran los trabajos guardados. Puedes reintentar con Actualizar historial."
            )
    else:
        st.info("Configura BAMBU_TOKEN para sincronizar. Se muestra el historial guardado.")
    try:
        archivo = leer_archivo_bambu(db)
        descartadas = [t for t in archivo if t["descartada"]]
        tareas = [t for t in archivo if not t["descartada"]]
        vinculos = {}
        while True:
            inicio = len(vinculos)
            pagina = leer_supabase(
                db.table("bambu_vinculos")
                .select("tarea,impresion")
                .order("tarea")
                .range(inicio, inicio + 499)
            ).data
            vinculos.update({str(r["tarea"]): int(r["impresion"]) for r in pagina})
            if len(pagina) < 500 or len(vinculos) == inicio:
                break
    except Exception:
        st.error("Revisa que bambu_descartes.sql esté instalado en Supabase.")
        return
    registros = []
    while True:
        inicio = len(registros)
        bloque = leer_supabase(
            db.table("impresiones")
            .select("id,fecha,persona,modelo,link,gramos,horas,producto_pedido_id,precio_venta,pago_validado")
            .order("id", desc=True)
            .range(inicio, inicio + 499)
        ).data
        registros.extend(bloque)
        if len(bloque) < 500:
            break
    pedidos = pedidos_guardados(detalle=True)
    cantidades, saldos = saldos_placas(archivo, registros, vinculos)
    asociados = cruzar_bambu(tareas, registros, vinculos, saldos)
    por_id = {r["id"]: r for r in registros}
    opciones = {}
    for ped in pedidos:
        for p in ped["productos_pedido"]:
            quedan = p["cantidad"] - sum(i["unidades_pedido"] for i in p["impresiones"])
            if quedan > 0:
                opciones[p["id"]] = (ped, p, quedan)
    conocidos = sugerir_pedidos(tareas, asociados, opciones)
    pendientes = [t for t in tareas if str(t["id"]) not in vinculos]
    coincidencias = [t for t in pendientes if str(t["id"]) in asociados]
    vistas = {
        "Pendientes de registrar": pendientes,
        "Coincidencias por revisar": coincidencias,
        "Vinculadas": [t for t in tareas if str(t["id"]) in vinculos],
        "Todas": tareas,
        "Descartadas": descartadas,
    }
    vista = st.radio("Mostrar", list(vistas), horizontal=True, key="vista_bambu")
    if vista == "Vinculadas":
        revisar(db, archivo, vinculos, por_id)
    st.caption(
        f"{len(pendientes)} pendientes · {len(coincidencias)} con coincidencia por revisar · Horario de Chile"
    )
    if error := st.session_state.pop("error_placa", None):
        st.error(error)
    if aviso := st.session_state.pop("aviso_bambu", None):
        st.success(aviso)
    with st.expander("Filtros", icon=":material/filter_alt:"):
        inicio, fin, situacion, buscar = st.columns([1, 1, 1.3, 1.7])
        desde = inicio.date_input("Desde", value=None, format="DD/MM/YYYY", key="bam_desde")
        hasta = fin.date_input("Hasta", value=None, format="DD/MM/YYYY", key="bam_hasta")
        estado_filtro = situacion.selectbox(
            "Estado",
            ["Todos", "Finalizada", "En curso", "Cancelada o fallida", "Revisar estado"],
            key="bam_estado",
        )
        modelo = buscar.text_input("Modelo", placeholder="Buscar por nombre", key="bam_modelo")
    if desde and hasta and desde > hasta:
        st.warning("La fecha inicial debe ser anterior o igual a la final.")
        return
    restaurar = vista == "Descartadas"
    visibles = filtrar_bambu(vistas[vista], desde, hasta, estado_filtro, modelo)
    if aviso := st.session_state.pop("aviso_descartes", None):
        st.success(aviso)
    if not visibles:
        st.info("Sin trabajos para esta selección.")
        return
    paginas = (len(visibles) + 24) // 25
    pagina = (
        st.selectbox(
            "Página",
            range(1, paginas + 1),
            format_func=lambda x: f"{x} de {paginas} · {len(visibles)} trabajos",
        )
        if paginas > 1
        else 1
    )
    filas = visibles[(pagina - 1) * 25 : pagina * 25]
    estado_ui = st.session_state
    version = estado_ui.get("version_descartes", 0)
    prefijo = f"lote_bam_{version}_{vista}_{pagina}_"

    def marcar_filas(valor):
        for fila in filas:
            estado_ui[prefijo + str(fila["id"])] = valor

    seleccion = [str(t["id"]) for t in filas if estado_ui.get(prefijo + str(t["id"]))]
    accion_lote = "Recuperar" if restaurar else "Descartar"

    def marcar_canceladas():
        for fila in filas:
            estado_ui[prefijo + str(fila["id"])] = str(fila.get("status")) == "3"

    todo, canceladas, limpiar, aplicar = st.columns([1, 1.4, 1, 1.5])
    total_canceladas = sum(str(f.get("status")) == "3" for f in filas)
    canceladas.button(
        f"🔴 Seleccionar cancelados ({total_canceladas})",
        on_click=marcar_canceladas,
        disabled=not total_canceladas,
        help="Solo cancelados o fallidos de esta página",
    )
    todo.button("Seleccionar página", on_click=marcar_filas, args=(True,))
    limpiar.button("Limpiar selección", on_click=marcar_filas, args=(False,))
    if aplicar.button(f"{accion_lote} selección ({len(seleccion)})", disabled=not seleccion):
        estado_ui["confirmar_bam"] = (restaurar, seleccion)

    def confirmar_fila(clave):
        estado_ui["confirmar_bam"] = (restaurar, [clave])

    solicitud = estado_ui.get("confirmar_bam")
    if solicitud:
        recuperar, ids = solicitud
        elegidas = [t for t in filas if str(t["id"]) in ids]
        if recuperar != restaurar or len(elegidas) != len(ids):
            estado_ui.pop("confirmar_bam", None)
        else:
            with st.container(border=True):
                st.write(f"**¿{accion_lote.lower().capitalize()} estos trabajos para todo el equipo?**")
                for fila in elegidas:
                    st.text(
                        f"{fila.get('startTime')} · {fila.get('title')} · Placa {fila.get('plateIndex')}"
                    )
                si, cancelar = st.columns(2)
                if cancelar.button("Cancelar", key="cancelar_bam"):
                    estado_ui.pop("confirmar_bam", None)
                    st.rerun()
                if si.button(
                    "Confirmar recuperación" if restaurar else "Confirmar descarte",
                    type="primary",
                    key="ok_bam",
                ):
                    try:
                        db.table("bambu_historial").update({"descartada": not restaurar}).in_(
                            "tarea", ids
                        ).execute()
                    except Exception:
                        st.error("No se pudo confirmar el cambio. Actualiza el historial para revisar.")
                    else:
                        estado_ui.pop("confirmar_bam", None)
                        estado_ui["version_descartes"] = version + 1
                        estado_ui["aviso_descartes"] = (
                            "Trabajos recuperados" if restaurar else "Trabajos descartados"
                        ) + f" · {len(ids)}"
                        st.rerun()
            return
    for t in filas:
        k = str(t["id"])
        d = str(t.get("designId"))
        fecha = fecha_bambu(t.get("startTime"))
        estado = estado_bambu(t)
        with st.container(border=True):
            foto = portadas.get(k)
            anchos = [0.35, 3.4, 3.6, 1.25, 1, 1.1, 0.65]
            if foto:
                anchos[:3] = [0.86, 0.25, 3.45, 2.79]
            columnas = list(st.columns(anchos, vertical_alignment="center"))
            if foto:
                from html import escape as escapar_url

                columnas.pop(0).markdown(
                    f'<img src="{escapar_url(foto, quote=True)}" alt="" loading="lazy" '
                    'referrerpolicy="no-referrer" style="width:100%;max-width:84px;background:#d9dce1;'
                    'aspect-ratio:1;object-fit:contain;border-radius:8px;display:block">',
                    unsafe_allow_html=True,
                )
            check, info, destino, aceptar, nueva, cambiar, boton = columnas
            check.checkbox(f"Seleccionar {k}", key=prefijo + k, label_visibility="collapsed")
            boton.button(
                "↩️" if restaurar else "🗑️",
                key="descartar_" + k,
                help=accion_lote,
                on_click=confirmar_fila,
                args=(k,),
            )
            titulo = escape(str(t.get("title") or "Sin título"))
            if d.isdigit() and int(d) > 0:
                titulo = f"[{titulo}](https://makerworld.com/en/models/{d})"
            info.markdown(f"**{titulo}** · Placa {t.get('plateIndex')}")
            if str(t.get("status")) == "3":
                estado = f"🔴 :red[**{estado}**]"
            info.markdown(
                f"{estado} · {fecha or '—'} · {gramos_ui(t.get('weight'))} g · "
                f"{formatear_duracion(numero_seguro(t.get('costTime')) / 3600)}"
            )
            actual = vinculos.get(k)
            modo = estado_ui.get("editar_placa")
            if actual is not None:
                if actual in por_id:
                    mostrar_registro_placa(destino, por_id[actual], cantidades, saldos)
                    if not restaurar and modo != (k, "quitar"):
                        asignar_producto(destino, por_id[actual], opciones, k, db)
                else:
                    destino.write(f"Vinculada a #{actual}")
                if not restaurar:
                    if modo == (k, "quitar"):
                        aceptar.button(
                            "Confirmar",
                            key=f"quitar_{k}_{actual}",
                            on_click=confirmar_placa,
                            args=(k, actual, True),
                            help="Quitar solo esta placa",
                        )
                        nueva.button(
                            "Cancelar", key=f"cerrar_{k}", on_click=editar_placa, args=(None, None)
                        )
                    else:
                        aceptar.button(
                            "Desvincular", key=f"soltar_{k}", on_click=editar_placa, args=(k, "quitar")
                        )
                continue
            if restaurar:
                continue
            elegido = asociados.get(k)
            pedido = conocidos.get(k)
            if modo == (k, "buscar"):
                opciones_fila = [
                    ("imp", r["id"]) for r in ordenar_impresiones_bambu(t, registros, saldos)
                ]
                opciones_fila.extend(("ped", i) for i in opciones)

                def etiqueta(opcion):
                    tipo, i = opcion
                    if tipo == "imp":
                        return etiqueta_impresion_bambu(por_id[i], cantidades, saldos)
                    ped, producto, _ = opciones[i]
                    return f"Pedido #{ped['id']} · {opciones[i][2]} u. pendientes · {ped['cliente']} · {producto['nombre']} · fila {i}"

                seleccion_fila = destino.selectbox(
                    "Impresión o pedido",
                    opciones_fila,
                    index=None,
                    key=f"buscar_{k}",
                    format_func=etiqueta,
                    label_visibility="collapsed",
                    placeholder="Buscar impresión o pedido",
                )
                elegido = pedido = None
                if seleccion_fila:
                    tipo, valor = seleccion_fila
                    if tipo == "imp":
                        elegido = valor
                        saldo = saldos[elegido]
                        if saldo is not None and numero_seguro(t.get("weight")) > saldo + 0.5:
                            destino.caption("🔴 Esta placa supera los gramos disponibles.")
                    else:
                        pedido = valor
                cambiar.button("Volver", key=f"volver_{k}", on_click=editar_placa, args=(None, None))
            else:
                if elegido is not None:
                    mostrar_registro_placa(destino, por_id[elegido], cantidades, saldos)
                elif pedido is not None:
                    ped, producto, _ = opciones[pedido]
                    destino.write(f"Pedido #{ped['id']} · {producto['nombre']}")
                    destino.caption(f"{ped['cliente']} · Consumo pendiente")
                else:
                    destino.caption("Sin coincidencia")
                cambiar.button(
                    "Buscar" if elegido is None and pedido is None else "Cambiar",
                    key=f"cambiar_{k}",
                    on_click=editar_placa,
                    args=(k, "buscar"),
                )
            if elegido is not None:
                aceptar.button(
                    "Confirmar",
                    key=f"fijar_{k}_{elegido}",
                    type="primary",
                    on_click=confirmar_placa,
                    args=(k, elegido),
                    help="Vincular esta placa al registro existente sin descontar material otra vez",
                )
            elif pedido is not None:
                aceptar.button(
                    "Revisar",
                    key=f"pedido_{k}_{pedido}",
                    on_click=revisar_pedido_bambu,
                    args=(t, opciones[pedido]),
                )
            nueva.button(
                "Nueva",
                key=f"nueva_{k}",
                on_click=preparar_bambu,
                args=(t, None),
                help="Abrir el formulario de una nueva impresión",
            )


def propuesta(placas):
    from datetime import datetime
    from math import isfinite
    gramos = segundos = 0
    fuentes = set()
    for t in placas:
        if not t or t.get("descartada") or str(t.get("status")) != "2":
            raise ValueError("Ausente, descartada o sin finalizar")
        g = float(t.get("weight") or 0)
        try:
            a,b = [datetime.fromisoformat(str(t[k]).replace("Z","+00:00")) for k in ("startTime","endTime")]
            s = (b-a).total_seconds()
            if s <= 0:
                raise ValueError
            fuentes.add("Inicio a fin")
        except (ValueError, TypeError, KeyError):
            s = float(t.get("costTime") or 0)
            fuentes.add("Tiempo informado")
        if not all(isfinite(x) and x > 0 for x in (g,s)):
            raise ValueError("Falta peso o duración")
        gramos += g
        segundos += s
    return round(gramos,4), segundos/3600, " + ".join(sorted(fuentes))


def revisar(db, archivo, vinculos, por_id):
    import json, hashlib
    from collections import defaultdict
    grupos = defaultdict(list)
    indice = {str(t["id"]):t for t in archivo}
    for k,i in vinculos.items():
        grupos[i].append(k)
    if not grupos:
        return
    with st.expander("Revisar tiempo y filamento de las vinculadas", expanded=True):
        if aviso := st.session_state.pop("revision_ok",None):
            st.success(aviso)
        st.caption("Todas las vinculadas, sin filtros. Inicio a fin incluye pausas. Si faltan fechas se usa costTime. El peso de Bambu puede ser estimado.")
        filas, opciones = [], {}
        for i in sorted(grupos,reverse=True):
            r = por_id.get(i) or {}
            fila = {"ID":i,"Modelo":r.get("modelo"),"Placas":len(grupos[i]),"App (g)":r.get("gramos"),"App (min)":round(numero_seguro(r.get("horas"))*60,2)}
            try:
                g,h,fuente = propuesta([indice.get(k) for k in grupos[i]])
                if not r:
                    raise ValueError("Sin impresión")
                cambio = abs(g-float(r["gramos"]))>.001 or abs(h-float(r["horas"]))*3600>1
                fila.update({"Bambu (g)":g,"Bambu (min)":round(h*60,2),"Tiempo":fuente,"Estado":"Revisar" if cambio else "Coincide"})
                if cambio:
                    opciones[i]=(g,h)
            except (TypeError,ValueError) as exc:
                fila["Estado"]=str(exc)
            filas.append(fila)
        st.dataframe(filas,hide_index=True,use_container_width=True)
        if not opciones:
            st.info("No hay diferencias con datos completos para aplicar.")
            return
        i=st.selectbox("Impresión por corregir",list(opciones),index=None,format_func=lambda j:f'#{j} · {por_id[j]["modelo"]}')
        if i is None:
            return
        g,h=opciones[i]
        for k in grupos[i]:
            t=indice[k]
            st.text(f'{k} · {t.get("title")} · {t.get("weight")} g · {t.get("startTime")} → {t.get("endTime")}')
        r=leer_supabase(db.table("impresiones").select("*").eq("id",i)).data[0]
        try:
            m=r["materiales"]
            if isinstance(m,str):
                m=json.loads(m)
            previo=sum(float(x["Total a descontar"]) for x in m)
            if previo<=0 or not all(float(x["Total a descontar"])>0 for x in m):
                raise ValueError
            if abs(sum(float(x["Gramos modelo"]) for x in m)-float(r["gramos"]))>.05 or float(r["horas"])<=0:
                raise ValueError
            cm,ce,cd,ct=[float(r[c]) for c in ("costo_material","costo_electricidad","costo_depreciacion","costo_total")]
        except (KeyError,ValueError,TypeError):
            st.warning("Falta desglose compatible de materiales, costos u horas. Se conserva el registro.")
            return
        st.write(f'Consumo anterior con purga {previo:.2f} g · Tiempo anterior {float(r["horas"])*60:.2f} min')
        clave=f'{i}_{g}_{h}_{previo}'
        total=st.number_input("Consumo total en gramos, incluida la purga",min_value=0.00001,value=float(g),format="%.3f",key="g"+clave)
        horas=st.number_input("Duración en minutos",min_value=0.00001,value=h*60,format="%.3f",key="h"+clave)/60
        st.caption("Si Bambu excluye la purga, súmala arriba. Se propone la proporción anterior por color. Corrígela si corresponde.")
        pesos=[]
        for n,x in enumerate(m):
            pesos.append(st.number_input(f'{x["Material"]} · {x["Color"]} (g)',min_value=0.0,value=total*float(x["Total a descontar"])/previo,format="%.4f",key=f"peso{clave}_{total}_{n}"))
        if abs(sum(pesos)-total)>.001 or min(pesos)<=0:
            st.warning("Los gramos por color deben ser positivos y sumar el total.")
            return
        total=sum(pesos)
        costo=ct+cm*(total/previo-1)+(ce+cd)*(horas/float(r["horas"])-1)
        st.write(f'Stock {previo-total:+.2f} g · Costo CLP {ct:,.0f} → {costo:,.0f}')
        st.caption("Se mantienen las tarifas históricas y ajustes manuales. La purga queda incluida en los gramos y en cero como extra. Se conservan precio y pagos.")
        token=hashlib.sha256(str((r,pesos,horas,grupos[i])).encode()).hexdigest()
        if st.checkbox("Confirmo que están todas las placas y revisé los consumos",key=token):
            if st.button("Aplicar corrección",key="aplicar"+token):
                try:
                    db.rpc("corregir_vinculada",dict(p_id=i,p_antes=r,p_tareas=sorted(grupos[i]),p_pesos=pesos,p_horas=horas)).execute()
                except Exception as e:
                    st.error("No se pudo confirmar el cambio. Actualiza y revisa el SQL, los lotes y el stock.")
                    st.caption(str(getattr(e,"message",""))[:220])
                    return
                st.session_state["revision_ok"]=f"Impresión #{i} corregida."
                st.rerun()

def asignar_producto(col, registro, opciones, clave, db):
    if registro.get("producto_pedido_id") is not None:
        col.caption(f"✅ Asociada al producto #{registro['producto_pedido_id']}")
        return
    disponibles = [i for i, (ped, _, _) in opciones.items() if ped["destino"] == registro["persona"]]
    if not disponibles:
        col.caption("Sin pedido pendiente para este destino")
        return
    def etiqueta(i):
        ped, prod, quedan = opciones[i]
        return f"#{ped['id']} · {ped['cliente']} · {prod['nombre']} · {quedan} pendientes · fila {i}"
    with col.popover("Vincular a pedido"):
        pid = st.selectbox("Producto pendiente", disponibles, index=None,
                           format_func=etiqueta, key=f"bprod_{clave}")
        if pid is None:
            return
        ped, prod, quedan = opciones[pid]
        anticipo = prod.get("anticipadas") or 0
        cantidad = st.number_input("Unidades impresas", min_value=1,
                    max_value=min(quedan, anticipo or quedan), value=1,
                    key=f"buni_{clave}_{pid}_{quedan}")
        if (anticipo or ped.get("fecha_pago")) and registro.get("pago_validado"):
            st.warning("Ambos registros tienen pago. Revisa los cobros antes de vincular.")
            return
        if anticipo:
            monto = (prod.get("precio_unitario") or 0) * cantidad
            if registro.get("precio_venta") not in (None, 0, monto):
                st.warning("El precio de la impresión difiere del anticipo. Revisa el monto.")
                return
            st.caption(f"Se aplicará el anticipo de ${monto:,} sin cobrar otra vez.".replace(",", "."))
        st.caption(f"Se asociará la impresión #{registro['id']} completa, con todas sus placas. El stock se mantiene.")
        if st.button("Confirmar vínculo", key=f"basig_{clave}_{pid}_{registro['id']}"):
            try:
                db.rpc("vincular_impresion_pedido", dict(p_pedido=ped["id"], p_producto=pid,
                       p_impresion=registro["id"], p_unidades=int(cantidad))).execute()
            except Exception:
                st.error("No se confirmó el vínculo. Actualiza la página y revisa los pagos y las unidades.")
                return
            st.session_state["aviso_bambu"] = f"Pedido #{ped['id']} · {prod['nombre']} · {cantidad} u. impresas."
            st.rerun()
