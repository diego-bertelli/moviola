# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Capítulos para YouTube: el texto que se pega en la descripción del video («0:00 Introducción», «1:23 ...»).

YouTube solo los muestra si: el primero está en 0:00, hay al menos 3 y cada uno dura 10 segundos o más. Los cortes salen de
los cambios de escena (motor/escenas.py) o de las pausas de la transcripción; el título, de las primeras palabras que se dicen
en ese capítulo (o «Parte N» si no hay transcripción). Todo en tiempos de la línea de tiempo editada.
"""

import re

LARGO_YOUTUBE = 10.0            # lo mínimo que acepta YouTube por capítulo
LARGO = (10.0, 1800.0)          # lo que se puede pedir como largo mínimo
PAUSA = 1.0                     # una pausa de la transcripción que sirve de corte
PALABRAS_TITULO = 7
LETRAS_TITULO = 60
BASES = ("escenas", "pausas")


class ErrorCapitulos(Exception):
    pass


def tiempo(t, con_horas=False):
    """0:00, 12:34 o 1:02:03, como los escribe YouTube."""
    t = int(t + 1e-6)
    h, m, s = t // 3600, t // 60 % 60, t % 60
    return "%d:%02d:%02d" % (h, m, s) if con_horas or h else "%d:%02d" % (m, s)


def pausas(frases, minimo=PAUSA):
    """Dónde empieza cada frase que viene después de un silencio de `minimo` segundos o más."""
    fr = sorted(frases, key=lambda f: f["inicio"])
    return [b["inicio"] for a, b in zip(fr, fr[1:]) if b["inicio"] - a["fin"] >= minimo]


def _titulo(frases, a, b, n):
    """Las primeras palabras que se dicen entre a y b; si no se dice nada, «Parte n»."""
    for f in sorted(frases, key=lambda f: f["inicio"]):
        if f["fin"] > a + 0.3 and f["inicio"] < b - 0.3 and f.get("texto", "").strip():
            entero = re.sub(r"\s+", " ", f["texto"]).strip()
            t = " ".join(entero.split(" ")[:PALABRAS_TITULO])
            if len(t) > LETRAS_TITULO:
                t = t[:LETRAS_TITULO].rsplit(" ", 1)[0]
            cortado = t != entero
            t = t.rstrip(" ,;:.-–—")
            return t[:1].upper() + t[1:] + ("…" if cortado else "")
    return "Parte %d" % n


def armar(cortes, duracion, frases=(), largo_min=60.0):
    """Elige, de los `cortes` posibles, los que dejan capítulos de `largo_min` segundos o más (el primero en 0 y el último también
    largo). Devuelve {'capitulos': [{inicio, titulo}], 'texto', 'valido', 'motivo'}: 'valido' dice si YouTube los va a mostrar."""
    if isinstance(largo_min, bool) or not isinstance(largo_min, (int, float)) or not LARGO[0] <= largo_min <= LARGO[1]:
        raise ErrorCapitulos("El largo mínimo de un capítulo va de %d segundos a %d minutos." % (LARGO[0], LARGO[1] // 60))
    duracion = float(duracion)
    inicios = [0.0]
    for t in sorted(float(x) for x in cortes):
        if t - inicios[-1] >= largo_min and duracion - t >= largo_min:
            inicios.append(t)
    frases = list(frases or ())
    caps = []
    for i, a in enumerate(inicios):
        b = inicios[i + 1] if i + 1 < len(inicios) else duracion
        caps.append({"inicio": round(a, 3), "titulo": _titulo(frases, a, b, i + 1)})
    horas = duracion >= 3600
    texto = "\n".join("%s %s" % (tiempo(c["inicio"], horas), c["titulo"]) for c in caps)
    motivo = None
    if duracion < 3 * LARGO_YOUTUBE:
        motivo = "El video dura menos de 30 segundos: YouTube no muestra capítulos."
    elif len(caps) < 3:
        motivo = ("%s y YouTube pide al menos 3. Bajá el largo mínimo o buscá con más sensibilidad."
                  % ("Queda 1 capítulo" if len(caps) == 1 else "Quedan %d capítulos" % len(caps)))
    return {"capitulos": caps, "texto": texto, "valido": motivo is None, "motivo": motivo}


def desde_proyecto(p, escenas=(), base="escenas", largo_min=60.0):
    """Capítulos del proyecto `p`: cortes en `escenas` (lo que encontró motor/escenas.py) o en las pausas de la transcripción."""
    if base not in BASES:
        raise ErrorCapitulos("Los capítulos se arman con los cambios de escena o con las pausas de la transcripción.")
    frases = p.subtitulos.get("frases") or []
    if base == "pausas":
        if not frases:
            raise ErrorCapitulos("Para usar las pausas, primero hay que transcribir el video (Subtítulos).")
        cortes = pausas(frases)
    else:
        cortes = list(escenas or ())
    return armar(cortes, p.duracion(), frases, largo_min)
