# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Quitar el fondo (fase 16), sin ventana.

Con un recortador de mentira (pruebas/falso_fondo.py: la «persona» es un cuadrado amarillo) se comprueba el armado: que el
fondo se cambie por un color, una imagen o el mismo fondo difuminado sin tocar a la persona, que se combine con «Difuminar
caras», «Seguir a la persona» y «Rotar», que cada cuadro pase una sola vez por el modelo, que los medidores no lo pasen, y que
avise si falta el modelo o la imagen. Al final, si están ONNX Runtime y el modelo RVM, se prueba el modelo de verdad en el
procesador (unos pocos cuadros chicos).

Uso:  python -I pruebas/prueba_fondo.py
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
from PIL import Image  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import caras  # noqa: E402
from motor import efectos as fx  # noqa: E402
from motor import exportar as exp  # noqa: E402
from motor import fondo  # noqa: E402
from motor import medidores as med  # noqa: E402

FALSO = os.path.join(AQUI, "falso_fondo.py")
SALIDA = os.path.join(ex.TMP, "salidas-fondo")
REGISTRO = os.path.join(ex.TMP, "fondo-registro.txt")
REAL = fondo.buscar()                    # el modelo de verdad, antes de cambiar MOVIOLA_FONDO
os.environ[fondo.ENV] = FALSO
os.environ[caras.ENV] = os.path.join(AQUI, "falso_caras.py")
os.environ["FALSO_FONDO_REGISTRO"] = REGISTRO
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def crear(ruta, dur=3):
    """Un fondo de rayas (para que el difuminado se note) con un cuadrado amarillo de 80 px que va de x=40 a x=340."""
    vf = ("color=c=0x303030:s=640x360:r=30:d={d},geq=r='if(mod(floor(X/8),2),200,40)':g='if(mod(floor(Y/8),2),180,30)':b='90'[f];"
          "color=c=yellow:s=80x80:r=30:d={d}[c];[f][c]overlay=x='40+t*100':y=140:eval=frame[out0]").format(d=dur)
    ex.ffmpeg("-f", "lavfi", "-i", vf, "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv444p", "-an", ruta)
    return ruta


def cuadros(ruta):
    with av.open(ruta) as c:
        return [f.to_ndarray(format="rgb24") for f in c.decode(c.streams.video[0])]


def amarillos(img):
    r, g, b = img[:, :, 0].astype(int), img[:, :, 1].astype(int), img[:, :, 2].astype(int)
    return int(((r > 200) & (g > 200) & (b < 90)).sum())


def esquina(img):
    """Color medio de una esquina donde nunca pasa el cuadrado (abajo a la derecha)."""
    return img[300:350, 560:630].reshape(-1, 3).mean(0)


def cerca(color, esperado, tol=8):
    return all(abs(float(a) - b) <= tol for a, b in zip(color, esperado))


def proyecto(fuente, **params):
    p = ex.armar(fuente)[0]
    if params.get("_sin") is None:
        p.agregar_efecto(p.pista("V1")["clips"][0]["id"], "quitar_fondo_ia", params or None)
    return p


def exportar(p, nombre, **kw):
    return exp.exportar(p, SALIDA, nombre, **kw)


def registradas():
    if not os.path.isfile(REGISTRO):
        return 0
    with open(REGISTRO, encoding="utf-8") as f:
        return sum(1 for _ in f)


