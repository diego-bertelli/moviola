# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Moviola no le avisa nada a nadie: la telemetría de ONNX Runtime queda apagada.

Uso:  python -I pruebas/prueba_privacidad.py

El ONNX Runtime que instala el .deb (1.32.0) trae telemetría de Microsoft: con solo crear una sesión guarda un identificador
del equipo en ~/.cache/Microsoft/DeveloperTools/.onnxruntime/ y busca mobile.events.data.microsoft.com para mandar datos.
Se apaga con la variable ORT_DISABLE_TELEMETRY, que motor/__init__.py pone antes de que nada cargue la biblioteca.

Se comprueba: que cargar `motor` deja puesta la variable (sin pisar lo que ya hubiera); y, si en esta computadora está ONNX
Runtime, que crear una sesión y usarla después de cargar `motor` no deja ningún archivo en la carpeta personal. La segunda
parte corre en un proceso aparte, con una carpeta personal vacía y sin la variable heredada.
"""

import os
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (("   " + extra) if extra else ""))
    if not cond:
        fallos.append(etiqueta)


GUION = r"""
import os, sys, time
sys.path.insert(0, sys.argv[1])
if sys.argv[2] == "con":
    import motor                                   # lo que hace Moviola antes de todo
try:
    import onnxruntime as ort
    import numpy as np
except ImportError:
    print("SIN-ONNX"); raise SystemExit(0)
modelo = os.path.join(os.path.dirname(ort.__file__), "datasets", "mul_1.onnx")
if not os.path.isfile(modelo):
    print("SIN-MODELO"); raise SystemExit(0)
s = ort.InferenceSession(modelo, providers=["CPUExecutionProvider"])
s.run(None, {s.get_inputs()[0].name: np.ones((3, 2), dtype=np.float32)})
time.sleep(3)
print("VARIABLE=" + os.environ.get("ORT_DISABLE_TELEMETRY", ""))
"""


def correr(como):
    """Crea una sesión de ONNX Runtime en un proceso con una carpeta personal vacía. Devuelve (salida, archivos que quedaron)."""
    casa = tempfile.mkdtemp(prefix="prueba-privacidad-")
    entorno = {k: v for k, v in os.environ.items() if k not in ("ORT_DISABLE_TELEMETRY", "XDG_CACHE_HOME")}
    entorno.update(HOME=casa, USERPROFILE=casa, LOCALAPPDATA=os.path.join(casa, "local"), APPDATA=os.path.join(casa, "roaming"))
    r = subprocess.run([sys.executable, "-I", "-c", GUION, RAIZ, como], capture_output=True, text=True, timeout=180, env=entorno)
    quedaron = [os.path.relpath(os.path.join(c, f), casa) for c, _, fs in os.walk(casa) for f in fs]
    return (r.stdout + r.stderr).strip(), quedaron


def main():
    print("=== la variable ===")
    antes = os.environ.pop("ORT_DISABLE_TELEMETRY", None)
    r = subprocess.run([sys.executable, "-I", "-c", "import sys, os; sys.path.insert(0, sys.argv[1]); import motor; print(os.environ.get('ORT_DISABLE_TELEMETRY'))", RAIZ],
                       capture_output=True, text=True, timeout=60, env={k: v for k, v in os.environ.items() if k != "ORT_DISABLE_TELEMETRY"})
    ok(r.stdout.strip() == "1", "cargar `motor` apaga la telemetría de ONNX Runtime (ORT_DISABLE_TELEMETRY=1)", (r.stdout + r.stderr).strip()[:120])
    r = subprocess.run([sys.executable, "-I", "-c", "import sys, os; sys.path.insert(0, sys.argv[1]); import motor; print(os.environ.get('ORT_DISABLE_TELEMETRY'))", RAIZ],
                       capture_output=True, text=True, timeout=60, env=dict(os.environ, ORT_DISABLE_TELEMETRY="true"))
    ok(r.stdout.strip() == "true", "y si alguien ya la había puesto, no la pisa")
    if antes is not None:
        os.environ["ORT_DISABLE_TELEMETRY"] = antes

    print("=== una sesión de verdad, con una carpeta personal vacía ===")
    salida, quedaron = correr("con")
    if "SIN-ONNX" in salida or "SIN-MODELO" in salida:
        print("  (en esta computadora no está ONNX Runtime o no trae su modelo de ejemplo: esta parte no se puede probar)")
    else:
        ok("VARIABLE=1" in salida, "la sesión se creó y se usó con la telemetría apagada", salida[-160:])
        ok(not quedaron, "y no quedó ningún archivo en la carpeta personal (ni identificador del equipo ni base de datos)", str(quedaron)[:160])
        # Para saber que la prueba mira donde hay que mirar: sin cargar `motor`, ¿esta versión de la biblioteca deja algo?
        _, sin_motor = correr("sin")
        print("  (sin cargar `motor`, esta versión de ONNX Runtime " + ("deja: " + ", ".join(sin_motor)[:140] if sin_motor else "tampoco deja nada") + ")")

    print()
    print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), ", ".join(fallos)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
