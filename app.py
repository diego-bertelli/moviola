# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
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
from motor import limpiar_temporales_huerfanos, prefijo_temporal
from api.proyecto import ProyectoAPI
from api.edicion import EdicionAPI
from api.medios import MediosAPI
from api.exportar import ExportarAPI
from api.ia import IAAPI
from api.descargas import DescargasAPI
from api.sistema import SistemaAPI
from api.selector import SelectorAPI
from api.animaciones import AnimacionesAPI
from api import selector as selector_mod


class API(ProyectoAPI, EdicionAPI, MediosAPI, ExportarAPI, IAAPI, DescargasAPI, SistemaAPI, SelectorAPI, AnimacionesAPI):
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
        self.temp = tempfile.mkdtemp(prefix=prefijo_temporal('sesion'))
        self.servidor = None          # se asigna en main(): ServidorLocal
        self.ventana = None           # ventana de pywebview, si hay
        self.archivo_inicial = None
        self._arrastrado = {'rutas': [], 'salio': False, 'solto': None}      # lo que la ventana de Linux anota de un arrastre (api/medios.py)
        self._arrastre = False        # hay una ventana anotando lo que se suelta (app._arrastre_gtk)
        self._lock_soltados = threading.Lock()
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
        self.tr_previa = Trabajo('armando', 'una vista previa', 'Ya se está armando una vista previa.', 'No pude armar la vista previa. ',
                                 conocidos=_clases((exportar_mod, 'ExportError')), inicial='ninguna', **comun)
        self.tr_previa.excluir_con(self.tr_export, 'Hay una exportación en curso: esperá a que termine.',
                                   'Se está armando una vista previa: esperá a que termine o cancelala.')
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
        self.tr_modelo = Trabajo('bajando', 'la descarga de un modelo de subtítulos', 'Ya se está bajando un modelo.', 'No pude bajar el modelo. ',
                                 conocidos=_clases((componentes_mod, 'ErrorComponente')),
                                 registrar=_registrar, explicar=_explicar, cancelado=_clases((componentes_mod, 'Cancelado')) + (_Cancelado,))
        # En este orden se nombran en «¿cerrar igual?»: lo que más se pierde primero.
        self.fotos_app = None         # la aplicación del modo Fotos, cuando ya se usó (la crea montar_fotos)
        self.trabajos = (self.tr_export, self.tr_lote, self.tr_transcripcion, self.tr_traduccion, self.tr_seguimiento,
                         self.tr_fotos, self.tr_descarga, self.tr_modelo, self.tr_previa)
        self._ultima_descarga = None
        self._ultimo_export = None    # lo que abre «Mostrar en la carpeta» (lo escribe exportar o un preset)
        self._traductor = None        # los modelos de traducción quedan cargados entre una traducción y otra
        self._rastreador = None         # SAM 2 queda cargado entre una marca y otra
        self._lock_rastreador = threading.Lock()
        # Proxy de reproduccion (formatos que el WebView no puede reproducir).
        self.cache = CACHE                # Linux: ~/.cache/moviola; si no, la carpeta cache de los datos
        if animaciones_mod is not None:
            animaciones_mod.CARPETA = os.path.join(self.cache, 'lottie')      # los cuadros ya dibujados de las animaciones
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
        for t in self._todos_los_trabajos():
            if t.corriendo():
                return t.descripcion
        with self._lock_proxy:
            if self.estado_proxy.get('estado') == 'generando' or any(est.get('estado') == 'generando' for est in self.proxies.values()):
                return 'la copia para reproducir de un video'
        return None

    def _todos_los_trabajos(self):
        """Los de video y, si ya se usó el modo Fotos, los de fotos (la exportación y el lote)."""
        fotos = self.fotos_app
        return self.trabajos + (tuple(fotos.trabajos()) if fotos is not None else ())

    def ocupada(self):
        """True si hay un trabajo largo en curso (exportar, preset, transcribir, bajar...): no es momento de apagarse."""
        return self.trabajo_en_curso() is not None

    def motivo_para_no_cerrar(self):
        """Lo que se perderia al cerrar la ventana ahora, en palabras, o None si se puede cerrar sin preguntar."""
        partes = []
        trabajo = self.trabajo_en_curso()
        if trabajo:
            partes.append(_base.idiomas_mod.tr('Hay %s en curso: se va a cancelar.' % trabajo))
        if self.proyecto is not None and self._cambios != self._cambios_guardados:
            partes.append(_base.idiomas_mod.tr('Hay cambios sin guardar (quedan en la copia de recuperación para la próxima vez).'))
        if self.fotos_app is not None and self.fotos_app.sin_exportar():
            partes.append(_base.idiomas_mod.tr('Hay una foto con cambios sin exportar.'))
        return ' '.join(partes) or None

    def _cancelar_todo(self, espera=6.0):
        """Al cerrar: se cancela lo que este corriendo y se espera un poco a que cada trabajo mate su programa (ffmpeg, whisper, yt-dlp) y
        borre su archivo a medias. Sin esto quedaba un ffmpeg trabajando solo y un «.parcial» en la carpeta de la persona."""
        for t in self._todos_los_trabajos():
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
        m = {'abrir': self.abrir, 'elegir_archivo': self.elegir_archivo, 'elegir_audio': self.elegir_audio, 'inicial': self.inicial,
             'idiomas': self.idiomas, 'idioma_elegir': self.idioma_elegir, 'idioma_faltantes': self.idioma_faltantes,
             'actualizaciones_estado': self.actualizaciones_estado, 'actualizaciones_aviso': self.actualizaciones_aviso,
             'actualizaciones_buscar': self.actualizaciones_buscar, 'actualizaciones_al_abrir': self.actualizaciones_al_abrir,
             'actualizaciones_abrir': self.actualizaciones_abrir,
             'acerca_de': self.acerca_de, 'hay_modo_fotos': self.hay_modo_fotos, 'es_foto_suelta': self.es_foto_suelta, 'cuadro_a_fotos': self.cuadro_a_fotos, 'carpeta_del_proyecto': self.carpeta_del_proyecto, 'acerca_licencia': self.acerca_licencia, 'proxy_estado': self.proxy_estado, 'gpu_estado': self.gpu_estado, 'gpu_modo': self.gpu_modo,
             'gpu_comprobar': self.gpu_comprobar, 'gpu_visto': self.gpu_visto,
             'proyecto_estado': self.proyecto_estado, 'retomar': self.retomar, 'agregar_audio': self.agregar_audio,
             'picos_fuente': self.picos_fuente, 'picos_rango': self.picos_rango, 'tramo_normalizar': self.tramo_normalizar, 'efectos_catalogo': self.efectos_catalogo,
             'analizar_silencios': self.analizar_silencios, 'medir_volumen': self.medir_volumen,
             'sincronizar_audio': self.sincronizar_audio, 'ritmo_buscar': self.ritmo_buscar,
             'elegir_lut': self.elegir_lut, 'imagen_efecto': self.imagen_efecto,
             'animacion_efecto': self.animacion_efecto, 'animacion_cuadro': self.animacion_cuadro, 'animacion_soltar': self.animacion_soltar,
             'guardar_proyecto': self.guardar_proyecto, 'guardar_proyecto_como': self.guardar_proyecto_como,
             'agregar_medio': self.agregar_medio, 'medio_info': self.medio_info, 'medio_estado': self.medio_estado, 'quitar_medio': self.quitar_medio,
             'elegir_videos': self.elegir_videos, 'elegir_medios': self.elegir_medios, 'rutas_soltadas': self.rutas_soltadas,
             'abrir_proyecto': self.abrir_proyecto, 'recientes': self.recientes, 'abrir_recuperacion': self.abrir_recuperacion,
             'descartar_recuperacion': self.descartar_recuperacion, 'elegir_proyecto': self.elegir_proyecto, 'olvidar_reciente': self.olvidar_reciente, 'reciente_miniatura': self.reciente_miniatura,
             'descarga_herramienta': self.descarga_herramienta, 'descargar_iniciar': self.descargar_iniciar, 'descargar_estado': self.descargar_estado,
             'descargar_cancelar': self.descargar_cancelar, 'descarga_mostrar': self.descarga_mostrar,
             'analizar_escenas': self.analizar_escenas, 'capitulos_youtube': self.capitulos_youtube, 'medidor': self.medidor, 'caras_cuadro': self.caras_cuadro, 'fondo_cuadro': self.fondo_cuadro, 'subtitulos_catalogo': self.subtitulos_catalogo,
             'transcribir_iniciar': self.transcribir_iniciar, 'transcribir_estado': self.transcribir_estado,
             'transcribir_cancelar': self.transcribir_cancelar,
             'traducir_iniciar': self.traducir_iniciar, 'traducir_estado': self.traducir_estado, 'traducir_cancelar': self.traducir_cancelar,
             'objeto_probar': self.objeto_probar, 'objeto_seguir_iniciar': self.objeto_seguir_iniciar,
             'objeto_seguir_estado': self.objeto_seguir_estado, 'objeto_seguir_cancelar': self.objeto_seguir_cancelar,
             'objeto_pegar_logo': self.objeto_pegar_logo, 'objeto_pegar_capa': self.objeto_pegar_capa,
             'elegir_fotos': self.elegir_fotos, 'fotos_iniciar': self.fotos_iniciar, 'fotos_estado': self.fotos_estado,
             'fotos_cancelar': self.fotos_cancelar, 'fotos_abrir': self.fotos_abrir,
             'exportar_opciones': self.exportar_opciones,
             'exportar_destino': self.exportar_destino, 'exportar_iniciar': self.exportar_iniciar,
             'exportar_estado': self.exportar_estado, 'exportar_cancelar': self.exportar_cancelar,
             'previa_iniciar': self.previa_iniciar, 'previa_estado': self.previa_estado, 'previa_cancelar': self.previa_cancelar,
             'presets_catalogo': self.presets_catalogo, 'lote_iniciar': self.lote_iniciar, 'lote_estado': self.lote_estado,
             'lote_cancelar': self.lote_cancelar,
             'elegir_carpeta': self.elegir_carpeta, 'mostrar_en_carpeta': self.mostrar_en_carpeta,
             # el selector de archivos dentro de la página (Android: api/selector.py)
             'selector_esperar': self.selector_esperar, 'selector_listar': self.selector_listar, 'selector_responder': self.selector_responder,
             'selector_miniatura': self.selector_miniatura, 'selector_traer': self.selector_traer,
             'selector_del_sistema': self.selector_del_sistema, 'selector_preferencia': self.selector_preferencia,
             'modelos_estado': self.modelos_estado, 'modelo_bajar': self.modelo_bajar, 'modelo_bajar_estado': self.modelo_bajar_estado,
             'modelo_bajar_cancelar': self.modelo_bajar_cancelar, 'modelo_borrar': self.modelo_borrar}
        # Operaciones de edicion: editar_dividir, editar_borrar_rango, editar_fade...
        for nombre in OPERACIONES_EDICION:
            m['editar_' + nombre] = (lambda *a, _n=nombre: self._editar(_n, *a))
        # estas no pasan tal cual: llevan el tope de pistas de video de este sistema, que no lo elige la página
        m['editar_poner_encima'], m['editar_mover_clip'] = self.editar_poner_encima, self.editar_mover_clip
        m['editar_pasar_arriba'] = self.editar_pasar_arriba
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


