# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los cuadros de «elegir archivo» del sistema, SIN abrirlos: se les pasa una ventana de mentira que valida los filtros con el MISMO
validador que usa pywebview (webview.util.parse_file_type). Un filtro mal escrito (por ejemplo, con comas en el nombre) hace que el cuadro
real no abra nunca y la persona vea «No pude abrir el selector de archivos»: esta prueba lo atrapa.

Uso:  python -I pruebas/prueba_dialogos.py
"""

import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ["EDITOR_SIN_GPU"] = "1"
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-dialogos-"), "ajustes.json")

import webview  # noqa: E402
from webview.util import parse_file_type  # noqa: E402

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402

ok = ex.ok


class VentanaDeMentira:
    def __init__(self):
        self.pedidos = []

    def create_file_dialog(self, dialog_type=webview.FileDialog.OPEN, directory="", allow_multiple=False, save_filename="", file_types=()):
        for t in file_types:
            parse_file_type(t)                       # levanta ValueError si el filtro no es valido, como el cuadro real
        self.pedidos.append((dialog_type, file_types))
        if dialog_type == webview.FileDialog.FOLDER:
            return [tempfile.gettempdir()]
        if dialog_type == webview.FileDialog.SAVE:
            return [os.path.join(tempfile.gettempdir(), "dialogo-prueba.moviola")]
        return ["C:\\x\\a.mp4", "C:\\x\\b.mp4"] if allow_multiple else ["C:\\x\\a.mp4"]


def main():
    print("=== los filtros, uno por uno ===")
    for t in app.TIPOS:
        try:
            parse_file_type(t)
            ok(True, "filtro valido: " + t[:44] + "…")
        except ValueError as e:
            ok(False, "filtro valido: " + t[:44] + "…", str(e)[:80])

    print("=== cada cuadro de la API, con la ventana de mentira ===")
    src = ex.crear_fuente(os.path.join(ex.TMP, "src.mp4"), dur=2)
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-dialogos-cache-"), "cache")
    app.crear_servidor(api)
    v = VentanaDeMentira()
    api.ventana = v
    r = api.elegir_archivo()
    ok(r.get("ruta") and not r.get("error"), "«Editar un video» (elegir_archivo) abre el cuadro", str(r))
    r = api.elegir_audio()
    ok(r.get("ruta") and not r.get("error"), "«Editar un audio» (elegir_audio) abre el cuadro", str(r))
    ok("elegir_audio" in api.metodos(), "y la página lo puede llamar (está entre los métodos que atiende el servidor)")
    primero = str(v.pedidos[-1][1][0]) if v.pedidos[-1][1] else ""
    ok("*.mp3" in primero and "*.wav" in primero and "*.mp4" not in primero, "y el cuadro arranca mostrando solo los audios", primero[:80])
    from api.selector import _extensiones
    from api.base import TIPOS_AUDIO
    ext = _extensiones(TIPOS_AUDIO)
    ok(".mp3" in ext and ".opus" in ext and ".mp4" not in ext and ".jpg" not in ext, "en el teléfono, el selector de «Editar un audio» lista solo audios", str(ext)[:80])
    r = api.elegir_proyecto()
    ok(r.get("ruta") and not r.get("error"), "«Abrir un proyecto» (elegir_proyecto) abre el cuadro", str(r))
    r = api.elegir_medios()
    ok(len(r.get("tipos") or []) == len(r.get("rutas") or []) > 0, "«Crear un proyecto» (elegir_medios): varios archivos, cada uno con su clase", str(r))
    ok("*.mp3" in str(v.pedidos[-1][1][0]) and "*.jpg" in str(v.pedidos[-1][1][0]) and "*.mp4" in str(v.pedidos[-1][1][0]), "y el cuadro muestra videos, fotos y audios juntos")
    r = api.elegir_videos()
    ok(r.get("rutas") and len(r["rutas"]) == 2 and not r.get("error"), "«Agregar videos» / «Crear un proyecto» / «Procesar varios» (elegir_videos): varios archivos", str(r))
    r = api.elegir_lut()
    ok(r.get("ruta") and not r.get("error"), "elegir un archivo de color (LUT)", str(r))
    r = api.elegir_lut([".png", ".jpg"])
    ok(r.get("ruta") and not r.get("error"), "elegir una imagen (logo o fondo)", str(r))
    r = api.elegir_carpeta()
    ok(r.get("ruta") and not r.get("error"), "elegir una carpeta", str(r))
    api.abrir(src)
    r = api.guardar_proyecto_como()
    ok(r.get("ruta") and not r.get("error"), "«Guardar como…» abre el cuadro y guarda", str(r))
    try:
        os.remove(r["ruta"])
    except OSError:
        pass
    ok(len(v.pedidos) == 9, "se abrieron los 9 cuadros", str(len(v.pedidos)))
    print("=== «Crear un proyecto»: la clase de cada archivo sale de lo que tiene adentro ===")
    nota = os.path.join(ex.TMP, "nota-de-voz.mp4")                  # nombre de video, pero solo sonido
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=2", "-c:a", "aac", nota)
    cancion = ex.crear_musica(os.path.join(ex.TMP, "cancion.mp3"), dur=2)
    roto = os.path.join(ex.TMP, "roto.mp4")
    with open(roto, "w") as f:
        f.write("esto no es un video")
    clases = [api._clase_de_medio(x) for x in (src, nota, cancion, roto, os.path.join(ex.TMP, "no-esta.mp4"))]
    ok(clases == ["video", "audio", "audio", "video", "video"],
       "un video es video; un .mp4 que solo tiene sonido es audio; lo que no se puede leer queda como video (lo avisa abrir())", str(clases))
    heic, raw = os.path.join(ex.TMP, "foto.heic"), os.path.join(ex.TMP, "foto.CR2")
    ok([api._clase_de_medio(heic), api._clase_de_medio(raw)] == ["solo_fotos", "solo_fotos"],
       "una HEIC o un RAW es de la clase «solo_fotos» (la página los deja afuera del proyecto y lo dice; antes, de primera, descartaban el resto)")

    print("=== los mismos cuadros, en cada idioma ===")
    # pywebview rechaza un tipo de archivo cuyo nombre tenga una coma, y varias traducciones la tienen («Video, audio, photos and
    # projects»): en ocho idiomas «Editar un video» y «Crear un proyecto» contestaban «No pude abrir el selector de archivos».
    from api import base
    from motor import idiomas
    todos = [t for n in dir(base) if n.startswith("TIPOS") for t in getattr(base, n)]
    try:
        for codigo in idiomas.CODIGOS:
            idiomas.fijar(codigo)
            malos = []
            for t in todos:
                try:
                    parse_file_type(base._tipo_para_pywebview(base._tipo_traducido(t)))
                except ValueError:
                    malos.append(base._tipo_traducido(t)[:40])
            abren = {n: getattr(api, n)() for n in ("elegir_archivo", "elegir_audio", "elegir_medios", "elegir_videos", "elegir_fotos", "elegir_proyecto", "elegir_lut")}
            fallan = [n for n, r in abren.items() if r.get("error") or not (r.get("ruta") or r.get("rutas"))]
            ok(not malos and not fallan, "%s: todos los tipos de archivo son válidos y los siete cuadros abren" % codigo, str(malos or fallan)[:120])
    finally:
        idiomas.fijar("es-AR")
    ok(base._tipo_para_pywebview("Vidéos, photos et audios (*.mp4;*.jpg)") == "Vidéos photos et audios (*.mp4;*.jpg)"
       and base._tipo_para_pywebview("動画、写真、音声 (*.mp4)") == "動画 写真 音声 (*.mp4)"
       and base._tipo_para_pywebview("Todos los archivos (*.*)") == "Todos los archivos (*.*)",
       "el nombre queda con letras, números y espacios; las extensiones no se tocan")
    api.cerrar()
    print()
    print("TODO BIEN" if not ex.fallos else f"FALLARON {len(ex.fallos)}: " + ", ".join(ex.fallos))
    return 1 if ex.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
