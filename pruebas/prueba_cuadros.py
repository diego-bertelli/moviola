# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""motor/cuadros.py: lo que el motor le pedía a PyAV, con PyAV y sin PyAV (ffprobe), tiene que dar lo mismo.

Uso:  python -I pruebas/prueba_cuadros.py

Arma archivos de prueba con ffmpeg y le pide a un proceso con PyAV y a otro sin PyAV (MOVIOLA_SIN_PYAV=1, el camino de
Android) los datos de audio, la tabla de tiempos y los cuadros clave de cada uno. Después corre, sin PyAV, lo que usa esas
funciones: abrir un audio por la API, sondear un lote y analizar una exportación sin recodificar.
"""

import json
import os
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)

from motor import herramienta  # noqa: E402

FALLAS = []
MISMO_CODEC = {"mp3float": "mp3", "libopus": "opus", "libvorbis": "vorbis"}


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + detalle if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


def ffmpeg(*args):
    r = subprocess.run([herramienta("ffmpeg"), "-v", "error", "-y", *args], capture_output=True, text=True)
    return r.returncode == 0


HIJO = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from motor import cuadros
sal = {"pyav": cuadros.HAY_PYAV, "modulo_video": cuadros.Video.__module__, "av_cargado": "av" in sys.modules, "archivos": {}}
for ruta in sys.argv[2:]:
    d = {}
    for nombre, f in (("audio", cuadros.datos_audio), ("tabla", cuadros.tabla_de_tiempos), ("claves", cuadros.cuadros_clave)):
        try:
            d[nombre] = f(ruta)
        except cuadros.SinAudio:
            d[nombre] = "SinAudio"
        except Exception as e:
            d[nombre] = "error"
    sal["archivos"][ruta] = d
print(json.dumps(sal))
'''


def pedir(rutas, sin_pyav):
    entorno = dict(os.environ)
    entorno.pop("MOVIOLA_SIN_PYAV", None)
    if sin_pyav:
        entorno["MOVIOLA_SIN_PYAV"] = "1"
    r = subprocess.run([sys.executable, "-I", "-c", HIJO, RAIZ, *rutas], capture_output=True, text=True, env=entorno)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(r.stderr[-800:])
        return {"pyav": None, "archivos": {}}


def cerca(a, b, tol):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def main():
    t = tempfile.mkdtemp(prefix="prueba-cuadros-")
    p = lambda n: os.path.join(t, n)   # noqa: E731
    v = ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=4"]
    a = ["-f", "lavfi", "-i", "sine=f=440:d=4"]
    x264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-bf", "2", "-g", "25"]
    armados = [
        ("video.mp4", ffmpeg(*v, *a, *x264, "-c:a", "aac", "-shortest", p("video.mp4"))),
        ("variable.mp4", ffmpeg(*v, "-vf", "select='lt(n,10)+not(mod(n,3))'", "-fps_mode", "vfr", *x264, p("variable.mp4"))),
        ("video.mkv", ffmpeg(*v, *a, *x264, "-c:a", "libopus", "-shortest", p("video.mkv"))),
        ("dos_audios.mp4", ffmpeg(*v, *a, *a, "-map", "0", "-map", "1", "-map", "2", *x264, "-c:a", "aac", "-shortest", p("dos_audios.mp4"))),
        ("corrido.mp4", ffmpeg("-itsoffset", "0.52", "-i", p("video.mp4"), "-i", p("video.mp4"), "-map", "0:v", "-map", "1:a", "-c", "copy", p("corrido.mp4"))),
        ("a.mp3", ffmpeg(*a, "-c:a", "libmp3lame", p("a.mp3"))),
        ("a.wav", ffmpeg(*a, "-ac", "2", p("a.wav"))),
        ("a.flac", ffmpeg(*a, p("a.flac"))),
        ("a.m4a", ffmpeg(*a, "-c:a", "aac", p("a.m4a"))),
        ("a.ogg", ffmpeg(*a, "-c:a", "libvorbis", p("a.ogg"))),
        ("a.opus", ffmpeg(*a, "-c:a", "libopus", p("a.opus"))),
        ("mudo.mp4", ffmpeg(*v, *x264, p("mudo.mp4"))),
    ]
    with open(p("roto.mp4"), "wb") as fh:
        fh.write(b"esto no es un video" * 50)
    armados.append(("roto.mp4", True))
    for nombre, hecho in armados:
        ok(hecho, "armar " + nombre)
    rutas = [p(n) for n, hecho in armados if hecho]

    con, sin = pedir(rutas, False), pedir(rutas, True)
    print("=== los dos caminos ===", flush=True)
    ok(con["pyav"] is True and con.get("modulo_video") == "motor.video", "en una PC se usa PyAV (motor/video.py)")
    ok(sin["pyav"] is False and sin.get("modulo_video") == "motor.video_cli" and sin.get("av_cargado") is False,
       "con MOVIOLA_SIN_PYAV se usa motor/video_cli.py y PyAV ni se carga")

    for ruta in rutas:
        nombre = os.path.basename(ruta)
        print("=== %s ===" % nombre, flush=True)
        c, s = con["archivos"].get(ruta, {}), sin["archivos"].get(ruta, {})
        ac, as_ = c.get("audio"), s.get("audio")
        if isinstance(ac, dict) and isinstance(as_, dict):
            # Un mp3 no guarda su duración: cada versión de FFmpeg la calcula a su modo (la 6 cuenta el relleno del
            # codificador, unos 49 ms; la 8, que es la que trae PyAV, no). No es una diferencia entre los dos caminos.
            tol = 0.06 if nombre.endswith(".mp3") else 2e-3
            ok(abs(ac["duracion"] - as_["duracion"]) <= tol, "audio: la misma duración", "%.4f / %.4f" % (ac["duracion"], as_["duracion"]))
            ok(ac["pistas"] == as_["pistas"] and ac["canales"] == as_["canales"] and ac["frecuencia"] == as_["frecuencia"],
               "audio: las mismas pistas, canales y frecuencia", "%s / %s" % (ac, as_))
            ok(MISMO_CODEC.get(ac["codec"], ac["codec"]) == MISMO_CODEC.get(as_["codec"], as_["codec"]),
               "audio: el mismo códec", "%s / %s" % (ac["codec"], as_["codec"]))
        else:
            ok(ac == as_ and isinstance(ac, str), "audio: los dos dicen lo mismo (%s)" % ac, "%s / %s" % (ac, as_))
        for cosa, tol in (("tabla", 1e-6), ("claves", 1e-6)):
            lc, ls = c.get(cosa), s.get(cosa)
            if isinstance(lc, list) and isinstance(ls, list):
                ok(cerca(lc, ls, tol), "%s: la misma (%d valores)" % (cosa, len(lc)), "%d / %d" % (len(lc), len(ls)))
            else:
                ok(isinstance(lc, str) and isinstance(ls, str), "%s: los dos fallan" % cosa, "%s / %s" % (str(lc)[:40], str(ls)[:40]))
    ok(len(con["archivos"].get(p("video.mp4"), {}).get("claves") or []) == 4, "video.mp4: 4 cuadros clave (uno por segundo)")
    ok(len(con["archivos"].get(p("variable.mp4"), {}).get("tabla") or []) > 10, "variable.mp4: la tabla tiene los cuadros que quedaron")

    print("=== lo que usa esas funciones, sin PyAV ===", flush=True)
    uso = r'''
import json, os, sys
sys.path.insert(0, sys.argv[1]); t = sys.argv[2]
os.environ["EDITOR_SIN_GPU"] = "1"; os.environ["EDITOR_AJUSTES"] = os.path.join(t, "ajustes.json")
from motor import lotes, sin_recodificar, proxy, cuadros
sal = {"av": "av" in sys.modules}
sal["lote_audio"] = lotes._datos_audio(os.path.join(t, "a.mp3"))["codec"]
try:
    lotes._datos_audio(os.path.join(t, "mudo.mp4")); sal["lote_mudo"] = "abrió"
except lotes.ErrorLote as e:
    sal["lote_mudo"] = "ErrorLote"
p = lotes.proyecto_desde(os.path.join(t, "video.mp4"))
sal["proyecto"] = round(p.duracion(), 2)
sal["analizar"] = sin_recodificar.analizar(p)["posible"]
sal["claves"] = len(sin_recodificar.cuadros_clave(os.path.join(t, "video.mp4")))
sal["tabla_proxy"] = len(proxy._tabla_de(os.path.join(t, "video.mp4")))
import app
api = app.API(); app.crear_servidor(api)
r = api.abrir(os.path.join(t, "a.mp3")); sal["abrir_audio"] = r.get("error") or ("solo_audio" if r.get("info", r).get("solo_audio") else "ok")
r = api.abrir(os.path.join(t, "video.mp4")); sal["abrir_video"] = r.get("error") or "ok"
sal["cuadro"] = len(api.cuadro_jpeg(10, 320) or b"") > 1000
sal["av_al_final"] = "av" in sys.modules
print(json.dumps(sal)); sys.stdout.flush(); os._exit(0)
'''
    r = subprocess.run([sys.executable, "-I", "-c", uso, RAIZ, t], capture_output=True, text=True,
                       env=dict(os.environ, MOVIOLA_SIN_PYAV="1"))
    try:
        u = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        u = {}
        print(r.stderr[-1200:])
    ok(u.get("lote_audio") == "mp3" and u.get("lote_mudo") == "ErrorLote", "lotes: sondea un audio y rechaza un video mudo como audio", str(u))
    ok(u.get("proyecto") == 4.0, "lotes: arma el proyecto de un video", str(u.get("proyecto")))
    ok(u.get("analizar") is True and u.get("claves") == 4, "sin recodificar: analiza y encuentra los cuadros clave")
    ok(u.get("tabla_proxy") == 100, "copia liviana: la tabla de tiempos del original")
    ok(u.get("abrir_audio") == "solo_audio" and u.get("abrir_video") == "ok", "la API abre un audio y un video", str((u.get("abrir_audio"), u.get("abrir_video"))))
    ok(u.get("cuadro") is True, "y entrega un cuadro del video")
    ok(u.get("av") is False and u.get("av_al_final") is False, "todo eso sin cargar PyAV")

    print()
    if FALLAS:
        print("FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS)))
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
