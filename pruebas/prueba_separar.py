# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Separar voz y música (fase 16), sin ventana.

Con un separador de mentira (pruebas/falso_separar.py: la «voz» es el canal izquierdo y la «música» el derecho) y una fuente
con un tono distinto en cada canal, se comprueba que la exportación usa la parte pedida con el volumen pedido, en el lugar
exacto del clip, que se encadena con «Limpiar la voz», que los medidores no lo pasen y que avise si falta el modelo. Al final,
si están ONNX Runtime y el modelo Demucs, se prueba el modelo de verdad en el procesador con 8 segundos de sonido.

Uso:  python -I pruebas/prueba_separar.py
"""

import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import efectos as fx  # noqa: E402
from motor import exportar as exp  # noqa: E402
from motor import medidores as med  # noqa: E402
from motor import separar  # noqa: E402

FALSO = os.path.join(AQUI, "falso_separar.py")
SALIDA = os.path.join(ex.TMP, "salidas-separar")
REAL = separar.buscar()                  # el modelo de verdad, antes de cambiar MOVIOLA_SEPARAR
os.environ[separar.ENV] = FALSO
os.environ["MOVIOLA_DEEPFILTER"] = os.path.join(AQUI, "falso_deepfilter.py")
VOZ, MUSICA = 440, 1500                  # Hz: el tono de la «voz» (izquierda) y el de la «música» (derecha)
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def crear(ruta, dur=8):
    """Video de prueba con un tono a la izquierda que sube 50 Hz por segundo (para ver dónde cae) y otro fijo a la derecha."""
    ex.ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=%d" % dur,
              "-f", "lavfi", "-i", "aevalsrc='0.4*sin(2*PI*(%d+50*floor(t))*t)|0.4*sin(2*PI*%d*t)':s=48000:d=%d:c=stereo" % (VOZ, MUSICA, dur),
              "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-shortest", ruta)
    return ruta


def proyecto(fuente, limpiar=False, **params):
    p = ex.armar(fuente)[0]
    p.recortar_a(1.37, 6.9)                  # que el clip no empiece en el cero de la fuente
    a1 = p.pista("A1")["clips"][0]["id"]
    if params.get("_sin") is None:
        p.agregar_efecto(a1, "separar_voz", params or None)
    if limpiar:
        p.agregar_efecto(a1, "limpiar_voz", {"cuanto": 100})
    return p


def exportar(p, nombre):
    return ex.muestras(exp.exportar(p, SALIDA, nombre, formato="wav")["archivo"])


def tonos(m, t0=0.7, t1=1.6):
    # de 0,7 a 1,6 s de la salida es de 2,07 a 2,97 s de la fuente: a la izquierda suena VOZ + 50 * 2
    return ex.goertzel(m, t0, t1, VOZ + 50 * 2), ex.goertzel(m, t0, t1, MUSICA)


def main():
    os.makedirs(SALIDA, exist_ok=True)
    fuente = crear(os.path.join(ex.TMP, "dos-tonos.mov"))
    base = exportar(proyecto(fuente, _sin=True), "sin-efecto")
    bv, bm = tonos(base)
    ok(bv > 1e-3 and bm > 1e-3, "sin el efecto suenan los dos tonos", "%.4f / %.4f" % (bv, bm))

    print("=== 1. las piezas ===")
    d = fx.EFECTOS["separar_voz"]
    ok(d["categoria"] == "audio" and d["requiere"] == "demucs" and fx.es_preparado("separar_voz"), "el efecto se prepara antes de exportar")
    sep = separar.Separador(FALSO)
    v, m = sep.partir(np.stack([np.ones(10), np.zeros(10)]))
    ok(v.shape == (2, 10) and float(v.sum()) == 20 and float(m.sum()) == 0, "el separador de mentira reparte por canal")

    print("=== 2. qué queda y con qué volumen ===")
    m = exportar(proyecto(fuente), "solo-voz")
    v_, mu = tonos(m)
    ok(v_ > bv / 8 and mu < bm / 1000, "por defecto: queda la voz y se va la música", "%.4f / %.6f" % (v_, mu))
    m = exportar(proyecto(fuente, voz=0, musica=100), "solo-musica")
    v_, mu = tonos(m)
    ok(v_ < bv / 1000 and mu > bm / 8, "voz en 0 y música en 100: queda la música (karaoke)", "%.6f / %.4f" % (v_, mu))
    m1 = exportar(proyecto(fuente, voz=100, musica=50), "musica-baja")
    m2 = exportar(proyecto(fuente, voz=100, musica=100), "las-dos")
    r = ex.goertzel(m1, 1, 2, MUSICA) / max(ex.goertzel(m2, 1, 2, MUSICA), 1e-12)
    ok(0.2 < r < 0.3, "la música a 50 %: un cuarto de la potencia", "%.3f" % r)
    f = [ex.frecuencia(exportar(proyecto(fuente), "lugar"), t, t + 0.4) for t in (0.75, 1.75, 2.75)]
    esperadas = [VOZ + 50 * int(t + 1.37) for t in (0.75, 1.75, 2.75)]
    ok(all(abs(a - b) < 15 for a, b in zip(f, esperadas)), "la voz separada cae en su lugar (el clip empieza en 1,37 s)",
       ", ".join("%.0f" % x for x in f))
    ok(abs(len(m2) / 48000.0 - (6.9 - 1.37)) < 0.05, "dura lo mismo que el clip", "%.2f s" % (len(m2) / 48000.0))

    print("=== 3. junto con lo demás ===")
    m = exportar(proyecto(fuente, limpiar=True), "separar-y-limpiar")
    v_, mu = tonos(m)
    solo = tonos(exportar(proyecto(fuente), "solo-voz-2"))[0]
    lv, lm = tonos(exportar(proyecto(fuente, _sin=True, limpiar=True), "solo-limpiar"))
    esperado = lm / bm                        # lo que baja «Limpiar la voz» (la de mentira) por sí sola
    ok(mu < bm / 1000 and abs(v_ / solo - esperado) < 0.02, "con «Limpiar la voz»: primero separa y después limpia lo separado",
       "%.3f (sola: %.3f)" % (v_ / solo, esperado))
    p = proyecto(fuente)
    c = p.pista("A1")["clips"][0]
    p.activar_efecto(c["id"], c["efectos"][0]["id"], False)
    v_, mu = tonos(exportar(p, "apagado"))
    ok(mu > bm / 4, "apagado, no hace nada")
    ok(med.medir(proyecto(fuente), 1.0, "onda").startswith(med.PNG), "los medidores funcionan con el efecto puesto")

    print("=== 4. lo que falta ===")
    os.environ[separar.ENV] = os.path.join(ex.TMP, "no-existe.onnx")
    ok("Demucs" in (separar.falta() or ""), "sin el modelo, dice qué falta", (separar.falta() or "")[:60])
    try:
        exportar(proyecto(fuente), "sin-modelo")
        ok(False, "sin el modelo, exportar falla con un mensaje")
    except exp.ExportError as e:
        ok("Demucs" in str(e), "sin el modelo, exportar falla con un mensaje", str(e)[:70])
    os.environ[separar.ENV] = FALSO

    print("=== 5. el modelo de verdad (en el procesador) ===")
    if not REAL or not separar.hay_motor():
        print("  (no están ONNX Runtime o el modelo Demucs: se saltea)")
        return
    sep = separar.Separador(REAL)
    n = separar.FRECUENCIA * 8
    t = np.arange(n) / float(separar.FRECUENCIA)
    mezcla = np.stack([0.3 * np.sin(2 * np.pi * 220 * t), 0.3 * np.sin(2 * np.pi * 330 * t)]).astype(np.float32)
    avances = []
    t0 = time.time()
    v, m = sep.partir(mezcla, al_avanzar=avances.append)
    ok(v.shape == mezcla.shape and m.shape == mezcla.shape and avances and avances[-1] == 1.0, "separa 8 s en tramos y avisa el avance",
       "%.0f s, %d tramos" % (time.time() - t0, len(avances)))
    suma = v + m
    corr = float(np.corrcoef(suma.ravel(), mezcla.ravel())[0, 1])
    ok(corr > 0.95, "voz + música vuelve a dar la mezcla", "correlación %.3f" % corr)
    s = sep.partir(np.zeros((2, 1000), np.float32))
    ok(float(np.abs(s[0]).max()) == 0 and s[0].shape == (2, 1000), "el silencio da silencio")


if __name__ == "__main__":
    import shutil
    shutil.rmtree(SALIDA, ignore_errors=True)
    main()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    sys.exit(1 if fallos else 0)
