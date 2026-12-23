# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Lo que el exportador decide para un proyecto de UNA sola pista de video no cambia ni una letra.

Uso:  python -I -X utf8 pruebas/prueba_grafos_referencia.py

Red de seguridad para agregarle al exportador las pistas de video de arriba (2.0): un proyecto que no las usa tiene que seguir
exportándose exactamente como en la 1.7. Para cada caso de pruebas/grafos_referencia/casos.py (cortes, velocidad, transiciones,
claves, casi todos los efectos, música, dos archivos, cada formato de salida, la vista previa, los proyectos guardados…) se arma
el plan de exportación SIN correr FFmpeg y se compara su firma (tamaño, cuadros por segundo, duración, entradas y grafo de
filtros) con la guardada en grafos.json, línea por línea.

Es más estricta que mirar los cuadros de lo exportado y tarda menos de un segundo, pero no reemplaza a esas pruebas: dice que el
exportador pide LO MISMO, no que lo que pide esté bien. Si falla, no se regenera grafos.json para que pase: ver el README.md de
esa carpeta.
"""

import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "grafos_referencia"))
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import casos  # noqa: E402
from motor import efectos, proxy  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def diferencia(guardado, hoy):
    """Dónde difieren dos firmas: cuántas líneas, y la primera, de las dos maneras."""
    distintas = [i for i in range(max(len(guardado), len(hoy))) if (guardado[i] if i < len(guardado) else None) != (hoy[i] if i < len(hoy) else None)]
    i = distintas[0]
    a = guardado[i] if i < len(guardado) else "(no hay)"
    b = hoy[i] if i < len(hoy) else "(no hay)"
    # se muestra desde un poco antes de la primera letra distinta
    k = next((j for j in range(min(len(a), len(b))) if a[j] != b[j]), min(len(a), len(b)))
    desde = max(0, k - 40)
    return "%d líneas distintas (de %d y %d); la primera es la %d:\n          guardado: …%s\n          hoy:      …%s" % (
        len(distintas), len(guardado), len(hoy), i + 1, a[desde:desde + 150], b[desde:desde + 150])


def main():
    with open(os.path.join(AQUI, "grafos_referencia", "grafos.json"), encoding="utf-8") as f:
        guardados = json.load(f)
    sondear = proxy.sondear
    ok(sorted(guardados) == sorted(casos.CASOS), "cada caso tiene su firma guardada (y al revés)",
       "faltan %s; sobran %s" % (sorted(set(casos.CASOS) - set(guardados)), sorted(set(guardados) - set(casos.CASOS))))
    ok(len(casos.CASOS) >= 35, "hay por lo menos los 35 casos con que se empezó", str(len(casos.CASOS)))
    iguales = 0
    with casos.banco() as b:
        for nombre in casos.CASOS:
            if nombre not in guardados:
                continue
            try:
                hoy = casos.armar(b, nombre)
            except casos.FaltaLetra as e:
                ok(nombre in casos.CON_LETRA, "%s: solo los casos con letra pueden no armarse" % nombre, str(e))
                print("  SALTEADA  %s: esta computadora no tiene la letra que usa" % nombre)
                continue
            except Exception as e:                        # un caso que no se puede armar es una falla, no un error de la prueba
                ok(False, "%s: se arma" % nombre, repr(e))
                continue
            if hoy == guardados[nombre]:
                iguales += 1
            ok(hoy == guardados[nombre], "%s: el exportador pide lo mismo que en la 1.7" % nombre, "" if hoy == guardados[nombre] else diferencia(guardados[nombre], hoy))

        # qué parte del catálogo recorren los casos: cada efecto y cada transición, salvo los que no se pueden firmar
        usados, transiciones = set(), set()
        for caso in casos.CASOS.values():
            r = caso(b)
            for pista in (r[0] if isinstance(r, tuple) else r).pistas:
                for c in pista["clips"]:
                    usados |= {e["tipo"] for e in c.get("efectos", [])}
                    if c.get("transicion"):
                        transiciones.add(c["transicion"]["tipo"])
        ok(set(efectos.EFECTOS) - usados == set(casos.SIN_CASO), "cada efecto del catálogo está en algún caso, salvo los %d que no se pueden firmar" % len(casos.SIN_CASO),
           "sin caso: %s" % sorted(set(efectos.EFECTOS) - usados))
        ok(transiciones == set(efectos.TRANSICIONES), "y cada transición", "faltan %s" % sorted(set(efectos.TRANSICIONES) - transiciones))

        # la prueba no puede pasar por no mirar: un cambio chico en el proyecto tiene que notarse en la firma
        p = b.proyecto()
        p.fade(casos.v1(p)[0]["id"], "out", 0.5)
        tocado = casos.firma(b, p)
        ok(tocado != guardados.get("entero") and len(tocado) == len(guardados.get("entero", [])), "un fundido de más cambia la firma (la comparación mira de verdad)",
           "" if tocado != guardados.get("entero") else "no cambió")
        otra = casos.firma(b, casos.cortes(b), formato="vertical")
        ok(otra != guardados.get("cortes"), "y otro formato de salida también")
    ok(proxy.sondear is sondear, "al terminar, el programa vuelve a preguntarle a FFmpeg por los archivos (no queda la respuesta de mentira)")
    print("  %d casos iguales a lo guardado" % iguales)

    print()
    if fallos:
        print("FALLARON %d:" % len(fallos))
        for f in fallos:
            print("  - " + f)
        print("\nSi cambiaste el exportador o el modelo a propósito: pruebas/grafos_referencia/README.md dice qué hacer.")
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
