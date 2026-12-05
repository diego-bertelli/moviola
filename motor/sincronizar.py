# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Sincronizar por el sonido: encontrar dónde cae un audio grabado aparte (grabador, micrófono corbatero, celular)
comparándolo con el audio de la cámara (pista A1).

Método: correlación cruzada con pesos PHAT (GCC-PHAT), que se fija en CUÁNDO pasa cada sonido y no en cuán fuerte
suena: así dos micrófonos distintos, con otro volumen y otro color de sonido, coinciden igual.
  1. Pasada gruesa a 1 kHz sobre todo el audio: dónde cae, con error de unos milisegundos.
  2. Pasada fina a 16 kHz en una ventana chica alrededor de eso: error menor a 1 ms.
La referencia es la línea de tiempo EDITADA de A1 (clip por clip), así que funciona aunque ya se hayan hecho cortes.
Los clips de A1 con otra velocidad o al revés no sirven de referencia y se saltean.

No cambia nada del proyecto: devuelve dónde tiene que empezar el clip; moverlo es Proyecto.colocar_audio.
"""

from __future__ import annotations

import subprocess
from motor import popen as _popen          # atado a Moviola: si se cierra, se cierra

import numpy as np

from motor import exportar as _ex
from motor import proxy as _proxy
from motor import SOLO_ARCHIVOS            # FFmpeg solo abre archivos (nada de direcciones de internet)

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

GRUESA = 1000             # Hz de la pasada gruesa
FINA = 16000              # Hz de la pasada fina
MARGEN_FINO = 0.25        # segundos a cada lado del resultado grueso que mira la pasada fina
TRAMO_FINO = 30.0         # segundos del audio externo que usa la pasada fina (el tramo con más sonido)
EXCLUIR = 0.05            # segundos alrededor del pico que no cuentan como "segundo mejor" (la voz repite su forma)
NITIDEZ_MIN = 2.0         # cuántas veces más alto que el segundo mejor tiene que ser el pico para creerle
SOLAPE_MIN = 2.0          # segundos de audio en común como mínimo


class ErrorSincro(ValueError):
    """Algo que no se puede sincronizar; el mensaje se le muestra a la persona."""


# ------------------------------------------------------------------ audio

def _pcm(ruta, pista, frecuencia, ss=None, t=None, cancelar=None):
    """Audio mono en float32 a `frecuencia` Hz. La muestra 0 es el segundo `ss` de ffmpeg (o el inicio del contenedor):
    si el audio arranca más tarde, se rellena con silencio (aresample first_pts=0) para que el tiempo sea exacto."""
    cmd = [_proxy._ffmpeg(), "-nostdin", "-hide_banner", "-v", "error", *SOLO_ARCHIVOS]
    if ss is not None:
        cmd += ["-ss", "%.6f" % max(0.0, ss)]
    cmd += ["-i", ruta]
    if t is not None:
        cmd += ["-t", "%.6f" % t]
    cmd += ["-map", "0:a:%d" % int(pista), "-vn", "-sn", "-dn",
            "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(int(frecuencia)), "-f", "f32le", "-"]
    proc = _popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_SIN_VENTANA)
    try:
        crudo, err = proc.communicate()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    if cancelar is not None and cancelar.is_set():
        raise _proxy.Cancelado()
    if proc.returncode != 0 and not crudo:
        raise ErrorSincro("No pude leer el audio de %s." % ruta)
    return np.frombuffer(crudo[: len(crudo) - len(crudo) % 4], dtype="<f4").astype(np.float32)


class _Lector:
    """Lee el audio de las fuentes del proyecto en tiempos de FUENTE (lo que dicen desde/hasta de un clip)."""

    def __init__(self, p, cancelar=None):
        self.p = p
        self.cancelar = cancelar
        self._enteros = {}
        self._off = {}

    def _desfase(self, fid):
        if fid not in self._off:
            f = self.p.fuentes[fid]
            self._off[fid] = _ex.desfase_de_fuente(f, _proxy.sondear(f["ruta"]))
        return self._off[fid]

    def tramo(self, fid, pista, a, b, frecuencia):
        """Muestras del segundo a al b de la fuente. A la frecuencia gruesa se lee el archivo entero una sola vez."""
        f = self.p.fuentes[fid]
        off = self._desfase(fid)
        n = max(0, int(round((b - a) * frecuencia)))
        if frecuencia == GRUESA:
            clave = (fid, pista)
            if clave not in self._enteros:
                self._enteros[clave] = _pcm(f["ruta"], pista, GRUESA, cancelar=self.cancelar)
            todo = self._enteros[clave]
            i = int(round((a + off) * frecuencia))
            trozo = todo[max(0, i): max(0, i) + n]
            if i < 0:
                trozo = np.concatenate([np.zeros(min(-i, n), np.float32), trozo])[:n]
        else:
            trozo = _pcm(f["ruta"], pista, frecuencia, ss=a + off, t=b - a, cancelar=self.cancelar)[:n]
        if len(trozo) < n:
            trozo = np.concatenate([trozo, np.zeros(n - len(trozo), np.float32)])
        return trozo


def _referencia(p, lector, t0, t1, frecuencia):
    """El audio de A1 tal como suena en la línea de tiempo, del segundo t0 al t1 (silencio donde no hay nada útil).
    Devuelve (muestras, segundos de A1 que se pudieron usar)."""
    n = max(0, int(round((t1 - t0) * frecuencia)))
    sal = np.zeros(n, np.float32)
    usado = 0.0
    a1 = next((x for x in p.pistas if x["id"] == "A1"), None)
    if a1 is None:
        return sal, 0.0
    for c in a1["clips"]:
        if abs(c.get("velocidad", 1.0) - 1.0) > 1e-9 or c.get("reversa"):
            continue
        ini, fin = max(t0, c["inicio"]), min(t1, p.fin(c))
        if fin - ini <= 1.0 / frecuencia:
            continue
        a = c["desde"] + (ini - c["inicio"])
        trozo = lector.tramo(c["fuente"], c.get("pista_audio") or 0, a, a + (fin - ini), frecuencia)
        i = int(round((ini - t0) * frecuencia))
        m = min(len(trozo), n - i)
        if m > 0:
            sal[i:i + m] += trozo[:m]
            usado += fin - ini
    return sal, usado


# ------------------------------------------------------------ correlacion

def _correlacion(ref, otra):
    """GCC-PHAT. Devuelve (valores, primer_retardo): valores[k] mide cuánto se parece `otra` puesta a partir de la muestra
    (primer_retardo + k) de `ref`. Los retardos van de -(len(otra)-1) a len(ref)-1."""
    n = len(ref) + len(otra)
    nfft = 1 << max(1, (n - 1).bit_length())
    cruz = np.fft.rfft(ref, nfft) * np.conj(np.fft.rfft(otra, nfft))
    cruz /= np.abs(cruz) + 1e-9
    cc = np.fft.irfft(cruz, nfft).astype(np.float32)
    return np.concatenate([cc[nfft - (len(otra) - 1):], cc[:len(ref)]]), -(len(otra) - 1)


def _pico(valores, primero, frecuencia, permitido=None):
    """(retardo en muestras con decimales, nitidez). `permitido` = (desde, hasta) en muestras: solo se busca ahí."""
    v = valores
    base = primero
    if permitido is not None:
        i0 = max(0, int(permitido[0]) - primero)
        i1 = min(len(v), int(permitido[1]) - primero + 1)
        if i1 - i0 < 3:
            raise ErrorSincro("No encontré dónde coinciden los dos audios.")
        v = v[i0:i1]
        base = primero + i0
    k = int(np.argmax(v))
    alto = float(v[k])
    # interpolacion parabolica: el pico real cae entre dos muestras
    fino = float(k)
    if 0 < k < len(v) - 1:
        y0, y1, y2 = float(v[k - 1]), alto, float(v[k + 1])
        den = y0 - 2 * y1 + y2
        if abs(den) > 1e-12:
            fino = k + 0.5 * (y0 - y2) / den
    afuera = int(round(EXCLUIR * frecuencia))
    resto = np.concatenate([v[:max(0, k - afuera)], v[k + afuera + 1:]])
    segundo = float(np.max(resto)) if len(resto) else 0.0
    nitidez = alto / segundo if segundo > 1e-12 else float("inf")
    return base + fino, nitidez


def _tramo_con_mas_sonido(x, frecuencia, largo):
    """Índice donde empieza el tramo de `largo` segundos con más energía."""
    n = int(largo * frecuencia)
    if len(x) <= n:
        return 0
    energia = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
    sumas = energia[n:] - energia[:-n]
    return int(np.argmax(sumas))


# --------------------------------------------------------------- publico

def sincronizar(p, cid, cancelar=None):
    """Dónde tiene que empezar en la línea de tiempo el audio extra `cid` para coincidir con el audio de la cámara (A1).
    Devuelve {"inicio": segundos (puede ser negativo: arrancó antes que la cámara), "nitidez": float, "corrimiento": inicio - actual}.
    Lanza ErrorSincro si no hay con qué comparar o si no se parecen."""
    pista, c = p.clip(cid)
    if pista["tipo"] != "audio" or pista["id"] == "A1":
        raise ErrorSincro("Elegí un audio de una pista extra (A2, A3...): se sincroniza contra el audio de la cámara.")
    if abs(c.get("velocidad", 1.0) - 1.0) > 1e-9 or c.get("reversa"):
        raise ErrorSincro("Ese audio tiene otra velocidad o está al revés: dejalo normal para sincronizarlo.")
    lector = _Lector(p, cancelar)
    pa = c.get("pista_audio") or 0
    dur = p.duracion()

    # 1. pasada gruesa: todo el audio de la camara contra todo el audio externo
    ref, usado = _referencia(p, lector, 0.0, dur, GRUESA)
    if usado < SOLAPE_MIN or not np.any(ref):
        raise ErrorSincro("La pista de audio del video (A1) no tiene sonido para comparar.")
    otra = lector.tramo(c["fuente"], pa, c["desde"], c["hasta"], GRUESA)
    if len(otra) < SOLAPE_MIN * GRUESA or not np.any(otra):
        raise ErrorSincro("Ese audio no tiene sonido para comparar.")
    valores, primero = _correlacion(ref, otra)
    retardo, nitidez = _pico(valores, primero, GRUESA)
    if nitidez < NITIDEZ_MIN:
        raise ErrorSincro("No encontré dónde coinciden los dos audios: parece que no grabaron lo mismo. No moví nada.")
    inicio = retardo / GRUESA                       # donde cae el principio del clip, en la linea de tiempo

    # 2. pasada fina: el tramo con mas sonido del audio externo, contra una ventana chica de la camara
    ini_comun = max(0.0, inicio)
    fin_comun = min(dur, inicio + (c["hasta"] - c["desde"]))
    if fin_comun - ini_comun < SOLAPE_MIN:
        raise ErrorSincro("Los dos audios casi no se superponen: no puedo sincronizarlos con seguridad.")
    comun = otra[int((ini_comun - inicio) * GRUESA): int((fin_comun - inicio) * GRUESA)]
    largo = min(TRAMO_FINO, fin_comun - ini_comun)
    e0 = ini_comun - inicio + _tramo_con_mas_sonido(comun, GRUESA, largo) / GRUESA     # segundos dentro del clip
    otra_f = lector.tramo(c["fuente"], pa, c["desde"] + e0, c["desde"] + e0 + largo, FINA)
    t0 = inicio + e0 - MARGEN_FINO
    ref_f, _ = _referencia(p, lector, t0, t0 + largo + 2 * MARGEN_FINO, FINA)
    if np.any(ref_f) and np.any(otra_f):
        valores, primero = _correlacion(ref_f, otra_f)
        centro = MARGEN_FINO * FINA
        r, _ = _pico(valores, primero, FINA, (centro - 0.02 * FINA, centro + 0.02 * FINA))     # el grueso erra menos de 20 ms
        inicio = t0 + r / FINA - e0
    return {"inicio": round(inicio, 4), "nitidez": round(min(nitidez, 999.0), 2),
            "corrimiento": round(inicio - c["inicio"], 4)}
