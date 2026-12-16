# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Onnx.java de mentira, para las pruebas de motor/onnx.py en la computadora (no es una prueba: la usa prueba_onnx.py).

Cumple el mismo contrato que android/app/src/main/java/.../Onnx.java, con lo que haría el puente de Chaquopy: recibe solo
textos, números, listas y bloques de bytes, y devuelve lo mismo. Adentro corre el onnxruntime de Python. Así se prueba que
motor/onnx.py arma y desarma bien los arreglos, sin teléfono. Lo que NO prueba: el Java ni el puente de verdad.
"""

import json

import numpy as np
import onnxruntime as ort


class ExcepcionDeJava(Exception):
    """Lo que llega a Python cuando el Java tira una excepción: el texto empieza con la clase, y sigue la pila."""


class _Resultado:
    def __init__(self, datos, formas, tipos):
        self.datos, self.formas, self.tipos = datos, formas, tipos


_DE_ORT = {"tensor(float)": "float32", "tensor(double)": "float64", "tensor(float16)": "float16", "tensor(int8)": "int8",
           "tensor(uint8)": "uint8", "tensor(int16)": "int16", "tensor(int32)": "int32", "tensor(int64)": "int64",
           "tensor(bool)": "bool"}


class OnnxDeMentira:
    def __init__(self):
        self.sesiones = {}
        self.proxima = 1
        self.llamadas = []            # (método, detalle): lo que pidió motor/onnx.py

    def _java(self, texto):
        raise ExcepcionDeJava("ai.onnxruntime.OrtException: Error code - ORT_INVALID_ARGUMENT - message: %s\n"
                              "\tat ai.onnxruntime.OrtSession.run(Native Method)" % texto)

    def abrir(self, ruta, optimizacion, secuencial, hilos, patron):
        assert isinstance(ruta, str) and type(optimizacion) is int and type(secuencial) is bool and type(hilos) is int \
            and type(patron) is bool, "tipos que el puente no convertiría a (String, int, boolean, int, boolean)"
        self.llamadas.append(("abrir", (optimizacion, secuencial, hilos, patron)))
        o = ort.SessionOptions()
        o.graph_optimization_level = {0: ort.GraphOptimizationLevel.ORT_DISABLE_ALL, 1: ort.GraphOptimizationLevel.ORT_ENABLE_BASIC,
                                      2: ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED}.get(optimizacion, ort.GraphOptimizationLevel.ORT_ENABLE_ALL)
        o.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL if secuencial else ort.ExecutionMode.ORT_PARALLEL
        if hilos > 0:
            o.intra_op_num_threads = hilos
        o.enable_mem_pattern = patron
        try:
            s = ort.InferenceSession(ruta, o, providers=["CPUExecutionProvider"])
        except Exception as e:
            self._java("Load model from %s failed: %s" % (ruta, str(e).splitlines()[0]))
        n = self.proxima
        self.proxima += 1
        self.sesiones[n] = s
        return n

    def describir(self, n):
        s = self._sesion(n)

        def nodos(lista):
            return [{"nombre": x.name, "forma": [d if isinstance(d, int) else -1 for d in x.shape], "tipo": _DE_ORT.get(x.type, "")}
                    for x in lista]
        return json.dumps({"entradas": nodos(s.get_inputs()), "salidas": nodos(s.get_outputs())})

    def correr(self, n, nombres, datos, formas, tipos, pedidas):
        s = self._sesion(n)
        # lo que el puente de Chaquopy acepta para String[], byte[][], long[][], String[], String[]
        assert all(isinstance(x, str) for x in nombres + tipos + pedidas), "nombres y tipos tienen que ser textos"
        assert all(isinstance(x, bytes) for x in datos), "cada entrada tiene que ser un bloque de bytes"
        assert all(isinstance(f, list) and all(type(d) is int for d in f) for f in formas), "cada forma, una lista de enteros"
        if not (len(nombres) == len(datos) == len(formas) == len(tipos)):
            raise ExcepcionDeJava("java.lang.IllegalArgumentException: las listas de entradas no tienen el mismo largo")
        self.llamadas.append(("correr", list(nombres)))
        feeds = {}
        for nombre, bloque, forma, tipo in zip(nombres, datos, formas, tipos):
            dt = np.dtype(tipo)
            if len(bloque) != int(np.prod(forma, dtype=np.int64)) * dt.itemsize:
                self._java("Shape %s does not match the data size" % forma)
            feeds[nombre] = np.frombuffer(bloque, dtype=dt).reshape(forma)
        salidas = pedidas or [o.name for o in s.get_outputs()]
        try:
            r = s.run(salidas, feeds)
        except Exception as e:
            self._java(str(e).splitlines()[0])
        return _Resultado([np.ascontiguousarray(x).tobytes() for x in r], [[int(d) for d in x.shape] for x in r],
                          [x.dtype.name for x in r])

    def cerrar(self, n):
        self.llamadas.append(("cerrar", n))
        self.sesiones.pop(n, None)

    def version(self):
        return ort.__version__

    def _sesion(self, n):
        if n not in self.sesiones:
            raise ExcepcionDeJava("java.lang.IllegalStateException: esa sesión de ONNX ya está cerrada")
        return self.sesiones[n]
