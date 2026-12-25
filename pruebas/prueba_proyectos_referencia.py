# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los proyectos de referencia: .moviola guardados en disco (pruebas/proyectos_referencia/) que la versión de hoy tiene que seguir abriendo.

Uso:  python -I -X utf8 pruebas/prueba_proyectos_referencia.py

Red de seguridad para cambiar el formato (curvas en las claves, varias pistas): cada proyecto se abre como lo hace la aplicación
(revisión de los datos, búsqueda de los archivos, carga, validación), se guarda y se vuelve a abrir sin perder nada, y se exporta. Lo
exportado se compara con la «huella» guardada: el número de cuadro de la fuente que sale en cada cuadro (el video de prueba lo lleva
dibujado), así que no depende del codificador ni de la computadora. Los archivos se hicieron con `proyectos_referencia/generar.py`;
si esta prueba falla, se arregla el programa, no se vuelven a generar.
"""

import copy
import json
import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "proyectos_referencia"))
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import generar  # noqa: E402
import prueba_exportar as ex  # noqa: E402
from motor import exportar  # noqa: E402
from motor.proyecto import Proyecto, buscar_archivo, revisar_datos  # noqa: E402
from motor.video import Video  # noqa: E402

CARPETA = os.path.join(AQUI, "proyectos_referencia")
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def abrir(ruta):
    """Como api/proyecto.py: leer, revisar los datos, buscar cada archivo, cargar y validar. Devuelve (proyecto, datos)."""
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    problema = revisar_datos(datos)
    if problema:
        raise AssertionError(problema)
    for f in datos["fuentes"].values():
        if not os.path.isfile(f["ruta"]):
            hallado = buscar_archivo(f, ruta)
            if not hallado:
                raise AssertionError("no aparece " + f["ruta"])
            f["ruta"] = hallado
        f["ruta"] = os.path.abspath(f["ruta"])

    def tiempos_de(f):
        with Video(f["ruta"]) as v:
            return v.tabla_tiempos()

    return Proyecto.cargar_dict(datos, tiempos_de), datos


def sin_rutas(d):
    """El proyecto sin lo que cambia de una computadora a otra (rutas) ni lo que es del momento (historial)."""
    d = copy.deepcopy(d)
    for k in ("puede_deshacer", "puede_rehacer", "subtitulos_desactualizados"):
        d.pop(k, None)
    for f in d["fuentes"].values():
        f.pop("ruta", None)
        f.pop("ruta_relativa", None)
        f.pop("url", None)
    return d


def main():
    trabajo = tempfile.mkdtemp(prefix="prueba-referencia-")
    try:
        generar.medios(trabajo)
        with open(os.path.join(CARPETA, "huellas.json"), encoding="utf-8") as f:
            huellas = json.load(f)
        nombres = sorted(n[:-len(".moviola")] for n in os.listdir(CARPETA) if n.endswith(".moviola"))
        ok(nombres == sorted(huellas), "cada proyecto de referencia tiene su huella (y al revés)", str(nombres))
        ok(len(nombres) >= 10, "hay al menos diez (cortes, velocidad y reversa, claves, transición, formato viejo, música, subtítulos, dos pistas, en negro, entre pistas)", str(len(nombres)))

        for nombre in nombres:
            print("=== %s ===" % nombre, flush=True)
            ruta = os.path.join(trabajo, nombre + ".moviola")
            shutil.copyfile(os.path.join(CARPETA, nombre + ".moviola"), ruta)
            h = huellas[nombre]
            try:
                p, datos = abrir(ruta)
            except Exception as e:
                ok(False, "abre", repr(e))
                continue
            ok(not p.validar(), "abre y el proyecto es válido", str(p.validar()[:3]))
            ok(abs(p.duracion() - h["duracion"]) < 0.01, "dura lo que dice la huella", "%s contra %s" % (p.duracion(), h["duracion"]))
            ok(all(c.get("velocidad") is not None and c.get("curva_in") and "efectos" in c and "reversa" in c
                   for pista in p.pistas for c in pista["clips"]), "todo clip tiene los campos de hoy (los viejos reciben su valor de siempre)")

            # guardar y volver a abrir: no se pierde ni se cambia nada (claves, efectos, transiciones)
            copia = os.path.join(trabajo, "copia-" + nombre + ".moviola")
            p.guardar(copia)
            p2, _ = abrir(copia)
            ok(sin_rutas(p.a_dict()) == sin_rutas(p2.a_dict()), "guardado y vuelto a abrir queda igual")

            # exportar y comparar con la huella
            r = exportar.exportar(p2, os.path.join(trabajo, "salida-" + nombre), "referencia")
            codigos = ex.leer_codigos(r["archivo"])
            ok(abs(len(codigos) - h["cuadros"]) <= 1, "exporta la cantidad de cuadros de la huella", "%d contra %d" % (len(codigos), h["cuadros"]))
            ini, fin = h.get("ignorar", [0, 0])
            malos = [i for i, (a, b) in enumerate(zip(codigos, h["codigos"])) if a != b and not ini <= i < fin]
            ok(not malos, "cada cuadro exportado sale del cuadro de la fuente que dice la huella", "primeros distintos: %s" % malos[:5])

            if nombre == "claves":
                clip = p.pistas[0]["clips"][0]
                e = clip["efectos"][0]
                ok(e["claves"]["brillo"] == [[0.0, 0.0], [2.0, 0.1], [4.0, -0.1]], "las claves del brillo están como se guardaron", str(e["claves"]))
                ok(abs(p.valor_animado(clip["id"], e["id"], "brillo", 1.0) - 0.05) < 1e-6, "entre dos claves el brillo va en línea recta (0,05 a 1 s)")
                ok(abs(p.valor_animado(clip["id"], e["id"], "brillo", 3.0) - 0.0) < 1e-6, "y sigue hasta la siguiente (0 a 3 s)")
                audio = next(c for pista in p.pistas if pista["tipo"] == "audio" for c in pista["clips"] if c.get("claves"))
                ok(audio["claves"]["volumen"] == [[0.0, 1.0], [3.0, 0.2]], "las claves del volumen del audio extra", str(audio.get("claves")))
            if nombre == "transicion":
                ok(any(c.get("transicion") for c in p.pistas[0]["clips"]), "la transición sigue puesta")
            if nombre == "velocidad-reversa":
                clips = p.pistas[0]["clips"]
                ok(clips[0]["velocidad"] == 2.0 and clips[1]["reversa"] is True, "la velocidad doble y la reversa siguen puestas")
            if nombre == "musica":
                extras = [pista for pista in p.pistas if pista["tipo"] == "audio" and pista["id"] != "A1"]
                con_ducking = [pista for pista in extras if (pista.get("ducking") or {}).get("activo")]
                ok(len(extras) == 2 and len(con_ducking) == 1 and con_ducking[0]["ducking"]["reduccion"] == 15,
                   "las dos pistas de sonido extra siguen ahí, y la música sigue bajando 15 dB cuando habla el video", str([(x["id"], x.get("ducking")) for x in extras]))
                clips = [c for pista in extras for c in pista["clips"]]
                ok(any(c["fade_out"] == 1.0 and c["curva_out"] == "log" for c in clips) and any(c["volumen"] == 0.0 for c in clips)
                   and any(e["tipo"] == "compresor" for c in clips for e in c["efectos"]),
                   "con sus fundidos, su tramo mudo y su efecto", str([(c["volumen"], c["fade_in"], c["fade_out"]) for c in clips]))
            if nombre == "subtitulos":
                sub = p.subtitulos
                ok([f["texto"] for f in sub["frases"]] == ["Hola, ¿qué tal?", "Segunda frase"] and len(sub["palabras"]) == 5
                   and [len(f.get("palabras") or []) for f in sub["frases"]] == [3, 2], "las frases siguen con sus palabras medidas", str(sub["frases"])[:120])
                ok(sub["estilo"]["karaoke"] is True and sub["estilo"]["posicion"] == "arriba" and sub["estilo"]["color"] == "amarillo"
                   and not p.subtitulos_desactualizados(), "con su estilo, y al día con el montaje", str(sub["estilo"])[:120])
                ok(len(p.objetos) == 1 and next(iter(p.objetos.values()))["nombre"] == "La pelota" and len(next(iter(p.objetos.values()))["pista"]) == 3,
                   "el objeto seguido sigue ahí, con su recorrido", str(list(p.objetos)))
                ok(len(p.ritmo) == 1 and next(iter(p.ritmo.values()))["marcas"] == [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5], "y las marcas de ritmo", str(p.ritmo)[:120])
            if nombre == "dos-pistas":
                rec = h["recuadro"]
                x0, y0, w, alto = rec["caja"]
                adentro = ex.leer_codigos(r["archivo"], lambda x, y: (x0 + x * w / 640.0, y0 + y * alto / 360.0))[rec["desde"]:rec["hasta"]]
                ok(adentro == rec["codigos"] and adentro == list(range(60)), "en el recuadro de arriba se ven, cuadro por cuadro, los primeros 60 cuadros de la fuente, como dice la huella",
                   "primeros distintos: %s" % [i for i, (a, b) in enumerate(zip(adentro, rec["codigos"])) if a != b][:5])
                arriba = p.pistas_de_arriba()
                ok(datos["version"] == 4 and [x["id"] for x in arriba] == ["V2", "V3"], "es del formato 4, con sus dos pistas de video de arriba", str(datos["version"]))
                c2, c3 = arriba[0]["clips"][0], arriba[1]["clips"][0]
                ok(c2["capa"]["params"]["modo"] == "recuadro" and c2["capa"]["params"]["tamano"] == 40 and c2["fade_out"] == 0.5 and "claves" not in c2["capa"],
                   "el clip de V2 sigue en su recuadro, con su fundido de salida", str(c2["capa"]))
                # la opacidad va de 0,3 a 1 con la curva «suave»: a un cuarto del tramo lleva hecho 0,15625 del camino (con la recta, 0,25)
                ok(sorted(c3["capa"]["claves"]) == ["opacidad", "x"] and abs(p.valor_animado(c3["id"], "capa", "opacidad", 2.25) - 0.409375) < 1e-6
                   and abs(p.valor_animado(c3["id"], "capa", "x", 3.75) - 85.0) < 1e-6, "y el de V3, con sus claves de opacidad (con su curva) y de lugar", str(c3["capa"].get("claves")))
                ok(all(any(pista["tipo"] == "audio" and pista["id"] != "A1" and any(c["grupo"] == cv["grupo"] for c in pista["clips"]) for pista in p.pistas) for cv in (c2, c3)),
                   "cada uno con su sonido enlazado en una pista de audio extra")
            if nombre == "en-negro":
                ok(datos["version"] == 5 and p.huecos() == [(1.0, 3.0), (4.0, 5.0)], "es del formato 5, con sus dos huecos en la pista principal", "%s %s" % (datos["version"], p.huecos()))
                ok(h["codigos"] == list(range(60)) + [0] * 30 + list(range(90, 120)) + [0] * 30 + list(range(150, 180)),
                   "(la huella: de 1 a 2 se ve el clip que pasó a V2; de 2 a 3 y de 4 a 5, negro)")
                a1 = [(c["inicio"], p.fin(c)) for c in p.pista("A1")["clips"]]
                ok((1.0, 2.0) not in a1 and (2.0, 3.0) not in a1 and (4.0, 5.0) in a1 and [(c["inicio"], p.fin(c)) for x in p.pistas_de_voz() for c in x["clips"]] == [(1.0, 2.0)],
                   "el sonido del que pasó arriba fue a otra pista, el del primer hueco se fue y el del segundo sigue", str(a1))
            if nombre == "entre-pistas":
                rec = h["recuadro"]
                x0, y0, w, alto = rec["caja"]
                adentro = ex.leer_codigos(r["archivo"], lambda x, y: (x0 + x * w / 640.0, y0 + y * alto / 360.0))[rec["desde"]:rec["hasta"]]
                ok(adentro == rec["codigos"] == list(range(30, 90)), "entre las dos transiciones se ve entero, cuadro por cuadro, como dice la huella", str(adentro[:5]))
                c = p.pista("V2")["clips"][0]
                ok(datos["version"] == 5 and not p.huecos() and c["transicion"] == {"tipo": "circulo", "duracion": 1.0} and c["transicion_salida"] == {"tipo": "fundido_negro", "duracion": 0.5},
                   "es del formato 5 por sus transiciones, la de entrada y la de salida", "%s %s %s" % (datos["version"], c.get("transicion"), c.get("transicion_salida")))
            if nombre == "cortes-formato-viejo":
                ok(all("velocidad" not in c for pista in datos["pistas"] for c in pista["clips"]), "(el archivo de verdad no trae los campos nuevos)")
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)

    print()
    if fallos:
        print("FALLARON %d:" % len(fallos))
        for f in fallos:
            print("  -", f)
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
