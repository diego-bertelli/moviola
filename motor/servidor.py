# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
# Servidor local de la app. Escucha SOLO en 127.0.0.1 (puerto efimero) y sirve tres cosas:
#   - la interfaz (los archivos de web/),
#   - la API (POST /<token>/api/<metodo>, JSON) y los cuadros (GET /<token>/frame),
#   - el video o audio abierto, con soporte de Range (GET /<token>/media/...).
#
# Por que HTTP y no el puente de pywebview: asi la misma interfaz corre en una
# ventana nativa o en cualquier navegador (si en la otra PC falta WebView2), los
# cuadros viajan como imagen directa y no como base64, y el <video> tiene una URL
# http (el WebView rechaza file://: "Media load rejected by URL safety check").
#
# Seguridad (esto escucha en la maquina de una persona):
#   - el token aleatorio va en la ruta: sin el no se obtiene nada (404);
#   - se valida Host (contra DNS rebinding) y, en POST, Origin y Content-Type;
#   - solo se sirven archivos de web/ con extension permitida, sin salirse de la carpeta;
#   - la politica CSP de la pagina prohibe cargar o enviar cualquier cosa fuera de este
#     servidor: la garantia de "100% offline" la hace cumplir el navegador.
import json, mimetypes, os, re, secrets, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

TROZO = 64 * 1024
TOPE_TOKENS = 4096                  # direcciones de medios e imagenes que se recuerdan (solo rutas: no ocupan nada)
MAX_CUERPO = 16 * 1024 * 1024      # las palabras de una transcripcion de mas de una hora pasan de 1 MB

_TIPOS_MEDIO = {
    '.mp4': 'video/mp4', '.m4v': 'video/mp4', '.mov': 'video/quicktime',
    '.webm': 'video/webm', '.mkv': 'video/x-matroska', '.ogv': 'video/ogg',
    '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.aac': 'audio/aac',
    '.wav': 'audio/wav', '.flac': 'audio/flac', '.ogg': 'audio/ogg',
    '.oga': 'audio/ogg', '.opus': 'audio/ogg', '.weba': 'audio/webm',
    # imagenes de los efectos (el logo encima), para la vista previa: solo se sirven por /imagen/
    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.bmp': 'image/bmp',
}
_EXT_IMAGEN = ('.png', '.jpg', '.jpeg', '.webp', '.bmp')

_TIPOS_ESTATICOS = {
    '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml',
    '.png': 'image/png', '.ico': 'image/x-icon', '.json': 'application/json; charset=utf-8',
    '.woff2': 'font/woff2', '.woff': 'font/woff',
    '.webm': 'video/webm',          # el logo animado (los rodillos que giran), 50 KB
}

CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
       "font-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")      # frame-src: el modo Fotos, que es una página de este mismo servidor


def _csp():
    """La politica de la pagina. Solo en las pruebas con ventana en Linux (MOVIOLA_PRUEBA_EVAL, que una copia repartida ignora) se
    permite eval(): pywebview con GTK lo usa en evaluate_js para devolverle a la prueba lo que lee de la pagina."""
    from motor import gancho_de_prueba
    return CSP.replace("script-src 'self'", "script-src 'self' 'unsafe-eval'") if gancho_de_prueba("MOVIOLA_PRUEBA_EVAL") else CSP


def _rechazar_constante(nombre):
    raise ValueError('constante no valida: ' + nombre)


