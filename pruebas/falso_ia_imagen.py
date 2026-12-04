# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Real-ESRGAN y RIFE de mentira, para probar el armado sin la red neuronal (y sin placa de video). Se usa como:

    MOVIOLA_REALESRGAN=pruebas/falso_ia_imagen.py   (si en los argumentos hay -s: agranda cada cuadro, sin inventar detalle)
    MOVIOLA_RIFE=pruebas/falso_ia_imagen.py         (si hay -n sin -s: hace N cuadros repitiendo el más cercano ANTERIOR)

Igual que los de verdad: -i carpeta de entrada, -o carpeta de salida. Anota cada llamada (JSON) en FALSO_IA_REGISTRO.
FALSO_IA_SIN_GPU=1: falla si no se pide el procesador (-g -1), como una PC sin Vulkan.
"""

import json
import os
import sys

from PIL import Image


def arg(args, clave, defecto=None):
    return args[args.index(clave) + 1] if clave in args else defecto


def main():
    args = sys.argv[1:]
    registro = os.environ.get("FALSO_IA_REGISTRO")
    if registro:
        with open(registro, "a", encoding="utf-8") as f:
            f.write(json.dumps(args) + "\n")
    if os.environ.get("FALSO_IA_SIN_GPU") and arg(args, "-g") != "-1":
        print("vkCreateInstance failed -9")
        return 255
    entrada, salida = arg(args, "-i"), arg(args, "-o")
    nombres = sorted(n for n in os.listdir(entrada) if n.lower().endswith(".png"))
    os.makedirs(salida, exist_ok=True)
    if "-s" in args:                                         # Real-ESRGAN: mismo nombre, más grande
        s = int(arg(args, "-s"))
        for n in nombres:
            im = Image.open(os.path.join(entrada, n))
            im.resize((im.width * s, im.height * s), Image.NEAREST).save(os.path.join(salida, n))
            print("%.2f%%" % 50.0)
    else:                                                    # RIFE: N cuadros en el mismo tiempo
        total = int(arg(args, "-n", len(nombres) * 2))
        for j in range(total):
            i = min(len(nombres) - 1, j * len(nombres) // total)
            Image.open(os.path.join(entrada, nombres[i])).save(os.path.join(salida, "%08d.png" % (j + 1)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
