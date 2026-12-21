# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Claves con curvas en la interfaz, con la ventana REAL: la lista para elegir la curva de la clave de la línea roja, que el
proyecto la guarde, que el deslizador y el visor sigan la curva (y el recorte del resorte), el dibujo en la fila de claves,
«Deshacer», y que mover la clave o cambiarle el valor no le saque la curva.

Uso:  python -I pruebas/prueba_curvas_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-curvas-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_claves as pc  # noqa: E402
import prueba_exportar as ex  # noqa: E402
from motor import claves as cl  # noqa: E402

fallos = []
EFECTO = "S.proy.pistas[0].clips[0].efectos[0]"
CAMPO = "[...document.querySelectorAll('.campo--kf')].find(c => c.firstChild.textContent.trim().startsWith(%s))"


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def js(w, expresion):
    r = w.evaluate_js("JSON.stringify((() => { return " + expresion + "; })())")
    return json.loads(r) if r else None


def esperar(w, condicion, tiempo=30.0, paso=0.2):
    t0 = time.time()
    while time.time() - t0 < tiempo:
        try:
            if js(w, condicion):
                return True
        except Exception:
            pass
        time.sleep(paso)
    return False


def campo(nombre):
    return CAMPO % json.dumps(nombre)


def ir(w, t):
    w.evaluate_js("irA(cuadroDe(%s))" % t)
    time.sleep(0.4)


def lista_curva(w, nombre):
    return js(w, "(() => { const s = %s.querySelector('.kf__curva'); return {oculta: s.hidden, valor: s.value, opciones: [...s.options].map(o => o.value),"
                 " nombres: [...s.options].map(o => o.textContent)}; })()" % campo(nombre))


