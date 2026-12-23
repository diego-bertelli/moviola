# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Animaciones Lottie (.json): revisar el archivo ANTES de que lo vea la página.

Una animación Lottie es un archivo de otra persona, bajado de cualquier lado, que dibuja lottie-web adentro de la página.
lottie-web confía en lo que lee: un archivo armado a propósito (o simplemente roto) puede pedir direcciones de internet,
colgar la página para siempre o acabar con la memoria. Nada de eso se puede cortar desde afuera una vez que empezó, porque
corre en el mismo hilo que la ventana. Por eso se revisa acá, y la página recibe solo lo que pasó:

    a = lottie.cargar(ruta)      # ErrorLottie con un mensaje para la persona, o la animación revisada
    a["texto"]                   # el JSON VUELTO A ESCRIBIR: esto es lo que se le da a la página, nunca el archivo original
                                 # (así no hay dos lectores que entiendan distinto un mismo archivo)

Qué se rechaza y por qué (los nombres son los del formato):
  - expresiones (`x` con texto): son programas. La versión «light» de lottie-web no las corre y la animación saldría mal;
  - imágenes, letras, sonidos o datos que están afuera del archivo (`p`, `u`, `fPath`, `t: 3`): serían pedidos a internet o al
    disco. Ojo: `e: 1` dice «está incrustada», pero lottie-web carga lo que diga `p` sin mirar si lo está;
  - ciclos: una capa que es su propia madre (`parent`), una composición que se contiene (`refId`), una máscara de sí misma (`tp`):
    agotan la pila y la animación deja de dibujarse; y capas madre con el número repetido, que se multiplican y sí la cuelgan;
  - cantidades que multiplican: el repetidor (`rp`), el zigzag (`zz`), los colores de un degradé (`g.p`) y las composiciones que
    contienen composiciones. Un archivo de 2 KB puede pedir mil millones de dibujos;
  - propiedades mal formadas: cada una tiene que ser un número, una lista de números, un trazo o una serie de claves completas y en
    orden (así son las 130.000 de las animaciones de prueba). Con un número que falta, la cuenta da «no es un número» y el recorte
    de trazos (`tm`) se queda girando para siempre;
  - un texto en una caja más angosta que una letra: lottie-web lo parte en renglones para siempre y se come la memoria;
  - un texto sin las letras incluidas (`chars`): el dibujante en lienzo no sabe usar las de la computadora, tira un error.

