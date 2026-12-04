# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un deep-filter DE MENTIRA para las pruebas. Habla como el verdadero (deep-filter [-D] -o CARPETA archivo.wav) y deja en
CARPETA un .wav con el mismo nombre, del mismo largo, con el sonido a la MITAD de volumen. Así se puede comprobar que la
exportación usa lo que devolvió y en el lugar exacto. Guarda los argumentos en FALSO_DF_REGISTRO, si está.
Si la variable FALSO_DF_FALLA existe, termina con error."""

import json
import os
import sys
import wave


def main():
    args = sys.argv[1:]
    reg = os.environ.get("FALSO_DF_REGISTRO")
    if reg:
        with open(reg, "a", encoding="utf-8") as f:
            f.write(json.dumps(args) + "\n")
    if os.environ.get("FALSO_DF_FALLA"):
        print("Error: model could not be loaded")
        return 1
    carpeta = args[args.index("-o") + 1]
    entrada = args[-1]
    with wave.open(entrada, "rb") as w:
        params = w.getparams()
        datos = bytearray(w.readframes(w.getnframes()))
    if params.sampwidth != 2 or params.framerate != 48000:
        print("Error: expected 48 kHz 16 bit")
        return 2
    muestras = memoryview(datos).cast("h")
    for i in range(len(muestras)):
        muestras[i] = muestras[i] // 2
    os.makedirs(carpeta, exist_ok=True)
    with wave.open(os.path.join(carpeta, os.path.basename(entrada)), "wb") as w:
        w.setparams(params)
        w.writeframes(bytes(datos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
