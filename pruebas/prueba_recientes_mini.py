# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las miniaturas de «Abiertos hace poco» (API reciente_miniatura), sin ventana.

Comprueba que se arma la miniatura de un video de la lista, que un archivo que no está en la lista no se mira, que un proyecto no
tiene miniatura y que un archivo que ya no existe tampoco.

Uso:  python -I pruebas/prueba_recientes_mini.py
"""

import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

TMP = tempfile.mkdtemp(prefix="prueba-recientes-")
for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
    os.environ[k] = TMP
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import prueba_exportar as ex  # noqa: E402
from motor import gpu as gpu_mod  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def main():
    import app
    api = app.API()
    ok("reciente_miniatura" in api.metodos(), "la página puede pedirla (está en la tabla de métodos que abre la app)")
    video = os.path.join(TMP, "uno.mp4")
    ex.ffmpeg("-f", "lavfi", "-i", "testsrc=s=320x180:r=10:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", video)
    otro = os.path.join(TMP, "otro.mp4")
    ex.ffmpeg("-f", "lavfi", "-i", "testsrc=s=320x180:r=10:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", otro)
    proyecto = os.path.join(TMP, "algo.moviola")
    with open(proyecto, "w", encoding="utf-8") as f:
        f.write("{}")
    sigue = os.path.join(TMP, "borrado.mp4")
    with open(sigue, "wb") as f:
        f.write(b"x")
    ajustes = gpu_mod.leer_ajustes(api.ajustes_ruta)
    ajustes["recientes"] = [{"ruta": r, "fecha": "2026-12-17"} for r in (video, proyecto, sigue)]
    gpu_mod.guardar_ajustes(api.ajustes_ruta, ajustes)
    os.remove(sigue)

    r = api.reciente_miniatura(video)
    ok(str(r.get("imagen", "")).startswith("data:image/jpeg;base64,") and len(r["imagen"]) > 500, "un video de la lista tiene miniatura")
    ok(api.reciente_miniatura(otro) == {"sin": True}, "un video que no está en la lista no se mira")
    ok(api.reciente_miniatura(proyecto).get("sin") is True, "un proyecto no tiene miniatura")
    ok(api.reciente_miniatura(sigue).get("sin") is True, "un archivo que ya no existe tampoco")
    ok(api.reciente_miniatura(None) == {"sin": True}, "sin ruta no falla")
    ok(api.reciente_miniatura(os.path.join(TMP, "..", "uno.mp4")) == {"sin": True}, "una ruta con «..» que no coincide no sirve")


try:
    main()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print()
print("TODO BIEN" if not fallos else "FALLARON: " + ", ".join(fallos))
sys.exit(1 if fallos else 0)
