# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Arma la colección de proyectos de referencia: los .moviola y huellas.json que se guardan en esta carpeta.

Uso:  python -I -X utf8 pruebas/proyectos_referencia/generar.py

NO forma parte de la suite. Se corre a mano, una sola vez por formato de proyecto (hoy: «version 1»), y los archivos que deja se
suben al repositorio. La prueba (pruebas/prueba_proyectos_referencia.py) los abre tal como están: ese es el punto, que un cambio
futuro del formato (curvas en las claves, varias pistas) no rompa lo que ya se guardó. Si una prueba falla, NO se vuelve a correr esto
para hacerla pasar: se arregla el programa para que siga abriendo el proyecto viejo (o se escribe, aparte, cómo se migra).

Los medios (un video con el número de cada cuadro dibujado y una música) no se guardan: la prueba los hace de nuevo cada vez.
"""

import json
import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
PRUEBAS = os.path.dirname(AQUI)
sys.path.insert(0, os.path.dirname(PRUEBAS))
sys.path.insert(0, PRUEBAS)
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import prueba_exportar as ex  # noqa: E402
from motor import exportar  # noqa: E402
from motor.proyecto import Proyecto  # noqa: E402
from motor.video import Video  # noqa: E402

DUR = 6
FPS = 30


def medios(carpeta):
    """Los dos medios que usan todos los proyectos, en <carpeta>/medios/."""
    os.makedirs(os.path.join(carpeta, "medios"), exist_ok=True)
    video = ex.crear_fuente(os.path.join(carpeta, "medios", "fuente.mp4"), dur=DUR, fps=FPS)
    musica = ex.crear_musica(os.path.join(carpeta, "medios", "musica.mp3"), dur=DUR)
    return video, musica


def base(video, musica=None):
    with Video(video) as v:
        info, tiempos = v.info(), v.tabla_tiempos()
    p = Proyecto()
    fid = p.agregar_fuente(video, "video", info["duracion"], tiempos, info["pistas_audio"], inicio=info["inicio"])
    p.nuevo_desde_fuente(fid)
    return p


def grupo_de(p, indice):
    return [c for c in p.pistas[0]["clips"]][indice]["grupo"]


def proyecto_cortes(video, musica):
    p = base(video)
    p.dividir(2.0)
    p.dividir(4.0)
    p.borrar_rango(2.0, 4.0)                     # queda 0-2 y 2-4 (lo que era 4-6): 4 s
    return p


def proyecto_velocidad(video, musica):
    p = base(video)
    p.dividir(3.0)
    p.velocidad(grupo_de(p, 0), 2.0)             # 0-3 a doble: dura 1,5 s
    p.reversa(grupo_de(p, 1))                    # 3-6 al revés
    return p


def proyecto_claves(video, musica):
    p = base(video)
    cid = p.pistas[0]["clips"][0]["id"]
    eid = p.agregar_efecto(cid, "color_basico", {"brillo": 0.05})
    p.clave_poner(cid, eid, "brillo", 0.0, 0.0)
    p.clave_poner(cid, eid, "brillo", 2.0, 0.1)
    p.clave_poner(cid, eid, "brillo", 4.0, -0.1)
    fid = p.agregar_fuente(musica, "audio", float(DUR), None, 1)
    audio = p.agregar_audio(fid)
    cm = audio["id"] if isinstance(audio, dict) else audio
    p.volumen(cm, 0.5)
    p.clave_poner(cm, "", "volumen", 0.0, 1.0)
    p.clave_poner(cm, "", "volumen", 3.0, 0.2)
    return p


def proyecto_transicion(video, musica):
    p = base(video)
    p.dividir(3.0)
    p.poner_transicion(grupo_de(p, 1), "disolver", 1.0)
    return p


PROYECTOS = {"cortes": proyecto_cortes, "velocidad-reversa": proyecto_velocidad, "claves": proyecto_claves, "transicion": proyecto_transicion}


def viejo(p):
    """Como los guardaba una versión vieja: sin los campos que se sumaron después en cada clip (la carga les pone el valor de siempre)."""
    for pista in p["pistas"]:
        for c in pista["clips"]:
            for k in ("efectos", "transicion", "velocidad", "mantener_tono", "interpolar", "reversa", "curva_in", "curva_out", "color_fundido"):
                c.pop(k, None)
    return p


def guardar(p, ruta):
    """Guarda con rutas RELATIVAS (medios/...): sin nada de esta computadora adentro."""
    carpeta = os.path.dirname(ruta)
    for f in p.fuentes.values():
        f["ruta"] = os.path.relpath(f["ruta"], carpeta).replace(os.sep, "/")
    p.guardar(ruta)
    with open(ruta, encoding="utf-8") as f:
        d = json.load(f)
    for f in d["fuentes"].values():
        f["ruta_relativa"] = f["ruta"]
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write("\n")


def huella(p, carpeta):
    """Lo que tiene que dar siempre: la duración y el número de cuadro de la fuente que sale en cada cuadro exportado."""
    r = exportar.exportar(p, carpeta, "huella")
    codigos = ex.leer_codigos(r["archivo"])
    h = {"duracion": round(p.duracion(), 3), "cuadros": len(codigos), "codigos": codigos}
    if p.pistas[0]["clips"] and any(c.get("transicion") for c in p.pistas[0]["clips"]):
        h["ignorar"] = [60, 110]          # el fundido encadenado mezcla los dos codigos: ahi no se lee
    return h


def main():
    trabajo = tempfile.mkdtemp(prefix="referencia-")
    try:
        video, musica = medios(trabajo)
        huellas = {}
        for nombre, hacer in PROYECTOS.items():
            p = hacer(video, musica)
            assert not p.validar(), (nombre, p.validar())
            ruta = os.path.join(trabajo, nombre + ".moviola")
            salida = os.path.join(trabajo, "salida-" + nombre)
            huellas[nombre] = huella(p, salida)
            guardar(p, ruta)
            shutil.copyfile(ruta, os.path.join(AQUI, nombre + ".moviola"))
            print("  listo", nombre, huellas[nombre]["duracion"], "s", huellas[nombre]["cuadros"], "cuadros", flush=True)
        # el mismo de «cortes», sin los campos que se sumaron después: lo que escribía una versión vieja
        with open(os.path.join(AQUI, "cortes.moviola"), encoding="utf-8") as f:
            d = viejo(json.load(f))
        with open(os.path.join(AQUI, "cortes-formato-viejo.moviola"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
            f.write("\n")
        huellas["cortes-formato-viejo"] = huellas["cortes"]
        with open(os.path.join(AQUI, "huellas.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(huellas, f, ensure_ascii=False, indent=1)
            f.write("\n")
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)


if __name__ == "__main__":
    main()
