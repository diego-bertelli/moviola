# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Separar la voz de la música: un efecto de audio que deja la voz, la música o las dos con el volumen que se elija.

El modelo es HT-Demucs (Meta, MIT), pasado a ONNX por StemSplit (MIT), con los pesos guardados a media precisión: 166 MB.
Corre con ONNX Runtime en el procesador. Moviola NO baja el modelo: lo pone el instalador, verificado con SHA-256, en
%LOCALAPPDATA%\\Programs\\Demucs.

El modelo recibe tramos de 7,8 s de audio estéreo a 44,1 kHz y devuelve cuatro partes: batería, bajo, otros y voz. Acá la
«música» es la suma de las tres primeras. Los tramos se solapan un cuarto y se mezclan con un fundido, como hace Demucs.
Antes de entrar, el audio se lleva a media 0 y desvío 1 (lo mismo que hace Demucs), y a la salida se deshace.

Es una PREPARACIÓN de la exportación, como «Limpiar la voz» (motor/limpiar_voz.py): el tramo del clip sale de ffmpeg, se
separa acá y queda en un .wav aparte que el grafo usa en lugar del audio original.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess

import numpy as np

from motor import proxy as _proxy

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MODELO = "htdemucs_fp16weights.onnx"
CARPETA = "Demucs"
ENV = "MOVIOLA_SEPARAR"               # solo para las pruebas: ruta del modelo (o de uno de mentira .py)
FRECUENCIA = 44100
TRAMO = 343980                        # 7,8 s a 44,1 kHz: lo que recibe el modelo
VOZ = 3                               # orden de salida: batería, bajo, otros, voz


class ErrorSeparar(RuntimeError):
    """Algo que impide separar la voz; el mensaje se le muestra a la persona."""


def hay_motor():
    try:
        import onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def buscar():
    """Ruta del modelo instalado, o None."""
    env = os.environ.get(ENV)
    if env is not None:
        return env if os.path.isfile(env) else None
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(raiz, "bin", CARPETA, MODELO)]
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        candidatos.insert(0, os.path.join(local, "Programs", CARPETA, MODELO))
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return None


def falta():
    """Texto para la persona si falta algo para separar la voz, o None."""
    ruta = buscar()
    if ruta and ruta.lower().endswith(".py"):
        return None
    if not hay_motor():
        return ("Falta ONNX Runtime, el motor que separa la voz de la música. Instalá la versión completa de Moviola "
                "(o, si la corrés desde el código: pip install onnxruntime-directml).")
    if not ruta:
        return ("Falta el modelo que separa la voz de la música (Demucs). Volvé a ejecutar el instalador de Moviola y "
                "aceptá «Separar voz y música», o poné %s en %%LOCALAPPDATA%%\\Programs\\%s." % (MODELO, CARPETA))
    return None


