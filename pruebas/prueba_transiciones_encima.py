# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las transiciones entre pistas: un video de encima (V2, V3) que entra o sale contra lo que se ve debajo.

Uso:  python -I -X utf8 pruebas/prueba_transiciones_encima.py

  1. el modelo: ponerlas, quitarlas, su tope y su largo sugerido, con qué se llevan (fundidos, cortar, repetir, acortar, bajar a la principal);
  2. el sonido que las acompaña;
  3. la versión del formato, y lo que validar() rechaza;
  4. exportado y comparado, cuadro por cuadro, con la MISMA transición hecha en la pista principal;
  5. lo que queda afuera de un fundido o de una transición, también en la pista principal, sale igual al video original;
  6. exportado: deslizarse, en un recuadro, con opacidad, con claves y con el fondo quitado; la vista previa no la corta por la mitad.
"""

import json
import os
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import av  # noqa: E402
from PIL import Image, ImageChops, ImageStat  # noqa: E402

from motor import efectos, exportar, previa  # noqa: E402
from motor.proyecto import CAPA, Proyecto, revisar_datos, version_de  # noqa: E402
import prueba_pistas as M  # noqa: E402
from prueba_pistas import clips, da_error  # noqa: E402

fallos = M.fallos
ok = M.ok
ENCIMA = efectos.TRANSICIONES_ENCIMA


def armar():
    """10 s en la principal (con sonido) y, encima, un video de 4 s (con sonido) desde el segundo 2."""
    p, fid, otro, mudo, musica = M.armar()
    r = p.poner_encima(otro, 2.0)
    return p, r["grupo"], otro, mudo


def parte_modelo():
    print("=== 1. el modelo ===")
    ok(len(ENCIMA) == 8 and not {"pixelar", "zoom"} & set(ENCIMA) and {k for k, v in efectos.catalogo_transiciones().items() if v["encima"]} == set(ENCIMA),
       "ocho de las diez sirven para un video de encima, y el catálogo dice cuáles")
    p, g, otro, mudo = armar()
    c = clips(p, "V2")[0]
    antes = p.duracion()
    p.poner_transicion(g, "disolver", 1.0)
    ok(c["transicion"] == {"tipo": "disolver", "duracion": 1.0} and "transicion_salida" not in c and p.duracion() == antes and not p.validar(), "al entrar")
    p.poner_transicion(g, "circulo", 0.5, "out")
    ok(c["transicion_salida"] == {"tipo": "circulo", "duracion": 0.5} and c["transicion"]["duracion"] == 1.0 and not p.validar(), "y al salir, las dos a la vez")
    p.poner_transicion(g, "granulado", 0.8)
    ok(c["transicion"] == {"tipo": "granulado", "duracion": 0.8}, "ponerla de nuevo la cambia")
    p.quitar_transicion(g)
    ok(c["transicion"] is None and "transicion_salida" in c, "quitar una no toca la otra")
    ok("transición de entrada" in da_error(p.quitar_transicion, g), "quitar la que no está: lo dice")
    p.quitar_transicion(g, "out")
    ok("transicion_salida" not in c and "transición de salida" in da_error(p.quitar_transicion, g, "out"), "y el campo de la salida existe solo cuando hay una")
    for tipo in ("pixelar", "zoom"):
        ok("pista principal" in da_error(p.poner_transicion, g, tipo, 0.5), "«%s» es solo de la principal" % tipo)
    ok("de entrada o de salida" in da_error(p.poner_transicion, g, "disolver", 0.5, "x") and "no existe" in da_error(p.poner_transicion, g, "nada", 0.5), "un lado o una transición que no existen")
    ok("entrada del clip que sigue" in da_error(p.poner_transicion, clips(p, "V1")[0]["grupo"], "disolver", 0.5, "out"), "en la principal no hay de salida: es la entrada del que sigue")

    # el tope y lo que se ofrece
    t = p.transiciones_de_arriba(c["id"])
    ok(t == {"in": {"max": 3.0, "ofrece": 1.0}, "out": {"max": 3.0, "ofrece": 1.0}}, "sobre un video que sigue se ofrece 1 segundo, y hasta 3", str(t))
    p.poner_transicion(g, "disolver", 2.5)
    e = da_error(p.poner_transicion, g, "disolver", 2.0, "out")
    ok(p.transiciones_de_arriba(c["id"])["out"]["max"] == 1.5 and "hasta 1,5 s" in e, "entre las dos no pueden pasar del largo del clip", e)
    p.poner_transicion(g, "disolver", 1.5, "out")
    ok(not p.validar(), "justas, sí")
    # acortarlo: primero cede la de salida
    p.recortar_borde(g, "fin", 5.0)
    ok(c["transicion"]["duracion"] == 2.5 and abs(c["transicion_salida"]["duracion"] - 0.5) < 1e-6 and not p.validar(), "un clip que se acorta las acorta: primero cede la salida", str(c["transicion_salida"]))
    p.recortar_borde(g, "fin", 4.0)
    ok(abs(c["transicion"]["duracion"] - 2.0) < 1e-6 and "transicion_salida" not in c and not p.validar(), "hasta que no queda lugar")
    p.deshacer(), p.deshacer()
    c = clips(p, "V2")[0]
    ok(c["transicion_salida"]["duracion"] == 1.5, "y deshacer las devuelve")
    p.velocidad(g, 2.0)
    ok(c["transicion"]["duracion"] + (c.get("transicion_salida") or {"duracion": 0})["duracion"] <= p.largo(c) + 1e-6 and not p.validar(), "también al doble de velocidad")

    # con un clip de abajo que termina mientras este entra (y otro que empieza mientras sale)
    p, fid, otro, mudo, _ = M.armar()
    p.dividir(3.0), p.dividir(5.0)
    p.dejar_en_negro(clips(p, "V1")[1]["grupo"])                # principal: 0 a 3, negro, 5 a 10
    g = p.poner_encima(otro, 2.4)["grupo"]                      # encima: 2,4 a 6,4
    c = clips(p, "V2")[0]
    t = p.transiciones_de_arriba(c["id"])
    ok(abs(t["in"]["ofrece"] - 0.6) < 1e-3 and abs(t["out"]["ofrece"] - 1.4) < 1e-3, "si el de abajo termina o empieza ahí, se ofrece lo que se pisan", str(t))

    # fundidos
    p, g, otro, mudo = armar()
    c = clips(p, "V2")[0]
    p.fade_grupo(g, "in", 0.7), p.fade_grupo(g, "out", 0.7)
    p.poner_transicion(g, "disolver", 1.0)
    ok(c["fade_in"] == 0 and c["fade_out"] == 0.7 and not p.validar(), "la transición reemplaza al fundido de la imagen de ese lado, y solo a ese")
    ok("ya hace de fundido" in da_error(p.fade, c["id"], "in", 0.5) and da_error(p.fade, c["id"], "out", 0.5) is None, "y ahí no se puede poner un fundido de la imagen; del otro lado sí")
    p.poner_transicion(g, "disolver", 1.0, "out")
    ok("ya hace de fundido" in da_error(p.fade, c["id"], "out", 0.5), "(también al salir)")
    p.fade_grupo(g, "in", 0.3)
    ok(c["fade_in"] == 0 and clips(p, "A2")[0]["fade_in"] == 0.3 and not p.validar(), "con el control de los fundidos se cambia el del sonido")
    p.poner_transicion(g, "disolver", 3.0)
    p.quitar_transicion(g, "out")
    p.fade(c["id"], "out", 2.0)
    ok(c["fade_out"] == 1.0 and not p.validar(), "un fundido del otro lado no pasa de lo que deja la transición", str(c["fade_out"]))
    e = da_error(p.poner_transicion, clips(p, "V2")[0]["grupo"], "disolver", 3.0)
    ok(e is None and p.transiciones_de_arriba(c["id"])["in"]["max"] == 3.0 and p.transiciones_de_arriba(c["id"])["out"]["max"] == 1.0, "y la transición, de lo que deja el fundido", str(e))

    # el que sigue pegado, arriba, entra con una transición: la salida de este es aparte
    p, g, otro, mudo = armar()
    p.dividir(4.0, g)
    a, b = clips(p, "V2")
    p.poner_transicion(b["grupo"], "disolver", 0.5)
    ok(da_error(p.fade, a["id"], "out", 0.5) is None and a["fade_out"] == 0.5 and not p.validar(), "la transición con que entra el que sigue no traba el fundido de salida de este")

    # cortar, repetir, al revés, cambiar de línea, bajar
    p, g, otro, mudo = armar()
    p.poner_transicion(g, "disolver", 0.5), p.poner_transicion(g, "circulo", 0.6, "out")
    p.dividir(4.0, g)
    a, b = clips(p, "V2")
    ok(a["transicion"]["tipo"] == "disolver" and "transicion_salida" not in a and b["transicion"] is None and b["transicion_salida"]["tipo"] == "circulo" and not p.validar(),
       "al cortar el clip, la de entrada queda en la primera mitad y la de salida en la segunda")
    p.deshacer()
    g = clips(p, "V2")[0]["grupo"]
    p.repetir_grupo(g, 3)
    v = clips(p, "V2")
    ok([bool(x["transicion"]) for x in v] == [True, False, False] and ["transicion_salida" in x for x in v] == [False, False, True] and not p.validar(), "al repetirlo: entra una vez y sale una vez")
    p.deshacer()
    p.reversa(g, True)
    c = clips(p, "V2")[0]
    ok(c["transicion"]["tipo"] == "disolver" and c["transicion_salida"]["tipo"] == "circulo" and not p.validar(), "al revés, siguen en su lugar")
    p.mover_clip(c["id"], 3.0, "V3")
    c = clips(p, "V3")[0]
    ok(c["transicion"] and c["transicion_salida"] and not p.validar(), "moverlo o cambiarlo de línea las lleva")
    r = p.bajar_a_la_principal(g, 0.0)
    c = next(x for x in clips(p, "V1") if x["grupo"] == g)
    ok(r["perdio_transicion"] and c["transicion"] is None and "transicion_salida" not in c and not p.validar(), "en la principal ya no van: se van, y se avisa")
    p, g, otro, mudo = armar()
    ok(p.bajar_a_la_principal(g, 0.0)["perdio_transicion"] is False, "(sin transiciones, no se avisa nada)")


def parte_sonido():
    print("=== 2. el sonido ===")
    p, fid, otro, mudo, _ = M.armar()
    p.dividir(3.0)
    p.borrar_grupo(clips(p, "V1")[1]["grupo"])                  # la principal: 0 a 3
    g = p.poner_encima(otro, 2.0)["grupo"]                      # encima: 2 a 6
    abajo, suyo = clips(p, "A1")[0], clips(p, "A2")[0]
    p.poner_transicion(g, "disolver", 1.0)
    ok(suyo["fade_in"] == 1.0 and abajo["fade_out"] == 1.0 and not p.validar(), "el de encima entra de a poco, y el de abajo, que termina ahí, se va de a poco")
    p.poner_transicion(g, "disolver", 0.6)
    ok(suyo["fade_in"] == 0.6 and abajo["fade_out"] == 0.6, "al cambiarle el largo, cambian los dos", "%s %s" % (suyo["fade_in"], abajo["fade_out"]))
    p.deshacer()
    abajo, suyo = clips(p, "A1")[0], clips(p, "A2")[0]
    p.quitar_transicion(g)
    ok(suyo["fade_in"] == 0 and abajo["fade_out"] == 0, "quitarla saca los fundidos que había puesto")
    p.fade_grupo(g, "in", 0.25)
    p.poner_transicion(g, "disolver", 1.0)
    ok(suyo["fade_in"] == 0.25, "un fundido puesto a mano no se toca")
    # sobre un video que sigue: el de abajo no baja
    p, g, otro, mudo = armar()
    p.poner_transicion(g, "disolver", 1.0), p.poner_transicion(g, "disolver", 0.5, "out")
    ok(clips(p, "A2")[0]["fade_in"] == 1.0 and clips(p, "A2")[0]["fade_out"] == 0.5 and clips(p, "A1")[0]["fade_out"] == 0 and clips(p, "A1")[0]["fade_in"] == 0, "sobre un video que sigue, el de abajo sigue sonando igual")
    # y al salir, el que empieza
    p, fid, otro, mudo, _ = M.armar()
    p.dividir(5.0)
    p.dejar_en_negro(clips(p, "V1")[0]["grupo"])                # negro hasta 5, y ahí empieza el de abajo
    g = p.poner_encima(otro, 2.0)["grupo"]
    p.poner_transicion(g, "disolver", 1.0, "out")
    ok(clips(p, "A2")[0]["fade_out"] == 1.0 and clips(p, "A1")[0]["fade_in"] == 1.0, "al salir, el de abajo que empieza ahí entra de a poco")
    # dos pedazos pegados: el de abajo no termina en el corte
    p, g, otro, mudo = armar()
    p.dividir(2.5, clips(p, "V1")[0]["grupo"])
    p.poner_transicion(g, "disolver", 1.0)
    p.dividir(5.5, clips(p, "V1")[1]["grupo"])
    p.poner_transicion(g, "disolver", 1.0, "out")
    ok(clips(p, "A1")[0]["fade_out"] == 0 and clips(p, "A1")[-1]["fade_in"] == 0, "un corte en el de abajo no es un final, ni un principio")
    # lo que está más arriba no cuenta: no es lo que se ve debajo
    p, fid, otro, mudo, _ = M.armar()
    g = p.poner_encima(otro, 3.0)["grupo"]                      # V2: 3 a 7
    h = p.poner_encima(otro, 1.0)["grupo"]                      # V3: 1 a 5
    c, arriba = clips(p, "V2")[0], clips(p, "V3")[0]
    p.poner_transicion(g, "disolver", 1.0)
    ok(p.transiciones_de_arriba(c["id"])["in"]["ofrece"] == 1.0 and p.transiciones_de_arriba(arriba["id"])["out"]["ofrece"] == 2.0
       and all(x["fade_out"] == 0 for q in p.pistas if q["tipo"] == "audio" for x in q["clips"] if x["grupo"] == h), "un video que está más arriba no cuenta como lo de abajo; al revés, sí")
    # sin sonido
    p, fid, otro, mudo, _ = M.armar()
    g = p.poner_encima(mudo, 2.0)["grupo"]
    p.poner_transicion(g, "circulo", 1.0)
    ok(clips(p, "V2")[0]["transicion"] and not p.validar(), "un video sin sonido, también")


def parte_formato():
    print("=== 3. la versión del formato y lo que no pasa ===")
    p, g, otro, mudo = armar()
    ok(version_de(p.pistas) == 4, "sin transiciones encima, el proyecto se abre en la 2.0")
    p.poner_transicion(g, "disolver", 1.0, "out")
    d = json.loads(json.dumps(p.a_dict()))
    ok(version_de(p.pistas) == 5 and d["version"] == 5, "con una, pide la 2.1")
    revisar_datos(d)
    q = Proyecto.cargar_dict(d)
    ok(clips(q, "V2") == clips(p, "V2") and not q.validar(), "guardar y volver a abrir la conserva")
    p.poner_transicion(g, "disolver", 1.0)
    casos = {
        "una que es solo de la principal": lambda q: clips(q, "V2")[0].__setitem__("transicion_salida", {"tipo": "zoom", "duracion": 0.5}),
        "una que no existe": lambda q: clips(q, "V2")[0].__setitem__("transicion", {"tipo": "x", "duracion": 0.5}),
        "sin duración": lambda q: clips(q, "V2")[0].__setitem__("transicion_salida", {"tipo": "disolver"}),
        "con algo de más": lambda q: clips(q, "V2")[0].__setitem__("transicion_salida", {"tipo": "disolver", "duracion": 0.5, "x": 1}),
        "de 9 segundos": lambda q: clips(q, "V2")[0].__setitem__("transicion_salida", {"tipo": "disolver", "duracion": 9.0}),
        "que no es un número": lambda q: clips(q, "V2")[0].__setitem__("transicion_salida", {"tipo": "disolver", "duracion": "1"}),
        "que no es una transición": lambda q: clips(q, "V2")[0].__setitem__("transicion_salida", "disolver"),
        "más largas que el clip entre las dos": lambda q: (clips(q, "V2")[0].__setitem__("transicion", {"tipo": "disolver", "duracion": 2.5}), clips(q, "V2")[0].__setitem__("transicion_salida", {"tipo": "disolver", "duracion": 2.5})),
        "una de salida en la principal": lambda q: clips(q, "V1")[0].__setitem__("transicion_salida", {"tipo": "disolver", "duracion": 0.5}),
        "una de salida en un sonido": lambda q: clips(q, "A2")[0].__setitem__("transicion_salida", {"tipo": "disolver", "duracion": 0.5}),
    }
    for que, romper in casos.items():
        q = Proyecto.cargar_dict(json.loads(json.dumps(p.a_dict())))
        romper(q)
        ok(bool(q.validar()), "no pasa: %s" % que, str(q.validar()[:1]))


# ---------- lo que sale ----------
def cuadros(ruta):
    """Cada cuadro como está guardado: (el brillo, los dos planos de color), sin pasarlo a otro formato."""
    c = av.open(ruta)
    out = [[Image.frombytes("L", (p.width, p.height), bytes(p), "raw", "L", p.line_size) for p in f.planes] for f in c.decode(c.streams.video[0])]
    c.close()
    return out


def difieren(a, b):
    """Entre dos cuadros: (diferencia media del brillo, la del punto que más difiere, la media del color, la del punto que más difiere)."""
    d = [ImageChops.difference(x, y) for x, y in zip(a, b)]
    return ImageStat.Stat(d[0]).mean[0], d[0].getextrema()[1], max(ImageStat.Stat(x).mean[0] for x in d[1:]), max(x.getextrema()[1] for x in d[1:])


def distintos(a, b):
    """Cuántos cuadros de `a` no son EXACTOS a los de `b`, y el punto que más difiere (brillo o color)."""
    d = [difieren(x, y) for x, y in zip(a, b)]
    return sum(1 for x in d if x[1] or x[3]), max(max(x[1], x[3]) for x in d)


def parte_igual_que_abajo(X, uno, dos):
    """La misma película de dos maneras: A y después B en la principal con una transición de un segundo centrada en el segundo 3; y A abajo
    con B encima, que entra en 2,5 con esa misma transición (o B abajo y A encima, que sale en 3,5). Tienen que verse igual.
    Se exportan sin pérdida: así se compara lo que arma Moviola y no lo que le hace la compresión, que con el grano cambia de una versión
    de FFmpeg a otra (el mismo granulado, idéntico antes de comprimir, daba 3,2 con la 6.1 y 4,6 con la 9.0)."""
    print("=== 4. la misma transición, en la principal y entre pistas ===")
    sacar = {}
    for tipo in ENCIMA:
        p, fa, _ = X.proyecto(uno)
        fb = X.sumar(p, dos)
        p.dividir(3.0)
        p.borrar_grupo(clips(p, "V1")[1]["grupo"])
        p.insertar_fuente(fb, 3.0)
        g = clips(p, "V1")[1]["grupo"]
        p.recortar_borde(g, "inicio", 4.0)                      # de B, desde su segundo 1: así le sobra imagen antes del corte
        p.poner_transicion(g, tipo, 1.0)
        principal = cuadros(X.exportar_a(p, "abajo-" + tipo)["archivo"])
        for lado in ("in", "out"):
            q, fa, _ = X.proyecto(uno)
            fb = X.sumar(q, dos)
            if lado == "in":
                q.dividir(3.5)
                q.borrar_grupo(clips(q, "V1")[1]["grupo"])
                g = q.poner_encima(fb, 2.0)["grupo"]
                q.recortar_borde(g, "inicio", 2.5)              # B desde su segundo 0,5, en 2,5
            else:
                q.dividir(3.5)
                q.pasar_arriba(clips(q, "V1")[0]["grupo"], 0.0)
                q.borrar_grupo(clips(q, "V1")[0]["grupo"]) if clips(q, "V1") else None
                q.insertar_fuente(fb, 2.0)
                q.recortar_borde(clips(q, "V1")[0]["grupo"], "inicio", 2.5)
                g = clips(q, "V2")[0]["grupo"]
            q.poner_transicion(g, tipo, 1.0, lado)
            if q.validar():
                ok(False, "(el proyecto para comparar está bien)", str(q.validar()))
            entre = cuadros(X.exportar_a(q, "entre-%s-%s" % (tipo, lado))["archivo"])
            sacar[tipo, lado] = (principal, entre)
    for lado, que in (("in", "al entrar"), ("out", "al salir")):
        for tipo in ENCIMA:
            a, b = sacar[tipo, lado]
            n = min(len(a), len(b))
            d = [difieren(x, y) for x, y in zip(a[:n], b[:n])]
            fuera, durante = d[:75] + d[105:], d[75:105]
            peor, punto = max(x[0] for x in durante), max(x[1] for x in durante)
            dice = "brillo: peor cuadro %.1f, peor punto %d, fuera %d; color: %.1f, fuera %d" % (peor, punto, max(x[1] for x in fuera), max(x[2] for x in durante), max(x[3] for x in fuera))
            # Fuera de la transición es exacto, el brillo y el color: ni un punto distinto. Durante, el color se mira con margen: se guarda a la
            # mitad del tamaño, y en el borde del grano o de la cortina un mismo punto de color es de los dos videos
            igual = max(x[1] for x in fuera) == 0 and max(x[3] for x in fuera) == 0
            if tipo.startswith("deslizar"):
                # la de encima se desliza por arriba, sin empujar a la otra: la mitad que ya entró es la misma
                ok(igual and peor > 5, "«%s» %s: igual antes y después; durante, la de abajo se queda quieta" % (tipo, que), dice)
                continue
            tope = {"granulado": 0, "cortina_izquierda": 0, "fundido_negro": 26, "fundido_blanco": 26}.get(tipo, 3)
            ok(igual and punto <= tope and max(x[2] for x in durante) < 8, "«%s» %s: %s" % (tipo, que, "igual que en la principal" if tope < 26 else "muy cerca de la principal"), dice)


def parte_lugares(X, F):
    print("=== 6. deslizarse, un recuadro, la opacidad, las claves y el fondo quitado ===")
    from prueba_pistas_exportar import AZUL, ROJO, es, leer
    p, fid, _ = X.proyecto(F["rojo"])
    azul = X.sumar(p, F["azul25"])
    r = p.poner_encima(azul, 2.0)
    g, cid = r["grupo"], r["clip"]
    p.recortar_borde(g, "fin", 4.0)                             # encima, azul: 2 a 4
    izq, der = (20, 330), (620, 330)

    def mirar(nombre, puntos, **kw):
        return [x[0] for x in leer(X.exportar_a(p, nombre, **kw)["archivo"], puntos)]
    p.poner_transicion(g, "deslizar_izquierda", 1.0), p.poner_transicion(g, "deslizar_derecha", 1.0, "out")
    gr = X.plan_de(p).grafo()
    ok("yuva420p" not in gr and gr.count("overlay=") == 1 and "xfade" not in gr, "(a pantalla completa, deslizarse es mover el video: ni transparencia hace falta)")
    m = mirar("desliza", [izq, der])
    ok(es(m[59][1], ROJO) and es(m[75][1], AZUL) and es(m[75][0], ROJO) and es(m[88][0], ROJO) and es(m[91][0], AZUL), "entra desde la derecha, y llega justo", str([m[i] for i in (59, 75, 88, 91)]))
    ok(es(m[89 + 1][1], AZUL) and es(m[105][0], ROJO) and es(m[105][1], AZUL) and es(m[120][0], ROJO) and es(m[120][1], ROJO), "y sale hacia la derecha", str([m[i] for i in (105, 120)]))
    # en un recuadro
    p.capa_cambiar(cid, {"modo": "recuadro", "posicion": "centro", "tamano": 50})
    x0, y0, w, h = X.caja_esperada(50, posicion="centro")
    puntos = [(x0 + 8, y0 + 8), (x0 + w - 8, y0 + 8), (x0 + w + 12, y0 + 8), (x0 - 12, y0 + 8)]
    m = mirar("desliza-recuadro", puntos)
    ok(es(m[75][1], AZUL) and es(m[75][0], ROJO) and all(es(x[2], ROJO) and es(x[3], ROJO) for x in m), "en un recuadro se desliza adentro de su recuadro, sin salirse", str(m[75]))
    ok(es(m[90][0], AZUL) and es(m[105][0], ROJO) and es(m[105][1], AZUL) and es(m[121][1], ROJO), "también al salir", str(m[105]))
    p.poner_transicion(g, "circulo", 1.0), p.poner_transicion(g, "cortina_izquierda", 1.0, "out")
    centro = (320, y0 + 20)
    m = mirar("circulo-recuadro", [centro] + puntos)
    ok(es(m[80][0], AZUL) and es(m[66][1], ROJO) and es(m[90][1], AZUL) and all(es(x[3], ROJO) and es(x[4], ROJO) for x in m), "el círculo se abre adentro del recuadro", str([m[i] for i in (66, 80, 90)]))
    ok(es(m[105][1], AZUL) and es(m[105][2], ROJO) and es(m[120][1], ROJO), "y la cortina lo tapa al salir", str(m[105]))
    # opacidad fija, y con claves
    for nombre, poner in (("fija", lambda: p.capa_cambiar(cid, {"opacidad": 0.5})), ("con claves", lambda: (p.capa_cambiar(cid, {"opacidad": 1.0}), p.clave_poner(cid, CAPA, "opacidad", 2.0, 0.5), p.clave_poner(cid, CAPA, "opacidad", 4.0, 0.5)))):
        poner()
        for tipo in ("cortina_izquierda", "disolver", "deslizar_izquierda"):
            p.poner_transicion(g, tipo, 1.0)
            m = mirar("opacidad", puntos)
            lleno, vacio, medio = m[90][1], m[59][1], m[75]
            ok(es(lleno, (128, 0, 128), 25) and es(vacio, ROJO) and es(medio[2], ROJO) and (es(medio[1], (128, 0, 128), 25) and es(medio[0], ROJO) if tipo != "disolver" else es(medio[1], (191, 0, 64), 25)),
               "«%s» con la opacidad al 50 %%, %s: se multiplican" % (tipo, nombre), "%s %s" % (medio, lleno))
    p.claves_borrar(cid, CAPA)
    # el tamaño con claves
    p.clave_poner(cid, CAPA, "tamano", 2.0, 20), p.clave_poner(cid, CAPA, "tamano", 4.0, 60)
    for tipo in ("circulo", "deslizar_izquierda", "disolver", "fundido_negro"):
        p.poner_transicion(g, tipo, 1.0), p.poner_transicion(g, tipo, 0.5, "out")
        # en el cuadro 95 ya entró y todavía no sale: mide el 43 % del ancho, de 182 a 458
        m = mirar("tamano", [(320, 100), (60, 60), (150, 180), (200, 180)])
        ok(len(m) == 300 and es(m[100][0], AZUL) and all(es(x[1], ROJO) for x in m) and es(m[121][0], ROJO) and es(m[95][2], ROJO) and es(m[95][3], AZUL),
           "«%s» con el tamaño animado" % tipo, str(m[95]))
    p.claves_borrar(cid, CAPA)
    # el fondo quitado: lo transparente sigue transparente
    p.capa_cambiar(cid, {"modo": "completa", "opacidad": 1.0})
    e = p.agregar_efecto(cid, "quitar_fondo", {"color": "azul", "fondo": "transparente"})
    for tipo in ("cortina_izquierda", "disolver", "fundido_negro", "fundido_blanco", "deslizar_izquierda"):
        p.poner_transicion(g, tipo, 1.0), p.poner_transicion(g, tipo, 0.5, "out")
        m = mirar("fondo", [izq, der])
        ok(all(es(c, ROJO) for x in m for c in x), "«%s» con el fondo quitado: donde era transparente se sigue viendo lo de abajo" % tipo, str(next((i for i, x in enumerate(m) if not all(es(c, ROJO) for c in x)), "")))
    p.quitar_efecto(cid, e if isinstance(e, str) else e["id"])
    # dos pegados: el que sigue no hereda nada, y un clip cortado al medio con sus dos transiciones sale igual que entero
    p.poner_transicion(g, "disolver", 0.5), p.poner_transicion(g, "disolver", 0.5, "out")
    entero = mirar("entero", [der])
    p.dividir(3.0, g)
    ok(X.plan_de(p).grafo().count("overlay=") == 1 and mirar("cortado", [der]) == entero, "cortado al medio, sale igual que entero")
    # la primera mitad sale con una transición y la segunda sigue pegada: no se juntan
    p.poner_transicion(clips(p, "V2")[0]["grupo"], "disolver", 0.5, "out")
    m = mirar("cortado-sale", [der])
    ok(es(m[89][0], (240, 0, 16), 30) and es(m[90][0], AZUL), "si la primera mitad sale con una transición, se va, y la segunda empieza entera", str([m[i][0] for i in (74, 82, 89, 90)]))
    p.quitar_transicion(clips(p, "V2")[0]["grupo"], "out")
    # y al revés: la primera termina entera y la segunda entra con una
    for tipo, medio in (("disolver", [(127, 0, 127)] * 2), ("deslizar_izquierda", [ROJO, AZUL])):
        p.poner_transicion(clips(p, "V2")[1]["grupo"], tipo, 0.4)
        m = mirar("cortado-entra", [izq, der])
        ok(es(m[89][0], AZUL) and es(m[89][1], AZUL) and es(m[90][0], ROJO) and all(es(a, b, 25) for a, b in zip(m[96], medio)) and es(m[102][0], AZUL),
           "si la segunda entra con «%s», la primera termina entera" % tipo, str([m[i] for i in (89, 90, 96, 102)]))
    p.quitar_transicion(clips(p, "V2")[1]["grupo"])
    # al abrir un solo cuadro de la mitad
    ventana = previa._ventana(p, 2.2, 2.3)
    ok(ventana[0] <= 2.0 and ventana[1] >= 2.5 and previa._ventana(p, 3.6, 3.7)[1] >= 4.0 and previa._ventana(p, 2.8, 2.9) == (2.8, 2.9), "la vista previa no corta una transición por la mitad", str(ventana))
    # a otra cantidad de cuadros por segundo, y varios clips
    p.deshacer()
    m = mirar("fps25", [der], fps="25")
    ok(len(m) == 250 and es(m[49][0], ROJO) and es(m[63][0], AZUL) and es(m[87][0], AZUL) and es(m[100][0], ROJO), "a 25 cuadros por segundo, en su lugar")


def parte_color(X, uno, dos):
    """Un fundido o una transición no puede tocar los cuadros que no son suyos: tienen que salir como en el video original, también el color.
    Hasta la 2.0, el fundido a blanco pasaba el clip entero a RGB, y las transiciones de la pista principal ablandaban el color de los dos."""
    print("=== 5. lo que queda afuera de un fundido o de una transición sale exacto ===")
    a, b = cuadros(uno), cuadros(dos)
    for tipo in efectos.TRANSICIONES:
        p, fa, _ = X.proyecto(uno)
        fb = X.sumar(p, dos)
        p.dividir(3.0)
        p.borrar_grupo(clips(p, "V1")[1]["grupo"])
        p.insertar_fuente(fb, 3.0)
        g = clips(p, "V1")[1]["grupo"]
        p.recortar_borde(g, "inicio", 4.0)
        p.poner_transicion(g, tipo, 1.0)
        m = cuadros(X.exportar_a(p, "color-" + tipo)["archivo"])
        antes, despues = distintos(m[:75], a[:75]), distintos(m[105:], b[45:])
        ok(antes == (0, 0) and despues == (0, 0), "«%s» en la pista principal: los dos videos, exactos" % tipo, "%s %s" % (antes, despues))
    # la misma principal, en el otro camino: con un video encima
    p.poner_encima(fa, 6.0)
    m = cuadros(X.exportar_a(p, "color-capas")["archivo"])
    antes, despues = distintos(m[:75], a[:75]), distintos(m[105:180], b[45:120])
    ok(antes == (0, 0) and despues == (0, 0), "y con un video puesto encima más adelante, también", "%s %s" % (antes, despues))
    for color in ("negro", "blanco"):
        p, fa, _ = X.proyecto(uno)
        g = clips(p, "V1")[0]["grupo"]
        p.fade_grupo(g, "in", 1.0, color=color), p.fade_grupo(g, "out", 1.0, color=color)
        m = cuadros(X.exportar_a(p, "funde-" + color)["archivo"])
        lleno = m[0][0].getextrema()
        medio = [ImageStat.Stat(x[0]).mean[0] for x in (m[15], a[15])]
        ok(distintos(m[30:150], a[30:150]) == (0, 0) and (lleno[1] <= 16 if color == "negro" else lleno[0] >= 235) and (medio[0] < medio[1] - 20 if color == "negro" else medio[0] > medio[1] + 20),
           "un fundido a %s: arranca %s y el resto del clip sale exacto" % (color, color), "%s %s, a la mitad %.0f contra %.0f" % (distintos(m[30:150], a[30:150]), lleno, medio[0], medio[1]))
    # en un recuadro, deslizándose: contra el mismo recuadro sin transición
    salen = []
    for tipo in (None, "deslizar_izquierda"):
        p, fa, _ = X.proyecto(uno)
        r = p.poner_encima(X.sumar(p, dos), 0.0)
        p.capa_cambiar(r["clip"], {"modo": "recuadro", "tamano": 50})
        if tipo:
            p.poner_transicion(r["grupo"], tipo, 1.0), p.poner_transicion(r["grupo"], tipo, 1.0, "out")
        salen.append(cuadros(X.exportar_a(p, "color-recuadro")["archivo"]))
    d = distintos(salen[0][31:150], salen[1][31:150])
    ok(d == (0, 0), "en un recuadro, entre las dos transiciones, exacto al mismo recuadro sin ellas", str(d))


def main():
    parte_modelo()
    parte_sonido()
    parte_formato()
    import prueba_pistas_exportar as X
    X.fallos = fallos
    try:
        def movido(nombre, fuente):
            ruta = os.path.join(X.TMP, nombre)
            X.ffmpeg("-f", "lavfi", "-i", fuente + ",format=yuv420p", "-f", "lavfi", "-i", "sine=f=500:d=6:r=48000", "-c:v", "libx264", "-crf", "12", "-c:a", "aac", "-shortest", ruta)
            return ruta
        perfil = exportar.PERFILES["mp4_h264"]
        como = perfil["video"]
        perfil["video"] = lambda q: ["-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "-pix_fmt", "yuv420p"]
        try:
            parte_igual_que_abajo(X, movido("uno.mp4", "testsrc2=s=320x180:r=30:d=6"), movido("dos.mp4", "mandelbrot=s=320x180:r=30:start_scale=0.5,trim=duration=6,setpts=PTS-STARTPTS"))
            parte_color(X, os.path.join(X.TMP, "uno.mp4"), os.path.join(X.TMP, "dos.mp4"))
        finally:
            perfil["video"] = como
        parte_lugares(X, {"rojo": X.crear("rojo.mp4", "red", 10), "azul25": X.crear("azul25.mp4", "blue", 6, fps="25")})
    finally:
        shutil.rmtree(X.TMP, ignore_errors=True)
    print()
    if fallos:
        print("FALLARON %d: %s" % (len(fallos), ", ".join(fallos)))
        return 1
    print("TODO BIEN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
