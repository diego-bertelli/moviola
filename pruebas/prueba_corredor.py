# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El corredor de pruebas (correr_todas.py) cuenta bien: una que pasa, una que falla, una que se saltea entera (no es falla, pero se
lista aparte) y una que pasa saltando una parte. Usa pruebas de mentira en una carpeta temporal (--carpeta).

Uso:  python -I pruebas/prueba_corredor.py
"""

import os
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def correr(carpeta, *args):
    r = subprocess.run([sys.executable, "-X", "utf8", "-I", os.path.join(AQUI, "correr_todas.py"), "--carpeta", carpeta, *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return r.returncode, r.stdout + r.stderr


def main():
    tmp = tempfile.mkdtemp(prefix="prueba-corredor-")
    falsas = {
        "prueba_a_pasa": 'print("  OK    algo")\nprint("TODO BIEN")\n',
        "prueba_b_pasa_con_otro_final": 'print("TODO OK")\n',
        "prueba_c_falla": 'print("  FALLA algo")\nprint("FALLARON 1: algo")\nraise SystemExit(1)\n',
        "prueba_d_saltea_entera": 'print("SALTEADA: falta el paquete que no existe")\nraise SystemExit(0)\n',
        "prueba_e_pasa_saltando_una_parte": 'print("  SALTEADA  la prueba con voz real")\nprint("TODO BIEN")\n',
        "prueba_f_sin_nada": 'import sys\nprint("hola")\nfor i in range(40):\n    print("renglon", i)\nprint("por el otro lado, ñ", file=sys.stderr)\n',
        "prueba_g_saltea_pero_falla": 'print("SALTEADA: algo")\nraise SystemExit(1)\n',
    }
    for nombre, codigo in falsas.items():
        with open(os.path.join(tmp, nombre + ".py"), "w", encoding="utf-8") as f:
            f.write(codigo)

    print("=== con una que falla ===")
    c, s = correr(tmp)
    lineas = {l.split()[0]: l for l in s.splitlines() if l.startswith("prueba_")}
    ok(" OK " in lineas["prueba_a_pasa"] and " OK " in lineas["prueba_b_pasa_con_otro_final"], "«TODO BIEN» y «TODO OK» pasan")
    ok("FALLA" in lineas["prueba_c_falla"], "una que falla, falla")
    ok("SALTEADA" in lineas["prueba_d_saltea_entera"] and "FALLA" not in lineas["prueba_d_saltea_entera"], "una que se saltea entera sale como SALTEADA", lineas["prueba_d_saltea_entera"])
    ok("SALTEADA: falta el paquete que no existe" in s, "y dice por qué")
    ok("OK (1 parte salteada)" in lineas["prueba_e_pasa_saltando_una_parte"], "una que pasa saltando una parte lo dice", lineas["prueba_e_pasa_saltando_una_parte"])
    ok("FALLA" in lineas["prueba_f_sin_nada"], "una que no dice «TODO BIEN» ni «SALTEADA» es falla")
    ok("FALLA" in lineas["prueba_g_saltea_pero_falla"], "una que dice SALTEADA pero sale con error es falla, no salteo")
    resumen = s.strip().splitlines()[-1]
    ok(c == 1 and "FALLARON prueba_c_falla, prueba_f_sin_nada, prueba_g_saltea_pero_falla" in resumen and "prueba_d_saltea_entera" in resumen.split("SALTEADAS")[-1],
       "el resumen lista las fallas y, aparte, las salteadas; sale con 1", resumen)
    ok("prueba_d_saltea_entera" not in resumen.split("SALTEADAS")[0], "la salteada no entra en «FALLARON»")

    print("=== la salida entera de las que fallan ===")
    rutas = [l.split("la salida entera: ", 1)[1].strip() for l in s.splitlines() if "la salida entera: " in l]
    ok([os.path.basename(r) for r in rutas] == ["prueba_c_falla.txt", "prueba_f_sin_nada.txt", "prueba_g_saltea_pero_falla.txt"] and len({os.path.dirname(r) for r in rutas}) == 1,
       "cada falla dice donde quedo su salida, todas en la misma carpeta; las demas no guardan nada", str(rutas))
    entera = open(rutas[1], encoding="utf-8").read() if len(rutas) > 1 else ""
    ok("hola" in entera and "renglon 39" in entera and "por el otro lado, ñ" in entera, "y esta entera, con lo que salio por stderr", "%d letras" % len(entera))
    shutil.rmtree(os.path.dirname(rutas[0]), ignore_errors=True)

    print("=== sin fallas, con una salteada ===")
    for n in ("prueba_c_falla", "prueba_f_sin_nada", "prueba_g_saltea_pero_falla"):
        os.remove(os.path.join(tmp, n + ".py"))
    c, s = correr(tmp)
    resumen = s.strip().splitlines()[-1]
    ok("la salida entera" not in s, "sin fallas no guarda ninguna salida")
    ok(c == 0 and "SIN FALLAS;" in resumen and "SALTEADAS (no corrieron): prueba_d_saltea_entera" in resumen, "sin fallas sale con 0 y avisa lo que no corrió", resumen)
    print()
    print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), "; ".join(fallos)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
