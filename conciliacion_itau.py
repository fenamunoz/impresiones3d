"""Conciliación asistida de avisos Itaú; nunca contabiliza un correo por sí solo."""
import hmac
import time

import streamlit as st

from conexion import db_pedidos
from pedidos import pedidos_guardados, hoy_chile
from utilidades import formatear_clp

_CACHE = '_itau_lectura_sesion'
_AUTH = '_itau_autorizacion_sesion'
_AUTH_TTL = 8 * 60 * 60


def _codigo_ok(valor, acceso):
    return hmac.compare_digest(valor.strip().encode(), acceso.encode())


def _ref(numero):
    return str(numero).lstrip('0')


def _cobros(db):
    filas = []
    while True:
        pagina = db.table('cobros_historial_3d').select('referencia,pedido,monto,fecha,impresiones').order('referencia').range(len(filas), len(filas)+499).execute().data
        filas.extend(pagina)
        if len(pagina) < 500:
            return filas


def _importe(imp):
    try:
        n = int(imp['precio_venta'])
        return n if n > 0 and n == imp['precio_venta'] else 0
    except (TypeError, ValueError, OverflowError):
        return 0


def _candidatos(pedidos, ocupadas, pagadas):
    result = {}
    for ped in pedidos:
        if ped['destino'] != 'Venta' or ped['fecha_pago']:
            continue
        impresiones = {}
        for prod in ped['productos_pedido']:
            if prod.get('anticipadas'):
                continue
            for imp in prod['impresiones']:
                if imp['id'] in ocupadas or bool(imp['pago_validado']) != pagadas or not _importe(imp):
                    continue
                impresiones[imp['id']] = imp
        if impresiones:
            result[ped['id']] = (ped, impresiones)
    return result


