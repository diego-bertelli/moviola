# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un recortador de fondo DE MENTIRA, para las pruebas: la «persona» es cualquier mancha amarilla pura (rojo y verde altos,
azul bajo); todo lo demás es fondo. Se usa poniendo su ruta en MOVIOLA_FONDO. Cuenta las llamadas en FALSO_FONDO_REGISTRO,
si está (una línea por cuadro)."""

import os

import numpy as np


def alfa(rgb):
    reg = os.environ.get("FALSO_FONDO_REGISTRO")
    if reg:
        with open(reg, "a", encoding="utf-8") as f:
            f.write("%dx%d\n" % (rgb.shape[1], rgb.shape[0]))
    r, g, b = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
    return ((r > 200) & (g > 200) & (b < 90)).astype(np.float32)
