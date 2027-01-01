# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El audio separado en la vista previa, con la ventana REAL: cuando ya no coincide con la imagen (se corrió, o quedó debajo de
un video sin sonido o de una foto) tiene que sonar igual, desde su propio lugar, y el <video> va mudo.

Uso:  python -I pruebas/prueba_audio_separado_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-audio-separado-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_pistas_exportar as pe  # noqa: E402
from prueba_pistas_app import esperar, ir, js  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


MAS = """
window.__x = document.createElement('canvas');
// lo que se ve de la película en el visor: [número de cuadro escrito en la imagen, color de una esquina]. Los videos de prueba miden 640 x 360
window.__visto = () => {
  const v = el.capaVideo, n = v.hidden ? document.getElementById('capa-cuadro') : v;
  const w = n.naturalWidth || n.videoWidth, h = n.naturalHeight || n.videoHeight, B = %d;
  if (!w) return null;
  __x.width = w; __x.height = h;
  const x = __x.getContext('2d'); x.drawImage(n, 0, 0, w, h);
  let num = 0;
  const x0 = (640 - 12 * B) / 2;
  for (let i = 0; i < 12; i++) { const d = x.getImageData(Math.floor((x0 + (i + 0.5) * B) / 640 * w), Math.floor(h / 2), 1, 1).data; if (d[0] + d[1] + d[2] > 384) num += (1 << i); }
  const c = x.getImageData(Math.floor(w * 0.95), Math.floor(h * 0.05), 1, 1).data;
  return [num, [c[0], c[1], c[2]]];
};
// el sonido que se oye ahora: qué clips de audio extra andan, y dónde
window.__suenan = () => { const o = {}; previa.extras.forEach((a, id) => { if (!a.paused && !a.muted) { const h = buscarClip(id); o[(h ? h.pista.id : '?') + ':' + id] = a.currentTime; } }); return o; };
// anota lo que pasa mientras se reproduce, desde la página: la prueba tarda en preguntar y se perdería lo que dura poco
window.__grabar = (cada) => {
  clearInterval(window.__reloj);
  window.__cinta = [];
  const t0 = performance.now();
  window.__reloj = setInterval(() => {
    const v = el.capaVideo;
    __cinta.push([Math.round(performance.now() - t0), S.reproduciendo, !!S.negro, tiempoDe(S.cuadro), v.hidden, v.paused, __visto(), __suenan(), v.muted]);
  }, cada || 40);
};
window.__parar = () => { clearInterval(window.__reloj); return window.__cinta; };
window.__play = () => document.getElementById('btn-play').click();
window.__huecos = () => [...document.querySelectorAll('#tira .hueco')].map((d) => [Number(d.dataset.inicio), d.classList.contains('hueco--sel'), d.textContent, d.offsetWidth]);
window.__segs = () => S.segs.map((s) => [Math.round(s.inicio * 1000) / 1000, Math.round(s.fin * 1000) / 1000, !!s.negro]);
""" % pe.BLOQUE


def tocar(w, elemento, espera=0.8):
    w.evaluate_js("document.getElementById(%s).click()" % json.dumps(elemento))
    time.sleep(espera)


def elegir(w, t, pista):
    punto(w, "pointerdown", t, pista)
    punto(w, "pointerup", t, pista)
    time.sleep(0.4)



ESTADO = "({mudo: el.capaVideo.muted, t: tiempoDe(S.cuadro), a: [...previa.extras.values()].filter((x) => !x.paused && !x.muted).map((x) => x.currentTime)})"


def sonar(w, cuando):
    """Reproduce desde `cuando` y devuelve el estado medio segundo largo después, sin parar antes."""
    ir(w, cuando)
    w.evaluate_js("reproducir()")
    time.sleep(0.9)
    e = js(w, ESTADO)
    w.evaluate_js("pausar()")
    time.sleep(0.3)
    return e


def _correr(w, video):
    time.sleep(3)
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.proy && S.proy.pistas.some((p) => p.id === 'A1' && p.clips.length === 1) && el.capaVideo.readyState >= 2", 60), "abre el video")
    e = sonar(w, 1.0)
    ok(not e["mudo"] and not e["a"], "antes de separar, el sonido lo da el video", str(e))
    w.evaluate_js("operar('desenlazar', [pistaDe('V1').clips[0].grupo])")
    ok(esperar(w, "pistaDe('A1').clips[0].grupo !== pistaDe('V1').clips[0].grupo", 10), "«Separar audio»")
    e = sonar(w, 1.0)
    ok(not e["mudo"] and not e["a"], "separado y sin mover, también", str(e))
    w.evaluate_js("operar('mover_clip', [pistaDe('A1').clips[0].id, 2])")
    ok(esperar(w, "Math.abs(pistaDe('A1').clips[0].inicio - 2) < 0.1", 10), "el audio corrido 2 s")
    e = sonar(w, 4.0)
    ok(e["mudo"] and len(e["a"]) == 1 and abs(e["a"][0] - (e["t"] - 2)) < 0.4, "suena desde su lugar y el video va mudo", str(e))
    e = sonar(w, 0.3)
    ok(e["mudo"] and not e["a"], "y antes de que empiece no suena nada", str(e))

    # para saber qué suena se miraba, en cada cuadro de la reproducción, cada clip contra toda la principal: con 600 cortes (una charla sin
    # silencios) eran 360.000 cuentas por cuadro y la imagen se trababa. Se cuentan las cuentas, no el tiempo: no depende de la máquina
    w.evaluate_js("""window.__cuentas = 0; window.__sdv = sonidoDelVideo; sonidoDelVideo = (a, b) => { __cuentas++; return __sdv(a, b); };
        operar('dividir_varios', [Array.from({length: 120}, (_, i) => (i + 1) * 2 / 30)]);""")
    ok(esperar(w, "pistaDe('V1').clips.length > 100 && pistaDe('A1').clips.length >= 1", 20), "muchos cortes", str(js(w, "[pistaDe('V1').clips.length, pistaDe('A1').clips.length]")))
    primera = js(w, "(previaTick(3), __cuentas)")
    n = js(w, "(__cuentas = 0, Array.from({length: 30}, (_, i) => previaTick(3 + i / 30)), __cuentas)")
    ok(n <= 30 * 4, "reproduciendo no se vuelve a mirar cada clip contra toda la principal", "%d cuentas en 30 cuadros (la primera vez, %d)" % (n, primera))
    w.evaluate_js("operar('mover_clip', [pistaDe('A1').clips[0].id, 0])")
    time.sleep(1.0)
    ok(js(w, "pistaDe('A1').clips.every((c) => suenaAparte(c) === calcularAparte(c))"), "y al cambiar algo se hace de nuevo: lo guardado es lo de ahora")
    w.evaluate_js("sonidoDelVideo = __sdv")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")


def correr(w, video):
    try:
        _correr(w, video)
    except Exception as e:
        ok(False, "la prueba terminó sin excepciones", repr(e))
    finally:
        w.destroy()


def main():
    video = pe.crear("app-base.mp4", "red", 9, tono="sube")
    api = app.API()
    api.cache = os.path.join(pe.TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=950)
        webview.start(correr, (webview.windows[0], video))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