def mostrar_conciliacion(leer_itau):
    st.caption('Busca avisos de los últimos 30 días (hasta 20 correos). Confirma el abono en la cartola antes de asociarlo.')
    cfg = st.secrets.get('gmail', {})
    if not hasattr(cfg, 'get') or any(not isinstance(cfg.get(k), str) or not cfg[k].strip() for k in ('correo','clave','acceso')):
        st.warning('Revisa la sección [gmail] en Secrets.')
        return
    acceso = cfg['acceso'].strip()
    clave = ''.join(cfg['clave'].split())
    if len(acceso) < 16 or ''.join(acceso.split()) == clave:
        st.warning('Usa un código de acceso separado de la contraseña de aplicación, de al menos 16 caracteres.')
        return
    # Autorización aislada por sesión de Streamlit, no compartida entre usuarios.
    import hashlib
    huella = hashlib.sha256(acceso.encode()).hexdigest()
    auth = st.session_state.get(_AUTH)
    if not auth or time.monotonic() - auth[0] >= _AUTH_TTL or not hmac.compare_digest(auth[1], huella):
        st.session_state.pop(_AUTH, None)
        st.session_state.pop(_CACHE, None)
        with st.form('itau_autorizar', clear_on_submit=True):
            codigo = st.text_input('Código de acceso del equipo', type='password')
            desbloquear = st.form_submit_button('Desbloquear transferencias')
        if not desbloquear:
            return
        if not _codigo_ok(codigo, acceso):
            st.error('Código incorrecto.')
            return
        st.session_state[_AUTH] = (time.monotonic(), huella)
        st.rerun()
    c_leer, c_cerrar = st.columns([3, 1])
    leer = c_leer.button('Buscar transferencias', key='itau_leer_sesion', type='primary')
    if c_cerrar.button('Bloquear', key='itau_bloquear'):
        st.session_state.pop(_AUTH, None)
        st.session_state.pop(_CACHE, None)
        st.rerun()
    if leer:
        st.session_state.pop(_CACHE, None)
        try:
            with st.spinner('Consultando Gmail…'):
                filas, omitidos, total = leer_itau(cfg['correo'].strip(), clave)
            st.session_state[_CACHE] = (time.monotonic(), filas, omitidos, total)
        except Exception:
            st.error('No se pudo leer Gmail. Revisa la conexión y Secrets. No se modificaron los pagos.')
            return
    lectura = st.session_state.get(_CACHE)
    if not lectura:
        return
    if time.monotonic() - lectura[0] > 600:
        st.session_state.pop(_CACHE, None)
        st.info('La consulta caducó. Vuelve a buscar transferencias.')
        return
    if st.button('Cerrar consulta', key='itau_cerrar'):
        st.session_state.pop(_CACHE, None)
        st.rerun()
    _, filas, omitidos, total = lectura
    try:
        db = db_pedidos()
        cobros = _cobros(db)
        pedidos = pedidos_guardados(detalle=True)
    except Exception:
        st.error('No se pudo consultar la conciliación. Comprueba que ejecutaste conciliacion_itau.sql en Supabase.')
        return
    por_ref = {r['referencia']: r for r in cobros}
    ocupadas = {i for r in cobros for i in r['impresiones']}
    por_pedido = {p['id']: p for p in pedidos}
    st.caption(f'{total} correos encontrados · {len(filas)} avisos reconocidos' + (f' · {omitidos} omitidos' if omitidos else ''))
    # Agrupa referencias normalizadas, descartando versiones contradictorias.
    reales = {}
    conflicto = set()
    for prueba, numero, fecha, monto in filas:
        if prueba:
            st.caption(f'Prueba (no conciliable) · {fecha:%d/%m/%Y %H:%M} · {formatear_clp(monto)}')
            continue
        ref = _ref(numero)
        if not ref or fecha.date() > hoy_chile():
            continue
        if ref in reales and reales[ref][1:] != (fecha,monto):
            conflicto.add(ref)
        reales[ref] = (numero, fecha, monto)
    for ref in conflicto:
        reales.pop(ref, None)
    if conflicto:
        st.warning('Hay referencias contradictorias: se omitieron de la conciliación.')
    if not reales:
        st.info('No hay avisos reales disponibles para conciliar.')
        return
    def etiqueta(ref):
        _, fecha, monto = reales[ref]
        return f"{'✓ Vinculada' if ref in por_ref else '○ Por conciliar'} · {fecha:%d/%m %H:%M} · {formatear_clp(monto)} · …{ref[-6:]}"
    ref = st.selectbox('Transferencia', sorted(reales, key=lambda r: reales[r][1], reverse=True), index=None, format_func=etiqueta, key='itau_elegir_abono')
    if ref is None:
        return
    numero, fecha, monto = reales[ref]
    if ref in por_ref:
        registro = por_ref[ref]
        ped = por_pedido.get(registro['pedido'], {})
        if registro['monto'] != monto or str(registro['fecha']) != fecha.date().isoformat():
            st.error('La referencia existe con otra fecha o monto. Revisa la cartola; no se puede volver a usar.')
            return
        st.success(f"Vinculada a pedido #{registro['pedido']} · {ped.get('cliente','')} · {formatear_clp(monto)}")
        st.caption('Impresiones: ' + ', '.join(f'#{i}' for i in registro['impresiones']))
        with st.expander('Corregir vínculo'):
            st.caption('Desvincular no anula ni vuelve a registrar el pago. Después puedes corregir el estado de cobro en Historial o Pedidos.')
            with st.form('itau_quitar_'+ref, clear_on_submit=True):
                seguro = st.checkbox('Entiendo que las impresiones seguirán pagadas.')
                quitar = st.form_submit_button('Desvincular', disabled=not seguro)
            if quitar:
                if not seguro:
                    st.error('Confirma que deseas desvincular.')
                    return
                try:
                    ok = db.rpc('desvincular_itau_3d', dict(p_referencia=ref,p_pedido=registro['pedido'])).execute().data
                    st.session_state['mensaje'] = 'Vínculo eliminado; pago conservado.' if ok else 'El vínculo ya cambió.'
                    st.rerun()
                except Exception:
                    st.error('No se pudo confirmar el cambio. Vuelve a consultar antes de repetir.')
        return
    modo = st.radio('Estado del pago en la app', ['Pendiente de cobro','Ya está pagado'], horizontal=True, index=None, key='itau_modo_'+ref)
    if modo is None:
        return
    pagadas = modo == 'Ya está pagado'
    candidatos = _candidatos(pedidos, ocupadas, pagadas)
    # Solo propuestas exactas de una impresión o del total de un pedido; nunca se seleccionan solas.
    if not candidatos:
        st.info('No hay impresiones elegibles. Regulariza la venta o revisa su estado. No se procesan anticipos abiertos ni pagos globales.')
        return
    exactos = {pid for pid,(_, imps) in candidatos.items() if sum(map(_importe,imps.values())) == monto or any(_importe(i)==monto for i in imps.values())}
    def etiqueta_pedido(pid):
        ped, imps = candidatos[pid]
        return f"{'Posible coincidencia · ' if pid in exactos else ''}#{pid} · {ped['cliente']} · {formatear_clp(sum(map(_importe,imps.values())))}"
    pid = st.selectbox('Pedido', sorted(candidatos, key=lambda p: (p not in exactos, -p)), index=None, format_func=etiqueta_pedido, key=f'itau_pedido_{ref}_{pagadas}')
    if pid is None:
        return
    ped, imps = candidatos[pid]
    def etiqueta_imp(i):
        imp = imps[i]
        return f"#{i} · {imp['modelo']} · {formatear_clp(_importe(imp))}" + (f" · Cobro {imp['fecha_cobro']}" if pagadas and imp.get('fecha_cobro') else '')
    ids = st.multiselect('Impresiones que cubre el abono', list(imps), format_func=etiqueta_imp, key=f'itau_imp_{ref}_{pid}_{pagadas}')
    suma = sum(_importe(imps[i]) for i in ids)
    c1,c2 = st.columns(2)
    c1.metric('Abono recibido',formatear_clp(monto))
    c2.metric('Seleccionado',formatear_clp(suma))
    valido = bool(ids) and suma == monto
    if not valido:
        st.caption('Selecciona una o más impresiones del pedido cuya suma coincida exactamente con el abono.')
    if pagadas:
        st.info('Solo se guardará la referencia bancaria. No aumentará el saldo del fondo común.')
    else:
        st.info('Se marcarán pagadas las impresiones elegidas. El ingreso se contabilizará una sola vez.')
    clave_form = f'itau_confirmar_{ref}_{pid}_{pagadas}_' + '_'.join(map(str,sorted(ids)))
    with st.form(clave_form, clear_on_submit=True):
        confirmado = st.checkbox('Verifiqué la cartola, el cliente y que este abono no corresponde a otro pago, aporte o anticipo.')
        confirmar = st.form_submit_button('Vincular transferencia', disabled=not valido)
    if confirmar:
        if not valido or not confirmado:
            st.error('Confirma la verificación del abono.')
            return
        try:
            db.rpc('conciliar_itau_3d',dict(p_referencia=numero,p_pedido=pid,p_impresiones=ids,p_monto=monto,p_fecha=fecha.date().isoformat(),p_pagadas=pagadas)).execute()
        except Exception as exc:
            msg = str(getattr(exc,'message',''))
            st.error(msg if msg.startswith(('Transferencia ya','Una impresión','El monto','La venta','Pedido no')) else 'No se confirmó el vínculo. Actualiza y verifica su estado antes de repetir.')
            return
        st.session_state['mensaje'] = f'Transferencia de {formatear_clp(monto)} vinculada al pedido #{pid}.'
        st.rerun()
