import io, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image
from motor import formatos
from motor.proyecto import ErrorProyecto, Proyecto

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
print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
