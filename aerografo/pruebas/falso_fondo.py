# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
# Modelo de mentira para las pruebas: «la persona» es todo lo que sea bastante rojo.
import numpy as np


def alfa(rgb):
    r, g, b = (rgb[..., i].astype(np.int32) for i in range(3))
    return ((r > 150) & (g < 100) & (b < 100)).astype(np.float32)
