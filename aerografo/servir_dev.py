# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
# Solo para desarrollo: servidor con puerto y token fijos, para mirar la interfaz en un navegador.
# Uso: python servir_dev.py [foto]   (con una foto, la deja abierta de entrada)
import os
import sys

os.environ.setdefault("AEROGRAFO_DATOS", os.path.join(os.environ.get("TEMP", "."), "dev-aerografo-datos"))   # no ensucia los presets reales

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import servidor
from fotos.proyecto import Proyecto

srv, token, estado = servidor.crear(8793, "dev")
if len(sys.argv) > 1:
    with open(sys.argv[1], "rb") as f:
        estado.proyecto = Proyecto.desde_bytes(f.read(), sys.argv[1])
print("http://127.0.0.1:8793/dev/", flush=True)
srv.serve_forever()
