# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
# Editor de video local. Arranca la ventana nativa (o el navegador) y expone el motor.
# Uso:  python app.py [archivo]          ventana nativa (WebView2)
#       python app.py --navegador [archivo]   en el navegador, si falta WebView2
#
# La API que llama la página está partida por tema en api/ (fase D del plan): api/base.py tiene lo que comparten (imports,
# registro, mensajes de error, constantes) y cada api/<tema>.py, una parte de la clase. Acá quedan la clase que las junta, lo
# que toca a todos los trabajos a la vez (ocupada, cerrar) y el arranque de la ventana o del navegador.
from api.base import *  # noqa: F401,F403
from api import base as _base
from api.proyecto import ProyectoAPI
from api.edicion import EdicionAPI
from api.medios import MediosAPI
from api.exportar import ExportarAPI
from api.ia import IAAPI
from api.descargas import DescargasAPI
from api.sistema import SistemaAPI


class API(ProyectoAPI, EdicionAPI, MediosAPI, ExportarAPI, IAAPI, DescargasAPI, SistemaAPI):
    def __init__(self):
        self.video = None
        self._detector_caras = None
        self._recortador = None       # el modelo que quita el fondo, para «Ver cómo queda en este cuadro»   # el modelo de caras queda cargado entre un «Ver las caras» y otro
        self.ruta = None
        self.ruta_proyecto = None     # el archivo .moviola donde se guardo (o de donde se abrio) este proyecto
        self._cambios = 0             # cuantas veces cambio el proyecto desde que se abrio
        self._cambios_guardados = 0   # el valor de _cambios cuando se guardo por ultima vez
        self._temporizador_recup = None
        self._recup_ofrecida = None   # la copia de un cierre anterior que se mostro en la pantalla de inicio
        self.fid_principal = None     # el archivo que esta abierto en el visor (el primer video del proyecto)
        self.videos = {}              # fid -> Video ya abierto de los OTROS videos del proyecto (los cuadros del visor)
        self.medios = {}              # fid -> lo que la interfaz necesita saber de cada archivo del panel de medios
        self.proxies = {}             # fid -> estado de la copia de reproduccion de un video que no es el principal
        self.temp = tempfile.mkdtemp(prefix='editor-video-')
        self.servidor = None          # se asigna en main(): ServidorLocal
        self.ventana = None           # ventana de pywebview, si hay
        self.archivo_inicial = None
        self.lock = threading.Lock()
        self._lock_ajustes = threading.RLock()
        # Proyecto de edicion (motor/proyecto.py): se arma al abrir un archivo.
        self.proyecto = None
        self.picos_fuentes = {}
        self._lock_proyecto = threading.Lock()
        self._lock_abrir = threading.RLock()
        self._lock_modelos = threading.Lock()      # cargar y usar los modelos de IA que quedan en memoria (caras, fondo, traducir)       # abrir un archivo es una sola operacion (ver _abrir)
        # Trabajos largos en segundo plano (motor/trabajos.py): uno de cada clase a la vez; exportar y los presets se excluyen.
        def _clases(*cosas):
            return tuple(getattr(m, n) for m, n in cosas if m is not None and hasattr(m, n))
        comun = dict(registrar=_registrar, explicar=_explicar, cancelado=(_Cancelado,))
        self.tr_export = Trabajo('exportando', 'una exportación', 'Ya hay una exportación en curso.', 'No pude exportar. ',
                                 conocidos=_clases((exportar_mod, 'ExportError')), registrar_conocidos=True, **comun)
        self.tr_lote = Trabajo('procesando', 'un preset sobre varios archivos', 'Ya hay un preset procesando archivos.', 'No pude procesar. ',
                               inicial='ninguno', al_fallar={'resultados': []}, **comun)
        self.tr_export.excluir_con(self.tr_lote, 'Hay un preset procesando archivos: esperá a que termine o cancelalo.',
                                   'Hay una exportación en curso: esperá a que termine.')
        self.tr_transcripcion = Trabajo('transcribiendo', 'una transcripción', 'Ya hay una transcripción en curso.', 'No pude transcribir. ',
                                        conocidos=_clases((subtitulos_mod, 'ErrorSubtitulo'), (exportar_mod, 'ExportError')), **comun)
        self.tr_traduccion = Trabajo('traduciendo', 'una traducción', 'Ya hay una traducción en curso.', 'No pude traducir. ',
                                     conocidos=_clases((traducir_mod, 'ErrorTraducir')),
                                     registrar=_registrar, explicar=_explicar, cancelado=_clases((traducir_mod, 'Cancelado')) + (_Cancelado,))
        self.tr_seguimiento = Trabajo('siguiendo', 'el seguimiento de un objeto', 'Ya se está siguiendo un objeto.', 'No pude seguir el objeto. ',
                                      conocidos=_clases((objetos_mod, 'ErrorObjetos')), inicial='ninguno', **comun)
        self.tr_fotos = Trabajo('armando', 'el video con fotos', 'Ya se están preparando fotos.', 'No pude preparar las fotos. ',
                                conocidos=_clases((fotos_mod, 'ErrorFoto')), inicial='ninguno', **comun)
        self.tr_descarga = Trabajo('bajando', 'una descarga', 'Ya hay una descarga en curso.', 'No pude bajar el video. ',
                                   conocidos=_clases((descargas_mod, 'ErrorDescarga')), **comun)
        # En este orden se nombran en «¿cerrar igual?»: lo que más se pierde primero.
        self.trabajos = (self.tr_export, self.tr_lote, self.tr_transcripcion, self.tr_traduccion, self.tr_seguimiento,
                         self.tr_fotos, self.tr_descarga)
        self._ultima_descarga = None
        self._ultimo_export = None    # lo que abre «Mostrar en la carpeta» (lo escribe exportar o un preset)
        self._traductor = None        # los modelos de traducción quedan cargados entre una traducción y otra
        self._rastreador = None         # SAM 2 queda cargado entre una marca y otra
        self._lock_rastreador = threading.Lock()
        # Proxy de reproduccion (formatos que el WebView no puede reproducir).
        self.cache = os.path.join(DATOS, 'cache')
        self.estado_proxy = {'ruta': None, 'estado': 'nada', 'progreso': 0.0, 'url': '', 'error': ''}
        self._epoca_proxy = 0
        self._cancelar_proxy = None
        self._lock_proxy = threading.Lock()
        self._cupo_proxies = threading.BoundedSemaphore(2)   # copias de los otros videos: de a dos (20 ProRes no arrancan 20 FFmpeg)
        if proxy_mod is not None:
            # Mantiene el cache acotado (5 GB) sin hacer esperar el arranque.
            threading.Thread(target=self._limpiar_cache, daemon=True).start()
        # Aceleracion por GPU: modo elegido (se guarda) y lo que la PC puede de verdad.
        # EDITOR_AJUSTES / EDITOR_SIN_GPU: solo para las pruebas (aislar el archivo y evitar la deteccion).
        self.ajustes_ruta = os.environ.get('EDITOR_AJUSTES') or os.path.join(DATOS, 'ajustes.json')
        ajustes = gpu_mod.leer_ajustes(self.ajustes_ruta) if gpu_mod else {}
        self.modo_acel = ajustes.get('aceleracion') if ajustes.get('aceleracion') in ('cpu', 'gpu', 'auto') else 'cpu'
        self.deteccion = None
        self.detectando = False
        self.error_gpu = ''
        self._lock_gpu = threading.Lock()
        if gpu_mod is not None and not os.environ.get('EDITOR_SIN_GPU'):
            threading.Thread(target=self._detectar_gpu, daemon=True).start()


    def trabajo_en_curso(self):
        """El nombre del trabajo largo que esta corriendo («una exportación»...) o None."""
        for t in self.trabajos:
            if t.corriendo():
                return t.descripcion
        with self._lock_proxy:
            if self.estado_proxy.get('estado') == 'generando' or any(est.get('estado') == 'generando' for est in self.proxies.values()):
                return 'la copia para reproducir de un video'
        return None

    def ocupada(self):
        """True si hay un trabajo largo en curso (exportar, preset, transcribir, bajar...): no es momento de apagarse."""
        return self.trabajo_en_curso() is not None

    def motivo_para_no_cerrar(self):
        """Lo que se perderia al cerrar la ventana ahora, en palabras, o None si se puede cerrar sin preguntar."""
        partes = []
        trabajo = self.trabajo_en_curso()
        if trabajo:
            partes.append('Hay %s en curso: se va a cancelar.' % trabajo)
        if self.proyecto is not None and self._cambios != self._cambios_guardados:
            partes.append('Hay cambios sin guardar (quedan en la copia de recuperación para la próxima vez).')
        return ' '.join(partes) or None

    def _cancelar_todo(self, espera=6.0):
        """Al cerrar: se cancela lo que este corriendo y se espera un poco a que cada trabajo mate su programa (ffmpeg, whisper, yt-dlp) y
        borre su archivo a medias. Sin esto quedaba un ffmpeg trabajando solo y un «.parcial» en la carpeta de la persona."""
        for t in self.trabajos:
            t.cancelar()
        with self._lock_proxy:
            for est in self.proxies.values():
                if est.get('evento') is not None:
                    est['evento'].set()
        limite = time.time() + espera
        while self.ocupada() and time.time() < limite:
            time.sleep(0.1)

    def metodos(self):
        """Lo que la interfaz puede llamar por HTTP (POST /api/<nombre>)."""
        m = {'abrir': self.abrir, 'elegir_archivo': self.elegir_archivo, 'inicial': self.inicial,
             'acerca_de': self.acerca_de, 'acerca_licencia': self.acerca_licencia, 'proxy_estado': self.proxy_estado, 'gpu_estado': self.gpu_estado, 'gpu_modo': self.gpu_modo,
             'gpu_comprobar': self.gpu_comprobar, 'gpu_visto': self.gpu_visto,
             'proyecto_estado': self.proyecto_estado, 'retomar': self.retomar, 'agregar_audio': self.agregar_audio,
             'picos_fuente': self.picos_fuente, 'efectos_catalogo': self.efectos_catalogo,
             'analizar_silencios': self.analizar_silencios, 'medir_volumen': self.medir_volumen,
             'sincronizar_audio': self.sincronizar_audio,
             'elegir_lut': self.elegir_lut, 'imagen_efecto': self.imagen_efecto,
             'guardar_proyecto': self.guardar_proyecto, 'guardar_proyecto_como': self.guardar_proyecto_como,
             'agregar_medio': self.agregar_medio, 'medio_info': self.medio_info, 'medio_estado': self.medio_estado, 'quitar_medio': self.quitar_medio,
             'elegir_videos': self.elegir_videos,
             'abrir_proyecto': self.abrir_proyecto, 'recientes': self.recientes, 'abrir_recuperacion': self.abrir_recuperacion,
             'descartar_recuperacion': self.descartar_recuperacion, 'elegir_proyecto': self.elegir_proyecto, 'olvidar_reciente': self.olvidar_reciente,
             'descarga_herramienta': self.descarga_herramienta, 'descargar_iniciar': self.descargar_iniciar, 'descargar_estado': self.descargar_estado,
             'descargar_cancelar': self.descargar_cancelar, 'descarga_mostrar': self.descarga_mostrar,
             'analizar_escenas': self.analizar_escenas, 'capitulos_youtube': self.capitulos_youtube, 'medidor': self.medidor, 'caras_cuadro': self.caras_cuadro, 'fondo_cuadro': self.fondo_cuadro, 'subtitulos_catalogo': self.subtitulos_catalogo,
             'transcribir_iniciar': self.transcribir_iniciar, 'transcribir_estado': self.transcribir_estado,
             'transcribir_cancelar': self.transcribir_cancelar,
             'traducir_iniciar': self.traducir_iniciar, 'traducir_estado': self.traducir_estado, 'traducir_cancelar': self.traducir_cancelar,
             'objeto_probar': self.objeto_probar, 'objeto_seguir_iniciar': self.objeto_seguir_iniciar,
             'objeto_seguir_estado': self.objeto_seguir_estado, 'objeto_seguir_cancelar': self.objeto_seguir_cancelar,
             'objeto_pegar_logo': self.objeto_pegar_logo,
             'elegir_fotos': self.elegir_fotos, 'fotos_iniciar': self.fotos_iniciar, 'fotos_estado': self.fotos_estado,
             'fotos_cancelar': self.fotos_cancelar, 'fotos_abrir': self.fotos_abrir,
             'exportar_opciones': self.exportar_opciones,
             'exportar_destino': self.exportar_destino, 'exportar_iniciar': self.exportar_iniciar,
             'exportar_estado': self.exportar_estado, 'exportar_cancelar': self.exportar_cancelar,
             'presets_catalogo': self.presets_catalogo, 'lote_iniciar': self.lote_iniciar, 'lote_estado': self.lote_estado,
             'lote_cancelar': self.lote_cancelar,
             'elegir_carpeta': self.elegir_carpeta, 'mostrar_en_carpeta': self.mostrar_en_carpeta}
        # Operaciones de edicion: editar_dividir, editar_borrar_rango, editar_fade...
        for nombre in OPERACIONES_EDICION:
            m['editar_' + nombre] = (lambda *a, _n=nombre: self._editar(_n, *a))
        return {k: self._blindar(k, f) for k, f in m.items()}

    def _blindar(self, nombre, funcion):
        """Lo que llega por la API viene de afuera: un argumento de un tipo que no es (una lista donde va un id, un texto donde va un numero)
        no puede terminar en un error 500 ni en una excepcion; se contesta con un error claro y se anota para encontrarlo."""
        def seguro(*args):
            try:
                return funcion(*args)
            except (TypeError, ValueError, KeyError, AttributeError, IndexError, OverflowError, RecursionError) as e:
                _registrar('API %s%r: %r' % (nombre, tuple(str(a)[:40] for a in args), e))
                return {'error': 'Ese pedido no es válido.'}
        seguro.__name__ = getattr(funcion, '__name__', nombre)
        return seguro


    def cerrar(self):
        if self._temporizador_recup is not None:
            self._temporizador_recup.cancel()
        self._escribir_recuperacion()               # lo ultimo que se hizo no se pierde aunque se haya cerrado enseguida
        self._cancelar_todo()
        self._cancelar_proxy_actual()
        with self.lock:
            self._soltar_video()
        if self.servidor is not None:
            self.servidor.cerrar()
        shutil.rmtree(self.temp, ignore_errors=True)      # la miniatura temporal de esta sesion