def montar_fotos(servidor, api=None):
    """El modo Fotos (la carpeta aerografo/): una aplicación montada en /<token>/aerografo/ que la página muestra en un marco. Se carga
    perezosa, en el primer pedido: Pillow, numpy y ONNX Runtime no pesan en el arranque de quien solo edita video. Devuelve si está.
    Con `api`, sus trabajos (exportar, lote) y la foto con cambios sin exportar cuentan para cerrar la ventana (api.fotos_app)."""
    carpeta = os.path.join(AQUI, 'aerografo')
    if not os.path.isfile(os.path.join(carpeta, 'servidor.py')):
        return False
    estado = {'atender': None}
    candado = threading.Lock()

    def atender(h, metodo, segs, q):
        with candado:
            if estado['atender'] is None:
                if carpeta not in sys.path:
                    sys.path.append(carpeta)           # al final: sus nombres (servidor, fotos) no tapan los de Moviola
                import servidor as _fotos              # noqa: E402  (el de aerografo/, no motor.servidor)
                aplicacion = _fotos.Aplicacion()
                if api is not None:
                    api.fotos_app = aplicacion
                estado['atender'] = _fotos.atendedor(aplicacion)
        return estado['atender'](h, metodo, segs, q)

    servidor.montar('aerografo', atender)
    return True


