# SPDX-License-Identifier: GPL-3.0-or-later
"""Quitar el fondo: con un modelo de mentira (exacto, se sabe qué es «persona») y con el modelo real si está instalado."""

import io
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

import numpy as np
from PIL import Image

from fotos import fondo, imagen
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


def escena():
    """Fondo azul con un cuadrado rojo (la «persona») en el centro."""
    im = Image.new("RGB", (400, 300), (30, 60, 200))
    im.paste((220, 30, 30), (150, 100, 250, 200))
    return im


def lanzar(f, *a):
    try:
        f(*a)
        return None
    except Exception as e:
        return e


# ---------------------------------------------------------------- sin modelo
os.environ[fondo.ENV] = os.path.join(AQUI, "no_existe.onnx")
p = Proyecto.desde_bytes(png(escena()), "e.png")
chequear(isinstance(lanzar(p.quitar_fondo), ErrorProyecto) and ("modelo" if fondo.hay_motor() else "ONNX Runtime") in (p.info()["falta_fondo"]["persona"] or ""), "sin modelo: error claro que dice qué falta")
chequear(p.estado["fondo"]["modo"] == "ninguno", "y el estado no cambia")

# ---------------------------------------------------------------- con el modelo de mentira
os.environ[fondo.ENV] = os.path.join(AQUI, "falso_fondo.py")
p = Proyecto.desde_bytes(png(escena()), "e.png")
chequear(not p.info()["tiene_mascara"] and p.info()["falta_fondo"]["persona"] is None, "antes de quitar no hay máscara")
p.quitar_fondo()
chequear(p.info()["tiene_mascara"] and p.estado["fondo"]["modo"] == "transparente", "quitar el fondo calcula la máscara y deja transparente")
v = p.vista()
a = np.asarray(v)
chequear(v.mode == "RGBA" and a[150, 200, 3] == 255 and a[10, 10, 3] == 0, "adentro opaco, afuera transparente")
chequear(tuple(a[150, 200, :3]) == (220, 30, 30), "la persona conserva su color")

p.cambiar({"fondo": {"modo": "color", "color": "#00ff00"}})
a = np.asarray(p.vista().convert("RGB"))
chequear(tuple(a[10, 10]) == (0, 255, 0) and tuple(a[150, 200]) == (220, 30, 30), "fondo de color liso")
p.cambiar({"fondo": {"modo": "difuminar", "cuanto": 1.0}})
v = p.vista()
a = np.asarray(v)
chequear(v.mode == "RGB" and tuple(a[150, 200]) == (220, 30, 30), "fondo difuminado: la persona queda nítida")
chequear(a[10, 10, 2] > a[10, 10, 0], "y el fondo sigue siendo azulado")
p.cambiar({"fondo": {"modo": "ninguno"}})
chequear(tuple(np.asarray(p.vista().convert("RGB"))[10, 10]) == (30, 60, 200), "modo «ninguno» devuelve la foto entera sin tocar la máscara")
chequear(p.info()["tiene_mascara"], "la máscara se conserva para volver a usarla")
p.deshacer()
chequear(p.estado["fondo"]["modo"] == "difuminar", "se puede deshacer")

# borde: achicar o agrandar a la persona
p.cambiar({"fondo": {"modo": "transparente", "borde": 0.0}})
def opacos(pp):
    return int((np.asarray(pp.vista())[..., 3] > 127).sum())
base = opacos(p)
p.cambiar({"fondo": {"borde": 1.0, "suavizado": 0.2}})
grande = opacos(p)
p.cambiar({"fondo": {"borde": -1.0}})
chico = opacos(p)
chequear(chico < base < grande, "borde -1 / 0 / +1 achica y agranda: %d < %d < %d" % (chico, base, grande))
p.cambiar({"fondo": {"borde": 0.0, "suavizado": 1.0}})
al = np.asarray(p.vista())[..., 3]
chequear(((al > 5) & (al < 250)).sum() > 100, "suavizado crea bordes graduales")

# interacción con la geometría y los ajustes: la máscara acompaña a la foto
p.cambiar({"fondo": {"modo": "transparente", "suavizado": 0.0, "borde": 0.0}, "geo": {"giro": 1}, "aj": {"exposicion": 0.5}})
v = p.vista()
a = np.asarray(v)
chequear(v.size == (300, 400) and a[200, 150, 3] == 255 and a[5, 5, 3] == 0, "girada la foto, la máscara gira con ella")
chequear(a[200, 150, 0] > 220 or a[200, 150, 1] > 30, "los ajustes se aplican a la persona (%s)" % a[200, 150])
p.cambiar({"geo": {"giro": 0, "recorte": [0.0, 0.0, 0.5, 0.5]}})
a = np.asarray(p.vista())
chequear(a.shape[:2] == (150, 200) and a[10, 10, 3] == 0 and a[140, 190, 3] == 255, "recortada la foto, la máscara también")

