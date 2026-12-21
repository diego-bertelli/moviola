# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Keyframes (claves): un parámetro que cambia con el tiempo. Python puro, sin ffmpeg ni interfaz.

Una lista de claves es [[s, valor], ...] ordenada por s, con s en SEGUNDOS DE LA FUENTE del clip (como `desde`/`hasta`). Así
una clave queda pegada a un momento del video: cortar el clip, recortarle un borde o cambiarle la velocidad no la corre.
Entre dos claves el valor va en línea recta; antes de la primera y después de la última se queda en el de la punta.

Una clave puede llevar un tercer dato, la CURVA con la que el valor va desde ella hasta la siguiente: [s, valor, "suave"].
Sin tercer dato es la recta de siempre (y así se guarda: una lista sin curvas es igual a la de antes). Las curvas son cinco
y fijas (ver CURVAS y `avance`). La de la última clave no hace nada, pero se conserva: empieza a valer si después se agrega
otra clave más adelante.

Dónde se guardan:
  efecto   e["claves"] = {id_del_parametro: lista}   (solo los parámetros con "animable": True en motor/efectos.py)
  clip     c["claves"] = {"volumen": lista}           (solo clips de audio)
Si un parámetro tiene claves, su valor fijo no se usa al exportar.

Al exportar, la lista se vuelve una expresión de FFmpeg en función de una variable de tiempo (ver `expresion`).

