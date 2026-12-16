# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Una conexión a internet de mentira para las pruebas de motor/componentes.py (no es una prueba: la usan prueba_componentes.py
y prueba_modelos_app.py). Se pone en `componentes.abrir`: entrega los bytes que le digan, y puede hacerlo despacio, cortarse en
un punto, no aceptar que se siga desde la mitad o fallar de entrada."""

import time


class Respuesta:
    """Lo que devuelve urllib, de mentira: entrega `datos` de a pedazos y puede cortarse después de `corte` bytes."""

    def __init__(self, datos, status=200, rango="", corte=None, lento=0.0):
        self.datos, self.status, self.corte, self.lento, self.dado = datos, status, corte, lento, 0
        self.headers = {"Content-Range": rango} if rango else {}

    def read(self, n):
        if self.corte is not None and self.dado >= self.corte:
            raise ConnectionResetError("se cortó")
        if self.lento:
            time.sleep(self.lento)
        tope = len(self.datos) if self.corte is None else min(len(self.datos), self.corte)
        trozo = self.datos[self.dado:min(self.dado + n, tope)]
        self.dado += len(trozo)
        return trozo

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Internet:
    """La conexión de mentira. Anota cada pedido (dirección, desde qué byte)."""

    def __init__(self, datos, sigue=True, corte=None, lento=0.0, falla=None):
        self.datos, self.sigue, self.corte, self.lento, self.falla, self.pedidos = datos, sigue, corte, lento, falla, []

    def __call__(self, url, desde):
        self.pedidos.append((url, desde))
        if self.falla:
            raise self.falla
        if desde and self.sigue:
            return Respuesta(self.datos[desde:], 206, "bytes %d-%d/%d" % (desde, len(self.datos) - 1, len(self.datos)), self.corte, self.lento)
        return Respuesta(self.datos, 200, "", self.corte, self.lento)
