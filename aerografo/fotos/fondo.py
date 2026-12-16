# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Quitar el fondo: devuelve una máscara (0 = fondo, 255 = lo que se queda) con uno de dos modelos que corren con ONNX Runtime.

  - "persona": RobustVideoMatting MobileNetV3 (Peter Lin y otros, GPL-3.0), 15 MB. Está hecho para PERSONAS y para video: con
    una foto suelta se le pasa la misma imagen varias veces para que el borde se asiente. Lo instala Moviola en
    %LOCALAPPDATA%\\Programs\\RVM (o bin\\RVM de este programa).
  - "general": U²-Net (Xuebin Qin y otros, Apache-2.0), 176 MB, el que usa rembg. Recorta el objeto, animal o persona
    principal de la foto. Está en %LOCALAPPDATA%\\Programs\\U2Net. Lo bajó Diego con permiso (2026-12-09) de
    github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx; se verifica su SHA-256 antes de usarlo.
    U²-Net mira la foto a 320×320, así que el borde sale grueso: se afina con un filtro guiado por la propia foto.

La máscara se calcula sobre una copia de hasta LADO_MASCARA píxeles; al usarla se estira al tamaño que haga falta.
"""

import hashlib
import os

import numpy as np
from PIL import Image
from motor import carpeta_programas, gancho_de_prueba, es_android, como_conseguir

MODELOS = {
    "persona": {"archivo": "rvm_mobilenetv3_fp32.onnx", "carpeta": "RVM", "env": "AEROGRAFO_FONDO", "nombre": "RobustVideoMatting"},
    "general": {"archivo": "u2net.onnx", "carpeta": "U2Net", "env": "AEROGRAFO_FONDO_GENERAL", "nombre": "U²-Net",
                "sha256": "8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491", "tam": 175997641},
}
ENV = MODELOS["persona"]["env"]       # solo para las pruebas: ruta del modelo (o de uno de mentira .py con `alfa(rgb)`)
LADO_MASCARA = 2048
LADO_CHICO = 512                  # RVM mira la imagen achicada hasta este lado
PASADAS = 4                       # RVM
LADO_U2NET = 320
_verificados = set()


class ErrorFondo(RuntimeError):
    pass


def _datos(modelo):
    if modelo not in MODELOS:
        raise ErrorFondo("No conozco ese modelo para quitar el fondo.")
    return MODELOS[modelo]


def buscar(modelo="persona"):
    """Ruta del modelo instalado, o None."""
    d = _datos(modelo)
    env = gancho_de_prueba(d["env"])
    if env:
        return env if os.path.isfile(env) else None
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for c in (os.path.join(carpeta_programas(), d["carpeta"], d["archivo"]), os.path.join(aqui, "bin", d["carpeta"], d["archivo"])):
        if os.path.isfile(c):
            return c
    return None


def hay_motor():
    from motor import onnx as _onnx         # en el teléfono, ONNX Runtime de Java (motor/onnx.py)
    return _onnx.disponible()


def falta(modelo="persona"):
    """Texto para la persona si falta algo para usar ese modelo, o None si está todo."""
    d = _datos(modelo)
    ruta = buscar(modelo)
    if ruta and ruta.lower().endswith(".py"):
        return None
    if not hay_motor():
        return "Falta ONNX Runtime, el motor de la inteligencia artificial (pip install onnxruntime)."
    if not ruta:
        if es_android():
            return "Falta el modelo %s. " % d["nombre"] + como_conseguir(d["nombre"], d["archivo"], d["carpeta"])
        return "Falta el modelo %s (%s) en %s." % (d["nombre"], d["archivo"], os.path.join(carpeta_programas(), d["carpeta"]))
    return None


def disponibles():
    """{'persona': None|texto, 'general': None|texto}: None quiere decir que se puede usar."""
    return {m: falta(m) for m in MODELOS}


def _verificar(modelo, ruta):
    """Comprueba el tamaño y el SHA-256 de un modelo bajado de internet, una vez por programa."""
    d = MODELOS[modelo]
    if "sha256" not in d or ruta in _verificados or gancho_de_prueba(d["env"]):
        return
    if os.path.getsize(ruta) != d["tam"]:
        raise ErrorFondo("El modelo %s no tiene el tamaño esperado: bajalo de nuevo." % d["nombre"])
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            h.update(trozo)
    if h.hexdigest() != d["sha256"]:
        raise ErrorFondo("El modelo %s no pasó la verificación (SHA-256): no se usa. Bajalo de nuevo." % d["nombre"])
    _verificados.add(ruta)


def _sesion(ruta, gpu):
    from motor import onnx as _onnx
    ort = _onnx.cargar()
    if ort is None:
        raise ImportError("onnxruntime")
    ort.set_default_logger_severity(3)
    opciones = ort.SessionOptions()
    opciones.enable_mem_pattern = False               # DirectML lo pide
    opciones.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    proveedores = ["CPUExecutionProvider"]
    if gpu and "DmlExecutionProvider" in ort.get_available_providers():
        proveedores.insert(0, "DmlExecutionProvider")
    try:
        return ort.InferenceSession(ruta, opciones, providers=proveedores)
    except Exception as e:
        raise ErrorFondo("No pude abrir el modelo para quitar el fondo: %s" % e)


# ------------------------------------------------------------------------------------------------ filtro guiado
def _caja(a, r):
    """Promedio de cada píxel con sus vecinos a distancia r (ventana de (2r+1)²), con sumas acumuladas."""
    h, w = a.shape
    p = np.pad(a, ((r + 1, r), (r + 1, r)), mode="edge").astype(np.float64)
    c = p.cumsum(axis=0).cumsum(axis=1)
    n = 2 * r + 1
    s = c[n:n + h, n:n + w] - c[:h, n:n + w] - c[n:n + h, :w] + c[:h, :w]
    return (s / (n * n)).astype(np.float32)


def guiado(guia, mascara, r, eps):
    """Filtro guiado (He, Sun y Tang): lleva los bordes de la máscara a los bordes de la foto. guia y mascara van de 0 a 1."""
    mi, mp = _caja(guia, r), _caja(mascara, r)
    cov = _caja(guia * mascara, r) - mi * mp
    var = _caja(guia * guia, r) - mi * mi
    a = cov / (var + eps)
    b = mp - a * mi
    return np.clip(_caja(a, r) * guia + _caja(b, r), 0.0, 1.0)


# ------------------------------------------------------------------------------------------------ los modelos
def _con_rvm(s, arr):
    alto, ancho = arr.shape[:2]
    razon = np.array([min(1.0, LADO_CHICO / float(max(alto, ancho)))], np.float32)
    src = (arr.astype(np.float32) * (1.0 / 255.0)).transpose(2, 0, 1)[None]
    cero = np.zeros((1, 1, 1, 1), np.float32)
    rec = [cero, cero, cero, cero]
    pha = None
    for _ in range(PASADAS):
        _, pha, *rec = s.run(None, {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3], "downsample_ratio": razon})
    return np.clip(pha[0, 0], 0.0, 1.0)


def _con_u2net(s, arr):
    alto, ancho = arr.shape[:2]
    chica = np.asarray(Image.fromarray(arr).resize((LADO_U2NET, LADO_U2NET), Image.Resampling.LANCZOS), np.float32)
    chica = chica / max(float(chica.max()), 1e-6)
    chica = (chica - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    pred = s.run(None, {s.get_inputs()[0].name: chica.transpose(2, 0, 1)[None].astype(np.float32)})[0][0, 0]
    pred = (pred - pred.min()) / max(float(pred.max() - pred.min()), 1e-6)
    grande = np.asarray(Image.fromarray(np.uint8(pred * 255.0 + 0.5)).resize((ancho, alto), Image.Resampling.BICUBIC), np.float32) / 255.0
    guia = np.asarray(Image.fromarray(arr).convert("L"), np.float32) / 255.0
    return guiado(guia, grande, max(4, int(max(alto, ancho) / 160)), 1e-3)


def mascara(img, modelo="persona", gpu=None, cancelar=None):
    """PIL RGB/RGBA → array uint8 (alto × ancho) con la máscara, de hasta LADO_MASCARA píxeles de lado."""
    problema = falta(modelo)
    if problema:
        raise ErrorFondo(problema)
    ruta = buscar(modelo)
    rgb = img.convert("RGB")
    if max(rgb.size) > LADO_MASCARA:
        rgb = rgb.copy()
        rgb.thumbnail((LADO_MASCARA, LADO_MASCARA), Image.Resampling.LANCZOS)
    arr = np.asarray(rgb)
    if cancelar is not None and cancelar():
        raise ErrorFondo("Cancelado.")
    if ruta.lower().endswith(".py"):                  # el de mentira de las pruebas
        import importlib.util
        spec = importlib.util.spec_from_file_location("fondo_falso", ruta)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        alfa = np.clip(np.asarray(mod.alfa(arr), np.float32), 0.0, 1.0)
    else:
        _verificar(modelo, ruta)
        if gpu is None:
            gpu = os.environ.get("AEROGRAFO_GPU") == "1"
        s = _sesion(ruta, gpu)
        alfa = _con_rvm(s, arr) if modelo == "persona" else _con_u2net(s, arr)
    return np.uint8(alfa * 255.0 + 0.5)
