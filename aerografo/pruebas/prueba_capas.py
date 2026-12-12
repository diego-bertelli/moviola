# SPDX-License-Identifier: GPL-3.0-or-later
"""Capas (texto, rectángulos, elipses): qué dibujan, dónde, y que sean reversibles."""
import io, os, sys, tempfile
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import numpy as np
from PIL import Image
from fotos import capas, imagen
from fotos.proyecto import ErrorProyecto, Proyecto

fallas = []
def chequear(c, t):
    print(("OK   " if c else "FALLA"), t)
    if not c: fallas.append(t)
def png(i):
    b = io.BytesIO(); i.save(b, "PNG"); return b.getvalue()
def lanzar(f, *a, **k):
    try: f(*a, **k); return None
    except Exception as e: return e

gris = Image.new("RGB", (800, 600), (100, 100, 100))
g = np.asarray(gris)

# ---- normalizar
n = capas.normalizar([{"tipo": "texto"}, {"tipo": "rect"}, {"tipo": "elipse", "id": 7}])
chequear([c["id"] for c in n] == [8, 9, 7][:0] or sorted(c["id"] for c in n) == [7, 8, 9] and n[2]["id"] == 7, "ids: se respetan los que hay y se completan los que faltan")
chequear(capas.normalizar(n) == n, "normalizar es idempotente")
for malo, que in (([{"tipo": "otro"}], "tipo"), ([{"tipo": "texto", "zzz": 1}], "dato"), ([{"tipo": "texto", "color": "rojo"}], "color"),
                  ([{"tipo": "texto", "x": float("nan")}], "nan"), ([{"tipo": "texto", "x": True}], "bool"), ("x", "no lista"),
                  ([{"tipo": "texto", "fuente": "Wingdings"}], "fuente"), ([{"tipo": "texto", "visible": 1}], "visible"),
                  ([{"tipo": "texto", "id": 1}, {"tipo": "rect", "id": 1}], "id repetido"), ([{"tipo": "texto"}] * 51, "demasiadas")):
    chequear(isinstance(lanzar(capas.normalizar, malo), capas.ErrorCapas), "rechaza %s" % que)
chequear(capas.normalizar([{"tipo": "texto", "tam": 9, "opacidad": -3}])[0]["tam"] == 1.0, "acota los números")
chequear(len(capas.normalizar([{"tipo": "texto", "texto": "a" * 5000}])[0]["texto"]) == capas.MAX_TEXTO, "recorta el texto largo")

# no se toca la imagen que se pasa (podría ser la foto original compartida)
orig = gris.copy()
capas.dibujar(orig, capas.normalizar([{"tipo": "rect", "color": "#ff0000"}]))
chequear(np.array_equal(np.asarray(orig), g), "dibujar no modifica la imagen de entrada")

# ---- figuras
r = capas.normalizar([{"tipo": "rect", "x": 0.5, "y": 0.5, "ancho": 0.25, "alto": 0.25, "color": "#ff0000"}])
img = capas.dibujar(gris.copy(), r)
a = np.asarray(img)
chequear(tuple(a[300, 400]) == (255, 0, 0) and a[300 + 72, 400, 0] > 240 and a[300, 400 + 97, 0] > 240 and a[300 + 74, 400, 1] < 20 and a[300, 400 + 99, 1] < 20, "el rectángulo rojo cubre 200×150 en el centro")
chequear(tuple(a[300, 400 + 103]) == (100, 100, 100) and tuple(a[300 + 78, 400]) == (100, 100, 100), "y no se pasa")
resto = np.ones(a.shape[:2], bool); resto[220:380, 290:510] = False
chequear(np.array_equal(a[resto], g[resto]), "lo de afuera queda idéntico")
e = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "elipse", "ancho": 0.5, "alto": 0.5, "color": "#00ff00"}]))
ea = np.asarray(e)
chequear(tuple(ea[300, 400]) == (0, 255, 0) and tuple(ea[300 - 140, 400 - 190]) == (100, 100, 100), "la elipse pinta el centro y no las esquinas")
b = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "rect", "ancho": 0.5, "alto": 0.5, "color": "#ff0000", "borde": 0.1, "color_borde": "#0000ff"}]))
ba = np.asarray(b)
chequear(tuple(ba[300, 400]) == (255, 0, 0) and tuple(ba[300, 400 - 195]) == (0, 0, 255), "el borde se pinta de su color")
o = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "rect", "color": "#ffffff", "opacidad": 0.5}]))
chequear(abs(int(np.asarray(o)[300, 400, 0]) - 178) <= 2, "con 50% de opacidad se mezcla (178)")
v = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "rect", "color": "#ffffff", "visible": False}]))
chequear(np.array_equal(np.asarray(v), g), "una capa oculta no se dibuja")
rot = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "rect", "ancho": 0.5, "alto": 0.05, "color": "#ffffff", "rotacion": 90}]))
ra = np.asarray(rot)
chequear(ra[300 - 150, 400, 0] > 200 and ra[300, 400 - 150, 0] == 100, "girada 90° queda vertical")
fuera = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "rect", "x": 1.0, "y": 1.0, "ancho": 0.4, "alto": 0.4, "color": "#ffffff"}]))
chequear(np.asarray(fuera)[599, 799, 0] > 200 and np.asarray(fuera)[0, 0, 0] == 100, "una capa que se sale de la foto se recorta sin romper")
lejos = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "rect", "x": -0.5, "y": -0.5, "ancho": 0.1, "alto": 0.1}]))
chequear(np.array_equal(np.asarray(lejos), g), "una capa totalmente afuera no hace nada")

