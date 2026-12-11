# SPDX-License-Identifier: GPL-3.0-or-later
"""Lo que encontró la revisión de la 0.10.0: JPG con grano, trazos largos al borrar, máscara del fondo vieja,
deshacer «dejar solo lo elegido», metadatos y color."""

import io
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

import numpy as np
from PIL import Image, ImageDraw

from motor import borrar, fondo, imagen
from motor.proyecto import Proyecto

fallas = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA"), texto)
    if not cond:
        fallas.append(texto)


def png(img):
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def jpg(img, **k):
    b = io.BytesIO()
    img.save(b, "JPEG", **k)
    return b.getvalue()


rng = np.random.default_rng(3)
carpeta = tempfile.mkdtemp(prefix="dev-rev-")

# 1. JPG con mucho grano: antes fallaba con «broken data stream» (calidad 92 de fábrica, y 100)
ruido = Image.fromarray(rng.integers(0, 256, (700, 900, 3), dtype=np.uint8))
pr = Proyecto.desde_bytes(png(ruido), "ruido.png")
for cal in (92, 94, 100):
    try:
        ruta = pr.exportar(carpeta, "jpg", cal)
        ok = os.path.getsize(ruta) > 200_000 and Image.open(ruta).size == (900, 700)
    except Exception as e:
        ok = False
        print("   ", e)
    chequear(ok, "JPG con grano fuerte a calidad %d se guarda" % cal)

# 2. metadatos
foto = Image.fromarray(np.uint8(np.stack(np.meshgrid(np.linspace(0, 255, 900), np.linspace(0, 255, 600))[0:1] * 3, -1)[0]))
ex = Image.Exif()
ex[271] = "Marca"
ex[256], ex[257] = 900, 600
ex.get_ifd(0x8769)[40962] = 900
ex.get_ifd(0x8769)[40963] = 600
datos = jpg(foto, exif=ex.tobytes(), comment=b"comentario secreto")
pm = Proyecto.desde_bytes(datos, "c.jpg")
pm.cambiar({"geo": {"recorte": [0.0, 0.0, 0.5, 0.5]}})
r1 = pm.exportar(carpeta, "jpg", 90, None, False)
chequear(b"comentario secreto" not in open(r1, "rb").read() and "comment" not in Image.open(r1).info, "sin «conservar datos»: el comentario del JPG no viaja")
r2 = pm.exportar(carpeta, "jpg", 90, None, True)
ima = Image.open(r2)
e2 = ima.getexif()
sub = e2.get_ifd(0x8769)
chequear(e2.get(271) == "Marca" and sub.get(40962) == ima.width and sub.get(40963) == ima.height and e2.get(256) in (None, ima.width),
         "con «conservar datos»: el EXIF lleva el tamaño de la foto exportada (%sx%s, EXIF %s)" % (ima.width, ima.height, sub.get(40962)))

# CMYK: se guarda en RGB, sin el perfil CMYK
cm = Image.new("CMYK", (80, 60), (10, 20, 30, 0))
cm.info["icc_profile"] = b"perfil-cmyk-de-mentira"
pc = Proyecto(cm, "cmyk")
rc = pc.exportar(carpeta, "jpg", 90)
chequear(Image.open(rc).mode == "RGB" and "icc_profile" not in Image.open(rc).info, "CMYK: sale en RGB sin el perfil CMYK")

# grises de 16 bits: el blanco es 65535, no el máximo de la foto
g16 = Image.fromarray(np.array([[0, 3000], [6000, 3000]], dtype=np.uint16))
chequear(g16.mode.startswith("I"), "(la foto de prueba es de 16 bits: %s)" % g16.mode)
prep = np.asarray(imagen.preparar(g16))
chequear(prep.max() < 40, "gris de 16 bits casi negro sigue casi negro (máximo %d)" % prep.max())

# 3. borrar con un trazo largo: nada queda sin rellenar
os.environ[borrar.ENV] = os.path.join(AQUI, "falso_borrar.py")
for tam, caja in (((3000, 2000), (200, 900, 2800, 960)), ((4000, 600), (100, 250, 3900, 330)), ((1500, 1000), (50, 450, 1450, 520))):
    base = Image.fromarray(np.uint8(np.full((tam[1], tam[0], 3), 90)))
    m = Image.new("L", tam, 0)
    ImageDraw.Draw(m).rectangle(caja, fill=255)
    pb = Proyecto.desde_bytes(png(base), "b.png")
    pb.borrar(m)
    a = np.asarray(pb.original)
    pintado = np.asarray(m) > 128
    verde = a[..., 1] > 170        # base 90, relleno 255: más de la mitad = rellenado (el borde es suave a propósito)
    falta = 100.0 * (pintado & ~verde).sum() / pintado.sum()
    chequear(falta < 1.0, "trazo largo en %dx%d: sin rellenar %.1f %%" % (tam[0], tam[1], falta))

# 4. máscara del fondo: se recalcula al borrar y «volver a calcular» calcula de verdad
os.environ[fondo.ENV] = os.path.join(AQUI, "falso_fondo.py")
base = Image.fromarray(np.uint8(np.full((300, 400, 3), 120)))
pf = Proyecto.desde_bytes(png(base), "f.png")
pf.quitar_fondo("persona")
m1 = pf.mascara
id1 = pf.estado["mascara"]
m = Image.new("L", base.size, 0)
ImageDraw.Draw(m).rectangle((100, 100, 160, 160), fill=255)
os.environ[borrar.ENV] = os.path.join(AQUI, "falso_borrar.py")
pf.borrar(m)
chequear(pf.mascara is not m1 and pf.estado["mascara"] != id1, "al borrar un objeto, la máscara del fondo se recalcula")
pf.deshacer()
chequear(pf.mascara is m1 and pf.estado["mascara"] == id1, "deshacer el borrado vuelve a la máscara de antes")
pf.rehacer()
n = len(pf._mascaras)
pf.quitar_fondo("persona")
chequear(len(pf._mascaras) == n, "quitar de nuevo sin cambios reusa la máscara")
pf.quitar_fondo("persona", recalcular=True)
chequear(len(pf._mascaras) == n + 1, "«Volver a calcular» calcula de nuevo")

# exportaciones a la vez en la misma carpeta: cada una con su nombre
import threading
car2 = tempfile.mkdtemp(prefix="dev-rev2-")
pz = Proyecto.desde_bytes(png(Image.new("RGB", (200, 150), (10, 120, 200))), "z.png")
rutas = []
def _exp():
    rutas.append(pz.exportar(car2, "png"))
hilos = [threading.Thread(target=_exp) for _ in range(8)]
[h.start() for h in hilos]; [h.join() for h in hilos]
chequear(len(set(rutas)) == 8 and len(os.listdir(car2)) == 8, "8 exportaciones a la vez: 8 archivos distintos")

# ganchos de prueba: en una copia instalada no valen
from motor import ganchos
os.environ["AEROGRAFO_PRUEBA_X"] = "valor"
chequear(ganchos.env("AEROGRAFO_PRUEBA_X") == "valor", "copia de desarrollo: el gancho vale")
ganchos.INSTALADA = True
chequear(ganchos.env("AEROGRAFO_PRUEBA_X") is None, "copia instalada: el gancho se ignora")
ganchos.INSTALADA = False

print()
print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
