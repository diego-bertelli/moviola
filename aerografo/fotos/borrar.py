# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Borrar objetos: la persona pinta lo que sobra y un modelo de relleno (inpainting) inventa lo que había detrás.

El modelo es LaMa «big-lama» (Roman Suvorov y otros, Apache-2.0) en ONNX, exportado por Carve
(huggingface.co/Carve/LaMa-ONNX, archivo lama_fp32.onnx, 208 MB). Lo bajó Diego con permiso el 2026-12-09 a
%LOCALAPPDATA%\\Programs\\LaMa y se verifica su SHA-256 antes de usarlo. El modelo trabaja SIEMPRE a 512×512, así que:

  1. Se agrupan las manchas pintadas que están cerca (cada grupo es un trabajo aparte).
  2. De cada grupo se recorta un cuadrado de la foto, con contexto alrededor, se lo lleva a 512×512 y se rellena.
  3. El relleno vuelve al tamaño del recorte y se pega SOLO sobre lo pintado (con un borde suave): el resto de la foto, a
     tamaño completo, queda exactamente como estaba.

Nota de licencia: el código y los pesos están en Apache-2.0, pero se entrenó con Places365, cuyas condiciones de descarga son
de investigación y educación. Aerografo es software libre y gratuito; si algún día se vendiera, habría que revisarlo.
"""

import hashlib
import os

import numpy as np
from PIL import Image, ImageFilter

from fotos import fondo as _fondo
from motor import carpeta_programas, gancho_de_prueba, es_android, como_conseguir

MODELO = {"archivo": "lama_fp32.onnx", "carpeta": "LaMa", "env": "AEROGRAFO_BORRAR", "nombre": "LaMa",
          "sha256": "1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6", "tam": 208044816}
ENV = MODELO["env"]
LADO = 512
UMBRAL = 64                        # la máscara que llega es 0..255; desde acá cuenta como «pintado»
_verificados = set()
_sesiones = {}                     # la sesión de ONNX tarda unos segundos en abrirse: se abre una vez por programa


class ErrorBorrar(RuntimeError):
    pass


def buscar():
    env = gancho_de_prueba(ENV)
    if env:
        return env if os.path.isfile(env) else None
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for c in (os.path.join(carpeta_programas(), MODELO["carpeta"], MODELO["archivo"]),
              os.path.join(aqui, "bin", MODELO["carpeta"], MODELO["archivo"])):
        if os.path.isfile(c):
            return c
    return None


def falta():
    """Texto si falta algo para borrar objetos, o None."""
    ruta = buscar()
    if ruta and ruta.lower().endswith(".py"):
        return None
    if not _fondo.hay_motor():
        return "Falta ONNX Runtime, el motor de la inteligencia artificial (pip install onnxruntime)."
    if not ruta:
        if es_android():
            return "Falta el modelo %s. " % MODELO["nombre"] + como_conseguir(MODELO["nombre"], MODELO["archivo"], MODELO["carpeta"])
        return "Falta el modelo %s (%s) en %s." % (MODELO["nombre"], MODELO["archivo"], os.path.join(carpeta_programas(), MODELO["carpeta"]))
    return None


def _verificar(ruta):
    if ruta in _verificados or gancho_de_prueba(ENV):
        return
    if os.path.getsize(ruta) != MODELO["tam"]:
        raise ErrorBorrar("El modelo %s no tiene el tamaño esperado: bajalo de nuevo." % MODELO["nombre"])
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            h.update(trozo)
    if h.hexdigest() != MODELO["sha256"]:
        raise ErrorBorrar("El modelo %s no pasó la verificación (SHA-256): no se usa. Bajalo de nuevo." % MODELO["nombre"])
    _verificados.add(ruta)


# ------------------------------------------------------------------------------------------------ agrupar manchas
def grupos(pintado, rejilla=96, cerca=2):
    """pintado: array bool (alto × ancho). Devuelve una lista de cajas (x0, y0, x1, y1) ajustadas a lo pintado, una por grupo de
    manchas cercanas entre sí (a menos de `cerca` casilleros de una rejilla de `rejilla` casilleros de lado)."""
    alto, ancho = pintado.shape
    paso = max(1.0, max(alto, ancho) / float(rejilla))
    gw, gh = int(np.ceil(ancho / paso)), int(np.ceil(alto / paso))
    chico = np.asarray(Image.fromarray(np.uint8(pintado) * 255, "L").resize((gw, gh), Image.Resampling.BOX)) > 0
    d = chico.copy()
    for dy in range(-cerca, cerca + 1):
        for dx in range(-cerca, cerca + 1):
            d |= np.roll(np.roll(chico, dy, axis=0), dx, axis=1)
    visto = np.zeros_like(d)
    cajas = []
    for y in range(gh):
        for x in range(gw):
            if not d[y, x] or visto[y, x]:
                continue
            pila, celdas = [(y, x)], []
            visto[y, x] = True
            while pila:
                cy, cx = pila.pop()
                celdas.append((cy, cx))
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    if 0 <= ny < gh and 0 <= nx < gw and d[ny, nx] and not visto[ny, nx]:
                        visto[ny, nx] = True
                        pila.append((ny, nx))
            ys, xs = [c[0] for c in celdas], [c[1] for c in celdas]
            y0, y1 = int(min(ys) * paso), min(alto, int((max(ys) + 1) * paso) + 1)
            x0, x1 = int(min(xs) * paso), min(ancho, int((max(xs) + 1) * paso) + 1)
            sub = pintado[y0:y1, x0:x1]
            if not sub.any():
                continue
            fy, fx = np.where(sub.any(axis=1))[0], np.where(sub.any(axis=0))[0]
            cajas.append((x0 + int(fx[0]), y0 + int(fy[0]), x0 + int(fx[-1]) + 1, y0 + int(fy[-1]) + 1))
    return cajas


# ------------------------------------------------------------------------------------------------ el relleno
def _modelo(gpu):
    ruta = buscar()
    if ruta.lower().endswith(".py"):                  # el de mentira de las pruebas: rellenar(imagen 512×512×3 uint8, máscara 512×512 bool)
        import importlib.util
        spec = importlib.util.spec_from_file_location("borrar_falso", ruta)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return lambda img, m: np.asarray(mod.rellenar(img, m), np.uint8)
    _verificar(ruta)
    s = _sesiones.get((ruta, gpu))
    if s is None:
        try:
            s = _sesiones[(ruta, gpu)] = _fondo._sesion(ruta, gpu)
        except _fondo.ErrorFondo as e:
            raise ErrorBorrar(str(e))

    def correr(img, m):
        x = (img.astype(np.float32) / 255.0).transpose(2, 0, 1)[None]
        salida = s.run(None, {"image": x, "mask": m.astype(np.float32)[None, None]})[0][0]
        return np.clip(salida.transpose(1, 2, 0), 0, 255).astype(np.uint8)
    return correr


def _ventana(caja, ancho, alto):
    """Cuadrado de la foto que se le da al modelo: la caja con contexto alrededor, de al menos 512 px (para no agrandar)."""
    x0, y0, x1, y1 = caja
    lado = int(max(x1 - x0, y1 - y0) * 1.8) + 32
    lado = min(max(lado, LADO), min(ancho, alto))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    vx = min(max(0, cx - lado // 2), ancho - lado)
    vy = min(max(0, cy - lado // 2), alto - lado)
    return vx, vy, vx + lado, vy + lado


def _partir(caja, ancho, alto):
    """Un trazo largo no entra en una sola ventana (que no puede pasar del lado corto de la foto): se corta a lo largo en tramos.
    Devuelve [(caja, recortado)]; `recortado` es True si la caja es un tramo (hay que borrar solo lo pintado dentro de ella)."""
    x0, y0, x1, y1 = caja
    tope = max(LADO // 2, int((min(ancho, alto) - 32) / 1.8))
    if max(x1 - x0, y1 - y0) <= tope:
        return [(caja, False)]
    tramos = []
    for ax in range(x0, x1, tope):
        for ay in range(y0, y1, tope):
            tramos.append(((ax, ay, min(ax + tope, x1), min(ay + tope, y1)), True))
    return tramos


def rellenar(img, mascara, gpu=None, cancelar=None):
    """img: PIL RGB. mascara: PIL «L» del mismo tamaño (blanco = borrar). Devuelve [(caja, PIL RGB)] con lo que hay que pegar
    en cada caja de la foto. No modifica `img`."""
    problema = falta()
    if problema:
        raise ErrorBorrar(problema)
    if mascara.size != img.size:
        mascara = mascara.resize(img.size, Image.Resampling.BILINEAR)
    pintado = np.asarray(mascara) >= UMBRAL
    if not pintado.any():
        raise ErrorBorrar("Pintá primero lo que querés borrar.")
    if gpu is None:
        gpu = os.environ.get("AEROGRAFO_GPU") == "1"
    correr = _modelo(gpu)
    ancho, alto = img.size
    trabajo = img.convert("RGB").copy()      # va recibiendo los rellenos: el segundo grupo ya ve el primero
    resultado = []
    trozos = [t for caja in grupos(pintado) for t in _partir(tuple(caja), ancho, alto)]
    for caja, tramo in trozos:
        if cancelar is not None and cancelar():
            raise ErrorBorrar("Cancelado.")
        v = _ventana(caja, ancho, alto)
        lado = v[2] - v[0]
        recorte = trabajo.crop(v)
        pint = pintado[v[1]:v[3], v[0]:v[2]]
        if tramo:                       # de un trazo largo, cada tramo borra solo lo suyo
            solo = np.zeros_like(pint)
            solo[caja[1] - v[1]:caja[3] - v[1], caja[0] - v[0]:caja[2] - v[0]] = pint[caja[1] - v[1]:caja[3] - v[1], caja[0] - v[0]:caja[2] - v[0]]
            pint = solo
        marca = Image.fromarray(np.uint8(pint) * 255, "L")
        chica_img = np.asarray(recorte.resize((LADO, LADO), Image.Resampling.LANCZOS))
        chica_marca = marca.resize((LADO, LADO), Image.Resampling.BILINEAR)
        m = np.asarray(chica_marca.filter(ImageFilter.MaxFilter(7))) > 20     # un poco más ancha que lo pintado
        relleno = Image.fromarray(correr(chica_img, m)).resize((lado, lado), Image.Resampling.BICUBIC)
        # el borde suave: lo pintado, agrandado y difuminado, a tamaño de recorte
        alfa = Image.fromarray(np.uint8(m) * 255, "L").filter(ImageFilter.GaussianBlur(2.0)).resize((lado, lado), Image.Resampling.BICUBIC)
        pegado = Image.composite(relleno, recorte, alfa)
        trabajo.paste(pegado, v[:2])
        resultado.append((v, pegado))
    return resultado
