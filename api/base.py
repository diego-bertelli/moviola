# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Lo que comparten app.py y las partes de la API (api/*.py): los imports, el registro, los mensajes de error,
las herramientas y las constantes. Antes era el comienzo de app.py; se movió sin cambios (fase D del plan)."""
import base64, copy, io, json, math, os, shutil, subprocess, sys, tempfile, threading, time, traceback

# Con pythonw lanzado por `start`, sys.stdout y sys.stderr son None: sin esta
# guarda, la app muere en esta linea y no queda ni rastro, porque no hay consola.
for _flujo in (sys.stdout, sys.stderr):
    if _flujo is not None:
        try:
            _flujo.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # la carpeta del programa (api/ está adentro)

# Las herramientas que vienen con el programa (bin/ffmpeg.exe en la version portatil) van primero en el PATH:
# asi anda en una PC donde ffmpeg no esta instalado.
_BIN = os.path.join(AQUI, 'bin')
if os.path.isdir(_BIN):
    os.environ['PATH'] = _BIN + os.pathsep + os.environ.get('PATH', '')

from motor import abrir_con_el_sistema, avisar_a_la_galeria, carpeta_datos_usuario, es_android, falta_componente      # motor/__init__.py no importa nada pesado


def _carpeta_de_datos():
    """Donde se escriben el registro, los ajustes y el cache: al lado del programa si se puede escribir ahi
    (carpeta propia, pendrive); si no (Archivos de programa, carpeta de red de solo lectura), en el perfil."""
    en_perfil = carpeta_datos_usuario()
    if os.path.isfile(os.path.join(AQUI, '.moviola-instalado')) or os.path.isfile(os.path.join(AQUI, '.moviola-deb')) or es_android():
        # Instalada con el instalador: los ajustes, el registro y la cache (hasta 5 GB) no van dentro de la carpeta del programa
        # (desinstalar o actualizar no tiene que llevarselos).
        try:
            os.makedirs(en_perfil, mode=0o700, exist_ok=True)
            return en_perfil
        except OSError:
            pass
    try:
        marca = os.path.join(AQUI, '.escritura-%d' % os.getpid())
        with open(marca, 'w') as f:
            f.write('x')
        os.remove(marca)
        return AQUI
    except OSError:
        try:
            os.makedirs(en_perfil, mode=0o700, exist_ok=True)
            return en_perfil
        except OSError:
            return tempfile.gettempdir()


DATOS = _carpeta_de_datos()


def probar_escritura(carpeta, extension=None):
    """Crea y borra un archivo temporal en la carpeta; levanta OSError si no se puede escribir ahí.
    Primero sin extensión (lo de siempre). Si no, con la extensión de lo que se va a escribir: desde Android 11 las carpetas
    Movies, Music y Pictures solo dejan crear archivos de su tipo, y un archivo sin extensión se rechaza aunque se pueda escribir.
    Sin `extension` (todavía no se sabe qué se va a escribir) alcanza con que acepte un video, un audio o una imagen."""
    ultimo = None
    for sufijo in ('', extension) if extension else ('', '.mp4', '.mp3', '.jpg'):
        try:
            tempfile.NamedTemporaryFile(dir=carpeta, prefix='.moviola-', suffix=sufijo, delete=True).close()
            return
        except OSError as e:
            ultimo = e
    raise ultimo


def _carpeta_xdg(variable, por_defecto, si_no):
    """En Linux, con los datos en el perfil (~/.local/share/moviola), cada cosa va donde la buscan los programas de limpieza y
    de copias de seguridad (auditoria, L8): el registro en $XDG_STATE_HOME/moviola (~/.local/state) y el cache en
    $XDG_CACHE_HOME/moviola (~/.cache, que las copias de seguridad saltean). En Windows y en una copia portatil, `si_no`."""
    if os.name == 'nt' or DATOS != carpeta_datos_usuario():
        return si_no
    base = os.environ.get(variable) or os.path.join(os.path.expanduser('~'), *por_defecto)
    carpeta = os.path.join(base, 'moviola')
    try:
        os.makedirs(carpeta, mode=0o700, exist_ok=True)
        return carpeta
    except OSError:
        return si_no


REGISTROS = _carpeta_xdg('XDG_STATE_HOME', ('.local', 'state'), DATOS)
CACHE = _carpeta_xdg('XDG_CACHE_HOME', ('.cache',), os.path.join(DATOS, 'cache'))
if CACHE != os.path.join(DATOS, 'cache') and os.path.isdir(os.path.join(DATOS, 'cache')):
    # el cache de antes (hasta 5 GB) estaba en la carpeta de datos: se muda (o se borra, si esta en otro disco: es cache)
    try:
        os.rmdir(CACHE)
        os.replace(os.path.join(DATOS, 'cache'), CACHE)
    except OSError:
        shutil.rmtree(os.path.join(DATOS, 'cache'), ignore_errors=True)
        os.makedirs(CACHE, mode=0o700, exist_ok=True)
AQUI_LOG = os.path.join(REGISTROS, 'ultimo-error.log')


def _anotar_falla(tipo, valor, rastro):
    # pythonw no tiene donde escribir: si algo explota, queda en un archivo al lado del .py.
    try:
        with open(AQUI_LOG, 'w', encoding='utf-8') as f:
            f.write('El editor no pudo arrancar.' + os.linesep * 2)
            traceback.print_exception(tipo, valor, rastro, file=f)
    except Exception:
        pass
    if sys.stderr is not None:
        traceback.print_exception(tipo, valor, rastro, file=sys.stderr)


sys.excepthook = _anotar_falla

AQUI_REGISTRO = os.path.join(REGISTROS, 'editor.log')


def _registrar(texto):
    """Deja una nota en editor.log. Sirve para soporte. Al pasar de 256 KB pasa a editor.log.1 (se pisa el .1 anterior): no se
    pierde el rastro justo cuando hay muchos errores."""
    try:
        if os.path.exists(AQUI_REGISTRO) and os.path.getsize(AQUI_REGISTRO) > 256 * 1024:
            os.replace(AQUI_REGISTRO, AQUI_REGISTRO + '.1')
        with open(AQUI_REGISTRO, 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S') + ' ' + texto + os.linesep)
    except Exception:
        pass


def _fps_numero(valor):
    """Los cuadros por segundo del exportador pueden venir como '30000/1001': a numero (o None)."""
    try:
        if valor is None:
            return None
        if isinstance(valor, str) and '/' in valor:
            a, b = valor.split('/', 1)
            return round(float(a) / float(b), 3)
        return round(float(valor), 3)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _explicar(e):
    """Mensaje para una persona, no para un programador."""
    nombre = type(e).__name__
    if nombre == 'InvalidDataError':
        return 'No lo reconozco como video ni como audio. Puede estar dañado o ser de otro tipo.'
    if nombre in ('FileNotFoundError', 'PermissionError'):
        return 'No pude leer el archivo. Revisá que exista y que no esté abierto en otro programa.'
    if isinstance(e, ValueError):
        return str(e)
    return 'Motivo: ' + str(e)


from motor import cuadros                       # con qué se leen los archivos: PyAV si está, o ffprobe y ffmpeg (Android)
from motor.cuadros import Video, SinVideo
from motor.audio import picos, picos_rango as picos_en_rango, pico_de_tramo
from motor.tiras import tira
from motor.servidor import ServidorLocal

from motor.proyecto import Proyecto, ErrorEdicion, buscar_archivo, es_ruta_de_red, revisar_datos, PARTES_PARCIALES, PISTAS_DE_VIDEO_MAX
from motor import efectos as efectos_mod
from motor import programa_de_windows
from motor import fotos as fotos_mod
from motor import limpiar_voz as limpiar_voz_mod
from motor.trabajos import Trabajo
from motor import idiomas as idiomas_mod
try:
    from motor import sin_recodificar as sin_recodificar_mod
except ImportError:
    sin_recodificar_mod = None
try:
    from motor import sincronizar as sincro_mod
except ImportError:                       # sin numpy: la sincronizacion por el sonido no esta
    sincro_mod = None
try:
    from motor import ritmo as ritmo_mod
except ImportError:                       # sin numpy: no se puede buscar el ritmo de la musica
    ritmo_mod = None
def _opcional(modulo):
    """Una parte del motor sin la que Moviola igual abre: si no carga (falta una biblioteca, un error), queda en None, se anota
    en el registro y la función que la usa avisa que no está."""
    import importlib
    try:
        return importlib.import_module('motor.' + modulo)
    except Exception as e:
        _registrar('no pude cargar motor.%s: %r' % (modulo, e))
        return None


silencios_mod = _opcional('silencios')        # sin esto se puede editar y exportar igual
descargas_mod = _opcional('descargas')
ia_video_mod = _opcional('ia_video')
caras_mod = _opcional('caras')
objetos_mod = _opcional('objetos')
fondo_mod = _opcional('fondo')
separar_mod = _opcional('separar')
medidores_mod = _opcional('medidores')
capitulos_mod = _opcional('capitulos')
escenas_mod = _opcional('escenas')
subtitulos_mod = _opcional('subtitulos')
componentes_mod = _opcional('componentes')    # los modelos de subtítulos que el teléfono baja desde la app
traducir_mod = _opcional('traducir')
lotes_mod = _opcional('lotes')
proxy_mod = _opcional('proxy')                # sin el proxy la app anda igual: solo no suena lo que el WebView no reproduce
exportar_mod = _opcional('exportar')          # sin el exportador se puede editar, pero no exportar
animaciones_mod = _opcional('animaciones')    # las animaciones Lottie ya dibujadas (el efecto «Animación encima»)
gpu_mod = _opcional('gpu')                    # sin esto la app anda igual, solo por el procesador

try:
    from motor.proxy import Cancelado as _Cancelado
except Exception:
    class _Cancelado(Exception):
        pass


def _proceso_vivo(pid):
    """Si el proceso `pid` sigue corriendo (para saber si una copia de recuperacion es de otra Moviola abierta)."""
    if sys.platform == 'win32':
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))         # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            codigo = ctypes.c_ulong()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == 259     # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def _no_constante(nombre):
    raise ValueError('numero no valido en el archivo: ' + nombre)       # NaN e Infinity no entran al modelo


# El dialogo ofrece todo por defecto: ffmpeg lee muchisimos formatos mas de los
# que conviene listar, y si no se puede abrir la app lo explica.
_EXT_VIDEO = 'mp4;mov;m4v;mkv;avi;webm;mpg;mpeg;ts;mts;m2ts;wmv;flv;3gp;mxf;ogv;vob;asf;divx'
_EXT_AUDIO = 'mp3;wav;flac;m4a;aac;ogg;oga;opus;wma;aiff;aif;ac3;amr;mka'
_TODAS = (_EXT_VIDEO + ';' + _EXT_AUDIO).split(';')
EXT_PROYECTO = '.moviola'
_EXT_FOTO = ';'.join(fotos_mod.EXTENSIONES)
TIPOS = (
    'Video audio fotos y proyectos (' + ';'.join('*.' + e for e in _TODAS + list(fotos_mod.EXTENSIONES + fotos_mod.SOLO_EN_FOTOS) + ['moviola']) + ')',
    'Video y audio (' + ';'.join('*.' + e for e in _TODAS) + ')',
    'Todos los archivos (*.*)',
)
# «Editar un audio»: solo los audios (en el teléfono el selector muestra los tipos con nombre, así que ahí no aparecen los videos).
TIPOS_AUDIO = (
    'Audio (' + ';'.join('*.' + e for e in _EXT_AUDIO.split(';')) + ')',
    'Todos los archivos (*.*)',
)
TIPOS_MEDIOS = (
    'Videos y fotos (' + ';'.join('*.' + e for e in _EXT_VIDEO.split(';') + list(fotos_mod.EXTENSIONES)) + ')',
    'Video y audio (' + ';'.join('*.' + e for e in _TODAS) + ')',
    'Todos los archivos (*.*)',
)
# «Crear un proyecto»: videos, fotos y audios juntos.
TIPOS_PROYECTO = (
    'Videos fotos y audios (' + ';'.join('*.' + e for e in _TODAS + list(fotos_mod.EXTENSIONES)) + ')',
    'Todos los archivos (*.*)',
)
TIPOS_FOTOS = (
    'Fotos y videos (' + ';'.join('*.' + e for e in list(fotos_mod.EXTENSIONES) + _EXT_VIDEO.split(';')) + ')',
    'Fotos (' + ';'.join('*.' + e for e in fotos_mod.EXTENSIONES) + ')',
    'Todos los archivos (*.*)',
)


def _es_video_por_nombre(ruta):
    """Un video por su extensión (para «Video con fotos», que mezcla fotos y videos). Las fotos (también un GIF) no cuentan."""
    return not fotos_mod.es_foto(ruta) and os.path.splitext(str(ruta))[1].lower().lstrip('.') in _EXT_VIDEO.split(';')
# el cuadro del video cuando se arma desde fotos (fase 21)
FORMATOS_FOTOS = {'horizontal': (1920, 1080), 'vertical': (1080, 1920), 'cuadrado': (1080, 1080)}
FPS_FOTOS = 30.0

# Lo que la interfaz puede pedirle al modelo de edicion (motor/proyecto.py).
OPERACIONES_EDICION = ('dividir', 'borrar_rango', 'borrar_rangos', 'borrar_grupo', 'recortar_a', 'fade', 'fade_grupo', 'volumen',
                       'silenciar', 'aplicar_a_tramo', 'mover_clip', 'colocar_audio', 'anclar_audio', 'eliminar_clip', 'desenlazar', 'cambiar_pista_audio',
                       'agregar_efecto', 'quitar_efecto', 'cambiar_efecto', 'activar_efecto', 'mover_efecto',
                       'poner_transicion', 'quitar_transicion', 'velocidad', 'reversa', 'repetir_grupo', 'ducking',
                       'insertar_fuente', 'mover_grupo', 'subtitulos_poner', 'subtitulo_agregar', 'subtitulo_cambiar', 'subtitulo_quitar', 'subtitulos_borrar', 'subtitulos_traducidos',
                       'subtitulos_estilo', 'subtitulos_al_dia', 'dividir_varios', 'palabras_borrar', 'palabras_acortar_pausas', 'palabra_cambiar', 'recortar_borde',
                       'clave_poner', 'claves_poner', 'clave_quitar', 'clave_mover', 'clave_curva', 'claves_borrar',
                       'objeto_poner', 'objeto_nombre', 'objeto_quitar',
                       'ritmo_quitar', 'ritmo_doble', 'ritmo_mitad', 'ritmo_marca', 'deshacer', 'rehacer',
                       # un video encima de otro. «poner_encima» y «mover_clip» pasan por la API con el tope de pistas de este
                       # sistema (api/edicion.py): la página no lo elige
                       'poner_encima', 'capa_cambiar',
                       # tramos en negro en la pista principal, y pasar un clip de una línea a otra («pasar_arriba» lleva el mismo tope)
                       'dejar_en_negro', 'dejar_en_negro_rango', 'cerrar_hueco', 'pasar_arriba', 'bajar_a_la_principal')

# Lo que el elemento <audio>/<video> del WebView puede reproducir sin convertir.
_AUDIO_WEB_EXT = {'.mp3', '.m4a', '.aac', '.wav', '.ogg', '.oga', '.opus', '.flac'}
_AUDIO_WEB_CODEC = {'mp3', 'mp3float', 'aac', 'vorbis', 'opus', 'flac',
                    'pcm_s16le', 'pcm_s24le', 'pcm_s32le', 'pcm_u8', 'pcm_f32le'}


def _hay_ventana_gtk():
    """Linux: True si se puede abrir la ventana propia (pywebview con GTK 3 y WebKit2, de python3-gi) y hay una pantalla. Prueba
    WebKit2 4.1 y después 4.0, en el mismo orden que pywebview, para no pedir otra versión que la que va a usar."""
    if sys.platform == 'win32' or not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        return False
    try:
        import gi
        gi.require_version('Gtk', '3.0')
        for v in ('4.1', '4.0'):
            try:
                gi.require_version('WebKit2', v)
                break
            except ValueError:
                continue
        else:
            return False
        from gi.repository import Gtk, WebKit2  # noqa: F401
        import webview
        return hasattr(webview.Window, 'run_js')         # pywebview 6 o más nuevo (ver L4 en la auditoría)
    except Exception:
        return False


def _hay_ventana_propia():
    """True si Moviola puede abrir su propia ventana: WebView2 en Windows, GTK con WebKit2 en Linux. Si no, va al navegador."""
    return _hay_webview2() if sys.platform == 'win32' else _hay_ventana_gtk()


def _hay_webview2():
    """True si el runtime de WebView2 esta instalado (Windows 11 lo trae)."""
    if sys.platform != 'win32':
        return False
    try:
        import winreg
        guid = r'{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
        sitios = (
            (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients' + '\\' + guid),
            (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\EdgeUpdate\Clients' + '\\' + guid),
            (winreg.HKEY_CURRENT_USER, r'SOFTWARE\Microsoft\EdgeUpdate\Clients' + '\\' + guid),
        )
        for raiz, sub in sitios:
            try:
                with winreg.OpenKey(raiz, sub) as clave:
                    version = winreg.QueryValueEx(clave, 'pv')[0]
                    if version and version != '0.0.0.0':
                        return True
            except OSError:
                continue
    except Exception:
        pass
    return False


SELECTOR = None                   # el selector de archivos dentro de la pagina (api/selector.py): en Android y, desde la 1.5.3, tambien en la PC; lo pone el arranque
PREFIERE_EL_DEL_SISTEMA = False   # en la PC: la persona dejo fijo el selector del sistema (ajuste «selector», api/selector.py selector_preferencia)
_COLA_PRINCIPAL = None            # en modo navegador: los dialogos se piden por aca y los atiende el hilo principal
_LOCK_TK = threading.Lock()


def _con_tk(dialogo):
    """Corre `dialogo(filedialog)` con una ventana raiz de tkinter oculta. Tk no es seguro fuera del hilo principal: en modo navegador
    (donde el hilo principal solo espera) el pedido se le pasa a el; si no, por lo menos va de a uno."""
    def correr():
        import tkinter
        from tkinter import filedialog
        raiz = tkinter.Tk()
        raiz.withdraw()
        try:
            raiz.attributes('-topmost', True)
            return dialogo(filedialog)
        finally:
            raiz.destroy()

    cola = _COLA_PRINCIPAL
    if cola is None or threading.current_thread() is threading.main_thread():
        with _LOCK_TK:
            return correr()
    caja, listo = {}, threading.Event()
    cola.put((correr, caja, listo))
    listo.wait()
    if 'error' in caja:
        raise caja['error']
    return caja.get('valor')


def _tipos_tk(tipos):
    """Los tipos de archivo como los pide pywebview («Fotos (*.jpg;*.png)») -> como los pide tkinter ([('Fotos', '*.jpg *.png')])."""
    import re
    out = []
    for t in tipos:
        m = re.match(r'^(.*?)\s*\(([^()]*)\)\s*$', t)
        out.append((m.group(1), m.group(2).replace(';', ' ')) if m else (t, '*.*'))
    return out


def _tipo_traducido(tipo):
    """'Fotos (*.jpg;*.png)' -> 'Photos (*.jpg;*.png)': se traduce el nombre, no las extensiones."""
    nombre, _, resto = tipo.partition(' (')
    return idiomas_mod.tr(nombre) + (' (' + resto if resto else '')


def _tipo_para_pywebview(tipo):
    """pywebview solo acepta letras, números y espacios en el nombre de un tipo de archivo, y si no levanta ValueError antes
    de abrir el cuadro. Una traducción con comas («Video, audio, photos and projects», «動画、音声、写真») dejaba sin
    «Editar un video» y sin «Crear un proyecto» a ocho de los diez idiomas. Lo que no es letra, número o espacio, se vuelve espacio."""
    import re
    nombre, parentesis, resto = tipo.partition(' (')
    return ' '.join(re.sub(r'[^\w ]', ' ', nombre).split()) + parentesis + resto


def _elegir(ventana, modo, titulo, tipos=(), carpeta=None, nombre=None, extension=None):
    """El selector de archivos, el mismo para todos los «Elegir…». Por defecto el de Moviola, que dibuja la pagina (SELECTOR,
    api/selector.py: con miniaturas, en Android, Windows y Linux). El del sistema, con la ventana de Moviola el de pywebview y en
    modo navegador (ventana None) el de tkinter, con los mismos tipos de archivo, se usa si la persona lo dejo fijo, si pidio
    «Usar el del sistema…» o si no hay selector de Moviola.
    modo: 'uno', 'varios', 'carpeta' o 'guardar' (con carpeta, nombre y extension de partida).
    Devuelve la ruta ('' si se canceló), o con 'varios' la lista (vacía si se canceló). Si el selector falla, la excepción sube:
    cada «Elegir…» avisa a su manera."""
    titulo = idiomas_mod.tr(titulo)
    tipos = tuple(_tipo_traducido(t) for t in tipos)
    if SELECTOR is not None and (es_android() or not PREFIERE_EL_DEL_SISTEMA):
        from api.selector import UsarElDelSistema
        try:
            return SELECTOR.pedir(modo, titulo, tipos, carpeta, nombre, extension)      # lo dibuja la pagina
        except UsarElDelSistema:
            pass                                                                         # sigue con el mismo pedido, en el del sistema
    if ventana is not None:
        import webview
        tipos = tuple(_tipo_para_pywebview(t) for t in tipos)
        if modo == 'carpeta':
            v = ventana.create_file_dialog(webview.FileDialog.FOLDER)
        elif modo == 'guardar':
            v = ventana.create_file_dialog(webview.FileDialog.SAVE, directory=carpeta, save_filename=nombre, file_types=tuple(tipos))
        else:
            v = ventana.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=(modo == 'varios'), file_types=tuple(tipos))
    else:
        filtros = _tipos_tk(tipos)
        if modo == 'carpeta':
            v = _con_tk(lambda fd: fd.askdirectory(title=titulo))
        elif modo == 'guardar':
            v = _con_tk(lambda fd: fd.asksaveasfilename(title=titulo, initialdir=carpeta, initialfile=nombre,
                                                        defaultextension=extension or '', filetypes=filtros))
        elif modo == 'varios':
            v = _con_tk(lambda fd: list(fd.askopenfilenames(title=titulo, filetypes=filtros)))
        else:
            v = _con_tk(lambda fd: fd.askopenfilename(title=titulo, filetypes=filtros))
    if modo == 'varios':
        return list(v) if isinstance(v, (list, tuple)) else ([v] if v else [])
    return v[0] if isinstance(v, (list, tuple)) and v else (v or '')


def _dialogo_tkinter():
    """«Editar un video» en modo navegador (las pruebas lo reemplazan para no abrir un selector de verdad)."""
    return _elegir(None, 'uno', 'Abrir un video, un audio, una foto o un proyecto', TIPOS)


VERSION = '2.1.0'
_FFMPEG_VERSION = []


def _version_ffmpeg():
    """La version del ffmpeg que usa el programa (se pregunta una sola vez)."""
    if not _FFMPEG_VERSION:
        texto = ''
        try:
            from motor import herramienta
            exe = herramienta('ffmpeg')
            if os.path.isfile(exe):
                r = subprocess.run([exe, '-version'], capture_output=True, text=True, timeout=10,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                primera = (r.stdout or '').splitlines()[0] if r.stdout else ''
                texto = primera.replace('ffmpeg version ', '').split(' Copyright')[0].strip()
        except Exception:
            texto = ''
        _FFMPEG_VERSION.append(texto)
    return _FFMPEG_VERSION[0]


# Exportar pasa el grafo de filtros por archivo: «-/filter_complex» desde FFmpeg 7, «-filter_complex_script» en el 6
# (motor.opcion_grafo_en_archivo). En Windows el paquete trae el suyo (7 o más); en Linux se usa el del sistema.
FFMPEG_MINIMO = 7 if os.name == 'nt' else 6


def _ffmpeg_viejo():
    """Un texto si el FFmpeg de esta PC es anterior al que necesita Moviola; None si esta bien o no se sabe (una version de
    desarrollo como «N-12345-g...» no dice el numero)."""
    import re
    m = re.match(r'n?(\d+)\.', _version_ffmpeg() or '')
    if m and int(m.group(1)) < FFMPEG_MINIMO:
        como = ('Instalá Moviola con su instalador (trae el suyo) o actualizá FFmpeg.' if os.name == 'nt' else
                'Linux Mint 22 y Ubuntu 24.04 traen uno que sirve.')
        return ('El FFmpeg de esta computadora es la versión %s y Moviola necesita la %d o más nueva: con esta no se puede exportar. '
                % (_version_ffmpeg(), FFMPEG_MINIMO) + como)
    return None


# Todo lo de arriba, también lo que empieza con «_»: las partes de la API lo usan con `from api.base import *`.
__all__ = [n for n in list(globals()) if not n.startswith('__')]
