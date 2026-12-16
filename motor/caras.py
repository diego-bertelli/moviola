# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Caras: «Difuminar caras» (efecto de video) y el encuadre «Seguir a la persona» al exportar en otra proporción.

El detector es YuNet (OpenCV Zoo, MIT), un modelo ONNX de 230 KB que corre con ONNX Runtime + DirectML: en cualquier placa
de video con DirectX 12 o en el procesador. Moviola NO baja el modelo: lo pone el instalador, verificado con
SHA-256, en %LOCALAPPDATA%\\Programs\\YuNet.

Corre en el procesador: con un modelo tan chico, pasar cada cuadro a la placa de video cuesta más que el cálculo (medido
en una RX 6500 XT: 10 ms por cuadro en el procesador, 23 ms con DirectML). MOVIOLA_CARAS_GPU=1 lo manda a la placa.

Es una PREPARACIÓN de la exportación, como la IA para la imagen (motor/ia_video.py): el mismo tramo que la entrada del clip
pasa por acá cuadro por cuadro (ffmpeg lo entrega crudo por una tubería, ya con los efectos que cambian el tamaño: rotar,
recortar bordes) y vuelve a ffmpeg, que lo arma en un video aparte casi sin pérdida. El grafo usa ese video.
    - Difuminar: se buscan caras en CADA cuadro. Una cara que el detector pierde un instante sigue tapada un rato
      (`PERSISTE`), y la mancha es un óvalo un poco más grande que la cara.
    - Seguir: primero una pasada rápida (10 cuadros por segundo, imagen chica) para saber dónde está la gente en todo el
      clip; con eso se arma el recorrido de la ventana, quieta si alcanza y, si no, suave (sin sacudones); después se
      recorta cada cuadro.
