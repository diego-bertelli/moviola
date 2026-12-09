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
            d[nombre] = "error " + type(e).__name__
    try:
        cuadros.Video(ruta).cerrar(); d["video"] = "abre"
    except Exception as e:
        d["video"] = "error " + type(e).__name__
    sal["archivos"][ruta] = d
print(json.dumps(sal))
'''


HIJO_RGB = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from motor import cuadros
sal = {"pyav": cuadros.HAY_PYAV, "archivos": {}}
for ruta in sys.argv[2:]:
    try:
        with cuadros.Video(ruta) as v:
            cero, tabla = v.info()["inicio"], v.tabla_tiempos()
        # una meta por cuadro real en un tramo del medio, otra grilla más rala (5 por segundo) y dos pasadas del final
        metas = tabla[30:42] + [1.0 + k / 5.0 for k in range(6)] + [tabla[-1] + 0.2, tabla[-1] + 0.9]
        metas = sorted(metas[:12]) , sorted(metas[12:18]), metas[18:]
        d = {"cero": cero, "tandas": []}
        for tanda in metas:
            lista = []
            for i, a in cuadros.cuadros_rgb(ruta, 0, 160, 90, tanda, cero, None):
                chico = a.reshape(9, 10, 16, 10, 3).mean(axis=(1, 3))          # 16 x 9 promedios
                lista.append([i, list(a.shape), [int(x) for x in chico.reshape(-1)]])
            d["tandas"].append(lista)
        sal["archivos"][ruta] = d
    except Exception as e:
        sal["archivos"][ruta] = {"error": repr(e)}
try:
    list(cuadros.cuadros_rgb(sys.argv[2] + ".no-existe", 0, 160, 90, [0.0], 0.0, None)); sal["no_existe"] = "abrió"
except cuadros.NoAbre:
    sal["no_existe"] = "NoAbre"
except Exception as e:
    sal["no_existe"] = repr(e)
import threading
corte = threading.Event(); n = 0
for i, a in cuadros.cuadros_rgb(sys.argv[2], 0, 160, 90, [k / 25.0 for k in range(60)], 0.0, corte):
    n += 1
    if n == 5:
        corte.set()
sal["cancelado_en"] = n
print(json.dumps(sal))
'''


def pedir(rutas, sin_pyav, hijo=None):
    entorno = dict(os.environ)
    entorno.pop("MOVIOLA_SIN_PYAV", None)
    if sin_pyav:
        entorno["MOVIOLA_SIN_PYAV"] = "1"
    r = subprocess.run([sys.executable, "-I", "-c", hijo or HIJO, RAIZ, *rutas], capture_output=True, text=True, env=entorno)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(r.stderr[-800:])
        return {"pyav": None, "archivos": {}}