def crear_servidor(api):
    """Arma el servidor local enganchado a la API."""
    servidor = ServidorLocal(os.path.join(AQUI, 'web'), api.metodos(), api.cuadro_jpeg, _registrar)
    api.servidor = servidor
    return servidor


def _tamano_ventana(webview, ancho=1280, alto=860, pantallas=None):
    """El tamaño con que se abre la ventana: el de siempre (1280 x 860), pero nunca mas grande que la pantalla principal (la del origen):
    en un monitor de 1366 x 768 una ventana de 860 de alto se pasa por arriba y por abajo y la interfaz queda cortada.
    Se deja margen para la barra de tareas y el marco. `pantallas` solo lo usan las pruebas."""
    try:
        lista = list(pantallas if pantallas is not None else webview.screens)
        principal = next((p for p in lista if p.x <= 0 < p.x + p.width and p.y <= 0 < p.y + p.height), lista[0] if lista else None)
        if principal is not None and principal.width > 0 and principal.height > 0:
            ancho = min(ancho, max(640, int(principal.width * 0.94)))
            alto = min(alto, max(480, int(principal.height) - 90))
    except Exception as e:
        _registrar('no pude medir la pantalla: ' + repr(e))
    return ancho, alto


def _preguntar_cerrar_gtk(motivo):
    """Linux: la misma pregunta con un cuadro de GTK (la ventana de pywebview es GTK y esto corre en su hilo). Si GTK no está
    a mano, cierra: es lo que hacía antes en Linux."""
    try:
        import gi
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk
        d = Gtk.MessageDialog(modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK_CANCEL,
                              text='Cerrar Moviola')
        d.format_secondary_text(motivo + '\n\n¿Cerrar Moviola igual?')
        d.set_default_response(Gtk.ResponseType.CANCEL)
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.OK
    except Exception as e:
        _registrar('preguntar al cerrar (GTK): ' + repr(e))
        return True


