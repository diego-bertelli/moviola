# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Elegir un objeto tocándolo: la persona toca la foto (y, si hace falta, toca lo que NO es) y el modelo dibuja el contorno.

El modelo es SAM 2.1 Hiera-Tiny (Meta, Apache-2.0) en la exportación ONNX de auiphc (Apache-2.0), versión int8 de 74 MB, la
misma que usa Moviola. Está en %LOCALAPPDATA%\\Programs\\SAM2\\sam2.1-tiny-w8 (la deja Moviola; Aerografo no baja nada acá).
De las cinco partes del modelo para video, con una foto sola se usan dos: el codificador de imagen (lento, unos segundos en el
procesador: se hace UNA vez por foto) y el decodificador de máscara (instantáneo: se repite con cada toque).

La máscara sale en 0 / 255 con el tamaño de la imagen que se le dio.
"""

import importlib.util
import json
import os

import numpy as np
from PIL import Image, ImageFilter
from motor import carpeta_programas, gancho_de_prueba, es_android, como_conseguir

CARPETA = "SAM2"
VERSION = "sam2.1-tiny-w8"
ARCHIVOS = ("vision_encoder.onnx", "mask_decoder.onnx", "constants.json")
ENV = "AEROGRAFO_SAM2"           # solo para las pruebas: carpeta del modelo, o un .py de mentira con la clase Selector
LADO = 1024                     # el modelo mira la imagen llevada a 1024 × 1024
LADO_TRABAJO = 2048             # la máscara se calcula para una copia de hasta este lado
MAX_TOQUES = 24
LADO_LIMPIEZA = 256             # las manchas se buscan en una copia chica (rápido); después se aplican a la máscara grande
ISLA_MIN = 0.15                 # una isla se queda si mide al menos esto de la más grande (o si la tocaron)
AGUJERO_MAX = 0.02              # un agujero se tapa si mide menos que esto de lo elegido (o si lo tocaron para sacarlo)


class ErrorSeleccion(RuntimeError):
    pass


def hay_motor():
    from motor import onnx as _onnx         # en el teléfono, ONNX Runtime de Java (motor/onnx.py)
    return _onnx.disponible()


def buscar():
    env = gancho_de_prueba(ENV)
    if env:
        if env.lower().endswith(".py"):
            return env if os.path.isfile(env) else None
        return env if all(os.path.isfile(os.path.join(env, a)) for a in ARCHIVOS) else None
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for c in (os.path.join(carpeta_programas(), CARPETA, VERSION), os.path.join(aqui, "bin", CARPETA, VERSION)):
        if all(os.path.isfile(os.path.join(c, a)) for a in ARCHIVOS):
            return c
    return None


def falta():
    """Texto si falta algo para elegir objetos tocándolos, o None."""
    ruta = buscar()
    if ruta and ruta.lower().endswith(".py"):
        return None
    if not hay_motor():
        return "Falta ONNX Runtime, el motor de la inteligencia artificial (pip install onnxruntime)."
    if not ruta:
        if es_android():
            return "Falta el modelo SAM 2. " + como_conseguir("Seguir objetos", "sus archivos", os.path.join(CARPETA, VERSION))
        return "Falta el modelo SAM 2 (se instala con Moviola) en %s." % os.path.join(carpeta_programas(), CARPETA, VERSION)
    return None


def _etiquetar(mapa):
    """mapa: array bool. Devuelve (etiquetas int32 con 0 = nada, cantidad) agrupando vecinos de a 4."""
    h, w = mapa.shape
    et = np.zeros((h, w), np.int32)
    n = 0
    for y0, x0 in zip(*np.nonzero(mapa)):
        if et[y0, x0]:
            continue
        n += 1
        et[y0, x0] = n
        pila = [(y0, x0)]
        while pila:
            y, x = pila.pop()
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and mapa[yy, xx] and not et[yy, xx]:
                    et[yy, xx] = n
                    pila.append((yy, xx))
    return et, n


def limpiar(mascara, toques):
    """Prolija la máscara del modelo: saca las islas sueltas, tapa los agujeros chicos y alisa el borde.
    mascara: uint8 0/255 (alto × ancho). toques: [(x, y, positivo)] en fracciones. Devuelve uint8 0/255."""
    h, w = mascara.shape
    if not mascara.any():
        return mascara
    k = LADO_LIMPIEZA / float(max(w, h))
    cw, ch = max(1, round(w * k)), max(1, round(h * k))
    chica = np.asarray(Image.fromarray(mascara, "L").resize((cw, ch), Image.BOX)) >= 128
    pos = [(min(cw - 1, int(x * cw)), min(ch - 1, int(y * ch))) for x, y, p in toques if p]
    neg = [(min(cw - 1, int(x * cw)), min(ch - 1, int(y * ch))) for x, y, p in toques if not p]
    # 1. islas: se quedan la grande, las parecidas en tamaño y las que la persona tocó
    et, n = _etiquetar(chica)
    if n:
        areas = np.bincount(et.ravel(), minlength=n + 1)
        areas[0] = 0
        quedan = {i for i in range(1, n + 1) if areas[i] >= ISLA_MIN * areas.max()}
        quedan |= {int(et[y, x]) for x, y in pos if et[y, x]}
        chica &= np.isin(et, list(quedan))
    # 2. agujeros: el fondo que no toca el borde de la foto y es chico se tapa (salvo si le tocaron para sacarlo)
    vacio = ~chica
    ev, nv = _etiquetar(vacio)
    if nv:
        areas = np.bincount(ev.ravel(), minlength=nv + 1)
        borde = set(np.unique(np.concatenate([ev[0], ev[-1], ev[:, 0], ev[:, -1]])).tolist())
        tope = AGUJERO_MAX * max(1, int(chica.sum()))
        tocados = {int(ev[y, x]) for x, y in neg if ev[y, x]}
        tapar = [i for i in range(1, nv + 1) if i not in borde and i not in tocados and areas[i] <= tope]
        if tapar:
            chica |= np.isin(ev, tapar)
    # 3. se aplica a la máscara grande: solo se saca lo que la copia chica descartó, y se agrega lo tapado
    base = np.asarray(Image.fromarray((chica * 255).astype(np.uint8), "L").resize((w, h), Image.NEAREST)) > 0
    margen = max(1, round(max(w, h) / LADO_LIMPIEZA)) * 2 + 1
    cerca = np.asarray(Image.fromarray((base * 255).astype(np.uint8), "L").filter(ImageFilter.MaxFilter(margen))) > 0
    grande = (mascara >= 128) & cerca
    agregado = base & ~grande
    grande |= agregado & np.asarray(Image.fromarray((base * 255).astype(np.uint8), "L").filter(ImageFilter.MinFilter(margen))) > 0
    # 4. alisar el borde
    lado = 2 * max(1, round(max(w, h) / 600)) + 1
    suave = Image.fromarray((grande * 255).astype(np.uint8), "L").filter(ImageFilter.MedianFilter(lado))
    return np.asarray(suave).copy()


def pintar(mascara, trazos):
    """Aplica a la máscara (uint8 0/255) los trazos hechos con el pincel de refinado, en orden: cada uno suma (255) o resta (0).
    trazo: {"r": radio en fracciones del ancho, "mas": bool, "p": [[x, y], ...] en fracciones}."""
    from PIL import ImageDraw
    img = Image.fromarray(mascara, "L")
    g = ImageDraw.Draw(img)
    W, H = img.size
    for t in trazos:
        r = max(0.5, t["r"] * W)
        v = 255 if t["mas"] else 0
        pts = [(x * W, y * H) for x, y in t["p"]]
        for x, y in pts:
            g.ellipse((x - r, y - r, x + r, y + r), fill=v)
        if len(pts) > 1:
            g.line(pts, fill=v, width=max(1, round(2 * r)))
    return np.asarray(img).copy()


class Selector:
    """`fijar(rgb)` mira la foto una vez; `mascara(toques)` devuelve la máscara (alto × ancho, uint8 0/255) de lo tocado.
    toques: [(x, y, positivo)] en fracciones (0 a 1) de la foto."""

    def __init__(self, gpu=None):
        ruta = buscar()
        if not ruta:
            raise ErrorSeleccion(falta() or "Falta el modelo para elegir objetos.")
        self._falso = None
        if ruta.lower().endswith(".py"):
            spec = importlib.util.spec_from_file_location("seleccion_falso", ruta)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self._falso = mod.Selector()
            return
        try:
            from motor import onnx as _onnx
            ort = _onnx.cargar()
            if ort is None:
                raise ImportError("onnxruntime")
        except Exception:
            raise ErrorSeleccion(falta())
        ort.set_default_logger_severity(3)
        try:
            with open(os.path.join(ruta, "constants.json"), encoding="utf-8") as f:
                c = json.load(f)
            self._media = np.array(c["image_mean"], np.float32)
            self._desvio = np.array(c["image_std"], np.float32)
        except (OSError, ValueError, KeyError) as e:
            raise ErrorSeleccion("El modelo SAM 2 está incompleto: %s" % e)
        if gpu is None:
            gpu = os.environ.get("AEROGRAFO_GPU") == "1"
        proveedores = ["CPUExecutionProvider"]
        if gpu and "DmlExecutionProvider" in ort.get_available_providers():
            proveedores.insert(0, "DmlExecutionProvider")
        opciones = ort.SessionOptions()
        opciones.enable_mem_pattern = False
        try:
            self._s = {g: ort.InferenceSession(os.path.join(ruta, g + ".onnx"), opciones, providers=proveedores)
                       for g in ("vision_encoder", "mask_decoder")}
        except Exception as e:
            raise ErrorSeleccion("No pude abrir el modelo SAM 2: %s" % e)
        self._e = None
        self.tam = None

    def _correr(self, g, **kw):
        s = self._s[g]
        return dict(zip([o.name for o in s.get_outputs()], s.run(None, kw)))

    def fijar(self, rgb):
        """rgb: array uint8 (alto, ancho, 3)."""
        self.tam = (rgb.shape[1], rgb.shape[0])
        if self._falso is not None:
            return self._falso.fijar(rgb)
        a = np.asarray(Image.fromarray(rgb).resize((LADO, LADO), Image.BILINEAR), np.float32) / 255.0
        self._e = self._correr("vision_encoder", pixel_values=((a - self._media) / self._desvio).transpose(2, 0, 1)[None].copy())

    def mascara(self, toques, caja=None):
        """toques: [(x, y, positivo)]; caja: (x0, y0, x1, y1) en fracciones, opcional (con SAM 2 una caja manda mucho: es la forma
        más precisa de decir «es esto de acá»)."""
        if not toques and not caja:
            raise ErrorSeleccion("Tocá el objeto que querés elegir.")
        if len(toques) > MAX_TOQUES:
            raise ErrorSeleccion("Son demasiados toques: limpiá y empezá de nuevo.")
        w, h = self.tam
        if self._falso is not None:
            return self._falso.mascara(toques, caja)
        f = lambda v: min(1.0, max(0.0, v)) * LADO
        puntos, rotulos = [], []
        if caja:                                  # las esquinas de la caja llevan las etiquetas 2 (arriba-izquierda) y 3 (abajo-derecha)
            puntos += [[f(caja[0]), f(caja[1])], [f(caja[2]), f(caja[3])]]
            rotulos += [2, 3]
        puntos += [[f(x), f(y)] for x, y, _ in toques]
        rotulos += [1 if p else 0 for _, _, p in toques]
        coords = np.array([[puntos]], np.float32)
        etiquetas = np.array([[rotulos]], np.int32)
        e = self._e
        d = self._correr("mask_decoder", feats0=e["feats0"], feats1=e["feats1"], feats2_cond=e["feats2_no_mem"],
                         input_points=coords, input_labels=etiquetas)
        m = Image.fromarray(np.asarray(d["high_res_mask"])[0, 0].astype(np.float32), mode="F").resize((w, h), Image.BILINEAR)
        centro = [((caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2, True)] if caja else []
        return limpiar((np.asarray(m) > 0).astype(np.uint8) * 255, list(toques) + centro)
