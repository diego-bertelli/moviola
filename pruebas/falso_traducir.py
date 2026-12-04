# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un traductor DE MENTIRA, para las pruebas. Se usa poniendo su ruta en MOVIOLA_ARGOS.

Tiene modelos de español a inglés, de inglés a español y de inglés a francés (así español → francés pasa por el inglés). «Traduce»
pasando cada palabra a mayúsculas y agregándole el idioma: «hola» de es a en da «HOLA/en». Con FALSO_TRADUCIR_CORTO, cada
oración sale con una sola palabra (para probar qué pasa cuando la traducción es más corta que las frases). Guarda cada oración
que recibe en FALSO_TRADUCIR_REGISTRO, si está."""

import os

PARES = [("es", "en"), ("en", "es"), ("en", "fr")]


def traducir(texto, de, a):
    reg = os.environ.get("FALSO_TRADUCIR_REGISTRO")
    if reg:
        with open(reg, "a", encoding="utf-8") as f:
            f.write("%s>%s\t%s\n" % (de, a, texto))
    palabras = [w.split("/")[0].upper() + "/" + a for w in texto.split()]
    if os.environ.get("FALSO_TRADUCIR_CORTO"):
        palabras = palabras[:1]
    return " ".join(palabras)
