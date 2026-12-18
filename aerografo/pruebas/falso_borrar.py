# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
# Modelo de mentira para las pruebas de «borrar objetos»: pinta de verde lo que se le pide borrar.
import numpy as np


def rellenar(img, mascara):
    salida = img.copy()
    salida[mascara] = (0, 255, 0)
    return salida
