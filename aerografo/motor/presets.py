# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Presets: ajustes de luz/color/detalle y capas de texto o figuras guardados con un nombre, para repetirlos en otras fotos
o en un lote. NO incluyen recorte, giro, fondo ni retoques (eso es de cada foto) ni capas de imagen (viven en cada proyecto).
Se guardan en un solo JSON en la carpeta de datos del usuario (variable AEROGRAFO_DATOS, o %APPDATA%\\Aerografo)."""

import json
import os
import re
import sys
import tempfile
import threading

from motor import imagen

MAX_PRESETS = 100
_candado = threading.Lock()


class ErrorPreset(ValueError):
    pass


def carpeta():
    c = os.environ.get("AEROGRAFO_DATOS")
    if c:
        return c
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Aerografo")
    return os.path.join(os.path.expanduser("~"), ".config", "aerografo")


def _ruta():
    return os.path.join(carpeta(), "presets.json")


def _nombre(n):
    if not isinstance(n, str):
        raise ErrorPreset("El nombre tiene que ser texto.")
    n = re.sub(r"\s+", " ", n).strip()
    if not 1 <= len(n) <= 40:
        raise ErrorPreset("El nombre del preset tiene de 1 a 40 letras.")
    return n


def _recorte(r):
    """Valida el recorte guardado en un preset, o None."""
    if r is None:
        return None
    try:
        rect, prop, mar = r["rect"], r["proporcion"], r["marco"]
        if (not isinstance(r, dict) or len(rect) != 4 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in [*rect, prop, mar])
                or prop <= 0 or mar <= 0 or prop != prop or mar != mar):
            raise ValueError
        e = imagen.normalizar({"geo": {"recorte": list(rect)}})["geo"]["recorte"]
        if e is None:
            return None
        return {"rect": e, "proporcion": float(prop), "marco": float(mar)}
    except (KeyError, TypeError, ValueError, imagen.ErrorImagen):
        raise ErrorPreset("El recorte del preset no es válido.")


def _limpio(aj, capas, recorte=None):
    """(aj, capas, recorte) → el contenido de un preset, validado con las mismas reglas que el estado."""
    try:
        e = imagen.normalizar({"aj": aj, "capas": [c for c in capas if isinstance(c, dict) and c.get("tipo") != "imagen"]})
    except imagen.ErrorImagen as ex:
        raise ErrorPreset(str(ex))
    r = _recorte(recorte)
    return {"aj": e["aj"], "capas": e["capas"], **({"recorte": r} if r else {})}


def _leer():
    try:
        with open(_ruta(), encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        return {}
    salida = {}
    if isinstance(datos, dict):
        for n, v in datos.items():
            try:
                if isinstance(v, dict):
                    salida[_nombre(n)] = _limpio(v.get("aj", {}), v.get("capas", []), v.get("recorte"))
            except ErrorPreset:
                continue                                  # uno dañado no tira a los demás
    return salida


def _escribir(datos):
    os.makedirs(carpeta(), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=carpeta(), suffix=".parcial")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
        os.replace(tmp, _ruta())
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise ErrorPreset("No pude guardar los presets: %s" % (e.strerror or e))


def listar():
    with _candado:
        return sorted(_leer())


def obtener(nombre):
    with _candado:
        d = _leer().get(_nombre(nombre))
    if d is None:
        raise ErrorPreset("No existe ese preset.")
    return d


def guardar(nombre, aj, capas, recorte=None):
    nombre = _nombre(nombre)
    cont = _limpio(aj, capas, recorte)
    with _candado:
        datos = _leer()
        if nombre not in datos and len(datos) >= MAX_PRESETS:
            raise ErrorPreset("Hay demasiados presets (el máximo es %d)." % MAX_PRESETS)
        datos[nombre] = cont
        _escribir(datos)
    return nombre


def borrar(nombre):
    nombre = _nombre(nombre)
    with _candado:
        datos = _leer()
        if nombre not in datos:
            raise ErrorPreset("No existe ese preset.")
        del datos[nombre]
        _escribir(datos)
