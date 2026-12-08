# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Con qué se leen los archivos de video y audio: PyAV si está, y si no, ffprobe y ffmpeg.

En Windows y Linux está PyAV y todo sigue como siempre (motor/video.py). En Android no hay PyAV: ahí se usa
motor/video_cli.py y, para los datos sueltos que el resto del motor le pedía a PyAV, las versiones con ffprobe de acá.
Es el ÚNICO módulo, junto con motor/video.py, que nombra a PyAV: los demás piden lo que necesitan acá.

Cada función tiene las dos versiones y pruebas/prueba_cuadros.py las compara sobre los mismos archivos: tienen que dar
lo mismo. Para probar el camino sin PyAV en una PC: MOVIOLA_SIN_PYAV=1 (solo en la copia de desarrollo).
"""

from __future__ import annotations

import json
import os
import subprocess

from motor import OPCIONES_SOLO_ARCHIVOS, SOLO_ARCHIVOS, gancho_de_prueba, herramienta

try:
    if gancho_de_prueba("MOVIOLA_SIN_PYAV"):
        raise ImportError("camino sin PyAV pedido para probar")
    import av as _av
except ImportError:
    _av = None

HAY_PYAV = _av is not None

if HAY_PYAV:
    from motor.video import SinVideo, Video                   # noqa: F401  (se piden acá)
    ERRORES_DE_LECTURA = (OSError, _av.error.FFmpegError)
else:
    from motor.video_cli import SinVideo, Video               # noqa: F401
    ERRORES_DE_LECTURA = (OSError, RuntimeError)

_ESPERA = 600


class SinAudio(ValueError):
    """El archivo no tiene ninguna pista de audio que se pueda leer."""


def _ffprobe(*args):
    extra = {"creationflags": 0x08000000} if os.name == "nt" else {}          # sin ventana de consola
    p = subprocess.run([herramienta("ffprobe"), "-v", "error", *SOLO_ARCHIVOS, *args], stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=_ESPERA, **extra)
    if p.returncode != 0:
        raise OSError("no se pudo leer el archivo: " + (p.stderr.decode("utf-8", "replace").strip().splitlines() or ["?"])[-1])
    return p.stdout.decode("utf-8", "replace")


def _fraccion(texto) -> float:
    try:
        if "/" in str(texto):
            a, b = str(texto).split("/", 1)
            return float(a) / float(b) if float(b) else 0.0
        return float(texto)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------- un archivo de audio

def datos_audio(ruta):
    """{"duracion", "pistas", "codec", "canales", "frecuencia"} de un archivo con audio (su primera pista de audio).
    Levanta SinAudio si no tiene ninguna. "codec" es el nombre con que lo llama cada motor (PyAV dice «mp3float» donde
    ffprobe dice «mp3»): quien lo compare tiene que aceptar los dos."""
    if HAY_PYAV:
        with _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS)) as contenedor:
            pistas = list(contenedor.streams.audio)
            if not pistas:
                raise SinAudio("el archivo no tiene audio")
            pista = pistas[0]
            contexto = pista.codec_context
            duracion = 0.0
            if contenedor.duration:
                duracion = float(contenedor.duration) / _av.time_base
            elif pista.duration is not None and pista.time_base:
                duracion = float(pista.duration * pista.time_base)
            try:
                canales = len(contexto.layout.channels)
            except Exception:
                canales = getattr(contexto, "channels", 0) or 0
            return {"duracion": duracion, "pistas": len(pistas), "codec": (contexto.name or "").lower(),
                    "canales": canales, "frecuencia": int(contexto.sample_rate or 0)}
    datos = json.loads(_ffprobe("-show_streams", "-show_format", "-of", "json", ruta) or "{}")
    pistas = [f for f in datos.get("streams") or [] if f.get("codec_type") == "audio"]
    if not pistas:
        raise SinAudio("el archivo no tiene audio")
    pista = pistas[0]
    duracion = _fraccion((datos.get("format") or {}).get("duration")) or _fraccion(pista.get("duration"))
    return {"duracion": duracion, "pistas": len(pistas), "codec": (pista.get("codec_name") or "").lower(),
            "canales": int(pista.get("channels") or 0), "frecuencia": int(_fraccion(pista.get("sample_rate")))}


# ---------------------------------------------------------------- los paquetes de la pista de video

def _paquetes(ruta, indice, campos):
    """(base de tiempo, [renglones de ffprobe]) de la pista de video pedida (None = la primera). Solo lee los paquetes."""
    cual = str(indice) if indice is not None else "v:0"
    salida = _ffprobe("-fflags", "+genpts", "-select_streams", cual, "-show_entries",
                      "packet=%s:stream=time_base" % campos, "-of", "csv=p=1", ruta)
    base, filas = 0.0, []
    for renglon in salida.splitlines():
        partes = renglon.strip().split(",")
        if partes[0] == "stream" and len(partes) > 1:
            base = _fraccion(partes[1])
        elif partes[0] == "packet":
            filas.append(partes[1:])
    if not base:
        raise OSError("el archivo no tiene pista de video")
    return base, filas


def tabla_de_tiempos(ruta, indice=None):
    """Segundo de cada cuadro de la pista de video (contando desde el primero), sin decodificar."""
    if HAY_PYAV:
        with _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS, fflags="+genpts")) as contenedor:
            flujo = next(f for f in contenedor.streams
                         if (f.index == indice if indice is not None else f.type == "video"))
            pts = sorted(p.pts for p in contenedor.demux(flujo) if p.size and p.pts is not None)
            base = float(flujo.time_base)
    else:
        base, filas = _paquetes(ruta, indice, "pts,size")
        pts = []
        for f in filas:
            try:
                if int(f[1]) > 0:
                    pts.append(int(f[0]))
            except (ValueError, IndexError):
                continue
        pts.sort()
    if not pts:
        return []
    return [(x - pts[0]) * base for x in pts]


def cuadros_clave(ruta):
    """Segundos (tiempo del contenedor) de cada cuadro clave de la primera pista de video, ordenados. Sin decodificar."""
    if HAY_PYAV:
        tiempos = []
        with _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS)) as c:
            s = c.streams.video[0]
            for paquete in c.demux(s):
                if paquete.is_keyframe and paquete.pts is not None:
                    tiempos.append(float(paquete.pts * s.time_base))
        return sorted(tiempos)
    base, filas = _paquetes(ruta, None, "pts,flags")
    tiempos = []
    for f in filas:
        try:
            if "K" in f[1]:
                tiempos.append(int(f[0]) * base)
        except (ValueError, IndexError):
            continue
    return sorted(tiempos)