class Separador:
    """`partir(mezcla)` recibe un array (2, muestras) a 44,1 kHz y devuelve (voz, musica), del mismo tamaño."""

    def __init__(self, ruta=None, hilos=None):
        ruta = ruta or buscar()
        if not ruta:
            raise ErrorSeparar(falta() or "Falta el modelo para separar la voz.")
        self._falso = None
        if ruta.lower().endswith(".py"):                 # el de mentira de las pruebas
            spec = importlib.util.spec_from_file_location("separar_falso", ruta)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self._falso = mod.partir
            return
        try:
            import onnxruntime as ort
        except Exception:
            raise ErrorSeparar(falta())
        ort.set_default_logger_severity(3)
        opciones = ort.SessionOptions()
        opciones.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        if hilos:
            opciones.intra_op_num_threads = int(hilos)
        try:
            self._s = ort.InferenceSession(ruta, opciones, providers=["CPUExecutionProvider"])
        except Exception as e:
            raise ErrorSeparar("No pude abrir el modelo para separar la voz: %s" % e)

    def partir(self, mezcla, cancelar=None, al_avanzar=None):
        mezcla = np.asarray(mezcla, np.float32)
        if self._falso is not None:
            voz, musica = self._falso(mezcla)
            return np.asarray(voz, np.float32), np.asarray(musica, np.float32)
        total = mezcla.shape[1]
        ref = mezcla.mean(axis=0)
        media, desvio = float(ref.mean()), float(ref.std())
        if desvio < 1e-8:                                 # silencio: no hay nada que separar
            return np.zeros_like(mezcla), np.zeros_like(mezcla)
        x = (mezcla - media) / desvio
        solape = TRAMO // 4
        paso = TRAMO - solape
        n = max(1, (total + paso - 1) // paso)
        ventana = np.ones(TRAMO, np.float32)
        rampa = np.linspace(0.0, 1.0, solape, dtype=np.float32)
        ventana[:solape], ventana[-solape:] = rampa, rampa[::-1]
        voz = np.zeros((2, total), np.float32)
        musica = np.zeros((2, total), np.float32)
        peso = np.zeros(total, np.float32)
        for i in range(n):
            if cancelar is not None and cancelar.is_set():
                raise _proxy.Cancelado()
            a = i * paso
            b = min(a + TRAMO, total)
            trozo = x[:, a:b]
            if trozo.shape[1] < TRAMO:
                trozo = np.pad(trozo, ((0, 0), (0, TRAMO - trozo.shape[1])))
            partes = self._s.run(["stems"], {"mix": trozo[None]})[0][0]      # (4, 2, TRAMO)
            largo = b - a
            w = ventana[:largo].copy()
            if i == 0:
                w[:solape] = 1.0                          # el principio y el final no se funden con nada
            if b == total:
                w[-min(solape, largo):] = np.maximum(w[-min(solape, largo):], 1.0)
            voz[:, a:b] += partes[VOZ, :, :largo] * w
            musica[:, a:b] += partes[:VOZ, :, :largo].sum(axis=0) * w
            peso[a:b] += w
            if al_avanzar:
                al_avanzar((i + 1) / float(n))
        peso = np.maximum(peso, 1e-8)
        voz = voz / peso * desvio
        musica = musica / peso * desvio
        # la media se devuelve repartida, así voz + música vuelve a dar la mezcla
        voz += media / 2.0
        musica += media / 2.0
        return voz, musica


def _correr(cmd, cancelar, entrada=None):
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if entrada is not None else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_SIN_VENTANA)
    try:
        out, err = proc.communicate(entrada)
    except BaseException:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        raise
    if cancelar is not None and cancelar.is_set():
        raise _proxy.Cancelado()
    return proc.returncode, out, err.decode("utf-8", "replace")


def preparar(prep, trabajo, cancelar=None, separador=None, al_avanzar=None):
    """Separa el tramo de `prep` = {"ruta", "ss", "t", "pista", "salida", "voz", "musica"} (volúmenes en %, 100 = igual)
    y deja `salida` (nombre de un .wav) en `trabajo`."""
    sep = separador or Separador()
    # 1. el tramo exacto, estéreo, 44,1 kHz, como números (la muestra 0 es el segundo ss aunque el audio arranque más tarde)
    cod, crudo, err = _correr([_proxy._ffmpeg(), "-v", "error", "-nostdin", "-fflags", "+igndts", "-ss", "%.6f" % prep["ss"],
                               "-t", "%.6f" % prep["t"], "-protocol_whitelist", "file", "-i", prep["ruta"],
                               "-map", "0:a:%d" % int(prep["pista"]), "-vn", "-sn", "-dn", "-af", "aresample=async=1:first_pts=0",
                               "-ac", "2", "-ar", str(FRECUENCIA), "-f", "f32le", "-"], cancelar)
    if cod != 0 or not crudo:
        raise ErrorSeparar("No pude leer el audio para separar la voz. " + err[-200:])
    mezcla = np.frombuffer(crudo, np.float32).reshape(-1, 2).T
    # 2. la red neuronal
    voz, musica = sep.partir(mezcla, cancelar, al_avanzar)
    gv, gm = float(prep.get("voz", 100)) / 100.0, float(prep.get("musica", 0)) / 100.0
    salida = (voz * gv + musica * gm).T.astype(np.float32)
    # 3. a un .wav (de 32 bits con coma: no se recorta aunque se suba el volumen)
    final = os.path.join(trabajo, prep["salida"])
    cod, _, err = _correr([_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-f", "f32le", "-ar", str(FRECUENCIA), "-ac", "2",
                           "-i", "-", "-c:a", "pcm_f32le", final], cancelar, np.ascontiguousarray(salida).tobytes())
    if cod != 0 or not os.path.isfile(final):
        raise ErrorSeparar("No pude guardar el audio separado. " + err[-200:])
    return final