# exportar
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    p.cambiar({"geo": {"recorte": None}})
    rp = p.exportar(tmp, "png")
    im = Image.open(rp)
    chequear(im.mode == "RGBA" and im.getpixel((5, 5))[3] == 0 and im.getpixel((200, 150))[3] == 255, "PNG exportado con transparencia")
    rj = p.exportar(tmp, "jpg", 90)
    j = Image.open(rj).convert("RGB")
    chequear(all(c > 240 for c in j.getpixel((5, 5))), "JPG exportado: lo transparente sale blanco")
    p.cambiar({"fondo": {"modo": "color", "color": "#102030"}})
    rc = Image.open(p.exportar(tmp, "jpg", 95)).convert("RGB")
    chequear(max(abs(a - b) for a, b in zip(rc.getpixel((5, 5)), (16, 32, 48))) < 6, "JPG con fondo de color")

# ---------------------------------------------------------------- el segundo modelo («general»)
os.environ[fondo.ENV] = os.path.join(AQUI, "no_existe.onnx")
os.environ[fondo.MODELOS["general"]["env"]] = os.path.join(AQUI, "falso_fondo.py")
g = Proyecto.desde_bytes(png(escena()), "g.png")
inf = g.info()
chequear(inf["falta_fondo"]["general"] is None and inf["falta_fondo"]["persona"] is not None, "cada modelo informa por separado si está")
chequear(isinstance(lanzar(g.quitar_fondo, "persona"), ErrorProyecto) and not g.info()["tiene_mascara"], "pedir el modelo que falta no rompe nada")
g.quitar_fondo("general")
chequear(g.info()["mascara_modelo"] == "general" and g.info()["tiene_mascara"], "quitar el fondo con el modelo general")
# cambiar de modelo SIN pedir «recalcular» también es un paso con su máscara: un deshacer posterior no vuelve al modelo de antes
os.environ[fondo.ENV] = os.path.join(AQUI, "falso_fondo.py")
h = Proyecto.desde_bytes(png(escena()), "h.png")
h.quitar_fondo("persona")
n_persona = h.estado["mascara"]
h.quitar_fondo("general")
chequear(h.estado["mascara"] != n_persona, "cambiar de modelo guarda la máscara nueva en el historial")
h.cambiar({"aj": dict(h.estado["aj"], exposicion=0.2)})
h.deshacer()
chequear(h.info()["mascara_modelo"] == "general", "tras un ajuste y un deshacer, sigue el modelo elegido")
h.deshacer()
chequear(h.info()["mascara_modelo"] == "persona", "y otro deshacer vuelve a la máscara del modelo anterior")
del os.environ[fondo.ENV]
chequear(isinstance(lanzar(g.quitar_fondo, "inventado"), ErrorProyecto), "modelo desconocido: error claro")
os.environ[fondo.ENV] = os.path.join(AQUI, "falso_fondo.py")
g.quitar_fondo("persona")
chequear(g.info()["mascara_modelo"] == "persona", "cambiar de modelo recalcula la máscara")
del os.environ[fondo.MODELOS["general"]["env"]]

# ---------------------------------------------------------------- validación
q = Proyecto.desde_bytes(png(escena()))
for malo in ({"fondo": {"modo": "rarísimo"}}, {"fondo": {"color": "rojo"}}, {"fondo": {"color": "#12345"}}, {"fondo": {"cuanto": "x"}},
              {"fondo": {"inventado": 1}}, {"fondo": []}, {"fondo": {"borde": float("inf")}}):
    chequear(isinstance(lanzar(q.cambiar, malo), ErrorProyecto), "rechaza %s" % (malo,))
chequear(q.cambiar({"fondo": {"borde": 50}}) and q.estado["fondo"]["borde"] == 1.0, "acota el borde a 1")
chequear(isinstance(lanzar(imagen.normalizar, {"aj": {}, "otra": {}}), imagen.ErrorImagen), "rechaza grupos desconocidos")
chequear(q.estado == imagen.normalizar(q.estado), "normalizar es idempotente con fondo")
q.cambiar({"fondo": {"modo": "transparente"}})
chequear(np.asarray(q.vista()).shape[2] == 3, "sin máscara, el modo de fondo no hace nada (sigue RGB)")

