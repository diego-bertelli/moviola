# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El historial de deshacer (motor/proyecto.py), contra copias completas hechas aparte.

1. 500 ediciones al azar, de todos los tipos (cortar, mover, efectos, claves, transiciones, velocidad, subtítulos, palabras,
   objetos seguidos…), con deshacer y rehacer intercalados. Después de cada paso, el proyecto tiene que ser idéntico a la copia
   completa que le corresponde. Al final se deshace todo y se rehace todo, comparando en cada paso.
2. Una edición que falla no cambia nada.
3. El tope de pasos (200) y el tope de memoria: con un tope chico se borran los pasos más viejos y lo que queda se deshace bien.
4. Lo que se guarda por paso: un corte no vuelve a copiar la transcripción.

Uso:  python -I pruebas/prueba_historial.py [semilla]
"""

import json
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)

from motor import proyecto as proyecto_mod  # noqa: E402
from motor import efectos as fx  # noqa: E402
from motor.proyecto import Proyecto, ErrorEdicion  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def foto(p):
    """Todo lo que deshacer tiene que devolver, como texto (la comparación más estricta: 1 y 1.0 o True no son lo mismo)."""
    return json.dumps({"pistas": p.pistas, "n": p._n, "salida": p.salida, "subtitulos": p.subtitulos, "objetos": p.objetos},
                      sort_keys=True)


def armar(frases=40, por_frase=6, duracion=120.0):
    p = Proyecto()
    v = p.agregar_fuente("C:/x/video.mp4", "video", duracion, pistas_audio=2)
    p.agregar_fuente("C:/x/otro.mp4", "video", 30.0, pistas_audio=1)
    p.agregar_fuente("C:/x/musica.mp3", "audio", 60.0, pistas_audio=1)
    p.nuevo_desde_fuente(v)
    transcripcion(p, frases, por_frase)
    p._deshacer, p._rehacer = [], []
    return p


def transcripcion(p, frases, por_frase):
    dur = p.duracion()
    pals, fr = [], []
    paso = dur / float(frases * por_frase + 1)
    t = 0.0
    for i in range(frases):
        idx = []
        for j in range(por_frase):
            pals.append({"texto": "palabra%d" % len(pals), "inicio": round(t, 3), "fin": round(t + paso * 0.8, 3)})
            idx.append(len(pals) - 1)
            t += paso
        fr.append({"inicio": pals[idx[0]]["inicio"], "fin": pals[idx[-1]]["fin"], "texto": " ".join(pals[k]["texto"] for k in idx),
                   "palabras": idx})
    p.subtitulos_poner(fr, pals)


def clips(p, tipo=None):
    return [c for q in p.pistas if tipo is None or q["tipo"] == tipo for c in q["clips"]]


def con_efectos(p):
    return [(c, e) for c in clips(p) for e in c.get("efectos", [])]


def operacion(p, az):
    """Una edición al azar con argumentos que tienen sentido para el proyecto de ese momento (puede fallar: eso también se prueba)."""
    dur = max(0.5, p.duracion())
    t = lambda: round(az.uniform(0, dur), 3)          # noqa: E731
    todos = clips(p) or [{"id": "c0", "grupo": "g0"}]
    c = az.choice(todos)
    grupos = sorted({x.get("grupo") for x in todos if x.get("grupo")}) or ["g0"]
    g = az.choice(grupos)
    pistas = [q["id"] for q in p.pistas] or ["A1"]
    frases = p.subtitulos["frases"]
    pals = p.subtitulos["palabras"]
    efs = con_efectos(p)
    fuentes = list(p.fuentes)
    opciones = [
        ("dividir", lambda: (t(),)),
        ("dividir_varios", lambda: (sorted(t() for _ in range(az.randint(1, 4))),)),
        ("borrar_rango", lambda: (lambda a: (a, round(a + az.uniform(0.2, 4), 3)))(t())),
        ("borrar_rangos", lambda: ([sorted([t(), t()]) for _ in range(az.randint(1, 3))],)),
        ("recortar_a", lambda: (lambda a: (a, round(min(dur, a + az.uniform(3, 60)), 3)))(round(az.uniform(0, dur / 3), 3))),
        ("eliminar_clip", lambda: (c["id"],)),
        ("mover_clip", lambda: (c["id"], t())),
        ("mover_grupo", lambda: (g, t())),
        ("volumen", lambda: (c["id"], round(az.uniform(0, 2), 2))),
        ("fade", lambda: (c["id"], az.choice(["in", "out"]), round(az.uniform(0, 2), 2))),
        ("fade_grupo", lambda: (g, az.choice(["in", "out"]), round(az.uniform(0, 2), 2))),
        ("velocidad", lambda: (g, az.choice([0.5, 0.75, 1.0, 1.5, 2.0]))),
        ("reversa", lambda: (g, az.random() < 0.5)),
        ("repetir_grupo", lambda: (g, az.randint(1, 2))),
        ("desenlazar", lambda: (g,)),
        ("silenciar", lambda: (az.choice(pistas), az.random() < 0.5)),
        ("ducking", lambda: (az.choice(pistas), az.random() < 0.7, az.randint(3, 20))),
        ("agregar_audio", lambda: (az.choice(fuentes), t())),
        ("insertar_fuente", lambda: (az.choice(fuentes), t())),
        ("colocar_audio", lambda: (c["id"], t())),
        ("cambiar_pista_audio", lambda: (c["id"], az.randint(0, 1))),
        ("recortar_borde", lambda: (g, az.choice(["inicio", "fin"]), t())),
        ("poner_transicion", lambda: (g, az.choice(list(fx.TRANSICIONES)), round(az.uniform(0.1, 2), 2))),
        ("quitar_transicion", lambda: (g,)),
        ("agregar_efecto", lambda: (c["id"], az.choice(list(fx.EFECTOS)))),
        ("subtitulo_agregar", lambda: (lambda a: (a, round(a + az.uniform(0.3, 3), 3), "frase nueva %d" % az.randint(0, 999)))(t())),
        ("subtitulos_estilo", lambda: ({"tamano": az.randint(20, 80)},)),
        ("palabras_acortar_pausas", lambda: (round(az.uniform(0.3, 1.5), 2), round(az.uniform(0.1, 0.3), 2))),
        ("objeto_poner", lambda: ("s1", {"s": 1.0, "puntos": [[0.5, 0.5, 1]]},
                                  [[round(k * 0.5, 2), 0.1, 0.1, 0.4, 0.4] for k in range(az.randint(1, 30))], 10)),
    ]
    if efs:
        ce, e = az.choice(efs)
        opciones += [
            ("quitar_efecto", lambda: (ce["id"], e["id"])),
            ("activar_efecto", lambda: (ce["id"], e["id"], az.random() < 0.5)),
            ("mover_efecto", lambda: (ce["id"], e["id"], az.choice([-1, 1]))),
            ("cambiar_efecto", lambda: (ce["id"], e["id"], {k: v for k, v in e.get("params", {}).items()})),
            ("claves_borrar", lambda: (ce["id"], e["id"])),
        ]
        numericos = [k for k, v in e.get("params", {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if numericos:
            prm = az.choice(numericos)
            opciones += [("clave_poner", lambda: (ce["id"], e["id"], prm, t(), e["params"][prm]))]
    if frases:
        f = az.choice(frases)
        opciones += [
            ("subtitulo_cambiar", lambda: (f["id"], {"texto": "cambiada %d" % az.randint(0, 999)})),
            ("subtitulo_quitar", lambda: (f["id"],)),
        ]
        if az.random() < 0.05:
            opciones += [("subtitulos_borrar", lambda: ())]
    if pals:
        w = az.choice(pals)
        opciones += [
            ("palabra_cambiar", lambda: (w["id"], "otra%d" % az.randint(0, 99))),
            ("palabras_borrar", lambda: (sorted({az.choice(pals)["id"] for _ in range(az.randint(1, 4))}),)),
        ]
    if p.objetos:
        oid = az.choice(sorted(p.objetos))
        opciones += [("objeto_nombre", lambda: (oid, "objeto %d" % az.randint(0, 99))), ("objeto_quitar", lambda: (oid,))]
    nombre, argumentos = az.choice(opciones)
    return nombre, argumentos()


def al_azar(semilla, n=500):
    print("=== 1. %d ediciones al azar (semilla %d) ===" % (n, semilla))
    az = random.Random(semilla)
    p = armar()
    refs = [foto(p)]          # refs[i]: el proyecto después de i pasos; pos: dónde está el proyecto ahora
    pos = 0
    hechas = fallidas = deshechas = rehechas = 0
    mal = []
    tipos = set()
    for i in range(n):
        r = az.random()
        if r < 0.12 and p.puede_deshacer():
            p.deshacer()
            pos -= 1
            deshechas += 1
            if foto(p) != refs[pos]:
                mal.append("paso %d: deshacer" % i)
            continue
        if r < 0.18 and p.puede_rehacer():
            p.rehacer()
            pos += 1
            rehechas += 1
            if foto(p) != refs[pos]:
                mal.append("paso %d: rehacer" % i)
            continue
        nombre, args = operacion(p, az)
        antes = foto(p)
        try:
            getattr(p, nombre)(*args)
        except (ErrorEdicion, ValueError, TypeError, KeyError):
            fallidas += 1
            if foto(p) != antes:
                mal.append("paso %d: %s falló y cambió el proyecto" % (i, nombre))
            continue
        hechas += 1
        tipos.add(nombre)
        ahora = foto(p)
        if ahora == antes:
            # una edición que no cambió nada igual queda como paso (así era antes también): la referencia es la misma
            pass
        refs = refs[:pos + 1] + [ahora]
        pos += 1
        if len(refs) > proyecto_mod.HISTORIAL_MAX + 1:      # el historial guarda hasta HISTORIAL_MAX pasos para atrás
            quitar = len(refs) - (proyecto_mod.HISTORIAL_MAX + 1)
            refs = refs[quitar:]
            pos -= quitar
        problemas = p.validar()
        if problemas:
            mal.append("paso %d: %s dejó el proyecto inválido: %s" % (i, nombre, problemas[:2]))
    print("      hechas %d, fallidas %d, deshechas %d, rehechas %d, %d tipos de edición" % (hechas, fallidas, deshechas, rehechas, len(tipos)))
    ok(not mal, "cada paso es idéntico a su copia completa (también al deshacer y rehacer en el medio)", "; ".join(mal[:3]))
    ok(len(tipos) >= 25, "se probaron muchos tipos de edición", ", ".join(sorted(tipos)))

    # deshacer todo y rehacer todo
    mal = []
    pasos = 0
    while p.puede_deshacer():
        p.deshacer()
        pos -= 1
        pasos += 1
        if pos < 0 or foto(p) != refs[pos]:
            mal.append("deshacer %d" % pasos)
            break
    ok(not mal and pos == 0, "deshacer todo: cada paso coincide (%d pasos)" % pasos, "; ".join(mal))
    while p.puede_rehacer():
        p.rehacer()
        pos += 1
        if foto(p) != refs[pos]:
            mal.append("rehacer hasta %d" % pos)
            break
    ok(not mal and pos == len(refs) - 1, "rehacer todo: cada paso coincide y termina en el último", "; ".join(mal))
    return p


def tope_de_memoria():
    print("=== 3. el tope de pasos y el de memoria ===")
    p = armar()
    for i in range(proyecto_mod.HISTORIAL_MAX + 30):
        p.volumen(clips(p, "audio")[0]["id"], round(0.5 + (i % 50) / 100.0, 2))
    ok(len(p._deshacer) == proyecto_mod.HISTORIAL_MAX, "con más de %d ediciones quedan %d pasos" % (proyecto_mod.HISTORIAL_MAX, proyecto_mod.HISTORIAL_MAX),
       str(len(p._deshacer)))
    tope = getattr(proyecto_mod, "HISTORIAL_BYTES", None)
    ok(tope == 300 * 1024 * 1024, "el tope de memoria es de 300 MB", str(tope))
    if tope is None:
        return
    p = armar(frases=200, por_frase=8)
    refs = [foto(p)]
    viejo = proyecto_mod.HISTORIAL_BYTES
    proyecto_mod.HISTORIAL_BYTES = 6 * proyecto_mod._peso(p.subtitulos)        # entran unas seis copias de la transcripción
    try:
        az = random.Random(7)
        for i in range(120):
            if i % 3 == 0:
                p.palabra_cambiar(az.choice(p.subtitulos["palabras"])["id"], "w%d" % i)     # cambia la transcripción: un paso pesado
            else:
                p.dividir(round(az.uniform(1, p.duracion() - 1), 3))
            refs.append(foto(p))
        peso = p.peso_historial()
        ok(peso <= proyecto_mod.HISTORIAL_BYTES, "el historial no pasa el tope", "%d <= %d" % (peso, proyecto_mod.HISTORIAL_BYTES))
        quedan = len(p._deshacer)
        ok(1 <= quedan < 120, "se borraron los pasos más viejos", "quedan %d de 120" % quedan)
        bien = True
        for k in range(quedan):
            p.deshacer()
            bien = bien and foto(p) == refs[len(refs) - 2 - k]
        ok(bien and not p.puede_deshacer(), "lo que queda se deshace bien, paso por paso")
    finally:
        proyecto_mod.HISTORIAL_BYTES = viejo


def lo_que_se_guarda():
    print("=== 4. un corte no vuelve a copiar la transcripción ===")
    p = armar(frases=200, por_frase=8)
    p.dividir(10.0)
    p.dividir(20.0)
    a, b = p._deshacer[-2], p._deshacer[-1]
    ok(a["subtitulos"] is b["subtitulos"], "dos cortes seguidos comparten la misma copia de los subtítulos")
    ok(a["pistas"] is not b["pistas"], "y cada uno tiene su copia de los clips")
    p.palabra_cambiar(p.subtitulos["palabras"][0]["id"], "nueva")
    p.dividir(30.0)
    ok(p._deshacer[-1]["subtitulos"] is not b["subtitulos"], "después de cambiar una palabra, el paso siguiente tiene otra copia")
    # cambiar el proyecto por fuera de una edición (como hace quitar un archivo) tampoco engaña al historial
    p.subtitulos["frases"][0]["texto"] = "cambiada por fuera"
    p.dividir(40.0)
    ok(p._deshacer[-1]["subtitulos"]["frases"][0]["texto"] == "cambiada por fuera", "un cambio hecho por fuera de una edición se ve en el paso siguiente")
    p.deshacer()
    ok(p.subtitulos["frases"][0]["texto"] == "cambiada por fuera", "y deshacer vuelve a él")
    p2 = armar()
    p2.dividir(5.0)
    p2.deshacer()
    p2.subtitulos["frases"][0]["texto"] = "toco lo vivo"
    ok(p2._rehacer[-1]["subtitulos"]["frases"][0]["texto"] != "toco lo vivo", "cambiar el proyecto vivo no cambia lo guardado en el historial")


def main():
    semilla = int(sys.argv[1]) if len(sys.argv) > 1 else 20261204
    al_azar(semilla)
    al_azar(semilla + 1)
    print("=== 2. lo de siempre: una edición que falla no cambia nada (ya mirado en cada paso de 1) ===")
    tope_de_memoria()
    lo_que_se_guarda()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
