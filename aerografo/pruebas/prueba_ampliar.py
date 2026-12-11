# SPDX-License-Identifier: GPL-3.0-or-later
"""Mejorar resolución: con un Real-ESRGAN de mentira (se sabe qué hace) y con el de verdad si está instalado."""
import io, os, sys, tempfile, time
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import numpy as np
from PIL import Image
from fotos import ampliar
from fotos.proyecto import ErrorProyecto, Proyecto

fallas = []
def chequear(c, t):
    print(("OK   " if c else "FALLA"), t)
    if not c: fallas.append(t)
def png(i):
    b = io.BytesIO(); i.save(b, "PNG"); return b.getvalue()
def abrir(ruta):
    with Image.open(ruta) as i:
        i.load(); return i.copy()
def lanzar(f, *a, **k):
    try: f(*a, **k); return None
    except Exception as e: return e

y, x = np.mgrid[0:60, 0:80]
foto = Image.fromarray(np.uint8(np.stack([x * 3, y * 4, x + y], -1)))

os.environ[ampliar.ENV] = os.path.join(AQUI, "falso_esrgan.py")
chequear(ampliar.falta() is None, "con el programa de mentira no falta nada")
avances = []
for f in (2, 4):
    r = ampliar.ampliar(foto, f, "foto", avances.append)
    chequear(r.size == (80 * f, 60 * f) and r.mode == "RGB", "×%d da %dx%d" % (f, 80 * f, 60 * f))
chequear(avances and avances[-1] == 1.0 and 0.5 in avances and avances == sorted(avances[:avances.index(1.0) + 1]) + avances[avances.index(1.0) + 1:], "el avance se lee de la salida y llega a 1 (%s)" % avances[:4])
rgba = foto.convert("RGBA"); rgba.putalpha(Image.new("L", foto.size, 77))
r = ampliar.ampliar(rgba, 2)
chequear(r.mode == "RGBA" and r.getpixel((5, 5))[3] == 77, "la transparencia se conserva")
chequear(isinstance(lanzar(ampliar.ampliar, foto, 3), ampliar.ErrorAmpliar), "×3 no existe")
chequear(isinstance(lanzar(ampliar.ampliar, foto, 2, "otro"), ampliar.ErrorAmpliar), "tipo desconocido: error")
chequear("demasiado" in str(lanzar(ampliar.ampliar, Image.new("RGB", (9000, 9000)), 2)), "salida gigante: se rechaza antes de empezar")
chequear(isinstance(lanzar(ampliar.ampliar, foto, 2, "foto", None, lambda: True), ampliar.ErrorAmpliar), "se puede cancelar")
modelo_ant = ampliar.MODELOS["foto"]; ampliar.MODELOS["foto"] = "fallar"
chequear("vkAllocate" in str(lanzar(ampliar.ampliar, foto, 2)), "si el programa falla, el error lo dice")
ampliar.MODELOS["foto"] = modelo_ant
chequear(len([f for f in os.listdir(tempfile.gettempdir()) if f.startswith("aerografo-")]) == 0, "no deja carpetas temporales")

pr = Proyecto.desde_bytes(png(foto), "a.png")
with tempfile.TemporaryDirectory() as tmp:
    im = abrir(pr.exportar(tmp, "png", ampliar={"factor": 2, "modelo": "foto"}))
    chequear(im.size == (160, 120), "exportar con ×2 guarda 160x120")
    im = abrir(pr.exportar(tmp, "png", ampliar={"factor": 4, "modelo": "dibujo"}, lado_max=200))
    chequear(max(im.size) == 200, "y respeta el tamaño máximo después de agrandar")
    chequear(abrir(pr.exportar(tmp, "png")).size == (80, 60), "sin ampliar queda igual")
    for malo in ({"factor": 3}, {"factor": 2, "modelo": "x"}, {"zzz": 1}, "2", {"factor": True}):
        chequear(isinstance(lanzar(pr.exportar, tmp, "png", ampliar=malo), ErrorProyecto), "pedido inválido rechazado: %r" % (malo,))
    chequear(len(os.listdir(tmp)) == 3, "los rechazos no dejan archivos")
