# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Todo lo que la página pide a la API existe en la tabla que abre la app.

La página llama a `llamar('<nombre>', …)` y el servidor solo atiende los nombres de `API.metodos()` (app.py): si uno falta, la
llamada da 404 y la pantalla queda vacía sin avisar (pasó con `reciente_miniatura`: miniaturas negras en el teléfono). Esta prueba lee
los JavaScript de la página, junta cada nombre escrito entre comillas y comprueba que esté en la tabla. Lo mismo para Fotos
(aerografo/web/app.js contra aerografo/servidor.py).

Excepciones conocidas, que no están en la tabla a propósito:
  - `latido`: lo atiende el servidor mismo (motor/servidor.py), no un método.
  - `editar_<operación>`: la página arma el nombre juntando 'editar_' con la operación; la tabla las trae todas desde app.py.

Uso:  python -I pruebas/prueba_llamadas_pagina.py
"""

import glob
import os
import re
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

TMP = tempfile.mkdtemp(prefix="prueba-llamadas-")
for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
    os.environ[k] = TMP
os.environ.setdefault("EDITOR_SIN_GPU", "1")

fallos = []

# nombre que la página escribe entero entre comillas: llamar('abrir', …)
LLAMADA = re.compile(r"""\bllamar\(\s*(['"])([A-Za-z0-9_]+)\1""")
LLAMADA_FOTOS = re.compile(r"""\bapi\(\s*(['"])([A-Za-z0-9_]+)\1""")
ATENDE_EL_SERVIDOR = {"latido"}


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def nombres_en(patron, carpeta):
    """{nombre: [archivos donde se pide]} de los .js de una carpeta."""
    visto = {}
    for ruta in sorted(glob.glob(os.path.join(carpeta, "*.js"))):
        with open(ruta, encoding="utf-8") as f:
            texto = f.read()
        for m in patron.finditer(texto):
            visto.setdefault(m.group(2), []).append(os.path.basename(ruta))
    return visto


def main():
    import app
    tabla = set(app.API().metodos())
    pedidos = nombres_en(LLAMADA, os.path.join(RAIZ, "web"))
    ok(len(pedidos) > 60, "la lectura de la página encuentra las llamadas (hay más de 60)", str(len(pedidos)))
    faltan = {n: a for n, a in pedidos.items() if n not in tabla and n not in ATENDE_EL_SERVIDOR and not n.startswith("editar_")}
    ok(not faltan, "todo lo que Moviola pide está en la tabla de métodos", "; ".join(f"{n} ({', '.join(sorted(set(a)))})" for n, a in faltan.items()))
    ok(all(n in tabla for n in ("editar_dividir", "editar_borrar_rango")), "las operaciones editar_* están en la tabla")
    ok(all(n in pedidos for n in ATENDE_EL_SERVIDOR), "las excepciones siguen siendo necesarias (la página sí las pide)")

    with open(os.path.join(RAIZ, "aerografo", "servidor.py"), encoding="utf-8") as f:
        servidor = f.read()
    fotos = nombres_en(LLAMADA_FOTOS, os.path.join(RAIZ, "aerografo", "web"))
    ok(len(fotos) > 10, "la lectura de la página de Fotos encuentra las llamadas (hay más de 10)", str(len(fotos)))
    sin = {n: a for n, a in fotos.items() if f'"{n}"' not in servidor}
    ok(not sin, "todo lo que Fotos pide lo atiende su servidor", "; ".join(f"{n} ({', '.join(sorted(set(a)))})" for n, a in sin.items()))


try:
    main()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

if fallos:
    print("\nFALLARON %d: %s" % (len(fallos), "; ".join(fallos)))
    sys.exit(1)
print("\nTODO BIEN")
