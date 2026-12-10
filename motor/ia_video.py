# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""IA para la imagen: «Mejorar la resolución (IA)» con Real-ESRGAN y la cámara lenta con cuadros inventados por RIFE.

Los dos son programas aparte que corren con Vulkan, en cualquier placa de video (y, si la placa no puede, en el
procesador, mucho más lento):
    realesrgan-ncnn-vulkan   (Real-ESRGAN, programa MIT, modelos BSD-3)   %LOCALAPPDATA%\\Programs\\Real-ESRGAN
    rife-ncnn-vulkan         (RIFE v4.6, MIT)                               %LOCALAPPDATA%\\Programs\\RIFE
Moviola NO los descarga: los pone el instalador, verificados con SHA-256.

Es una PREPARACIÓN de la exportación, como «Limpiar la voz»: el MISMO tramo que la entrada normal del clip (mismo -ss y -t)
se pasa a cuadros, se procesa y se vuelve a armar en un video aparte, en la carpeta de trabajo. El grafo usa ese video en vez
del original; los tiempos no cambian (el cuadro 0 es el segundo ss).
    1. ffmpeg saca los cuadros del tramo en PNG (ya sin entrelazado, con píxeles cuadrados y en SDR).
    2. RIFE (si hay cámara lenta con IA) inventa los cuadros del medio: k veces más cuadros en el mismo tiempo.
    3. Real-ESRGAN (si hay que mejorar la resolución) agranda los cuadros, de a tandas: un cuadro agrandado pesa mucho.
    4. ffmpeg los arma en un video casi sin pérdida (H.264 con calidad 10) a fps × k.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
from motor import como_conseguir as _como_conseguir, ONNX_PIP as _ONNX_PIP
from motor import carpeta_programas as _carpeta_programas, EXE as _EXE      # dónde y cómo se llaman los programas en este sistema
from motor import popen as _popen          # atado a Moviola: si se cierra, se cierra
import sys
import threading
import time
from fractions import Fraction

from motor import proxy as _proxy
from motor import SOLO_ARCHIVOS            # FFmpeg solo abre archivos (nada de direcciones de internet)
from motor import gancho_de_prueba as _gancho      # las variables de las pruebas no valen en una copia repartida

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TANDA = 48                      # cuadros que agranda Real-ESRGAN por vez (después se borran)
MAX_LADO = (7680, 4320)         # más que 8K no se arma
MODELOS = {"filmacion": ("realesrgan-x4plus", 4), "animacion": ("realesr-animevideov3", None)}
MODELO_RIFE = "rife-v4.6"
K_MAX = 16

PROGRAMAS = {
    "realesrgan": {"exe": "realesrgan-ncnn-vulkan" + _EXE, "carpeta": "Real-ESRGAN", "env": "MOVIOLA_REALESRGAN",
                   "nombre": "Real-ESRGAN", "funcion": "«Mejorar la resolución (IA)»"},
    "rife": {"exe": "rife-ncnn-vulkan" + _EXE, "carpeta": "RIFE", "env": "MOVIOLA_RIFE",
             "nombre": "RIFE", "funcion": "la cámara lenta con cuadros inventados por IA"},
}


class ErrorIA(RuntimeError):
    """Algo que impide preparar la imagen; el mensaje se le muestra a la persona."""


def buscar(cual):
    """Ruta del programa instalado, o None. Se busca en el PATH (nunca en la carpeta actual) y donde lo pone el instalador.
    MOVIOLA_REALESRGAN / MOVIOLA_RIFE (solo para las pruebas) mandan sobre todo lo demás."""
    d = PROGRAMAS[cual]
    env = _gancho(d["env"])
    if env is not None:
        return env if os.path.isfile(env) else None
    ruta = shutil.which(os.path.splitext(d["exe"])[0] if _EXE else d["exe"])
    if ruta and os.path.isabs(ruta):
        return ruta
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(raiz, "bin", d["carpeta"], d["exe"])]
    local = _carpeta_programas()
    if local:
        candidatos.insert(0, os.path.join(local, d["carpeta"], d["exe"]))
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return None


def falta(cual):
    """Texto para la persona si el programa no está instalado, o None."""
    if buscar(cual):
        return None
    d = PROGRAMAS[cual]
    return ("Falta %s, el programa que hace %s. " % (d["nombre"], d["funcion"])
            + _como_conseguir("IA para la imagen", d["exe"], d["carpeta"]))


def factor_interpolacion(vel, fps_fuente, fps_salida):
    """Cuántas veces más cuadros hacen falta para que la cámara lenta no repita ninguno (2 a 16)."""
    hace_falta = float(fps_salida) / max(1e-6, float(fps_fuente) * float(vel))
    return max(2, min(K_MAX, int(math.ceil(hace_falta - 1e-6))))


def _programa(exe):
    return [sys.executable, exe] if exe.lower().endswith(".py") else [exe]        # .py: los de mentira de las pruebas


