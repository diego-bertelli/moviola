# Modelo de mentira para las pruebas de «borrar objetos»: pinta de verde lo que se le pide borrar.
import numpy as np


def rellenar(img, mascara):
    salida = img.copy()
    salida[mascara] = (0, 255, 0)
    return salida
