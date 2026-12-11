# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Abrir lo que Pillow solo no abre: fotos HEIC/HEIF (iPhone) con pillow-heif y fotos RAW de cámara con rawpy (LibRaw).
Los dos son opcionales: si no están instalados, esos archivos dan un error claro y el resto anda igual."""

import io
import os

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


def es_raw(nombre):
    return os.path.splitext(nombre or "")[1].lower() in EXT_RAW


def abrir_raw(datos):
    """Bytes de un RAW → PIL RGB de 8 bits (balance de blancos de la cámara, brillo automático, sin recorte)."""
    if not HAY_RAW:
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
        e = Image.open(io.BytesIO(datos)).getexif()
        e = dict(e)
        out = Image.Exif()
        for k, v in e.items():
            if k != 274:                           # el giro ya lo aplicó LibRaw
                out[k] = v
        return out
    except Exception:
        return None