La misma cuenta está en tres lados y tiene que dar lo mismo: `valor_en` (acá), `valorEnClaves` (web/claves.js, la vista
previa) y `expresion` (lo que evalúa FFmpeg al exportar). pruebas/prueba_claves_curvas.py compara las tres.
"""

import math

MAX_CLAVES = 500          # por parámetro
JUNTAR = 0.002            # dos claves a menos de esto (segundos) son la misma

# Las curvas: cómo avanza el valor entre una clave y la siguiente. "recta" no se guarda (es no tener curva).
CURVAS = ("recta", "entra", "sale", "suave", "resorte")
# El resorte: llega al valor a un quinto del camino, se pasa un 18 % y vuelve con un rebote chico. Las dos constantes van
# con estos mismos decimales en web/claves.js y en la expresión de FFmpeg (RESORTE_GIRO es 2,5 × pi con seis decimales).
RESORTE_FRENO = 3.5
RESORTE_GIRO = 7.853982


class ErrorClaves(ValueError):
    """Un pedido de claves que no se puede cumplir; el mensaje se le muestra a la persona."""


def _numero(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def curva_de(clave):
    """La curva con la que el valor sale de esta clave hacia la siguiente."""
    return clave[2] if len(clave) > 2 else "recta"


def tiene_curvas(lista):
    """Si alguna clave de la lista lleva una curva (que no sea la recta)."""
    return any(len(p) > 2 for p in (lista or []))


def avance(curva, w):
    """Cuánto del camino entre dos claves va hecho (0 en la primera, 1 en la segunda) cuando pasó la fracción w del tiempo.
    Solo el resorte se sale de 0..1 (se pasa y vuelve)."""
    if curva == "entra":                       # suave al empezar
        return w * w
    if curva == "sale":                        # suave al terminar
        return w * (2.0 - w)
    if curva == "suave":                       # suave en las dos puntas
        return w * w * (3.0 - 2.0 * w)
    if curva == "resorte":
        return 1.0 - (1.0 - w) * math.exp(-RESORTE_FRENO * w) * math.cos(RESORTE_GIRO * w)
    return w


def limpiar(lista, minimo, maximo, entero=False, curvas=False):
    """Valida una lista de claves y la devuelve ordenada, con los tiempos y valores redondeados. Error si algo no sirve
    (nada se recorta en silencio). Con curvas=False una clave con curva es un error, como antes de que existieran: quien
    llama dice si ese lugar ya las acepta."""
    if not isinstance(lista, list) or len(lista) > MAX_CLAVES:
        raise ErrorClaves("La lista de claves no es válida (hasta %d por ajuste)." % MAX_CLAVES)
    out = []
    for par in lista:
        largo = len(par) if isinstance(par, (list, tuple)) else 0
        if largo not in ((2, 3) if curvas else (2,)) or not _numero(par[0]) or not _numero(par[1]):
            raise ErrorClaves("Una clave no es válida.")
        if largo == 3 and (not isinstance(par[2], str) or par[2] not in CURVAS):
            raise ErrorClaves("Una clave tiene una curva que no existe.")
        s, v = float(par[0]), float(par[1])
        if s < 0 or s > 1e6:
            raise ErrorClaves("Una clave está fuera del video.")
        if not minimo - 1e-9 <= v <= maximo + 1e-9:
            raise ErrorClaves("Una clave tiene un valor fuera de rango.")
        clave = [round(s, 4), int(round(v)) if entero else round(v, 4)]
        if largo == 3 and par[2] != "recta":
            clave.append(par[2])
        out.append(clave)
    out.sort(key=lambda p: p[0])
    for a, b in zip(out, out[1:]):
        if b[0] - a[0] < JUNTAR:
            raise ErrorClaves("Hay dos claves en el mismo lugar.")
    return out


def poner(lista, s, valor, curva=None):
    """Una lista nueva con la clave en s (si ya había una ahí, cambia su valor). La curva: None deja la que esa clave
    tenía (recta si es nueva); "recta" se la saca."""
    out = [list(p) for p in (lista or []) if abs(p[0] - s) >= JUNTAR]
    if curva is None:
        curva = next((curva_de(p) for p in (lista or []) if abs(p[0] - s) < JUNTAR), "recta")
    if curva not in CURVAS:
        raise ErrorClaves("Una clave tiene una curva que no existe.")
    clave = [round(float(s), 4), valor]
    if curva != "recta":
        clave.append(curva)
    out.append(clave)
    out.sort(key=lambda p: p[0])
    return out


def quitar(lista, s, cerca=0.02):
    """Una lista nueva sin la clave más cercana a s (si está a menos de `cerca` segundos). None si no había ninguna."""
    if not lista:
        return None
    i = min(range(len(lista)), key=lambda k: abs(lista[k][0] - s))
    if abs(lista[i][0] - s) > cerca:
        return None
    return [list(p) for k, p in enumerate(lista) if k != i]


def _recortar(v, minimo, maximo):
    if minimo is not None and v < minimo:
        return minimo
    if maximo is not None and v > maximo:
        return maximo
    return v


def valor_en(lista, s, fijo=None, minimo=None, maximo=None):
    """El valor en el segundo s de la fuente (interpolado). Sin claves, `fijo`.
    `minimo` y `maximo` son el rango del ajuste: el resorte se pasa del valor de la clave, y lo que se pase del rango se
    recorta (una opacidad no pasa de 100). Las otras curvas nunca salen de entre las dos claves."""
    if not lista:
        return fijo
    if s <= lista[0][0]:
        return lista[0][1]
    if s >= lista[-1][0]:
        return lista[-1][1]
    for p, q in zip(lista, lista[1:]):
        a, va, b, vb = p[0], p[1], q[0], q[1]
        if a <= s <= b:
            if b <= a:
                return vb
            curva = curva_de(p)
            if curva == "recta":
                return va + (vb - va) * (s - a) / (b - a)
            v = va + (vb - va) * avance(curva, (s - a) / (b - a))
            return _recortar(v, minimo, maximo) if curva == "resorte" else v
    return lista[-1][1]


def _f(x):
    t = ("%.6f" % x).rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t


def expresion(lista, variable, minimo=None, maximo=None):
    """Expresión de FFmpeg (sin comillas) que da el valor de las claves en función de `variable`, otra expresión que vale el
    segundo de la fuente en cada cuadro (o muestra). Va entre comillas simples dentro del filtro: las comas no molestan.
    Tramos anidados con if(lt(...)): para pocas claves es corta; para muchas se arma un árbol (profundidad log n),
    así ninguna expresión se vuelve inmanejable. `minimo` y `maximo`: como en `valor_en`."""
    if not lista:
        raise ErrorClaves("No hay claves.")
    u = "(%s)" % variable

    def tramo(i):                    # entre la clave i y la i+1
        a, va, b, vb = lista[i][0], lista[i][1], lista[i + 1][0], lista[i + 1][1]
        if abs(vb - va) < 1e-12 or b - a < 1e-9:
            return _f(va)
        curva = curva_de(lista[i])
        if curva == "recta":
            return "%s+%s*(%s-%s)" % (_f(va), _f((vb - va) / (b - a)), u, _f(a))
        w = "((%s-%s)/%s)" % (u, _f(a), _f(b - a))          # la fracción del tiempo entre las dos claves
        if curva == "entra":
            p = "%s*%s" % (w, w)
        elif curva == "sale":
            p = "%s*(2-%s)" % (w, w)
        elif curva == "suave":
            p = "%s*%s*(3-2*%s)" % (w, w, w)
        else:
            p = "(1-(1-%s)*exp(-%s*%s)*cos(%s*%s))" % (w, _f(RESORTE_FRENO), w, _f(RESORTE_GIRO), w)
        e = "%s+%s*%s" % (_f(va), _f(vb - va), p)
        if curva == "resorte" and (minimo is not None or maximo is not None):
            if minimo is not None and maximo is not None:
                return "clip(%s,%s,%s)" % (e, _f(minimo), _f(maximo))
            return ("max(%s,%s)" % (e, _f(minimo))) if minimo is not None else ("min(%s,%s)" % (e, _f(maximo)))
        return e

    def arbol(lo, hi):               # tramos lo..hi-1 (hi > lo)
        if hi - lo == 1:
            return tramo(lo)
        m = (lo + hi) // 2
        return "if(lt(%s,%s),%s,%s)" % (u, _f(lista[m][0]), arbol(lo, m), arbol(m, hi))

    if len(lista) == 1:
        return _f(lista[0][1])
    medio = arbol(0, len(lista) - 1)
    return "if(lt(%s,%s),%s,if(gte(%s,%s),%s,%s))" % (u, _f(lista[0][0]), _f(lista[0][1]), u, _f(lista[-1][0]),
                                                       _f(lista[-1][1]), medio)


def variable_fuente(desde, hasta, vel=1.0, reversa=False, t0=0.0, t="t"):
    """La expresión del segundo de la fuente a partir del tiempo `t` del filtro, que empieza en 0 al comienzo del clip
    (más `t0`, lo que una transición agrega antes). Al revés, el clip empieza por el final de la fuente.
    Ojo: en el exportador los efectos van ANTES de `reverse`, así que ahí la imagen todavía no está dada vuelta: el
    exportador usa reversa=False también para un clip al revés, y la clave queda pegada al cuadro de la fuente, como siempre."""
    if reversa:
        return "%s-(%s-%s)*%s" % (_f(hasta), t, _f(t0), _f(vel))
    return "%s+(%s-%s)*%s" % (_f(desde), t, _f(t0), _f(vel))


def tiene(claves):
    """True si un dict de claves tiene alguna lista con claves."""
    return isinstance(claves, dict) and any(claves.values())


def firma(claves):
    """Para comparar dos dicts de claves (el exportador une clips iguales)."""
    if not tiene(claves):
        return ()
    return tuple(sorted((k, tuple(tuple(p) for p in v)) for k, v in claves.items() if v))