def elegir(w, nombre, curva):
    w.evaluate_js("(() => { const s = %s.querySelector('.kf__curva'); s.focus(); s.value = %s; s.dispatchEvent(new Event('change', {bubbles: true})); })()"
                  % (campo(nombre), json.dumps(curva)))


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
    video = pc.crear_gris(os.path.join(ex.TMP, "curvas-app.mp4"))
    logo = pc.crear_logo(os.path.join(ex.TMP, "curvas-app.png"))
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.ruta === " + json.dumps(video) + " && document.getElementById('cargando').hidden", 60), "abre el video")
    cid = js(w, "S.proy.pistas.find(p => p.id === 'V1').clips[0].id")
    w.evaluate_js("operar('agregar_efecto', [%s, 'superponer', {archivo: %s, posicion: 'libre'}])" % (json.dumps(cid), json.dumps(logo)))
    ok(esperar(w, "S.proy.pistas[0].clips[0].efectos.length === 1", 10), "pone el logo")
    eid = js(w, EFECTO + ".id")
    w.evaluate_js("(() => { const b = document.querySelector('.clip--video'); const r = b.getBoundingClientRect();"
                  " b.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, clientX: r.left + 20, clientY: r.top + 10, button: 0}));"
                  " b.dispatchEvent(new PointerEvent('pointerup', {bubbles: true, button: 0})); b.click(); })()")
    ok(esperar(w, "document.querySelectorAll('.campo--kf').length >= 4", 10), "el clip elegido muestra los controles de claves")

    print("=== 1. la lista de la curva ===")
    ok(lista_curva(w, "Tamaño")["oculta"], "sin claves no hay lista de curva")
    for t, v in ((1.0, 20), (3.0, 60), (5.0, 40)):
        w.evaluate_js("operar('clave_poner', [%s, %s, 'tamano', %s, %s])" % (json.dumps(cid), json.dumps(eid), t, v))
        esperar(w, "(%s.claves || {}).tamano && %s.claves.tamano.some(k => k[0] === %s)" % (EFECTO, EFECTO, t), 10)
    ok(js(w, EFECTO + ".claves.tamano") == [[1.0, 20], [3.0, 60], [5.0, 40]], "tres claves de tamaño, rectas")
    ir(w, 2.0)
    ok(lista_curva(w, "Tamaño")["oculta"], "con la línea roja entre dos claves, la lista no se ve")
    ir(w, 5.0)
    ok(lista_curva(w, "Tamaño")["oculta"], "ni sobre la última (no hay una siguiente)")
    ir(w, 1.0)
    e = lista_curva(w, "Tamaño")
    ok(not e["oculta"] and e["valor"] == "recta" and tuple(e["opciones"]) == cl.CURVAS, "sobre una clave que tiene otra después, aparece con las cinco curvas y dice «recta»", str(e))
    ok(e["nombres"] == ["Recta", "Suave al empezar", "Suave al terminar", "Suave en las dos puntas", "Resorte"], "con sus nombres", str(e["nombres"]))
    ok(js(w, "S.proy.version") == 1, "el proyecto es versión 1")

    print("=== 2. elegir una curva ===")
    elegir(w, "Tamaño", "entra")
    ok(esperar(w, EFECTO + ".claves.tamano[0][2] === 'entra'", 10), "elegir «Suave al empezar» la guarda en la clave")
    ok(js(w, EFECTO + ".claves.tamano") == [[1.0, 20, "entra"], [3.0, 60], [5.0, 40]] and js(w, "S.proy.version") == 2, "solo en esa clave, y el proyecto pasa a versión 2",
       str(js(w, EFECTO + ".claves.tamano")))
    ok(lista_curva(w, "Tamaño")["valor"] == "entra", "la lista muestra la curva guardada")
    ir(w, 2.0)
    v = js(w, "[" + campo("Tamaño") + ".querySelector('input[type=range]').value, " + campo("Tamaño") + ".querySelector('output').textContent]")
    ok(v == ["30", "30 %"], "a mitad de camino el deslizador muestra 30 (un cuarto del cambio), no 40", str(v))
    ancho = js(w, "(() => { const i = document.querySelector('.logo-visor'); return i ? i.getBoundingClientRect().width / medioVisor().getBoundingClientRect().width * 100 : -1; })()")
    ok(abs(ancho - 30) < 1.5, "y el logo del visor tiene ese tamaño", "%.1f %%" % ancho)
    ir(w, 4.0)
    ok(js(w, campo("Tamaño") + ".querySelector('input[type=range]').value") == "50", "el tramo siguiente sigue recto (50 a mitad de camino)")

    print("=== 3. el resorte y su tope ===")
    w.evaluate_js("operar('clave_poner', [%s, %s, 'opacidad', 1.0, 0.2])" % (json.dumps(cid), json.dumps(eid)))
    esperar(w, "(%s.claves || {}).opacidad" % EFECTO, 10)
    w.evaluate_js("operar('clave_poner', [%s, %s, 'opacidad', 3.0, 1.0])" % (json.dumps(cid), json.dumps(eid)))
    esperar(w, EFECTO + ".claves.opacidad.length === 2", 10)
    ir(w, 1.0)
    elegir(w, "Opacidad", "resorte")
    ok(esperar(w, EFECTO + ".claves.opacidad[0][2] === 'resorte'", 10), "resorte en la opacidad, que va de 0,2 a 1 (el tope del ajuste)")
    lista = [[1.0, 0.2, "resorte"], [3.0, 1.0]]
    libre = max(cl.valor_en(lista, 1.0 + k / 50.0) for k in range(101))
    pagina = js(w, "(() => { const c = S.proy.pistas[0].clips[0], e = c.efectos[0]; let m = -1e9; for (let k = 0; k <= 100; k++) m = Math.max(m, valorAnimado(c, e, 'opacidad', 1 + k / 50, 0)); return m; })()")
    ok(libre > 1.1 and pagina == 1.0, "la cuenta sola se pasaría de 1; en la página queda en 1", "sola %.3f; página %s" % (libre, pagina))
    medio = js(w, "(() => { const c = S.proy.pistas[0].clips[0], e = c.efectos[0]; return valorAnimado(c, e, 'opacidad', 1.2, 0); })()")
    ok(abs(medio - cl.valor_en(lista, 1.2, None, 0.05, 1.0)) < 1e-6, "y antes del tope da lo mismo que el motor", "%.4f" % medio)

    print("=== 4. el dibujo en la fila de claves ===")
    w.evaluate_js("document.querySelector('.clip__kf-abrir').click()")
    ok(esperar(w, "!document.getElementById('kf-carriles').hidden && document.querySelectorAll('.kf-carril').length === 2", 10), "se abren las dos filas (tamaño y opacidad)")
    filas = js(w, "[...document.querySelectorAll('.kf-carril')].map(f => ({nombre: f.querySelector('.kf-carril__rotulo').textContent,"
                  " puntos: f.querySelector('polyline').getAttribute('points').trim().split(' ').map(p => p.split(',').map(Number)),"
                  " curvas: [...f.querySelectorAll('.kf-rombo')].map(r => r.dataset.curva)}))")
    tam = next(f for f in filas if f["nombre"].startswith("Tamaño"))
    opa = next(f for f in filas if f["nombre"].startswith("Opacidad"))
    ok(tam["curvas"] == ["entra", "recta", "recta"] and opa["curvas"] == ["resorte", "recta"], "cada rombo sabe su curva", str([tam["curvas"], opa["curvas"]]))
    ok(len(tam["puntos"]) >= 5 + 20 and len(opa["puntos"]) >= 4 + 20, "un tramo con curva se dibuja con muchos puntos", "%d y %d" % (len(tam["puntos"]), len(opa["puntos"])))
    xs = [p[0] for p in tam["puntos"]]
    ok(xs == sorted(xs), "los puntos van de izquierda a derecha")
    # «entra»: a mitad del primer tramo la línea está más cerca del valor de salida (más abajo: y más grande) que en la recta
    x1, x3 = js(w, "[pxDe(1), pxDe(3)]")
    y1 = next(p[1] for p in tam["puntos"] if abs(p[0] - x1) < 0.6)
    y3 = next(p[1] for p in tam["puntos"] if abs(p[0] - x3) < 0.6)
    ymedio = min(tam["puntos"], key=lambda p: abs(p[0] - (x1 + x3) / 2))[1]
    ok(y3 < y1 and abs((y1 - ymedio) / (y1 - y3) - 0.25) < 0.06, "y dibuja la curva: a mitad de camino lleva un cuarto de la subida", "%.2f" % ((y1 - ymedio) / (y1 - y3)))
    ys = [p[1] for p in opa["puntos"]]
    ok(min(ys) >= 3.9, "el resorte dibujado no se sale por arriba de la fila (queda en el tope)", "y mínima %.1f" % min(ys))

    print("=== 5. deshacer, mover y cambiar el valor ===")
    w.evaluate_js("operar('clave_mover', [%s, %s, 'tamano', 1.0, 1.6])" % (json.dumps(cid), json.dumps(eid)))
    ok(esperar(w, EFECTO + ".claves.tamano[0][0] === 1.6", 10) and js(w, EFECTO + ".claves.tamano[0]") == [1.6, 20, "entra"], "mover la clave le deja la curva")
    ir(w, 1.6)
    w.evaluate_js("(() => { const r = %s.querySelector('input[type=range]'); r.value = '25'; r.dispatchEvent(new Event('change')); })()" % campo("Tamaño"))
    ok(esperar(w, EFECTO + ".claves.tamano[0][1] === 25", 10) and js(w, EFECTO + ".claves.tamano[0]") == [1.6, 25, "entra"], "cambiarle el valor con el deslizador, también",
       str(js(w, EFECTO + ".claves.tamano[0]")))
    elegir(w, "Tamaño", "recta")
    ok(esperar(w, EFECTO + ".claves.tamano[0].length === 2", 10), "elegir «Recta» le saca la curva")
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, EFECTO + ".claves.tamano[0][2] === 'entra'", 10) and lista_curva(w, "Tamaño")["valor"] == "entra", "«Deshacer» se la devuelve, y la lista lo muestra")
    ir(w, 1.0)
    elegir(w, "Opacidad", "recta")
    ok(esperar(w, EFECTO + ".claves.opacidad[0].length === 2", 10), "se saca el resorte de la opacidad")
    ir(w, 1.6)
    elegir(w, "Tamaño", "recta")
    ok(esperar(w, "S.proy.version === 1", 10), "sin ninguna curva el proyecto vuelve a ser versión 1")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-curvas-app-cache-"), "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1280, height=860)
        webview.start(correr, webview.windows[0])
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
