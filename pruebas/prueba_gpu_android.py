# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Exportar con el codificador del teléfono (MediaCodec): cómo lo prueba y lo ofrece Moviola en Android (motor/gpu.py).

Uso:  python -I pruebas/prueba_gpu_android.py

En esta máquina no hay MediaCodec. En su lugar se ponen, con el mismo nombre, codificadores de verdad del FFmpeg de la máquina:
uno que codifica bien (x264), uno que entrega imagen basura (x264 con ruido a fondo, como algunos emuladores) y uno que no
existe (como Android 15, que no deja usarlo). Se comprueba:

  1. en la computadora, la lista de codificadores es la de siempre; en el teléfono, solo h264_mediacodec y hevc_mediacodec,
     con sus opciones (la API del NDK, formato nv12);
  2. la prueba de cada teléfono: el que anda se usa (con su PSNR anotado); el que no lo dejan usar, o el que codifica mal, no,
     y dice por qué;
  3. lo que se le muestra a la persona, y que la huella cambia si cambia la versión de Android (se vuelve a probar);
  4. la API: sin x265 (los teléfonos arm64), exportar en H.265 se ofrece si el codificador H.265 del teléfono anduvo y la
     persona eligió usarlo, y no si no.

Lo que NO prueba: MediaCodec de verdad (eso, android/probar_emulador.py y el teléfono).
"""

import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
TMP = tempfile.mkdtemp(prefix="prueba-gpu-android-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")
os.environ.pop("MOVIOLA_ANDROID", None)

from motor import gpu  # noqa: E402

FALLAS = []


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + str(detalle) if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


BIEN = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "18"]
BASURA = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-vf", "noise=alls=100:allf=t"]
NO_EXISTE = ["-c:v", "h264_que_no_existe"]


def main():
    original = dict(gpu._ARGS_FINAL)
    nombres = gpu._nombres_de_codificadores
    pc = [c[0] for c in gpu.CODIFICADORES]
    try:
        print("=== 1. las listas ===")
        ok([c[0] for c in gpu._lista()] == pc and "h264_mediacodec" not in pc, "en la computadora, la lista de siempre")
        os.environ["MOVIOLA_ANDROID"] = "1"
        ok([c[0] for c in gpu._lista()] == ["h264_mediacodec", "hevc_mediacodec"], "en el teléfono, el codificador del teléfono")
        a = gpu.args_codificador("h264_mediacodec", "final")
        ok(a[:4] == ["-c:v", "h264_mediacodec", "-ndk_codec", "1"] and "-b:v" in a and gpu.entrada_codificador("h264_mediacodec") == ([], "format=nv12"),
           "por la API del NDK (el FFmpeg de la app no tiene Java), en nv12", a)
        ok("-tag:v" in gpu.args_codificador("hevc_mediacodec", "final") and gpu.args_codificador("h264_mediacodec")[1] == "h264_mediacodec",
           "H.265 con la marca que piden Apple y los navegadores; también hay opciones para la copia de reproducción")

        print("=== 2. la prueba en cada teléfono ===")
        sin_ellos = gpu.detectar()["codificadores"]
        ok(all(not x["ok"] and x["motivo"] == "Este ffmpeg no trae ese codificador." for x in sin_ellos.values()),
           "con un FFmpeg sin MediaCodec (si no se pudo armar): no se usa, y lo dice")
        gpu._nombres_de_codificadores = lambda: {"h264_mediacodec", "hevc_mediacodec"}       # como el FFmpeg del APK con MediaCodec
        gpu._ARGS_FINAL["h264_mediacodec"] = BIEN
        gpu._ARGS_FINAL["hevc_mediacodec"] = BASURA
        det = gpu.detectar()
        c = det["codificadores"]
        ok(sorted(c) == ["h264_mediacodec", "hevc_mediacodec"], "solo se prueban los del teléfono (ni NVENC ni VA-API)", sorted(c))
        ok(c["h264_mediacodec"]["ok"] and c["h264_mediacodec"]["psnr"] >= gpu.PSNR_MINIMO, "el que codifica bien pasa, con su PSNR",
           c["h264_mediacodec"])
        ok(not c["hevc_mediacodec"]["ok"] and "la imagen salió mal" in c["hevc_mediacodec"]["motivo"],
           "el que entrega imagen basura no se usa, y lo dice", c["hevc_mediacodec"])
        ok(gpu.codificador_disponible(det) == "h264_mediacodec" and gpu.codificador_hevc_disponible(det, "h264_mediacodec") is None,
           "se usa el de H.264 y no el de H.265")
        gpu._ARGS_FINAL["h264_mediacodec"] = NO_EXISTE
        gpu._sdk_de_android = lambda: 35                                       # Android 15: el motivo es el de Android
        det_no = gpu.detectar()
        ok(not det_no["codificadores"]["h264_mediacodec"]["ok"] and "Android 15" in det_no["codificadores"]["h264_mediacodec"]["motivo"],
           "el que el teléfono no deja usar: no, y explica lo de Android 15", det_no["codificadores"]["h264_mediacodec"]["motivo"][:120])
        ok(gpu.codificador_disponible(det_no) is None, "y sin él, se codifica con el procesador")
        gpu._sdk_de_android = lambda: 29                                       # Android 10: no se culpa a Android 15
        det_viejo = gpu.detectar()
        mv = det_viejo["codificadores"]["h264_mediacodec"]["motivo"]
        ok(not det_viejo["codificadores"]["h264_mediacodec"]["ok"] and "Android 15" not in mv and "no dejó usar su codificador" in mv,
           "en un Android anterior al 15 no menciona Android 15", mv)
        gpu._sdk_de_android = lambda: 35

        print("=== 3. lo que ve la persona ===")
        r = gpu.resumen(det)
        ok(r["util"] and r["puede_codificar"] and r["titulo"] == "El codificador del teléfono está disponible" and "H.265" not in r["lineas"][0],
           "con el de H.264: disponible (sin prometer H.265)", r)
        gpu._ARGS_FINAL["hevc_mediacodec"] = BIEN
        gpu._ARGS_FINAL["h264_mediacodec"] = BIEN
        det_dos = gpu.detectar()
        ok("y H.265" in gpu.resumen(det_dos)["lineas"][0], "con los dos: lo dice")
        r = gpu.resumen(det_no)
        ok(not r["util"] and r["titulo"] == "Codificación por el teléfono no disponible" and any("Android 15" in x for x in r["lineas"])
           and not any("PC" in x or "placa" in x for x in r["lineas"]), "sin él: no disponible, por qué, y sin hablar de «esta PC»", r["lineas"])
        res = gpu.resolver(det_dos, "gpu")
        ok(res["codificar"]["usa"] == "gpu" and res["codificar"]["codificador"] == "h264_mediacodec", "eligiendo la GPU, se exporta con él")
        ok(gpu.resolver(det_dos, "cpu")["codificar"]["usa"] == "cpu", "y con el procesador elegido, no")
        antes = gpu._version_de_android
        gpu._version_de_android = lambda: "google/oriole/14"
        h14 = gpu._huella(gpu.listar_equipo())
        gpu._version_de_android = lambda: "google/oriole/15"
        h15 = gpu._huella(gpu.listar_equipo())
        gpu._version_de_android = antes
        ok(h14 != h15, "si se actualiza Android, la huella cambia (y se vuelve a probar)")

        print("=== 4. H.265 sin x265 ===")
        import app
        from motor import capacidades
        api = app.API()
        tiene = capacidades.tiene_codificador
        capacidades.tiene_codificador = lambda n: n != "libx265" and tiene(n)       # como los teléfonos arm64 de la 1.5.2
        try:
            import prueba_exportar as ex
            api.abrir(ex.crear_fuente(os.path.join(TMP, "src.mp4"), dur=1))
            api.deteccion = det_dos
            api.modo_acel = "gpu"
            ofrece = [p["clave"] for p in api.exportar_opciones()["perfiles"]]
            ok("mp4_h265" in ofrece, "con el codificador H.265 del teléfono elegido, se ofrece exportar en H.265", ofrece)
            api.modo_acel = "cpu"
            ok("mp4_h265" not in [p["clave"] for p in api.exportar_opciones()["perfiles"]], "con el procesador elegido, no")
            api.modo_acel = "gpu"
            api.deteccion = det
            ok("mp4_h265" not in [p["clave"] for p in api.exportar_opciones()["perfiles"]], "ni si el de H.265 no pasó la prueba")
        finally:
            capacidades.tiene_codificador = tiene
            api.cerrar()
    finally:
        os.environ.pop("MOVIOLA_ANDROID", None)
        gpu._ARGS_FINAL.clear()
        gpu._ARGS_FINAL.update(original)
        gpu._nombres_de_codificadores = nombres

    print("\n" + ("TODO BIEN" if not FALLAS else "FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS))))
    return 1 if FALLAS else 0


if __name__ == "__main__":
    sys.path.insert(0, AQUI)
    sys.exit(main())
