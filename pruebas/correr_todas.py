# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Corre TODAS las pruebas, una por una (cada una en su proceso, aislada), y resume.

Uso:  python -I pruebas/correr_todas.py [--sin-portatil] [--solo nombre1,nombre2] [--carpeta ruta]

Cada prueba termina en una de tres: OK (la linea "TODO BIEN" o "TODO OK" y codigo 0), FALLA, o SALTEADA (la prueba entera no corrio
porque falta algo de esta maquina: imprime una linea que empieza con "SALTEADA" y sale con codigo 0, sin "TODO BIEN"). Una salteada
NO cuenta como falla, pero se lista aparte: no es lo mismo que haya pasado. Una prueba que pasa pero se saltea una parte (una linea
con "SALTEADA" adentro) sale como "OK (n partes salteadas)". Las pruebas con ventana real abren la interfaz y la manejan solas:
mientras corren conviene no tocar el mouse ni el teclado. Cualquier archivo nuevo "prueba_*.py" se suma solo.

De la que falla se ven aca las primeras lineas, y su salida entera queda en un archivo de la carpeta temporal (se imprime la ruta): una
falla que no se repite no se puede entender despues sin eso.
"""

import os
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
LENTAS = {"prueba_portatil", "prueba_instalador"}      # arman el paquete entero: ~550 MB


def guardar_salida(carpeta, nombre, salida):
    """La salida entera de una prueba que fallo, en un archivo. Devuelve la carpeta, que se crea con la primera."""
    carpeta = carpeta or tempfile.mkdtemp(prefix="moviola-fallas-")
    with open(os.path.join(carpeta, nombre + ".txt"), "w", encoding="utf-8") as f:
        f.write(salida)
    return carpeta


def main():
    sin_portatil = "--sin-portatil" in sys.argv
    solo = None
    carpeta = AQUI                                  # --carpeta: otra carpeta con pruebas (la prueba del propio corredor)
    for a in sys.argv[1:]:
        if a.startswith("--solo"):
            solo = (a.split("=", 1)[1] if "=" in a else sys.argv[sys.argv.index(a) + 1]).split(",")
        elif a.startswith("--carpeta"):
            carpeta = os.path.abspath(a.split("=", 1)[1] if "=" in a else sys.argv[sys.argv.index(a) + 1])
    pruebas = sorted(f[:-3] for f in os.listdir(carpeta) if f.startswith("prueba_") and f.endswith(".py"))
    # prueba_exportar_api antes que las de ventana, y el paquete al final
    pruebas = [p for p in pruebas if p not in LENTAS] + ([] if sin_portatil else sorted(LENTAS & set(pruebas)))
    if solo:
        pruebas = [p for p in pruebas if p in solo]
    fallaron, salteadas, fallas = [], [], None
    t_total = time.time()
    for nombre in pruebas:
        t0 = time.time()
        try:
            # cada prueba con sus propios ajustes, recientes y copia de recuperacion: no tocan los del programa de verdad
            entorno = dict(os.environ)
            entorno.setdefault("EDITOR_AJUSTES", os.path.join(tempfile.mkdtemp(prefix="correr-todas-"), "ajustes.json"))
            if nombre != "prueba_idiomas":           # esa prueba maneja el idioma ella misma
                entorno.setdefault("MOVIOLA_IDIOMA", "es-AR")     # las demás comparan los textos originales
            r = subprocess.run([sys.executable, "-X", "utf8", "-I",   # utf8: en Windows la consola sería cp1252 y no entran las «» ni las flechas
                                os.path.join(carpeta, nombre + ".py")], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=1800, cwd=RAIZ, env=entorno)
            salida = (r.stdout or "") + (r.stderr or "")
            bien = ("TODO BIEN" in salida or "TODO OK" in salida) and r.returncode == 0
            lineas = [l.strip() for l in salida.splitlines()]
            salto = not bien and r.returncode == 0 and any(l.startswith("SALTEADA") for l in lineas)
            partes = sum(1 for l in lineas if l.startswith("SALTEADA")) if bien else 0
            malas = [l for l in lineas if "FALLA" in l or l.startswith("Traceback")][:6]
        except subprocess.TimeoutExpired as e:
            bien, salto, partes, malas = False, False, 0, ["se colgo (mas de 30 minutos)"]
            salida = "".join(x.decode("utf-8", "replace") if isinstance(x, bytes) else (x or "") for x in (e.stdout, e.stderr)) + "\nse colgo (mas de 30 minutos)\n"
        estado = "OK" if bien else ("SALTEADA" if salto else "FALLA")
        if partes:
            estado += " (%d %s)" % (partes, "parte salteada" if partes == 1 else "partes salteadas")
        print("%-28s %s  (%d s)" % (nombre, estado, time.time() - t0), flush=True)
        if salto:
            salteadas.append(nombre)
            print("      " + next(l for l in lineas if l.startswith("SALTEADA"))[:200], flush=True)
        elif not bien:
            fallaron.append(nombre)
            for m in malas:
                print("      " + m[:200], flush=True)
            try:
                fallas = guardar_salida(fallas, nombre, salida)
                print("      la salida entera: " + os.path.join(fallas, nombre + ".txt"), flush=True)
            except OSError as e:
                print("      (no pude guardar la salida entera: %s)" % e, flush=True)
    print()
    resumen = ("TODAS EN VERDE" if not salteadas else "SIN FALLAS") if not fallaron else "FALLARON " + ", ".join(fallaron)
    if salteadas:
        resumen += "; SALTEADAS (no corrieron): " + ", ".join(salteadas)
    print("%d pruebas en %d s: %s" % (len(pruebas), time.time() - t_total, resumen))
    return 1 if fallaron else 0


if __name__ == "__main__":
    sys.exit(main())
