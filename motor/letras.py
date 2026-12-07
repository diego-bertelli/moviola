# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Dónde está, en esta computadora, cada letra del catálogo (efectos.FUENTES) para el texto y los subtítulos quemados.

En Windows es el archivo de siempre en la carpeta Fonts (o en las letras instaladas solo para el usuario). En Linux esas letras
no están (son de Microsoft): se usa la misma si alguien la instaló y, si no, una libre con las mismas medidas o parecida
(Liberation Sans por Arial, Liberation Serif por Times New Roman, DejaVu por Verdana y Segoe UI...). Se pregunta a fontconfig
(fc-match) y, si no está, se buscan los archivos en las carpetas de letras de siempre. Si no aparece ninguna de la lista, se usa
la letra que fontconfig dé para «sans-serif»: mejor exportar con otra letra que no poder exportar.

Devuelve también la FAMILIA del archivo encontrado: el .ass de los subtítulos la nombra, y libass solo usa el archivo de la
carpeta de trabajo si el nombre coincide.
"""
import functools
import os
import shutil
import subprocess

from . import efectos as _fx

# por cada letra del catálogo: (familia, negrita) a probar en orden; la primera es la original
EQUIVALENTES = {
    "segoeui": [("Segoe UI", 0), ("Noto Sans", 0), ("DejaVu Sans", 0), ("Liberation Sans", 0)],
    "segoeuib": [("Segoe UI", 1), ("Noto Sans", 1), ("DejaVu Sans", 1), ("Liberation Sans", 1)],
    "arial": [("Arial", 0), ("Liberation Sans", 0), ("Arimo", 0), ("DejaVu Sans", 0)],
    "arialbd": [("Arial", 1), ("Liberation Sans", 1), ("Arimo", 1), ("DejaVu Sans", 1)],
    "georgia": [("Georgia", 0), ("Gelasio", 0), ("DejaVu Serif", 0), ("Liberation Serif", 0)],
    "impact": [("Impact", 0), ("Anton", 0), ("Oswald", 1), ("DejaVu Sans Condensed", 1), ("Liberation Sans Narrow", 1), ("DejaVu Sans", 1)],
    "times": [("Times New Roman", 0), ("Liberation Serif", 0), ("Tinos", 0), ("DejaVu Serif", 0)],
    "verdana": [("Verdana", 0), ("DejaVu Sans", 0), ("Noto Sans", 0), ("Liberation Sans", 0)],
}
# los nombres de archivo de las libres, para cuando no hay fc-match
ARCHIVOS = {
    ("Liberation Sans", 0): ["LiberationSans-Regular.ttf"], ("Liberation Sans", 1): ["LiberationSans-Bold.ttf"],
    ("Liberation Serif", 0): ["LiberationSerif-Regular.ttf"], ("Liberation Serif", 1): ["LiberationSerif-Bold.ttf"],
    ("Liberation Sans Narrow", 1): ["LiberationSansNarrow-Bold.ttf"],
    ("DejaVu Sans", 0): ["DejaVuSans.ttf"], ("DejaVu Sans", 1): ["DejaVuSans-Bold.ttf"],
    ("DejaVu Sans Condensed", 1): ["DejaVuSansCondensed-Bold.ttf"],
    ("DejaVu Serif", 0): ["DejaVuSerif.ttf"], ("DejaVu Serif", 1): ["DejaVuSerif-Bold.ttf"],
    ("Noto Sans", 0): ["NotoSans-Regular.ttf"], ("Noto Sans", 1): ["NotoSans-Bold.ttf"],
    ("Arimo", 0): ["Arimo-Regular.ttf"], ("Arimo", 1): ["Arimo-Bold.ttf"], ("Tinos", 0): ["Tinos-Regular.ttf"],
    ("Gelasio", 0): ["Gelasio-Regular.ttf"], ("Anton", 0): ["Anton-Regular.ttf"], ("Oswald", 1): ["Oswald-Bold.ttf"],
}
EXTENSIONES = (".ttf", ".otf", ".ttc")


def carpetas_de_letras():
    """Las carpetas donde Linux (y otros Unix) guardan las letras."""
    casa = os.path.expanduser("~")
    datos = os.environ.get("XDG_DATA_HOME") or os.path.join(casa, ".local", "share")
    return [os.path.join(datos, "fonts"), os.path.join(casa, ".fonts"), "/usr/local/share/fonts", "/usr/share/fonts"]


def _fc_match(familia, negrita):
    """(archivo, familias) según fontconfig, o None. fc-match siempre contesta algo: quien llama mira si es la familia pedida."""
    fc = shutil.which("fc-match")
    if not fc:
        return None
    patron = familia + (":weight=bold" if negrita else "") if familia else ("sans-serif:weight=bold" if negrita else "sans-serif")
    try:
        r = subprocess.run([fc, "-f", "%{file}\n%{family}", patron], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    partes = r.stdout.decode("utf-8", "replace").split("\n", 1)
    if r.returncode != 0 or len(partes) < 2 or not os.path.isfile(partes[0]):
        return None
    return partes[0], [f.strip() for f in partes[1].split(",") if f.strip()]


@functools.lru_cache(maxsize=1)
def _indice_de_archivos():
    """{nombre de archivo en minúsculas: ruta} de las carpetas de letras (una sola vez por sesión)."""
    indice = {}
    for carpeta in carpetas_de_letras():
        for raiz, _, archivos in os.walk(carpeta):
            for a in archivos:
                if a.lower().endswith(EXTENSIONES):
                    indice.setdefault(a.lower(), os.path.join(raiz, a))
    return indice


def _en_windows(clave):
    archivo = _fx.FUENTES[clave][1]
    for carpeta in (os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts"),
                    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")):
        ruta = os.path.join(carpeta, archivo)
        if os.path.isfile(ruta):
            return ruta, EQUIVALENTES[clave][0][0]
    return None


def _en_unix(clave):
    for familia, negrita in EQUIVALENTES[clave]:
        r = _fc_match(familia, negrita)
        if r and any(f.lower() == familia.lower() for f in r[1]):
            return r[0], familia
    indice = _indice_de_archivos()
    for familia, negrita in EQUIVALENTES[clave]:
        nombres = ARCHIVOS.get((familia, negrita), []) + ([_fx.FUENTES[clave][1]] if familia == EQUIVALENTES[clave][0][0] else [])
        for n in nombres:
            if n.lower() in indice:
                return indice[n.lower()], familia
    negrita = EQUIVALENTES[clave][0][1]
    r = _fc_match("", negrita)
    if r and r[1]:
        return r[0], r[1][0]
    return None


def buscar(clave):
    """(ruta del archivo, familia) de la letra `clave` del catálogo en esta computadora, o None si no hay ninguna."""
    if clave not in EQUIVALENTES:
        return None
    return _en_windows(clave) if os.name == "nt" else _en_unix(clave)