def crear_servidor(api):
    """Arma el servidor local enganchado a la API."""
    servidor = ServidorLocal(os.path.join(AQUI, 'web'), api.metodos(), api.cuadro_jpeg, _registrar, idioma=api._idioma_js)
    api.servidor = servidor
    montar_fotos(servidor, api)
    return servidor


def _tamano_del_texto():
    """Windows: el «Tamaño del texto» de Accesibilidad, como factor (de 1 a 2,25). WebView2 lo aplica agrandando la página entera: con
    el texto al 144 %, una ventana de 1280 x 860 deja una página de 878 x 569, y la interfaz queda apretada aunque sobre pantalla.
    No es la escala de la pantalla: de esa se ocupa pywebview. En otro sistema, o si no se puede leer, 1."""
    if sys.platform != 'win32':
        return 1.0
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Accessibility') as clave:
            valor = winreg.QueryValueEx(clave, 'TextScaleFactor')[0]
        return min(max(int(valor) / 100.0, 1.0), 2.25)          # Windows guarda el porcentaje: de 100 a 225
    except Exception:                   # si ese ajuste nunca se tocó, el valor no existe
        return 1.0


def _puntero():
    """Windows: dónde está el puntero (x, y), en las coordenadas de las pantallas. En otro sistema, o si no se puede saber, None."""
    if sys.platform != 'win32':
        return None
    try:
        import ctypes
        from ctypes import wintypes
        punto = wintypes.POINT()
        return (punto.x, punto.y) if ctypes.windll.user32.GetCursorPos(ctypes.byref(punto)) else None
    except Exception:
        return None


