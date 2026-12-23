# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La API: el panel de medios, las fotos, las copias de reproducción y el visor. Se movió de app.py sin cambios (fase D del plan)."""
import re

from api.base import *  # noqa: F401,F403


class MediosAPI:
    # --- interno ---

    def _tira_data_uri(self, archivo):
        with open(archivo, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode('ascii')
        return 'data:image/jpeg;base64,' + b64

    def _soltar_video(self):
        if self.video is not None:
            self.video.cerrar()
            self.video = None
        for v in self.videos.values():
            try:
                v.cerrar()
            except Exception:
                pass
        self.videos = {}

    def _agregar_espectro(self, ruta, info):
        # Waveform: una sola pasada de ffmpeg.
        try:
            a = picos(ruta, 2000)
            info['picos'] = a.get('picos', [])
            info['sin_audio'] = bool(a.get('sin_audio', False))
        except Exception as e:
            _registrar('waveform fallo: ' + repr(e))
            info['picos'], info['sin_audio'] = [], True

    def _datos_solo_audio(self, ruta):
        """Info de un archivo que no tiene video (mp3, wav, flac, m4a...)."""
        try:
            d = cuadros.datos_audio(ruta)
        except cuadros.SinAudio:
            raise ValueError('El archivo no tiene ni video ni audio que se pueda leer.')
        codec = d['codec']
        ext = os.path.splitext(ruta)[1].lower()
        return {
            'solo_audio': True,
            'codec': codec,
            'canales': d['canales'],
            'frecuencia': d['frecuencia'],
            'duracion': d['duracion'],
            'pistas_audio': d['pistas'],
            'web_compatible': ext in _AUDIO_WEB_EXT and codec in _AUDIO_WEB_CODEC,
        }

    def picos_fuente(self, fid):
        """Picos del espectro de una fuente (para dibujar la onda de cada clip). Si todavia no se calcularon (un video recien sumado
        al panel), se calculan ahora."""
        with self._lock_proyecto:
            if fid in self.picos_fuentes:
                return {'picos': self.picos_fuentes[fid]}
            f = self.proyecto.fuentes.get(fid) if self.proyecto is not None else None
            ruta = f['ruta'] if f else None
        if ruta is None:
            return {'picos': []}
        try:
            calculados = picos(ruta, 2000).get('picos', [])
        except Exception as e:
            _registrar('picos de %s fallaron: %r' % (fid, e))
            calculados = []
        with self._lock_proyecto:
            self.picos_fuentes[fid] = calculados
        return {'picos': calculados}

    def _canales_de(self, ruta):
        """Cuántos canales tiene el audio de un archivo (se averigua una vez por archivo). 0 si no se pudo saber."""
        cache = self.__dict__.setdefault('_canales_cache', {})
        if ruta not in cache:
            try:
                cache[ruta] = int(cuadros.datos_audio(ruta).get('canales') or 0)
            except Exception:
                cache[ruta] = 0
        return cache[ruta]

    def picos_rango(self, fid, desde, hasta, n):
        """El zoom real de la onda: los picos de [desde, hasta] segundos de una fuente, en `n` columnas, decodificando solo ese tramo
        (motor.audio.picos_rango). Los segundos son los de la fuente, no los de la linea de tiempo. Si la fuente es estéreo,
        la respuesta trae además "canales": [izquierdo, derecho] para dibujar los dos."""
        with self._lock_proyecto:
            f = self.proyecto.fuentes.get(fid) if self.proyecto is not None and isinstance(fid, str) else None
            ruta = f['ruta'] if f else None
        if ruta is None:
            return {'error': 'Esa fuente no está en el proyecto.'}
        try:
            estereo = self._canales_de(ruta) >= 2
            r = picos_en_rango(ruta, desde, hasta, n, 2 if estereo else 1)
            r['fuente_canales'] = 2 if estereo else 1
            return r
        except (ValueError, TypeError) as e:
            return {'error': str(e)}
        except Exception as e:
            _registrar('picos de un tramo de %s fallaron: %r' % (fid, e))
            return {'error': 'No se pudo leer ese tramo del audio.'}

    # --- proxy de reproduccion ---

    def _limpiar_cache(self):
        try:
            proxy_mod.limpiar(self.cache)
        except Exception as e:
            _registrar('limpiar cache fallo: ' + repr(e))
        try:
            if animaciones_mod is not None:
                animaciones_mod.limpiar()
        except Exception as e:
            _registrar('limpiar las animaciones fallo: ' + repr(e))

    def _cancelar_proxy_actual(self):
        with self._lock_proxy:
            self._epoca_proxy += 1        # los hilos viejos dejan de ser vigentes
            if self._cancelar_proxy is not None:
                self._cancelar_proxy.set()
                self._cancelar_proxy = None

    def _preparar_reproduccion(self, ruta, info):
        """Decide como se va a escuchar este archivo y completa info:
        url, reproducible y proxy ('nada' | 'listo' | 'generando')."""
        self._cancelar_proxy_actual()
        with self._lock_proxy:
            self.estado_proxy = {'ruta': ruta, 'estado': 'nada', 'progreso': 0.0, 'url': '', 'error': ''}
        if info.get('web_compatible'):
            info.update(reproducible=True, proxy='nada', url=self.servidor.publicar(ruta))
            return
        info.update(reproducible=False, proxy='nada', url='')
        if proxy_mod is None:
            return
        try:
            existente = proxy_mod.hay_proxy(ruta, self.cache)
        except Exception as e:
            _registrar('hay_proxy fallo: ' + repr(e))
            existente = None
        if existente:
            url = self.servidor.publicar(existente)
            with self._lock_proxy:
                self.estado_proxy.update(estado='listo', progreso=1.0, url=url)
            info.update(reproducible=True, proxy='listo', url=url)
            return
        with self._lock_proxy:
            epoca = self._epoca_proxy
            evento = threading.Event()
            self._cancelar_proxy = evento
            self.estado_proxy['estado'] = 'generando'
        info.update(proxy='generando')
        threading.Thread(target=self._generar_proxy, args=(ruta, epoca, evento), daemon=True).start()

    def _generar_proxy(self, ruta, epoca, evento):
        def vigente():
            return epoca == self._epoca_proxy

        def avance(fraccion):
            with self._lock_proxy:
                if vigente():
                    self.estado_proxy['progreso'] = round(float(fraccion), 3)

        try:
            acel = self._acel_efectiva()
            codificador = acel['codificar']['codificador'] if (acel and acel['codificar']['usa'] == 'gpu') else None
            r = proxy_mod.generar(ruta, self.cache, al_progresar=avance, cancelar=evento, codificador=codificador)
            with self._lock_proxy:
                if not vigente():
                    return                      # mientras tanto se abrio otro archivo
                url = self.servidor.publicar(r['archivo'])
                self.estado_proxy.update(estado='listo', progreso=1.0, url=url,
                                         usado=r.get('usado', 'cpu'), respaldo=bool(r.get('respaldo')),
                                         motivo_respaldo=r.get('motivo_respaldo', ''))
            if r.get('respaldo'):
                _registrar('el codificador de GPU fallo y se uso el procesador: ' + r.get('motivo_respaldo', ''))
        except proxy_mod.Cancelado:
            return
        except Exception as e:
            _registrar('proxy de ' + ruta + os.linesep + traceback.format_exc())
            mensaje = str(e) if isinstance(e, proxy_mod.ProxyError) else 'No pude preparar la reproducción de este archivo.'
            with self._lock_proxy:
                if vigente():
                    self.estado_proxy.update(estado='error', error=mensaje)

    def proxy_estado(self):
        """Lo consulta la interfaz mientras se prepara la reproduccion."""
        with self._lock_proxy:
            return dict(self.estado_proxy)

    # --- panel de medios: varios videos en el proyecto ---

    def elegir_videos(self):
        """Dialogo del sistema para elegir uno o varios videos para el panel de medios."""
        try:
            rutas = _elegir(self.ventana, 'varios', 'Agregar videos o fotos al proyecto', TIPOS_MEDIOS)
            return {'rutas': rutas} if rutas else {'cancelado': True}
        except Exception as e:
            _registrar('elegir videos fallo: ' + repr(e))
            return {'error': 'No pude abrir el selector de archivos.'}

    def elegir_medios(self):
        """«Crear un proyecto»: uno o varios videos, fotos y audios. Dice de qué clase es cada uno."""
        try:
            rutas = _elegir(self.ventana, 'varios', 'Elegir videos, fotos y audios', TIPOS_PROYECTO)
            if not rutas:
                return {'cancelado': True}
            return {'rutas': list(rutas), 'tipos': [self._clase_de_medio(r) for r in rutas]}
        except Exception as e:
            _registrar('elegir medios fallo: ' + repr(e))
            return {'error': 'No pude abrir el selector de archivos.'}

    def anotar_arrastre(self, que, rutas=()):
        """La ventana de Linux avisa acá, desde su hilo, lo que GTK le cuenta de un arrastre (app._arrastre_gtk): 'datos' (las
        rutas de lo que se está arrastrando; puede llegar al entrar a la ventana o al soltar), 'salio' y 'solto'. No es un
        método de la página: no está en metodos()."""
        ahora = time.monotonic()
        with self._lock_soltados:
            a = self._arrastrado
            if que == 'datos':
                # ¿otro arrastre? El anterior salió de la ventana sin soltar, o ya se soltó hace un rato
                if a['salio'] or (a['solto'] is not None and ahora - a['solto'] > 2.0):
                    a.update(rutas=[], salio=False, solto=None)
                for ruta in rutas:
                    if isinstance(ruta, str) and ruta not in a['rutas']:
                        a['rutas'].append(ruta)
                del a['rutas'][:-64]
            elif que == 'salio':                 # al soltar GTK también avisa que salió, y enseguida que soltó
                a['salio'] = True
            elif que == 'solto':
                a.update(salio=False, solto=ahora)

    def rutas_soltadas(self, nombres=None):
        """La ruta completa de los archivos que se acaban de soltar en la ventana. Hace falta en Linux: la página se entera de que
        soltaron algo pero no recibe la ruta (en GTK WebKit, a veces ni el nombre), y la ventana sí la sabe (anotar_arrastre).
        Con `nombres`, solo esos y en ese orden. No abre nada ni dice nada que la página no pueda pedir de otra forma: contesta
        una sola vez, y solo lo que la persona soltó en los últimos segundos. `ventana` dice si hay una ventana anotando: sin ella
        (el navegador, Windows, el teléfono) contesta enseguida."""
        no_pude = {'error': 'No pude leer la ruta del archivo soltado. Usá el botón Abrir.', 'ventana': True}
        if not self._arrastre:
            return {'error': 'Desde el navegador no puedo leer la ruta de un archivo soltado. Usá el botón Abrir.', 'ventana': False}
        if nombres is None:
            nombres = []
        if not isinstance(nombres, list) or len(nombres) > 64 or not all(isinstance(n, str) and 0 < len(n) <= 255 for n in nombres):
            return no_pude
        limite = time.monotonic() + 1.5          # la ventana y la página se enteran por caminos distintos: se le da un momento
        while True:
            with self._lock_soltados:
                a = self._arrastrado
                if a['solto'] is not None and time.monotonic() - a['solto'] < 10.0 and a['rutas']:
                    rutas = list(a['rutas'])
                    a.update(rutas=[], salio=False, solto=None)          # una sola vez
                    break
            if time.monotonic() > limite:
                return no_pude
            time.sleep(0.05)
        if nombres:
            por_nombre = {}
            for r in rutas:
                por_nombre[os.path.basename(r)] = r
            rutas = [por_nombre[n] for n in nombres if n in por_nombre]
        rutas = [r for r in rutas if os.path.isfile(r)]
        return {'rutas': rutas} if rutas else no_pude

    @staticmethod
    def _clase_de_medio(ruta):
        """'foto', 'audio' o 'video'. Un archivo con nombre de video que solo tiene sonido (una nota de voz en .mp4 o .3gp, un
        .webm de audio) es un audio: si no, «Crear un proyecto» lo abría como proyecto de audio y después le ponía los videos y
        las fotos en una pista de video que en ese modo no se ve ni se exporta. Lo que no se puede leer queda como 'video': al
        abrirlo se da el aviso de siempre."""
        if fotos_mod.es_foto_fija(ruta):
            return 'foto'
        if fotos_mod.es_solo_de_fotos(ruta):
            return 'solo_fotos'                  # HEIC o RAW: solo se abren en el modo Fotos, no entran en un proyecto de video
        if str(ruta).lower().endswith(tuple('.' + e for e in _EXT_AUDIO.split(';'))):
            return 'audio'
        try:
            return 'video' if cuadros.tiene_imagen(ruta) else 'audio'
        except Exception:
            return 'video'

    def agregar_medio(self, ruta):
        """Suma un video al panel de medios (no lo pone en la linea de tiempo: eso lo hace editar_insertar_fuente). Si ya esta, devuelve el que hay."""
        try:
            ruta = os.path.abspath(ruta)
            if not os.path.isfile(ruta):
                return {'error': 'No encontré el archivo: ' + ruta}
            if fotos_mod.es_solo_de_fotos(ruta):
                return {'error': 'Las fotos HEIC y RAW se abren en el modo Fotos; al video se suman en JPG o PNG.'}
            with self._lock_proyecto:
                if self.proyecto is None:
                    return {'error': 'Primero abrí un video o un proyecto.'}
                fid = next((k for k, f in self.proyecto.fuentes.items() if os.path.abspath(f['ruta']) == ruta
                            or (isinstance(f.get('foto'), dict) and os.path.abspath(f['foto']['ruta']) == ruta)), None)
                if fid is not None:
                    return {'fuente': fid, 'repetido': True, 'proyecto': self._proyecto_dict()}
                cuadro = self._cuadro_proyecto() if fotos_mod.es_foto_fija(ruta) else None
            if cuadro is not None:
                try:
                    fid = self._agregar_foto(ruta, cuadro, 'difuminar', fotos_mod.LARGO_INICIAL)
                except fotos_mod.ErrorFoto as e:
                    return {'error': str(e)}
                with self._lock_proyecto:
                    self._marcar_cambio()
                    return {'fuente': fid, 'repetido': False, 'proyecto': self._proyecto_dict()}
            try:
                v = Video(ruta)
            except SinVideo:
                return {'error': 'Ese archivo no tiene imagen. Para sumar música o una voz usá «Agregar audio».'}
            try:
                info = dict(v.info())
                tabla = v.tabla_tiempos()
            finally:
                v.cerrar()
            with self._lock_proyecto:
                fid = self.proyecto.agregar_fuente(ruta, 'video', info['duracion'], tabla, info.get('pistas_audio', 0), inicio=info['inicio'],
                                                   ancho=info['ancho'], alto=info['alto'], fps=info['fps'], vfr=bool(info.get('vfr')),
                                                   rotacion=info.get('rotacion', 0))
                self._marcar_cambio()
                d = self._proyecto_dict()
            return {'fuente': fid, 'repetido': False, 'proyecto': d}
        except Exception as e:
            _registrar('agregar medio ' + str(ruta) + os.linesep + traceback.format_exc())
            return {'error': 'No pude agregar ese archivo. ' + _explicar(e)}

    # --- fotos como clips (fase 21) ---

    def _carpeta_fotos(self):
        return os.path.join(self.cache, 'fotos')

    def _cuadro_proyecto(self):
        """(ancho, alto, fps) del cuadro del proyecto abierto: el del video principal, ya girado. Sin video, 1920x1080 a 30."""
        f = self.proyecto.fuentes.get(self.fid_principal) if self.proyecto is not None else None
        if f and f.get('tipo') == 'video' and f.get('ancho') and f.get('alto'):
            w, h = f['ancho'], f['alto']
            if int(round((f.get('rotacion') or 0) / 90.0)) % 2:
                w, h = h, w
            return int(w), int(h), float(f.get('fps') or FPS_FOTOS)
        return 1920, 1080, FPS_FOTOS

    def _fuente_de_video(self, ruta):
        """info y tabla de tiempos de un video (sin quedar abierto)."""
        v = Video(ruta)
        try:
            return dict(v.info()), v.tabla_tiempos()
        finally:
            v.cerrar()

    def _agregar_foto(self, ruta, cuadro, fondo, largo):
        """Arma el video de la foto con el cuadro del proyecto y la suma como fuente (no la pone en la línea de tiempo)."""
        w, h, fps = cuadro
        mp4 = fotos_mod.video_de_foto(ruta, self._carpeta_fotos(), w, h, fps, fondo)
        info, tabla = self._fuente_de_video(mp4)
        with self._lock_proyecto:
            return self.proyecto.agregar_fuente(mp4, 'video', info['duracion'], tabla, 0, inicio=info['inicio'], ancho=info['ancho'],
                                                alto=info['alto'], fps=info['fps'], vfr=False, rotacion=0,
                                                foto={'ruta': os.path.abspath(ruta), 'fondo': fondo, 'largo': float(largo)})

    def elegir_fotos(self):
        """Dialogo del sistema para elegir varias fotos, y si se quiere videos, para armar un video con ellas."""
        try:
            rutas = _elegir(self.ventana, 'varios', 'Elegir fotos y videos', TIPOS_FOTOS)
            return {'rutas': rutas} if rutas else {'cancelado': True}
        except Exception as e:
            _registrar('elegir fotos fallo: ' + repr(e))
            return {'error': 'No pude abrir el selector de archivos.'}

    @staticmethod
    def _opciones_fotos(opciones):
        o = opciones if isinstance(opciones, dict) else {}
        formato = o.get('formato', 'horizontal')
        if formato not in FORMATOS_FOTOS and formato != 'foto':
            raise fotos_mod.ErrorFoto('Ese formato no se puede elegir.')
        segundos = o.get('segundos', fotos_mod.LARGO_INICIAL)
        if isinstance(segundos, bool) or not isinstance(segundos, (int, float)) or not 0.5 <= segundos <= fotos_mod.LARGO_MAX:
            raise fotos_mod.ErrorFoto('Cada foto dura entre medio segundo y %d segundos.' % int(fotos_mod.LARGO_MAX))
        fondo = o.get('fondo', 'difuminar')
        if fondo not in fotos_mod.FONDOS:
            raise fotos_mod.ErrorFoto('Ese fondo no se puede elegir.')
        transicion = o.get('transicion', '')
        if transicion and transicion not in efectos_mod.TRANSICIONES:
            raise fotos_mod.ErrorFoto('Esa transición no existe.')
        return {'formato': formato, 'segundos': float(segundos), 'fondo': fondo, 'transicion': transicion or '',
                'zoom': bool(o.get('zoom'))}

    @staticmethod
    def _cuadro_de_foto(ruta):
        """El cuadro con la forma de la foto (ya girada), con el lado mayor en 1920."""
        from PIL import ImageOps
        try:
            with fotos_mod.abrir_imagen(ruta) as im:
                w, h = ImageOps.exif_transpose(im).size
        except Exception:
            raise fotos_mod.ErrorFoto('No pude leer la foto %s.' % os.path.basename(ruta))
        k = 1920.0 / max(w, h)
        return fotos_mod.medidas(w * k, h * k)

    def _cuadro_fotos(self, rutas, o):
        """El cuadro de las fotos: el formato elegido, o el de la primera FOTO (puede haber videos antes)."""
        fotos = [r for r in rutas if not _es_video_por_nombre(r)]
        if o['formato'] == 'foto' and fotos:
            w, h = self._cuadro_de_foto(fotos[0])
        else:
            w, h = FORMATOS_FOTOS.get(o['formato'], FORMATOS_FOTOS['horizontal'])
        return w, h, FPS_FOTOS

    def fotos_iniciar(self, rutas, opciones=None):
        """Arma en segundo plano los videos de varias fotos (lo lento). Después fotos_abrir arma el proyecto con ellas."""
        try:
            if not isinstance(rutas, list) or not rutas or len(rutas) > 500:
                return {'error': 'Elegí entre 1 y 500 fotos.'}
            rutas = [os.path.abspath(str(x)) for x in rutas]
            no_son = [os.path.basename(x) for x in rutas if not (fotos_mod.es_foto(x) or _es_video_por_nombre(x))]
            if no_son:
                return {'error': 'Estos archivos no son fotos ni videos: ' + ', '.join(no_son[:4]) + ('…' if len(no_son) > 4 else '')}
            faltan = [os.path.basename(x) for x in rutas if not os.path.isfile(x)]
            if faltan:
                return {'error': 'No encontré: ' + ', '.join(faltan[:4])}
            o = self._opciones_fotos(opciones)
            cuadro = self._cuadro_fotos(rutas, o)
        except fotos_mod.ErrorFoto as e:
            return {'error': str(e)}
        error = self.tr_fotos.iniciar(self._fotos, rutas, o, cuadro, extra={'hechas': 0, 'total': len(rutas)})
        return error or {'ok': True, 'total': len(rutas)}

    def _fotos(self, trabajo, evento, rutas, o, cuadro):
        hechos = [None] * len(rutas)
        cuenta = [0]
        candado = threading.Lock()

        def una(i):
            if evento.is_set():
                return
            if _es_video_por_nombre(rutas[i]):          # un video entra tal cual: no hay nada que preparar
                hechos[i] = rutas[i]
            else:
                hechos[i] = fotos_mod.video_de_foto(rutas[i], self._carpeta_fotos(), cuadro[0], cuadro[1], cuadro[2], o['fondo'])
            with candado:
                cuenta[0] += 1
                trabajo.actualizar(hechas=cuenta[0], progreso=round(cuenta[0] / float(len(rutas)), 3))
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=max(1, min(3, (os.cpu_count() or 2) // 2))) as pool:
            for f in [pool.submit(una, i) for i in range(len(rutas))]:
                f.result()
        if evento.is_set():
            return {'estado': 'cancelado'}
        return {'hechas': len(rutas), 'total': len(rutas), '_lista': list(zip(rutas, hechos)), '_opciones': o, '_cuadro': cuadro}

    def fotos_estado(self):
        return self.tr_fotos.estado()

    def fotos_cancelar(self):
        return self.tr_fotos.cancelar()

    def fotos_abrir(self):
        """Arma el proyecto con las fotos ya preparadas (fotos_iniciar): una detrás de otra, con la transición y el zoom lento
        elegidos. Devuelve lo mismo que abrir()."""
        d = self.tr_fotos.tomar()
        if d is None:
            return {'error': 'Las fotos todavía no están listas.'}
        lista, o, cuadro = d['_lista'], d['_opciones'], d['_cuadro']
        return self._abrir_fotos([r for r, _ in lista], o, cuadro=cuadro, recordar=None)

    def _abrir_fotos(self, rutas, opciones, cuadro=None, recordar=None):
        """Arma el proyecto con fotos y videos, en ese orden. Cada foto se encuadra en el formato elegido y dura lo pedido; cada
        video entra entero, con su sonido, como con «Agregar videos o fotos…». El zoom lento va solo en las fotos; la transición,
        entre todos."""
        try:
            o = self._opciones_fotos(opciones)
            cuadro = cuadro or self._cuadro_fotos(rutas, o)
            if _es_video_por_nombre(rutas[0]):
                primera, foto = rutas[0], None
            else:
                primera = fotos_mod.video_de_foto(rutas[0], self._carpeta_fotos(), cuadro[0], cuadro[1], cuadro[2], o['fondo'])
                foto = {'ruta': rutas[0], 'fondo': o['fondo'], 'largo': o['segundos']}
        except fotos_mod.ErrorFoto as e:
            return {'error': str(e)}
        info = self._abrir(primera, _foto=foto, _recordar=recordar if recordar else '')
        if info.get('error') or len(rutas) == 1 and not (o['zoom'] and foto):
            return info
        try:
            for ruta in rutas[1:]:
                if _es_video_por_nombre(ruta):
                    r = self.agregar_medio(ruta)
                    if r.get('error'):
                        raise ErrorEdicion('%s: %s' % (os.path.basename(ruta), r['error']))
                    fid = r['fuente']
                else:
                    fid = self._agregar_foto(ruta, cuadro, o['fondo'], o['segundos'])
                with self._lock_proyecto:
                    self.proyecto.insertar_fuente(fid)
            with self._lock_proyecto:
                p = self.proyecto
                clips = list(p.pista('V1')['clips'])
                for i, c in enumerate(clips):
                    es_foto = isinstance(p.fuentes[c['fuente']].get('foto'), dict)
                    if o['zoom'] and es_foto:
                        p.agregar_efecto(c['id'], 'zoom_lento', {'direccion': 'acercar' if i % 2 == 0 else 'alejar', 'zoom': 1.15})
                    if o['transicion'] and i > 0:
                        dur = min(1.0, o['segundos'] / 3.0, max(0.0, p.transicion_maxima(c['id'])))
                        lo, _ = efectos_mod.DURACION_TRANSICION
                        if dur >= lo:
                            p.poner_transicion(c['grupo'], o['transicion'], round(dur, 2))
                p._deshacer, p._rehacer = [], []          # armar el proyecto no es algo que se deshaga paso a paso
                self._marcar_cambio()                     # es trabajo nuevo: cuenta como sin guardar y se escribe su recuperacion
                info['proyecto'] = self._proyecto_dict()
                info['duracion_proyecto'] = p.duracion()
            return info
        except (fotos_mod.ErrorFoto, ErrorEdicion) as e:
            return dict(info, aviso=str(e))
        except Exception as e:
            _registrar('armar desde fotos' + os.linesep + traceback.format_exc())
            return dict(info, aviso='No pude sumar todas las fotos y videos. ' + _explicar(e))

    def medio_info(self, fid):
        """Lo que la interfaz necesita de un video que NO es el principal (y del principal, lo mismo): cuadros por segundo, tabla de
        cuadros si el video es de velocidad variable, espectro, tira de miniaturas y como reproducirlo."""
        with self._lock_proyecto:
            f = self.proyecto.fuentes.get(fid) if self.proyecto is not None else None
            if f is None or f['tipo'] != 'video':
                return {'error': 'Ese video no está en el proyecto.'}
            ruta = f['ruta']
            hecho = self.medios.get(fid)
        if hecho is not None:
            return self._con_estado_de_reproduccion(fid, dict(hecho))
        try:
            self._abrir_video_sin_trabar(fid, ruta)
            with self.lock:
                v = self._video_de(fid) if fid != self.fid_principal else self.video
                info = dict(v.info())
                tabla = v.tabla_tiempos()
            if info.get('vfr'):
                info['tiempos'] = tabla
            self._agregar_espectro(ruta, info)
            with self._lock_proyecto:
                self.picos_fuentes[fid] = info.get('picos', [])
            info['tira'] = ''
            info['tira_cantidad'] = info['tira_ancho_mini'] = info['tira_alto_mini'] = 0
            try:
                t = tira(ruta, os.path.join(self.temp, 'tira-%s.jpg' % fid), info['duracion'], 120, 90)
                info['tira'] = self._tira_data_uri(t['archivo'])
                info['tira_cantidad'] = t['cantidad']
                info['tira_ancho_mini'] = t['ancho_mini']
                info['tira_alto_mini'] = t['alto_mini']
            except Exception as e:
                _registrar('tira de %s fallo: %r' % (fid, e))
            info['ruta'] = ruta
            info['fid'] = fid
            info['nombre'] = os.path.basename(ruta)
            self._preparar_medio(fid, ruta, info)
            with self._lock_proyecto:
                self.medios[fid] = info
            return self._con_estado_de_reproduccion(fid, dict(info))
        except Exception as e:
            _registrar('medio_info ' + str(fid) + os.linesep + traceback.format_exc())
            return {'error': 'No pude leer ese video. ' + _explicar(e)}

    def _preparar_medio(self, fid, ruta, info):
        """Como se va a escuchar un video que no es el principal: directo si el navegador puede, o con una copia de reproduccion."""
        if info.get('web_compatible'):
            info.update(reproducible=True, proxy='nada', url=self.servidor.publicar_extra(ruta))
            return
        info.update(reproducible=False, proxy='nada', url='')
        if proxy_mod is None:
            return
        try:
            existente = proxy_mod.hay_proxy(ruta, self.cache)
        except Exception as e:
            _registrar('hay_proxy fallo: ' + repr(e))
            existente = None
        if existente:
            info.update(reproducible=True, proxy='listo', url=self.servidor.publicar_extra(existente))
            return
        evento = threading.Event()
        with self._lock_proxy:
            self.proxies[fid] = {'estado': 'generando', 'progreso': 0.0, 'url': '', 'error': '', 'evento': evento}
        info.update(proxy='generando')
        threading.Thread(target=self._generar_proxy_medio, args=(fid, ruta, evento), daemon=True).start()

    def _generar_proxy_medio(self, fid, ruta, evento):
        def avance(f):
            with self._lock_proxy:
                est = self.proxies.get(fid)
                if est is not None:
                    est['progreso'] = round(float(f), 3)

        while not self._cupo_proxies.acquire(timeout=0.25):      # espera su turno; si mientras tanto se cancela, ni empieza
            if evento.is_set():
                return
        try:
            if evento.is_set():
                return
            acel = self._acel_efectiva()
            cod = acel['codificar']['codificador'] if (acel and acel['codificar']['usa'] == 'gpu') else None
            r = proxy_mod.generar(ruta, self.cache, al_progresar=avance, cancelar=evento, codificador=cod)
            url = self.servidor.publicar_extra(r['archivo'])
            with self._lock_proxy:
                est = self.proxies.get(fid)
                if est is not None:
                    est.update(estado='listo', progreso=1.0, url=url)
        except proxy_mod.Cancelado:
            return
        except Exception as e:
            _registrar('proxy de ' + ruta + os.linesep + traceback.format_exc())
            with self._lock_proxy:
                est = self.proxies.get(fid)
                if est is not None:
                    est.update(estado='error', error=str(e) if isinstance(e, proxy_mod.ProxyError) else 'No pude preparar la reproducción de este archivo.')
        finally:
            self._cupo_proxies.release()

    def _con_estado_de_reproduccion(self, fid, info):
        with self._lock_proxy:
            est = self.proxies.get(fid)
            if est is not None:
                info['proxy'] = est['estado']
                info['proxy_progreso'] = est['progreso']
                info['proxy_error'] = est['error']
                if est['estado'] == 'listo':
                    info.update(reproducible=True, url=est['url'])
        return info

    def medio_estado(self, fid):
        """Lo consulta la interfaz mientras se prepara la reproduccion de uno de los otros videos."""
        with self._lock_proxy:
            est = self.proxies.get(fid)
            if est is None:
                return {'estado': 'nada', 'progreso': 0.0, 'url': '', 'error': ''}
            return {k: v for k, v in est.items() if k != 'evento'}

    def quitar_medio(self, fid):
        """Saca un video del panel de medios. Solo si ningun clip lo usa, y nunca el principal."""
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto.'}
            if fid == self.fid_principal:
                return {'error': 'Ese es el video principal del proyecto: no se puede sacar.'}
            try:
                self.proyecto.quitar_fuente(fid)
            except ErrorEdicion as e:
                return {'error': str(e), 'proyecto': self._proyecto_dict()}
            self.medios.pop(fid, None)
            self.picos_fuentes.pop(fid, None)
            self._marcar_cambio()
            d = self._proyecto_dict()
        with self._lock_proxy:
            est = self.proxies.pop(fid, None)
        if est and est.get('evento') is not None and est['estado'] == 'generando':
            est['evento'].set()
        with self.lock:
            v = self.videos.pop(fid, None)
            if v is not None:
                v.cerrar()
        return {'proyecto': d}

    def _soltar_proxies(self):
        """Se cambia de proyecto: las copias para reproducir que se estaban haciendo para el anterior se cancelan (si no, ffmpeg
        seguia trabajando para medios que ya no estan abiertos). Bajo el candado de las copias, como todo lo demas que las toca."""
        with self._lock_proxy:
            for est in self.proxies.values():
                if est.get('evento') is not None:
                    est['evento'].set()
            self.proxies = {}

    def _abrir_video_sin_trabar(self, fid, ruta):
        """Abre un video del proyecto que todavia no esta abierto SIN tener `self.lock`: si el archivo no trae los tiempos por paquete,
        Video lo recorre entero para armar su indice, y mientras tanto el visor tiene que seguir mostrando cuadros."""
        with self.lock:
            if fid is None or fid == self.fid_principal or fid in self.videos:
                return
        v = Video(ruta)
        with self.lock:
            if fid in self.videos:                             # otro hilo lo abrio mientras tanto
                v.cerrar()
                return
            self.videos[fid] = v
            while len(self.videos) > 3:
                self.videos.pop(next(iter(self.videos))).cerrar()

    def _video_de(self, fid):
        """El Video abierto de un archivo del proyecto (el principal, o uno de los otros, que se abre la primera vez que se pide).
        Se llama con `self.lock` tomado. Se guardan hasta 3 de los otros: mas gastaria memoria de decodificadores."""
        if fid is None or fid == self.fid_principal:
            return self.video
        v = self.videos.pop(fid, None)
        if v is None:
            with self._lock_proyecto:
                f = self.proyecto.fuentes.get(fid) if self.proyecto is not None else None
                ruta = f['ruta'] if f and f['tipo'] == 'video' else None
            if ruta is None:
                return None
            v = Video(ruta)
        self.videos[fid] = v                                   # (re)entra como el mas reciente
        while len(self.videos) > 3:
            viejo = self.videos.pop(next(iter(self.videos)))
            viejo.cerrar()
        return v

    def cuadro_jpeg(self, n, ancho=540, fid=None):
        """JPEG del cuadro n (bytes) del archivo `fid` (por defecto el principal) o None. Lo usa el servidor para GET /frame."""
        try:
            with self.lock:
                v = self._video_de(fid)
                if v is None:
                    return None
                return v.cuadro(int(n), int(ancho))
        except Exception as e:
            _registrar('cuadro %s fallo: %r' % (n, e))
            return None

    def cuadro_a_fotos(self, n, fid=None):
        """Guarda el cuadro n (de la fuente `fid`, por defecto la principal) a tamaño completo, en PNG, en los temporales de la sesión, y
        devuelve su ruta: la página la abre en el modo Fotos. El archivo se llama «<video>-cuadro-<n>.png»."""
        try:
            with self.lock:
                v = self._video_de(fid)
                if v is None:
                    return {'error': 'No hay ningún video abierto con imagen.'}
                if not hasattr(v, 'cuadro_png'):          # el lector sin PyAV (Android) todavía no saca el cuadro entero
                    return {'error': 'Esta copia de Moviola todavía no puede sacar el cuadro entero.'}
                datos = v.cuadro_png(int(n))
                origen = self.ruta if fid in (None, self.fid_principal) else (self.proyecto.fuentes.get(fid) or {}).get('ruta') or self.ruta
            base = re.sub(r'[^\w.\- ]+', '_', os.path.splitext(os.path.basename(origen or 'video'))[0]).strip(' .') or 'video'
            carpeta = os.path.join(self.temp, 'cuadros')
            os.makedirs(carpeta, exist_ok=True)
            ruta = os.path.join(carpeta, '%s-cuadro-%d.png' % (base, int(n)))
            with open(ruta, 'wb') as f:
                f.write(datos)
            return {'ruta': ruta}
        except Exception as e:
            _registrar('cuadro a fotos fallo: %r' % (e,))
            return {'error': 'No pude sacar ese cuadro.'}

    def carpeta_del_proyecto(self):
        """La carpeta del proyecto guardado o, si no se guardó, la del video principal (donde «Usar en el video» deja la foto exportada)."""
        for ruta in (self.ruta_proyecto, self.ruta):
            if ruta and os.path.isdir(os.path.dirname(ruta)):
                return {'ruta': os.path.dirname(os.path.abspath(ruta))}
        return {'error': 'Primero abrí un video o un proyecto.'}

    def cuadro(self, n, ancho=540):
        """Version con base64, solo para pruebas internas (la interfaz usa /frame)."""
        jpg = self.cuadro_jpeg(n, ancho)
        if jpg is None:
            return {'error': 'No pude leer el cuadro %s.' % n}
        return {'jpg': 'data:image/jpeg;base64,' + base64.b64encode(jpg).decode('ascii')}
