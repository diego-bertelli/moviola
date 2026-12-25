# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Arma la colección de proyectos de referencia: los .moviola y huellas.json que se guardan en esta carpeta.

Uso:  python -I -X utf8 pruebas/proyectos_referencia/generar.py

NO forma parte de la suite. Se corre a mano cuando se suma un proyecto, y los archivos que deja se suben al repositorio. Un
proyecto que ya está guardado NO se vuelve a hacer: solo se arman los que faltan. La prueba (pruebas/prueba_proyectos_referencia.py) los abre tal como están: ese es el punto, que un cambio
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


def proyecto_musica(video, musica):
    """Sonido en varias pistas: música que baja cuando habla el video, otro audio que la pisa, un tramo mudo."""
    p = base(video)
    p.dividir(2.0)
    p.dividir(3.0)
    p.borrar_rango(2.0, 3.0)                     # queda de 5 s
    fid = p.agregar_fuente(musica, "audio", float(DUR), None, 1)
    cm = p.agregar_audio(fid, 0.5, 1.0, 5.0)
    p.fade(cm, "in", 1.0)
    p.fade(cm, "out", 1.0, "log")
    p.volumen(cm, 0.4)
    p.ducking(p.clip(cm)[0]["id"], True, 15)
    otro = p.agregar_audio(fid, 1.0, 0.0, 2.0)   # se pisa con la música: va a otra pista
    p.agregar_efecto(otro, "compresor", {})
    p.aplicar_a_tramo(0.5, 1.0, "silencio")
    return p


def proyecto_subtitulos(video, musica):
    """Lo que el proyecto guarda además de los clips: frases con sus palabras medidas, el estilo, un objeto seguido y el ritmo."""
    p = base(video)
    palabras = [{"texto": t, "inicio": a, "fin": b, "voz": a, "habla": b} for t, a, b in
                (("Hola,", 0.5, 0.9), ("¿qué", 1.0, 1.3), ("tal?", 1.3, 1.9), ("Segunda", 2.5, 3.0), ("frase", 3.1, 3.9))]
    p.subtitulos_poner([{"inicio": 0.5, "fin": 2.0, "texto": "Hola, ¿qué tal?", "palabras": [0, 1, 2]},
                        {"inicio": 2.5, "fin": 4.0, "texto": "Segunda frase", "palabras": [3, 4]}], palabras)
    p.subtitulos_estilo({"tamano": 8, "color": "amarillo", "caja": True, "karaoke": True, "posicion": "arriba"})
    p.subtitulos_al_dia()
    fid = next(iter(p.fuentes))
    p.objeto_poner(fid, {"s": 1.0, "puntos": [[0.5, 0.5, True]]}, [[0.0, 0.4, 0.4, 0.6, 0.6], [1.0, 0.45, 0.4, 0.65, 0.6], [2.0]], 5, "La pelota")
    p.ritmo_poner(fid, [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5])
    return p


# dónde va el recuadro del proyecto «dos-pistas»: (x0, y0, ancho, alto) en la imagen de 640 x 360, y en qué cuadros se lee
RECUADRO = {"caja": [0, 0, 256, 144], "desde": 30, "hasta": 90}


