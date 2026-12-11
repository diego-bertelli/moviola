# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El motor de fotos de Aerografo. Usa de Moviola la base común (el paquete `motor`): dónde están los modelos, los ganchos de
prueba y cuándo una copia es la repartida. Este paquete se llama `fotos` justamente para no chocar con ese `motor`.

`motor` está en la carpeta de arriba de `aerografo/` cuando se corre desde el código, y al lado de `fotos/` en la copia instalada."""

import os
import sys

_AQUI = os.path.dirname(os.path.abspath(__file__))
for _base in (os.path.dirname(_AQUI), os.path.dirname(os.path.dirname(_AQUI))):
    if os.path.isfile(os.path.join(_base, "motor", "__init__.py")):
        if _base not in sys.path:
            sys.path.append(_base)          # al final: lo propio de Aerografo va primero
        break
