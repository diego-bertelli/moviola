# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Capítulos para YouTube (motor/capitulos.py y app.capitulos_youtube), sin ventana.

Uso:  python -I pruebas/prueba_capitulos.py
"""

import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

from motor import capitulos as cap  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


class Falso:
    """Lo que capitulos.desde_proyecto usa de un Proyecto."""
    def __init__(self, dur, frases=()):
        self._dur = dur
        self.subtitulos = {"frases": [dict(f) for f in frases]}

    def duracion(self):
        return self._dur


def frase(a, b, texto):
    return {"inicio": a, "fin": b, "texto": texto}


def main():
    print("=== 1. tiempos como los escribe YouTube ===")
    ok([cap.tiempo(x) for x in (0, 9.99, 83, 600, 3723)] == ["0:00", "0:09", "1:23", "10:00", "1:02:03"], "0:00, 1:23, 10:00, 1:02:03")
    ok(cap.tiempo(83, con_horas=True) == "0:01:23", "con horas cuando el video dura una hora o más")

    print("=== 2. elegir los cortes ===")
    r = cap.armar([5, 40, 70, 75, 130, 170, 185], 200, largo_min=30)
    ok([c["inicio"] for c in r["capitulos"]] == [0, 40, 70, 130, 170], "empieza en 0, deja 30 s o más entre cortes y el último también es largo",
       str([c["inicio"] for c in r["capitulos"]]))
    ok(r["valido"] and r["texto"].splitlines()[0] == "0:00 Parte 1" and r["texto"].splitlines()[2] == "1:10 Parte 3",
       "sin transcripción se llaman «Parte N»", repr(r["texto"]))
    r = cap.armar([50], 200, largo_min=30)
    ok(not r["valido"] and "al menos 3" in r["motivo"], "con menos de 3 capítulos avisa que YouTube no los muestra", r["motivo"])
    r = cap.armar([10, 20], 25, largo_min=10)
    ok(not r["valido"] and "30 segundos" in r["motivo"], "un video de menos de 30 s no puede tener capítulos", r["motivo"])
    r = cap.armar([], 4000, largo_min=60)
    ok(r["texto"] == "0:00:00 Parte 1", "un video de más de una hora usa horas desde el primero", r["texto"])
    for malo in (5, 3600, True, "60"):
        try:
            cap.armar([], 100, largo_min=malo)
            ok(False, "rechaza el largo mínimo %r" % (malo,))
        except cap.ErrorCapitulos:
            ok(True, "rechaza el largo mínimo %r" % (malo,))

    print("=== 3. títulos con la transcripción ===")
    frases = [frase(0.5, 3, "hola a todos, bienvenidos al canal"),
              frase(3.2, 8, "hoy vamos a ver cómo se arma un fogón scout paso a paso con lo que hay"),
              frase(62, 66, "Primero, la leña."),
              frase(121.0, 124, "y para terminar, las canciones de siempre del grupo scout San Lorenzo que cantamos cada año")]
    r = cap.armar([60, 120], 180, frases, largo_min=30)
    t = [c["titulo"] for c in r["capitulos"]]
    ok(t[0] == "Hola a todos, bienvenidos al canal", "usa lo primero que se dice, con mayúscula", t[0])
    ok(t[1] == "Primero, la leña", "sin el punto final", t[1])
    ok(t[2] == "Y para terminar, las canciones de siempre…", "si es larga, las primeras 7 palabras y «…»", t[2])
    r = cap.armar([60, 120], 180, [frase(0, 2, "hola"), frase(59.0, 60.2, "chau")], largo_min=30)
    ok([c["titulo"] for c in r["capitulos"]] == ["Hola", "Parte 2", "Parte 3"], "una frase que apenas pisa el capítulo no le da el nombre",
       str([c["titulo"] for c in r["capitulos"]]))

    print("=== 4. desde el proyecto ===")
    p = Falso(180, frases)
    ok([c["inicio"] for c in cap.desde_proyecto(p, [60, 120], "escenas", 30)["capitulos"]] == [0, 60, 120], "con los cambios de escena")
    ok(cap.pausas(frases) == [62, 121.0], "las pausas de 1 s o más entre frases", str(cap.pausas(frases)))
    r = cap.desde_proyecto(p, [], "pausas", 30)
    ok([c["inicio"] for c in r["capitulos"]] == [0, 62, 121.0] and r["valido"], "con las pausas de lo que se dice", r["texto"])
    try:
        cap.desde_proyecto(Falso(180), [], "pausas", 30)
        ok(False, "sin transcripción, las pausas piden transcribir")
    except cap.ErrorCapitulos as e:
        ok("transcribir" in str(e), "sin transcripción, las pausas piden transcribir", str(e))
    try:
        cap.desde_proyecto(p, [], "otra", 30)
        ok(False, "rechaza otra base")
    except cap.ErrorCapitulos:
        ok(True, "rechaza otra base")

    print("=== 5. por la API de la app ===")
    import app
    import prueba_exportar as ex
    api = app.API()
    ok("error" in api.capitulos_youtube([], "escenas", 60), "sin nada abierto da un error claro")
    p = ex.armar(ex.crear_fuente(os.path.join(ex.TMP, "cap.mp4"), dur=40))[0]
    api.proyecto = p
    r = api.capitulos_youtube([12.0, 25.0], "escenas", 10)
    ok(r.get("texto") == "0:00 Parte 1\n0:12 Parte 2\n0:25 Parte 3" and r["valido"] and r["hay_transcripcion"] is False, "arma el texto", repr(r))
    r = api.capitulos_youtube(["x", True], "escenas", 10)
    ok(r.get("texto") == "0:00 Parte 1" and not r["valido"], "ignora cortes que no son números", repr(r))
    ok("error" in api.capitulos_youtube([], "escenas", 1), "un largo fuera de rango da un error, no una excepción")

    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
