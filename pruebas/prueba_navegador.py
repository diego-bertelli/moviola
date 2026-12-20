# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Prueba del modo navegador (sin abrir ninguna ventana ni navegador de verdad).

Uso:  python -I pruebas/prueba_navegador.py

Cubre: deteccion de WebView2, el apagado automatico cuando se cierra la pestana
(latido que deja de llegar), el apagado si la pagina nunca carga, el archivo inicial
por linea de comandos y que el dialogo de archivos de tkinter se pueda crear en un hilo.
"""

import json
import os
import sys
import shutil
import tempfile
import threading
import time
import http.client

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")      # estas pruebas no necesitan la deteccion de GPU

import app  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def latido(servidor):
    c = http.client.HTTPConnection("127.0.0.1", servidor.puerto, timeout=5)
    c.request("POST", f"/{servidor.token}/api/latido", b"[]",
              {"Content-Type": "application/json", "Host": f"127.0.0.1:{servidor.puerto}"})
    r = c.getresponse()
    r.read()
    c.close()
    return r.status


def llamar(servidor, metodo, args=None):
    c = http.client.HTTPConnection("127.0.0.1", servidor.puerto, timeout=5)
    c.request("POST", f"/{servidor.token}/api/{metodo}", json.dumps(args or []).encode(),
              {"Content-Type": "application/json", "Host": f"127.0.0.1:{servidor.puerto}"})
    r = c.getresponse()
    datos = json.loads(r.read())
    c.close()
    return datos


def main():
    print("=== 1. WebView2 ===")
    ok(isinstance(app._hay_webview2(), bool), "la deteccion devuelve un booleano", app._hay_webview2())

    # el navegador no se abre de verdad
    import webbrowser
    abiertos = []
    webbrowser.open = lambda url, *a, **k: abiertos.append(url) or True

    print("=== 1b. se abre como aplicacion (Chrome, Edge...): una ventana sin pestañas ni barras ===")
    llamadas = []
    real_popen, real_buscar = app.subprocess.Popen, app._navegador_como_app
    app.subprocess.Popen = lambda args, **k: llamadas.append(args)
    app._navegador_como_app = lambda: "chrome-inventado"
    try:
        ok(app._abrir_como_app("http://127.0.0.1:1/t/index.html") is True and llamadas[0][0] == "chrome-inventado"
           and "--app=http://127.0.0.1:1/t/index.html" in llamadas[0], "abre la direccion con --app")
        perfil = [a for a in llamadas[0] if a.startswith("--user-data-dir=")]
        ok(perfil and perfil[0].endswith(os.sep + "navegador"), "con un perfil propio: otra instancia, sin mezclar pestañas ni favoritos",
           perfil[0] if perfil else "")
        app._navegador_como_app = lambda: None
        ok(app._abrir_como_app("http://x") is False and len(llamadas) == 1, "sin Chrome ni Edge, no intenta nada (usa el navegador comun)")
        def falla(args, **k):
            raise OSError("no arranca")
        app.subprocess.Popen = falla
        app._navegador_como_app = lambda: "chrome-inventado"
        ok(app._abrir_como_app("http://x") is False, "si no arranca, se usa el navegador comun")
    finally:
        app.subprocess.Popen, app._navegador_como_app = real_popen, real_buscar
    busca = app._navegador_como_app()
    ok(busca is None or os.path.isfile(busca), "encuentra el programa si esta instalado", busca or "ninguno")
    print("=== 1c. un .zip bajado de internet: se quita la marca de las bibliotecas de la ventana ===")
    if sys.platform == "win32":
        import importlib.util
        spec = importlib.util.find_spec("pythonnet")
        dlls = [os.path.join(r, a) for c in (spec.submodule_search_locations if spec else []) for r, _, fs in os.walk(c)
                for a in fs if a.lower() == "python.runtime.dll"]
        if dlls:
            with open(dlls[0] + ":Zone.Identifier", "w") as f:          # lo que deja Windows al extraer un .zip de internet
                f.write("[ZoneTransfer]\nZoneId=3\n")
            n = app._desbloquear_bibliotecas()
            ok(n >= 1 and not os.path.exists(dlls[0] + ":Zone.Identifier"), "quita la marca de Python.Runtime.dll", "%d bibliotecas" % n)
            ok(app._desbloquear_bibliotecas() == 0, "sin marcas no hace nada")
        else:
            ok(True, "(sin pythonnet en este Python: no se prueba)")
    else:
        ok(app._desbloquear_bibliotecas() == 0, "fuera de Windows no hace nada")
    texto = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "instalador", "instalar.ps1"),
                 encoding="utf-8-sig").read()
    ok("Unblock-File" in texto, "el instalador tambien quita la marca de todo lo que copia")

    # de aca en adelante tampoco se abre de verdad: se anota la direccion
    paginas = []

    def anotar(url, programa=None):
        # fuera de Windows no se abre la direccion sino una pagina de arranque que redirige (se borra enseguida: se lee ahora)
        if url.startswith("file:"):
            import urllib.parse
            import urllib.request
            try:
                paginas.append(open(urllib.request.url2pathname(urllib.parse.urlparse(url).path), encoding="utf-8").read())
            except OSError as e:
                paginas.append(repr(e))
        abiertos.append(url)
        return True
    app._abrir_como_app = anotar
    app._navegador_como_app = lambda: "chrome-inventado"      # sin esto, sin Chrome iria a webbrowser.open: el navegador de verdad

    print("=== 1d. la direccion con el token no va en la linea de comandos (Linux, auditoria L3) ===")
    carpeta = tempfile.mkdtemp(prefix="prueba-arranque-")
    try:
        url = "http://127.0.0.1:1234/tokenSecreto_-x/index.html"
        ruta = app._pagina_de_arranque(url, os.path.join(carpeta, "datos"))
        texto = open(ruta, encoding="utf-8").read() if ruta else ""
        ok(ruta and os.path.basename(ruta).startswith("arranque-") and 'http-equiv="refresh" content="0;url=' + url in texto,
           "escribe una pagina que redirige a la direccion verdadera", ruta or "")
        ok('name="referrer" content="no-referrer"' in texto, "sin mandar de donde viene")
        if os.name != "nt":
            ok(oct(os.stat(ruta).st_mode & 0o777) == oct(0o600), "solo la puede leer el usuario (0600)")
            ok(oct(os.stat(os.path.dirname(ruta)).st_mode & 0o777) == oct(0o700), "en una carpeta 0700")
        otra = app._pagina_de_arranque(url, os.path.join(carpeta, "datos"))
        ok(otra and otra != ruta, "cada vez con otro nombre (no pisa la de otra Moviola)")
        vieja = os.path.join(carpeta, "datos", "arranque-viejo.html")
        open(vieja, "w").write("x")
        os.utime(vieja, (time.time() - 3600, time.time() - 3600))
        app._borrar_arranques_viejos(os.path.join(carpeta, "datos"))
        ok(not os.path.exists(vieja) and os.path.exists(ruta), "borra las que quedaron de antes y deja las recientes")
        ok(app._snap_de(None) is None and app._snap_de(sys.executable) is None, "un programa comun no es un snap")
        ok(app._carpeta_para("chromium") == os.path.join(os.path.expanduser("~"), "snap", "chromium", "common", "moviola"),
           "con un navegador de snap, la pagina y el perfil van a ~/snap/<nombre>/common (lo unico que puede leer)")
        ok(app._carpeta_para(None) == app.DATOS, "si no, a la carpeta de datos")
        ok(app._pagina_de_arranque(url, os.path.join(ruta, "no-se-puede")) is None, "si no puede escribirla, None (abre como antes)")
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)

    print("=== 2. se cierra la pestaña: el motor se apaga solo ===")
    app.LIMITE_SIN_LATIDO = 2.5
    api = app.API()
    srv = app.crear_servidor(api)
    pulsos = threading.Thread(target=lambda: [(latido(srv), time.sleep(0.5)) for _ in range(6)], daemon=True)
    pulsos.start()
    t0 = time.time()
    app._navegador(api, srv)
    dt = time.time() - t0
    if os.name == "nt":
        ok(len(abiertos) == 1 and abiertos[0] == srv.url_inicio(), "abre el navegador en la direccion con token")
    else:
        import html
        ok(len(abiertos) == 1 and abiertos[0].startswith("file:") and "token" not in abiertos[0] and srv.url_inicio() not in abiertos[0],
           "abre el navegador en la pagina de arranque: la direccion con token no va en la linea de comandos", str(abiertos))
        ok(len(paginas) == 1 and html.escape(srv.url_inicio(), quote=True) in paginas[0], "y esa pagina lleva a la direccion con token")
    ok(3.0 < dt < 9.0, "termina unos segundos despues del ultimo latido", f"{dt:.1f} s (latidos durante ~3 s + 2,5 s de espera)")
    api.cerrar()

    print("=== 2b. la pagina avisa que se va (pagehide): se apaga enseguida; si era una recarga, no ===")
    app.LIMITE_SIN_LATIDO = 60
    app.LIMITE_ADIOS = 1.5
    api = app.API()
    srv = app.crear_servidor(api)
    ok(srv.segundos_desde_adios() is None, "sin aviso, nada")

    def recarga_y_cierre():
        latido(srv)
        time.sleep(0.3)
        llamar(srv, "adios")          # F5: se va la pagina vieja...
        time.sleep(0.3)
        latido(srv)                   # ...y la nueva late enseguida
        time.sleep(2.5)               # mas que LIMITE_ADIOS: si contara la recarga, ya se habria apagado
        resultado["vivo_tras_recarga"] = hilo_nav.is_alive()
        llamar(srv, "adios")          # ahora si se cierra la pestaña
    resultado = {}
    hilo_nav = threading.Thread(target=app._navegador, args=(api, srv))
    t0 = time.time()
    hilo_nav.start()
    threading.Thread(target=recarga_y_cierre, daemon=True).start()
    hilo_nav.join(30)
    dt = time.time() - t0
    ok(resultado.get("vivo_tras_recarga") is True, "una recarga (aviso y enseguida un latido) no lo apaga")
    ok(not hilo_nav.is_alive() and dt < 10, "al cerrar la pestaña se apaga a los pocos segundos, no a los 90", f"{dt:.1f} s")
    api.cerrar()

    print("=== 3. la pagina nunca carga ===")
    app.LIMITE_CARGA = 2.0
    api = app.API()
    srv = app.crear_servidor(api)
    t0 = time.time()
    app._navegador(api, srv)
    dt = time.time() - t0
    ok(1.5 < dt < 5.0, "se rinde si no llega ningun latido", f"{dt:.1f} s")
    api.cerrar()

    print("=== 4. archivo inicial por linea de comandos ===")
    api = app.API()
    srv = app.crear_servidor(api)
    api.archivo_inicial = r"C:\ruta\video.mp4"
    r1 = llamar(srv, "inicial")
    r2 = llamar(srv, "inicial")
    ok(r1 == {"ruta": r"C:\ruta\video.mp4"} and r2 == {"ruta": None}, "se entrega una sola vez", f"{r1} luego {r2}")
    api.cerrar()

    print("=== 5. dialogo de archivos del modo navegador (tkinter) ===")
    resultado = {}

    def crear():
        try:
            import tkinter
            raiz = tkinter.Tk()
            raiz.withdraw()
            raiz.attributes("-topmost", True)
            raiz.update()
            raiz.destroy()
            resultado["ok"] = True
        except Exception as e:
            resultado["error"] = repr(e)

    h = threading.Thread(target=crear)
    h.start()
    h.join(15)
    ok(resultado.get("ok") is True, "tkinter se puede crear y destruir desde un hilo (sin mostrar el dialogo)",
       resultado.get("error", ""))

    print("=== 6. el dialogo no revienta si falla ===")
    api = app.API()
    srv = app.crear_servidor(api)
    original = app._base._dialogo_tkinter
    app._base._dialogo_tkinter = lambda: (_ for _ in ()).throw(RuntimeError("sin pantalla"))
    r = llamar(srv, "elegir_archivo")
    app._base._dialogo_tkinter = lambda: ""
    r_cancelado = llamar(srv, "elegir_archivo")
    app._base._dialogo_tkinter = lambda: r"C:\video.mp4"
    r_ruta = llamar(srv, "elegir_archivo")
    app._base._dialogo_tkinter = original
    ok("error" in r and "selector" in r["error"], "si el dialogo falla devuelve un mensaje que se entiende", r)
    ok(r_cancelado == {"cancelado": True}, "cancelar devuelve cancelado")
    ok(r_ruta == {"ruta": r"C:\video.mp4"}, "elegir devuelve la ruta")
    api.cerrar()

    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
