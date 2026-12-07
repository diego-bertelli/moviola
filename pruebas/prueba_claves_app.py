# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fase 18 en la interfaz, con la ventana REAL: las claves (keyframes) de un ajuste animable. El botón ◆ pone y quita la clave
de la línea roja, el deslizador muestra el valor interpolado y, con claves, mover el deslizador cambia la de la línea roja;
◀ ▶ van de clave en clave; el logo del visor sigue la animación; soltar el logo con el lugar animado pone x e y en un solo
paso de «Deshacer»; el volumen del clip de audio también se anima; «Sin claves» vuelve al valor fijo; los rombos del clip
en la línea de tiempo.

Uso:  python -I pruebas/prueba_claves_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-claves-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_claves as pc  # noqa: E402
import prueba_exportar as ex  # noqa: E402

fallos = []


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


def correr(w):
    try:
        _correr(w)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


CAMPO = "[...document.querySelectorAll('.campo--kf')].find(c => c.firstChild.textContent.trim().startsWith(%s))"


def campo(nombre):
    return CAMPO % json.dumps(nombre)


def ir(w, t):
    w.evaluate_js("irA(cuadroDe(%s))" % t)
    time.sleep(0.4)


def efecto(w, i=0):
    return js(w, "S.proy.pistas.find(p => p.id === 'V1').clips[0].efectos[%d]" % i)


