# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Animaciones Lottie de prueba, escritas acá (no son de nadie más): se sabe de antemano qué tiene que verse en cada cuadro.

    caja(ruta)      un cuadrado rojo de 40 px que cruza una imagen de 200x100 de izquierda a derecha en 30 cuadros (1 segundo)
    centro_de(k)    dónde está el centro del cuadrado en el cuadro k (en píxeles de la animación, de 0 a 200)
    cuadro(k, w, h) lo que tendría que dibujar la página en el cuadro k, hecho con Pillow: para probar sin ventana
    bordes(k, w)    la primera y la última columna de píxeles que ocupa el cuadrado en esa imagen de Pillow
"""
import io
import json

ANCHO, ALTO, FPS, CUADROS, LADO = 200, 100, 30, 30, 40
X0, X1 = 30.0, 170.0
ROJO = (255, 0, 0)


def _fijo(v):
    return {"a": 0, "k": v}


AZUL = (0, 0, 255)
IMAGEN = (10, 10, 20)           # dónde va la imagen incluida (x, y de su esquina) y cuánto mide de lado, en píxeles de la animación


def _imagen_incluida():
    """Un PNG azul de 20x20 escrito adentro del archivo (data:), como hace After Effects con «incluir las imágenes»."""
    import base64
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (IMAGEN[2], IMAGEN[2]), AZUL).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def datos(cuadros=CUADROS, fps=FPS, nombre="caja", sonido=False, sin_opacidad=False, sin_color=False, imagen=False):
    """El Lottie del cuadrado que cruza. Todo adentro del archivo: sin expresiones ni letras, y sin imágenes salvo `imagen`.
    imagen: además, un cuadrado azul quieto arriba a la izquierda que es una IMAGEN incluida en el archivo.
    sonido: con una capa de sonido además (Moviola la saca y avisa).
    sin_opacidad: sin la opacidad del relleno ni la del grupo, como las que salen de stickers de Telegram (Moviola las completa).
    sin_color: sin el color del relleno. Pasa la revisión, pero lottie-web no la puede armar: sirve para probar ese error."""
    forma = {"ty": "gr", "nm": "grupo", "it": [
        {"ty": "rc", "nm": "cuadrado", "d": 1, "s": _fijo([LADO, LADO]), "p": _fijo([0, 0]), "r": _fijo(0)},
        {"ty": "fl", "nm": "relleno", "c": _fijo([1, 0, 0, 1]), "o": _fijo(100), "r": 1},
        {"ty": "tr", "p": _fijo([0, 0]), "a": _fijo([0, 0]), "s": _fijo([100, 100]), "r": _fijo(0), "o": _fijo(100),
         "sk": _fijo(0), "sa": _fijo(0)}]}
    capa = {"ddd": 0, "ind": 1, "ty": 4, "nm": "caja", "sr": 1, "ao": 0, "ip": 0, "op": cuadros, "st": 0, "bm": 0,
            "ks": {"o": _fijo(100), "r": _fijo(0), "a": _fijo([0, 0, 0]), "s": _fijo([100, 100, 100]),
                   "p": {"a": 1, "k": [{"t": 0, "s": [X0, ALTO / 2.0, 0], "i": {"x": [1], "y": [1]}, "o": {"x": [0], "y": [0]}},
                                       {"t": cuadros - 1, "s": [X1, ALTO / 2.0, 0]}]}},
            "shapes": [forma]}
    if sin_opacidad:
        del forma["it"][1]["o"], forma["it"][2]["o"]
    if sin_color:
        del forma["it"][1]["c"]
    capas, archivos = [capa], []
    if sonido:
        capas.append({"ddd": 0, "ind": 2, "ty": 6, "nm": "sonido", "sr": 1, "ao": 0, "ip": 0, "op": cuadros, "st": 0, "bm": 0})
    if imagen:
        archivos.append({"id": "imagen_0", "w": IMAGEN[2], "h": IMAGEN[2], "u": "", "p": _imagen_incluida(), "e": 1})
        capas.append({"ddd": 0, "ind": 3, "ty": 2, "nm": "foto", "refId": "imagen_0", "sr": 1, "ao": 0, "ip": 0, "op": cuadros, "st": 0, "bm": 0,
                      "ks": {"o": _fijo(100), "r": _fijo(0), "p": _fijo([IMAGEN[0], IMAGEN[1], 0]), "a": _fijo([0, 0, 0]), "s": _fijo([100, 100, 100])}})
    return {"v": "5.7.4", "fr": fps, "ip": 0, "op": cuadros, "w": ANCHO, "h": ALTO, "nm": nombre, "ddd": 0, "assets": archivos, "layers": capas}


def caja(ruta, **mas):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos(**mas), f)
    return ruta


def centro_de(k, cuadros=CUADROS):
    """El centro del cuadrado en el cuadro k de la animación, en sus propios píxeles."""
    return X0 + (X1 - X0) * min(max(k, 0), cuadros - 1) / float(cuadros - 1)


def bordes(k, ancho, cuadros=CUADROS):
    """(primera columna, última columna) del cuadrado en el cuadro k de una imagen de `ancho` píxeles hecha por `cuadro`."""
    e = ancho / float(ANCHO)
    lado = max(1, int(round(LADO * e)))
    izq = int(round(centro_de(k, cuadros) * e - lado / 2.0))
    return izq, izq + lado - 1


def cuadro(k, ancho, alto, cuadros=CUADROS, formato="PNG"):
    """El cuadro k como lo dibujaría la página a `ancho` x `alto`: bytes de un PNG con fondo transparente."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    izq, der = bordes(k, ancho, cuadros)
    arriba = (alto - (der - izq + 1)) // 2
    ImageDraw.Draw(im).rectangle([izq, arriba, der, arriba + der - izq], fill=ROJO + (255,))
    buf = io.BytesIO()
    im.save(buf, formato)
    return buf.getvalue()
