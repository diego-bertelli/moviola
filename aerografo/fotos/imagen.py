# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Procesar una imagen: geometría (giro, enderezar, espejo, recorte) y ajustes de luz y color.

Todo es NO destructivo: el original no se toca; el «estado» (un diccionario chico) dice qué hacerle, y `renderizar` lo aplica
a una copia. La vista previa y la exportación usan EXACTAMENTE la misma función: la exportación solo la corre con la imagen
completa y por franjas, para no gastar memoria con fotos grandes.

Los ajustes son puntuales (cada píxel por separado, salvo la nitidez), así que se pueden calcular por franjas de filas.
"""

import math
import re
import warnings

import numpy as np
from PIL import Image, ImageChops, ImageFilter, ImageOps

from fotos import capas

Image.MAX_IMAGE_PIXELS = 200_000_000   # más que esto es casi seguro una bomba de descompresión (un PNG chico puede pedir GB de memoria)
warnings.simplefilter("error", Image.DecompressionBombWarning)   # entre 1× y 2× el tope Pillow solo avisaría: acá también se rechaza

# nombre: (mínimo, máximo)
RANGOS = {
    "exposicion": (-3.0, 3.0),     # pasos de luz (EV)
    "contraste": (-1.0, 1.0),
    "luces": (-1.0, 1.0),          # recupera o realza las zonas claras
    "sombras": (-1.0, 1.0),        # abre o cierra las zonas oscuras
    "temperatura": (-1.0, 1.0),    # frío (azul) a cálido (amarillo)
    "tinte": (-1.0, 1.0),          # verde a magenta
    "saturacion": (-1.0, 1.0),
    "vibracion": (-1.0, 1.0),      # satura más lo apagado que lo ya saturado
    "nitidez": (0.0, 1.0),
    "vineta": (-1.0, 1.0),         # negativo oscurece los bordes, positivo los aclara
}
AJ_DEFECTO = {k: 0.0 for k in RANGOS}
AJ_DEFECTO["blanco_negro"] = False

GEO_DEFECTO = {"giro": 0, "angulo": 0.0, "espejo_h": False, "espejo_v": False, "recorte": None}
ANGULO_MAX = 45.0
FRANJA = 512   # filas por franja al calcular los ajustes


# Qué poner donde estaba el fondo (solo cuenta si ya se quitó el fondo; ver fotos/fondo.py)
MODOS_FONDO = ("ninguno", "transparente", "color", "difuminar", "imagen")
FONDO_DEFECTO = {"modo": "ninguno", "color": "#ffffff", "cuanto": 0.5, "borde": 0.0, "suavizado": 0.0, "img": None}   # img: id de una imagen propia


def estado_defecto():
    return {"geo": dict(GEO_DEFECTO), "aj": dict(AJ_DEFECTO), "fondo": dict(FONDO_DEFECTO), "retoques": 0, "mascara": 0, "capas": []}


class ErrorImagen(ValueError):
    pass


def _numero(v, nombre, minimo, maximo):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ErrorImagen("«%s» tiene que ser un número." % nombre)
    return float(min(max(v, minimo), maximo))


def normalizar(estado):
    """Valida un estado y lo devuelve completo y limpio (acota los números, rechaza lo que no entiende)."""
    if not isinstance(estado, dict):
        raise ErrorImagen("El estado tiene que ser un diccionario.")
    limpio = estado_defecto()
    aj = estado.get("aj", {})
    geo = estado.get("geo", {})
    fondo = estado.get("fondo", {})
    if not isinstance(aj, dict) or not isinstance(geo, dict) or not isinstance(fondo, dict):
        raise ErrorImagen("Estado inválido.")
    if set(estado) - {"aj", "geo", "fondo", "retoques", "mascara", "capas"}:
        raise ErrorImagen("Estado inválido.")
    retoques = estado.get("retoques", 0)
    if isinstance(retoques, bool) or not isinstance(retoques, int) or retoques < 0:
        raise ErrorImagen("«retoques» tiene que ser un entero que no sea negativo.")
    limpio["retoques"] = retoques
    mascara = estado.get("mascara", 0)
    if isinstance(mascara, bool) or not isinstance(mascara, int) or mascara < 0:
        raise ErrorImagen("«mascara» tiene que ser un entero que no sea negativo.")
    limpio["mascara"] = mascara          # cuál de las máscaras de «quitar el fondo» usa este paso del historial (0 = ninguna)
    try:
        limpio["capas"] = capas.normalizar(estado.get("capas", []))
    except capas.ErrorCapas as e:
        raise ErrorImagen(str(e))
    for k, v in fondo.items():
        if k == "modo":
            if v not in MODOS_FONDO:
                raise ErrorImagen("Ese modo de fondo no existe.")
            limpio["fondo"][k] = v
        elif k == "color":
            if not isinstance(v, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
                raise ErrorImagen("El color tiene que ser como #ffffff.")
            limpio["fondo"][k] = v.lower()
        elif k in ("cuanto", "suavizado"):
            limpio["fondo"][k] = round(_numero(v, k, 0.0, 1.0), 4)
        elif k == "borde":
            limpio["fondo"][k] = round(_numero(v, k, -1.0, 1.0), 4)
        elif k == "img":
            if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0):
                raise ErrorImagen("La imagen de fondo tiene que ser un número de imagen o nada.")
            limpio["fondo"][k] = v
        else:
            raise ErrorImagen("Dato de fondo desconocido: %r." % (k,))
    for k, v in aj.items():
        if k == "blanco_negro":
            if not isinstance(v, bool):
                raise ErrorImagen("«blanco_negro» tiene que ser verdadero o falso.")
            limpio["aj"][k] = v
        elif k in RANGOS:
            limpio["aj"][k] = round(_numero(v, k, *RANGOS[k]), 4)
        else:
            raise ErrorImagen("Ajuste desconocido: %r." % (k,))
    for k, v in geo.items():
        if k == "giro":
            if isinstance(v, bool) or not isinstance(v, int):
                raise ErrorImagen("«giro» tiene que ser un entero.")
            limpio["geo"][k] = v % 4
        elif k == "angulo":
            limpio["geo"][k] = round(_numero(v, k, -ANGULO_MAX, ANGULO_MAX), 3)
        elif k in ("espejo_h", "espejo_v"):
            if not isinstance(v, bool):
                raise ErrorImagen("«%s» tiene que ser verdadero o falso." % k)
            limpio["geo"][k] = v
        elif k == "recorte":
            if v is None:
                limpio["geo"][k] = None
                continue
            if not isinstance(v, (list, tuple)) or len(v) != 4:
                raise ErrorImagen("«recorte» son cuatro números: x, y, ancho y alto.")
            x, y, w, h = (_numero(n, "recorte", 0.0, 1.0) for n in v)
            if w < 0.001 or h < 0.001:
                raise ErrorImagen("El recorte es demasiado chico.")
            x, y = min(x, 1.0 - 0.001), min(y, 1.0 - 0.001)
            w, h = min(w, 1.0 - x), min(h, 1.0 - y)
            limpio["geo"][k] = [round(x, 5), round(y, 5), round(w, 5), round(h, 5)]
        else:
            raise ErrorImagen("Dato de geometría desconocido: %r." % (k,))
    if limpio["geo"]["recorte"] == [0.0, 0.0, 1.0, 1.0]:
        limpio["geo"]["recorte"] = None
    return limpio


# ----------------------------------------------------------------------------------------------------------- abrir
def preparar(img):
    """Imagen recién abierta → RGB o RGBA, con el giro del EXIF aplicado (la cámara guarda el giro aparte)."""
    img.load()
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:                          # un EXIF roto no impide abrir la foto: se deja como está
        pass
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        return img.convert("RGBA")
    if img.mode in ("I;16", "I", "F"):
        arr = np.asarray(img, dtype=np.float32)
        # el blanco es el máximo del formato, no el de esta foto: si no, una foto casi negra salía clara
        pico = float(arr.max())
        if img.mode == "I;16":
            top = 65535.0
        elif img.mode == "I":
            top = 255.0 if pico <= 255 else 65535.0 if pico <= 65535 else pico
        else:
            top = 1.0 if pico <= 1.0 else 255.0 if pico <= 255 else pico
        top = top or 1.0
        return Image.fromarray(np.uint8(np.clip(arr / top * 255.0, 0, 255))).convert("RGB")
    return img.convert("RGB")


# -------------------------------------------------------------------------------------------------------- geometría
def rect_inscrito(w, h, grados):
    """Tamaño del rectángulo más grande, con la misma proporción que w×h, que entra dentro de w×h girado `grados`."""
    a = abs(math.radians(grados)) % math.pi
    if a > math.pi / 2:
        a = math.pi - a
    sen, cos = math.sin(a), math.cos(a)
    # un rectángulo W×H centrado entra en el girado si W·cos + H·sen <= w  y  W·sen + H·cos <= h
    escala = min(1.0 / (cos + (h / w) * sen), 1.0 / ((w / h) * sen + cos))
    return w * escala, h * escala


def aplicar_geometria(img, geo, con_recorte=True):
    g = geo
    giros = {0: None, 1: Image.Transpose.ROTATE_270, 2: Image.Transpose.ROTATE_180, 3: Image.Transpose.ROTATE_90}
    if giros[g["giro"] % 4] is not None:
        img = img.transpose(giros[g["giro"] % 4])
    if g["espejo_h"]:
        img = ImageOps.mirror(img)
    if g["espejo_v"]:
        img = ImageOps.flip(img)
    if abs(g["angulo"]) > 0.01:
        w, h = img.size
        relleno = (0, 0, 0, 0) if img.mode == "RGBA" else (0, 0, 0)
        girada = img.rotate(g["angulo"], resample=Image.Resampling.BICUBIC, expand=True, fillcolor=relleno)
        wr, hr = rect_inscrito(w, h, g["angulo"])
        cw, ch = girada.size
        wr, hr = max(1, min(cw, int(wr))), max(1, min(ch, int(hr)))
        x0, y0 = (cw - wr) // 2, (ch - hr) // 2
        img = girada.crop((x0, y0, x0 + wr, y0 + hr))
    if con_recorte and g["recorte"]:
        x, y, rw, rh = g["recorte"]
        w, h = img.size
        x0, y0 = int(round(x * w)), int(round(y * h))
        x1, y1 = int(round((x + rw) * w)), int(round((y + rh) * h))
        x0, y0 = min(max(0, x0), w - 1), min(max(0, y0), h - 1)
        x1, y1 = min(max(x0 + 1, x1), w), min(max(y0 + 1, y1), h)
        img = img.crop((x0, y0, x1, y1))
    return img


def marco(ancho, alto, geo):
    """Tamaño (ancho, alto) de la foto después del giro y el enderezado, antes del recorte (el recorte se mide sobre ese marco)."""
    w, h = (alto, ancho) if geo["giro"] % 2 else (ancho, alto)
    if abs(geo["angulo"]) > 0.01:
        w, h = rect_inscrito(w, h, geo["angulo"])
    return float(w), float(h)


def recorte_de_preset(rec, ancho, alto, geo):
    """Recorte [x, y, ancho, alto] (fracciones del marco) para una foto de ancho×alto, a partir del recorte guardado en un preset:
    {"rect": [x, y, w, h], "proporcion": ancho/alto del recorte en píxeles, "marco": ancho/alto del marco de la foto donde se hizo}.
    En una foto de la misma proporción de marco sale igual; en otra, se toma el rectángulo más grande de esa proporción de recorte,
    centrado donde estaba el original y sin salirse de la foto."""
    gw, gh = marco(ancho, alto, geo)
    x, y, w, h = rec["rect"]
    if abs((gw / gh) / rec["marco"] - 1.0) < 0.005:
        return [x, y, w, h]
    prop = rec["proporcion"]
    cw, ch = (gw, gw / prop) if gw / prop <= gh else (gh * prop, gh)
    cx, cy = (x + w / 2) * gw, (y + h / 2) * gh
    x0 = min(max(0.0, cx - cw / 2), gw - cw)
    y0 = min(max(0.0, cy - ch / 2), gh - ch)
    return [round(x0 / gw, 6), round(y0 / gh, 6), round(cw / gw, 6), round(ch / gh, 6)]


# ---------------------------------------------------------------------------------------------------- luz y color
def _es_neutro(aj):
    return all(aj[k] == 0.0 for k in RANGOS) and not aj["blanco_negro"]


def _ajustar_franja(rgb, aj, y0, alto_total, ancho):
    """rgb: float32 (filas, ancho, 3) entre 0 y 1. Devuelve lo mismo ajustado."""
    x = rgb
    if aj["exposicion"]:
        x = np.power(np.clip(x, 0.0, 1.0), 2.2) * (2.0 ** aj["exposicion"])
        x = np.power(np.clip(x, 0.0, 1.0), 1.0 / 2.2)
    if aj["temperatura"] or aj["tinte"]:
        t, ti = aj["temperatura"], aj["tinte"]
        x = x * np.array([1.0 + 0.25 * t, 1.0 - 0.18 * ti, 1.0 - 0.25 * t], dtype=np.float32)
    if aj["contraste"]:
        x = (x - 0.5) * (1.0 + aj["contraste"]) + 0.5
    if aj["luces"] or aj["sombras"]:
        luz = (x * np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).sum(axis=2, keepdims=True)
        luz = np.clip(luz, 0.0, 1.0)
        x = x + aj["sombras"] * 0.5 * np.square(1.0 - luz) + aj["luces"] * 0.5 * np.square(luz)
    if aj["saturacion"] or aj["vibracion"]:
        gris = (x * np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).sum(axis=2, keepdims=True)
        factor = 1.0 + aj["saturacion"]
        if aj["vibracion"]:
            sat = np.clip(x.max(axis=2, keepdims=True) - x.min(axis=2, keepdims=True), 0.0, 1.0)
            factor = factor + aj["vibracion"] * (1.0 - sat)
        x = gris + (x - gris) * factor
    if aj["vineta"]:
        filas = rgb.shape[0]
        yy = (np.arange(y0, y0 + filas, dtype=np.float32) + 0.5) / alto_total * 2.0 - 1.0
        xx = (np.arange(ancho, dtype=np.float32) + 0.5) / ancho * 2.0 - 1.0
        d = np.sqrt(yy[:, None] ** 2 + xx[None, :] ** 2) / math.sqrt(2.0)
        t = np.square(np.clip((d - 0.3) / 0.7, 0.0, 1.0))
        x = x * (1.0 + 0.9 * aj["vineta"] * t)[:, :, None]
    if aj["blanco_negro"]:
        gris = (np.clip(x, 0.0, 1.0) * np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).sum(axis=2, keepdims=True)
        x = np.repeat(gris, 3, axis=2)
    return np.clip(x, 0.0, 1.0)


def aplicar_ajustes(img, aj):
    """PIL (RGB o RGBA) → PIL del mismo modo con la luz y el color ajustados."""
    if _es_neutro(aj):
        return img
    alfa = img.getchannel("A") if img.mode == "RGBA" else None
    rgb_img = img.convert("RGB")
    ancho, alto = rgb_img.size
    fuente = np.asarray(rgb_img)
    salida = np.empty_like(fuente)
    for y0 in range(0, alto, FRANJA):
        franja = fuente[y0:y0 + FRANJA].astype(np.float32) / 255.0
        res = _ajustar_franja(franja, aj, y0, alto, ancho)
        salida[y0:y0 + FRANJA] = np.uint8(res * 255.0 + 0.5)
    resultado = Image.fromarray(salida, "RGB")
    if aj["nitidez"] > 0:
        radio = max(0.6, max(ancho, alto) * 0.0012)
        resultado = resultado.filter(ImageFilter.UnsharpMask(radius=radio, percent=int(aj["nitidez"] * 160), threshold=2))
    if alfa is not None:
        resultado.putalpha(alfa)
    return resultado


def _alfa(mascara, tam, f):
    """La máscara (array uint8) estirada a `tam`, con el borde y el suavizado que pidió la persona. Devuelve PIL «L»."""
    m = Image.fromarray(mascara, "L").resize(tam, Image.Resampling.BICUBIC)
    if f["borde"] == 0.0 and f["suavizado"] == 0.0:
        return m
    lado = max(tam)
    radio = 0.5 + f["suavizado"] * lado * 0.006
    desenfocada = np.asarray(m.filter(ImageFilter.GaussianBlur(radio)), np.float32) / 255.0
    umbral = 0.5 - 0.4 * f["borde"]              # borde positivo agranda a la persona, negativo la achica
    ancho = 0.1 + 0.9 * f["suavizado"]
    return Image.fromarray(np.uint8(np.clip((desenfocada - umbral) / ancho + 0.5, 0.0, 1.0) * 255.0 + 0.5), "L")


def _poner_fondo(img, f, imagenes=None):
    """img es RGBA (la persona con su máscara de transparencia). Devuelve lo que corresponde al modo de fondo."""
    if f["modo"] == "transparente":
        return img
    rgb = img.convert("RGB")
    if f["modo"] == "imagen":
        propia = (imagenes or {}).get(f.get("img"))
        if propia is None:                                   # la imagen ya no está: se ve como «color», no se rompe
            fondo = Image.new("RGB", img.size, tuple(int(f["color"][i:i + 2], 16) for i in (1, 3, 5)))
        else:                                                # se llena todo el cuadro (sin deformar) y se centra
            w, h = img.size
            k = max(w / propia.width, h / propia.height)
            ch = propia.convert("RGB").resize((max(w, round(propia.width * k)), max(h, round(propia.height * k))), Image.Resampling.LANCZOS)
            x0, y0 = (ch.width - w) // 2, (ch.height - h) // 2
            fondo = ch.crop((x0, y0, x0 + w, y0 + h))
    elif f["modo"] == "color":
        fondo = Image.new("RGB", img.size, tuple(int(f["color"][i:i + 2], 16) for i in (1, 3, 5)))
    else:   # difuminar: la misma foto, muy borrosa (se hace chica, se difumina y se vuelve a agrandar: rápido)
        w, h = img.size
        chica = rgb.resize((max(1, w // 4), max(1, h // 4)), Image.Resampling.BILINEAR)
        chica = chica.filter(ImageFilter.GaussianBlur(max(0.5, f["cuanto"] * max(w, h) / 4 * 0.03)))
        fondo = chica.resize((w, h), Image.Resampling.BILINEAR)
    fondo.paste(rgb, mask=img.getchannel("A"))
    return fondo


def renderizar(base, estado, con_recorte=True, mascara=None, imagenes=None):
    """La función de todo: (fondo) → geometría → ajustes → (relleno del fondo). `estado` ya tiene que estar normalizado.
    `mascara` es la de fotos/fondo.py; sin ella, el estado del fondo no hace nada."""
    f = estado["fondo"]
    con_fondo = mascara is not None and f["modo"] != "ninguno"
    if con_fondo:
        alfa = _alfa(mascara, base.size, f)
        if base.mode == "RGBA":
            alfa = ImageChops.multiply(alfa, base.getchannel("A"))
        base = base.convert("RGB")
        base.putalpha(alfa)
    img = aplicar_ajustes(aplicar_geometria(base, estado["geo"], con_recorte), estado["aj"])
    if con_fondo:
        img = _poner_fondo(img, f, imagenes)
    # las capas van sobre la foto ya recortada: mientras se ajusta el recorte no se dibujan
    return capas.dibujar(img, estado["capas"], imagenes) if estado["capas"] and con_recorte else img


def reducir(img, lado):
    """Copia con el lado más largo a lo sumo `lado` (no agranda)."""
    if max(img.size) <= lado:
        return img
    copia = img.copy()
    copia.thumbnail((lado, lado), Image.Resampling.LANCZOS)
    return copia
