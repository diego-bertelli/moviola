# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Qué se abre como imagen y por dónde: un archivo disfrazado de foto no llega a otro lector (ni a Ghostscript), y las fotos
HEIC y RAW van al modo Fotos.

Uso:  python -I pruebas/prueba_imagenes.py
"""

import io
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
TMP = tempfile.mkdtemp(prefix="prueba-imagenes-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

from PIL import EpsImagePlugin, Image          # noqa: E402

import app                                     # noqa: E402  (antes de sumar aerografo/, que tiene otro app.py)
from motor import fotos                        # noqa: E402
sys.path.insert(0, os.path.join(RAIZ, "aerografo"))
from fotos import formatos                     # noqa: E402  (aerografo/fotos)
from fotos.proyecto import Proyecto, ErrorProyecto   # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (("   " + extra) if extra else ""))
    if not cond:
        fallos.append(etiqueta)


def se_niega(f):
    try:
        f()
    except Exception:
        return True
    return False


def main():
    print("=== un PostScript con nombre de foto ===")
    trucho = os.path.join(TMP, "foto.jpg")
    with open(trucho, "wb") as f:
        f.write(b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 100 100\n0 0 moveto 100 100 lineto stroke\nshowpage\n")
    with Image.open(trucho) as im:
        ok(im.format == "EPS", "el archivo de prueba es de verdad un EPS para Pillow", str(im.format))
    llamadas = []
    de_verdad = EpsImagePlugin.Ghostscript
    EpsImagePlugin.Ghostscript = lambda *a, **k: llamadas.append(1)
    try:
        datos = open(trucho, "rb").read()
        ok(se_niega(lambda: fotos.abrir_imagen(trucho)), "Moviola no lo abre como imagen")
        ok(se_niega(lambda: formatos.abrir_imagen(io.BytesIO(datos))), "Fotos tampoco")
        ok(se_niega(lambda: fotos.componer(trucho, 320, 240, "negro").load()), "ni al armar el clip de una foto")
        try:
            Proyecto.desde_bytes(datos, "foto.jpg")
            rechazado = False
        except ErrorProyecto:
            rechazado = True
        ok(rechazado, "ni al abrirlo en el modo Fotos")
        ok(not llamadas, "y Ghostscript no se llamó nunca")
    finally:
        EpsImagePlugin.Ghostscript = de_verdad

    print("=== las fotos de verdad siguen abriendo ===")
    base = Image.new("RGB", (64, 48), (200, 90, 80))
    for nombre, formato in (("a.jpg", "JPEG"), ("a.png", "PNG"), ("a.gif", "GIF"), ("a.bmp", "BMP"), ("a.tif", "TIFF"), ("a.webp", "WEBP"), ("a.mpo", "MPO")):
        ruta = os.path.join(TMP, nombre)
        base.save(ruta, formato, **({"save_all": True, "append_images": [base]} if formato == "MPO" else {}))
        try:
            with fotos.abrir_imagen(ruta) as im, formatos.abrir_imagen(ruta) as im2:
                bien = im.size == (64, 48) and im2.size == (64, 48)
        except Exception as e:
            bien = repr(e)
        ok(bien is True, formato, "" if bien is True else str(bien))
    if formatos.HAY_HEIF:
        ruta = os.path.join(TMP, "iphone.heic")
        base.save(ruta, "HEIF")
        p = Proyecto.desde_bytes(open(ruta, "rb").read(), "iphone.heic")
        ok((p.original.width, p.original.height) == (64, 48), "HEIC, en el modo Fotos")
    else:
        print("  (sin pillow-heif en esta computadora: HEIC no se puede probar)")

    print("=== HEIC y RAW van al modo Fotos ===")
    faltan = {e.lstrip(".") for e in formatos.EXT_RAW} | {"heic", "heif"}
    ok(set(fotos.SOLO_EN_FOTOS) == faltan, "Moviola conoce las mismas extensiones que Fotos", str(sorted(set(fotos.SOLO_EN_FOTOS) ^ faltan)))
    api = app.API()
    try:
        for nombre in ("IMG_0001.HEIC", "DSC_0002.NEF", "raw.dng"):
            ruta = os.path.join(TMP, nombre)
            with open(ruta, "wb") as f:
                f.write(b"x")
            r = api.abrir(ruta)
            ok(r.get("foto", {}).get("ruta") == os.path.abspath(ruta) and api.es_foto_suelta(ruta) == {"foto": True},
               "abrir %s la manda a Fotos" % nombre, str(r)[:100])
        ok("modo Fotos" in api.agregar_medio(os.path.join(TMP, "IMG_0001.HEIC")).get("error", ""),
           "y al sumarla a un video se avisa, en vez de meter un video de un cuadro")
    finally:
        api.cerrar()

    print()
    print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), ", ".join(fallos)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
