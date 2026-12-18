# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
# Real-ESRGAN de mentira para las pruebas: agranda ×4 por vecino más cercano e imprime el avance como el de verdad.
import sys
from PIL import Image

a = sys.argv[1:]
entrada, salida = a[a.index("-i") + 1], a[a.index("-o") + 1]
if "-n" in a and a[a.index("-n") + 1] == "fallar":
    sys.stderr.write("vkAllocateMemory failed\n")
    sys.exit(1)
im = Image.open(entrada).convert("RGB")
sys.stderr.write("0.00%\n50.00%\n")
im.resize((im.width * 4, im.height * 4), Image.Resampling.NEAREST).save(salida)
sys.stderr.write("100.00%\n")
