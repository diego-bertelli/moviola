# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El idioma de la interfaz de Aerografo.

Usa el mismo mecanismo que Moviola (motor/idiomas.py y web/i18n.js): el texto en castellano rioplatense es la clave de cada
diccionario y la página traduce todo lo que aparece. Tiene dos diccionarios por idioma, que se suman: el de Moviola (las frases que
las dos comparten: «Cerrar», «Exportar…») y el propio, en web/idiomas/ (lo que solo dice Aerografo).

El idioma es el que la persona eligió en Moviola («Acerca de»): se lee de su ajustes.json, sin escribir nada. Si no eligió ninguno,
el del sistema; y con AEROGRAFO_IDIOMA (o MOVIOLA_IDIOMA) se fuerza uno, por ejemplo para las pruebas."""
import json
import os

import motor
from motor import idiomas

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROPIOS = os.path.join(AQUI, "web", "idiomas")
RAIZ_MOVIOLA = os.path.dirname(os.path.dirname(os.path.abspath(motor.__file__)))


def _ajustes():
    """El ajustes.json de Moviola donde esté (en el perfil si está instalado; si no, al lado del programa), o {}."""
    perfil = os.path.join(motor.carpeta_datos_usuario(), "ajustes.json")
    junto = os.path.join(RAIZ_MOVIOLA, "ajustes.json")
    instalado = any(os.path.isfile(os.path.join(RAIZ_MOVIOLA, m)) for m in (".moviola-instalado", ".moviola-deb"))
    for ruta in ((perfil, junto) if instalado else (junto, perfil)):
        try:
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(datos, dict) and datos.get("idioma"):
            return datos
    return {}


def actual():
    forzado = idiomas.normalizar(os.environ.get("AEROGRAFO_IDIOMA"))
    return forzado or idiomas.actual(_ajustes())


def script():
    """idioma.js: lo primero que carga la página."""
    return idiomas.script(actual(), (PROPIOS,))


def traductor():
    """La ruta de web/i18n.js de Moviola, o None si no está."""
    ruta = os.path.join(RAIZ_MOVIOLA, "web", "i18n.js")
    return ruta if os.path.isfile(ruta) else None