def _desbloquear_bibliotecas():
    """Windows: si Moviola vino en un .zip bajado de internet, cada archivo trae la marca «venido de internet» (Zone.Identifier) y
    .NET se niega a cargar Python.Runtime.dll: la ventana propia falla con «Failed to resolve Python.Runtime.Loader.Initialize» y
    Moviola cae al navegador (visto en una notebook, 2026-12-05). Se borra la marca de las bibliotecas de la ventana (pythonnet,
    clr_loader, pywebview), que son nuestras. Devuelve cuantas desbloqueo."""
    if sys.platform != 'win32':
        return 0
    import importlib.util
    n = 0
    for paquete in ('pythonnet', 'clr_loader', 'webview'):
        try:
            spec = importlib.util.find_spec(paquete)
        except (ImportError, ValueError):
            continue
        for carpeta in (spec.submodule_search_locations or []) if spec else []:
            for raiz, _, archivos in os.walk(carpeta):
                for a in archivos:
                    if a.lower().endswith(('.dll', '.exe')):
                        try:
                            os.remove(os.path.join(raiz, a) + ':Zone.Identifier')
                            n += 1
                        except OSError:
                            pass
    if n:
        _registrar('quite la marca «bajado de internet» de %d bibliotecas de la ventana' % n)
    return n


