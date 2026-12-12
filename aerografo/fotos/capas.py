# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Capas: texto, rectángulos, elipses e imágenes (logos, otras fotos) que se dibujan ENCIMA de la foto ya recortada y ajustada.

Son parte del estado (no destructivo): se pueden mover, editar y borrar cuando quieras. Todo está en proporciones de la
foto final, así la vista previa y la exportación a cualquier tamaño dan lo mismo:

  x, y      centro de la capa, de 0 a 1 (ancho y alto de la foto)
  tam       texto: alto de letra como fracción del ANCHO de la foto
  ancho, alto   figuras: fracción del ancho / del alto de la foto
  rotacion  grados (−180 a 180), sentido horario

Las fuentes son las que trae Windows (se buscan en C:\\Windows\\Fonts); si no hay ninguna, se usa la que trae Pillow.
"""

import math
import os
import re
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

MAX_CAPAS = 50
MAX_TEXTO = 600
TIPOS = ("texto", "rect", "elipse", "imagen")
ALINEACIONES = ("izq", "centro", "der")

# nombre → (normal, negrita, cursiva, negrita+cursiva)
FUENTES = {
    "Arial": ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    "Segoe UI": ("segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf", "segoeuiz.ttf"),
    "Calibri": ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"),
    "Georgia": ("georgia.ttf", "georgiab.ttf", "georgiai.ttf", "georgiaz.ttf"),
    "Times New Roman": ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
    "Verdana": ("verdana.ttf", "verdanab.ttf", "verdanai.ttf", "verdanaz.ttf"),
    "Trebuchet MS": ("trebuc.ttf", "trebucbd.ttf", "trebucit.ttf", "trebucbi.ttf"),
    "Courier New": ("cour.ttf", "courbd.ttf", "couri.ttf", "courbi.ttf"),
    "Comic Sans MS": ("comic.ttf", "comicbd.ttf", "comici.ttf", "comicz.ttf"),
    "Impact": ("impact.ttf",) * 4,
}
FUENTE_DEFECTO = "Arial"

# En Linux esas letras de Microsoft no están: se usa una libre de medidas parecidas (el paquete .deb trae Liberation y DejaVu).
_SANS = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf")
_LIBRES = {
    "Arial": ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationSans-Italic.ttf", "LiberationSans-BoldItalic.ttf"),
    "Times New Roman": ("LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf", "LiberationSerif-Italic.ttf", "LiberationSerif-BoldItalic.ttf"),
    "Courier New": ("LiberationMono-Regular.ttf", "LiberationMono-Bold.ttf", "LiberationMono-Italic.ttf", "LiberationMono-BoldItalic.ttf"),
    "Georgia": ("DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf", "DejaVuSerif-Italic.ttf", "DejaVuSerif-BoldItalic.ttf"),
    "Impact": ("DejaVuSansCondensed-Bold.ttf",) * 4,
    "Segoe UI": _SANS, "Verdana": _SANS, "Calibri": _SANS, "Trebuchet MS": _SANS, "Comic Sans MS": _SANS,
}

DEFECTO = {
    "texto": {"tipo": "texto", "texto": "Texto", "x": 0.5, "y": 0.5, "tam": 0.08, "fuente": FUENTE_DEFECTO, "negrita": False,
              "cursiva": False, "alin": "centro", "color": "#ffffff", "contorno": 0.0, "color_contorno": "#000000",
              "sombra": 0.0, "rotacion": 0.0, "opacidad": 1.0, "visible": True},
    "rect": {"tipo": "rect", "x": 0.5, "y": 0.5, "ancho": 0.3, "alto": 0.2, "color": "#ff6a4a", "borde": 0.0,
             "color_borde": "#ffffff", "redondeo": 0.0, "rotacion": 0.0, "opacidad": 1.0, "visible": True},
    "imagen": {"tipo": "imagen", "img": 0, "x": 0.5, "y": 0.5, "ancho": 0.3, "rotacion": 0.0, "opacidad": 1.0, "visible": True},
    "elipse": {"tipo": "elipse", "x": 0.5, "y": 0.5, "ancho": 0.3, "alto": 0.2, "color": "#ff6a4a", "borde": 0.0,
               "color_borde": "#ffffff", "rotacion": 0.0, "opacidad": 1.0, "visible": True},
}
_RANGOS = {"x": (-0.5, 1.5), "y": (-0.5, 1.5), "tam": (0.005, 1.0), "contorno": (0.0, 0.3), "sombra": (0.0, 1.0),
           "rotacion": (-180.0, 180.0), "opacidad": (0.0, 1.0), "ancho": (0.005, 2.0), "alto": (0.005, 2.0),
           "borde": (0.0, 0.2), "redondeo": (0.0, 0.5)}
_COLORES = ("color", "color_contorno", "color_borde")
_BOOLS = ("negrita", "cursiva", "visible")


class ErrorCapas(ValueError):
    pass


def tipografias():
    """Las fuentes que hay de verdad en esta PC (la primera es la de siempre). En Linux varias letras de Microsoft caen en la misma
    libre: se ofrece una sola vez."""
    vistas, lista = set(), []
    for n in FUENTES:
        r = _ruta(n, False, False)
        if r and r not in vistas:
            vistas.add(r)
            lista.append(n)
    return lista or [FUENTE_DEFECTO]


def _carpetas():
    if sys.platform == "win32":
        return [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
    propias = [os.path.join(os.environ["XDG_DATA_HOME"], "fonts")] if os.environ.get("XDG_DATA_HOME") else []   # Android: las que trae el APK
    return propias + ["/usr/share/fonts/truetype/msttcorefonts", "/usr/share/fonts/truetype/liberation2", "/usr/share/fonts/truetype/liberation",
            "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/liberation", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF",
            "/Library/Fonts"]


def _ruta(nombre, negrita, cursiva):
    archivos = FUENTES.get(nombre, FUENTES[FUENTE_DEFECTO])
    archivo = archivos[(1 if negrita else 0) + (2 if cursiva else 0)]
    for c in _carpetas():
        r = os.path.join(c, archivo)
        if os.path.isfile(r):
            return r
    if sys.platform != "win32":                       # la de Microsoft no está: la libre equivalente
        libre = _LIBRES.get(nombre, _LIBRES[FUENTE_DEFECTO])[(1 if negrita else 0) + (2 if cursiva else 0)]
        for c in _carpetas():
            r = os.path.join(c, libre)
            if os.path.isfile(r):
                return r
    return None


_cache = {}


def _fuente(nombre, negrita, cursiva, px):
    px = max(4, int(round(px)))
    k = (nombre, negrita, cursiva, px)
    f = _cache.get(k)
    if f is None:
        ruta = _ruta(nombre, negrita, cursiva) or _ruta(nombre, False, False) or _ruta(FUENTE_DEFECTO, False, False)
        try:
            f = ImageFont.truetype(ruta, px) if ruta else ImageFont.load_default(px)
        except OSError:
            f = ImageFont.load_default(px)
        if len(_cache) > 64:
            _cache.clear()
        _cache[k] = f
    return f


def _numero(v, nombre, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ErrorCapas("«%s» tiene que ser un número." % nombre)
    return min(max(float(v), lo), hi)


def normalizar(capas):
    """Lista de capas → lista completa y limpia. Rechaza lo que no entiende."""
    if not isinstance(capas, (list, tuple)):
        raise ErrorCapas("Las capas tienen que ser una lista.")
    if len(capas) > MAX_CAPAS:
        raise ErrorCapas("Hay demasiadas capas (el máximo es %d)." % MAX_CAPAS)
    salida = []
    for c in capas:
        if not isinstance(c, dict) or c.get("tipo") not in TIPOS:
            raise ErrorCapas("Cada capa es de tipo texto, rect o elipse.")
        n = dict(DEFECTO[c["tipo"]])
        for k, v in c.items():
            if k == "tipo":
                continue
            if k not in n and k != "id":
                raise ErrorCapas("Dato de capa desconocido: %r." % (k,))
            if k == "img":
                if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < 10 ** 9:
                    raise ErrorCapas("«img» no es válido.")
                n[k] = v
            elif k == "id":
                if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < 10 ** 9:
                    raise ErrorCapas("«id» no es válido.")
                n["id"] = v
            elif k == "texto":
                if not isinstance(v, str):
                    raise ErrorCapas("El texto tiene que ser texto.")
                n[k] = v[:MAX_TEXTO]
            elif k == "fuente":
                if v not in FUENTES:
                    raise ErrorCapas("Esa fuente no existe.")
                n[k] = v
            elif k == "alin":
                if v not in ALINEACIONES:
                    raise ErrorCapas("La alineación es izq, centro o der.")
                n[k] = v
            elif k in _COLORES:
                if not isinstance(v, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
                    raise ErrorCapas("El color tiene que ser como #ffffff.")
                n[k] = v.lower()
            elif k in _BOOLS:
                if not isinstance(v, bool):
                    raise ErrorCapas("«%s» tiene que ser verdadero o falso." % k)
                n[k] = v
            else:
                n[k] = round(_numero(v, k, *_RANGOS[k]), 4)
        salida.append(n)
    ids = [c["id"] for c in salida if "id" in c]
    if len(set(ids)) != len(ids):
        raise ErrorCapas("Hay capas con el mismo id.")
    sig = max(ids, default=0)
    for c in salida:                                  # a las que vienen sin id se les da uno
        if "id" not in c:
            sig += 1
            c["id"] = sig
    return salida


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _tile_texto(c, W):
    px = c["tam"] * W
    f = _fuente(c["fuente"], c["negrita"], c["cursiva"], px)
    texto = c["texto"] if c["texto"].strip() else " "
    alin = {"izq": "left", "centro": "center", "der": "right"}[c["alin"]]
    borde = int(round(c["contorno"] * px))
    sombra = c["sombra"] * px * 0.08
    pad = int(px * 0.3) + borde + int(sombra * 3) + 4
    medida = ImageDraw.Draw(Image.new("L", (1, 1)))
    x0, y0, x1, y1 = medida.multiline_textbbox((0, 0), texto, font=f, align=alin, spacing=int(px * 0.15), stroke_width=borde)
    w, h = int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad
    if w * h > 60_000_000:
        raise ErrorCapas("El texto es demasiado grande.")
    forma = Image.new("L", (w, h), 0)                 # lo que se dibuja, como máscara
    relleno = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(relleno)
    d.multiline_text((pad - x0, pad - y0), texto, font=f, fill=255, align=alin, spacing=int(px * 0.15))
    if borde:
        d2 = ImageDraw.Draw(forma)
        d2.multiline_text((pad - x0, pad - y0), texto, font=f, fill=255, align=alin, spacing=int(px * 0.15), stroke_width=borde)
    else:
        forma = relleno
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if sombra > 0.3:
        s = forma.filter(ImageFilter.GaussianBlur(sombra))
        s = s.point(lambda v: int(v * min(1.0, 0.35 + 0.65 * c["sombra"])))
        capa_s = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        capa_s.putalpha(ImageChops.offset(s, int(sombra * 0.8), int(sombra * 1.2)))
        tile = Image.alpha_composite(tile, capa_s)
    if borde:
        cont = Image.new("RGBA", (w, h), _rgb(c["color_contorno"]) + (0,))
        cont.putalpha(forma)
        tile = Image.alpha_composite(tile, cont)
    col = Image.new("RGBA", (w, h), _rgb(c["color"]) + (0,))
    col.putalpha(relleno)
    return Image.alpha_composite(tile, col)


def _tile_figura(c, W, H):
    w, h = max(1, int(round(c["ancho"] * W))), max(1, int(round(c["alto"] * H)))
    borde = int(round(c["borde"] * min(w, h)))
    pad = 2
    k = 2 if w * h < 4_000_000 else 1                 # se dibuja al doble y se achica: bordes suaves
    tw, th = (w + 2 * pad) * k, (h + 2 * pad) * k
    if tw * th > 80_000_000:
        raise ErrorCapas("La figura es demasiado grande.")
    caja = (pad * k, pad * k, (pad + w) * k - 1, (pad + h) * k - 1)

    def trazar(d, **kw):
        if c["tipo"] == "elipse":
            d.ellipse(caja, **kw)
        elif c["redondeo"] > 0:
            d.rounded_rectangle(caja, radius=int(c["redondeo"] * min(w, h) * k), **kw)
        else:
            d.rectangle(caja, **kw)
    m_fig = Image.new("L", (tw, th), 0)
    trazar(ImageDraw.Draw(m_fig), fill=255)
    tile = Image.new("RGBA", (tw, th), _rgb(c["color"]) + (0,))
    tile.putalpha(m_fig)
    if borde:
        m_int = Image.new("L", (tw, th), 0)
        b = borde * k
        if c["tipo"] == "elipse":
            ImageDraw.Draw(m_int).ellipse((caja[0] + b, caja[1] + b, caja[2] - b, caja[3] - b), fill=255)
        elif c["redondeo"] > 0:
            ImageDraw.Draw(m_int).rounded_rectangle((caja[0] + b, caja[1] + b, caja[2] - b, caja[3] - b), radius=max(0, int(c["redondeo"] * min(w, h) * k) - b), fill=255)
        else:
            ImageDraw.Draw(m_int).rectangle((caja[0] + b, caja[1] + b, caja[2] - b, caja[3] - b), fill=255)
        anillo = ImageChops.subtract(m_fig, m_int)
        col = Image.new("RGBA", (tw, th), _rgb(c["color_borde"]) + (0,))
        col.putalpha(anillo)
        tile = Image.alpha_composite(tile, col)
    if k > 1:
        tile = tile.resize((w + 2 * pad, h + 2 * pad), Image.Resampling.LANCZOS)
    return tile


def _tile_imagen(c, W, imagenes):
    src = (imagenes or {}).get(c["img"])
    if src is None:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))   # la imagen ya no está: la capa queda vacía, no rompe nada
    w = max(1, int(round(c["ancho"] * W)))
    h = max(1, int(round(w * src.height / src.width)))
    if w * h > 80_000_000:
        raise ErrorCapas("La imagen es demasiado grande.")
    return src.resize((w, h), Image.Resampling.LANCZOS) if (w, h) != src.size else src.copy()


def _tile(c, W, H, imagenes=None):
    if c["tipo"] == "texto":
        t = _tile_texto(c, W)
    elif c["tipo"] == "imagen":
        t = _tile_imagen(c, W, imagenes)
    else:
        t = _tile_figura(c, W, H)
    if c["rotacion"]:
        t = t.rotate(-c["rotacion"], resample=Image.Resampling.BICUBIC, expand=True)
    if c["opacidad"] < 1.0:
        a = t.getchannel("A").point(lambda v: int(v * c["opacidad"]))
        t.putalpha(a)
    return t


def dibujar(img, capas, imagenes=None):
    """Dibuja las capas visibles sobre una COPIA de `img` (PIL RGB o RGBA) y la devuelve. Nunca toca la que le pasan: puede ser la
    foto original, que el resto del programa comparte."""
    visibles = [c for c in capas if c["visible"]]
    if not visibles:
        return img
    img = img.copy()
    W, H = img.size
    rgba = img.mode == "RGBA"
    for c in visibles:
        t = _tile(c, W, H, imagenes)
        px, py = int(round(c["x"] * W - t.width / 2)), int(round(c["y"] * H - t.height / 2))
        x0, y0, x1, y1 = max(px, 0), max(py, 0), min(px + t.width, W), min(py + t.height, H)
        if x1 <= x0 or y1 <= y0:
            continue
        t = t.crop((x0 - px, y0 - py, x1 - px, y1 - py))
        if rgba:
            region = img.crop((x0, y0, x1, y1))
            img.paste(Image.alpha_composite(region, t), (x0, y0))
        else:
            img.paste(t.convert("RGB"), (x0, y0), t.getchannel("A"))
    return img


def cajas(ancho, alto, capas, imagenes=None):
    """Para el editor: la caja de cada capa (visible o no) como [x0, y0, x1, y1] en fracciones de la foto, en el mismo orden."""
    salida = []
    for c in capas:
        t = _tile(dict(c, opacidad=1.0), ancho, alto, imagenes)
        bb = t.getchannel("A").getbbox()
        if bb is None:
            bb = (0, 0, t.width, t.height)
        cx, cy = c["x"] * ancho - t.width / 2, c["y"] * alto - t.height / 2
        salida.append([round((cx + bb[0]) / ancho, 5), round((cy + bb[1]) / alto, 5), round((cx + bb[2]) / ancho, 5), round((cy + bb[3]) / alto, 5)])
    return salida
