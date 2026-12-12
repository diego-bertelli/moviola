# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Arma linux/requirements-linux.txt. Uso (con internet):

    python docs/desarrollo/fijar_bibliotecas_linux.py > cuerpo.txt   (y pegarlo debajo del encabezado)

Resuelve las bibliotecas de Moviola para Linux x86_64 con Python 3.12 y 3.13 y escribe un requirements con versiones exactas
y sumas SHA-256 (todas las ruedas de esa versión que sirven para esas dos versiones de Python en Linux x86_64)."""
import json
import re
import sys
import urllib.request

from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

# los rangos que acepta Moviola; el resultado son las últimas versiones dentro de ellos
PEDIDOS = ["av>=13,<20", "numpy>=1.24,<3", "pillow>=10,<13", "pywebview>=6,<7", "onnxruntime>=1.17,<2", "ctranslate2>=4.3,<5",
           "sentencepiece>=0.2,<0.3",
           # Aerografo (editor de fotos): RAW de cámara y HEIC del iPhone. pillow-heif 1.9 pide Pillow 13 y Moviola en Linux sigue con
           # Pillow 12 (el que se probó): por eso 1.8, que anda con Pillow 12. Subir los dos juntos cuando se pruebe Pillow 13 en Linux.
           "rawpy>=0.28,<1", "pillow-heif>=1.8,<1.9"]
PYS = ["3.12", "3.13", "3.14"]
SOLO_FUENTE = {"proxy-tools"}            # no publica ruedas: se instala del .tar.gz (con su suma)
_cache = {}


def pypi(nombre, version=None):
    clave = (nombre, version)
    if clave not in _cache:
        url = "https://pypi.org/pypi/%s/%sjson" % (nombre, (version + "/") if version else "")
        with urllib.request.urlopen(url, timeout=60) as r:
            _cache[clave] = json.load(r)
    return _cache[clave]


def entorno(py):
    return {"implementation_name": "cpython", "implementation_version": py + ".0", "os_name": "posix", "platform_machine": "x86_64",
            "platform_python_implementation": "CPython", "platform_release": "", "platform_system": "Linux", "platform_version": "",
            "python_full_version": py + ".0", "python_version": py, "sys_platform": "linux", "extra": ""}


def rueda_sirve(archivo, py):
    if archivo.endswith(".tar.gz") or archivo.endswith(".zip"):
        return False
    try:
        _, _, _, tags = parse_wheel_filename(archivo)
    except Exception:
        return False
    cp = "cp" + py.replace(".", "")
    for t in tags:
        plat_ok = t.platform == "any" or (t.platform.startswith("manylinux") and t.platform.endswith("x86_64"))
        if not plat_ok:
            continue
        if t.interpreter in ("py3", "py2.py3") and t.abi == "none":
            return True
        if t.interpreter == cp and t.abi in (cp, "abi3", "none"):
            return True
        if t.abi == "abi3" and t.interpreter.startswith("cp3") and int(t.interpreter[3:]) <= int(py.split(".")[1]):
            return True
    return False


def archivos_que_sirven(nombre, version):
    info = pypi(nombre, version)
    if canonicalize_name(nombre) in SOLO_FUENTE:
        return [u for u in info["urls"] if u["packagetype"] == "sdist"]
    return [u for u in info["urls"] if any(rueda_sirve(u["filename"], py) for py in PYS)]


def elegir_version(nombre, spec):
    datos = pypi(nombre)
    candidatas = sorted((Version(v) for v in datos["releases"] if not Version(v).is_prerelease and Version(v) in spec), reverse=True)
    for v in candidatas:
        fs = pypi(nombre, str(v))["urls"]
        if canonicalize_name(nombre) in SOLO_FUENTE:
            if any(u["packagetype"] == "sdist" for u in fs):
                return str(v)
            continue
        if all(any(rueda_sirve(u["filename"], py) for u in fs) for py in PYS):
            return str(v)
    raise SystemExit("sin versión para %s %s" % (nombre, spec))


def main():
    specs = {}
    nombres = {}
    pendientes = [Requirement(r) for r in PEDIDOS]
    elegidas = {}
    while pendientes:
        r = pendientes.pop(0)
        n = canonicalize_name(r.name)
        nombres.setdefault(n, r.name)
        specs[n] = specs.get(n, SpecifierSet()) & r.specifier
        v = elegir_version(r.name, specs[n])
        if elegidas.get(n) == v:
            continue
        elegidas[n] = v
        for d in pypi(r.name, v)["info"].get("requires_dist") or []:
            dr = Requirement(d)
            if dr.marker and not any(dr.marker.evaluate(entorno(py)) for py in PYS):
                continue
            pendientes.append(dr)
    lineas = []
    for n in sorted(elegidas):
        v = elegidas[n]
        hashes = sorted(u["digests"]["sha256"] for u in archivos_que_sirven(nombres[n], v))
        lineas.append("%s==%s \\\n" % (n, v) + " \\\n".join("    --hash=sha256:%s" % h for h in hashes))
        print(n, v, len(hashes), file=sys.stderr)
    sys.stdout.write("\n".join(lineas) + "\n")


if __name__ == "__main__":
    main()
