# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
# Modelo de mentira para las pruebas: elige un círculo de radio 0.2 (del ancho) alrededor de cada toque positivo y saca los negativos.
import numpy as np


class Selector:
    def fijar(self, rgb):
        self.h, self.w = rgb.shape[:2]
        self.fijados = getattr(self, "fijados", 0) + 1
        open_marca = __import__("os").environ.get("FALSO_SAM2_LOG")
        if open_marca:
            with open(open_marca, "a") as f:
                f.write("fijar\n")

    def mascara(self, toques, caja=None):
        yy, xx = np.mgrid[0:self.h, 0:self.w]
        m = np.zeros((self.h, self.w), bool)
        for x, y, pos in toques:
            c = (xx / self.w - x) ** 2 * (self.w / self.w) + ((yy - y * self.h) / self.w) ** 2 < 0.2 ** 2
            m = (m | c) if pos else (m & ~c)
        if caja:
            x0, y0, x1, y1 = caja
            m[int(y0 * self.h):int(y1 * self.h), int(x0 * self.w):int(x1 * self.w)] = True
        return m.astype(np.uint8) * 255