# ---- texto
t = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "texto", "texto": "HOLA", "tam": 0.2, "color": "#ffffff", "x": 0.5, "y": 0.5}]))
ta = np.asarray(t).astype(int)
cam = (np.abs(ta - g.astype(int)).sum(2) > 0)
ys, xs = np.where(cam)
chequear(len(ys) > 500 and 0.3 * 600 < ys.mean() < 0.7 * 600 and 300 < xs.mean() < 500, "el texto aparece centrado")
chequear(xs.max() - xs.min() > 150, "y tiene ancho de varias letras (%d px)" % (xs.max() - xs.min()))
t2 = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "texto", "texto": "HOLA", "tam": 0.4, "color": "#ffffff"}]))
c2 = np.abs(np.asarray(t2).astype(int) - g.astype(int)).sum(2) > 0
chequear((np.where(c2)[1].max() - np.where(c2)[1].min()) > 1.7 * (xs.max() - xs.min()), "al duplicar «tam» el texto se agranda al doble")
mult = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "texto", "texto": "UNO\nDOS", "tam": 0.1}]))
mc = np.abs(np.asarray(mult).astype(int) - g.astype(int)).sum(2) > 0
chequear(np.where(mc)[0].max() - np.where(mc)[0].min() > 0.12 * 800, "dos renglones ocupan más alto")
con = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "texto", "texto": "I", "tam": 0.3, "contorno": 0.1, "color_contorno": "#ff0000", "color": "#ffffff"}]))
ca = np.asarray(con)
chequear(((ca[..., 0] == 255) & (ca[..., 1] == 0)).sum() > 100, "el contorno rojo aparece")
som = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "texto", "texto": "I", "tam": 0.3, "sombra": 1.0}]))
chequear((np.asarray(som).astype(int).sum(2) < 290).sum() > 50, "la sombra oscurece alrededor")
chequear(isinstance(lanzar(capas.normalizar, [{"tipo": "texto", "texto": "x", "ancho": 1}]), capas.ErrorCapas), "dato de otro tipo de capa: rechazado")
vacio = capas.dibujar(gris.copy(), capas.normalizar([{"tipo": "texto", "texto": ""}]))
chequear(np.array_equal(np.asarray(vacio), g), "texto vacío: no rompe ni dibuja")
chequear(len(capas.tipografias()) >= 1, "hay al menos una fuente (%s)" % ", ".join(capas.tipografias()[:4]))
rg = capas.dibujar(gris.convert("RGBA"), capas.normalizar([{"tipo": "rect", "color": "#ff0000"}]))
chequear(rg.mode == "RGBA" and rg.getpixel((400, 300)) == (255, 0, 0, 255), "sobre una foto con transparencia")
tr = Image.new("RGBA", (800, 600), (0, 0, 0, 0))
rt = capas.dibujar(tr, capas.normalizar([{"tipo": "rect", "color": "#ff0000", "ancho": 0.2, "alto": 0.2}]))
chequear(rt.getpixel((400, 300)) == (255, 0, 0, 255) and rt.getpixel((10, 10))[3] == 0, "sobre transparente la capa queda opaca y el resto transparente")

