# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fase 12 en la interfaz, con la ventana REAL: «Sincronizar con el audio de la cámara» y la tarjeta de «Limpiar la voz (IA)».

Uso:  python -I pruebas/prueba_sincronizar_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-sincro-app-"), "ajustes.json")
os.environ["MOVIOLA_DEEPFILTER"] = os.path.join(tempfile.gettempdir(), "no-existe-deep-filter.exe")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402
import prueba_sincronizar as ps  # noqa: E402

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


def elegir_clip(w, pista, indice=0):
    w.evaluate_js("""(() => { const p = S.proy.pistas.find(x => x.id === %s); const c = p.clips[%d];
                       S.sel = {grupo: c.grupo, clip: c.id}; actualizarSeleccion(); })()""" % (json.dumps(pista), indice))
    time.sleep(0.5)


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
    T = ex.TMP
    x = ps.escena(42)
    video = ps.camara(os.path.join(T, "camara-app.mp4"), ps.escribir_wav(os.path.join(T, "cam-app.wav"), ps.grabar(x, 5.0, 27.0, 0.9, 0.01, 2)), 22)
    grab = ps.escribir_wav(os.path.join(T, "grabador-app.wav"), ps.grabar(x, 6.5, 30.0, 0.4, 0.005, 3, suavizar=4))
    otro = ps.escribir_wav(os.path.join(T, "otro-app.wav"), ps.grabar(ps.escena(30, semilla=77), 0, 20, 0.8, 0.01, 5))

    print("=== 1. la seccion aparece solo con un audio extra elegido ===")
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.ruta === " + json.dumps(video) + " && document.getElementById('cargando').hidden", 60), "abre el video de la camara")
    w.evaluate_js("llamar('agregar_audio', [%s, 0.0]).then(r => aplicarProyecto(r.proyecto))" % json.dumps(grab))
    ok(esperar(w, "S.proy.pistas.some(p => p.id === 'A2')", 20), "se agrega el audio del grabador en A2")
    elegir_clip(w, "V1")
    ok(js(w, "document.getElementById('sec-sincro').hidden") is True, "con el video elegido no aparece «Sincronizar»")
    elegir_clip(w, "A1")
    ok(js(w, "document.getElementById('sec-sincro').hidden") is True, "con el audio de la camara tampoco")
    elegir_clip(w, "A2")
    ok(js(w, "!document.getElementById('sec-sincro').hidden && document.getElementById('btn-sincro').textContent") == "Sincronizar con el audio de la cámara",
       "con el grabador elegido si, con su boton")

    print("=== 2. sincronizar ===")
    w.evaluate_js("document.getElementById('btn-sincro').click()")
    ok(esperar(w, "S.proy.pistas.find(p => p.id === 'A2').clips[0].inicio > 0", 30), "lo corre")
    inicio = js(w, "S.proy.pistas.find(p => p.id === 'A2').clips[0].inicio")
    ok(abs(inicio - 1.5) < 0.002, "al lugar exacto (1,500 s)", str(inicio))
    ok(esperar(w, "(document.getElementById('sincro-nota') || {}).textContent === 'Listo: lo corrí 1,500 s más adelante.'", 5),
       "y lo dice", js(w, "(document.getElementById('sincro-nota') || {}).textContent"))
    ok(js(w, "!!document.getElementById('btn-sincro-silenciar')"), "ofrece silenciar el audio de la camara")
    w.evaluate_js("document.getElementById('btn-sincro-silenciar').click()")
    ok(esperar(w, "S.proy.pistas.find(p => p.id === 'A1').silenciada === true", 5), "y lo silencia")
    ok(esperar(w, "!document.getElementById('btn-sincro-silenciar')", 5), "el boton se va una vez silenciado")
    w.evaluate_js("operar('deshacer', [])")
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, "S.proy.pistas.find(p => p.id === 'A2').clips[0].inicio === 0 && !S.proy.pistas.find(p => p.id === 'A1').silenciada", 5),
       "dos «Deshacer» lo dejan todo como estaba")

    print("=== 3. un audio que no tiene nada que ver ===")
    w.evaluate_js("llamar('agregar_audio', [%s, 0.0]).then(r => aplicarProyecto(r.proyecto))" % json.dumps(otro))
    ok(esperar(w, "S.proy.pistas.some(p => p.id === 'A3')", 20), "se agrega otro audio")
    elegir_clip(w, "A3")
    w.evaluate_js("document.getElementById('btn-sincro').click()")
    ok(esperar(w, "[...document.querySelectorAll('#avisos .aviso')].some(a => a.textContent.includes('No encontré dónde coinciden'))", 30),
       "avisa que no coinciden")
    ok(js(w, "S.proy.pistas.find(p => p.id === 'A3').clips[0].inicio") == 0, "y no lo mueve")
    ok(esperar(w, "!document.getElementById('btn-sincro').disabled", 5), "el boton vuelve a estar disponible")

    print("=== 4. «Limpiar la voz (IA)» sin el programa instalado ===")
    e = js(w, "fx.catalogo && fx.catalogo.limpiar_voz && {nombre: fx.catalogo.limpiar_voz.nombre, aviso: fx.catalogo.limpiar_voz.aviso}")
    ok(e and e["nombre"] == "Limpiar la voz (IA)" and "Falta DeepFilterNet" in e["aviso"], "esta en el catalogo y avisa que falta el programa", str(e))
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-sincro-app-cache-"), "cache")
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
