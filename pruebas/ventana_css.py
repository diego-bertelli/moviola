# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Ayudante de las pruebas de ventana: dejar la ventana de modo que la PÁGINA mida lo que se pide.

`window.resize(ancho, alto)` de pywebview trabaja en píxeles físicos y con el marco de la ventana, y la página mide en píxeles CSS. En una
pantalla al 125 % (la de la PC de Diego), pedir 390 x 844 deja una página de 300 x 644, y las pruebas de «celular» o de «ventana chica»
terminan probando una pantalla más angosta que la que dicen. `poner` pide el tamaño, mide `innerWidth` e `innerHeight` y corrige hasta
que coincidan (con 1 px de margen). Con una escala del 100 % también anda: solo corrige el marco.
"""
import json
import time


def poner(w, ancho, alto, espera=0.7, intentos=5):
    """Deja la página de la ventana de `ancho` x `alto` píxeles CSS. Devuelve [innerWidth, innerHeight, devicePixelRatio]."""
    pedido = [float(ancho), float(alto)]
    medida = [0, 0, 1.0]
    for _ in range(intentos):
        w.resize(int(round(pedido[0])), int(round(pedido[1])))
        time.sleep(espera)
        medida = json.loads(w.evaluate_js("JSON.stringify([window.innerWidth, window.innerHeight, window.devicePixelRatio])"))
        dx, dy = ancho - medida[0], alto - medida[1]
        if abs(dx) <= 1 and abs(dy) <= 1:
            break
        escala = medida[2] or 1.0
        pedido[0] += dx * escala
        pedido[1] += dy * escala
    return medida
