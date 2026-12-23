# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El efecto «Animación encima» (una animación Lottie sobre el video), sin ventana.

Uso:  python -I pruebas/prueba_animacion.py

A la animación la dibuja la página (lottie-web); acá la página se reemplaza por Pillow, que dibuja lo mismo que tendría que
dibujar ella (pruebas/animacion_de_prueba.py: un cuadrado rojo que cruza de izquierda a derecha, así en cada cuadro del video
exportado se sabe dónde tiene que estar). Se prueba todo lo demás:
  1. qué se dibuja para cada tamaño (medidas) y la lectura de la animación;
  2. recibir los cuadros: lo que se guarda, y todo lo que se rechaza (no es un PNG, otro tamaño, un pedido que no existe…);
  3. buscar una serie guardada, copiarla y limpiar las viejas;
  4. el efecto en el proyecto: se revisa al elegirlo, y un proyecto que lo usa es del formato 3;
  5. el exportador con FFmpeg de verdad: repetir, una sola vez, «desde/hasta», otra cantidad de cuadros por segundo, salteando
     cuadros, con claves de tamaño y opacidad, a otra velocidad, la vista previa corta y lo que pasa si la serie no está;
  6. la API: exportar, la vista previa y los presets piden primero los cuadros que faltan.
La página de verdad, con lottie-web, la prueba prueba_animacion_app.py; que lottie-web sea la versión autorizada, prueba_lottie.py.
"""

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ["EDITOR_SIN_GPU"] = "1"
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-animacion-"), "ajustes.json")

import numpy as np  # noqa: E402

import animacion_de_prueba as ap  # noqa: E402
from motor import animaciones as an  # noqa: E402
from motor import efectos, exportar, lottie, previa, proyecto  # noqa: E402
from motor.cuadros import Video  # noqa: E402
from motor.proyecto import ErrorEdicion, Proyecto  # noqa: E402

TMP = tempfile.mkdtemp(prefix="prueba-animacion-")
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def fuente_gris(ruta, dur=4, fps=30, w=640, h=360):
    """Un video todo gris: lo único rojo que aparezca en lo exportado es el cuadrado de la animación."""
    ffmpeg("-f", "lavfi", "-i", "color=c=0x404040:s=%dx%d:r=%d:d=%d" % (w, h, fps, dur),
           "-f", "lavfi", "-i", "sine=f=440:d=%d" % dur, "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", ruta)
    return ruta


def armar(ruta):
    with Video(ruta) as v:
        info, tiempos = v.info(), v.tabla_tiempos()
    p = Proyecto()
    fid = p.agregar_fuente(ruta, "video", info["duracion"], tiempos, info["pistas_audio"], inicio=info["inicio"])
    p.nuevo_desde_fuente(fid)
    return p


def clip_de(p):
    return next(t for t in p.pistas if t["tipo"] == "video")["clips"][0]


def rojos(ruta, w=640, h=360):
    """Por cada cuadro del video: None si no hay rojo, o (centro x, ancho, alto, cuánto rojo) de la mancha roja."""
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    cuadros = np.frombuffer(crudo, np.uint8).reshape(-1, h, w, 3).astype(np.int16)
    out = []
    for c in cuadros:
        m = (c[:, :, 0] - np.maximum(c[:, :, 1], c[:, :, 2])) > 40
        if m.sum() < 30:
            out.append(None)
            continue
        ys, xs = np.nonzero(m)
        out.append((float(xs.mean()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1), float(c[:, :, 0][m].mean())))
    return out


def b64(crudo):
    return base64.b64encode(crudo).decode("ascii")


def guardar_serie(info, plan, cuadros=ap.CUADROS):
    """Hace de página: dibuja cada cuadro de la serie con Pillow y lo manda. Devuelve cuántos faltaban tras cada uno."""
    an.pedir(info, plan)
    faltan = []
    for k in range(plan["cuadros"]):
        faltan.append(an.guardar_cuadro(info["huella"], plan["ancho"], k, b64(ap.cuadro(k * plan["paso"], plan["ancho"], plan["alto"], cuadros))))
    return faltan


def borrar(carpeta):
    """Borra una carpeta de la prueba. En Windows el antivirus puede tener abierto un momento un archivo recién escrito."""
    for _ in range(50):
        shutil.rmtree(carpeta, ignore_errors=True)
        if not os.path.lexists(carpeta):
            return
        time.sleep(0.1)
    raise AssertionError("no pude borrar " + carpeta)


def falla(funcion, *args):
    """El ErrorLottie que levanta la llamada (o None si no levanta)."""
    try:
        funcion(*args)
    except lottie.ErrorLottie as e:
        return e
    return None


def poner(p, ruta, **params):
    """Pone la animación en el primer clip de video. Devuelve el id del efecto."""
    return p.agregar_efecto(clip_de(p)["id"], "animacion", dict({"archivo": ruta}, **params))


def exportar_a(p, nombre, **kw):
    carpeta = os.path.join(TMP, "salida-" + nombre)
    shutil.rmtree(carpeta, ignore_errors=True)
    return exportar.exportar(p, carpeta, nombre, **kw)["archivo"]


def centro_esperado(k, ancho_en_video, x0, cuadros=ap.CUADROS, ancho_serie=None):
    """La columna del video donde cae el centro del cuadrado del cuadro k: la animación se ve a `ancho_en_video` píxeles desde
    la columna x0, hecha con una serie de `ancho_serie` (si no es del mismo ancho, FFmpeg la agranda o la achica)."""
    ancho_serie = ancho_serie or ancho_en_video
    izq, der = ap.bordes(k, ancho_serie, cuadros)
    return x0 + ((izq + der) / 2.0 + 0.5) * ancho_en_video / float(ancho_serie) - 0.5


def cuadro_que_toca(n, fps_video, fps_anim, cuadros, desde=0.0, repetir=True, paso=1):
    """El cuadro de la animación que tiene que verse en el cuadro n del video (la cuenta del exportador y de la página)."""
    t = n / float(fps_video) - desde
    serie = -(-cuadros // paso)
    j = int((max(0.0, t) + 0.001) * fps_anim / paso)
    j = j % serie if repetir else min(j, serie - 1)
    return j * paso


def comparar(vistos, esperado, tolerancia=1.2):
    """Cuántos cuadros del video NO muestran el cuadrado donde tenía que estar: [(n, visto, esperado)]."""
    mal = []
    for n, (v, e) in enumerate(zip(vistos, esperado)):
        if (v is None) != (e is None) or (v is not None and abs(v[0] - e) > tolerancia):
            mal.append((n, None if v is None else round(v[0], 1), None if e is None else round(e, 1)))
    return mal


def main():
    an.CARPETA = os.path.join(TMP, "cache", "lottie")
    gris = fuente_gris(os.path.join(TMP, "gris.mp4"))
    caja = ap.caja(os.path.join(TMP, "caja.json"))

    print("=== 1. la animación y qué hay que dibujar ===")
    info = an.leer(caja)
    ok(info["ancho"] == 200 and info["alto"] == 100 and info["fps"] == 30.0 and an.cuadros_de(info) == 30 and info["nombre"] == "caja",
       "la animación de prueba se lee: 200x100, 30 cuadros a 30 por segundo")
    ok(len(info["huella"]) == 32 and an.leer(caja) is info, "tiene su huella, y pedirla de nuevo no la vuelve a revisar")
    otra = ap.caja(os.path.join(TMP, "otra.json"), cuadros=12, fps=12, nombre="otra")
    ok(an.leer(otra)["huella"] != info["huella"], "otra animación tiene otra huella")
    copia_igual = os.path.join(TMP, "copia.json")
    shutil.copyfile(caja, copia_igual)
    ok(an.leer(copia_igual)["huella"] == info["huella"], "el mismo contenido en otro archivo tiene la misma huella (no se dibuja dos veces)")
    cambiante = ap.caja(os.path.join(TMP, "cambia.json"))
    h1 = an.leer(cambiante)["huella"]
    time.sleep(0.05)
    ap.caja(cambiante, cuadros=20)
    os.utime(cambiante, (time.time() + 5, time.time() + 5))
    ok(an.leer(cambiante)["huella"] != h1 and an.cuadros_de(an.leer(cambiante)) == 20, "si el archivo cambia, se vuelve a revisar")
    e = falla(an.leer, os.path.join(TMP, "no-esta.json"))
    ok(e is not None and "No encuentro la animación" in str(e), "un archivo que no está: lo dice", str(e))
    rota = os.path.join(TMP, "rota.json")
    with open(rota, "w") as f:
        f.write('{"v": "5", "layers": 3}')
    ok(falla(an.leer, rota) is not None, "un archivo que no es una animación no pasa")
    tocados = []
    real_stat = os.stat
    os.stat = lambda ruta, *a, **k: (tocados.append(str(ruta)), real_stat(ruta, *a, **k))[1]
    try:
        errores = [falla(an.leer, r) for r in ("\\\\servidor\\recurso\\caja.json", "//servidor/recurso/caja.json")]
    finally:
        os.stat = real_stat
    ok(all(e is not None and "carpeta de red" in str(e) for e in errores) and not [t for t in tocados if "servidor" in t],
       "una ruta de red se rechaza ANTES de preguntar si el archivo existe (Windows ya se presentaría ante ese servidor)", str(tocados[:2]))

    sin_op = ap.caja(os.path.join(TMP, "sin-opacidad.json"), sin_opacidad=True, nombre="sin-opacidad")
    dibujos = json.loads(an.leer(sin_op)["texto"])["layers"][0]["shapes"][0]["it"]
    ok(dibujos[1]["o"] == {"a": 0, "k": 100} and dibujos[2]["o"] == {"a": 0, "k": 100},
       "a una animación sin las opacidades escritas (como las de stickers de Telegram) se le completan: lottie-web no la arma sin ellas")

    m = an.medidas(info, 192)
    ok(m == {"ancho": 192, "alto": 96, "cuadros": 30, "paso": 1, "fps": 30.0}, "a 192 de ancho: 192x96, los 30 cuadros", str(m))
    ok(an.medidas(info, 193)["ancho"] == 192 and an.medidas(info, 1)["ancho"] == 2, "el ancho siempre es par y nunca menos de 2")
    ok(an.medidas(info, 99999)["ancho"] == an.MAX_ANCHO, "y nunca más que el tope")
    alta = dict(info, ancho=100, alto=400)
    ma = an.medidas(alta, 3000)
    ok(ma["alto"] == an.MAX_ALTO and ma["ancho"] == 1080, "una animación muy alta se achica para no pasar del alto máximo", str(ma))
    m3 = an.medidas(info, 192, {"cuadros": 10, "pixeles": 10 ** 12, "bytes": 0})
    ok(m3["paso"] == 3 and m3["cuadros"] == 10 and abs(m3["fps"] - 10.0) < 1e-9, "con tope de 10 cuadros, toma uno de cada 3", str(m3))
    mp = an.medidas(info, 192, {"cuadros": 1000, "pixeles": 192 * 96 * 15, "bytes": 0})
    ok(mp["paso"] == 2 and mp["cuadros"] == 15, "el tope de píxeles (todos los cuadros sumados) también saltea cuadros", str(mp))
    e = falla(an.medidas, info, 192, {"cuadros": 3, "pixeles": 10 ** 12, "bytes": 0})
    ok(e is not None and "demasiado larga" in str(e), "si habría que saltear tanto que deja de ser una animación, no se puede", str(e))
    lenta = dict(info, fps=5.0, duracion=6.0)
    ok(an.medidas(lenta, 192)["paso"] == 1, "una animación lenta de por sí (5 cuadros por segundo) no es un error")
    ok(an.limites()["cuadros"] == 1200, "en la computadora, hasta 1200 cuadros")
    os.environ["MOVIOLA_ANDROID"] = "1"
    ok(an.limites()["cuadros"] == 450 and an.limites()["pixeles"] < 1_200_000_000, "en el teléfono, menos")
    del os.environ["MOVIOLA_ANDROID"]

    print("=== 2. recibir los cuadros ===")
    plan = an.medidas(info, 192)
    ok(an.buscar(info["huella"], plan) is None, "al principio no hay ninguna serie guardada")
    e = falla(an.guardar_cuadro, info["huella"], 192, 0, b64(ap.cuadro(0, 192, 96)))
    ok(e is not None and "ya no se esperaba" in str(e), "un cuadro que nadie pidió no se guarda", str(e))
    an.pedir(info, plan)
    pendientes = [n for n in os.listdir(an.CARPETA) if n.startswith(".pendiente-")]
    ok(len(pendientes) == 1, "al pedir la serie se abre su lugar, aparte de las series terminadas", str(pendientes))
    bueno = b64(ap.cuadro(0, 192, 96))
    for nombre, args in (("una huella que no es una huella", ("../../x", 192, 0, bueno)), ("una huella de otra animación", ("0" * 32, 192, 0, bueno)),
                         ("otro ancho", (info["huella"], 194, 0, bueno)), ("un ancho que no es un número", (info["huella"], "192", 0, bueno)),
                         ("un cuadro de más allá del final", (info["huella"], 192, 30, bueno)), ("un cuadro negativo", (info["huella"], 192, -1, bueno)),
                         ("un número de cuadro que no es entero", (info["huella"], 192, 1.5, bueno)), ("True en lugar de un número", (info["huella"], 192, True, bueno)),
                         ("algo que no es base64", (info["huella"], 192, 0, "esto no es base64 !!")), ("algo que no es texto", (info["huella"], 192, 0, 7)),
                         ("un JPEG", (info["huella"], 192, 0, b64(ap.cuadro(0, 192, 96, formato="BMP")))),
                         ("un PNG de otro tamaño", (info["huella"], 192, 0, b64(ap.cuadro(0, 200, 96)))),
                         ("un PNG cortado", (info["huella"], 192, 0, b64(ap.cuadro(0, 192, 96)[:120]))),
                         ("un PNG con basura adentro", (info["huella"], 192, 0, b64(ap.cuadro(0, 192, 96)[:60] + b"\x00" * 200)))):
        e = falla(an.guardar_cuadro, *args)
        ok(e is not None, "se rechaza " + nombre, "" if e is None else str(e)[:60])
    ok(os.listdir(pendientes and os.path.join(an.CARPETA, pendientes[0])) == [], "y de todo eso no quedó nada en el disco")
    largo = "A" * (an.MAX_TEXTO_CUADRO + 4)
    e = falla(an.guardar_cuadro, info["huella"], 192, 0, largo)
    ok(e is not None and "pesada" in str(e), "un cuadro enorme se rechaza sin abrirlo", str(e))
    faltan = guardar_serie(info, plan)
    ok(faltan == list(range(29, -1, -1)), "los 30 cuadros entran, y cada uno dice cuántos faltan", str(faltan[:3]) + "…" + str(faltan[-2:]))
    serie = an.buscar(info["huella"], plan)
    ok(serie is not None and serie["ancho"] == 192 and serie["cuadros"] == 30 and os.path.basename(serie["carpeta"]) == info["huella"] + "-192",
       "con el último, la serie queda guardada con su nombre", str(serie and os.path.basename(serie["carpeta"])))
    ok(not [n for n in os.listdir(an.CARPETA) if n.startswith(".pendiente-")], "y el lugar provisorio ya no está")
    archivos = sorted(os.listdir(serie["carpeta"]))
    ok(archivos == ["%05d.png" % k for k in range(30)] + ["serie.json"], "adentro hay 30 PNG numerados y los datos, nada más")
    from PIL import Image
    with Image.open(os.path.join(serie["carpeta"], "00000.png")) as im:
        ok(im.format == "PNG" and im.mode == "RGBA" and im.size == (192, 96) and im.getpixel((28, 48)) == (255, 0, 0, 255) and im.getpixel((120, 48))[3] == 0,
           "cada uno es un PNG con transparencia, del tamaño pedido, con el cuadrado donde va")
    with open(os.path.join(serie["carpeta"], "00000.png"), "rb") as f:
        ok(f.read() != ap.cuadro(0, 192, 96), "lo que se guarda no son los bytes que llegaron: se volvió a escribir")
    ok(falla(an.guardar_cuadro, info["huella"], 192, 0, bueno) is not None, "terminada la serie, no se aceptan más cuadros")
    # un pedido nuevo tira el que había quedado a medias; soltar tira el que está
    plan400 = an.medidas(info, 400)
    an.pedir(info, plan400)
    an.guardar_cuadro(info["huella"], 400, 0, b64(ap.cuadro(0, 400, 200)))
    an.pedir(info, plan400)
    pend = [n for n in os.listdir(an.CARPETA) if n.startswith(".pendiente-")]
    ok(len(pend) == 1 and os.listdir(os.path.join(an.CARPETA, pend[0])) == [], "pedir de nuevo la misma serie tira lo que había llegado")
    an.soltar(info["huella"], 400)
    ok(not [n for n in os.listdir(an.CARPETA) if n.startswith(".pendiente-")] and falla(an.guardar_cuadro, info["huella"], 400, 0, b64(ap.cuadro(0, 400, 200))) is not None,
       "y soltarla la borra: ya no se esperan sus cuadros")
    # los cuadros pueden llegar en cualquier orden, pero cada uno una sola vez
    plan100 = an.medidas(info, 100)
    an.pedir(info, plan100)
    orden = list(range(29, -1, -1))
    r = [an.guardar_cuadro(info["huella"], 100, k, b64(ap.cuadro(k, 100, 50))) for k in orden[:5]]
    e = falla(an.guardar_cuadro, info["huella"], 100, 29, b64(ap.cuadro(0, 100, 50)))
    ok(e is not None and "ya había llegado" in e.detalle, "un cuadro que ya llegó no se recibe de nuevo", "" if e is None else e.detalle)
    r += [an.guardar_cuadro(info["huella"], 100, k, b64(ap.cuadro(k, 100, 50))) for k in orden[5:]]
    s100 = an.buscar(info["huella"], plan100)
    ok(r[4] == 25 and r[5] == 24 and r[-1] == 0 and s100 is not None and s100["ancho"] == 100,
       "los cuadros pueden llegar en otro orden, y el rechazado ni contó ni cortó la serie", str(r[4:6]) + "…" + str(r[-1]))
    with Image.open(os.path.join(s100["carpeta"], "00029.png")) as im:
        ok(im.getpixel((ap.bordes(29, 100)[0] + 2, 25))[3] == 255 and im.getpixel((ap.bordes(0, 100)[0] + 2, 25))[3] == 0,
           "y el archivo de ese cuadro es el que llegó primero: no se volvió a escribir")
    # el tope de bytes de una serie
    real = an.limites
    an.limites = lambda: dict(real(), bytes=2000)
    plan50 = an.medidas(info, 50)
    an.pedir(info, plan50)
    e = None
    for k in range(30):
        e = e or falla(an.guardar_cuadro, info["huella"], 50, k, b64(ap.cuadro(k, 50, plan50["alto"])))
    an.limites = real
    ok(e is not None and "pesada" in str(e) and an.buscar(info["huella"], plan50)["ancho"] == 100 and not [n for n in os.listdir(an.CARPETA) if n.startswith(".pendiente-")],
       "una serie que pasa del tope de bytes se corta y se borra", str(e))

    def a_medias():
        return [n for n in os.listdir(an.CARPETA) if n.startswith(".pendiente-")]

    # si un cuadro no se puede escribir, se tira ese pedido entero
    plan60 = an.medidas(info, 60)
    an.pedir(info, plan60)
    an.guardar_cuadro(info["huella"], 60, 0, b64(ap.cuadro(0, 60, plan60["alto"])))
    borrar(os.path.join(an.CARPETA, a_medias()[0]))
    e = falla(an.guardar_cuadro, info["huella"], 60, 1, b64(ap.cuadro(1, 60, plan60["alto"])))
    e2 = falla(an.guardar_cuadro, info["huella"], 60, 2, b64(ap.cuadro(2, 60, plan60["alto"])))
    ok(e is not None and "No pude guardar" in str(e) and e2 is not None and "ya no se esperaba" in str(e2) and not a_medias(),
       "si un cuadro no se puede escribir se avisa y el pedido se tira: no se esperan más cuadros", str(e) + " / " + str(e2))
    # ponerle el nombre a la serie terminada: insistir si el sistema no deja enseguida, y no pisar una que ya esté
    definitiva60 = os.path.join(an.CARPETA, info["huella"] + "-60")
    renombrar, intentos = os.rename, []

    def renombrar_al_cuarto(a, b):
        intentos.append(b)
        if len(intentos) <= 3:
            raise PermissionError(13, "ocupado")        # lo que contesta Windows mientras el antivirus mira un archivo recién escrito
        return renombrar(a, b)

    def renombrar_nunca(a, b):
        intentos.append(b)
        raise PermissionError(13, "ocupado")

    os.rename = renombrar_al_cuarto
    try:
        faltan = guardar_serie(info, plan60)
    finally:
        os.rename = renombrar
    ok(faltan[-1] == 0 and len(intentos) >= 4 and set(intentos) == {definitiva60} and an.buscar(info["huella"], plan60)["ancho"] == 60 and not a_medias(),
       "si la carpeta no se deja renombrar enseguida (el antivirus, en Windows), se insiste hasta que se deja", str(len(intentos)))
    plan40 = an.medidas(info, 40)
    definitiva40 = os.path.join(an.CARPETA, info["huella"] + "-40")
    del intentos[:]
    insistir = an.INTENTOS
    os.rename, an.INTENTOS = renombrar_nunca, 5
    try:
        an.pedir(info, plan40)
        e = None
        for k in range(30):
            e = e or falla(an.guardar_cuadro, info["huella"], 40, k, b64(ap.cuadro(k, 40, plan40["alto"])))
    finally:
        os.rename, an.INTENTOS = renombrar, insistir
    ok(e is not None and "No pude guardar" in str(e) and len(intentos) == 5 and not os.path.exists(definitiva40) and not a_medias(),
       "y si no se deja nunca, se avisa y no queda nada a medias", str(e) + " / " + str(len(intentos)))
    ok(insistir >= 30, "por las dudas: se insiste por lo menos tres segundos", str(insistir))
    os.makedirs(definitiva40)
    with open(os.path.join(definitiva40, "00007.png"), "wb") as f:
        f.write(b"un resto")
    faltan = guardar_serie(info, plan40)
    s40 = an.buscar(info["huella"], plan40)
    with open(os.path.join(definitiva40, "00007.png"), "rb") as f:
        ok(faltan[-1] == 0 and s40 is not None and s40["ancho"] == 40 and f.read(8) == b"\x89PNG\r\n\x1a\n" and not a_medias(),
           "una carpeta a medio borrar con el nombre de la serie no la traba: se reemplaza por la serie entera")
    antes = os.stat(os.path.join(definitiva40, "00000.png"))
    faltan = guardar_serie(info, plan40)
    despues = os.stat(os.path.join(definitiva40, "00000.png"))
    ok(faltan[-1] == 0 and (antes.st_ino, antes.st_mtime_ns) == (despues.st_ino, despues.st_mtime_ns) and not a_medias(),
       "si la misma serie ya estaba entera (la terminó otra ventana), queda la que estaba y la nueva se tira")
    borrar(definitiva40)
    borrar(definitiva60)

    print("=== 3. buscar, copiar y limpiar ===")
    ok(an.buscar(info["huella"], an.medidas(info, 150))["ancho"] == 192, "para 150 de ancho sirve la de 192 (la más chica que alcanza)")
    ok(an.buscar(info["huella"], an.medidas(info, 80))["ancho"] == 100, "para 80, la de 100")
    ok(an.buscar(info["huella"], an.medidas(info, 300)) is None, "para 300 no sirve ninguna: hay que dibujarla")
    ok(an.buscar(info["huella"], an.medidas(info, 300), la_que_haya=True)["ancho"] == 192, "salvo que se pida «la que haya»: la más grande")
    ok(an.buscar("f" * 32, plan, la_que_haya=True) is None, "de otra animación no hay nada")
    # una serie que saltea cuadros no sirve para un pedido que no los saltea
    plan_s = an.medidas(info, 300, {"cuadros": 10, "pixeles": 10 ** 12, "bytes": 0})
    guardar_serie(info, plan_s)
    ok(an.buscar(info["huella"], an.medidas(info, 250)) is None and an.buscar(info["huella"], plan_s)["paso"] == 3,
       "una serie más ancha pero que saltea cuadros no reemplaza a una completa")
    borrar(an.buscar(info["huella"], plan_s)["carpeta"])
    destino = os.path.join(TMP, "trabajo")
    os.makedirs(destino)
    patron = an.copiar(serie, destino, "animacion1")
    ok(patron == "animacion1_%05d.png" and sorted(os.listdir(destino)) == ["animacion1_%05d.png" % k for k in range(30)], "copiar deja los 30 cuadros con el nombre que lee FFmpeg")
    ok(an.copiar(serie, destino, "animacion1") == patron, "y copiar dos veces al mismo lugar no falla")
    # series rotas o de otro dibujante no cuentan
    rota_s = os.path.join(an.CARPETA, info["huella"] + "-500")
    os.makedirs(rota_s)
    with open(os.path.join(rota_s, an.SERIE), "w") as f:
        json.dump({"pintor": an.PINTOR, "ancho": 500, "alto": 250, "cuadros": 30, "paso": 1, "fps": 30.0}, f)
    ok(an.buscar(info["huella"], an.medidas(info, 450)) is None, "una serie a la que le faltan los cuadros no cuenta")
    vieja_s = os.path.join(an.CARPETA, info["huella"] + "-600")
    shutil.copytree(serie["carpeta"], vieja_s)
    with open(os.path.join(vieja_s, an.SERIE), "w") as f:
        json.dump({"pintor": "otro dibujante", "ancho": 600, "alto": 300, "cuadros": 30, "paso": 1, "fps": 30.0}, f)
    ok(an.buscar(info["huella"], an.medidas(info, 550)) is None, "ni una hecha con otra versión del dibujante")
    # limpiar
    hace_mucho = time.time() - 40 * 86400
    for ruta in (rota_s, vieja_s):
        os.utime(os.path.join(ruta, an.SERIE), (hace_mucho, hace_mucho))
    resto = os.path.join(an.CARPETA, ".pendiente-%s-70-1-1" % info["huella"])
    os.makedirs(resto)
    os.utime(resto, (hace_mucho, hace_mucho))
    ajeno = os.path.join(an.CARPETA, "no-es-una-serie")
    os.makedirs(ajeno)
    n = an.limpiar()
    ok(n == 2 and not os.path.exists(rota_s) and not os.path.exists(vieja_s) and not os.path.exists(resto), "limpiar borra las series que no sirven y los restos de otra vez", str(n))
    ok(os.path.isdir(ajeno) and an.buscar(info["huella"], plan) is not None and an.buscar(info["huella"], plan100) is not None, "y deja lo que no es suyo y las series en uso")
    s100 = an.buscar(info["huella"], plan100)
    os.utime(os.path.join(s100["carpeta"], an.SERIE), (hace_mucho, hace_mucho))
    ok(an.limpiar() == 1 and an.buscar(info["huella"], plan100)["ancho"] == 192, "una serie que hace más de un mes que no se usa se borra")
    guardar_serie(info, plan100)
    hace_dos_dias = time.time() - 2 * 86400
    os.utime(os.path.join(an.buscar(info["huella"], plan100)["carpeta"], an.SERIE), (hace_dos_dias, hace_dos_dias))
    ok(an.limpiar(max_bytes=10) == 1 and an.buscar(info["huella"], plan100)["ancho"] == 192 and an.buscar(info["huella"], plan) is not None,
       "si entre todas pasan del tope se borran las menos usadas, nunca una de hoy")

    print("=== 4. el efecto en el proyecto ===")
    d = efectos.catalogo()["animacion"]
    ok(d["categoria"] == "video" and d["vista_previa"] and [x["id"] for x in d["params"]] == ["archivo", "posicion", "x", "y", "tamano", "opacidad", "margen", "desde", "hasta", "repetir"],
       "«Animación encima» está en el catálogo, con sus ajustes")
    ok(d["params"][0]["extensiones"] == [".json"] and efectos.es_complejo("animacion") and efectos.es_neutro("animacion", efectos.defectos("animacion")),
       "pide un .json, arma su propia parte del filtro y sin archivo no hace nada")
    p = armar(gris)
    cid = clip_de(p)["id"]
    ok(p.a_dict()["version"] == 1, "un proyecto sin animación sigue siendo del formato 1")
    try:
        p.agregar_efecto(cid, "animacion", {"archivo": rota})
        ok(False, "una animación que no pasa la revisión no entra al proyecto")
    except ErrorEdicion as e:
        ok("no es una animación Lottie" in str(e), "una animación que no pasa la revisión no entra al proyecto, y dice por qué", str(e))
    try:
        p.agregar_efecto(cid, "animacion", {"archivo": os.path.join(TMP, "falta.json")})
        ok(False, "ni una que no está")
    except ErrorEdicion as e:
        ok("No encuentro" in str(e), "ni una que no está", str(e))
    try:
        p.agregar_efecto(cid, "animacion", {"archivo": gris})
        ok(False, "ni un archivo que no es .json")
    except ErrorEdicion as e:
        ok(".json" in str(e), "ni un archivo que no es .json", str(e))
    try:
        p.agregar_efecto(cid, "animacion", {"archivo": "\\\\servidor\\recurso\\caja.json"})
        ok(False, "ni una de una carpeta de red")
    except ErrorEdicion as e:
        ok("carpeta de red" in str(e), "ni una de una carpeta de red", str(e))
    eid = poner(p, caja)
    ok(clip_de(p)["efectos"][0]["params"]["repetir"] is True and p.validar() == [], "la de prueba entra, con «Repetir» prendido")
    ok(p.a_dict()["version"] == 3 and proyecto.version_de(p.pistas) == 3 and 3 in proyecto.VERSIONES_QUE_ABRE, "y el proyecto pasa a ser del formato 3")
    guardado = os.path.join(TMP, "con-animacion.moviola")
    p.guardar(guardado)
    with open(guardado, encoding="utf-8") as f:
        crudo = json.load(f)
    ok(crudo["version"] == 3, "el archivo guardado dice versión 3")
    q = Proyecto.cargar(guardado)
    ok(q.validar() == [] and clip_de(q)["efectos"][0]["tipo"] == "animacion" and clip_de(q)["efectos"][0]["params"]["archivo"] == caja, "y se abre igual")
    viejo = dict(crudo, version=1)
    ok(Proyecto.cargar_dict(viejo).a_dict()["version"] == 3, "un archivo marcado 1 que trae una animación se guarda como 3")
    p.deshacer()
    ok(p.a_dict()["version"] == 1, "«Deshacer» saca la animación y el proyecto vuelve a ser 1")
    p.rehacer()
    p.cambiar_efecto(cid, eid, {"archivo": ""})
    ok(p.a_dict()["version"] == 3 and p.validar() == [], "el efecto sin archivo sigue siendo el efecto: formato 3")
    usos = an.de_un_proyecto(p, 640)
    ok(usos == [], "sin archivo no pide ninguna animación")
    p.cambiar_efecto(cid, eid, {"archivo": caja, "tamano": 30})
    usos = an.de_un_proyecto(p, 640)
    ok(usos == [{"cid": cid, "eid": eid, "ruta": caja, "ancho": 192}], "con el archivo: la pide a 192 de ancho en un video de 640 (30 %)", str(usos))
    p.clave_poner(cid, eid, "tamano", 1.0, 50)
    p.clave_poner(cid, eid, "tamano", 2.0, 20)
    ok(an.de_un_proyecto(p, 640)[0]["ancho"] == 320, "con claves de tamaño, al ancho de la clave más grande (50 %)")
    p.activar_efecto(cid, eid, False)
    ok(an.de_un_proyecto(p, 640) == [], "apagado no pide nada")
    # la animación de un clip puesto ENCIMA de otro (pista de video de arriba): también se pide, y si el clip va en un recuadro,
    # al tamaño que tiene dentro del recuadro
    arriba = p.poner_encima(next(iter(p.fuentes)), 0.5)
    eid2 = p.agregar_efecto(arriba["clip"], "animacion", {"archivo": caja, "tamano": 30})
    usos = an.de_un_proyecto(p, 640, 360)
    ok(usos == [{"cid": arriba["clip"], "eid": eid2, "ruta": caja, "ancho": 192}], "la de un clip de arriba a pantalla completa: al 30 % de la imagen (192)", str(usos))
    p.capa_cambiar(arriba["clip"], {"modo": "recuadro", "tamano": 50})
    ok(an.de_un_proyecto(p, 640, 360)[0]["ancho"] == 96, "y si el clip va en un recuadro de la mitad, al 30 % del recuadro (96)", str(an.de_un_proyecto(p, 640, 360)))
    ok(an.de_un_proyecto(p, 640)[0]["ancho"] == 192, "(sin saber el alto de la salida no se puede calcular el recuadro: se pide para la imagen entera, que sirve igual)")
    p.eliminar_clip(arriba["clip"])
    ok(an.de_un_proyecto(p, 640, 360) == [] and p.validar() == [], "(se saca el clip de arriba)")
    ok(exportar.tamano_de_salida(p, "original") == (640, 360) and exportar.tamano_de_salida(p, "vertical") == exportar.FORMATOS_VIDEO["vertical"]
       and exportar.tamano_de_salida(p, "mp3") is None, "el exportador dice de antemano el tamaño de la salida")

    print("=== 5. el exportador ===")
    X0 = (640 - 192) / 2.0

    def proyecto_con(**params):
        q = armar(gris)
        return q, poner(q, caja, **params)

    q, _ = proyecto_con()
    v = rojos(exportar_a(q, "repite"))
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 30), 192, X0) for n in range(len(v))]
    mal = comparar(v, esperado)
    ok(len(v) == 120 and not mal, "repitiendo: en cada uno de los 120 cuadros el cuadrado está donde va (da 4 vueltas)", str(mal[:4]))
    ok(v[0][1] in (37, 38, 39, 40) and v[0][2] in (37, 38, 39, 40) and v[0][3] > 200, "con su tamaño (38 px) y su color", str(v[0]))

    q, _ = proyecto_con(repetir=False)
    v = rojos(exportar_a(q, "una-vez"))
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 30, repetir=False), 192, X0) for n in range(len(v))]
    mal = comparar(v, esperado)
    ok(not mal and abs(v[119][0] - centro_esperado(29, 192, X0)) < 1.2, "una sola vez: pasa y se queda en el último cuadro", str(mal[:4]))

    q, _ = proyecto_con(desde=1.0, hasta=2.5)
    v = rojos(exportar_a(q, "tramo"))
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 30, desde=1.0), 192, X0) if 30 <= n <= 75 else None for n in range(len(v))]
    mal = [x for x in comparar(v, esperado) if x[0] not in (75,)]          # el cuadro del borde puede caer de un lado o del otro
    ok(not mal and v[29] is None and v[30] is not None and v[76] is None, "con «desde 1 s, hasta 2,5 s»: empieza de cero al segundo 1 y desaparece a los 2,5", str(mal[:4]))

    gris25 = fuente_gris(os.path.join(TMP, "gris25.mp4"), dur=3, fps=25)
    q = armar(gris25)
    poner(q, caja)
    v = rojos(exportar_a(q, "a25"))
    esperado = [centro_esperado(cuadro_que_toca(n, 25, 30, 30), 192, X0) for n in range(len(v))]
    mal = comparar(v, esperado)
    ok(len(v) == 75 and not mal, "en un video de 25 cuadros por segundo la animación de 30 va a su propio ritmo", str(mal[:4]))

    info12 = an.leer(otra)
    guardar_serie(info12, an.medidas(info12, 192), cuadros=12)
    q = armar(gris)
    poner(q, otra)
    v = rojos(exportar_a(q, "de12"))
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 12, 12), 192, X0, 12) for n in range(len(v))]
    mal = comparar(v, esperado)
    ok(not mal, "y una animación de 12 cuadros por segundo, en un video de 30, también", str(mal[:4]))

    # salteando cuadros: una serie de 10 imágenes (una de cada 3)
    lim = an.limites
    an.limites = lambda: dict(lim(), cuadros=10)
    larga = ap.caja(os.path.join(TMP, "larga.json"), nombre="larga")
    info_l = an.leer(larga)
    plan_l = an.medidas(info_l, 192)
    guardar_serie(info_l, plan_l)
    q = armar(gris)
    poner(q, larga)
    v = rojos(exportar_a(q, "salteando"))
    an.limites = lim
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 30, paso=3), 192, X0) for n in range(len(v))]
    mal = comparar(v, esperado)
    ok(plan_l["paso"] == 3 and not mal, "salteando cuadros (uno de cada 3): cada imagen dura 3 cuadros del video y da la vuelta a tiempo", str(mal[:4]))

    # tamaño y lugar: 50 %, arriba a la izquierda con margen
    guardar_serie(info, an.medidas(info, 320))
    q, _ = proyecto_con(tamano=50, posicion="arriba_izquierda", margen=5)
    v = rojos(exportar_a(q, "grande"))
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 30), 320, 32.0) for n in range(len(v))]
    mal = comparar(v, esperado, 2.0)
    ok(not mal and 62 <= v[0][1] <= 66, "al 50 %, arriba a la izquierda con margen: más grande y en su lugar", str(mal[:3]) + str(v[0]))
    ok(sorted(n for n in os.listdir(an.CARPETA) if n.startswith(info["huella"])) == [info["huella"] + "-192", info["huella"] + "-320"], "cada tamaño tiene su serie")

    # opacidad fija
    q, _ = proyecto_con(opacidad=0.5)
    v = rojos(exportar_a(q, "opaca"))
    ok(v[10] is not None and 130 < v[10][3] < 185, "con opacidad 0,5 el rojo sale mezclado con el gris", str(v[10]))

    # claves de tamaño y de opacidad: cambian cuadro a cuadro del VIDEO
    q, e2 = proyecto_con(tamano=20)
    c2 = clip_de(q)["id"]
    q.clave_poner(c2, e2, "tamano", 0.0, 20)
    q.clave_poner(c2, e2, "tamano", 3.0, 50)
    v = rojos(exportar_a(q, "claves-tamano"))
    anchos = [x[1] for x in v if x is not None]
    saltos = [b - a for a, b in zip(anchos[:90], anchos[1:90])]
    ok(len(anchos) == 120 and anchos[2] < 30 and anchos[88] > 58 and min(saltos) >= -2 and max(saltos) <= 3,
       "con claves de tamaño (de 20 % a 50 % en 3 s) el cuadrado crece parejo, cuadro a cuadro del video",
       "%d → %d → %d, saltos de %d a %d" % (anchos[2], anchos[45], anchos[88], min(saltos), max(saltos)))
    q, e2 = proyecto_con(repetir=False)
    c2 = clip_de(q)["id"]
    q.clave_poner(c2, e2, "opacidad", 0.0, 1.0)
    q.clave_poner(c2, e2, "opacidad", 3.0, 0.1)
    v = rojos(exportar_a(q, "claves-opacidad"))
    fuerza = [None if x is None else x[3] for x in v]
    ok(fuerza[5] > 210 and fuerza[45] is not None and 120 < fuerza[45] < 200 and (fuerza[100] is None or fuerza[100] < 110),
       "con claves de opacidad se va apagando, también cuando ya quedó quieta en el último cuadro", "%s → %s → %s" % (fuerza[5], fuerza[45], fuerza[100]))

    # a otra velocidad el clip, la animación sigue a la suya
    q, _ = proyecto_con()
    q.velocidad(clip_de(q)["grupo"], 2.0)
    v = rojos(exportar_a(q, "rapido"))
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 30), 192, X0) for n in range(len(v))]
    mal = comparar(v, esperado)
    ok(len(v) == 60 and not mal, "con el clip al doble de velocidad, la animación sigue a la suya", str(mal[:4]))

    # la vista previa corta: empieza a mitad del clip y la animación tiene que venir por donde iba
    q, _ = proyecto_con(desde=0.5)
    copia, referencia, desde, hasta = previa.recortar(q, 2.0)
    carpeta = os.path.join(TMP, "salida-previa")
    r = exportar.exportar(copia, carpeta, "previa", "original", "recortar", calidad="liviana", previa={"referencia": referencia, "alto": 540})
    v = rojos(r["archivo"])
    sacado = clip_de(copia).get("_antes", 0.0)
    esperado = [centro_esperado(cuadro_que_toca(n + int(round(sacado * 30)), 30, 30, 30, desde=0.5), 192, X0) for n in range(len(v))]
    mal = comparar(v, esperado)
    ok(abs(sacado - 2.0) < 0.01 and len(v) >= 58 and not mal, "la vista previa corta (desde el segundo 2): la animación viene por donde iba", str(mal[:4]))

    # una transición alarga el clip hacia atrás: la animación igual empieza con el clip
    q = armar(gris)
    q.dividir(2.0)
    segundo = next(t for t in q.pistas if t["tipo"] == "video")["clips"][1]
    q.poner_transicion(segundo["grupo"], "disolver", 0.4)
    q.agregar_efecto(segundo["id"], "animacion", {"archivo": caja, "repetir": False})
    v = rojos(exportar_a(q, "transicion"))
    ini = int(round(segundo["inicio"] * 30))
    vistos = [x for x in v[ini + 8: ini + 28]]
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 30, repetir=False), 192, X0) for n in range(8, 28)]
    mal = comparar(vistos, esperado)
    ok(segundo.get("transicion") and ini == 60 and not mal, "en un clip que entra con transición, el cuadro 0 de la animación cae en el comienzo del clip", str(mal[:4]))
    ok(v[ini - 9] is None and v[ini - 2] is not None and abs(v[ini - 2][0] - centro_esperado(0, 192, X0)) < 1.5 and v[ini - 2][3] < v[ini + 10][3],
       "y durante la transición entra con el clip: el primer cuadro, quieto y a medio aparecer", str(v[ini - 9]) + " " + str(v[ini - 2]))

    # sin la serie: no exporta, y dice qué hacer
    sola = ap.caja(os.path.join(TMP, "sola.json"), cuadros=18, nombre="sola")
    q = armar(gris)
    poner(q, sola)
    try:
        exportar_a(q, "sin-serie")
        ok(False, "sin los cuadros dibujados no se exporta")
    except exportar.ExportError as e:
        ok("«sola»" in str(e) and "todavía no está preparada" in str(e), "sin los cuadros dibujados no se exporta, y dice qué hacer", str(e))
    # con una serie más chica que la pedida: sin ventana sirve igual (se agranda)
    info_s = an.leer(sola)
    guardar_serie(info_s, an.medidas(info_s, 100), cuadros=18)
    v = rojos(exportar_a(q, "la-que-haya"))
    esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 18), 192, X0, 18, ancho_serie=100) for n in range(len(v))]
    mal = comparar(v, esperado, 2.0)
    ok(not mal and 34 <= v[0][1] <= 42, "con una serie más chica guardada, el exportador la usa agrandada (así exporta un preset sin ventana)", str(mal[:3]))
    # sin caché (la línea de comandos): lo dice
    guardada = an.CARPETA
    an.CARPETA = None
    try:
        exportar_a(q, "sin-cache")
        ok(False, "sin caché no se exporta")
    except exportar.ExportError as e:
        ok("ventana de Moviola" in str(e), "desde la línea de comandos, sin caché, dice que hay que exportarlo desde la ventana", str(e))
    an.CARPETA = guardada
    # el archivo de la animación ya no está
    q, _ = proyecto_con()
    clip_de(q)["efectos"][0]["params"]["archivo"] = os.path.join(TMP, "se-fue.json")
    try:
        exportar_a(q, "sin-archivo")
        ok(False, "si el .json ya no está, no se exporta")
    except exportar.ExportError as e:
        ok("No encuentro la animación" in str(e), "si el .json ya no está, lo dice", str(e))
    # un GIF y un formato vertical
    q, _ = proyecto_con()
    r = exportar.exportar(q, os.path.join(TMP, "salida-gif"), "g", perfil="gif", gif={"ancho": 320, "fps": 10})
    ok(os.path.getsize(r["archivo"]) > 1000, "un GIF con la animación se exporta")
    guardar_serie(info, an.medidas(info, an.ancho_en(None, {"tamano": 30}, exportar.FORMATOS_VIDEO["vertical"][0])))
    r = exportar.exportar(q, os.path.join(TMP, "salida-vertical"), "v", "vertical")
    ok(tuple(r["tamano"]) == tuple(exportar.FORMATOS_VIDEO["vertical"]), "y en vertical, con su propia serie")

    print("=== 6. la API ===")
    import app
    api = app.API()
    api.cache = os.path.join(TMP, "cache-api")
    app.animaciones_mod.CARPETA = os.path.join(api.cache, "lottie")
    app.crear_servidor(api)
    try:
        r = api.abrir(gris)
        ok(r and not r.get("error"), "se abre el video", str(r.get("error") if r else r))
        cid = clip_de(api.proyecto)["id"]
        r = api._editar("agregar_efecto", cid, "animacion", {"archivo": rota})
        ok("no es una animación Lottie" in (r.get("error") or ""), "por la API, una animación que no sirve tampoco entra", str(r.get("error")))
        r = api._editar("agregar_efecto", cid, "animacion", {"archivo": caja})
        eid = r["resultado"]
        ok(isinstance(eid, str) and r["proyecto"]["version"] == 3 if "version" in r["proyecto"] else isinstance(eid, str), "la de prueba entra")
        d = api.animacion_efecto(cid, eid)
        ok(d.get("huella") == info["huella"] and json.loads(d["texto"])["w"] == 200 and d["cuadros"] == 30 and d["paso"] == 1 and d["fps"] == 30.0
           and (d["ancho"], d["alto"]) == (200, 100) and d["avisos"] == [], "animacion_efecto entrega la animación revisada y sus medidas")
        ok(api.animacion_efecto(cid, "e999").get("error") and api.animacion_efecto("c999", eid).get("error") and api.animacion_efecto(7, eid).get("error"),
           "de un efecto o un clip que no existe, un error")
        destino = os.path.join(TMP, "salida-api")
        os.makedirs(destino)
        opciones = {"formato": "original", "carpeta": destino, "nombre": "api", "perfil": "mp4_h264", "calidad": "alta"}
        r = api.exportar_iniciar(opciones)
        faltan = r.get("animaciones")
        ok(isinstance(faltan, list) and len(faltan) == 1 and faltan[0]["huella"] == info["huella"] and faltan[0]["ancho"] == 192 and faltan[0]["alto"] == 96
           and faltan[0]["cuadros"] == 30 and faltan[0]["paso"] == 1 and faltan[0]["cid"] == cid and faltan[0]["eid"] == eid and faltan[0]["nombre"] == "caja",
           "exportar no arranca: contesta qué animación falta dibujar y a qué tamaño", str(r)[:200])
        ok(api.exportar_estado().get("estado") != "exportando", "y no quedó nada exportando")
        r = api.animacion_cuadro(info["huella"], 192, 0, "no es base64")
        ok(r.get("error") and "faltan" not in r, "un cuadro mal hecho: error, y la serie sigue esperando", str(r))
        r = api.animacion_cuadro(info["huella"], 192, 0, b64(ap.cuadro(0, 192, 96)))
        ok(r == {"faltan": 29}, "un cuadro bien hecho: faltan 29", str(r))
        ok(api.exportar_iniciar(opciones).get("animaciones"), "si la página pide exportar de nuevo sin terminar, se le vuelve a pedir la serie")
        ok(api.animacion_cuadro(info["huella"], 192, 1, b64(ap.cuadro(1, 192, 96))) == {"faltan": 29}, "y esa empieza de cero")
        for k in range(30):
            r = api.animacion_cuadro(info["huella"], 192, k, b64(ap.cuadro(k, 192, 96)))
        ok(r == {"faltan": 0}, "con los 30, no falta ninguno")
        r = api.exportar_iniciar(opciones)
        ok(r == {"ok": True}, "ahora exportar arranca", str(r))
        t0 = time.time()
        while api.exportar_estado().get("estado") == "exportando" and time.time() - t0 < 120:
            time.sleep(0.2)
        e = api.exportar_estado()
        ok(e.get("estado") == "listo", "y termina", str(e.get("error") or e.get("estado")))
        v = rojos(e["archivo"])
        esperado = [centro_esperado(cuadro_que_toca(n, 30, 30, 30), 192, X0) for n in range(len(v))]
        ok(not comparar(v, esperado), "con la animación en cada cuadro")
        ok(api.exportar_iniciar(dict(opciones, nombre="otra")) == {"ok": True}, "la segunda vez no hay nada que dibujar: arranca directo")
        t0 = time.time()
        while api.exportar_estado().get("estado") == "exportando" and time.time() - t0 < 120:
            time.sleep(0.2)
        # otro tamaño de salida pide otra serie; sin recodificar y solo audio, ninguna
        r = api.exportar_iniciar(dict(opciones, formato="vertical"))
        ancho_v = an.ancho_en(None, {"tamano": 30}, exportar.FORMATOS_VIDEO["vertical"][0])
        ok(r.get("animaciones") and r["animaciones"][0]["ancho"] == ancho_v, "en vertical la pide a otro tamaño", str(r)[:120])
        ok(api.animacion_soltar(info["huella"], ancho_v) == {"ok": True} and api.animacion_cuadro(info["huella"], ancho_v, 0, "x").get("error"),
           "animacion_soltar tira ese pedido")
        r = api.exportar_iniciar(dict(opciones, formato="mp3"))
        ok(r == {"ok": True} or (r.get("error") and "animaciones" not in r), "exportar solo el audio no pide ninguna animación", str(r)[:120])
        t0 = time.time()
        while api.exportar_estado().get("estado") == "exportando" and time.time() - t0 < 60:
            time.sleep(0.2)
        # la vista previa corta
        api._editar("cambiar_efecto", cid, eid, {"tamano": 40})
        r = api.previa_iniciar(1.0)
        ok(r.get("animaciones") and r["animaciones"][0]["ancho"] == 256, "la vista previa también pide primero la serie (ahora al 40 %: 256 de ancho)", str(r)[:160])
        for k in range(30):
            api.animacion_cuadro(info["huella"], 256, k, b64(ap.cuadro(k, 256, 128)))
        r = api.previa_iniciar(1.0)
        ok(r.get("ok") is True, "y con la serie, arranca", str(r)[:160])
        t0 = time.time()
        while api.previa_estado().get("estado") not in ("listo", "error", "cancelado") and time.time() - t0 < 120:
            time.sleep(0.2)
        ok(api.previa_estado().get("estado") == "listo", "y termina", str(api.previa_estado())[:160])
        # dos efectos con la misma animación a dos tamaños: se dibuja una sola serie, la más grande
        api._editar("agregar_efecto", cid, "animacion", {"archivo": copia_igual, "tamano": 60})
        r = api.exportar_iniciar(dict(opciones, nombre="dos"))
        ok(r.get("animaciones") and [a["ancho"] for a in r["animaciones"]] == [384], "dos efectos con la misma animación a dos tamaños: se pide una sola serie, la más grande",
           str([a["ancho"] for a in r.get("animaciones", [])]))
        api.animacion_soltar(info["huella"], 384)
        # un preset sobre el proyecto abierto exporta: también pide primero la serie
        if app.lotes_mod is not None:
            r = api.lote_iniciar({"preset": "youtube", "cambios": {"subtitulos": False}, "carpeta": destino, "origenes": None})
            ancho_h = an.ancho_en(None, {"tamano": 60}, exportar.FORMATOS_VIDEO["horizontal"][0])
            ok(r.get("animaciones") and r["animaciones"][0]["ancho"] == ancho_h and not api.tr_lote.corriendo(),
               "un preset sobre el proyecto abierto también pide primero la serie, al tamaño de su formato", str(r)[:160])
            api.animacion_soltar(info["huella"], ancho_h)
            r = api.lote_iniciar({"preset": "podcast", "cambios": {}, "carpeta": destino, "origenes": None})
            ok("animaciones" not in r, "y uno de solo audio no pide nada", str(r)[:120])
            t0 = time.time()
            while api.tr_lote.corriendo() and time.time() - t0 < 120:
                time.sleep(0.2)
        # el selector acepta .json para este efecto
        ok(".json" in efectos.EXTENSIONES_ANIMACION and "animacion_efecto" in api.metodos() and "animacion_cuadro" in api.metodos() and "animacion_soltar" in api.metodos(),
           "las tres funciones están en la API")
    finally:
        api.cerrar()

    shutil.rmtree(TMP, ignore_errors=True)
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