# muestra: un pedacito agrandado, para ver antes de exportar
pm = Proyecto.desde_bytes(png(foto), "m.png")
antes, despues = pm.muestra_ampliar(4, "foto", 0.5, 0.5)
L = min(160, *foto.size)
chequear(despues.size == (4 * L, 4 * L) and antes.size == despues.size, "muestra ×4 de %d px: sale de %d×%d (%s)" % (L, 4 * L, 4 * L, despues.size))
antes2, despues2 = pm.muestra_ampliar(2, "dibujo", 0.0, 1.0)
chequear(despues2.size == (2 * L, 2 * L), "muestra ×2 en la esquina: sigue dentro de la foto (%s)" % (despues2.size,))
chico_p = Proyecto.desde_bytes(png(foto.resize((60, 40))), "c.png")
chequear(chico_p.muestra_ampliar(2, "foto")[1].size == (80, 80), "foto más chica que la ventana: usa la foto entera (el lado del cuadrado es el menor, 40)")
pm.cambiar({"aj": {"exposicion": 1.0}})
claro = np.asarray(pm.muestra_ampliar(4, "foto")[0]).mean()
chequear(claro > np.asarray(antes).mean() + 5, "la muestra lleva los ajustes de la foto")
for malo in ((3, "foto", 0.5, 0.5), (2, "otro", 0.5, 0.5), (2, "foto", 2, 0.5), (True, "foto", 0.5, 0.5)):
    chequear(isinstance(lanzar(pm.muestra_ampliar, *malo), ErrorProyecto), "muestra inválida rechazada: %r" % (malo,))

# progreso y cancelación al exportar
from fotos.exportacion import Exportacion
pg = Proyecto.desde_bytes(png(foto), "p.png")
visto = []
carp = tempfile.mkdtemp(prefix="dev-prog-")
ruta = pg.exportar(carp, "png", ampliar={"factor": 4}, al_progresar=lambda f, t: visto.append((f, t)))
fr = [f for f, _ in visto]
chequear(os.path.isfile(ruta) and fr == sorted(fr) and fr[0] < 0.1 and fr[-1] >= 0.9 and len(set(t for _, t in visto)) >= 2, "exportar avisa el avance en orden (%d avisos)" % len(visto))
antes_n = len(os.listdir(carp))
e1 = lanzar(pg.exportar, carp, "png", ampliar={"factor": 4}, cancelar=lambda: True)
chequear(isinstance(e1, ErrorProyecto) and len(os.listdir(carp)) == antes_n, "cancelar: error y no queda ningún archivo")
ex = Exportacion()
ex.iniciar(pg, carp, "jpg", 90, None, False, {"factor": 2})
ex.esperar(60)
st = ex.estado()
chequear(not st["activo"] and st["ruta"] and os.path.isfile(st["ruta"]) and st["fraccion"] == 1.0 and not st["error"], "Exportacion: termina y deja la ruta")
ex.iniciar(pg, carp, "gif", 90, None, False, None); ex.esperar(60)
chequear(ex.estado()["error"] and not ex.estado()["ruta"], "Exportacion: un error queda en el estado")
ex.iniciar(pg, carp, "png", 90, None, False, {"factor": 4}); ex.cancelar(); ex.esperar(60)
chequear(ex.estado()["cancelado"] or ex.estado()["ruta"], "Exportacion: cancelar (o ya había terminado)")

os.environ[ampliar.ENV] = os.path.join(AQUI, "no_existe.exe")
chequear(isinstance(lanzar(pr.exportar, tempfile.gettempdir(), "png", ampliar={"factor": 2}), ErrorProyecto) and pr.info()["falta_ampliar"], "sin programa: error claro")

del os.environ[ampliar.ENV]
if ampliar.buscar():
    chico = foto.resize((160, 120))
    t = time.time(); r = ampliar.ampliar(chico, 4, "foto"); seg = time.time() - t
    base = np.asarray(chico.resize((640, 480), Image.Resampling.BICUBIC)).astype(int)
    err = np.abs(np.asarray(r).astype(int) - base).mean()
    chequear(r.size == (640, 480) and err < 20, "Real-ESRGAN real: ×4 (%.1f s, se parece al bicúbico: %.1f)" % (seg, err))
    r = ampliar.ampliar(chico, 2, "dibujo"); chequear(r.size == (320, 240), "Real-ESRGAN real: ×2 dibujo")
else:
    print("(Real-ESRGAN real no instalado: se saltea)")
print(); print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
