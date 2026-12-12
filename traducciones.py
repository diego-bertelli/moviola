# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Herramienta para mantener las traducciones de la interfaz (ver motor/idiomas.py y web/i18n.js).

    python traducciones.py juntar faltantes.jsonl   # suma a web/idiomas/textos.json lo que la página mostró sin traducir
    python traducciones.py revisar                  # qué le falta a cada idioma (sale con 1 si falta algo)
    python traducciones.py pendientes en            # las frases sin traducir de un idioma, en JSON, para completarlas

Cómo se relevan los textos: se corren las pruebas de ventana con MOVIOLA_FALTANTES=<archivo> y la página anota cada texto que
mostró y no encontró en el diccionario. `juntar` descarta lo que no es interfaz (nombres de archivo, tiempos, números).

web/idiomas/textos.json es la lista de frases a traducir: {"frase": "dónde apareció o una nota para traducir"}. Las claves con
{} son moldes (frases con datos que cambian): se escriben a mano. Cada idioma, web/idiomas/<código>.json, tiene que traducir
todas; si traduce de más (una frase que ya no está), `revisar` también lo dice.

El instalador y el desinstalador de Windows tienen su propia lista, instalador/idiomas/textos.json, con el mismo formato (la usa
instalador/idioma.ps1): `revisar` mira las dos.

Aerografo suma lo suyo en aerografo/web/idiomas/ (mismo formato): solo las frases que Moviola no tiene, porque en la página se
mezclan los dos diccionarios. `revisar` mira esa lista también.
"""
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA = os.path.join(AQUI, "web", "idiomas")
TEXTOS = os.path.join(CARPETA, "textos.json")
INSTALADOR = os.path.join(AQUI, "instalador", "idiomas")
AEROGRAFO = os.path.join(AQUI, "aerografo", "web", "idiomas")
LISTAS = [("interfaz", CARPETA), ("instalador", INSTALADOR), ("aerografo", AEROGRAFO)]
sys.path.insert(0, AQUI)
from motor.idiomas import CODIGOS, BASE  # noqa: E402

LETRAS = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2}")
# lo que no es interfaz: archivos, rutas, tiempos, medidas, códigos
NO_ES_INTERFAZ = [
    re.compile(r"\.(mp4|mov|mkv|avi|webm|mp3|wav|m4a|flac|ogg|opus|png|jpe?g|gif|srt|vtt|moviola|cube|3dl|exe|bin|onnx)\b", re.I),
    re.compile(r"^[A-Za-z]:\\|^/|\\\\"),
    re.compile(r"^[\d\s:.,×x/+−\-–%()]*[a-zA-Z]{0,4}[\d\s:.,×x/+−\-–%()]*$"),
    re.compile(r"^https?://"),
]


def leer(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def escribir(ruta, datos):
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def es_interfaz(t):
    return bool(LETRAS.search(t)) and not any(p.search(t) for p in NO_ES_INTERFAZ)


def juntar(archivo):
    textos = leer(TEXTOS, {})
    nuevos = 0
    with open(archivo, encoding="utf-8") as f:
        for renglon in f:
            try:
                t = json.loads(renglon)
            except ValueError:
                continue
            t = " ".join(str(t).split())
            if t and t not in textos and es_interfaz(t):
                textos[t] = ""
                nuevos += 1
    escribir(TEXTOS, textos)
    print("%d frases nuevas; %d en total" % (nuevos, len(textos)))


def datos_bien(clave, valor):
    """La traducción usa cada dato del molde exactamente una vez: {} en orden, o {1}, {2}… en cualquier orden."""
    n = clave.count("{}")
    marcas = re.findall(r"\{(\d*)\}", valor)
    if any(marcas):
        return all(marcas) and sorted(int(m) for m in marcas) == list(range(1, n + 1))
    return len(marcas) == n


def problemas(codigo, carpeta=CARPETA):
    textos = leer(os.path.join(carpeta, "textos.json"), {})
    idioma = leer(os.path.join(carpeta, codigo + ".json"), {})
    faltan = [k for k in textos if not idioma.get(k)]
    sobran = [k for k in idioma if k not in textos and not k.startswith("_")]
    datos_mal = []
    for k, v in idioma.items():
        if k in textos and v:
            if not datos_bien(k, v):
                datos_mal.append(k)
    return faltan, sobran, datos_mal


def revisar():
    mal = False
    for nombre, carpeta in LISTAS:
        textos = leer(os.path.join(carpeta, "textos.json"), {})
        print("%s: %d frases para traducir" % (nombre, len(textos)))
        for codigo in CODIGOS:
            if codigo == BASE:
                continue
            faltan, sobran, datos_mal = problemas(codigo, carpeta)
            estado = "completo" if not (faltan or sobran or datos_mal) else ""
            print("  %-6s faltan %4d   sobran %3d   datos mal %3d   %s" % (codigo, len(faltan), len(sobran), len(datos_mal), estado))
            mal = mal or bool(faltan or sobran or datos_mal)
    return 1 if mal else 0


def pendientes(codigo):
    faltan, _, _ = problemas(codigo)
    textos = leer(TEXTOS, {})
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps({k: textos[k] for k in faltan}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else "revisar"
    if orden == "juntar" and len(sys.argv) > 2:
        juntar(sys.argv[2])
    elif orden == "pendientes" and len(sys.argv) > 2:
        pendientes(sys.argv[2])
    else:
        sys.exit(revisar())
