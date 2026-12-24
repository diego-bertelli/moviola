# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La PÁGINA de Moviola dentro del WebView de la app, en un emulador de Android (la corre .github/workflows/android.yml).

Uso:  python3 android/probar_webview.py [carpeta para las capturas]
      python3 android/probar_webview.py --chrome <puerto> [carpeta]        (el mismo recorrido contra un Chrome de la PC)

android/probar_emulador.py habla con el servidor de la app por HTTP: comprueba el motor, pero no mira la página. Si el WebView
del teléfono dibuja mal el selector, no carga el video o no reproduce, esa prueba no se entera. Esta sí: se conecta a las
herramientas de depuración del WebView (el APK de prueba, «debug», las deja abiertas; el que se publica, no) y hace con toques
lo que haría una persona: abrir el selector, entrar en «Cámara», ver la miniatura, elegir el video, reproducirlo. Después le
manda a la app un «Abrir con» como el de un gestor de archivos y mira que la página abra ese video. Saca una captura de cada
pantalla.

Hace falta `adb` con un emulador andando, la app de prueba instalada y el video /sdcard/DCIM/Camera/prueba.mp4 (los deja
probar_emulador.py, que corre antes). No usa nada fuera de la biblioteca de Python: habla el protocolo de las herramientas de
Chrome (CDP) por un WebSocket escrito acá, para no sumar dependencias al flujo de Actions.

Con --chrome se saltea todo lo de adb y se conecta a un Chrome abierto con --remote-debugging-port=<puerto> que ya esté
mostrando Moviola: sirve para probar este mismo guion en una PC (Moviola levantada con android/python/arranque.py).

