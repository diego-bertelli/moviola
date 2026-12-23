# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Música de mentira con el pulso conocido, para probar la búsqueda de ritmo (prueba_ritmo, prueba_ritmo_app). Solo numpy.

Cada tema se arma golpe por golpe (bombo, tambor, platillo, bajo, notas), así que se sabe en qué segundo cae cada pulso y se puede
medir cuánto acierta el detector. No reemplaza a la música de verdad: sirve para que un cambio en el motor no lo rompa sin que se
note, no para decir qué tan bien anda con un tema cualquiera.
"""
import wave

import numpy as np

SR = 22050


def _forma(n, ataque, caida):
    """La forma de un golpe: sube en `ataque` segundos y se apaga con `caida`."""
    t = np.arange(n) / SR
    return np.minimum(t / max(ataque, 1e-4), 1.0) * np.exp(-t / caida)


def bombo():
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    frecuencia = 50 + 90 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(frecuencia) / SR) * _forma(n, 0.002, 0.08) * 0.9


def tambor(azar):
    n = int(0.2 * SR)
    t = np.arange(n) / SR
    ruido = np.convolve(azar.standard_normal(n), [1, -0.6], mode="same")
    return (0.6 * ruido * _forma(n, 0.001, 0.05) + 0.4 * np.sin(2 * np.pi * 190 * t) * _forma(n, 0.001, 0.04)) * 0.6


def platillo(azar, largo=0.05):
    n = int(largo * 3 * SR)
    ruido = np.diff(azar.standard_normal(n + 2), n=2)
    return ruido * _forma(n, 0.001, largo / 2) * 0.12


def nota(frecuencia, dur, tipo="bajo"):
    n = int(dur * SR)
    t = np.arange(n) / SR
    if tipo == "bajo":
        onda = np.sin(2 * np.pi * frecuencia * t) + 0.4 * np.sin(4 * np.pi * frecuencia * t)
        return onda * _forma(n, 0.01, dur * 0.6) * 0.35
    onda = sum(np.sin(2 * np.pi * frecuencia * k * t) / k for k in (1, 2, 3, 4))
    if tipo == "colchon":
        return onda * _forma(n, 0.04, dur * 1.5) * 0.12
    return onda * _forma(n, 0.004, dur * 0.35) * 0.12


def poner(mezcla, sonido, t):
    """Suma `sonido` a la mezcla a partir del segundo t."""
    i = int(round(t * SR))
    if i < 0 or i >= len(mezcla):
        return
    j = min(len(mezcla), i + len(sonido))
    mezcla[i:j] += sonido[: j - i]


ESCALA = [110.0, 123.47, 130.81, 146.83, 164.81, 174.61, 196.0]
ESTILOS = ("rock", "bailable", "sincopado", "vals", "sin_bateria")


def tema(bpm, segundos, estilo="rock", semilla=1, silencio=0.0, deriva=0.0, compas=4, vaiven=0.0, nivel=1.0, humano=0.0):
    """(muestras float32 a SR, [segundo de cada pulso]).
    silencio: segundos sin nada antes de empezar. deriva: cuánto cambia el tempo de punta a punta (0.2 = termina un 20 % más
    rápido). vaiven: cuánto se atrasa la corchea del medio («swing», de 0 a 0.33). nivel: volumen (1 = fuerte). humano: cuánto
    se corre cada golpe al azar, en segundos."""
    azar = np.random.default_rng(semilla)
    mezcla = np.zeros(int((segundos + silencio + 1) * SR))
    pulsos, t = [], silencio
    while t < silencio + segundos:
        pulsos.append(t)
        t += 60.0 / (bpm * (1 + deriva * (t - silencio) / segundos))

    def corrido():
        return azar.normal(0, humano) if humano else 0.0

    for k, tp in enumerate(pulsos):
        paso = (pulsos[k + 1] - tp) if k + 1 < len(pulsos) else 60.0 / bpm
        en = k % compas
        medio = tp + paso * (0.5 + vaiven)
        if estilo == "rock":
            if en in (0, 2):
                poner(mezcla, bombo(), tp + corrido())
            if en in (1, 3):
                poner(mezcla, tambor(azar), tp + corrido())
            poner(mezcla, platillo(azar), tp + corrido())
            poner(mezcla, platillo(azar) * 0.6, medio + corrido())
            if en == 0 or azar.random() < 0.3:
                poner(mezcla, nota(ESCALA[azar.integers(0, 4)] / 2, paso * 1.5), tp)
        elif estilo == "bailable":
            poner(mezcla, bombo(), tp + corrido())
            if en in (1, 3):
                poner(mezcla, tambor(azar) * 0.7, tp + corrido())
            poner(mezcla, platillo(azar, 0.08), medio + corrido())
            poner(mezcla, nota(ESCALA[(k // compas) % 4] / 2, paso * 0.4), medio)
        elif estilo == "sincopado":
            if en == 0:
                poner(mezcla, bombo(), tp + corrido())
            if en == 1:
                poner(mezcla, bombo(), medio + corrido())
            if en == 3:
                poner(mezcla, bombo() * 0.8, tp + corrido())
            if en in (1, 3):
                poner(mezcla, tambor(azar), tp + corrido())
            for q in range(4):
                poner(mezcla, platillo(azar) * (1.0 if q % 2 == 0 else 0.5), tp + paso * q / 4 + corrido())
            if azar.random() < 0.5:
                poner(mezcla, nota(ESCALA[azar.integers(0, 7)], paso * 0.6, "punteo"), tp + paso * azar.choice([0, 0.5, 0.75]))
        elif estilo == "vals":
            if en == 0:
                poner(mezcla, bombo(), tp + corrido())
                poner(mezcla, nota(ESCALA[(k // compas) % 5] / 2, paso * 2), tp)
            else:
                poner(mezcla, nota(ESCALA[2 + en], paso * 0.6, "punteo"), tp + corrido())
                poner(mezcla, platillo(azar) * 0.7, tp + corrido())
        elif estilo == "sin_bateria":
            poner(mezcla, nota(ESCALA[(k * 2) % 7], paso * 0.9, "punteo"), tp + corrido())
            poner(mezcla, nota(ESCALA[(k * 2 + 3) % 7] * 2, paso * 0.4, "punteo") * 0.6, medio + corrido())
            if en == 0:
                poner(mezcla, nota(ESCALA[(k // compas) % 4], paso * compas, "colchon"), tp)
        else:
            raise ValueError("estilo desconocido: %r" % estilo)
    mezcla += azar.standard_normal(len(mezcla)) * 0.002
    mezcla *= nivel * 0.5 / max(1e-9, float(np.max(np.abs(mezcla))))
    return mezcla.astype(np.float32), [round(p, 4) for p in pulsos]


def habla(segundos, semilla=1):
    """Ruido con forma de habla: sílabas de largo desparejo y pausas, sin pulso. (No es una voz: sirve para ver que algo sin
    ritmo no reciba marcas.)"""
    azar = np.random.default_rng(semilla)
    mezcla = np.zeros(int(segundos * SR))
    t = 0.3
    while t < segundos - 0.5:
        if azar.random() < 0.12:
            t += azar.uniform(0.3, 1.2)
            continue
        dur = azar.uniform(0.08, 0.28)
        n = int(dur * SR)
        tt = np.arange(n) / SR
        tono = azar.uniform(110, 220)
        voz = sum(np.sin(2 * np.pi * tono * k * tt) / k for k in range(1, 12)) * np.hanning(n) * azar.uniform(0.3, 1.0)
        if azar.random() < 0.3:
            voz = voz + azar.standard_normal(n) * np.hanning(n) * 0.3
        poner(mezcla, voz, t)
        t += dur * azar.uniform(0.8, 1.3)
    mezcla *= 0.4 / max(1e-9, float(np.max(np.abs(mezcla))))
    return mezcla.astype(np.float32)


def a_11k(muestras):
    """De SR a la mitad, en int16: lo que le llega al motor de ritmo desde FFmpeg, sin FFmpeg (un pasabajos corto y una de cada dos)."""
    filtro = np.sinc(np.arange(-24, 25) / 2.0) * np.hamming(49)
    filtro /= filtro.sum()
    return (np.clip(np.convolve(muestras, filtro, mode="same")[::2], -1, 1) * 32767).astype("<i2")


def escribir_wav(ruta, muestras, sr=SR):
    """Las muestras (float, de -1 a 1) como un WAV mono de 16 bits."""
    datos = (np.clip(muestras, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(datos.tobytes())
    return ruta


def comparar(hallados, verdad, tolerancia=0.05):
    """(acierto de 0 a 1, corrimiento medio en segundos) de las marcas halladas contra las de verdad. El acierto es la medida F:
    cuántas halladas caen a menos de `tolerancia` de una de verdad, y cuántas de verdad tienen una hallada cerca."""
    hallados, verdad = np.asarray(hallados, float), np.asarray(verdad, float)
    if not len(hallados) or not len(verdad):
        return 0.0, 0.0
    d = hallados[:, None] - verdad[None, :]
    cerca = np.abs(d).min(axis=1) <= tolerancia
    cubiertas = np.abs(d).min(axis=0) <= tolerancia
    p, r = cerca.mean(), cubiertas.mean()
    f = 0.0 if p + r == 0 else 2 * p * r / (p + r)
    corrimiento = float(np.mean(d[np.arange(len(hallados)), np.abs(d).argmin(axis=1)][cerca])) if cerca.any() else 0.0
    return float(f), corrimiento


def niveles(verdad):
    """El mismo pulso en los niveles en que un detector lo puede marcar: igual, al doble, a la mitad (las dos mitades) y a contratiempo."""
    v = np.asarray(verdad, float)
    return {"igual": v, "doble": np.sort(np.concatenate([v, (v[:-1] + v[1:]) / 2])), "mitad": v[::2], "mitad2": v[1::2],
            "contra": (v[:-1] + v[1:]) / 2}


def mejor_nivel(hallados, verdad):
    """(nivel, acierto, corrimiento) del nivel que mejor explica las marcas halladas."""
    todos = {k: comparar(hallados, v) for k, v in niveles(verdad).items()}
    nivel = max(todos, key=lambda k: todos[k][0])
    return (nivel,) + todos[nivel]
