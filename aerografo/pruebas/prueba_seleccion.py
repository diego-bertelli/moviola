# SPDX-License-Identifier: GPL-3.0-or-later
"""Elegir objetos tocándolos: con un modelo de mentira (qué toca se sabe exacto) y con SAM 2 real si está instalado."""

import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

import numpy as np
from PIL import Image

from fotos import borrar, seleccion
from fotos.proyecto import ErrorProyecto, Proyecto

fallas = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA"), texto)
    if not cond:
        fallas.append(texto)


def lanzar(f, *a):
    try:
        f(*a)
        return None
    except Exception as e:
        return e


tmp = tempfile.mkdtemp(prefix="dev-sel-")
log = os.path.join(tmp, "log.txt")
os.environ["FALSO_SAM2_LOG"] = log
os.environ[seleccion.ENV] = os.path.join(AQUI, "falso_sam2.py")
os.environ[borrar.ENV] = os.path.join(AQUI, "falso_borrar.py")


def foto():
    a = np.zeros((200, 300, 3), np.uint8)
    a[:] = (40, 90, 160)
    return Image.fromarray(a)


p = Proyecto(foto(), "f")
chequear(p.info()["falta_objeto"] is None, "con el modelo de mentira no falta nada")
chequear(isinstance(lanzar(p.seleccion_como_fondo), ErrorProyecto), "sin elegir nada no se puede usar la selección")
m = p.seleccionar([(0.5, 0.5, True)])
chequear(m.shape == (200, 300) and m.dtype == np.uint8 and set(np.unique(m)) <= {0, 255}, "la máscara es 0/255 y del tamaño de la foto")
chequear(m[100, 150] == 255 and m[0, 0] == 0, "el centro está elegido y la esquina no")
m2 = p.seleccionar([(0.5, 0.5, True), (0.5, 0.5, False)])
chequear(m2.max() == 0, "un toque negativo encima saca lo elegido")
chequear(open(log).read().count("fijar") == 1, "la foto se mira una sola vez aunque se toque varias veces")
for malo in ([], [(0.5, 0.5, True)] * 25):
    chequear(isinstance(lanzar(p.seleccionar, malo), ErrorProyecto), "toques inválidos (%d): error claro" % len(malo))

# dejar solo lo elegido
p.seleccionar([(0.25, 0.5, True)])
v0 = p.version
p.seleccion_como_fondo()
chequear(p.mascara is not None and p.mascara_modelo == "objeto" and p.estado["fondo"]["modo"] == "transparente", "queda como máscara de fondo, transparente")
chequear(p.seleccion is None and p.version > v0, "la selección se consume")
p.deshacer()
chequear(p.estado["fondo"]["modo"] == "ninguno", "deshacer vuelve el fondo")
chequear(not p.info()["tiene_mascara"], "deshacer también saca la máscara de objeto")
p.rehacer()
chequear(p.info()["tiene_mascara"] and p.info()["mascara_modelo"] == "objeto", "rehacer la devuelve (info cuenta la máscara de objeto)")
p.deshacer()

# con el fondo ya quitado: «dejar solo lo elegido» es un paso y deshacer vuelve a la máscara anterior
import numpy as _np
p.mascara, p.mascara_modelo = _np.full((p.original.height, p.original.width), 255, "uint8"), "persona"
viejo = p.estado["mascara"] = p._guardar_mascara(p.mascara, "persona")
p.estado["fondo"]["modo"] = "transparente"
p.seleccionar([(0.25, 0.5, True)])
n = len(p._deshacer)
p.seleccion_como_fondo()
chequear(len(p._deshacer) == n + 1 and p.mascara_modelo == "objeto", "dejar solo lo elegido suma un paso al historial")
p.deshacer()
chequear(p.mascara_modelo == "persona" and p.mascara.min() == 255 and p.estado["mascara"] == viejo, "deshacer devuelve la máscara de antes")

# borrar lo elegido (borra con el modelo de mentira: ver falso_borrar.py)
p2 = Proyecto(foto(), "g")
p2.seleccionar([(0.5, 0.5, True)])
r0 = p2.estado["retoques"]
p2.seleccion_borrar()
chequear(p2.estado["retoques"] == r0 + 1 and p2.seleccion is None, "borrar lo elegido suma un retoque")
p2.deshacer()
chequear(p2.estado["retoques"] == r0, "y se deshace")
chequear(isinstance(lanzar(p2.seleccion_borrar), ErrorProyecto), "sin selección no borra")
# tras un retoque, la foto se vuelve a mirar
open(log, "w").close()
p2.rehacer()
p2.seleccionar([(0.5, 0.5, True)])
chequear(open(log).read().count("fijar") == 1, "con la foto cambiada se vuelve a mirar")