def _ventana(api, servidor, depurar):
    _desbloquear_bibliotecas()
    import webview
    from webview.dom import DOMEventHandler

    ancho, alto = _tamano_ventana(webview)
    ventana = webview.create_window('Moviola', servidor.url_inicio(),
                                    width=ancho, height=alto, min_size=(min(480, ancho), min(360, alto)))
    api.ventana = ventana

    def al_cerrar():
        # Corre en el hilo de la ventana, antes de cerrarla: devolver False la deja abierta. Solo pregunta si hay algo que perder.
        try:
            motivo = api.motivo_para_no_cerrar()
        except Exception as e:
            _registrar('al cerrar: ' + repr(e))
            return True
        if not motivo:
            return True
        if sys.platform != 'win32':
            return _preguntar_cerrar_gtk(motivo)
        import ctypes
        MB_OKCANCEL, MB_ICONWARNING, MB_DEFBUTTON2, MB_SETFOREGROUND = 0x1, 0x30, 0x100, 0x10000
        r = ctypes.windll.user32.MessageBoxW(None, motivo + '\n\n¿Cerrar Moviola igual?', 'Cerrar Moviola',
                                             MB_OKCANCEL | MB_ICONWARNING | MB_DEFBUTTON2 | MB_SETFOREGROUND)
        return r == 1                                           # IDOK

    ventana.events.closing += al_cerrar

    def al_iniciar(w):
        # Arrastrar un archivo a la ventana: el navegador no entrega la ruta, pero
        # pywebview si (pywebviewFullPath). Sin verificar a mano: si falla, avisa.
        def soltar(evento):
            try:
                archivos = evento['dataTransfer']['files']
                ruta = archivos[0].get('pywebviewFullPath') if archivos else None
            except Exception:
                ruta = None
            if ruta:
                w.evaluate_js('window.abrirDesdePython(' + json.dumps(ruta) + ')')
            else:
                w.evaluate_js("avisar('No pude leer la ruta del archivo soltado. Usá el botón Abrir.', 'ojo')")
        try:
            w.dom.document.events.drop += DOMEventHandler(soltar, True, True)
            w.evaluate_js('window.__soltarEnPython = true')
        except Exception as e:
            _registrar('no pude registrar el arrastre de archivos: ' + repr(e))

    webview.start(al_iniciar, ventana, debug=depurar)


