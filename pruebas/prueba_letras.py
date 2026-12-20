# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las letras del texto y de los subtítulos quemados (motor/letras.py), en Windows y en Linux.

En Linux las letras del catálogo (Segoe UI, Arial, Georgia...) no están y antes no se podía exportar nada con texto (auditoría,
L2). Acá se prueba, desde cualquier sistema: en Windows, que cada letra sale de la carpeta Fonts; en «Linux» (simulado), que se
usa la original si fontconfig la tiene, una libre equivalente si no (Liberation, DejaVu...), los archivos de las carpetas de
letras cuando no hay fc-match, y la «sans-serif» de fontconfig como último recurso; y que el .ass de los subtítulos nombra la
familia del archivo que se usa de verdad.

Uso:  python -I pruebas/prueba_letras.py
"""
import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
from motor import efectos as _fx      # noqa: E402
from motor import letras               # noqa: E402
from motor import subtitulos as _sub  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def main():
    tmp = tempfile.mkdtemp(prefix="prueba-letras-")
    originales = (letras.carpetas_de_letras, letras._fc_match)
    try:
        print("=== 1. el catálogo ===")
        ok(set(letras.EQUIVALENTES) == set(_fx.FUENTES), "cada letra del catálogo tiene su lista de equivalentes")
        ok(all(letras.EQUIVALENTES[k][0][0] == _sub.FAMILIAS[k][0] for k in _fx.FUENTES), "y la primera de cada lista es la original")
        ok(letras.buscar("no-existe") is None, "una letra que no está en el catálogo no se busca")

        if os.name == "nt":
            print("=== 2. Windows ===")
            for k in _fx.FUENTES:
                r = letras.buscar(k)
                ok(r is not None and os.path.isfile(r[0]) and r[0].lower().endswith(_fx.FUENTES[k][1]) and r[1] == _sub.FAMILIAS[k][0],
                   "%s sale de la carpeta Fonts con su familia" % k, str(r))

        print("=== 3. Linux con fontconfig (simulado) ===")
        archivo = os.path.join(tmp, "una-letra.ttf")
        open(archivo, "wb").write(b"no es una letra de verdad, pero existe")
        instaladas = {"Liberation Sans", "DejaVu Sans", "DejaVu Serif"}

        def fc_falso(familia, negrita):
            # como fc-match: siempre contesta; si no tiene la pedida, da otra
            if not familia:
                return archivo, ["DejaVu Sans"]
            return (archivo, [familia]) if familia in instaladas else (archivo, ["DejaVu Sans"])
        letras._fc_match = fc_falso
        # las carpetas de letras de esta computadora no cuentan: en un Linux de verdad encontraria las instaladas
        letras.carpetas_de_letras = lambda: [os.path.join(tmp, "ninguna")]
        letras._indice_de_archivos.cache_clear()
        ok(letras._en_unix("arial") == (archivo, "Liberation Sans"), "sin Arial, usa Liberation Sans (mismas medidas)", str(letras._en_unix("arial")))
        ok(letras._en_unix("times")[1] == "DejaVu Serif", "sin Times ni Liberation Serif, una con serifa (DejaVu Serif)", str(letras._en_unix("times")))
        instaladas.add("Arial")
        ok(letras._en_unix("arial")[1] == "Arial", "si alguien instaló Arial, usa Arial")
        instaladas.clear()
        ok(letras._en_unix("georgia") == (archivo, "DejaVu Sans"), "si no hay ninguna de la lista, la sans-serif de fontconfig: se exporta igual")

        print("=== 4. Linux sin fc-match (simulado) ===")
        letras._fc_match = lambda familia, negrita: None
        carpeta = os.path.join(tmp, "fonts", "truetype")
        os.makedirs(os.path.join(carpeta, "liberation"))
        os.makedirs(os.path.join(carpeta, "dejavu"))
        for n in ("liberation/LiberationSans-Regular.ttf", "liberation/LiberationSans-Bold.ttf", "liberation/LiberationSerif-Regular.ttf",
                  "dejavu/DejaVuSans.ttf", "dejavu/DejaVuSans-Bold.ttf"):
            open(os.path.join(carpeta, n), "wb").write(b"x")
        letras.carpetas_de_letras = lambda: [os.path.join(tmp, "fonts")]
        letras._indice_de_archivos.cache_clear()
        r = {k: letras._en_unix(k) for k in _fx.FUENTES}
        ok(r["arialbd"] and r["arialbd"][0].endswith("LiberationSans-Bold.ttf") and r["arialbd"][1] == "Liberation Sans", "Arial negrita -> LiberationSans-Bold.ttf", str(r["arialbd"]))
        ok(r["times"] and r["times"][0].endswith("LiberationSerif-Regular.ttf"), "Times -> LiberationSerif-Regular.ttf")
        ok(r["segoeuib"] and r["segoeuib"][0].endswith("DejaVuSans-Bold.ttf"), "Segoe UI negrita -> DejaVuSans-Bold.ttf")
        ok(all(r.values()), "las 8 letras del catálogo encuentran una", str([k for k, v in r.items() if not v]))
        letras.carpetas_de_letras = lambda: [os.path.join(tmp, "vacia")]
        letras._indice_de_archivos.cache_clear()
        ok(letras._en_unix("arial") is None, "sin ninguna letra en la computadora no inventa nada (la exportación avisa)")

        print("=== 5. el .ass nombra la letra que se usa ===")
        est = dict(_sub.limpiar_estilo({}), fuente="arialbd")
        frases = [{"id": 1, "inicio": 0.0, "fin": 1.0, "texto": "hola"}]
        ass = _sub.a_ass(frases, est, 1280, 720, 2.0)
        ok("Style: Default,Arial," in ass, "sin familia: la del catálogo (Windows, como siempre)")
        ass = _sub.a_ass(frases, est, 1280, 720, 2.0, familia="Liberation Sans")
        ok("Style: Default,Liberation Sans," in ass and ",-1,0,0,0," in ass, "con la familia hallada: esa, y sigue en negrita")
    finally:
        letras.carpetas_de_letras, letras._fc_match = originales
        letras._indice_de_archivos.cache_clear()
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), ", ".join(fallos)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
