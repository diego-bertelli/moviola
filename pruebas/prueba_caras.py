# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Caras (fase 15): «Difuminar caras» y el encuadre «Seguir a la persona», sin ventana.

Con un detector de mentira (pruebas/falso_caras.py: la «cara» es un cuadrado amarillo que se mueve) se comprueba el armado:
que no quede amarillo a la vista al taparlo, que una cara perdida un instante siga tapada, que el recorte vertical vaya detrás
del cuadrado (y quieto si no se mueve), que se combine con rotar, transiciones y la IA para la imagen, y que avise si falta el
modelo o si no encontró ninguna cara. Al final, si están ONNX Runtime y el modelo YuNet, se prueba el detector de verdad.

Uso:  python -I pruebas/prueba_caras.py
"""

import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import av  # noqa: E402
import numpy as np  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import caras  # noqa: E402
from motor import exportar as exp  # noqa: E402
from motor import medidores as med  # noqa: E402

FALSO = os.path.join(AQUI, "falso_caras.py")
SALIDA = os.path.join(ex.TMP, "salidas-caras")
REAL = caras.buscar()                    # el modelo de verdad, antes de cambiar MOVIOLA_CARAS
os.environ[caras.ENV] = FALSO
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def crear(ruta, mov=True, cara=True, dur=4):
    """Fondo gris oscuro con un cuadrado amarillo de 60 px: quieto en x=100 o moviéndose de x=20 a x=420 en 4 s."""
    x = "20+t*100" if mov else "100"
    vf = "color=c=0x303030:s=640x360:r=30:d=%d" % dur
    if cara:
        vf += "[f];color=c=yellow:s=60x60:r=30:d=%d[c];[f][c]overlay=x='%s':y=150:eval=frame[out0]" % (dur, x)
    ex.ffmpeg("-f", "lavfi", "-i", vf, "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv444p", "-an", ruta)
    return ruta


def cuadros(ruta):
    with av.open(ruta) as c:
        return [f.to_ndarray(format="rgb24") for f in c.decode(c.streams.video[0])]


def amarillos(img):
    r, g, b = img[:, :, 0].astype(int), img[:, :, 1].astype(int), img[:, :, 2].astype(int)
    return int(((r > 200) & (g > 200) & (b < 90)).sum())


def centro_x(img):
    m = img[:, :, 0].astype(int) > 200
    m &= img[:, :, 2].astype(int) < 90
    xs = np.nonzero(m.any(0))[0]
    return float(xs.mean()) if xs.size else None


def proyecto(fuente, **params):
    p = ex.armar(fuente)[0]
    c = p.pista("V1")["clips"][0]
    if params is not None and params.get("_sin") is None:
        p.agregar_efecto(c["id"], "difuminar_caras", params or None)
    return p


def exportar(p, nombre, **kw):
    return exp.exportar(p, SALIDA, nombre, **kw)


def main():
    os.makedirs(SALIDA, exist_ok=True)
    movil = crear(os.path.join(ex.TMP, "cara-movil.mp4"))
    quieta = crear(os.path.join(ex.TMP, "cara-quieta.mp4"), mov=False)
    vacia = crear(os.path.join(ex.TMP, "sin-cara.mp4"), cara=False)
    ok(all(amarillos(x) > 3000 for x in cuadros(movil)[::10]), "la fuente tiene el cuadrado amarillo en todos los cuadros")

    print("=== 1. las piezas ===")
    ok(caras.ventana(640, 360, 9 / 16.0) == (202, 360) and caras.ventana(640, 360, 1.0) == (360, 360)
       and caras.ventana(360, 640, 16 / 9.0) == (360, 202), "la ventana más grande con la proporción pedida, de lados pares")
    cajas = np.array([[0, 0, 10, 10, 0.9], [1, 1, 11, 11, 0.8], [50, 50, 60, 60, 0.7]], float)
    ok(len(caras._nms(cajas)) == 2, "las cajas repetidas se juntan en una")
    s = caras.Seguidor(3)
    vistas = [len(s.paso(x)) for x in ([[0, 0, 10, 10, 1]], [], [], [], [], [[0, 0, 10, 10, 1]])]
    ok(vistas == [1, 1, 1, 1, 0, 1], "una cara perdida sigue tapada 3 cuadros y después se suelta", str(vistas))
    quieto = caras.camino([[[100, 150, 160, 210, 0.9]]] * 40, 10, 120, 30, 640, 360, 202, 360)
    ok(len(set(quieto)) == 1 and quieto[0][0] <= 100 and quieto[0][0] + 202 >= 160, "con la persona quieta, la ventana no se mueve y la contiene", str(quieto[0]))
    mov = caras.camino([[[20 + i * 10, 150, 80 + i * 10, 210, 0.9]] for i in range(40)], 10, 120, 30, 640, 360, 202, 360)
    dentro = all(x <= 20 + (i / 30.0) * 100 and x + 202 >= 80 + (i / 30.0) * 100 for i, (x, _) in enumerate(mov[5:115], 5))
    saltos = max(abs(mov[i + 1][0] - mov[i][0]) for i in range(len(mov) - 1))
    ok(dentro and saltos <= 8, "con la persona caminando, la ventana la acompaña sin saltos", "salto máximo %d px" % saltos)
    nadie = caras.camino([[]] * 40, 10, 120, 30, 640, 360, 202, 360, (0.25, 0.5))
    ok(set(nadie) == {(110, 0)}, "si no aparece nadie, queda en el punto de foco", str(nadie[0]))
    dos = caras.camino([[[40, 150, 100, 210, 0.9], [120, 150, 180, 210, 0.9]]] * 40, 10, 120, 30, 640, 360, 202, 360)
    ok(dos[0][0] <= 40 and dos[0][0] + 202 >= 180, "si dos personas entran juntas, encuadra a las dos", str(dos[0]))

    print("=== 2. difuminar caras ===")
    for forma in ("tapar", "pixelar", "difuminar"):
        r = exportar(proyecto(movil, forma=forma, margen=50), "tapar-" + forma)
        cs = cuadros(r["archivo"])
        if forma == "tapar":
            ok(len(cs) == 120 and max(amarillos(x) for x in cs) == 0, "«Negro»: no queda amarillo en ningún cuadro", "máx %d" % max(amarillos(x) for x in cs))
            ok(all(abs(int(x[10, 10, 0]) - 0x30) <= 3 and abs(int(x[350, 630, 1]) - 0x30) <= 3 for x in cs), "el resto de la imagen no cambia")
            ok(r["sin_caras"] == 0, "no avisa que faltaron caras")
        else:
            orig = cuadros(movil)
            dif = [np.abs(a.astype(int) - b.astype(int))[150:210].max() for a, b in zip(orig[::15], cs[::15])]
            ok(min(dif) > 40, "«%s»: la zona de la cara cambia" % ("Pixelado" if forma == "pixelar" else "Difuminado"), str(dif[:3]))
    os.environ["FALSO_CARAS_FALLA"] = "30,31,32,33,34,35,36,37"
    r = exportar(proyecto(movil, forma="tapar", margen=50), "persiste")
    del os.environ["FALSO_CARAS_FALLA"]
    ok(max(amarillos(x) for x in cuadros(r["archivo"])) == 0, "si el detector pierde la cara 8 cuadros, sigue tapada")
    r = exportar(proyecto(vacia, forma="tapar", margen=50), "vacia")
    ok(r["sin_caras"] == 1, "sin ninguna cara en el clip, lo avisa al terminar", str(r.get("sin_caras")))

    p = proyecto(movil, forma="tapar", margen=50)
    p.agregar_efecto(p.pista("V1")["clips"][0]["id"], "rotar", {"grados": "90"})
    r = exportar(p, "rotada")
    cs = cuadros(r["archivo"])
    ok(cs[0].shape[:2] == (640, 360) and max(amarillos(x) for x in cs) == 0, "con «Rotar»: gira una sola vez y tapa la cara", str(cs[0].shape))

    p = proyecto(movil, forma="tapar", margen=50)
    p.dividir(2.0)
    g = p.pista("V1")["clips"][1]["grupo"]
    p.agregar_efecto(p.pista("V1")["clips"][1]["id"], "difuminar_caras", {"forma": "tapar", "margen": 50})
    p.poner_transicion(g, "disolver", 0.5)
    r = exportar(p, "transicion")
    cs = cuadros(r["archivo"])
    ok(abs(r["duracion"] - 4.0) < 0.1 and max(amarillos(x) for x in cs) == 0, "con una transición entre dos clips tapados", "%.2f s" % r["duracion"])

    ia = os.path.join(AQUI, "falso_ia_imagen.py")
    os.environ["MOVIOLA_REALESRGAN"] = ia
    p = proyecto(movil, forma="tapar", margen=50)
    p.agregar_efecto(p.pista("V1")["clips"][0]["id"], "mejorar_resolucion", {"escala": "2", "tipo": "animacion"})
    r = exportar(p, "con-ia")
    cs = cuadros(r["archivo"])
    ok(cs[0].shape[:2] == (720, 1280) and max(amarillos(x) for x in cs) == 0, "con «Mejorar la resolución»: agranda y después tapa", str(cs[0].shape))

    print("=== 3. seguir a la persona ===")
    r = exportar(proyecto(movil, _sin=True), "seguir", formato="vertical", encuadre="seguir")
    cs = cuadros(r["archivo"])
    xs = [centro_x(x) for x in cs]
    ok(cs[0].shape[:2] == (1920, 1080) and len(cs) == 120, "sale vertical, con todos los cuadros", str(cs[0].shape))
    ok(all(x is not None and 180 < x < 900 for x in xs[3:117]), "el cuadrado que cruza la pantalla queda siempre adentro",
       "x de %.0f a %.0f" % (min(x for x in xs if x is not None), max(x for x in xs if x is not None)))
    fijo = [centro_x(x) for x in cuadros(exportar(proyecto(movil, _sin=True), "centro", formato="vertical")["archivo"])]
    ok(sum(1 for x in fijo if x is None) > 30, "(sin seguirlo, el recorte del centro lo pierde)", "%d cuadros sin cuadrado" % sum(1 for x in fijo if x is None))
    q = [centro_x(x) for x in cuadros(exportar(proyecto(quieta, _sin=True), "quieta", formato="vertical", encuadre="seguir")["archivo"])]
    ok(max(q) - min(q) < 2 and 300 < q[0] < 780, "con la persona quieta, la toma no se mueve", "%.1f a %.1f" % (min(q), max(q)))
    r = exportar(proyecto(movil, forma="tapar", margen=50), "seguir-y-tapar", formato="cuadrado", encuadre="seguir")
    cs = cuadros(r["archivo"])
    ok(cs[0].shape[:2] == (1080, 1080) and max(amarillos(x) for x in cs) == 0, "seguir y tapar a la vez, en cuadrado")
    r = exportar(proyecto(movil, _sin=True), "seguir-original", formato="original", encuadre="seguir")
    ok(not any(f.startswith("caras-") for f in os.listdir(SALIDA)), "con la misma proporción no hace falta seguir (ni prepara nada)")

    print("=== 4. lo que falta y lo que no se mide ===")
    p = proyecto(movil, forma="tapar", margen=50)
    png = med.medir(p, 1.0, "onda")
    ok(png.startswith(med.PNG), "los medidores funcionan con «Difuminar caras» puesto")
    os.environ[caras.ENV] = os.path.join(ex.TMP, "no-existe.onnx")
    ok("YuNet" in (caras.falta() or ""), "sin el modelo, dice qué falta", (caras.falta() or "")[:60])
    try:
        exportar(proyecto(movil, forma="tapar", margen=50), "sin-modelo")
        ok(False, "sin el modelo, exportar con caras falla con un mensaje")
    except exp.ExportError as e:
        ok("YuNet" in str(e), "sin el modelo, exportar con caras falla con un mensaje", str(e)[:70])
    os.environ[caras.ENV] = FALSO

    print("=== 5. el detector de verdad ===")
    if not REAL or not caras.hay_motor():
        print("  (no están ONNX Runtime o el modelo YuNet: se saltea)")
        return
    det = caras.Detector(REAL)
    negro = np.zeros((1080, 1920, 3), np.uint8)
    ok(det.detectar(negro) == [] and det.detectar(negro, chicas=True) == [], "carga el modelo y no ve caras en una imagen negra")
    t0 = time.time()
    for _ in range(10):
        det.detectar(negro)
    ms = (time.time() - t0) * 100
    ok(ms < 200, "tarda poco por cuadro de 1080p", "%.0f ms (%s)" % (ms, "procesador" if det.cpu else "placa de video"))
    video = os.environ.get("MOVIOLA_PRUEBA_CARAS")
    if video and os.path.isfile(video):
        os.environ[caras.ENV] = REAL
        p = ex.armar(video)[0]
        p.recortar_a(0.0, min(5.0, p.duracion()))
        p.agregar_efecto(p.pista("V1")["clips"][0]["id"], "difuminar_caras", None)
        t0 = time.time()
        r = exportar(p, "real", formato="vertical", encuadre="seguir")
        ok(os.path.isfile(r["archivo"]), "un video de verdad: tapa y sigue", "%.0f s, %s" % (time.time() - t0, os.path.basename(r["archivo"])))


if __name__ == "__main__":
    import shutil
    shutil.rmtree(SALIDA, ignore_errors=True)
    main()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    sys.exit(1 if fallos else 0)
