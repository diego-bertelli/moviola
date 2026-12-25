# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Montar entre pistas, en el modelo (motor/proyecto.py). Sin ffmpeg ni interfaz.

Uso:  python -I pruebas/prueba_negro.py

  - dejar en negro un pedazo de la pista principal (con su sonido o solo la imagen), y cerrar el hueco;
  - al lado del negro, tirar de un borde o soltar un clip no corre nada;
  - pasar un clip de la principal a una pista de arriba y al revés, con su sonido;
  - la voz es la de A1 y, donde A1 no tiene sonido, la de los videos de encima: los subtítulos la siguen;
  - PROPIEDADES: secuencias al azar con las operaciones de siempre y las nuevas. Un hueco aparece solo si se lo pide, y mientras los
    subtítulos digan que están al día, cada palabra está donde se la dice.
"""

import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

from motor import efectos  # noqa: E402
from motor.proyecto import CAPA, HUECO_MINIMO, TOL, ErrorEdicion, Proyecto, hay_huecos, restar_tramos, revisar_datos, version_de  # noqa: E402
from prueba_proyecto import cfr, estado, vfr  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def da_error(f, *a, **k):
    try:
        f(*a, **k)
    except ErrorEdicion as e:
        return str(e)
    return None


def armar(cortes=(), tiempos=None, dur=10.0):
    """Un proyecto con un video principal de 10 s a 30 por segundo cortado en `cortes`; en el panel, otro de 4 s a 25 (con audio), uno
    de 3 s a 24 sin audio y una música de 60 s."""
    p = Proyecto()
    fid = p.agregar_fuente("x.mp4", "video", dur, tiempos or cfr(300, 30.0), 1)
    p.nuevo_desde_fuente(fid)
    otro = p.agregar_fuente("otro.mp4", "video", 4.0, cfr(100, 25.0), 1)
    mudo = p.agregar_fuente("mudo.mp4", "video", 3.0, cfr(72, 24.0), 0)
    musica = p.agregar_fuente("m.mp3", "audio", 60.0, None, 1)
    for t in cortes:
        p.dividir(t)
    return p, fid, otro, mudo, musica


def clips(p, pid):
    return next((x["clips"] for x in p.pistas if x["id"] == pid), [])


def tramos(p, pid):
    return [(round(c["inicio"], 4), round(p.fin(c), 4)) for c in clips(p, pid)]


def grupo(p, pid, i):
    return clips(p, pid)[i]["grupo"]


def palabras(p, tiempos):
    """Pone subtítulos con una palabra de 0,2 s en cada uno de esos segundos."""
    ws = [{"texto": "p%d" % i, "inicio": t, "fin": t + 0.2, "voz": t, "habla": t + 0.2} for i, t in enumerate(tiempos)]
    p.subtitulos_poner([{"inicio": w["inicio"], "fin": w["fin"], "texto": w["texto"], "palabras": [i]} for i, w in enumerate(ws)], ws)


def dichas(p):
    return [w["texto"] for w in p.subtitulos["palabras"]]


def parte_negro():
    print("=== 1. dejar en negro ===")
    p, _, otro, _, musica = armar((3.0, 6.0))
    p.agregar_audio(musica, 0.0, 0.0, 10.0)
    p.poner_encima(otro, 3.5)
    ok(version_de(p.pistas) == 4 and p.huecos() == [], "(sin huecos, el proyecto sigue siendo de versión 4)")
    r = p.dejar_en_negro(grupo(p, "V1", 1))
    ok(tramos(p, "V1") == [(0.0, 3.0), (6.0, 10.0)] == tramos(p, "A1") and p.huecos() == [(3.0, 6.0)] and not p.validar(), "saca el clip y su sonido, y no corre nada", str(r))
    ok(tramos(p, "V2") == [(3.5, 7.5)] and tramos(p, "A2") == [(0.0, 10.0)] and (r["desde"], r["hasta"], r["al_final"]) == (3.0, 6.0, False), "la música y lo de encima quedan donde estaban")
    ok(version_de(p.pistas) == 5 and revisar_datos(p.a_dict()) is None and revisar_datos(dict(p.a_dict(), version=6)) is not None,
       "un proyecto con un hueco es de versión 5: una Moviola anterior dice que es de otra versión, en vez de saltearse el negro")
    p.deshacer()
    ok(p.huecos() == [] and version_de(p.pistas) == 4, "deshacer lo devuelve")
    r = p.dejar_en_negro(grupo(p, "V1", 1), "imagen")
    ok(tramos(p, "V1") == [(0.0, 3.0), (6.0, 10.0)] and tramos(p, "A1") == [(0.0, 3.0), (3.0, 6.0), (6.0, 10.0)] and not p.validar(), "«imagen»: el sonido sigue")
    solo = grupo(p, "A1", 1)
    r = p.borrar_grupo(solo)
    ok(tramos(p, "A1") == [(0.0, 3.0), (6.0, 10.0)] and p.huecos() == [(3.0, 6.0)] and tramos(p, "V2") == [(3.5, 7.5)] and r["duracion"] == 0.0,
       "borrar ese sonido que quedó solo no cierra el hueco ni se lleva el video de encima")
    # por tramo
    p, *_ = armar()
    r = p.dejar_en_negro_rango(2.013, 4.52)
    ok(tramos(p, "V1") == [(0.0, 2.0), (4.5333, 10.0)] == tramos(p, "A1") and not p.validar(), "un tramo: los bordes caen en un cuadro", str(r))
    ok("ya está en negro" in (da_error(p.dejar_en_negro_rango, 2.5, 4.0) or ""), "lo que ya está en negro no se puede volver a sacar")
    r = p.dejar_en_negro_rango(1.0, 6.0)
    ok(p.huecos() == [(1.0, 6.0)] and not p.validar(), "agrandarlo por los dos lados deja uno solo", str(p.huecos()))
    r = p.dejar_en_negro_rango(0.0, 0.5)
    ok(p.huecos() == [(0.0, 0.5), (1.0, 6.0)] and not p.validar() and hay_huecos(p.pistas), "el principio también puede quedar en negro", str(p.huecos()))
    # el final, y todo
    p, _, otro, _, _ = armar((3.0, 6.0))
    r = p.dejar_en_negro(grupo(p, "V1", 2))
    ok(r["al_final"] and p.huecos() == [] and p.duracion() == 6.0 and version_de(p.pistas) == 1, "lo último de la película no queda en negro: termina antes, y se avisa", str(r))
    p.deshacer()
    e = da_error(p.dejar_en_negro, grupo(p, "V1", 2), "imagen")
    ok("foto negra" in (e or "") and len(clips(p, "V1")) == 3, "y sacar solo la imagen del final no se puede: ese sonido no saldría", str(e))
    p, *_ = armar()
    ok("lo único que se ve" in (da_error(p.dejar_en_negro, grupo(p, "V1", 0)) or "") and tramos(p, "V1") == [(0.0, 10.0)], "todo en negro, sin nada encima, no se puede")
    p.poner_encima(p.agregar_fuente("o.mp4", "video", 4.0, cfr(100, 25.0), 1), 2.0)
    p.dejar_en_negro(grupo(p, "V1", 0))
    ok(tramos(p, "V1") == [] and tramos(p, "V2") == [(2.0, 6.0)] and not p.validar() and version_de(p.pistas) == 4, "con un video encima, sí: la principal queda vacía")
    # las transiciones de al lado
    p, *_ = armar((3.0, 6.0))
    p.borrar_rango(2.5, 3.0), p.borrar_rango(5.0, 5.5)
    g = [c["grupo"] for c in clips(p, "V1")]
    p.poner_transicion(g[1], "disolver", 0.5), p.poner_transicion(g[2], "disolver", 0.5)
    p.dejar_en_negro(g[1])
    ok(all(not c.get("transicion") for c in clips(p, "V1") + clips(p, "A1")) and not p.validar(), "las transiciones que tenía a los lados se van")
    # errores
    p, _, otro, _, musica = armar((5.0,))
    m = p.agregar_audio(musica, 0.0, 0.0, 5.0)
    r = p.poner_encima(otro, 1.0)
    antes = estado(p)
    ok(all(da_error(f, *a) for f, a in ((p.dejar_en_negro, (r["grupo"],)), (p.dejar_en_negro, (p.clip(m)[1]["grupo"],)), (p.dejar_en_negro, ("g99",)),
                                        (p.dejar_en_negro, (grupo(p, "V1", 0), "sonido")), (p.dejar_en_negro_rango, (2.0, 2.0)))) and estado(p) == antes,
       "lo de encima, un audio suelto, un clip que no está, otra cosa que sacar o un tramo sin duración: error limpio")


def parte_cerrar():
    print("=== 2. cerrar el hueco ===")
    p, _, otro, _, musica = armar((3.0, 6.0))
    p.agregar_audio(musica, 0.0, 0.0, 10.0)
    p.dejar_en_negro(grupo(p, "V1", 1))
    p.poner_encima(otro, 6.5)
    r = p.cerrar_hueco(4.0)
    ok(tramos(p, "V1") == [(0.0, 3.0), (3.0, 7.0)] == tramos(p, "A1") and tramos(p, "V2") == [(3.5, 7.5)] and tramos(p, "A2") == [(0.0, 3.0), (3.0, 7.0)] and not p.validar(),
       "corre todo lo que sigue, en todas las pistas, y la música se corta", str(r))
    p.deshacer()
    p.mover_clip(clips(p, "V2")[0]["id"], 2.0)
    ok("video de encima" in (da_error(p.cerrar_hueco, 4.0) or "") and p.huecos() == [(3.0, 6.0)], "si hay un video encima no se cierra: se lo llevaría")
    p.eliminar_clip(clips(p, "V2")[0]["id"])
    ok(da_error(p.cerrar_hueco, 2.0) and da_error(p.cerrar_hueco, 6.0) and da_error(p.cerrar_hueco, float("nan")) and da_error(p.cerrar_hueco, "4"), "donde no hay negro no hay nada que cerrar")
    p, *_ = armar((3.0, 6.0))
    p.dejar_en_negro(grupo(p, "V1", 1), "imagen")
    ok("sigue el sonido" in (da_error(p.cerrar_hueco, 4.0) or ""), "si ahí sigue la voz tampoco: se cortaría")


def parte_bordes():
    print("=== 3. al lado del negro no se corre nada ===")
    p, _, otro, _, musica = armar((3.0, 6.0))
    m = p.agregar_audio(musica, 7.0, 0.0, 2.0)
    p.dejar_en_negro(grupo(p, "V1", 1))
    p.recortar_borde(grupo(p, "V1", 0), "fin", 4.0)
    ok(tramos(p, "V1") == [(0.0, 4.0), (6.0, 10.0)] == tramos(p, "A1") and p.clip(m)[1]["inicio"] == 7.0 and not p.validar(), "alargar el de antes usa el negro", str(tramos(p, "V1")))
    p.recortar_borde(grupo(p, "V1", 0), "fin", 9.0)
    ok(tramos(p, "V1") == [(0.0, 6.0), (6.0, 10.0)] and p.huecos() == [] and version_de(p.pistas) == 1, "y se para donde empieza el otro clip", str(tramos(p, "V1")))
    p.deshacer()
    p.recortar_borde(grupo(p, "V1", 0), "fin", 2.0)
    ok(tramos(p, "V1") == [(0.0, 2.0), (6.0, 10.0)] and p.clip(m)[1]["inicio"] == 7.0, "acortarlo agranda el negro")
    p.recortar_borde(grupo(p, "V1", 1), "inicio", 5.0)
    ok(tramos(p, "V1") == [(0.0, 2.0), (5.0, 10.0)] == tramos(p, "A1") and abs(clips(p, "V1")[1]["desde"] - 5.0) < TOL and not p.validar(),
       "el de después, por su principio: lo que se ve en cada segundo sigue siendo lo mismo", str(tramos(p, "V1")))
    p.recortar_borde(grupo(p, "V1", 1), "inicio", 0.5)
    ok(tramos(p, "V1") == [(0.0, 2.0), (2.0, 10.0)], "y se para donde termina el de antes", str(tramos(p, "V1")))
    p.deshacer()
    p.recortar_borde(grupo(p, "V1", 1), "inicio", 7.0)
    ok(tramos(p, "V1") == [(0.0, 2.0), (7.0, 10.0)] and p.clip(m)[1]["inicio"] == 7.0, "acortarlo por el principio también agranda el negro")
    p.recortar_borde(grupo(p, "V1", 1), "fin", 9.0)
    ok(tramos(p, "V1") == [(0.0, 2.0), (7.0, 9.0)] and p.clip(m)[1]["inicio"] == 7.0 and p.fin(p.clip(m)[1]) == 9.0, "del lado que no tiene negro, como siempre")
    # con otros cuadros por segundo no llega justo, pero nunca pisa
    p, _, otro, mudo, _ = armar((3.0, 6.0))
    p.dejar_en_negro(grupo(p, "V1", 1))
    r = p.insertar_fuente(mudo, 3.2)
    ok(tramos(p, "V1")[1] == (3.0, 6.0) and p.huecos() == [] and not p.validar(), "(un video de 3 s entra justo en 3 s de negro, y se arrima)", str(tramos(p, "V1")))
    restos = []
    for k in range(6):                                       # el video de 24 llena, tirando de un borde y del otro, un negro cuyos bordes son cuadros de 30
        p, _, otro, mudo, _ = armar((2.0, 7.0))
        p.dejar_en_negro(grupo(p, "V1", 1))
        g = p.insertar_fuente(mudo, 3.0)["grupo"]            # de 3 a 6, con negro a los dos lados
        p.recortar_borde(g, "inicio", 4.0), p.recortar_borde(g, "fin", 5.0)
        p.recortar_borde(grupo(p, "V1", 0), "fin", 3.2 + k / 30.0), p.recortar_borde(grupo(p, "V1", 2), "inicio", 5.6 + k / 30.0)
        e = da_error(p.recortar_borde, g, "inicio", 0.0) or da_error(p.recortar_borde, g, "fin", 20.0)
        a, b, c = tramos(p, "V1")
        restos.append((round(b[0] - a[1], 4), round(c[0] - b[1], 4), e, p.huecos(), p.validar(), version_de(p.pistas)))
    ok(all(0 <= x < 1 / 24.0 and 0 <= y < 1 / 24.0 and not e and not h and not v for x, y, e, h, v, _ in restos) and any(x > TOL for x, *_ in restos) and any(y > TOL for _, y, *_ in restos),
       "un video de 24 por segundo llena, tirando de sus bordes, un negro de uno de 30: nunca pisa al vecino, y el resto de menos de un cuadro no cuenta como negro", str(restos[:3]))
    ok(all(n == 5 for x, y, _, _, _, n in restos if x > TOL or y > TOL), "aunque el proyecto sí es de versión 5")
    # velocidad: como siempre
    p, *_ = armar((3.0, 6.0))
    p.dejar_en_negro(grupo(p, "V1", 1))
    p.velocidad(grupo(p, "V1", 0), 0.5)
    ok(tramos(p, "V1") == [(0.0, 6.0), (9.0, 13.0)] and p.huecos() == [(6.0, 9.0)], "la velocidad corre lo que sigue, y el hueco conserva su largo", str(tramos(p, "V1")))


def parte_soltar():
    print("=== 4. soltar un clip en el negro ===")
    p, _, otro, mudo, musica = armar((2.0, 7.0))
    m = p.agregar_audio(musica, 8.0, 0.0, 2.0)
    p.dejar_en_negro(grupo(p, "V1", 1))
    r = p.insertar_fuente(mudo, 3.0)
    ok(tramos(p, "V1") == [(0.0, 2.0), (3.0, 6.0), (7.0, 10.0)] and p.clip(m)[1]["inicio"] == 8.0 and not p.validar(), "insertar en el negro: entra ahí y no corre nada")
    p.deshacer()
    r = p.insertar_fuente(mudo, 6.5)
    ok(tramos(p, "V1")[1] == (4.0, 7.0), "si se pasaría del final, se arrima", str(tramos(p, "V1")))
    p.deshacer()
    grande = p.agregar_fuente("g.mp4", "video", 7.0, cfr(210, 30.0), 1)
    e = da_error(p.insertar_fuente, grande, 3.0)
    ok("sobran 2,0 segundos" in (e or "") and p.huecos() == [(2.0, 7.0)], "si no entra, no se puede y dice cuánto sobra", str(e))
    p.insertar_fuente(grande, 0.4)
    ok(tramos(p, "V1") == [(0.0, 7.0), (7.0, 9.0), (14.0, 17.0)] and p.clip(m)[1]["inicio"] == 15.0, "sobre un clip, en el corte más cercano, corriendo lo que sigue", str(tramos(p, "V1")))
    p.deshacer()
    p.insertar_fuente(mudo, 1.7)
    ok(tramos(p, "V1") == [(0.0, 2.0), (2.0, 5.0), (7.0, 10.0)] and p.clip(m)[1]["inicio"] == 8.0, "si ese corte da a un negro donde entra, usa el negro", str(tramos(p, "V1")))
    p.deshacer()
    p.insertar_fuente(mudo, 7.4)
    ok(tramos(p, "V1") == [(0.0, 2.0), (4.0, 7.0), (7.0, 10.0)] and p.clip(m)[1]["inicio"] == 8.0, "del otro lado, igual", str(tramos(p, "V1")))
    p.deshacer()
    # mover un clip que ya está en la principal
    g = grupo(p, "V1", 0)
    p.mover_grupo(g, 3.5)
    ok(tramos(p, "V1") == [(3.5, 5.5), (7.0, 10.0)] == tramos(p, "A1") and p.clip(m)[1]["inicio"] == 8.0 and p.huecos() == [(0.0, 3.5), (5.5, 7.0)] and not p.validar(),
       "un clip de la principal soltado en el negro va ahí, deja negro donde estaba y no corre nada", str(tramos(p, "V1")))
    p.mover_grupo(g, 4.0)
    ok(tramos(p, "V1") == [(4.0, 6.0), (7.0, 10.0)], "correrlo un poco, con negro al lado, también", str(tramos(p, "V1")))
    p.mover_grupo(grupo(p, "V1", 1), 12.0)
    ok(tramos(p, "V1") == [(4.0, 6.0), (12.0, 15.0)], "el último, si ya tiene negro antes, puede ir más lejos", str(tramos(p, "V1")))
    p.mover_grupo(grupo(p, "V1", 1), 4.5)
    ok(tramos(p, "V1") == [(4.0, 7.0), (7.0, 9.0)], "y sobre un clip se reordena como siempre", str(tramos(p, "V1")))
    p, *_ = armar((2.0, 7.0))
    p.mover_grupo(grupo(p, "V1", 0), 20.0)
    ok(tramos(p, "V1") == [(0.0, 5.0), (5.0, 8.0), (8.0, 10.0)] and p.huecos() == [], "sin negro, llevarlo más allá del final lo pone al final", str(tramos(p, "V1")))
    ok("Ya está" in (da_error(p.mover_grupo, grupo(p, "V1", 1), 6.0) or "") and p.huecos() == [], "y soltarlo en su lugar no hace nada")


def parte_pistas():
    print("=== 5. de una línea a otra ===")
    p, fid, otro, mudo, musica = armar((3.0, 6.0))
    m = p.agregar_audio(musica, 0.0, 0.0, 10.0)
    g = grupo(p, "V1", 1)
    c0 = dict(clips(p, "V1")[1])
    p.agregar_efecto(c0["id"], "voltear", {}), p.fade(c0["id"], "in", 0.5)
    r = p.pasar_arriba(g)
    c = clips(p, "V2")[0]
    ok(tramos(p, "V1") == [(0.0, 3.0), (6.0, 10.0)] == tramos(p, "A1") and tramos(p, "V2") == [(3.0, 6.0)] == tramos(p, "A3") and p.huecos() == [(3.0, 6.0)] and not p.validar(),
       "subir: el mismo instante, el lugar queda en negro y no corre nada", str(r))
    ok(c["id"] == c0["id"] and (c["desde"], c["hasta"]) == (c0["desde"], c0["hasta"]) and c["efectos"] and c["fade_in"] == 0.5 and c["capa"] == {"params": efectos.defectos(CAPA)},
       "es el mismo clip, con sus efectos y sus fundidos, a pantalla completa")
    ok(grupo(p, "A3", 0) == g and tramos(p, "A2") == [(0.0, 10.0)] and p.clip(m)[0]["id"] == "A2", "su sonido va enlazado, aparte de la música")
    r = p.bajar_a_la_principal(g)
    ok(tramos(p, "V1") == [(0.0, 3.0), (3.0, 6.0), (6.0, 10.0)] == tramos(p, "A1") and not r["corrio"] and not r["perdio_lugar"] and version_de(p.pistas) == 1 and not p.validar(),
       "y bajar lo deja como estaba", str(r))
    c = clips(p, "V1")[1]
    ok((c["desde"], c["hasta"], c["inicio"], c["fade_in"]) == (c0["desde"], c0["hasta"], c0["inicio"], 0.5) and "capa" not in c and [x["id"] for x in p.pistas] == ["V1", "A1", "A2"], "igual de verdad")
    # lo que pidió Diego: un pedazo en una línea, el que sigue en la otra, y la principal en negro
    p, *_ = armar((5.0,))
    p.pasar_arriba(grupo(p, "V1", 0))
    p.pasar_arriba(grupo(p, "V1", 0), 4.0, "V3")
    ok(tramos(p, "V1") == [] and tramos(p, "V2") == [(0.0, 5.0)] and tramos(p, "V3") == [(4.0, 9.0)] and not p.validar() and p.duracion() == 9.0,
       "un pedazo en Video 2, el que sigue en Video 3 pisándose un segundo, y la principal en negro")
    p.bajar_a_la_principal(grupo(p, "V3", 0))
    ok(tramos(p, "V1") == [(4.0, 9.0)] == tramos(p, "A1") and p.huecos() == [(0.0, 4.0)] and not p.validar(), "bajar a una principal vacía: queda en su instante")
    # sobre un clip
    p, _, otro, _, musica = armar((3.0, 6.0))
    m = p.agregar_audio(musica, 7.0, 0.0, 2.0)
    r = p.poner_encima(otro, 6.8)
    p.capa_cambiar(r["clip"], {"modo": "recuadro"})
    r = p.bajar_a_la_principal(r["grupo"])
    ok(tramos(p, "V1") == [(0.0, 3.0), (3.0, 6.0), (6.0, 10.0), (10.0, 14.0)] and r["corrio"] and r["perdio_lugar"] and p.clip(m)[1]["inicio"] == 11.0 and not p.validar(),
       "bajarlo sobre un clip: en el corte más cercano, corriendo lo que sigue; pierde el recuadro y lo dice", str(r))
    p, _, otro, _, _ = armar((3.0, 8.0))
    p.dejar_en_negro(grupo(p, "V1", 1))
    r = p.poner_encima(otro, 2.6)
    r = p.bajar_a_la_principal(r["grupo"])
    ok(tramos(p, "V1") == [(0.0, 3.0), (3.0, 7.0), (8.0, 10.0)] and not r["corrio"], "si asoma un poco antes del negro y entra, usa el negro", str(tramos(p, "V1")))
    r = p.poner_encima(otro, 1.0)
    p.recortar_borde(r["grupo"], "inicio", 1.013), p.recortar_borde(r["grupo"], "fin", 1.95)
    r = p.bajar_a_la_principal(r["grupo"], 7.5)
    c = next(x for x in clips(p, "V1") if x["id"] == r["clip"])
    ok(abs(c["desde"] * 25 - round(c["desde"] * 25)) < 1e-6 and abs(c["hasta"] * 25 - round(c["hasta"] * 25)) < 1e-6 and 0.013 <= c["desde"] < 0.06 and c["hasta"] <= 0.95 + TOL and not p.validar(),
       "un pedazo cortado entre dos cuadros se lleva a cuadros enteros, para adentro", "%s a %s" % (c["desde"], c["hasta"]))
    # el sonido
    p, _, otro, _, _ = armar((3.0, 6.0))
    p.dejar_en_negro(grupo(p, "V1", 1), "imagen")
    r = p.poner_encima(otro, 3.0)
    p.recortar_borde(r["grupo"], "fin", 5.0)
    p.bajar_a_la_principal(r["grupo"])
    ok(tramos(p, "V1") == [(0.0, 3.0), (3.0, 5.0), (6.0, 10.0)] and tramos(p, "A1") == [(0.0, 3.0), (3.0, 6.0), (6.0, 10.0)] and tramos(p, "A2") == [(3.0, 5.0)] and not p.validar(),
       "si en la principal sigue la voz, el sonido del que baja se queda en su pista")
    p, *_ = armar((3.0, 6.0))
    p.silenciar("A1", True)
    p.pasar_arriba(grupo(p, "V1", 1))
    ok(next(x for x in p.pistas if x["id"] == "A2")["silenciada"], "un sonido silenciado sigue silenciado arriba")
    p.silenciar("A1", False)
    p.bajar_a_la_principal(grupo(p, "V2", 0))
    ok(tramos(p, "A2") == [(3.0, 6.0)] and tramos(p, "A1") == [(0.0, 3.0), (6.0, 10.0)] and not p.validar(), "y no se vuelve a escuchar solo por bajarlo")
    # lo que no se puede
    p, _, otro, mudo, musica = armar((3.0, 6.0))
    m = p.agregar_audio(musica, 0.0, 0.0, 5.0)
    p.poner_encima(otro, 4.0), p.poner_encima(otro, 4.0)
    g = grupo(p, "V1", 1)
    antes = estado(p)
    ok("ya no entra otro video encima" in (da_error(p.pasar_arriba, g) or "") and "ya no entra" in (da_error(p.pasar_arriba, g, None, "V2") or "")
       and "teléfono" in (da_error(p.pasar_arriba, g, None, None, 2) or "") and "teléfono" in (da_error(p.pasar_arriba, g, None, "V3", 2) or ""), "subir donde no hay lugar")
    ok(all(da_error(f, *a) for f, a in ((p.pasar_arriba, ("g99",)), (p.pasar_arriba, (g, float("nan"))), (p.pasar_arriba, (g, 1e9)), (p.pasar_arriba, (g, 1.0, "V9")),
                                        (p.pasar_arriba, (p.clip(m)[1]["grupo"],)), (p.pasar_arriba, (grupo(p, "V2", 0),)), (p.bajar_a_la_principal, (g,)), (p.bajar_a_la_principal, ("g99",)),
                                        (p.bajar_a_la_principal, (grupo(p, "V2", 0), -1.0)), (p.bajar_a_la_principal, (grupo(p, "V2", 0), True))))
       and estado(p) == antes, "un clip que no es, un lugar o una pista que no existen: error limpio")
    p.pasar_arriba(g, 8.5, None, 2)
    ok(tramos(p, "V2") == [(4.0, 8.0), (8.5, 11.5)] and p.huecos() == [(3.0, 6.0)], "en el teléfono, donde Video 2 tiene lugar, sí", str(tramos(p, "V2")))


def parte_voz():
    print("=== 6. la voz sigue a los videos ===")
    p, fid, otro, mudo, musica = armar((3.0, 6.0))
    palabras(p, [1.0, 2.0, 4.0, 5.0, 7.0, 9.0])
    h = p.subtitulos["huella"]
    p.pasar_arriba(grupo(p, "V1", 1))
    ok(p.huella_linea() == h and not p.subtitulos_desactualizados() and [round(x, 3) for v in p.voz_de_arriba() for x in v[2:]] == [3.0, 6.0], "subir un clip sin moverlo no desactualiza los subtítulos: la voz es la misma")
    p.mover_clip(clips(p, "V2")[0]["id"], 3.5)
    ok(p.subtitulos_desactualizados(), "correrlo, sí: lo que dice cambió de lugar")
    p.deshacer()
    p.eliminar_clip(clips(p, "V2")[0]["id"])
    ok(dichas(p) == ["p0", "p1", "p4", "p5"] and not p.subtitulos_desactualizados() and not p.validar(), "borrarlo se lleva sus palabras, y el resto sigue al día", str(dichas(p)))
    p.deshacer()
    p.bajar_a_la_principal(grupo(p, "V2", 0))
    ok(p.huella_linea() == h and not p.subtitulos_desactualizados(), "bajarlo tampoco los desactualiza")
    p.dejar_en_negro(grupo(p, "V1", 1), "imagen")
    ok(len(dichas(p)) == 6 and not p.subtitulos_desactualizados(), "dejar en negro solo la imagen no toca las palabras")
    p.deshacer()
    p.subtitulo_agregar(3.2, 3.6, "Título a mano")
    p.dejar_en_negro(grupo(p, "V1", 1))
    ok(dichas(p) == ["p0", "p1", "p4", "p5"] and "Título a mano" in [f["texto"] for f in p.subtitulos["frases"]] and not p.subtitulos_desactualizados() and not p.validar(),
       "con el sonido, se van las palabras de ese tramo; una frase escrita a mano queda", str(dichas(p)))
    p.cerrar_hueco(4.0)
    ok([w["inicio"] for w in p.subtitulos["palabras"]] == [1.0, 2.0, 4.0, 6.0] and not p.subtitulos_desactualizados(), "y al cerrarlo las que siguen se corren")
    # un detalle encima de alguien que habla
    p, fid, otro, mudo, musica = armar()
    palabras(p, [1.0, 2.0, 7.0, 9.0])
    r = p.poner_encima(otro, 3.0)
    ok(not p.subtitulos_desactualizados() and p.voz_de_arriba() == [], "donde la principal tiene sonido, la voz es la de ella: un video encima no los desactualiza")
    p.mover_clip(r["clip"], 8.0)
    ok(not p.subtitulos_desactualizados() and [round(x, 3) for v in p.voz_de_arriba() for x in v[2:]] == [10.0, 12.0], "ni aunque siga después de su final (no decía nada)")
    # acortar pausas: no corta lo de encima
    p.mover_clip(r["clip"], 3.0)
    e = da_error(p.palabras_acortar_pausas, 3.0, 0.3)
    ok("suena un video de encima" in (e or "") and tramos(p, "V1") == [(0.0, 10.0)], "una pausa donde suena el video de encima no se acorta", str(e))
    r2 = p.palabras_acortar_pausas(1.5, 0.3)
    ok(r2["pausas"] == 1 and r2["salteadas"] == 1 and p.fin(clips(p, "V2")[0]) - clips(p, "V2")[0]["inicio"] == 4.0, "se acortan las demás, y dice cuántas salteó", str(r2))
    p.deshacer()
    w = p.subtitulos["palabras"][1]["id"]
    ok(p.palabras_acortar_pausas(3.0, 0.3, [w])["pausas"] == 1, "pedida a mano, una por una, se acorta igual")
    p.deshacer()
    p.silenciar("A2", True)
    ok(p.palabras_acortar_pausas(3.0, 0.3)["pausas"] == 1, "y si el de encima está silenciado, no cuenta")
    p, fid, otro, mudo, musica = armar()
    p.pasar_arriba(grupo(p, "V1", 0))
    palabras(p, [1.0, 7.0])
    r = p.palabras_acortar_pausas(3.0, 0.3)
    ok(r["pausas"] == 1 and r["salteadas"] == 0 and not p.subtitulos_desactualizados(), "si la voz es la de ese mismo video, sus pausas sí se acortan", str(r))
    # un proyecto guardado con la 2.0: la firma era la de A1 sola
    p, fid, otro, mudo, musica = armar()
    p.poner_encima(otro, 8.0)
    palabras(p, [1.0, 2.0])
    d = p.a_dict()
    d["subtitulos"] = dict(d["subtitulos"], huella=p.huella_linea(solo_a1=True))
    ok(p.huella_linea(solo_a1=True) != p.huella_linea(), "(la firma de ahora es otra)")
    q = Proyecto.cargar_dict(d, lambda f: p.fuentes[f["id"]].get("tiempos"))
    ok(not q.subtitulos_desactualizados() and not q.validar(), "los subtítulos de un proyecto de la 2.0 siguen al día al abrirlo")
    d["subtitulos"] = dict(d["subtitulos"], huella="otra")
    ok(Proyecto.cargar_dict(d, lambda f: p.fuentes[f["id"]].get("tiempos")).subtitulos_desactualizados(), "y los que no lo estaban, no")
    ok([x["id"] for x in p.pistas_de_voz()] == ["A2"], "la pista del sonido de un video es de voz")
    p.agregar_audio(musica, 0.0, 0.0, 5.0)
    ok([x["id"] for x in p.pistas_de_voz()] == ["A2"], "la de la música, no")
    p.ducking("A2", True, 12)
    ok(p.pistas_de_voz() == [], "ni la de un video de encima a la que la persona le pidió que baje con la voz")
    ok(restar_tramos([(0, 10), (12, 14)], [(2, 3), (5, 13)]) == [(0, 2), (3, 5), (13, 14)], "(restar tramos)")


def voces(p, t):
    """Qué se está diciendo en el segundo t: {(fuente, segundo de la fuente)}."""
    for c in clips(p, "A1"):
        if c["inicio"] - 1e-3 <= t <= p.fin(c) + 1e-3:
            return [(c["fuente"], p.a_fuente(c, t))]
    return [(c["fuente"], p.a_fuente(c, t)) for _, c, x, y in p.voz_de_arriba() if x - 1e-3 <= t <= y + 1e-3]


def parte_propiedades():
    print("=== 7. PROPIEDADES: secuencias al azar ===")
    n = int(os.environ.get("PROPIEDADES_N", "400"))
    malos, hechas, al_dia, con_negro = [], {}, 0, 0
    PIDEN = {"negro", "negro_rango", "subir", "bajar", "mover_grupo", "insertar"}        # las que pueden dejar un hueco (las dos últimas, si ya había)
    for semilla in range(n):
        azar = random.Random(7000 + semilla)
        tope = 2 if semilla % 4 == 0 else 3
        if semilla % 3 == 0:
            tiempos, dur = vfr()
            p, fid, otro, mudo, musica = armar((), tiempos, dur)
        else:
            p, fid, otro, mudo, musica = armar()
        for _ in range(3):
            try:
                p.dividir(azar.uniform(0.3, p.duracion() - 0.3))
            except ErrorEdicion:
                pass
        ts = [0.3 + 0.55 * i for i in range(int((p.duracion() - 0.8) / 0.55))]
        palabras(p, ts)
        dice = {w["id"]: voces(p, (w["voz"] + w["habla"]) / 2.0) for w in p.subtitulos["palabras"]}
        while p.puede_deshacer():
            p._deshacer.pop()
        inicial = estado(p)
        for paso in range(16):
            dur = p.duracion()
            if dur < 0.5:
                break
            v1 = clips(p, "V1")
            arriba = [c for x in p.pistas if p.es_de_arriba(x) for c in x["clips"]]
            op = azar.choice(["negro", "negro", "negro_rango", "subir", "subir", "subir", "bajar", "bajar", "bajar", "cerrar", "cerrar", "insertar", "mover_grupo", "mover_grupo", "borde", "borde", "borde",
                              "encima", "mover", "eliminar", "borrar", "grupo", "dividir", "velocidad", "repetir", "musica", "transicion", "silencio", "pausas", "deshacer"])
            antes, huecos = estado(p), hay_huecos(p.pistas) or not v1
            donde = {c["id"]: (x["id"], c["inicio"], p.fin(c)) for x in p.pistas for c in x["clips"]}
            previos = {w["id"]: (w["voz"] + w["habla"]) / 2.0 for w in p.subtitulos["palabras"]}
            estaba = bool(previos) and not p.subtitulos_desactualizados()
            r = None
            try:
                if op == "negro" and v1:
                    r = p.dejar_en_negro(azar.choice(v1)["grupo"], azar.choice(["todo", "todo", "imagen"]))
                elif op == "negro_rango":
                    r = p.dejar_en_negro_rango(azar.uniform(0, dur), azar.uniform(0, dur), azar.choice(["todo", "imagen"]))
                elif op == "subir" and v1:
                    r = p.pasar_arriba(azar.choice(v1)["grupo"], azar.choice([None, None, azar.uniform(0, dur + 1)]), azar.choice([None, None, "V2", "V3"]), tope)
                elif op == "bajar" and arriba:
                    r = p.bajar_a_la_principal(azar.choice(arriba)["grupo"], azar.choice([None, None, azar.uniform(0, dur + 1)]))
                elif op == "cerrar" and p.huecos():
                    p.cerrar_hueco(azar.choice(p.huecos())[0])
                elif op == "insertar":
                    p.insertar_fuente(azar.choice([otro, mudo]), azar.choice([None, azar.uniform(0, dur), azar.uniform(0, dur)]))
                elif op == "mover_grupo" and v1:
                    p.mover_grupo(azar.choice(v1)["grupo"], azar.uniform(0, dur + 1))
                elif op == "borde" and v1:
                    c, lado = azar.choice(v1 + arriba), azar.choice(["inicio", "fin"])
                    p.recortar_borde(c["grupo"], lado, (c["inicio"] if lado == "inicio" else p.fin(c)) + azar.uniform(-2, 2))
                elif op == "encima":
                    p.poner_encima(azar.choice([otro, mudo]), azar.uniform(0, dur), tope)
                elif op == "mover" and arriba:
                    p.mover_clip(azar.choice(arriba)["id"], azar.uniform(0, dur), azar.choice([None, "V2", "V3"]), tope)
                elif op == "eliminar" and arriba:
                    p.eliminar_clip(azar.choice(arriba)["id"])
                elif op == "borrar":
                    a = azar.uniform(0, dur)
                    p.borrar_rango(a, a + azar.uniform(0.1, 1.5))
                elif op == "grupo" and v1 + clips(p, "A1"):
                    p.borrar_grupo(azar.choice(v1 + clips(p, "A1"))["grupo"])
                elif op == "dividir":
                    p.dividir(azar.uniform(0, dur))
                elif op == "velocidad" and v1:
                    p.velocidad(azar.choice(v1 + arriba)["grupo"], azar.choice([0.5, 1.0, 2.0]))
                elif op == "repetir" and v1:
                    p.repetir_grupo(azar.choice(v1)["grupo"], 2)
                elif op == "musica":
                    p.agregar_audio(musica, azar.uniform(0, dur), 0.0, azar.uniform(1, 6))
                elif op == "transicion" and v1:
                    p.poner_transicion(azar.choice(v1)["grupo"], "disolver", azar.uniform(0.1, 1.0))
                elif op == "silencio":
                    p.silenciar(azar.choice([x["id"] for x in p.pistas if x["tipo"] == "audio"]), azar.random() < 0.4)
                elif op == "pausas":
                    p.palabras_acortar_pausas(0.3, 0.1)
                elif op == "deshacer" and p.puede_deshacer():
                    p.deshacer()
                else:
                    continue
            except ErrorEdicion:
                if estado(p) != antes:
                    malos.append((semilla, paso, op, "un error dejó el estado cambiado"))
                    break
                continue
            hechas[op] = hechas.get(op, 0) + 1
            con_negro += bool(p.huecos())
            mal = p.validar()[:2]
            if not mal and not huecos and op not in ("negro", "negro_rango", "subir", "bajar", "deshacer") and clips(p, "V1") and hay_huecos(p.pistas):
                mal = "apareció un hueco sin pedirlo: %s" % tramos(p, "V1")
            if not mal and op in ("negro", "negro_rango", "subir") or (op == "bajar" and r and not r["corrio"]):
                # nada se corrió: lo que sigue estando está donde estaba (salvo el que se pasó de línea, y las mitades nuevas de un corte)
                suyos = {c["id"] for _, c in p.clips_del_grupo(r["grupo"])} if op in ("subir", "bajar") else set()
                corridos = [k for x in p.pistas for c in x["clips"] for k in [c["id"]] if k in donde and k not in suyos and abs(c["inicio"] - donde[k][1]) > TOL]
                if corridos:
                    mal = "se corrió algo: %s" % corridos[:3]
            if not mal and [b for a, b in p.huecos() if b - a <= HUECO_MINIMO]:
                mal = "un hueco de menos de un cuadro"
            if not mal and p.subtitulos["palabras"] and not p.subtitulos_desactualizados() and (estaba or op == "deshacer"):
                al_dia += 1
                for w in p.subtitulos["palabras"]:
                    t = (w["voz"] + w["habla"]) / 2.0
                    if abs(w["habla"] - w["voz"] - 0.2) > 0.02:
                        continue                                        # un corte le sacó un pedazo: su medio ya no es el mismo
                    f0, s0 = dice[w["id"]][0]
                    if not any(f == f0 and abs(s - s0) < 0.12 for f, s in voces(p, t)):
                        mal = "la palabra %s está en %.2f y ahí se dice %s, no %s" % (w["texto"], t, voces(p, t), (f0, s0))
                        break
            if mal:
                malos.append((semilla, paso, op, mal))
                break
        else:
            while p.puede_deshacer():
                p.deshacer()
            if estado(p) != inicial:
                malos.append((semilla, "fin", "deshacer todo", "no volvió al estado inicial"))
    ok(not malos, "%d secuencias al azar (%d operaciones, %d con algún tramo en negro, %d con los subtítulos al día)" % (n, sum(hechas.values()), con_negro, al_dia), str(malos[:3]) if malos else "")
    ok(all(hechas.get(k, 0) > n // 12 for k in PIDEN | {"cerrar", "borde", "pausas"}), "(cada operación nueva salió bien muchas veces)", str({k: hechas.get(k, 0) for k in sorted(PIDEN | {"cerrar", "borde", "pausas"})}))


def main():
    for parte in (parte_negro, parte_cerrar, parte_bordes, parte_soltar, parte_pistas, parte_voz, parte_propiedades):
        parte()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
