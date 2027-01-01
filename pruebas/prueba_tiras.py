# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las miniaturas de la línea de tiempo (motor/tiras.py): que se armen leyendo solo los cuadros clave cuando alcanza, y que muestren
lo que hay en ese momento del video.

Uso:  python -I pruebas/prueba_tiras.py

Abrir un video decodificaba el archivo entero para sacar 120 miniaturas: cinco minutos de un celular tardaban 45 s. En los videos de
prueba la imagen ES el momento (una barra que avanza), así que de cada miniatura se lee de qué segundo es.
"""

import os
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from motor import herramienta, tiras  # noqa: E402

TMP = tempfile.mkdtemp(prefix="prueba-tiras-")
W, H, FPS = 320, 180, 10
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def video(nombre, segundos, *opciones):
    """Un video donde lo blanco llega hasta la fracción del tiempo que pasó."""
    ruta = os.path.join(TMP, nombre)
    p = subprocess.Popen([herramienta("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (W, H), "-framerate", str(FPS), "-i", "-",
                          "-pix_fmt", "yuv420p", *opciones, ruta], stdin=subprocess.PIPE)
    n = segundos * FPS
    for i in range(n):
        im = np.zeros((H, W), np.uint8)
        im[:, :round(W * i / n)] = 255
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("no se pudo crear " + nombre)
    return ruta


def momentos(t, segundos):
    """De qué segundo es cada miniatura de la tira."""
    im = np.asarray(Image.open(t["archivo"]).convert("L")).astype(float)
    a = t["ancho_mini"]
    return [im[20:60, k * a:(k + 1) * a].mean() / 255.0 * segundos for k in range(t["cantidad"])]


def armar(ruta, segundos):
    """(la tira, cuántos cuadros pasaron por los filtros, cuántas veces corrió FFmpeg)."""
    dicho = []
    real = tiras._correr

    def espia(*a, **k):
        dicho.append(real(*a, **k))
        return dicho[-1]
    tiras._correr = espia
    try:
        t = tiras.tira(ruta, os.path.join(TMP, "t.png"), segundos, 120, 90)
    finally:
        tiras._correr = real
    return t, dicho


def main():
    print("=== 1. cuadros clave cada segundo, como graba un celular ===")
    s = 240
    v = video("celular.mp4", s, "-c:v", "libx264", "-preset", "ultrafast", "-g", str(FPS), "-sc_threshold", "0", "-bf", "0")
    t, dicho = armar(v, s)
    leidos = len(tiras._CUADRO.findall(dicho[0]))
    ok(len(dicho) == 1 and leidos == s, "se leen solo los cuadros clave: %d de %d cuadros" % (leidos, s * FPS), "FFmpeg corrió %d vez" % len(dicho))
    ok(t["cantidad"] == 120 and t["alto_mini"] == 90 and Image.open(t["archivo"]).size == (t["ancho_mini"] * 120, 90), "y están las 120 miniaturas, con sus medidas", str(t))
    m = momentos(t, s)
    peor = max(abs(x - k * s / 120.0) for k, x in enumerate(m))
    ok(peor <= 1.5 * s / 120.0 + 1.0, "cada una es de su momento", "la que más se aleja, %.1f s (hay una cada %.1f s)" % (peor, s / 120.0))
    entero = os.path.join(TMP, "entero.png")
    tiras._generar(v, entero, 120.0 / s, 90, 120)
    e = momentos(dict(t, archivo=entero), s)
    peor = max(abs(a - b) for a, b in zip(m, e))
    ok(peor <= 1.0 + 0.8, "y es la misma que decodificando todo, o a menos de un cuadro clave", "%.1f s" % peor)

    print("=== 2. el último cuadro clave lejos del final ===")
    v = video("cola.mp4", s, "-c:v", "libx264", "-preset", "ultrafast", "-g", "36", "-sc_threshold", "0", "-bf", "0")
    t, dicho = armar(v, s)
    m = momentos(t, s)
    ok(len(dicho) == 1 and t["cantidad"] == 120 and m[-1] > s - 8, "la tira llega hasta el final: no le faltan las últimas", "%d miniaturas, la última es del segundo %.0f de %d" % (t["cantidad"], m[-1], s))
    ok(all(b >= a - 0.8 for a, b in zip(m, m[1:])), "y van en orden")

    print("=== 3. cuadros clave muy separados ===")
    v = video("separados.mp4", s, "-c:v", "libx264", "-preset", "ultrafast", "-g", "9999", "-sc_threshold", "0", "-bf", "0")
    t, dicho = armar(v, s)
    m = momentos(t, s)
    peor = max(abs(x - k * s / 120.0) for k, x in enumerate(m))
    ok(len(dicho) == 2 and len(tiras._CUADRO.findall(dicho[0])) == 1, "con uno solo en todo el video no alcanza: se decodifica todo", "FFmpeg corrió %d veces" % len(dicho))
    ok(t["cantidad"] >= 119 and peor <= 1.5 * s / 120.0 + 0.8, "y las miniaturas son de su momento", "%d miniaturas, peor %.1f s" % (t["cantidad"], peor))

    print("=== 4. un video corto ===")
    v = video("corto.mp4", 12, "-c:v", "libx264", "-preset", "ultrafast", "-g", str(FPS), "-bf", "0")
    t, dicho = armar(v, 12)
    m = momentos(t, 12)
    ok(len(dicho) >= 1 and len(tiras._CUADRO.findall(dicho[0])) >= 100, "se decodifica entero, como siempre", "%d miniaturas" % t["cantidad"])
    ok(max(abs(x - k * 12 / t["cantidad"]) for k, x in enumerate(m)) < 0.5, "y cada una es de su momento")

    print("=== 5. otros formatos ===")
    for nombre, opciones in (("vp9.webm", ("-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-g", str(FPS))), ("mpeg4.avi", ("-c:v", "mpeg4", "-g", str(FPS), "-q:v", "3")),
                             ("mjpeg.mov", ("-c:v", "mjpeg", "-q:v", "3", "-pix_fmt", "yuvj420p"))):
        v = video(nombre, 120, *opciones)
        t, dicho = armar(v, 120)
        m = momentos(t, 120)
        peor = max(abs(x - k) for k, x in enumerate(m))
        ok(t["cantidad"] >= 119 and peor <= 3.0, "%s: las miniaturas son de su momento" % nombre, "%d, peor %.1f s, cuadros leídos %d de 1200" % (t["cantidad"], peor, len(tiras._CUADRO.findall(dicho[0]))))
    mal = os.path.join(TMP, "roto.mp4")
    with open(mal, "wb") as f:
        f.write(b"esto no es un video")
    try:
        tiras.tira(mal, os.path.join(TMP, "x.png"), 240, 120, 90)
        ok(False, "un archivo que no es un video da error")
    except RuntimeError as e:
        ok("ffmpeg" in str(e), "un archivo que no es un video da error, como antes", str(e)[:60])

    print()
    print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
