# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Prueba de los idiomas de la interfaz (motor/idiomas.py, web/idiomas/, traducciones.py).

Uso:  python -I pruebas/prueba_idiomas.py

Se verifica: que cada idioma de la lista tenga su diccionario completo (todas las frases de textos.json, ninguna de más) y
que cada molde use todos sus datos; que el idioma se elija bien (ajuste, variable, sistema); y que la traducción del lado de
Python (selectores de archivos, cuadro «¿Cerrar igual?») encuentre frases exactas, moldes, moldes dentro de moldes y pase los
decimales a punto donde corresponde. La interfaz en pantalla la prueban las pruebas de ventana corridas con MOVIOLA_IDIOMA.
"""
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)

from motor import idiomas  # noqa: E402
import traducciones  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def main():
    textos = json.load(open(traducciones.TEXTOS, encoding="utf-8"))

    print("=== 1. la lista de frases ===")
    ok(len(textos) > 1000, "textos.json tiene las frases de la interfaz", len(textos))
    moldes_malos = [k for k in textos if "{}" in k and not k.replace("{}", "").strip()]
    ok(not moldes_malos, "ningún molde es solo datos", moldes_malos[:3])
    espacios = [k for k in textos if k != " ".join(k.split())]
    ok(not espacios, "las claves no tienen espacios de más (la página las busca normalizadas)", espacios[:3])

    print("=== 2. cada idioma, completo ===")
    for codigo in idiomas.CODIGOS:
        if codigo == idiomas.BASE:
            continue
        ruta = os.path.join(idiomas.CARPETA, codigo + ".json")
        ok(os.path.exists(ruta), f"{codigo}: tiene su archivo")
        if not os.path.exists(ruta):
            continue
        faltan, sobran, datos_mal = traducciones.problemas(codigo)
        ok(not faltan, f"{codigo}: traduce todas las frases", f"faltan {len(faltan)}: {faltan[:3]}" if faltan else "")
        ok(not sobran, f"{codigo}: no traduce frases que ya no están", sobran[:3])
        ok(not datos_mal, f"{codigo}: cada molde usa todos sus datos", datos_mal[:3])
        dic = json.load(open(ruta, encoding="utf-8"))
        vacios = [k for k, v in dic.items() if not str(v).strip()]
        ok(not vacios, f"{codigo}: ninguna traducción vacía", vacios[:3])
        if codigo not in ("es",):
            # una traducción idéntica al castellano en una frase larga casi siempre es un olvido
            iguales = [k for k, v in dic.items() if v == k and len(k) > 25 and re.search(r"[a-záéíóúñ]{4} [a-záéíóúñ]{4}", k)]
            ok(not iguales, f"{codigo}: ninguna frase larga quedó en castellano", iguales[:3])

    print("=== 3. qué idioma se usa ===")
    ok(idiomas.normalizar("en_US.UTF-8") == "en", "en_US.UTF-8 → en")
    ok(idiomas.normalizar("pt_PT") == "pt-BR", "pt_PT → pt-BR (el único portugués)")
    ok(idiomas.normalizar("es_AR.UTF-8") == "es-AR", "es_AR → es-AR")
    ok(idiomas.normalizar("es_UY") == "es-AR", "es_UY → es-AR (también vosea)")
    ok(idiomas.normalizar("es-MX") == "es", "es-MX → es neutro")
    ok(idiomas.normalizar("zh_TW") == "zh-CN", "zh_TW → zh-CN (el único chino)")
    ok(idiomas.normalizar("xx") is None, "un idioma que no está → None")
    ok(idiomas.actual({"idioma": "fr"}) == "fr", "el ajuste manda")
    viejo = os.environ.get("MOVIOLA_IDIOMA")
    os.environ["MOVIOLA_IDIOMA"] = "de"
    ok(idiomas.actual({}) == "de", "sin ajuste, MOVIOLA_IDIOMA")
    ok(idiomas.actual({"idioma": "nada"}) == "de", "un ajuste roto no rompe nada")
    ok(idiomas.normalizar("ca_ES.UTF-8") == "es" and idiomas.normalizar("gl") == "es" and idiomas.normalizar("eu") == "es", "catalan, gallego y vasco -> es neutro")
    # el del aparato: en el telefono la app pasa la lista entera (MOVIOLA_IDIOMA_SISTEMA), porque Android no lo pone en el entorno
    VARS = ("MOVIOLA_IDIOMA", "MOVIOLA_IDIOMA_SISTEMA", "LC_ALL", "LC_MESSAGES", "LANG")
    antes = {v: os.environ.pop(v, None) for v in VARS}
    try:
        def con(lista, ajuste=None):
            os.environ["MOVIOLA_IDIOMA_SISTEMA"] = lista
            return idiomas.actual({"idioma": ajuste} if ajuste else {})
        ok(con("de-DE") == "de" and con("ja-JP,en-US") == "ja" and con("es-AR") == "es-AR" and con("es-ES") == "es", "el del telefono, si esta en la lista")
        ok(con("zh-Hant-TW") == "zh-CN" and con("pt-PT") == "pt-BR", "con las etiquetas largas de Android (zh-Hant-TW)", con("zh-Hant-TW"))
        ok(con("nl-NL,de-DE,en-US") == "de", "si el primero no esta, el siguiente que prefiere la persona")
        ok(con("nl-NL") == "en" and con("pl-PL,sv-SE") == "en", "si ninguno esta, ingles (antes, castellano)")
        ok(con("de-DE", "fr") == "fr", "el que eligio la persona manda sobre el del aparato")
        os.environ["MOVIOLA_IDIOMA"] = "it"
        ok(con("de-DE") == "it", "y MOVIOLA_IDIOMA tambien")
        del os.environ["MOVIOLA_IDIOMA"], os.environ["MOVIOLA_IDIOMA_SISTEMA"]
        if os.name == "nt":
            ok(idiomas.actual({}) in idiomas.CODIGOS, "Windows: el de la interfaz", idiomas.actual({}))
        else:
            def linux(lang):
                os.environ["LANG"] = lang
                return idiomas.actual({})
            ok(linux("fr_FR.UTF-8") == "fr" and linux("nl_NL.UTF-8") == "en", "Linux: el de LANG; si no esta, ingles")
            ok(linux("C.UTF-8") == "es-AR" and linux("POSIX") == "es-AR", "«C» y «POSIX» no son un idioma: no se sabe, castellano rioplatense")
            del os.environ["LANG"]
            ok(idiomas.actual({}) == "es-AR", "sin nada en el entorno, castellano rioplatense")
    finally:
        for v in VARS:
            os.environ.pop(v, None)
            if antes[v] is not None:
                os.environ[v] = antes[v]
    if viejo is None:
        del os.environ["MOVIOLA_IDIOMA"]
    else:
        os.environ["MOVIOLA_IDIOMA"] = viejo
    ok(idiomas.textos(idiomas.BASE) == {}, "el castellano rioplatense no necesita diccionario")
    s = idiomas.script("en").decode("utf-8")
    ok(s.startswith("window.MOVIOLA_I18N = ") and '"idioma": "en"' in s, "idioma.js lleva el idioma y sus textos")

    print("=== 4. la traducción del lado de Python ===")
    if os.path.exists(os.path.join(idiomas.CARPETA, "en.json")):
        idiomas.fijar("en")
        ok(idiomas.tr("Cerrar Moviola") == "Close Moviola", "frase exacta", idiomas.tr("Cerrar Moviola"))
        ok(idiomas.tr("  Cerrar   Moviola ") == "Close Moviola", "con espacios de más")
        t = idiomas.tr("Se sacaron 1,50 s. «Deshacer» (Ctrl+Z) lo devuelve.")
        ok(t.startswith("1.50 s"), "molde, con el decimal en punto", t)
        t = idiomas.tr("Se sacaron 2 tramos negros. «Deshacer» (Ctrl+Z) lo devuelve de una vez.")
        ok("2 black stretches" in t and "Se sacaron" not in t, "molde con otro molde adentro", t)
        t = idiomas.tr("Hay una exportación en curso: se va a cancelar.")
        ok(t == "There is an export in progress: it will be canceled.", "el dato también se traduce", t)
        ok(idiomas.tr("Algo que no está en ningún lado") == "Algo que no está en ningún lado", "lo desconocido queda igual")
        idiomas.fijar(idiomas.BASE)
        ok(idiomas.tr("Cerrar Moviola") == "Cerrar Moviola", "en castellano no se toca nada")

    print()
    if fallos:
        print(f"FALLARON {len(fallos)}:")
        for f in fallos:
            print("  - " + f)
        sys.exit(1)
    print("TODO OK")


if __name__ == "__main__":
    main()
