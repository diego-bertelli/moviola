# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""motor/capacidades.py: Moviola con un FFmpeg al que le faltan partes (como el que se arma para Android).

Uso:  python -I pruebas/prueba_capacidades.py

Con el FFmpeg de esta computadora (completo) no tiene que cambiar nada. Después se le hace creer a Moviola que su FFmpeg
solo tiene lo que trae hoy el de Android (x264, AAC, ProRes, GIF; sin MP3, sin H.265, sin el filtro del texto ni el de los
subtítulos) y se comprueba que no ofrece lo que no puede escribir, que lo rechaza si llega igual, y que cuando FFmpeg falla
por una parte que falta el aviso lo dice con palabras.
"""

import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
TMP = tempfile.mkdtemp(prefix="prueba-capacidades-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

from motor import capacidades as cap, herramienta  # noqa: E402
import prueba_exportar as ex  # noqa: E402

FALLAS = []
# lo que tiene hoy el FFmpeg de Android (android/ffmpeg/construir.sh: solo x264 de afuera)
RECORTADO_COD = frozenset("libx264 aac mp2 flac pcm_s16le pcm_f32le opus vorbis prores_ks gif mjpeg".split()) | frozenset("c%d" % i for i in range(30))
RECORTADO_FIL = frozenset("overlay scale xfade loudnorm tonemap eq format fps".split()) | frozenset("f%d" % i for i in range(30))


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + detalle if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


def main():
    import app
    src = os.path.join(TMP, "src.mp4")
    ex.crear_fuente(src, dur=3)
    api = app.API()
    app.crear_servidor(api)
    try:
        r = api.abrir(src)
        ok(not r.get("error"), "abre un video", str(r.get("error")))

        print("=== 1. con el FFmpeg de esta computadora ===")
        cod, fil = cap._de("-encoders"), cap._de("-filters")
        ok(cod is not None and {"libx264", "aac", "gif"} <= cod and fil is not None and {"overlay", "scale", "xfade"} <= fil,
           "ffmpeg contesta sus listas de codificadores y filtros", "%s codificadores, %s filtros" % (cod and len(cod), fil and len(fil)))
        o = api.exportar_opciones()
        claves = [p["clave"] for p in o["perfiles"]]
        ok("mp4_h264" in claves and "copia" in claves and "gif" in claves, "ofrece exportar en MP4 H.264, GIF y sin recodificar", str(claves))
        import motor.exportar as m
        completo = all(cap.tiene_codificador(x) for x in ("libx265", "libsvtav1", "libvpx-vp9", "libopus", "libmp3lame", "libvorbis"))
        if completo:
            ok(claves == list(m.PERFILES) + ["copia"] and o["sin_formato"] == [], "con un FFmpeg completo no cambia nada: todos los tipos de archivo", str(claves))
        else:
            print("  (el FFmpeg de esta computadora no es completo: no se comprueba «todos los tipos»)")

        print("=== 2. con un FFmpeg recortado, como el de Android ===")
        ff = herramienta("ffmpeg")
        cap._memo[(ff, "-encoders")], cap._memo[(ff, "-filters")] = RECORTADO_COD, RECORTADO_FIL
        ok(cap.tiene_codificador("libx264") and not cap.tiene_codificador("libmp3lame") and cap.tiene_filtro("overlay") and not cap.tiene_filtro("drawtext"),
           "sabe qué tiene y qué no")
        o = api.exportar_opciones()
        claves = [p["clave"] for p in o["perfiles"]]
        ok(claves == ["mp4_h264", "mov_prores", "mkv_h264", "gif", "copia"], "solo ofrece los tipos de video que puede escribir (sin H.265, AV1 ni WebM)", str(claves))
        ok(o["sin_formato"] == ["mp3", "opus", "ogg"], "y avisa a la página qué audios no (MP3, Opus, OGG)", str(o["sin_formato"]))
        for formato, perfil, nombre in (("mp3", None, "MP3"), ("original", "mp4_h265", "H.265"), ("original", "webm_vp9", "WebM")):
            r = api.exportar_iniciar({"formato": formato, "perfil": perfil, "carpeta": TMP, "nombre": "x"})
            ok("todavía no puede exportar ese tipo" in (r.get("error") or ""), "si igual se pide %s, lo rechaza antes de empezar" % nombre, str(r)[:90])
        r = api.exportar_iniciar({"formato": "wav", "carpeta": TMP, "nombre": "x"})
        ok(r == {"ok": True}, "lo que sí puede (WAV), lo empieza", str(r)[:90])
        import time
        t0 = time.time()
        while time.time() - t0 < 60 and api.exportar_estado().get("estado") not in ("listo", "error", "cancelado"):
            time.sleep(0.1)
        ok(api.exportar_estado().get("estado") == "listo", "y lo termina")

        print("=== 3. sin poder preguntarle a ffmpeg ===")
        cap._memo[(ff, "-encoders")], cap._memo[(ff, "-filters")] = None, None
        ok(cap.tiene_codificador("libmp3lame") and cap.tiene_filtro("drawtext") and api.exportar_opciones()["sin_formato"] == [],
           "si no se sabe, se supone que tiene todo (no se esconde nada por las dudas)")
        cap._memo.clear()

        print("=== 4. el aviso cuando falta una parte ===")
        casos = (
            (["[AVFilterGraph @ 0x55] No such filter: 'ass'", "Error : Filter not found"], "quemar los subtítulos"),
            (["[AVFilterGraph @ 0x55] No such filter: 'drawtext'"], "escribir texto"),
            (["[aost#0:0 @ 0x1] Unknown encoder 'libmp3lame'", "Error opening output files: Encoder not found"], "exportar MP3"),
            (["[vist#0:0/png @ 0x2] Decoding requested, but no decoder found for: png"], "imágenes PNG"),
            (["Automatic encoder selection failed Default encoder for format image2 (codec png) is probably disabled."], "imágenes PNG"),
            (["[av1 @ 0x3] Your platform doesn't support hardware accelerated AV1 decoding."], "leer videos AV1"),
            (["[AVFilterGraph @ 0x55] No such filter: 'zscale'"], "videos HDR"),
            (["[AVFilterGraph @ 0x55] No such filter: 'rubberband'"], "cambiar el tono de un audio"),
            (["[AVFilterGraph @ 0x55] No such filter: 'inventado'"], "«inventado»"),
        )
        for renglones, esperado in casos:
            frase = cap.que_falta(renglones)
            ok(frase is not None and esperado in frase and "FFmpeg" in frase, "«%s»" % renglones[0][-44:], str(frase)[:110])
        ok(cap.que_falta(["Error : Invalid argument"]) is None and cap.que_falta([]) is None and cap.que_falta(None) is None,
           "un error que no es de una parte que falta se deja como está")
    finally:
        cap._memo.clear()
        api.cerrar()

    print()
    if FALLAS:
        print("FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS)))
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
