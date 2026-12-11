# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los «ganchos» de prueba (AEROGRAFO_FONDO, AEROGRAFO_BORRAR…) apuntan a un modelo o a un .py de mentira para las pruebas.
En una copia instalada con el instalador no valen: así nadie puede hacer que el programa ejecute un archivo suyo ni saltear el
control de SHA-256 de los modelos."""

import os

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALADA = os.path.isfile(os.path.join(_RAIZ, ".aerografo-instalado"))


def env(nombre, defecto=None):
    """os.environ.get(nombre), salvo en una copia instalada (ahí siempre `defecto`)."""
    if INSTALADA:
        return defecto
    return os.environ.get(nombre, defecto)
