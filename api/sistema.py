# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La API: «Acerca de», la GPU y los ajustes. Se movió de app.py sin cambios (fase D del plan)."""
import http.client
import webbrowser

from api.base import *  # noqa: F401,F403
from motor import actualizaciones as actualizaciones_mod


def _version_onnx():
    """En el teléfono, la versión de ONNX Runtime de Java (motor/onnx.py); en la computadora la da el paquete de Python."""
    try:
        from motor import onnx
        return onnx.version()
    except Exception:
        return ''


def _modelos_de_fotos():
    """Los modelos de IA propios del modo Fotos que estén en esta computadora, con su licencia."""
    carpeta = os.path.join(AQUI, 'aerografo')
    if not os.path.isdir(carpeta):
        return []
    try:
        if carpeta not in sys.path:
            sys.path.append(carpeta)
        from fotos import borrar, fondo
        hay = []
        if fondo.buscar('general'):
            hay.append({'nombre': 'U²-Net (quitar el fondo en Fotos)', 'licencia': 'Apache-2.0'})
        if borrar.buscar():
            hay.append({'nombre': 'LaMa (borrar objetos en Fotos)',
                        'licencia': 'Apache-2.0; entrenado con Places365, cuyas condiciones de descarga son de investigación y educación'})
        return hay
    except ImportError:
        return []


