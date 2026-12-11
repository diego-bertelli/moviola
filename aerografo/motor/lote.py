# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Lote: aplica un preset a todas las fotos de una carpeta y las exporta, de a una, en segundo plano. Nunca toca las
originales; los archivos de salida no pisan nada (-v1, -v2…). Una foto que falla no frena a las demás."""

import os
import threading

from motor import ampliar as _ampliar, formatos, presets
from motor.proyecto import ErrorProyecto, Proyecto

EXTENSIONES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".heic", ".heif"} | formatos.EXT_RAW
MAX_FOTOS = 2000
MAX_BYTES = 400 * 1024 * 1024


class ErrorLote(ValueError):
    pass


def fotos_en(carpeta):
    if not isinstance(carpeta, str) or not os.path.isdir(carpeta):
        raise ErrorLote("Esa carpeta de fotos no existe.")
    try:
        nombres = sorted(n for n in os.listdir(carpeta) if os.path.splitext(n)[1].lower() in EXTENSIONES
                         and os.path.isfile(os.path.join(carpeta, n)))
    except OSError as e:
        raise ErrorLote("No pude leer la carpeta: %s" % (e.strerror or e))
    if not nombres:
        raise ErrorLote("No hay fotos en esa carpeta.")
    if len(nombres) > MAX_FOTOS:
        raise ErrorLote("Hay más de %d fotos en esa carpeta." % MAX_FOTOS)
    return [os.path.join(carpeta, n) for n in nombres]


class Lote:
    def __init__(self):
        self._hilo = None
        self._cancelar = threading.Event()
        self.candado = threading.Lock()
        self.datos = {"activo": False, "total": 0, "hechas": 0, "fallas": [], "actual": "", "salida": "", "cancelado": False}

    def estado(self):
        with self.candado:
            d = dict(self.datos)
            d["fallas"] = list(d["fallas"])
            return d

    def iniciar(self, entrada, preset, salida=None, formato="jpg", calidad=92, lado_max=None, metadatos=False, ampliar=None):
        with self.candado:
            if self.datos["activo"]:
                raise ErrorLote("Ya hay un lote andando.")
        fotos = fotos_en(entrada)
        try:
            cont = presets.obtener(preset) if preset else {"aj": {}, "capas": []}
        except presets.ErrorPreset as e:
            raise ErrorLote(str(e))
        salida = salida if isinstance(salida, str) and salida.strip() else os.path.join(entrada, "Aerografo")
        if formato not in ("jpg", "png"):
            raise ErrorLote("Formato no admitido: solo JPG o PNG.")
        if ampliar is not None:
            if (not isinstance(ampliar, dict) or set(ampliar) - {"factor", "modelo"} or isinstance(ampliar.get("factor"), bool)
                    or ampliar.get("factor") not in _ampliar.FACTORES or ampliar.get("modelo", "foto") not in _ampliar.MODELOS):
                raise ErrorLote("Mejorar resolución: elegí ×2 o ×4 y «foto» o «dibujo».")
            if ampliar["factor"] > 1:
                problema = _ampliar.falta()
                if problema:
                    raise ErrorLote(problema)
            else:
                ampliar = None
        self._cancelar.clear()
        with self.candado:
            self.datos = {"activo": True, "total": len(fotos), "hechas": 0, "fallas": [], "actual": "", "salida": salida, "cancelado": False}
        args = (fotos, cont, salida, formato, calidad, lado_max, bool(metadatos), ampliar)
        self._hilo = threading.Thread(target=self._correr, args=args, daemon=True)
        self._hilo.start()

    def cancelar(self):
        self._cancelar.set()

    def esperar(self, tiempo=None):
        if self._hilo:
            self._hilo.join(tiempo)

    def _correr(self, fotos, cont, salida, formato, calidad, lado_max, metadatos, ampliar=None):
        try:
            for ruta in fotos:
                if self._cancelar.is_set():
                    with self.candado:
                        self.datos["cancelado"] = True
                    break
                nombre = os.path.basename(ruta)
                with self.candado:
                    self.datos["actual"] = nombre
                try:
                    if os.path.getsize(ruta) > MAX_BYTES:
                        raise ErrorProyecto("pesa más de 400 MB")
                    with open(ruta, "rb") as f:
                        datos = f.read()
                    p = Proyecto.desde_bytes(datos, nombre)
                    del datos
                    p.aplicar_preset(cont, False)
                    p.exportar(salida, formato, calidad, lado_max, metadatos, ampliar=ampliar)
                except (ErrorProyecto, OSError, ValueError) as e:
                    with self.candado:
                        self.datos["fallas"].append([nombre, str(e)])
                except Exception as e:                    # que una foto rara no mate el lote
                    with self.candado:
                        self.datos["fallas"].append([nombre, "error inesperado (%s)" % e.__class__.__name__])
                with self.candado:
                    self.datos["hechas"] += 1
        finally:
            with self.candado:
                self.datos["activo"] = False
                self.datos["actual"] = ""
