# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""¿Hay una versión nueva de Moviola? Se le pregunta a GitHub cuál es la última publicada.

Es un pedido sin datos de la persona: va a una dirección fija, con «Moviola» como nombre del programa (GitHub ve, como
cualquier sitio, desde qué dirección de internet se lo consulta). De la respuesta se usa solo el número de versión, y
solo si tiene la forma X.Y.Z: ni los textos ni las direcciones que traiga se muestran o se abren. No se baja ni se instala
nada; la página de descarga también es fija.
"""
import json
import re
import urllib.request

CONSULTA = "https://api.github.com/repos/diego-bertelli/moviola/releases/latest"
DESCARGA = "https://github.com/diego-bertelli/moviola/releases/latest"
_TOPE = 1024 * 1024            # la respuesta real no llega a 20 KB
_VERSION = re.compile(r"v?([0-9]{1,4})\.([0-9]{1,4})\.([0-9]{1,4})")


def numeros(version):
    """(2, 1, 0) para «2.1.0» o «v2.1.0»; None para cualquier otra cosa."""
    m = _VERSION.fullmatch(version) if isinstance(version, str) else None
    return tuple(int(x) for x in m.groups()) if m else None


def _pedir():
    """La respuesta de GitHub, como bytes. Aparte para que las pruebas la reemplacen: no usan internet."""
    pedido = urllib.request.Request(CONSULTA, headers={"User-Agent": "Moviola", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(pedido, timeout=10) as r:
        return r.read(_TOPE)


def ultima():
    """El número de la última versión publicada («2.1.0»). Lanza OSError o ValueError si no se puede saber."""
    datos = json.loads(_pedir().decode("utf-8"))
    n = numeros(datos.get("tag_name")) if isinstance(datos, dict) else None
    if n is None:
        raise ValueError("la respuesta no trae un numero de version")
    return "%d.%d.%d" % n


def es_mas_nueva(otra, esta):
    a, b = numeros(otra), numeros(esta)
    return a is not None and b is not None and a > b
