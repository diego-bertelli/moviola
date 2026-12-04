# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Traducir subtítulos (fase 17), sin ventana.

Con un traductor de mentira (pruebas/falso_traducir.py: pasa cada palabra a mayúsculas y le pega el idioma) se comprueba el
armado: que las frases se junten en oraciones antes de traducir, que la traducción se reparta entre las frases sin tocar sus
tiempos, que pase por el inglés cuando no hay modelo directo, que una traducción más corta no deje frases vacías, que se
deshaga con un solo Ctrl+Z, que la API de la app traduzca en segundo plano y que avise si falta algo. También el cortador BPE
de los modelos de OPUS-MT. Al final, si están CTranslate2 y los modelos de Argos, se traduce de verdad.

Uso:  python -I pruebas/prueba_traducir.py
"""

import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import prueba_exportar as ex  # noqa: E402
from motor import subtitulos as sub  # noqa: E402
from motor import traducir as tra  # noqa: E402

FALSO = os.path.join(AQUI, "falso_traducir.py")
REGISTRO = os.path.join(ex.TMP, "traducir-registro.txt")
REALES = tra.modelos() if tra.hay_motor() else {}   # los de verdad, antes de cambiar MOVIOLA_ARGOS
os.environ[tra.ENV] = FALSO
os.environ["FALSO_TRADUCIR_REGISTRO"] = REGISTRO
fallos = []

FRASES = [(0.5, 1.8, "Hola a todos,"), (1.9, 3.2, "hoy vamos a ver cómo"), (3.3, 4.6, "se edita un video."),
          (6.0, 7.0, "Es muy fácil"), (8.5, 9.5, "y rápido")]     # la pausa de 1,5 s corta la segunda oración


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def registro():
    if not os.path.isfile(REGISTRO):
        return []
    with open(REGISTRO, encoding="utf-8") as f:
        return [x.rstrip("\n") for x in f]


def proyecto():
    p = ex.armar(ex.crear_fuente(os.path.join(ex.TMP, "traducir.mp4"), dur=12))[0]
    for a, b, t in FRASES:
        p.subtitulo_agregar(a, b, t)
    return p


def main():
    print("=== 1. las piezas ===")
    fr = [{"id": "s%d" % i, "inicio": a, "fin": b, "texto": t} for i, (a, b, t) in enumerate(FRASES)]
    ok(tra.oraciones(fr) == [[0, 1, 2], [3], [4]], "junta las frases hasta el punto y corta en las pausas largas", str(tra.oraciones(fr)))
    largas = [{"id": str(i), "inicio": i, "fin": i + 0.9, "texto": "palabra"} for i in range(20)]
    ok(max(len(g) for g in tra.oraciones(largas)) <= tra.JUNTAR_MAX, "no junta más de %d frases" % tra.JUNTAR_MAX)
    ok(tra.repartir("uno dos tres cuatro", [5, 5]) == ["uno dos", "tres cuatro"], "reparte en proporción, sin cortar palabras")
    ok(tra.repartir("hola chau", [5, 5, 5]) == ["hola", "chau", ""], "con menos palabras que partes, sobran las últimas")
    ok(all(p for p in tra.repartir("a b c d e f g h", [1, 30, 1])), "una frase muy corta igual recibe una palabra")
    ok(tra.camino("es", "en", {("es", "en"): 1}) == [("es", "en")] and tra.camino("es", "fr", {("es", "en"): 1, ("en", "fr"): 1}) == [("es", "en"), ("en", "fr")]
       and tra.camino("fr", "es", {("es", "en"): 1}) is None, "elige el modelo directo o pasa por el inglés")

    # el cortador BPE con unas uniones chiquitas
    codigos = os.path.join(ex.TMP, "bpe.model")
    with open(codigos, "w", encoding="utf-8") as f:
        f.write("#version: 0.2\nh o\nl a</w>\nho la</w>\nm u\nd o</w>\nmu n\nmun do</w>\n")
    c = tra._CortadorBPE(codigos, "en")
    ok(c.cortar("hola mundo") == ["hola", "mundo"], "une las piezas que el modelo conoce", str(c.cortar("hola mundo")))
    ok(c.cortar("holas") == ["ho@@", "l@@", "a@@", "s"], "y corta las que no, con @@", str(c.cortar("holas")))
    junto = " ".join(c.cortar('Dijo "sí", ¿no?')).replace("@@ ", "")
    ok(junto == "Dijo &quot; sí &quot; , ¿ no ?", "separa los signos como Moses (comillas como entidades)", junto)
    ok(c.cortar("e-mail") == ["e", "@-@", "m@@", "a@@", "i@@", "l"], "los guiones como @-@")
    for t in ('Dijo "sí", ¿no?', "It's a pre-made video, isn't it?", "Uno (dos) [tres] & 50% más... ¡listo!"):
        ida = c.unir(c.cortar(t))
        ok(ida == t, "ida y vuelta sin cambios: " + t, ida)

    print("=== 2. traducir el proyecto (traductor de mentira) ===")
    p = proyecto()
    antes = [dict(f) for f in p.subtitulos["frases"]]
    cambios = tra.traducir_frases(p.subtitulos["frases"], "es", "en")
    r = p.subtitulos_traducidos(cambios)
    fs = p.subtitulos["frases"]
    ok(r["frases"] == 5 and [f["texto"] for f in fs] == ["HOLA/en A/en TODOS,/en", "HOY/en VAMOS/en A/en VER/en CÓMO/en",
                                                          "SE/en EDITA/en UN/en VIDEO./en", "ES/en MUY/en FÁCIL/en", "Y/en RÁPIDO/en"],
       "cada frase recibe su parte de la traducción", str([f["texto"] for f in fs]))
    ok([(f["inicio"], f["fin"]) for f in fs] == [(f["inicio"], f["fin"]) for f in antes], "los tiempos no cambian")
    ok(registro()[:1] == ["es>en\tHola a todos, hoy vamos a ver cómo se edita un video."], "al modelo le llega la oración entera",
       registro()[:1][0] if registro() else "")
    srt = sub.a_srt(fs, p.duracion())
    ok("HOLA/en A/en TODOS,/en" in srt and srt.count("-->") == 5, "el .srt sale traducido")
    p.deshacer()
    ok([f["texto"] for f in p.subtitulos["frases"]] == [t for _, _, t in FRASES], "un Ctrl+Z vuelve todo al español")

    open(REGISTRO, "w").close()
    p.subtitulos_traducidos(tra.traducir_frases(p.subtitulos["frases"], "es", "fr"))
    ok(p.subtitulos["frases"][0]["texto"] == "HOLA/fr A/fr TODOS,/fr" and [x.split("\t")[0] for x in registro()][:4] == ["es>en", "es>en", "es>en", "en>fr"],
       "de español a francés pasa por el inglés", str(registro()[:4]))
    p.deshacer()

    os.environ["FALSO_TRADUCIR_CORTO"] = "1"
    p.subtitulos_traducidos(tra.traducir_frases(p.subtitulos["frases"], "es", "en"))
    del os.environ["FALSO_TRADUCIR_CORTO"]
    fs = p.subtitulos["frases"]
    ok([f["texto"] for f in fs] == ["HOLA/en", "ES/en", "Y/en"] and fs[0]["inicio"] == 0.5 and fs[0]["fin"] == 4.6,
       "si la traducción es más corta, no quedan frases vacías: la primera se estira", str([(f["texto"], f["inicio"], f["fin"]) for f in fs]))
    p.deshacer()

    q = proyecto()
    try:
        q.subtitulos_traducidos([{"id": "no-existe", "texto": "x"}])
        ok(False, "si las frases cambiaron mientras se traducía, lo avisa")
    except Exception as e:
        ok("cambiaron" in str(e), "si las frases cambiaron mientras se traducía, lo avisa", str(e))
    try:
        tra.traducir_frases(q.subtitulos["frases"], "fr", "es")
        ok(False, "sin modelo para ese par, un error claro")
    except tra.ErrorTraducir as e:
        ok("francés" in str(e) and "español" in str(e), "sin modelo para ese par, un error claro", str(e))
    i = tra.idiomas()
    ok(i["destinos"] == {"es": ["en", "fr"], "en": ["es", "fr"]} and i["nombres"]["fr"] == "francés", "la lista de idiomas para la interfaz", str(i["destinos"]))

    print("=== 3. por la API de la app ===")
    import app
    api = app.API()
    cat = api.subtitulos_catalogo()["traduccion"]
    ok(cat["disponible"] and cat["destinos"]["es"] == ["en", "fr"], "el catálogo trae los idiomas", str(cat))
    ok("error" in api.traducir_iniciar("es", "en"), "sin nada abierto da un error claro")
    api.proyecto = proyecto()
    ok("error" in api.traducir_iniciar("es", "es") and "error" in api.traducir_iniciar("fr", "es"), "con idiomas iguales o sin modelo, un error")
    ok(api.traducir_iniciar("es", "en").get("ok"), "arranca en segundo plano")
    for _ in range(100):
        e = api.traducir_estado()
        if e["estado"] != "traduciendo":
            break
        time.sleep(0.05)
    ok(e["estado"] == "listo" and len(e["cambios"]) == 5, "termina con los cambios", e["estado"])
    r = api._editar("subtitulos_traducidos", e["cambios"])
    ok("error" not in r and api.proyecto.subtitulos["frases"][0]["texto"].endswith("/en"), "y se ponen con editar_subtitulos_traducidos", str(r)[:80])
    h = next(x for x in api.acerca_de()["herramientas"] if x["nombre"].startswith("Traducir"))
    ok(h["nombre"].startswith("Traducir") and h["hay"] and "es → en" in h["detalle"], "«Acerca de» la nombra", str(h))

    print("=== 4. lo que falta ===")
    vacia = tempfile.mkdtemp(dir=ex.TMP)
    os.environ[tra.ENV] = vacia
    ok(tra.modelos() == {} and "Argos" in (tra.falta() or ""), "sin modelos, dice qué falta", (tra.falta() or "")[:70])
    ok(not api.subtitulos_catalogo()["traduccion"]["disponible"] and "error" in api.traducir_iniciar("es", "en"), "y la app no deja traducir")
    os.environ[tra.ENV] = FALSO

    print("=== 5. los modelos de verdad ===")
    if ("es", "en") not in REALES or ("en", "es") not in REALES:
        print("  (no están CTranslate2 o los modelos español-inglés: se saltea)")
        return
    os.environ.pop(tra.ENV)
    t = tra.Traductor()
    fr = [{"id": "s%d" % i, "inicio": a, "fin": b, "texto": x} for i, (a, b, x) in enumerate(FRASES)]
    t0 = time.time()
    en = tra.traducir_frases(fr, "es", "en", t)
    seg = time.time() - t0
    texto = " ".join(c["texto"] for c in en).lower()
    ok(len(en) == 5 and all(c.get("texto") for c in en) and ("hello" in texto or "hi" in texto or "hey" in texto), "español → inglés",
       " | ".join(c["texto"] for c in en) + "  (%.1f s)" % seg)
    ok("video" in texto and "easy" in texto, "dice lo que tiene que decir", texto)
    de_vuelta = tra.traducir_frases([{"id": "a", "inicio": 0, "fin": 2, "texto": "The video is ready, isn't it?"}], "en", "es", t)
    ok("video" in de_vuelta[0]["texto"].lower() and de_vuelta[0]["texto"].endswith("?"), "inglés → español", de_vuelta[0]["texto"])
    t0 = time.time()
    muchas = [{"id": str(i), "inicio": i * 2.0, "fin": i * 2.0 + 1.8, "texto": "Esta es la frase número %d del video." % i} for i in range(100)]
    tra.traducir_frases(muchas, "es", "en", t)
    seg = time.time() - t0
    ok(seg < 60, "100 frases en menos de un minuto", "%.1f s" % seg)


if __name__ == "__main__":
    main()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    sys.exit(1 if fallos else 0)