def _correr(w):
    time.sleep(3)
    video = pc.crear_gris(os.path.join(ex.TMP, "claves-app.mp4"))
    logo = pc.crear_logo(os.path.join(ex.TMP, "claves-app.png"))
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.ruta === " + json.dumps(video) + " && document.getElementById('cargando').hidden", 60), "abre el video")
    cid = js(w, "S.proy.pistas.find(p => p.id === 'V1').clips[0].id")
    w.evaluate_js("operar('agregar_efecto', [%s, 'superponer', {archivo: %s, posicion: 'libre'}])" % (json.dumps(cid), json.dumps(logo)))
    ok(esperar(w, "S.proy.pistas[0].clips[0].efectos.length === 1", 10), "pone el logo")
    w.evaluate_js("(() => { const b = document.querySelector('.clip--video'); const r = b.getBoundingClientRect();"
                  " b.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, clientX: r.left + 20, clientY: r.top + 10, button: 0}));"
                  " b.dispatchEvent(new PointerEvent('pointerup', {bubbles: true, button: 0})); b.click(); })()")
    ok(esperar(w, "document.querySelectorAll('.campo--kf').length >= 4", 10), "el clip elegido muestra los controles de claves",
       str(js(w, "[...document.querySelectorAll('.campo--kf')].map(c => c.firstChild.textContent.trim())")))

    print("=== 1. poner claves con ◆ y con el deslizador ===")
    ir(w, 1.0)
    w.evaluate_js(campo("Tamaño") + ".querySelector('.kf__rombo').click()")
    ok(esperar(w, "(S.proy.pistas[0].clips[0].efectos[0].claves || {}).tamano", 10), "◆ pone una clave con el valor de ahora")
    ok(js(w, campo("Tamaño") + ".querySelector('.kf__rombo').classList.contains('kf__rombo--aca')"), "◆ queda marcado en esa clave")
    ir(w, 4.0)
    w.evaluate_js("(() => { const r = " + campo("Tamaño") + ".querySelector('input[type=range]'); r.value = '60'; r.dispatchEvent(new Event('change')); })()")
    ok(esperar(w, "S.proy.pistas[0].clips[0].efectos[0].claves.tamano.length === 2", 10), "con claves, el deslizador pone otra")
    e = efecto(w)
    ok(e["claves"]["tamano"] == [[1.0, 20], [4.0, 60]] and e["params"]["tamano"] == 20, "claves en 1 s y 4 s; el valor fijo no cambia", str(e.get("claves")))
    ir(w, 2.5)
    v = js(w, "[" + campo("Tamaño") + ".querySelector('input[type=range]').value, " + campo("Tamaño") + ".querySelector('output').textContent]")
    ok(v == ["40", "40 %"], "a mitad de camino el deslizador muestra el valor interpolado", str(v))
    ancho = js(w, "(() => { const i = document.querySelector('.logo-visor'); return i ? i.getBoundingClientRect().width / medioVisor().getBoundingClientRect().width * 100 : -1; })()")
    ok(abs(ancho - 40) < 1.5, "el logo del visor tiene el tamaño interpolado", "%.1f %%" % ancho)
    ok(js(w, "document.querySelectorAll('.clip--video .clip__kf').length") == 2, "dos rombos en el clip de la línea de tiempo")

    print("=== 2. ir de clave en clave y quitar ===")
    w.evaluate_js(campo("Tamaño") + ".querySelectorAll('.kf__btn')[2].click()")
    ok(esperar(w, "Math.abs(tiempoDe(S.cuadro) - 4) < 0.05", 5), "▶ va a la clave siguiente")
    w.evaluate_js(campo("Tamaño") + ".querySelectorAll('.kf__btn')[0].click()")
    ok(esperar(w, "Math.abs(tiempoDe(S.cuadro) - 1) < 0.05", 5), "◀ va a la anterior")
    w.evaluate_js(campo("Tamaño") + ".querySelector('.kf__rombo').click()")
    ok(esperar(w, "S.proy.pistas[0].clips[0].efectos[0].claves.tamano.length === 1", 10), "◆ sobre una clave la quita")
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, "S.proy.pistas[0].clips[0].efectos[0].claves.tamano.length === 2", 10), "«Deshacer» la vuelve a poner")

    print("=== 3. arrastrar el logo con el lugar animado ===")
    ir(w, 0.5)
    w.evaluate_js(campo("Lugar: de izquierda") + ".querySelector('.kf__rombo').click()")
    ok(esperar(w, "(S.proy.pistas[0].clips[0].efectos[0].claves || {}).x", 10), "clave en x")
    ir(w, 3.5)
    w.evaluate_js("(() => { const img = document.querySelector('.logo-visor'); const r = img.getBoundingClientRect(); const m = medioVisor().getBoundingClientRect();"
                  " img.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, button: 0, clientX: r.left + 5, clientY: r.top + 5, pointerId: 1}));"
                  " img.dispatchEvent(new PointerEvent('pointermove', {bubbles: true, clientX: m.left + 5, clientY: m.top + 5, pointerId: 1}));"
                  " img.dispatchEvent(new PointerEvent('pointerup', {bubbles: true, clientX: m.left + 5, clientY: m.top + 5, pointerId: 1})); })()")
    ok(esperar(w, "(S.proy.pistas[0].clips[0].efectos[0].claves || {}).y", 10), "soltar el logo pone claves de x e y")
    e = efecto(w)
    ok(len(e["claves"]["x"]) == 2 and len(e["claves"]["y"]) == 2 and e["claves"]["y"][0][1] == 50.0 and e["claves"]["x"][1][1] == 0,
       "y arranca en su valor fijo donde empieza x, y las dos terminan arriba a la izquierda", str(e["claves"]))
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, "!S.proy.pistas[0].clips[0].efectos[0].claves.y", 10), "un solo «Deshacer» saca las dos")

    print("=== 4. volumen ===")
    ir(w, 1.0)
    w.evaluate_js(campo("Volumen") + ".querySelector('.kf__rombo').click()")
    ok(esperar(w, "(S.proy.pistas.find(p => p.id === 'A1').clips[0].claves || {}).volumen", 10), "◆ en el volumen")
    ir(w, 3.0)
    w.evaluate_js("(() => { const v = document.getElementById('volumen'); v.value = '20'; v.dispatchEvent(new Event('change')); })()")
    ok(esperar(w, "S.proy.pistas.find(p => p.id === 'A1').clips[0].claves.volumen.length === 2", 10), "el deslizador del volumen pone otra")
    ir(w, 2.0)
    ok(js(w, "document.getElementById('volumen-valor').textContent") == "60 %", "a mitad de camino muestra 60 %",
       js(w, "document.getElementById('volumen-valor').textContent"))
    w.evaluate_js(campo("Volumen") + ".querySelector('.kf__borrar').click()")
    ok(esperar(w, "!S.proy.pistas.find(p => p.id === 'A1').clips[0].claves", 10), "«Sin claves» vuelve al volumen fijo")

    print("=== 5. fuera del clip ===")
    w.evaluate_js("operar('dividir', [3.0])")
    ok(esperar(w, "S.proy.pistas[0].clips.length === 2", 10), "corta el clip en dos")
    ok(js(w, "JSON.stringify(S.proy.pistas[0].clips[0].efectos[0].claves) === JSON.stringify(S.proy.pistas[0].clips[1].efectos[0].claves)"),
       "las dos mitades llevan las claves")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-claves-app-cache-"), "cache")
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