def _apertura(webview, ancho=1280, alto=860, pantallas=None, texto=None, puntero=None):
    """En qué pantalla y de qué tamaño se abre la ventana: (pantalla, ancho, alto). La pantalla es la del puntero (donde la persona
    acaba de hacer clic) o, si no se sabe, la principal, que es la del origen; None si no se pudo medir.
    El tamaño es el de siempre (1280 x 860), agrandado por el tamaño del texto de Windows para que en la página entre lo mismo que con
    el texto al 100 %, pero nunca mas grande que esa pantalla: en un monitor de 1366 x 768 una ventana de 860 de alto se pasa por
    arriba y por abajo y la interfaz queda cortada. Se deja margen para la barra de tareas y el marco. Sin poder medir la pantalla
    queda el de siempre, sin agrandar. `pantallas`, `texto` y `puntero` solo los usan las pruebas; con `pantallas`, lo que no se pase
    no se le pregunta al sistema."""
    de_prueba = pantallas is not None
    pantalla = None
    try:
        lista = list(pantallas if de_prueba else webview.screens)
        if puntero is None and not de_prueba:
            puntero = _puntero()
        for x, y in ([puntero] if puntero else []) + [(0, 0)]:
            pantalla = pantalla or next((p for p in lista if p.x <= x < p.x + p.width and p.y <= y < p.y + p.height), None)
        pantalla = pantalla or (lista[0] if lista else None)
        if pantalla is not None and pantalla.width > 0 and pantalla.height > 0:
            if texto is None:
                texto = 1.0 if de_prueba else _tamano_del_texto()
            ancho = min(int(round(ancho * texto)), max(640, int(pantalla.width * 0.94)))
            alto = min(int(round(alto * texto)), max(480, int(pantalla.height) - 90))
    except Exception as e:
        _registrar('no pude medir la pantalla: ' + repr(e))
        pantalla = None
    return pantalla, ancho, alto