"""

from __future__ import annotations

import importlib.util
import math
import os
import subprocess
from motor import como_conseguir as _como_conseguir, ONNX_PIP as _ONNX_PIP
from motor import carpeta_programas as _carpeta_programas, EXE as _EXE      # dónde y cómo se llaman los programas en este sistema
from motor import popen as _popen          # atado a Moviola: si se cierra, se cierra
import threading
from fractions import Fraction

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from motor import proxy as _proxy
from motor import SOLO_ARCHIVOS            # FFmpeg solo abre archivos (nada de direcciones de internet)
from motor import gancho_de_prueba as _gancho      # las variables de las pruebas no valen en una copia repartida

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MODELO = "face_detection_yunet_2023mar.onnx"
CARPETA = "YuNet"
ENV = "MOVIOLA_CARAS"                 # solo para las pruebas: ruta del modelo (o de un detector de mentira .py)
LADO = 640                            # el modelo recibe una imagen fija de 640x640
UMBRALES = {"normal": 0.6, "alta": 0.4, "maxima": 0.25}
PERSISTE = 0.4                        # segundos que una cara perdida sigue tapada
TASA_SEGUIR = 10                      # cuadros por segundo de la pasada para seguir a la persona


class ErrorCaras(RuntimeError):
    """Algo que impide buscar caras; el mensaje se le muestra a la persona."""


# ----------------------------------------------------------------- qué hay instalado

def hay_motor():
    from motor import onnx as _onnx         # en el teléfono, ONNX Runtime de Java (motor/onnx.py)
    return _onnx.disponible()


def buscar():
    """Ruta del modelo instalado, o None."""
    env = _gancho(ENV)
    if env is not None:
        return env if os.path.isfile(env) else None
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(raiz, "bin", CARPETA, MODELO)]
    local = _carpeta_programas()
    if local:
        candidatos.insert(0, os.path.join(local, CARPETA, MODELO))
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return None


def falta():
    """Texto para la persona si falta algo para buscar caras, o None."""
    ruta = buscar()
    if ruta and ruta.lower().endswith(".py"):
        return None
    if not hay_motor():
        return ("Falta ONNX Runtime, el motor que busca las caras. Instalá la versión completa de Moviola "
                "(o, si la corrés desde el código: pip install " + _ONNX_PIP + ").")
    if not ruta:
        return "Falta el modelo que encuentra las caras (YuNet). " + _como_conseguir("Caras", MODELO, CARPETA)
    return None


# ----------------------------------------------------------------- el detector

def _nms(cajas, iou=0.3):
    """Saca las cajas repetidas (la que tiene más puntaje gana). cajas: array (n, 5) x0 y0 x1 y1 puntaje."""
    if len(cajas) == 0:
        return cajas
    orden = np.argsort(-cajas[:, 4])
    x0, y0, x1, y1 = cajas[:, 0], cajas[:, 1], cajas[:, 2], cajas[:, 3]
    area = np.maximum(0, x1 - x0) * np.maximum(0, y1 - y0)
    quedan = []
    while orden.size:
        i = orden[0]
        quedan.append(i)
        xx0 = np.maximum(x0[i], x0[orden[1:]])
        yy0 = np.maximum(y0[i], y0[orden[1:]])
        xx1 = np.minimum(x1[i], x1[orden[1:]])
        yy1 = np.minimum(y1[i], y1[orden[1:]])
        inter = np.maximum(0, xx1 - xx0) * np.maximum(0, yy1 - yy0)
        solape = inter / np.maximum(1e-6, area[i] + area[orden[1:]] - inter)
        orden = orden[1:][solape <= iou]
    return cajas[quedan]


class Detector:
    """Busca caras en una imagen RGB (array alto x ancho x 3, uint8). `cpu` dice si terminó usando el procesador."""

    def __init__(self, ruta=None, gpu=None):
        ruta = ruta or buscar()
        if not ruta:
            raise ErrorCaras(falta() or "Falta el modelo de caras.")
        self.cpu = False
        self._falso = None
        if ruta.lower().endswith(".py"):                 # el detector de mentira de las pruebas
            spec = importlib.util.spec_from_file_location("detector_falso", ruta)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self._falso = mod.detectar
            return
        try:
            from motor import onnx as _onnx
            ort = _onnx.cargar()
            if ort is None:
                raise ImportError("onnxruntime")
        except Exception:
            raise ErrorCaras(falta())
        ort.set_default_logger_severity(3)
        opciones = ort.SessionOptions()
        opciones.enable_mem_pattern = False               # DirectML lo pide
        opciones.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        disponibles = ort.get_available_providers()
        if gpu is None:
            gpu = os.environ.get("MOVIOLA_CARAS_GPU") == "1"
        self.sesion = None
        if gpu and "DmlExecutionProvider" in disponibles and not os.environ.get("EDITOR_SIN_GPU"):
            try:
                self.sesion = ort.InferenceSession(ruta, opciones, providers=["DmlExecutionProvider", "CPUExecutionProvider"])
                self.sesion.run(None, {self.sesion.get_inputs()[0].name: np.zeros((1, 3, LADO, LADO), np.float32)})
            except Exception:
                self.sesion = None
        if self.sesion is None:
            self.cpu = True
            try:
                self.sesion = ort.InferenceSession(ruta, opciones, providers=["CPUExecutionProvider"])
            except Exception as e:
                raise ErrorCaras("No pude cargar el modelo de caras: %s" % e)
        self._entrada = self.sesion.get_inputs()[0].name
        self._salidas = [o.name for o in self.sesion.get_outputs()]

    def _pasada(self, img):
        """Una pasada del modelo sobre una imagen PIL de cualquier tamaño (se achica a 640 y se completa con negro)."""
        w, h = img.size
        s = LADO / float(max(w, h))
        if abs(s - 1.0) > 1e-6:
            img = img.resize((max(1, round(w * s)), max(1, round(h * s))), Image.BILINEAR)
        lienzo = np.zeros((LADO, LADO, 3), np.float32)
        a = np.asarray(img, dtype=np.float32)
        lienzo[:a.shape[0], :a.shape[1]] = a[:, :, ::-1]  # el modelo espera BGR, de 0 a 255
        sal = dict(zip(self._salidas, self.sesion.run(None, {self._entrada: lienzo.transpose(2, 0, 1)[None]})))
        todas = []
        for paso in (8, 16, 32):
            cols = LADO // paso
            cls = np.clip(sal["cls_%d" % paso][0, :, 0], 0, 1)
            obj = np.clip(sal["obj_%d" % paso][0, :, 0], 0, 1)
            puntaje = np.sqrt(cls * obj)
            ok = puntaje > 0.2
            if not ok.any():
                continue
            idx = np.nonzero(ok)[0]
            bb = sal["bbox_%d" % paso][0][idx]
            cx = (idx % cols + bb[:, 0]) * paso
            cy = (idx // cols + bb[:, 1]) * paso
            bw = np.exp(bb[:, 2]) * paso
            bh = np.exp(bb[:, 3]) * paso
            todas.append(np.stack([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2, puntaje[idx]], 1) / [s, s, s, s, 1])
        return np.concatenate(todas) if todas else np.zeros((0, 5), np.float32)

    def detectar(self, rgb, umbral=0.6, chicas=False):
        """Lista de caras [x0, y0, x1, y1, puntaje] en píxeles de la imagen. `chicas`: además la recorre en partes de
        640 (encuentra caras lejanas en un video grande, pero tarda varias veces más)."""
        if self._falso is not None:
            return [list(map(float, c)) for c in self._falso(rgb) if c[4] >= umbral]
        img = Image.fromarray(rgb)
        w, h = img.size
        cajas = [self._pasada(img)]
        if chicas and max(w, h) > LADO * 1.5:
            lado = LADO
            while math.ceil(w / (lado * 0.75)) * math.ceil(h / (lado * 0.75)) > 12:
                lado = int(lado * 1.25)
            paso = int(lado * 0.75)
            for y in range(0, max(1, h - lado + paso), paso):
                for x in range(0, max(1, w - lado + paso), paso):
                    x0, y0 = min(x, max(0, w - lado)), min(y, max(0, h - lado))
                    c = self._pasada(img.crop((x0, y0, min(w, x0 + lado), min(h, y0 + lado))))
                    if len(c):
                        c[:, :4] += [x0, y0, x0, y0]
                        cajas.append(c)
        todas = np.concatenate(cajas)
        todas = _nms(todas[todas[:, 4] >= umbral])
        todas[:, [0, 2]] = np.clip(todas[:, [0, 2]], 0, w)
        todas[:, [1, 3]] = np.clip(todas[:, [1, 3]], 0, h)
        return [list(map(float, c)) for c in todas if c[2] - c[0] >= 2 and c[3] - c[1] >= 2]


# ----------------------------------------------------------------- tapar

def _iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / max(1e-6, (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


class Seguidor:
    """Recuerda las caras de los últimos cuadros: una cara que el detector pierde un momento sigue tapada `persiste` cuadros,
    y la mancha sigue moviéndose con la velocidad que traía (una persona que camina no se queda esperando)."""

    def __init__(self, persiste):
        self.persiste = max(1, int(persiste))
        self.pistas = []                                 # {"caja", "vel" (dx, dy por cuadro), "perdida" (cuadros sin verla)}

    def paso(self, cajas):
        usadas = set()
        for p in self.pistas:
            mejor, j = 0.0, None
            for i, c in enumerate(cajas):
                if i in usadas:
                    continue
                v = _iou(p["caja"], c)
                if v > mejor:
                    mejor, j = v, i
            if j is not None and mejor > 0.1:
                c, a = cajas[j], p["caja"]
                n = p["perdida"] + 1
                vel = (((c[0] + c[2]) - (a[0] + a[2])) / 2.0 / n, ((c[1] + c[3]) - (a[1] + a[3])) / 2.0 / n)
                p["vel"] = (0.5 * p["vel"][0] + 0.5 * vel[0], 0.5 * p["vel"][1] + 0.5 * vel[1])
                p["caja"], p["perdida"] = list(c), 0
                usadas.add(j)
            else:
                dx, dy = p["vel"]
                c = p["caja"]
                p["caja"] = [c[0] + dx, c[1] + dy, c[2] + dx, c[3] + dy] + list(c[4:])
                p["perdida"] += 1
        self.pistas = [p for p in self.pistas if p["perdida"] <= self.persiste]
        self.pistas += [{"caja": list(c), "vel": (0.0, 0.0), "perdida": 0} for i, c in enumerate(cajas) if i not in usadas]
        return [p["caja"] for p in self.pistas]


def tapar(img, cajas, forma="difuminar", margen=30.0, ovalo=True, frente=True):
    """Tapa cada caja de `img` (PIL RGB, se modifica) con un óvalo (o un rectángulo) `margen` % más grande que la caja.
    frente: para las caras, la mancha sube un poco más (la frente)."""
    w, h = img.size
    for c in cajas:
        cw, ch = c[2] - c[0], c[3] - c[1]
        mx, my = cw * margen / 200.0, ch * margen / 200.0
        x0, y0 = int(max(0, c[0] - mx)), int(max(0, c[1] - my * (1.15 if frente else 1.0)))
        x1, y1 = int(min(w, math.ceil(c[2] + mx))), int(min(h, math.ceil(c[3] + my)))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        pedazo = img.crop((x0, y0, x1, y1))
        lado = max(x1 - x0, y1 - y0)
        if forma == "tapar":
            nuevo = Image.new("RGB", pedazo.size, (0, 0, 0))
        elif forma == "pixelar":
            celda = max(2, lado // 10)
            chico = pedazo.resize((max(1, pedazo.width // celda), max(1, pedazo.height // celda)), Image.BOX)
            nuevo = chico.resize(pedazo.size, Image.NEAREST)
        else:
            # achicar, difuminar y volver a agrandar: igual de borroso y mucho más rápido que difuminar en grande
            f = max(1, lado // 64)
            chico = pedazo.resize((max(1, pedazo.width // f), max(1, pedazo.height // f)), Image.BOX)
            chico = chico.filter(ImageFilter.GaussianBlur(max(2.0, chico.width / 6.0)))
            nuevo = chico.resize(pedazo.size, Image.BILINEAR)
        if ovalo:
            mascara = Image.new("L", pedazo.size, 0)
            ImageDraw.Draw(mascara).ellipse((0, 0, pedazo.width - 1, pedazo.height - 1), fill=255)
            img.paste(nuevo, (x0, y0), mascara)
        else:
            img.paste(nuevo, (x0, y0))
    return img


# ----------------------------------------------------------------- seguir a la persona

def ventana(ancho, alto, prop):
    """La ventana más grande con proporción `prop` (ancho/alto) que entra en ancho x alto (lados pares)."""
    if ancho / float(alto) > prop:
        return max(2, int(alto * prop / 2) * 2), alto - alto % 2
    return ancho - ancho % 2, max(2, int(ancho / prop / 2) * 2)


def _objetivo(caras, eje, ventana_lado, anterior):
    """Dónde poner el centro de la ventana en un instante, sobre el eje que se mueve (0 = x, 1 = y). Si toda la gente entra
    en la ventana, el centro del grupo; si no, la cara más grande (o la que se venía siguiendo, si es casi tan grande)."""
    if not caras:
        return None
    lo = min(c[eje] for c in caras)
    hi = max(c[eje + 2] for c in caras)
    if hi - lo <= ventana_lado * 0.85:
        return (lo + hi) / 2.0
    area = lambda c: (c[2] - c[0]) * (c[3] - c[1])
    grande = max(caras, key=area)
    if anterior is not None:
        cerca = min(caras, key=lambda c: abs((c[eje] + c[eje + 2]) / 2.0 - anterior))
        if area(cerca) >= 0.6 * area(grande):
            grande = cerca
    return (grande[eje] + grande[eje + 2]) / 2.0


def camino(muestras, tasa, n_cuadros, fps, ancho, alto, vw, vh, foco=(0.5, 0.5)):
    """Recorrido de la ventana vw x vh dentro de ancho x alto: lista de (x, y) de la esquina, uno por cuadro de salida.

    muestras: lista de listas de caras (una por muestra, a `tasa` por segundo), en píxeles de ancho x alto."""
    eje = 0 if vw < ancho else 1
    largo, lado = (ancho, vw) if eje == 0 else (alto, vh)
    fijo = (int(round((ancho - vw) * foco[0])), int(round((alto - vh) * foco[1])))
    if lado >= largo or not muestras:
        return [fijo] * n_cuadros
    obj, ant = [], None
    for caras in muestras:
        o = _objetivo(caras, eje, lado, ant)
        obj.append(o)
        if o is not None:
            ant = o
    if all(o is None for o in obj):
        return [fijo] * n_cuadros
    t = np.array([np.nan if o is None else o for o in obj], float)
    # los huecos (nadie a la vista) se llenan con lo último que se vio, y al principio con lo primero
    validos = np.nonzero(~np.isnan(t))[0]
    t[:validos[0]] = t[validos[0]]
    for i in range(validos[0] + 1, len(t)):
        if np.isnan(t[i]):
            t[i] = t[i - 1]
    # mediana de medio segundo: sin saltos por una detección suelta
    r = max(1, int(tasa * 0.25))
    t = np.array([np.median(t[max(0, i - r):i + r + 1]) for i in range(len(t))])
    centro_min, centro_max = lado / 2.0, largo - lado / 2.0
    if t.max() - t.min() <= lado * 0.4:
        # entra todo en la ventana sin moverla: queda quieta (como un camarógrafo que no necesita paneo)
        c = np.full(len(t), np.clip((t.max() + t.min()) / 2.0, centro_min, centro_max))
    else:
        # zona muerta: la ventana solo se mueve cuando la persona se acerca al borde; después, un suavizado de ~1 s
        zona = lado * 0.15
        c = np.empty(len(t))
        cur = t[0]
        for i, x in enumerate(t):
            if x - cur > zona:
                cur = x - zona
            elif cur - x > zona:
                cur = x + zona
            c[i] = cur
        sigma = max(1.0, tasa * 0.5)
        k = np.arange(-int(3 * sigma), int(3 * sigma) + 1)
        g = np.exp(-0.5 * (k / sigma) ** 2)
        g /= g.sum()
        rel = np.pad(c, (len(k) // 2, len(k) // 2), mode="edge")
        c = np.convolve(rel, g, mode="valid")
        c = np.clip(c, centro_min, centro_max)
    # de las muestras a cada cuadro de salida
    tiempos_m = np.arange(len(c)) / float(tasa)
    tiempos_c = np.arange(n_cuadros) / float(fps)
    cc = np.interp(tiempos_c, tiempos_m, c)
    esquina = np.clip(np.round(cc - lado / 2.0), 0, largo - lado).astype(int)
    if eje == 0:
        return [(int(x), fijo[1]) for x in esquina]
    return [(fijo[0], int(y)) for y in esquina]


# ----------------------------------------------------------------- la preparación de la exportación

def _leer(proc, tam):
    datos = proc.stdout.read(tam)
    return datos if datos and len(datos) == tam else None


def _sacar(prep, vf, cancelar):
    cmd = [_proxy._ffmpeg(), "-v", "error", "-nostdin", "-fflags", "+igndts", "-ss", "%.6f" % prep["ss"], "-t", "%.6f" % prep["t"],
           *SOLO_ARCHIVOS, "-i", prep["ruta"], "-map", "0:%d" % prep["indice"], "-an", "-sn", "-dn",
           "-vf", vf, "-fps_mode", "cfr", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    proc = _popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_SIN_VENTANA)
    errores = []
    threading.Thread(target=lambda: errores.append(proc.stderr.read().decode("utf-8", "replace")), daemon=True).start()
    return proc, errores


def _cerrar(proc):
    if proc is not None and proc.poll() is None:
        proc.kill()
        proc.wait()


def preparar(prep, trabajo, cancelar=None, al_avanzar=None, detector=None, recortador=None):
    """Arma `prep["salida"]` en `trabajo`. prep = {"ruta", "ss", "t", "indice", "prefijo", "fps", "ancho", "alto",
    "difuminar": {"forma", "margen", "sensibilidad", "chicas"} o None, "seguir": {"ancho", "alto", "foco"} o None,
    "fondo": {"fondo", "imagen", "cuanto"} o None (quitar el fondo: motor/fondo.py),
    "objetos": [{"pista", "forma", "margen", "ovalo"}] o None (difuminar objetos seguidos: motor/objetos.py; la pista ya
    en fracciones de ESTA imagen), "s0": el segundo de la fuente del primer cuadro}.
    Cada cuadro: primero el fondo, después las caras y los objetos, y al final el recorte de «seguir».
    Devuelve {"cpu": True si alguna IA usó el procesador, "caras": cuántos cuadros tenían alguna cara}."""
    from motor import fondo as _fondo
    avisar = al_avanzar or (lambda f: None)
    tapa = prep.get("difuminar")
    sigue = prep.get("seguir")
    cambia = prep.get("fondo")
    objs = prep.get("objetos") or []
    det = (detector or Detector()) if (tapa or sigue) else None
    rec = None
    if cambia:
        rec = recortador or _fondo.Recortador()
        rec.reiniciar()                                   # cada clip empieza de cero (el modelo recuerda los cuadros anteriores)
    W, H = int(prep["ancho"]), int(prep["alto"])
    fps = Fraction(str(prep["fps"])).limit_denominator(100000)
    total = max(1, int(round(float(prep["t"]) * fps)))
    atras = _fondo.Fondo(cambia, W, H) if cambia else None
    pre = prep.get("prefijo") or ""
    vf_base = ",".join(x for x in (pre, "fps=%s" % prep["fps"], "scale=%d:%d" % (W, H)) if x)
    final = os.path.join(trabajo, prep["salida"])
    parcial = os.path.join(trabajo, os.path.splitext(prep["salida"])[0] + ".parcial.mkv")
    con_caras = 0
    dec = enc = None
    try:
        recorrido = None
        hecho = 0.0
        if sigue:
            # 1. dónde está la gente, en una pasada rápida e imagen chica
            s = min(1.0, LADO / float(max(W, H)))
            w2, h2 = max(2, int(W * s / 2) * 2), max(2, int(H * s / 2) * 2)
            vf = ",".join(x for x in (pre, "fps=%d" % TASA_SEGUIR, "scale=%d:%d" % (w2, h2)) if x)
            dec, err = _sacar(prep, vf, cancelar)
            muestras = []
            n_m = max(1, int(float(prep["t"]) * TASA_SEGUIR))
            umbral = UMBRALES.get((tapa or {}).get("sensibilidad", "normal"), 0.6)
            while True:
                if cancelar is not None and cancelar.is_set():
                    raise _proxy.Cancelado()
                datos = _leer(dec, w2 * h2 * 3)
                if datos is None:
                    break
                rgb = np.frombuffer(datos, np.uint8).reshape(h2, w2, 3)
                muestras.append([[c[0] / s, c[1] / s, c[2] / s, c[3] / s, c[4]] for c in det.detectar(rgb, umbral)])
                avisar(min(0.3, 0.3 * len(muestras) / n_m))
            dec.wait()
            if dec.returncode != 0 and not muestras:
                raise ErrorCaras("No pude leer el video para buscar a la persona. " + "".join(err)[-200:])
            dec = None
            vw, vh = int(sigue["ancho"]), int(sigue["alto"])
            recorrido = camino(muestras, TASA_SEGUIR, total + 2 * int(fps) + 2, float(fps), W, H, vw, vh, tuple(sigue.get("foco", (0.5, 0.5))))
            hecho = 0.3
        sal_w, sal_h = (int(sigue["ancho"]), int(sigue["alto"])) if sigue else (W, H)
        # 2. cada cuadro: tapar las caras y recortar
        dec, err = _sacar(prep, vf_base, cancelar)
        enc = _popen([_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", "%dx%d" % (sal_w, sal_h), "-framerate", "%d/%d" % (fps.numerator, fps.denominator), "-i", "-",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-pix_fmt", "yuv420p", "-f", "matroska", parcial],
                               stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=_SIN_VENTANA)
        err_enc = []
        threading.Thread(target=lambda: err_enc.append(enc.stderr.read().decode("utf-8", "replace")), daemon=True).start()
        seguidor = Seguidor(PERSISTE * float(fps)) if tapa else None
        umbral = UMBRALES.get((tapa or {}).get("sensibilidad", "normal"), 0.6)
        i = 0
        while True:
            if cancelar is not None and cancelar.is_set():
                raise _proxy.Cancelado()
            datos = _leer(dec, W * H * 3)
            if datos is None:
                break
            if cambia:
                rgb = np.frombuffer(datos, np.uint8).reshape(H, W, 3)
                alfa, frente = rec.paso(rgb)
                datos = _fondo.componer(frente, alfa, atras.detras(rgb)).tobytes()
            if tapa:
                rgb = np.frombuffer(datos, np.uint8).reshape(H, W, 3)
                cajas = seguidor.paso(det.detectar(rgb, umbral, bool(tapa.get("chicas"))))
                if cajas:
                    con_caras += 1
                    img = tapar(Image.fromarray(rgb.copy()), cajas, tapa.get("forma", "difuminar"), float(tapa.get("margen", 30)))
                    datos = img.tobytes()
            if objs:
                from motor import objetos as _obj
                s = float(prep.get("s0", 0.0)) + i / float(fps)
                img = None
                for o in objs:
                    c = _obj.caja_en(o["pista"], s)
                    if c is None:
                        continue
                    if img is None:
                        img = Image.fromarray(np.frombuffer(datos, np.uint8).reshape(H, W, 3).copy())
                    tapar(img, [[c[0] * W, c[1] * H, c[2] * W, c[3] * H]], o.get("forma", "difuminar"), float(o.get("margen", 15)),
                          ovalo=bool(o.get("ovalo")), frente=False)
                if img is not None:
                    datos = img.tobytes()
            if recorrido is not None:
                x, y = recorrido[min(i, len(recorrido) - 1)]
                a = np.frombuffer(datos, np.uint8).reshape(H, W, 3)
                datos = np.ascontiguousarray(a[y:y + sal_h, x:x + sal_w]).tobytes()
            enc.stdin.write(datos)
            i += 1
            if i % 5 == 0:
                avisar(min(0.999, hecho + (1 - hecho) * i / total))
        dec.wait()
        enc.stdin.close()
        enc.wait()
        if i == 0:
            raise ErrorCaras("No pude leer el video para buscar caras. " + "".join(err)[-200:])
        if enc.returncode != 0 or not os.path.isfile(parcial):
            raise ErrorCaras("No pude armar el video con las caras. " + "".join(err_enc)[-200:])
        os.replace(parcial, final)
        avisar(1.0)
        return {"cpu": bool((det and det.cpu) or (rec and rec.cpu)), "caras": con_caras, "cuadros": i}
    except _fondo.ErrorFondo as e:
        raise ErrorCaras(str(e))
    except (OSError, ValueError) as e:
        raise ErrorCaras("No pude buscar las caras: %s" % e)
    finally:
        _cerrar(dec)
        if enc is not None:
            try:
                enc.stdin.close()
            except OSError:
                pass
            _cerrar(enc)
        _proxy._borrar(parcial)


# ----------------------------------------------------------------- ver un cuadro

def marcar(png, umbral=0.6, chicas=False, detector=None):
    """Busca caras en un PNG (bytes) y devuelve (png con cada cara marcada, cuántas encontró)."""
    import io
    det = detector or Detector()
    img = Image.open(io.BytesIO(png)).convert("RGB")
    cajas = det.detectar(np.asarray(img), umbral, chicas)
    d = ImageDraw.Draw(img)
    grosor = max(2, img.width // 300)
    for c in cajas:
        d.rectangle((c[0], c[1], c[2], c[3]), outline=(255, 122, 89), width=grosor)
    salida = io.BytesIO()
    img.save(salida, "PNG")
    return salida.getvalue(), len(cajas)
