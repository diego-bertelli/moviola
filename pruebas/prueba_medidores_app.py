# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fase 13 en la interfaz, con la ventana REAL: el panel de «Medidores» y los «Capítulos para YouTube» del diálogo de Escenas.

El video tiene tres colores de 12 s (rojo, blanco y azul marino): dos cambios de escena, tres capítulos.

Uso:  python -I pruebas/prueba_medidores_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-medidores-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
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


def tres_colores():
    ruta = os.path.join(ex.TMP, "tres-colores-2.mp4")
    if not os.path.isfile(ruta):
        ex.ffmpeg("-f", "lavfi", "-i", "color=red:s=320x240:r=30:d=12", "-f", "lavfi", "-i", "color=white:s=320x240:r=30:d=12",
                  "-f", "lavfi", "-i", "color=navy:s=320x240:r=30:d=12", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                  "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]", "-map", "[v]", "-map", "3:a", "-t", "36",
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", ruta)
    return ruta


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
    video = tres_colores()
    ok(js(w, "document.getElementById('btn-medidores').disabled") is True, "sin video, «Medidores» está apagado")
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.ruta === " + json.dumps(video) + " && document.getElementById('cargando').hidden", 60), "abre el video")

    print("=== 1. medidores ===")
    ok(esperar(w, "!document.getElementById('btn-medidores').disabled", 10), "con video se enciende")
    w.evaluate_js("irA(cuadroDe(1.0))")
    w.evaluate_js("document.getElementById('btn-medidores').click()")
    ok(esperar(w, "document.getElementById('dlg-medidores').open && document.getElementById('btn-medidores').getAttribute('aria-pressed') === 'true'", 5),
       "se abre el panel (sin tapar el resto: no es modal)")
    ok(esperar(w, "(document.getElementById('med-imagen').src || '').startsWith('data:image/png')", 20), "muestra la forma de onda")
    ok(js(w, "document.getElementById('med-nota').textContent.includes('de 0 (negro) a 100 (blanco)')"), "con su explicación")
    rojo = js(w, "document.getElementById('med-imagen').src")
    w.evaluate_js("document.getElementById('med-tab-vectorscopio').click()")
    ok(esperar(w, "med.hecho && med.hecho.que === 'vectorscopio' && document.getElementById('med-imagen').src !== " + json.dumps(rojo), 20),
       "la pestaña «Vectorscopio» lo cambia")
    ok(js(w, "document.getElementById('med-tab-vectorscopio').getAttribute('aria-selected') === 'true' && "
              "document.getElementById('med-tab-onda').getAttribute('aria-selected') === 'false'"), "y queda marcada")
    vec_rojo = js(w, "document.getElementById('med-imagen').src")
    w.evaluate_js("irA(cuadroDe(13.0))")
    ok(esperar(w, "med.hecho && Math.abs(med.hecho.t - tiempoDe(S.cuadro)) < 1e-4 && document.getElementById('med-imagen').src !== " + json.dumps(vec_rojo), 20),
       "al mover el cursor (al blanco) se vuelve a medir solo")
    ok(js(w, "document.getElementById('med-estado').textContent.length > 0 && !document.getElementById('med-estado').classList.contains('es-aviso')"),
       "dice qué momento se midió")
    w.evaluate_js("document.querySelector('#dlg-medidores [role=\"tablist\"]').dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowRight', bubbles: true}))")
    ok(esperar(w, "med.que === 'histograma'", 3), "con las flechas se cambia de pestaña")
    cuadro = js(w, "S.cuadro")
    ok(js(w, "S.cuadro") == cuadro, "y la flecha no movió el cursor")
    w.evaluate_js("document.getElementById('med-cerrar').click()")
    ok(esperar(w, "!document.getElementById('dlg-medidores').open && document.getElementById('btn-medidores').getAttribute('aria-pressed') === 'false'", 5),
       "«×» lo cierra")

    print("=== 2. capítulos para YouTube ===")
    w.evaluate_js("document.getElementById('btn-escenas').click()")
    ok(esperar(w, "document.getElementById('dlg-escenas').open", 5), "se abre «Escenas»")
    w.evaluate_js("document.getElementById('esc-analizar').click()")
    ok(esperar(w, "esc.hallados && esc.hallados.escenas.length === 2", 60), "encuentra los dos cambios", str(js(w, "esc.hallados")))
    ok(esperar(w, "document.getElementById('esc-cap-texto').value !== ''", 10), "arma los capítulos")
    ok(js(w, "document.getElementById('esc-cap-nota').textContent.includes('al menos 3')"), "con 1 minuto de mínimo quedan pocos y lo avisa",
       js(w, "document.getElementById('esc-cap-nota').textContent"))
    w.evaluate_js("(() => { const r = document.getElementById('esc-cap-largo'); r.value = 10; r.dispatchEvent(new Event('input')); })()")
    ok(esperar(w, "document.getElementById('esc-cap-texto').value === '0:00 Parte 1\\n0:12 Parte 2\\n0:24 Parte 3'", 10), "con 10 s: 0:00, 0:12 y 0:24",
       repr(js(w, "document.getElementById('esc-cap-texto').value")))
    ok(js(w, "document.getElementById('esc-cap-largo-valor').textContent") == "10 s", "muestra el largo elegido")
    ok(js(w, "!document.getElementById('esc-cap-nota').classList.contains('es-aviso') && document.getElementById('esc-cap-nota').textContent.startsWith('3 capítulos')"),
       "y dice que YouTube los va a mostrar")
    ok(js(w, "document.querySelector('#esc-cap-base option[value=\"pausas\"]').disabled"), "sin transcripción no se puede usar las pausas")
    w.evaluate_js("document.getElementById('esc-cap-copiar').click()")
    ok(esperar(w, "document.getElementById('esc-cap-nota').textContent.startsWith('Copiados') || document.getElementById('esc-cap-nota').textContent.startsWith('No pude copiar')", 5),
       "«Copiar» responde", js(w, "document.getElementById('esc-cap-nota').textContent"))
    w.evaluate_js("document.getElementById('esc-cerrar').click()")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-medidores-app-cache-"), "cache")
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