Los topes están muy por encima de las 634 animaciones de prueba de lottie-web, lottie-ios y lottie-android con las que se midió
(la más pesada tiene 1.500 capas y 9.690 puntos, y tarda 66 ms por cuadro en WebKitGTK; 90.000 puntos sencillos tardan 40).
Quedan aparte de esta revisión el tiempo de dibujo (lo tiene que limitar quien dibuja) y cualquier error de lottie-web con un
archivo raro pero chico: eso da una excepción, no un cuelgue, y también la tiene que atajar quien dibuja.
"""

import base64
import binascii
import io
import json
import math
import os
import re

MAX_BYTES = 20 * 1024 * 1024
MAX_NODOS = 2_000_000          # valores en total (listas, números, textos)
MAX_FONDO = 120                # listas dentro de listas
MAX_LADO = 16384               # el tamaño que declara la animación (no es el del dibujo: ese lo elige Moviola)
MAX_FPS = 240.0
MAX_MINUTOS = 10
MAX_CAPAS = 10_000             # contando cada vez que una composición se usa
MAX_PUNTOS = 300_000           # puntos de los trazos, ya multiplicados por repetidores, zigzags y composiciones
MAX_PARENTESCO = 5_000_000     # pasos para resolver las capas madre
MAX_COPIAS = 2000              # de UN repetidor
MAX_ZIGZAG = 2000              # picos por tramo de UN zigzag
MAX_COLORES = 200              # de un degradé
MAX_LETRAS = 20_000            # de texto, en total
MAX_PIXELES = 50_000_000       # de una imagen incrustada
MAX_PIXELES_TOTAL = 200_000_000

_IMAGEN = re.compile(r"data:image/(?:png|jpe?g|webp|gif);base64,", re.I)
_MIME = {"PNG": "image/png", "JPEG": "image/jpeg", "MPO": "image/jpeg", "WEBP": "image/webp", "GIF": "image/gif"}
_ENTERO = re.compile(r"-?\d{1,15}\Z")
_QUIETA = {"o": {"a": 0, "k": 100}, "r": {"a": 0, "k": 0}, "p": {"a": 0, "k": [0, 0, 0]},
           "a": {"a": 0, "k": [0, 0, 0]}, "s": {"a": 0, "k": [100, 100, 100]}}

DANADA = "La animación está dañada y no se puede abrir."
PESADA = "La animación es demasiado pesada para dibujarla en Moviola."


class ErrorLottie(ValueError):
    """No se puede usar esa animación; el mensaje se le muestra a la persona. `detalle`: qué pasó, para el registro."""

    def __init__(self, mensaje, detalle=""):
        super().__init__(mensaje)
        self.detalle = detalle


def _danada(detalle):
    return ErrorLottie(DANADA, detalle)


def _pesada(detalle):
    return ErrorLottie(PESADA, detalle)


def _es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _lista(v, que):
    if not isinstance(v, list):
        raise _danada("%s no es una lista" % que)
    return v


def _dicc(v, que):
    if not isinstance(v, dict):
        raise _danada("%s no es un objeto" % que)
    return v


def _numero(v, que, minimo, maximo):
    if not _es_numero(v) or not minimo <= v <= maximo:
        raise _danada("%s fuera de rango: %.40r" % (que, v))
    return v


# ---------------------------------------------------------------------------------------------- leer

def _no_constante(nombre):
    raise ValueError("un valor no es un número (%s)" % nombre)


def leer(ruta):
    """El contenido del archivo, ya como datos. No revisa nada más que el tamaño y que sea JSON."""
    try:
        with open(ruta, "rb") as f:
            crudo = f.read(MAX_BYTES + 1)
    except OSError as e:
        raise ErrorLottie("No pude leer la animación.", str(e))
    if crudo[:4] == b"PK\x03\x04":
        raise ErrorLottie("Eso es un paquete .lottie. Moviola abre el archivo .json que trae adentro.", "zip")
    if len(crudo) > MAX_BYTES:
        raise ErrorLottie("La animación es demasiado grande (hasta %d MB)." % (MAX_BYTES // (1024 * 1024)), "tamaño")
    try:
        return json.loads(crudo.decode("utf-8-sig"), parse_constant=_no_constante)
    except (ValueError, RecursionError) as e:
        raise ErrorLottie("Ese archivo no es una animación Lottie.", str(e)[:200])


# ---------------------------------------------------------------------------------------------- pasada general

def _recorrer(datos):
    """Una vuelta por TODO el archivo, sin recursión: cuenta, mide el fondo, busca expresiones y claves que no van."""
    pila, nodos = [(datos, 0, "")], 0
    while pila:
        v, fondo, donde = pila.pop()
        nodos += 1
        if nodos > MAX_NODOS:
            raise _pesada("más de %d valores" % MAX_NODOS)
        if fondo > MAX_FONDO:
            raise _danada("listas dentro de listas: más de %d" % MAX_FONDO)
        if isinstance(v, dict):
            if isinstance(v.get("x"), str):
                raise ErrorLottie("La animación usa expresiones (programas escritos en After Effects) y Moviola no las ejecuta. "
                                  "Pedí una versión con las expresiones convertidas a fotogramas clave.", "expresión")
            v.pop("__fnct", None)              # memoria de otro lottie-web que quedó guardada: se rearma sola
            for k in v:
                if k.startswith("__") or k == "completed" or k in ("constructor", "prototype"):
                    raise _danada("clave interna: %.40s" % k)
            if "k" in v:
                _revisar_propiedad(v, donde)
            pila.extend((x, fondo + 1, k) for k, x in v.items())
        elif isinstance(v, list):
            pila.extend((x, fondo + 1, donde) for x in v)
        elif isinstance(v, float) and not math.isfinite(v):         # 1e999 se lee como infinito
            raise _danada("un número infinito")
        elif _es_numero(v) and abs(v) > 1e18:
            raise _danada("un número enorme")


# ---------------------------------------------------------------------------------------------- valores animables

def _numeros(v):
    return isinstance(v, list) and bool(v) and all(_es_numero(x) for x in v)


def _revisar_trazo(f):
    """Un trazo: puntos y manijas, las tres listas del mismo largo y cada una con pares de números."""
    v, i, o = (_lista(_dicc(f, "trazo").get(n), "trazo") for n in ("v", "i", "o"))
    if not len(v) == len(i) == len(o):
        raise _danada("un trazo con puntos y manijas que no coinciden")
    for puntos in (v, i, o):
        for p in puntos:
            if not (isinstance(p, list) and len(p) >= 2 and _es_numero(p[0]) and _es_numero(p[1])):
                raise _danada("un punto de un trazo que no son dos números")


def _revisar_valor(v, que):
    """El valor de una clave (`s` o `e`): una lista de números o una lista con un trazo. Devuelve cuántos trae."""
    if _numeros(v):
        return len(v)
    if isinstance(v, list) and len(v) == 1 and isinstance(v[0], dict):
        _revisar_trazo(v[0])
        return -1
    raise _danada("%s: una clave sin valor" % que)


def _revisar_propiedad(prop, que):
    """La gramática de una propiedad ({a, k}). Con claves: ordenadas y con su tiempo y su valor. Completa lo que
    tiene una sola lectura posible (una clave sin manijas va en línea recta)."""
    k = prop["k"]
    if _es_numero(k) or _numeros(k):
        return
    if isinstance(k, dict):
        if "k" not in k:                        # si lo tiene, es un degradé ({p, k: {a, k}}): la de adentro se revisa sola
            _revisar_trazo(k)
        return
    if not isinstance(k, list) or not k or not all(isinstance(x, dict) for x in k):
        raise _danada("%s: ni número ni claves" % que)
    if que == "d" and all(isinstance(x.get("s"), dict) for x in k):          # los textos: los mira _peso_texto
        for x in k:
            _numero(x.get("t"), "tiempo de un texto", -1e9, 1e9)
        return
    antes, largo = -1e9, None
    for n, x in enumerate(k):
        antes = _numero(x.get("t"), "%s: tiempo de una clave" % que, antes, 1e9)
        ultima = n == len(k) - 1
        for extremo in ("s", "e"):
            if extremo not in x or (x[extremo] is None and (ultima or extremo == "e")):
                x.pop(extremo, None)
                if extremo == "s" and not (ultima and n):
                    raise _danada("%s: una clave sin valor" % que)
                continue
            if _es_numero(x[extremo]):
                x[extremo] = [x[extremo]]       # lottie-web lee s[0]: con el número suelto da «no es un número»
            suyo = _revisar_valor(x[extremo], que)
            if largo not in (None, suyo):
                raise _danada("%s: claves de distinto largo" % que)
            largo = suyo
        if not ultima and "e" not in x and k[n + 1].get("s") is None and x.get("h") != 1:
            raise _danada("%s: una clave sin llegada" % que)
        for lado in ("i", "o"):
            if x.get(lado) is None:
                x.pop(lado, None)
                if not ultima and x.get("h") != 1:
                    x[lado] = {"x": 0.833, "y": 0.833} if lado == "i" else {"x": 0.167, "y": 0.167}         # la recta
                continue
            for eje in ("x", "y"):
                m = _dicc(x[lado], que).get(eje)
                if not (_es_numero(m) or _numeros(m)):
                    raise _danada("%s: una manija no es un número" % que)
        for lado in ("ti", "to"):
            if x.get(lado) is None:
                x.pop(lado, None)
            elif not _numeros(x[lado]) or len(x[lado]) < 2:
                raise _danada("%s: una manija de recorrido" % que)
    if len(k) == 1:                             # lottie-web busca siempre la siguiente: con una sola, se le agrega una igual
        k[0]["h"] = 1
        k.append({"t": k[0]["t"] + 1, "s": k[0]["s"], "h": 1})


def _escalar(prop, que):
    """Una propiedad de UN número (no una lista): con más de uno, lottie-web hace cuentas con la lista entera."""
    k = _dicc(prop, que).get("k")
    if _es_numero(k) or (_numeros(k) and len(k) == 1):
        return
    if not (isinstance(k, list) and k and all(isinstance(x, dict) and (_es_numero(x.get("s", 0)) or _numeros(x.get("s", [0]))) for x in k)):
        raise _danada("%s: no es un número" % que)


def _par(prop, que):
    """Una propiedad de dos números o más (un lugar, un tamaño)."""
    k = _dicc(prop, que).get("k")
    valores = [k] if _numeros(k) else [x["s"] for x in k if isinstance(x, dict) and "s" in x] if isinstance(k, list) else []
    if not valores or not all(_numeros(v) and len(v) >= 2 for v in valores):
        raise _danada("%s: no son dos números" % que)


def _techo(prop, que):
    """El valor más grande que puede tomar una propiedad de un número, fija ({k: 5}) o con claves ({k: [{t, s, i, o}…]}).
    Entre dos claves el valor puede pasarse si las manijas de la curva se salen de 0 a 1: se cuenta el peor caso."""
    if prop is None:
        return 0.0
    k = _dicc(prop, que).get("k", 0)
    if _es_numero(k):
        return abs(float(k))
    mayor, manija = 0.0, 1.0
    for x in _lista(k, que):
        if _es_numero(x):
            mayor = max(mayor, abs(x))
            continue
        x = _dicc(x, que)
        for extremo in ("s", "e"):
            if extremo in x:
                for n in x[extremo] if isinstance(x[extremo], list) else [x[extremo]]:
                    if not _es_numero(n):
                        raise _danada("%s: una clave no es un número" % que)
                    mayor = max(mayor, abs(n))
        for lado in ("i", "o"):
            y = x[lado].get("y") if isinstance(x.get(lado), dict) else None
            for n in y if isinstance(y, list) else [y]:
                if n is not None:
                    if not _es_numero(n):
                        raise _danada("%s: una manija no es un número" % que)
                    manija = max(manija, abs(n))
    return mayor * (1.0 if manija <= 1.0 else 1.0 + 6.0 * manija)


def _puntos_de_trazo(ks):
    """Cuántos puntos tiene un trazo libre (`sh` o máscara), en su clave más larga."""
    k = _dicc(ks, "trazo").get("k")
    formas = []
    if isinstance(k, dict):
        formas = [k]
    else:
        for clave in _lista(k, "trazo"):
            for extremo in ("s", "e"):
                if extremo in _dicc(clave, "trazo"):
                    s = clave[extremo]
                    formas.extend(s if isinstance(s, list) else [s])
    mayor = 0
    for f in formas:
        mayor = max(mayor, len(_lista(_dicc(f, "trazo").get("v"), "trazo")))
    return mayor


# ---------------------------------------------------------------------------------------------- dibujos

def _completar_transformacion(t):
    """lottie-web da por escritos algunos datos de una transformación cuando están otros: los tres giros y la orientación van
    juntos, la inclinación va con su eje y la posición partida, con sus dos partes. Si falta uno no arma la animación. Se
    completan con el valor que no cambia nada."""
    if t.get("rx") is not None:
        for k in ("ry", "rz"):
            if t.get(k) is None:
                t[k] = {"a": 0, "k": 0}
        if t.get("or") is None:
            t["or"] = {"a": 0, "k": [0, 0, 0]}
    if t.get("sk") is not None and t.get("sa") is None:
        t["sa"] = {"a": 0, "k": 0}
    p = t.get("p")
    if isinstance(p, dict) and p.get("s"):
        for k in ("x", "y"):
            if p.get(k) is None:
                p[k] = {"a": 0, "k": 0}


def _peso_dibujos(items, avisos):
    """Los puntos que da una lista de dibujos (`shapes` o `it`), con sus repetidores y zigzags. Como lottie-web, un modificador
    alcanza a todo lo de su lista, grupos incluidos: se multiplican."""
    puntos, veces = 1, 1.0
    for it in _lista(items, "dibujos"):
        ty = _dicc(it, "dibujo").get("ty")
        if ty == "gr":
            puntos += _peso_dibujos(it.get("it"), avisos)          # el fondo ya está acotado por MAX_FONDO
        elif ty == "sh":
            puntos += _puntos_de_trazo(it.get("ks"))
        elif ty == "sr":
            for k in ("pt", "or", "os", "r"):
                _escalar(it.get(k), "estrella")
            _par(it.get("p"), "estrella")
            n = _techo(it.get("pt"), "estrella")
            if n > MAX_COPIAS:
                raise _pesada("estrella de %d puntas" % min(n, 1e18))
            puntos += 2 * int(n) + 2
        elif ty in ("rc", "el"):
            _par(it.get("p"), "figura")
            _par(it.get("s"), "figura")
            if ty == "rc":
                _escalar(it.setdefault("r", {"a": 0, "k": 0}), "figura")
            puntos += 8
        elif ty == "tm":
            for k in ("s", "e", "o"):
                _escalar(it.get(k), "recorte")
        elif ty == "rp":
            _escalar(it.get("c"), "repetidor")
            _escalar(it.setdefault("o", {"a": 0, "k": 0}), "repetidor")
            n = max(_techo(it["c"], "repetidor"), _techo(it["o"], "repetidor"))        # el corrimiento también se recorre de a uno
            if n > MAX_COPIAS:
                raise _pesada("repetidor de %d copias" % min(n, 1e18))
            veces *= max(1.0, math.ceil(n))
        elif ty == "zz":
            for k in ("s", "r", "pt"):
                _escalar(it.get(k), "zigzag")
            n = _techo(it.get("r"), "zigzag")
            if n > MAX_ZIGZAG:
                raise _pesada("zigzag de %d picos" % min(n, 1e18))
            veces *= 1.0 + n
        elif ty in ("gf", "gs"):
            g = _dicc(it.get("g"), "degradé")
            _numero(g.get("p"), "colores del degradé", 0, MAX_COLORES)
            _dicc(g.get("k"), "degradé")
        if ty in ("st", "gs") and it.get("d") is not None:
            if len(_lista(it["d"], "línea cortada")) > 64:
                raise _pesada("línea cortada")
        if ty in ("tr", "fl", "st", "gf", "gs") and it.get("o") is None:
            # Las animaciones que salen de stickers de Telegram (y algunas viejas) no escriben la opacidad cuando es 100.
            # lottie-web la da por escrita y sin ella no arma la animación (se queda sin dibujar nada): se completa.
            it["o"] = {"a": 0, "k": 100}
        if ty == "tr":
            _completar_transformacion(it)
        if puntos * veces > MAX_PUNTOS:
            raise _pesada("más de %d puntos en un dibujo" % MAX_PUNTOS)
    return puntos * veces


# ---------------------------------------------------------------------------------------------- texto

def _peso_texto(capa, letras, avisos):
    """Revisa una capa de texto y devuelve (letras, puntos). `letras`: {signo: (ancho, puntos)} de los dibujos incluidos en el
    archivo, o None si no trae ninguna."""
    t = _dicc(capa.get("t"), "texto")
    claves = _lista(_dicc(t.get("d"), "texto").get("k"), "texto")
    if not claves:
        raise _danada("un texto vacío de claves")
    if t.get("p"):                              # texto sobre un trazo: se escribe derecho (su cuenta también puede no terminar)
        t["p"] = {}
        avisos.add("efectos")
    animadores = 1 + len(_lista(t.get("a", []), "texto"))
    mayor = puntos_mayor = 0
    for clave in claves:
        doc = _dicc(_dicc(clave, "texto").get("s"), "texto")
        s = doc.get("t")
        if _es_numero(s):
            s = doc["t"] = str(s)
        if not isinstance(s, str):
            raise _danada("un texto que no es texto")
        tamano = _numero(doc.get("s"), "tamaño de letra", 0, 100_000)
        if len(s) > MAX_LETRAS:
            raise _pesada("un texto de %d letras" % len(s))
        if s.strip() and letras is None:
            raise ErrorLottie("La animación tiene texto y no trae las letras incluidas. Pedí una versión con el texto convertido a dibujos.", "sin chars")
        if doc.get("sz") is not None and letras is not None:
            caja = _lista(doc["sz"], "caja del texto")
            if len(caja) < 2:
                raise _danada("caja del texto")
            ancho = _numero(caja[0], "caja del texto", 0, 1e9)
            _numero(caja[1], "caja del texto", 0, 1e9)
            hace_falta = max([letras.get(c, (0.0, 0))[0] for c in s] or [0.0]) * tamano / 100.0
            if s and ancho <= hace_falta:                      # lottie-web agregaría renglones para siempre
                raise _danada("una caja de texto más angosta que una letra")
        mayor = max(mayor, len(s))
        puntos_mayor = max(puntos_mayor, sum((letras or {}).get(c, (0.0, 0))[1] for c in s))
    return mayor, puntos_mayor * animadores


def _letras_incluidas(datos, avisos):
    """{signo: (ancho, puntos)} de `chars`, o None si el archivo no trae las letras dibujadas."""
    chars = datos.get("chars")
    if not chars:
        datos.pop("chars", None)
        return None
    out = {}
    for c in _lista(chars, "letras"):
        c = _dicc(c, "letra")
        if c.get("t") == 1:
            raise _danada("una letra que es una composición")       # existe en el formato, pero casi nadie lo usa: no se acepta
        dibujo = _dicc(c.get("data") or {}, "letra")
        puntos = _peso_dibujos(dibujo.get("shapes") or [], avisos)
        if isinstance(c.get("ch"), str):
            ancho, antes = out.get(c["ch"], (0.0, 0))
            out[c["ch"]] = (max(ancho, abs(_numero(c.get("w", 0), "ancho de letra", -1e6, 1e6))), max(antes, puntos))
    return out


def _revisar_fuentes(datos):
    fuentes = datos.get("fonts")
    if fuentes is None:
        return
    for f in _lista(_dicc(fuentes, "fuentes").get("list", []), "fuentes"):
        f = _dicc(f, "fuente")
        if f.get("fPath"):
            raise _de_afuera("letras")
        f["fPath"] = ""
        f["origin"] = 0
        for k in ("fFamily", "fName", "fStyle"):       # van al estilo de la página: solo letras, números y lo común de un nombre
            if k in f and (not isinstance(f[k], str) or len(f[k]) > 200):
                raise _danada("nombre de letra")
        if isinstance(f.get("fFamily"), str):
            f["fFamily"] = re.sub(r"[^\w .,\-]", "", f["fFamily"])


# ---------------------------------------------------------------------------------------------- archivos de adentro y de afuera

def _de_afuera(que):
    return ErrorLottie("La animación usa archivos que no vienen adentro (imágenes, letras o datos) y Moviola no los va a buscar. "
                       "Pedí una versión con todo incluido en el .json.", que)


def _imagen(a, total):
    """Deja la imagen incrustada como la espera lottie-web, con el tipo que de verdad tiene. Devuelve los píxeles sumados."""
    p = a.get("p")
    m = _IMAGEN.match(p) if isinstance(p, str) else None
    if not m or a.get("u"):
        raise _de_afuera("imagen: %.60r" % (p if isinstance(p, str) else type(p).__name__))
    from motor.fotos import abrir_imagen
    try:
        crudo = base64.b64decode(re.sub(r"\s+", "", p[m.end():]), validate=True)
        with abrir_imagen(io.BytesIO(crudo)) as im:            # solo lee el encabezado
            tipo, (ancho, alto) = im.format, im.size
    except (binascii.Error, ValueError, OSError, SyntaxError) as e:
        raise _danada("imagen incrustada: %s" % str(e)[:120])
    except Exception as e:                                       # noqa: BLE001  (PIL: bomba de descompresión y otros)
        raise _pesada("imagen incrustada: %s" % str(e)[:120])
    if tipo not in _MIME:
        raise _danada("imagen incrustada de tipo %s" % tipo)
    if ancho * alto > MAX_PIXELES or total + ancho * alto > MAX_PIXELES_TOTAL:
        raise _pesada("imagen de %d x %d" % (ancho, alto))
    a["p"] = "data:%s;base64,%s" % (_MIME[tipo], base64.b64encode(crudo).decode("ascii"))
    a["u"], a["e"] = "", 1
    return total + ancho * alto


# ---------------------------------------------------------------------------------------------- capas

def _indice(v, que):
    """Un número de capa, como lo compara lottie-web (con ==: el 3 y el «3» son la misma)."""
    if isinstance(v, str) and _ENTERO.match(v):
        v = int(v)
    if not _es_numero(v):
        raise _danada("%s: %.40r" % (que, v))
    return v


def _revisar_parentesco(capas):
    """Ciclos entre capas madre, y cuánto cuesta resolverlas. Devuelve los pasos.
    lottie-web no se queda con la primera capa de ese número: sigue por TODAS, así que los números repetidos se multiplican."""
    por_numero = {}
    for n, c in enumerate(capas):
        for k in ("ind", "parent", "tp"):
            if k in c:
                if c[k] is None:
                    del c[k]
                else:
                    c[k] = _indice(c[k], k)
        if "ind" in c:
            por_numero.setdefault(c["ind"], []).append(n)

    def madres(n):
        return por_numero.get(capas[n]["parent"], []) if "parent" in capas[n] else []

    estado, pasos = [0] * len(capas), [0] * len(capas)           # 0 sin ver, 1 en camino, 2 listo
    for raiz in range(len(capas)):
        pila = [raiz]
        while pila:
            n = pila[-1]
            if estado[n] == 2:
                pila.pop()
                continue
            if estado[n] == 0:
                estado[n] = 1
                for m in madres(n):
                    if estado[m] == 1:
                        raise _danada("una capa que es madre de sí misma")
                    if estado[m] == 0:
                        pila.append(m)
            else:
                pasos[n] = sum(1 + pasos[m] for m in madres(n))
                if pasos[n] > MAX_PARENTESCO:
                    raise _pesada("capas madre repetidas")
                estado[n] = 2
                pila.pop()

    # máscaras: cada una dibuja a la otra otra vez
    primera = {k: v[0] for k, v in por_numero.items()}
    extra = 0
    for n, c in enumerate(capas):
        vistas, m = set(), n
        while capas[m].get("tt"):
            if m in vistas:
                raise _danada("una máscara de sí misma")
            vistas.add(m)
            destino = capas[m]["tp"] if "tp" in capas[m] else (capas[m]["ind"] - 1 if "ind" in capas[m] else None)
            if destino not in primera:
                raise _danada("una máscara que no está")
            m = primera[destino]
        extra += len(vistas)
        if extra > MAX_CAPAS:
            raise _pesada("máscaras encadenadas")
    return sum(pasos) * max(1, len(capas)) // 8, extra


def _peso_capas(capas, avisos, letras, tiempos):
    """Lo que pesa una lista de capas SIN sus composiciones: {capas, puntos, letras, pasos, hijas: [refId, …]}."""
    out = {"capas": 0, "puntos": 0, "letras": 0, "pasos": 0, "hijas": []}
    for c in _lista(capas, "capas"):
        c = _dicc(c, "capa")
        c.pop("layers", None)                   # lottie-web lo pone solo; si viene escrito, se saltearía la revisión
        ty = c.get("ty")
        if ty == 13:
            raise ErrorLottie("La animación usa una cámara 3D y Moviola no la puede dibujar.", "cámara")
        if ty == 15:
            raise _de_afuera("datos")
        if ty == 6:                             # sonido: queda la capa vacía, para no correr los números de las otras
            c["ty"] = ty = 3
            c.pop("refId", None)
            avisos.add("sonido")
        if c.get("ks") is None:
            c["ks"] = json.loads(json.dumps(_QUIETA))
        _completar_transformacion(_dicc(c["ks"], "capa"))
        if "sr" in c and not (_es_numero(c["sr"]) and 0 < abs(c["sr"]) <= 1e6):
            raise _danada("estiramiento %.40r" % c["sr"])
        for k, comun in (("ip", tiempos[0]), ("op", tiempos[1]), ("st", 0)):
            if c.get(k) is None:
                c[k] = comun
            _numero(c[k], k, -1e9, 1e9)
        if c.get("tm") is not None:
            _escalar(c["tm"], "tiempo")
        if c.get("ddd") == 1:
            avisos.add("efectos")
        if c.get("ef") is None:
            c.pop("ef", None)
        if any(isinstance(e, dict) and e.get("en", 1) and e.get("ty") not in (5, None) for e in _lista(c.get("ef", []), "efectos")):
            avisos.add("efectos")
        out["capas"] += 1
        if c.get("hasMask"):
            for m in _lista(c.get("masksProperties"), "máscaras"):
                out["puntos"] += _puntos_de_trazo(_dicc(m, "máscara").get("pt"))
        if ty == 0:
            if not isinstance(c.get("refId"), (str, int, float)) or isinstance(c.get("refId"), bool):
                raise _danada("una composición sin nombre")
            out["hijas"].append(c["refId"])
        elif ty == 4:
            out["puntos"] += _peso_dibujos(c.get("shapes"), avisos)
        elif ty == 5:
            n, puntos = _peso_texto(c, letras, avisos)
            out["letras"] += n
            out["puntos"] += puntos
    pasos, extra = _revisar_parentesco(capas)
    out["pasos"] += pasos
    out["capas"] += extra
    return out


def _sumar(propio, hechas):
    total = {k: propio[k] for k in ("capas", "puntos", "letras", "pasos")}
    for h in propio["hijas"]:
        for k in total:
            total[k] += hechas[h][k]
    for k, tope in (("capas", MAX_CAPAS), ("puntos", MAX_PUNTOS), ("letras", MAX_LETRAS), ("pasos", MAX_PARENTESCO)):
        if total[k] > tope:
            raise _pesada("%s: %.3g" % (k, total[k]))
    return total


# ---------------------------------------------------------------------------------------------- todo junto

def revisar(datos):
    """Revisa una animación ya leída y la deja lista para la página (la MODIFICA: saca lo que sobra y completa lo que falta).
    Devuelve {ancho, alto, fps, desde, cuadros, duracion, capas, puntos, avisos}. ErrorLottie si no se puede usar."""
    if not isinstance(datos, dict) or not isinstance(datos.get("layers"), list) or "fr" not in datos or "op" not in datos:
        raise ErrorLottie("Ese archivo no es una animación Lottie.", "sin layers, fr u op")
    for k in ("meta", "metadata", "markers", "slots"):        # notas de quien la hizo: no se dibujan
        datos.pop(k, None)
    _recorrer(datos)
    ancho = _numero(datos.get("w"), "ancho", 1, MAX_LADO)
    alto = _numero(datos.get("h"), "alto", 1, MAX_LADO)
    fps = float(_numero(datos["fr"], "cuadros por segundo", 0.1, MAX_FPS))
    desde = _numero(datos.setdefault("ip", 0), "comienzo", -1e9, 1e9)
    hasta = _numero(datos["op"], "final", -1e9, 1e9)
    if hasta <= desde:
        raise _danada("termina antes de empezar")
    if (hasta - desde) / fps > MAX_MINUTOS * 60:
        raise ErrorLottie("La animación es demasiado larga (hasta %d minutos)." % MAX_MINUTOS, "duración")
    if not datos["layers"]:
        raise _danada("no tiene ninguna capa")

    avisos = set()
    assets = _lista(datos.get("assets") or [], "archivos")
    composiciones = {}
    for a in assets:
        a = _dicc(a, "archivo")
        i = a.get("id")
        if "layers" in a and isinstance(i, (str, int, float)) and not isinstance(i, bool):
            composiciones.setdefault((type(i) is str, i), a)       # como lottie-web: vale la primera con ese nombre
    _revisar_fuentes(datos)
    letras = _letras_incluidas(datos, avisos)

    # las composiciones que se usan, de adentro hacia afuera; una que se contiene a sí misma nunca termina
    def clave(ref):
        k = (type(ref) is str, ref)
        if k not in composiciones:
            raise _danada("una composición que no está: %.40r" % (ref,))
        return k

    propios, hechas, pila = {}, {}, [None]
    while pila:
        k = pila[-1]
        if k in hechas:
            pila.pop()
            continue
        if k not in propios:
            propios[k] = p = _peso_capas(datos["layers"] if k is None else composiciones[k]["layers"], avisos, letras, (desde, hasta))
            p["hijas"] = [clave(h) for h in p["hijas"]]
            for h in set(p["hijas"]):
                if h in propios and h not in hechas:
                    raise _danada("una composición que se contiene a sí misma")
                if h not in hechas:
                    pila.append(h)
        else:
            hechas[k] = _sumar(propios[k], hechas)
            pila.pop()

    # los archivos: quedan las composiciones y las imágenes que se usan; el resto no llega a la página
    usadas = set()
    for k in hechas:
        for c in datos["layers"] if k is None else composiciones[k]["layers"]:
            if c.get("ty") == 2:
                if not isinstance(c.get("refId"), (str, int, float)):
                    raise _danada("una imagen sin nombre")
                usadas.add((type(c["refId"]) is str, c["refId"]))
    quedan, pixeles, imagenes = [], 0, set()
    for a in assets:
        i = a.get("id")
        k = (type(i) is str, i) if isinstance(i, (str, int, float)) else None
        if k is not None and k != (False, None) and composiciones.get(k) is a and k in hechas:
            quedan.append(a)
        elif k in usadas and k not in imagenes and "layers" not in a:
            if a.get("t") not in (None, "seq", 2):
                raise _de_afuera("archivo de tipo %.20r" % (a.get("t"),))
            pixeles = _imagen(a, pixeles)
            imagenes.add(k)
            quedan.append(a)
    if usadas - imagenes:
        raise _danada("una imagen que no está")
    datos["assets"] = quedan

    total = hechas[None]
    return {"ancho": int(math.ceil(ancho)), "alto": int(math.ceil(alto)), "fps": fps, "desde": desde, "cuadros": int(math.ceil(hasta - desde)),
            "duracion": (hasta - desde) / fps, "capas": int(total["capas"]), "puntos": int(total["puntos"]), "avisos": _avisos(avisos)}


def _avisos(cuales):
    out = []
    if "efectos" in cuales:
        out.append("La animación tiene efectos o capas 3D que Moviola no dibuja: puede verse distinta del original.")
    if "sonido" in cuales:
        out.append("La animación trae sonido: Moviola usa solo la imagen.")
    return out


def cargar(ruta):
    """Lee y revisa un archivo. Devuelve lo de `revisar` más `nombre` y `texto`, el JSON que se le da a la página."""
    datos = leer(ruta)
    try:
        info = revisar(datos)
    except (RecursionError, KeyError, TypeError, AttributeError, IndexError, OverflowError) as e:
        raise _danada("inesperado: %r" % e)              # una forma que no previmos: tampoco pasa
    info["nombre"] = os.path.splitext(os.path.basename(ruta))[0]
    info["texto"] = json.dumps(datos, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    return info
