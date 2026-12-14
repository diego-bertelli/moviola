# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fotos como clips (fase 21).

Una foto entra al proyecto como un video corto hecho a partir de ella: así el visor, la línea de tiempo, los efectos, las
transiciones y la exportación la tratan igual que a cualquier video, sin un camino aparte.

  - La foto se acomoda UNA vez con PIL al cuadro del proyecto (ancho x alto): se gira según su EXIF, se achica sin
    deformarse y lo que sobra se llena con la misma foto difuminada, o con negro. Las transparencias quedan sobre ese fondo.
  - Se codifica un tramo de 5 s (H.264, `-tune stillimage`) y se repite con el concat de FFmpeg SIN recodificar hasta
    DURACION segundos. Medido: 1,6 s y menos de 9 MB por foto (con una imagen de ruido, el peor caso), contra casi un minuto
    si FFmpeg escala y difumina cada cuadro.
  - El video queda en el caché, con un nombre que sale de la foto (ruta, tamaño, fecha) y de cómo se armó: si la foto no
    cambió, se reusa. Si el caché se borró, se vuelve a hacer desde la foto al abrir el proyecto.
  - Se escribe a un .parcial y se renombra al terminar: un corte nunca deja un video roto que después se reuse.

El clip empieza durando LARGO_INICIAL segundos, MARGEN segundos adentro del video; se alarga tirando de los bordes.
"""

import hashlib
import os
import shutil
import subprocess
import tempfile
import threading

from motor import herramienta as _herramienta, SOLO_ARCHIVOS

EXTENSIONES = ("jpg", "jpeg", "png", "bmp", "gif", "tif", "tiff", "webp")
DURACION = 60.0           # segundos de video por foto: lo más que puede durar su clip
LARGO_INICIAL = 5.0       # lo que dura el clip al ponerlo en la línea de tiempo
MARGEN = 5.0              # el clip empieza este tanto adentro del video: material para transiciones y para alargarlo
LARGO_MAX = DURACION - 2 * MARGEN    # lo más que se puede pedir de entrada
TRAMO = 5                 # segundos que se codifican de verdad (el resto es el mismo tramo repetido)
FONDOS = ("difuminar", "negro")
MAX_LADO = 4096           # cuadro más grande que se arma
VERSION = 1               # cambia si cambia cómo se arma el video: así no se reusa uno viejo

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_candados = {}
_guardia = threading.Lock()


class ErrorFoto(ValueError):
    """Una foto que no se puede usar; el mensaje se le muestra a la persona."""


# Lo que Pillow puede abrir de un archivo ajeno. Pillow reconoce el formato por lo que hay adentro, no por el nombre: sin esta
# lista, un PostScript renombrado «foto.jpg» entraba como EPS y Pillow ejecutaba Ghostscript sobre él.
FORMATOS_PIL = ("JPEG", "MPO", "PNG", "GIF", "BMP", "TIFF", "WEBP")


def abrir_imagen(fuente):
    """Image.open, pero solo con los formatos de foto de FORMATOS_PIL (ruta o archivo en memoria)."""
    from PIL import Image
    Image.init()
    return Image.open(fuente, formats=[f for f in FORMATOS_PIL if f in Image.OPEN])


# Las que solo entiende el modo Fotos (HEIC/HEIF y RAW de cámara): como clip de video no sirven, pero «abrirlas» tiene que
# llevar a Fotos (si no, FFmpeg las tomaba como un video de un cuadro). Las de RAW son las de aerografo/fotos/formatos.py.
SOLO_EN_FOTOS = ("heic", "heif", "cr2", "cr3", "nef", "nrw", "arw", "srf", "sr2", "dng", "raf", "orf", "rw2", "pef", "srw", "x3f",
                 "3fr", "erf", "kdc", "mrw", "raw", "rwl", "iiq")


def es_solo_de_fotos(ruta):
    return os.path.splitext(str(ruta))[1].lower().lstrip(".") in SOLO_EN_FOTOS


def es_foto(ruta):
    return os.path.splitext(str(ruta))[1].lower().lstrip(".") in EXTENSIONES


def es_foto_fija(ruta):
    """Una foto de verdad: un GIF o WebP animado es un video y se abre como tal (FFmpeg lo lee entero)."""
    if not es_foto(ruta):
        return False
    if os.path.splitext(str(ruta))[1].lower() not in (".gif", ".webp"):
        return True
    try:
        with abrir_imagen(ruta) as im:
            return int(getattr(im, "n_frames", 1) or 1) <= 1
    except Exception:
        return True


def _par(n):
    n = int(round(n))
    return max(2, n - (n % 2))


def medidas(ancho, alto):
    """El cuadro que se arma: par (lo pide yuv420p) y con el lado mayor hasta MAX_LADO."""
    ancho, alto = float(ancho), float(alto)
    if ancho <= 0 or alto <= 0:
        raise ErrorFoto("El tamaño del cuadro no es válido.")
    k = min(1.0, MAX_LADO / max(ancho, alto))
    return _par(ancho * k), _par(alto * k)


def _clave(ruta, ancho, alto, fps, fondo):
    st = os.stat(ruta)
    texto = "|".join(str(x) for x in (VERSION, os.path.normcase(os.path.abspath(ruta)), st.st_size, st.st_mtime_ns,
                                      ancho, alto, "%.4f" % fps, fondo, DURACION))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:20]


def ruta_video(ruta, carpeta, ancho, alto, fps, fondo="difuminar"):
    """Dónde queda (o quedaría) el video de esta foto."""
    ancho, alto = medidas(ancho, alto)
    return os.path.join(carpeta, "foto-%s.mp4" % _clave(ruta, ancho, alto, fps, fondo))


def componer(ruta, ancho, alto, fondo="difuminar"):
    """La foto acomodada al cuadro: una imagen RGB de ancho x alto (PIL)."""
    from PIL import Image, ImageFilter, ImageOps
    try:
        with abrir_imagen(ruta) as im:
            im.seek(0)                                        # un GIF animado: el primer cuadro
            im = ImageOps.exif_transpose(im)                  # las fotos del celular vienen de costado con una marca
            im.load()
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
            else:
                im = im.convert("RGB")
    except Exception as e:
        raise ErrorFoto("No pude leer la foto %s (%s)." % (os.path.basename(ruta), type(e).__name__))
    if im.width < 2 or im.height < 2:
        raise ErrorFoto("La foto %s es demasiado chica." % os.path.basename(ruta))
    if fondo == "difuminar":
        # cubrir el cuadro, achicado (difuminar chico es rápido y queda igual) y oscurecido un poco para que la foto resalte
        chico = ImageOps.fit(im.convert("RGB"), (max(2, ancho // 8), max(2, alto // 8)), Image.BILINEAR)
        lienzo = chico.filter(ImageFilter.GaussianBlur(4)).resize((ancho, alto), Image.BILINEAR)
        lienzo = Image.blend(lienzo, Image.new("RGB", (ancho, alto), (0, 0, 0)), 0.25)
    else:
        lienzo = Image.new("RGB", (ancho, alto), (0, 0, 0))
    k = min(ancho / im.width, alto / im.height)
    w, h = max(1, round(im.width * k)), max(1, round(im.height * k))
    foto = im.resize((w, h), Image.LANCZOS)
    pos = ((ancho - w) // 2, (alto - h) // 2)
    if foto.mode == "RGBA":
        lienzo.paste(foto, pos, foto)
    else:
        lienzo.paste(foto, pos)
    return lienzo


def _candado(clave):
    with _guardia:
        return _candados.setdefault(clave, threading.Lock())


def video_de_foto(ruta, carpeta, ancho, alto, fps, fondo="difuminar"):
    """Arma (o reusa) el video de la foto y devuelve su ruta."""
    ruta = os.path.abspath(ruta)
    if not os.path.isfile(ruta):
        raise ErrorFoto("No encontré la foto: %s" % ruta)
    if fondo not in FONDOS:
        raise ErrorFoto("Ese fondo no se puede elegir.")
    fps = float(fps)
    if not 1.0 <= fps <= 240.0:
        raise ErrorFoto("Los cuadros por segundo no son válidos.")
    ancho, alto = medidas(ancho, alto)
    os.makedirs(carpeta, exist_ok=True)
    destino = ruta_video(ruta, carpeta, ancho, alto, fps, fondo)
    with _candado(destino):
        if os.path.isfile(destino) and os.path.getsize(destino) > 0:
            return destino
        trabajo = tempfile.mkdtemp(prefix="foto-", dir=carpeta)
        try:
            imagen = os.path.join(trabajo, "cuadro.png")
            componer(ruta, ancho, alto, fondo).save(imagen, compress_level=1)
            ff = _herramienta("ffmpeg")
            tramo = os.path.join(trabajo, "tramo.mp4")
            r = subprocess.run([ff, "-y", "-v", "error", "-loop", "1", "-framerate", "%.6g" % fps, "-t", str(TRAMO), *SOLO_ARCHIVOS, "-i", imagen,
                                "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "18", "-pix_fmt", "yuv420p",
                                "-g", str(int(round(fps * TRAMO))), "-an", tramo],
                               capture_output=True, creationflags=_SIN_VENTANA, timeout=300)
            if r.returncode != 0 or not os.path.isfile(tramo):
                raise ErrorFoto("No pude convertir la foto %s en video." % os.path.basename(ruta))
            lista = os.path.join(trabajo, "lista.txt")
            veces = int(round(DURACION / TRAMO))
            with open(lista, "w", encoding="utf-8") as f:
                f.write("".join("file '%s'\n" % tramo.replace(os.sep, "/").replace("'", "'\\''") for _ in range(veces)))
            parcial = destino + ".parcial.mp4"
            r = subprocess.run([ff, "-y", "-v", "error", "-f", "concat", "-safe", "0", *SOLO_ARCHIVOS, "-i", lista, "-c", "copy",
                                "-movflags", "+faststart", parcial],
                               capture_output=True, creationflags=_SIN_VENTANA, timeout=300)
            if r.returncode != 0 or not os.path.isfile(parcial):
                raise ErrorFoto("No pude convertir la foto %s en video." % os.path.basename(ruta))
            os.replace(parcial, destino)
            return destino
        finally:
            shutil.rmtree(trabajo, ignore_errors=True)
