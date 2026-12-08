# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Motor de cuadros de video SIN PyAV: el mismo contrato que motor/video.py, con ffprobe y ffmpeg.

Para qué: PyAV no tiene versión para Android (sus ruedas son de Windows, Linux y macOS), y en el teléfono FFmpeg ya
viaja como programa dentro de la app para exportar. Este módulo arma el índice de cuadros con ffprobe y saca cada
cuadro con una corrida de ffmpeg que devuelve el JPEG por la salida. Es más lento por cuadro que PyAV (una corrida
por cuadro), así que en Windows y Linux se sigue usando motor/video.py; acá se cuida que el RESULTADO sea el mismo:
el cuadro "n" es el n-ésimo cuadro real en orden de presentación, con el mismo índice, los mismos tiempos y la misma
orientación. pruebas/prueba_video_cli.py compara los dos motores archivo por archivo.

No importa av ni numpy; Pillow tampoco hace falta (el JPEG lo arma ffmpeg).
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import threading
from bisect import bisect_right
from collections import OrderedDict

from motor import SOLO_ARCHIVOS, herramienta

CUADROS_EN_CACHE = 120
ANCHO_MAXIMO = 7680
MAX_SIN_PTS = 0.02                 # hasta 2 % de paquetes sin marca de tiempo: se arma el indice con los demas
CALIDAD_MJPEG = "4"                # -q:v de mjpeg (2 = casi sin perdida, 31 = minimo); 4 se ve como el 75 de Pillow
A_LA_VEZ = 2                       # corridas de ffmpeg sacando cuadros al mismo tiempo (un telefono no da para mas)
ESPERA_INDICE = 600                # segundos como mucho para leer el indice de un archivo
ESPERA_CUADRO = 60
MARGEN_SIN_INDICE = 2.0            # segundos que se retrocede de mas en los formatos sin indice exacto
_CON_INDICE = ("mp4", "mov", "matroska", "webm")

_TRC_HDR = {"smpte2084", "arib-std-b67"}
_CONTENEDORES_WEB = {".mp4", ".m4v", ".mov"}
_VIDEO_WEB = {"h264", "avc1"}
_AUDIO_WEB = {"aac", "mp3", "mp3float", "mp2", "mp1"}
_PIXELES_WEB = {"yuv420p", "yuvj420p", "nv12"}
_ENTRELAZADO = {"tt", "bb", "tb", "bt"}

_cupo = threading.BoundedSemaphore(A_LA_VEZ)


class InvalidDataError(OSError):
    """El archivo no es nada que FFmpeg reconozca. Se llama igual que el error de PyAV a propósito: quien arma el mensaje para
    la persona (api.base._explicar) lo reconoce por el nombre, y así dice lo mismo con cualquiera de los dos motores."""


def error_de_lectura(texto):
    """El error que corresponde a lo que ffprobe o ffmpeg escribieron al fallar."""
    ultimo = (texto.strip().splitlines() or ["?"])[-1]
    if "Invalid data found" in texto:
        return InvalidDataError("no es un video ni un audio que se pueda leer")
    return OSError("no se pudo abrir el archivo: " + ultimo)


class SinVideo(ValueError):
    """El archivo no tiene pista de video (solo audio, o solo una portada)."""


def _par(valor: float) -> int:
    entero = int(round(valor))
    if entero < 2:
        return 2
    return entero - (entero % 2)


def _fraccion(texto) -> float:
    """'30000/1001' -> 29.97; '0/0', '' o None -> 0.0."""
    try:
        if not texto:
            return 0.0
        if "/" in str(texto):
            a, b = str(texto).split("/", 1)
            return float(a) / float(b) if float(b) else 0.0
        return float(texto)
    except (ValueError, ZeroDivisionError):
        return 0.0