class SistemaAPI:
    def _cambiar_ajustes(self, cambio):
        """Lee ajustes.json, le aplica `cambio(ajustes)` y lo guarda, todo con un candado y releyendo el archivo en el momento: asi dos
        cosas que escriben a la vez (la deteccion de GPU, que tarda 10 s, y abrir un archivo) no se pisan."""
        if gpu_mod is None:
            return {}
        with self._lock_ajustes:
            ajustes = gpu_mod.leer_ajustes(self.ajustes_ruta)
            cambio(ajustes)
            gpu_mod.guardar_ajustes(self.ajustes_ruta, ajustes)
            return ajustes

    # --- idioma de la interfaz (motor/idiomas.py) ---

    def _ajustes_leidos(self):
        try:
            with open(self.ajustes_ruta, encoding='utf-8') as f:
                datos = json.load(f)
            return datos if isinstance(datos, dict) else {}
        except (OSError, ValueError):
            return {}

    def _idioma_js(self):
        """idioma.js: el idioma elegido y sus textos. Lo pide la página al cargar, antes que cualquier otro script."""
        codigo = idiomas_mod.actual(self._ajustes_leidos())
        idiomas_mod.fijar(codigo)                       # los selectores de archivos y los cuadros del sistema, en el mismo idioma
        return idiomas_mod.script(codigo)

    def idiomas(self):
        return {'actual': idiomas_mod.actual(self._ajustes_leidos()),
                'lista': [{'codigo': c, 'nombre': n} for c, n in idiomas_mod.IDIOMAS]}

    def idioma_faltantes(self, textos):
        """Solo para armar las traducciones: con MOVIOLA_FALTANTES=<archivo>, la página manda los textos que mostró sin
        traducción y se anotan ahí (uno por renglón). Sin esa variable no hace nada."""
        destino = os.environ.get('MOVIOLA_FALTANTES')
        if not destino or not isinstance(textos, list):
            return {}
        with self._lock_ajustes:
            with open(destino, 'a', encoding='utf-8') as f:
                for t in textos[:2000]:
                    if isinstance(t, str) and len(t) < 2000:
                        f.write(json.dumps(t, ensure_ascii=False) + '\n')
        return {}

    def idioma_elegir(self, codigo):
        """Guarda el idioma; la página se vuelve a cargar para mostrarlo."""
        codigo = idiomas_mod.normalizar(codigo)
        if codigo not in idiomas_mod.CODIGOS:
            return {'error': 'Ese idioma no está.'}
        if gpu_mod is None:
            return {'error': 'No pude guardar el idioma.'}
        try:
            self._cambiar_ajustes(lambda a: a.__setitem__('idioma', codigo))
        except OSError as e:
            _registrar('no pude guardar el idioma: ' + repr(e))
            return {'error': 'No pude guardar el idioma.'}
        return {'ok': True, 'idioma': codigo}

    # --- aceleracion por GPU ---

    def _detectar_gpu(self, forzar=False):
        """Prueba de verdad que puede la PC. Tarda ~10 s, asi que se guarda: solo se repite
        si cambia el equipo, el controlador o el ffmpeg, o si la persona lo pide."""
        with self._lock_gpu:
            if self.detectando:
                return
            self.detectando = True
            if forzar:
                self.deteccion = None
        try:
            ajustes = gpu_mod.leer_ajustes(self.ajustes_ruta)
            guardada = ajustes.get('deteccion')
            if guardada and not forzar and guardada.get('version') == gpu_mod.VERSION:
                if guardada.get('huella') == gpu_mod._huella(gpu_mod.listar_equipo()):
                    self.deteccion = guardada
                    return
            det = gpu_mod.detectar()
            self.deteccion = det
            self._cambiar_ajustes(lambda a: a.__setitem__('deteccion', det))      # se relee: en estos 10 s pudo cambiar otra cosa
            self.error_gpu = ''
        except Exception:
            _registrar('deteccion de GPU fallo: ' + traceback.format_exc())
            self.error_gpu = 'No pude comprobar la aceleración por GPU.'
        finally:
            self.detectando = False

    def _acel_efectiva(self):
        """Que se usa de verdad (con el motivo), o None si todavia no se sabe."""
        if gpu_mod is None or self.deteccion is None:
            return None
        return gpu_mod.resolver(self.deteccion, self.modo_acel)

    def gpu_estado(self):
        det = self.deteccion
        ajustes = gpu_mod.leer_ajustes(self.ajustes_ruta) if gpu_mod else {}
        resumen = gpu_mod.resumen(det) if (gpu_mod and det) else None
        # Se avisa al abrir cuando hay algo que decidir (GPU util y se esta usando el procesador)
        # o la primera vez que se ve este equipo. Si no, no se molesta en cada arranque.
        avisar = bool(det and resumen and (
            ajustes.get('aviso_huella') != det.get('huella') or (resumen['util'] and self.modo_acel == 'cpu')))
        return {'disponible': gpu_mod is not None, 'listo': det is not None, 'detectando': self.detectando,
                'modo': self.modo_acel, 'resumen': resumen,
                'efectivo': gpu_mod.resolver(det, self.modo_acel) if (gpu_mod and det) else None,
                'fecha': det['fecha'] if det else '', 'error': self.error_gpu, 'avisar': avisar}

    def gpu_modo(self, modo):
        if modo not in ('cpu', 'gpu', 'auto'):
            return {'error': 'Modo de aceleración desconocido.'}
        self.modo_acel = modo
        if gpu_mod is not None:
            try:
                self._cambiar_ajustes(lambda a: a.__setitem__('aceleracion', modo))
            except OSError as e:
                _registrar('no pude guardar ajustes: ' + repr(e))
        return self.gpu_estado()

    def gpu_comprobar(self):
        if gpu_mod is not None:
            threading.Thread(target=self._detectar_gpu, args=(True,), daemon=True).start()
            time.sleep(0.05)
        return self.gpu_estado()

    def gpu_visto(self):
        """La interfaz ya mostro el aviso para este equipo."""
        if gpu_mod is not None and self.deteccion is not None:
            huella = self.deteccion.get('huella')
            try:
                self._cambiar_ajustes(lambda a: a.__setitem__('aviso_huella', huella))
            except OSError:
                pass
        return {'ok': True}

    # --- versiones nuevas (motor/actualizaciones.py) ---
    # Buscar a mano siempre se puede. El aviso al abrir arranca apagado: sin un «sí» guardado no se consulta a nadie.

    def actualizaciones_estado(self):
        """`aviso` es None si todavía no se preguntó, o lo que la persona eligió."""
        elegido = self._ajustes_leidos().get('buscar_actualizaciones')
        return {'aviso': elegido if isinstance(elegido, bool) else None}

    def actualizaciones_aviso(self, activar):
        if gpu_mod is None:
            return {'error': 'No pude guardar la elección.'}
        try:
            self._cambiar_ajustes(lambda a: a.__setitem__('buscar_actualizaciones', activar is True))
        except OSError as e:
            _registrar('no pude guardar si avisa de versiones nuevas: ' + repr(e))
            return {'error': 'No pude guardar la elección.'}
        return {'ok': True, 'aviso': activar is True}

    def actualizaciones_buscar(self):
        try:
            ultima = actualizaciones_mod.ultima()
        except (OSError, ValueError, http.client.HTTPException) as e:
            _registrar('no pude preguntar por una version nueva: ' + repr(e))
            return {'error': 'No pude preguntar si hay una versión nueva. Revisá la conexión a internet.'}
        return {'actual': VERSION, 'ultima': ultima, 'hay': actualizaciones_mod.es_mas_nueva(ultima, VERSION)}

    def actualizaciones_al_abrir(self):
        """Lo que la página pregunta al cargar. Consulta como mucho una vez por día (entre medio responde con lo último que
        supo) y, si algo falla, no dice nada: vuelve a probar la próxima vez que se abra."""
        ajustes = self._ajustes_leidos()
        if ajustes.get('buscar_actualizaciones') is not True:
            return {'hay': False}
        vista = ajustes.get('actualizacion_vista')
        vista = vista if isinstance(vista, dict) else {}
        ultima, cuando = vista.get('ultima'), vista.get('cuando')
        ahora = time.time()
        if not (isinstance(cuando, (int, float)) and 0 <= ahora - cuando < 86400 and actualizaciones_mod.numeros(ultima)):
            r = self.actualizaciones_buscar()
            if 'error' in r:
                return {'hay': False}
            ultima = r['ultima']
            try:
                self._cambiar_ajustes(lambda a: a.__setitem__('actualizacion_vista', {'cuando': ahora, 'ultima': ultima}))
            except OSError:
                pass
        return {'hay': actualizaciones_mod.es_mas_nueva(ultima, VERSION), 'ultima': ultima}

    def actualizaciones_abrir(self):
        """Abre la página de descarga, que es fija. En el teléfono la abre la página misma: la app manda al navegador todo
        enlace de afuera (MainActivity)."""
        if es_android():
            return {'enlace': actualizaciones_mod.DESCARGA}
        try:
            abierto = webbrowser.open(actualizaciones_mod.DESCARGA)
        except Exception as e:
            _registrar('no pude abrir la pagina de descarga: ' + repr(e))
            abierto = False
        return {'ok': True} if abierto else {'error': 'No pude abrir el navegador.'}

    # --- API que ve la interfaz ---

    def hay_modo_fotos(self):
        """True si esta copia trae el modo Fotos (la carpeta aerografo/): la página muestra el conmutador Video | Fotos solo si está.
        (El APK de Android todavía no lo trae.)"""
        return {'hay': os.path.isfile(os.path.join(AQUI, 'aerografo', 'servidor.py'))}

    def acerca_de(self):
        """Lo que muestra «Acerca de Moviola»: version, autoria, licencia y que herramientas hay en esta computadora."""
        import importlib.metadata as md

        def v(paquete):
            try:
                return md.version(paquete)
            except Exception:
                return ''
        w = subtitulos_mod.buscar_whisper() if subtitulos_mod else None
        m = subtitulos_mod.buscar_modelo() if subtitulos_mod else None
        y = descargas_mod.buscar_ytdlp() if descargas_mod and not es_android() else None
        yt_telefono = descargas_mod.version_en_el_telefono() if descargas_mod and es_android() else None
        ff = _version_ffmpeg()
        df = limpiar_voz_mod.buscar()
        esr = ia_video_mod.buscar('realesrgan') if ia_video_mod else None
        rif = ia_video_mod.buscar('rife') if ia_video_mod else None
        cf = caras_mod.falta() if caras_mod else 'No se pueden buscar caras en esta instalación.'
        ff_fondo = fondo_mod.falta() if fondo_mod else 'No está en esta instalación.'
        ff_sep = separar_mod.falta() if separar_mod else 'No está en esta instalación.'
        ff_tr = traducir_mod.falta() if traducir_mod else 'No está en esta instalación.'
        pares_tr = traducir_mod.modelos() if (traducir_mod and not ff_tr) else {}
        ff_obj = objetos_mod.falta() if objetos_mod else 'No está en esta instalación.'
        return {
            'nombre': 'Moviola', 'version': VERSION,
            'descripcion': 'Editor de video y audio que corre en tu computadora: no sube nada.',
            'autores': 'Diego Bertelli y Claude (Anthropic)',
            'anio': '2026',
            'licencia': 'GNU GPL v3 o posterior',
            'garantia': 'Se distribuye SIN NINGUNA GARANTÍA.',
            'herramientas': [
                {'nombre': 'FFmpeg', 'hay': bool(ff) and not _ffmpeg_viejo(), 'detalle': (_ffmpeg_viejo() or ff) if ff else 'No encontrado: hace falta para exportar.'},
                {'nombre': 'Transcribir (whisper)', 'hay': bool(w and m), 'detalle': (os.path.basename(m) if (w and m) else 'No está instalado: sin él no se transcribe.')},
                {'nombre': 'Bajar de YouTube (yt-dlp)', 'hay': bool(y or yt_telefono), 'detalle': os.path.basename(y) if y else (yt_telefono or ('No está instalado: winget install yt-dlp.yt-dlp' if os.name == 'nt' else falta_componente()))},
                {'nombre': 'Limpiar la voz (DeepFilterNet)', 'hay': bool(df), 'detalle': os.path.basename(df) if df else falta_componente()},
                {'nombre': 'Mejorar la resolución (Real-ESRGAN)', 'hay': bool(esr), 'detalle': os.path.basename(esr) if esr else falta_componente()},
                {'nombre': 'Cámara lenta con IA (RIFE)', 'hay': bool(rif), 'detalle': os.path.basename(rif) if rif else falta_componente()},
                {'nombre': 'Caras (YuNet)', 'hay': not cf, 'detalle': caras_mod.MODELO if not cf else falta_componente('YuNet')},
                {'nombre': 'Quitar el fondo (RobustVideoMatting)', 'hay': not ff_fondo, 'detalle': fondo_mod.MODELO if not ff_fondo else falta_componente('RVM')},
                {'nombre': 'Separar voz y música (Demucs)', 'hay': not ff_sep, 'detalle': separar_mod.MODELO if not ff_sep else falta_componente('Demucs')},
                {'nombre': 'Traducir subtítulos (Argos Translate)', 'hay': not ff_tr,
                 'detalle': ', '.join('%s → %s' % (de, a) for de, a in sorted(pares_tr)) if not ff_tr else falta_componente()},
                {'nombre': 'Seguir objetos (SAM 2)', 'hay': not ff_obj,
                 'detalle': objetos_mod.VERSION if not ff_obj else falta_componente('SAM2')},
            ],
            'componentes': [
                {'nombre': 'FFmpeg', 'licencia': 'GPL v3'}, {'nombre': 'PyAV ' + v('av'), 'licencia': 'BSD'},
                {'nombre': 'pywebview ' + v('pywebview'), 'licencia': 'BSD'}, {'nombre': 'Pillow ' + v('pillow'), 'licencia': 'MIT-CMU'},
                {'nombre': 'NumPy ' + v('numpy'), 'licencia': 'BSD'},
                {'nombre': 'ONNX Runtime ' + (v('onnxruntime-directml') or v('onnxruntime') or _version_onnx()), 'licencia': 'MIT'},
                {'nombre': 'CTranslate2 ' + v('ctranslate2'), 'licencia': 'MIT'}, {'nombre': 'SentencePiece ' + v('sentencepiece'), 'licencia': 'Apache-2.0'},
                {'nombre': 'Python ' + sys.version.split()[0], 'licencia': 'PSF'},
                {'nombre': 'lottie-web 5.13.0', 'licencia': 'MIT'}]         # va adentro del programa: web/terceros/
            + ([{'nombre': 'yt-dlp ' + yt_telefono, 'licencia': 'Unlicense'}, {'nombre': 'yt-dlp-ejs', 'licencia': 'Unlicense'},
                {'nombre': 'QuickJS', 'licencia': 'MIT'}, {'nombre': 'certifi', 'licencia': 'MPL-2.0'}] if yt_telefono else [])
            + _modelos_de_fotos()
            + ([{'nombre': 'pillow-heif ' + v('pillow-heif'), 'licencia': 'BSD'}] if v('pillow-heif') else [])
            + ([{'nombre': 'rawpy ' + v('rawpy') + ' (LibRaw)', 'licencia': 'MIT; LibRaw: LGPL-2.1 o CDDL'}] if v('rawpy') else []),
            'carpeta_datos': DATOS,
        }

    def acerca_licencia(self):
        """Abre la licencia del programa con el visor del sistema. No recibe ninguna ruta: solo abre la suya.
        El programa armado la trae como LICENSE.txt; el codigo fuente, como LICENSE (sin extension: en Windows va al Bloc de notas)."""
        ruta = os.path.join(AQUI, 'LICENSE.txt')
        if not os.path.isfile(ruta):
            ruta = os.path.join(AQUI, 'LICENSE')
        if not os.path.isfile(ruta):
            return {'error': 'No encuentro el archivo de la licencia junto al programa.'}
        try:
            if es_android():
                # el archivo vive en la carpeta privada de la app: otra app no puede abrirlo. Se manda el texto y la pagina lo muestra.
                with open(ruta, encoding='utf-8', errors='replace') as f:
                    return {'ok': True, 'texto': f.read()}
            if sys.platform == 'win32' and ruta.endswith('.txt'):
                os.startfile(ruta)
            elif sys.platform == 'win32':
                subprocess.Popen([os.path.join(os.environ.get('SystemRoot', 'C:\\Windows'), 'notepad.exe'), ruta])
            else:
                abrir_con_el_sistema(ruta)
            return {'ok': True}
        except Exception as e:
            _registrar('abrir licencia fallo: ' + repr(e))
            return {'error': 'No pude abrir el archivo de la licencia.'}
