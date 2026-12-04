# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un separador de voz DE MENTIRA, para las pruebas: la «voz» es lo que suena en el canal izquierdo y la «música» lo del
derecho (cada una sale igual por los dos canales). Se usa poniendo su ruta en MOVIOLA_SEPARAR. Así una fuente con un tono
distinto en cada canal dice, mirando la salida, qué parte usó la exportación y con qué volumen."""

import numpy as np


def partir(mezcla):
    voz = np.repeat(mezcla[0:1], 2, axis=0)
    musica = np.repeat(mezcla[1:2], 2, axis=0)
    return voz, musica