class _Pedido(BaseHTTPRequestHandler):
    # HTTP/1.1 para que el <video> pueda pedir rangos y reutilizar la conexion.
    protocol_version = 'HTTP/1.1'

    # una conexion que no manda nada (o manda el cuerpo a medias) se corta sola: no se queda ocupando un hilo para siempre
    timeout = 120

    def log_message(self, *a):
        pass  # sin ruido en la consola

    def handle(self):
        # El <video> abre y corta conexiones todo el tiempo, sobre todo en cada seek.
        # Sin esto, cada corte imprime un WinError 10053 y tapa los errores de verdad.
        try:
            super().handle()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError):
            pass

    # ------------------------------------------------------------ respuestas

    def _enviar(self, codigo, tipo, cuerpo=b'', extra=None, con_cuerpo=True):
        self.send_response(codigo)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(cuerpo)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        if self.close_connection:
            self.send_header('Connection', 'close')
        if tipo.startswith('text/html'):
            self.send_header('Content-Security-Policy', _csp())
        for clave, valor in (extra or {}).items():
            self.send_header(clave, valor)
        self.end_headers()
        if con_cuerpo and cuerpo:
            self.wfile.write(cuerpo)

    def _json(self, codigo, datos):
        cuerpo = json.dumps(datos, ensure_ascii=False, allow_nan=False).encode('utf-8')      # NaN no es JSON: la pagina no podria leerlo
        self._enviar(codigo, 'application/json; charset=utf-8', cuerpo)

    def _error(self, codigo, texto=''):
        self._enviar(codigo, 'text/plain; charset=utf-8', texto.encode('utf-8'))

    # ----------------------------------------------------------- autorizacion

    def _resto_autorizado(self, es_post):
        """Devuelve la ruta sin el token, o None (y ya respondio el error)."""
        ctx = self.server.ctx
        host = (self.headers.get('Host') or '').lower()
        if host not in ctx.hosts_validos:
            self._error(421, 'host no valido')   # DNS rebinding
            return None
        ruta = unquote(urlsplit(self.path).path)
        segmento = ruta[1:].split('/', 1)[0] if ruta.startswith('/') else ''
        if not segmento or not secrets.compare_digest(segmento.encode(), ctx.token.encode()):
            self._error(404)
            return None
        if not es_post and (self.headers.get('Sec-Fetch-Site') or '').lower() == 'cross-site':
            self._error(403, 'pedido desde otro sitio')      # otra pagina del navegador no puede pedir cuadros ni medios
            return None
        if es_post:
            origen = self.headers.get('Origin')
            if origen and origen.lower() not in ctx.origenes_validos:
                self._error(403, 'origen no valido')
                return None
            tipo = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            montada = ruta[len(segmento) + 2:].split('/', 1)[0] in ctx.montajes
            if tipo != 'application/json' and not montada:      # una aplicación montada juzga el tipo de sus propios pedidos
                self._error(415, 'se espera application/json')
                return None
        return ruta[len(segmento) + 2:]

    # ----------------------------------------------------------------- verbos

    def do_HEAD(self):
        self._atender(False, False)

    def do_GET(self):
        self._atender(True, False)

    def do_POST(self):
        self._atender(True, True)

    def _atender(self, con_cuerpo, es_post):
        # La conexion HTTP/1.1 se reutiliza: si un POST responde sin leer su cuerpo,
        # esos bytes se pegan al pedido siguiente ("[]GET /...") y lo rompen con un
        # 501. Por eso el cuerpo se consume SIEMPRE, antes de cualquier decision.
        # El token se comprueba ANTES de leer el cuerpo: sin el token, un programa cualquiera de la PC no hace leer 16 MB a Moviola.
        # Si se rechaza sin leerlo, la conexion se cierra (sus bytes no pueden pegarse al pedido siguiente).
        self._cuerpo = b''
        if es_post:
            self.close_connection = True              # hasta que el cuerpo se haya leido entero
        resto = self._resto_autorizado(es_post)
        if resto is None:
            return
        montaje = self.server.ctx.montajes.get(resto.split('/', 1)[0])
        if montaje is not None:
            return self._montado(montaje, resto, con_cuerpo, es_post)
        if es_post:
            try:
                largo = int(self.headers.get('Content-Length') or 0)
            except ValueError:
                largo = -1
            if largo < 0 or largo > MAX_CUERPO:
                return self._error(413 if largo > MAX_CUERPO else 400)
            self._cuerpo = self.rfile.read(largo) if largo else b''
            if len(self._cuerpo) != largo:
                return                                 # se corto a la mitad
            self.close_connection = False
        ctx = self.server.ctx
        try:
            if resto.startswith('api/'):
                if not es_post:
                    return self._error(405)
                return self._api(resto[4:])
            if es_post:
                return self._error(405)
            if resto == 'frame':
                return self._cuadro(con_cuerpo)
            if resto.startswith(('media/', 'extra/', 'imagen/')):
                return self._medio(resto, con_cuerpo)
            if resto == 'idioma.js' and ctx.idioma:
                # el idioma elegido y sus textos, antes que cualquier otro script (index.html lo carga primero): la página
                # se traduce sin mostrarse un instante en castellano
                return self._enviar(200, _TIPOS_ESTATICOS['.js'], ctx.idioma(), con_cuerpo=con_cuerpo)
            return self._estatico(resto or 'index.html', con_cuerpo)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            raise
        except Exception as e:
            ctx.registrar('servidor ' + self.path.replace(ctx.token, '<token>')[:60] + ' -> ' + repr(e))   # el token no va al disco
            self._error(500, 'error interno')

    # ---------------------------------------------------------------- montadas

    def _montado(self, atender, resto, con_cuerpo, es_post):
        """Una aplicación colgada de este servidor (ServidorLocal.montar): ya pasó el token, el Host, el Origin y el Sec-Fetch-Site.
        Ella lee su cuerpo, con su propio tope, y responde por este mismo handler."""
        ctx = self.server.ctx
        if not con_cuerpo:
            return self._error(405)                   # HEAD
        partes = urlsplit(self.path)
        if '/' not in resto:                          # /<token>/aerografo -> /<token>/aerografo/ (las direcciones relativas de la pagina cuelgan de la barra)
            self.send_response(301)
            self.send_header('Location', partes.path + '/' + ('?' + partes.query if partes.query else ''))
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        segs = [unquote(s) for s in resto.split('/')[1:] if s]
        self.close_connection = False                 # la aplicación lo vuelve a cerrar si deja un cuerpo sin leer
        try:
            atender(self, 'POST' if es_post else 'GET', segs, parse_qs(partes.query))
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            raise
        except Exception as e:
            ctx.registrar('servidor ' + self.path.replace(ctx.token, '<token>')[:60] + ' -> ' + repr(e))
            self.close_connection = True
            self._error(500, 'error interno')

    # ------------------------------------------------------------------- API

    def _api(self, nombre):
        ctx = self.server.ctx
        if nombre == 'latido':
            ctx.ultimo_latido = time.time()
            ctx.hubo_latido = True
            return self._json(200, {'ok': True})
        if nombre == 'adios':
            # la pagina se esta yendo (se cerro la pestaña, o se recarga: entonces enseguida llega el latido de la nueva)
            ctx.ultimo_adios = time.time()
            return self._json(200, {'ok': True})
        funcion = ctx.metodos.get(nombre)
        if funcion is None:
            return self._error(404)
        try:
            # NaN e Infinity no son JSON valido (Python los acepta igual): un NaN que entrara al modelo de
            # edicion lo corrompe en silencio y despues la pagina no puede leer ni la respuesta.
            args = json.loads(self._cuerpo.decode('utf-8') or '[]', parse_constant=_rechazar_constante)
        except (ValueError, RecursionError):          # (un cuerpo anidado miles de veces desborda la pila del analizador)
            return self._error(400, 'JSON invalido')
        if not isinstance(args, list):
            return self._error(400, 'se espera una lista de argumentos')
        resultado = funcion(*args)
        self._json(200, resultado if resultado is not None else {})

    def _cuadro(self, con_cuerpo):
        ctx = self.server.ctx
        consulta = parse_qs(urlsplit(self.path).query)
        try:
            n = int(consulta.get('n', ['0'])[0])
            ancho = int(consulta.get('w', ['540'])[0])
        except ValueError:
            return self._error(400, 'parametros invalidos')
        fid = consulta.get('f', [''])[0]
        if fid and not re.fullmatch(r's\d{1,6}', fid):
            return self._error(400, 'parametros invalidos')
        jpg = ctx.cuadro(n, ancho, fid) if fid else ctx.cuadro(n, ancho)       # f = de que archivo del proyecto (por defecto, el principal)
        if not jpg:
            return self._error(404, 'no hay cuadro')
        self._enviar(200, 'image/jpeg', jpg, con_cuerpo=con_cuerpo)

    # --------------------------------------------------------------- estaticos

    def _estatico(self, relativa, con_cuerpo):
        ctx = self.server.ctx
        extension = os.path.splitext(relativa)[1].lower()
        tipo = _TIPOS_ESTATICOS.get(extension)
        if tipo is None:
            return self._error(404)
        raiz = ctx.raiz_web
        candidato = os.path.normpath(os.path.join(raiz, relativa))
        # Sin salirse de web/ (../ , rutas absolutas, ADS de Windows).
        if os.path.commonpath([candidato, raiz]) != raiz or not os.path.isfile(candidato):
            return self._error(404)
        with open(candidato, 'rb') as f:
            self._enviar(200, tipo, f.read(), con_cuerpo=con_cuerpo)

    # ------------------------------------------------------------------ medio

    def _medio(self, resto, con_cuerpo):
        ctx = self.server.ctx
        partes = resto.split('/', 2)       # media/<token>/<nombre>, extra/<token>/<nombre> o imagen/<token>/<nombre>
        ruta = None
        if len(partes) >= 3:
            if partes[0] == 'media':
                if ctx.medio_ruta and secrets.compare_digest(partes[1].encode(), (ctx.medio_token or '').encode()):
                    ruta = ctx.medio_ruta
            elif partes[0] == 'imagen':
                with ctx._lock_tokens:
                    ruta = ctx.imagenes.get(partes[1])    # la imagen de un efecto: cada una con su token
            else:
                with ctx._lock_tokens:
                    ruta = ctx.extras.get(partes[1])      # audio extra: cada archivo con su propio token
        if not ruta or not os.path.isfile(ruta):
            return self._error(404)

        tam = os.path.getsize(ruta)
        extension = os.path.splitext(ruta)[1].lower()
        # Tabla propia: el registro de Windows no conoce flac, opus o m4a, y un
        # audio servido como video/mp4 puede ser rechazado por el reproductor.
        tipo = _TIPOS_MEDIO.get(extension) or mimetypes.guess_type(ruta)[0] or 'application/octet-stream'
        desde, hasta, codigo = 0, tam - 1, 200

        # El <video> pide rangos para arrancar y para cada seek. Sin esto no busca.
        cab = self.headers.get('Range')
        if cab:
            m = re.match(r'bytes=(\d*)-(\d*)\s*$', cab.strip())
            if m:
                a, b = m.group(1), m.group(2)
                if a:
                    desde = int(a)
                    hasta = min(int(b), tam - 1) if b else tam - 1
                elif b:
                    desde = max(0, tam - int(b))  # bytes=-N: los ultimos N
                codigo = 206

        if desde >= tam or desde > hasta:
            self.send_response(416)
            self.send_header('Content-Range', f'bytes */{tam}')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return

        largo = hasta - desde + 1
        self.send_response(codigo)
        self.send_header('Content-Type', tipo)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(largo))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if codigo == 206:
            self.send_header('Content-Range', f'bytes {desde}-{hasta}/{tam}')
        self.end_headers()
        if not con_cuerpo:
            return

        with open(ruta, 'rb') as f:
            f.seek(desde)
            resta = largo
            while resta > 0:
                datos = f.read(min(TROZO, resta))
                if not datos:
                    break
                try:
                    self.wfile.write(datos)
                except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                    return  # el <video> corta la conexion en cada seek: es normal
                resta -= len(datos)