def _correr(args, espera):
    """Corre ffprobe/ffmpeg sin ventana y devuelve (codigo, salida, error). Nunca por el shell."""
    extra = {}
    if os.name == "nt":
        extra["creationflags"] = 0x08000000          # CREATE_NO_WINDOW
    p = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=espera, **extra)
    return p.returncode, p.stdout, p.stderr.decode("utf-8", "replace")


def _es_portada(flujo: dict) -> bool:
    if (flujo.get("disposition") or {}).get("attached_pic"):
        return True
    nombre = (flujo.get("codec_name") or "").lower()
    try:
        cuadros = int(flujo.get("nb_frames") or 0)
    except ValueError:
        cuadros = 0
    return nombre in {"mjpeg", "png", "bmp"} and cuadros <= 1 and not _fraccion(flujo.get("avg_frame_rate"))


def _rotacion(flujo: dict) -> int:
    """Grados que hay que girar el cuadro para mostrarlo derecho (0/90/180/270), con el mismo criterio que motor/video.py
    (la matriz de display, en grados antihorarios). Los archivos viejos la traen como etiqueta «rotate» (horaria)."""
    for dato in flujo.get("side_data_list") or []:
        if "rotation" in dato:
            try:
                return (int(round(float(dato["rotation"]) / 90.0)) * 90) % 360
            except (TypeError, ValueError):
                return 0
    etiqueta = (flujo.get("tags") or {}).get("rotate")
    if etiqueta:
        try:
            return (-int(round(float(etiqueta) / 90.0)) * 90) % 360
        except (TypeError, ValueError):
            return 0
    return 0