# ---- Linux: las letras de Microsoft no están, se usan las libres equivalentes (con una carpeta de mentira)
with tempfile.TemporaryDirectory() as fuentes:
    for nom in ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationSerif-Regular.ttf", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"):
        open(os.path.join(fuentes, nom), "wb").close()
    viejo = (sys.platform, capas._carpetas)
    try:
        capas._carpetas = lambda: [fuentes]
        sys.platform = "linux"
        chequear(os.path.basename(capas._ruta("Arial", False, False) or "") == "LiberationSans-Regular.ttf", "Linux: Arial -> Liberation Sans")
        chequear(os.path.basename(capas._ruta("Arial", True, False) or "") == "LiberationSans-Bold.ttf", "Linux: Arial negrita -> Liberation Sans Bold")
        chequear(os.path.basename(capas._ruta("Times New Roman", False, False) or "") == "LiberationSerif-Regular.ttf", "Linux: Times -> Liberation Serif")
        chequear(os.path.basename(capas._ruta("Verdana", False, False) or "") == "DejaVuSans.ttf", "Linux: Verdana -> DejaVu Sans")
        chequear(capas._ruta("Courier New", False, False) is None, "Linux: sin la libre equivalente, no inventa otra")
        chequear(capas.tipografias() == ["Arial", "Segoe UI", "Times New Roman"],
                 "Linux: cada letra libre se ofrece una sola vez, con el nombre de la primera (%s)" % capas.tipografias())
        sys.platform = "win32"
        chequear(capas._ruta("Arial", False, False) is None, "Windows: no se usan las libres (esas letras son de Linux)")
    finally:
        sys.platform, capas._carpetas = viejo

# ---- cajas
cj = capas.cajas(800, 600, capas.normalizar([{"tipo": "rect", "x": 0.5, "y": 0.5, "ancho": 0.25, "alto": 0.25}]))[0]
chequear(all(abs(a - b) < 0.01 for a, b in zip(cj, [0.375, 0.375, 0.625, 0.625])), "la caja del rectángulo es 0.375–0.625 (%s)" % cj)
cr = capas.cajas(800, 600, capas.normalizar([{"tipo": "rect", "ancho": 0.5, "alto": 0.05, "rotacion": 90}]))[0]
chequear((cr[3] - cr[1]) * 600 > (cr[2] - cr[0]) * 800 * 3, "la caja de una capa girada también gira")

# ---- en el proyecto: historial, vista, exportar
foto = Image.new("RGB", (1000, 700), (100, 100, 100))
pr = Proyecto.desde_bytes(png(foto), "c.png")
pr.cambiar({"capas": [{"tipo": "rect", "color": "#ff0000", "ancho": 0.2, "alto": 0.2}]})
est = pr.info()["estado"]
chequear(len(est["capas"]) == 1 and est["capas"][0]["id"] == 1 and pr.info()["puede_deshacer"], "agregar una capa es un paso del historial y recibe id")
v = np.asarray(pr.vista(lado=500))
chequear(v[175, 250, 0] > 240 and v[5, 5, 0] == 100, "la vista previa la muestra")
chequear(pr.cambiar({"capas": est["capas"]}) is False, "mandar lo mismo no suma pasos")
pr.cambiar({"capas": [dict(est["capas"][0], x=0.2)]})
chequear(pr.info()["estado"]["capas"][0]["x"] == 0.2, "mover la capa")
pr.deshacer()
chequear(pr.info()["estado"]["capas"][0]["x"] == 0.5, "deshacer devuelve la posición")
pr.deshacer()
chequear(pr.info()["estado"]["capas"] == [] and np.asarray(pr.vista(lado=500))[175, 250, 0] == 100, "deshacer la capa la saca")
pr.rehacer(); pr.rehacer()
chequear(pr.info()["estado"]["capas"][0]["x"] == 0.2, "rehacer")
chequear(isinstance(lanzar(pr.cambiar, {"capas": [{"tipo": "mal"}]}), ErrorProyecto), "capas inválidas: error claro")
chequear(isinstance(lanzar(pr.cambiar, {"capas": "x"}), ErrorProyecto), "capas que no son lista: error claro")
cj = pr.cajas_capas()
chequear(len(cj) == 1 and abs((cj[0][0] + cj[0][2]) / 2 - 0.2) < 0.01, "las cajas del proyecto siguen a la capa")
pr.restablecer()
chequear(pr.info()["estado"]["capas"] == [], "restablecer saca las capas")
pr.deshacer()

# con recorte y giro: las capas van sobre la foto ya recortada
pr2 = Proyecto.desde_bytes(png(foto), "c.png")
pr2.cambiar({"geo": {"recorte": [0.5, 0.0, 0.5, 1.0]}, "capas": [{"tipo": "rect", "color": "#ff0000", "x": 0.5, "y": 0.5, "ancho": 0.2, "alto": 0.2}]})
with tempfile.TemporaryDirectory() as tmp:
    ruta = pr2.exportar(tmp, "png")
    with Image.open(ruta) as im:
        im.load(); im = im.copy()
    chequear(im.size == (500, 700) and im.getpixel((250, 350)) == (255, 0, 0) and im.getpixel((10, 10)) == (100, 100, 100), "exportar: la capa va sobre el recorte (centro del recorte)")
    pr2.deshacer()
    with Image.open(pr2.exportar(tmp, "png")) as im2:
        chequear(im2.getpixel((250, 350)) == (100, 100, 100), "y no sale si se deshizo")
