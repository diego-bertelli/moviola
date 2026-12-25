# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Buscar versiones nuevas, en la ventana REAL: la pregunta de la pantalla de inicio, el aviso, y el botón de «Acerca de».

Uso:  python -I pruebas/prueba_actualizaciones_app.py

No usa internet ni abre ningún navegador: el pedido y la apertura se reemplazan.
"""

import json
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
os.environ.setdefault("MOVIOLA_IDIOMA", "es-AR")
TMP = tempfile.mkdtemp(prefix="prueba-actualizaciones-app-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import api.sistema as sistema  # noqa: E402
from motor import actualizaciones as ac  # noqa: E402
from ventana_css import poner  # noqa: E402

fallos = []
pedidos = []
abiertos = []
MAYOR = "%d.0.0" % (ac.numeros(app.VERSION)[0] + 1)


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def js(w, expresion):
    r = w.evaluate_js("JSON.stringify((() => { return " + expresion + "; })())")
    return json.loads(r) if r else None


def esperar(w, condicion, tiempo=20.0, paso=0.2):
    t0 = time.time()
    while time.time() - t0 < tiempo:
        try:
            if js(w, condicion):
                return True
        except Exception:
            pass
        time.sleep(paso)
    return False


def tocar(w, ident):
    w.evaluate_js("document.getElementById('%s').click()" % ident)


def texto(w, ident):
    return js(w, "document.getElementById('%s').textContent.trim()" % ident)


def visible(ident):
    return "document.getElementById('%s').offsetParent !== null" % ident


def recargar(w):
    w.evaluate_js("window.__vieja = 1; location.reload()")
    time.sleep(1.5)
    return esperar(w, "document.readyState === 'complete' && !window.__vieja", 20)


def correr(w):
    try:
        _correr(w)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w):
    time.sleep(3)
    print("=== 1. la primera vez pregunta, y no consulta ===")
    ok(esperar(w, visible("act-pregunta")), "la pantalla de inicio pregunta si querés que avise")
    ok(not js(w, visible("act-hay")) and not pedidos, "todavía no consultó nada")
    ok(not js(w, "document.getElementById('ac-act-aviso').checked"), "y la casilla de «Acerca de» está apagada")
    tocar(w, "btn-act-no")
    ok(esperar(w, "document.getElementById('act-pregunta').hidden"), "«No, gracias» la cierra")
    ok(recargar(w), "(se vuelve a abrir)")
    time.sleep(1.5)
    ok(js(w, "document.getElementById('act-pregunta').hidden") and not pedidos, "no vuelve a preguntar, y sigue sin consultar")

    print("=== 2. el botón de «Acerca de» ===")
    tocar(w, "btn-acerca")
    ok(esperar(w, "document.getElementById('dlg-acerca').open"), "(abre «Acerca de»)")
    tocar(w, "ac-act-buscar")
    ok(esperar(w, "!document.getElementById('ac-act-ver').hidden"), "«Buscar actualizaciones» encuentra la nueva")
    ok(texto(w, "ac-act-texto") == "Hay una versión nueva de Moviola: %s." % MAYOR, "y dice cuál", texto(w, "ac-act-texto"))
    tocar(w, "ac-act-ver")
    time.sleep(0.8)
    ok(abiertos == [ac.DESCARGA], "«Ver la descarga» abre la página de descarga", str(abiertos))
    pedir = ac._pedir

    def sin_red():
        raise OSError("sin red")
    ac._pedir = sin_red
    tocar(w, "ac-act-buscar")
    ok(esperar(w, "document.getElementById('ac-act-texto').textContent.includes('internet')") and js(w, "document.getElementById('ac-act-ver').hidden"),
       "sin internet lo dice ahí mismo", texto(w, "ac-act-texto"))
    ac._pedir = pedir

    print("=== 3. prender el aviso ===")
    pedidos.clear()
    tocar(w, "ac-act-aviso")
    ok(esperar(w, "!document.getElementById('act-hay').hidden"), "al marcar la casilla consulta y avisa en la pantalla de inicio")
    ok(len(pedidos) == 1, "con un solo pedido", str(len(pedidos)))
    tocar(w, "ac-cerrar")
    ok(recargar(w), "(se vuelve a abrir)")
    ok(esperar(w, visible("act-hay")) and texto(w, "act-hay-texto") == "Hay una versión nueva de Moviola: %s." % MAYOR, "al abrir sigue avisando", texto(w, "act-hay-texto"))
    ok(len(pedidos) == 1, "sin volver a consultar el mismo día", str(len(pedidos)))
    abiertos.clear()
    tocar(w, "btn-act-ver")
    time.sleep(0.8)
    ok(abiertos == [ac.DESCARGA], "y el botón del aviso abre la descarga")

    print("=== 4. apagarlo ===")
    tocar(w, "btn-acerca")
    ok(esperar(w, "document.getElementById('dlg-acerca').open && document.getElementById('ac-act-aviso').checked"), "la casilla está marcada")
    tocar(w, "ac-act-aviso")
    ok(esperar(w, "document.getElementById('act-hay').hidden"), "al desmarcarla el aviso se va")
    tocar(w, "ac-cerrar")

    print("=== 5. en un celular, y en otro idioma ===")
    with open(os.environ["EDITOR_AJUSTES"], encoding="utf-8") as f:
        ajustes = json.load(f)
    ajustes.pop("buscar_actualizaciones", None)
    ajustes["idioma"] = "de"
    with open(os.environ["EDITOR_AJUSTES"], "w", encoding="utf-8") as f:
        json.dump(ajustes, f)
    os.environ.pop("MOVIOLA_IDIOMA", None)
    poner(w, 390, 844)
    ok(recargar(w) and esperar(w, visible("act-pregunta")), "(vuelve a preguntar, en alemán)")
    ok(esperar(w, "document.getElementById('btn-act-si').textContent === 'Ja, sag mir Bescheid'", 10), "traducida", texto(w, "btn-act-si"))
    r = js(w, "(() => { const c = document.getElementById('bienvenida').getBoundingClientRect(); return ['btn-act-si', 'btn-act-no'].map((i) => { const r = document.getElementById(i).getBoundingClientRect(); return r.left >= c.left && r.right <= c.right + 0.5; }); })()")
    ok(r == [True, True], "y los dos botones entran", str(r))

    print("=== 6. errores ===")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass

    def pedir_falso():
        pedidos.append(1)
        return json.dumps({"tag_name": "v" + MAYOR}).encode("utf-8")
    ac._pedir = pedir_falso
    sistema.webbrowser.open = lambda url: abiertos.append(url) or True
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=900)
        webview.start(correr, (webview.windows[0],))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