class _Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass  # una conexion cortada por el reproductor no es un error


class ServidorLocal:
    """metodos: {nombre: funcion} que la interfaz puede llamar por POST /api/<nombre>.
    cuadro: funcion (n, ancho) -> bytes JPEG (o None)."""

    def __init__(self, raiz_web, metodos, cuadro, registrar=None, idioma=None):
        self.raiz_web = os.path.normpath(os.path.abspath(raiz_web))
        self.idioma = idioma                # funcion () -> bytes de idioma.js (el idioma y sus textos), o None
        self.metodos = dict(metodos)
        self.cuadro = cuadro
        self.registrar = registrar or (lambda texto: None)
        self.token = secrets.token_urlsafe(24)
        self.medio_ruta = None
        self.medio_token = None
        self.montajes = {}          # prefijo -> funcion (handler, 'GET'|'POST', segmentos, consulta): aplicaciones colgadas con montar()
        self.extras = {}            # token -> ruta: audios y videos de los medios para la vista previa
        self.imagenes = {}          # token -> ruta: imagenes de los efectos (el logo encima) para verlas en el visor
        self._lock_tokens = threading.Lock()      # los publican los hilos de pedidos y los de las copias para reproducir
        self.ultimo_latido = time.time()
        self.hubo_latido = False
        self.ultimo_adios = None

        self.srv = _Servidor(('127.0.0.1', 0), _Pedido)
        self.srv.ctx = self
        self.puerto = self.srv.server_address[1]
        self.hosts_validos = {f'127.0.0.1:{self.puerto}', f'localhost:{self.puerto}'}
        self.origenes_validos = {f'http://127.0.0.1:{self.puerto}', f'http://localhost:{self.puerto}'}
        self.hilo = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.hilo.start()

    def url_inicio(self):
        return f'http://127.0.0.1:{self.puerto}/{self.token}/index.html'

    def montar(self, prefijo, atender):
        """Cuelga una aplicacion de este servidor en /<token>/<prefijo>/. El servidor hace lo de siempre antes de entregarle el pedido
        (token, Host, Origin, Sec-Fetch-Site); ella decide el resto: sus rutas, el tipo y el tamano de su cuerpo."""
        if not re.fullmatch(r'[a-z][a-z0-9-]{0,30}', prefijo) or prefijo in ('api', 'frame', 'media', 'extra', 'imagen', 'idioma.js'):
            raise ValueError('prefijo no valido')
        self.montajes[prefijo] = atender

    def publicar(self, ruta):
        # Token nuevo por archivo: una URL vieja deja de servir.
        self.medio_ruta = os.path.abspath(ruta)
        self.medio_token = secrets.token_urlsafe(16)
        nombre = os.path.basename(ruta).replace(' ', '_')
        return f'http://127.0.0.1:{self.puerto}/{self.token}/media/{self.medio_token}/{nombre}'

    def publicar_extra(self, ruta):
        """URL para un audio extra (musica, locucion). A diferencia de publicar(), no invalida las anteriores:
        la vista previa puede necesitar varios a la vez (un video con 40 fotos tiene 40 medios). Mismo archivo, misma URL."""
        ruta = os.path.abspath(ruta)
        with self._lock_tokens:
            token = next((t for t, r in self.extras.items() if r == ruta), None)
            if token is None:
                token = secrets.token_urlsafe(16)
                self.extras[token] = ruta
                while len(self.extras) > TOPE_TOKENS:
                    self.extras.pop(next(iter(self.extras)))
        nombre = os.path.basename(ruta).replace(' ', '_')
        return f'http://127.0.0.1:{self.puerto}/{self.token}/extra/{token}/{nombre}'

    def publicar_imagen(self, ruta):
        """URL para la imagen de un efecto. Aparte de los audios (no los desplaza) y solo de imagenes. Mismo archivo, misma URL."""
        ruta = os.path.abspath(ruta)
        if os.path.splitext(ruta)[1].lower() not in _EXT_IMAGEN:
            raise ValueError('no es una imagen')
        with self._lock_tokens:
            token = next((t for t, r in self.imagenes.items() if r == ruta), None)
            if token is None:
                token = secrets.token_urlsafe(16)
                self.imagenes[token] = ruta
                while len(self.imagenes) > TOPE_TOKENS:
                    self.imagenes.pop(next(iter(self.imagenes)))
        nombre = os.path.basename(ruta).replace(' ', '_')
        return f'http://127.0.0.1:{self.puerto}/{self.token}/imagen/{token}/{nombre}'

    def segundos_desde_adios(self):
        """Segundos desde que la pagina aviso que se iba, si despues no volvio a latir (una recarga late enseguida); si no, None."""
        a = self.ultimo_adios
        if a is None or (self.hubo_latido and self.ultimo_latido > a):
            return None
        return time.time() - a

    def segundos_sin_latido(self):
        """None si la pagina nunca mando un latido (todavia no cargo)."""
        return (time.time() - self.ultimo_latido) if self.hubo_latido else None

    def cerrar(self):
        try:
            self.srv.shutdown()
            self.srv.server_close()
        except Exception:
            pass
