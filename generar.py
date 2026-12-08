import ast
from pathlib import Path

base = Path(__file__).parent
archivos = {f.stem: f for f in base.glob("*.py") if f.stem not in ("generar", "pruebas", "bundle")}
visitados = set()
imports = {}
partes = []


def agregar(m):
    if m in visitados:
        return
    visitados.add(m)
    code = archivos[m].read_text(encoding="utf-8")
    inicio = 0
    for n in ast.parse(code).body:
        if not isinstance(n, (ast.Import, ast.ImportFrom)):
            break
        if isinstance(n, ast.ImportFrom) and n.module in archivos:
            agregar(n.module)
        else:
            for alias in n.names:
                original = n.names
                n.names = [alias]
                imports[ast.unparse(n)] = True
                n.names = original
        inicio = n.end_lineno
    partes.append("# " + m + "\n" + "".join(code.splitlines(True)[inicio:]).strip())


agregar("app")
texto = "\n".join(imports) + "\n\n\n" + "\n\n\n".join(partes) + "\n"
compile(texto, "app.py", "exec")
destino = base / "dist"
destino.mkdir(exist_ok=True)
(destino / "app.py").write_text(texto, encoding="utf-8")
