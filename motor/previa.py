# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La vista previa corta: unos segundos desde el cursor, renderizados como van a salir al exportar. Python puro, sin ffmpeg.

`recortar(p, t)` arma una COPIA del proyecto con solo el tramo que hace falta, y la exporta el exportador de siempre. Para que la
muestra no mienta:
  - el tramo se agranda hasta que ningún corte caiga adentro de un fundido ni de una transición (partidos se verían distinto);
  - lo que depende del tiempo DENTRO del clip (textos y logos con «desde/hasta», el zoom lento) se acuerda de cuánto se le sacó
    adelante, en las claves `_antes`, `_antes_zoom` y `_largo_zoom` del clip (solo existen en la copia);
  - las claves (keyframes) van en segundos de la fuente: quedan igual solas;
  - el tamaño y los cuadros por segundo salen del primer clip del proyecto ENTERO, no del primero del tramo.
"""

from motor.exportar import _fusionar

SEGUNDOS = 5.0


def _zonas(p):
    """Los tramos de la línea de tiempo donde un corte cambiaría cómo se ve: fundidos y transiciones de todas las pistas."""
    for pista in p.pistas:
        for c in pista["clips"]:
            ini, fin = c["inicio"], p.fin(c)
            if c["fade_in"] > 0:
                yield ini, ini + c["fade_in"]
            if c["fade_out"] > 0:
                yield fin - c["fade_out"], fin
            tr = c.get("transicion")
            if tr:
                yield ini - tr["duracion"] / 2.0, ini + tr["duracion"] / 2.0


def _ventana(p, a, b):
    zonas = list(_zonas(p))
    cambio = True
    while cambio:
        cambio = False
        for lo, hi in zonas:
            if lo + 1e-3 < a < hi - 1e-3:
                a, cambio = max(0.0, lo), True
            if lo + 1e-3 < b < hi - 1e-3:
                b, cambio = hi, True
    return a, b


def recortar(p, t, segundos=SEGUNDOS):
    """(copia, referencia, desde, hasta): la copia recortada, el clip que da tamaño y cuadros por segundo, y dónde empieza y
    termina lo pedido DENTRO de lo que se va a renderizar (segundos). ValueError si no hay video."""
    pistas_v = [x for x in p.pistas if x["tipo"] == "video" and x["clips"]]
    if not pistas_v:
        raise ValueError("Este proyecto no tiene video.")
    total = max(p.fin(c) for c in pistas_v[0]["clips"])
    referencia = dict(_fusionar(pistas_v[0]["clips"])[0])
    t = min(max(0.0, float(t)), total)
    if total - t < 1.0:                                  # al final no queda nada para ver: se muestran los últimos segundos
        t = max(0.0, total - segundos)
    fin = min(total, t + segundos)
    a, b = _ventana(p, t, fin)

    copia = p.instantanea()
    copia._dividir_en(a)
    copia._dividir_en(b)
    a, b = copia.ajustar(a), copia.ajustar(b)
    for pista, original in zip(copia.pistas, p.pistas):
        enteros = _fusionar(original["clips"], audio=original["tipo"] == "audio")
        quedan = []
        for c in pista["clips"]:
            ini, f = c["inicio"], copia.fin(c)
            if f <= a + 1e-3 or ini >= b - 1e-3:
                continue
            o = next((x for x in enteros if x["inicio"] - 1e-3 <= ini < p.fin(x) - 1e-3), None)
            if o is not None and original["tipo"] == "video":
                delante, detras = ini - o["inicio"], p.fin(o) - f
                sacado = detras if c.get("reversa") else delante        # los efectos van antes de dar vuelta la imagen
                if sacado > 1e-3:
                    tr = o.get("transicion")
                    i = enteros.index(o)
                    sig = enteros[i + 1].get("transicion") if i + 1 < len(enteros) else None
                    ext_ini = tr["duracion"] / 2.0 if tr else 0.0
                    ext_fin = sig["duracion"] / 2.0 if sig else 0.0
                    c["_antes"] = sacado
                    c["_antes_zoom"] = sacado + ext_ini
                if delante > 1e-3 or detras > 1e-3:
                    tr = o.get("transicion")
                    i = enteros.index(o)
                    sig = enteros[i + 1].get("transicion") if i + 1 < len(enteros) else None
                    c["_largo_zoom"] = (p.fin(o) - o["inicio"]) + (tr["duracion"] / 2.0 if tr else 0.0) + (sig["duracion"] / 2.0 if sig else 0.0)
            c["inicio"] = round(ini - a, 6)
            quedan.append(c)
        pista["clips"] = quedan

    subs = copia.subtitulos
    subs["frases"] = [dict(f, inicio=max(0.0, f["inicio"] - a), fin=f["fin"] - a) for f in subs.get("frases", [])
                      if f["fin"] > a and f["inicio"] < b]
    subs["palabras"] = [dict(w, inicio=w["inicio"] - a, fin=w["fin"] - a) for w in subs.get("palabras", [])]
    return copia, referencia, max(0.0, t - a), max(0.0, fin - a)