def distancia(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))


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
            # Un mp3 no guarda su duración: cada versión de FFmpeg la calcula a su modo (el ffprobe 6.1 cuenta el relleno
            # del codificador, unos 49 ms; el FFmpeg más nuevo que trae PyAV, no). Es una diferencia entre versiones de
            # FFmpeg, no entre los dos caminos: con el mismo FFmpeg de los dos lados tiene que dar igual.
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
        ok(c.get("video") == s.get("video"), "abrirlo como video: lo mismo con los dos (%s)" % c.get("video"), "%s / %s" % (c.get("video"), s.get("video")))
    roto = sin["archivos"].get(p("roto.mp4"), {})
    ok(roto.get("video") == "error InvalidDataError" and roto.get("audio") == "error InvalidDataError",
       "un archivo que no es un video: el mismo error que da PyAV (el aviso en pantalla es el mismo)", str(roto))
    ok(len(con["archivos"].get(p("video.mp4"), {}).get("claves") or []) == 4, "video.mp4: 4 cuadros clave (uno por segundo)")
    ok(len(con["archivos"].get(p("variable.mp4"), {}).get("tabla") or []) > 10, "variable.mp4: la tabla tiene los cuadros que quedaron")

    print("=== cuadros sin comprimir (los que usa «seguir un objeto») ===", flush=True)
    # cada cuadro cambia de color (el tono gira 14 grados por cuadro): si un camino entrega el cuadro de al lado, se nota
    color = ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=4,hue=h=n*14"]
    crudos = [
        ("c_fijo.mp4", ffmpeg(*color, *x264, p("c_fijo.mp4"))),
        ("c_variable.mp4", ffmpeg(*color, "-vf", "select='lt(n,45)+not(mod(n,3))'", "-fps_mode", "vfr", *x264, p("c_variable.mp4"))),
        ("c_fijo.mkv", ffmpeg(*color, *x264, p("c_fijo.mkv"))),
        ("c_girado.mp4", ffmpeg("-display_rotation", "90", "-i", p("c_fijo.mp4"), "-c", "copy", p("c_girado.mp4"))),
        ("c_corrido.mp4", ffmpeg("-itsoffset", "0.52", "-i", p("c_fijo.mp4"), "-i", p("a.m4a"), "-map", "0:v", "-map", "1:a", "-c", "copy", p("c_corrido.mp4"))),
        ("c_sin_indice.mpg", ffmpeg(*color, "-c:v", "mpeg2video", "-q:v", "3", "-bf", "2", p("c_sin_indice.mpg"))),
    ]
    for nombre, hecho in crudos:
        ok(hecho, "armar " + nombre)
    rutas_c = [p(n) for n, hecho in crudos if hecho]
    con, sin = pedir(rutas_c, False, HIJO_RGB), pedir(rutas_c, True, HIJO_RGB)
    ok(con["pyav"] is True and sin["pyav"] is False, "un proceso leyó con PyAV y el otro con ffmpeg")
    for ruta in rutas_c:
        nombre = os.path.basename(ruta)
        c, s = con["archivos"].get(ruta, {}), sin["archivos"].get(ruta, {})
        if "tandas" not in c or "tandas" not in s:
            ok(False, nombre + ": se pudo leer por los dos caminos", "%s / %s" % (c.get("error"), s.get("error")))
            continue
        ok(abs(c["cero"] - s["cero"]) < 1e-6, nombre + ": el mismo cero", "%.4f" % c["cero"])
        t1c, t1s = c["tandas"][0], s["tandas"][0]
        ok(len(t1c) == len(t1s) == 12 and [x[0] for x in t1c] == [x[0] for x in t1s] and all(x[1] == [90, 160, 3] for x in t1c + t1s),
           nombre + ": 12 metas, 12 cuadros de 160 x 90 por cada camino", "%d / %d" % (len(t1c), len(t1s)))
        if len(t1c) == len(t1s) == 12:
            mismos = [distancia(a[2], b[2]) for a, b in zip(t1c, t1s)]
            vecinos = [min(distancia(t1c[k][2], t1s[k - 1][2]), distancia(t1c[k][2], t1s[k + 1][2])) for k in range(1, 11)]
            ok(max(mismos) <= 6.0 and max(mismos) * 3 < min(vecinos), nombre + ": cuadro por cuadro es el mismo (y no el de al lado)",
               "mismo %.1f, vecino %.1f" % (max(mismos), min(vecinos)))
        t2c, t2s = c["tandas"][1], s["tandas"][1]
        ok(len(t2c) == len(t2s) == 6 and max([distancia(a[2], b[2]) for a, b in zip(t2c, t2s)] or [99]) <= 6.0,
           nombre + ": con metas que no caen en un cuadro eligen el mismo", "%d / %d" % (len(t2c), len(t2s)))
        t3c, t3s = c["tandas"][2], s["tandas"][2]
        ok(len(t3c) == len(t3s) == 1 and distancia(t3c[0][2], t3s[0][2]) <= 6.0,
           nombre + ": pasado el final, el último cuadro una sola vez", "%d / %d" % (len(t3c), len(t3s)))
    ok(con.get("no_existe") == "NoAbre" and sin.get("no_existe") == "NoAbre", "un archivo que no existe: NoAbre en los dos", "%s / %s" % (con.get("no_existe"), sin.get("no_existe")))
    ok(con.get("cancelado_en") == 5 and sin.get("cancelado_en") == 5, "al cancelar dejan de entregar", "%s / %s" % (con.get("cancelado_en"), sin.get("cancelado_en")))
    with open(os.path.join(RAIZ, "motor", "cuadros.py"), encoding="utf-8") as fh:
        fuente = fh.read()
    ok(fuente.count('herramienta("ffprobe"), "-v", "error", *SOLO_ARCHIVOS') == 1 and fuente.count('herramienta("ffmpeg")') == 1
       and '"-v", "error", *SOLO_ARCHIVOS, "-noautorotate"' in fuente and fuente.count("_av.open(") == fuente.count("_av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS"),
       "motor/cuadros.py abre solo archivos (ffprobe, ffmpeg y PyAV)")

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
from motor import objetos, gpu
fuente = {"ruta": os.path.join(t, "c_girado.mp4"), "indice": 0, "ancho": 180, "alto": 320, "cero": 0.0, "giro": -90}
tramo = objetos._leer_tramo(fuente, 1.0, 2.0, 5, None)
sal["objetos"] = [len(tramo), list(tramo[0][1].shape), [round(x[0], 3) for x in tramo]]
derecho = objetos._leer_tramo(dict(fuente, ruta=os.path.join(t, "c_fijo.mp4"), ancho=320, alto=180, giro=0), 1.0, 1.0, 5, None)[0][1]
import numpy as np
sal["giro"] = float(np.abs(np.rot90(derecho, 3).astype(int) - tramo[0][1].astype(int)).mean())
try:
    objetos.leer_cuadro(dict(fuente, ruta=fuente["ruta"] + ".no"), 1.0); sal["objetos_error"] = "abrió"
except objetos.ErrorObjetos as e:
    sal["objetos_error"] = str(e)[:40]
import tempfile
sal["gpu_decod"] = list(gpu._sondear_decodificacion(tempfile.gettempdir()))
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
    ok((u.get("objetos") or [0])[0] == 6 and u["objetos"][1] == [320, 180, 3] and u["objetos"][2] == [1.0, 1.2, 1.4, 1.6, 1.8, 2.0],
       "seguir objetos: lee 6 cuadros de un video de celular (parado), ya girados", str(u.get("objetos")))
    ok(u.get("giro") is not None and u["giro"] < 1.0, "y ffmpeg no lo gira por su cuenta: lo gira Moviola, una sola vez (igual que el mismo video sin la marca de giro)", str(u.get("giro")))
    ok(str(u.get("objetos_error")).startswith("No pude abrir el video"), "seguir objetos: un archivo que no abre da su error de siempre", str(u.get("objetos_error")))
    ok(u.get("gpu_decod") == [{}, ""], "la prueba de aceleradores de PyAV no se hace (ni se queja) si no hay PyAV", str(u.get("gpu_decod")))
    ok(u.get("av") is False and u.get("av_al_final") is False, "todo eso sin cargar PyAV")

    print()
    if FALLAS:
        print("FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS)))
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
