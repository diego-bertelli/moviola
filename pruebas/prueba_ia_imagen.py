# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""IA para la imagen (fase 14): «Mejorar la resolución (IA)» con Real-ESRGAN y la cámara lenta con cuadros de RIFE, sin ventana.

Con programas de mentira (pruebas/falso_ia_imagen.py) se comprueba el armado: qué se le pide a cada programa, que el video
sale del tamaño pedido, con los MISMOS cuadros en el mismo lugar (cada cuadro lleva su número en un código de barras) y que si
la placa de video no puede se usa el procesador. Al final, si están instalados, se prueban los programas de verdad.

Uso:  python -I pruebas/prueba_ia_imagen.py
"""

import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import av  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import exportar as exp  # noqa: E402
from motor import ia_video as ia  # noqa: E402
from motor import medidores as med  # noqa: E402

FALSO = os.path.join(AQUI, "falso_ia_imagen.py")
REGISTRO = os.path.join(ex.TMP, "ia-registro.jsonl")
SALIDA = os.path.join(ex.TMP, "salidas-ia")
os.environ["FALSO_IA_REGISTRO"] = REGISTRO
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def llamadas():
    if not os.path.isfile(REGISTRO):
        return []
    with open(REGISTRO, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def info(ruta):
    with av.open(ruta) as c:
        s = c.streams.video[0]
        return s.codec_context.width, s.codec_context.height, sum(1 for _ in c.decode(s))


def proyecto(fuente, efecto=None, vel=None, lenta=False):
    p = ex.armar(fuente)[0]
    p.recortar_a(1.0, 3.0)                                   # que el clip no empiece en el cero de la fuente
    c = p.pista("V1")["clips"][0]
    if efecto:
        p.agregar_efecto(c["id"], "mejorar_resolucion", efecto)
    if vel:
        p.velocidad(c["grupo"], vel, True, lenta)
    return p


def exportar(p, nombre, **kw):
    return exp.exportar(p, SALIDA, nombre, **kw)


def dos(x, y):
    return x * 2, y * 2


def main():
    fuente = ex.crear_fuente(os.path.join(ex.TMP, "fuente-ia.mp4"), dur=5)
    base = ex.leer_codigos(exportar(proyecto(fuente), "base")["archivo"])
    ok(base[0] == 30 and base[-1] == 89 and len(base) == 60, "sin IA: los cuadros 30 a 89 (referencia)", "%s..%s" % (base[:1], base[-1:]))
    lento = ex.leer_codigos(exportar(proyecto(fuente, vel=0.5), "lento")["archivo"])

    print("=== 1. sin los programas instalados ===")
    os.environ["MOVIOLA_REALESRGAN"] = os.environ["MOVIOLA_RIFE"] = os.path.join(ex.TMP, "no-existe.exe")
    ok(ia.buscar("realesrgan") is None and "Falta Real-ESRGAN" in ia.falta("realesrgan") and "Falta RIFE" in ia.falta("rife"), "lo detecta y dice qué falta")
    for etiqueta, p, texto in (("mejorar la resolución", proyecto(fuente, {"escala": "2"}), "Falta Real-ESRGAN"),
                               ("la cámara lenta con IA", proyecto(fuente, vel=0.5, lenta="ia"), "Falta RIFE")):
        try:
            exportar(p, "sin-programa")
            ok(False, "%s sin el programa da un error claro" % etiqueta)
        except exp.ExportError as e:
            ok(texto in str(e), "%s sin el programa da un error claro" % etiqueta, str(e)[:90])

    print("=== 2. mejorar la resolución (programa de mentira) ===")
    os.environ["MOVIOLA_REALESRGAN"] = os.environ["MOVIOLA_RIFE"] = FALSO
    antes = len(llamadas())
    r = exportar(proyecto(fuente, {"escala": "2", "tipo": "animacion"}), "x2-animacion")
    w, h, n = info(r["archivo"])
    ok((w, h, n) == (1280, 720, 60), "con «Original» sale el doble de grande (1280x720), con los mismos 60 cuadros", "%dx%d, %d" % (w, h, n))
    ok(ex.leer_codigos(r["archivo"], dos) == base, "y son los MISMOS cuadros, en el mismo lugar")
    args = llamadas()[antes:]
    ok(len(args) >= 1 and all(a[a.index("-s") + 1] == "2" and a[a.index("-n") + 1] == "realesr-animevideov3" for a in args),
       "«Dibujos o animación» usa realesr-animevideov3 agrandando 2 veces", str(args[:1])[:120])
    ok(len(args) == 2, "de a tandas de %d cuadros (78 cuadros: 2 tandas)" % ia.TANDA, "%d llamadas" % len(args))
    antes = len(llamadas())
    r = exportar(proyecto(fuente, {"escala": "3", "tipo": "filmacion"}), "x3-filmacion")
    w, h, _ = info(r["archivo"])
    args = llamadas()[antes:]
    ok((w, h) == (1920, 1080) and all(a[a.index("-s") + 1] == "4" and a[a.index("-n") + 1] == "realesrgan-x4plus" for a in args),
       "«Filmación» usa realesrgan-x4plus (siempre 4 veces) y achica a 3 veces: 1920x1080", "%dx%d" % (w, h))
    ok(ex.leer_codigos(r["archivo"], lambda x, y: (x * 3, y * 3)) == base, "con los mismos cuadros")
    r = exportar(proyecto(fuente, {"escala": "2", "tipo": "animacion"}), "x2-horizontal", formato="horizontal")
    ok(info(r["archivo"])[:2] == (1920, 1080), "con «Horizontal» el resultado es 1920x1080 igual (se ve más nítido)")
    grande = ex.crear_fuente(os.path.join(ex.TMP, "fuente-grande.mp4"), dur=4, w=2048, h=1152)
    try:
        exportar(proyecto(grande, {"escala": "4"}), "8k")
        ok(False, "rechaza pasarse de 8K")
    except exp.ExportError as e:
        ok("8K" in str(e), "rechaza pasarse de 8K", str(e))

    print("=== 3. cámara lenta con IA (programa de mentira) ===")
    antes = len(llamadas())
    p = proyecto(fuente, vel=0.5, lenta="ia")
    ok(p.pista("V1")["clips"][0]["interpolar"] == "ia", "el clip guarda «ia»")
    r = exportar(p, "lenta-ia")
    args = llamadas()[antes:]
    ok(len(args) == 1 and args[0][args[0].index("-n") + 1] == str(78 * 2) and args[0][args[0].index("-m") + 1].endswith("rife-v4.6"),
       "a 0,5× le pide a RIFE el doble de cuadros (de 78 a 156: el tramo va de 0,5 s antes a 0,1 s después), con el modelo v4.6", str(args)[:140])
    cod = ex.leer_codigos(r["archivo"])
    ok(len(cod) == len(lento) == 120 and cod == lento, "dura lo mismo y cada cuadro cae donde cae sin IA (4 s, 120 cuadros)",
       "%d / %d; distintos: %d" % (len(cod), len(lento), sum(1 for a, b in zip(cod, lento) if a != b)))
    antes = len(llamadas())
    r = exportar(proyecto(fuente, {"escala": "2", "tipo": "animacion"}, vel=0.5, lenta="ia"), "lenta-y-grande")
    args = llamadas()[antes:]
    ok(info(r["archivo"])[:2] == (1280, 720) and ex.leer_codigos(r["archivo"], dos) == lento and "-s" not in args[0] and "-s" in args[1],
       "las dos juntas: primero RIFE, después agranda", "%s" % [("-s" in a) for a in args])
    ok(abs(r["fps"] and exp._fraccion(r["fps"]) - 30) < 0.01, "la salida sigue a 30 cuadros por segundo", str(r["fps"]))

    print("=== 4. si la placa de video no puede ===")
    os.environ["FALSO_IA_SIN_GPU"] = "1"
    antes = len(llamadas())
    r = exportar(proyecto(fuente, {"escala": "2", "tipo": "animacion"}), "sin-gpu")
    args = llamadas()[antes:]
    ok(r["ia_cpu"] and any(a[-2:] == ["-g", "-1"] for a in args) and ex.leer_codigos(r["archivo"], dos) == base,
       "repite con el procesador (-g -1), sale bien y lo avisa", "ia_cpu=%s" % r["ia_cpu"])
    del os.environ["FALSO_IA_SIN_GPU"]
    r = exportar(proyecto(fuente, {"escala": "2", "tipo": "animacion"}), "con-gpu")
    ok(not r["ia_cpu"], "con placa de video no avisa nada")

    print("=== 5. lo demás ===")
    p = proyecto(fuente, {"escala": "2"}, vel=0.5, lenta="ia")
    ok(med.medir(p, 0.5, "onda").startswith(med.PNG), "los medidores miden sin correr la IA")
    from motor.proyecto import Proyecto
    copia = Proyecto.cargar_dict(json.loads(json.dumps(p.a_dict())))
    ok(copia.pista("V1")["clips"][0]["interpolar"] == "ia", "«ia» se guarda y se vuelve a abrir")
    restos = [x for x in os.listdir(SALIDA) if ".parcial" in x]
    ok(not restos, "no quedan archivos a medias", str(restos))

    print("=== 6. con los programas de verdad (si están instalados) ===")
    del os.environ["MOVIOLA_REALESRGAN"], os.environ["MOVIOLA_RIFE"]
    if not (ia.buscar("realesrgan") and ia.buscar("rife")):
        print("  (se saltea: Real-ESRGAN o RIFE no están instalados en esta PC)")
    else:
        chica = ex.crear_fuente(os.path.join(ex.TMP, "fuente-chica.mp4"), dur=3, w=320, h=180)
        p = ex.armar(chica)[0]
        p.recortar_a(1.0, 2.0)
        c = p.pista("V1")["clips"][0]
        p.agregar_efecto(c["id"], "mejorar_resolucion", {"escala": "2", "tipo": "animacion"})
        p.velocidad(c["grupo"], 0.5, True, "ia")
        r = exportar(p, "real")
        w, h, n = info(r["archivo"])
        ok((w, h) == (640, 360) and n == 60 and abs(r["duracion"] - 2.0) < 0.1, "agranda a 640x360 y hace la cámara lenta: 2 s, 60 cuadros",
           "%dx%d, %d cuadros, %.2f s%s" % (w, h, n, r["duracion"], " (con el procesador)" if r["ia_cpu"] else ""))

    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
