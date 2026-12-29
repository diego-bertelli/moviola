# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Servidor local: la interfaz web y la API. Solo escucha en 127.0.0.1 y pide un token en la ruta (como Moviola)."""

import base64
import binascii
import io
import json
import os
import secrets
import subprocess
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fotos import dialogo, formatos, idioma, imagen, presets
from fotos.lote import ErrorLote, Lote
from fotos.proyecto import ErrorProyecto, Proyecto
from fotos.exportacion import Exportacion

AQUI = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(AQUI, "web")
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".png": "image/png", ".webm": "video/webm", ".svg": "image/svg+xml"}
TOPE_SUBIDA = 400 * 1024 * 1024
EXT_FOTO = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp", ".heic", ".heif"}
TOPE_JSON = 8 * 1024 * 1024
TOPE_CAPA = 40 * 1024 * 1024


def carpeta_salida():
    """Dónde se guarda una foto si no se elige otro lugar: la carpeta «Aerografo» de las Imágenes del usuario, las que muestra el selector
    de archivos. En el teléfono la da android/python/arranque.py."""
    if os.environ.get("AEROGRAFO_SALIDA"):
        return os.environ["AEROGRAFO_SALIDA"]
    from motor import carpetas
    return os.path.join(carpetas.del_usuario("Imágenes") or os.path.join(os.path.expanduser("~"), "Pictures"), "Aerografo")


