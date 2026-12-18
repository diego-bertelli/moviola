# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Datos del espectro de audio para dibujar abajo de la timeline.

Un solo proceso ffmpeg por llamada: escupe PCM crudo por stdout y el
agrupado en tramos lo hace Python (arrancar ffmpeg cuesta 70 ms).
"""

from __future__ import annotations

import array
import os
import re
import subprocess
import sys
from motor import SOLO_ARCHIVOS, herramienta            # FFmpeg solo abre archivos; los programas, con ruta completa

FRECUENCIA = 8000  # Hz mono: alcanza para dibujar picos y deja el PCM chico
ESCALA = 32768.0  # s16 con signo -> -1,0..1,0

# En Windows evita que cada subproceso abra una consola negra.
_BANDERAS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def picos(ruta: str, n: int = 2000) -> dict:
    """Devuelve {"picos": [[min, max], ...], "sin_audio": bool}.

    `n` es la cantidad de tramos pedidos. Si el audio tiene menos muestras
    que `n`, devuelve un tramo por muestra en vez de fallar.
    Si el archivo no tiene pista de audio: {"picos": [], "sin_audio": True}.
    """
    if n <= 0:
        raise ValueError("n tiene que ser mayor que cero")
    if not os.path.isfile(ruta):
        raise FileNotFoundError(ruta)

    orden = [
        herramienta("ffmpeg"), "-nostdin", "-hide_banner", "-v", "error",
        *SOLO_ARCHIVOS, "-i", ruta,
        "-vn", "-sn", "-dn",
        "-ac", "1", "-ar", str(FRECUENCIA),
        "-f", "s16le", "-",
    ]
    proceso = subprocess.run(
        orden,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=_BANDERAS,
    )
    crudo = proceso.stdout

    if not crudo:
        # Un video mudo hace fallar la salida s16le (no hay stream que mapear).
        # Recién acá gastamos un ffprobe para distinguir "mudo" de "roto".
        if _sin_pista_audio(ruta):
            return {"picos": [], "sin_audio": True}
        detalle = proceso.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError("ffmpeg no devolvió audio de %s: %s" % (ruta, detalle[-400:]))

    muestras = array.array("h")  # s16 nativo: 2 bytes con signo
    muestras.frombytes(crudo[: len(crudo) - len(crudo) % 2])
    if sys.byteorder == "big":
        muestras.byteswap()  # el PCM de ffmpeg viene little-endian

    return {"picos": _agrupar(muestras, n), "sin_audio": False}


def _agrupar(muestras, n):
    """[[min, max], …] de `n` tramos iguales (o uno por muestra si hay menos muestras que tramos)."""
    total = len(muestras)
    tramos = min(n, total)
    salida = []
    for i in range(tramos):
        # Bordes con enteros: reparte el resto sin acumular error de redondeo.
        ini = total * i // tramos
        fin = total * (i + 1) // tramos
        trozo = muestras[ini:fin]
        salida.append([min(trozo) / ESCALA, max(trozo) / ESCALA])
    return salida


# Para el zoom: la frecuencia sube cuanto más se acerca (a 8 kHz, un tramo de un segundo tiene 8000 muestras, no alcanza para ver
# la forma de la onda), y baja, con un piso, cuando se mira mucho (decodificar horas a 48 kHz no vale la pena para 2000 columnas).
FRECUENCIA_MIN = 2000
FRECUENCIA_MAX = 48000
MUESTRAS_POR_COLUMNA = 8
MAX_COLUMNAS = 20000
MAX_TRAMO_S = 6 * 3600


def frecuencia_para(segundos: float, columnas: int) -> int:
    """La frecuencia con la que se decodifica un tramo de `segundos` para dibujarlo en `columnas` columnas."""
    quiero = columnas * MUESTRAS_POR_COLUMNA / max(segundos, 1e-6)
    return int(min(FRECUENCIA_MAX, max(FRECUENCIA_MIN, quiero)))


def _juntar(a, b):
    """Los picos de dos canales como si fueran uno: el mínimo de los mínimos y el máximo de los máximos, columna a columna."""
    return [[min(x[0], y[0]), max(x[1], y[1])] for x, y in zip(a, b)]


def picos_rango(ruta: str, desde: float, hasta: float, n: int, canales: int = 1) -> dict:
    """Los picos de un tramo del audio: {"picos": [[min, max], …], "desde", "hasta", "frecuencia"}.

    Con `canales=2` decodifica en estéreo y además devuelve "canales": [izquierdo, derecho] (cada uno con sus columnas); "picos"
    sigue siendo la mezcla de los dos (el máximo de ambos), para quien dibuje una sola onda. Un audio mono repite el mismo canal.

    Es el zoom real: `picos()` reparte todo el archivo en 2000 tramos (en un audio de una hora, 1,8 s por columna), y esto reparte
    solo [desde, hasta] segundos en `n` columnas, decodificando ese tramo con la frecuencia que haga falta. Lo que cae fuera del
    archivo se recorta; si no queda nada, "picos" va vacío.
    """
    for v in (desde, hasta):
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or v in (float("inf"), float("-inf")):
            raise ValueError("el tramo tiene que ser dos números")
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= MAX_COLUMNAS:
        raise ValueError("las columnas van de 1 a %d" % MAX_COLUMNAS)
    if canales not in (1, 2) or isinstance(canales, bool):
        raise ValueError("los canales son 1 o 2")
    desde = max(0.0, float(desde))
    hasta = float(hasta)
    if hasta <= desde:
        raise ValueError("el tramo termina antes de empezar")
    if hasta - desde > MAX_TRAMO_S:
        raise ValueError("el tramo es demasiado largo")
    if not os.path.isfile(ruta):
        raise FileNotFoundError(ruta)

    frec = frecuencia_para(hasta - desde, n)
    orden = [
        herramienta("ffmpeg"), "-nostdin", "-hide_banner", "-v", "error",
        *SOLO_ARCHIVOS, "-ss", "%.6f" % desde, "-t", "%.6f" % (hasta - desde), "-i", ruta,
        "-vn", "-sn", "-dn",
        "-ac", str(canales), "-ar", str(frec),
        "-f", "s16le", "-",
    ]
    proceso = subprocess.run(orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=_BANDERAS)
    crudo = proceso.stdout
    resultado = {"picos": [], "desde": desde, "hasta": hasta, "frecuencia": frec}
    if not crudo:
        if proceso.returncode != 0:
            raise RuntimeError("ffmpeg no devolvió audio de %s: %s" % (ruta, proceso.stderr.decode("utf-8", "replace").strip()[-400:]))
        return resultado                                    # el tramo cae pasado el final del archivo
    paso = 2 * canales                                      # bytes por cuadro (una muestra s16 por canal)
    muestras = array.array("h")
    muestras.frombytes(crudo[: len(crudo) - len(crudo) % paso])
    if sys.byteorder == "big":
        muestras.byteswap()
    # si el archivo termina antes de `hasta`, las columnas son solo del trozo que existe
    util = (len(muestras) // canales) / float(frec)
    resultado["hasta"] = min(hasta, desde + util)
    columnas = max(1, min(n, round(n * util / (hasta - desde))))
    if canales == 1:
        resultado["picos"] = _agrupar(muestras, columnas)
    else:
        izq, der = _agrupar(muestras[0::2], columnas), _agrupar(muestras[1::2], columnas)
        resultado["canales"] = [izq, der]
        resultado["picos"] = _juntar(izq, der)
    return resultado


def pico_de_tramo(ruta: str, desde: float, hasta: float) -> float | None:
    """El pico (el valor más alto de una muestra, en dB; 0 es el máximo posible) de [desde, hasta] segundos del audio, medido con
    la frecuencia original del archivo (picos_rango baja la frecuencia y podría subestimarlo). None si el tramo no tiene audio.
    Es lo que hace falta para normalizar: cuánto se puede subir sin que se corte."""
    if not isinstance(desde, (int, float)) or not isinstance(hasta, (int, float)) or hasta <= desde or desde < 0 or hasta - desde > MAX_TRAMO_S:
        raise ValueError("el tramo no es válido")
    if not os.path.isfile(ruta):
        raise FileNotFoundError(ruta)
    orden = [
        herramienta("ffmpeg"), "-nostdin", "-hide_banner", "-v", "info",
        *SOLO_ARCHIVOS, "-ss", "%.6f" % desde, "-t", "%.6f" % (hasta - desde), "-i", ruta,
        "-vn", "-sn", "-dn", "-af", "volumedetect", "-f", "null", "-",
    ]
    proceso = subprocess.run(orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_BANDERAS)
    texto = proceso.stderr.decode("utf-8", "replace")
    m = re.search(r"max_volume:\s*(-?[0-9.]+|-inf)\s*dB", texto)
    if not m:
        return None
    return float("-inf") if m.group(1) == "-inf" else float(m.group(1))


def _sin_pista_audio(ruta: str) -> bool:
    orden = [
        herramienta("ffprobe"), "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_type", "-of", "csv=p=0", ruta,
    ]
    proceso = subprocess.run(
        orden,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=_BANDERAS,
    )
    return proceso.returncode == 0 and not proceso.stdout.strip()
