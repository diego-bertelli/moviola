# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""ONNX Runtime en el teléfono (motor/onnx.py): que el adaptador dé exactamente lo mismo que el onnxruntime de la computadora.

Uso:  python -I pruebas/prueba_onnx.py

En el teléfono, los módulos de IA usan ONNX Runtime de Java (Onnx.java) por el puente de Chaquopy, con bloques de bytes. Acá, en
el lugar de Onnx.java va uno de mentira (onnx_de_mentira.py) que cumple el mismo contrato y corre el onnxruntime de Python. Se
comprueba:

  1. en la computadora, motor/onnx.py entrega el onnxruntime de siempre;
  2. «en el teléfono» (MOVIOLA_ANDROID=1) sin la app no hay ONNX Runtime, y los siete módulos de IA lo dicen;
  3. con el puente: un modelo chico con todos los tipos que cruzan (float32, float16, int64, int32, bool, uint8) y dimensiones
     libres da exactamente lo mismo que directo; las salidas pedidas, en su orden; arreglos no contiguos o en otro orden de
     bytes; los errores de Java llegan como un error de Python con un mensaje legible; cerrar;
  4. con los modelos de verdad, si están en esta máquina (YuNet y RobustVideoMatting, los de «moviola-componentes»): los
     módulos de Moviola (motor/caras.py y motor/fondo.py) dan el mismo resultado por el puente que directo, y cuánto tarda más.