LIMITE_CARGA = 120        # segundos esperando que la pagina cargue por primera vez
LIMITE_SIN_LATIDO = 90    # segundos sin latido = se cerro la pestaña (una pestaña oculta late solo una vez por minuto: el navegador la frena)


def _navegador_como_app():
    """Chrome, Edge, Brave o Chromium, que saben abrir una pagina como aplicacion (--app): una ventana sola, sin pestañas, sin barra
    de direcciones ni de favoritos. None si no hay ninguno (Firefox no tiene ese modo)."""
    if os.name == 'nt':
        bases = [os.environ.get(v) for v in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA')]
        relativas = [r'Google\Chrome\Application\chrome.exe', r'Microsoft\Edge\Application\msedge.exe',
                     r'BraveSoftware\Brave-Browser\Applicationrave.exe', r'Chromium\Application\chrome.exe']
        for rel in relativas:
            for base in bases:
                if base and os.path.isfile(os.path.join(base, rel)):
                    return os.path.join(base, rel)
        return None
    import shutil
    for nombre in ('google-chrome', 'google-chrome-stable', 'microsoft-edge', 'microsoft-edge-stable', 'brave-browser',
                   'chromium', 'chromium-browser'):
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    return None


def _abrir_como_app(url):
    """Abre Moviola en una ventana propia del navegador. Con un perfil aparte (en la carpeta de datos): es otra instancia, que no se
    mezcla con las pestañas, los favoritos ni las extensiones de siempre. True si arranco."""
    programa = _navegador_como_app()
    if not programa:
        return False
    perfil = os.path.join(DATOS, 'navegador')
    try:
        os.makedirs(perfil, exist_ok=True)
        subprocess.Popen([programa, '--app=' + url, '--user-data-dir=' + perfil, '--no-first-run', '--no-default-browser-check',
                          '--start-maximized'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True)
        return True
    except OSError as e:
        _registrar('no pude abrir el navegador como aplicacion: ' + repr(e))
        return False


def _navegador(api, servidor):
    import webbrowser
    url = servidor.url_inicio()
    if sys.stdout is not None:
        print('Moviola abierta en el navegador. Cerrá la ventana para terminar.')
    if _abrir_como_app(url):
        pass
    elif not webbrowser.open(url):
        # la direccion lleva el token (la llave de la API): va a la consola, nunca al registro, que queda en el disco
        _registrar('no pude abrir el navegador (la direccion se mostro en la consola)')
        if sys.stdout is not None:
            print('No pude abrir el navegador. Abrí esta dirección: ' + url)
    import queue
    _base._COLA_PRINCIPAL = cola = queue.Queue()      # los dialogos de archivos (tkinter) se atienden en este hilo, el principal
    inicio = time.time()
    try:
        while True:
            try:
                correr, caja, listo = cola.get(timeout=0.5)
                try:
                    caja['valor'] = correr()
                except Exception as e:
                    caja['error'] = e
                listo.set()
                continue
            except queue.Empty:
                pass
            sin = servidor.segundos_sin_latido()
            if sin is None:
                if time.time() - inicio > LIMITE_CARGA:
                    break            # la pagina nunca cargo
            elif sin > LIMITE_SIN_LATIDO and not api.ocupada():
                break                # se cerro la pestaña (y no hay una exportacion ni nada largo a medias)
    finally:
        _base._COLA_PRINCIPAL = None


def main():
    try:
        os.remove(AQUI_LOG)          # un error viejo no tiene que parecer de esta vez
    except OSError:
        pass
    api = API()
    servidor = crear_servidor(api)
    argumentos = [a for a in sys.argv[1:] if not a.startswith('--')]
    api.archivo_inicial = os.path.abspath(argumentos[0]) if argumentos else None
    depurar = '--debug' in sys.argv
    usar_navegador = '--navegador' in sys.argv or not _hay_webview2()
    if usar_navegador and '--navegador' not in sys.argv:
        _registrar('WebView2 no encontrado: abro en el navegador')
    try:
        if not usar_navegador:
            try:
                _ventana(api, servidor, depurar)
            except Exception as e:
                _registrar('la ventana nativa fallo, abro en el navegador: ' + repr(e))
                api.ventana = None
                usar_navegador = True
        if usar_navegador:
            _navegador(api, servidor)
    finally:
        api.cerrar()


if __name__ == '__main__':
    main()
