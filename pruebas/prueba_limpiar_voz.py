# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""«Limpiar la voz (IA)» (motor/limpiar_voz.py y su paso en la exportación), sin ventana y sin la red neuronal de verdad:
se usa un deep-filter de mentira (pruebas/falso_deepfilter.py) que devuelve el sonido a la mitad de volumen. Así se
comprueba que lo exportado es lo que devolvió, en el lugar EXACTO (muestra por muestra), con «Cuánto ruido sacar».

Uso:  python -I pruebas/prueba_limpiar_voz.py
"""

import json
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import exportar as exp  # noqa: E402
from motor import limpiar_voz as voz  # noqa: E402

FALSO = os.path.join(AQUI, "falso_deepfilter.py")
REGISTRO = os.path.join(ex.TMP, "df-registro.jsonl")
os.environ["FALSO_DF_REGISTRO"] = REGISTRO
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def leer(ruta):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, dtype="<f4")


def llamadas():
    if not os.path.isfile(REGISTRO):
        return 0
    with open(REGISTRO, encoding="utf-8") as f:
        return sum(1 for _ in f)


def proyecto(cuanto=None, activo=True):
    p = ex.armar(ex.crear_fuente(os.path.join(ex.TMP, "fuente-voz.mp4"), dur=8))[0]
    p.recortar_a(1.37, 6.9)                                  # que el clip no empiece en el cero de la fuente
    a1 = p.pista("A1")["clips"][0]["id"]
    if cuanto is not None:
        eid = p.agregar_efecto(a1, "limpiar_voz", {"cuanto": cuanto})
        if not activo:
            p.activar_efecto(a1, eid, False)
    return p


def exportar(p, nombre, **kw):
    return exp.exportar(p, os.path.join(ex.TMP, "salidas"), nombre, formato="wav", **kw)["archivo"]


def real():
    """Una voz de Windows con ruido rosa y un zumbido que cambia: el ruido de las pausas tiene que bajar mucho, la voz casi nada,
    y la voz limpia tiene que caer exactamente donde estaba."""
    import voz as habla
    original, tramos = habla.video_hablado(os.path.join(ex.TMP, "hablado.mp4"),
                                           ["Hola, esta es una prueba de Moviola.", "Vamos a ver si saca el ruido de fondo."], pausa=1.5)
    if not original:
        print("  (se saltea: no hay voz de Windows para armar la prueba)")
        return
    ruidoso = os.path.join(ex.TMP, "hablado-ruido.mp4")
    ex.ffmpeg("-i", original, "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.12:r=48000:d=60", "-f", "lavfi", "-i",
              "aevalsrc='0.05*sin(2*PI*(90+30*sin(t))*t)':s=48000:d=60",
              "-filter_complex", "[0:a]aresample=48000[v];[v][1:a][2:a]amix=inputs=3:normalize=0:duration=first[a]",
              "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", ruidoso)

    def db(x):
        return 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12)

    def medir(x):
        habla_ = np.concatenate([x[int(a * 48000) + 2400:int(b * 48000) - 2400] for a, b in tramos])
        pausas = np.concatenate([x[int(b * 48000) + 4800:int(a2 * 48000) - 4800] for (_, b), (a2, _) in zip(tramos, tramos[1:])])
        return db(habla_), db(pausas)

    salidas = []
    for cuanto in (None, 100):
        p = ex.armar(ruidoso)[0]
        if cuanto:
            p.agregar_efecto(p.pista("A1")["clips"][0]["id"], "limpiar_voz", {"cuanto": cuanto})
        salidas.append(leer(exportar(p, "real-%s" % cuanto)))
    (v0, r0), (v1, r1) = medir(salidas[0]), medir(salidas[1])
    ok(r0 - r1 >= 10, "el ruido de las pausas baja 10 dB o más", "%.1f -> %.1f dB" % (r0, r1))
    ok(abs(v0 - v1) <= 4, "la voz queda casi igual (4 dB como mucho)", "%.1f -> %.1f dB" % (v0, v1))
    from motor import sincronizar as sincro
    n = min(len(salidas[0]), len(salidas[1]), 48000 * 10)
    valores, primero = sincro._correlacion(salidas[0][:n], salidas[1][:n])
    corr = int(np.argmax(valores)) + primero
    ok(abs(corr) <= 2, "la voz limpia cae en su lugar", "%d muestras" % corr)


def main():
    base = leer(exportar(proyecto(), "sin-efecto"))
    ok(len(base) > 48000 * 5, "exporta el audio sin el efecto (referencia)", "%d muestras" % len(base))

    print("=== 1. sin DeepFilterNet instalado ===")
    os.environ["MOVIOLA_DEEPFILTER"] = os.path.join(ex.TMP, "no-existe.exe")
    ok(voz.buscar() is None and "Falta DeepFilterNet" in (voz.falta() or ""), "lo detecta y dice qué falta", voz.falta())
    try:
        exportar(proyecto(100), "sin-programa")
        ok(False, "exportar con el efecto y sin el programa da un error claro")
    except exp.ExportError as e:
        ok("Falta DeepFilterNet" in str(e), "exportar con el efecto y sin el programa da un error claro", str(e))

    print("=== 2. con el deep-filter de mentira ===")
    os.environ["MOVIOLA_DEEPFILTER"] = FALSO
    ok(voz.buscar() == FALSO and voz.falta() is None, "lo encuentra")
    antes = llamadas()
    limpio = leer(exportar(proyecto(100), "limpio"))
    args = json.loads(open(REGISTRO, encoding="utf-8").read().splitlines()[-1])
    ok(llamadas() == antes + 1 and "-D" in args and "-o" in args, "llama al programa una vez, compensando su retraso (-D)", str(args))
    n = min(len(base), len(limpio))
    ok(abs(len(base) - len(limpio)) <= 48, "dura lo mismo", "%d / %d" % (len(base), len(limpio)))
    resto = np.max(np.abs(limpio[:n] - 0.5 * base[:n]))
    ok(resto < 0.01, "lo exportado es lo que devolvió, muestra por muestra en su lugar", "diferencia máxima %.5f" % resto)

    print("=== 3. «Cuánto ruido sacar» = 12 dB: queda un poco del original ===")
    mezcla = leer(exportar(proyecto(12), "mezcla"))
    n = min(len(base), len(mezcla))
    g = 0.5 + 10 ** (-12 / 20)
    resto = np.max(np.abs(mezcla[:n] - g * base[:n]))
    ok(resto < 0.01, "voz limpia + original × 10^(-12/20)", "diferencia máxima %.5f" % resto)

    print("=== 4. apagado, con normalización y con fallas ===")
    antes = llamadas()
    apagado = leer(exportar(proyecto(100, activo=False), "apagado"))
    n = min(len(base), len(apagado))
    ok(llamadas() == antes and np.max(np.abs(apagado[:n] - base[:n])) < 0.01, "con el efecto apagado no lo llama y suena como el original")
    antes = llamadas()
    exp.exportar(proyecto(100), os.path.join(ex.TMP, "salidas"), "normalizado", formato="wav", normalizar=True)
    ok(llamadas() == antes + 1, "al normalizar, lo que limpió para medir se reusa al exportar (una sola llamada)", str(llamadas() - antes))
    os.environ["FALSO_DF_FALLA"] = "1"
    try:
        exportar(proyecto(100), "falla")
        ok(False, "si el programa falla, se avisa")
    except exp.ExportError as e:
        ok("DeepFilterNet no pudo" in str(e), "si el programa falla, se avisa", str(e))
    del os.environ["FALSO_DF_FALLA"]
    restos = [x for x in os.listdir(os.path.join(ex.TMP, "salidas")) if ".parcial" in x]
    ok(not restos, "no quedan archivos a medias", str(restos))

    print("=== 5. con el DeepFilterNet de verdad (si está instalado) ===")
    del os.environ["MOVIOLA_DEEPFILTER"]
    if not voz.buscar():
        print("  (se saltea: DeepFilterNet no está instalado en esta PC)")
    else:
        real()

    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
