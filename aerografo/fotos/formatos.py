# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Abrir lo que Pillow solo no abre: fotos HEIC/HEIF (iPhone) con pillow-heif y fotos RAW de cámara con rawpy (LibRaw).
Los dos son opcionales: si no están instalados, esos archivos dan un error claro y el resto anda igual.

En Android no está ninguno de los dos (no hay versiones para el teléfono), pero el teléfono abre HEIC/HEIF y varios RAW (DNG y
otros) con su propio decodificador: ahí se le pide a la app que pase la foto a PNG (Fotos.java) y se abre ese PNG."""

import io
import os
import tempfile

from PIL import Image

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HAY_HEIF = True
except Exception:                                  # no instalado o roto
    HAY_HEIF = False
try:
    import rawpy
    HAY_RAW = True
except Exception:
    HAY_RAW = False

EXT_RAW = {".cr2", ".cr3", ".nef", ".nrw", ".arw", ".srf", ".sr2", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw", ".x3f",
           ".3fr", ".erf", ".kdc", ".mrw", ".raw", ".rwl", ".iiq"}


class ErrorFormato(ValueError):
    pass


# Lo que Pillow puede abrir de un archivo ajeno (HEIF lo agrega pillow-heif). Pillow reconoce el formato por lo que hay
# adentro, no por el nombre: sin esta lista, un PostScript renombrado «foto.jpg» hacía que Pillow ejecutara Ghostscript.
FORMATOS_PIL = ("JPEG", "MPO", "PNG", "GIF", "BMP", "TIFF", "WEBP", "HEIF")


def abrir_imagen(fuente):
    """Image.open, pero solo con los formatos de foto de FORMATOS_PIL (ruta o archivo en memoria)."""
    Image.init()
    return Image.open(fuente, formats=[f for f in FORMATOS_PIL if f in Image.OPEN])


def es_raw(nombre):
    return os.path.splitext(nombre or "")[1].lower() in EXT_RAW


_MARCAS_HEIF = (b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"hevm", b"hevs", b"mif1", b"msf1")


def es_heif(datos):
    """¿Estos bytes son de una foto HEIC/HEIF? Por lo que hay adentro (la caja «ftyp» del principio), no por el nombre."""
    return len(datos) >= 12 and bytes(datos[4:8]) == b"ftyp" and bytes(datos[8:12]) in _MARCAS_HEIF


# El decodificador del teléfono: una función (ruta de la foto, ruta del PNG a escribir) -> True si lo escribió. En la app de
# Android es Fotos.aPng; en cualquier otro lado no hay. Las pruebas ponen acá una de mentira.
decodificador = None


def _del_telefono():
    if decodificador is not None:
        return decodificador
    try:
        from java import jclass                    # solo existe dentro de la app de Android
        return jclass("io.github.diegobertelli.moviola.Fotos").aPng
    except Exception:
        return None


def _abrir_con_el_telefono(datos):
    """La foto, decodificada por el teléfono (ya derecha y en sRGB), o None si acá no hay teléfono o no pudo."""
    pasar = _del_telefono()
    if pasar is None:
        return None
    try:
        with tempfile.TemporaryDirectory(prefix="aerografo-") as tmp:      # en la app, la carpeta temporal es la de caché de la app
            foto, png = os.path.join(tmp, "foto"), os.path.join(tmp, "foto.png")
            with open(foto, "wb") as f:
                f.write(datos)
            if not pasar(foto, png) or not os.path.isfile(png):
                return None
            with open(png, "rb") as f:
                img = Image.open(io.BytesIO(f.read()), formats=["PNG"])
            img.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise
    except Exception:
        return None
    if img.mode in ("RGBA", "LA") and img.getchannel("A").getextrema() == (255, 255):
        img = img.convert("RGB")                   # sin transparencia de verdad: como la entregan pillow-heif y rawpy
    return img


def abrir_foto(datos):
    """Los bytes de una foto que no es RAW → imagen de PIL. Lo que Pillow no abre y es HEIC/HEIF se le pide al teléfono."""
    try:
        return abrir_imagen(io.BytesIO(datos))
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise
    except Exception:
        if HAY_HEIF or not es_heif(datos):
            raise
    img = _abrir_con_el_telefono(datos)
    if img is not None:
        return img
    if _del_telefono() is not None:
        raise ErrorFormato("El teléfono no pudo abrir esa foto HEIC.")
    raise ErrorFormato("Para abrir fotos HEIC falta el módulo pillow-heif (pip install pillow-heif).")


def abrir_raw(datos):
    """Bytes de un RAW → PIL RGB de 8 bits (balance de blancos de la cámara, brillo automático, sin recorte)."""
    if not HAY_RAW:
        img = _abrir_con_el_telefono(datos)
        if img is not None:
            return img.convert("RGB")
        if _del_telefono() is not None:
            raise ErrorFormato("El teléfono no pudo abrir esa foto RAW.")
        raise ErrorFormato("Para abrir fotos RAW falta el módulo rawpy (pip install rawpy).")
    try:
        with rawpy.imread(io.BytesIO(datos)) as r:
            rgb = r.postprocess(use_camera_wb=True, output_bps=8, no_auto_bright=False)
    except Exception as e:
        raise ErrorFormato("No pude revelar ese RAW (%s)." % (e.__class__.__name__,))
    return Image.fromarray(rgb)


def exif_de(datos):
    """El EXIF del archivo (fecha, cámara…) si Pillow lo lee; en un RAW suele estar en la miniatura TIFF incluida."""
    try:
        e = abrir_imagen(io.BytesIO(datos)).getexif()
        e = dict(e)
        out = Image.Exif()
        for k, v in e.items():
            if k != 274:                           # el giro ya lo aplicó LibRaw
                out[k] = v
        return out
    except Exception:
        return None