# limpieza de la máscara
yy, xx = np.mgrid[0:300, 0:400]
bruta = (((xx - 200) ** 2 + (yy - 150) ** 2) < 90 ** 2)
bruta[148:152, 198:202] = False                        # un agujero chico
bruta[10:14, 10:14] = True                             # una mota suelta
bruta[250:290, 330:390] = True                         # una isla grande (parecida en tamaño a la mitad del disco)
bruta = bruta.astype(np.uint8) * 255
lim = seleccion.limpiar(bruta, [(0.5, 0.5, True)])
chequear(lim.shape == bruta.shape and lim.dtype == np.uint8, "limpiar conserva forma y tipo")
chequear(lim[150, 200] == 255, "limpiar tapa el agujero chico")
chequear(lim[12, 12] == 0, "limpiar saca la mota suelta")
chequear(lim[270, 360] == 0, "limpiar saca una isla chica frente al objeto grande")
chequear(abs(int((lim > 0).sum()) - int((bruta[40:260, 100:300] > 0).sum())) < 0.1 * (lim > 0).sum(), "el objeto principal casi no cambia de tamaño")
lim2 = seleccion.limpiar(bruta, [(0.5, 0.5, True), (360 / 400, 270 / 300, True)])
chequear(lim2[270, 360] == 255, "una isla que la persona tocó se queda")
agu = seleccion.limpiar(bruta, [(0.5, 0.5, True), (0.5, 0.5, False)])
chequear(agu[150, 200] == 0, "un agujero que la persona tocó para sacar se queda abierto")
chequear(seleccion.limpiar(np.zeros((50, 50), np.uint8), []).max() == 0, "una máscara vacía sigue vacía")

# pincel de refinado
pp = Proyecto(foto(), "p")
base = pp.seleccionar([(0.5, 0.5, True)])
con = pp.seleccionar([(0.5, 0.5, True)], [{"r": 0.03, "mas": True, "p": [[0.05, 0.1], [0.1, 0.1]]},
                                          {"r": 0.03, "mas": False, "p": [[0.5, 0.5]]}])
chequear(con[20, 22] == 255 and base[20, 22] == 0, "el pincel + agrega lo pintado")
chequear(con[100, 150] == 0 and base[100, 150] == 255, "el pincel − saca lo pintado")
chequear(con.shape == base.shape, "el tamaño no cambia")
solo = pp.seleccionar([], [{"r": 0.05, "mas": True, "p": [[0.5, 0.5], [0.6, 0.5]]}])
chequear(solo.shape == base.shape and solo[100, 165] == 255 and solo[0, 0] == 0, "el pincel solo, sin toques, elige lo pintado")
orden = pp.seleccionar([], [{"r": 0.05, "mas": True, "p": [[0.5, 0.5]]}, {"r": 0.02, "mas": False, "p": [[0.5, 0.5]]}])
chequear(orden[100, 150] == 0 and orden[100, 160] == 255, "los trazos se aplican en orden (un agujero dentro del pintado)")
chequear(isinstance(lanzar(pp.seleccionar, [], []), ErrorProyecto), "sin toques ni trazos: error claro")

# elegir con una caja
pc = Proyecto(foto(), "c")
mc = pc.seleccionar([], None, (0.1, 0.2, 0.4, 0.6))
chequear(mc[80, 60] == 255 and mc[10, 10] == 0 and mc[80, 200] == 0, "una caja sola elige lo de adentro (modelo de mentira)")
mc2 = pc.seleccionar([(0.8, 0.5, False)], None, (0.1, 0.2, 0.4, 0.6))
chequear(mc2[80, 60] == 255, "la caja se combina con toques")
chequear(isinstance(lanzar(pc.seleccionar, [], None, None), ErrorProyecto), "ni toques ni caja: error claro")

# sin modelo
os.environ[seleccion.ENV] = os.path.join(tmp, "no_existe.py")
p3 = Proyecto(foto(), "h")
chequear(("SAM 2" if seleccion.hay_motor() else "ONNX Runtime") in (p3.info()["falta_objeto"] or ""), "sin modelo, el aviso lo nombra")
chequear(isinstance(lanzar(p3.seleccionar, [(0.5, 0.5, True)]), ErrorProyecto), "sin modelo, error claro")

# SAM 2 real, si está
del os.environ[seleccion.ENV]
if seleccion.falta() is None:
    foto_real = Image.new("RGB", (400, 300), (30, 80, 160))
    from PIL import ImageDraw
    ImageDraw.Draw(foto_real).ellipse((60, 60, 220, 240), fill=(220, 170, 60))
    p4 = Proyecto(foto_real, "r")
    m = p4.seleccionar([(140 / 400, 150 / 300, True)])
    dentro = (m[60:240, 60:220] > 0).mean()
    mcaja = p4.seleccionar([], None, (50 / 400, 50 / 300, 230 / 400, 250 / 300))
    dentro_c = (mcaja[60:240, 60:220] > 0).mean()
    chequear(dentro_c > 0.7 and (mcaja > 0).sum() < 1.3 * (mcaja[60:240, 60:220] > 0).sum(), "SAM 2 real: una caja alrededor del óvalo lo elige (%.0f%% adentro)" % (dentro_c * 100))
    chequear(dentro > 0.7 and (m > 0).sum() < 1.6 * (m[60:240, 60:220] > 0).sum(), "SAM 2 real: elige el óvalo (%.0f%% adentro)" % (dentro * 100))
else:
    print("(SAM 2 real no está instalado: se saltea)")

print("\nTODO OK" if not fallas else "\nFALLARON: %d" % len(fallas))
sys.exit(1 if fallas else 0)
