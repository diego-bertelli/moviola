# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Qué sabe hacer el FFmpeg de esta instalación, y cómo decir qué le falta.

El FFmpeg de Windows (el que trae el instalador) y el de las distribuciones de Linux vienen completos. El que se arma para
Android (android/ffmpeg/construir.sh) puede venir sin alguna parte: sin MP3, sin el filtro del texto, sin el de los
subtítulos... Con esto Moviola no ofrece los tipos de archivo que ese FFmpeg no sabe escribir, y cuando algo falla porque
falta una parte lo dice con palabras («todavía no puede quemar subtítulos») en vez de «Filter not found».

Se le pregunta a ffmpeg una sola vez por sesión (`-encoders` y `-filters`). Si no contesta, no se sabe: se supone que tiene todo.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading

from motor import herramienta

_candado = threading.Lock()
_memo = {}

# lo que ffmpeg dice que no tiene -> lo que eso significa para quien usa Moviola
QUE_ES = {
    "drawtext": "escribir texto en el video",
    "ass": "quemar los subtítulos en el video",
    "subtitles": "quemar los subtítulos en el video",
    "zscale": "convertir videos HDR",
    "vidstabdetect": "estabilizar",
    "vidstabtransform": "estabilizar",
    "rubberband": "cambiar la velocidad sin cambiar el tono",
    "png": "usar imágenes PNG (fotos, recortes y máscaras)",
    "libmp3lame": "exportar MP3",
    "libx265": "exportar en H.265",
    "libsvtav1": "exportar en AV1",
    "libvpx-vp9": "exportar WebM",
    "libopus": "exportar con sonido Opus",
    "libvorbis": "exportar OGG",
    "av1": "leer videos AV1",
}
_PISTAS = (re.compile(r"No such filter: '([^']+)'"), re.compile(r"Unknown encoder '([^']+)'"),
           re.compile(r"no decoder found for: ([A-Za-z0-9_]+)"), re.compile(r"codec ([A-Za-z0-9_]+)\) is probably disabled"),
           re.compile(r"doesn't support hardware accelerated (AV1) decoding"))


def _lista(opcion):
    """Los nombres de la segunda columna de `ffmpeg -encoders` o `-filters`; None si no se pudo preguntar."""
    extra = {"creationflags": 0x08000000} if os.name == "nt" else {}
    try:
        r = subprocess.run([herramienta("ffmpeg"), "-hide_banner", opcion], stdin=subprocess.DEVNULL, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=30, **extra)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    nombres = set()
    for renglon in r.stdout.splitlines():
        partes = renglon.split()
        if len(partes) >= 2 and not renglon.startswith((" -", "--")) and "=" not in partes[0]:
            nombres.add(partes[1])
    return frozenset(nombres) if len(nombres) > 20 else None      # una lista casi vacía no es una lista: algo salió mal


def _de(opcion):
    clave = (herramienta("ffmpeg"), opcion)
    with _candado:
        if clave not in _memo:
            _memo[clave] = _lista(opcion)
        return _memo[clave]


def tiene_codificador(nombre):
    """False solo si ffmpeg contestó su lista y ese codificador no está."""
    lista = _de("-encoders")
    return lista is None or nombre in lista


def tiene_filtro(nombre):
    lista = _de("-filters")
    return lista is None or nombre in lista


def que_falta(renglones):
    """Si lo que ffmpeg escribió al fallar dice que le falta una parte, la frase para mostrar; si no, None."""
    for renglon in renglones or ():
        for pista in _PISTAS:
            m = pista.search(renglon)
            if m:
                parte = m.group(1)
                parte = "av1" if parte == "AV1" else parte
                que = QUE_ES.get(parte)
                if que:
                    return "Esta instalación de Moviola todavía no puede %s: a su FFmpeg le falta una parte («%s»)." % (que, parte)
                return "A FFmpeg de esta instalación le falta una parte («%s»)." % parte
    return None
