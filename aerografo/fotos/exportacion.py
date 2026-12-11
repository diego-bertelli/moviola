# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Exportar en segundo plano para poder mostrar una barra de avance (y poder cancelar): un solo trabajo a la vez.

El hilo, el candado y el estado son la clase Trabajo de Moviola (motor/trabajos.py). Esto solo le da a la página el mismo formato
de estado de siempre: activo, fraccion, texto, ruta, error, cancelado e id."""

from fotos.proyecto import ErrorProyecto
from motor.trabajos import Trabajo


class _Cancelado(Exception):
    pass


class Exportacion:
    def __init__(self):
        self._id = 0
        self._trabajo = Trabajo("exportando", "una exportación", ocupado="Ya hay una exportación en marcha.",
                                fallo="Error inesperado al exportar (", explicar=lambda e: e.__class__.__name__ + ").",
                                conocidos=(ErrorProyecto,), cancelado=(_Cancelado,))

    def estado(self):
        d = self._trabajo.estado()
        activo = d["estado"] == "exportando"
        return {"activo": activo, "fraccion": d.get("progreso", 0.0), "texto": d.get("texto", "") if activo else "",
                "ruta": d.get("ruta"), "error": d.get("error"), "cancelado": d["estado"] == "cancelado", "id": self._id}

    def iniciar(self, proyecto, carpeta, formato, calidad, lado_max, metadatos, ampliar):
        error = self._trabajo.iniciar(self._correr, proyecto, carpeta, formato, calidad, lado_max, metadatos, ampliar,
                                      extra={"texto": "Preparando…", "ruta": None, "error": None})
        if error:
            raise ErrorProyecto(error["error"])
        self._id += 1

    def cancelar(self):
        self._trabajo.cancelar()

    def esperar(self, tiempo=None):
        hilo = self._trabajo.hilo
        if hilo:
            hilo.join(tiempo)

    def _avance(self, fraccion, texto):
        self._trabajo.actualizar(progreso=max(self._trabajo.datos().get("progreso", 0.0), min(1.0, float(fraccion))), texto=texto)

    def _correr(self, trabajo, evento, proyecto, carpeta, formato, calidad, lado_max, metadatos, ampliar):
        try:
            ruta = proyecto.exportar(carpeta, formato, calidad, lado_max, metadatos, ampliar=ampliar,
                                     al_progresar=self._avance, cancelar=evento.is_set)
        except ErrorProyecto:
            if evento.is_set():
                raise _Cancelado()
            raise
        return {"ruta": ruta}
