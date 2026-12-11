# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El motor de cuadros sin PyAV (motor/video_cli.py, el de Android) contra el de siempre (motor/video.py).

Uso:  python -I pruebas/prueba_video_cli.py

Arma videos de prueba con ffmpeg (tasa fija con cuadros B, tasa variable, girado como un celular, video que empieza
más tarde que el audio, píxeles no cuadrados, MPEG-2 entrelazado, solo audio, audio con portada) y para cada uno
compara: la descripción (info), la tabla de tiempos y los cuadros. De cada cuadro pedido se revisa que el del motor
nuevo se parezca al mismo cuadro del motor viejo MÁS que a sus vecinos: así un corrimiento de un cuadro no pasa.
"""

import os
import random
import subprocess
import sys
import tempfile
from io import BytesIO

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image, ImageChops, ImageStat  # noqa: E402

from motor import herramienta  # noqa: E402
from motor import video as viejo  # noqa: E402
from motor import video_cli as nuevo  # noqa: E402

FALLAS = []


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + detalle if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


def ffmpeg(*args):
    r = subprocess.run([herramienta("ffmpeg"), "-v", "error", "-y", *args], capture_output=True, text=True)
    return r.returncode == 0, r.stderr.strip()[-300:]


def distancia(a: bytes, b: bytes) -> float:
    """Diferencia media por canal (0 a 255) entre dos JPEG, llevados al mismo tamaño."""
    ia, ib = Image.open(BytesIO(a)).convert("RGB"), Image.open(BytesIO(b)).convert("RGB")
    if ia.size != ib.size:
        ib = ib.resize(ia.size)
    return sum(ImageStat.Stat(ImageChops.difference(ia, ib)).mean) / 3.0


def comparar(nombre, ruta, tolerancia=6.0, vecinos=True):
    print("=== %s ===" % nombre, flush=True)
    with viejo.Video(ruta) as v, nuevo.Video(ruta) as n:
        iv, inu = v.info(), n.info()
        ok(set(iv) == set(inu), "info: las mismas claves", str(sorted(set(iv) ^ set(inu))))
        for clave in sorted(iv):
            a, b = iv[clave], inu.get(clave)
            if isinstance(a, float):
                ok(b is not None and abs(a - b) <= 1e-6 * max(1.0, abs(a)), "info.%s" % clave, "%r / %r" % (a, b))
            else:
                ok(a == b, "info.%s" % clave, "%r / %r" % (a, b))
        tv, tn = v.tabla_tiempos(), n.tabla_tiempos()
        ok(len(tv) == len(tn), "la misma cantidad de cuadros", "%d / %d" % (len(tv), len(tn)))
        if len(tv) == len(tn):
            peor = max((abs(a - b) for a, b in zip(tv, tn)), default=0.0)
            ok(peor <= 1e-6, "la misma tabla de tiempos", "peor diferencia %.9f s" % peor)
        total = min(len(tv), len(tn))
        for t in (0.0, 0.31, 1.0, iv["duracion"] / 2, iv["duracion"] - 0.01):
            ok(v.cuadro_de_tiempo(t) == n.cuadro_de_tiempo(t), "cuadro_de_tiempo(%.2f)" % t)
        azar = random.Random(7)
        pedidos = sorted({0, 1, 2, total // 2, total - 2, total - 1} | {azar.randrange(total) for _ in range(5)})
        pedidos = [k for k in pedidos if 0 <= k < total]
        mal, peor, corridos = [], 0.0, []
        for k in pedidos:
            jn = n.cuadro(k, 320)
            d = distancia(v.cuadro(k, 320), jn)
            peor = max(peor, d)
            if d > tolerancia:
                mal.append((k, round(d, 1)))
            if vecinos:
                for otro in (k - 1, k + 1):
                    if 0 <= otro < total and distancia(v.cuadro(otro, 320), jn) < d:
                        corridos.append((k, otro))
        ok(not mal, "los cuadros son los mismos (%d pedidos)" % len(pedidos), "peor diferencia %.1f de 255 %s" % (peor, mal or ""))
        if vecinos:
            ok(not corridos, "ningún cuadro corrido a su vecino", str(corridos))
        a, b = Image.open(BytesIO(v.cuadro(0, 320))), Image.open(BytesIO(n.cuadro(0, 320)))
        ok(a.size == b.size, "el mismo tamaño de imagen", "%s / %s" % (a.size, b.size))
        ok(n.cuadro(0, 320) is n.cuadro(0, 320), "el segundo pedido sale de la memoria")


def sin_video(nombre, ruta):
    print("=== %s ===" % nombre, flush=True)
    for motor, etiqueta in ((viejo, "motor de siempre"), (nuevo, "motor sin PyAV")):
        try:
            motor.Video(ruta).cerrar()
            ok(False, "%s: SinVideo" % etiqueta, "abrió")
        except (viejo.SinVideo, nuevo.SinVideo):
            ok(True, "%s: SinVideo" % etiqueta)
        except Exception as e:
            ok(False, "%s: SinVideo" % etiqueta, repr(e)[:120])


def main():
    carpeta = tempfile.mkdtemp(prefix="prueba-video-cli-")
    p = lambda n: os.path.join(carpeta, n)   # noqa: E731
    base = ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=3", "-f", "lavfi", "-i", "sine=f=440:d=3"]
    x264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-bf", "2", "-g", "25", "-c:a", "aac", "-shortest"]

    listo, e = ffmpeg(*base, *x264, p("fija.mp4"))
    ok(listo, "armar el video de tasa fija", e)
    comparar("tasa fija, con cuadros B y audio", p("fija.mp4"))

    listo, e = ffmpeg(*base, "-vf", "select='lt(n,10)+not(mod(n,3))'", "-fps_mode", "vfr", *x264, p("variable.mp4"))
    ok(listo, "armar el video de tasa variable", e)
    comparar("tasa variable", p("variable.mp4"))

    listo, e = ffmpeg("-display_rotation", "90", "-i", p("fija.mp4"), "-c", "copy", p("girado.mp4"))
    if listo:
        comparar("girado, como un celular", p("girado.mp4"))
    else:
        print("=== girado: este ffmpeg no tiene -display_rotation, se saltea ===")

    listo, e = ffmpeg("-itsoffset", "0.52", "-i", p("fija.mp4"), "-i", p("fija.mp4"), "-map", "0:v", "-map", "1:a",
                      "-c", "copy", p("corrido.mp4"))
    ok(listo, "armar el video que empieza después que el audio", e)
    comparar("el video empieza después que el audio", p("corrido.mp4"))

    listo, e = ffmpeg(*base, "-vf", "setsar=4/3", *x264, p("anamorfico.mp4"))
    ok(listo, "armar el video de píxeles no cuadrados", e)
    comparar("píxeles no cuadrados", p("anamorfico.mp4"))

    listo, e = ffmpeg("-f", "lavfi", "-i", "testsrc2=s=720x576:r=25:d=2", "-c:v", "mpeg2video", "-flags", "+ilme+ildct",
                      "-b:v", "4M", "-f", "mpeg", p("viejo.mpg"))
    ok(listo, "armar el MPEG-2 entrelazado", e)
    comparar("MPEG-2 entrelazado (.mpg)", p("viejo.mpg"), tolerancia=9.0)

    listo, e = ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=2", "-c:a", "libmp3lame", p("solo.mp3"))
    ok(listo, "armar el audio solo", e)
    sin_video("solo audio", p("solo.mp3"))
    ffmpeg("-f", "lavfi", "-i", "color=c=red:s=200x200:d=1", "-frames:v", "1", p("tapa.png"))
    listo, e = ffmpeg("-i", p("solo.mp3"), "-i", p("tapa.png"), "-map", "0:a", "-map", "1:v", "-c:a", "copy",
                      "-c:v", "png", "-disposition:v", "attached_pic", "-id3v2_version", "3", p("portada.mp3"))
    ok(listo, "armar el audio con portada", e)
    sin_video("audio con portada", p("portada.mp3"))

    print("=== el motor nuevo no carga PyAV ni numpy ===", flush=True)
    r = subprocess.run([sys.executable, "-I", "-c",
                        "import sys; sys.path.insert(0, %r); import motor.video_cli; "
                        "print(sorted(m for m in ('av', 'numpy', 'PIL') if m in sys.modules))" % os.path.dirname(AQUI)],
                       capture_output=True, text=True)
    ok(r.stdout.strip() == "[]", "motor/video_cli.py se importa sin av, numpy ni Pillow", (r.stdout + r.stderr).strip()[-200:])

    print()
    if FALLAS:
        print("FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS)))
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
