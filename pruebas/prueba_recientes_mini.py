# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las miniaturas de «Abiertos hace poco» (API reciente_miniatura), sin ventana.

Comprueba que se arma la miniatura de un video de la lista, la de un proyecto (el cuadro donde empieza su primer clip), la de un
audio (su tapa, o el dibujo de su onda), que un archivo que no está en la lista no se mira, y que un archivo borrado (o un proyecto
cuyo video ya no está) se marca como «falta».

Uso:  python -I pruebas/prueba_recientes_mini.py
"""

import json
import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

TMP = tempfile.mkdtemp(prefix="prueba-recientes-")
for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
    os.environ[k] = TMP
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import prueba_exportar as ex  # noqa: E402
from motor import gpu as gpu_mod  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def main():
    import app
    api = app.API()
    ok("reciente_miniatura" in api.metodos(), "la página puede pedirla (está en la tabla de métodos que abre la app)")
    video = os.path.join(TMP, "uno.mp4")
    ex.ffmpeg("-f", "lavfi", "-i", "testsrc=s=320x180:r=10:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", video)
    otro = os.path.join(TMP, "otro.mp4")
    ex.ffmpeg("-f", "lavfi", "-i", "testsrc=s=320x180:r=10:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", otro)
    sigue = os.path.join(TMP, "borrado.mp4")
    with open(sigue, "wb") as f:
        f.write(b"x")
    # un proyecto de verdad: el video con un clip que empieza en el segundo 1,5 (rojo) y otro cuadro distinto antes (verde)
    largo = os.path.join(TMP, "largo.mp4")
    ex.ffmpeg("-f", "lavfi", "-i", "color=c=green:s=320x180:r=10:d=1.5", "-f", "lavfi", "-i", "color=c=red:s=320x180:r=10:d=2",
              "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0", "-c:v", "libx264", "-g", "5", "-pix_fmt", "yuv420p", largo)
    api0 = app.API()
    api0.cache = os.path.join(TMP, "cache0")
    app.crear_servidor(api0)               # abrir un video lo publica en el servidor local
    ok(not api0.abrir(largo).get("error"), "se abre un video para armar un proyecto")
    proyecto = os.path.join(TMP, "algo.moviola")
    ok(not api0._guardar_en(proyecto).get("error"), "se guarda el proyecto")
    datos = json.load(open(proyecto, encoding="utf-8"))
    datos["pistas"][0]["clips"][0]["desde"] = 1.7
    datos["pistas"][0]["clips"][0]["hasta"] = 2.0
    json.dump(datos, open(proyecto, "w", encoding="utf-8"))
    huerfano = os.path.join(TMP, "huerfano.moviola")
    huerf = json.loads(json.dumps(datos))
    for f in huerf["fuentes"].values():
        f["ruta"] = os.path.join(TMP, "no-esta", "nada.mp4")
        f.pop("ruta_relativa", None)
    json.dump(huerf, open(huerfano, "w", encoding="utf-8"))
    roto = os.path.join(TMP, "roto.moviola")
    with open(roto, "w", encoding="utf-8") as f:
        f.write("{}")
    # audios: uno con tapa (MP3 con un cuadro adjunto) y uno sin
    tapa = os.path.join(TMP, "tapa.png")
    ex.ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=200x200:d=1", "-frames:v", "1", tapa)
    con_tapa = os.path.join(TMP, "con-tapa.mp3")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=2", "-i", tapa, "-map", "0:a", "-map", "1:v", "-c:a", "libmp3lame", "-c:v", "mjpeg",
              "-id3v2_version", "3", "-disposition:v", "attached_pic", con_tapa)
    sin_tapa = os.path.join(TMP, "sin-tapa.wav")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=2", sin_tapa)
    ajustes = gpu_mod.leer_ajustes(api.ajustes_ruta)
    todos = (video, proyecto, sigue, huerfano, roto, con_tapa, sin_tapa)
    ajustes["recientes"] = [{"ruta": r, "fecha": "2026-12-17"} for r in todos]
    gpu_mod.guardar_ajustes(api.ajustes_ruta, ajustes)
    os.remove(sigue)

    def color(r):
        """El color medio (R, G, B) de la imagen de una respuesta de reciente_miniatura."""
        import base64
        import io
        from PIL import Image
        with Image.open(io.BytesIO(base64.b64decode(r["imagen"].split(",", 1)[1]))) as im:
            return im.convert("RGB").resize((1, 1)).getpixel((0, 0))

    r = api.reciente_miniatura(video)
    ok(str(r.get("imagen", "")).startswith("data:image/jpeg;base64,") and len(r["imagen"]) > 500, "un video de la lista tiene miniatura")
    ok(api.reciente_miniatura(otro) == {"sin": True}, "un video que no está en la lista no se mira")
    r = api.reciente_miniatura(proyecto)
    c = color(r) if r.get("imagen") else (0, 0, 0)
    ok(bool(r.get("imagen")) and c[0] > 150 and c[1] < 90, "un proyecto muestra el cuadro donde empieza su primer clip (rojo, no el verde del principio)", str(c))
    ok(api.reciente_miniatura(proyecto) == r, "y la segunda vez da lo mismo (sale del caché)")
    ok(api.reciente_miniatura(huerfano) == {"sin": True, "falta": True}, "un proyecto cuyo video ya no está se marca como «falta»")
    ok(api.reciente_miniatura(roto).get("sin") is True and not api.reciente_miniatura(roto).get("falta"), "un .moviola que no es un proyecto: sin miniatura, sin romper")
    r = api.reciente_miniatura(con_tapa)
    c = color(r) if r.get("imagen") else (0, 0, 0)
    ok(bool(r.get("imagen")) and c[2] > 150 and c[0] < 90, "un audio con tapa muestra su tapa (azul)", str(c))
    r = api.reciente_miniatura(sin_tapa)
    c = color(r) if r.get("imagen") else (0, 0, 0)
    coral = 0
    if r.get("imagen"):
        import base64
        import io
        from PIL import Image
        with Image.open(io.BytesIO(base64.b64decode(r["imagen"].split(",", 1)[1]))) as im:
            b = im.convert("RGB").tobytes()
            coral = sum(1 for i in range(0, len(b), 3) if b[i] > 200 and b[i + 1] < 150)
    ok(coral > 200, "un audio sin tapa muestra el dibujo de su onda (barras coral sobre violeta oscuro)", "%d píxeles coral" % coral)
    ok(api.reciente_miniatura(sigue) == {"sin": True, "falta": True}, "un archivo que ya no existe se marca como «falta»")
    ok(api.reciente_miniatura(None) == {"sin": True}, "sin ruta no falla")
    ok(api.reciente_miniatura(os.path.join(TMP, "..", "uno.mp4")) == {"sin": True}, "una ruta con «..» que no coincide no sirve")
    tipos = {x["nombre"]: x["tipo"] for x in api.recientes()["recientes"]}
    ok(tipos.get("con-tapa.mp3") == "audio" and tipos.get("sin-tapa.wav") == "audio" and tipos.get("uno.mp4") == "video"
       and tipos.get("algo.moviola") == "proyecto", "la lista distingue proyecto, video y audio", str(tipos))
    ok("borrado.mp4" not in tipos, "un archivo borrado no aparece en la lista")


try:
    main()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print()
print("TODO BIEN" if not fallos else "FALLARON: " + ", ".join(fallos))
sys.exit(1 if fallos else 0)