# tamaño distinto, misma proporción
pr3 = Proyecto.desde_bytes(png(foto), "c.png")
pr3.cambiar({"capas": [{"tipo": "texto", "texto": "Hola", "tam": 0.1}]})
chico = np.asarray(pr3.vista(lado=250)).astype(int); grande = np.asarray(pr3.vista(lado=1000)).astype(int)
mc = np.where((np.abs(chico - 100).sum(2)) > 30); mg = np.where((np.abs(grande - 100).sum(2)) > 30)
chequear(abs(mc[1].mean() / 250 - mg[1].mean() / 1000) < 0.01 and abs(mc[0].mean() / 175 - mg[0].mean() / 700) < 0.01, "el texto cae en el mismo lugar relativo a cualquier tamaño")
# ---- capa de imagen (logo)
logo = Image.new("RGBA", (200, 100), (255, 0, 0, 255))
lg = {1: logo}
ci = capas.normalizar([{"tipo": "imagen", "img": 1, "x": 0.5, "y": 0.5, "ancho": 0.4}])
r = capas.dibujar(Image.new("RGB", (1000, 500), (0, 0, 0)), ci, lg)
chequear(r.getpixel((500, 250)) == (255, 0, 0) and r.getpixel((100, 100)) == (0, 0, 0), "imagen: se dibuja en su lugar")
chequear(r.getpixel((500, 250 + 99)) == (255, 0, 0) and r.getpixel((500, 250 + 110)) == (0, 0, 0), "imagen: conserva la proporción (400x200 px)")
sin = capas.dibujar(Image.new("RGB", (100, 100), (0, 0, 0)), ci, {})
chequear(sin.getpixel((50, 50)) == (0, 0, 0), "imagen que falta: no dibuja y no rompe")
medio = capas.dibujar(Image.new("RGB", (100, 100), (0, 0, 0)), capas.normalizar([{"tipo": "imagen", "img": 1, "opacidad": 0.5, "ancho": 1.0}]), lg)
chequear(120 <= medio.getpixel((50, 50))[0] <= 135, "imagen: opacidad")
cj = capas.cajas(1000, 500, ci, lg)
chequear(abs(cj[0][0] - 0.3) < 0.01 and abs(cj[0][2] - 0.7) < 0.01, "imagen: su caja")
for malo in ({"tipo": "imagen", "img": -1}, {"tipo": "imagen", "img": True}, {"tipo": "imagen", "img": 1.5}, {"tipo": "imagen", "color": "#ffffff"}):
    try:
        capas.normalizar([malo]); chequear(False, "imagen inválida rechazada: %r" % (malo,))
    except capas.ErrorCapas:
        chequear(True, "imagen inválida rechazada")
pi = Proyecto.desde_bytes(png(foto), "c.png")
try:
    pi.cambiar({"capas": [{"tipo": "imagen", "img": 7}]}); chequear(False, "capa con imagen inexistente rechazada")
except ErrorProyecto:
    chequear(True, "capa con imagen inexistente rechazada")
b_logo = io.BytesIO(); Image.new("RGB", (200, 100), (255, 0, 0)).save(b_logo, "PNG")
iid = pi.agregar_imagen(b_logo.getvalue())
chequear(pi.info()["imagenes"] == {str(iid): [200, 100]}, "agregar_imagen: queda registrada")
pi.cambiar({"capas": [{"tipo": "imagen", "img": iid, "ancho": 0.3}]})
chequear(np.asarray(pi.vista(lado=500))[175, 250].tolist() == [255, 0, 0], "proyecto: la vista muestra el logo")
pi.deshacer()
chequear(np.asarray(pi.vista(lado=500))[175, 250].tolist() == [100, 100, 100], "deshacer saca el logo")
pi.rehacer()
chequear(np.asarray(pi.vista(lado=500))[175, 250].tolist() == [255, 0, 0], "rehacer lo vuelve (la imagen sigue guardada)")
with tempfile.TemporaryDirectory() as tmp:
    with Image.open(pi.exportar(tmp, "png")) as im:
        im.load(); chequear(im.getpixel((500, 350)) == (255, 0, 0), "exportar: sale el logo a tamaño completo")
try:
    pi.agregar_imagen(b"no soy una imagen"); chequear(False, "archivo que no es imagen rechazado")
except ErrorProyecto:
    chequear(True, "archivo que no es imagen rechazado")
print(); print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
