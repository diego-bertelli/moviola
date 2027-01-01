# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Bajar un video de YouTube para editarlo (con `yt-dlp`).

Lo que hace y lo que NO hace:
- Usa el `yt-dlp` que YA esté instalado en la computadora (en el PATH, en la carpeta `bin` del programa o donde lo deja WinGet).
  Moviola no lo descarga ni lo instala: si falta, lo dice y explica cómo conseguirlo. En Android, donde no se puede instalar nada
  aparte, viaja dentro de la app (versión fija, comprobada al armarla) y corre en el mismo programa: ver `bajar_en_proceso`.
- Solo acepta direcciones de YouTube (youtube.com y youtu.be), de UN video (no listas), y siempre pide confirmar que se tiene derecho a usarlo.
- NO saltea nada: no usa cookies, no cambia de país, no esquiva bloqueos ni protecciones. Si YouTube no deja bajar un video, el error se muestra tal cual
  (en palabras de una persona) y listo.
- Se baja SIEMPRE a una carpeta propia y nunca se pisa un archivo: el video bajado es un archivo más, que se abre como cualquier otro.
"""

import os
import re
import shutil
import subprocess
from motor import carpeta_programas as _carpeta_programas, EXE as _EXE      # dónde y cómo se llaman los programas en este sistema
from motor import popen as _popen          # atado a Moviola: si se cierra, se cierra
from motor import es_android
import sys
import threading
from urllib.parse import parse_qs, urlsplit
from motor import gancho_de_prueba as _gancho      # las variables de las pruebas no valen en una copia repartida

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtu.be"}
CALIDADES = {
    "mejor": ("Lo mejor disponible", "bv*+ba/b"),
    "1080": ("Hasta 1080p", "bv*[height<=1080]+ba/b[height<=1080]/b"),
    "720": ("Hasta 720p", "bv*[height<=720]+ba/b[height<=720]/b"),
    "480": ("Hasta 480p", "bv*[height<=480]+ba/b[height<=480]/b"),
    "audio": ("Solo el audio (MP3)", "ba/b"),
}
_PROGRESO = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")
_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


class ErrorDescarga(ValueError):
    """Algo que no se puede bajar; el mensaje se le muestra a la persona."""


def buscar_ytdlp():
    """Ruta del yt-dlp instalado, o None. MOVIOLA_YTDLP (solo para las pruebas) manda sobre todo lo demás."""
    env = _gancho("MOVIOLA_YTDLP")
    if env:
        return env if os.path.isfile(env) else None
    if os.name != "nt" and _carpeta_programas():
        # en Linux, primero el que instalo moviola-componentes (version fija, verificada): el de apt suele ser viejo y YouTube
        # lo rompe en semanas (auditoria, L8)
        propio = os.path.join(_carpeta_programas(), "yt-dlp", "yt-dlp")
        if os.path.isfile(propio):
            return propio
    ruta = shutil.which("yt-dlp")
    if ruta and os.path.isabs(ruta):
        return ruta
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(aqui, "bin", "yt-dlp" + _EXE)]
    if _carpeta_programas():
        candidatos.append(os.path.join(_carpeta_programas(), "yt-dlp", "yt-dlp" + _EXE))      # Linux: moviola-componentes
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        base = os.path.join(local, "Microsoft", "WinGet", "Packages")
        if os.path.isdir(base):
            for d in sorted(os.listdir(base)):
                if d.lower().startswith("yt-dlp.yt-dlp"):
                    candidatos.append(os.path.join(base, d, "yt-dlp.exe"))
    return next((c for c in candidatos if os.path.isfile(c)), None)


def version_en_el_telefono():
    """La versión del yt-dlp que viaja dentro de la app de Android (ahí no hay programas que instalar), o None."""
    try:
        from yt_dlp.version import __version__
    except ImportError:
        return None
    return __version__


def estado():
    if es_android():
        r = version_en_el_telefono()
        return {"disponible": bool(r), "motivo": "" if r else "Esta copia no trae lo que hace falta para bajar videos."}
    r = buscar_ytdlp()
    return {"disponible": bool(r), "motivo": "" if r else
            ("Para bajar videos de YouTube hace falta tener instalado yt-dlp. Moviola no lo descarga por su cuenta: " + (
                "lo instala su instalador (Instalar-Moviola.bat) o, en PowerShell, «winget install yt-dlp.yt-dlp», cerrá y volvé a abrir Moviola."
                if os.name == "nt" else
                "lo instala «moviola-componentes» (en una terminal); después cerrá y volvé a abrir Moviola."))}


def validar_url(url):
    """La dirección limpia de UN video de YouTube, o ErrorDescarga con una frase clara."""
    if not isinstance(url, str) or not url.strip():
        raise ErrorDescarga("Pegá la dirección del video de YouTube.")
    url = url.strip()
    if len(url) > 300 or any(ord(c) < 32 for c in url) or " " in url:
        raise ErrorDescarga("Esa dirección no es válida.")
    if "://" not in url:
        url = "https://" + url
    p = urlsplit(url)
    if p.scheme != "https" or (p.hostname or "").lower() not in HOSTS or p.username or p.password:
        raise ErrorDescarga("Solo se pueden bajar videos de YouTube (youtube.com o youtu.be), con una dirección que empiece con https.")
    host = p.hostname.lower()
    q = parse_qs(p.query)
    if host.endswith("youtu.be"):
        vid = p.path.strip("/").split("/")[0]
    elif p.path == "/watch":
        vid = (q.get("v") or [""])[0]
    elif p.path.startswith(("/shorts/", "/live/", "/embed/")):
        vid = p.path.split("/")[2] if len(p.path.split("/")) > 2 else ""
    elif p.path == "/playlist":
        raise ErrorDescarga("Esa dirección es una lista de reproducción. Pegá la de un video en particular.")
    else:
        raise ErrorDescarga("No reconozco esa dirección como la de un video de YouTube.")
    if not _ID.match(vid or ""):
        raise ErrorDescarga("No encuentro el video en esa dirección.")
    return "https://www.youtube.com/watch?v=" + vid           # sin lista, sin tiempos ni rastreo: solo el video


def _carpeta_de_videos():
    """La carpeta de videos del usuario. En Linux tiene el nombre del idioma del sistema («Vídeos», «Videos», «Filme»...):
    la dice xdg-user-dir (auditoria, L8). En Windows puede estar en otro disco («Mover…») o en OneDrive: la dice el sistema."""
    casa = os.path.expanduser("~")
    if os.name == "nt":
        from motor import carpetas
        ruta = carpetas.del_usuario("Videos")
        if ruta:
            return ruta
    else:
        xdg = shutil.which("xdg-user-dir")
        if xdg:
            try:
                r = subprocess.run([xdg, "VIDEOS"], capture_output=True, timeout=5)
                ruta = r.stdout.decode("utf-8", "replace").strip()
                if r.returncode == 0 and os.path.isabs(ruta) and os.path.normpath(ruta) != os.path.normpath(casa) and os.path.isdir(ruta):
                    return ruta
            except (OSError, subprocess.SubprocessError):
                pass
    base = os.path.join(casa, "Videos")
    return base if os.path.isdir(base) else casa


def buscar_deno():
    """Ruta de Deno, o None. Desde su versión 2025.11.12, yt-dlp necesita un motor de JavaScript aparte para YouTube; sin él
    YouTube no entrega formatos y la descarga termina en «Requested format is not available». Deno es el que yt-dlp usa por
    defecto. Primero el que instaló Moviola (versión fija, verificada); después el del sistema."""
    env = _gancho("MOVIOLA_DENO")
    if env:
        return env if os.path.isfile(env) else None
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [os.path.join(aqui, "bin", "deno" + _EXE)]
    if _carpeta_programas():
        candidatos.insert(0, os.path.join(_carpeta_programas(), "deno", "deno" + _EXE))
    for c in candidatos:
        if os.path.isfile(c):
            return c
    ruta = shutil.which("deno")
    return ruta if ruta and os.path.isabs(ruta) else None


def carpeta_por_defecto():
    return os.path.join(_carpeta_de_videos(), "Moviola descargas")


# lo que dice yt-dlp, dicho para una persona (lo desconocido se muestra cortado y sin rastros tecnicos)
_EXPLICACIONES = (
    ("private video", "Ese video es privado: no se puede bajar."),
    ("sign in to confirm your age", "Ese video exige iniciar sesión (restricción de edad): no se puede bajar desde acá."),
    ("members-only", "Ese video es solo para miembros del canal: no se puede bajar."),
    ("video unavailable", "Ese video no está disponible."),
    ("this video is not available", "Ese video no está disponible (puede estar bloqueado en tu país)."),
    ("not available in your country", "Ese video está bloqueado en tu país."),
    ("copyright", "YouTube no permite bajar ese video por derechos de autor."),
    ("drm", "Ese video está protegido (DRM): no se puede bajar."),
    ("http error 429", "YouTube pidió esperar un rato (demasiados pedidos). Probá de nuevo en unos minutos."),
    ("unable to download webpage", "No pude conectarme a YouTube. Revisá tu conexión a internet."),
    ("getaddrinfo failed", "No pude conectarme a YouTube. Revisá tu conexión a internet."),
    ("live event will begin", "Esa transmisión en vivo todavía no empezó."),
    ("is live", "Esa transmisión está en vivo: esperá a que termine."),
)


def explicar(texto):
    bajo = (texto or "").lower()
    if "requested format is not available" in bajo and es_android():
        return ("YouTube no entregó ese video en un formato que se pueda bajar. Si pasa con todos los videos, hace falta una "
                "versión más nueva de Moviola.")
    if "requested format is not available" in bajo:
        if not buscar_deno():
            como = "instalá Deno (winget install DenoLand.Deno)" if os.name == "nt" else "corré moviola-componentes"
            return ("YouTube no entregó ningún formato para bajar. A yt-dlp le falta Deno, el motor de JavaScript que necesita "
                    "para YouTube: " + como + " y volvé a probar.")
        return ("YouTube no entregó ese video en un formato que se pueda bajar. Si pasa con todos los videos, hay que "
                "actualizar yt-dlp.")
    for clave, frase in _EXPLICACIONES:
        if clave in bajo:
            return frase
    linea = next((x for x in reversed((texto or "").splitlines()) if x.strip()), "")
    linea = re.sub(r"^ERROR:\s*(\[[^\]]*\]\s*)?([\w-]{11}:\s*)?", "", linea.strip())
    return "No se pudo bajar el video. " + (linea[:160] if linea else "YouTube no lo permitió.")


def _borrar_restos(carpeta, url):
    """Los pedazos (.part, .ytdl) que deja yt-dlp cuando se corta una descarga de ESTE video."""
    import glob
    vid = url.rsplit("=", 1)[-1]
    for ruta in glob.glob(os.path.join(glob.escape(carpeta), "*[[]%s[]]*" % glob.escape(vid))):
        if ruta.endswith((".part", ".ytdl")) or ".part-" in os.path.basename(ruta):
            try:
                os.remove(ruta)
            except OSError:
                pass


def descargar(url, carpeta, calidad="1080", cancelar=None, avisar=None):
    """Baja el video y devuelve {'archivo', 'nombre'}. Corre yt-dlp; el progreso (0 a 1) llega a `avisar`; `cancelar` es un threading.Event."""
    from motor import proxy as _proxy

    telefono = es_android()
    exe = None if telefono else buscar_ytdlp()
    if not (exe or (telefono and version_en_el_telefono())):
        raise ErrorDescarga(estado()["motivo"])
    limpia = validar_url(url)
    if calidad not in CALIDADES:
        raise ErrorDescarga("Esa calidad no está en la lista.")
    if not carpeta or not os.path.isdir(carpeta):
        try:
            os.makedirs(carpeta, exist_ok=True)
        except (OSError, TypeError):
            raise ErrorDescarga("No pude crear la carpeta de descargas.")
    if telefono:
        return bajar_en_proceso(limpia, carpeta, calidad, cancelar, avisar)
    ffmpeg = _proxy._ffmpeg()
    plantilla = os.path.join(carpeta, "%(title).120B [%(id)s].%(ext)s")
    cmd = ([sys.executable, exe] if exe.lower().endswith(".py") else [exe]) + [
        "--ignore-config", "--no-playlist", "--no-mtime", "--no-overwrites", "--windows-filenames", "--newline", "--no-colors",
        # la ruta del archivo vuelve por la salida: sin esto, yt-dlp.exe borra lo que no entra en la codificación de Windows (el «｜»
        # que pone donde el título traía «|», un emoji...) y Moviola no encuentra el archivo que acaba de bajar
        "--encoding", "utf-8",
        "--ffmpeg-location", os.path.dirname(ffmpeg) if os.path.dirname(ffmpeg) else ffmpeg,
        "-f", CALIDADES[calidad][1], "-o", plantilla, "--print", "after_move:filepath", "--no-simulate"]
    cmd += (["-x", "--audio-format", "mp3", "--audio-quality", "0"] if calidad == "audio" else ["--merge-output-format", "mp4"])
    deno = buscar_deno()
    if deno:
        cmd += ["--js-runtimes", "deno:" + deno]              # el motor de JavaScript que yt-dlp necesita para YouTube
    cmd += ["--", limpia]                                       # el "--" evita que una direccion se tome por una opcion
    proc = _popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=_SIN_VENTANA)
    cola, archivo = [], None
    terminado = threading.Event()

    def vigilar():
        # yt-dlp puede quedarse un rato sin escribir nada (red lenta): cancelar no puede esperar a la proxima linea
        while not terminado.is_set():
            if cancelar is not None and cancelar.wait(0.2):
                if proc.poll() is None:
                    proc.kill()
                return

    if cancelar is not None:
        threading.Thread(target=vigilar, daemon=True).start()
    try:
        for linea in proc.stdout:
            if cancelar is not None and cancelar.is_set():
                proc.kill()
                raise _proxy.Cancelado()
            linea = linea.rstrip()
            m = _PROGRESO.search(linea)
            if m:
                if avisar:
                    avisar(min(0.99, float(m.group(1)) / 100.0))
                continue
            if linea and os.path.isabs(linea) and os.path.isfile(linea):
                archivo = linea                                  # la linea que imprime --print after_move:filepath
                continue
            if linea:
                cola.append(linea)
                cola = cola[-12:]
        proc.wait()
        if cancelar is not None and cancelar.is_set():
            raise _proxy.Cancelado()
    except BaseException:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        _borrar_restos(carpeta, limpia)
        raise
    finally:
        terminado.set()
    if proc.returncode != 0 or not archivo:
        raise ErrorDescarga(explicar("\n".join(cola)))
    if avisar:
        avisar(1.0)
    return {"archivo": archivo, "nombre": os.path.basename(archivo)}


class _Registro:
    """Lo que yt-dlp va diciendo: se guarda el final, para explicar una falla."""
    def __init__(self):
        self.cola = []

    def debug(self, texto):
        self.cola = (self.cola + [str(texto)])[-12:]

    info = warning = error = debug


def formatos_del_telefono(calidad):
    """Qué se le pide a YouTube en Android: nunca AV1 (el FFmpeg de la app todavía no lo lee) y, de lo que haya, primero H.264,
    que además el teléfono reproduce sin preparar nada. Devuelve las opciones `format` y `format_sort` de yt-dlp."""
    formato = CALIDADES[calidad][1]
    if calidad == "audio":
        return {"format": formato}
    sin_av1 = formato.replace("bv*", "bv*[vcodec!^=?av01]").replace("/b", "/b[vcodec!^=?av01]")
    return {"format": sin_av1, "format_sort": ["vcodec:h264", "res", "acodec:m4a"]}


def bajar_en_proceso(url, carpeta, calidad, cancelar=None, avisar=None):
    """La bajada en Android: yt-dlp corre dentro de este mismo programa (el teléfono no tiene un Python que se pueda ejecutar
    aparte). Todo se arma en una carpeta privada y solo el archivo terminado pasa a `carpeta`: desde Android 11, «Videos» y
    «Música» no dejan crear los pedazos (.part) que yt-dlp escribe mientras baja.
    `url` ya tiene que venir validada (validar_url): la usa `descargar`."""
    import shutil
    import tempfile
    import yt_dlp
    from motor import herramienta, proxy as _proxy

    registro = _Registro()

    def progreso(d):
        if cancelar is not None and cancelar.is_set():
            raise yt_dlp.utils.DownloadCancelled()
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        if avisar and total and d.get("status") == "downloading":
            avisar(min(0.99, (d.get("downloaded_bytes") or 0) / total))

    with tempfile.TemporaryDirectory(prefix="bajada-") as tmp:
        # los programas van con nombre de biblioteca (libffmpeg.so): yt-dlp los busca por su nombre, así que se le dan enlaces
        enlaces = os.path.join(tmp, "programas")
        os.makedirs(enlaces)
        ffmpeg = herramienta("ffmpeg")
        try:
            for nombre in ("ffmpeg", "ffprobe"):
                os.symlink(herramienta(nombre), os.path.join(enlaces, nombre))
            ffmpeg = enlaces
        except OSError:
            pass                                                     # sin permiso para enlazar (Windows, en las pruebas)
        opciones = {
            **formatos_del_telefono(calidad), "outtmpl": os.path.join(tmp, "%(title).120B [%(id)s].%(ext)s"),
            "noplaylist": True, "updatetime": False, "windowsfilenames": True, "noprogress": True, "no_color": True,
            "socket_timeout": 30, "logger": registro, "progress_hooks": [progreso], "ffmpeg_location": ffmpeg,
        }
        if calidad == "audio":
            opciones["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "0"}]
        else:
            opciones["merge_output_format"] = "mp4"
        motor_js = herramienta("qjs")                                # QuickJS: el motor de JavaScript que YouTube exige
        if os.path.isfile(motor_js):
            opciones["js_runtimes"] = {"quickjs": {"path": motor_js}}
        try:
            with yt_dlp.YoutubeDL(opciones) as ydl:
                datos = ydl.extract_info(url, download=True)
            bajado = datos["requested_downloads"][0]["filepath"]
        except yt_dlp.utils.DownloadCancelled:
            raise _proxy.Cancelado()
        except (yt_dlp.utils.YoutubeDLError, KeyError, IndexError, TypeError) as e:
            if cancelar is not None and cancelar.is_set():
                raise _proxy.Cancelado()
            raise ErrorDescarga(explicar("\n".join(registro.cola + [str(e)])))
        base, ext = os.path.splitext(os.path.basename(bajado))
        destino, n = os.path.join(carpeta, base + ext), 0
        while os.path.exists(destino):                               # nunca se pisa un archivo
            n += 1
            destino = os.path.join(carpeta, "%s-v%d%s" % (base, n, ext))
        try:
            shutil.copyfile(bajado, destino)                         # sin copiar permisos ni fechas: la tarjeta no los admite
        except OSError:
            if os.path.isfile(destino):
                os.remove(destino)
            raise ErrorDescarga("No pude guardar el archivo descargado.")
    if avisar:
        avisar(1.0)
    return {"archivo": destino, "nombre": os.path.basename(destino)}
