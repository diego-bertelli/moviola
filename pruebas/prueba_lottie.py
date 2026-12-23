# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El validador de animaciones Lottie (motor/lottie.py) contra archivos buenos, rotos y armados a propósito. Sin ventana.

1. Lo bueno pasa, y lo que sale es un JSON con lo mismo.
2. Nada de afuera: imágenes, letras y datos que serían un pedido a internet o al disco.
3. Lo que colgaría la página o acabaría con la memoria: ciclos, composiciones que se multiplican, repetidores, textos.
4. Lo roto: siempre ErrorLottie con una frase para la persona, nunca otra excepción, y rápido.
5. Mutaciones al azar de una animación completa: pasa o se rechaza, pero no se cae ni se cuelga.
6. La biblioteca que las dibuja en la página (lottie-web, en web/terceros/): es la versión autorizada, sin cambios, con su licencia.

Uso:  python -I pruebas/prueba_lottie.py
"""

import base64
import copy
import io
import json
import os
import random
import shutil
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)

from motor import lottie  # noqa: E402
from motor.lottie import ErrorLottie  # noqa: E402

fallos = []
SHA_LOTTIE_WEB = "0930bfecb5b5dad59dd9049a139fa957e57f70e0805fc94a311204e524e45e28"      # lottie-web 5.13.0, build/player/lottie_light_canvas.min.js
LENTO = 5.0                    # segundos: ningún archivo, por malo que sea, puede tardar más que esto en revisarse


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


# ------------------------------------------------------------------ piezas de una animación

def num(v):
    return {"a": 0, "k": v}


def quieta():
    return {"o": num(100), "r": num(0), "p": num([50, 50, 0]), "a": num([0, 0, 0]), "s": num([100, 100, 100])}


def trazo(n=4):
    return num({"c": True, "v": [[i, i] for i in range(n)], "i": [[0, 0]] * n, "o": [[0, 0]] * n})


def formas(*extra):
    return [{"ty": "gr", "it": [{"ty": "sh", "ks": trazo()}, *extra, {"ty": "fl", "c": num([1, 0, 0, 1]), "o": num(100)},
                                {"ty": "tr", "p": num([0, 0]), "a": num([0, 0]), "s": num([100, 100]), "r": num(0), "o": num(100)}]}]


def capa(**k):
    c = {"ty": 4, "ks": quieta(), "ip": 0, "op": 60, "st": 0, "shapes": formas()}
    c.update(k)
    return {a: b for a, b in c.items() if b is not Ellipsis}


def comp(ref, **k):
    return capa(ty=0, refId=ref, w=200, h=200, shapes=..., **k)


def anim(capas, assets=None, **k):
    d = {"v": "5.9.0", "fr": 30, "ip": 0, "op": 60, "w": 200, "h": 100, "layers": capas, "assets": assets or []}
    d.update(k)
    return d


def repetidor(c):
    return {"ty": "rp", "c": c, "o": num(0), "m": 1, "tr": quieta()}


def imagen(formato="PNG", tam=(8, 6)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", tam, (200, 30, 30)).save(b, formato)
    return base64.b64encode(b.getvalue()).decode("ascii")


def foto(p, **k):
    a = {"id": "i", "w": 8, "h": 6, "e": 1, "u": "", "p": p}
    a.update(k)
    return anim([capa(ty=2, refId="i", shapes=...)], [a])


def texto(t="HOLA", caja=None, con_letras=True, tamano=20, **k):
    doc = {"s": tamano, "f": "Arial", "t": t, "j": 0, "tr": 0, "lh": 24, "ls": 0, "fc": [0, 0, 0]}
    if caja is not None:
        doc["sz"], doc["ps"] = caja, [0, 0]
    d = anim([capa(ty=5, shapes=..., t={"d": {"k": [{"s": doc, "t": 0}]}, "p": {}, "m": {"g": 1, "a": num([0, 0])}, "a": []})],
             fonts={"list": [{"origin": 0, "fPath": "", "fFamily": "Arial", "fStyle": "Regular", "fName": "Arial", "ascent": 70}]})
    if con_letras:
        d["chars"] = [{"ch": c, "size": 20, "style": "Regular", "w": 70, "fFamily": "Arial", "data": {"shapes": formas()}} for c in "HOLA"]
    d["fonts"]["list"][0].update(k)
    return d


def completa():
    """Una animación con un poco de todo, y todo en regla."""
    d = texto("HOLA", [200, 100])
    d["layers"] = [capa(ind=1, parent=3), comp("dos", ind=2, sr=1, tm=num(0.5)), capa(ty=3, ind=3, shapes=...),
                   capa(ind=4, shapes=formas(repetidor(num(6)), {"ty": "zz", "s": num(5), "r": num(4), "pt": num(1)})),
                   capa(ty=2, refId="i", ind=5, shapes=...), capa(ty=1, sw=20, sh=20, sc="#ff0000", ind=6, shapes=..., td=1), capa(ind=7, tt=1),
                   capa(ind=8, hasMask=True, masksProperties=[{"mode": "a", "pt": trazo(5), "o": num(100), "x": num(0)}]),
                   capa(ind=9, shapes=formas({"ty": "gf", "o": num(100), "t": 1, "s": num([0, 0]), "e": num([9, 9]),
                                              "g": {"p": 2, "k": num([0, 1, 0, 0, 1, 0, 1, 0])}}))] + d["layers"]
    d["assets"] = [{"id": "dos", "layers": [capa(ind=1), comp("tres")]}, {"id": "tres", "layers": [capa()]},
                   {"id": "i", "w": 8, "h": 6, "e": 1, "u": "", "p": "data:image/png;base64," + imagen()}]
    return d


# ------------------------------------------------------------------ probar

def probar(d):
    """(info, None) si pasa, (None, error) si se rechaza. Cualquier otra excepción sale para arriba: es una falla."""
    t0 = time.time()
    try:
        return lottie.revisar(copy.deepcopy(d)), None
    except ErrorLottie as e:
        return None, e
    finally:
        if time.time() - t0 > LENTO:
            ok(False, "la revisión tardó %.1f s" % (time.time() - t0))


def rechaza(d, etiqueta, pista="", frase=""):
    try:
        info, e = probar(d)
    except Exception as x:                                 # noqa: BLE001
        ok(False, etiqueta, "se cayó: %r" % x)
        return
    ok(e is not None and pista in e.detalle and frase in str(e), etiqueta, "PASÓ" if e is None else "%s [%s]" % (str(e)[:60], e.detalle[:50]))


def parte_buenas(carpeta):
    print("=== 1. lo bueno pasa ===")
    ruta = os.path.join(carpeta, "Mi animación.json")
    with open(ruta, "w", encoding="utf-8-sig") as f:       # con BOM: algunos programas lo agregan
        json.dump(completa(), f, ensure_ascii=False)
    a = lottie.cargar(ruta)
    ok((a["ancho"], a["alto"], a["fps"], a["cuadros"], a["duracion"], a["nombre"]) == (200, 100, 30.0, 60, 2.0, "Mi animación"), "medidas, cuadros y nombre",
       str({k: v for k, v in a.items() if k != "texto"}))
    sale = json.loads(a["texto"])
    ok(len(sale["layers"]) == 10 and [x["id"] for x in sale["assets"]] == ["dos", "tres", "i"], "la animación completa sale entera")
    ok(a["avisos"] == [] and a["texto"].isascii(), "sin avisos, y el texto que va a la página es solo ASCII")
    otra = os.path.join(carpeta, "otra.json")
    with open(otra, "w", encoding="ascii") as f:
        f.write(a["texto"])
    ok(json.loads(lottie.cargar(otra)["texto"]) == sale, "revisar lo ya revisado no lo cambia")
    for fmt, mime in (("PNG", "png"), ("JPEG", "jpeg"), ("WEBP", "webp"), ("GIF", "gif")):
        d = foto("data:image/%s;base64,%s" % (mime, imagen(fmt)))
        ok(probar(d)[1] is None, "imagen incrustada %s" % fmt)
    d = foto("data:image/png;base64," + imagen("JPEG"))
    lottie.revisar(d)
    ok(d["assets"][0]["p"].startswith("data:image/jpeg;"), "una JPEG que dice ser PNG sale con su tipo de verdad")
    d = foto("data:image/png;base64," + imagen(), e=0)
    lottie.revisar(d)
    ok(d["assets"][0]["e"] == 1, "una imagen incrustada sin la marca «e» queda marcada (sin ella lottie-web arma una dirección)")
    ok(probar(anim([capa(ind=1, parent=2), capa(ind="2")]))[1] is None, "números de capa escritos como texto")
    ok(probar(anim([capa(parent=None, ind=None)]))[1] is None, "«parent»: null no es una capa madre")
    ok(probar(texto("HOLA", [15, 100]))[1] is None, "un texto en una caja donde la letra entra justo (14 de 15)")
    ok(probar(texto("", con_letras=False))[1] is None, "un texto vacío sin letras incluidas")
    ok(probar(anim([capa(ks=None)]))[1] is None, "una capa sin transformación")
    ok(probar(anim([comp("a"), comp("a"), comp("a")], [{"id": "a", "layers": [capa()]}]))[0]["capas"] == 6, "una composición usada tres veces se cuenta tres veces")
    d = anim([capa(ty=6, refId="s", shapes=..., ind=1), capa(ind=2, tt=1)], [{"id": "s", "u": "http://x/", "p": "a.mp3", "e": 0}])
    info = lottie.revisar(d)
    ok(d["layers"][0]["ty"] == 3 and d["assets"] == [] and len(info["avisos"]) == 1, "con sonido: se usa sin él y se avisa", str(info["avisos"]))
    ok(len(probar(anim([capa(ef=[{"ty": 25, "ef": []}])]))[0]["avisos"]) == 1, "con efectos que no se dibujan: se avisa")
    d = anim([capa(ks=dict(quieta(), r={"a": 1, "k": [{"t": 0, "s": 0, "i": None, "o": None, "h": 0}, {"t": 9, "s": 90}]}, o={"a": 1, "k": [{"t": 3, "s": [50]}]}))])
    info = probar(d)[0] and lottie.revisar(d)
    k, uno = d["layers"][0]["ks"]["r"]["k"], d["layers"][0]["ks"]["o"]["k"]
    ok(info and k[0]["s"] == [0] and k[0]["i"]["x"] == 0.833 and k[1]["s"] == [90], "claves con el número suelto y sin manijas: se completan")
    ok(len(uno) == 2 and uno[1]["s"] == [50], "una propiedad con una sola clave recibe la que le falta")
    d = texto()
    d["layers"][0]["t"]["p"] = {"m": 0, "f": num(-1e9)}
    info = lottie.revisar(d)
    ok(d["layers"][0]["t"]["p"] == {} and info["avisos"], "un texto sobre un trazo se escribe derecho, y se avisa")
    d = anim([capa(__fnct=None)])
    lottie.revisar(d)
    ok("__fnct" not in d["layers"][0], "la memoria de otro lottie-web se saca")
    # lo que lottie-web da por escrito y otros programas omiten: se completa (sin eso no arma la animación)
    dibujos = [{"ty": "gr", "it": [{"ty": "sh", "ks": trazo()}, {"ty": "fl", "c": num([1, 0, 0, 1])}, {"ty": "st", "c": num([0, 0, 0, 1]), "w": num(2), "o": None},
                                   {"ty": "tr", "p": num([0, 0]), "a": num([0, 0]), "s": num([100, 100]), "r": num(0)}]}]
    d = anim([capa(shapes=dibujos)])
    lottie.revisar(d)
    it = d["layers"][0]["shapes"][0]["it"]
    ok(it[1]["o"] == num(100) and it[2]["o"] == num(100) and it[3]["o"] == num(100),
       "a un relleno, un borde o un grupo sin opacidad (como en los stickers de Telegram) se les pone 100")
    giro = dict(quieta(), rx=num(30))
    del giro["r"]
    d = anim([capa(ks=giro)])
    lottie.revisar(d)
    ks = d["layers"][0]["ks"]
    ok(ks["ry"] == num(0) and ks["rz"] == num(0) and ks["or"] == num([0, 0, 0]) and ks["rx"] == num(30), "a una capa con un solo giro (rx) se le completan los otros dos y la orientación")
    d = anim([capa(ks=dict(quieta(), sk=num(10), p={"s": True, "x": num(5)}))])
    lottie.revisar(d)
    ks = d["layers"][0]["ks"]
    ok(ks["sa"] == num(0) and ks["p"]["y"] == num(0) and ks["p"]["x"] == num(5), "y el eje de una inclinación y la parte que falte de una posición partida")
    entera = anim([capa()])
    antes = json.dumps(entera, sort_keys=True)
    lottie.revisar(entera)
    ok(json.dumps(entera, sort_keys=True) == antes, "a una que ya trae todo no se le agrega nada")


def parte_afuera():
    print("=== 2. nada de afuera ===")
    f = "no vienen adentro"
    rechaza(foto("foto.png", e=0, u="images/"), "imagen con nombre de archivo", "imagen", f)
    rechaza(foto("https://ejemplo.invalid/robo.png", e=0), "imagen con dirección de internet", "imagen", f)
    rechaza(foto("https://ejemplo.invalid/robo.png", e=1), "imagen de internet que dice estar incrustada", "imagen", f)
    rechaza(foto("//ejemplo.invalid/robo.png"), "dirección sin protocolo", "imagen", f)
    rechaza(foto("file:///etc/passwd"), "dirección file:", "imagen", f)
    rechaza(foto("data:image/png;base64," + imagen(), u="https://ejemplo.invalid/"), "incrustada pero con «u»", "imagen", f)
    rechaza(foto("data:image/svg+xml;base64," + base64.b64encode(b"<svg/>").decode()), "un SVG incrustado", "imagen", f)
    rechaza(foto("data:text/html;base64,AAAA"), "HTML incrustado", "imagen", f)
    rechaza(foto(None), "imagen sin contenido", "imagen", f)
    rechaza(foto("data:image/png;base64," + imagen(), t=3), "datos externos como imagen", "tipo", f)
    rechaza(anim([capa(ty=15, refId="d", shapes=...)], [{"id": "d", "t": 3, "u": "x/", "p": "d.json"}]), "capa de datos externos", "datos", f)
    rechaza(texto(fPath="https://ejemplo.invalid/letra.woff", origin=3), "letra de internet", "letras", f)
    d = anim([capa()], [{"id": "x", "u": "https://ejemplo.invalid/", "p": "x.png", "e": 0}, {"id": "y", "t": 3, "p": "y.json"},
                        {"id": "z", "layers": [capa(ty=15)]}])
    info = lottie.revisar(d)
    ok(info and d["assets"] == [], "lo de afuera que nadie usa no se rechaza: no llega a la página")
    d = texto(fFamily="Arial'); } body { background: url(//ejemplo.invalid) } x {")
    lottie.revisar(d)
    fam = d["fonts"]["list"][0]["fFamily"]
    ok(not set("'\"(){};:/\\") & set(fam), "un nombre de letra no puede llevar estilos adentro", fam)
    rechaza(anim([capa(ks=dict(quieta(), r={"a": 0, "k": 0, "x": "var $bm_rt = time*90;"}))]), "una expresión", "expresión", "expresiones")


def parte_cuelgues():
    print("=== 3. lo que colgaría la página ===")
    p = "demasiado pesada"
    rechaza(anim([capa(ind=1, parent=1)]), "una capa madre de sí misma", "madre")
    rechaza(anim([capa(ind=1, parent=2), capa(ind=2, parent=3), capa(ind=3, parent="1")]), "un ciclo de tres, con un número como texto", "madre")
    rechaza(anim([capa(ind=n, parent=n + 1) for n in range(40) for _ in (0, 1)] + [capa(ind=40)]), "capas madre repetidas (2^40 caminos)", "madre", p)
    rechaza(anim([capa(ind=1, tt=1, tp=2), capa(ind=2, tt=1, tp=1)]), "dos máscaras una de la otra", "máscara")
    rechaza(anim([comp("a")], [{"id": "a", "layers": [comp("a")]}]), "una composición que se contiene", "contiene")
    rechaza(anim([comp("a")], [{"id": "a", "layers": [comp("b")]}, {"id": "b", "layers": [capa(), comp("a")]}]), "y en dos pasos", "contiene")
    bomba = [{"id": "c%d" % i, "layers": [comp("c%d" % (i + 1)) for _ in range(10)]} for i in range(30)] + [{"id": "c30", "layers": [capa()]}]
    rechaza(anim([comp("c0")], bomba), "30 pisos de 10 composiciones (10^30 capas en 50 KB)", "capas", p)
    rechaza(anim([capa(shapes=formas(repetidor(num(1e9))))]), "un repetidor de mil millones", "repetidor", p)
    rechaza(anim([capa(shapes=formas(repetidor({"a": 1, "k": [{"t": 0, "s": [1]}, {"t": 9, "s": [1e9]}]})))]), "lo mismo, pero en una clave", "repetidor", p)
    rechaza(anim([capa(shapes=formas(repetidor({"a": 1, "k": [{"t": 0, "s": [10], "e": [20], "i": {"x": 0, "y": 1e6}, "o": {"x": 0, "y": 1e6}}, {"t": 9}]})))]),
            "o escondido en la curva entre dos claves", "repetidor", p)
    rechaza(anim([capa(shapes=formas(repetidor(num(200)), repetidor(num(200)), repetidor(num(200))))]), "tres repetidores de 200, uno sobre otro", "puntos", p)
    rechaza(anim([capa(shapes=formas(repetidor(num("1000000000"))))]), "la cantidad escrita como texto")
    rechaza(anim([capa(shapes=formas(dict(repetidor(num(3)), o=num(-1e9))))]), "un repetidor corrido mil millones de lugares", "repetidor", p)
    recorte = {"ty": "tm", "s": num(0), "e": num(50), "o": num(0), "m": 1}
    ok(probar(anim([capa(shapes=formas(recorte))]))[1] is None, "un recorte de trazo en regla pasa")
    for que, malo in (("con una lista en vez de un número", {"a": 0, "k": [0, 0]}), ("con una clave sin valor", {"k": [0, {"t": 238}]}), ("con un null adentro", {"k": {"k": None}}),
                      ("sin nada", None), ("con una clave sin llegada", {"a": 1, "k": [{"t": 0, "s": [0]}, {"t": 5}, {"t": 9}]}),
                      ("con claves en desorden", {"a": 1, "k": [{"t": 9, "s": [0]}, {"t": 5, "s": [9]}]}),
                      ("con una manija que no es un número", {"a": 1, "k": [{"t": 0, "s": [0], "i": {"x": "a", "y": 1}, "o": {"x": 0, "y": 0}}, {"t": 5, "s": [9]}]})):
        rechaza(anim([capa(shapes=formas(dict(recorte, e=malo)))]), "un recorte de trazo " + que)
    rechaza(anim([capa(shapes=formas({"ty": "zz", "s": num(5), "r": num(1e8), "pt": num(1)}))]), "un zigzag de cien millones de picos", "zigzag", p)
    rechaza(anim([capa(shapes=formas({"ty": "gf", "g": {"p": 2e9, "k": num([0, 1])}}))]), "un degradé de dos mil millones de colores", "degradé")
    rechaza(anim([capa(shapes=formas({"ty": "sr", "sy": 1, "p": num([0, 0]), "r": num(0), "or": num(9), "os": num(0), "pt": num(1e9)}))]), "una estrella de mil millones de puntas", "estrella", p)
    rechaza(texto("HOLA", [1, 100]), "un texto en una caja más angosta que una letra", "angosta")
    rechaza(texto("HOLA", [0, 0]), "y en una caja de ancho cero", "angosta")
    rechaza(texto("H" * 50000), "un texto de 50.000 letras", "letras", p)
    rechaza(texto(con_letras=False), "un texto sin las letras incluidas", "chars", "letras incluidas")
    from PIL import Image
    b = io.BytesIO()
    Image.new("1", (20000, 20000)).save(b, "PNG")
    rechaza(foto("data:image/png;base64," + base64.b64encode(b.getvalue()).decode()), "una imagen de 400 millones de puntos en %d KB" % (len(b.getvalue()) // 1024), "imagen", p)
    rechaza(anim([capa(sr=0)]), "una capa estirada por cero", "estiramiento")
    rechaza(anim([capa()], op=1e8), "un mes de duración", "duración", "demasiado larga")
    rechaza(anim([capa(ty=13, shapes=...)]), "una cámara 3D", "cámara", "3D")


def parte_rotas(carpeta):
    print("=== 4. lo roto ===")
    for d, que in (([], "una lista"), ({}, "vacío"), ("x", "un texto"), (None, "null"), ({"layers": 3, "fr": 1, "op": 1}, "layers que no es lista")):
        rechaza(d, "no es una animación: " + que, "", "no es una animación Lottie")
    base = [capa()]
    for k in ({"w": 0}, {"w": 1e9}, {"h": "100"}, {"h": True}, {"fr": 0}, {"fr": -30}, {"fr": 1e9}, {"op": 0}, {"ip": 70}, {"layers": []}, {"layers": [3]}, {"assets": {"a": 1}},
              {"assets": [7]}, {"layers": [comp("no está")]}, {"layers": [capa(ty=2, refId="no está", shapes=...)]}, {"layers": [capa(ind=1, tt=1)]},
              {"layers": [comp("a", completed=True)], "assets": [{"id": "a", "layers": base}]}, {"__proto__": {}}, {"layers": [capa(shapes=[{"ty": "gr"}])]},
              {"layers": [capa(shapes=[{"ty": "sh", "ks": num({"v": [[0, 0]], "i": [], "o": []})}])]}, {"layers": [capa(ip=float("inf"))]}):
        rechaza(anim(base, **k), "dañada: %.60s" % json.dumps(k))
    casos = {"no es json": b"hola", "cortado": json.dumps(completa()).encode()[:900], "NaN": b'{"layers":[],"fr":NaN,"op":1}', "binario": bytes(range(256)),
             "vacio": b"", "un numero de 5000 cifras": b'{"layers":[{}],"op":1,"fr":' + b"9" * 5000 + b"}", "infinito": b'{"layers":[{}],"w":1,"h":1,"op":1,"fr":1e999}',
             "100000 listas adentro": b"[" * 100000, "lottie zip": b"PK\x03\x04" + b"0" * 50, "20 MB y uno": b" " * (lottie.MAX_BYTES + 1),
             "400 pisos": json.dumps(anim([capa()])).replace('"v": "5.9.0"', '"v": ' + "[" * 400 + "]" * 400).encode()}
    for n, crudo in casos.items():
        ruta = os.path.join(carpeta, n + ".json")
        with open(ruta, "wb") as f:
            f.write(crudo)
        try:
            lottie.cargar(ruta)
            ok(False, "archivo: " + n, "PASÓ")
        except ErrorLottie as e:
            ok(True, "archivo: " + n, str(e)[:70])
        except Exception as e:                             # noqa: BLE001
            ok(False, "archivo: " + n, repr(e)[:150])
    try:
        lottie.cargar(os.path.join(carpeta, "no existe.json"))
        ok(False, "archivo que no existe")
    except ErrorLottie as e:
        ok(True, "archivo que no existe", str(e))


def lugares(o, camino=()):
    out = [camino] if camino else []
    if isinstance(o, dict):
        for k, v in o.items():
            out += lugares(v, camino + (k,))
    elif isinstance(o, list):
        for k, v in enumerate(o):
            out += lugares(v, camino + (k,))
    return out


def parte_azar(carpeta):
    print("=== 5. mutaciones al azar ===")
    base = completa()
    sitios = lugares(base)
    raros = [None, True, 0, -1, 1e17, 0.5, "", "x", "7", [], {}, [None], [[]], {"k": None}, {"a": 1, "k": [{}]}, {"a": 1, "k": [{"s": [None]}]}, "data:image/png;base64,"]
    rnd = random.Random(1717)
    pasan = rechazos = 0
    malas, peor = [], 0.0
    ruta = os.path.join(carpeta, "azar.json")
    for _ in range(3000):
        d = copy.deepcopy(base)
        for _ in range(rnd.choice((1, 1, 2, 4))):
            camino = rnd.choice(sitios)
            try:
                donde = d
                for k in camino[:-1]:
                    donde = donde[k]
                if rnd.random() < 0.25:
                    del donde[camino[-1]]
                else:
                    donde[camino[-1]] = copy.deepcopy(rnd.choice(raros))
            except (KeyError, IndexError, TypeError):
                pass                                        # otra mutación ya se llevó ese lugar
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(d, f)
        t0 = time.time()
        try:
            texto_ = lottie.cargar(ruta)["texto"]
            pasan += 1
            if "http" in texto_:
                malas.append("quedó una dirección")
        except ErrorLottie as e:
            rechazos += 1
            if "inesperado" in e.detalle:
                malas.append(e.detalle)
        except Exception as e:                              # noqa: BLE001
            malas.append(repr(e))
        peor = max(peor, time.time() - t0)
    ok(not malas, "3.000 archivos alterados: ninguno se cae ni cae en la red de «inesperado»", "%d raros: %s" % (len(malas), sorted(set(malas))[:5]) if malas else "")
    ok(pasan > 200 and rechazos > 200, "algunos pasan y otros no (la prueba prueba algo)", "%d pasan, %d no" % (pasan, rechazos))
    ok(peor < LENTO, "ninguno tarda", "el peor, %.3f s" % peor)


def parte_biblioteca():
    """lottie-web, que dibuja las animaciones en la página, va DENTRO de Moviola: tiene que ser la versión que autorizó Diego,
    byte por byte, y viajar con su licencia."""
    import hashlib
    print("=== 6. la biblioteca que dibuja (lottie-web) ===")
    with open(os.path.join(RAIZ, "web", "terceros", "lottie_light_canvas.min.js"), "rb") as f:
        crudo = f.read()
    ok(hashlib.sha256(crudo).hexdigest() == SHA_LOTTIE_WEB and len(crudo) == 203001,
       "es lottie_light_canvas.min.js de lottie-web 5.13.0, byte por byte", hashlib.sha256(crudo).hexdigest()[:16])
    ok(b"5.13.0" in crudo and b"\r" not in crudo, "dice su versión y no se le tocaron los finales de línea")
    ok(b"expressionsPlugin" in crudo and b"new Function" not in crudo and b"eval(" not in crudo,
       "es la versión «light»: nombra el motor de expresiones pero no lo trae (no arma código a partir de texto)")
    with open(os.path.join(RAIZ, "web", "terceros", "LICENCIA-lottie-web.txt"), encoding="utf-8") as f:
        lic = f.read()
    ok("The MIT License" in lic and "Copyright (c) 2015 Bodymovin" in lic and "Permission is hereby granted" in lic and SHA_LOTTIE_WEB in lic,
       "va con su licencia (MIT) al lado, que dice qué archivo es")
    with open(os.path.join(RAIZ, ".gitattributes"), encoding="utf-8") as f:
        ok("web/terceros/*.min.js binary" in f.read(), "Git la trata como binaria: no le cambia los finales de línea en Windows")
    with open(os.path.join(RAIZ, "LICENCIA.md"), encoding="utf-8") as f:
        ok("lottie-web 5.13.0" in f.read(), "LICENCIA.md la nombra entre los componentes de terceros")
    import construir_deb
    paquete = {ruta: datos for ruta, datos, _ in construir_deb.archivos_del_programa()}
    ok(paquete.get("opt/moviola/web/terceros/lottie_light_canvas.min.js") == crudo and "opt/moviola/web/terceros/LICENCIA-lottie-web.txt" in paquete,
       "el .deb la lleva igual, con su licencia")
    derechos = paquete["usr/share/doc/moviola/copyright"].decode("utf-8")
    ok("Files: opt/moviola/web/terceros/lottie_light_canvas.min.js" in derechos and "Copyright: 2015 Bodymovin" in derechos and "License: Expat" in derechos
       and " Permission is hereby granted" in derechos and "\n .\n" in derechos, "y el archivo copyright del .deb tiene su parte, en el formato de Debian")
    # el paquete de Windows junta las licencias de terceros en una carpeta: la de lottie-web también va ahí
    try:
        import construir_portatil
    except ImportError as e:                    # le hace falta `packaging` (o pip): sin eso no se puede mirar
        print("  SALTEADA: no pude importar construir_portatil (%s)" % e)
    else:
        destino = tempfile.mkdtemp(prefix="moviola-licencias-")
        try:
            construir_portatil.copiar_licencias_del_programa(destino)
            with open(os.path.join(destino, "lottie-web-LICENSE.txt"), encoding="utf-8") as f:
                copiada = f.read()
        finally:
            shutil.rmtree(destino, ignore_errors=True)
        ok(copiada == lic and "lottie-web 5.13.0" in construir_portatil.LEEME_LICENCIAS and "lottie-web-LICENSE.txt" in construir_portatil.LEEME_LICENCIAS,
           "el paquete de Windows copia su licencia a la carpeta «licencias» y la nombra en el texto que las explica")
    with open(os.path.join(RAIZ, "api", "sistema.py"), encoding="utf-8") as f:
        ok("{'nombre': 'lottie-web 5.13.0', 'licencia': 'MIT'}" in f.read(), "y «Acerca de» la lista con esa versión y su licencia")


def main():
    carpeta = tempfile.mkdtemp(prefix="moviola-lottie-")
    try:
        parte_buenas(carpeta)
        parte_afuera()
        parte_cuelgues()
        parte_rotas(carpeta)
        parte_azar(carpeta)
        parte_biblioteca()
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
