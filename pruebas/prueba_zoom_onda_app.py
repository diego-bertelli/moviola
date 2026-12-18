# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El zoom real de la onda grande (modo solo audio), con la ventana REAL.

Un audio de 120 s con un tono de 100 Hz. Sin acercarse, los 2000 picos de siempre dibujan un bloque liso (cada columna resume 60 ms,
seis ciclos enteros); acercado a 50 ms, la onda tiene que verse de verdad (sube y baja), y eso solo puede salir de los picos del tramo
(API picos_rango). Comprueba además los botones, la rueda, la barrita de resumen, el cursor y el clic para ir a un lugar con la
ventana movida, el pellizco con dos dedos (zoom y desplazamiento), y que la tecla 0 la vuelve a ajustar.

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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-zoom-onda-"), "ajustes.json")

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


# cuántas alturas distintas tiene la onda dibujada (un bloque liso tiene una o dos; una onda de verdad, muchas)
ALTURAS = """(() => {
  const c = document.getElementById('onda-grande-lienzo');
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
  const alturas = new Set();
  for (let x = 0; x < c.width; x += 1) {
    let n = 0;
    for (let y = 0; y < c.height; y++) { if (d[(y * c.width + x) * 4 + 3] > 40) n++; }
    alturas.add(n);
  }
  return alturas.size;
})()"""


