# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Medidores de imagen (motor/medidores.py y app.medidor), sin ventana.

La fuente es 2 s de negro y 2 s de blanco: el histograma del negro tiene que quedar a la izquierda y el del blanco a la
derecha; con un efecto de brillo el medidor cambia (mide CON los efectos) y el proyecto no se toca.

Uso:  python -I pruebas/prueba_medidores.py
"""

import base64
import io
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

from PIL import Image  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import medidores as med  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def imagen(png):
    return Image.open(io.BytesIO(png)).convert("RGB")


def centro_x(png):
    """Dónde cae (de 0 a 1, en horizontal) lo que dibuja el histograma, sin la franja de niveles de abajo."""
    im = imagen(png)
    w, h = im.size
    px = im.load()
    suma = n = 0
    for y in range(0, h - 20):
        for x in range(w):
            if sum(px[x, y]) > 120:
                suma += x
                n += 1
    return suma / n / w if n else -1


def fuente_negro_blanco():
    ruta = os.path.join(ex.TMP, "negro-blanco.mp4")
    if not os.path.isfile(ruta):
        ex.ffmpeg("-f", "lavfi", "-i", "color=black:s=320x240:r=30:d=2", "-f", "lavfi", "-i", "color=white:s=320x240:r=30:d=2",
                  "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
                  "-map", "[v]", "-map", "2:a", "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", ruta)
    return ruta


def main():
    p = ex.armar(fuente_negro_blanco())[0]

    print("=== 1. los tres medidores ===")
    tam = {"onda": (640, 300), "vectorscopio": (300, 300), "histograma": (640, 220)}
    for que in tam:
        png = med.medir(p, 1.0, que)
        ok(png.startswith(med.PNG) and imagen(png).size == tam[que], "%s: un PNG de %dx%d" % (med.NOMBRES[que], *tam[que]),
           str(imagen(png).size))
    # «cuadro» no es un medidor: es el cuadro tal cual, para buscar caras en él (fase 15)
    png = med.medir(p, 1.0, "cuadro")
    ok(png.startswith(med.PNG) and min(imagen(png).size) > 0, "y el cuadro tal cual (para las caras), también como PNG", str(imagen(png).size))

    print("=== 2. miden el cuadro pedido ===")
    negro, blanco = centro_x(med.medir(p, 1.0, "histograma")), centro_x(med.medir(p, 3.0, "histograma"))
    ok(0 <= negro < 0.15 and blanco > 0.85, "el histograma del negro queda a la izquierda y el del blanco a la derecha", "%.2f / %.2f" % (negro, blanco))
    ok(med.medir(p, 0.0, "onda").startswith(med.PNG) and med.medir(p, p.duracion(), "onda").startswith(med.PNG),
       "el primer cuadro y el último también se miden")

    print("=== 3. con los efectos, sin tocar el proyecto ===")
    antes = med.medir(p, 1.0, "histograma")
    cid = p.pista("V1")["clips"][0]["id"]
    p.agregar_efecto(cid, "color_basico", {"brillo": 0.5})
    pistas = repr(p.pistas)
    deshacer = len(p._deshacer)
    despues = med.medir(p, 1.0, "histograma")
    ok(centro_x(despues) > centro_x(antes) + 0.2, "con más brillo el negro se corre a la derecha", "%.2f -> %.2f" % (centro_x(antes), centro_x(despues)))
    ok(repr(p.pistas) == pistas and len(p._deshacer) == deshacer and abs(p.duracion() - 4.0) < 0.05, "el proyecto queda igual (ni recortado ni con algo para deshacer)")
    p.agregar_efecto(cid, "estabilizar", {})
    ok(med.medir(p, 1.0, "onda").startswith(med.PNG), "con «estabilizar» también mide (sin el análisis previo)")

    print("=== 4. errores claros ===")
    for args, texto in (((p, 1.0, "otro"), "forma de onda"), ((p, "1", "onda"), "momento"), ((p, True, "onda"), "momento")):
        try:
            med.medir(*args)
            ok(False, "rechaza %r" % (args[1:],))
        except med.ErrorMedidor as e:
            ok(texto in str(e), "rechaza %r" % (args[1:],), str(e))
    vacio = ex.armar(fuente_negro_blanco())[0]
    vacio.pista("V1")["clips"] = []
    try:
        med.medir(vacio, 0.0, "onda")
        ok(False, "sin imagen avisa")
    except med.ErrorMedidor as e:
        ok("imagen" in str(e), "sin imagen avisa", str(e))

    print("=== 5. por la API de la app ===")
    import app
    api = app.API()
    ok("error" in api.medidor("onda", 0.0), "sin nada abierto da un error claro")
    api.proyecto = ex.armar(fuente_negro_blanco())[0]
    r = api.medidor("vectorscopio", 2.5)
    ok(r.get("png", "").startswith("data:image/png;base64,") and base64.b64decode(r["png"].split(",", 1)[1]).startswith(med.PNG),
       "devuelve el PNG listo para la página")
    ok("error" in api.medidor("nada", 1.0), "un medidor que no existe da un error, no una excepción")

    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
