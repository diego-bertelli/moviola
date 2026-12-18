# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
import io, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image
from fotos import formatos
from fotos.proyecto import ErrorProyecto, Proyecto

fallas = []
def chequear(c, t):
    print("OK   " if c else "FALLA", t)
    if not c: fallas.append(t)

chequear(formatos.HAY_HEIF and formatos.HAY_RAW, "pillow-heif y rawpy están instalados")
import pillow_heif
img = Image.new("RGB", (320, 240), (200, 30, 30))
ex = Image.Exif(); ex[274] = 6; ex[271] = "Camara"        # giro de 90° y fabricante
b = io.BytesIO(); img.save(b, "HEIF", exif=ex.tobytes()); datos = b.getvalue()
p = Proyecto.desde_bytes(datos, "IMG_0001.HEIC")
chequear((p.original.width, p.original.height) == (240, 320), "HEIC: abre y aplica el giro del EXIF")
px = p.original.convert("RGB").getpixel((120, 160))
chequear(px[0] > 180 and px[1] < 60, "HEIC: los colores salen bien")
with tempfile.TemporaryDirectory() as t:
    with Image.open(p.exportar(t, "jpg")) as im:
        chequear(im.size == (240, 320), "HEIC: se exporta como JPG")
for nombre in ("foto.nef", "foto.DNG", "x.cr2"):
    try:
        Proyecto.desde_bytes(b"esto no es un raw", nombre); chequear(False, "RAW roto rechazado")
    except ErrorProyecto as e:
        chequear("RAW" in str(e), "RAW roto: error claro (%s)" % nombre)
chequear(formatos.es_raw("a.ARW") and not formatos.es_raw("a.jpg"), "es_raw por extensión")

# ---- el decodificador del teléfono (Android): acá, uno de mentira en el lugar de Fotos.aPng ----
chequear(formatos.es_heif(datos) and not formatos.es_heif(b"\xff\xd8\xff\xe0" + b"0" * 40) and not formatos.es_heif(b"corto"),
         "es_heif mira lo que hay adentro, no el nombre")
pedidos = []
def telefono(foto, png, anda=True, alfa=False):
    with open(foto, "rb") as f:
        pedidos.append((os.path.dirname(foto), f.read()))
    if not anda:
        return False
    Image.new("RGBA" if alfa else "RGB", (64, 48), (10, 200, 30, 255) if alfa else (10, 200, 30)).save(png, "PNG")
    return True
def falla_con(datos_, nombre):
    try:
        Proyecto.desde_bytes(datos_, nombre)
        return None
    except ErrorProyecto as e:
        return str(e)

formatos.decodificador = telefono
p = Proyecto.desde_bytes(datos, "IMG_0001.HEIC")
chequear(not pedidos and (p.original.width, p.original.height) == (240, 320), "con pillow-heif instalado, al teléfono no se le pide nada")
heif, raw = formatos.HAY_HEIF, formatos.HAY_RAW
registrado = Image.OPEN.pop("HEIF", None)              # como en el teléfono: sin pillow-heif ni rawpy
formatos.HAY_HEIF = formatos.HAY_RAW = False
try:
    p = Proyecto.desde_bytes(datos, "IMG_0001.HEIC")
    chequear(len(pedidos) == 1 and pedidos[0][1] == datos, "sin pillow-heif, la foto HEIC se le pasa entera al teléfono")
    chequear(p.original.size == (64, 48) and p.original.mode == "RGB" and p.original.getpixel((5, 5))[1] > 180, "y se abre lo que el teléfono decodificó")
    chequear(not os.path.exists(pedidos[0][0]), "no deja la copia temporal")
    p = Proyecto.desde_bytes(b"un raw cualquiera", "foto.DNG")
    chequear(len(pedidos) == 2 and p.original.size == (64, 48) and p.original.mode == "RGB", "sin rawpy, el RAW también lo abre el teléfono")
    formatos.decodificador = lambda a, b: telefono(a, b, alfa=True)
    chequear(Proyecto.desde_bytes(datos, "x.heic").original.mode == "RGB", "un PNG con transparencia que no usa se abre como RGB")
    n = p.agregar_imagen(datos)
    chequear(n in p.imagenes and p.imagenes[n].size == (64, 48), "una foto HEIC también sirve para una capa")
    formatos.decodificador = lambda a, b: telefono(a, b, anda=False)
    chequear(falla_con(datos, "x.heic") == "El teléfono no pudo abrir esa foto HEIC.", "si el teléfono no puede con la HEIC, lo dice")
    chequear(falla_con(b"nada", "x.dng") == "El teléfono no pudo abrir esa foto RAW.", "si el teléfono no puede con el RAW, lo dice")
    formatos.decodificador = lambda a, b: True                      # dice que sí y no escribe nada
    chequear(falla_con(datos, "x.heic") == "El teléfono no pudo abrir esa foto HEIC.", "un decodificador que no escribe el PNG no rompe nada")
    def explota(a, b):
        raise RuntimeError("se cayó")
    formatos.decodificador = explota
    chequear(falla_con(datos, "x.heic") == "El teléfono no pudo abrir esa foto HEIC.", "ni uno que tira una excepción")
    formatos.decodificador = lambda a, b: bool(open(b, "wb").write(b"esto no es un PNG"))
    chequear(falla_con(datos, "x.heic") == "El teléfono no pudo abrir esa foto HEIC.", "ni uno que escribe cualquier cosa")
    antes = len(pedidos)
    formatos.decodificador = telefono
    chequear("No pude abrir" in (falla_con(b"esto no es una foto", "x.jpg") or "") and len(pedidos) == antes, "lo que no es HEIC no se le pasa al teléfono")
    formatos.decodificador = None                                   # en una PC sin los módulos: los mensajes de siempre
    chequear("pillow-heif" in (falla_con(datos, "x.heic") or ""), "sin teléfono y sin pillow-heif: dice qué falta instalar")
    chequear("rawpy" in (falla_con(b"nada", "x.dng") or ""), "sin teléfono y sin rawpy: dice qué falta instalar")
finally:
    formatos.HAY_HEIF, formatos.HAY_RAW, formatos.decodificador = heif, raw, None
    if registrado is not None:
        Image.OPEN["HEIF"] = registrado
chequear(len([f for f in os.listdir(tempfile.gettempdir()) if f.startswith("aerografo-")]) == 0, "no quedan carpetas temporales")
print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