def _contar(carpeta):
    try:
        return sum(1 for n in os.listdir(carpeta) if n.lower().endswith(".png"))
    except OSError:
        return 0


def _correr(cmd, cancelar, cwd=None, vigilar=None):
    """Corre `cmd`; `vigilar` = (carpeta, total, avisar) informa el avance contando los cuadros que van saliendo."""
    proc = _popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", creationflags=_SIN_VENTANA, cwd=cwd)
    lineas = []
    lector = threading.Thread(target=lambda: [lineas.append(x.strip()) for x in proc.stdout if x.strip()], daemon=True)
    lector.start()
    try:
        while proc.poll() is None:
            if cancelar is not None and cancelar.is_set():
                proc.kill()
                proc.wait()
                raise _proxy.Cancelado()
            if vigilar:
                carpeta, total, avisar = vigilar
                avisar(min(1.0, _contar(carpeta) / max(1, total)))
            time.sleep(0.25)
    except BaseException:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        raise
    lector.join(2)
    return proc.returncode, [x for x in lineas if "%" not in x][-4:]


def _con_respaldo(cmd, cancelar, cwd, vigilar, salida):
    """Con la placa de video; si falla (sin Vulkan, sin memoria), se repite con el procesador (-g -1), mucho más lento."""
    cod, err = _correr(cmd, cancelar, cwd, vigilar)
    if cod == 0:
        return False
    shutil.rmtree(salida, ignore_errors=True)
    os.makedirs(salida, exist_ok=True)
    cod, err2 = _correr(cmd + ["-g", "-1"], cancelar, cwd, vigilar)
    if cod != 0:
        raise ErrorIA(" ".join((err2 or err)[-1:]))
    return True


MINIMO_LIBRE = 2 * 1024 ** 3          # los cuadros van como PNG a la carpeta temporal: sin 2 GB libres ni se empieza


def _peso(carpeta):
    return sum(e.stat().st_size for e in os.scandir(carpeta) if e.is_file())


def _hay_lugar(carpeta, bytes_necesarios):
    """Error claro antes de llenar el disco (un minuto de 1080p son 1.800 PNG de varios MB; la cámara lenta los multiplica)."""
    try:
        libre = shutil.disk_usage(carpeta).free
    except OSError:
        return
    if libre < bytes_necesarios:
        raise ErrorIA("No hay lugar en el disco para los cuadros de la IA: hacen falta unos %.1f GB y quedan %.1f GB libres en %s. "
                      "Liberá espacio o usalo en un tramo más corto." % (bytes_necesarios / 1024 ** 3, libre / 1024 ** 3,
                                                                         os.path.splitdrive(os.path.abspath(carpeta))[0] or carpeta))


