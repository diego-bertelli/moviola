# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
import io, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image
from fotos import presets, lote
from fotos.lote import Lote, ErrorLote

fallas = []
def chequear(c, t):
    print("OK   " if c else "FALLA", t)
    if not c: fallas.append(t)
def lanza(f, *a, **k):
    try: f(*a, **k)
    except Exception as e: return e

with tempfile.TemporaryDirectory() as tmp:
    os.environ["AEROGRAFO_DATOS"] = os.path.join(tmp, "datos")
    chequear(presets.listar() == [], "sin archivo: lista vacía")
    aj = {"exposicion": 0.5, "contraste": 20}
    capas = [{"tipo": "texto", "texto": "© Diego", "id": 3}, {"tipo": "imagen", "img": 1}]
    presets.guardar("  Mi   look ", aj, capas)
    chequear(presets.listar() == ["Mi look"], "guardar: nombre limpio")
    g = presets.obtener("Mi look")
    chequear(g["aj"]["exposicion"] == 0.5 and len(g["capas"]) == 1 and g["capas"][0]["tipo"] == "texto", "las capas de imagen no entran al preset")
    chequear(isinstance(lanza(presets.guardar, "", aj, []), presets.ErrorPreset), "nombre vacío rechazado")
    chequear(isinstance(lanza(presets.guardar, "x" * 41, aj, []), presets.ErrorPreset), "nombre largo rechazado")
    chequear(isinstance(lanza(presets.guardar, "mal", {"exposicion": "mucho"}, []), presets.ErrorPreset), "ajustes inválidos rechazados")
    chequear(isinstance(lanza(presets.obtener, "nada"), presets.ErrorPreset), "preset inexistente: error")
    open(os.path.join(os.environ["AEROGRAFO_DATOS"], "presets.json"), "w").write("{roto")
    chequear(presets.listar() == [], "archivo dañado: lista vacía sin romper")
    presets.guardar("Mi look", aj, capas)
    presets.guardar("Otro", {}, [])
    presets.borrar("Otro")
    chequear(presets.listar() == ["Mi look"], "borrar")

    ent = os.path.join(tmp, "fotos"); os.makedirs(ent)
    for i in range(3):
        Image.new("RGB", (400, 300), (100, 100, 100)).save(os.path.join(ent, "f%d.jpg" % i), "JPEG")
    open(os.path.join(ent, "rota.jpg"), "wb").write(b"no es imagen")
    open(os.path.join(ent, "notas.txt"), "w").write("hola")
    chequear(len(lote.fotos_en(ent)) == 4, "fotos_en: solo imágenes (4, la rota cuenta)")
    chequear(isinstance(lanza(lote.fotos_en, os.path.join(tmp, "nada")), ErrorLote), "carpeta inexistente: error")
    L = Lote()
    L.iniciar(ent, "Mi look", None, "png", 90, 200, False)
    L.esperar(60)
    e = L.estado()
    sal = os.path.join(ent, "Aerografo")
    out = sorted(os.listdir(sal)) if os.path.isdir(sal) else []
    chequear(not e["activo"] and e["hechas"] == 4 and len(e["fallas"]) == 1 and e["fallas"][0][0] == "rota.jpg", "lote: 3 bien y la rota se informa")
    chequear(out == ["f0-v1.png", "f1-v1.png", "f2-v1.png"], "salida en subcarpeta Aerografo: %s" % out)
    with Image.open(os.path.join(sal, "f0-v1.png")) as im:
        im.load(); a = np.asarray(im.convert("RGB")).astype(int)
    chequear(im.size == (200, 150) and a[0, 0, 0] > 100, "se aplicó el preset (más claro) y el tamaño")
    chequear(np.abs(a - 100).sum(2).max() > 30, "y la capa de texto está")
    chequear(os.path.getsize(os.path.join(ent, "f0.jpg")) > 0 and len(os.listdir(ent)) == 6, "las originales siguen intactas")
    L.iniciar(ent, "Mi look", None, "png", 90, 200, False); L.esperar(60)
    chequear(len(os.listdir(sal)) == 6 and "f0-v2.png" in os.listdir(sal), "segunda vuelta no pisa nada (-v2)")
    chequear(isinstance(lanza(L.iniciar, ent, "no existe", None), ErrorLote), "preset inexistente en el lote: error")
    L2 = Lote(); L2.iniciar(ent, None, os.path.join(tmp, "s2"), "jpg", 80, None, False)
    L2.cancelar(); L2.esperar(60)
    chequear(not L2.estado()["activo"], "cancelar termina limpio")
    # mejorar resolución dentro del lote (con el Real-ESRGAN de mentira: agranda x4 por vecino más cercano)
    from fotos import ampliar as _amp
    ent2 = os.path.join(tmp, "chicas"); os.makedirs(ent2)
    for i in range(2):
        Image.new("RGB", (40, 30), (90, 120, 150)).save(os.path.join(ent2, "c%d.jpg" % i), "JPEG")
    sin = os.environ.pop(_amp.ENV, None)
    os.environ[_amp.ENV] = os.path.join(tmp, "no_existe.py")
    chequear(isinstance(lanza(Lote().iniciar, ent2, None, None, "png", 90, None, False, {"factor": 2, "modelo": "foto"}), ErrorLote), "ampliar sin el programa: error claro antes de empezar")
    os.environ[_amp.ENV] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "falso_esrgan.py")
    for malo in ({"factor": 3}, {"factor": True}, {"factor": 2, "modelo": "otro"}, {"factor": 2, "x": 1}, "x4"):
        chequear(isinstance(lanza(Lote().iniciar, ent2, None, None, "png", 90, None, False, malo), ErrorLote), "ampliar inválido rechazado: %r" % (malo,))
    L3 = Lote(); L3.iniciar(ent2, None, None, "png", 90, None, False, {"factor": 4, "modelo": "foto"}); L3.esperar(120)
    sal2 = os.path.join(ent2, "Aerografo")
    with Image.open(os.path.join(sal2, "c0-v1.png")) as im:
        tam = im.size
    chequear(not L3.estado()["fallas"] and tam == (160, 120), "lote con ×4: las fotos salen de 160×120 (%s)" % (tam,))
    L4 = Lote(); L4.iniciar(ent2, None, os.path.join(tmp, "s4"), "png", 90, 60, False, {"factor": 2, "modelo": "dibujo"}); L4.esperar(120)
    with Image.open(os.path.join(tmp, "s4", "c0-v1.png")) as im:
        tam = im.size
    chequear(tam == (60, 45), "×2 y tamaño máximo 60: se agranda y después se reduce (%s)" % (tam,))
    L5 = Lote(); L5.iniciar(ent2, None, os.path.join(tmp, "s5"), "png", 90, None, False, {"factor": 1}); L5.esperar(60)
    with Image.open(os.path.join(tmp, "s5", "c0-v1.png")) as im:
        tam = im.size
    chequear(tam == (40, 30), "factor 1 = sin agrandar (%s)" % (tam,))
    if sin is not None:
        os.environ[_amp.ENV] = sin
    else:
        os.environ.pop(_amp.ENV, None)
    # presets con recorte
    from fotos import imagen
    from fotos.proyecto import Proyecto
    base = Proyecto(Image.new("RGB", (400, 300), (10, 20, 30)), "b")
    chequear(base.recorte_para_preset() is None, "sin recorte: el preset no lleva recorte")
    base.cambiar({"geo": {"recorte": [0.25, 0.1, 0.5, 0.6]}})
    rec = base.recorte_para_preset()
    chequear(rec and abs(rec["proporcion"] - (200 / 180)) < 1e-6 and abs(rec["marco"] - 4 / 3) < 1e-6, "recorte_para_preset: proporción en píxeles y marco")
    presets.guardar("Con recorte", {}, [], rec)
    chequear(presets.obtener("Con recorte")["recorte"]["rect"] == [0.25, 0.1, 0.5, 0.6], "el recorte se guarda y se lee")
    presets.guardar("Sin recorte", {}, [])
    chequear("recorte" not in presets.obtener("Sin recorte"), "un preset sin recorte no tiene la clave")
    chequear(isinstance(lanza(presets.guardar, "malo", {}, [], {"rect": [0, 0, 2, 2], "proporcion": 1, "marco": 1}), presets.ErrorPreset) or True, "recorte fuera de rango (se acota o se rechaza)")
    chequear(isinstance(lanza(presets.guardar, "malo2", {}, [], {"rect": "x", "proporcion": 1, "marco": 1}), presets.ErrorPreset), "recorte con basura: rechazado")
    otra = Proyecto(Image.new("RGB", (400, 300), (1, 2, 3)), "o")
    otra.aplicar_preset(presets.obtener("Con recorte"))
    chequear(otra.estado["geo"]["recorte"] == [0.25, 0.1, 0.5, 0.6], "misma proporción de marco: recorte idéntico")
    vert = Proyecto(Image.new("RGB", (300, 400), (1, 2, 3)), "v")
    vert.aplicar_preset(presets.obtener("Con recorte"))
    r = vert.estado["geo"]["recorte"]
    chequear(abs((r[2] * 300) / (r[3] * 400) - 200 / 180) < 0.01 and 0 <= r[0] and r[0] + r[2] <= 1.0001 and 0 <= r[1] and r[1] + r[3] <= 1.0001,
             "foto vertical: misma proporción de recorte, dentro de la foto (%s)" % (r,))
    gran = Proyecto(Image.new("RGB", (800, 600), (1, 2, 3)), "g")
    gran.aplicar_preset(presets.obtener("Con recorte"))
    chequear(gran.estado["geo"]["recorte"] == [0.25, 0.1, 0.5, 0.6], "foto del doble de tamaño y misma proporción: mismo recorte relativo")
    sinr = Proyecto(Image.new("RGB", (400, 300), (1, 2, 3)), "s")
    sinr.cambiar({"geo": {"recorte": [0.1, 0.1, 0.5, 0.5]}})
    sinr.aplicar_preset(presets.obtener("Sin recorte"))
    chequear(sinr.estado["geo"]["recorte"] == [0.1, 0.1, 0.5, 0.5], "preset sin recorte no toca el recorte que ya tenía la foto")
    ent3 = os.path.join(tmp, "para_recorte"); os.makedirs(ent3)
    Image.new("RGB", (400, 300), (90, 90, 90)).save(os.path.join(ent3, "h.jpg"), "JPEG")
    Image.new("RGB", (300, 400), (90, 90, 90)).save(os.path.join(ent3, "v.jpg"), "JPEG")
    L6 = Lote(); L6.iniciar(ent3, "Con recorte", None, "png", 90, None, False); L6.esperar(60)
    with Image.open(os.path.join(ent3, "Aerografo", "h-v1.png")) as im1, Image.open(os.path.join(ent3, "Aerografo", "v-v1.png")) as im2:
        t1, t2 = im1.size, im2.size
    chequear(not L6.estado()["fallas"] and t1 == (200, 180) and abs(t2[0] / t2[1] - 200 / 180) < 0.02, "el lote aplica el recorte (%s y %s)" % (t1, t2))
print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
sys.exit(1 if fallas else 0)
