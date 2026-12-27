# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un audio suelto va con el video, o queda fijo en la película (`ancla`, motor/proyecto.py).

Uso:  python -I -X utf8 pruebas/prueba_audio_suelto.py

  1. con cuál arranca un audio nuevo, el de un proyecto viejo, el sincronizado y el separado de su video;
  2. cambiar clips de lugar: la música fija, la voz que viaja, el micrófono que se corta, los videos de encima (con sonido y mudos);
  3. insertar, bajar a la principal, bordes, velocidad y repetir;
  4. dos sonidos en el mismo momento: pistas con los mismos ajustes, nunca «se pisen»;
  5. el tramo en negro, guardar y abrir, deshacer;
  6. PROPIEDAD: secuencias al azar; un micrófono sincronizado, comparado con la imagen, y una música fija que no se mueve;
  7. por la API;
  8. exportado: sobre el negro sigue sonando, y cada segundo del micrófono sale con su imagen.
"""

import json
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.environ.setdefault("EDITOR_SIN_GPU", "1")

from motor.proyecto import ErrorEdicion, Proyecto  # noqa: E402
from prueba_pistas import armar, clips, da_error, ids, pista, tramos  # noqa: E402
from prueba_proyecto import cfr, estado  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def dos(corte=4.0):
    """La principal con A (0 a 4) y B (4 a 10). Devuelve también los dos grupos."""
    p, fid, otro, mudo, musica = armar()
    p.dividir(corte)
    ga, gb = [c["grupo"] for c in clips(p, "V1")]
    return p, ga, gb, otro, mudo, musica


def ancla(p, cid):
    return p.clip(cid)[1].get("ancla")


def fuentes(p, pid):
    """(inicio, desde, hasta) de cada clip de una pista: dónde suena, y qué pedazo del archivo."""
    return [(round(c["inicio"], 3), round(c["desde"], 3), round(c["hasta"], 3)) for c in clips(p, pid)]


def parte_arranque():
    print("=== 1. con cuál arranca ===")
    p, ga, gb, otro, mudo, musica = dos()
    casos = [(0.0, 9.0, "fijo", "una música que pasa por los dos clips"), (0.0, 60.0, "fijo", "una más larga que la película"), (1.0, 2.0, "video", "una voz adentro de A"),
             (3.0, 1.5, "video", "un efecto que apenas asoma sobre B"), (2.0, 6.0, "fijo", "una voz larga que pasa de A a B"), (12.0, 3.0, "video", "un sonido después del final")]
    for inicio, largo, espera, que in casos:
        ok(ancla(p, p.agregar_audio(musica, inicio, 0.0, largo)) == espera, "%s: %s" % (que, espera))
    q, _, _, _, m = armar()
    ok(ancla(q, q.agregar_audio(m, 0.0, 0.0, 10.0)) == "fijo", "con un solo clip, la música que lo acompaña entero: fijo (es la de toda la película)")
    c = p.agregar_audio(musica, 0.0, 0.0, 30.0)
    p.colocar_audio(c, 0.0)
    ok(ancla(p, c) == "video", "uno puesto por «Sincronizar por el sonido»: va con el video, aunque pase por varios clips")
    p.desenlazar(ga)
    ok(clips(p, "A1")[0]["ancla"] == "video" and "ancla" not in clips(p, "V1")[0] and not p.validar(), "«Separar audio»: el sonido sigue yendo con el video")
    ok(p.anclar_audio(clips(p, "A1")[0]["id"], "fijo") == 1 and clips(p, "A1")[0]["ancla"] == "fijo", "y se puede dejar fijo")
    antes = estado(p)
    ok("enlazado" in (da_error(p.anclar_audio, clips(p, "A1")[1]["id"], "fijo") or "") and da_error(p.anclar_audio, clips(p, "V1")[0]["id"], "fijo") is not None
       and da_error(p.anclar_audio, c, "otra") is not None and da_error(p.anclar_audio, "c999", "fijo") is not None and estado(p) == antes,
       "uno enlazado, un video, otra palabra o un clip que no está: error claro y no cambia nada")
    q, ga, gb, otro, mudo, musica = dos()
    c = q.agregar_audio(musica, 0.0, 0.0, 9.0)
    q.dividir(5.0, q.clip(c)[1]["grupo"])
    ok(q.anclar_audio(c, "video") == 2 and {x["ancla"] for x in clips(q, "A2")} == {"video"}, "una música cortada en pedazos pegados cambia entera")
    d = json.loads(json.dumps(q.a_dict()))
    for x in d["pistas"]:
        for y in x["clips"]:
            y.pop("ancla", None)
    v = Proyecto.cargar_dict(d)
    ok([x["ancla"] for x in clips(v, "A2")] == ["fijo", "fijo"], "un proyecto viejo, sin el dato, con la música cortada: se mira entera y queda fija", str([x["ancla"] for x in clips(v, "A2")]))
    d["pistas"][-1]["clips"][0]["ancla"] = "rara"
    ok(any("ancla" in x for x in Proyecto.cargar_dict(d).validar()), "y una inventada en el archivo no pasa la revisión")


def parte_lugar():
    print("=== 2. cambiar clips de lugar ===")
    p, ga, gb, otro, mudo, musica = dos()
    p.agregar_audio(musica, 0.03, 0.0, 9.0)
    p.mover_grupo(gb, 0.0)
    ok(tramos(p, "A2") == [(0.03, 9.03)], "la música fija no se mueve, aunque no arranque justo en cero")
    p, ga, gb, otro, mudo, musica = dos()
    p.agregar_audio(musica, 0.0, 0.0, 3.0), p.anclar_audio(p.agregar_audio(musica, 3.03, 3.0, 9.0), "fijo"), p.anclar_audio(clips(p, "A2")[0]["id"], "fijo")
    antes = tramos(p, "A2")
    p.mover_grupo(gb, 0.0)
    ok(tramos(p, "A2") == antes, "ni una cortada con un huequito en el medio: no se separan los pedazos", str(tramos(p, "A2")))
    for inicio, que in ((0.0, "desde el principio de A"), (1.0, "en el medio de A")):
        p, ga, gb, otro, mudo, musica = dos()
        p.agregar_audio(musica, inicio, 0.0, 2.0)
        p.mover_grupo(gb, 0.0)
        ok(tramos(p, "A2") == [(6.0 + inicio, 8.0 + inicio)], "una voz %s va con A cuando B pasa adelante" % que, str(tramos(p, "A2")))
        p.mover_grupo(ga, 0.0)
        ok(tramos(p, "A2") == [(inicio, inicio + 2.0)], "y vuelve con él")
    p, ga, gb, otro, mudo, musica = dos()
    p.agregar_audio(musica, 5.0, 0.0, 1.0)
    p.mover_grupo(gb, 0.0)
    ok(tramos(p, "A2") == [(1.0, 2.0)], "un sonido 1 s adentro de B va con B (antes quedaba sobre A)", str(tramos(p, "A2")))
    p, ga, gb, otro, mudo, musica = dos()
    c = p.agregar_audio(musica, 0.0, 0.0, 10.0)
    p.anclar_audio(c, "video")
    p.mover_grupo(gb, 0.0)
    ok(fuentes(p, "A2") == [(0.0, 4.0, 10.0), (6.0, 0.0, 4.0)], "un micrófono entero, de punta a punta: se corta y cada pedazo va con su clip", str(fuentes(p, "A2")))
    for con_sonido in (True, False):
        p, ga, gb, otro, mudo, musica = dos()
        p.poner_encima(otro if con_sonido else mudo, 0.0)
        p.agregar_audio(musica, 0.0, 0.0, 9.0)
        p.mover_grupo(gb, 0.0)
        ok(clips(p, "V2")[0]["inicio"] == 6.0 and any(tramos(p, x) == [(0.0, 9.0)] for x in ids(p)) and not p.validar(), "un video de encima %s, en el segundo cero, va con su clip; la música fija no" % ("con sonido" if con_sonido else "mudo"))
    p, ga, gb, otro, mudo, musica = dos()
    p.poner_encima(otro, 0.0), p.poner_encima(otro, 4.0)
    ok(da_error(p.mover_grupo, gb, 0.0) is None and tramos(p, "V2") == [(0.0, 4.0), (6.0, 10.0)], "dos videos de encima pegados, uno sobre cada clip: cada uno con el suyo")
    p, _, otro, mudo, musica = armar()
    p.poner_encima(mudo, 0.0), p.recortar_borde(clips(p, "V1")[0]["grupo"], "inicio", 0.0333)
    antes = p.agregar_audio(musica, 0.0, 0.0, 40.0)
    p.dejar_en_negro_rango(0.0, 5.0)
    p.mover_grupo(clips(p, "V1")[0]["grupo"], 0.0)
    ok(p.clip(antes)[1]["inicio"] == 0.0 and not p.validar(), "con un solo clip en la principal, la fija tampoco se mueve")


def parte_largo():
    print("=== 3. insertar, bajar, bordes, velocidad, repetir ===")
    def con(modo, inicio=0.0, largo=10.0):
        p, ga, gb, otro, mudo, musica = dos()
        c = p.agregar_audio(musica, inicio, 0.0, largo)
        p.anclar_audio(c, modo)
        return p, ga, gb, otro, mudo
    hacer = [("insertar al principio", lambda p, ga, gb, o, m: p.insertar_fuente(o, 0.0), [(4.0, 0.0, 10.0)]),
             ("insertar en el corte", lambda p, ga, gb, o, m: p.insertar_fuente(o, 4.0), [(0.0, 0.0, 4.0), (8.0, 4.0, 10.0)]),
             ("bajar uno de encima", lambda p, ga, gb, o, m: p.bajar_a_la_principal(p.poner_encima(m, 4.0)["grupo"], 4.0), [(0.0, 0.0, 4.0), (7.0, 4.0, 10.0)]),
             ("acortar el final de A", lambda p, ga, gb, o, m: p.recortar_borde(ga, "fin", 3.0), [(0.0, 0.0, 3.0), (3.0, 4.0, 10.0)]),
             ("acortar el principio de B", lambda p, ga, gb, o, m: p.recortar_borde(gb, "inicio", 6.0), [(0.0, 0.0, 4.0), (4.0, 6.0, 10.0)]),
             ("repetir A", lambda p, ga, gb, o, m: p.repetir_grupo(ga, 2), [(0.0, 0.0, 4.0), (8.0, 4.0, 10.0)]),
             ("A al doble", lambda p, ga, gb, o, m: p.velocidad(ga, 2.0), [(0.0, 0.0, 4.0), (2.0, 4.0, 10.0)]),
             ("A a la mitad", lambda p, ga, gb, o, m: p.velocidad(ga, 0.5), [(0.0, 0.0, 4.0), (8.0, 4.0, 10.0)])]
    for que, f, espera in hacer:
        p, *r = con("video")
        f(p, *r)
        ok(fuentes(p, "A2") == espera and not p.validar(), "%s: el micrófono sigue a la imagen" % que, str(fuentes(p, "A2")))
        p, *r = con("fijo")
        f(p, *r)
        ok(fuentes(p, "A2") == [(0.0, 0.0, 10.0)] and not p.validar(), "%s: la música fija no se entera" % que, str(fuentes(p, "A2")))
    p, ga, gb, otro, mudo = con("video")
    p.velocidad(ga, 2.0)
    ok([c["velocidad"] for c in clips(p, "A2")] == [2.0, 1.0], "el pedazo del micrófono que acompaña al clip cambia de velocidad con él")
    p, ga, gb, otro, mudo = con("video", 1.0, 1.0)
    p.velocidad(ga, 0.5)
    ok(tramos(p, "A2") == [(2.0, 3.0)] and clips(p, "A2")[0]["velocidad"] == 1.0, "un efecto sigue en el mismo momento de la imagen, sin deformarse", str(tramos(p, "A2")))
    p, ga, gb, otro, mudo = con("video", 3.5, 2.5)
    p.insertar_fuente(otro, 4.0)
    ok(tramos(p, "A2") == [(7.5, 10.0)], "un sonido que asoma medio segundo sobre A va entero con B: no se corta", str(tramos(p, "A2")))
    p, ga, gb, otro, mudo = con("fijo")
    p.borrar_rango(4.0, 6.0)
    ok(sum(c["hasta"] - c["desde"] for c in clips(p, "A2")) == 8.0, "borrar un tramo saca ese tiempo de toda la película, también de la fija")
    p, ga, gb, otro, mudo, musica = dos()
    p.desenlazar(ga)
    suelto = clips(p, "A1")[0]
    p.velocidad(suelto["grupo"], 2.0)
    ok(tramos(p, "V1") == [(0.0, 4.0), (4.0, 10.0)] and p.fin(p.clip(suelto["id"])[1]) == 2.0, "cambiarle la velocidad a un sonido separado no corre la película")


def parte_pisadas():
    print("=== 4. dos sonidos en el mismo momento ===")
    p, ga, gb, otro, mudo, musica = dos()
    fija = p.agregar_audio(musica, 0.0, 0.0, 3.0)
    p.anclar_audio(fija, "fijo")
    va = p.agregar_audio(musica, 4.5, 0.0, 2.0)
    pid = p.clip(fija)[0]["id"]
    ok(p.clip(va)[0]["id"] == pid, "(las dos en la misma pista)")
    p.silenciar(pid, True)
    p.ducking(pid, True, 9)
    e = da_error(p.mover_grupo, gb, 0.0)
    pa, pb = p.clip(fija)[0], p.clip(va)[0]
    ok(e is None and pa is not pb and p.clip(va)[1]["inicio"] == 0.5 and p.clip(fija)[1]["inicio"] == 0.0 and not p.validar(), "B pasa adelante con su sonido, que cae sobre la fija: a otra pista", str(e))
    ok(pb["silenciada"] and pb["ducking"] == pa["ducking"], "con los mismos ajustes: silenciada y «bajar cuando habla»", str(pb.get("ducking")))
    p.deshacer()
    ok(len(ids(p)) == 3 and p.clip(va)[1]["inicio"] == 4.5, "y se deshace en un paso")


def parte_negro():
    print("=== 5. el negro, guardar y deshacer ===")
    for modo in ("video", "fijo"):
        p, ga, gb, otro, mudo, musica = dos()
        p.anclar_audio(p.agregar_audio(musica, 0.0, 0.0, 10.0), modo)
        p.dejar_en_negro(ga)
        ok(fuentes(p, "A2") == [(0.0, 0.0, 10.0)], "un clip queda en negro: el audio (%s) sigue entero" % modo)
        p.insertar_fuente(otro, 10.0)
        g = clips(p, "V1")[-1]["grupo"]
        p.mover_grupo(g, 0.0)
        ok(sum(c["hasta"] - c["desde"] for c in clips(p, "A2")) == 10.0 and clips(p, "A2")[0]["inicio"] == 0.0, "y al llenar el negro con otro clip, también", str(fuentes(p, "A2")))
        antes = estado(p)
        v = Proyecto.cargar_dict(json.loads(json.dumps(p.a_dict())), lambda f: next(x["tiempos"] for x in p.fuentes.values() if x["ruta"] == f["ruta"]))
        ok([[c.get("ancla") for c in x["clips"]] for x in v.pistas] == [[c.get("ancla") for c in x["clips"]] for x in p.pistas] and not v.validar(), "guardar y abrir conserva la elección")
        while p.puede_deshacer():
            p.deshacer()
        while p.puede_rehacer():
            p.rehacer()
        ok(estado(p) == antes, "deshacer todo y rehacer todo")
    p, ga, gb, otro, mudo, musica = dos()
    p.dejar_en_negro(ga, "imagen")
    ok(clips(p, "A1")[0].get("ancla") == "video", "«En negro solo la imagen»: el sonido que queda va con el video")


def parte_azar(semillas=1500):
    print("=== 6. propiedades, al azar ===")
    malos, hechas, revisados = [], 0, 0
    for s in range(semillas):
        r = random.Random(s)
        p = Proyecto()
        cam = p.agregar_fuente("cam.mp4", "video", 20.0, cfr(600, 30.0), 1)
        p.nuevo_desde_fuente(cam)
        otro = p.agregar_fuente("otro.mp4", "video", 4.0, cfr(100, 25.0), 1)
        mic = p.agregar_fuente("mic.wav", "audio", 20.0, None, 1)
        mus = p.agregar_fuente("m.mp3", "audio", 60.0, None, 1)
        for _ in range(r.randint(0, 3)):
            da_error(p.dividir, r.uniform(1, 19))
        p.colocar_audio(p.agregar_audio(mic, 0.0), 0.0)
        p.anclar_audio(p.agregar_audio(mus, 0.0, 0.0, 45.0), "fijo")
        for _ in range(r.randint(2, 8)):
            v1 = clips(p, "V1")
            if not v1:
                break
            c, fin = r.choice(v1), p.fin(v1[-1])
            t = r.choice([0.0, r.uniform(0, fin), fin])
            op, args = r.choice([("mover_grupo", (c["grupo"], t))] * 3 + [("insertar_fuente", (otro, t)), ("dividir", (t,)), ("borrar_grupo", (c["grupo"],)), ("repetir_grupo", (c["grupo"], 2)),
                                ("recortar_borde", (c["grupo"], r.choice(["inicio", "fin"]), r.uniform(c["inicio"], p.fin(c)))), ("dejar_en_negro", (c["grupo"],)), ("poner_encima", (otro, t))])
            antes = estado(p)
            musica = sorted((x["inicio"], x["desde"], x["hasta"]) for q in p.pistas for x in q["clips"] if x["fuente"] == mus)
            e = da_error(getattr(p, op), *args)
            if e is not None:
                if estado(p) != antes or "pista A" in e:
                    malos.append((s, op, e))
                continue
            hechas += 1
            if p.validar():
                malos.append((s, op, p.validar()[0]))
            if op not in ("borrar_grupo", "dividir") and musica != sorted((x["inicio"], x["desde"], x["hasta"]) for q in p.pistas for x in q["clips"] if x["fuente"] == mus):
                malos.append((s, op, "la música fija se movió"))
            mics = [x for q in p.pistas for x in q["clips"] if x["fuente"] == mic]
            for v in [x for x in clips(p, "V1") if x["fuente"] == cam]:
                x = v["inicio"] + 1.05
                while x < p.fin(v) - 1.05:
                    errores = [abs(p.a_fuente(m, x) - p.a_fuente(v, x)) for m in mics if m["inicio"] <= x < p.fin(m)]
                    revisados += 1
                    if errores and min(errores) > 0.02 and not p.huecos() and not p.grupos_de_arriba():
                        malos.append((s, op, "el micrófono se corrió %.2f s de su imagen" % min(errores)))
                        break
                    x += 0.5
    ok(not malos, "%d secuencias, %d cambios, %d instantes: el micrófono siempre con su imagen, la música fija siempre quieta, y ningún audio frena un cambio" % (semillas, hechas, revisados), str(malos[:3]))


def parte_api_y_exportar():
    import app
    import prueba_pistas_api as api_
    import prueba_pistas_exportar as X
    print("=== 7. por la API ===")
    rojo = X.crear("rojo.mp4", "red", 4, tono=700)
    azul = X.crear("azul.mp4", "blue", 6, tono=1500)
    # el micrófono: 400 Hz mientras se ve el rojo, 2500 Hz mientras se ve el azul
    mic = os.path.join(X.TMP, "mic.wav")
    X.ffmpeg("-f", "lavfi", "-i", "sine=f=400:d=4:r=48000", "-f", "lavfi", "-i", "sine=f=2500:d=6:r=48000", "-filter_complex", "[0][1]concat=n=2:v=0:a=1", mic)
    api = app.API()
    srv = app.crear_servidor(api)
    try:
        c = api_.Cliente(srv)
        c.llamar("abrir", rojo)
        f_azul = c.llamar("agregar_medio", azul)[1]["fuente"]
        c.llamar("editar_insertar_fuente", f_azul)
        r = c.llamar("agregar_audio", mic, 0.0)[1]
        cid = r["clip"]
        ok(api_.clips(r["proyecto"], "A2")[0]["ancla"] == "fijo", "la página recibe con cuál quedó")
        s, r = c.llamar("editar_anclar_audio", cid, "video")
        ok(s == 200 and "error" not in r and api_.clips(r["proyecto"], "A2")[0]["ancla"] == "video", "editar_anclar_audio", str(r.get("error")))
        malos = [a for a in ([], [cid], [cid, "x"], [cid, None], ["c999", "fijo"], [cid, ["fijo"]], [{}, "fijo"], [cid, "fijo", 1]) for s, r in [c.llamar("editar_anclar_audio", *a)] if s != 200 or "error" not in r]
        ok(not malos, "ocho pedidos mal armados: error claro", str(malos))
        print("=== 8. exportado ===")
        p = api.proyecto
        ga, gb = [x["grupo"] for x in clips(p, "V1")]
        p.silenciar("A1", True)
        p.mover_grupo(gb, 0.0)
        sale = X.exportar_a(p, "orden")["archivo"]
        m, cu = X.muestras(sale), X.leer(sale, [X.ESQUINA])

        def suena(a, b, f, otra):
            return X.goertzel(m, a, b, f) > 10 * X.goertzel(m, a, b, otra)
        ok(X.es(cu[60][0][0], X.AZUL) and X.es(cu[240][0][0], X.ROJO), "(primero el azul, después el rojo)", str((cu[60][0], cu[240][0])))
        ok(suena(0.3, 5.7, 2500, 400) and suena(6.3, 9.7, 400, 2500), "cada pedazo del micrófono sale con su imagen")
        p.dejar_en_negro_rango(2.0, 4.0)
        sale = X.exportar_a(p, "negro")["archivo"]
        m, cu = X.muestras(sale), X.leer(sale, [X.ESQUINA])
        ok(X.es(cu[90][0][0], X.NEGRO) and suena(2.2, 3.8, 2500, 400) and X.goertzel(m, 2.2, 3.8, 2500) > 0.7 * X.goertzel(m, 0.2, 1.8, 2500), "un tramo en negro: la imagen es negra y el sonido sigue, igual de fuerte")
        q = clips(p, "A2")[0]["id"]
        for x in [x for z in p.pistas if z["id"] != "A1" and z["tipo"] == "audio" for x in z["clips"]]:
            p.anclar_audio(x["id"], "fijo")
        p.mover_grupo(next(x["grupo"] for x in clips(p, "V1") if x["fuente"] != clips(p, "V1")[0]["fuente"]), 0.0)
        sale = X.exportar_a(p, "fijo")["archivo"]
        m = X.muestras(sale)
        ok(p.clip(q)[1]["inicio"] == 0.0 and suena(0.3, 5.7, 2500, 400), "fijo: cambia la imagen de abajo y el sonido sale donde estaba")
    finally:
        api.cerrar()


def main():
    parte_arranque()
    parte_lugar()
    parte_largo()
    parte_pisadas()
    parte_negro()
    parte_azar()
    parte_api_y_exportar()
    print()
    print("TODO BIEN" if not fallos else "FALLARON %d:\n  - " % len(fallos) + "\n  - ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
