# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Detector de caras de mentira, para las pruebas: la «cara» es cualquier mancha amarilla pura (rojo y verde altos, azul bajo).
Se usa poniendo su ruta en MOVIOLA_CARAS. FALSO_CARAS_FALLA="10,11,12" hace que no vea nada en esas llamadas (contando
desde 0), para probar que una cara perdida un instante sigue tapada."""

import os

import numpy as np

_llamadas = [0]


def amarillo(rgb):
    r, g, b = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
    return (r > 200) & (g > 200) & (b < 90)


def detectar(rgb):
    n = _llamadas[0]
    _llamadas[0] += 1
    falla = {int(x) for x in os.environ.get("FALSO_CARAS_FALLA", "").split(",") if x.strip()}
    if n in falla:
        return []
    m = amarillo(rgb)
    cols = np.nonzero(m.any(0))[0]
    if cols.size == 0:
        return []
    # cada tramo de columnas seguidas es una cara
    cortes = np.nonzero(np.diff(cols) > 1)[0]
    caras = []
    for tramo in np.split(cols, cortes + 1):
        filas = np.nonzero(m[:, tramo[0]:tramo[-1] + 1].any(1))[0]
        caras.append([float(tramo[0]), float(filas[0]), float(tramo[-1] + 1), float(filas[-1] + 1), 0.9])
    return caras