Lo que NO prueba: Onnx.java, el puente de verdad ni el teléfono (eso, android/probar_emulador.py).
"""

import base64
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ.pop("MOVIOLA_ANDROID", None)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from motor import onnx, caras, fondo, objetos, separar  # noqa: E402
sys.path.insert(0, os.path.join(RAIZ, "aerografo"))
from fotos import seleccion as fotos_seleccion, fondo as fotos_fondo, borrar as fotos_borrar  # noqa: E402
from onnx_de_mentira import OnnxDeMentira  # noqa: E402

REAL_CARAS = caras.buscar()          # los modelos de verdad, si «moviola-componentes» los instaló en esta máquina
REAL_FONDO = fondo.buscar()
TMP = tempfile.mkdtemp(prefix="prueba-onnx-")
FALLAS = []

# Un modelo de 476 bytes, armado con el paquete onnx (opset 13): doble=a*2 (float32), mas_uno=b+1 (int64), no=¬c (bool),
# como_float=float(d) (uint8 -> float32), mitad=e*0.5 (float16), cuadrado=f*f (int32). «n» y «m» son dimensiones libres.
TIPOS = (
    "CAgSDm1vdmlvbGEtcHJ1ZWJhOsEDChQKAWEKA2RvcxIFZG9ibGUiA011bAoWCgFiCgN1bm8SB21hc191bm8iA0FkZAoMCgFjEgJubyIDTm90CiAKAWQS"
    "CmNvbW9fZmxvYXQiBENhc3QqCQoCdG8YAaABAgoWCgFlCgVtZWRpbxIFbWl0YWQiA011bAoVCgFmCgFmEghjdWFkcmFkbyIDTXVsEgV0aXBvcyoNEAEi"
    "BAAAAEBCA2RvcyoKEAc6AQFCA3VubyoNEAoqAoBwQgVtZWRpb1oUCgFhEg8KDQgBEgkKAxIBbgoCCANaEAoBYhILCgkIBxIFCgMSAW5aEAoBYxILCgkI"
    "CRIFCgMSAW5aEwoBZBIOCgwIAhIICgIIAgoCCAJaDwoBZRIKCggIChIECgIIA1oQCgFmEgsKCQgGEgUKAxIBbWIYCgVkb2JsZRIPCg0IARIJCgMSAW4K"
    "AggDYhYKB21hc191bm8SCwoJCAcSBQoDEgFuYhEKAm5vEgsKCQgJEgUKAxIBbmIcCgpjb21vX2Zsb2F0Eg4KDAgBEggKAggCCgIIAmITCgVtaXRhZBIK"
    "CggIChIECgIIA2IXCghjdWFkcmFkbxILCgkIBhIFCgMSAW1CBAoAEA0=")


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + str(detalle) if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


def iguales(a, b):
    return len(a) == len(b) and all(x.dtype == y.dtype and x.shape == y.shape and np.array_equal(x, y) for x, y in zip(a, b))


def entradas(n=2, m=3):
    g = np.random.default_rng(7)
    return {"a": g.standard_normal((n, 3)).astype(np.float32), "b": np.arange(n, dtype=np.int64) * 1000000007,
            "c": np.arange(n) % 2 == 0, "d": np.array([[0, 7], [128, 255]], np.uint8),
            "e": np.array([1.5, -2.25, 65504], np.float16), "f": np.arange(-m, 0, dtype=np.int32) * 46340}


def falla_de(funcion, *args):
    try:
        funcion(*args)
        return None
    except Exception as e:
        return e


def main():
    import onnxruntime
    modelo = os.path.join(TMP, "tipos.onnx")
    with open(modelo, "wb") as f:
        f.write(base64.b64decode(TIPOS))

    print("=== 1. en la computadora ===")
    ok(onnx.cargar() is onnxruntime and onnx.disponible() and onnx.version() == onnxruntime.__version__,
       "motor/onnx.py entrega el onnxruntime de siempre", onnx.version())
    modulos = {"caras": caras, "fondo": fondo, "objetos": objetos, "separar": separar, "Fotos: elegir": fotos_seleccion,
               "Fotos: fondo": fotos_fondo}
    ok(all(m.hay_motor() for m in modulos.values()), "y los módulos de IA lo encuentran")

    print("=== 2. en el teléfono, sin la app ===")
    os.environ["MOVIOLA_ANDROID"] = "1"
    try:
        ok(onnx.cargar() is None and not onnx.disponible() and onnx.version() == "", "sin la clase de Java no hay ONNX Runtime")
        ok(not any(m.hay_motor() for m in modulos.values()), "y ningún módulo cree que lo hay")
        ok("ONNX Runtime" in (fotos_borrar.falta() or "") and "ONNX Runtime" in (fotos_fondo.falta() or ""),
           "el modo Fotos dice qué falta", fotos_borrar.falta())

        print("=== 3. con el puente ===")
        puente = onnx.puente = OnnxDeMentira()
        ort = onnx.cargar()
        ok(ort is not None and ort is not onnxruntime and onnx.disponible() and onnx.version() == onnxruntime.__version__,
           "con la clase de Java, el adaptador")
        ok(all(m.hay_motor() for m in modulos.values()), "y los siete módulos lo encuentran")
        ok(ort.get_available_providers() == ["CPUExecutionProvider"] and ort.set_default_logger_severity(3) is None,
           "lo que piden los módulos además de las sesiones")
        o = ort.SessionOptions()
        o.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        o.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        o.enable_mem_pattern = False
        o.intra_op_num_threads = 2
        s = ort.InferenceSession(modelo, o, providers=["DmlExecutionProvider", "CPUExecutionProvider"])
        ok(puente.llamadas[-1] == ("abrir", (99, True, 2, False)), "las opciones de la sesión llegan al Java", puente.llamadas[-1])
        directo = onnxruntime.InferenceSession(modelo, providers=["CPUExecutionProvider"])
        ok([i.name for i in s.get_inputs()] == list("abcdef") and [x.name for x in s.get_outputs()] == [x.name for x in directo.get_outputs()],
           "entradas y salidas con sus nombres, en el orden del modelo")
        ok(s.get_inputs()[0].shape == [None, 3] and s.get_inputs()[0].type == "tensor(float)" and s.get_inputs()[4].type == "tensor(float16)",
           "con la forma (None donde es libre) y el tipo como en onnxruntime", (s.get_inputs()[0].shape, s.get_inputs()[0].type))
        e = entradas()
        ok(iguales(s.run(None, e), directo.run(None, e)), "los seis tipos dan exactamente lo mismo que directo")
        e = entradas(5, 1)
        ok(iguales(s.run(None, e), directo.run(None, e)), "también con otros tamaños en las dimensiones libres")
        r = s.run(["cuadrado", "doble"], e)
        ok(iguales(r, directo.run(["cuadrado", "doble"], e)), "las salidas pedidas, en el orden en que se piden")
        e = entradas()
        e["a"] = np.asfortranarray(e["a"])
        e2 = dict(e, b=e["b"].astype(">i8"))
        ok(iguales(s.run(None, e2), directo.run(None, entradas())), "un arreglo no contiguo y otro con los bytes al revés")
        nuevo = s.run(None, entradas())[0]
        nuevo[0, 0] = 99
        ok(nuevo.flags.writeable and s.run(None, entradas())[0][0, 0] != 99, "lo que devuelve se puede modificar (es una copia)")
        err = falla_de(s.run, None, dict(entradas(), a=np.zeros((2, 3), np.complex64)))
        ok(isinstance(err, TypeError) and "complex64" in str(err), "un tipo que no cruza da un error claro", err)
        err = falla_de(s.run, None, dict(entradas(), a=np.zeros((2, 4), np.float32)))
        ok(isinstance(err, RuntimeError) and str(err).startswith("ONNX Runtime: ") and "\n" not in str(err) and "Native Method" not in str(err),
           "un error de ONNX Runtime llega como RuntimeError, en una línea y sin la pila de Java", err)
        err = falla_de(ort.InferenceSession, os.path.join(TMP, "no-esta.onnx"))
        ok(isinstance(err, RuntimeError) and "no pudo abrir" in str(err), "un modelo que no está da un error", err)
        n_abiertas = len(puente.sesiones)
        s.close()
        s.close()
        ok(len(puente.sesiones) == n_abiertas - 1, "cerrar libera la sesión en el Java (una vez)")
        err = falla_de(s.run, None, entradas())
        ok(isinstance(err, RuntimeError) and "cerrada" in str(err), "correr una sesión cerrada da un error", err)
        t = ort.InferenceSession(modelo)
        n_abiertas = len(puente.sesiones)
        del t
        import gc
        gc.collect()
        ok(len(puente.sesiones) == n_abiertas - 1, "una sesión que se deja de usar se cierra sola")

        from fotos.proyecto import Proyecto, AGRANDAR_NO_EN_EL_TELEFONO
        # Sin los modelos de esta PC: si ya están bajados, «falta_*» no dice nada. Solo acá; la parte 4 los usa de verdad.
        vacia = os.path.join(TMP, "sin-modelos")
        os.makedirs(vacia, exist_ok=True)
        previas = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_DATA_HOME")}
        os.environ["HOME"] = os.environ["USERPROFILE"] = vacia
        os.environ["LOCALAPPDATA"] = os.environ["XDG_DATA_HOME"] = os.path.join(vacia, "datos")
        try:
            info = Proyecto(Image.new("RGB", (64, 48), (90, 120, 200))).info()
        finally:
            for k, v in previas.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        ok(all("Se baja desde la app" in str(info[k]) for k in ("falta_borrar", "falta_objeto")) and "Se baja desde la app" in str(info["falta_fondo"])
           and info["falta_ampliar"] == AGRANDAR_NO_EN_EL_TELEFONO,
           "en Fotos, cada función de IA dice que su modelo se baja desde la app; agrandar, que todavía no está",
           {k: str(info[k])[:60] for k in ("falta_borrar", "falta_objeto", "falta_fondo", "falta_ampliar")})

        print("=== 4. los modelos de verdad, por los módulos de Moviola ===")
        if not (REAL_CARAS and REAL_FONDO):
            print("  DATO  no están YuNet y RobustVideoMatting en esta máquina («moviola-componentes»): esta parte no se prueba",
                  flush=True)
        else:
            g = np.random.default_rng(3)
            fotos = [np.clip(g.normal(128, 60, (360, 480, 3)), 0, 255).astype(np.uint8) for _ in range(3)]
            for img in fotos:
                img[100:260, 180:300] = (225, 180, 150)                  # algo con forma, además del ruido
            os.environ.pop("MOVIOLA_ANDROID")
            d_pc = caras.Detector(REAL_CARAS, gpu=False)
            t0 = time.perf_counter()
            pc = [d_pc.detectar(f, umbral=0.05, chicas=True) for f in fotos]
            t_pc = time.perf_counter() - t0
            lienzos = [np.ascontiguousarray(np.asarray(Image.fromarray(f).resize((640, 480)), np.float32).transpose(2, 0, 1)[None])
                       for f in fotos]
            lienzos = [np.pad(x, ((0, 0), (0, 0), (0, 160), (0, 0))) for x in lienzos]
            crudo_pc = [d_pc.sesion.run(None, {d_pc._entrada: x}) for x in lienzos]
            r_pc = fondo.Recortador(REAL_FONDO, gpu=False)
            a_pc = [r_pc.paso(f) for f in fotos]
            os.environ["MOVIOLA_ANDROID"] = "1"
            d_tel = caras.Detector(REAL_CARAS, gpu=False)
            t0 = time.perf_counter()
            tel = [d_tel.detectar(f, umbral=0.05, chicas=True) for f in fotos]
            t_tel = time.perf_counter() - t0
            crudo_tel = [d_tel.sesion.run(None, {d_tel._entrada: x}) for x in lienzos]
            r_tel = fondo.Recortador(REAL_FONDO, gpu=False)
            a_tel = [r_tel.paso(f) for f in fotos]
            ok(any(puente.llamadas[i][0] == "correr" for i in range(len(puente.llamadas))) and d_tel.sesion.__class__.__name__ == "_Sesion",
               "por el puente de verdad (el módulo usa el adaptador)")
            ok(pc == tel and all(iguales(x, y) for x, y in zip(crudo_pc, crudo_tel)) and len(crudo_pc[0]) == 12,
               "caras (YuNet): las mismas cajas, y las 12 salidas crudas del modelo idénticas, por el puente que directo")
            ok(all(np.array_equal(x[0], y[0]) and np.array_equal(x[1], y[1]) for x, y in zip(a_pc, a_tel))
               and len({float(x[0].mean()) for x in a_pc}) > 1,
               "quitar el fondo (RVM, con su memoria de cuadro a cuadro): el mismo recorte y el mismo frente, cuadro por cuadro",
               "%s" % ["%.3f" % x[0].mean() for x in a_pc])
            print("  --    YuNet, 3 imágenes: directo %.0f ms, por el puente %.0f ms (acá el puente es de mentira: en el teléfono hay "
                  "que medirlo)" % (t_pc * 1000, t_tel * 1000), flush=True)
    finally:
        os.environ.pop("MOVIOLA_ANDROID", None)
        onnx.puente = None

    print("\n" + ("TODO BIEN" if not FALLAS else "FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS))))
    return 1 if FALLAS else 0


if __name__ == "__main__":
    sys.exit(main())
