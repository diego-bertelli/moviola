# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del motor: miden el resultado real (valores de píxeles, tamaños, archivos), no solo que no explote."""

import io
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from PIL import Image

from motor import imagen
from motor.proyecto import ErrorProyecto, Proyecto

fallas = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA"), texto)
    if not cond:
        fallas.append(texto)


def png(img, **kw):
    b = io.BytesIO()
    img.save(b, kw.pop("formato", "PNG"), **kw)
    return b.getvalue()


def gris(n=200, valor=128, alto=None):
    return Image.new("RGB", (n, alto or n), (valor, valor, valor))


def media(img):
    return float(np.asarray(img.convert("L"), dtype=np.float32).mean())


def lanzar(f, *a):
    try:
        f(*a)
        return None
    except Exception as e:
        return e


with tempfile.TemporaryDirectory() as tmp:
    # ---- ajustes de luz
    p = Proyecto.desde_bytes(png(gris()), "g.png")
    base = media(p.vista())
    chequear(abs(base - 128) < 1, "sin ajustes la imagen queda igual (media %.1f)" % base)
    p.cambiar({"aj": {"exposicion": 1.0}})
    chequear(media(p.vista()) > base + 30, "exposición +1 aclara")
    p.cambiar({"aj": {"exposicion": -1.0}})
    chequear(media(p.vista()) < base - 30, "exposición -1 oscurece")
    p.restablecer()
    p.cambiar({"aj": {"contraste": 1.0}})
    mitad = Image.new("RGB", (100, 100), (100, 100, 100))
    mitad.paste((160, 160, 160), (50, 0, 100, 100))
    q = Proyecto.desde_bytes(png(mitad))
    q.cambiar({"aj": {"contraste": 0.5}})
    v = np.asarray(q.vista().convert("L"), dtype=np.float32)
    chequear(v[:, 80].mean() - v[:, 20].mean() > 60, "contraste separa grises (%.0f → %.0f)" % (60, v[:, 80].mean() - v[:, 20].mean()))
    # sombras abre lo oscuro mucho más que lo claro
    osc = Proyecto.desde_bytes(png(gris(valor=40)))
    cla = Proyecto.desde_bytes(png(gris(valor=220)))
    for z in (osc, cla):
        z.cambiar({"aj": {"sombras": 1.0}})
    chequear(media(osc.vista()) - 40 > (media(cla.vista()) - 220) * 3, "sombras +1 abre lo oscuro, casi no toca lo claro")
    # temperatura
    t = Proyecto.desde_bytes(png(gris()))
    t.cambiar({"aj": {"temperatura": 1.0}})
    r, g, b = np.asarray(t.vista()).reshape(-1, 3).mean(axis=0)
    chequear(r > g > b, "temperatura cálida: rojo > verde > azul (%.0f %.0f %.0f)" % (r, g, b))
    # saturación -1 = gris; blanco y negro
    col = Image.new("RGB", (50, 50), (220, 60, 40))
    s = Proyecto.desde_bytes(png(col))
    s.cambiar({"aj": {"saturacion": -1.0}})
    px = np.asarray(s.vista()).reshape(-1, 3)[0]
    chequear(int(px.max()) - int(px.min()) <= 1, "saturación -1 deja gris %s" % px)
    s.restablecer()
    s.cambiar({"aj": {"blanco_negro": True}})
    px = np.asarray(s.vista()).reshape(-1, 3)[0]
    chequear(int(px.max()) - int(px.min()) <= 1, "blanco y negro %s" % px)
    # viñeta: el borde se oscurece, el centro no
    vi = Proyecto.desde_bytes(png(gris(valor=180, n=300)))
    vi.cambiar({"aj": {"vineta": -1.0}})
    a = np.asarray(vi.vista().convert("L"), dtype=np.float32)
    chequear(a[150, 150] > 175 and a[2, 2] < 100, "viñeta oscurece solo los bordes (centro %.0f, esquina %.0f)" % (a[150, 150], a[2, 2]))
    # nitidez: aumenta el contraste local en un borde
    borde = Image.new("RGB", (200, 200), (100, 100, 100))
    borde.paste((150, 150, 150), (100, 0, 200, 200))
    n = Proyecto.desde_bytes(png(borde))
    n.cambiar({"aj": {"nitidez": 1.0}})
    a = np.asarray(n.vista().convert("L"), dtype=np.float32)
    chequear(a[100, 100] > 152 and a[100, 99] < 98, "nitidez realza el borde (%.0f / %.0f)" % (a[100, 100], a[100, 99]))

    # ---- franjas: la exportación por franjas da lo mismo que de una vez
    grande = Image.fromarray(np.random.default_rng(1).integers(0, 256, (1300, 700, 3), dtype=np.uint8))
    aj = dict(imagen.AJ_DEFECTO, exposicion=0.4, vineta=-0.6, saturacion=0.3, luces=-0.3)
    por_franjas = np.asarray(imagen.aplicar_ajustes(grande, aj))
    antes = imagen.FRANJA
    imagen.FRANJA = 100000
    de_una = np.asarray(imagen.aplicar_ajustes(grande, aj))
    imagen.FRANJA = antes
    chequear(np.array_equal(por_franjas, de_una), "ajustar por franjas = ajustar de una vez (viñeta incluida)")

    # ---- geometría
    ancho = Image.new("RGB", (300, 200), (0, 0, 0))
    ancho.paste((255, 0, 0), (0, 0, 150, 100))
    g = Proyecto.desde_bytes(png(ancho))
    g.cambiar({"geo": {"giro": 1}})
    v = g.vista()
    chequear(v.size == (200, 300), "giro 90° a la derecha cambia el tamaño %s" % (v.size,))
    chequear(np.asarray(v)[5, 195].tolist() == [255, 0, 0], "el cuadro rojo (arriba a la izquierda) pasa arriba a la derecha")
    g.cambiar({"geo": {"giro": 0, "espejo_h": True}})
    chequear(np.asarray(g.vista())[5, 295].tolist() == [255, 0, 0], "espejo horizontal")
    g.cambiar({"geo": {"espejo_h": False, "espejo_v": True}})
    chequear(np.asarray(g.vista())[195, 5].tolist() == [255, 0, 0], "espejo vertical")
    g.cambiar({"geo": {"espejo_v": False, "recorte": [0.0, 0.0, 0.5, 0.5]}})
    chequear(g.vista().size == (150, 100) and np.asarray(g.vista()).min() == 0 and np.asarray(g.vista())[:, :, 0].min() == 255, "recorte al cuarto superior izquierdo, todo rojo")
    # enderezar: el resultado no tiene esquinas negras y conserva la proporción
    pl = Proyecto.desde_bytes(png(Image.new("RGB", (600, 400), (200, 100, 50))))
    pl.cambiar({"geo": {"angulo": 7.5}})
    v = pl.vista(lado=2000)
    chequear(np.asarray(v).min() > 40, "enderezar 7,5°: sin esquinas negras")
    chequear(abs(v.width / v.height - 1.5) < 0.02 and v.width < 600, "enderezar conserva la proporción (%dx%d)" % v.size)
    wr, hr = imagen.rect_inscrito(600, 400, 7.5)
    chequear(wr < 600 and hr < 400 and abs(wr / hr - 1.5) < 1e-6, "rect_inscrito %.1fx%.1f" % (wr, hr))
    # recorte sin aplicar (para dibujar el marco): sinrec
    pl.cambiar({"geo": {"angulo": 0.0, "recorte": [0.25, 0.25, 0.5, 0.5]}})
    chequear(pl.vista().size == (300, 200), "recorte al centro 50%")
    chequear(pl.vista(dict(pl.estado, geo=dict(pl.estado["geo"], recorte=None))).size == (600, 400), "la vista sin recorte muestra todo")

    # ---- historial
    h = Proyecto.desde_bytes(png(gris()))
    chequear(not h.info()["puede_deshacer"], "recién abierta no hay nada para deshacer")
    h.cambiar({"aj": {"exposicion": 0.5}})
    h.cambiar({"aj": {"contraste": 0.2}})
    chequear(h.cambiar({"aj": {"contraste": 0.2}}) is False, "repetir el mismo valor no ensucia el historial")
    h.deshacer()
    chequear(h.estado["aj"]["contraste"] == 0.0 and h.estado["aj"]["exposicion"] == 0.5, "deshacer vuelve un paso")
    h.deshacer()
    h.deshacer()
    chequear(h.estado == imagen.estado_defecto(), "deshacer de más no rompe")
    h.rehacer()
    h.rehacer()
    chequear(h.estado["aj"]["contraste"] == 0.2, "rehacer")
    h.deshacer()
    h.cambiar({"aj": {"tinte": 0.1}})
    chequear(not h.info()["puede_rehacer"], "un cambio nuevo borra lo que se podía rehacer")

    # ---- validación
    p = Proyecto.desde_bytes(png(gris()))
    for malo, texto in [({"aj": {"exposicion": float("nan")}}, "NaN"), ({"aj": {"exposicion": "1"}}, "texto"),
                        ({"aj": {"inventado": 1}}, "ajuste desconocido"), ({"geo": {"recorte": [0, 0, 0, 0]}}, "recorte vacío"),
                        ({"geo": {"giro": 1.5}}, "giro decimal"), ({"aj": {"blanco_negro": 1}}, "booleano mal"), ({"aj": []}, "lista")]:
        e = lanzar(p.cambiar, malo)
        chequear(isinstance(e, ErrorProyecto), "rechaza %s" % texto)
    p.cambiar({"aj": {"exposicion": 99}})
    chequear(p.estado["aj"]["exposicion"] == 3.0, "acota la exposición a +3")
    chequear(p.estado == imagen.normalizar(p.estado), "normalizar es idempotente")

    # ---- abrir
    chequear(isinstance(lanzar(Proyecto.desde_bytes, b"esto no es una imagen"), ErrorProyecto), "un archivo que no es imagen da error claro")
    web = io.BytesIO()
    gris().save(web, "WEBP")
    pw = Proyecto.desde_bytes(web.getvalue(), "foto.webp")
    chequear(pw.info()["ancho"] == 200, "abre una WebP que llegue de afuera")
    rgba = Image.new("RGBA", (40, 40), (255, 0, 0, 0))
    pa = Proyecto.desde_bytes(png(rgba), "t.png")
    chequear(pa.info()["alfa"], "conserva la transparencia")
    orientada = Image.new("RGB", (120, 80), (9, 9, 9))
    ex = orientada.getexif()
    ex[274] = 6
    po = Proyecto.desde_bytes(png(orientada, exif=ex), "o.png")
    chequear((po.info()["ancho"], po.info()["alto"]) == (80, 120), "aplica el giro del EXIF")
    chequear(lanzar(Proyecto.desde_bytes, png(Image.new("L", (30, 30), 77))) is None, "abre grises")
    pi = Proyecto.desde_bytes(png(Image.fromarray(np.arange(2500, dtype=np.uint16).reshape(50, 50) * 20)), "x.png")
    chequear(pi.info()["ancho"] == 50, "abre 16 bits")

    # ---- exportar
    sal = os.path.join(tmp, "salida")
    p = Proyecto.desde_bytes(png(Image.new("RGB", (800, 600), (30, 90, 160))), "mi foto: playa?.png")
    p.cambiar({"aj": {"exposicion": 0.5}, "geo": {"recorte": [0.0, 0.0, 0.5, 0.5]}})
    r1 = p.exportar(sal, "jpg", 90)
    r2 = p.exportar(sal, "jpg", 90)
    r3 = p.exportar(sal, "png")
    chequear(os.path.basename(r1) == "mi foto_ playa_-v1.jpg" and os.path.basename(r2).endswith("-v2.jpg"), "nombres seguros y versionados: %s" % os.path.basename(r2))
    chequear(Image.open(r1).size == (400, 300) and Image.open(r1).format == "JPEG", "el JPG sale recortado a 400x300")
    chequear(Image.open(r3).format == "PNG", "PNG")
    chequear(sorted(os.listdir(sal)) == sorted([os.path.basename(x) for x in (r1, r2, r3)]), "no quedan archivos .parcial")
    ch = Image.open(r1).convert("RGB").getpixel((10, 10))
    chequear(ch[2] > ch[0] and ch[1] > 100, "el color exportado tiene la exposición aplicada %s" % (ch,))
    ra = Proyecto.desde_bytes(png(rgba), "t.png").exportar(sal, "jpg", 80)
    chequear(Image.open(ra).getpixel((5, 5))[0] > 240 and Image.open(ra).getpixel((5, 5))[1] > 240, "JPG con transparencia: fondo blanco")
    rl = p.exportar(sal, "png", lado_max=100)
    chequear(max(Image.open(rl).size) == 100, "tamaño máximo de salida")
    chequear(all(not isinstance(lanzar(p.exportar, sal, f, 90), type(None)) for f in ("webp", "gif", "bmp")), "rechaza WebP y otros formatos")
    chequear(isinstance(lanzar(p.exportar, sal, "jpg", 0), ErrorProyecto) and isinstance(lanzar(p.exportar, sal, "jpg", True), ErrorProyecto), "calidad inválida")
    chequear(p.estado["geo"]["recorte"] == [0.0, 0.0, 0.5, 0.5] and p.original.size == (800, 600), "el original y el estado no se tocan al exportar")
    # el original en disco
    fuente = os.path.join(tmp, "orig.png")
    gris().save(fuente)
    antes = open(fuente, "rb").read()
    Proyecto.desde_bytes(antes, "orig.png").exportar(sal, "png")
    chequear(open(fuente, "rb").read() == antes, "el archivo original queda intacto")
    # perfil de color
    icc = Image.new("RGB", (20, 20), (1, 2, 3))
    from PIL import ImageCms
    perfil = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    pc = Proyecto.desde_bytes(png(icc, icc_profile=perfil), "c.png")
    chequear(Image.open(pc.exportar(sal, "jpg", 90)).info.get("icc_profile") == perfil, "conserva el perfil de color")
    # metadatos: por defecto no salen
    me = Image.new("RGB", (30, 30))
    exf = me.getexif()
    exf[272] = "CamaraSecreta"
    pm = Proyecto.desde_bytes(png(me, exif=exf), "m.png")
    sin = Image.open(pm.exportar(sal, "jpg", 90)).getexif()
    con = Image.open(pm.exportar(sal, "jpg", 90, metadatos=True)).getexif()
    chequear(272 not in sin and con.get(272) == "CamaraSecreta", "los datos de la cámara solo salen si se pide")

print()
print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