def preparar(prep, trabajo, cancelar=None, al_avanzar=None):
    """Arma `prep["salida"]` en `trabajo`. prep = {"ruta", "ss", "t", "indice", "prefijo", "fps", "escala", "modelo",
    "interpolar" (k o 0)}. Devuelve {"cpu": True si alguno tuvo que usar el procesador}."""
    avisar = al_avanzar or (lambda f: None)
    k = int(prep.get("interpolar") or 0)
    escala = int(prep.get("escala") or 0)
    exe_r = exe_e = None
    if k:
        exe_r = buscar("rife")
        if not exe_r:
            raise ErrorIA(falta("rife"))
    if escala:
        exe_e = buscar("realesrgan")
        if not exe_e:
            raise ErrorIA(falta("realesrgan"))
    base = os.path.splitext(prep["salida"])[0]
    cuadros = os.path.join(trabajo, base + "-cuadros")
    final = os.path.join(trabajo, prep["salida"])
    parcial = os.path.join(trabajo, base + ".parcial.mkv")
    shutil.rmtree(cuadros, ignore_errors=True)
    os.makedirs(cuadros)
    usado_cpu = False
    # los pesos de cada paso en la barra de avance
    pasos = [("sacar", 0.05)] + ([("rife", 0.35 if escala else 0.85)] if k else []) + ([("esrgan", 0.85 if not k else 0.55)] if escala else []) + [("armar", 0.05)]
    total_peso = sum(p for _, p in pasos)
    hecho = [0.0]

    def tramo(nombre):
        peso = dict(pasos)[nombre] / total_peso
        inicio = hecho[0]
        hecho[0] += peso
        return lambda f: avisar(min(0.999, inicio + peso * f))

    _hay_lugar(trabajo, MINIMO_LIBRE)
    try:
        # 1. los cuadros del tramo, tal como los ve el clip antes de sus efectos
        vf = ",".join(x for x in (prep.get("prefijo") or "", "fps=%s" % prep["fps"], "format=rgb24") if x)
        cod, err = _correr([_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-fflags", "+igndts", "-ss", "%.6f" % prep["ss"],
                            "-t", "%.6f" % prep["t"], *SOLO_ARCHIVOS, "-i", prep["ruta"], "-map", "0:%d" % prep["indice"],
                            "-an", "-sn", "-dn", "-vf", vf, "-fps_mode", "cfr", os.path.join(cuadros, "%08d.png")], cancelar)
        n = _contar(cuadros)
        if cod != 0 or n == 0:
            from motor import capacidades as _cap
            raise ErrorIA("No pude sacar los cuadros del video. " + (_cap.que_falta(err) or " ".join(err[-1:])))
        tramo("sacar")(1.0)
        fps = prep["fps"]                                      # "30000/1001", "25"...
        if k:                                                  # RIFE escribe k veces mas cuadros: que entren en el disco
            _hay_lugar(trabajo, _peso(cuadros) * k * 1.15)

        # 2. cámara lenta: RIFE inventa los cuadros del medio (k veces más en el mismo tiempo)
        if k:
            salida = cuadros + "-rife"
            os.makedirs(salida, exist_ok=True)
            modelo = os.path.join(os.path.dirname(exe_r), MODELO_RIFE)
            cmd = _programa(exe_r) + ["-i", cuadros, "-o", salida, "-n", str(n * k), "-m", modelo, "-f", "%08d.png"]
            usado_cpu |= _con_respaldo(cmd, cancelar, trabajo, (salida, n * k, tramo("rife")), salida)
            if _contar(salida) != n * k:
                raise ErrorIA("RIFE no armó todos los cuadros (%d de %d)." % (_contar(salida), n * k))
            shutil.rmtree(cuadros, ignore_errors=True)
            os.replace(salida, cuadros)
            n *= k

        # 3 y 4. el video: si hay que agrandar, de a tandas, y cada tanda entra al armado apenas sale
        r = Fraction(str(fps)).limit_denominator(100000) * (k or 1)
        tasa = "%d/%d" % (r.numerator, r.denominator)
        armar = [_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-f", "image2pipe", "-framerate", tasa, "-c:v", "png", "-i", "-"]
        if escala:
            modelo, fijo = MODELOS[prep["modelo"]]
            s_prog = fijo or escala
            if s_prog != escala:                               # el modelo de filmación siempre agranda 4 veces: se achica después
                armar += ["-vf", "scale=trunc(iw*%d/%d/2)*2:trunc(ih*%d/%d/2)*2:flags=lanczos" % (escala, s_prog, escala, s_prog)]
        armar += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-pix_fmt", "yuv420p", "-f", "matroska", parcial]
        enc = _popen(armar, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=_SIN_VENTANA)
        try:
            nombres = sorted(x for x in os.listdir(cuadros) if x.lower().endswith(".png"))
            avanza = tramo("esrgan") if escala else None
            for i in range(0, len(nombres), TANDA if escala else len(nombres)):
                tanda = nombres[i:i + (TANDA if escala else len(nombres))]
                if escala:
                    entrada, salida = cuadros + "-tanda", cuadros + "-grande"
                    for d in (entrada, salida):
                        shutil.rmtree(d, ignore_errors=True)
                        os.makedirs(d)
                    for x in tanda:
                        os.replace(os.path.join(cuadros, x), os.path.join(entrada, x))
                    cmd = _programa(exe_e) + ["-i", entrada, "-o", salida, "-n", modelo, "-s", str(s_prog), "-f", "png",
                                              "-m", os.path.join(os.path.dirname(exe_e), "models")]
                    hechos = i

                    def parte(f, hechos=hechos, m=len(tanda)):
                        avanza((hechos + f * m) / len(nombres))
                    usado_cpu |= _con_respaldo(cmd, cancelar, trabajo, (salida, len(tanda), parte), salida)
                    carpeta = salida
                else:
                    carpeta = cuadros
                for x in tanda:
                    if cancelar is not None and cancelar.is_set():
                        raise _proxy.Cancelado()
                    ruta = os.path.join(carpeta, x)
                    if not os.path.isfile(ruta):
                        raise ErrorIA("Real-ESRGAN no agrandó todos los cuadros.")
                    with open(ruta, "rb") as fh:
                        enc.stdin.write(fh.read())
                    _proxy._borrar(ruta)
                if escala:
                    shutil.rmtree(entrada, ignore_errors=True)
                    shutil.rmtree(salida, ignore_errors=True)
            enc.stdin.close()
            err = enc.stderr.read().decode("utf-8", "replace").strip()
            enc.wait()
        except BaseException:
            if enc.poll() is None:
                enc.kill()
                enc.wait()
            raise
        if enc.returncode != 0 or not os.path.isfile(parcial):
            raise ErrorIA("No pude armar el video preparado. " + err[-200:])
        os.replace(parcial, final)
        tramo("armar")(1.0)
        return {"cpu": usado_cpu}
    except OSError as e:
        raise ErrorIA("No pude preparar la imagen: %s" % e)
    finally:
        for d in (cuadros, cuadros + "-rife", cuadros + "-tanda", cuadros + "-grande"):
            shutil.rmtree(d, ignore_errors=True)
        _proxy._borrar(parcial)
