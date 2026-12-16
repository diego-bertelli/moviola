# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""«Limpiar la voz (IA)»: sacar el ruido de fondo de una voz con DeepFilterNet (MIT / Apache-2.0).

Moviola NO descarga nada: usa el `deep-filter` que ya esté instalado (lo pone el instalador, verificado con SHA-256,
en %LOCALAPPDATA%\\Programs\\DeepFilterNet). Corre en el procesador, unas 25 veces más rápido que el audio.

Es una PREPARACIÓN de la exportación, como «estabilizar»: antes de exportar, el tramo de audio de cada clip con este
efecto se limpia en un .wav aparte (en la carpeta de trabajo) y el grafo usa ese .wav en vez del original. El tramo es
EXACTAMENTE el mismo que la entrada normal del clip (mismo -ss y -t), así que el resto de la cadena no cambia.

«Cuánto ruido sacar» (dB) es el límite de atenuación: se mezcla la voz limpia con un poquito del original
(original × 10^(-dB/20)). Con 100 dB no queda nada del ruido; con 12 dB el fondo baja pero se oye, más natural.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from motor import como_conseguir as _como_conseguir, ONNX_PIP as _ONNX_PIP
from motor import carpeta_programas as _carpeta_programas, EXE as _EXE      # dónde y cómo se llaman los programas en este sistema
from motor import popen as _popen
from motor import herramienta_fijada as _herramienta_fijada
from motor import vigilar_cancelacion as _vigilar          # atado a Moviola: si se cierra, se cierra
import sys

from motor import proxy as _proxy
from motor import SOLO_ARCHIVOS            # FFmpeg solo abre archivos (nada de direcciones de internet)
from motor import gancho_de_prueba as _gancho      # las variables de las pruebas no valen en una copia repartida

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FRECUENCIA = 48000                      # DeepFilterNet trabaja a 48 kHz


class ErrorVoz(RuntimeError):
    """Algo que impide limpiar la voz; el mensaje se le muestra a la persona."""


def buscar():
    """Ruta del deep-filter instalado, o None. Se busca en el PATH (nunca en la carpeta actual) y donde lo pone el instalador.
    MOVIOLA_DEEPFILTER (solo para las pruebas) manda sobre todo lo demás."""
    env = _gancho("MOVIOLA_DEEPFILTER")
    if env is not None:
        return env if os.path.isfile(env) else None
    fijo = _herramienta_fijada("deep-filter")      # Android: viaja dentro de la app (libdeep-filter.so, android/ia/)
    if fijo:
        return fijo
    for nombre in ("deep-filter", "deep_filter"):
        ruta = shutil.which(nombre)
        if ruta and os.path.isabs(ruta):
            return ruta
    local = _carpeta_programas()
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(raiz, "bin", "deep-filter" + _EXE)]
    if local:
        candidatos.insert(0, os.path.join(local, "DeepFilterNet", "deep-filter" + _EXE))
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return None


def falta():
    """Texto para la persona si no está instalado, o None."""
    if buscar():
        return None
    return ("Falta DeepFilterNet, el programa que limpia la voz. "
            + _como_conseguir("Limpiar la voz (IA)", "deep-filter" + _EXE, "DeepFilterNet"))


def _correr(cmd, cancelar, cwd=None):
    proc = _popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", creationflags=_SIN_VENTANA, cwd=cwd)
    lineas = []
    apagar = _vigilar(proc, cancelar)          # deep-filter y FFmpeg con -v error no escriben nada: cancelar no espera una linea
    try:
        for linea in proc.stdout:
            if cancelar is not None and cancelar.is_set():
                proc.kill()
                raise _proxy.Cancelado()
            if linea.strip():
                lineas.append(linea.strip())
        proc.wait()
        if cancelar is not None and cancelar.is_set():
            raise _proxy.Cancelado()
    except BaseException:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        raise
    finally:
        apagar()
    return proc.returncode, lineas[-5:]


def preparar(prep, trabajo, cancelar=None):
    """Limpia el tramo de `prep` = {"ruta", "ss", "t", "pista", "salida", "cuanto"} y deja `salida` (nombre) en `trabajo`."""
    exe = buscar()
    if not exe:
        raise ErrorVoz(falta())
    base = os.path.splitext(prep["salida"])[0]
    crudo = os.path.join(trabajo, base + "-original.wav")
    carpeta = os.path.join(trabajo, base + "-limpia")
    final = os.path.join(trabajo, prep["salida"])
    os.makedirs(carpeta, exist_ok=True)
    # 1. el tramo exacto, mono, 48 kHz (la muestra 0 es el segundo ss aunque el audio arranque mas tarde)
    cod, err = _correr([_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-fflags", "+igndts", "-ss", "%.6f" % prep["ss"], "-t", "%.6f" % prep["t"],
                        *SOLO_ARCHIVOS, "-i", prep["ruta"], "-map", "0:a:%d" % int(prep["pista"]), "-vn", "-sn", "-dn",
                        "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(FRECUENCIA), "-c:a", "pcm_s16le", crudo], cancelar)
    if cod != 0 or not os.path.isfile(crudo):
        raise ErrorVoz("No pude leer el audio para limpiar la voz.")
    # 2. la red neuronal (-D: compensa su propio retraso, asi la voz limpia cae en el mismo lugar)
    programa = [sys.executable, exe] if exe.lower().endswith(".py") else [exe]          # .py: el de mentira de las pruebas
    cod, err = _correr(programa + ["-D", "-o", carpeta, crudo], cancelar, cwd=trabajo)
    limpio = os.path.join(carpeta, os.path.basename(crudo))
    if cod != 0 or not os.path.isfile(limpio):
        raise ErrorVoz("DeepFilterNet no pudo limpiar la voz. " + (err[-1] if err else ""))
    # 3. el limite de atenuacion: voz limpia + un poquito del original
    cuanto = float(prep.get("cuanto", 100.0))
    if cuanto >= 99.5:
        os.replace(limpio, final)
    else:
        g = 10.0 ** (-cuanto / 20.0)
        cod, err = _correr([_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-i", limpio, "-i", crudo, "-filter_complex",
                            "[0:a][1:a]amix=inputs=2:weights='1 %.6f':normalize=0:duration=first[o]" % g, "-map", "[o]",
                            "-c:a", "pcm_s16le", final], cancelar)
        if cod != 0 or not os.path.isfile(final):
            raise ErrorVoz("No pude mezclar la voz limpia.")
    for r in (crudo, limpio):
        _proxy._borrar(r)
    shutil.rmtree(carpeta, ignore_errors=True)