def sobre_tablero(img):
    """La imagen con transparencia, sobre un tablero gris, para que se note qué parte quedó transparente."""
    from PIL import Image
    w, h = img.size
    lado = 12
    tablero = Image.new("RGB", (w, h), (74, 71, 68))
    claro = Image.new("RGB", (lado, lado), (96, 92, 88))
    for y in range(0, h, lado):
        for x in range((y // lado) % 2 * lado, w, lado * 2):
            tablero.paste(claro, (x, y))
    tablero.paste(img.convert("RGB"), mask=img.getchannel("A"))
    return tablero


class Estado:
    """Lo que comparten todos los pedidos: la foto abierta y la carpeta de salida."""

    def __init__(self):
        self.proyecto = None
        self.salida = carpeta_salida()
        self.ultimo = None
        self.candado = threading.Lock()



class _Logica:
    """Lo que Aerografo contesta, sin importar quién lo sirve: el servidor propio (crear) o el de Moviola (montar).
    Quien lo use pone `app` (el estado compartido) y ofrece la interfaz de un BaseHTTPRequestHandler: headers, rfile, wfile,
    command, send_response/send_header/end_headers y close_connection. Quien lo sirve ya comprobó Host, Origin y el token."""

    estado = property(lambda self: self.app.estado)
    lote = property(lambda self: self.app.lote)
    exportacion = property(lambda self: self.app.exportacion)

    def _responder(self, codigo, cuerpo=b"", tipo="application/json", extra=None):
        if self.command == "POST" and not getattr(self, "_leido", False) and self.headers.get("Content-Length", "0") not in ("", "0"):
            self.close_connection = True      # el cuerpo quedó sin leer: la conexión se desfasaría para el pedido que sigue
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        if self.close_connection:
            self.send_header("Connection", "close")      # se le avisa al cliente: si no, reintenta sobre un socket que ya no sirve
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
                                                    "frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, dato, codigo=200):
        self._responder(codigo, json.dumps(dato, ensure_ascii=False).encode("utf-8"))

    def _error(self, mensaje, codigo=400):
        self._json({"ok": False, "error": mensaje}, codigo)

    def _leer(self, tope):
        self._leido = True
        try:
            largo = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            largo = -1
        if largo < 0 or largo > tope:
            self.close_connection = True
            restante = min(max(largo, 0), 64 * 1024 * 1024)   # se lee y descarta un poco para que el cliente alcance a ver el 413
            while restante > 0:
                trozo = self.rfile.read(min(restante, 1 << 20))
                if not trozo:
                    break
                restante -= len(trozo)
            return None
        return self.rfile.read(largo) if largo else b""
    def _get(self, segs, q):
        if not segs or segs == ["index.html"]:
            return self._archivo("index.html")
        if segs == ["vista"]:
            return self._vista(q)
        if segs == ["idioma.js"]:                  # el idioma y sus textos (el mismo que eligió la persona en Moviola)
            return self._responder(200, idioma.script(), TIPOS[".js"])
        if segs == ["i18n.js"]:                    # el traductor de la página es el de Moviola: no se copia, así no se desfasa
            ruta = idioma.traductor()
            if ruta is None:
                return self._error("No encontrado.", 404)
            with open(ruta, "rb") as f:
                return self._responder(200, f.read(), TIPOS[".js"])
        if len(segs) == 1:
            return self._archivo(segs[0])
        return self._error("No encontrado.", 404)


    def _archivo(self, nombre):
        ext = os.path.splitext(nombre)[1].lower()
        ruta = os.path.join(WEB, nombre)
        if ext not in TIPOS or os.path.dirname(os.path.abspath(ruta)) != WEB or not os.path.isfile(ruta):
            return self._error("No encontrado.", 404)
        with open(ruta, "rb") as f:
            self._responder(200, f.read(), TIPOS[ext])

    def _vista(self, q):
        p = self.estado.proyecto
        if p is None:
            return self._error("No hay ninguna foto abierta.", 409)
        try:
            lado = int(q.get("lado", ["1200"])[0])
            lado = min(max(lado, 64), 4000)
            pedido = json.loads(q["s"][0]) if "s" in q else None
            original = q.get("orig", ["0"])[0] == "1"
            sin_recorte = q.get("sinrec", ["0"])[0] == "1"
            neutra = q.get("neutra", ["0"])[0] == "1"
            if neutra:
                base = pedido if pedido is not None else p.estado
                pedido = dict(base, geo=imagen.estado_defecto()["geo"], fondo=imagen.estado_defecto()["fondo"], capas=[])
            if original:
                pedido = imagen.estado_defecto()
            elif pedido is not None and sin_recorte:
                pedido = dict(pedido, geo=dict(pedido.get("geo", {}), recorte=None), capas=[])
            elif pedido is None and sin_recorte:
                pedido = dict(p.estado, geo=dict(p.estado["geo"], recorte=None), capas=[])
            img = p.vista(pedido, lado)
        except (ValueError, KeyError, ErrorProyecto, imagen.ErrorImagen, TypeError):
            return self._error("Pedido de vista inválido.")
        if img.mode == "RGBA":
            img = sobre_tablero(img)
        salida = io.BytesIO()
        img.save(salida, "JPEG", quality=88)
        self._responder(200, salida.getvalue(), "image/jpeg", {"X-Ancho": str(img.width), "X-Alto": str(img.height)})

    # ------------------------------------------------------------------ POST
    def _post(self, segs):
        self._leido = False
        if len(segs) != 2 or segs[0] != "api":
            return self._error("No encontrado.", 404)
        op = segs[1]
        tipo = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        try:
            if op == "subir":
                if tipo != "application/octet-stream":
                    return self._error("Tipo de contenido inválido.", 415)
                datos = self._leer(TOPE_SUBIDA)
                if datos is None:
                    return self._error("El archivo es demasiado grande.", 413)
                nombre = urllib.parse.unquote(self.headers.get("X-Nombre", "foto"))
                nuevo = Proyecto.desde_bytes(datos, nombre)
                with self.estado.candado:
                    self.estado.proyecto, self.estado.ultimo = nuevo, None
                return self._json({"ok": True, "proyecto": nuevo.info()})
            if op == "subir_capa":
                if tipo != "application/octet-stream":
                    return self._error("Tipo de contenido inválido.", 415)
                if self.estado.proyecto is None:
                    return self._error("No hay ninguna foto abierta.", 409)
                datos = self._leer(TOPE_CAPA)
                if datos is None:
                    return self._error("La imagen es demasiado grande.", 413)
                nuevo_id = self.estado.proyecto.agregar_imagen(datos)
                return self._json({"ok": True, "id": nuevo_id, "proyecto": self.estado.proyecto.info()})
            if tipo != "application/json":
                return self._error("Tipo de contenido inválido.", 415)
            crudo = self._leer(TOPE_JSON)
            if crudo is None:
                return self._error("Pedido demasiado grande.", 413)
            try:
                cuerpo = json.loads(crudo or b"{}", parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
            except (ValueError, UnicodeDecodeError, RecursionError):
                return self._error("JSON inválido.")
            if not isinstance(cuerpo, dict):
                return self._error("El cuerpo tiene que ser un objeto JSON.")
            if op == "vista":              # la vista con muchas capas no entra en la dirección: se pide por POST
                return self._vista({k: [json.dumps(v) if k == "s" else str(v)] for k, v in cuerpo.items() if v is not None})
            return self._operar(op, cuerpo)
        except (ErrorProyecto, presets.ErrorPreset, ErrorLote) as e:
            return self._error(str(e))
        except (TypeError, KeyError, AttributeError, ValueError, IndexError):
            return self._error("Pedido inválido: algún dato no es del tipo que se espera.")
        except Exception:
            return self._error("Error interno del programa.", 500)


    def _operar(self, op, c):
        p = self.estado.proyecto
        if op == "estado":
            return self._json({"ok": True, "proyecto": p.info() if p else None, "salida": self.estado.salida, "android": _en_android()})
        if op == "abrir_ruta":
            ruta = c.get("ruta")
            if not isinstance(ruta, str) or not ruta.strip():
                return self._error("Falta la ruta de la foto.")
            ruta = os.path.abspath(ruta)
            if os.path.splitext(ruta)[1].lower() not in EXT_FOTO and not formatos.es_raw(ruta):
                return self._error("Ese archivo no es una foto que se pueda editar.")
            if not os.path.isfile(ruta):
                return self._error("No encontré la foto: " + ruta)
            if os.path.getsize(ruta) > TOPE_SUBIDA:
                return self._error("La foto pesa más de 400 MB.")
            with open(ruta, "rb") as f:
                datos = f.read()
            nuevo = Proyecto.desde_bytes(datos, os.path.basename(ruta))
            with self.estado.candado:
                self.estado.proyecto, self.estado.ultimo = nuevo, None
            return self._json({"ok": True, "proyecto": nuevo.info()})
        if op == "presets":
            return self._json({"ok": True, "presets": presets.listar()})
        if op == "preset_borrar":
            presets.borrar(c.get("nombre"))
            return self._json({"ok": True, "presets": presets.listar()})
        if op == "elegir_carpeta":
            try:
                ruta = dialogo.elegir_carpeta(c.get("inicial") if isinstance(c.get("inicial"), str) else "",
                                              "Elegí la carpeta con las fotos" if c.get("para") == "entrada" else "Elegí dónde guardar")
            except dialogo.ErrorDialogo as e:
                return self._error(str(e))
            return self._json({"ok": True, "ruta": ruta})
        if op in ("exportar_estado", "exportar_cancelar"):
            if op == "exportar_cancelar":
                self.exportacion.cancelar()
            st = self.exportacion.estado()
            if st["ruta"] and self.estado.ultimo != st["ruta"] and not st["activo"]:
                self.estado.salida, self.estado.ultimo = os.path.dirname(st["ruta"]), st["ruta"]
                _avisar_a_la_galeria(st["ruta"])
            return self._json({"ok": True, "exportacion": st})
        if op == "lote_estado":
            return self._json({"ok": True, "lote": self.lote.estado()})
        if op == "lote_cancelar":
            self.lote.cancelar()
            return self._json({"ok": True, "lote": self.lote.estado()})
        if op == "lote_iniciar":
            cal, lado = c.get("calidad", 92), c.get("lado_max")
            if isinstance(cal, bool) or not isinstance(cal, int) or not 1 <= cal <= 100:
                return self._error("La calidad es un número entero de 1 a 100.")
            if lado is not None and (isinstance(lado, bool) or not isinstance(lado, int) or not 16 <= lado <= 100000):
                return self._error("El tamaño máximo es un número entero de 16 a 100000.")
            self.lote.iniciar(c.get("entrada"), c.get("preset") or None, c.get("salida"), c.get("formato", "jpg"), cal, lado,
                         bool(c.get("metadatos", False)), c.get("ampliar"))
            return self._json({"ok": True, "lote": self.lote.estado()})
        if p is None:
            return self._error("No hay ninguna foto abierta.", 409)
        if op == "preset_guardar":
            nom = presets.guardar(c.get("nombre"), p.estado["aj"], p.estado["capas"], p.recorte_para_preset() if c.get("con_recorte") else None)
            return self._json({"ok": True, "presets": presets.listar(), "nombre": nom})
        if op == "preset_aplicar":
            cont = presets.obtener(c.get("nombre"))
            p.aplicar_preset(cont)                                           # las capas de imagen de esta foto se quedan
        elif op == "cambiar":
            p.cambiar({k: c[k] for k in ("aj", "geo", "fondo", "capas") if k in c})
        elif op == "cajas":
            try:
                return self._json({"ok": True, "cajas": p.cajas_capas(imagen.normalizar(c["estado"]) if isinstance(c.get("estado"), dict) else None)})
            except (imagen.ErrorImagen, ErrorProyecto) as e:
                return self._error(str(e))
        elif op == "deshacer":
            p.deshacer()
        elif op == "rehacer":
            p.rehacer()
        elif op == "restablecer":
            p.restablecer()
        elif op == "borrar":
            dato = c.get("mascara")
            if not isinstance(dato, str):
                return self._error("Falta la máscara de lo que querés borrar.")
            try:
                m = formatos.abrir_imagen(io.BytesIO(base64.b64decode(dato.split(",")[-1], validate=True)))
                if m.width * m.height > 40_000_000:
                    return self._error("La máscara es demasiado grande.")
                m = m.convert("L")
            except (binascii.Error, ValueError, OSError):
                return self._error("La máscara no es una imagen válida.")
            p.borrar(m)
        elif op == "quitar_fondo":
            p.quitar_fondo(c.get("modelo", "persona"), recalcular=bool(c.get("recalcular", False)))
        elif op == "seleccionar":
            def _num(v):
                return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and 0 <= v <= 1
            toques, trazos, caja = c.get("toques", []), c.get("trazos", []), c.get("caja")
            if caja is not None and not (isinstance(caja, list) and len(caja) == 4 and all(_num(v) for v in caja)
                                         and caja[2] - caja[0] >= 0.005 and caja[3] - caja[1] >= 0.005):
                return self._error("La caja no es válida.")
            if (not isinstance(toques, list) or len(toques) > 24 or not all(
                    isinstance(t, list) and len(t) == 3 and _num(t[0]) and _num(t[1]) for t in toques)):
                return self._error("Los toques no son válidos.")
            if (not isinstance(trazos, list) or len(trazos) > 100 or not all(
                    isinstance(t, dict) and isinstance(t.get("r"), (int, float)) and not isinstance(t.get("r"), bool)
                    and 0 < t["r"] <= 0.25 and isinstance(t.get("p"), list) and 1 <= len(t["p"]) <= 3000
                    and all(isinstance(q, list) and len(q) == 2 and _num(q[0]) and _num(q[1]) for q in t["p"]) for t in trazos)):
                return self._error("Los trazos no son válidos.")
            m = p.seleccionar([(float(t[0]), float(t[1]), bool(t[2])) for t in toques],
                              [{"r": float(t["r"]), "mas": bool(t.get("mas")), "p": [[float(a), float(b)] for a, b in t["p"]]} for t in trazos],
                              tuple(float(v) for v in caja) if caja else None)
            from PIL import Image
            ov = Image.new("RGBA", (m.shape[1], m.shape[0]), (255, 109, 90, 0))
            ov.putalpha(Image.fromarray(m, "L").point(lambda v: 150 if v >= 128 else 0))
            ov.thumbnail((1024, 1024))
            buf = io.BytesIO()
            ov.save(buf, "PNG")
            return self._json({"ok": True, "mascara": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"),
                               "proyecto": p.info()})
        elif op == "seleccion_fondo":
            p.seleccion_como_fondo()
        elif op == "seleccion_borrar":
            p.seleccion_borrar()
        elif op == "muestra_ampliar":
            am = c.get("ampliar")
            if not isinstance(am, dict) or set(am) - {"factor", "modelo"}:
                return self._error("Los datos de «mejorar resolución» no son válidos.")
            antes, despues = p.muestra_ampliar(am.get("factor"), am.get("modelo", "foto"), c.get("x", 0.5), c.get("y", 0.5))

            def _png(im):
                b = io.BytesIO()
                im.convert("RGB").save(b, "PNG", compress_level=3)
                return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode("ascii")
            return self._json({"ok": True, "antes": _png(antes), "despues": _png(despues)})
        elif op == "exportar_iniciar":
            carpeta = c.get("carpeta") or self.estado.salida
            if not isinstance(carpeta, str) or not carpeta.strip():
                return self._error("Falta la carpeta.")
            self.exportacion.iniciar(p, carpeta, c.get("formato", "jpg"), c.get("calidad", 92), c.get("lado_max"),
                                bool(c.get("metadatos", False)), c.get("ampliar"))
            return self._json({"ok": True, "exportacion": self.exportacion.estado()})
        elif op == "exportar":
            carpeta = c.get("carpeta") or self.estado.salida
            if not isinstance(carpeta, str) or not carpeta.strip():
                return self._error("Falta la carpeta.")
            ruta = p.exportar(carpeta, c.get("formato", "jpg"), c.get("calidad", 92), c.get("lado_max"),
                              bool(c.get("metadatos", False)), ampliar=c.get("ampliar"))
            self.estado.salida, self.estado.ultimo = os.path.dirname(ruta), ruta
            _avisar_a_la_galeria(ruta)
            return self._json({"ok": True, "ruta": ruta, "proyecto": p.info()})
        elif op == "mostrar":
            if not self.estado.ultimo or not os.path.isfile(self.estado.ultimo):
                return self._error("Todavía no exportaste ninguna foto.")
            if _en_android():
                from motor import abrir_con_el_sistema
                abrir_con_el_sistema(self.estado.ultimo)           # en el teléfono se abre con la galería
            elif sys.platform == "win32":
                from motor import programa_de_windows
                subprocess.Popen([programa_de_windows("explorer"), "/select,", os.path.normpath(self.estado.ultimo)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", self.estado.ultimo])
            else:
                subprocess.Popen(["xdg-open", os.path.dirname(self.estado.ultimo)])
        else:
            return self._error("Operación desconocida.", 404)
        return self._json({"ok": True, "proyecto": p.info()})


def _avisar_a_la_galeria(ruta):
    """En el teléfono, que lo exportado aparezca enseguida en la galería."""
    if _en_android():
        from motor import avisar_a_la_galeria
        avisar_a_la_galeria(ruta)


def _en_android():
    try:
        from motor import es_android
    except ImportError:
        return False
    return es_android()


class _TrabajoLote:
    """El lote con la misma forma que un Trabajo, para que Moviola sepa si hay uno andando y pueda cancelarlo."""
    descripcion = "un lote de fotos"

    def __init__(self, lote):
        self._lote = lote

    def corriendo(self):
        return bool(self._lote.estado()["activo"])

    def cancelar(self):
        self._lote.cancelar()


class Aplicacion:
    """La foto abierta, el lote y la exportación en curso: una por programa."""

    def __init__(self):
        self.estado = Estado()
        self.lote = Lote()
        self.exportacion = Exportacion()

    def sin_exportar(self):
        p = self.estado.proyecto
        return bool(p is not None and p.sin_exportar())

    def trabajos(self):
        """Lo que está corriendo, con la forma de motor.trabajos.Trabajo (corriendo, descripcion, cancelar): Moviola lo suma a los suyos."""
        return (self.exportacion._trabajo, _TrabajoLote(self.lote))


class _Montaje(_Logica):
    """Aerografo atendiendo un pedido que recibió el servidor de Moviola (motor/servidor.py): usa el handler de ese pedido."""

    def __init__(self, h, app):
        self.h = h
        self.app = app
        self._leido = False

    close_connection = property(lambda self: self.h.close_connection, lambda self, v: setattr(self.h, "close_connection", v))

    def __getattr__(self, nombre):
        return getattr(self.h, nombre)


def atendedor(app):
    """La función que el ServidorLocal de Moviola llama por cada pedido de /<token>/aerografo/…"""
    def atender(h, metodo, segs, q):
        m = _Montaje(h, app)
        return m._get(segs, q) if metodo == "GET" else m._post(segs)
    return atender


def montar(servidor_local, app=None, prefijo="aerografo"):
    """Cuelga Aerografo del ServidorLocal de Moviola: sus páginas y su API quedan en /<token>/aerografo/. Devuelve la Aplicacion."""
    app = app or Aplicacion()
    servidor_local.montar(prefijo, atendedor(app))
    return app


def iniciar():
    """Arranca Aerografo sobre el servidor de Moviola. Devuelve (url, cerrar, esperar); None si no se encuentra el servidor de Moviola
    (Aerografo suelto: entonces se usa crear)."""
    try:
        from motor.servidor import ServidorLocal
    except ImportError:
        return None
    sl = ServidorLocal(os.path.join(AQUI, "sin-web"), {}, lambda *a, **k: None)      # la raíz del servidor no sirve páginas: todo va por el montaje
    montar(sl)
    return "http://127.0.0.1:%d/%s/aerografo/" % (sl.puerto, sl.token), sl.cerrar, sl.hilo.join


def crear(puerto=0, token=None):
    token = token or secrets.token_urlsafe(16)
    app = Aplicacion()
    estado = app.estado

    class Pedido(_Logica, BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "Aerografo"

        def log_message(self, *a):
            pass

        def _permitido(self):
            """Host y Origin tienen que ser los propios: frena que una página de internet le hable al servidor local."""
            puerto_real = self.server.server_address[1]
            validos = {"127.0.0.1:%d" % puerto_real, "localhost:%d" % puerto_real}
            if self.headers.get("Host", "") not in validos:
                return False
            origen = self.headers.get("Origin")
            return origen is None or origen.split("://", 1)[-1] in validos

        def _ruta(self):
            partes = urllib.parse.urlsplit(self.path)
            segs = [urllib.parse.unquote(p) for p in partes.path.split("/") if p]
            if not segs or not secrets.compare_digest(segs[0], token):
                return None, None
            return segs[1:], urllib.parse.parse_qs(partes.query)

        def do_GET(self):
            if not self._permitido():
                return self._error("Pedido no permitido.", 403)
            segs, q = self._ruta()
            if segs is None:
                return self._error("No encontrado.", 404)
            return self._get(segs, q)

        def do_POST(self):
            self._leido = False
            if not self._permitido():
                return self._error("Pedido no permitido.", 403)
            segs, _ = self._ruta()
            if segs is None:
                return self._error("No encontrado.", 404)
            return self._post(segs)

    Pedido.app = app

    class Servidor(ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            if not isinstance(sys.exc_info()[1], ConnectionError):   # un cliente que corta no es un error del servidor
                super().handle_error(request, client_address)

    servidor = Servidor(("127.0.0.1", puerto), Pedido)
    servidor.daemon_threads = True
    return servidor, token, estado
