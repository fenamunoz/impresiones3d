import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base))
db = MagicMock()
for method in ("table", "select", "order", "limit", "range", "eq", "gt", "in_", "is_", "neq", "filter"):
    getattr(db, method).return_value = db
db.execute.return_value.data = []
for path in [base / "app.py", base / "dist/app.py"]:
    with patch("supabase.create_client", return_value=db):
        at = AppTest.from_file(str(path), default_timeout=30)
        at.secrets.update({"SUPABASE_URL": "https://demo.invalid", "SUPABASE_KEY": "demo"})
        at.run()
        assert not at.exception, at.exception
        for page in at.segmented_control(key="pagina_activa").options:
            at.segmented_control(key="pagina_activa").set_value(page).run()
            print(path, page, [e.message for e in at.exception], [e.value for e in at.error])
            assert not at.exception and not at.error

import excel
import pandas as pd
from bambu import saldos_placas
from constantes import FONDO, PERSONAS
from cuentas import calcular_saldo_caja, consumos_por_socio
from utilidades import stock_por_color
from vista_bambu import sugerir_pedidos

imp = pd.DataFrame(
    {
        "persona": ["Todos", "Feña", "Venta"],
        "costo_total": [1000, 300, 180],
        "precio_venta": [0, 0, 500],
        "pago_validado": [False, False, True],
        "producto_pedido_id": [None] * 3,
    }
)
pagos = pd.DataFrame(
    {"persona": ["Feña", "Mauri"], "destinatario": [FONDO, "Feña"], "monto": [500, 900]}
)
gastos = pd.DataFrame({"pagado_por": ["Caja común", "Feña"], "monto": [100, 400]})
assert consumos_por_socio(imp) == {p: 500 if p == "Feña" else 200 for p in PERSONAS}
assert calcular_saldo_caja(imp, pagos, gastos, []) == 900
assert stock_por_color(
    pd.DataFrame(
        {"material": ["PLA", "PLA", "PLA+"], "color": ["AZUL"] * 3, "gramos_disponibles": [50, 75, 40]}
    )
) == {("PLA", "AZUL"): 125, ("PLA+", "AZUL"): 40}
tareas = [dict(id=i, designId=9, status=3 if i == 1 else 2, weight=45) for i in range(1, 5)]
opciones = {i: ({}, dict(link="https://makerworld.com/en/models/9"), 1) for i in (20, 21)}
assert sugerir_pedidos(tareas, {"2": 55}, opciones) == {"3": 20, "4": 21}
assert saldos_placas(tareas, [dict(id=55, gramos=100)], {"2": 55, "3": 55})[1] == {55: 10}
with (
    patch.object(excel, "st", session_state={}),
    patch.object(excel, "crear_excel_historial", wraps=excel.crear_excel_historial) as generar,
):
    data = excel.excel_de_sesion(imp, pagos, gastos)[0]
    assert data.startswith(b"PK")
    assert excel.excel_de_sesion(imp.copy(), pagos.copy(), gastos.copy())[0] == data
    assert generar.call_count == 1
    pagos.loc[0, "monto"] = 600
    excel.excel_de_sesion(imp, pagos, gastos)
    assert generar.call_count == 2
print("Pruebas OK")
