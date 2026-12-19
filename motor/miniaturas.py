# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Miniaturas de fotos y videos para el selector de archivos de la página (el de Android: api/selector.py, web/selector.js).

En Windows y Linux los archivos se eligen con el selector del sistema, que trae sus miniaturas. En el teléfono el selector es
de Moviola, y sin miniatura no hay forma de saber cuál de veinte «VID_20261215_….mp4» es el que se busca.

miniatura(ruta, clase, cache) devuelve un JPEG chico (bytes), o None si de ese archivo no se puede sacar imagen:

  - una foto, con Pillow: se decodifica ya achicada (draft) y se endereza según su EXIF;
  - un video, con un solo cuadro clave de FFmpeg (-skip_frame nokey): no decodifica lo que hay entre cuadros clave, que en
    un 4K es la diferencia entre 0,4 y 1,2 s. FFmpeg endereza solo los videos grabados con el teléfono de costado;
  - en Android, antes que eso, se le pide al teléfono (Miniaturas.java): usa sus decodificadores, que son más rápidos y
    abren lo que el FFmpeg de la app no (HEIC, AV1). Si no puede, sigue por el camino de arriba.

Se guardan en disco (cache/miniaturas), con una clave que sale de la ruta, el tamaño y la fecha del archivo: si el archivo
cambia, la miniatura se rehace. Lo que no dio imagen también se anota, para no volver a intentarlo cada vez que se desplaza
la lista. No se hacen más de dos a la vez.

