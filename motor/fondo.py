# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Quitar el fondo sin pantalla verde: separa a la persona del fondo, cuadro por cuadro, y pone otro fondo atrás.

El modelo es RobustVideoMatting MobileNetV3 (Peter Lin y otros, GPL-3.0), un ONNX de 15 MB que corre con ONNX Runtime: en
el procesador o, con MOVIOLA_FONDO_GPU=1, en la placa de video (DirectML). Moviola NO baja el modelo: lo pone el instalador,
verificado con SHA-256, en %LOCALAPPDATA%\\Programs\\RVM.

Es un modelo «con memoria»: cada cuadro usa lo que aprendió de los anteriores (r1..r4), así el borde no tiembla. Por eso los
cuadros de un clip tienen que pasar en orden y desde el principio. Trabaja sobre una copia chica de la imagen (unos 512
píxeles del lado más largo) y después afina el borde a tamaño completo: `downsample_ratio`.

Corre dentro de la pasada cuadro a cuadro de motor/caras.py (la misma tubería de ffmpeg): primero el fondo, después las
caras y al final el recorte de «Seguir a la persona».
"""

from __future__ import annotations

import importlib.util
import os

import numpy as np
from PIL import Image, ImageFilter

from motor.fotos import abrir_imagen
from motor import como_conseguir as _como_conseguir, ONNX_PIP as _ONNX_PIP
from motor import carpeta_programas as _carpeta_programas       # dónde y cómo se llaman los programas en este sistema
from motor import gancho_de_prueba as _gancho      # las variables de las pruebas no valen en una copia repartida

MODELO = "rvm_mobilenetv3_fp32.onnx"
CARPETA = "RVM"
ENV = "MOVIOLA_FONDO"                 # solo para las pruebas: ruta del modelo (o de uno de mentira .py)
LADO_CHICO = 512                      # el modelo mira la imagen achicada hasta este lado
FONDOS = ("difuminar", "negro", "blanco", "gris", "verde", "imagen")
COLORES = {"negro": (0, 0, 0), "blanco": (255, 255, 255), "gris": (128, 128, 128), "verde": (0, 177, 64)}


class ErrorFondo(RuntimeError):
    """Algo que impide quitar el fondo; el mensaje se le muestra a la persona."""


# ----------------------------------------------------------------- qué hay instalado

def hay_motor():
    from motor import onnx as _onnx         # en el teléfono, ONNX Runtime de Java (motor/onnx.py)
    return _onnx.disponible()


def buscar():
    """Ruta del modelo instalado, o None."""
    env = _gancho(ENV)
    if env is not None:
        return env if os.path.isfile(env) else None
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(raiz, "bin", CARPETA, MODELO)]
    local = _carpeta_programas()
    if local:
        candidatos.insert(0, os.path.join(local, CARPETA, MODELO))
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return None


def falta():
    """Texto para la persona si falta algo para quitar el fondo, o None."""
    ruta = buscar()
    if ruta and ruta.lower().endswith(".py"):
        return None
    if not hay_motor():
        return ("Falta ONNX Runtime, el motor que separa a la persona del fondo. Instalá la versión completa de Moviola "
                "(o, si la corrés desde el código: pip install " + _ONNX_PIP + ").")
    if not ruta:
        return ("Falta el modelo que separa a la persona del fondo (RobustVideoMatting). "
                + _como_conseguir("Quitar el fondo", MODELO, CARPETA))
    return None


# ----------------------------------------------------------------- el modelo

class Recortador:
    """Separa a la persona del fondo, cuadro por cuadro y EN ORDEN. `paso(rgb)` devuelve (alfa, frente): alfa es un array
    alto x ancho de 0 a 1 (1 = persona) y frente la imagen RGB con el borde limpio (uint8). `cpu` dice si usó el procesador."""

    def __init__(self, ruta=None, gpu=None):
        ruta = ruta or buscar()
        if not ruta:
            raise ErrorFondo(falta() or "Falta el modelo para quitar el fondo.")
        self.cpu = True
        self._falso = None
        self._rec = None
        if ruta.lower().endswith(".py"):                 # el de mentira de las pruebas
            spec = importlib.util.spec_from_file_location("fondo_falso", ruta)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self._falso = mod.alfa
            return
        try:
            from motor import onnx as _onnx
            ort = _onnx.cargar()
            if ort is None:
                raise ImportError("onnxruntime")
        except Exception:
            raise ErrorFondo(falta())
        ort.set_default_logger_severity(3)
        opciones = ort.SessionOptions()
        opciones.enable_mem_pattern = False               # DirectML lo pide
        opciones.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        if gpu is None:
            gpu = os.environ.get("MOVIOLA_FONDO_GPU") == "1" and not os.environ.get("EDITOR_SIN_GPU")
        proveedores = ["CPUExecutionProvider"]
        if gpu and "DmlExecutionProvider" in ort.get_available_providers():
            proveedores.insert(0, "DmlExecutionProvider")
        try:
            self._s = ort.InferenceSession(ruta, opciones, providers=proveedores)
        except Exception as e:
            raise ErrorFondo("No pude abrir el modelo para quitar el fondo: %s" % e)
        self.cpu = self._s.get_providers()[0] == "CPUExecutionProvider"
        self.reiniciar()

    def reiniciar(self):
        """Olvida lo aprendido (un clip nuevo empieza de cero)."""
        cero = np.zeros((1, 1, 1, 1), np.float32)
        self._rec = [cero, cero, cero, cero]

    def paso(self, rgb):
        alto, ancho = rgb.shape[:2]
        if self._falso is not None:
            return np.clip(np.asarray(self._falso(rgb), np.float32), 0.0, 1.0), rgb
        razon = np.array([min(1.0, LADO_CHICO / float(max(alto, ancho)))], np.float32)
        src = (rgb.astype(np.float32) * (1.0 / 255.0)).transpose(2, 0, 1)[None]
        fgr, pha, *self._rec = self._s.run(None, {"src": src, "r1i": self._rec[0], "r2i": self._rec[1], "r3i": self._rec[2],
                                                  "r4i": self._rec[3], "downsample_ratio": razon})
        frente = np.clip(fgr[0].transpose(1, 2, 0) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        return np.clip(pha[0, 0], 0.0, 1.0), frente


# ----------------------------------------------------------------- el fondo nuevo

class Fondo:
    """Lo que va atrás de la persona. params = {"fondo", "imagen", "cuanto"} (ver efectos.py, «quitar_fondo_ia»)."""

    def __init__(self, params, ancho, alto):
        self.tipo = params.get("fondo", "difuminar")
        if self.tipo not in FONDOS:
            raise ErrorFondo("No conozco ese fondo: %s" % self.tipo)
        self.cuanto = float(params.get("cuanto", 60))
        self._fija = None
        if self.tipo in COLORES:
            self._fija = np.empty((alto, ancho, 3), np.uint8)
            self._fija[:] = COLORES[self.tipo]
        elif self.tipo == "imagen":
            ruta = params.get("imagen") or ""
            from motor import efectos as _efectos
            if _efectos.aviso_de_red(ruta):                 # antes de preguntar si existe (ver efectos.aviso_de_red)
                raise ErrorFondo(_efectos.aviso_de_red(ruta))
            if not ruta or not os.path.isfile(ruta):
                raise ErrorFondo("Falta la imagen de fondo de «Quitar el fondo»: elegila en el efecto.")
            try:
                with abrir_imagen(ruta) as im:
                    im = im.convert("RGB")
                    # que cubra todo el cuadro sin deformarse (se recorta lo que sobra, centrado)
                    s = max(ancho / float(im.width), alto / float(im.height))
                    w, h = max(ancho, int(round(im.width * s))), max(alto, int(round(im.height * s)))
                    im = im.resize((w, h), Image.LANCZOS)
                    x, y = (w - ancho) // 2, (h - alto) // 2
                    self._fija = np.asarray(im.crop((x, y, x + ancho, y + alto)), np.uint8).copy()
            except ErrorFondo:
                raise
            except Exception as e:
                raise ErrorFondo("No pude abrir la imagen de fondo: %s" % e)

    def detras(self, rgb):
        """El fondo para este cuadro (array alto x ancho x 3, uint8)."""
        if self._fija is not None:
            return self._fija
        # difuminar: el mismo cuadro, muy borroso (se hace chico, se difumina y se vuelve a agrandar: rápido)
        alto, ancho = rgb.shape[:2]
        f = 8
        chico = Image.fromarray(rgb).resize((max(1, ancho // f), max(1, alto // f)), Image.BILINEAR)
        radio = max(0.5, self.cuanto / 100.0 * 12.0)
        chico = chico.filter(ImageFilter.GaussianBlur(radio))
        return np.asarray(chico.resize((ancho, alto), Image.BILINEAR), np.uint8)


def componer(frente, alfa, fondo):
    """persona encima del fondo: frente * alfa + fondo * (1 - alfa). Todo uint8 alto x ancho x 3; alfa alto x ancho."""
    a = alfa[..., None]
    sal = frente.astype(np.float32) * a + fondo.astype(np.float32) * (1.0 - a)
    return np.clip(sal + 0.5, 0, 255).astype(np.uint8)


def un_cuadro(rgb, params, recortador=None, pasadas=4):
    """Para la vista previa: un cuadro suelto con el fondo cambiado. Como el modelo aprende del video, se le pasa el mismo
    cuadro unas veces para que el borde se asiente. Devuelve el array RGB."""
    r = recortador or Recortador()
    r.reiniciar()
    alfa = frente = None
    for _ in range(max(1, pasadas)):
        alfa, frente = r.paso(rgb)
    alto, ancho = rgb.shape[:2]
    return componer(frente, alfa, Fondo(params, ancho, alto).detras(rgb))
