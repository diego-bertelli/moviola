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
from motor import como_conseguir as _como_conseguir, ONNX_PIP as _ONNX_PIP
from motor import carpeta_programas as _carpeta_programas, EXE as _EXE      # dónde y cómo se llaman los programas en este sistema
from motor import popen as _popen          # atado a Moviola: si se cierra, se cierra
from motor import vigilar_cancelacion as _vigilar

import numpy as np

from motor import proxy as _proxy
from motor import SOLO_ARCHIVOS            # FFmpeg solo abre archivos (nada de direcciones de internet)
from motor import gancho_de_prueba as _gancho      # las variables de las pruebas no valen en una copia repartida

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
    from motor import onnx as _onnx         # en el teléfono, ONNX Runtime de Java (motor/onnx.py)
    return _onnx.disponible()


def buscar():
    """Ruta del modelo instalado, o None."""
    env = _gancho(ENV)
    if env is not None:
        return env if os.path.isfile(env) else None
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(raiz, "bin", CARPETA, MODELO)]
    local = _carpeta_programas()
    if local:
        candidatos.insert(0, os.path.join(local, CARPETA, MODELO))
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
                "(o, si la corrés desde el código: pip install " + _ONNX_PIP + ").")
    if not ruta:
        return ("Falta el modelo que separa la voz de la música (Demucs). "
                + _como_conseguir("Separar voz y música", MODELO, CARPETA))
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
            from motor import onnx as _onnx
            ort = _onnx.cargar()
            if ort is None:
                raise ImportError("onnxruntime")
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
        """Voz y música de toda la mezcla (2, n), en memoria. Para un clip largo se usa `por_tramos`, que no junta todo."""
        mezcla = np.asarray(mezcla, np.float32)
        if self._falso is not None:
            voz, musica = self._falso(mezcla)
            return np.asarray(voz, np.float32), np.asarray(musica, np.float32)
        voz = np.zeros(mezcla.shape, np.float32)
        musica = np.zeros(mezcla.shape, np.float32)
        for a, v, m in self.por_tramos(mezcla, cancelar, al_avanzar):
            voz[:, a:a + v.shape[1]] = v
            musica[:, a:a + m.shape[1]] = m
        return voz, musica

    def por_tramos(self, mezcla, cancelar=None, al_avanzar=None):
        """Separa de a tramos del modelo y va entregando (desde, voz, musica) de lo que ya no cambia: en memoria hay solo un
        tramo, no el clip entero. `mezcla` puede ser un np.memmap de un archivo en disco."""
        total = mezcla.shape[1]
        if total == 0:
            return
        media, desvio = _media_y_desvio(mezcla)
        if self._falso is not None:
            v, m = self._falso(np.asarray(mezcla, np.float32))
            yield 0, np.asarray(v, np.float32), np.asarray(m, np.float32)
            return
        if desvio < 1e-8:                                 # silencio: no hay nada que separar
            for a in range(0, total, TRAMO):
                b = min(a + TRAMO, total)
                yield a, np.zeros((2, b - a), np.float32), np.zeros((2, b - a), np.float32)
            return
        solape = TRAMO // 4
        paso = TRAMO - solape
        n = max(1, (total + paso - 1) // paso)
        ventana = np.ones(TRAMO, np.float32)
        rampa = np.linspace(0.0, 1.0, solape, dtype=np.float32)
        ventana[:solape], ventana[-solape:] = rampa, rampa[::-1]
        # acumuladores de TRAMO muestras que arrancan en `base`: lo anterior a base ya se entrego
        voz = np.zeros((2, TRAMO), np.float32)
        musica = np.zeros((2, TRAMO), np.float32)
        peso = np.zeros(TRAMO, np.float32)
        base = 0

        def entregar(hasta):
            k = hasta - base
            pz = np.maximum(peso[:k], 1e-8)
            # la media se devuelve repartida, así voz + música vuelve a dar la mezcla
            return (voz[:, :k] / pz * desvio + media / 2.0, musica[:, :k] / pz * desvio + media / 2.0)

        for i in range(n):
            if cancelar is not None and cancelar.is_set():
                raise _proxy.Cancelado()
            a = i * paso
            b = min(a + TRAMO, total)
            trozo = (np.asarray(mezcla[:, a:b], np.float32) - media) / desvio
            if trozo.shape[1] < TRAMO:
                trozo = np.pad(trozo, ((0, 0), (0, TRAMO - trozo.shape[1])))
            partes = self._s.run(["stems"], {"mix": trozo[None]})[0][0]      # (4, 2, TRAMO)
            largo = b - a
            w = ventana[:largo].copy()
            if i == 0:
                w[:solape] = 1.0                          # el principio y el final no se funden con nada
            if b == total:
                w[-min(solape, largo):] = np.maximum(w[-min(solape, largo):], 1.0)
            d = a - base                                  # 0 en el primero; despues, siempre 0 porque base sigue a `a`
            voz[:, d:d + largo] += partes[VOZ, :, :largo] * w
            musica[:, d:d + largo] += partes[:VOZ, :, :largo].sum(axis=0) * w
            peso[d:d + largo] += w
            listo = total if i == n - 1 else a + paso     # lo que el tramo siguiente ya no toca
            v, m = entregar(listo)
            yield base, v, m
            k = listo - base
            for arr in (voz, musica):                     # se corre todo hacia el principio
                arr[:, :TRAMO - k] = arr[:, k:]
                arr[:, TRAMO - k:] = 0.0
            peso[:TRAMO - k] = peso[k:]
            peso[TRAMO - k:] = 0.0
            base = listo
            if al_avanzar:
                al_avanzar((i + 1) / float(n))


def _media_y_desvio(mezcla, bloque=FRECUENCIA * 60):
    """Media y desvío del promedio de los dos canales, recorriendo de a un minuto (la mezcla puede estar en disco)."""
    total = mezcla.shape[1]
    suma = suma2 = 0.0
    for a in range(0, total, bloque):
        ref = np.asarray(mezcla[:, a:a + bloque], np.float64).mean(axis=0)
        suma += float(ref.sum())
        suma2 += float((ref * ref).sum())
    media = suma / total
    return media, max(0.0, suma2 / total - media * media) ** 0.5


def _correr(cmd, cancelar, entrada=None):
    proc = _popen(cmd, stdin=subprocess.PIPE if entrada is not None else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_SIN_VENTANA)
    apagar = _vigilar(proc, cancelar)
    try:
        out, err = proc.communicate(entrada)
    except BaseException:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        raise
    finally:
        apagar()
    if cancelar is not None and cancelar.is_set():
        raise _proxy.Cancelado()
    return proc.returncode, out, err.decode("utf-8", "replace")


def preparar(prep, trabajo, cancelar=None, separador=None, al_avanzar=None):
    """Separa el tramo de `prep` = {"ruta", "ss", "t", "pista", "salida", "voz", "musica"} (volúmenes en %, 100 = igual)
    y deja `salida` (nombre de un .wav) en `trabajo`."""
    sep = separador or Separador()
    # 1. el tramo exacto, estéreo, 44,1 kHz, como números, a un archivo (unos 21 MB por minuto: en disco, no en memoria)
    crudo = os.path.join(trabajo, prep["salida"] + ".mezcla.f32")
    separado = os.path.join(trabajo, prep["salida"] + ".separado.f32")
    try:
        cod, _, err = _correr([_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-fflags", "+igndts", "-ss", "%.6f" % prep["ss"],
                               "-t", "%.6f" % prep["t"], *SOLO_ARCHIVOS, "-i", prep["ruta"],
                               "-map", "0:a:%d" % int(prep["pista"]), "-vn", "-sn", "-dn", "-af", "aresample=async=1:first_pts=0",
                               "-ac", "2", "-ar", str(FRECUENCIA), "-f", "f32le", crudo], cancelar)
        if cod != 0 or not os.path.isfile(crudo) or os.path.getsize(crudo) < 8:
            raise ErrorSeparar("No pude leer el audio para separar la voz. " + err[-200:])
        mezcla = np.memmap(crudo, np.float32, "r", shape=(os.path.getsize(crudo) // 8, 2)).T
        # 2. la red neuronal, de a tramos, y el resultado al disco a medida que sale
        gv, gm = float(prep.get("voz", 100)) / 100.0, float(prep.get("musica", 0)) / 100.0
        with open(separado, "wb") as f:
            for _, voz, musica in sep.por_tramos(mezcla, cancelar, al_avanzar):
                f.write(np.ascontiguousarray((voz * gv + musica * gm).T, np.float32).tobytes())
        del mezcla
        # 3. a un .wav (de 32 bits con coma: no se recorta aunque se suba el volumen)
        final = os.path.join(trabajo, prep["salida"])
        cod, _, err = _correr([_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-f", "f32le", "-ar", str(FRECUENCIA), "-ac", "2",
                               *SOLO_ARCHIVOS, "-i", separado, "-c:a", "pcm_f32le", final], cancelar)
        if cod != 0 or not os.path.isfile(final):
            raise ErrorSeparar("No pude guardar el audio separado. " + err[-200:])
    finally:
        for x in (crudo, separado):
            try:
                os.remove(x)
            except OSError:
                pass
    return final
