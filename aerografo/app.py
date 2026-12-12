# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Arranca el servidor local y abre la ventana (o el navegador con --navegador, o si falta pywebview)."""

import os
import subprocess
import sys
import threading
import time
import webbrowser

# El Python de la copia instalada (python313._pth) no suma la carpeta del script al sys.path: sin esto, `servidor` y `fotos` no se encuentran
# cuando Aerografo vive en una subcarpeta de Moviola.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # la carpeta de Moviola, si Aerografo vive adentro
if os.path.isfile(os.path.join(_RAIZ, "motor", "servidor.py")):
    sys.path.insert(1, _RAIZ)

import servidor

VERSION = "0.10.5"


def _navegador_como_app():
    """Edge, Chrome, Brave o Chromium, que saben abrir una página como aplicación (--app): una ventana sola, sin pestañas ni barra
    de direcciones. Windows 10 y 11 traen Edge. None si no hay ninguno."""
    if os.name == "nt":
        bases = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                    r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Chromium\Application\chrome.exe"):
            for base in bases:
                if base and os.path.isfile(os.path.join(base, rel)):
                    return os.path.join(base, rel)
        return None
    import shutil
    for nombre in ("google-chrome", "google-chrome-stable", "microsoft-edge", "brave-browser", "chromium", "chromium-browser"):
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    return None


def _abrir_como_app(url):
    """Abre la ventana propia con el navegador en modo aplicación y un perfil aparte (no se mezcla con tus pestañas ni extensiones).
    Devuelve el proceso, o None si no se pudo."""
    programa = _navegador_como_app()
    if not programa:
        return None
    base = os.environ.get("AEROGRAFO_DATOS") or (os.path.join(os.environ["LOCALAPPDATA"], "Aerografo") if os.environ.get("LOCALAPPDATA")
                                                 else os.path.join(os.path.expanduser("~"), ".local", "share", "aerografo"))
    perfil = os.path.join(base, "ventana")
    try:
        os.makedirs(perfil, exist_ok=True)
        return subprocess.Popen([programa, "--app=" + url, "--user-data-dir=" + perfil, "--no-first-run", "--no-default-browser-check",
                                 "--window-size=1380,860"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, close_fds=True)
    except OSError:
        return None


def main(argv):
    navegador = "--navegador" in argv
    # El servidor es el de Moviola (motor/servidor.py), con Aerografo montado. Aerografo suelto (sin la carpeta de Moviola al lado) o con
    # --puerto-fijo (el servidor de Moviola siempre elige el puerto) usa el suyo.
    iniciado = None if "--puerto-fijo" in argv else servidor.iniciar()
    if iniciado:
        url, cerrar, esperar = iniciado
    else:
        srv, token, _ = servidor.crear(8793 if "--puerto-fijo" in argv else 0)
        url = "http://127.0.0.1:%d/%s/" % (srv.server_address[1], token)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        cerrar, esperar = srv.shutdown, hilo.join
    print(url, flush=True)
    if not navegador:
        try:
            import webview
            webview.create_window("Aerografo", url, width=1380, height=860, min_size=(960, 640), background_color="#141211")
            webview.start()
            cerrar()
            return 0
        except Exception as e:  # sin pywebview o sin WebView2: se sigue en el navegador
            print("Sin pywebview (%s): pruebo con una ventana del navegador." % e.__class__.__name__, flush=True)
        proc = _abrir_como_app(url)
        if proc is not None:
            inicio = time.time()
            try:
                proc.wait()
            except KeyboardInterrupt:
                pass
            if time.time() - inicio > 5:     # cerraste la ventana: se termina el programa
                cerrar()
                return 0
            # el navegador pasó el pedido a otro ya abierto y salió enseguida: se sigue como con cualquier navegador
        else:
            webbrowser.open(url)
    else:
        webbrowser.open(url)
    try:
        esperar()
    except KeyboardInterrupt:
        cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
