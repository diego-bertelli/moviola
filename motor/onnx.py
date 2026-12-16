# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""ONNX Runtime para los módulos de inteligencia artificial, en la computadora y en el teléfono.

En la computadora es el paquete `onnxruntime` de Python, tal cual. En el teléfono ese paquete no existe (no hay versión para
Android), pero sí la biblioteca de Java (onnxruntime-android): la app la trae y Onnx.java la ofrece por el puente de Chaquopy.
`cargar()` devuelve, en el teléfono, un objeto con los mismos nombres que usan los módulos (SessionOptions, InferenceSession,
GraphOptimizationLevel, ExecutionMode, get_available_providers), así que motor/caras.py, fondo.py, objetos.py, separar.py y los
del modo Fotos no cambian su lógica: solo piden ONNX Runtime por acá.

Por el puente cruzan bloques de bytes: cada arreglo de numpy va con su forma y su tipo, y vuelve igual.
"""

from __future__ import annotations

import json
import threading

from motor import es_android

CLASE = "io.github.diegobertelli.moviola.Onnx"

# Para las pruebas: un objeto con los métodos estáticos de Onnx.java (abrir, describir, correr, cerrar, version). En la app es
# None y se usa la clase de Java de verdad.
puente = None

_TIPOS = ("float32", "float64", "float16", "int8", "uint8", "int16", "int32", "int64", "bool")


def _clase():
    if puente is not None:
        return puente
    from java import jclass                    # solo existe dentro de la app de Android
    return jclass(CLASE)


def cargar():
    """El ONNX Runtime de este sistema, o None si no hay."""
    if not es_android():
        try:
            import onnxruntime
            return onnxruntime
        except Exception:
            return None
    try:
        _clase()
    except Exception:
        return None
    return _MODULO


def disponible():
    return cargar() is not None


def version():
    """La versión, para «Acerca de» (o "")."""
    ort = cargar()
    if ort is None:
        return ""
    if ort is _MODULO:
        try:
            return str(_clase().version())
        except Exception:
            return ""
    return getattr(ort, "__version__", "")


# ------------------------------------------------------------------------- el teléfono

class _Nodo:
    """Lo que devuelven get_inputs() y get_outputs(): nombre, forma (None donde el modelo no la fija) y tipo."""

    def __init__(self, d):
        self.name = str(d["nombre"])
        self.shape = [None if int(x) < 0 else int(x) for x in d.get("forma") or []]
        self.type = "tensor(%s)" % _NOMBRE_ONNX.get(d.get("tipo") or "", d.get("tipo") or "?")


_NOMBRE_ONNX = {"float32": "float", "float64": "double"}


class _Opciones:
    """SessionOptions: solo lo que usan los módulos de Moviola. Lo demás se acepta y no hace nada."""

    def __init__(self):
        self.graph_optimization_level = 99
        self.execution_mode = 0
        self.enable_mem_pattern = True
        self.intra_op_num_threads = 0
        self.inter_op_num_threads = 0
        self.log_severity_level = 2


class _Sesion:
    def __init__(self, ruta, sess_options=None, providers=None, **_):
        o = sess_options or _Opciones()
        nivel = int(getattr(o, "graph_optimization_level", 99))
        secuencial = int(getattr(o, "execution_mode", 0)) == 0
        hilos = int(getattr(o, "intra_op_num_threads", 0) or 0)
        patron = bool(getattr(o, "enable_mem_pattern", True))
        try:
            self._id = int(_clase().abrir(str(ruta), nivel, secuencial, hilos, patron))
            d = json.loads(str(_clase().describir(self._id)))
        except Exception as e:
            raise RuntimeError("ONNX Runtime no pudo abrir el modelo %s: %s" % (ruta, _mensaje(e)))
        self._entradas = [_Nodo(x) for x in d["entradas"]]
        self._salidas = [_Nodo(x) for x in d["salidas"]]
        self._cerrada = False
        self._candado = threading.Lock()

    def get_inputs(self):
        return list(self._entradas)

    def get_outputs(self):
        return list(self._salidas)

    def get_providers(self):
        return ["CPUExecutionProvider"]

    def run(self, output_names, input_feed, run_options=None):
        import numpy as np
        nombres, datos, formas, tipos = [], [], [], []
        for nombre, valor in input_feed.items():
            a = np.ascontiguousarray(valor)
            tipo = a.dtype.name
            if tipo not in _TIPOS:
                raise TypeError("ONNX Runtime del teléfono: la entrada %s es de un tipo que no se puede pasar: %s" % (nombre, tipo))
            if not a.dtype.isnative:
                a = a.astype(a.dtype.newbyteorder("="))
            nombres.append(str(nombre))
            datos.append(a.tobytes())
            formas.append([int(x) for x in a.shape])
            tipos.append(tipo)
        pedidas = [str(n) for n in (output_names or [])]
        try:
            r = _clase().correr(self._id, nombres, datos, formas, tipos, pedidas)
        except Exception as e:
            raise RuntimeError("ONNX Runtime: %s" % _mensaje(e))
        salida = []
        for bloque, forma, tipo in zip(r.datos, r.formas, r.tipos):
            tipo = str(tipo)
            if tipo not in _TIPOS:
                raise TypeError("ONNX Runtime del teléfono: una salida es de un tipo que no se puede leer: %s" % tipo)
            forma = tuple(int(x) for x in forma)
            salida.append(np.frombuffer(bytes(bloque), dtype=np.dtype(tipo)).reshape(forma).copy())
        return salida

    def close(self):
        with self._candado:
            if not self._cerrada:
                self._cerrada = True
                try:
                    _clase().cerrar(self._id)
                except Exception:
                    pass

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def _mensaje(e):
    """El texto de una excepción de Java que llega por el puente, sin la pila."""
    t = str(e).strip()
    return t.splitlines()[0][:300] if t else type(e).__name__


class _Modulo:
    """Lo que en la computadora es `import onnxruntime as ort`."""

    class GraphOptimizationLevel:
        ORT_DISABLE_ALL = 0
        ORT_ENABLE_BASIC = 1
        ORT_ENABLE_EXTENDED = 2
        ORT_ENABLE_ALL = 99

    class ExecutionMode:
        ORT_SEQUENTIAL = 0
        ORT_PARALLEL = 1

    SessionOptions = _Opciones
    InferenceSession = _Sesion

    @staticmethod
    def get_available_providers():
        return ["CPUExecutionProvider"]

    @staticmethod
    def set_default_logger_severity(nivel):
        """En el teléfono el registro de ONNX Runtime va al de Android; no hace falta cambiarlo."""

    @property
    def __version__(self):
        return version()


_MODULO = _Modulo()