def main():
    os.makedirs(SALIDA, exist_ok=True)
    fuente = crear(os.path.join(ex.TMP, "persona.mp4"))
    orig = cuadros(fuente)
    ok(len(orig) == 90 and all(amarillos(x) > 5000 for x in orig[::10]), "la fuente tiene el cuadrado amarillo en todos los cuadros")

    print("=== 1. las piezas ===")
    d = fx.EFECTOS["quitar_fondo_ia"]
    ok(d["etapa"] == "antes" and d["requiere"] == "fondo" and fx.es_caras("quitar_fondo_ia") and fx.filtro_video("quitar_fondo_ia", {}) is None,
       "el efecto se prepara cuadro a cuadro, antes que los demás")
    ok("quitar_fondo" in fx.EFECTOS and fx.EFECTOS["quitar_fondo"]["nombre"] != d["nombre"], "el de pantalla verde sigue estando, aparte")
    img = np.zeros((10, 10, 3), np.uint8)
    img[2:5, 2:5] = (255, 255, 0)
    sal = fondo.un_cuadro(img, {"fondo": "blanco"}, fondo.Recortador(FALSO))
    ok(tuple(sal[3, 3]) == (255, 255, 0) and tuple(sal[8, 8]) == (255, 255, 255), "un cuadro suelto: deja a la persona y pone el fondo")
    try:
        fondo.Fondo({"fondo": "lunares"}, 10, 10)
        ok(False, "un fondo desconocido da un error claro")
    except fondo.ErrorFondo as e:
        ok("fondo" in str(e), "un fondo desconocido da un error claro", str(e))
    a = np.array([[0.0, 0.5, 1.0]], np.float32)
    c = fondo.componer(np.full((1, 3, 3), 200, np.uint8), a, np.zeros((1, 3, 3), np.uint8))
    ok(list(c[0, :, 0]) == [0, 100, 200], "el borde a medias mezcla persona y fondo", str(list(c[0, :, 0])))

    print("=== 2. los fondos ===")
    for nombre, color in (("negro", (0, 0, 0)), ("blanco", (255, 255, 255)), ("verde", fondo.COLORES["verde"])):
        cs = cuadros(exportar(proyecto(fuente, fondo=nombre), "color-" + nombre)["archivo"])
        ok(len(cs) == 90 and all(cerca(esquina(x), color) for x in cs[::15]), "«%s»: el fondo queda de ese color" % nombre,
           str([round(v) for v in esquina(cs[45])]))
        ok(all(amarillos(x) > 5000 for x in cs[::15]), "«%s»: la persona sigue entera" % nombre, str(amarillos(cs[45])))
    pintura = os.path.join(ex.TMP, "fondo-rojo.png")
    Image.new("RGB", (300, 200), (220, 20, 20)).save(pintura)
    cs = cuadros(exportar(proyecto(fuente, fondo="imagen", imagen=pintura), "imagen")["archivo"])
    ok(cerca(esquina(cs[30]), (220, 20, 20), 12) and amarillos(cs[30]) > 5000, "«Una imagen»: cubre todo el cuadro, sin deformarse",
       str([round(v) for v in esquina(cs[30])]))
    cs = cuadros(exportar(proyecto(fuente, fondo="difuminar", cuanto=80), "difuminar")["archivo"])

    def rayas(x):
        return float(x[300:350, 560:630].astype(float).std())
    ok(rayas(cs[30]) < rayas(orig[30]) / 3 and amarillos(cs[30]) > 5000, "«Difuminar»: las rayas del fondo se borronean y la persona no",
       "%.0f -> %.0f" % (rayas(orig[30]), rayas(cs[30])))

    print("=== 3. junto con lo demás ===")
    antes = registradas()
    exportar(proyecto(fuente, fondo="negro"), "una-pasada")
    ok(registradas() - antes == 90, "cada cuadro pasa una sola vez por el modelo", str(registradas() - antes))
    Image.new("RGB", (300, 200), (20, 20, 220)).save(pintura)
    os.utime(pintura, (time.time() + 5, time.time() + 5))
    cs = cuadros(exportar(proyecto(fuente, fondo="imagen", imagen=pintura), "imagen-nueva")["archivo"])
    ok(cerca(esquina(cs[30]), (20, 20, 220), 12), "si la imagen de fondo cambia, se vuelve a preparar", str([round(v) for v in esquina(cs[30])]))

    p = proyecto(fuente, fondo="verde")
    p.agregar_efecto(p.pista("V1")["clips"][0]["id"], "difuminar_caras", {"forma": "tapar", "margen": 50})
    cs = cuadros(exportar(p, "con-caras")["archivo"])
    ok(max(amarillos(x) for x in cs) == 0 and cerca(esquina(cs[30]), fondo.COLORES["verde"]), "con «Difuminar caras»: cambia el fondo y tapa la cara")

    r = exportar(proyecto(fuente, fondo="blanco"), "seguir", formato="vertical", encuadre="seguir")
    cs = cuadros(r["archivo"])
    ok(cs[0].shape[:2] == (1920, 1080) and all(amarillos(x) > 5000 for x in cs[3:87:10]), "con «Seguir a la persona»: sale vertical y la sigue",
       str(cs[0].shape))

    p = proyecto(fuente, fondo="negro")
    p.agregar_efecto(p.pista("V1")["clips"][0]["id"], "rotar", {"grados": "90"})
    cs = cuadros(exportar(p, "rotada")["archivo"])
    ok(cs[0].shape[:2] == (640, 360) and amarillos(cs[30]) > 5000, "con «Rotar»: gira una sola vez", str(cs[0].shape))

    p = proyecto(fuente, fondo="negro")
    c = p.pista("V1")["clips"][0]
    p.activar_efecto(c["id"], c["efectos"][0]["id"], False)
    cs = cuadros(exportar(p, "apagado")["archivo"])
    ok(not cerca(esquina(cs[30]), (0, 0, 0), 20), "apagado, no hace nada")

    ok(med.medir(proyecto(fuente, fondo="negro"), 1.0, "onda").startswith(med.PNG), "los medidores funcionan con el efecto puesto")

    print("=== 4. lo que falta ===")
    borrada = os.path.join(ex.TMP, "se-borra.png")
    Image.new("RGB", (30, 20), (0, 0, 255)).save(borrada)
    p = proyecto(fuente, fondo="imagen", imagen=borrada)
    os.remove(borrada)
    try:
        exportar(p, "sin-imagen")
        ok(False, "sin la imagen de fondo, avisa")
    except exp.ExportError as e:
        ok("imagen" in str(e), "sin la imagen de fondo, avisa", str(e)[:70])
    os.environ[fondo.ENV] = os.path.join(ex.TMP, "no-existe.onnx")
    ok("RobustVideoMatting" in (fondo.falta() or ""), "sin el modelo, dice qué falta", (fondo.falta() or "")[:60])
    try:
        exportar(proyecto(fuente, fondo="negro"), "sin-modelo")
        ok(False, "sin el modelo, exportar falla con un mensaje")
    except exp.ExportError as e:
        ok("RobustVideoMatting" in str(e), "sin el modelo, exportar falla con un mensaje", str(e)[:70])
    os.environ[fondo.ENV] = FALSO

    # En el teléfono el efecto se limita a 10 s de clip (en un Poco X7, 17 s tardaron 4 o 5 minutos): se avisa antes de empezar
    largo = crear(os.path.join(ex.TMP, "fondo-largo.mp4"), dur=12)
    os.environ["MOVIOLA_ANDROID"] = "1"
    try:
        try:
            exportar(proyecto(largo, fondo="negro"), "telefono-largo")
            ok(False, "en el teléfono, un clip de 12 s con «Quitar el fondo» no se exporta")
        except exp.ExportError as e:
            ok("hasta 10 segundos" in str(e) and "dura 12" in str(e), "en el teléfono, un clip de 12 s con «Quitar el fondo» no se exporta", str(e)[:90])
        cs = cuadros(exportar(proyecto(fuente, fondo="negro"), "telefono-corto")["archivo"])
        ok(len(cs) > 0, "y uno de 3 s sí")
    finally:
        del os.environ["MOVIOLA_ANDROID"]
    exportar(proyecto(largo, fondo="negro"), "pc-largo")
    ok(True, "en la computadora, el mismo clip de 12 s sí se exporta")

    print("=== 5. el modelo de verdad (en el procesador) ===")
    if not REAL or not fondo.hay_motor():
        print("  (no están ONNX Runtime o el modelo RVM: se saltea)")
        return
    rec = fondo.Recortador(REAL, gpu=False)
    negro = np.zeros((360, 640, 3), np.uint8)
    a, f = rec.paso(negro)
    ok(a.shape == (360, 640) and f.shape == (360, 640, 3) and float(a.mean()) < 0.2, "carga el modelo y en una imagen negra no ve a nadie",
       "alfa medio %.3f" % a.mean())
    rec.reiniciar()
    t0 = time.time()
    for x in orig[:10]:
        rec.paso(x)
    ms = (time.time() - t0) * 100
    ok(ms < 400, "tarda poco por cuadro de 360p", "%.0f ms" % ms)
    sal = fondo.un_cuadro(orig[30], {"fondo": "verde"}, rec)
    ok(sal.shape == orig[30].shape and sal.dtype == np.uint8, "un cuadro suelto con el modelo de verdad")


if __name__ == "__main__":
    import shutil
    shutil.rmtree(SALIDA, ignore_errors=True)
    main()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    sys.exit(1 if fallos else 0)
