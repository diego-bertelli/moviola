# SPDX-License-Identifier: GPL-3.0-or-later
"""Borrar objetos: con un modelo de mentira (se sabe exactamente qué toca) y con LaMa real si está instalado."""

import base64
import io
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

import numpy as np
from PIL import Image, ImageDraw

from fotos import borrar, imagen
from fotos.proyecto import ErrorProyecto, Proyecto

fallas = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA"), texto)
    if not cond:
        fallas.append(texto)


def png(img):
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def lanzar(f, *a):
    try:
        f(*a)
        return None
    except Exception as e:
        return e


def mascara(tam, *cajas):
    m = Image.new("L", tam, 0)
    d = ImageDraw.Draw(m)
    for c in cajas:
        d.rectangle(c, fill=255)
    return m


def degradado(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return Image.fromarray(np.uint8(np.stack([40 + 180 * x / w, 60 + 120 * y / h, 200 - 100 * x / w], -1)))


# ---------------------------------------------------------------- agrupar manchas
p = np.zeros((600, 800), bool)
p[100:130, 100:140] = True
p[110:120, 150:160] = True            # cerca de la anterior: mismo grupo
p[500:540, 700:760] = True            # lejos: otro grupo
g = borrar.grupos(p)
chequear(len(g) == 2, "dos manchas lejanas son dos grupos, y las cercanas se juntan (%s)" % (g,))
g = sorted(g)
chequear(g[0] == (100, 100, 160, 130) and g[1] == (700, 500, 760, 540), "las cajas ajustan exacto a lo pintado %s" % (g,))
chequear(borrar.grupos(np.zeros((50, 50), bool)) == [], "sin pintura no hay grupos")

# ---------------------------------------------------------------- con el modelo de mentira
os.environ[borrar.ENV] = os.path.join(AQUI, "falso_borrar.py")
foto = degradado(1000, 700)
base = np.asarray(foto)
pr = Proyecto.desde_bytes(png(foto), "d.png")
chequear(pr.info()["falta_borrar"] is None and pr.info()["retoques"] == 0, "informa que el modelo está y que no hay retoques")
pr.borrar(mascara(foto.size, (400, 300, 500, 380)))
a = np.asarray(pr.original)
chequear(tuple(a[340, 450]) == (0, 255, 0), "lo pintado se rellena (el de mentira pone verde)")
fuera = np.ones(a.shape[:2], bool)
fuera[260:420, 360:540] = False                     # la caja pintada con su margen y el borde suave
chequear(np.array_equal(a[fuera], base[fuera]), "TODO lo que está lejos de lo pintado queda idéntico, píxel por píxel")
chequear(pr.info()["retoques"] == 1 and pr.info()["puede_deshacer"], "es un paso del historial")
pr.deshacer()
chequear(np.array_equal(np.asarray(pr.original), base) and pr.info()["retoques"] == 0, "deshacer devuelve la foto exacta")
v = np.asarray(pr.vista(lado=1000))
chequear(np.abs(v.astype(int) - base.astype(int)).max() <= 1, "y la vista previa también")
pr.rehacer()
chequear(tuple(np.asarray(pr.original)[340, 450]) == (0, 255, 0) and tuple(np.asarray(pr.vista(lado=1000))[340, 450])[1] > 200, "rehacer vuelve a borrar")
pr.deshacer()
pr.borrar(mascara(foto.size, (10, 10, 60, 60)))
chequear(not pr.info()["puede_rehacer"] and pr.info()["retoques"] == 1, "un retoque nuevo descarta lo que se podía rehacer")
pr.borrar(mascara(foto.size, (800, 600, 900, 650)))
chequear(pr.info()["retoques"] == 2, "dos retoques seguidos")
pr.deshacer(); pr.deshacer()
chequear(np.array_equal(np.asarray(pr.original), base), "deshacer dos veces vuelve al original exacto")
pr.rehacer(); pr.rehacer()
chequear(pr.info()["retoques"] == 2 and tuple(np.asarray(pr.original)[620, 850]) == (0, 255, 0), "rehacer dos veces")
pr.restablecer()
chequear(np.array_equal(np.asarray(pr.original), base) and pr.info()["retoques"] == 0, "restablecer también deshace los retoques")
pr.deshacer()
chequear(pr.info()["retoques"] == 2, "y restablecer se puede deshacer")

# dos manchas lejanas en el mismo pedido: un solo paso de historial
dos = Proyecto.desde_bytes(png(foto), "d.png")
dos.borrar(mascara(foto.size, (50, 50, 90, 90), (900, 600, 950, 650)))
a = np.asarray(dos.original)
chequear(tuple(a[70, 70]) == (0, 255, 0) and tuple(a[625, 925]) == (0, 255, 0) and dos.info()["retoques"] == 1, "dos manchas lejanas: las dos se rellenan, un solo paso")
dos.deshacer()
chequear(np.array_equal(np.asarray(dos.original), base), "y se deshacen juntas")

# máscara de otro tamaño (la de la vista previa es más chica que la foto)
ot = Proyecto.desde_bytes(png(foto), "d.png")
ot.borrar(mascara((500, 350), (200, 150, 250, 190)))
chequear(tuple(np.asarray(ot.original)[340, 450]) == (0, 255, 0), "una máscara más chica se estira al tamaño de la foto")

# con transparencia: el canal alfa no se toca
rgba = foto.convert("RGBA")
rgba.putalpha(Image.fromarray(np.uint8(np.tile(np.linspace(0, 255, 1000), (700, 1)))))
tr = Proyecto.desde_bytes(png(rgba), "t.png")
tr.borrar(mascara(foto.size, (400, 300, 500, 380)))
chequear(np.array_equal(np.asarray(tr.original)[..., 3], np.asarray(rgba)[..., 3]), "la transparencia de la foto queda igual")

# errores
chequear(isinstance(lanzar(pr.borrar, mascara(foto.size)), ErrorProyecto), "sin pintar nada: error claro")
os.environ[borrar.ENV] = os.path.join(AQUI, "no_existe.onnx")
chequear(isinstance(lanzar(pr.borrar, mascara(foto.size, (1, 1, 20, 20))), ErrorProyecto) and ("modelo" if borrar._fondo.hay_motor() else "ONNX Runtime") in pr.info()["falta_borrar"], "sin modelo: error claro")
os.environ[borrar.ENV] = os.path.join(AQUI, "falso_borrar.py")

# exportar sale con el retoque
with tempfile.TemporaryDirectory() as tmp:
    pe = Proyecto.desde_bytes(png(foto), "e.png")
    pe.borrar(mascara(foto.size, (400, 300, 500, 380)))
    im = Image.open(pe.exportar(tmp, "png"))
    chequear(im.getpixel((450, 340)) == (0, 255, 0), "la exportación incluye lo borrado")
    pe.deshacer()
    im = Image.open(pe.exportar(tmp, "png"))
    chequear(im.getpixel((450, 340)) == tuple(base[340, 450]), "y no lo incluye si se deshizo")

# ---------------------------------------------------------------- LaMa real
del os.environ[borrar.ENV]
if borrar.buscar():
    foto = degradado(1200, 800)
    sucia = foto.copy()
    ImageDraw.Draw(sucia).ellipse((500, 300, 640, 440), fill=(250, 250, 30))      # el «objeto» a borrar
    pr = Proyecto.desde_bytes(png(sucia), "l.png")
    t = time.time()
    pr.borrar(mascara(sucia.size, (495, 295, 645, 445)))
    seg = time.time() - t
    a = np.asarray(pr.original).astype(int)
    esperado = np.asarray(foto).astype(int)
    err = np.abs(a[320:420, 520:620] - esperado[320:420, 520:620]).mean()
    chequear(err < 25, "LaMa real: rellena con el degradado que había detrás (error medio %.1f de 255, %.1f s)" % (err, seg))
    fuera = np.ones(a.shape[:2], bool)
    fuera[200:540, 400:740] = False
    chequear(np.array_equal(a[fuera], np.asarray(sucia).astype(int)[fuera]), "LaMa real: lo lejano queda idéntico")
    # foto grande: el modelo trabaja en un recorte, pero el resultado es a tamaño completo
    grande = degradado(6000, 4000)
    pg = Proyecto.desde_bytes(png(grande), "g.png")
    t = time.time()
    pg.borrar(mascara(grande.size, (3000, 2000, 3200, 2150)))
    chequear(pg.original.size == (6000, 4000), "LaMa real: foto de 24 MP, mismo tamaño (%.1f s)" % (time.time() - t))
    # la suma SHA-256
    buena = borrar.MODELO["sha256"]
    borrar._verificados.clear()
    borrar.MODELO["sha256"] = "0" * 64
    chequear(isinstance(lanzar(pr.borrar, mascara(sucia.size, (495, 295, 645, 445))), ErrorProyecto), "LaMa con una suma SHA-256 distinta: se rechaza")
    borrar.MODELO["sha256"] = buena
else:
    print("(LaMa real no instalado: se saltea)")

print()
print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
