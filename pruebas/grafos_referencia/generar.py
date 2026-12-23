# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Guarda en grafos.json la firma (tamaño, entradas y grafo de FFmpeg) de cada caso de casos.py.

Uso:  python -I -X utf8 pruebas/grafos_referencia/generar.py                    guarda los casos que todavía no están
      python -I -X utf8 pruebas/grafos_referencia/generar.py --rehacer caso,caso  vuelve a guardar esos, a propósito

NO forma parte de la suite. Se corrió con el exportador de la 1.7, antes de empezar las pistas de video de arriba, y lo que dejó
es contra lo que se compara. Un caso que ya está guardado NO se vuelve a guardar por correr esto: si la prueba
(pruebas/prueba_grafos_referencia.py) falla, primero hay que entender por qué cambió lo que se exporta de un proyecto de una
sola pista. `--rehacer` es para cuando el cambio es querido, y va explicado en el commit. Ver README.md.
Los casos con un video encima de otro (casos.CON_CAPAS) se guardaron después, con el exportador de la 2.0. Si se rehace uno de
los 35 de una sola pista, además hay que cambiar a propósito la huella que guarda la prueba (HUELLA_DE_LA_1_7).
"""

import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PRUEBAS = os.path.dirname(AQUI)
sys.path.insert(0, os.path.dirname(PRUEBAS))
sys.path.insert(0, AQUI)
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import casos  # noqa: E402

DESTINO = os.path.join(AQUI, "grafos.json")


def main():
    rehacer = set()
    if "--rehacer" in sys.argv:
        rehacer = set(sys.argv[sys.argv.index("--rehacer") + 1].split(","))
        sobran = rehacer - set(casos.CASOS)
        if sobran:
            print("No existen esos casos: %s" % ", ".join(sorted(sobran)))
            sys.exit(1)
    guardados = {}
    if os.path.isfile(DESTINO):
        with open(DESTINO, encoding="utf-8") as f:
            guardados = json.load(f)
    nuevos, distintos, sin_letra = [], [], []
    with casos.banco() as b:
        for nombre in casos.CASOS:
            try:
                lineas = casos.armar(b, nombre)
            except casos.FaltaLetra as e:
                sin_letra.append(nombre)
                print("  %-30s no se puede armar en esta computadora: %s" % (nombre, e))
                continue
            if nombre not in guardados or nombre in rehacer:
                nuevos.append(nombre)
                guardados[nombre] = lineas
            elif guardados[nombre] != lineas:
                distintos.append(nombre)
    salida = {n: guardados[n] for n in casos.CASOS if n in guardados}
    with open(DESTINO, "w", encoding="utf-8", newline="\n") as f:
        json.dump(salida, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("guardados ahora: %s" % (", ".join(nuevos) or "ninguno"))
    print("en total: %d de %d casos" % (len(salida), len(casos.CASOS)))
    if distintos:
        print("OJO, estos ya estaban y hoy dan distinto (NO se tocaron): %s" % ", ".join(distintos))
    if sin_letra or distintos:
        sys.exit(1)


if __name__ == "__main__":
    main()