def proyecto_dos_pistas(video, musica):
    """Formato 4: un video encima de otro. En V2, un tramo del mismo archivo en un recuadro arriba a la izquierda (con un fundido
    de salida); en V3, otro más chico abajo a la derecha, con claves de opacidad y de lugar; y música. Ninguno tapa el centro
    de la imagen: el número de cuadro de la principal se sigue leyendo, y el del recuadro de V2 se lee adentro del recuadro."""
    from motor.proyecto import CAPA
    p = base(video)
    p.borrar_rango(3.0, 4.0)                     # la principal queda de 5 s, en dos clips
    fid = next(iter(p.fuentes))
    a = p.poner_encima(fid, 1.0)                 # V2: de 1 a 3,5, desde el primer cuadro del archivo
    p.recortar_borde(a["grupo"], "fin", 3.5)
    p.capa_cambiar(a["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 0})
    p.fade(a["clip"], "out", 0.5)
    b = p.poner_encima(fid, 2.0)                 # se pisa con el otro: va a V3, de 2 a 4,5
    p.recortar_borde(b["grupo"], "fin", 4.5)
    p.capa_cambiar(b["clip"], {"modo": "recuadro", "posicion": "libre", "tamano": 20, "x": 100.0, "y": 100.0})
    p.clave_poner(b["clip"], CAPA, "opacidad", 2.0, 0.3, "suave")     # la curva va en la clave de la que SALE el tramo
    p.clave_poner(b["clip"], CAPA, "opacidad", 3.0, 1.0)
    p.clave_poner(b["clip"], CAPA, "x", 3.0, 100.0)
    p.clave_poner(b["clip"], CAPA, "x", 4.5, 70.0)
    p.volumen(next(c["id"] for x in p.pistas if x["tipo"] == "audio" for c in x["clips"] if c["grupo"] == b["grupo"]), 0.0)
    fm = p.agregar_fuente(musica, "audio", float(DUR), None, 1)
    p.agregar_audio(fm, 0.0, 0.0, 5.0)
    return p


def proyecto_en_negro(video, musica):
    """Formato 5: tramos en negro en la pista principal. Un clip que paso a V2 (su lugar abajo quedo en negro), un hueco donde no se
    ve nada, otro donde sigue el sonido, y la musica, que baja con la voz de las dos lineas."""
    p = base(video)
    for t in (1.0, 2.0, 3.0, 4.0, 5.0):
        p.dividir(t)
    g = [c["grupo"] for c in p.pista("V1")["clips"]]
    p.pasar_arriba(g[1])                         # de 1 a 2 se ve lo mismo, pero en V2
    p.dejar_en_negro(g[2])                       # de 2 a 3, negro y callado
    p.dejar_en_negro(g[4], "imagen")             # de 4 a 5, negro con su sonido
    fm = p.agregar_fuente(musica, "audio", float(DUR), None, 1)
    p.agregar_audio(fm, 0.0, 0.0, 6.0)
    p.ducking(next(x["id"] for x in p.pistas if any(c["fuente"] == fm for c in x["clips"])), True, 12)
    return p


def proyecto_entre_pistas(video, musica):
    """Formato 5, sin huecos: un video de encima, en el recuadro de RECUADRO, que entra con una transicion (de 0 a 1) y sale con otra (de 3
    a 3,5). Entre las dos se ve entero, y ahi se lee su numero de cuadro."""
    p = base(video)
    a = p.poner_encima(next(iter(p.fuentes)), 0.0)
    p.recortar_borde(a["grupo"], "fin", 3.5)
    p.capa_cambiar(a["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 0})
    p.poner_transicion(a["grupo"], "circulo", 1.0)
    p.poner_transicion(a["grupo"], "fundido_negro", 0.5, "out")
    return p


PROYECTOS = {"cortes": proyecto_cortes, "velocidad-reversa": proyecto_velocidad, "claves": proyecto_claves, "transicion": proyecto_transicion,
             # sumados antes de empezar las pistas de video de arriba (2.0), guardados con la 1.7
             "musica": proyecto_musica, "subtitulos": proyecto_subtitulos,
             # el primero del formato 4 (un video encima de otro), guardado con el motor de la 2.0
             "dos-pistas": proyecto_dos_pistas,
             # el primero del formato 5 (tramos en negro en la pista principal), guardado con el motor de la 2.1
             "en-negro": proyecto_en_negro,
             # y el primero con transiciones en un video de encima, que tambien es del formato 5
             "entre-pistas": proyecto_entre_pistas}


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
    if any(c.get("capa", {}).get("params", {}).get("modo") == "recuadro" for x in p.pistas if x["id"] == "V2" for c in x["clips"]):
        # un video encima de otro: además, el número de cuadro que se lee ADENTRO del recuadro de V2 mientras se ve entero
        x0, y0, w, alto = RECUADRO["caja"]
        adentro = ex.leer_codigos(r["archivo"], lambda x, y: (x0 + x * w / 640.0, y0 + y * alto / 360.0))
        h["recuadro"] = dict(RECUADRO, codigos=adentro[RECUADRO["desde"]:RECUADRO["hasta"]])
    return h


def main():
    trabajo = tempfile.mkdtemp(prefix="referencia-")
    try:
        video, musica = medios(trabajo)
        huellas = {}
        if os.path.isfile(os.path.join(AQUI, "huellas.json")):
            with open(os.path.join(AQUI, "huellas.json"), encoding="utf-8") as f:
                huellas = json.load(f)
        for nombre, hacer in PROYECTOS.items():
            if os.path.isfile(os.path.join(AQUI, nombre + ".moviola")):
                print("  ya está", nombre, "(no se toca)", flush=True)      # lo guardado no se vuelve a hacer: ver la nota de arriba
                continue
            p = hacer(video, musica)
            assert not p.validar(), (nombre, p.validar())
            ruta = os.path.join(trabajo, nombre + ".moviola")
            salida = os.path.join(trabajo, "salida-" + nombre)
            huellas[nombre] = huella(p, salida)
            guardar(p, ruta)
            shutil.copyfile(ruta, os.path.join(AQUI, nombre + ".moviola"))
            print("  listo", nombre, huellas[nombre]["duracion"], "s", huellas[nombre]["cuadros"], "cuadros", flush=True)
        # el mismo de «cortes», sin los campos que se sumaron después: lo que escribía una versión vieja
        if not os.path.isfile(os.path.join(AQUI, "cortes-formato-viejo.moviola")):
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
