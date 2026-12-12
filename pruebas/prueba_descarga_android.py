# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
"""La bajada de videos como corre en el teléfono (yt-dlp dentro del mismo programa), contra un servidor local: sin internet ni
YouTube. Necesita el paquete yt_dlp, que en la PC no está: la corre GitHub Actions con el mismo que viaja en el APK.
"""
import functools
import http.server
import os
import shutil
import subprocess
import sys
import tempfile
import threading

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["MOVIOLA_ANDROID"] = "1"

try:
    import yt_dlp  # noqa: F401
except ImportError:
    print("SALTEADA: falta el paquete yt_dlp")
    raise SystemExit(0)

from motor import descargas, herramienta

fallas = []


def ok(bien, que, detalle=""):
    print(("  OK    " if bien else "  FALLA ") + que + ("" if bien else "   " + str(detalle)))
    if not bien:
        fallas.append(que)


class Callado(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


tmp = tempfile.mkdtemp(prefix="prueba-bajada-")
try:
    sitio, destino = os.path.join(tmp, "sitio"), os.path.join(tmp, "Videos")
    os.makedirs(sitio)
    os.makedirs(destino)
    subprocess.run([herramienta("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=25:d=2",
                    "-f", "lavfi", "-i", "sine=f=440:d=2", "-shortest", "-pix_fmt", "yuv420p", os.path.join(sitio, "clip.mp4")], check=True)
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Callado, directory=sitio))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/clip.mp4" % servidor.server_address[1]

    ok(descargas.estado()["disponible"], "en el teléfono está disponible sin instalar nada", descargas.estado())
    avances = []
    r = descargas.bajar_en_proceso(url, destino, "1080", threading.Event(), avances.append)
    ok(os.path.isfile(r["archivo"]) and os.path.dirname(r["archivo"]) == destino, "baja el video a la carpeta pedida", r)
    ok(avances and avances[-1] == 1.0, "informa el avance", avances[-3:])
    r2 = descargas.bajar_en_proceso(url, destino, "1080")
    ok(r2["archivo"] != r["archivo"] and os.path.isfile(r["archivo"]), "bajarlo de nuevo no pisa el primero", r2)
    a = descargas.bajar_en_proceso(url, destino, "audio")
    ok(a["nombre"].endswith(".mp3") and os.path.getsize(a["archivo"]) > 1000, "«solo el audio» entrega un MP3", a)
    ok(sorted(os.listdir(destino)) == sorted(os.path.basename(x["archivo"]) for x in (r, r2, a)), "no deja pedazos en la carpeta", os.listdir(destino))
    antes = set(os.listdir(destino))
    cancelar = threading.Event()
    cancelar.set()
    try:
        descargas.bajar_en_proceso(url, destino, "1080", cancelar)
        ok(False, "cancelar corta la bajada")
    except Exception as e:
        ok(type(e).__name__ == "Cancelado" and set(os.listdir(destino)) == antes, "cancelar corta la bajada y no deja nada", repr(e))
    try:
        descargas.bajar_en_proceso(url + ".no-existe", destino, "1080")
        ok(False, "una dirección rota da un error entendible")
    except descargas.ErrorDescarga as e:
        ok(bool(str(e)), "una dirección rota da un error entendible")
    servidor.shutdown()

    # lo que ofrece YouTube para un video: en el teléfono se elige H.264 aunque haya AV1, y nunca AV1
    def pista(i, vcodec, acodec, alto, ext):
        return {"format_id": i, "url": url, "vcodec": vcodec, "acodec": acodec, "height": alto, "ext": ext, "protocol": "https"}

    ofrece = [pista("140", "none", "mp4a.40.2", None, "m4a"), pista("251", "none", "opus", None, "webm"),
              pista("137", "avc1.640028", "none", 1080, "mp4"), pista("248", "vp09.00.40.08", "none", 1080, "webm"),
              pista("399", "av01.0.08M.08", "none", 1080, "mp4")]
    for calidad, formatos, espero in (("1080", ofrece, "137+140"), ("mejor", ofrece, "137+140"),
                                      ("1080", [ofrece[0], ofrece[3], ofrece[4]], "248+140")):
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, **descargas.formatos_del_telefono(calidad)}) as ydl:
            datos = ydl.process_ie_result({"id": "x", "title": "x", "extractor": "prueba", "extractor_key": "Prueba",
                                           "webpage_url": url, "formats": [dict(f) for f in formatos]}, download=False)
        ok(datos.get("format_id") == espero, "en «%s» elige %s y no AV1" % (calidad, espero), datos.get("format_id"))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("TODO BIEN" if not fallas else "FALLARON %d: %s" % (len(fallas), "; ".join(fallas)))
raise SystemExit(1 if fallas else 0)