FFmpeg solo abre archivos (SOLO_ARCHIVOS) y tiene un tiempo máximo. Quién puede pedir la miniatura de qué archivo lo decide
el selector (solo lo que está en sus carpetas): esto no lo comprueba.
"""

from __future__ import annotations

import hashlib
import io
import os
import subprocess
import threading

from motor import SOLO_ARCHIVOS, es_android, herramienta, popen

LADO = 256                    # píxeles del lado más largo
CALIDAD = 72
ESPERA_FFMPEG = 12.0          # segundos: un video que no entrega un cuadro en ese tiempo queda sin miniatura
MAX_PIXELES = 200_000_000     # una «foto» más grande que esto es casi seguro una bomba de descompresión
EXT_RAW = frozenset("." + e for e in "cr2 cr3 nef nrw arw srf sr2 dng raf orf rw2 pef srw x3f 3fr erf kdc mrw raw rwl iiq".split())      # motor/fotos.SOLO_EN_FOTOS sin HEIC
MAX_AUDIO_ONDA = 400_000_000  # un audio más grande que esto (unos 40 min de WAV) no se dibuja para la miniatura
MAX_GUARDADAS = 3000          # miniaturas en disco; al pasarse se borran las más viejas
# Atributos de Windows de un archivo cuyo contenido está en la nube y no en el disco (OneDrive «Archivos a petición» y parecidos):
# RECALL_ON_DATA_ACCESS, RECALL_ON_OPEN y OFFLINE. Leerlo obliga a Windows a bajarlo entero; preguntar sus atributos, no.
ATRIBUTOS_NUBE = 0x400000 | 0x40000 | 0x1000
_A_LA_VEZ = threading.BoundedSemaphore(2)
_candado_cache = threading.Lock()
_escritas = [0]
nativa = None                 # las pruebas ponen acá una función (ruta, lado, es_video) -> texto en base64 | None, en lugar de la del teléfono


def atributos_en_la_nube(atributos):
    """True si esos atributos de Windows (st_file_attributes) son de un archivo que está solo en la nube. Fuera de Windows no hay
    atributos: siempre False."""
    try:
        return bool(int(atributos or 0) & ATRIBUTOS_NUBE)
    except (TypeError, ValueError):
        return False


def solo_en_la_nube(ruta):
    """True si el archivo está solo en la nube (ver ATRIBUTOS_NUBE). Mirar sus atributos no lo baja. Sin archivo, o fuera de
    Windows: False."""
    try:
        return atributos_en_la_nube(os.stat(ruta).st_file_attributes)
    except (OSError, AttributeError):
        return False


def miniatura(ruta, clase, cache, lado=LADO, desde=None):
    """El JPEG (bytes) de la miniatura de `ruta`, o None. clase: "imagen", "video" o "audio" (otra cosa: None).
    `desde`: el segundo del video del que sale el cuadro (un proyecto muestra donde empieza su primer clip); sin él, el primer cuadro
    clave después del segundo 1. «audio»: la tapa del archivo si trae una, y si no, un dibujo de su onda."""
    return miniatura_y_origen(ruta, clase, cache, lado, desde)[0]


def miniatura_y_origen(ruta, clase, cache, lado=LADO, desde=None):
    """(JPEG o None, de dónde salió): "guardada" (del disco), "telefono" (la armó Android) o "motor" (FFmpeg o Pillow); "nube" si el
    archivo está solo en la nube (no se lo abre: ver ATRIBUTOS_NUBE). El origen es para las pruebas: en el emulador es la única forma de saber si el camino del teléfono anda o se cayó al otro."""
    if clase not in ("imagen", "video", "audio", "tapa"):
        return None, ""
    if isinstance(desde, bool) or not isinstance(desde, (int, float)) or desde != desde or desde < 0 or desde > 1e7:
        desde = None
    try:
        e = os.stat(ruta)
    except OSError:
        return None, ""
    lado = max(32, min(int(lado), 1024))
    variante = ("\0" + clase if clase in ("audio", "tapa") else "") + ("\0%.3f" % desde if desde is not None else "")     # la misma ruta da otra imagen
    clave = hashlib.sha256(("%s\0%d\0%d\0%d%s" % (os.path.realpath(ruta), e.st_size, e.st_mtime_ns, lado, variante)).encode("utf-8", "surrogatepass")).hexdigest()
    guardada = os.path.join(cache, "miniaturas", clave[:2], clave + ".jpg")
    try:
        with open(guardada, "rb") as f:
            datos = f.read()
        return (datos or None), "guardada"       # un archivo vacío: ya se intentó y no dio imagen
    except OSError:
        pass
    if atributos_en_la_nube(getattr(e, "st_file_attributes", 0)):
        return None, "nube"                       # sin miniatura y sin guardar nada: hacerla obligaría a Windows a bajar el archivo entero
    with _A_LA_VEZ:
        datos, origen = (_del_telefono(ruta, lado, clase == "video") if clase in ("imagen", "video") and desde is None else None), "telefono"
        if not datos:
            origen = "motor"
            try:
                if clase == "imagen":
                    datos = _de_foto(ruta, lado)
                elif clase == "audio":
                    datos = _de_audio(ruta, lado)
                elif clase == "tapa":
                    datos = _de_video(ruta, lado)                    # solo la tapa del audio: sin ella no hay imagen (el selector pone un ícono)
                else:
                    datos = _de_video(ruta, lado, desde)
            except Exception:
                datos = None
    _guardar(cache, guardada, datos or b"")
    return (datos or None), origen


def _es_jpeg(datos):
    return isinstance(datos, (bytes, bytearray)) and len(datos) > 4 and bytes(datos[:3]) == b"\xff\xd8\xff"


def _del_telefono(ruta, lado, es_video):
    """La miniatura que arma Android (Miniaturas.java, por el puente de Chaquopy), o None. Llega como texto en base64: un
    texto cruza de Java a Python sin vueltas. Nunca falla: si el teléfono no puede, se sigue con FFmpeg o Pillow."""
    try:
        if nativa is not None:
            texto = nativa(ruta, lado, es_video)
        elif es_android():
            from java import jclass                          # solo existe dentro de la app
            texto = jclass("io.github.diegobertelli.moviola.Miniaturas").jpeg(str(ruta), int(lado), bool(es_video))
        else:
            return None
        if texto is None:
            return None
        import base64
        datos = base64.b64decode(str(texto), validate=True)
    except Exception:
        return None
    return datos if _es_jpeg(datos) else None


def _de_foto(ruta, lado):
    from PIL import Image
    extension = os.path.splitext(ruta)[1].lower()
    if extension in EXT_RAW:
        return _de_raw(ruta, lado)
    if extension in (".heic", ".heif"):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()               # sin pillow-heif (no hay para el teléfono) esa foto queda sin miniatura
        except Exception:
            return None
    with Image.open(ruta) as im:
        if im.width * im.height > MAX_PIXELES:
            return None
        return _jpeg_de(im, lado)


def _jpeg_de(im, lado):
    """El JPEG de `lado` píxeles de una imagen de Pillow abierta: enderezada según su EXIF, y lo transparente sobre el color del selector."""
    from PIL import Image, ImageOps
    im.draft("RGB", (lado, lado))                            # un JPEG se decodifica ya reducido: de 12 megapíxeles, en milisegundos
    im = ImageOps.exif_transpose(im)
    im.thumbnail((lado, lado))
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        con_alfa = im.convert("RGBA")
        fondo = Image.new("RGB", con_alfa.size, (38, 36, 48))
        fondo.paste(con_alfa, mask=con_alfa.split()[3])
        im = fondo
    else:
        im = im.convert("RGB")
    salida = io.BytesIO()
    im.save(salida, "JPEG", quality=CALIDAD)
    return salida.getvalue()


def _de_raw(ruta, lado):
    """Una foto RAW de cámara (rawpy): casi todas traen adentro una imagen chica ya revelada, que sale al instante. Si no la traen, se
    revela a media resolución (unos segundos: se guarda, así que pasa una vez)."""
    import rawpy
    from PIL import Image
    with rawpy.imread(ruta) as raw:
        try:
            chica = raw.extract_thumb()
            if chica.format == rawpy.ThumbFormat.JPEG:
                with Image.open(io.BytesIO(chica.data)) as im:
                    return _jpeg_de(im, lado)
            if chica.format == rawpy.ThumbFormat.BITMAP:
                return _jpeg_de(Image.fromarray(chica.data), lado)
        except (rawpy.LibRawNoThumbnailError, rawpy.LibRawUnsupportedThumbnailError):
            pass
        rgb = raw.postprocess(half_size=True, use_camera_wb=True, output_bps=8)
    return _jpeg_de(Image.fromarray(rgb), lado)


def _de_video(ruta, lado, en=None):
    filtro = "scale=w=%d:h=%d:force_original_aspect_ratio=decrease:flags=fast_bilinear" % (lado, lado)
    # Con `en` (un segundo): el cuadro de ese instante; si no da, se sigue como sin él. Sin `en`, primero el primer cuadro clave que
    # haya después del segundo 1 (el comienzo suele ser negro o movido), mirando como mucho medio minuto. Si no hay ninguno ahí (un
    # video corto, o con un solo cuadro clave), el primero del video.
    for desde in (("en", "1", None) if en is not None else ("1", None)):
        orden = [herramienta("ffmpeg"), "-v", "error", "-nostdin"] + SOLO_ARCHIVOS
        if desde == "en":
            orden += ["-ss", "%.3f" % en]                                  # sin «nokey»: el cuadro exacto, no el clave más cercano
        else:
            orden += ["-skip_frame", "nokey"]
            if desde:
                orden += ["-ss", desde, "-t", "30"]
        orden += ["-i", ruta, "-map", "0:v:0", "-frames:v", "1", "-an", "-sn", "-dn", "-vf", filtro, "-q:v", "5", "-f", "mjpeg", "pipe:1"]
        proc = popen(orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            datos, _ = proc.communicate(timeout=ESPERA_FFMPEG)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            continue
        if _es_jpeg(datos):
            return datos
    return None


def _de_audio(ruta, lado):
    """La tapa del audio (MP3 y M4A suelen traerla como un cuadro; FFmpeg la saca igual que un cuadro de video) y, si no tiene, un
    dibujo de su onda con los picos del motor. Un archivo enorme se queda sin dibujo: no vale decodificarlo entero por una miniatura."""
    tapa = _de_video(ruta, lado)
    if tapa:
        return tapa
    try:
        if os.path.getsize(ruta) > MAX_AUDIO_ONDA:
            return None
        from motor import audio
        pares = audio.picos(ruta, 128).get("picos") or []
    except Exception:
        return None
    if not pares:
        return None
    from PIL import Image, ImageDraw
    ancho, alto = lado, max(32, lado * 9 // 16)
    im = Image.new("RGB", (ancho, alto), (36, 32, 56))
    d = ImageDraw.Draw(im)
    medio = alto // 2
    d.line([(0, medio), (ancho, medio)], fill=(70, 64, 100))
    paso = ancho / len(pares)
    for i, (lo, hi) in enumerate(pares):
        x0 = int(i * paso)
        x1 = max(x0, int((i + 1) * paso) - 2)
        arriba = medio - int(max(0.0, min(1.0, hi)) * (medio - 4))
        abajo = medio - int(max(-1.0, min(0.0, lo)) * (medio - 4))
        d.rectangle([x0, min(arriba, medio - 1), x1, max(abajo, medio + 1)], fill=(255, 109, 90))
    salida = io.BytesIO()
    im.save(salida, "JPEG", quality=CALIDAD)
    return salida.getvalue()


def _guardar(cache, destino, datos):
    try:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        temporal = destino + ".%d.tmp" % threading.get_ident()
        with open(temporal, "wb") as f:
            f.write(datos)
        os.replace(temporal, destino)
    except OSError:
        return                                               # sin caché se vuelve a armar la próxima vez: no es un error
    with _candado_cache:
        _escritas[0] += 1
        revisar = _escritas[0] % 200 == 1
    if revisar:
        limpiar(cache)


def limpiar(cache, maximo=None):
    """Deja en disco, como mucho, `maximo` miniaturas (las más nuevas). Devuelve cuántas borró."""
    maximo = MAX_GUARDADAS if maximo is None else maximo
    todas = []
    try:
        for carpeta, _, nombres in os.walk(os.path.join(cache, "miniaturas")):
            for n in nombres:
                ruta = os.path.join(carpeta, n)
                try:
                    todas.append((os.stat(ruta).st_mtime, ruta))
                except OSError:
                    pass
    except OSError:
        return 0
    if len(todas) <= maximo:
        return 0
    todas.sort()
    borradas = 0
    for _, ruta in todas[:len(todas) - int(maximo * 0.8)]:   # se baja al 80 %: no se limpia de nuevo con la miniatura siguiente
        try:
            os.remove(ruta)
            borradas += 1
        except OSError:
            pass
    return borradas
