# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Que Moviola use el whisper-cli que la app de Android lleva adentro, y el modelo que la app copia a programas/whisper-modelos.

Uso:  python -I pruebas/prueba_whisper_android.py

En el teléfono arranque.iniciar le dice a motor dónde está libwhisper-cli.so (fijar_herramienta) y Programa.java deja el modelo en
$XDG_DATA_HOME/moviola/programas/whisper-modelos. Acá se simula eso con archivos de mentira (no se corre whisper) y se comprueba que
estado_transcripcion lo ve y que, sin nada de eso, sigue pidiendo instalar los componentes como siempre.
"""

import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
TMP = tempfile.mkdtemp(prefix="prueba-whisper-android-")
os.environ["HOME"] = os.environ["USERPROFILE"] = TMP                   # que ~/whisper-modelos y compañía no encuentren nada de esta PC
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "datos")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ.pop("WHISPER_MODEL", None)

from motor import fijar_herramienta, herramienta_fijada, carpeta_programas  # noqa: E402
from motor import subtitulos as sub  # noqa: E402
import shutil  # noqa: E402

FALLAS = []


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + detalle if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


shutil.which = lambda *a, **k: None                  # ningún whisper-cli del PATH de esta computadora
ok(herramienta_fijada("whisper-cli") is None, "sin nada fijado, herramienta_fijada devuelve None")
ok(sub.buscar_whisper() is None, "sin whisper-cli instalado, no lo encuentra")
est = sub.estado_transcripcion()
ok(not est["disponible"] and "whisper-cli" in est["motivo"], "y pide instalar los componentes, como siempre", est["motivo"][:80])

exe = os.path.join(TMP, "libwhisper-cli.so")
with open(exe, "wb") as f:
    f.write(b"\x7fELF")
fijar_herramienta("whisper-cli", exe)
ok(herramienta_fijada("whisper-cli") == os.path.abspath(exe), "fijar_herramienta deja la ruta")
ok(sub.buscar_whisper() == os.path.abspath(exe), "buscar_whisper usa el que lleva la app")

modelos = os.path.join(carpeta_programas(), "whisper-modelos")
os.makedirs(modelos)
with open(os.path.join(modelos, "ggml-base.bin"), "wb") as f:
    f.write(b"x")
est = sub.estado_transcripcion()
ok(est["disponible"] and est["modelo"] == "ggml-base.bin", "con el modelo en programas/whisper-modelos, transcribir queda disponible", str(est)[:120])

print("\nTODO BIEN" if not FALLAS else "\nFALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS)))
sys.exit(1 if FALLAS else 0)
