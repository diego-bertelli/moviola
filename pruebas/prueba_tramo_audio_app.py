# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los efectos sobre el tramo marcado (modo solo audio), con la ventana REAL.

Un tono de 20 s. Se marca un tramo (con Mayús + arrastrar sobre la onda, y con los botones Entrada y Salida) y se aplican Silencio, Aplicar (dB),
Fundidos, Invertir y Normalizar: cada uno cambia el proyecto en un solo paso de «Deshacer», los botones están apagados sin tramo, y un
valor fuera de rango avisa. El sonido de cada efecto se mide aparte (pruebas/prueba_tramo_audio.py).

Uso:  python -I pruebas/prueba_zoom_onda_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-tramo-app-"), "ajustes.json")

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


def clips_audio(w):
    return js(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips.map((c) => [Math.round(c.inicio * 100) / 100, Math.round((c.hasta - c.desde) * 100) / 100, c.volumen, !!c.reversa]))")


def _correr(w):
    time.sleep(3)
    audio = os.path.join(ex.TMP, "tono-20.wav")
    if not os.path.isfile(audio):
        ex.ffmpeg("-f", "lavfi", "-i", "sine=f=220:r=44100:d=20", "-af", "volume=2,pan=stereo|c0=c0|c1=c0", "-ar", "44100", audio)
    w.evaluate_js("abrir(" + json.dumps(audio) + ")")
    ok(esperar(w, "S.soloAudio === true && !document.getElementById('panel-audio').hidden && S.picos.length > 0", 60), "abre el audio en modo solo audio")
    time.sleep(0.5)
    botones = ["tr-silencio", "tr-fade-in", "tr-fade-out", "tr-normalizar", "tr-invertir", "tr-aplicar"]

    print("=== 1. sin tramo marcado ===")
    ok(js(w, "!document.getElementById('tramo-audio').hidden"), "el panel «Tramo marcado» está a la vista")
    ok(all(js(w, "document.getElementById(%s).disabled" % json.dumps(b)) for b in botones), "todos sus botones están apagados")
    ok(js(w, "document.getElementById('tramo-aviso').hidden") is False, "y explica cómo marcar un tramo")

    print("=== 2. Mayús + arrastrar marca el tramo ===")
    w.evaluate_js("""(() => { const c = document.getElementById('onda-grande'); const b = c.getBoundingClientRect();
        const ev = (tipo, f) => c.dispatchEvent(new PointerEvent(tipo, {clientX: b.left + b.width * f, clientY: b.top + 30, button: 0, pointerId: 9, shiftKey: true, bubbles: true}));
        ev('pointerdown', 0.25); ev('pointermove', 0.5); ev('pointermove', 0.75); ev('pointerup', 0.75); })()""")
    ok(esperar(w, "S.marcaIn != null && S.marcaOut != null", 5), "queda marcado un tramo")
    ok(js(w, "Math.abs(S.marcaIn - 5) < 0.3 && Math.abs(S.marcaOut - 15) < 0.3"), "de 5 a 15 s (del 25 % al 75 % del audio)", "%s - %s" % (js(w, "S.marcaIn"), js(w, "S.marcaOut")))
    ok(js(w, "tiempoDe(S.cuadro) < 1"), "y el cursor no se movió (arrastrar con Mayús no es ir a un lugar)")
    ok(not any(js(w, "document.getElementById(%s).disabled" % json.dumps(b)) for b in botones), "los botones se encienden")
    ok(js(w, "document.getElementById('tramo-aviso').hidden") is True, "y el aviso se va")

    print("=== 3. Silencio, Deshacer ===")
    w.evaluate_js("document.getElementById('tr-silencio').click()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 3", 10), "el audio se parte en tres")
    cl = clips_audio(w)
    ok(len(cl) == 3 and cl[1][2] == 0 and cl[0][2] == 1 and cl[2][2] == 1 and abs(cl[1][1] - 10) < 0.5, "el del medio (unos 10 s) queda en volumen 0", str(cl))
    ok(js(w, "S.marcaIn != null && S.marcaOut != null"), "y el tramo sigue marcado (para encadenar otro efecto)")
    w.evaluate_js("document.getElementById('btn-deshacer').click()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 1", 10), "un solo «Deshacer» lo devuelve entero")

    print("=== 4. subir o bajar (dB) ===")
    w.evaluate_js("(() => { const i = document.getElementById('tr-db'); i.value = -6; })()")
    w.evaluate_js("document.getElementById('tr-aplicar').click()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 3", 10), "aplica la ganancia al tramo")
    cl = clips_audio(w)
    ok(abs(cl[1][2] - 0.5012) < 0.01 and cl[0][2] == 1, "-6 dB son 0,5 de volumen (solo en el tramo)", str(cl))
    w.evaluate_js("document.getElementById('btn-deshacer').click()")
    esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 1", 10)
    w.evaluate_js("(() => { document.getElementById('tr-db').value = 99; document.getElementById('tr-aplicar').click(); })()")
    ok(esperar(w, "document.getElementById('avisos').textContent.includes('entre -40 y 12')", 5), "99 dB avisa que va de -40 a 12")
    ok(len(clips_audio(w)) == 1, "y no cambia nada")
    w.evaluate_js("(() => { document.getElementById('tr-db').value = 12; document.getElementById('tr-aplicar').click(); })()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 3", 10), "12 dB (casi cuatro veces) se aplica")
    w.evaluate_js("document.getElementById('tr-aplicar').click()")
    ok(esperar(w, "document.getElementById('avisos').textContent.includes('400')", 10), "otros 12 dB pasarían de 400 %: lo dice", js(w, "document.getElementById('avisos').textContent"))
    ok(len(clips_audio(w)) == 3 and clips_audio(w)[1][2] < 4.0, "y el rechazo no toca nada: sigue como estaba", str(clips_audio(w)))
    w.evaluate_js("document.getElementById('btn-deshacer').click()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 1", 10), "y un «Deshacer» deja el audio entero")

    print("=== 5. fundidos, invertir y normalizar ===")
    w.evaluate_js("document.getElementById('tr-fade-in').click()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).some((c) => c.claves && c.claves.volumen && c.claves.volumen.length === 2)", 10), "el fundido de entrada pone dos claves de volumen en el tramo")
    w.evaluate_js("document.getElementById('btn-deshacer').click()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 1", 10), "(deshacer el fundido)")
    w.evaluate_js("document.getElementById('tr-invertir').click()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).filter((c) => c.reversa).length === 1", 10), "invertir deja un solo clip al revés")
    w.evaluate_js("document.getElementById('btn-deshacer').click()")
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 1", 10), "(deshacer la inversión)")
    w.evaluate_js("document.getElementById('tr-normalizar').click()")
    # el tono vale 0,25 de amplitud (-12 dB): para llegar a -1 dB hay que multiplicar por 3,55
    ok(esperar(w, "S.proy.pistas.filter((p) => p.tipo === 'audio').flatMap((p) => p.clips).length === 3", 20), "normalizar parte el audio", str(clips_audio(w)))
    cl = clips_audio(w)
    ok(len(cl) == 3 and abs(cl[1][2] - 3.55) < 0.15 and cl[0][2] == 1 and cl[2][2] == 1 and not cl[1][3], "y le pone la ganancia que lleva el pico a -1 dB (x3,55) solo en el tramo", str(cl))
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")


def correr(w):
    try:
        _correr(w)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba terminó sin excepciones", repr(e))
    finally:
        w.destroy()


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-zoom-onda-cache-"), "cache")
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
