# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las carpetas de partida del selector de archivos en la PC (motor/carpetas.py), sin ventana.

Uso:  python -I pruebas/prueba_carpetas.py

En Windows se comprueba contra la PC de verdad (que estén las carpetas del usuario y los discos, y ninguna unidad de red); en
Linux, contra una carpeta personal armada para la prueba, con ~/.config/user-dirs.dirs en castellano. Lo del otro sistema se
anota como «no corre acá».
"""

import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
TMP = tempfile.mkdtemp(prefix="prueba-carpetas-")

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def main():
    if os.name == "nt":
        from motor import carpetas
        from motor.proyecto import es_ruta_de_red
        lista = carpetas.de_partida()
        nombres = [n for n, _ in lista]
        print("  DATO  " + str(lista))
        ok(all(os.path.isdir(r) for _, r in lista), "cada carpeta de partida existe")
        ok(not any(es_ruta_de_red(r) for _, r in lista), "ninguna es de red")
        ok("Documentos" in nombres and "Descargas" in nombres, "están las del usuario que da Windows (Documentos, Descargas)", str(nombres))
        ok(any(len(n) >= 2 and n[1] == ":" for n in nombres), "y los discos, con su letra", str(nombres))
        ok(len({os.path.normcase(r) for _, r in lista}) == len(lista), "sin repetir")
        conmas = carpetas.de_partida([("Carpeta del proyecto", TMP), ("No existe", os.path.join(TMP, "nada")), ("Vacía", "")])
        ok(("Carpeta del proyecto" in [n for n, _ in conmas]) and "No existe" not in [n for n, _ in conmas], "las de más se suman si existen")
        ok(carpetas._carpeta_conocida("00000000-0000-0000-0000-000000000000") is None, "una carpeta conocida que no existe da None, no falla")
    # la parte de Linux (user-dirs.dirs en castellano) se corre en cualquier sistema: lee archivos y no llama a nada del sistema
    casa = os.path.join(TMP, "casa")
    for d in ("Escritorio", "Vídeos", "Descargas", "Música"):
        os.makedirs(os.path.join(casa, d))
    os.makedirs(os.path.join(casa, ".config"))
    with open(os.path.join(casa, ".config", "user-dirs.dirs"), "w", encoding="utf-8") as f:
        f.write('# comentario\nXDG_DESKTOP_DIR="$HOME/Escritorio"\nXDG_VIDEOS_DIR="$HOME/Vídeos"\nXDG_DOWNLOAD_DIR="$HOME/Descargas"\n'
                'XDG_MUSIC_DIR="$HOME/Música"\nXDG_PICTURES_DIR="$HOME/Imágenes"\nXDG_DOCUMENTS_DIR="$HOME"\nXDG_RARO="no es ruta"\n')
    os.environ["HOME"] = casa
    os.environ["USERPROFILE"] = casa
    os.environ.pop("XDG_CONFIG_HOME", None)
    from motor import carpetas
    lista = carpetas._linux()
    nombres = [n for n, _ in lista]
    ok(nombres[0] == "Carpeta personal", "Linux: la carpeta personal va primero", str(nombres))
    ok(set(nombres) >= {"Escritorio", "Videos", "Descargas", "Música"}, "las del usuario, aunque se llamen «Vídeos» en el disco", str(nombres))
    ok("Imágenes" not in [n for n, _ in carpetas.de_partida() if os.name != "nt"] and "Documentos" not in nombres,
       "una que es la personal misma no se repite")
    ok(os.path.basename(dict(lista)["Videos"]) == "Vídeos", "y la ruta es la real, con su nombre")
    ok(carpetas._user_dirs(os.path.join(TMP, "no-hay")) == {}, "sin user-dirs.dirs no falla")
    print("  (lo de Windows no corre en este sistema)" if os.name != "nt" else "  (los discos y las carpetas conocidas de Linux no corren en Windows; sí su lector de user-dirs.dirs)")


try:
    main()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print()
print("TODO BIEN" if not fallos else "FALLARON: " + ", ".join(fallos))
sys.exit(1 if fallos else 0)