def _correr(w):
    time.sleep(3)
    audio = os.path.join(ex.TMP, "tono-120.wav")
    if not os.path.isfile(audio):
        ex.ffmpeg("-f", "lavfi", "-i", "sine=f=100:r=44100:d=120", "-af", "volume=4", "-ar", "44100", audio)
    w.evaluate_js("abrir(" + json.dumps(audio) + ")")
    ok(esperar(w, "S.soloAudio === true && !document.getElementById('panel-audio').hidden && S.picos.length > 0", 60), "abre el audio en modo solo audio")
    time.sleep(0.5)

    print("=== 1. sin acercarse ===")
    ok(js(w, "document.getElementById('ov-zoom').textContent") == "Ajustado", "dice «Ajustado»")
    ok(js(w, "document.getElementById('ov-menos').disabled") is True, "«−» está apagado")
    ok(js(w, "document.getElementById('onda-resumen').hidden") is True, "la barrita de resumen no se ve")
    ok(esperar(w, "ventanaOnda().zoom === 1 && Math.abs(ventanaOnda().largo - S.duracion) < 1e-6", 5), "la ventana es todo el audio")
    liso = js(w, ALTURAS)
    ok(liso is not None and liso <= 4, "a 2000 picos la onda de un tono parejo es un bloque liso", "%s alturas distintas" % liso)

    print("=== 2. los botones y la rueda ===")
    w.evaluate_js("document.getElementById('ov-mas').click()")
    ok(esperar(w, "Math.abs(ventanaOnda().zoom - 1.5) < 1e-6", 5), "«+» acerca 1,5 veces")
    ok(js(w, "document.getElementById('ov-zoom').textContent") == "1,5×", "y lo dice", js(w, "document.getElementById('ov-zoom').textContent"))
    ok(js(w, "document.getElementById('onda-resumen').hidden") is False, "aparece la barrita de resumen")
    w.evaluate_js("document.getElementById('ov-menos').click()")
    ok(esperar(w, "ventanaOnda().zoom === 1", 5), "«−» vuelve a ajustar")
    w.evaluate_js("document.getElementById('onda-grande').dispatchEvent(new WheelEvent('wheel', {deltaY: -100, clientX: document.getElementById('onda-grande').getBoundingClientRect().left + 10, bubbles: true, cancelable: true}))")
    ok(esperar(w, "ventanaOnda().zoom > 1.2", 5), "la rueda hacia arriba acerca")
    v = js(w, "ventanaOnda()")
    ok(v["ini"] < 5, "y acerca donde está el mouse (a la izquierda: la ventana sigue empezando cerca del principio)", "ini %.2f" % v["ini"])
    w.evaluate_js("ondaAplicarZoom(4, 60, 0.5)")
    ok(esperar(w, "Math.abs(ventanaOnda().ini + ventanaOnda().largo / 2 - 60) < 0.01", 5), "el zoom deja quieto el instante que se le pide (60 s al medio)")
    antes = js(w, "ventanaOnda().ini")
    w.evaluate_js("document.getElementById('onda-grande').dispatchEvent(new WheelEvent('wheel', {deltaY: 100, shiftKey: true, bubbles: true, cancelable: true}))")
    ok(esperar(w, "ventanaOnda().ini > %r" % antes, 5), "shift + rueda desplaza la ventana a la derecha")

    print("=== 3. el acercamiento muestra la onda de verdad ===")
    w.evaluate_js("ondaAplicarZoom(2400, 60, 0.5)")          # una ventana de 50 ms: cinco ciclos de 100 Hz
    ok(esperar(w, "Math.abs(ventanaOnda().largo - 0.05) < 0.001", 5), "la ventana pasó a 50 ms", str(js(w, "ventanaOnda()")))
    ok(esperar(w, "ondaVista.cache.some((k) => k.picos.length > 100)", 20), "llegaron los picos de ese tramo (picos_rango)")
    time.sleep(0.4)
    ok(esperar(w, "(" + ALTURAS + ") > 15", 10), "y la onda se dibuja con su forma (muchas alturas distintas)", "%s alturas" % js(w, ALTURAS))
    ok(js(w, "ondaVista.cache.length") <= 12, "la memoria de tramos tiene tope")
    ok(js(w, "ondaVista.cola.size") == 0, "no queda nada por pedir")

    print("=== 4. la barrita de resumen, el cursor y el clic ===")
    w.evaluate_js("ondaAplicarZoom(30, 60, 0.5)")           # ventana de 4 s
    ok(esperar(w, "Math.abs(ventanaOnda().largo - 4) < 0.01", 5), "zoom 30: la ventana es de 4 s")
    ancho = js(w, "parseFloat(document.getElementById('onda-resumen-ventana').style.width)")
    ok(ancho is not None and abs(ancho - 100 / 30) < 0.2, "la ventanita de la barra mide 1/30", "%s %%" % ancho)
    w.evaluate_js("""(() => { const r = document.getElementById('onda-resumen'); const b = r.getBoundingClientRect();
        r.dispatchEvent(new PointerEvent('pointerdown', {clientX: b.left + b.width * 0.25, clientY: b.top + 3, button: 0, pointerId: 7, bubbles: true}));
        r.dispatchEvent(new PointerEvent('pointerup', {pointerId: 7, bubbles: true})); })()""")
    ok(esperar(w, "Math.abs(ventanaOnda().ini + ventanaOnda().largo / 2 - 30) < 0.5", 5), "tocar la barrita a 1/4 centra la ventana en 30 s")
    w.evaluate_js("irA(cuadroDe(31.0))")
    ok(esperar(w, "Math.abs(tiempoDe(S.cuadro) - 31) < 0.1", 5), "el cursor va a 31 s")
    ok(esperar(w, "document.getElementById('onda-grande-cursor').hidden === false && Math.abs(parseFloat(document.getElementById('onda-grande-cursor').style.left) - 100 * (tiempoDe(S.cuadro) - ventanaOnda().ini) / ventanaOnda().largo) < 0.5", 5),
       "y se ve en el lugar de la ventana que corresponde")
    w.evaluate_js("irA(cuadroDe(100.0))")
    ok(esperar(w, "ventanaOnda().ini <= 100 && ventanaOnda().fin >= 100", 5), "un salto fuera de la ventana la trae hasta el cursor")
    ok(esperar(w, "document.getElementById('onda-grande-cursor').hidden === false", 5), "y el cursor se ve")
    w.evaluate_js("""(() => { const c = document.getElementById('onda-grande'); const b = c.getBoundingClientRect();
        c.dispatchEvent(new PointerEvent('pointerdown', {clientX: b.left + b.width * 0.5, clientY: b.top + 20, button: 0, pointerId: 8, bubbles: true}));
        c.dispatchEvent(new PointerEvent('pointerup', {pointerId: 8, bubbles: true})); })()""")
    ok(esperar(w, "Math.abs(tiempoDe(S.cuadro) - (ventanaOnda().ini + ventanaOnda().largo / 2)) < 0.15", 5),
       "tocar el medio de la onda lleva el cursor al medio de la ventana (no al medio del audio)",
       "cursor %.2f, medio de la ventana %.2f" % (js(w, "tiempoDe(S.cuadro)"), js(w, "ventanaOnda().ini + ventanaOnda().largo / 2")))

    print("=== 5. teclas y reinicio ===")
    w.evaluate_js("window.dispatchEvent(new KeyboardEvent('keydown', {key: '0', bubbles: true, cancelable: true}))")
    ok(esperar(w, "ventanaOnda().zoom === 1", 5), "la tecla 0 vuelve a ajustar")
    w.evaluate_js("window.dispatchEvent(new KeyboardEvent('keydown', {key: '+', bubbles: true, cancelable: true}))")
    ok(esperar(w, "Math.abs(ventanaOnda().zoom - 1.5) < 1e-6", 5), "la tecla + acerca la onda (en solo audio no mueve el zoom de la línea de tiempo)")
    ok(js(w, "lt.zoom") == 1, "el zoom de la línea de tiempo quedó como estaba")
    print("=== 6. la regla de tiempo ===")
    ok(js(w, "etiquetaReglaOnda(3725.5, 1)") == "1:02:05" and js(w, "etiquetaReglaOnda(75.25, 0.01)") == "1:15,25" and js(w, "etiquetaReglaOnda(0, 10)") == "0:00",
       "las etiquetas: horas, minutos, segundos y fracciones según el paso", str([js(w, "etiquetaReglaOnda(3725.5, 1)"), js(w, "etiquetaReglaOnda(75.25, 0.01)")]))
    w.evaluate_js("ondaAplicarZoom(1)")
    ok(esperar(w, "ventanaOnda().zoom === 1", 5), "(todo el audio de nuevo)")
    r = js(w, "(() => { const m = marcasReglaOnda(ventanaOnda(), 800); return {paso: m.paso, n: m.marcas.length, mayores: m.marcas.filter((x) => x.mayor).length, primera: m.marcas[0].etiqueta}; })()")
    ok(r["paso"] >= 10 and r["primera"] == "0:00" and 5 <= r["mayores"] <= 12, "los 120 s en 800 px: marcas cada 10 s o más, empieza en 0:00", str(r))
    w.evaluate_js("ondaAplicarZoom(2400, 60, 0.5)")
    ok(esperar(w, "Math.abs(ventanaOnda().largo - 0.05) < 0.001", 5), "(a 50 ms)")
    r = js(w, "(() => { const m = marcasReglaOnda(ventanaOnda(), 800); return {paso: m.paso, n: m.marcas.length, etiquetas: m.marcas.filter((x) => x.mayor).map((x) => x.etiqueta)}; })()")
    ok(r["paso"] <= 0.01 and 4 <= r["n"] <= 60 and all(__import__("re").match(r"^0:5[9]|^1:00", e) for e in r["etiquetas"]), "a 50 ms: marcas de milésimas alrededor de 1:00", str(r))
    ok(js(w, "(() => { const c = document.getElementById('onda-regla'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 40) n++; return n; })()") > 50,
       "y la regla está dibujada en pantalla")
    print("=== 7. dos dedos (pellizco) ===")
    w.evaluate_js("ondaAplicarZoom(1)")
    ok(esperar(w, "ventanaOnda().zoom === 1", 5), "(todo el audio de nuevo)")

    def dedos(eventos):
        # eventos: [(tipo, id, fraccion del ancho)]
        w.evaluate_js("""(() => { const c = document.getElementById('onda-grande'); const b = c.getBoundingClientRect();
            %s.forEach(([tipo, id, f]) => c.dispatchEvent(new PointerEvent(tipo, {clientX: b.left + b.width * f, clientY: b.top + 40, button: 0,
              pointerId: id, pointerType: 'touch', isPrimary: id === 31, bubbles: true}))); })()""" % json.dumps(eventos))

    dedos([("pointerdown", 31, 0.40), ("pointerdown", 32, 0.60)])
    dedos([("pointermove", 31, 0.30), ("pointermove", 32, 0.70)])         # la distancia entre los dedos se duplica
    ok(esperar(w, "Math.abs(ventanaOnda().zoom - 2) < 0.05", 5), "separar los dedos al doble acerca al doble", str(js(w, "ventanaOnda()")))
    ok(js(w, "Math.abs(ventanaOnda().ini + 0.5 * ventanaOnda().largo - 60) < 0.6"), "y el instante que estaba entre los dedos (60 s) sigue entre los dedos")
    dedos([("pointermove", 31, 0.40), ("pointermove", 32, 0.80)])         # los dos dedos 10 % a la derecha, misma distancia
    ok(esperar(w, "Math.abs(ventanaOnda().ini - 24) < 1.5", 5), "moverlos juntos desplaza la ventana (el contenido va con los dedos)", str(js(w, "ventanaOnda()")))
    ok(js(w, "Math.abs(ventanaOnda().zoom - 2) < 0.05"), "sin cambiar el zoom")
    dedos([("pointermove", 31, 0.45), ("pointermove", 32, 0.55)])         # juntarlos: aleja
    ok(esperar(w, "ventanaOnda().zoom < 1.2", 5), "juntar los dedos aleja", str(js(w, "ventanaOnda().zoom")))
    antes = js(w, "S.cuadro")
    dedos([("pointerup", 32, 0.55), ("pointermove", 31, 0.90), ("pointerup", 31, 0.90)])
    time.sleep(0.4)
    ok(js(w, "S.cuadro") == antes, "al levantar un dedo, el que queda no mueve el cursor", "%s -> %s" % (antes, js(w, "S.cuadro")))
    ok(js(w, "ondaVista.arrastrando") is False, "y al levantar los dos, todo queda suelto")
    # y un dedo solo sigue siendo «ir a un lugar»
    dedos([("pointerdown", 33, 0.50), ("pointerup", 33, 0.50)])
    ok(esperar(w, "Math.abs(tiempoDe(S.cuadro) - (ventanaOnda().ini + ventanaOnda().largo / 2)) < 0.3", 5), "un dedo solo sigue llevando el cursor al lugar tocado")
    print("=== 8. onda en estéreo ===")
    # Filas con pintura en cada mitad de la onda grande, con el cursor y el borde fuera de la cuenta (una columna del medio)
    medir = """(() => { const c = document.querySelector('#onda-grande canvas'); const x = Math.floor(c.width * 0.5); const h = c.height;
        const d = c.getContext('2d').getImageData(x, 0, 1, h).data; let arriba = 0, abajo = 0;
        for (let y = 0; y < h; y++) { if (d[y * 4 + 3] > 40) { if (y < h / 2) arriba++; else abajo++; } }
        return {arriba, abajo, h}; })()"""
    es = os.path.join(ex.TMP, "estereo-20.wav")
    if not os.path.isfile(es):
        ex.ffmpeg("-f", "lavfi", "-i", "sine=f=220:r=44100:d=20", "-f", "lavfi", "-i", "sine=f=330:r=44100:d=20", "-filter_complex",
                  "[0]volume=8[a];[1]volume=1.2[b];[a][b]amerge=inputs=2", "-ar", "44100", es)
    w.evaluate_js("abrir(" + json.dumps(es) + ")")
    ok(esperar(w, "S.soloAudio === true && S.picos.length > 0 && S.duracion > 19", 60), "abre un audio estéreo (izquierdo fuerte, derecho flojo)")
    ok(esperar(w, "ondaVista.cache.some((k) => k.canales)", 20), "la página pide el detalle y le llegan los dos canales", str(js(w, "ondaVista.cache.map((k) => !!k.canales)")))
    time.sleep(0.4)
    m = js(w, medir)
    ok(m["arriba"] > 30 and m["abajo"] > 3 and m["arriba"] > m["abajo"] * 2.5, "se dibujan dos carriles: el de arriba (izquierdo) bastante más alto que el de abajo", str(m))
    w.evaluate_js("ondaAplicarZoom(8)")
    ok(esperar(w, "ventanaOnda().zoom === 8", 5), "(zoom 8)")
    time.sleep(1.2)
    m2 = js(w, medir)
    ok(m2["arriba"] > m2["abajo"] * 2.5, "con zoom siguen los dos carriles", str(m2))
    mono = os.path.join(ex.TMP, "tono-120.wav")
    w.evaluate_js("abrir(" + json.dumps(mono) + ")")
    ok(esperar(w, "S.soloAudio === true && S.duracion > 100 && ondaVista.cache.some((k) => k.picos.length)", 60), "abre uno mono")
    ok(js(w, "(() => { const fid = S.proy.pistas.find((p) => p.tipo === 'audio').clips[0].fuente; const mios = ondaVista.cache.filter((k) => k.fid === fid && k.picos.length); return mios.length > 0 && mios.every((k) => !k.canales); })()"),
       "el detalle del mono no trae canales: se dibuja una sola onda")
    m3 = js(w, medir)
    ok(abs(m3["arriba"] - m3["abajo"]) <= 6 and m3["arriba"] > 20, "y las dos mitades son simétricas (una sola onda centrada)", str(m3))
    w.evaluate_js("ondaAplicarZoom(1)")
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