# ---------------------------------------------------------------- modelo real (si está instalado)
del os.environ[fondo.ENV]
if fondo.buscar():
    foto = Image.new("RGB", (1600, 1200), (90, 140, 90))
    t = time.time()
    m = fondo.mascara(foto)
    chequear(m.dtype == np.uint8 and m.shape == (1200, 1600) and m.mean() < 40, "modelo real: corre sobre una imagen de 1600x1200 (%.1f s)" % (time.time() - t))
    grande = Image.new("RGB", (6000, 4000), (120, 120, 120))
    t = time.time()
    m = fondo.mascara(grande)
    chequear(max(m.shape) == fondo.LADO_MASCARA, "modelo real: en una foto de 24 MP trabaja a %s (%.1f s)" % (m.shape, time.time() - t))
    pr = Proyecto.desde_bytes(png(foto), "r.png")
    pr.quitar_fondo()
    chequear(pr.vista().size == (1200, 900), "modelo real: integrado al proyecto")
else:
    print("(modelo RVM real no instalado: se saltea)")

if fondo.buscar("general"):
    # figura clara sobre un fondo liso: U²-Net tiene que quedarse con la figura
    im = Image.new("RGB", (800, 600), (235, 235, 235))
    from PIL import ImageDraw
    ImageDraw.Draw(im).ellipse((250, 150, 550, 450), fill=(180, 40, 30))
    t = time.time()
    m = fondo.mascara(im, "general")
    chequear(m.shape == (600, 800) and m[300, 400] > 200 and m[20, 20] < 40, "U²-Net real: se queda con la figura y saca el fondo (%.1f s)" % (time.time() - t))
    # la verificación SHA-256: con una suma equivocada se rechaza
    buena = fondo.MODELOS["general"]["sha256"]
    fondo._verificados.clear()
    fondo.MODELOS["general"]["sha256"] = "0" * 64
    chequear(isinstance(lanzar(fondo.mascara, im, "general"), fondo.ErrorFondo), "U²-Net con una suma SHA-256 distinta: se rechaza")
    fondo.MODELOS["general"]["sha256"] = buena
    chequear(lanzar(fondo.mascara, im, "general") is None, "y con la suma correcta se usa")
    # el filtro guiado acerca el borde de la máscara al borde de la foto
    guia = np.zeros((100, 100), np.float32)
    guia[:, 50:] = 1.0
    corrida = np.zeros((100, 100), np.float32)
    corrida[:, 54:] = 1.0                                   # el borde de la máscara está 4 px más allá del de la foto
    af = fondo.guiado(guia, corrida, 12, 1e-3)
    cruce = int(np.argmax(af[50] > 0.5))
    chequear(abs(cruce - 50) <= 1 and 0.0 <= af.min() and af.max() <= 1.0, "filtro guiado: el borde pasa de 54 a %d (el de la foto es 50)" % cruce)
else:
    print("(U²-Net real no instalado: se saltea)")

# ---------------------------------------------------------------- imagen propia de fondo
pi = Proyecto(escena(), "i")
pi.mascara, pi.mascara_modelo = np.zeros((300, 400), np.uint8), "objeto"
m = np.zeros((300, 400), np.uint8); m[100:200, 150:250] = 255
pi.mascara = m
chequear(isinstance(lanzar(pi.cambiar, {"fondo": {"modo": "imagen"}}), ErrorProyecto), "modo imagen sin elegir imagen: error claro")
chequear(isinstance(lanzar(pi.cambiar, {"fondo": {"modo": "imagen", "img": 99}}), ErrorProyecto), "modo imagen con una imagen que no existe: error")
chequear(isinstance(lanzar(imagen.normalizar, {"fondo": {"img": True}}), imagen.ErrorImagen), "img booleano rechazado")
ancha = Image.new("RGB", (800, 200), (0, 200, 0)); ancha.paste((255, 255, 0), (0, 0, 400, 200))   # mitad amarilla, mitad verde
idf = pi.agregar_imagen(png(ancha))
pi.cambiar({"fondo": {"modo": "imagen", "img": idf}})
v = pi.vista(lado=400)
chequear(v.size == (400, 300), "la vista mantiene el tamaño")
chequear(v.getpixel((150, 20))[:3] == (255, 255, 0) and v.getpixel((250, 280))[:3] == (0, 200, 0), "el fondo es la imagen propia, llenando el cuadro y centrada (%s %s)" % (v.getpixel((150, 20)), v.getpixel((250, 280))))
chequear(v.getpixel((200, 150))[:3] == (220, 30, 30), "la persona sigue arriba del fondo nuevo")
pi.deshacer()
chequear(pi.estado["fondo"]["modo"] == "ninguno", "deshacer vuelve atrás")
pi.rehacer()
chequear(pi.estado["fondo"]["img"] == idf and pi.info()["imagenes"][str(idf)] == [800, 200], "rehacer y info cuentan la imagen")
pi2 = Proyecto(escena(), "j"); pi2.mascara = m
pi2.estado["fondo"].update(modo="imagen", img=7)
chequear(imagen.renderizar(pi2.original, pi2.estado, True, m, {}).getpixel((10, 10))[:3] == (255, 255, 255), "si la imagen falta al dibujar, cae al color (no se rompe)")

print()
print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
