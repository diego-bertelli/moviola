# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Objetos: marcar con un clic cualquier cosa del video (una persona, un auto, un cartel) y seguirla por todo el clip.

El modelo es SAM 2.1 Hiera-Tiny (Meta, Apache-2.0), en la exportación ONNX de auiphc (Apache-2.0) que trae la parte de video:
codificador de imagen, decodificador de máscara, codificador de memoria, atención a la memoria y la posición de los punteros.
Versión int8 de pesos (74 MB). Moviola NO baja el modelo: lo pone el instalador, verificado con SHA-256, en
%LOCALAPPDATA%\\Programs\\SAM2\\sam2.1-tiny-w8.

Cómo sigue (el bucle de la ficha del modelo, el de las pruebas DAVIS de su autor):
  1. Cuadro marcado: la imagen + los clics (positivos y negativos) dan la máscara; se guarda como memoria «de condición».
  2. Cada cuadro siguiente: la imagen + un banco fijo de 7 memorias (la de condición y las 6 más recientes) + 16 punteros
     del objeto dan la máscara nueva, sin clics. El modelo sabe cuándo el objeto no está (tapado o fuera de cuadro) y lo
     vuelve a encontrar cuando reaparece.
  3. Para atrás: lo mismo desde el cuadro marcado hacia el principio del clip, con la misma memoria de condición.

Es lento en el procesador (unos 3,6 s por cuadro analizado, medido): por eso se analizan pocos cuadros por segundo
(`tasa`) y entre uno y otro la caja del objeto se interpola. MOVIOLA_SAM2_GPU=1 lo manda a la placa (DirectML).

