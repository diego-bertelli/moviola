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
  - el tamaño y los cuadros por segundo salen del primer clip del proyecto ENTERO, no del primero del tramo;
  - con video en las pistas de arriba (un video encima de otro) la muestra se compone igual que la exportación: la copia
    lleva en `muestra_de_capas` cuánto dura, porque el tramo puede no tener ningún clip (el negro que queda entre el final
    de la pista principal y un clip de arriba que está más adelante). Lo mismo con un hueco en la pista principal.
"""

from fractions import Fraction

from motor import efectos, exportar, proxy
from motor.exportar import _fusionar
from motor.proyecto import hay_huecos

SEGUNDOS = 5.0
SEGUNDOS_AUDIO = 10.0     # sin imagen, armarla cuesta poco, y con cinco segundos casi no da para juzgar un sonido


def _zonas(p):
    """Los tramos de la línea de tiempo donde un corte cambiaría cómo se ve: fundidos y transiciones de todas las pistas."""
    for pista in p.pistas:
        for c in pista["clips"]:
            ini, fin = c["inicio"], p.fin(c)
            if c["fade_in"] > 0:
                yield ini, ini + c["fade_in"]
            if c["fade_out"] > 0:
                yield fin - c["fade_out"], fin
            tr, sale = c.get("transicion"), c.get("transicion_salida")
            if tr and p.es_de_arriba(pista):             # la de un video de encima va entera adentro del clip
                yield ini, ini + tr["duracion"]
            elif tr:
                yield ini - tr["duracion"] / 2.0, ini + tr["duracion"] / 2.0
            if sale:
                yield fin - sale["duracion"], fin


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


# Lo que tarda cada efecto de IA, medido en una Ryzen 5 5600GT con una RX 6500 XT (la imagen, sobre 640x360).
# Es el punto de partida para avisar: cada computadora lo corrige con lo que le tardan sus propias vistas previas.
IA_LENTA_POR_MP = 0.05          # por cuadro de salida y por megapixel
IA_POR_CUADRO = {"quitar_fondo_ia": 0.105, "difuminar_caras": 0.012, "difuminar_objeto": 0.02}
# la voz, por segundo de audio: separar carga primero un modelo grande (una vez por exportacion)
IA_SEPARAR_ARRANQUE = 6.5
IA_SEPARAR_POR_S = 0.55
IA_LIMPIAR_POR_S = 0.065
# «Mejorar la resolucion (IA)» no va en la muestra (decision de Diego): a 540 de alto casi no se ve y tarda minutos u horas


def estimar_ia(copia):
    """Segundos (en la computadora de referencia) que agregan los efectos de IA de la muestra; 0 si no tiene ninguno."""
    total, fuentes, separa = 0.0, {}, False
    for pista in copia.pistas:
        for c in pista["clips"]:
            activos = [e for e in c.get("efectos", []) if e.get("activo", True)]
            tipos = {e["tipo"] for e in activos}
            largo, vel = copia.fin(c) - c["inicio"], c.get("velocidad", 1.0)
            # la voz se prepara sobre el tramo de la fuente (con medio segundo de colchon), antes de cambiarle la velocidad
            if "separar_voz" in tipos:
                separa = True
                total += (largo * vel + 0.6) * IA_SEPARAR_POR_S
            if "limpiar_voz" in tipos:
                total += (largo * vel + 0.6) * IA_LIMPIAR_POR_S
            if pista["tipo"] != "video":
                continue
            por_cuadro = sum(IA_POR_CUADRO.get(e["tipo"], 0.0) for e in activos
                             if efectos.es_caras(e["tipo"]) and not efectos.es_neutro(e["tipo"], e["params"]))
            lenta = c.get("interpolar") == "ia" and vel < 1.0
            if not (lenta or por_cuadro):
                continue
            fid = c["fuente"]
            if fid not in fuentes:
                try:
                    v = proxy.sondear(copia.fuentes[fid]["ruta"])["video"]
                    fuentes[fid] = (float(Fraction(exportar.fps_de_salida(v))), int(v.get("width") or 0) * int(v.get("height") or 0) / 1e6)
                except Exception:                       # un archivo que no está: el exportador lo va a decir
                    fuentes[fid] = (30.0, 2.0)
            fps, mp = fuentes[fid]
            if lenta:
                total += largo * fps * mp * IA_LENTA_POR_MP
            total += largo * fps * por_cuadro
    return total + (IA_SEPARAR_ARRANQUE if separa else 0.0)


def _sin_agrandar(copia):
    """Saca de la COPIA los efectos que agrandan el video. Devuelve True si habia alguno activo."""
    habia = False
    for pista in copia.pistas:
        for c in pista["clips"]:
            sacar = [e for e in c.get("efectos", []) if efectos.es_preparado_video(e["tipo"])]
            if sacar:
                habia = habia or any(e.get("activo", True) for e in sacar)
                c["efectos"] = [e for e in c["efectos"] if e not in sacar]
    return habia


def recortar(p, t, segundos=None):
    """(copia, referencia, desde, hasta): la copia recortada, el clip que da tamaño y cuadros por segundo, y dónde empieza y
    termina lo pedido DENTRO de lo que se va a renderizar (segundos). En un proyecto de solo audio no hay clip de referencia
    (None) y la muestra es de SEGUNDOS_AUDIO. ValueError si no hay nada."""
    pistas_v = [x for x in p.pistas if x["tipo"] == "video" and x["clips"]]
    con_clips = [x for x in p.pistas if x["clips"]]
    if not con_clips:
        raise ValueError("No hay nada para mostrar.")
    segundos = segundos or (SEGUNDOS if pistas_v else SEGUNDOS_AUDIO)
    # las dos cosas las arma el exportador por el reloj común
    con_capas = bool(pistas_v) and (any(x["id"] != "V1" for x in pistas_v) or hay_huecos(p.pistas))
    if not pistas_v:
        total = max(p.fin(c) for x in con_clips for c in x["clips"])
        referencia = None
    elif con_capas:
        # la película dura hasta donde llegue la imagen, y manda la pista principal (o, si quedó vacía, la de más abajo con algo)
        total = max(p.fin(c) for x in pistas_v for c in x["clips"])
        referencia = dict(_fusionar(exportar._pista_de_referencia(p)["clips"])[0])
    else:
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
                    ext_ini = tr["duracion"] / 2.0 if tr else 0.0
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
    usadas = {i for f in subs["frases"] for i in f.get("palabras") or []}        # cada frase busca las suyas por su numero
    subs["palabras"] = [dict(w, inicio=w["inicio"] - a, fin=w["fin"] - a) for w in subs.get("palabras", []) if w["id"] in usadas]
    copia.sin_agrandar = _sin_agrandar(copia)
    if con_capas:
        copia.muestra_de_capas = round(b - a, 6)
    return copia, referencia, max(0.0, t - a), max(0.0, fin - a)
