# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Que el JavaScript de las páginas no use «??» ni «?.», que un WebView viejo no entiende.

El emulador de Android 10 trae un WebView de Chrome 74, y un teléfono sin actualizar puede tener uno parecido. «??» y «?.»
llegaron con Chrome 80: donde no existen, el archivo entero falla al cargar («Unexpected token ?») y la página se rompe
(en la corrida de Actions del 16/12/2026, `window.t is not a function`). Se escribe con `== null` y con `&&`.
"""
import glob
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
MAL = re.compile(r"\?\?|\?\.(?![0-9])")


def sin_texto(linea):
    """La línea sin lo que está entre comillas y sin los comentarios de una línea (un «??» dentro de un texto no cuenta)."""
    linea = re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`", "''", linea)
    return re.sub(r"//.*$", "", linea)


def main():
    archivos = sorted(glob.glob(os.path.join(RAIZ, "web", "*.js")) + glob.glob(os.path.join(RAIZ, "aerografo", "web", "*.js")))
    malos = []
    en_bloque = False
    for ruta in archivos:
        with open(ruta, encoding="utf-8") as f:
            for n, linea in enumerate(f, 1):
                if en_bloque:
                    if "*/" in linea:
                        en_bloque = False
                    continue
                if linea.lstrip().startswith("/*") and "*/" not in linea:
                    en_bloque = True
                    continue
                if MAL.search(sin_texto(linea)):
                    malos.append("%s:%d" % (os.path.relpath(ruta, RAIZ), n))
    print("  %s  %d archivos de JavaScript sin «??» ni «?.»" % ("OK  " if not malos else "FALLA", len(archivos)))
    for m in malos:
        print("        ", m)
    print()
    print("TODO BIEN" if not malos else "FALLARON %d: %s" % (len(malos), ", ".join(malos)))
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
