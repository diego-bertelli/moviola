# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Mejorar la resolución: agranda la foto ×2 o ×4 inventando el detalle con Real-ESRGAN (Xintao Wang y otros, BSD-3).

Usa el programa realesrgan-ncnn-vulkan (MIT; modelos BSD-3) que ya instaló Moviola en %LOCALAPPDATA%\\Programs\\Real-ESRGAN:
corre en la placa de video por Vulkan (cualquier marca) y NO baja nada. Los modelos son de ×4; para ×2 se agranda ×4 y se
reduce con LANCZOS, que da mejor resultado que un modelo de ×2 para fotos.

  - "foto":   realesrgan-x4plus         (fotografías)
  - "dibujo": realesrgan-x4plus-anime   (ilustraciones, dibujos, anime)

El programa corta la imagen en piezas (tiles), las agranda y las vuelve a pegar. Mientras trabaja imprime el avance en
porcentaje por la salida de errores: se lee para mostrar una barra.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image
from motor import ganchos

MODELOS = {"foto": "realesrgan-x4plus", "dibujo": "realesrgan-x4plus-anime"}
FACTORES = (1, 2, 4)
MAX_SALIDA = 120_000_000           # píxeles: más que eso no entra en la memoria ni en la placa de video
ENV = "AEROGRAFO_REALESRGAN"        # solo para las pruebas: ruta del programa (o de uno de mentira .py)
_EXE = "realesrgan-ncnn-vulkan" + (".exe" if sys.platform == "win32" else "")


class ErrorAmpliar(RuntimeError):
    pass


def _programas():
    base = os.environ.get("LOCALAPPDATA")
    return os.path.join(base, "Programs") if base else os.path.join(os.path.expanduser("~"), ".local", "share")


def buscar():
    env = ganchos.env(ENV)
    if env:
        return env if os.path.isfile(env) else None
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for c in (os.path.join(_programas(), "Real-ESRGAN", _EXE), os.path.join(aqui, "bin", "Real-ESRGAN", _EXE)):
        if os.path.isfile(c):
            return c
    return shutil.which(_EXE)


def falta():
    """Texto si falta algo para mejorar la resolución, o None."""
    exe = buscar()
    if not exe:
        return "Falta Real-ESRGAN (%s) en %s. Se instala con Moviola." % (_EXE, os.path.join(_programas(), "Real-ESRGAN"))
    if exe.lower().endswith(".py"):
        return None
    carpeta = os.path.join(os.path.dirname(exe), "models")
    for m in MODELOS.values():
        if not os.path.isfile(os.path.join(carpeta, m + ".bin")):
            return "Falta el modelo %s de Real-ESRGAN en %s." % (m, carpeta)
    return None


def tamano_salida(ancho, alto, factor):
    return ancho * factor, alto * factor


def _comando(exe, entrada, salida, modelo, tile):
    cmd = [exe, "-i", entrada, "-o", salida, "-n", MODELOS[modelo], "-s", "4", "-f", "png"]
    if tile:
        cmd += ["-t", str(tile)]
    if exe.lower().endswith(".py"):
        cmd = [sys.executable, "-I"] + cmd
    return cmd


def _correr(cmd, cwd, al_progresar, cancelar):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=flags)
    resto = b""
    ultimo = -1.0
    try:
        while True:
            if cancelar is not None and cancelar():
                proc.kill()
                proc.wait()
                raise ErrorAmpliar("Cancelado.")
            trozo = proc.stderr.read1(256) if hasattr(proc.stderr, "read1") else proc.stderr.read(256)
            if not trozo:
                break
            resto = (resto + trozo)[-400:]
            for m in re.finditer(rb"(\d+(?:[.,]\d+)?)%", trozo):
                p = float(m.group(1).replace(b",", b"."))
                if p > ultimo and al_progresar is not None:
                    ultimo = p
                    al_progresar(min(p, 100.0) / 100.0)
        return proc.wait(), resto.decode("utf-8", "replace")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def ampliar(img, factor, modelo="foto", al_progresar=None, cancelar=None):
    """PIL (RGB o RGBA) → PIL del tamaño ×factor. `al_progresar(0..1)` se llama mientras trabaja."""
    if factor not in (2, 4):
        raise ErrorAmpliar("Solo se puede agrandar ×2 o ×4.")
    if modelo not in MODELOS:
        raise ErrorAmpliar("Ese tipo de imagen no existe: elegí «foto» o «dibujo».")
    problema = falta()
    if problema:
        raise ErrorAmpliar(problema)
    w, h = img.size
    if w * factor * h * factor > MAX_SALIDA:
        raise ErrorAmpliar("La foto resultante sería de %d millones de píxeles: es demasiado. Elegí ×2 o recortala antes." % (w * h * factor * factor // 1_000_000))
    exe = buscar()
    cwd = os.path.dirname(exe)
    destino = (w * factor, h * factor)
    with tempfile.TemporaryDirectory(prefix="aerografo-") as tmp:
        entrada, salida = os.path.join(tmp, "entrada.png"), os.path.join(tmp, "salida.png")
        img.convert("RGB").save(entrada, "PNG", compress_level=1)
        for tile in (0, 128, 64):                          # si la placa se queda sin memoria, se reintenta con piezas más chicas
            if os.path.exists(salida):
                os.remove(salida)
            codigo, cola = _correr(_comando(exe, entrada, salida, modelo, tile), cwd, al_progresar, cancelar)
            if codigo == 0 and os.path.isfile(salida):
                break
        else:
            raise ErrorAmpliar("Real-ESRGAN no pudo agrandar la foto. %s" % (cola.strip()[-160:] or "Probá con ×2 o con una foto más chica."))
        with Image.open(salida) as r:
            r.load()
            grande = r.convert("RGB")
    if grande.size != destino:
        grande = grande.resize(destino, Image.Resampling.LANCZOS)
    if img.mode == "RGBA":
        grande.putalpha(img.getchannel("A").resize(destino, Image.Resampling.BICUBIC))
    if al_progresar is not None:
        al_progresar(1.0)
    return grande
