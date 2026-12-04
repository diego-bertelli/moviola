# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Exportar sin recodificar (motor/sin_recodificar.py), sin ventana.

Las fuentes tienen un cuadro clave por segundo (30 cuadros) y su número de cuadro dibujado como código de barras:
así se comprueba qué cuadros quedaron, que no se recodificó (el video copiado es idéntico, paquete por paquete) y
cuándo se rechaza (efectos, velocidad, música, huecos, archivos distintos...).

Uso:  python -I pruebas/prueba_sin_recodificar.py
"""

import hashlib
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import av  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import exportar as exp  # noqa: E402
from motor import sin_recodificar as copia  # noqa: E402

fallos = []
SALIDA = os.path.join(ex.TMP, "copias")


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def fuente(nombre, dur=10, w=640, h=360):
    cruda = ex.crear_fuente(os.path.join(ex.TMP, "cruda-" + nombre), dur=dur, w=w, h=h)
    ruta = os.path.join(ex.TMP, nombre)
    ex.ffmpeg("-i", cruda, "-c:v", "libx264", "-crf", "14", "-g", "30", "-keyint_min", "30", "-sc_threshold", "0", "-bf", "0",
              "-pix_fmt", "yuv420p", "-c:a", "copy", ruta)
    return ruta


def paquetes_video(ruta):
    """Huellas de los paquetes de video (para comprobar que se copiaron sin tocar)."""
    with av.open(ruta) as c:
        return [hashlib.sha1(bytes(pk)).hexdigest() for pk in c.demux(c.streams.video[0]) if pk.size]


def rechaza(p, texto, etiqueta):
    a = copia.analizar(p)
    ok(not a["posible"] and texto in a["motivo"], etiqueta, a["motivo"])


def main():
    a = fuente("a.mp4")
    b = fuente("b.mp4")
    otra = fuente("chica.mp4", w=320, h=180)

    print("=== 1. un tramo que empieza justo en un cuadro clave ===")
    p = ex.armar(a)[0]
    p.recortar_a(2.0, 5.0)
    an = copia.analizar(p)
    ok(an["posible"] and an["cortes"] == 0 and an["ext"] == ".mp4", "se puede, sin correr ningún corte", str(an))
    r = exp.exportar(p, SALIDA, "justo", perfil="copia")
    cod = ex.leer_codigos(r["archivo"])
    ok(cod[0] == 60 and cod[-1] == 149 and len(cod) == 90, "quedan exactamente los cuadros 60 a 149", "%s..%s (%d)" % (cod[:1], cod[-1:], len(cod)))
    orig = paquetes_video(a)
    copiados = paquetes_video(r["archivo"])
    # (a los cuadros clave ffmpeg les agrega la configuracion del codec, unos bytes; todos los demas son identicos)
    distintos = [i for i, (x, y) in enumerate(zip(copiados, orig[60:150])) if x != y]
    ok(len(copiados) == 90 and all(i % 30 == 0 for i in distintos), "y son los MISMOS datos del original: no se recodificó nada",
       "distintos: %s" % distintos)
    with av.open(r["archivo"]) as c:
        ok(len(c.streams.audio) == 1, "con su sonido")

    print("=== 2. un corte entre dos cuadros clave ===")
    p = ex.armar(a)[0]
    p.recortar_a(2.5, 5.0)
    an = copia.analizar(p)
    ok(an["posible"] and an["cortes"] == 1 and abs(an["adelanto_max"] - 0.5) < 0.02, "avisa que el corte arranca 0,5 s antes", str(an))
    r = exp.exportar(p, SALIDA, "adelanto", perfil="copia")
    cod = ex.leer_codigos(r["archivo"])
    ok(cod[0] == 60 and cod[-1] == 149 and abs(r["adelanto_max"] - 0.5) < 0.02, "empieza en el cuadro clave anterior (60) y termina donde se marcó",
       "%s..%s" % (cod[:1], cod[-1:]))

    print("=== 3. varios tramos y dos archivos grabados igual ===")
    p, fa, _ = ex.armar(a)
    p.borrar_rango(3.0, 6.0)                                 # quedan 0-3 y 6-10 de a
    with av.open(b) as c:
        dur_b = float(c.duration) / av.time_base
    import motor.video as mv
    with mv.Video(b) as v:
        info, tiempos = v.info(), v.tabla_tiempos()
    fb = p.agregar_fuente(b, "video", info["duracion"], tiempos, info["pistas_audio"], inicio=info["inicio"])
    p.insertar_fuente(fb)
    ok(copia.analizar(p)["posible"], "se puede pegar a.mp4 recortado y b.mp4")
    r = exp.exportar(p, SALIDA, "pegado", perfil="copia")
    cod = ex.leer_codigos(r["archivo"])
    esperado = list(range(0, 90)) + list(range(180, 300)) + list(range(0, int(round(dur_b * 30))))
    ok(cod == esperado, "los cuadros quedan en orden: a 0-89, a 180-299 y b entero", "%d cuadros (esperaba %d)" % (len(cod), len(esperado)))
    ok(abs(r["duracion"] - p.duracion()) < 0.1, "dura lo mismo que el proyecto", "%.2f / %.2f" % (r["duracion"], p.duracion()))

    print("=== 4. lo que no se puede ===")
    p = ex.armar(a)[0]
    cid = p.pista("V1")["clips"][0]["id"]
    p.agregar_efecto(cid, "color_basico", {"brillo": 0.1})
    rechaza(p, "efectos", "con un efecto de video")
    p = ex.armar(a)[0]
    p.velocidad(p.pista("V1")["clips"][0]["grupo"], 2.0)
    rechaza(p, "velocidad", "con otra velocidad")
    p = ex.armar(a)[0]
    p.fade(p.pista("V1")["clips"][0]["id"], "in", 1.0)
    rechaza(p, "fundidos", "con un fundido")
    p = ex.armar(a)[0]
    p.volumen(p.pista("A1")["clips"][0]["id"], 0.5)
    rechaza(p, "volumen", "con otro volumen")
    p = ex.armar(a)[0]
    ex.agregar_audio_archivo(p, ex.crear_musica(os.path.join(ex.TMP, "m.mp3"), 4))
    rechaza(p, "otra pista", "con música en otra pista")
    p = ex.armar(a)[0]
    with mv.Video(otra) as v:
        info, tiempos = v.info(), v.tabla_tiempos()
    fo = p.agregar_fuente(otra, "video", info["duracion"], tiempos, info["pistas_audio"], inicio=info["inicio"])
    p.insertar_fuente(fo)
    rechaza(p, "no están grabados igual", "con dos archivos de distinto tamaño")
    p = ex.armar(a)[0]
    try:
        exp.exportar(p, SALIDA, "vertical", formato="vertical", perfil="copia")
        ok(False, "rechaza pasar a vertical")
    except exp.ExportError as e:
        ok("tamaño original" in str(e), "rechaza pasar a vertical", str(e))
    try:
        exp.exportar(p, SALIDA, "normalizado", perfil="copia", normalizar=True)
        ok(False, "rechaza nivelar el volumen")
    except exp.ExportError as e:
        ok("volumen" in str(e), "rechaza nivelar el volumen", str(e))

    print("=== 5. con el sonido silenciado se copia solo la imagen ===")
    p = ex.armar(a)[0]
    p.silenciar("A1", True)
    r = exp.exportar(p, SALIDA, "mudo", perfil="copia")
    with av.open(r["archivo"]) as c:
        ok(len(c.streams.audio) == 0 and len(c.streams.video) == 1, "sale sin pista de sonido")
    restos = [x for x in os.listdir(SALIDA) if ".parcial" in x]
    ok(not restos, "no quedan archivos a medias", str(restos))

    print("=== 6. cómo lo ofrece la app al exportar ===")
    import app
    api = app.API()
    p = ex.armar(a)[0]
    p.recortar_a(2.5, 5.0)
    api.proyecto = p
    pf = next((x for x in api.exportar_opciones().get("perfiles", []) if x["clave"] == "copia"), None)
    ok(pf and pf["posible"] and pf["copia"] and "1 corte arranca hasta 0,50 s antes" in pf["nota"], "se ofrece y avisa el adelanto",
       pf and pf["nota"])
    p.agregar_efecto(p.pista("V1")["clips"][0]["id"], "color_basico", {"brillo": 0.1})
    pf = next((x for x in api.exportar_opciones().get("perfiles", []) if x["clave"] == "copia"), None)
    ok(pf and not pf["posible"] and pf["nota"].startswith("No se puede en este proyecto.") and "efectos" in pf["nota"],
       "con un efecto dice por qué no se puede", pf and pf["nota"])

    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