class Video:
    """Un archivo de video abierto para leer cuadros. Mismo contrato que motor.video.Video."""

    def __init__(self, ruta: str, aceleracion: str = None):
        self.ruta = ruta
        self._cerrado = False
        self._candado_cache = threading.Lock()
        self._cache: "OrderedDict[tuple, bytes]" = OrderedDict()

        datos = self._sondear()
        flujos = datos.get("streams") or []
        formato = datos.get("format") or {}
        video = next((f for f in flujos if f.get("codec_type") == "video" and not _es_portada(f)), None)
        if video is None:
            raise SinVideo("el archivo no tiene pista de video")
        self._flujo = int(video["index"])
        self._base = _fraccion(video.get("time_base")) or 1.0 / 90000.0
        # ffmpeg cuenta el -ss desde el inicio del CONTENEDOR (la marca mas chica de todas las pistas)
        self._inicio_contenedor = _fraccion(formato.get("start_time"))
        self._salto_exacto = any(x in (formato.get("format_name") or "") for x in _CON_INDICE)

        self._pts = self._construir_indice(video)
        total = len(self._pts)
        base = self._base
        inicio = self._pts[0]
        self._tiempos = [(p - inicio) * base for p in self._pts]

        nominal = _fraccion(video.get("avg_frame_rate")) or _fraccion(video.get("r_frame_rate"))
        difs = [b - a for a, b in zip(self._tiempos, self._tiempos[1:]) if b > a]
        paso = statistics.median(difs) if difs else 0.0
        if paso <= 0:
            paso = 1.0 / nominal if nominal else 1.0 / 30.0
        duracion = self._tiempos[-1] + paso
        fps_medio = (total / duracion) if duracion > 0 else 1.0 / paso
        fps = nominal if (nominal and abs(nominal - fps_medio) <= 0.01 * fps_medio) else fps_medio
        cuadro_ideal = 1.0 / fps
        desvio = max((abs(t - i * cuadro_ideal) for i, t in enumerate(self._tiempos)), default=0.0)
        self._vfr = total > 1 and desvio > 0.25 * cuadro_ideal

        alm_ancho = int(video.get("width") or 0)
        alm_alto = int(video.get("height") or 0)
        self._rotacion = _rotacion(video)
        girado = self._rotacion in (90, 270)
        ancho = alm_alto if girado else alm_ancho
        alto = alm_ancho if girado else alm_alto
        proporcion = _fraccion((video.get("sample_aspect_ratio") or "").replace(":", "/"))
        self._proporcion_pixel = proporcion if proporcion > 0 else 1.0

        audios = [f for f in flujos if f.get("codec_type") == "audio"]
        self._fps = fps
        self._info = {
            "ancho": ancho,
            "alto": alto,
            "fps": fps,
            "duracion": duracion,
            "total_cuadros": total,
            "codec": video.get("codec_name"),
            "hdr": (video.get("color_transfer") or "") in _TRC_HDR,
            "web_compatible": self._calcular_web(video, formato, audios),
            "vfr": self._vfr,
            "entrelazado": (video.get("field_order") or "") in _ENTRELAZADO,
            "rotacion": self._rotacion,
            "pistas_audio": len(audios),
            "inicio": float(self._pts[0] * self._base),
            "decodifica_con": "cpu",
        }

    # ---------- lo mismo que motor.video.Video ----------
    def info(self) -> dict:
        return dict(self._info)

    def tabla_tiempos(self) -> list:
        return list(self._tiempos)

    def tiempo(self, n: int) -> float:
        return self._tiempos[self._acotar(n)]

    def cuadro_de_tiempo(self, t: float) -> int:
        i = bisect_right(self._tiempos, float(t) + 1e-4) - 1
        return self._acotar(i)

    def cuadro(self, n: int, ancho: int = 540) -> bytes:
        n = self._acotar(n)
        ancho = _par(min(max(int(ancho), 2), ANCHO_MAXIMO))
        clave = (n, ancho)
        jpg = self._mirar_cache(clave)
        if jpg is not None:
            return jpg
        if self._cerrado:
            raise RuntimeError("el video ya fue cerrado")
        with _cupo:
            jpg = self._mirar_cache(clave)
            if jpg is None:
                jpg = self._sacar(n, ancho)
                self._guardar_cache(clave, jpg)
        return jpg

    def cerrar(self) -> None:
        self._cerrado = True
        with self._candado_cache:
            self._cache.clear()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cerrar()

    # ---------- por dentro ----------
    def _acotar(self, n) -> int:
        n = int(n)
        total = len(self._pts)
        if n < 0:
            return 0
        if n >= total:
            return total - 1
        return n

    def _sondear(self) -> dict:
        codigo, salida, error = _correr(
            [herramienta("ffprobe"), "-v", "error", *SOLO_ARCHIVOS, "-show_streams", "-show_format",
             "-of", "json", self.ruta], ESPERA_CUADRO)
        if codigo != 0:
            raise error_de_lectura(error)
        try:
            return json.loads(salida.decode("utf-8", "replace"))
        except ValueError:
            raise OSError("no se pudo leer la descripcion del archivo")

    def _construir_indice(self, video: dict) -> list:
        """La marca de tiempo (pts) de cada cuadro, ordenada. Sale de los paquetes, sin decodificar: rapido aunque el
        archivo sea largo. Si faltan marcas (contenedores viejos), se decodifica todo como respaldo."""
        codigo, salida, _ = _correr(
            [herramienta("ffprobe"), "-v", "error", *SOLO_ARCHIVOS, "-fflags", "+genpts",
             "-select_streams", str(self._flujo), "-show_entries", "packet=pts,size", "-of", "csv=p=0", self.ruta],
            ESPERA_INDICE)
        pts, sin_pts, paquetes = [], 0, 0
        if codigo == 0:
            for renglon in salida.decode("ascii", "replace").splitlines():
                partes = renglon.strip().split(",")
                if len(partes) < 2:
                    continue
                try:
                    if int(partes[1]) == 0:
                        continue
                except ValueError:
                    continue
                paquetes += 1
                try:
                    pts.append(int(partes[0]))
                except ValueError:
                    sin_pts += 1
        if paquetes > 0 and sin_pts / paquetes <= MAX_SIN_PTS and pts:
            pts.sort()
            return pts
        return self._indice_decodificando(video)

    def _indice_decodificando(self, video: dict) -> list:
        codigo, salida, _ = _correr(
            [herramienta("ffprobe"), "-v", "error", *SOLO_ARCHIVOS, "-select_streams", str(self._flujo),
             "-show_entries", "frame=pts", "-of", "csv=p=0", self.ruta], ESPERA_INDICE)
        tasa = _fraccion(video.get("avg_frame_rate")) or _fraccion(video.get("r_frame_rate"))
        paso = int(round(1.0 / (tasa * self._base))) if tasa and self._base else None
        pts, ultimo = [], None
        if codigo == 0:
            for renglon in salida.decode("ascii", "replace").splitlines():
                texto = renglon.strip().split(",")[0]
                if not texto:
                    continue
                try:
                    ultimo = int(texto)
                except ValueError:
                    if ultimo is not None and paso:
                        ultimo += paso
                    else:
                        ultimo = 0
                pts.append(ultimo)
        if not pts:
            raise RuntimeError("no se pudo leer ningun cuadro del video")
        pts.sort()
        return pts

    def _calcular_web(self, video: dict, formato: dict, audios: list) -> bool:
        if os.path.splitext(self.ruta)[1].lower() not in _CONTENEDORES_WEB:
            return False
        if "mp4" not in (formato.get("format_name") or ""):
            return False
        if (video.get("codec_name") or "").lower() not in _VIDEO_WEB:
            return False
        pixeles = video.get("pix_fmt")
        if pixeles and pixeles not in _PIXELES_WEB:
            return False
        return all((a.get("codec_name") or "").lower() in _AUDIO_WEB for a in audios)

    def _sacar(self, n: int, ancho: int) -> bytes:
        """El cuadro n como JPEG de `ancho` pixeles. ffmpeg salta al cuadro clave anterior, decodifica hasta el instante
        pedido y entrega el primer cuadro que no sea anterior: por eso se le pide un instante entre el cuadro n-1 y el n."""
        alto = _par(ancho * self._info["alto"] / (self._info["ancho"] * self._proporcion_pixel))
        t = self._pts[n] * self._base
        if n > 0:
            previo = self._pts[n - 1] * self._base
            t -= min(0.5 * (t - previo), 0.5 / self._fps) if t > previo else 0.0
        else:
            t -= 0.5 / self._fps
        # En MP4, MOV y MKV el salto es exacto (tienen indice). En los demas (MPEG, TS, AVI...) ffmpeg cae cerca y puede
        # perder los primeros cuadros: se salta MARGEN segundos antes y el cuadro se elige por su marca de tiempo.
        margen = 0.0 if self._salto_exacto else MARGEN_SIN_INDICE
        desde = t - self._inicio_contenedor - margen
        args = [herramienta("ffmpeg"), "-nostdin", "-hide_banner", "-v", "error", *SOLO_ARCHIVOS]
        if desde > 0:
            args += ["-ss", "%.6f" % desde]
        args += ["-copyts", "-i", self.ruta, "-map", "0:%d" % self._flujo, "-an", "-sn", "-dn", "-frames:v", "1",
                 "-vf", "select='gte(t,%.6f)',scale=%d:%d:flags=bilinear" % (t, ancho, alto),
                 "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", CALIDAD_MJPEG, "-"]
        codigo, salida, error = _correr(args, ESPERA_CUADRO)
        if codigo != 0 or not salida:
            raise RuntimeError("no se pudo leer el cuadro %d: %s" % (n, (error.strip().splitlines() or ["?"])[-1]))
        return salida

    def _mirar_cache(self, clave):
        with self._candado_cache:
            jpg = self._cache.get(clave)
            if jpg is not None:
                self._cache.move_to_end(clave)
            return jpg

    def _guardar_cache(self, clave, jpg: bytes) -> None:
        with self._candado_cache:
            self._cache[clave] = jpg
            self._cache.move_to_end(clave)
            while len(self._cache) > CUADROS_EN_CACHE:
                self._cache.popitem(last=False)
