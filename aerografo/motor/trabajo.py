# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Exportar en segundo plano para poder mostrar una barra de avance (y poder cancelar): un solo trabajo a la vez."""

import threading

from motor.proyecto import ErrorProyecto


class Exportacion:
    def __init__(self):
        self.candado = threading.Lock()
        self._cancelar = threading.Event()
        self._hilo = None
        self.datos = {"activo": False, "fraccion": 0.0, "texto": "", "ruta": None, "error": None, "cancelado": False, "id": 0}

    def estado(self):
        with self.candado:
            return dict(self.datos)

    def iniciar(self, proyecto, carpeta, formato, calidad, lado_max, metadatos, ampliar):
        with self.candado:
            if self.datos["activo"]:
                raise ErrorProyecto("Ya hay una exportación en marcha.")
            self.datos = {"activo": True, "fraccion": 0.0, "texto": "Preparando…", "ruta": None, "error": None, "cancelado": False,
                          "id": self.datos["id"] + 1}
        self._cancelar.clear()
        self._hilo = threading.Thread(target=self._correr, args=(proyecto, carpeta, formato, calidad, lado_max, metadatos, ampliar), daemon=True)
        self._hilo.start()

    def cancelar(self):
        self._cancelar.set()

    def esperar(self, tiempo=None):
        if self._hilo:
            self._hilo.join(tiempo)

    def _avance(self, fraccion, texto):
        with self.candado:
            self.datos["fraccion"] = max(self.datos["fraccion"], min(1.0, float(fraccion)))
            self.datos["texto"] = texto

    def _correr(self, proyecto, carpeta, formato, calidad, lado_max, metadatos, ampliar):
        ruta, error, cancelado = None, None, False
        try:
            ruta = proyecto.exportar(carpeta, formato, calidad, lado_max, metadatos, ampliar=ampliar,
                                     al_progresar=self._avance, cancelar=self._cancelar.is_set)
        except ErrorProyecto as e:
            cancelado = self._cancelar.is_set()
            error = None if cancelado else str(e)
        except Exception as e:                                  # que un error raro no deje la barra colgada
            error = "Error inesperado al exportar (%s)." % e.__class__.__name__
        with self.candado:
            self.datos.update(activo=False, ruta=ruta, error=error, cancelado=cancelado, texto="", fraccion=1.0 if ruta else self.datos["fraccion"])
