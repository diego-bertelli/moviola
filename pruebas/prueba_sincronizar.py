# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Sincronizar por el sonido (motor/sincronizar.py y Proyecto.colocar_audio), sin ventana.

Se arma una "escena" de 40 s con sonido que cambia todo el tiempo. La cámara graba una parte (con su ruido) y un
grabador graba otra (otro micrófono: menos agudos, otro volumen, otro ruido, otra frecuencia de muestreo).
Moviola tiene que encontrar dónde cae el grabador con un error menor a 2 ms.

Uso:  python -I pruebas/prueba_sincronizar.py
"""

import os
import subprocess
import sys
import wave

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import sincronizar as sincro  # noqa: E402
from motor.proyecto import Proyecto, ErrorEdicion  # noqa: E402

fallos = []
FS = 48000


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def escribir_wav(ruta, x, fs=FS):
    x = np.clip(x, -1, 1)
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    return ruta


def escena(segundos, semilla=1):
    """Sonido "de una charla": golpes de ruido filtrado y tonos que cambian, con pausas, todo al azar (pero fijo)."""
    r = np.random.default_rng(semilla)
    x = np.zeros(int(segundos * FS), np.float32)
    t = 0.0
    while t < segundos:
        dur = r.uniform(0.08, 0.6)
        n = int(dur * FS)
        i = int(t * FS)
        if i + n > len(x):
            break
        env = np.hanning(n).astype(np.float32)
        if r.random() < 0.5:
            f0 = r.uniform(110, 260)
            k = np.arange(n) / FS
            s = sum(np.sin(2 * np.pi * f0 * h * k) / h for h in range(1, 6))
        else:
            s = np.convolve(r.standard_normal(n), np.ones(6) / 6, mode="same")
        x[i:i + n] += 0.4 * env * s.astype(np.float32)
        t += dur + r.uniform(0.0, 0.35)
    return x


def grabar(x, desde, hasta, ganancia, ruido, semilla, suavizar=1):
    r = np.random.default_rng(semilla)
    y = x[int(desde * FS): int(hasta * FS)].copy()
    if suavizar > 1:                                   # otro microfono: menos agudos
        y = np.convolve(y, np.ones(suavizar) / suavizar, mode="same").astype(np.float32)
    return ganancia * y + ruido * r.standard_normal(len(y)).astype(np.float32)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def camara(ruta, audio_wav, dur):
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=%d" % dur, "-i", audio_wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", ruta)
    return ruta


def proyecto_con(video, grabaciones, antes=None):
    p = ex.armar(video)[0]
    if antes:
        antes(p)
    cids = []
    for g in grabaciones:
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", g],
                                 capture_output=True, text=True).stdout)
        fid = p.agregar_fuente(g, "audio", d, None, 1)
        cids.append(p.agregar_audio(fid, 0.0))
    return p, cids


def main():
    T = ex.TMP
    x = escena(42)
    cam_wav = escribir_wav(os.path.join(T, "cam.wav"), grabar(x, 5.0, 27.0, 0.9, 0.01, 2))
    video = camara(os.path.join(T, "camara.mp4"), cam_wav, 22)
    g1 = escribir_wav(os.path.join(T, "grab-antes.wav"), grabar(x, 2.0, 38.0, 0.3, 0.004, 3, suavizar=4), FS)
    # el grabador a 44,1 kHz y en otro formato
    g2_48 = escribir_wav(os.path.join(T, "grab-despues-48.wav"), grabar(x, 8.25, 30.0, 1.5, 0.02, 4, suavizar=3))
    g2 = os.path.join(T, "grab-despues.m4a")
    ffmpeg("-i", g2_48, "-ar", "44100", "-c:a", "aac", g2)
    otro = escribir_wav(os.path.join(T, "otra-cosa.wav"), grabar(escena(30, semilla=99), 0, 25, 0.8, 0.01, 5))

    print("=== 1. el grabador arrancó 3 s ANTES que la cámara ===")
    p, (c1,) = proyecto_con(video, [g1])
    r = sincro.sincronizar(p, c1)
    ok(abs(r["inicio"] - (-3.0)) < 0.002, "encuentra que empieza en -3,000 s", str(r))
    ok(r["nitidez"] >= sincro.NITIDEZ_MIN, "con un pico claro", str(r["nitidez"]))
    rec = p.colocar_audio(c1, r["inicio"])
    _, c = p.clip(c1)
    ok(abs(rec - 3.0) < 0.002 and abs(c["desde"] - 3.0) < 0.002 and c["inicio"] == 0.0,
       "se le recorta el principio y queda en el cero", "recorte=%s desde=%s inicio=%s" % (rec, c["desde"], c["inicio"]))
    ok(not p.validar(), "el proyecto queda válido", str(p.validar()))
    p.deshacer()
    _, c = p.clip(c1)
    ok(c["desde"] == 0.0 and c["inicio"] == 0.0, "deshacer lo deja como estaba")

    print("=== 2. el grabador arrancó 3,25 s DESPUÉS (otro formato y 44,1 kHz) ===")
    p, (c2,) = proyecto_con(video, [g2])
    r = sincro.sincronizar(p, c2)
    ok(abs(r["inicio"] - 3.25) < 0.002, "encuentra que empieza en 3,250 s", str(r))
    p.colocar_audio(c2, r["inicio"])
    _, c = p.clip(c2)
    ok(abs(c["inicio"] - 3.25) < 0.002 and c["desde"] == 0.0, "lo corre sin recortar", str(c["inicio"]))

    print("=== 3. con un corte en el medio del video ===")
    p, (c3,) = proyecto_con(video, [g2], antes=lambda p: p.borrar_rango(1.0, 2.0))   # lo que sigue se corre 1 s antes
    r = sincro.sincronizar(p, c3)
    # el grabador empieza en 3,25 de la camara; despues del corte eso es 2,25 en la linea de tiempo
    ok(abs(r["inicio"] - 2.25) < 0.002, "usa la línea de tiempo editada (2,250 s)", str(r))

    print("=== 4. un audio que no tiene nada que ver ===")
    p, (c4,) = proyecto_con(video, [otro])
    try:
        r = sincro.sincronizar(p, c4)
        ok(False, "avisa que no coinciden", str(r))
    except sincro.ErrorSincro as e:
        ok("No encontré" in str(e), "avisa que no coinciden y no mueve nada", str(e))

    print("=== 5. lo que no se puede ===")
    p, (c5,) = proyecto_con(video, [g1])
    a1 = p.pista("A1")["clips"][0]["id"]
    try:
        sincro.sincronizar(p, a1)
        ok(False, "el audio de la cámara no se sincroniza contra sí mismo")
    except sincro.ErrorSincro:
        ok(True, "el audio de la cámara no se sincroniza contra sí mismo")
    try:
        p.colocar_audio(a1, 1.0)
        ok(False, "colocar_audio rechaza A1")
    except ErrorEdicion:
        ok(True, "colocar_audio rechaza A1")
    try:
        p.colocar_audio(c5, -100.0)
        ok(False, "rechaza dejarlo entero antes del cero")
    except ErrorEdicion:
        ok(True, "rechaza dejarlo entero antes del cero")
    # pisa a otro audio de su pista: pasa a otra
    p2, (ca, cb) = proyecto_con(video, [g1, g2])
    pa = p2.clip(ca)[0]["id"]
    p2.mover_clip(cb, 20.0)                             # cb queda en otra pista o mas adelante
    p2.colocar_audio(ca, 0.0)
    ok(not p2.validar(), "si pisa otro audio, pasa a otra pista sin romper nada", str([(x["id"], [(c["id"], c["inicio"]) for c in x["clips"]]) for x in p2.pistas]))

    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
