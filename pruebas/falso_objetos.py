# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un rastreador de objetos DE MENTIRA, para las pruebas: el objeto es todo lo que tiene el color del píxel donde se hizo
el primer clic positivo (con margen); un clic negativo saca ese color. Se usa poniendo su ruta en MOVIOLA_SAM2. Si está
FALSO_OBJETOS_REGISTRO, anota una línea por cuadro analizado; con FALSO_OBJETOS_LENTO (segundos), tarda eso en cada uno."""

import os

import numpy as np


class Rastreador:
    def __init__(self):
        self.color = None
        self.n = 0

    def _anotar(self, rgb):
        lento = os.environ.get("FALSO_OBJETOS_LENTO")
        if lento:
            import time
            time.sleep(float(lento))
        reg = os.environ.get("FALSO_OBJETOS_REGISTRO")
        if reg:
            with open(reg, "a", encoding="utf-8") as f:
                f.write("%dx%d\n" % (rgb.shape[1], rgb.shape[0]))

    def _mascara(self, rgb):
        d = np.abs(rgb.astype(int) - np.array(self.color, int)).sum(axis=2)
        m = d < 90
        return m, bool(m.any())

    def empezar(self, rgb, puntos):
        self._anotar(rgb)
        pos = [p for p in puntos if p[2]]
        if not pos:
            return np.zeros(rgb.shape[:2], bool), False
        x, y, _ = pos[0]
        self.color = [int(v) for v in rgb[min(rgb.shape[0] - 1, int(y)), min(rgb.shape[1] - 1, int(x))]]
        self.n = 0
        return self._mascara(rgb)

    def volver_a_la_marca(self):
        self.n = 0

    def siguiente(self, rgb):
        self._anotar(rgb)
        self.n += 1
        return self._mascara(rgb)
