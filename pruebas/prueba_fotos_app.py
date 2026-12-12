# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El modo Fotos en la ventana REAL: el conmutador Video | Fotos, el marco, abrir una foto, volver al video sin perder nada, y volver a Fotos.

Uso:  python -I pruebas/prueba_fotos_app.py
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
TMP = tempfile.mkdtemp(prefix="prueba-fotos-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")
os.environ["AEROGRAFO_DATOS"] = os.path.join(TMP, "aero")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def js(w, expresion):
    r = w.evaluate_js("JSON.stringify((() => { return " + expresion + "; })())")
    return json.loads(r) if r else None


def esperar(w, condicion, tiempo=30.0, paso=0.25):
    t0 = time.time()
    while time.time() - t0 < tiempo:
        try:
            if js(w, condicion):
                return True
        except Exception:
            pass
        time.sleep(paso)
    return False


MARCO = "document.getElementById('modo-fotos')"


def correr(w, api):
    try:
        _correr(w, api)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, api):
    time.sleep(3)
    print("=== 1. al abrir, Video y sin marco ===")
    ok(api.hay_modo_fotos() is True and esperar(w, "!document.getElementById('modos').hidden && !document.getElementById('btn-editar-foto').hidden"),
       "esta copia trae Fotos: se ven el conmutador y «Editar una foto»")
    ok(js(w, "document.getElementById('modo-video').getAttribute('aria-pressed') === 'true' && document.getElementById('modo-fotos') === null"),
       "arranca en Video y el marco todavía no existe (no se carga Fotos si no se usa)")
    ok(js(w, "!!document.getElementById('btn-editar-foto')"), "la bienvenida tiene «Editar una foto»")
    w.evaluate_js("window.__teclas = 0; window.addEventListener('keydown', () => { window.__teclas++; })")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'x', bubbles: true}))")
    ok(js(w, "window.__teclas") == 1, "en Video las teclas llegan a la página")

    print("=== 2. entrar a Fotos ===")
    w.evaluate_js("document.getElementById('btn-editar-foto').click()")
    ok(esperar(w, MARCO + " && !" + MARCO + ".hidden && document.body.classList.contains('modo-fotos')"), "«Editar una foto» entra a Fotos y crea el marco")
    ok(esperar(w, MARCO + ".contentDocument && " + MARCO + ".contentDocument.title === 'Aerografo' && !!" + MARCO + ".contentWindow.subir"),
       "el marco carga la página de Fotos en esta ventana (mismo servidor)")
    caja = js(w, "(() => { const r = " + MARCO + ".getBoundingClientRect(); const b = document.getElementById('barra').getBoundingClientRect(); "
                 "return {top: Math.round(r.top), barra: Math.round(b.bottom), ancho: Math.round(r.width), iw: window.innerWidth, ih: window.innerHeight, alto: Math.round(r.height)}; })()")
    ok(abs(caja["top"] - caja["barra"]) <= 2 and caja["ancho"] >= caja["iw"] - 2 and caja["top"] + caja["alto"] <= caja["ih"] + 2, "el marco ocupa lo que queda debajo de la barra", str(caja))
    ok(js(w, "document.getElementById('espacio').offsetParent === null"), "el espacio del video no se ve (pero sigue ahí)")
    ok(js(w, "document.getElementById('modo-fotos-btn').getAttribute('aria-pressed') === 'true' && document.getElementById('modo-video').getAttribute('aria-pressed') === 'false'"),
       "el conmutador marca Fotos")
    w.evaluate_js("window.__teclas = 0")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'x', bubbles: true}))")
    ok(js(w, "window.__teclas") == 0, "con Fotos a la vista, los atajos del video no actúan")

    print("=== 3. abrir una foto adentro ===")
    w.evaluate_js("""(async () => {
        const c = document.createElement('canvas'); c.width = 160; c.height = 100; const x = c.getContext('2d');
        x.fillStyle = '#c85a3c'; x.fillRect(0, 0, 160, 100); x.fillStyle = '#3c78c8'; x.fillRect(40, 20, 60, 50);
        const blob = await new Promise(r => c.toBlob(r, 'image/png'));
        const f = %s.contentWindow;
        window.__subida = f.subir(new f.File([blob], 'prueba.png', {type: 'image/png'}));
    })()""" % MARCO)
    ok(esperar(w, "(() => { const d = " + MARCO + ".contentDocument; return !!d && !d.getElementById('lienzo').hidden && d.getElementById('foto').naturalWidth > 0; })()"),
       "la foto se abre en Fotos y se ve")

    print("=== 3b. una sola barra ===")
    D = MARCO + ".contentDocument"
    ok(js(w, D + ".documentElement.classList.contains('dentro') && " + D + ".querySelector('.marca').offsetParent === null && "
             + D + ".querySelector('.barra__der').offsetParent === null"), "con ?dentro=1 Fotos esconde su marca, «Abrir foto…» y «Exportar…»")
    ok(js(w, D + ".getElementById('b-deshacer').offsetParent !== null && " + D + ".getElementById('b-antes').offsetParent !== null"),
       "y deja solo la tira con Deshacer, Rehacer, Ver original y Restablecer")
    ok(esperar(w, "document.getElementById('nombre-archivo').textContent === 'prueba' && !document.getElementById('btn-exportar').disabled"),
       "la barra de Moviola muestra el nombre de la foto y habilita «Exportar…»")
    ok(js(w, "['btn-guardar', 'btn-guardar-como', 'btn-ir-inicio', 'btn-presets'].every((i) => document.getElementById(i).offsetParent === null) && document.querySelector('#barra .acel').offsetParent === null"),
       "se esconde lo del video: guardar, aceleración y presets")
    ok(js(w, "['btn-abrir-barra', 'btn-exportar', 'btn-acerca', 'modos'].every((i) => document.getElementById(i).offsetParent !== null)"),
       "quedan: conmutador, «Abrir…», «Exportar…» y «Acerca de»")
    ok(js(w, "getComputedStyle(" + D + ".body).backgroundColor === getComputedStyle(document.body).backgroundColor"), "Fotos y Moviola tienen el mismo fondo")
    w.evaluate_js("document.getElementById('btn-exportar').click()")
    ok(esperar(w, D + ".getElementById('d-exportar').open"), "«Exportar…» de la barra abre la exportación de la foto")
    w.evaluate_js(D + ".getElementById('d-exportar').close()")

    print("=== 4. volver al video no pierde nada ===")
    w.evaluate_js("document.getElementById('modo-video').click()")
    ok(esperar(w, MARCO + ".hidden && !document.body.classList.contains('modo-fotos')"), "«Video» oculta el marco y vuelve el espacio del video")
    ok(js(w, "document.getElementById('nombre-archivo').textContent === 'Ningún video abierto' && document.getElementById('btn-exportar').disabled"),
       "la barra vuelve a lo del video (nombre y «Exportar…» como estaban)")
    ok(js(w, "document.getElementById('espacio').offsetParent !== null"), "el espacio del video se ve otra vez")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'x', bubbles: true}))")
    ok(js(w, "window.__teclas") == 1, "y las teclas vuelven a llegarle")
    w.evaluate_js("document.getElementById('modo-fotos-btn').click()")
    ok(esperar(w, "!" + MARCO + ".hidden"), "«Fotos» muestra el marco otra vez")
    ok(js(w, "(() => { const d = " + MARCO + ".contentDocument; return !d.getElementById('lienzo').hidden && d.getElementById('foto').naturalWidth > 0; })()"),
       "la foto sigue abierta: el marco no se recargó")
    ok(js(w, "document.querySelectorAll('iframe#modo-fotos').length") == 1, "hay un solo marco")

    print("=== 5. errores ===")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=900)
        webview.start(correr, (webview.windows[0], api))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
