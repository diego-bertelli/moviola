# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Buscar el ritmo de una música (motor/ritmo.py) y sus marcas en el proyecto. Sin ventana.

  1. El motor, con música de pulso conocido (musica_de_prueba.py): que las marcas caigan sobre los pulsos, en el nivel que
     corresponde (o al doble o a la mitad, que se corrige con un botón), sin corrimiento, siguiendo un tema que se acelera, con
     el volumen bajo y con silencio al principio.
  2. Lo que no tiene pulso no recibe marcas: algo con forma de habla, ruido, silencio, un tono parejo.
  3. Las marcas en el proyecto: poner, deshacer, «Doble», «Mitad» (con el cursor eligiendo cuál mitad), poner y sacar una a mano,
     quitar; guardar y abrir; un archivo de proyecto con marcas rotas se abre igual, sin ellas.
  4. Con FFmpeg y por la API (HTTP): un MP3, el tramo que usa el clip, el audio de un video que arranca tarde, y los errores.

La música de mentira no dice qué tan bien anda con un tema cualquiera: eso se prueba a mano con música de verdad.

Uso:  python -I pruebas/prueba_ritmo.py
"""

import json
import os
import random
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ["EDITOR_SIN_GPU"] = "1"
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-ritmo-"), "ajustes.json")

import numpy as np  # noqa: E402

import musica_de_prueba as mus  # noqa: E402
from motor import ritmo  # noqa: E402
from motor import proyecto as mp  # noqa: E402
from motor.proyecto import Proyecto, ErrorEdicion  # noqa: E402

TMP = tempfile.mkdtemp(prefix="prueba-ritmo-archivos-")
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def curva_de(muestras):
    """La curva de golpes de unas muestras, por el mismo camino que el motor (de a pedazos), sin FFmpeg."""
    y = mus.a_11k(muestras)
    return ritmo.golpes(ritmo._bandas(y[i:i + 50000] for i in range(0, len(y), 50000)))


def falla(funcion, *args):
    """El mensaje del error que da la función, o None si no da ninguno."""
    try:
        funcion(*args)
    except (ritmo.ErrorRitmo, ErrorEdicion) as e:
        return str(e)
    return None


# ------------------------------------------------------------------ 1 y 2: el motor

EXACTOS = [("rock", 92, {}), ("rock", 105, {}), ("rock", 120, {}), ("rock", 128, {}), ("rock", 140, {}),
           ("bailable", 92, {}), ("bailable", 120, {}), ("bailable", 128, {}), ("sincopado", 105, {}), ("sincopado", 120, {}),
           ("vals", 96, {"compas": 3}),
           ("rock", 110, {"vaiven": 0.17}), ("rock", 126, {"humano": 0.012}), ("rock", 132, {"nivel": 0.02}),
           ("rock", 100, {"deriva": 0.15}), ("bailable", 118, {"deriva": -0.12})]
DE_NIVEL = [("rock", 64, {}, ("igual", "doble")), ("bailable", 174, {}, ("igual", "mitad", "mitad2")),
            ("vals", 150, {"compas": 3}, ("igual", "mitad", "mitad2")),
            ("sin_bateria", 128, {}, ("igual", "doble", "mitad", "mitad2", "contra"))]


def parte_motor():
    print("=== 1. el motor, con música de pulso conocido ===")
    t0 = time.time()
    corrimientos, flojos, fuerzas = [], [], []
    for estilo, bpm, extra in EXACTOS:
        x, verdad = mus.tema(bpm, 30, estilo, semilla=bpm, **extra)
        r = ritmo.de_la_curva(curva_de(x))
        nivel, acierto, corrimiento = mus.mejor_nivel(r["segundos"], verdad)
        corrimientos.append(corrimiento)
        fuerzas.append(r["fuerza"])
        if nivel != "igual" or acierto < 0.9:
            flojos.append("%s %d %s: nivel %s, acierto %.2f" % (estilo, bpm, extra, nivel, acierto))
        elif not extra.get("deriva") and abs(r["bpm"] - bpm) > 0.02 * bpm:
            flojos.append("%s %d %s: dice %.1f por minuto" % (estilo, bpm, extra, r["bpm"]))
    ok(not flojos, "%d temas entre 92 y 140 por minuto: marcas sobre los pulsos (acierto de 0,9 o más) y el tempo justo" % len(EXACTOS),
       "; ".join(flojos))
    ok(abs(float(np.mean(corrimientos))) < 0.005 and max(abs(c) for c in corrimientos) < 0.012,
       "las marcas no llegan ni antes ni después del golpe (menos de 5 ms en promedio)",
       "promedio %.1f ms, peor %.1f ms" % (1000 * float(np.mean(corrimientos)), 1000 * max(abs(c) for c in corrimientos)))
    ok(min(fuerzas) > 2 * ritmo.FUERZA_MIN, "y la fuerza del pulso queda lejos del mínimo", "la más baja %.2f" % min(fuerzas))

    flojos = []
    for estilo, bpm, extra, admitidos in DE_NIVEL:
        x, verdad = mus.tema(bpm, 30, estilo, semilla=bpm, **extra)
        r = ritmo.de_la_curva(curva_de(x))
        nivel, acierto, _ = mus.mejor_nivel(r["segundos"], verdad)
        if nivel not in admitidos or acierto < 0.9:
            flojos.append("%s %d: nivel %s, acierto %.2f" % (estilo, bpm, nivel, acierto))
    ok(not flojos, "muy lento, muy rápido o sin batería: puede quedar al doble, a la mitad o a contratiempo, pero sobre los pulsos",
       "; ".join(flojos))

    x, verdad = mus.tema(124, 30, "bailable", semilla=3, silencio=6.0)
    r = ritmo.de_la_curva(curva_de(x))
    ok(r["segundos"][0] > 5.5 and mus.mejor_nivel(r["segundos"], verdad)[:2] == ("igual", 1.0),
       "con 6 segundos de silencio antes: ninguna marca en el silencio", "primera marca en %.2f" % r["segundos"][0])
    x, verdad = mus.tema(96, 40, "rock", semilla=9, deriva=0.3)
    r = ritmo.de_la_curva(curva_de(x))
    nivel, acierto, _ = mus.mejor_nivel(r["segundos"], verdad)
    ok(nivel == "igual" and acierto >= 0.9, "un tema que termina un 30 % más rápido de lo que empieza: lo sigue", "%s %.2f" % (nivel, acierto))
    x, verdad = mus.tema(120, 20, "rock", semilla=1)
    ok(ritmo.de_la_curva(curva_de(x)) == ritmo.de_la_curva(curva_de(x)), "dos veces lo mismo da lo mismo")
    primeras = ritmo.de_la_curva(curva_de(x))["segundos"][:2]
    ok(verdad[0] == 0.0 and primeras[0] < 0.02 and abs(primeras[1] - 0.5) < 0.02, "un tema que arranca con un golpe en el segundo cero: ese pulso también se marca",
       str(primeras))
    ok(all(b > a for a, b in zip(r["segundos"], r["segundos"][1:])) and r["segundos"][0] >= 0, "las marcas salen en orden y ninguna antes del cero")
    print("      (%.1f s)" % (time.time() - t0))

    print("=== 2. lo que no tiene pulso no recibe marcas ===")
    for semilla in (1, 2, 3):
        e = falla(ritmo.de_la_curva, curva_de(mus.habla(30, semilla)))
        ok(e is not None and "No encontré un ritmo claro" in e, "algo con forma de habla (%d): no encuentra un ritmo y lo dice" % semilla, str(e))
    azar = np.random.default_rng(5)
    ok(falla(ritmo.de_la_curva, curva_de((azar.standard_normal(30 * mus.SR) * 0.1).astype(np.float32))) is not None, "ruido parejo: tampoco")
    ok(len(curva_de(np.zeros(10 * mus.SR, np.float32))) == 0, "silencio: no hay curva de golpes")
    tono = (0.3 * np.sin(2 * np.pi * 440 * np.arange(20 * mus.SR) / mus.SR)).astype(np.float32)
    ok(falla(ritmo.de_la_curva, curva_de(tono)) is not None, "un tono parejo: tampoco")
    ok(ritmo.tempo(np.ones(50, np.float32)) == (0.0, 0.0), "una curva más corta que tres pulsos lentos: sin tempo")


# ------------------------------------------------------------------ 3: el proyecto

def proyecto_de_prueba():
    """Un video de 20 s (V1 y A1) y una música de 100 s puesta en el segundo 2, usando del 10 al 50."""
    p = Proyecto()
    v = p.agregar_fuente("/nada/video.mp4", "video", 20.0, [i / 30.0 for i in range(600)], 1)
    p.nuevo_desde_fuente(v)
    m = p.agregar_fuente("/nada/musica.mp3", "audio", 100.0, None, 1)
    cid = p.agregar_audio(m, inicio=2.0, desde=10.0, hasta=50.0)
    return p, v, m, cid


def parte_proyecto():
    print("=== 3. las marcas en el proyecto ===")
    p, v, m, cid = proyecto_de_prueba()
    marcas = [round(10.0 + 0.5 * k, 4) for k in range(81)]                 # 120 por minuto, del 10 al 50
    ok(p.ritmo == {} and p.a_dict()["ritmo"] == {}, "un proyecto nuevo no tiene ritmo")
    n = p.ritmo_poner(m, list(reversed(marcas)) + [10.0, 10.01], 10.0, 50.0)
    ok(n == 81 and p.ritmo[m]["marcas"] == marcas and p.ritmo[m]["bpm"] == 120.0, "poner: quedan ordenadas, sin repetidas ni pegadas, con su BPM",
       "%d marcas, %s" % (n, p.ritmo.get(m, {}).get("bpm")))
    ok(p.validar() == [] and p.puede_deshacer(), "el proyecto sigue siendo válido y es un paso de «Deshacer»", str(p.validar()))
    p.deshacer()
    ok(p.ritmo == {}, "deshacer las saca")
    p.rehacer()
    ok(p.ritmo[m]["marcas"] == marcas, "rehacer las devuelve")
    ok(p.a_dict(())["version"] == 1, "las marcas no cambian la versión del formato (no cambian lo que se exporta)")

    # otro tramo del mismo archivo, analizado después: no pisa el anterior
    otras = [60.0 + 0.4 * k for k in range(26)]                           # 150 por minuto, del 60 al 70
    p.ritmo_poner(m, otras, 60.0, 70.0)
    ok(p.ritmo[m]["marcas"][:81] == marcas and len(p.ritmo[m]["marcas"]) == 107, "poner otro tramo del mismo archivo conserva las marcas del primero")
    p.ritmo_poner(m, [10.0 + 0.25 * k for k in range(161)], 10.0, 50.0)
    ok(len(p.ritmo[m]["marcas"]) == 161 + 26 and p.ritmo[m]["marcas"][-26] == 60.0, "y volver a buscar en el primero reemplaza solo las de ese tramo")
    p.deshacer()

    for malo, que in (([1.0, float("nan")], "un NaN"), ([1.0, "2"], "un texto"), ([True, 2.0], "un booleano"), ("12", "algo que no es una lista"),
                      ([0.0] * (mp.RITMO_MARCAS_MAX + 1), "demasiadas")):
        antes = json.dumps(p.ritmo, sort_keys=True)
        ok(falla(p.ritmo_poner, m, malo) is not None and json.dumps(p.ritmo, sort_keys=True) == antes, "poner con %s: error y no cambia nada" % que)
    ok(falla(p.ritmo_poner, "s99", [1.0, 2.0]) is not None, "poner en un archivo que no está: error")
    p.ritmo_poner(m, [-5.0, 3.0, 4.0, 500.0])
    ok(p.ritmo[m]["marcas"] == [3.0, 4.0], "las marcas de antes del cero o de después del final del archivo no se guardan")
    p.deshacer()

    # doble y mitad
    p.ritmo_doble(cid)
    del_tramo = [x for x in p.ritmo[m]["marcas"] if x <= 50.0]
    ok(len(del_tramo) == 161 and p.ritmo[m]["bpm"] == 240.0 and del_tramo[1] == 10.25, "«Doble»: una marca más entre cada dos (el BPM se duplica)",
       "%d, %s" % (len(del_tramo), p.ritmo[m]["bpm"]))
    ok([x for x in p.ritmo[m]["marcas"] if x > 50.0] == [round(x, 4) for x in otras], "sin tocar las del otro tramo, que este clip no usa")
    # el cursor está en el segundo 2,25 de la línea: es el 10,25 de la fuente, una de las marcas nuevas
    p.ritmo_mitad(cid, 2.25)
    del_tramo = [x for x in p.ritmo[m]["marcas"] if x <= 50.0]
    ok(del_tramo[:3] == [10.25, 10.75, 11.25] and len(del_tramo) == 80, "«Mitad» con el cursor sobre una marca: queda la mitad que la tiene",
       str(del_tramo[:3]))
    p.deshacer()
    p.ritmo_mitad(cid, 2.0)
    ok([x for x in p.ritmo[m]["marcas"] if x <= 50.0] == marcas, "y con el cursor sobre una de las originales, «Doble» y «Mitad» vuelven a lo de antes")
    p.ritmo_mitad(cid)
    ok([x for x in p.ritmo[m]["marcas"] if x <= 50.0] == marcas[::2] and p.ritmo[m]["bpm"] in (60.0, 150.0), "«Mitad» sin cursor: queda la de la primera marca")
    p.deshacer()

    # un hueco en el medio (dos tramos de la misma música): no se rellena y la cuenta de pulsos sigue del otro lado
    q, _, m2, c2 = proyecto_de_prueba()
    con_hueco = [10.0 + 0.5 * k for k in range(10)] + [20.0 + 0.5 * k for k in range(10)]        # falta del 15 al 19,5: 11 pulsos
    q.ritmo_poner(m2, con_hueco)
    q.ritmo_doble(c2)
    ok(len(q.ritmo[m2]["marcas"]) == 38 and 17.25 not in q.ritmo[m2]["marcas"], "«Doble» no pone una marca en el medio de un hueco")
    q.deshacer()
    q.ritmo_mitad(c2, 2.0)
    ok(q.ritmo[m2]["marcas"] == [10.0, 11.0, 12.0, 13.0, 14.0, 20.0, 21.0, 22.0, 23.0, 24.0], "«Mitad» cuenta los pulsos del hueco: del otro lado sigue en fase",
       str(q.ritmo[m2]["marcas"]))
    ok(falla(q.ritmo_doble, "c1") is not None and "sonido" in falla(q.ritmo_doble, "c1"), "con el clip de video: pide un clip con sonido")
    ok(falla(q.ritmo_doble, "c999") is not None, "con un clip que no existe: error")

    # una marca a mano
    ok(p.ritmo_marca(cid, 2.1) is True and 10.1 in p.ritmo[m]["marcas"], "una marca a mano en el cursor (2,1 s de la línea es 10,1 s de la música)")
    ok(p.ritmo_marca(cid, 2.13) is False and 10.1 not in p.ritmo[m]["marcas"], "otra vez casi en el mismo lugar: la saca")
    ok(falla(p.ritmo_marca, cid, 60.0) is not None, "con el cursor fuera del clip: error claro", str(falla(p.ritmo_marca, cid, 60.0)))
    ok(falla(p.ritmo_marca, cid, float("inf")) is not None and falla(p.ritmo_marca, cid, "2") is not None, "con un instante que no es un número: error")
    r, _, m3, c3 = proyecto_de_prueba()
    ok(r.ritmo_marca(c3, 5.0) is True and r.ritmo[m3] == {"bpm": 0.0, "marcas": [13.0]}, "en un clip sin ritmo buscado también se puede marcar a mano",
       str(r.ritmo.get(m3)))
    r.velocidad(r.clip(c3)[1]["grupo"], 2.0)
    ok(r.ritmo_marca(c3, 4.0) is True and r.ritmo[m3]["marcas"] == [13.0, 14.0], "con el clip al doble de velocidad, la marca cae en el segundo justo de la música",
       str(r.ritmo[m3]["marcas"]))

    # quitar
    p.ritmo_quitar(cid)
    ok(m in p.ritmo and p.ritmo[m]["marcas"] == [round(x, 4) for x in otras], "«Quitar» saca las del tramo del clip y deja las demás")
    ok(falla(p.ritmo_quitar, cid) is not None, "quitar donde no hay: error claro")
    p.deshacer()

    # guardar y abrir
    ruta = os.path.join(TMP, "con-ritmo.moviola")
    p.guardar(ruta)
    crudo = json.load(open(ruta, encoding="utf-8"))
    ok(crudo["version"] == 1 and crudo["ritmo"][m]["marcas"][:2] == [10.0, 10.5], "guardar: el archivo lleva las marcas y sigue siendo versión 1")
    otro = Proyecto.cargar(ruta)
    ok(otro.ritmo == p.ritmo and otro.validar() == [], "abrir: las marcas vuelven iguales")
    limpio, _, _, _ = proyecto_de_prueba()
    limpio.guardar(os.path.join(TMP, "sin-ritmo.moviola"))
    ok("ritmo" not in json.load(open(os.path.join(TMP, "sin-ritmo.moviola"), encoding="utf-8")), "un proyecto sin marcas se guarda sin esa parte (igual que antes)")

    # un archivo de proyecto con el ritmo roto se abre igual
    for roto, que in (("texto", "un texto"), ([1, 2], "una lista"), ({m: {"marcas": "x"}}, "marcas que no son una lista"),
                      ({"s99": {"marcas": [1.0, 2.0]}}, "un archivo que no está"), ({m: [1.0, 2.0]}, "una lista donde va el ritmo de un archivo")):
        crudo["ritmo"] = roto
        ok(Proyecto.cargar_dict(json.loads(json.dumps(crudo))).ritmo == {}, "abrir con %s en el ritmo: se abre, sin marcas" % que)
    crudo["ritmo"] = {m: {"bpm": "mucho", "marcas": [5.0, 1.0, 1.01, float("nan"), -3.0, "a", True, 2.0, 1e12, None]}}
    abierto = Proyecto.cargar_dict(crudo)
    ok(abierto.ritmo == {m: {"bpm": 20.0, "marcas": [1.0, 2.0, 5.0]}} and abierto.validar() == [],
       "abrir con marcas mezcladas con basura: quedan las buenas, en orden", str(abierto.ritmo))
    abierto.ritmo[m]["marcas"] = [3.0, 1.0]
    ok(any("ritmo" in x for x in abierto.validar()), "validar avisa si las marcas quedaran desordenadas")

    # copias y limpieza
    copia = p.instantanea()
    ok(copia.ritmo == p.ritmo and copia.ritmo is not p.ritmo, "la copia para trabajar aparte lleva el ritmo")
    v_antes = p.versiones()
    p.volumen(cid, 0.5)
    ok(p.versiones()["ritmo"] == v_antes["ritmo"], "otra edición no cambia la versión de la parte «ritmo» (la página no la vuelve a pedir)")
    p.ritmo_marca(cid, 3.3)
    ok(p.versiones()["ritmo"] != v_antes["ritmo"], "y una marca nueva sí")
    p.eliminar_clip(cid)
    p.quitar_fuente(m)
    ok(m not in p.ritmo and p.validar() == [], "sacar el archivo del proyecto se lleva sus marcas")

    # muchas operaciones al azar: el proyecto nunca queda roto
    azar = random.Random(7)
    p, v, m, cid = proyecto_de_prueba()
    for paso in range(400):
        que = azar.choice(("poner", "doble", "mitad", "marca", "quitar", "deshacer", "rehacer", "mover"))
        try:
            if que == "poner":
                a = azar.uniform(0, 90)
                p.ritmo_poner(m, [a + azar.uniform(0.2, 0.9) * k for k in range(azar.randint(0, 60))], a, a + 40)
            elif que == "doble":
                p.ritmo_doble(cid)
            elif que == "mitad":
                p.ritmo_mitad(cid, azar.choice((None, azar.uniform(0, 45))))
            elif que == "marca":
                p.ritmo_marca(cid, azar.uniform(0, 45))
            elif que == "quitar":
                p.ritmo_quitar(cid)
            elif que == "deshacer" and p.puede_deshacer():
                p.deshacer()
            elif que == "rehacer" and p.puede_rehacer():
                p.rehacer()
            elif que == "mover":
                p.mover_clip(cid, azar.uniform(0, 5))
        except ErrorEdicion:
            pass
        if p.validar():
            ok(False, "400 operaciones al azar: el proyecto sigue siendo válido", "paso %d (%s): %s" % (paso, que, p.validar()[:2]))
            break
    else:
        ok(True, "400 operaciones al azar: el proyecto sigue siendo válido")


# ------------------------------------------------------------------ 4: con FFmpeg y por la API

def parte_archivos():
    print("=== 4. con FFmpeg y por la API ===")
    import prueba_exportar as ex
    import prueba_edicion_api as pea
    import app
    x, verdad = mus.tema(120, 40, "bailable", semilla=4)
    wav = mus.escribir_wav(os.path.join(TMP, "tema.wav"), x)
    mp3 = os.path.join(TMP, "tema.mp3")
    ex.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "128k", mp3)
    video = ex.crear_fuente(os.path.join(TMP, "video.mp4"), dur=12)
    # un video cuyo sonido es la música, pero que arranca 0,4 s después que la imagen
    tarde = os.path.join(TMP, "musica-tarde.mp4")
    ex.ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=41", "-itsoffset", "0.4", "-i", wav, "-map", "0:v", "-map", "1:a",
              "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-t", "41", tarde)

    # el tramo que usa el clip: del 8 al 30 de la música
    p, _, _ = ex.armar(video)
    cid = ex.agregar_audio_archivo(p, mp3, inicio=1.0, desde=8.0, hasta=30.0)
    r = ritmo.analizar(p, cid)
    nivel, acierto, corrimiento = mus.mejor_nivel(r["marcas"], [t for t in verdad if 8.0 <= t <= 30.0])
    ok(nivel == "igual" and acierto >= 0.95 and abs(r["bpm"] - 120) < 1.5, "un MP3, del segundo 8 al 30: las marcas caen sobre los pulsos, en segundos de la música",
       "%s %.2f, %.1f por minuto" % (nivel, acierto, r["bpm"]))
    ok(abs(corrimiento) < 0.03 and min(r["marcas"]) >= 8.0 and max(r["marcas"]) <= 30.0 and (r["desde"], r["hasta"]) == (8.0, 30.0),
       "sin corrimiento (menos de 30 ms, con lo que agrega el MP3) y ninguna fuera del tramo", "%.1f ms" % (1000 * corrimiento))
    corto = ex.agregar_audio_archivo(p, mp3, inicio=1.0, desde=1.0, hasta=3.0)
    e = falla(ritmo.analizar, p, corto)
    ok(e is not None and "muy corto" in e, "un clip de 2 segundos: dice que es muy corto", str(e))
    e = falla(ritmo.analizar, p, p.pistas[0]["clips"][0]["id"])
    ok(e is not None and "sonido" in e, "el clip de video: pide un clip con sonido", str(e))
    ok(ritmo.SEGUNDOS_MAX == 1200 and falla(ritmo.analizar, _proyecto_largo(mp3), "c1") is not None, "un clip de más de 20 minutos: dice que es muy largo")

    # el audio del propio video, que arranca tarde: los pulsos están 0,4 s más adelante en el tiempo del video
    p, _, _ = ex.armar(tarde)
    a1 = next(x for x in p.pistas if x["id"] == "A1")["clips"][0]
    r = ritmo.analizar(p, a1["id"])
    nivel, acierto, corrimiento = mus.mejor_nivel(r["marcas"], [t + 0.4 for t in verdad])
    ok(nivel == "igual" and acierto >= 0.95 and abs(corrimiento) < 0.03, "el audio de un video que arranca 0,4 s tarde: las marcas quedan en el tiempo del video",
       "%s %.2f, %.1f ms" % (nivel, acierto, 1000 * corrimiento))

    # algo sin pulso, de verdad por FFmpeg
    habla = mus.escribir_wav(os.path.join(TMP, "habla.wav"), mus.habla(20, 2))
    p, _, _ = ex.armar(video)
    e = falla(ritmo.analizar, p, ex.agregar_audio_archivo(p, habla, inicio=0.0))
    ok(e is not None and "No encontré un ritmo claro" in e, "algo sin pulso: lo dice", str(e))
    mudo = os.path.join(TMP, "mudo.wav")
    ex.ffmpeg("-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", "10", mudo)
    e = falla(ritmo.analizar, p, ex.agregar_audio_archivo(p, mudo, inicio=0.0))
    ok(e is not None and "no tiene sonido" in e, "un audio en silencio: lo dice", str(e))

    # por la API, como lo pide la página
    api = app.API()
    srv = app.crear_servidor(api)
    c = pea.Cliente(srv)
    try:
        s, r = c.llamar("ritmo_buscar", "c1")
        ok(s == 200 and "error" in r, "sin nada abierto: error claro", str(r)[:80])
        c.llamar("abrir", video)
        s, r = c.llamar("agregar_audio", mp3, 0.5)
        cid, fid = r["clip"], r["fuente"]
        s, r = c.llamar("ritmo_buscar", cid)
        hechas = r.get("proyecto", {}).get("ritmo", {}).get(fid, {}).get("marcas", [])
        nivel, acierto, _ = mus.mejor_nivel(hechas, verdad)
        ok(s == 200 and "error" not in r and r["ritmo"]["marcas"] == len(hechas) and abs(r["ritmo"]["bpm"] - 120) < 1.5 and nivel == "igual" and acierto >= 0.95,
           "ritmo_buscar: devuelve el proyecto con las marcas y dice el BPM y cuántas son", str(r.get("ritmo")) + " " + str(r.get("error")))
        ok(r["proyecto"]["puede_deshacer"] and "parcial" in r["proyecto"] and "subtitulos" not in r["proyecto"],
           "es una edición como las demás: respuesta parcial, con la parte «ritmo» porque cambió")
        s, r = c.llamar("editar_volumen", cid, 0.8)
        ok("ritmo" not in r["proyecto"] and r["proyecto"]["versiones"]["ritmo"] > 0, "otra edición no vuelve a mandar las marcas")
        s, r = c.llamar("editar_ritmo_doble", cid)
        ok(len(r["proyecto"]["ritmo"][fid]["marcas"]) == 2 * len(hechas) - 1, "editar_ritmo_doble por la API")
        s, r = c.llamar("editar_ritmo_mitad", cid, 0.5 + hechas[3])
        ok(r["proyecto"]["ritmo"][fid]["marcas"] == hechas, "editar_ritmo_mitad con el cursor sobre una marca original: vuelve a las de antes")
        s, r = c.llamar("editar_ritmo_marca", cid, 0.5 + hechas[3] + 0.2)
        ok(r.get("resultado") is True and len(r["proyecto"]["ritmo"][fid]["marcas"]) == len(hechas) + 1, "editar_ritmo_marca pone una")
        s, r = c.llamar("editar_ritmo_quitar", cid)
        ok(r["proyecto"]["ritmo"] == {}, "editar_ritmo_quitar las saca")
        s, r = c.llamar("editar_deshacer")
        ok(len(r["proyecto"]["ritmo"][fid]["marcas"]) == len(hechas) + 1, "y «Deshacer» las devuelve")
        for malo in ([], [None], [["c1"]], [{"a": 1}], [cid, "x"], [cid, [1.0]], [cid, None, None], [12345]):
            for nombre in ("ritmo_buscar", "editar_ritmo_doble", "editar_ritmo_mitad", "editar_ritmo_marca", "editar_ritmo_quitar"):
                s, r = c.llamar(nombre, *malo)
                if s != 200 or not isinstance(r, dict) or ("error" not in r and nombre != "editar_ritmo_mitad"):
                    ok(False, "pedidos mal formados: error claro, nunca un 500", "%s%r -> %s %s" % (nombre, malo, s, str(r)[:60]))
                    break
            else:
                continue
            break
        else:
            ok(True, "pedidos mal formados: error claro, nunca un 500")
        s, r = c.llamar("proyecto_estado")
        ok(api.proyecto.validar() == [], "y el proyecto sigue siendo válido", str(api.proyecto.validar()))
        ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")
    finally:
        api.cerrar()


def _proyecto_largo(ruta):
    """Un clip de audio que dice durar 21 minutos (no hace falta el archivo: se rechaza antes de leerlo)."""
    p = Proyecto()
    f = p.agregar_fuente(ruta, "audio", 21 * 60.0, None, 1)
    p.pistas.append({"id": "A2", "tipo": "audio", "clips": [], "silenciada": False})
    p.pistas[-1]["clips"].append(p._clip(f, 0.0, 21 * 60.0, 0.0, p._nuevo_grupo(), pista_audio=0))
    return p


def main():
    try:
        parte_motor()
        parte_proyecto()
        parte_archivos()
    except Exception:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones")
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