Sale con 0 si todo anduvo; si no, 1.
"""

import base64
import http.client
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
from urllib.parse import urlsplit

PAQUETE = "io.github.diegobertelli.moviola"
fallas = []


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + (("   " + str(detalle)) if detalle else ""), flush=True)
    if not cond:
        fallas.append(nombre)
    return bool(cond)


def adb(*args, **kw):
    return subprocess.run(["adb", *args], capture_output=True, text=True, timeout=kw.pop("timeout", 120), **kw)


# ------------------------------------------------------------------ un WebSocket mínimo (RFC 6455), solo cliente y solo texto

class Zocalo:
    def __init__(self, url, espera=60):
        u = urlsplit(url)
        self.s = socket.create_connection((u.hostname, u.port or 80), espera)
        self.s.settimeout(espera)
        clave = base64.b64encode(os.urandom(16)).decode()
        ruta = u.path + (("?" + u.query) if u.query else "")
        self.s.sendall(("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (ruta, u.hostname, u.port or 80, clave)).encode())
        self.resto = b""
        while b"\r\n\r\n" not in self.resto:
            trozo = self.s.recv(4096)
            if not trozo:
                raise OSError("el WebSocket se cerró antes de contestar")
            self.resto += trozo
        cabecera, self.resto = self.resto.split(b"\r\n\r\n", 1)
        if b" 101 " not in cabecera.split(b"\r\n", 1)[0]:
            raise OSError("el WebSocket no se abrió: " + cabecera[:120].decode("latin-1"))

    def _leer(self, n):
        while len(self.resto) < n:
            trozo = self.s.recv(max(65536, n - len(self.resto)))
            if not trozo:
                raise OSError("el WebSocket se cerró")
            self.resto += trozo
        datos, self.resto = self.resto[:n], self.resto[n:]
        return datos

    def _mandar(self, codigo, datos):
        mascara = os.urandom(4)
        n = len(datos)
        cabeza = bytes([0x80 | codigo]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536
                                            else bytes([0x80 | 127]) + struct.pack(">Q", n))
        self.s.sendall(cabeza + mascara + bytes(b ^ mascara[i & 3] for i, b in enumerate(datos)))

    def enviar(self, texto):
        self._mandar(1, texto.encode("utf-8"))

    def recibir(self):
        """El próximo mensaje de texto entero (junta los pedazos y contesta los «ping»)."""
        mensaje = b""
        while True:
            b1, b2 = self._leer(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._leer(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._leer(8))[0]
            mascara = self._leer(4) if b2 & 0x80 else None
            datos = self._leer(n)
            if mascara:
                datos = bytes(b ^ mascara[i & 3] for i, b in enumerate(datos))
            codigo = b1 & 0x0F
            if codigo == 8:
                raise OSError("el WebSocket se cerró")
            if codigo == 9:
                self._mandar(10, datos)
                continue
            if codigo == 10:
                continue
            mensaje += datos
            if b1 & 0x80:
                return mensaje.decode("utf-8", "replace")

    def cerrar(self):
        try:
            self.s.close()
        except OSError:
            pass


class Pagina:
    """La página, por el protocolo de las herramientas de Chrome: evaluar JavaScript, tocar y sacar una captura."""
    def __init__(self, url_ws):
        self.z = Zocalo(url_ws)
        self.n = 0
        self.errores = []
        for dominio in ("Runtime", "Page", "Log"):
            self.pedir(dominio + ".enable")

    def pedir(self, metodo, **parametros):
        self.n += 1
        yo = self.n
        self.z.enviar(json.dumps({"id": yo, "method": metodo, "params": parametros}))
        while True:
            m = json.loads(self.z.recibir())
            if m.get("id") == yo:
                if "error" in m:
                    raise RuntimeError("%s: %s" % (metodo, m["error"].get("message")))
                return m.get("result") or {}
            if m.get("method") == "Runtime.exceptionThrown":
                d = m["params"].get("exceptionDetails") or {}
                self.errores.append(str((d.get("exception") or {}).get("description") or d.get("text"))[:300])
            elif m.get("method") == "Log.entryAdded" and (m["params"].get("entry") or {}).get("level") == "error":
                self.errores.append(str(m["params"]["entry"].get("text"))[:300])

    def js(self, expresion):
        """El valor de una expresión de JavaScript (espera las promesas). Las herramientas la evalúan sin pasar por la política de
        la página, así que no hace falta aflojarla."""
        r = self.pedir("Runtime.evaluate", expression="(async () => { return " + expresion + "; })()", awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"):
            d = r["exceptionDetails"]
            raise RuntimeError(str((d.get("exception") or {}).get("description") or d.get("text"))[:300])
        return (r.get("result") or {}).get("value")

    def esperar(self, condicion, tiempo=30.0, paso=0.4):
        t0 = time.time()
        while time.time() - t0 < tiempo:
            try:
                if self.js(condicion):
                    return True
            except RuntimeError:
                pass
            time.sleep(paso)
        return False

    def tocar(self, selector_css, indice=0):
        """Un toque de verdad (un evento del sistema, no un click() de JavaScript) en el medio del elemento. False si no está a la vista."""
        r = self.js("(() => { const e = document.querySelectorAll(%s)[%d]; if (!e) return null; e.scrollIntoView({block: 'nearest'});"
                    " const b = e.getBoundingClientRect(); return b.width && b.height ? [b.left + b.width / 2, b.top + b.height / 2] : null; })()"
                    % (json.dumps(selector_css), indice))
        if not r:
            return False
        for tipo in ("mousePressed", "mouseReleased"):
            self.pedir("Input.dispatchMouseEvent", type=tipo, x=r[0], y=r[1], button="left", buttons=1 if tipo == "mousePressed" else 0, clickCount=1)
        return True

    def captura(self, ruta):
        try:
            datos = self.pedir("Page.captureScreenshot", format="png").get("data")
            with open(ruta, "wb") as f:
                f.write(base64.b64decode(datos))
            print("  --    captura: " + ruta, flush=True)
        except Exception as e:                           # la captura es para mirar: si no sale, la prueba sigue
            print("  --    no pude sacar la captura %s: %r" % (ruta, e), flush=True)


def paginas(puerto):
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=20)
    c.request("GET", "/json", headers={"Host": "127.0.0.1:%d" % puerto})
    datos = json.loads(c.getresponse().read().decode("utf-8", "replace"))
    c.close()
    return [p for p in datos if p.get("type") == "page" and "127.0.0.1" in str(p.get("url")) and p.get("webSocketDebuggerUrl")]


# ------------------------------------------------------------------ del lado del emulador

def abrir_en_el_emulador():
    """Deja la app abierta, con sus permisos, y devuelve el puerto de esta PC por el que se llega a las herramientas de su WebView."""
    print("=== abrir la app y encontrar su WebView ===")
    if "prueba.mp4" not in adb("shell", "ls", "/sdcard/DCIM/Camera").stdout:
        tmp = os.path.join(os.environ.get("TMPDIR") or "/tmp", "prueba-webview.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=6", "-f", "lavfi", "-i", "sine=f=440:d=6",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", tmp])
        adb("shell", "mkdir", "-p", "/sdcard/DCIM/Camera")
        adb("push", tmp, "/sdcard/DCIM/Camera/prueba.mp4")
    for permiso in ("READ_MEDIA_VIDEO", "READ_MEDIA_AUDIO", "READ_MEDIA_IMAGES", "POST_NOTIFICATIONS", "READ_EXTERNAL_STORAGE", "WRITE_EXTERNAL_STORAGE"):
        adb("shell", "pm", "grant", PAQUETE, "android.permission." + permiso)      # los que esa versión no tiene dan error: no importa
    adb("shell", "am", "force-stop", PAQUETE)
    r = adb("shell", "am", "start", "-W", "-n", PAQUETE + "/.MainActivity")
    if not ok(r.returncode == 0 and "Error" not in r.stdout, "abrir la app", r.stdout.strip()[-120:]):
        return None
    zocalo, t0 = None, time.time()
    while time.time() - t0 < 120 and not zocalo:
        pid = adb("shell", "pidof", PAQUETE).stdout.strip().split(" ")[0]
        for m in re.finditer(r"@(webview_devtools_remote_(\d+))", adb("shell", "cat", "/proc/net/unix").stdout):
            if not pid or m.group(2) == pid:
                zocalo = m.group(1)
        if not zocalo:
            time.sleep(2)
    if not ok(bool(zocalo), "el WebView de la app tiene abiertas las herramientas de depuración (es el APK de prueba)", "%.0f s" % (time.time() - t0)):
        return None
    r = adb("forward", "tcp:0", "localabstract:" + zocalo)
    puerto = int(r.stdout.strip()) if r.stdout.strip().isdigit() else 0
    if not ok(r.returncode == 0 and puerto > 0, "adb forward hasta el WebView", (r.stdout + r.stderr).strip()[:120]):
        return None
    return puerto


# ------------------------------------------------------------------ el recorrido

def recorrer(puerto, capturas, con_adb=False):
    print("=== la página, adentro ===")
    lista, t0 = [], time.time()
    while time.time() - t0 < 120 and not lista:
        try:
            lista = [p for p in paginas(puerto) if "index.html" in p["url"] or p["url"].rstrip("/").count("/") == 3]
        except (OSError, ValueError):
            lista = []
        if not lista:
            time.sleep(2)
    if not ok(bool(lista), "la página de Moviola está cargada en el WebView", "%.0f s" % (time.time() - t0)):
        return
    p = Pagina(lista[0]["webSocketDebuggerUrl"])
    try:
        _recorrer(p, capturas)
        if con_adb:
            _desde_otra_app(p, capturas)
    except Exception as e:
        ok(False, "el recorrido terminó sin excepciones", repr(e)[:300])
        p.captura(os.path.join(capturas, "error.png"))
    finally:
        p.z.cerrar()


def _recorrer(p, capturas):
    ok(p.esperar("document.readyState === 'complete' && typeof llamar === 'function' && typeof sel === 'object'", 60), "terminó de cargar, con su programa")
    time.sleep(2.0)
    m = p.js("({iw: window.innerWidth, ih: window.innerHeight, sw: document.documentElement.scrollWidth, dedo: matchMedia('(pointer: coarse)').matches,"
             " agente: navigator.userAgent, idioma: document.documentElement.lang})")
    print("  --    %d x %d, %s, idioma %s" % (m["iw"], m["ih"], m["agente"][-70:], m["idioma"]), flush=True)
    ok(m["iw"] > 200 and m["sw"] <= m["iw"] + 1, "la página entra en el ancho de la pantalla (no se desplaza hacia los costados)", "%d de %d" % (m["sw"], m["iw"]))
    ok(p.js("!!(await llamar('latido'))"), "la página habla con el motor")
    p.captura(os.path.join(capturas, "1-inicio.png"))

    print("=== el selector, con sus miniaturas ===")
    ok(p.tocar("#btn-abrir") and p.esperar("document.getElementById('dlg-selector').open", 20), "un toque en «Editar un video» abre el selector de la página")
    # las carpetas se muestran traducidas (en el emulador, en inglés): se busca «Cámara» por su ruta, no por su nombre
    raices = (p.js("await llamar('selector_listar', [null])") or {}).get("raices") or []
    camara = [i for i, r in enumerate(raices) if str(r.get("ruta")).rstrip("/").endswith("DCIM/Camera")]
    if not ok(bool(camara), "entre las carpetas del teléfono está «Cámara»", str([r.get("ruta") for r in raices])[:200]):
        return
    ok(p.esperar("document.querySelectorAll('#sel-raices button').length === %d" % len(raices), 15) and p.tocar("#sel-raices button", camara[0]), "un toque en «Cámara»")
    FILA = "[...document.querySelectorAll('#sel-lista .sel__fila')].find((b) => b.querySelector('.sel__nombre-fila').textContent === 'prueba.mp4')"
    ok(p.esperar("!!" + FILA, 30), "se ve el video de prueba", str(p.js("[...document.querySelectorAll('#sel-lista .sel__nombre-fila')].map((x) => x.textContent).slice(0, 8)")))
    # las miniaturas se piden solo para lo que se ve, y probar_emulador.py dejó varios videos más nuevos arriba de este: se baja hasta él
    p.js("(() => { const f = %s; if (f) f.scrollIntoView({block: 'center'}); return true; })()" % FILA)
    ok(p.esperar("(() => { const f = %s; const i = f && f.querySelector('.sel__mini img'); return !!i && i.complete && i.naturalWidth > 0; })()" % FILA, 60),
       "con su miniatura dibujada (el WebView muestra la imagen que le entrega el motor)")
    d = p.js("(() => { const f = %s; const b = f.getBoundingClientRect(); const i = f.querySelector('.sel__mini img');"
             " return {alto: Math.round(b.height), ancho: Math.round(b.width), img: i ? [i.naturalWidth, i.naturalHeight] : null,"
             " cuadricula: document.getElementById('sel-lista').classList.contains('sel__lista--cuadricula'), dato: f.querySelector('.sel__peso').textContent,"
             " dlg: document.getElementById('dlg-selector').getBoundingClientRect().right <= window.innerWidth + 1}; })()" % FILA)
    ok(d["cuadricula"] and d["alto"] >= 44 and d["ancho"] >= 44 and d["dlg"], "en cuadrícula, se puede tocar con el dedo y el selector entra en la pantalla", str(d))
    p.captura(os.path.join(capturas, "2-selector.png"))

    print("=== elegir el video y reproducirlo ===")
    indice = p.js("[...document.querySelectorAll('#sel-lista .sel__fila')].indexOf(%s)" % FILA)
    ok(p.tocar("#sel-lista .sel__fila", indice) and p.esperar("!document.getElementById('dlg-selector').open", 20), "un toque en el video cierra el selector")
    ok(p.esperar("typeof S === 'object' && typeof S.ruta === 'string' && S.ruta.endsWith('prueba.mp4')", 90), "y el video se abre", str(p.js("typeof S === 'object' ? S.ruta : null")))
    VIDEO = "document.getElementById('capa-video')"
    ok(p.esperar("%s.readyState >= 2 && %s.videoWidth === 640" % (VIDEO, VIDEO), 60), "el WebView carga el video en el visor (640 de ancho)",
       str(p.js("({listo: %s.readyState, ancho: %s.videoWidth, error: %s.error && %s.error.code})" % (VIDEO, VIDEO, VIDEO, VIDEO))))
    antes = p.js(VIDEO + ".currentTime")
    ok(p.tocar("#btn-play"), "un toque en «Reproducir»")
    ok(p.esperar("%s.currentTime > %f + 0.5" % (VIDEO, antes or 0), 20), "y reproduce: el tiempo avanza", str(p.js(VIDEO + ".currentTime")))
    p.tocar("#btn-play")
    time.sleep(1.0)
    en_pausa = p.js(VIDEO + ".paused")
    ok(en_pausa is True, "otro toque y queda en pausa")
    m = p.js("({iw: window.innerWidth, sw: document.documentElement.scrollWidth,"
             " chicos: [...document.querySelectorAll('button')].filter((b) => b.offsetParent && (b.getBoundingClientRect().height < 43.5 || b.getBoundingClientRect().width < 43.5))"
             ".map((b) => (b.id || b.textContent.trim().slice(0, 20)) + ' ' + Math.round(b.getBoundingClientRect().width) + 'x' + Math.round(b.getBoundingClientRect().height)).slice(0, 8)})")
    ok(m["sw"] <= m["iw"] + 1, "con el video abierto la página sigue entrando en el ancho", "%d de %d" % (m["sw"], m["iw"]))
    if p.js("matchMedia('(pointer: coarse)').matches"):
        ok(not m["chicos"], "ningún botón a la vista mide menos de 44 px (se tocan con el dedo)", str(m["chicos"]))
    else:
        print("  --    no es una pantalla táctil: no se mide el tamaño de los botones", flush=True)
    p.captura(os.path.join(capturas, "3-editor.png"))

    print("=== sin errores ===")
    p.pedir("Runtime.evaluate", expression="0")          # trae los avisos que hubieran quedado en viaje
    # Android le pone a todo video sin «poster» una imagen propia (android-webview-video-poster:), y la CSP de Moviola no la deja
    # pasar. No se pierde nada (es un dibujo gris de «reproducir») y la CSP queda como está: no es un error de la página.
    errores = [e for e in p.errores if "android-webview-video-poster:" not in e]
    ok(not errores, "la página no tiró ningún error", str(errores[:4]))
    avisos = p.js("document.getElementById('avisos') ? document.getElementById('avisos').textContent.trim().slice(0, 200) : ''")
    print("  --    avisos a la vista: " + (avisos or "(ninguno)"), flush=True)


def _desde_otra_app(p, capturas):
    """«Abrir con Moviola» desde otra app: se le manda a la app, por adb, el pedido que mandaría un gestor de archivos."""
    print("=== abrir con Moviola desde otra app ===")
    tmp = os.path.join(os.environ.get("TMPDIR") or "/tmp", "compartido.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=25:d=3", "-c:v", "libx264", "-pix_fmt", "yuv420p", tmp])
    adb("shell", "mkdir", "-p", "/sdcard/Movies")
    adb("push", tmp, "/sdcard/Movies/compartido.mp4")
    r = adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW", "-d", "file:///sdcard/Movies/compartido.mp4", "-t", "video/mp4",
            "-n", PAQUETE + "/.MainActivity")
    ok(r.returncode == 0 and "Error" not in r.stdout, "la app acepta el pedido de abrir un video", r.stdout.strip()[-160:])
    ok(p.esperar("typeof S === 'object' && typeof S.ruta === 'string' && S.ruta.endsWith('compartido.mp4')", 90),
       "y la página lo abre (la misma ventana: no se abre otra Moviola)", str(p.js("typeof S === 'object' ? S.ruta : null")))
    raices = [str(r.get("ruta")) for r in (p.js("await llamar('selector_listar', [null])") or {}).get("raices") or []]
    ok(any(r.rstrip("/").endswith("/Recibidos") for r in raices), "entre las carpetas del selector está «Recibidos» (donde quedan las copias de lo que llega)", str(raices)[:300])
    print("  --    carpetas del selector: " + ", ".join(raices), flush=True)
    p.captura(os.path.join(capturas, "4-desde-otra-app.png"))


def main():
    args = sys.argv[1:]
    con_adb = args[:1] != ["--chrome"]
    if not con_adb:
        puerto, args = int(args[1]), args[2:]
    else:
        puerto = abrir_en_el_emulador()
    capturas = os.path.abspath(args[0] if args else "capturas-webview")
    os.makedirs(capturas, exist_ok=True)
    if puerto:
        recorrer(puerto, capturas, con_adb)
    print()
    print("TODO BIEN" if not fallas else "FALLARON %d: %s" % (len(fallas), "; ".join(fallas)))
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