Lo que queda guardado de un objeto es su «pista»: [[s, x0, y0, x1, y1], ...] con s en SEGUNDOS DE LA FUENTE y la caja en
fracciones (0 a 1) del cuadro de la fuente; [s] solo cuando en ese cuadro no está. Así, como las claves (motor/claves.py),
no se corre al cortar, recortar o cambiar la velocidad del clip.
"""

from __future__ import annotations

import importlib.util
import json
import math
import os

import numpy as np
from PIL import Image

from motor import como_conseguir as _como_conseguir, ONNX_PIP as _ONNX_PIP
from motor import carpeta_programas as _carpeta_programas, EXE as _EXE      # dónde y cómo se llaman los programas en este sistema
from motor import proxy as _proxy
from motor import OPCIONES_SOLO_ARCHIVOS
from motor import gancho_de_prueba as _gancho      # las variables de las pruebas no valen en una copia repartida

CARPETA = "SAM2"
VERSION = "sam2.1-tiny-w8"
ARCHIVOS = ("vision_encoder.onnx", "mask_decoder.onnx", "memory_encoder.onnx", "memory_attention.onnx", "pointer_tpos.onnx",
            "constants.json")
ENV = "MOVIOLA_SAM2"                  # solo para las pruebas: carpeta del modelo (o un rastreador de mentira .py)
LADO = 1024                           # el modelo mira la imagen llevada a 1024 x 1024
LADO_LECTURA = 1024                   # los cuadros se leen con el lado más largo hasta acá (no hace falta más)
MEMORIAS, PUNTEROS = 7, 16
TASAS = (1, 2, 3, 5, 10)              # cuadros analizados por segundo que se pueden elegir
TASA_DEFECTO = 3
TROZO = 40                            # cuadros que se leen de una vez al ir para atrás


class ErrorObjetos(RuntimeError):
    """Algo que impide marcar o seguir un objeto; el mensaje se le muestra a la persona."""


# ----------------------------------------------------------------- qué hay instalado

def hay_motor():
    try:
        import onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def buscar():
    """Carpeta del modelo instalado (o el .py de mentira), o None."""
    env = _gancho(ENV)
    if env is not None:
        if env.lower().endswith(".py"):
            return env if os.path.isfile(env) else None
        return env if all(os.path.isfile(os.path.join(env, a)) for a in ARCHIVOS) else None
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(raiz, "bin", CARPETA, VERSION)]
    local = _carpeta_programas()
    if local:
        candidatos.insert(0, os.path.join(local, CARPETA, VERSION))
    for c in candidatos:
        if all(os.path.isfile(os.path.join(c, a)) for a in ARCHIVOS):
            return c
    return None


def falta():
    """Texto para la persona si falta algo para seguir objetos, o None."""
    ruta = buscar()
    if ruta and ruta.lower().endswith(".py"):
        return None
    if not hay_motor():
        return ("Falta ONNX Runtime, el motor que sigue los objetos. Instalá la versión completa de Moviola "
                "(o, si la corrés desde el código: pip install " + _ONNX_PIP + ").")
    if not ruta:
        return ("Falta el modelo que sigue los objetos (SAM 2). "
                + _como_conseguir("Seguir objetos", "sus archivos", os.path.join(CARPETA, VERSION)))
    return None


# ----------------------------------------------------------------- el modelo

class Rastreador:
    """Sigue UN objeto. `empezar(rgb, puntos)` lo marca en un cuadro y `siguiente(rgb)` lo busca en el que sigue; los dos
    devuelven (máscara alto x ancho de bool, está). `volver_a_la_marca()` olvida lo recorrido y deja solo la marca (para
    seguir para el otro lado). puntos: [(x, y, positivo)] en píxeles del cuadro. `cpu`: si corrió en el procesador."""

    def __init__(self, ruta=None, gpu=None):
        ruta = ruta or buscar()
        if not ruta:
            raise ErrorObjetos(falta() or "Falta el modelo para seguir objetos.")
        self.cpu = True
        self._falso = None
        if ruta.lower().endswith(".py"):                 # el de mentira de las pruebas
            spec = importlib.util.spec_from_file_location("objetos_falso", ruta)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self._falso = mod.Rastreador()
            return
        try:
            import onnxruntime as ort
        except Exception:
            raise ErrorObjetos(falta())
        ort.set_default_logger_severity(3)
        try:
            with open(os.path.join(ruta, "constants.json"), encoding="utf-8") as f:
                c = json.load(f)
            self._media = np.array(c["image_mean"], np.float32)
            self._desvio = np.array(c["image_std"], np.float32)
            self._tpos = np.array(c["memory_temporal_positional_encoding"], np.float32)
        except (OSError, ValueError, KeyError) as e:
            raise ErrorObjetos("El modelo para seguir objetos está incompleto: %s" % e)
        if gpu is None:
            gpu = os.environ.get("MOVIOLA_SAM2_GPU") == "1" and not os.environ.get("EDITOR_SIN_GPU")
        proveedores = ["CPUExecutionProvider"]
        if gpu and "DmlExecutionProvider" in ort.get_available_providers():
            proveedores.insert(0, "DmlExecutionProvider")
        opciones = ort.SessionOptions()
        opciones.enable_mem_pattern = False
        opciones.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        try:
            self._s = {g: ort.InferenceSession(os.path.join(ruta, g + ".onnx"), opciones, providers=proveedores)
                       for g in ("vision_encoder", "mask_decoder", "memory_encoder", "memory_attention", "pointer_tpos")}
        except Exception as e:
            raise ErrorObjetos("No pude abrir el modelo para seguir objetos: %s" % e)
        self.cpu = self._s["vision_encoder"].get_providers()[0] == "CPUExecutionProvider"
        self._marca = None
        self._recientes = []
        self._n = 0

    def _correr(self, g, **kw):
        s = self._s[g]
        return dict(zip([o.name for o in s.get_outputs()], s.run(None, kw)))

    def _codificar(self, rgb):
        a = np.asarray(Image.fromarray(rgb).resize((LADO, LADO), Image.BILINEAR), np.float32) / 255.0
        return self._correr("vision_encoder", pixel_values=((a - self._media) / self._desvio).transpose(2, 0, 1)[None].copy())

    @staticmethod
    def _plano(x):
        return np.ascontiguousarray(x.reshape(x.shape[1], -1).T.reshape(-1, 1, x.shape[1]))

    def _mascara(self, d, h, w):
        """La máscara de 1024 x 1024 llevada al tamaño del cuadro (bilineal, umbral 0) y si el objeto está."""
        esta = float(np.asarray(d["object_score_logits"]).ravel()[0]) > 0
        if not esta:
            return np.zeros((h, w), bool), False
        m = Image.fromarray(np.asarray(d["high_res_mask"])[0, 0].astype(np.float32), mode="F").resize((w, h), Image.BILINEAR)
        mascara = np.asarray(m) > 0
        return mascara, bool(mascara.any())

    def _memoria(self, e, d, binarizar):
        m = self._correr("memory_encoder", feats2=e["feats2"], high_res_mask=d["high_res_mask"],
                         object_score_logits=np.asarray(d["object_score_logits"]).reshape(1, 1),
                         binarize=np.array(1.0 if binarizar else 0.0, np.float32))
        return {"n": self._n, "tokens": m["memory_tokens"], "pos": m["memory_pos"], "ptr": np.asarray(d["object_pointer"]).reshape(-1)}

    def empezar(self, rgb, puntos):
        if self._falso is not None:
            return self._falso.empezar(rgb, puntos)
        h, w = rgb.shape[:2]
        if not puntos:
            raise ErrorObjetos("Hacé clic sobre el objeto.")
        e = self._codificar(rgb)
        coords = np.array([[[[x * LADO / w, y * LADO / h] for x, y, _ in puntos]]], np.float32)
        etiquetas = np.array([[[1 if p else 0 for _, _, p in puntos]]], np.int32)
        d = self._correr("mask_decoder", feats0=e["feats0"], feats1=e["feats1"], feats2_cond=e["feats2_no_mem"],
                         input_points=coords, input_labels=etiquetas)
        self._n = 0
        self._marca = self._memoria(e, d, True)
        self._recientes = []
        return self._mascara(d, h, w)

    def volver_a_la_marca(self):
        if self._falso is not None:
            return self._falso.volver_a_la_marca()
        self._n = 0
        self._recientes = []

    def siguiente(self, rgb):
        if self._falso is not None:
            return self._falso.siguiente(rgb)
        if self._marca is None:
            raise ErrorObjetos("Primero hay que marcar el objeto.")
        h, w = rgb.shape[:2]
        self._n += 1
        t = self._n
        e = self._codificar(rgb)
        marca, rec = self._marca, self._recientes[::-1]
        cuadros = [(marca, MEMORIAS - 1)] + [(x, min(max(t - x["n"], 1), MEMORIAS - 1) - 1) for x in rec[:MEMORIAS - 1]]
        cuadros += [(marca, MEMORIAS - 1)] * (MEMORIAS - len(cuadros))
        punteros = [marca] + rec[:PUNTEROS - 1]
        punteros += [marca] * (PUNTEROS - len(punteros))
        den = PUNTEROS - 1
        pp = self._correr("pointer_tpos", normalized_diffs=np.array([abs(t - p["n"]) / den for p in punteros], np.float32))["pointer_pos"]
        mem = [c["tokens"] for c, _ in cuadros] + [p["ptr"].reshape(4, 1, 64) for p in punteros]
        pos = [c["pos"] + self._tpos[k] for c, k in cuadros] + [np.repeat(pp[k][None, None], 4, 0) for k in range(PUNTEROS)]
        cf = self._correr("memory_attention", current_vision_features=self._plano(e["feats2"]),
                          current_vision_position_embeddings=self._plano(e["vision_pos_embed"]),
                          memory=np.concatenate(mem), memory_pos=np.concatenate(pos))["conditioned_feats"]
        d = self._correr("mask_decoder", feats0=e["feats0"], feats1=e["feats1"], feats2_cond=cf,
                         input_points=np.zeros((1, 1, 1, 2), np.float32), input_labels=np.full((1, 1, 1), -1, np.int32))
        self._recientes = (self._recientes + [self._memoria(e, d, False)])[-(PUNTEROS - 1):]
        return self._mascara(d, h, w)


def caja(mascara):
    """La caja de una máscara en fracciones del cuadro: [x0, y0, x1, y1], o None si está vacía."""
    filas, cols = np.any(mascara, axis=1), np.any(mascara, axis=0)
    if not filas.any():
        return None
    h, w = mascara.shape
    y0, y1 = np.argmax(filas), h - np.argmax(filas[::-1])
    x0, x1 = np.argmax(cols), w - np.argmax(cols[::-1])
    return [round(x0 / w, 5), round(y0 / h, 5), round(x1 / w, 5), round(y1 / h, 5)]


# ----------------------------------------------------------------- leer los cuadros

def _tam_lectura(ancho, alto):
    s = min(1.0, LADO_LECTURA / float(max(ancho, alto)))
    return max(2, int(ancho * s / 2) * 2), max(2, int(alto * s / 2) * 2)


def _leer_tramo(fuente, desde, hasta, tasa, cancelar):
    """Lo mismo que `_cuadros_del_tramo`, todo junto en una lista (para tramos cortos)."""
    return list(_cuadros_del_tramo(fuente, desde, hasta, tasa, cancelar))


def _cuadros_del_tramo(fuente, desde, hasta, tasa, cancelar):
    """Va entregando de a uno (sin juntarlos en memoria: un cuadro mide hasta 1,8 MB) los cuadros de la fuente en desde, desde + 1/tasa, ... (sin pasar de hasta): [(segundo, rgb)]. De cada uno de esos
    tiempos se toma el cuadro REAL más cercano (por su marca de tiempo: el filtro fps de ffmpeg elige otro, uno o dos
    cuadros corrido). fuente = {"ruta", "indice", "ancho", "alto", "cero"}: ancho y alto los que se ven (píxeles
    cuadrados), cero el segundo del contenedor que es el cero de la fuente (su primer cuadro). Opcional "giro": la rotación
    que el archivo pide al mostrarlo (la de los celulares, como la da ffprobe: -90 = girar a la derecha)."""
    import av
    w, h = _tam_lectura(fuente["ancho"], fuente["alto"])
    vueltas = (int(round(float(fuente.get("giro") or 0) / 90.0))) % 4      # para np.rot90 (al revés de las agujas)
    lw, lh = (h, w) if vueltas % 2 else (w, h)                              # se lee derecho y después se gira
    metas = []
    k = 0
    while desde + k / float(tasa) <= hasta + 1e-6:
        metas.append(desde + k / float(tasa))
        k += 1
    if not metas:
        return
    cero = float(fuente.get("cero") or 0.0)
    out = [0]                                             # cuantos se entregaron
    try:
        cont = av.open(fuente["ruta"], options=OPCIONES_SOLO_ARCHIVOS)     # una lista de reproduccion no puede pedir direcciones de internet
    except Exception as e:
        raise ErrorObjetos("No pude abrir el video para seguir el objeto: %s" % e)
    try:
        st = next((x for x in cont.streams.video if x.index == fuente["indice"]), None) or cont.streams.video[0]
        st.thread_type = "AUTO"
        try:
            cont.seek(int(max(0.0, metas[0] + cero - 1.0) / st.time_base), stream=st, backward=True)
        except Exception:
            cont.seek(0)
        previo = None                                     # (segundo, cuadro)
        i = 0

        def tomar(par):
            a = par[1].to_ndarray(width=lw, height=lh, format="rgb24")
            out[0] += 1
            return metas[out[0] - 1], (np.ascontiguousarray(np.rot90(a, vueltas)) if vueltas else a)

        for cuadro in cont.decode(st):
            if cancelar is not None and cancelar.is_set():
                raise _proxy.Cancelado()
            if cuadro.time is None:
                continue
            s = float(cuadro.time) - cero
            actual = (s, cuadro)
            while i < len(metas) and s >= metas[i] - 1e-6:
                elegido = previo if previo is not None and metas[i] - previo[0] < s - metas[i] else actual
                yield tomar(elegido)
                i += 1
            if i >= len(metas):
                break
            previo = actual
        if i < len(metas) and previo is not None and metas[i] - previo[0] < 0.5:
            yield tomar(previo)                            # el último cuadro del archivo
    except _proxy.Cancelado:
        raise
    except Exception as e:
        if not out[0]:
            raise ErrorObjetos("No pude leer el video para seguir el objeto: %s" % e)
    finally:
        cont.close()


def leer_cuadro(fuente, s):
    """Un cuadro (rgb) de la fuente en el segundo s, al tamaño de lectura."""
    cuadros = _leer_tramo(fuente, s, s, 1, None)
    if not cuadros:
        raise ErrorObjetos("No pude leer ese cuadro del video.")
    return cuadros[0][1]


def seguir(fuente, s0, puntos, desde, hasta, tasa=TASA_DEFECTO, rastreador=None, cancelar=None, al_avanzar=None):
    """Marca el objeto en el segundo s0 de la fuente con `puntos` ([(x, y, positivo)] en fracciones del cuadro) y lo sigue
    para adelante hasta `hasta` y para atrás hasta `desde` (segundos de la fuente), `tasa` cuadros por segundo.
    Devuelve la pista: [[s, x0, y0, x1, y1] | [s]], en orden."""
    if tasa not in TASAS:
        raise ErrorObjetos("Esa cantidad de cuadros por segundo no se puede elegir.")
    if not desde - 1e-6 <= s0 <= hasta + 1e-6:
        raise ErrorObjetos("La marca tiene que estar dentro del clip.")
    r = rastreador or Rastreador()
    avisar = al_avanzar or (lambda f: None)
    total = max(1, int(math.ceil((hasta - desde) * tasa)) + 1)
    hechos = [0]

    def uno(s, mascara, esta):
        hechos[0] += 1
        avisar(min(0.999, hechos[0] / float(total)))
        c = caja(mascara) if esta else None
        return [round(s, 4)] + c if c else [round(s, 4)]

    primero = leer_cuadro(fuente, s0)
    h, w = primero.shape[:2]
    pts = [(float(x) * w, float(y) * h, bool(p)) for x, y, p in puntos]
    pista = [uno(s0, *r.empezar(primero, pts))]
    # para adelante: de a un cuadro, a medida que se leen (en orden); en memoria hay uno solo
    for s, rgb in _cuadros_del_tramo(fuente, s0 + 1.0 / tasa, hasta, tasa, cancelar):
        if cancelar is not None and cancelar.is_set():
            raise _proxy.Cancelado()
        if s > hasta + 1e-6:
            break
        pista.append(uno(s, *r.siguiente(rgb)))
    # para atrás: de a trozos, cada trozo leído y recorrido al revés
    r.volver_a_la_marca()
    fin = s0
    while fin - desde > 0.5 / tasa:
        ini = max(desde, fin - TROZO / float(tasa))
        n = int(round((fin - ini) * tasa))
        if n < 1:
            break
        ini = fin - n / float(tasa)
        cuadros = _leer_tramo(fuente, ini, fin - 0.5 / tasa, tasa, cancelar)[:n]
        for s, rgb in reversed(cuadros):
            if cancelar is not None and cancelar.is_set():
                raise _proxy.Cancelado()
            if s < desde - 1e-6:
                continue
            pista.append(uno(s, *r.siguiente(rgb)))
        fin = ini
    pista.sort(key=lambda x: x[0])
    avisar(1.0)
    return pista


def probar(fuente, s, puntos, rastreador=None):
    """Para ver la marca antes de seguir: la máscara del objeto en el segundo s de la fuente con esos clics (fracciones del
    cuadro). Devuelve (png de la máscara en blanco y transparente, caja)."""
    import io
    r = rastreador or Rastreador()
    rgb = leer_cuadro(fuente, s)
    h, w = rgb.shape[:2]
    mascara, esta = r.empezar(rgb, [(float(x) * w, float(y) * h, bool(p)) for x, y, p in puntos])
    alfa = (mascara.astype(np.uint8) * 255)
    img = Image.new("RGBA", (w, h), (255, 109, 90, 0))
    img.putalpha(Image.fromarray(alfa, "L").point(lambda v: 150 if v else 0))
    salida = io.BytesIO()
    img.save(salida, "PNG")
    return salida.getvalue(), (caja(mascara) if esta else None)


# ----------------------------------------------------------------- usar la pista

def caja_en(pista, s):
    """La caja del objeto en el segundo s de la fuente (fracciones), o None si ahí no está. Entre dos cuadros analizados
    con el objeto, la caja se interpola; si el más cercano no lo tiene, no está."""
    if not pista:
        return None
    lo, hi = 0, len(pista)
    while lo < hi:
        m = (lo + hi) // 2
        if pista[m][0] < s:
            lo = m + 1
        else:
            hi = m
    if lo == 0:
        p = pista[0]
        return list(p[1:]) if len(p) == 5 and s >= p[0] - 0.5 else None
    if lo >= len(pista):
        p = pista[-1]
        return list(p[1:]) if len(p) == 5 and s <= p[0] + 0.5 else None
    a, b = pista[lo - 1], pista[lo]
    cerca = a if s - a[0] <= b[0] - s else b
    if len(cerca) < 5:
        return None
    if len(a) < 5 or len(b) < 5 or b[0] - a[0] < 1e-9:
        return list(cerca[1:])
    f = (s - a[0]) / (b[0] - a[0])
    return [a[k] + (b[k] - a[k]) * f for k in range(1, 5)]


def limpiar_pista(pista):
    """Valida una pista (de un proyecto guardado o de la interfaz) y la devuelve ordenada. Error si algo no sirve."""
    if not isinstance(pista, list) or len(pista) > 200000:
        raise ErrorObjetos("La pista del objeto no es válida.")
    out = []
    for p in pista:
        if not isinstance(p, list) or len(p) not in (1, 5) or not all(
                isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in p):
            raise ErrorObjetos("La pista del objeto no es válida.")
        if p[0] < 0 or (len(p) == 5 and not (0 <= p[1] <= p[3] <= 1 and 0 <= p[2] <= p[4] <= 1)):
            raise ErrorObjetos("La pista del objeto no es válida.")
        out.append([float(x) for x in p])
    out.sort(key=lambda x: x[0])
    return out