def _tamano_ventana(webview, **k):
    """Solo el tamaño con que se abre la ventana (ver _apertura)."""
    return _apertura(webview, **k)[1:]


def _opciones_ventana(webview, **k):
    """Lo que se le pide a pywebview al crear la ventana: el tamaño y, en Windows, también la pantalla, para que se abra (centrada) en
    la misma para la que se calculó el tamaño. En Linux dónde se abre lo sigue decidiendo el sistema."""
    pantalla, ancho, alto = _apertura(webview, **k)
    opciones = {'width': ancho, 'height': alto, 'min_size': (min(480, ancho), min(360, alto))}
    if sys.platform == 'win32' and pantalla is not None:
        opciones['screen'] = pantalla
    return opciones


def _preguntar_cerrar_gtk(motivo):
    """Linux: la misma pregunta con un cuadro de GTK (la ventana de pywebview es GTK y esto corre en su hilo). Si GTK no está
    a mano, cierra: es lo que hacía antes en Linux."""
    try:
        import gi
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk
        d = Gtk.MessageDialog(modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK_CANCEL,
                              text=_base.idiomas_mod.tr('Cerrar Moviola'))
        d.format_secondary_text(motivo + '\n\n' + _base.idiomas_mod.tr('¿Cerrar Moviola igual?'))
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


def rutas_de_arrastre(uris, texto):
    """Las rutas de los archivos de un arrastre, de lo que entrega GTK: una lista de direcciones (file:///home/ana/mi%20video.mp4)
    o, si el programa de origen solo da texto, un renglón por archivo (una dirección o una ruta). Solo archivos de esta
    computadora que existen."""
    from urllib.parse import unquote, urlsplit
    rutas = []
    for valor in list(uris or []) + [r for r in (texto or '').splitlines()]:
        valor = str(valor).strip()
        if valor.startswith('file:'):
            partes = urlsplit(valor)
            if partes.netloc not in ('', 'localhost'):
                continue                     # un archivo de otra máquina: Moviola no abre carpetas de red
            ruta = unquote(partes.path)
        elif valor.startswith('/'):
            ruta = valor
        else:
            continue
        if os.path.isfile(ruta) and ruta not in rutas:
            rutas.append(ruta)
    return rutas


def _arrastre_gtk(api, ventana):
    """Arrastrar un archivo a la ventana, en Linux.

    pywebview entrega la ruta de lo soltado con un evento de la página que registra con evaluate_js; en GTK eso es un eval() y la
    política de la página (script-src 'self') lo rechaza, con razón. Además, en GTK WebKit la página se entera de que soltaron
    algo pero no recibe el archivo (ni su nombre). Acá no se toca la política: lo que se arrastra y el momento en que se suelta
    se anotan del lado de GTK, que es quien lo sabe, y la página pide la ruta cuando le llega el «drop» (rutas_soltadas). No se
    le deja nada anotado a la página: se perdería al recargarla, y esto corre antes de que termine de cargar. La vista se toma
    de donde pywebview la guarda (webview.platforms.gtk.BrowserView): si una versión nueva la mueve, queda el aviso de siempre."""
    from gi.repository import GLib
    from webview.platforms.gtk import BrowserView

    def datos(widget, contexto, x, y, seleccion, info, hora):
        try:
            rutas = rutas_de_arrastre(seleccion.get_uris(), seleccion.get_text())
            if rutas:
                api.anotar_arrastre('datos', rutas)
        except Exception as e:
            _registrar('arrastre: no pude leer lo que llegó: ' + repr(e))
        return False                             # sigue su curso: la página recibe el «drop» como siempre

    def salio(widget, contexto, hora):
        api.anotar_arrastre('salio')
        return False

    def solto(widget, contexto, x, y, hora):
        api.anotar_arrastre('solto')
        return False

    estado = {'vista': None, 'datos': datos, 'salio': salio, 'solto': solto, 'conexiones': [], 'intentos': 0}     # para la prueba

    def conectar():
        instancia = BrowserView.instances.get(ventana.uid)
        if instancia is None:                    # esto corre apenas arranca: la ventana todavía se está armando
            estado['intentos'] += 1
            if estado['intentos'] < 150:
                return True                      # se vuelve a probar en un momento
            _registrar('no pude registrar el arrastre de archivos: la ventana no apareció')
            return False
        try:
            vista = estado['vista'] = instancia.webview
            estado['conexiones'] = [vista.connect('drag-data-received', datos), vista.connect('drag-leave', salio),
                                    vista.connect('drag-drop', solto)]
            api._arrastre = True
        except Exception as e:
            _registrar('no pude registrar el arrastre de archivos: ' + repr(e))
        return False

    GLib.timeout_add(200, conectar)              # las señales de GTK se conectan en su hilo
    return estado


