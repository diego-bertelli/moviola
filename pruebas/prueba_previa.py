# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La vista previa corta (motor/previa.py): lo que muestra tiene que ser lo mismo que sale al exportar.

Uso:  python -I -X utf8 pruebas/prueba_previa.py

Arma proyectos con cortes, velocidad, al revés, fundidos, transición, texto con «desde/hasta», zoom lento y claves; exporta cada uno
entero y pide muestras desde varios momentos. Cuadro por cuadro, la imagen de la muestra tiene que ser la de la exportación completa en
ese mismo momento. El audio se compara por su nivel, y un efecto de sonido se tiene que oír en la muestra: la pantalla lo promete.
"""
import os
import shutil
import sys
import tempfile

import av
from PIL import ImageChops, ImageStat

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import prueba_exportar as ex  # noqa: E402
from motor import exportar, previa  # noqa: E402

FPS = 30
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def imagenes(ruta):
    with av.open(ruta) as c:
        return [f.to_image().convert("L").resize((160, 90)) for f in c.decode(c.streams.video[0])]


def distancia(a, b):
    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]


def clip(p, i):
    return p.pistas[0]["clips"][i]


def comparar(nombre, p, momentos, trabajo, tope=3.0):
    entero = exportar.exportar(p, os.path.join(trabajo, "e-" + nombre), "entero")
    cuadros = imagenes(entero["archivo"])
    antes = p.versiones()
    for t in momentos:
        copia, referencia, desde, hasta = previa.recortar(p, t)
        r = exportar.exportar(copia, os.path.join(trabajo, "p-%s-%d" % (nombre, int(t * 100))), "previa",
                              previa={"referencia": referencia, "alto": 540})
        muestra = imagenes(r["archivo"])
        n0, m0 = int(round(desde * FPS)), int(round(min(t, p.duracion()) * FPS))
        largo = int(round((hasta - desde) * FPS))
        difs = [distancia(muestra[n0 + k], cuadros[m0 + k]) for k in range(largo)
                if n0 + k < len(muestra) and m0 + k < len(cuadros)]
        ok(len(difs) >= largo - 1 and largo > 0 and max(difs) <= tope,
           "%s desde %.1f s: %d cuadros iguales a los de la exportación completa" % (nombre, t, len(difs)),
           "peor %.1f (tope %.1f), render de %.1f s" % (max(difs) if difs else 999, tope, r["duracion"]))
    ok(p.versiones() == antes, "%s: pedir muestras no cambia el proyecto" % nombre)


def main():
    trabajo = tempfile.mkdtemp(prefix="previa-")
    try:
        video = ex.crear_fuente(os.path.join(trabajo, "fuente.mp4"), dur=20, fps=FPS)

        p, _, _ = ex.armar(video)
        p.dividir(7.0)
        p.borrar_rango(3.0, 5.0)
        comparar("cortes", p, [0.0, 2.0, 9.0], trabajo)
        copia, _, desde, hasta = previa.recortar(p, 9.0)
        ok(copia.duracion() <= 5.2, "la muestra de un clip largo renderiza solo el tramo pedido", "%.2f s" % copia.duracion())

        p, _, _ = ex.armar(video)
        p.dividir(10.0)
        p.velocidad(clip(p, 0)["grupo"], 2.0)
        p.reversa(clip(p, 1)["grupo"])
        comparar("velocidad-reversa", p, [1.0, 3.5, 8.0], trabajo)

        p, _, _ = ex.armar(video)
        p.dividir(10.0)
        p.fade(clip(p, 0)["id"], "in", 2.0)
        p.fade(clip(p, 1)["id"], "out", 2.0)
        p.poner_transicion(clip(p, 1)["grupo"], "disolver", 2.0)
        comparar("fundidos-transicion", p, [1.0, 9.5, 14.0], trabajo)

        p, _, _ = ex.armar(video)
        cid = clip(p, 0)["id"]
        p.agregar_efecto(cid, "texto", {"texto": "HOLA", "desde": 6.0, "hasta": 9.0, "tamano": 20})
        eid = p.agregar_efecto(cid, "color_basico", {})
        p.clave_poner(cid, eid, "brillo", 0.0, -0.3)
        p.clave_poner(cid, eid, "brillo", 20.0, 0.3)
        comparar("texto-y-claves", p, [4.5, 8.0, 12.0], trabajo)

        p, _, _ = ex.armar(video)
        p.agregar_efecto(clip(p, 0)["id"], "zoom_lento", {"zoom": 1.6})
        comparar("zoom", p, [8.0, 15.0], trabajo)

        p, _, _ = ex.armar(video)
        cid = clip(p, 0)["id"]
        ok(previa.estimar_ia(previa.recortar(p, 2.0)[0]) == 0, "sin efectos de IA no hay nada que avisar")
        eid = p.agregar_efecto(cid, "quitar_fondo_ia", {})
        con_fondo = previa.estimar_ia(previa.recortar(p, 2.0)[0])
        ok(5 < con_fondo < 60, "quitar el fondo: estima algo para 5 s de video", "%.1f s" % con_fondo)
        p.agregar_efecto(cid, "mejorar_resolucion", {"escala": "2"})
        muestra = previa.recortar(p, 2.0)[0]
        ok(muestra.sin_agrandar and not any(e["tipo"] == "mejorar_resolucion" for c in muestra.pistas[0]["clips"] for e in c["efectos"]),
           "la muestra sale sin «Agrandar resolución» y lo avisa")
        ok(abs(previa.estimar_ia(muestra) - con_fondo) < 0.01, "y no cuenta para la demora")
        ok(any(e["tipo"] == "mejorar_resolucion" for e in clip(p, 0)["efectos"]), "el proyecto conserva el efecto")

        for tipo, piso, techo in (("separar_voz", 8, 20), ("limpiar_voz", 0.1, 2)):
            p, _, _ = ex.armar(video)
            audio = next(c for x in p.pistas if x["tipo"] == "audio" for c in x["clips"])
            p.agregar_efecto(audio["id"], tipo, {})
            seg = previa.estimar_ia(previa.recortar(p, 2.0)[0])
            ok(piso < seg < techo, "%s avisa (está en la pista de audio)" % tipo, "%.1f s" % seg)

        grave = os.path.join(trabajo, "grave.mp4")
        ex.ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=320x180:r=30:d=8", "-f", "lavfi", "-i", "sine=f=60:d=8:r=48000", "-c:v", "libx264", "-c:a", "aac", "-shortest", grave)
        niveles = []
        for con in (False, True):
            p, _, _ = ex.armar(grave)
            if con:
                p.agregar_efecto(next(c for x in p.pistas if x["tipo"] == "audio" for c in x["clips"])["id"], "pasa_altos", {"frecuencia": 400})
            copia, referencia, desde, hasta = previa.recortar(p, 2.0)
            r = exportar.exportar(copia, os.path.join(trabajo, "graves-%d" % con), "previa", previa={"referencia": referencia, "alto": 540})
            niveles.append(ex.goertzel(ex.muestras(r["archivo"]), 1.0, 3.0, 60))
        ok(niveles[0] > 5 * niveles[1] > 0, "un efecto de sonido («Quitar graves») se oye en la muestra", "%.4f sin el efecto, %.4f con él" % tuple(niveles))

        p, _, _ = ex.armar(video)
        p.subtitulos["palabras"] = [{"id": i, "inicio": float(i), "fin": i + 0.5, "texto": "x"} for i in (1, 12)]
        p.subtitulos["frases"] = [{"inicio": 1.0, "fin": 1.5, "texto": "x", "palabras": [1]}, {"inicio": 12.0, "fin": 12.5, "texto": "x", "palabras": [12]}]
        ok([w["id"] for w in previa.recortar(p, 11.0)[0].subtitulos["palabras"]] == [12], "solo viajan las palabras de las frases del tramo")

        copia, referencia, desde, hasta = previa.recortar(p, 20.0)
        ok(3.9 < copia.duracion() and hasta - desde > 4.9, "con el cursor al final muestra los últimos segundos", "%.2f a %.2f" % (desde, hasta))
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
    print("\n" + ("TODO BIEN" if not fallos else "FALLAN %d: %s" % (len(fallos), "; ".join(fallos))))
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
