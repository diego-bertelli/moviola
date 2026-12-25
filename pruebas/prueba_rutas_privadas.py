# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El paquete de Windows no puede llevar la carpeta personal de quien lo arma: que archivos no viajan, y que se detecte una ruta en
cualquiera de sus formas. No arma ningun paquete: anda en cualquier sistema."""

import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import construir_portatil as cp

FALLAS = 0


def ok(cond, texto, detalle=""):
    global FALLAS
    if cond:
        print("  OK    " + texto)
    else:
        FALLAS += 1
        print("  FALLA " + texto + ("  [" + detalle + "]" if detalle else ""))


def main():
    print("=== que archivos de un paquete viajan ===")
    no = ["ctranslate2-4.6.dist-info/direct_url.json", "ctranslate2-4.6.dist-info\\direct_url.json", "../../Scripts/f2py.exe", "av/__pycache__/a.cpython-313.pyc",
          "av\\__pycache__\\a.txt", "av/a.pyc", "x/y.pdb", "x/y.lib"]
    si = ["av/__init__.py", "av/_core.pyd", "av-14.dist-info/RECORD", "av-14.dist-info/METADATA", "av-14.dist-info/licenses/LICENSE", "x/direct_url.py"]
    ok(not any(cp.viaja(x) for x in no), "no viajan: direct_url.json, lo de afuera de la carpeta, lo compilado y lo de depurar", str([x for x in no if cp.viaja(x)]))
    ok(all(cp.viaja(x) for x in si), "si viajan: el codigo, las bibliotecas, los datos del paquete y su licencia", str([x for x in si if not cp.viaja(x)]))

    print("=== rutas con el usuario adentro ===")
    d = tempfile.mkdtemp(prefix="prueba-privadas-")
    try:
        def escribir(nombre, datos):
            os.makedirs(os.path.dirname(os.path.join(d, nombre)), exist_ok=True)
            with open(os.path.join(d, nombre), "wb") as f:
                f.write(datos)
        malos = {"a/direct_url.json": json.dumps({"url": "file:///C:/Users/Ana/Downloads/x.whl"}).encode(), "b.json": json.dumps({"r": "C:\\Users\\ana\\x"}).encode(),
                 "c.txt": b"C:\\Users\\ANA", "d.bin": b"\0\1\2" + "C:\\Users\\ana\\y".encode("utf-16-le") + b"\xff", "e.txt": b"r=C%3A%5CUsers%5Cana%5Cz", "f.txt": b"C%3A%2FUsers%2Fana%2Fz"}
        buenos = {"g.txt": b"Ana Perez, github.com/ana, ana@ejemplo.com", "h.txt": b"C:\\Users\\anabel\\x", "i.bin": "C:\\Users\\anabel".encode("utf-16-le"),
                  "j.txt": b"C:\\Users\\runneradmin\\x", "k.txt": b""}
        for n, x in list(malos.items()) + list(buenos.items()):
            escribir(n, x)
        r = cp.rutas_privadas(d, "C:\\Users\\Ana")
        ok(r == sorted(malos), "encuentra la ruta escrita de seis maneras, y no se confunde con un nombre parecido", str(r))
        ok(cp.rutas_privadas(d, "D:\\Gente\\beto") == [], "con otra carpeta personal no encuentra nada")
        escribir("l.txt", b"cache en /home/ana/.cache")
        ok(cp.rutas_privadas(d, "/home/ana") == ["l.txt"], "sirve tambien para una carpeta personal de Linux")
    finally:
        shutil.rmtree(d, ignore_errors=True)

    print("=== lo que se reparte del repositorio ===")
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = tempfile.mkdtemp(prefix="prueba-privadas-")
    try:
        for carpeta in ("api", "motor", "web", "aerografo", "instalador"):          # copiado como lo copia el armado: sin lo compilado, que si la lleva
            cp.copiar_arbol(os.path.join(aqui, carpeta), os.path.join(d, carpeta))
            r = cp.rutas_privadas(os.path.join(d, carpeta))
            ok(not r, "%s: sin la carpeta personal de esta PC" % carpeta, str(r[:5]))
    finally:
        shutil.rmtree(d, ignore_errors=True)

    print()
    print("TODO BIEN" if not FALLAS else "%d FALLAS" % FALLAS)
    sys.exit(1 if FALLAS else 0)


if __name__ == "__main__":
    main()