def _ventana(api, servidor, depurar):
    _desbloquear_bibliotecas()
    import webview
    from webview.dom import DOMEventHandler

    ventana = webview.create_window('Moviola', servidor.url_inicio(), **_opciones_ventana(webview))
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
        r = ctypes.windll.user32.MessageBoxW(None, motivo + '\n\n' + _base.idiomas_mod.tr('¿Cerrar Moviola igual?'),
                                             _base.idiomas_mod.tr('Cerrar Moviola'),
                                             MB_OKCANCEL | MB_ICONWARNING | MB_DEFBUTTON2 | MB_SETFOREGROUND)
        return r == 1                                           # IDOK

    ventana.events.closing += al_cerrar

    def al_iniciar(w):
        # run_js (pywebview 6) y no evaluate_js: en Linux evaluate_js arma un eval() y la politica de la pagina (script-src 'self')
        # lo rechaza (auditoria, L4). Aca no hace falta la respuesta.
        correr = getattr(w, 'run_js', None) or w.evaluate_js

        if sys.platform != 'win32':
            try:
                _arrastre_gtk(api, w)
            except Exception as e:
                _registrar('no pude registrar el arrastre de archivos: ' + repr(e))
            return

        # Arrastrar un archivo a la ventana: el navegador no entrega la ruta, pero
        # pywebview si (pywebviewFullPath). Sin verificar a mano: si falla, avisa.
        def soltar(evento):
            try:
                rutas = [a.get('pywebviewFullPath') for a in evento['dataTransfer']['files']]
                rutas = [r for r in rutas if isinstance(r, str) and r]
            except Exception:
                rutas = []
            if rutas:
                # la página decide: sobre el panel «Archivos» los suma al proyecto; en cualquier otro lado abre el primero
                correr('window.soltadosDesdePython(' + json.dumps(rutas) + ')')
            else:
                correr("avisar('No pude leer la ruta del archivo soltado. Usá el botón Abrir.', 'ojo')")
        try:
            w.dom.document.events.drop += DOMEventHandler(soltar, True, True)
            correr('window.__soltarEnPython = true')
        except Exception as e:
            _registrar('no pude registrar el arrastre de archivos: ' + repr(e))

    # en Linux, GTK (python3-gi): pywebview podria elegir Qt si estuviera instalado, y el paquete solo trae lo de GTK
    webview.start(al_iniciar, ventana, debug=depurar, gui=None if sys.platform == 'win32' else 'gtk')


LIMITE_CARGA = 120        # segundos esperando que la pagina cargue por primera vez
LIMITE_ADIOS = 8          # segundos despues del aviso de cierre de la pagina (pagehide) sin que vuelva a latir (auditoria, L8)
LIMITE_SIN_LATIDO = 90    # segundos sin latido = se cerro la pestaña (una pestaña oculta late solo una vez por minuto: el navegador la frena)


