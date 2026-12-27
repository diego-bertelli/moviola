# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las pistas de video de arriba (V2 y V3) en el modelo: un video encima de otro.

Uso:  python -I -X utf8 pruebas/prueba_pistas.py

Sin FFmpeg ni interfaz, como pruebas/prueba_proyecto.py (de ahí salen los videos de mentira). Lo que se comprueba:
  - poner un video encima: en qué pista cae, su audio enlazado, el tope de pistas (3, o 2 en el teléfono), la versión del formato;
  - la grilla de cuadros es la de V1: un clip de arriba se corta en el instante exacto, y sus dos mitades quedan pegadas;
  - lo de arriba es SUELTO: moverlo, cambiarlo de pista, acortarlo, acelerarlo, repetirlo o sacarlo no mueve nada más;
  - lo principal sigue corriendo todo lo que sigue, también lo de arriba, y al reordenar un clip principal lo que tiene encima viaja con él;
  - el lugar en la imagen («capa»): sus ajustes, sus claves (con el id CAPA donde iría el de un efecto) y pegarlo a un objeto del video de abajo;
  - lo que validar() rechaza, y guardar y volver a abrir;
  - PROPIEDADES: secuencias al azar con las operaciones de siempre y las nuevas mezcladas.
"""

import copy
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

from motor import efectos  # noqa: E402
from motor.proyecto import CAPA, PISTAS_DE_ARRIBA, TOL, ErrorEdicion, Proyecto, revisar_datos, version_de  # noqa: E402
from prueba_proyecto import cfr, estado, vfr  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def da_error(f, *a, **k):
    """El mensaje del ErrorEdicion que da f(...), o None si no dio error. El proyecto tiene que quedar como estaba."""
    try:
        f(*a, **k)
    except ErrorEdicion as e:
        return str(e)
    return None


def armar():
    """Un proyecto con un video principal de 10 s a 30 por segundo, y en el panel otro de 4 s a 25 (con audio), uno de 3 s sin
    audio y una música de 60 s."""
    p = Proyecto()
    fid = p.agregar_fuente("x.mp4", "video", 10.0, cfr(300, 30.0), 1)
    p.nuevo_desde_fuente(fid)
    otro = p.agregar_fuente("otro.mp4", "video", 4.0, cfr(100, 25.0), 1)
    mudo = p.agregar_fuente("mudo.mp4", "video", 3.0, cfr(72, 24.0), 0)
    musica = p.agregar_fuente("m.mp3", "audio", 60.0, None, 1)
    return p, fid, otro, mudo, musica


def pista(p, pid):
    return next((x for x in p.pistas if x["id"] == pid), None)


def clips(p, pid):
    x = pista(p, pid)
    return x["clips"] if x else []


def tramos(p, pid):
    return [(round(c["inicio"], 4), round(p.fin(c), 4)) for c in clips(p, pid)]


def ids(p):
    return [x["id"] for x in p.pistas]


def parte_poner():
    print("=== 1. poner un video encima ===")
    p, fid, otro, mudo, musica = armar()
    ok(version_de(p.pistas) == 1 and ids(p) == ["V1", "A1"], "un proyecto de siempre: una pista de video, versión 1")
    r = p.poner_encima(otro, 1.517)
    ok(r["pista"] == "V2" and r["inicio"] == 1.517 and abs(r["fin"] - 5.517) < TOL and not p.validar(), "el primero va a V2, entero y donde se pidió", str(r))
    ok(ids(p) == ["V1", "A1", "V2", "A2"], "las pistas nuevas van al final: la principal sigue siendo la primera de video", str(ids(p)))
    cv, ca = clips(p, "V2")[0], clips(p, "A2")[0]
    ok(cv["grupo"] == ca["grupo"] and (ca["inicio"], ca["desde"], ca["hasta"]) == (cv["inicio"], cv["desde"], cv["hasta"]) and ca.get("pista_audio") == 0,
       "su audio queda enlazado, en una pista de audio extra y en el mismo lugar")
    ok(cv["capa"] == {"params": efectos.defectos(CAPA)} and cv["capa"]["params"]["modo"] == "completa" and "capa" not in ca and "capa" not in clips(p, "V1")[0],
       "el clip de arriba lleva su lugar en la imagen (a pantalla completa); el audio y el principal, no", str(cv.get("capa")))
    ok(version_de(p.pistas) == 4 and p.a_dict()["version"] == 4, "y el proyecto pasa a ser de versión 4")
    ok(tramos(p, "V1") == [(0.0, 10.0)] and tramos(p, "A1") == [(0.0, 10.0)], "no corrió nada de la pista principal")
    r2 = p.poner_encima(mudo, 3.0)
    ok(r2["pista"] == "V3" and ids(p) == ["V1", "A1", "V2", "A2", "V3"] and not p.validar(), "otro que se pisa con el primero va a V3; sin audio no crea pista de audio", str(ids(p)))
    r3 = p.poner_encima(mudo, 6.0)
    ok(r3["pista"] == "V2" and tramos(p, "V2") == [(1.517, 5.517), (6.0, 9.0)], "uno que entra en V2 va a V2 (la de más abajo que tenga lugar)", str(tramos(p, "V2")))
    antes = estado(p)
    e = da_error(p.poner_encima, otro, 4.0)
    ok(e is not None and "ya no entra otro video encima" in e and estado(p) == antes, "con las dos pistas ocupadas en ese tramo, no entra un tercero", str(e))
    ok(p.poner_encima(otro, 9.5)["pista"] == "V2" and abs(p.duracion() - 13.5) < TOL and tramos(p, "V1") == [(0.0, 10.0)],
       "uno puede seguir después del final de la principal: el proyecto dura hasta ahí", str(p.duracion()))
    # el teléfono: dos pistas de video en total
    q, _, otro_q, mudo_q, _ = armar()
    ok(q.poner_encima(otro_q, 1.0, 2)["pista"] == "V2", "en el teléfono (tope 2) el primero va a V2")
    e = da_error(q.poner_encima, mudo_q, 2.0, 2)
    ok(e is not None and "teléfono" in e and ids(q) == ["V1", "A1", "V2", "A2"], "y uno que se pisa con ese no entra: no hay V3", str(e))
    ok(q.poner_encima(mudo_q, 6.0, 2)["pista"] == "V2", "pero al lado sí")
    # errores
    antes = estado(p)
    ok("solo se puede poner un video" in (da_error(p.poner_encima, musica, 1.0) or ""), "una música no se pone encima")
    ok(da_error(p.poner_encima, otro, 1e7) is not None and da_error(p.mover_clip, clips(p, "V2")[0]["id"], 1e7) is not None,
       "ni se pone ni se mueve a un lugar absurdo de lejos (la película se alargaría con días de negro)")
    ok(da_error(p.poner_encima, "s99", 1.0) is not None and da_error(p.poner_encima, otro, -1.0) is not None
       and da_error(p.poner_encima, otro, float("nan")) is not None and da_error(p.poner_encima, otro, True) is not None
       and da_error(p.poner_encima, otro, "2") is not None, "un archivo que no está o un lugar que no es un número: error limpio")
    ok(da_error(p.poner_encima, otro, 1.0, 1) is not None and da_error(p.poner_encima, otro, 1.0, 4) is not None and da_error(p.poner_encima, otro, 1.0, True) is not None,
       "el tope de pistas es 2 o 3")
    ok(estado(p) == antes, "y ningún error cambió el proyecto")
    solo, _ = Proyecto(), None
    f = solo.agregar_fuente("m.mp3", "audio", 20.0, None, 1)
    solo.nuevo_desde_fuente(f)
    v = solo.agregar_fuente("otro.mp4", "video", 4.0, cfr(100, 25.0), 1)
    ok("Primero tiene que haber un video" in (da_error(solo.poner_encima, v, 1.0) or ""), "en un proyecto de solo audio no hay sobre qué ponerlo")
    # deshacer
    while p.puede_deshacer():
        p.deshacer()
    ok(ids(p) == ["V1", "A1"] and version_de(p.pistas) == 1 and not p.validar(), "deshacer todo devuelve el proyecto de una pista, versión 1")


def parte_cortes():
    print("=== 2. la grilla de cuadros es la de la principal ===")
    p, fid, otro, mudo, musica = armar()
    p.poner_encima(otro, 1.517)                    # de 1,517 a 5,517; su archivo va a 25 por segundo
    t = p.dividir(3.02)                            # la principal va a 30: el corte cae en 3,0333 (cuadro 91)
    ok(abs(t - 91 / 30.0) < TOL and tramos(p, "V1") == [(0.0, 3.0333), (3.0333, 10.0)], "un corte cae en un cuadro de la pista principal", str(t))
    a, b = clips(p, "V2")
    corte = t - 1.517
    ok(abs(a["hasta"] - corte) < TOL and abs(b["desde"] - corte) < TOL and abs(p.fin(a) - t) < TOL and abs(b["inicio"] - t) < TOL,
       "el clip de arriba se corta en ESE instante: sus dos mitades quedan pegadas", "%s %s" % (a["hasta"], b["inicio"]))
    ok(abs(corte * 25 - round(corte * 25)) > 0.05, "aunque ahí no haya un límite de cuadro suyo (la prueba mira un caso donde no lo hay)", str(corte * 25))
    aa, ab = clips(p, "A2")
    ok((aa["hasta"], ab["desde"], ab["inicio"]) == (a["hasta"], b["desde"], b["inicio"]) and aa["grupo"] == a["grupo"] and ab["grupo"] == b["grupo"] and a["grupo"] != b["grupo"],
       "su audio se corta en el mismo instante, y cada mitad sigue enlazada con la suya")
    ok(a["capa"] == b["capa"] and a["capa"] is not b["capa"] and not p.validar(), "cada mitad se lleva una copia propia del lugar en la imagen")
    # cortar solo lo de arriba, en un lugar cualquiera
    g = clips(p, "V2")[0]["grupo"]
    t2 = p.dividir(2.2222, g)
    ok(abs(t2 - 2.2222) < TOL and len(clips(p, "V2")) == 3 and len(clips(p, "A2")) == 3 and len(clips(p, "V1")) == 2 and not p.validar(),
       "cortar solo el clip de arriba: en el instante pedido, sin tocar la principal", str(t2))
    # borrar un tramo saca todo lo que había en ese tramo, también arriba, y cierra el hueco en todas las pistas
    p, fid, otro, mudo, musica = armar()
    p.poner_encima(otro, 1.5)                      # 1,5 a 5,5
    p.poner_encima(mudo, 6.5)                      # 6,5 a 9,5
    r = p.borrar_rango(3.0, 5.0)
    ok(abs(r["duracion"] - 2.0) < TOL and tramos(p, "V1") == [(0.0, 3.0), (3.0, 8.0)] and tramos(p, "V2") == [(1.5, 3.0), (3.0, 3.5), (4.5, 7.5)]
       and tramos(p, "A2") == [(1.5, 3.0), (3.0, 3.5)] and not p.validar(), "borrar un tramo corta lo de arriba y corre lo que sigue, igual que la música", str(tramos(p, "V2")))
    v = clips(p, "V2")
    ok(abs(v[0]["hasta"] - 1.5) < TOL and abs(v[1]["desde"] - 3.5) < TOL, "y al clip de arriba le falta justo lo que se borró (de 1,5 a 3,5 de su archivo)", "%s %s" % (v[0]["hasta"], v[1]["desde"]))
    p.recortar_a(1.0, 4.0)
    ok(tramos(p, "V1") == [(0.0, 2.0), (2.0, 3.0)] and tramos(p, "V2") == [(0.5, 2.0), (2.0, 2.5)] and pista(p, "V3") is None and not p.validar(),
       "«quedarse con un tramo» también recorta lo de arriba", str(tramos(p, "V2")))


def parte_sueltos():
    print("=== 3. lo de arriba es suelto: no empuja a nadie ===")
    p, fid, otro, mudo, musica = armar()
    r = p.poner_encima(otro, 1.0)                  # V2: 1 a 5, con audio en A2
    cid = r["clip"]
    principal = (tramos(p, "V1"), tramos(p, "A1"))
    m = p.mover_clip(cid, 4.25)
    ok(m == {"inicio": 4.25, "fin": 8.25, "pista": "V2"} and tramos(p, "V2") == [(4.25, 8.25)] and tramos(p, "A2") == [(4.25, 8.25)] and not p.validar(),
       "mover: va la imagen con su audio, a cualquier instante (no se lleva a un cuadro)", str(m))
    m = p.mover_clip(clips(p, "A2")[0]["id"], 2.0)
    ok(tramos(p, "V2") == [(2.0, 6.0)] and tramos(p, "A2") == [(2.0, 6.0)], "mover tomándolo del audio mueve lo mismo")
    m = p.mover_clip(cid, 2.0, "V3")
    ok(m["pista"] == "V3" and pista(p, "V2") is None and tramos(p, "V3") == [(2.0, 6.0)] and ids(p) == ["V1", "A1", "A2", "V3"] and not p.validar(),
       "cambiar de pista: pasa a V3 (se crea) y V2, vacía, desaparece", str(ids(p)))
    r2 = p.poner_encima(mudo, 3.0)                 # V2: 3 a 6
    ok(r2["pista"] == "V2", "(otro entra en V2)")
    antes = estado(p)
    e = da_error(p.mover_clip, cid, 2.5, "V2")
    ok(e is not None and "Se superpone" in e and estado(p) == antes, "a una pista donde pisaría a otro, no se puede", str(e))
    ok(da_error(p.mover_clip, cid, 2.0, "V4") is not None and da_error(p.mover_clip, cid, 2.0, "A2") is not None and da_error(p.mover_clip, cid, 2.0, "V1") is not None,
       "ni a una pista que no es de las de encima")
    ok("teléfono" in (da_error(p.mover_clip, r2["clip"], 7.0, "V3", 2) or ""), "en el teléfono no se puede pasar un clip a V3")
    ok(p.mover_clip(cid, 6.5, None, 2)["pista"] == "V3", "pero uno que ya está en V3 (un proyecto hecho en la computadora) se puede mover en el tiempo")
    ok(da_error(p.mover_clip, clips(p, "V1")[0]["id"], 1.0) is not None and da_error(p.mover_clip, clips(p, "A1")[0]["id"], 1.0) is not None,
       "un clip del bloque principal no se mueve así")
    ok(da_error(p.mover_clip, cid, float("inf")) is not None and da_error(p.mover_clip, cid, "3") is not None and da_error(p.mover_clip, cid, None) is not None,
       "un lugar que no es un número: error")
    ok((tramos(p, "V1"), tramos(p, "A1")) == principal, "y la pista principal no se movió en ningún momento")
    # el audio enlazado, si no entra en su pista, pasa a otra
    p, fid, otro, mudo, musica = armar()
    p.agregar_audio(musica, 0.0, 0.0, 3.0)         # A2: 0 a 3
    r = p.poner_encima(otro, 5.0)                  # V2 5 a 9; su audio, en A3 aunque en A2 haya lugar
    ok(tramos(p, "A2") == [(0.0, 3.0)] and tramos(p, "A3") == [(5.0, 9.0)] and not p.validar(),
       "el sonido de un clip de arriba no comparte pista con la música, aunque haya lugar", str(ids(p)))
    p.mover_clip(r["clip"], 1.0)
    ok(tramos(p, "V2") == [(1.0, 5.0)] and tramos(p, "A2") == [(0.0, 3.0)] and tramos(p, "A3") == [(1.0, 5.0)] and not p.validar(),
       "al moverlo sobre la música, cada uno sigue en su pista", str(ids(p)))
    # sacar
    antes = (tramos(p, "V1"), tramos(p, "A1"), tramos(p, "A2"))
    p.eliminar_clip(r["clip"])
    ok(pista(p, "V2") is None and pista(p, "A3") is None and (tramos(p, "V1"), tramos(p, "A1"), tramos(p, "A2")) == antes and version_de(p.pistas) == 1,
       "sacarlo se lleva la imagen y su audio, no cierra ningún hueco y el proyecto vuelve a versión 1")
    p.deshacer()
    r = p.borrar_grupo(clips(p, "V2")[0]["grupo"])
    ok(pista(p, "V2") is None and (tramos(p, "V1"), tramos(p, "A1"), tramos(p, "A2")) == antes and r["duracion"] == 0.0,
       "«Borrar» sobre un video de arriba hace lo mismo: no le saca ese tramo a la principal")

    # la pista del sonido de un clip de arriba: aparte de la música, y nunca una silenciada o que baja con la voz
    p, fid, otro, mudo, musica = armar()
    p.agregar_audio(musica, 0.0, 0.0, 3.0)
    p.ducking("A2", True, 12)
    a = p.poner_encima(otro, 4.0)                  # V2 4 a 8, sonido en A3
    b = p.poner_encima(otro, 8.0)                  # V2 8 a 12, sonido en A3: entre ellos sí comparten
    ok(tramos(p, "A3") == [(4.0, 8.0), (8.0, 12.0)] and not (pista(p, "A3").get("ducking") or {}).get("activo") and not p.validar(),
       "con la música bajando cuando habla la voz, el sonido de los de arriba va a otra pista, que no baja", str(ids(p)))
    p.agregar_audio(musica, 15.0, 0.0, 3.0)
    ok(tramos(p, "A2") == [(0.0, 3.0), (15.0, 18.0)] and tramos(p, "A3") == [(4.0, 8.0), (8.0, 12.0)], "y una música nueva va con la música, no con ellos")
    p.silenciar("A3", True)
    c = p.poner_encima(otro, 20.0)
    ok(tramos(p, "A4") == [(20.0, 24.0)] and not pista(p, "A4")["silenciada"], "si la de los de arriba está silenciada, uno nuevo suena: va a otra", str(ids(p)))
    p.mover_clip(a["clip"], 0.5)
    ok(tramos(p, "A3") == [(0.5, 4.5), (8.0, 12.0)] and not p.validar(), "y mover uno que la persona silenció lo deja silenciado", str(tramos(p, "A3")))
    p, fid, otro, mudo, musica = armar()
    p.poner_encima(otro, 2.0)                      # sonido en A2, sin ninguna música todavía
    p.agregar_audio(musica, 8.0, 0.0, 3.0)
    ok(tramos(p, "A2") == [(2.0, 6.0)] and tramos(p, "A3") == [(8.0, 11.0)] and not p.validar(), "la primera música tampoco entra en la pista de un video de arriba", str(ids(p)))
    # un proyecto guardado antes de esta regla: el sonido de arriba está en la pista de la música
    p, fid, otro, mudo, musica = armar()
    p.agregar_audio(musica, 0.0, 0.0, 3.0)
    r = p.poner_encima(otro, 5.0)
    pista(p, "A2")["clips"].append(pista(p, "A3")["clips"].pop())
    p._podar_pistas()
    ok(not p.validar() and tramos(p, "A2") == [(0.0, 3.0), (5.0, 9.0)], "(un proyecto donde ya comparten pista se sigue abriendo igual)")
    p.mover_clip(r["clip"], 6.0)
    ok(tramos(p, "A2") == [(0.0, 3.0)] and tramos(p, "A3") == [(6.0, 10.0)] and not p.validar(), "y al mover el video, su sonido se separa de la música", str(ids(p)))

    # separar el audio: quedan dos clips sueltos, cada uno por su lado
    p, fid, otro, mudo, musica = armar()
    r = p.poner_encima(otro, 1.0)
    p.desenlazar(r["grupo"])
    cv, ca = clips(p, "V2")[0], clips(p, "A2")[0]
    ok(cv["grupo"] != ca["grupo"] and not p.validar(), "«Separar el audio» de un video de arriba: la imagen y el sonido quedan sueltos")
    p.mover_clip(cv["id"], 3.0)
    p.mover_clip(ca["id"], 6.0)
    ok(tramos(p, "V2") == [(3.0, 7.0)] and tramos(p, "A2") == [(6.0, 10.0)] and not p.validar(), "y se mueven cada uno por su lado")
    p.eliminar_clip(ca["id"])
    ok(tramos(p, "V2") == [(3.0, 7.0)] and pista(p, "A2") is None and version_de(p.pistas) == 4 and not p.validar(), "se puede sacar el sonido y dejar la imagen")
    ok([x["id"] for x in p.pistas_de_arriba()] == ["V2"], "(pistas_de_arriba: las que hay)")
    p.mover_clip(cv["id"], 3.0, "V3")              # V2 desaparece y se crea V3...
    p.poner_encima(mudo, 4.0)                      # ...y V2 vuelve a crearse DESPUÉS: en la lista queda detrás de V3
    ok([x["id"] for x in p.pistas if x["tipo"] == "video"] == ["V1", "V3", "V2"] and [x["id"] for x in p.pistas_de_arriba()] == ["V2", "V3"] and not p.validar(),
       "pistas_de_arriba las da de abajo hacia arriba, aunque se hayan creado en otro orden", str(ids(p)))

    print("=== 3b. acortar, acelerar, dar vuelta y repetir un clip de arriba ===")
    p, fid, otro, mudo, musica = armar()
    r = p.poner_encima(otro, 2.0)                  # 2 a 6
    g = r["grupo"]
    x = p.recortar_borde(g, "fin", 5.013)
    cv, ca = clips(p, "V2")[0], clips(p, "A2")[0]
    ok(abs(x["fin"] - 5.013) < TOL and abs(cv["hasta"] - 3.013) < TOL and ca["hasta"] == cv["hasta"] and tramos(p, "V1") == [(0.0, 10.0)] and not p.validar(),
       "tirar del final: termina en el instante pedido (no en un cuadro suyo), con su audio, sin correr nada", str(x))
    x = p.recortar_borde(g, "inicio", 2.757)
    cv, ca = clips(p, "V2")[0], clips(p, "A2")[0]
    ok(abs(cv["inicio"] - 2.757) < TOL and abs(cv["desde"] - 0.757) < TOL and (ca["inicio"], ca["desde"]) == (cv["inicio"], cv["desde"]) and not p.validar(),
       "tirar del inicio: empieza más tarde y la imagen queda en su lugar", str(x))
    x = p.recortar_borde(g, "inicio", 1.9)
    ok(abs(clips(p, "V2")[0]["inicio"] - 2.0) < TOL and abs(clips(p, "V2")[0]["desde"]) < TOL, "estirar el inicio usa lo que sobra del archivo, hasta donde alcanza", str(x))
    e = da_error(p.recortar_borde, g, "fin", 9.0)
    ok(abs(clips(p, "V2")[0]["hasta"] - 4.0) < TOL and e is None, "y estirar el final, lo mismo")
    largo = p.velocidad(g, 2.0)
    ok(abs(largo - 2.0) < TOL and tramos(p, "V2") == [(2.0, 4.0)] and tramos(p, "A2") == [(2.0, 4.0)] and tramos(p, "V1") == [(0.0, 10.0)] and not p.validar(),
       "al doble de velocidad dura la mitad, y no corre nada de la principal", str(tramos(p, "V2")))
    r2 = p.poner_encima(mudo, 4.5, 2)              # V2: 4,5 a 7,5 (tope 2: tiene que entrar en V2)
    antes = estado(p)
    e = da_error(p.velocidad, g, 0.5)
    ok(e is not None and "se pisen" in e and estado(p) == antes, "más lento pisaría al que le sigue en su pista: no se puede", str(e))
    p.reversa(g)
    ok(clips(p, "V2")[0]["reversa"] is True and clips(p, "A2")[0]["reversa"] is True and not p.validar(), "al revés: la imagen y su audio")
    antes = estado(p)
    e = da_error(p.repetir_grupo, g, 2)
    ok(e is not None and "se pisen" in e and estado(p) == antes, "repetirlo no entra antes del que sigue: no se puede", str(e))
    p.eliminar_clip(r2["clip"])
    x = p.repetir_grupo(g, 3)
    ok(tramos(p, "V2") == [(2.0, 4.0), (4.0, 6.0), (6.0, 8.0)] and tramos(p, "A2") == [(2.0, 4.0), (4.0, 6.0), (6.0, 8.0)] and tramos(p, "V1") == [(0.0, 10.0)]
       and all("capa" in c for c in clips(p, "V2")) and len({id(c["capa"]) for c in clips(p, "V2")}) == 3 and not p.validar(),
       "con lugar, las copias van a continuación (cada una con su lugar en la imagen) y nada se corre", str(x))
    # la música: lo mismo (antes corría toda la línea de tiempo, y dejaba un hueco en la principal)
    p, fid, otro, mudo, musica = armar()
    p.agregar_audio(musica, 1.0, 0.0, 4.0)         # A2: 1 a 5
    gm = clips(p, "A2")[0]["grupo"]
    p.velocidad(gm, 0.5)
    ok(tramos(p, "A2") == [(1.0, 9.0)] and tramos(p, "V1") == [(0.0, 10.0)] and not p.validar(), "cambiarle la velocidad a la música tampoco corre la principal", str(tramos(p, "V1")))
    p.dividir(6.0)
    g2 = clips(p, "V1")[1]["grupo"]
    p.velocidad(g2, 2.0)
    ok(tramos(p, "V1") == [(0.0, 6.0), (6.0, 8.0)] and tramos(p, "A1") == [(0.0, 6.0), (6.0, 8.0)], "(la de un clip principal sigue cambiando el largo del proyecto, como siempre)")


def parte_principal():
    print("=== 4. lo principal sigue corriendo todo, también lo de arriba ===")
    p, fid, otro, mudo, musica = armar()
    p.dividir(4.0)
    p.dividir(7.0)                                 # principal: A 0-4, B 4-7, C 7-10
    a = p.poner_encima(mudo, 4.5)                  # V2: 4,5 a 7,5 — empieza sobre B
    b = p.poner_encima(otro, 8.0)                  # V2: 8 a 12 — empieza sobre C
    ga, gb, gc = [c["grupo"] for c in clips(p, "V1")]
    p.insertar_fuente(mudo, 4.0)                   # 3 s en el corte de 4: todo lo que empieza de ahí en adelante se corre 3 s
    ok(tramos(p, "V1") == [(0.0, 4.0), (4.0, 7.0), (7.0, 10.0), (10.0, 13.0)] and tramos(p, "V2") == [(7.5, 10.5), (11.0, 15.0)] and tramos(p, "A2") == [(11.0, 15.0)]
       and not p.validar(), "insertar un video en la principal corre lo de arriba que viene después", str(tramos(p, "V2")))
    p.deshacer()
    p.velocidad(ga, 2.0)                           # A dura 2 s en vez de 4
    ok(tramos(p, "V1") == [(0.0, 2.0), (2.0, 5.0), (5.0, 8.0)] and tramos(p, "V2") == [(2.5, 5.5), (6.0, 10.0)] and not p.validar(),
       "acelerar un clip principal trae para atrás lo de arriba que viene después", str(tramos(p, "V2")))
    p.deshacer()
    p.recortar_borde(ga, "fin", 3.0)               # A un segundo más corto
    ok(tramos(p, "V2") == [(3.5, 6.5), (7.0, 11.0)] and not p.validar(), "acortar un clip principal, lo mismo", str(tramos(p, "V2")))
    p.deshacer()

    print("=== 4b. reordenar la principal: lo que tiene encima viaja con el clip ===")
    # B (4-7) tiene encima un clip que empieza a los 4,5. Se lleva B al principio.
    d = p.mover_grupo(gb, 0.0)
    ok(d == 0.0 and [c["grupo"] for c in clips(p, "V1")] == [gb, ga, gc] and tramos(p, "V1") == [(0.0, 3.0), (3.0, 7.0), (7.0, 10.0)], "(B pasa al principio)")
    ok(tramos(p, "V2") == [(0.5, 3.5), (8.0, 12.0)] and clips(p, "V2")[0]["id"] == a["clip"] and not p.validar(),
       "el clip que empezaba sobre B viaja con B, a la misma distancia de su inicio (medio segundo)", str(tramos(p, "V2")))
    ok(clips(p, "V2")[1]["id"] == b["clip"] and tramos(p, "A2") == [(8.0, 12.0)], "el que estaba sobre C no se movió: C sigue en su lugar")
    # ahora C al principio. Su clip de arriba (4 s) iría de 1 a 5 y el de B, corrido, de 3,5 a 6,5: se pisarían en V2. No se puede.
    antes = estado(p)
    e = da_error(p.mover_grupo, gc, 0.0)
    ok(e is not None and "se pisen" in e and estado(p) == antes, "si al llegar pisaría a otro clip de arriba, no se puede y no cambia nada", str(e))
    # con ese otro en V3 sí: viaja el clip de C, con su audio
    p.mover_clip(a["clip"], 0.5, "V3")
    p.mover_grupo(gc, 0.0)
    ok([c["grupo"] for c in clips(p, "V1")] == [gc, gb, ga] and tramos(p, "V2") == [(1.0, 5.0)] and tramos(p, "A2") == [(1.0, 5.0)] and not p.validar(),
       "C pasa al principio con su clip de arriba y con el audio de ese clip", "%s %s" % (tramos(p, "V2"), tramos(p, "A2")))
    ok(tramos(p, "V3") == [(3.5, 6.5)] and tramos(p, "V1") == [(0.0, 3.0), (3.0, 6.0), (6.0, 10.0)], "y el que estaba sobre B sigue sobre B, que se corrió 3 s", str(tramos(p, "V3")))
    # un clip de arriba que empieza ANTES del clip que se mueve no viaja, aunque lo tape en parte
    p.mover_clip(a["clip"], 2.5, "V3")             # de 2,5 a 5,5: empieza sobre C (0-3) y tapa parte de B (3-6)
    p.mover_grupo(gb, 10.0)                        # B al final
    ok([c["grupo"] for c in clips(p, "V1")] == [gc, ga, gb] and tramos(p, "V3") == [(2.5, 5.5)] and not p.validar(),
       "un clip que empieza antes del que se mueve se queda donde está", str(tramos(p, "V3")))
    while p.puede_deshacer():
        p.deshacer()
    ok(ids(p) == ["V1", "A1"] and not p.validar(), "(todo se deshace)")

    print("=== 4c. reordenar la principal: la música que arranca con la película no se mueve ===")
    p, fid, otro, mudo, musica = armar()
    p.dividir(4.0)                                 # principal: A 0-4, B 4-10
    ga, gb = [c["grupo"] for c in clips(p, "V1")]
    p.agregar_audio(musica, 0.0, 0.0, 9.0)         # A2: de fondo, 0 a 9
    p.mover_grupo(gb, 0.0)
    ok(tramos(p, "A2") == [(0.0, 9.0)] and not p.validar(), "llevar un clip al principio no atrasa la música", str(tramos(p, "A2")))
    p.mover_grupo(gb, 10.0)
    ok(tramos(p, "A2") == [(0.0, 9.0)] and not p.validar(), "y devolverlo al final tampoco la mueve", str(tramos(p, "A2")))
    p.dividir(5.0, clips(p, "A2")[0]["grupo"])     # la música en dos pedazos pegados: 0-5 y 5-9
    p.mover_grupo(gb, 0.0)
    ok(tramos(p, "A2") == [(0.0, 5.0), (5.0, 9.0)] and not p.validar(), "cortada en pedazos pegados, tampoco: no se abre un hueco en el medio", str(tramos(p, "A2")))


def parte_capa():
    print("=== 5. el lugar en la imagen y sus claves ===")
    p, fid, otro, mudo, musica = armar()
    r = p.poner_encima(otro, 2.0)                  # 2 a 6
    cid = r["clip"]
    p.capa_cambiar(cid, {"modo": "recuadro", "tamano": 40, "opacidad": 0.8})
    capa = clips(p, "V2")[0]["capa"]
    ok(capa["params"] == dict(efectos.defectos(CAPA), modo="recuadro", tamano=40, opacidad=0.8) and "claves" not in capa and not p.validar(),
       "capa_cambiar cambia solo lo que se le da", str(capa["params"]))
    antes = estado(p)
    ok(da_error(p.capa_cambiar, cid, {"modo": "triangulo"}) is not None and da_error(p.capa_cambiar, cid, {"tamano": 300}) is not None
       and da_error(p.capa_cambiar, cid, {"color": "rojo"}) is not None and da_error(p.capa_cambiar, cid, "x") is not None
       and da_error(p.capa_cambiar, cid, {"opacidad": float("nan")}) is not None and estado(p) == antes,
       "una opción que no existe, un valor fuera de rango o un ajuste que no es suyo: error limpio")
    ok("encima de otro video" in (da_error(p.capa_cambiar, clips(p, "V1")[0]["id"], {"modo": "recuadro"}) or "")
       and da_error(p.capa_cambiar, clips(p, "A2")[0]["id"], {"modo": "recuadro"}) is not None, "un clip principal o un audio no tienen lugar en la imagen")
    # claves: con CAPA donde iría el id de un efecto
    e = da_error(p.clave_poner, cid, CAPA, "x", 3.0, 10.0)
    ok(e is not None and "Donde la deje con el mouse" in e and "recuadro" in e, "para mover el recuadro con claves hay que dejarlo «donde la deje con el mouse»", str(e))
    p.capa_cambiar(cid, {"posicion": "libre"})
    p.clave_poner(cid, CAPA, "x", 3.0, 10.0)
    lista = p.clave_poner(cid, CAPA, "x", 5.0, 90.0, "suave")
    ok(lista == [[1.0, 10.0], [3.0, 90.0, "suave"]] and clips(p, "V2")[0]["capa"]["claves"] == {"x": lista} and not p.validar(),
       "las claves se guardan en el lugar en la imagen, en segundos del archivo del clip (empieza a los 2 s)", str(lista))
    ok(abs(p.valor_animado(cid, CAPA, "x", 4.0) - 50.0) < 1e-6 and p.valor_animado(cid, CAPA, "x", 2.0) == 10.0 and p.valor_animado(cid, CAPA, "y", 4.0) == 50.0,
       "valor_animado: entre dos claves va por la línea; sin claves, el valor fijo")
    p.clave_poner(cid, CAPA, "opacidad", 2.5, 0.2)
    p.clave_poner(cid, CAPA, "tamano", 2.5, 20)
    ok(sorted(clips(p, "V2")[0]["capa"]["claves"]) == ["opacidad", "tamano", "x"] and not p.validar(), "también el tamaño y la opacidad")
    ok(da_error(p.clave_poner, cid, CAPA, "margen", 3.0, 5) is not None and da_error(p.clave_poner, cid, CAPA, "modo", 3.0, 1) is not None
       and da_error(p.clave_poner, cid, CAPA, "x", 3.0, 150.0) is not None and da_error(p.clave_poner, cid, CAPA, "x", 7.0, 10.0) is not None,
       "el margen y el modo no se animan; un valor fuera de rango o una clave fuera del clip, tampoco")
    ok(da_error(p.clave_poner, clips(p, "V1")[0]["id"], CAPA, "x", 1.0, 10.0) is not None and da_error(p.clave_poner, clips(p, "A2")[0]["id"], CAPA, "opacidad", 3.0, 0.5) is not None,
       "ni se le ponen a un clip que no es de arriba")
    lista = p.clave_mover(cid, CAPA, "x", 5.0, 5.5)
    ok(lista == [[1.0, 10.0], [3.5, 90.0, "suave"]], "mover una clave: con su valor y su curva", str(lista))
    lista = p.clave_curva(cid, CAPA, "x", 3.0, "resorte")
    ok(lista[0] == [1.0, 10.0, "resorte"], "cambiarle la curva")
    p.claves_poner(cid, CAPA, 4.0, {"x": 30.0, "y": 70.0})
    cl = clips(p, "V2")[0]["capa"]["claves"]
    ok([k[0] for k in cl["x"]] == [1.0, 2.0, 3.5] and [k[:2] for k in cl["y"]] == [[1.0, 50.0], [2.0, 70.0]] and not p.validar(),
       "arrastrar el recuadro (x e y juntas): y recibe además una clave con su valor de antes donde empezaba la animación de x", str(cl["y"]))
    p.clave_quitar(cid, CAPA, "tamano", 2.5)
    ok("tamano" not in clips(p, "V2")[0]["capa"]["claves"], "quitar la única clave de un ajuste lo deja fijo")
    # cortar el clip: las claves siguen en las dos mitades (van en segundos del archivo)
    p.dividir(4.5, r["grupo"])
    a, b = clips(p, "V2")
    ok(a["capa"]["claves"] == b["capa"]["claves"] and a["capa"]["claves"] is not b["capa"]["claves"] and abs(p.valor_animado(b["id"], CAPA, "x", 5.5) - 90.0) < 1e-6
       and not p.validar(), "al cortar el clip, cada mitad conserva las claves")
    p.claves_borrar(a["id"], CAPA, "x")
    ok("x" not in a["capa"]["claves"] and "x" in b["capa"]["claves"], "y son independientes: borrar las de una no toca las de la otra")
    p.claves_borrar(b["id"], CAPA)
    ok("claves" not in b["capa"] and not p.validar(), "borrar todas las claves del lugar")
    # pasar a pantalla completa: el lugar y el tamaño ya no se animan; la opacidad sí
    p.capa_cambiar(b["id"], {"modo": "completa"})
    e = da_error(p.clave_poner, b["id"], CAPA, "tamano", 5.0, 20)
    ok(e is not None and "En un recuadro" in e and da_error(p.clave_poner, b["id"], CAPA, "x", 5.0, 20.0) is not None, "a pantalla completa no se anima ni el lugar ni el tamaño", str(e))
    p.clave_poner(b["id"], CAPA, "opacidad", 5.0, 0.5)
    ok(b["capa"]["claves"] == {"opacidad": [[3.0, 0.5]]} and not p.validar(), "pero la opacidad sí")
    p.fade(a["id"], "in", 0.5)
    p.fade(b["id"], "out", 0.5)
    ok(clips(p, "V2")[0]["fade_in"] == 0.5 and clips(p, "V2")[1]["fade_out"] == 0.5 and not p.validar(), "los fundidos se ponen como en cualquier clip")
    # un efecto «lugar en la imagen» no existe: no se puede agregar como efecto
    ok(da_error(p.agregar_efecto, a["id"], CAPA, {}) is not None and CAPA not in efectos.EFECTOS and CAPA not in efectos.catalogo(),
       "el lugar en la imagen no es un efecto: no está en el catálogo ni se agrega")
    eid = p.agregar_efecto(a["id"], "color_basico", {"brillo": 0.1})
    p.clave_poner(a["id"], eid, "brillo", 2.5, 0.2)
    ok(a["efectos"][0]["claves"] == {"brillo": [[0.5, 0.2]]} and not p.validar(), "un clip de arriba lleva efectos con sus claves como cualquier otro")

    print("=== 5b. la forma con que se ve un clip (para dibujar su recuadro) ===")
    p, fid, otro, mudo, musica = armar()
    ok(p.forma_de_clip(clips(p, "V1")[0]["id"]) is None, "de un archivo del que no se guardaron las medidas no se sabe la forma (un proyecto viejo): None")
    ancho = p.agregar_fuente("ancho.mp4", "video", 4.0, cfr(100, 25.0), 1, ancho=640, alto=360)
    cid = p.poner_encima(ancho, 1.0)["clip"]
    ok(p.forma_de_clip(cid) == round(640 / 360.0, 6), "sin efectos es la del archivo", str(p.forma_de_clip(cid)))
    giro = p.agregar_efecto(cid, "rotar", {"grados": "90"})
    ok(p.forma_de_clip(cid) == round(360 / 640.0, 6), "girado un cuarto de vuelta queda parado", str(p.forma_de_clip(cid)))
    p.activar_efecto(cid, giro, False)
    ok(p.forma_de_clip(cid) == round(640 / 360.0, 6), "un efecto apagado no cuenta")
    p.agregar_efecto(cid, "recortar_bordes", {"izquierda": 25.0, "derecha": 25.0})
    w, h = efectos.dims_tras("recortar_bordes", {"izquierda": 25.0, "derecha": 25.0, "arriba": 0.0, "abajo": 0.0}, 640, 360)
    ok(p.forma_de_clip(cid) == round(w / float(h), 6) and abs(p.forma_de_clip(cid) - 320 / 360.0) < 0.02,
       "recortar los bordes la cambia, con la misma cuenta que usa el exportador", "%s (%s x %s)" % (p.forma_de_clip(cid), w, h))
    p.agregar_efecto(cid, "color_basico", {"brillo": 0.1})
    ok(p.forma_de_clip(cid) == round(w / float(h), 6), "un efecto que no cambia el tamaño de la imagen la deja igual")
    ok(da_error(p.forma_de_clip, "no-existe") is not None, "de un clip que no existe: error limpio")
    for malo in ({"ancho": 0, "alto": 360}, {"ancho": 640, "alto": True}, {"ancho": "640", "alto": 360}):
        f2 = p.agregar_fuente("raro.mp4", "video", 4.0, cfr(100, 25.0), 0, **malo)
        ok(p.forma_de_clip(p.poner_encima(f2, 6.0)["clip"]) is None, "con medidas que no sirven (%s) no se inventa una forma" % malo)
        p.deshacer()


def parte_objeto():
    print("=== 6. pegar el recuadro a un objeto del video de abajo ===")
    p, fid, otro, mudo, musica = armar()
    # un objeto que cruza la imagen de izquierda a derecha entre los 2 y los 6 segundos del video principal, a media altura
    recorrido = [[round(2.0 + i * 0.2, 4), round(0.1 + 0.04 * i - 0.05, 4), 0.45, round(0.1 + 0.04 * i + 0.05, 4), 0.55] for i in range(21)]
    oid = p.objeto_poner(fid, {"s": 2.0, "puntos": [[0.1, 0.5, True]]}, recorrido, 5, "La pelota")
    r = p.poner_encima(otro, 3.0)                  # arriba de 3 a 7; el objeto se ve hasta los 6
    cid = r["clip"]
    p.capa_cambiar(cid, {"tamano": 20})
    n = p.objeto_pegar_capa(cid, oid, 16 / 9.0, 16 / 9.0)
    capa = clips(p, "V2")[0]["capa"]
    ok(n == 16 and capa["params"]["modo"] == "recuadro" and capa["params"]["posicion"] == "libre" and len(capa["claves"]["x"]) == len(capa["claves"]["y"]) == 16 and not p.validar(),
       "una clave de lugar por cada muestra del objeto que cae debajo del clip, y el clip pasa a verse en un recuadro", "%d claves" % n)
    ok(capa["claves"]["x"][0][0] == 0.0 and capa["claves"]["x"][-1][0] == 3.0, "en segundos del archivo de ARRIBA: el clip empieza a los 3 s, así que van de 0 a 3",
       "%s a %s" % (capa["claves"]["x"][0][0], capa["claves"]["x"][-1][0]))
    # a los 4 s de la línea de tiempo (1 s del clip de arriba) el objeto está en x = 0,1 + 0,04 * 10 = 0,5; el recuadro mide el 20 %
    x, y = p.valor_animado(cid, CAPA, "x", 4.0), p.valor_animado(cid, CAPA, "y", 4.0)
    ok(abs(x - (0.5 - 0.1) / 0.8 * 100) < 0.01 and abs(y - (0.5 - 0.1) / 0.8 * 100) < 0.01, "el centro del recuadro queda sobre el centro del objeto", "x=%.3f y=%.3f (esperado 50 y 50)" % (x, y))
    x = p.valor_animado(cid, CAPA, "x", 5.0)        # objeto en 0,1 + 0,04 * 15 = 0,7 -> (0,7 - 0,1) / 0,8
    ok(abs(x - 75.0) < 0.01, "y lo sigue: un segundo después, donde está el objeto", "x=%.3f (esperado 75)" % x)
    p.deshacer()
    ok("claves" not in clips(p, "V2")[0]["capa"] and clips(p, "V2")[0]["capa"]["params"]["modo"] == "completa", "un solo «Deshacer» lo saca")
    # con el clip de abajo cortado y a otra velocidad, y el de arriba también a otra velocidad
    p, fid, otro, mudo, musica = armar()
    oid = p.objeto_poner(fid, {"s": 2.0, "puntos": [[0.1, 0.5, True]]}, recorrido, 5)
    p.dividir(4.0)
    p.velocidad(clips(p, "V1")[1]["grupo"], 2.0)   # el segundo clip principal (4 a 10 del archivo) va al doble: ocupa de 4 a 7
    r = p.poner_encima(otro, 3.0)                  # 3 a 7
    n = p.objeto_pegar_capa(r["clip"], oid, 16 / 9.0, 4 / 3.0)
    # a los 4,5 s de la línea de tiempo el video de abajo muestra su segundo 5 (4 + 0,5 * 2): el objeto está en x = 0,1 + 0,04 * 15 = 0,7
    x = p.valor_animado(r["clip"], CAPA, "x", 4.5)
    ok(abs(x - (0.7 - 0.15) / 0.7 * 100) < 0.01 and not p.validar(), "con el clip de abajo acelerado, la clave cae en el instante en que el objeto se VE ahí", "x=%.3f (esperado 78,571)" % x)
    y = p.valor_animado(r["clip"], CAPA, "y", 4.5)  # recuadro 30 % de ancho y de 4:3 en una imagen 16:9: alto = 0,3 * (16/9) / (4/3) = 0,4
    ok(abs(y - (0.5 - 0.2) / 0.6 * 100) < 0.01, "el alto del recuadro sale de la forma de su video (4:3 sobre 16:9)", "y=%.3f (esperado 50)" % y)
    # y con el clip de ARRIBA a otra velocidad: las claves van en segundos de su archivo, que ahora corren al doble
    p.deshacer()
    p.velocidad(r["grupo"], 2.0)                   # el de arriba ocupa de 3 a 5 y muestra sus 4 segundos
    n = p.objeto_pegar_capa(r["clip"], oid, 16 / 9.0, 4 / 3.0)
    en_archivo = [k[0] for k in clips(p, "V2")[0]["capa"]["claves"]["x"]]
    ok(en_archivo[0] == 0.0 and abs(en_archivo[-1] - 4.0) < 1e-6 and abs(p.valor_animado(r["clip"], CAPA, "x", 4.5) - (0.7 - 0.15) / 0.7 * 100) < 0.01 and not p.validar(),
       "con el clip de arriba acelerado, sus claves se estiran en su archivo y el recuadro sigue cayendo sobre el objeto", "claves de %s a %s" % (en_archivo[0], en_archivo[-1]))
    # errores
    antes = estado(p)
    q, f2, otro2, mudo2, _ = armar()
    ok(da_error(p.objeto_pegar_capa, r["clip"], "o99", 1.7, 1.7) is not None and da_error(p.objeto_pegar_capa, clips(p, "V1")[0]["id"], oid, 1.7, 1.7) is not None
       and da_error(p.objeto_pegar_capa, r["clip"], oid, 0.0, 1.7) is not None and da_error(p.objeto_pegar_capa, r["clip"], oid, 1.7, float("nan")) is not None and estado(p) == antes,
       "un objeto que no está, un clip que no es de arriba o una forma que no se pudo medir: error limpio")
    p2, fid2, otro2, mudo2, _ = armar()
    oid2 = p2.objeto_poner(fid2, {"s": 2.0, "puntos": [[0.1, 0.5, True]]}, recorrido, 5)
    r2 = p2.poner_encima(mudo2, 6.5)               # de 6,5 a 9,5: el objeto ya no está (se ve hasta los 6)
    e = da_error(p2.objeto_pegar_capa, r2["clip"], oid2, 1.7, 1.7)
    ok(e is not None and "no aparece debajo" in e, "si el objeto no se ve debajo del clip, lo dice", str(e))
    oid3 = p2.objeto_poner(otro2, {"s": 1.0, "puntos": [[0.5, 0.5, True]]}, [[1.0, 0.4, 0.4, 0.6, 0.6]], 5)
    ok(da_error(p2.objeto_pegar_capa, r2["clip"], oid3, 1.7, 1.7) is not None, "ni sirve un objeto marcado en un video que no está en la pista principal")


def parte_validar():
    print("=== 7. lo que el proyecto no acepta, y guardar y abrir ===")
    p, fid, otro, mudo, musica = armar()
    p.poner_encima(otro, 2.0)
    p.capa_cambiar(clips(p, "V2")[0]["id"], {"modo": "recuadro", "posicion": "libre"})
    p.clave_poner(clips(p, "V2")[0]["id"], CAPA, "x", 3.0, 20.0, "suave")
    ok(not p.validar(), "(el de partida es válido)")

    def roto(cambio):
        q = Proyecto.cargar_dict(copy.deepcopy(d0), lambda f: p.fuentes[f["id"]].get("tiempos"))
        cambio(q)
        return q.validar()

    d0 = copy.deepcopy(p.a_dict())
    casos = {
        "un clip principal con lugar en la imagen": lambda q: clips(q, "V1")[0].__setitem__("capa", {"params": efectos.defectos(CAPA)}),
        "un clip de audio con lugar en la imagen": lambda q: clips(q, "A2")[0].__setitem__("capa", {"params": efectos.defectos(CAPA)}),
        "un clip de arriba sin lugar en la imagen": lambda q: clips(q, "V2")[0].pop("capa"),
        "un lugar con un valor fuera de rango": lambda q: clips(q, "V2")[0]["capa"]["params"].__setitem__("tamano", 500),
        "un lugar con una opción que no existe": lambda q: clips(q, "V2")[0]["capa"]["params"].__setitem__("modo", "x"),
        "un lugar al que le falta un ajuste": lambda q: clips(q, "V2")[0]["capa"]["params"].pop("margen"),
        "un lugar con un ajuste de más": lambda q: clips(q, "V2")[0]["capa"]["params"].__setitem__("color", "rojo"),
        "un lugar con algo que no es ni ajustes ni claves": lambda q: clips(q, "V2")[0]["capa"].__setitem__("otra", 1),
        "claves del lugar fuera de rango": lambda q: clips(q, "V2")[0]["capa"]["claves"].__setitem__("x", [[1.0, 500.0]]),
        "claves del lugar en algo que no se anima": lambda q: clips(q, "V2")[0]["capa"]["claves"].__setitem__("margen", [[1.0, 5]]),
        "claves del lugar vacías": lambda q: clips(q, "V2")[0]["capa"].__setitem__("claves", {}),
        "arriba, una transición que es solo de la principal": lambda q: clips(q, "V2")[0].__setitem__("transicion", {"tipo": "zoom", "duracion": 0.5}),
        "una cuarta pista de video": lambda q: q.pistas.append({"id": "V4", "tipo": "video", "nombre": "x", "silenciada": False, "clips": []}),
        "una pista de video con otro nombre": lambda q: pista(q, "V2").__setitem__("id", "W2"),
        "dos pistas con el mismo nombre": lambda q: q.pistas.append({"id": "V2", "tipo": "video", "nombre": "x", "silenciada": False, "clips": []}),
        "dos clips de arriba pisados": lambda q: clips(q, "V2").append(dict(copy.deepcopy(clips(q, "V2")[0]), id="c900", grupo="g900", inicio=3.0)),
        "un clip de arriba enlazado con uno principal": lambda q: clips(q, "V2")[0].__setitem__("grupo", clips(q, "V1")[0]["grupo"]),
        "el audio de arriba fuera de lugar": lambda q: clips(q, "A2")[0].__setitem__("inicio", 2.5),
        "un clip de arriba absurdamente lejos": lambda q: (clips(q, "V2")[0].__setitem__("inicio", 5e6), clips(q, "A2")[0].__setitem__("inicio", 5e6)),
    }
    for nombre, cambio in casos.items():
        malos = roto(cambio)
        ok(bool(malos), "no pasa: " + nombre, str(malos[:1]))
    # los bordes: la principal en un cuadro; lo de arriba, donde sea
    q = Proyecto.cargar_dict(copy.deepcopy(d0), lambda f: p.fuentes[f["id"]].get("tiempos"))
    clips(q, "V2")[0]["hasta"] = clips(q, "A2")[0]["hasta"] = 3.3333
    ok(not q.validar(), "un clip de arriba puede terminar en cualquier instante de su archivo", str(q.validar()[:1]))
    q = Proyecto.cargar_dict(copy.deepcopy(d0), lambda f: p.fuentes[f["id"]].get("tiempos"))
    clips(q, "V1")[0]["hasta"] = clips(q, "A1")[0]["hasta"] = 3.3333
    ok(any("limite de cuadro" in m for m in q.validar()), "uno de la principal, solo en un límite de cuadro (como siempre)")

    # guardar y abrir
    import json
    import tempfile
    carpeta = tempfile.mkdtemp(prefix="prueba-pistas-")
    try:
        ruta = os.path.join(carpeta, "dos-pistas.moviola")
        for f in p.fuentes.values():
            f["ruta"] = os.path.join(carpeta, os.path.basename(f["ruta"]))
        p.guardar(ruta)
        with open(ruta, encoding="utf-8") as fh:
            datos = json.load(fh)
        ok(datos["version"] == 4 and revisar_datos(datos) is None, "un proyecto con un video encima se guarda como versión 4, y esta Moviola lo abre")
        q = Proyecto.cargar_dict(datos, lambda f: p.fuentes[f["id"]].get("tiempos"))
        ok(not q.validar() and estado(q) == estado(p), "guardado y vuelto a abrir queda igual: pistas, lugar en la imagen y claves")
        sin = copy.deepcopy(datos)
        for x in sin["pistas"]:
            if x["id"] in PISTAS_DE_ARRIBA:
                for c in x["clips"]:
                    c.pop("capa")
        q = Proyecto.cargar_dict(sin, lambda f: p.fuentes[f["id"]].get("tiempos"))
        ok(not q.validar() and clips(q, "V2")[0]["capa"] == {"params": efectos.defectos(CAPA)}, "un archivo sin el lugar en la imagen (escrito a mano) se abre con el de siempre: a pantalla completa")
        ok(revisar_datos(dict(datos, version=6)) is not None, "una versión 6 todavía no existe: no se abre")
        p.eliminar_clip(clips(p, "V2")[0]["id"])
        p.guardar(ruta)
        with open(ruta, encoding="utf-8") as fh:
            ok(json.load(fh)["version"] == 1, "y si se le saca lo de arriba vuelve a guardarse como versión 1: lo abre cualquier Moviola")
    finally:
        import shutil
        shutil.rmtree(carpeta, ignore_errors=True)


def parte_propiedades():
    print("=== 8. PROPIEDADES: secuencias al azar con las pistas de arriba ===")
    malos = []
    total_ops = 0
    con_arriba = 0
    hechas = {}                                    # cuántas veces cada operación terminó bien (sin error)
    n_secuencias = int(os.environ.get("PROPIEDADES_N", "300"))
    for semilla in range(n_secuencias):
        azar = random.Random(1000 + semilla)
        tiempos, dur = vfr() if semilla % 3 == 0 else (cfr(), 10.0)
        p = Proyecto()
        fid = p.agregar_fuente("x.mp4", "video", dur, tiempos, 1)
        p.nuevo_desde_fuente(fid)
        musica = p.agregar_fuente("m.mp3", "audio", 60.0, None, 1)
        otro = p.agregar_fuente("v2.mp4", "video", 5.0, cfr(150, 30.0), 1)
        mudo = p.agregar_fuente("v3.mp4", "video", 3.0, cfr(75, 25.0), 0)
        corto = p.agregar_fuente("v4.mp4", "video", 1.2, cfr(29, 24.0), 1)
        oid = p.objeto_poner(fid, {"s": 1.0, "puntos": [[0.5, 0.5, True]]}, [[round(0.5 * i, 4), 0.1 + 0.03 * i, 0.4, 0.2 + 0.03 * i, 0.6] for i in range(19)], 2)
        p._deshacer, p._rehacer = [], []
        inicial = estado(p)
        tope = 2 if semilla % 5 == 0 else 3                     # uno de cada cinco, como en el teléfono
        for paso in range(24):
            dur_ahora = p.duracion()
            if not p.pista("V1")["clips"]:
                if p.puede_deshacer():
                    p.deshacer()
                    if p.validar():
                        malos.append((semilla, paso, "deshacer", p.validar()[:2]))
                        break
                continue
            arriba = [c for x in p.pistas if p.es_de_arriba(x) for c in x["clips"]]
            sueltos = [c for x in p.pistas if x["id"] not in ("V1", "A1") for c in x["clips"]]
            op = azar.choice(["encima", "encima", "encima", "encima", "mover", "mover", "de_pista", "eliminar", "borde", "borde", "velocidad", "reversa", "repetir",
                              "capa", "capa", "capa", "clave", "clave", "clave", "clave", "clave", "clave", "clave_quitar", "clave_quitar", "clave_quitar",
                              "pegar", "fundido", "efecto", "transicion", "transicion", "transicion", "sin_transicion", "borrar_grupo_arriba",
                              "dividir", "dividir", "dividir_grupo", "borrar", "borrar", "recortar", "insertar", "mover_grupo", "mover_grupo", "velocidad_principal",
                              "borde_principal", "audio", "deshacer", "deshacer", "rehacer"])
            antes = estado(p)
            esperado = None
            try:
                if op == "encima":
                    p.poner_encima(azar.choice([otro, mudo, corto, corto]), azar.uniform(0, dur_ahora + 1), tope)
                elif op == "mover" and sueltos:
                    p.mover_clip(azar.choice(sueltos)["id"], azar.uniform(-0.5, dur_ahora + 1), None, tope)
                elif op == "de_pista" and arriba:
                    c = azar.choice(arriba)
                    p.mover_clip(c["id"], azar.choice([c["inicio"], azar.uniform(0, dur_ahora)]), azar.choice(["V2", "V3", "V3", "V4", "A2"]), tope)
                elif op == "eliminar" and sueltos:
                    p.eliminar_clip(azar.choice(sueltos)["id"])
                elif op == "borrar_grupo_arriba" and arriba:
                    p.borrar_grupo(azar.choice(arriba)["grupo"])
                elif op == "borde" and sueltos:
                    c = azar.choice(sueltos)
                    lado = azar.choice(["inicio", "fin"])
                    p.recortar_borde(c["grupo"], lado, (c["inicio"] if lado == "inicio" else p.fin(c)) + azar.uniform(-1.5, 1.5))
                elif op == "velocidad" and sueltos:
                    p.velocidad(azar.choice(sueltos)["grupo"], azar.choice([0.25, 0.5, 0.8, 1.0, 1.5, 2.0, 4.0]), azar.random() < 0.5)
                elif op == "reversa" and sueltos:
                    p.reversa(azar.choice(sueltos)["grupo"], azar.random() < 0.7)
                elif op == "repetir" and sueltos:
                    p.repetir_grupo(azar.choice(sueltos)["grupo"], azar.choice([2, 2, 3]))
                elif op == "capa" and arriba and azar.random() < 0.35:
                    # lo que deja animar el lugar: en un recuadro y ubicado a mano
                    p.capa_cambiar(azar.choice(arriba)["id"], {"modo": "recuadro", "posicion": "libre"})
                elif op == "capa" and arriba:
                    spec = azar.choice(efectos.CAPA["params"])
                    if spec["tipo"] == "opcion":
                        v = azar.choice(spec["opciones"] + [{"valor": "no_existe"}])["valor"]
                    else:
                        v = azar.uniform(spec["min"] - 0.1, spec["max"] + 0.1)
                    p.capa_cambiar(azar.choice(arriba + [p.pista("V1")["clips"][0]])["id"], {spec["id"]: v})
                elif op in ("clave", "clave_quitar") and arriba:
                    c = azar.choice(arriba)
                    k, sp = azar.choice(sorted(efectos.animables(CAPA).items()) + [("opacidad", efectos.animables(CAPA)["opacidad"])] * 2)
                    t = azar.uniform(c["inicio"] - 0.2, p.fin(c) + 0.2)
                    if op == "clave" and azar.random() < 0.2:
                        p.claves_poner(c["id"], CAPA, t, {"x": azar.uniform(0, 100), "y": azar.uniform(0, 100)})
                    elif op == "clave":
                        p.clave_poner(c["id"], CAPA, k, t, azar.uniform(sp["min"] - 0.05, sp["max"] + 0.05), azar.choice([None, None, "suave", "resorte"]))
                    else:
                        # sacar: casi siempre una clave que existe (si se elige el instante al azar, casi nunca hay una ahí)
                        con = [(x, kk, lista) for x in arriba for kk, lista in (x["capa"].get("claves") or {}).items()]
                        if con and azar.random() < 0.8:
                            c, k, lista = azar.choice(con)
                            t = min(max(p.a_linea(c, azar.choice(lista)[0]), c["inicio"]), p.fin(c))
                        if azar.random() < 0.6:
                            p.clave_quitar(c["id"], CAPA, k, t)
                        else:
                            p.claves_borrar(c["id"], CAPA, azar.choice([k, None]))
                elif op == "pegar" and arriba:
                    p.objeto_pegar_capa(azar.choice(arriba)["id"], azar.choice([oid, oid, "o99"]), 16 / 9.0, azar.choice([16 / 9.0, 4 / 3.0, 9 / 16.0]))
                elif op == "fundido" and arriba:
                    p.fade(azar.choice(arriba)["id"], azar.choice(["in", "out"]), azar.uniform(0, 2))
                elif op == "efecto" and arriba:
                    p.agregar_efecto(azar.choice(arriba)["id"], azar.choice(["color_basico", "voltear", "rotar", "recortar_bordes", CAPA]), {})
                elif op == "transicion" and arriba:
                    p.poner_transicion(azar.choice(arriba)["grupo"], azar.choice(efectos.TRANSICIONES_ENCIMA), azar.uniform(0.1, 1.5), azar.choice(["in", "out"]))
                elif op == "sin_transicion" and arriba:
                    p.quitar_transicion(azar.choice(arriba)["grupo"], azar.choice(["in", "out"]))
                elif op == "dividir":
                    p.dividir(azar.uniform(0, dur_ahora))
                elif op == "dividir_grupo" and sueltos:
                    c = azar.choice(sueltos)
                    p.dividir(azar.uniform(c["inicio"], p.fin(c)), c["grupo"])
                elif op == "borrar":
                    a, b = sorted((azar.uniform(0, dur_ahora), azar.uniform(0, dur_ahora)))
                    r = p.borrar_rango(a, b)
                    esperado = dur_ahora - r["duracion"]
                elif op == "recortar":
                    a, b = sorted((azar.uniform(0, dur_ahora), azar.uniform(0, dur_ahora)))
                    p.recortar_a(a, b)
                elif op == "insertar":
                    p.insertar_fuente(azar.choice([otro, mudo, fid]), azar.choice([None, azar.uniform(0, dur_ahora)]))
                elif op == "mover_grupo":
                    p.mover_grupo(azar.choice(p.pista("V1")["clips"])["grupo"], azar.uniform(0, dur_ahora))
                elif op == "velocidad_principal":
                    p.velocidad(azar.choice(p.pista("V1")["clips"])["grupo"], azar.choice([0.5, 1.0, 2.0]))
                elif op == "borde_principal":
                    c = azar.choice(p.pista("V1")["clips"])
                    lado = azar.choice(["inicio", "fin"])
                    p.recortar_borde(c["grupo"], lado, (c["inicio"] if lado == "inicio" else p.fin(c)) + azar.uniform(-1, 1))
                elif op == "audio":
                    p.agregar_audio(musica, azar.uniform(0, dur_ahora), azar.uniform(0, 20), azar.uniform(20, 40))
                elif op == "deshacer":
                    p.deshacer()
                elif op == "rehacer":
                    p.rehacer()
                else:
                    continue
            except ErrorEdicion:
                if estado(p) != antes:
                    malos.append((semilla, paso, op, "un error dejó el estado cambiado"))
                    break
                continue
            total_ops += 1
            hechas[op] = hechas.get(op, 0) + 1
            problemas = p.validar()
            if problemas:
                malos.append((semilla, paso, op, problemas[:2]))
                break
            if esperado is not None and abs(p.duracion() - esperado) > 1e-4:
                malos.append((semilla, paso, op, "duracion %s, esperaba %s" % (p.duracion(), esperado)))
                break
            v1 = p.pista("V1")["clips"]
            a1 = p.pista("A1")["clips"] if any(x["id"] == "A1" for x in p.pistas) else []
            # la principal: sin huecos y con su audio en su lugar, como siempre
            t, mal = 0.0, None
            por_grupo = {c["grupo"]: c for c in a1}
            for cv in v1:
                if abs(cv["inicio"] - t) > 1e-4:
                    mal = "hueco en V1 en %s" % t
                ca = por_grupo.get(cv["grupo"])
                if (p.fuentes[cv["fuente"]]["pistas_audio"] > 0) != (ca is not None):
                    mal = "un clip de V1 sin su audio (o con uno de más)"
                elif ca is not None and (abs(cv["inicio"] - ca["inicio"]) > 1e-4 or abs(cv["desde"] - ca["desde"]) > 1e-4 or abs(cv["hasta"] - ca["hasta"]) > 1e-4):
                    mal = "video y audio de la principal se desincronizaron"
                t = p.fin(cv)
            # lo de arriba: a lo sumo dos pistas, cada clip con su lugar y su audio (si el archivo tiene) en el mismo lugar, fuera de A1
            pistas_arriba = [x for x in p.pistas if p.es_de_arriba(x)]
            if len(pistas_arriba) > 2 or any(x["id"] not in PISTAS_DE_ARRIBA or not x["clips"] for x in pistas_arriba):
                mal = "pistas de arriba de más, vacías o con otro nombre: %s" % [x["id"] for x in pistas_arriba]
            for x in pistas_arriba:
                for cv in x["clips"]:
                    grupo = [(pp["id"], c) for pp, c in p.clips_del_grupo(cv["grupo"]) if c is not cv]
                    if "capa" not in cv:
                        mal = "un clip de arriba sin lugar en la imagen"
                    if any(pid in ("V1", "A1") or pp_tipo(p, pid) != "audio" for pid, _ in grupo) or len(grupo) > 1:
                        mal = "un clip de arriba enlazado con algo que no es su audio"
                    for _, ca in grupo:
                        if abs(cv["inicio"] - ca["inicio"]) > 1e-4 or abs(cv["desde"] - ca["desde"]) > 1e-4 or abs(cv["hasta"] - ca["hasta"]) > 1e-4 or cv["fuente"] != ca["fuente"]:
                            mal = "un clip de arriba y su audio se desincronizaron"
            con_transicion = any(c.get("transicion") or c.get("transicion_salida") for x in pistas_arriba for c in x["clips"])
            if (version_de(p.pistas) >= 4) != bool(pistas_arriba) or (version_de(p.pistas) == 5) != con_transicion:
                mal = "la versión del formato no coincide con que haya clips arriba, o con que tengan transiciones"
            if mal:
                malos.append((semilla, paso, op, mal))
                break
            if pistas_arriba:
                con_arriba += 1
        else:
            while p.puede_deshacer():
                p.deshacer()
            if estado(p) != inicial:
                malos.append((semilla, "fin", "deshacer todo", "no volvió al estado inicial"))
    ok(not malos, f"{n_secuencias} secuencias al azar ({total_ops} operaciones, {con_arriba} con algo en las pistas de arriba): todo válido, sincronizado, la principal sin huecos, y deshacible",
       str(malos[:2]))
    ok(con_arriba > total_ops * 0.4, "y la mayoría de las operaciones se hizo con clips en las pistas de arriba (la prueba recorre lo nuevo)", "%d de %d" % (con_arriba, total_ops))
    if n_secuencias >= 300:
        nuevas = ("encima", "mover", "de_pista", "eliminar", "borrar_grupo_arriba", "borde", "velocidad", "reversa", "repetir", "capa", "clave", "clave_quitar",
                  "pegar", "fundido", "efecto", "dividir_grupo", "mover_grupo", "insertar", "borrar", "velocidad_principal", "borde_principal",
                  "transicion")
        pocas = {k: hechas.get(k, 0) for k in nuevas if hechas.get(k, 0) < 15}
        ok(not pocas, "cada operación terminó bien por lo menos 15 veces (no es que siempre dé error)", str(pocas) + " " + str(sorted(hechas.items())))


def pp_tipo(p, pid):
    return next(x["tipo"] for x in p.pistas if x["id"] == pid)


def main():
    parte_poner()
    parte_cortes()
    parte_sueltos()
    parte_principal()
    parte_capa()
    parte_objeto()
    parte_validar()
    parte_propiedades()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
