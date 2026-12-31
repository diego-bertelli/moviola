# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La API: exportar y los presets. Se movió de app.py sin cambios (fase D del plan)."""
from api.base import *  # noqa: F401,F403


def _puede(args):
    """¿El FFmpeg de esta instalación tiene los codificadores que nombran estos argumentos (-c:v X, -c:a X)?"""
    from motor import capacidades
    if callable(args):
        args = args('alta')
    args = list(args or ())
    return all(capacidades.tiene_codificador(args[i + 1]) for i, a in enumerate(args[:-1]) if a in ('-c:v', '-c:a'))


class ExportarAPI:
    # --- exportar ---

    def exportar_opciones(self):
        """Lo que el dialogo de exportar necesita saber del proyecto actual."""
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para exportar.'}
            p = self.proyecto
            principal = next(iter(p.fuentes.values()))
            tiene_video = any(t['tipo'] == 'video' and t['clips'] for t in p.pistas)
            tiene_audio = any(t['tipo'] == 'audio' and not t['silenciada'] and t['clips'] for t in p.pistas)
            if tiene_video:
                duracion = max(p.fin(c) for t in p.pistas if t['tipo'] == 'video' for c in t['clips'])
            else:
                duracion = p.duracion()
            return {
                'carpeta': os.path.dirname(principal['ruta']),
                'nombre': os.path.splitext(os.path.basename(principal['ruta']))[0],
                'tiene_video': tiene_video, 'tiene_audio': tiene_audio, 'duracion': duracion,
                'disponible': exportar_mod is not None,
                # solo los tipos de archivo que el FFmpeg de esta instalación sabe escribir (el de Android puede venir sin alguno)
                'perfiles': ([{'clave': k, 'nombre': v['nombre'], 'nota': v['nota'], 'ext': v['ext'], 'calidad': v.get('calidad', True), 'gif': k == 'gif', 'gpu': v['gpu']}
                              for k, v in exportar_mod.PERFILES.items() if (_puede(v.get('video')) or self._lo_hace_la_placa(v)) and _puede(v.get('audio'))]
                             + [self._perfil_copia(p)]) if exportar_mod else [],
                'sin_formato': [k for k, v in exportar_mod.FORMATOS_AUDIO.items() if not _puede(v[1])] if exportar_mod else [],
                'gif': {'ancho': list(exportar_mod.GIF_ANCHO), 'fps': list(exportar_mod.GIF_FPS), 'duracion_max': exportar_mod.GIF_DURACION_MAX} if exportar_mod else None,
                'gpu': bool(self.modo_acel == 'gpu' and self._acel_efectiva()
                            and self._acel_efectiva()['codificar']['usa'] == 'gpu'),
            }

    def _lo_hace_la_placa(self, perfil):
        """¿Ese tipo de archivo lo codifica la placa (o el codificador del teléfono) aunque el FFmpeg no traiga su codificador por
        procesador? Pasa en el teléfono: sin x265 (arm64), H.265 se puede exportar si el codificador del teléfono anduvo y la
        persona eligió usarlo. Si después vuelve al procesador, exportar en H.265 dice qué falta."""
        if gpu_mod is None or self.modo_acel != 'gpu' or perfil.get('gpu') != 'hevc':
            return False
        acel = self._acel_efectiva()
        if not acel or acel['codificar']['usa'] != 'gpu':
            return False
        return bool(gpu_mod.codificador_hevc_disponible(self.deteccion, acel['codificar']['codificador']))

    @staticmethod
    def _perfil_copia(p):
        """La opción «Sin recodificar» del diálogo, con lo que dice el análisis del proyecto (se puede o por qué no)."""
        try:
            a = sin_recodificar_mod.analizar(p)
        except Exception as e:
            _registrar('analizar sin recodificar fallo: ' + repr(e))
            a = {'posible': False, 'motivo': 'No pude revisar el proyecto.', 'ext': '.mkv', 'adelanto_max': 0.0, 'cortes': 0}
        if a['posible']:
            nota = 'Copia los tramos tal cual, sin perder calidad: tarda segundos. Solo sirve para cortes.'
            if a['cortes']:
                hasta = ('%.2f' % a['adelanto_max']).replace('.', ',')
                nota += (' Cada tramo empieza en un cuadro clave: 1 corte arranca hasta %s s antes de lo marcado.' % hasta
                         if a['cortes'] == 1 else
                         ' Cada tramo empieza en un cuadro clave: %d cortes arrancan hasta %s s antes de lo marcado.' % (a['cortes'], hasta))
        else:
            nota = 'No se puede en este proyecto. ' + a['motivo']
        return {'clave': 'copia', 'nombre': 'Sin recodificar (solo cortes, rápido)', 'nota': nota, 'ext': a['ext'], 'calidad': False,
                'gif': False, 'gpu': None, 'copia': True, 'posible': a['posible']}

    def exportar_destino(self, carpeta, nombre, formato, perfil='mp4_h264'):
        """El nombre libre que tendria el archivo (base-v1.ext, base-v2.ext...): no crea nada."""
        if exportar_mod is None:
            return {'error': 'El exportador no está disponible.'}
        if formato in exportar_mod.FORMATOS_AUDIO:
            ext = exportar_mod.FORMATOS_AUDIO[formato][0]
        elif formato in exportar_mod.FORMATOS_VIDEO and perfil == 'copia':
            copia = self._copia_del_proyecto()
            ext = sin_recodificar_mod.analizar(copia)['ext'] if copia is not None else '.mkv'
        elif formato in exportar_mod.FORMATOS_VIDEO:
            ext = exportar_mod.PERFILES.get(perfil, exportar_mod.PERFILES['mp4_h264'])['ext']
        else:
            return {'error': 'Formato desconocido.'}
        return {'archivo': exportar_mod.siguiente_destino(
            str(carpeta), exportar_mod._nombre_seguro(str(nombre)), ext)}

    def exportar_iniciar(self, opciones):
        """Arranca la exportacion en segundo plano, sobre una COPIA del proyecto de este momento:
        si la persona sigue editando mientras tanto, el archivo no cambia."""
        if exportar_mod is None:
            return {'error': 'El exportador no está disponible.'}
        try:
            formato = str(opciones.get('formato'))
            carpeta = str(opciones.get('carpeta') or '')
            nombre = str(opciones.get('nombre') or '')
            encuadre = str(opciones.get('encuadre') or 'recortar')
            foco = opciones.get('foco') or [0.5, 0.5]
            foco = (min(max(float(foco[0]), 0.0), 1.0), min(max(float(foco[1]), 0.0), 1.0))
            if not all(math.isfinite(x) for x in foco):
                raise ValueError('foco')
            normalizar = bool(opciones.get('normalizar'))
            subs = opciones.get('subtitulos') or {}
            subs = {k: bool(subs.get(k)) for k in ('quemar', 'srt', 'vtt')}
            perfil = str(opciones.get('perfil') or 'mp4_h264')
            calidad = str(opciones.get('calidad') or 'alta')
            gif = opciones.get('gif')
            if gif is not None:
                gif = {'ancho': int(gif.get('ancho', 480)), 'fps': int(gif.get('fps', 10))}
        except (AttributeError, TypeError, ValueError, IndexError):
            return {'error': 'Las opciones de exportación no son válidas.'}
        if formato not in exportar_mod.FORMATOS_VIDEO and formato not in exportar_mod.FORMATOS_AUDIO:
            return {'error': 'Formato desconocido.'}
        if (perfil not in exportar_mod.PERFILES and perfil != 'copia') or calidad not in exportar_mod.CALIDADES:
            return {'error': 'El tipo de archivo o la calidad no son válidos.'}
        if perfil != 'copia' and _ffmpeg_viejo():
            return {'error': _ffmpeg_viejo()}
        # un tipo de archivo que el FFmpeg de esta instalación no sabe escribir (la página no lo ofrece; por si llega igual)
        if formato in exportar_mod.FORMATOS_AUDIO:
            puede = _puede(exportar_mod.FORMATOS_AUDIO[formato][1])
        else:
            puede = perfil == 'copia' or (_puede(exportar_mod.PERFILES[perfil].get('video')) and _puede(exportar_mod.PERFILES[perfil].get('audio')))
        if not puede:
            return {'error': 'Esta instalación de Moviola todavía no puede exportar ese tipo de archivo. Elegí otro.'}
        if not os.path.isdir(carpeta):
            return {'error': 'La carpeta de destino no existe: ' + carpeta}
        try:
            # con la extensión de lo que se va a exportar: en Android, «Videos» acepta un .mp4 pero no un .mp3
            if formato in exportar_mod.FORMATOS_AUDIO:
                ext = exportar_mod.FORMATOS_AUDIO[formato][0]
            else:
                ext = '.gif' if gif is not None else (exportar_mod.PERFILES.get(perfil) or {}).get('ext')
            probar_escritura(carpeta, ext)
        except OSError:
            return {'error': 'No puedo escribir en esa carpeta. Elegí otra.'}
        ocupado = self._export_ocupado()
        if ocupado:
            return ocupado
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para exportar.'}
            copia = self.proyecto.instantanea()             # sin el historial de deshacer: hasta 200 estados que no hacen falta
        if any(subs.values()) and not copia.subtitulos['frases']:
            return {'error': 'Pediste subtítulos pero no hay ninguna frase: transcribí o escribí alguna primero.'}
        if formato in exportar_mod.FORMATOS_VIDEO and perfil != 'copia':
            # las animaciones las dibuja la página: si alguna no está al tamaño de esta salida, no se arranca; la página
            # recibe la lista, las dibuja (animacion_cuadro) y vuelve a pedir lo mismo
            faltan = self._animaciones_que_faltan(copia, formato)
            if faltan:
                return {'animaciones': faltan}
        acel = self._acel_efectiva()
        # Para el archivo FINAL la calidad importa mas que la velocidad: Automatico usa el procesador;
        # solo se usa la GPU si la persona la eligio de forma explicita.
        codificador = (acel['codificar']['codificador']
                       if (self.modo_acel == 'gpu' and acel and acel['codificar']['usa'] == 'gpu') else None)
        if perfil == 'copia':
            codificador = None
        if codificador and exportar_mod.PERFILES[perfil]['gpu'] == 'hevc':
            codificador = gpu_mod.codificador_hevc_disponible(self.deteccion, codificador)   # puede ser None: se usa el procesador
        return self.tr_export.iniciar(self._exportar, copia, carpeta, nombre or None, formato, encuadre, foco, normalizar, codificador,
                                      subs, perfil, calidad, gif, extra={'formato': formato}) or {'ok': True}

    def _export_ocupado(self):
        """El error si exportar no puede arrancar ahora (hay otra exportación o un preset), o None. Se mira antes de copiar el
        proyecto, para no copiar en vano; tr_export.iniciar lo vuelve a mirar adentro del candado."""
        if self.tr_export.corriendo():
            return {'error': self.tr_export.ocupado_msg}
        for otro, mensaje in self.tr_export.excluye:
            if otro.corriendo():
                return {'error': mensaje}
        return None

    def _exportar(self, trabajo, evento, copia, carpeta, nombre, formato, encuadre, foco, normalizar, codificador, subs=None,
                  perfil='mp4_h264', calidad='alta', gif=None):
        r = exportar_mod.exportar(copia, carpeta, nombre, formato, encuadre, foco, normalizar, -14.0, None,
                                  codificador, trabajo.avance, evento, subtitulos=subs, perfil=perfil, calidad=calidad, gif=gif)
        tam = os.path.getsize(r['archivo'])
        self._ultimo_export = r['archivo']
        avisar_a_la_galeria(r['archivo'], *r.get('subtitulos', []))
        return {
            'formato': formato, 'archivo': r['archivo'],
            'nombre': os.path.basename(r['archivo']), 'carpeta': os.path.dirname(r['archivo']),
            'duracion': round(r['duracion'], 2), 'tamano_bytes': tam, 'dimensiones': r.get('tamano'),
            'fps': _fps_numero(r.get('fps')), 'respaldo': bool(r.get('respaldo')), 'motivo_respaldo': r.get('motivo_respaldo', ''),
            'normalizado': bool(r.get('normalizacion')), 'pidio_normalizar': normalizar,
            'subtitulos': [os.path.basename(x) for x in r.get('subtitulos', [])],
            'perfil': ('Sin recodificar' if perfil == 'copia' else exportar_mod.PERFILES[perfil]['nombre']) if formato in exportar_mod.FORMATOS_VIDEO else '',
            'calidad': calidad, 'copia': perfil == 'copia', 'adelanto_max': r.get('adelanto_max', 0.0),
            'ia_cpu': bool(r.get('ia_cpu')), 'sin_caras': int(r.get('sin_caras') or 0),
            'aviso_duracion': r.get('aviso_duracion') or ''}

    def exportar_estado(self):
        return self.tr_export.estado()

    def exportar_cancelar(self):
        return self.tr_export.cancelar()

    # --- la vista previa corta (motor/previa.py) ---

    def previa_iniciar(self, t, confirmado=False):
        """Arma, en segundo plano, unos segundos desde el segundo t tal como van a salir al exportar. Con efectos de IA no arranca
        sin `confirmado`: devuelve cuánto se calcula que va a tardar, para que la persona decida. `sin_agrandar` avisa que el tramo
        usa «Mejorar la resolución (IA)», que la muestra no incluye."""
        if exportar_mod is None:
            return {'error': 'El exportador no está disponible.'}
        try:
            t = float(t)
            if not math.isfinite(t):
                raise ValueError('t')
        except (TypeError, ValueError):
            return {'error': 'No sé desde dónde mostrar la vista previa.'}
        if _ffmpeg_viejo():
            return {'error': _ffmpeg_viejo()}
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para exportar.'}
            if not any(p['clips'] for p in self.proyecto.pistas):
                return {'error': 'No hay nada para mostrar.'}
            from motor import previa
            copia, referencia, desde, hasta = previa.recortar(self.proyecto, t)
        faltan = self._animaciones_que_faltan(copia, 'original', referencia)
        if faltan:
            return {'animaciones': faltan}          # la página las dibuja y vuelve a pedir (ver exportar_iniciar)
        ia = previa.estimar_ia(copia)
        if ia and confirmado is not True:
            return {'confirmar': True, 'segundos': round(ia * self._factor_previa_ia()), 'sin_agrandar': copia.sin_agrandar}
        return self.tr_previa.iniciar(self._previa, copia, referencia, desde, hasta, ia) or {'ok': True, 'sin_agrandar': copia.sin_agrandar}

    def _factor_previa_ia(self):
        """Cuánto más (o menos) que la computadora de referencia tarda esta: lo aprendido de sus vistas previas anteriores."""
        f = self._ajustes_leidos().get('previa_ia_factor')
        return min(30.0, max(0.1, float(f))) if isinstance(f, (int, float)) and math.isfinite(f) else 1.0

    def _aprender_previa_ia(self, segundos, estimado):
        if segundos < 5:                # tan corto que casi todo es abrir y codificar: no dice nada de la IA
            return
        nuevo = min(30.0, max(0.1, segundos / estimado))
        if 'previa_ia_factor' in self._ajustes_leidos():
            nuevo = (nuevo + self._factor_previa_ia()) / 2.0
        try:
            self._cambiar_ajustes(lambda a: a.__setitem__('previa_ia_factor', round(nuevo, 3)))
        except Exception as e:          # sin poder guardarlo, la próxima vez estima igual que hoy
            _registrar('no pude guardar la velocidad de la IA: ' + repr(e))

    def _previa(self, trabajo, evento, copia, referencia, desde, hasta, ia=0.0):
        carpeta = os.path.join(self.temp, 'previa')
        os.makedirs(carpeta, exist_ok=True)
        for viejo in os.listdir(carpeta):
            try:
                os.remove(os.path.join(carpeta, viejo))
            except OSError:
                pass                    # el visor todavía lo está leyendo: se borra la próxima vez, o al cerrar
        empezo = time.time()
        if referencia is None:          # solo audio: sale un WAV, que lo reproduce cualquiera
            r = exportar_mod.exportar(copia, carpeta, 'previa', 'wav', al_progresar=trabajo.avance, cancelar=evento)
        else:
            r = exportar_mod.exportar(copia, carpeta, 'previa', 'original', 'recortar', al_progresar=trabajo.avance, cancelar=evento,
                                      subtitulos={'quemar': bool(copia.subtitulos['frases'])}, calidad='liviana',
                                      previa={'referencia': referencia, 'alto': 540})
        if ia:
            self._aprender_previa_ia(time.time() - empezo, ia)
        return {'url': self.servidor.publicar_extra(r['archivo']), 'desde': round(desde, 3), 'hasta': round(hasta, 3)}

    def previa_estado(self):
        return self.tr_previa.estado()

    def previa_cancelar(self):
        return self.tr_previa.cancelar()

    # --- presets y lotes (motor/lotes.py) ---

    def presets_catalogo(self):
        """Los presets («Reel en un clic») y lo que esta PC puede hacer con ellos (transcribir necesita whisper)."""
        if lotes_mod is None:
            return {'error': 'Los presets no están disponibles.'}
        with self._lock_proyecto:
            principal = next(iter(self.proyecto.fuentes.values()), None) if self.proyecto is not None else None
        return {'presets': lotes_mod.lista_presets(),
                'transcripcion': subtitulos_mod.estado_transcripcion() if subtitulos_mod else {'disponible': False, 'motivo': 'Los subtítulos no están disponibles.'},
                'idiomas': [{'valor': k, 'nombre': n} for k, n in subtitulos_mod.IDIOMAS] if subtitulos_mod else [],
                'hay_proyecto': self.proyecto is not None,
                'carpeta': os.path.join(os.path.dirname(principal['ruta']), lotes_mod.CARPETA_SALIDA) if principal else '',
                'maximo': lotes_mod.ENTRADAS_MAX}

    def lote_iniciar(self, opciones):
        """Procesa con un preset, en segundo plano: el PROYECTO ABIERTO (una copia de este momento; lo que se ve no cambia) o una lista de archivos.
        opciones: {preset, cambios, origenes: [rutas] o None, carpeta}. Un archivo con problemas no detiene a los demas."""
        if lotes_mod is None or exportar_mod is None:
            return {'error': 'Los presets no están disponibles.'}
        try:
            clave = str(opciones.get('preset'))
            cambios = opciones.get('cambios') or {}
            origenes = opciones.get('origenes')
            carpeta = str(opciones.get('carpeta') or '')
            if not isinstance(cambios, dict):
                raise TypeError('cambios')
            receta = lotes_mod.preparar_preset(clave, cambios)
            if origenes is not None:
                if not isinstance(origenes, list) or not origenes or not all(isinstance(o, str) for o in origenes):
                    raise TypeError('origenes')
                origenes = lotes_mod.listar_entradas(origenes)
        except lotes_mod.ErrorLote as e:
            return {'error': str(e)}
        except (AttributeError, TypeError, ValueError):
            return {'error': 'Las opciones del preset no son válidas.'}
        copia = None
        if origenes is None:
            copia = self._copia_del_proyecto()
            if copia is None:
                return {'error': 'No hay nada abierto: elegí los archivos que querés procesar.'}
            faltan = self._animaciones_que_faltan(copia, receta.get('formato'))
            if faltan:
                return {'animaciones': faltan}      # la página las dibuja y vuelve a pedir (ver exportar_iniciar)
            principal = next(iter(copia.fuentes.values()))
            if not carpeta:
                carpeta = os.path.join(os.path.dirname(principal['ruta']), lotes_mod.CARPETA_SALIDA)
        elif carpeta and not os.path.isdir(carpeta):
            return {'error': 'La carpeta de destino no existe: ' + carpeta}
        if carpeta:
            try:
                os.makedirs(carpeta, exist_ok=True)
                probar_escritura(carpeta)
            except OSError:
                return {'error': 'No puedo escribir en esa carpeta. Elegí otra.'}
        n = 1 if copia is not None else len(origenes)
        error = self.tr_lote.iniciar(self._lote, receta, copia, origenes, carpeta or None,
                                     extra={'i': 0, 'n': n, 'nombre': '', 'paso': 'Empezando…', 'resultados': [], 'preset': receta['nombre']})
        return error or {'ok': True, 'n': n}

    def _lote(self, trabajo, evento, receta, copia, origenes, carpeta):
        def progreso(i, n, fr, nombre):
            trabajo.actualizar(i=i, n=n, nombre=nombre, progreso=round(min(1.0, (i + fr) / float(n)), 3))

        def paso(i, n, p, texto):
            trabajo.actualizar(i=i, n=n, paso=texto)

        def compacto(r):
            if not r.get('ok'):
                return {'origen': r.get('origen', ''), 'nombre': os.path.basename(r.get('origen', '')), 'ok': False,
                        'cancelado': bool(r.get('cancelado')), 'error': r.get('error', '')}
            return {'origen': r['origen'], 'nombre': os.path.basename(r['archivo']), 'ok': True, 'archivo': r['archivo'], 'carpeta': os.path.dirname(r['archivo']),
                    'duracion': round(r['duracion'], 2), 'tamano_bytes': os.path.getsize(r['archivo']), 'avisos': r.get('avisos', []),
                    'silencios_quitados': r.get('silencios_quitados', 0), 'frases': r.get('frases', 0), 'subtitulos': [os.path.basename(x) for x in r.get('subtitulos', [])]}

        if copia is not None:
            principal = next(iter(copia.fuentes.values()))
            nombre_proyecto = os.path.basename(principal['ruta'])
            try:
                r = lotes_mod.procesar(nombre_proyecto, carpeta, receta, None, lambda fr: progreso(0, 1, fr, nombre_proyecto), evento,
                                       lambda p, t: paso(0, 1, p, t), None, copia)
                r['ok'] = True
            except _Cancelado:
                r = {'origen': principal['ruta'], 'ok': False, 'cancelado': True, 'error': 'Cancelado.'}
            except (lotes_mod.ErrorLote, exportar_mod.ExportError, ErrorEdicion) as e:
                r = {'origen': principal['ruta'], 'ok': False, 'error': str(e)}
            resultado = {'resultados': [r], 'ok': 1 if r['ok'] else 0, 'fallaron': 0 if (r['ok'] or r.get('cancelado')) else 1,
                         'canceladas': 1 if r.get('cancelado') else 0}
        else:
            resultado = lotes_mod.procesar_lote(origenes, carpeta, receta, progreso, evento, paso)
        filas = [compacto(r) for r in resultado['resultados']]
        avisar_a_la_galeria(*[f['archivo'] for f in filas if f.get('ok')])
        ultimo = next((f['archivo'] for f in reversed(filas) if f.get('ok')), None)
        if ultimo:
            self._ultimo_export = ultimo
        estado = 'cancelado' if (evento.is_set() and not any(f['ok'] for f in filas) or resultado['canceladas'] and not resultado['ok']) else 'listo'
        return {'estado': estado, 'progreso': 1.0 if estado == 'listo' else 0.0, 'n': len(filas), 'resultados': filas, 'ok': resultado['ok'],
                'fallaron': resultado['fallaron'], 'canceladas': resultado['canceladas'], 'preset': receta['nombre']}

    def lote_estado(self):
        return self.tr_lote.estado()

    def lote_cancelar(self):
        return self.tr_lote.cancelar()

    def elegir_carpeta(self):
        """Dialogo del sistema para elegir la carpeta de destino."""
        try:
            ruta = _elegir(self.ventana, 'carpeta', 'Carpeta de destino')
            return {'ruta': ruta} if ruta else {'cancelado': True}
        except Exception as e:
            _registrar('elegir carpeta fallo: ' + repr(e))
            return {'error': 'No pude abrir el selector de carpetas.'}

    def mostrar_en_carpeta(self):
        """Abre el explorador de archivos con el ULTIMO archivo exportado seleccionado.
        No recibe ninguna ruta de la interfaz: solo abre lo que la app misma exporto. (Es para que la interfaz no tenga que
        saber la ruta, no una barrera de seguridad: con el token, otros metodos abren cualquier archivo. La barrera es el token.)"""
        ruta = self._ultimo_export
        if not ruta or not os.path.isfile(ruta):
            return {'error': 'No encuentro el archivo exportado.'}
        try:
            abrir_con_el_sistema(ruta, seleccionar=True)
            return {'ok': True}
        except Exception as e:
            _registrar('mostrar en carpeta fallo: ' + repr(e))
            return {'error': 'No pude abrir la carpeta.'}