def _navegador_como_app():
    """Chrome, Edge, Brave o Chromium, que saben abrir una pagina como aplicacion (--app): una ventana sola, sin pestañas, sin barra
    de direcciones ni de favoritos. None si no hay ninguno (Firefox no tiene ese modo)."""
    if os.name == 'nt':
        bases = [os.environ.get(v) for v in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA')]
        relativas = [r'Google\Chrome\Application\chrome.exe', r'Microsoft\Edge\Application\msedge.exe',
                     r'BraveSoftware\Brave-Browser\Application\brave.exe', r'Chromium\Application\chrome.exe']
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


def _snap_de(programa):
    """El nombre del snap si el navegador viene de uno (en Ubuntu, Chromium y Firefox), o None. Un navegador de snap solo puede
    leer y escribir en las carpetas no ocultas de la casa y en ~/snap/<nombre>: ni ~/.local/share/moviola (el perfil aparte y la
    pagina de arranque) ni /tmp (cada snap tiene el suyo)."""
    if not programa or os.name == 'nt':
        return None
    nombre = os.path.basename(programa)
    real = os.path.realpath(programa)
    if real.startswith('/snap/') or os.path.basename(real) == 'snap':
        return nombre
    if nombre == 'chromium-browser' and os.path.exists('/snap/bin/chromium'):
        return 'chromium'            # en Ubuntu, chromium-browser es un guion que arranca el snap
    return None


def _snap_del_navegador_predeterminado():
    """El snap del navegador predeterminado (xdg-settings dice «firefox_firefox.desktop» para el snap), o None."""
    if os.name == 'nt':
        return None
    try:
        r = subprocess.run(['xdg-settings', 'get', 'default-web-browser'], capture_output=True, timeout=5)
        nombre = r.stdout.decode('utf-8', 'replace').strip()
    except (OSError, subprocess.SubprocessError):
        return None
    import re
    m = re.match(r'^([a-z0-9-]+)_[^/]*\.desktop$', nombre)
    return m.group(1) if m and os.path.exists('/snap/bin/' + m.group(1)) else None


def _carpeta_para(snap):
    """Donde el navegador puede leer lo que Moviola le deja: la carpeta de datos, o la del snap."""
    if snap:
        return os.path.join(os.path.expanduser('~'), 'snap', snap, 'common', 'moviola')
    return DATOS


def _pagina_de_arranque(url, carpeta):
    """En Linux, la direccion con el token no va en la linea de comandos del navegador: /proc/<pid>/cmdline la puede leer
    cualquier usuario de la computadora (auditoria, L3). Se escribe una pagina que solo puede leer el usuario (0600) y que
    redirige a la direccion verdadera; el navegador recibe la ruta de esa pagina, que no sirve de nada sin poder leerla.
    Devuelve la ruta, o None si no se pudo (entonces se abre la direccion como siempre)."""
    import html
    import secrets
    try:
        os.makedirs(carpeta, mode=0o700, exist_ok=True)
        ruta = os.path.join(carpeta, 'arranque-%s.html' % secrets.token_hex(8))
        fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            d = html.escape(url, quote=True)
            f.write('<!DOCTYPE html><meta charset="utf-8"><meta name="referrer" content="no-referrer">'
                    '<meta http-equiv="refresh" content="0;url=' + d + '"><title>Moviola</title>'
                    '<p><a href="' + d + '">Moviola</a></p>\n')
        return ruta
    except OSError as e:
        _registrar('no pude escribir la pagina de arranque: ' + repr(e))
        return None


def _borrar_arranques_viejos(carpeta, edad=LIMITE_CARGA):
    """Las paginas de arranque que quedaron de una Moviola que se corto antes de que el navegador cargara."""
    try:
        nombres = os.listdir(carpeta)
    except OSError:
        return
    ahora = time.time()
    for n in nombres:
        if n.startswith('arranque-') and n.endswith('.html'):
            ruta = os.path.join(carpeta, n)
            try:
                if ahora - os.path.getmtime(ruta) > edad:
                    os.remove(ruta)
            except OSError:
                pass


def _abrir_como_app(url, programa=None):
    """Abre Moviola en una ventana propia del navegador. Con un perfil aparte (en la carpeta de datos): es otra instancia, que no se
    mezcla con las pestañas, los favoritos ni las extensiones de siempre. True si arranco."""
    programa = programa or _navegador_como_app()
    if not programa:
        return False
    perfil = os.path.join(_carpeta_para(_snap_de(programa)), 'navegador')
    try:
        os.makedirs(perfil, mode=0o700, exist_ok=True)
        subprocess.Popen([programa, '--app=' + url, '--user-data-dir=' + perfil, '--no-first-run', '--no-default-browser-check',
                          '--start-maximized'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True)
        return True
    except OSError as e:
        _registrar('no pude abrir el navegador como aplicacion: ' + repr(e))
        return False


def _navegador(api, servidor):
    import pathlib
    import webbrowser
    url = servidor.url_inicio()
    if sys.stdout is not None:
        print('Moviola abierta en el navegador. Cerrá la ventana para terminar.')
    programa = _navegador_como_app()
    arranque = None
    abrir = url
    if os.name != 'nt':
        carpeta = _carpeta_para(_snap_de(programa) if programa else _snap_del_navegador_predeterminado())
        _borrar_arranques_viejos(carpeta)
        arranque = _pagina_de_arranque(url, carpeta)
        if arranque:
            abrir = pathlib.Path(arranque).as_uri()
    if programa and _abrir_como_app(abrir, programa):
        pass
    elif not webbrowser.open(abrir):
        # la direccion lleva el token (la llave de la API): va a la consola, nunca al registro, que queda en el disco
        _registrar('no pude abrir el navegador (la direccion se mostro en la consola)')
        if sys.stdout is not None:
            print('No pude abrir el navegador. Abrí esta dirección: ' + url)

    def borrar_arranque():
        nonlocal arranque
        if arranque:
            try:
                os.remove(arranque)
            except OSError:
                pass
            arranque = None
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
            if sin is not None:
                borrar_arranque()    # ya cargo: la pagina de arranque no hace mas falta
            if sin is None:
                if time.time() - inicio > LIMITE_CARGA:
                    break            # la pagina nunca cargo
            elif sin > LIMITE_SIN_LATIDO and not api.ocupada():
                break                # se cerro la pestaña (y no hay una exportacion ni nada largo a medias)
            elif (servidor.segundos_desde_adios() or 0) > LIMITE_ADIOS and not api.ocupada():
                break                # la pagina aviso que se iba y no volvio (no era una recarga): no hace falta esperar 90 s
    finally:
        _base._COLA_PRINCIPAL = None
        borrar_arranque()


def _selector_de_la_pc(api):
    """Windows y Linux: el selector de archivos de Moviola (el del teléfono, con miniaturas) y su preferencia. Si algo falla al armarlo,
    se sigue con el selector del sistema, como siempre."""
    try:
        _base.PREFIERE_EL_DEL_SISTEMA = api._ajustes_leidos().get('selector') == 'sistema'
        _base.SELECTOR = selector_mod.selector_de_la_pc(api)
    except Exception as e:
        _registrar('no pude armar el selector de archivos de Moviola, uso el del sistema: ' + repr(e))
        _base.SELECTOR = None


def main():
    try:
        os.remove(AQUI_LOG)          # un error viejo no tiene que parecer de esta vez
    except OSError:
        pass
    # lo que dejo una Moviola que se corto a mitad de una exportacion (en segundo plano: no demora el arranque)
    threading.Thread(target=limpiar_temporales_huerfanos, name='limpiar-temporales', daemon=True).start()
    api = API()
    servidor = crear_servidor(api)
    _selector_de_la_pc(api)
    argumentos = [a for a in sys.argv[1:] if not a.startswith('--')]
    api.archivo_inicial = os.path.abspath(argumentos[0]) if argumentos else None
    depurar = '--debug' in sys.argv
    usar_navegador = '--navegador' in sys.argv or not _base._hay_ventana_propia()
    if usar_navegador and '--navegador' not in sys.argv:
        _registrar(('WebView2 no encontrado' if sys.platform == 'win32' else 'sin GTK con WebKit2 (o sin pantalla)') + ': abro en el navegador')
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
        if _base.SELECTOR is not None:
            _base.SELECTOR.cancelar()               # quien esperaba un selector recibe «cancelado»
        api.cerrar()


if __name__ == '__main__':
    main()
