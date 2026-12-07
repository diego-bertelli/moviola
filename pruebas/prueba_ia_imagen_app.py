# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fase 14 en la interfaz, con la ventana REAL y sin los programas instalados: «Mejorar la resolución (IA)» en el catálogo,
avisando qué falta, y la lista «Cámara lenta» de la sección Velocidad (repetir, inventar rápido o inventar con IA).

Uso:  python -I pruebas/prueba_ia_imagen_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-ia-app-"), "ajustes.json")
os.environ["MOVIOLA_REALESRGAN"] = os.environ["MOVIOLA_RIFE"] = os.path.join(tempfile.gettempdir(), "no-existe-ia.exe")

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


def elegir_clip(w, pista):
    w.evaluate_js("""(() => { const p = S.proy.pistas.find(x => x.id === %s); const c = p.clips[0];
                       S.sel = {grupo: c.grupo, clip: c.id}; actualizarSeleccion(); })()""" % json.dumps(pista))
    time.sleep(0.6)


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
    video = ex.crear_fuente(os.path.join(ex.TMP, "ia-app.mp4"), dur=4)
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.ruta === " + json.dumps(video) + " && document.getElementById('cargando').hidden", 60), "abre el video")

    print("=== 1. el efecto en el catálogo ===")
    ok(esperar(w, "fx.catalogo && !!fx.catalogo.mejorar_resolucion", 10), "«Mejorar la resolución (IA)» está en el catálogo")
    e = js(w, "fx.catalogo.mejorar_resolucion")
    ok(e["nombre"] == "Mejorar la resolución (IA)" and e["categoria"] == "video" and [p["id"] for p in e["params"]] == ["escala", "tipo"],
       "de video, con «Agrandar» y «La imagen es»", str([p["id"] for p in e["params"]]))
    ok("Falta Real-ESRGAN" in e["aviso"], "sin el programa avisa qué falta", e["aviso"][:80])

    print("=== 2. la cámara lenta ===")
    elegir_clip(w, "V1")
    ok(js(w, "document.querySelector('[data-fxk=\"vel:suave\"]').closest('label').hidden"), "a 1× no se ofrece")
    w.evaluate_js("document.querySelector('[data-fxk=\"vel:0.5\"]').click()")
    ok(esperar(w, "S.proy.pistas[0].clips[0].velocidad === 0.5", 10), "a 0,5×")
    elegir_clip(w, "V1")
    e = js(w, "(() => { const s = document.querySelector('[data-fxk=\"vel:suave\"]'); return {visible: !s.closest('label').hidden, valor: s.value, "
              "opciones: [...s.options].map(o => o.value)}; })()")
    ok(e["visible"] and e["valor"] == "no" and e["opciones"] == ["no", "ffmpeg", "ia"], "ofrece repetir cuadros, inventarlos rápido o con IA", str(e))
    w.evaluate_js("(() => { const s = document.querySelector('[data-fxk=\"vel:suave\"]'); s.value = 'ia'; s.dispatchEvent(new Event('change')); })()")
    ok(esperar(w, "S.proy.pistas[0].clips[0].interpolar === 'ia'", 10), "«con IA» queda guardado en el clip", str(js(w, "S.proy.pistas[0].clips[0].interpolar")))
    elegir_clip(w, "V1")
    ok(esperar(w, "[...document.querySelectorAll('#vel-cuerpo .fx__nota')].some(n => n.textContent.includes('Falta RIFE'))", 5),
       "y avisa que falta RIFE")
    w.evaluate_js("(() => { const s = document.querySelector('[data-fxk=\"vel:suave\"]'); s.value = 'ffmpeg'; s.dispatchEvent(new Event('change')); })()")
    ok(esperar(w, "S.proy.pistas[0].clips[0].interpolar === true", 10), "«rápido» es el de antes (FFmpeg)")
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, "S.proy.pistas[0].clips[0].interpolar === 'ia'", 5), "y se deshace")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-ia-app-cache-"), "cache")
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
