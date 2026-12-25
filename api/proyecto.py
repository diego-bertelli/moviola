# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La API: abrir, guardar, recientes, recuperación y retomar. Se movió de app.py sin cambios (fase D del plan)."""
from api.base import *  # noqa: F401,F403
from api import base as _base


class ProyectoAPI:
    # --- proyecto de edicion ---

    def _armar_proyecto(self, ruta, info, tabla, foto=None):
        """Un proyecto nuevo con el archivo entero: V1 (video) y A1 (audio) enlazados. foto: si el video sale de una foto (fase 21),
        {'ruta', 'fondo', 'largo'}: el clip dura `largo` y el nombre que se ve es el de la foto."""
        p = Proyecto()
        if foto:
            fid = p.agregar_fuente(ruta, 'video', info['duracion'], tabla, 0, inicio=info['inicio'], ancho=info['ancho'],
                                   alto=info['alto'], fps=info['fps'], vfr=False, rotacion=0, foto=dict(foto))
        elif info.get('solo_audio'):
            fid = p.agregar_fuente(ruta, 'audio', info['duracion'], None, info.get('pistas_audio', 1),
                                   codec=info.get('codec', ''), web_compatible=bool(info.get('web_compatible')))
        else:
            fid = p.agregar_fuente(ruta, 'video', info['duracion'], tabla, info.get('pistas_audio', 0),
                                   inicio=info['inicio'], ancho=info['ancho'], alto=info['alto'], fps=info['fps'],
                                   vfr=bool(info.get('vfr')), rotacion=info.get('rotacion', 0))
        p.nuevo_desde_fuente(fid)
        with self._lock_proyecto:
            self.proyecto = p
            self.picos_fuentes = {fid: info.get('picos', [])}
            self.fid_principal = fid
            self.medios = {}
            self._soltar_proxies()

    # --- recuperacion: una copia del trabajo sin guardar, por si se cierra la ventana o se corta la luz ---

    # Cada Moviola abierta escribe SU copia (recuperacion-<proceso>.moviola): dos ventanas no se pisan, y abrir otro archivo nunca borra
    # la copia de un cierre anterior (es de otro proceso). Esa copia vieja se borra solo cuando se recupera o se descarta a mano.

    def _ruta_recuperacion(self):
        """La copia de ESTA Moviola."""
        return os.path.join(os.path.dirname(self.ajustes_ruta), 'recuperacion-%d.moviola' % os.getpid())

    def _recuperaciones_ajenas(self):
        """Las copias que dejaron Moviolas que ya no estan abiertas (la mas nueva primero). Incluye la recuperacion.moviola de
        las versiones anteriores."""
        carpeta = os.path.dirname(self.ajustes_ruta)
        out = []
        try:
            nombres = os.listdir(carpeta)
        except OSError:
            return []
        for n in nombres:
            if n == 'recuperacion.moviola':
                pid = None
            elif n.startswith('recuperacion-') and n.endswith('.moviola') and n[13:-8].isdigit():
                pid = int(n[13:-8])
                if pid == os.getpid() or _proceso_vivo(pid):
                    continue                         # la de esta ventana, o la de otra Moviola que sigue abierta
            else:
                continue
            ruta = os.path.join(carpeta, n)
            try:
                out.append((os.path.getmtime(ruta), ruta))
            except OSError:
                pass
        return [r for _, r in sorted(out, reverse=True)]

    def _marcar_cambio(self):
        self._cambios += 1
        if self._temporizador_recup is not None:
            self._temporizador_recup.cancel()
        t = threading.Timer(1.5, self._escribir_recuperacion)      # se junta una racha de cambios en una sola escritura
        t.daemon = True
        self._temporizador_recup = t
        t.start()

    def _escribir_recuperacion(self):
        try:
            with self._lock_proyecto:
                if self.proyecto is None or self._cambios == self._cambios_guardados:
                    return
                self._guardar_copia(self._ruta_recuperacion())
        except Exception as e:
            _registrar('no pude escribir la recuperacion: ' + repr(e))

    def _guardar_copia(self, ruta):
        # anota de que proyecto viene: al recuperarla, «Guardar» vuelve a ese archivo en vez de pedir un nombre nuevo
        self.proyecto.guardar(ruta, extra={'recuperacion_de': self.ruta_proyecto or ''})

    def _borrar_recuperacion(self, cancelar=False):
        """Borra la copia de ESTA Moviola. Bajo el candado del proyecto: no se cruza con una escritura en curso. Solo con `cancelar`
        (se abre otra cosa) se descarta tambien la escritura pendiente; al guardar no: un cambio hecho justo despues tiene que
        quedar copiado."""
        with self._lock_proyecto:
            if cancelar and self._temporizador_recup is not None:
                self._temporizador_recup.cancel()
                self._temporizador_recup = None
            try:
                os.remove(self._ruta_recuperacion())
            except OSError:
                pass

    def _proyecto_dict(self, partes=None):
        """El proyecto para la pagina. partes=None: entero. Si no, solo esas de las partes grandes (subtitulos, objetos): es una
        respuesta parcial y la pagina completa lo que falta con su copia (web/parcial.js)."""
        d = self.proyecto.a_dict() if partes is None else self.proyecto.a_dict(partes)
        versiones = self.proyecto.versiones()
        d['versiones'] = {k: versiones[k] for k in PARTES_PARCIALES}
        if partes is not None:
            d['parcial'] = True
        d['archivo_proyecto'] = os.path.basename(self.ruta_proyecto) if self.ruta_proyecto else ''
        d['ruta_proyecto'] = self.ruta_proyecto or ''
        d['sin_guardar'] = self._cambios != self._cambios_guardados
        for f in d['fuentes'].values():
            f['nombre'] = os.path.basename(f['foto']['ruta'] if isinstance(f.get('foto'), dict) else f['ruta'])
        # cuanto admite una transicion en la entrada de cada clip (0 = no se puede): la interfaz lo usa para ofrecerla o no
        for p in d['pistas']:
            arriba = p['tipo'] == 'video' and p['id'] != 'V1'
            for i, c in enumerate(p['clips']):
                c['transicion_max'] = self.proyecto.transicion_maxima(c['id'])
                # un video puesto encima: la forma de su recuadro, para que el visor lo dibuje como va a salir. Y si la pelicula empieza
                # en negro, la del primer clip de la principal: es la forma de ese negro, y el visor todavia no vio ninguna imagen
                if arriba:                          # sus dos transiciones, contra lo que se ve debajo: cuanto pueden durar
                    c['transiciones'] = self.proyecto.transiciones_de_arriba(c['id'])
                if arriba or (p['id'] == 'V1' and i == 0 and c['inicio'] > 0):
                    c['forma'] = self._forma_de_clip(c)
        return d

    def _forma_de_clip(self, c):
        """Ancho / alto con que el exportador pone la imagen de este clip: la de su archivo como se ve (con el giro del celular y
        los pixeles no cuadrados de las camaras viejas) despues de los efectos que la cambian (rotar, recortar los bordes). Es la
        misma cuenta del exportador (motor/exportar.py, _dims_del_clip), sobre el mismo sondeo del archivo, que queda guardado:
        ffprobe corre una sola vez por archivo. Si el archivo no esta a mano, sale de las medidas que guardo el proyecto."""
        f = self.proyecto.fuentes.get(c['fuente']) or {}
        if proxy_mod is not None and exportar_mod is not None:
            try:
                v = proxy_mod.sondear(f['ruta']).get('video')
                if v:
                    w, h = exportar_mod._dims_del_clip(v, c)
                    if w > 0 and h > 0:
                        return round(w / float(h), 6)
            except (OSError, KeyError, TypeError, ValueError, proxy_mod.ProxyError):
                pass
        return self.proyecto.forma_de_clip(c['id'])

    def retomar(self):
        """Lo mismo que devolvio abrir() la ultima vez, con el proyecto de AHORA: si la pagina se recarga (F5 en el navegador),
        vuelve a mostrar lo que el motor tiene abierto, con sus cambios, en vez de la pantalla de inicio."""
        with self._lock_proyecto:
            previa = getattr(self, '_ultima_apertura', None)
            if self.proyecto is None or not previa or previa.get('ruta') != self.ruta:
                return {'nada': True}
            d = dict(previa)
            d['proyecto'] = self._proyecto_dict()
            d['duracion_proyecto'] = self.proyecto.duracion()
        with self._lock_proxy:
            est = dict(self.estado_proxy)
        if est.get('estado') == 'listo' and est.get('url'):
            d.update(reproducible=True, proxy='listo', url=est['url'])
        elif est.get('estado') in ('generando', 'error'):
            d['proxy'] = est['estado']
        return d

    def proyecto_estado(self):
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto.'}
            return {'proyecto': self._proyecto_dict()}

    def _copia_del_proyecto(self):
        """Una copia liviana (sin el historial de deshacer) para trabajar sin tener tomado el candado del proyecto."""
        with self._lock_proyecto:
            if self.proyecto is None:
                return None
            return self.proyecto.instantanea()

    def inicial(self):
        """Archivo pasado por linea de comandos; se entrega una sola vez."""
        ruta, self.archivo_inicial = self.archivo_inicial, None
        return {'ruta': ruta}

    def elegir_archivo(self):
        try:
            if self.ventana is not None:
                ruta = _elegir(self.ventana, 'uno', 'Abrir', TIPOS)
            else:
                ruta = _base._dialogo_tkinter()      # por el módulo: las pruebas lo reemplazan ahí
            if not ruta:
                return {'cancelado': True}
            return {'ruta': ruta}
        except Exception as e:
            _registrar('dialogo fallo: ' + repr(e))
            return {'error': 'No pude abrir el selector de archivos. Probá arrastrar el archivo a la ventana.'}

    def elegir_audio(self):
        """«Editar un audio»: el mismo cuadro que «Editar un video», que arranca mostrando los archivos de audio."""
        try:
            ruta = _elegir(self.ventana, 'uno', 'Abrir un audio', TIPOS_AUDIO)
            return {'ruta': ruta} if ruta else {'cancelado': True}
        except Exception as e:
            _registrar('elegir audio fallo: ' + repr(e))
            return {'error': 'No pude abrir el selector de archivos. Probá arrastrar el archivo a la ventana.'}

    def elegir_proyecto(self):
        """Dialogo del sistema para elegir un proyecto guardado (.moviola)."""
        try:
            ruta = _elegir(self.ventana, 'uno', 'Abrir un proyecto',
                           ('Proyectos de Moviola (*' + EXT_PROYECTO + ')', 'Todos los archivos (*.*)'))
            return {'ruta': ruta} if ruta else {'cancelado': True}
        except Exception as e:
            _registrar('elegir proyecto fallo: ' + repr(e))
            return {'error': 'No pude abrir el selector de archivos.'}

    def es_foto_suelta(self, ruta):
        """¿Abrir `ruta` la manda al modo Fotos? Entonces el proyecto de video queda como está y no hay nada que preguntar."""
        ruta = str(ruta)
        return {'foto': not ruta.lower().endswith(EXT_PROYECTO) and (fotos_mod.es_foto_fija(ruta) or fotos_mod.es_solo_de_fotos(ruta))
                and self.hay_modo_fotos()['hay']}

    def abrir(self, ruta):
        """Abre un video o un audio como proyecto nuevo (o, si es un archivo .moviola, abre ese proyecto; o, si es una foto, un
        proyecto con esa foto, del tamaño de la foto). Con el modo Fotos, una foto sola no arma un proyecto: devuelve {'foto': {'ruta'}} y la página la abre en Fotos)."""
        if str(ruta).lower().endswith(EXT_PROYECTO):
            return self.abrir_proyecto(ruta)
        if fotos_mod.es_solo_de_fotos(ruta) and self.hay_modo_fotos()['hay']:          # HEIC o RAW: solo existen en el modo Fotos
            if not os.path.isfile(ruta):
                return {'error': 'No encontré el archivo: ' + str(ruta)}
            return {'foto': {'ruta': os.path.abspath(ruta)}}
        if fotos_mod.es_foto_fija(ruta):
            if self.hay_modo_fotos()['hay']:          # una foto sola se edita en el modo Fotos: la página lo abre (para hacer un video: «Video con fotos»)
                if not os.path.isfile(ruta):
                    return {'error': 'No encontré el archivo: ' + str(ruta)}
                return {'foto': {'ruta': os.path.abspath(ruta)}}
            return self._abrir_fotos([os.path.abspath(ruta)], {'formato': 'foto'}, recordar=os.path.abspath(ruta))
        return self._abrir(ruta)

    def _abrir(self, *args, **kwargs):
        """Abrir es una sola operacion: dos aperturas a la vez (dos pedidos cruzados) se hacen una despues de la otra, y el visor
        nunca queda con el video de un archivo y el proyecto de otro."""
        with self._lock_abrir:
            return self._abrir_uno(*args, **kwargs)

    def _abrir_uno(self, ruta, _datos_proyecto=None, _ruta_proyecto=None, _recuperando=False, _foto=None, _recordar=None):
        """Con `_datos_proyecto` (uso interno de abrir_proyecto) abre ESE archivo como el principal y arma el proyecto guardado en vez de uno nuevo."""
        try:
            ruta = os.path.abspath(ruta)
            if not os.path.isfile(ruta):
                return {'error': 'No encontré el archivo: ' + ruta}

            with self.lock:
                # Se abre el nuevo ANTES de soltar el anterior: si falla, la
                # pantalla sigue mostrando el video viejo y el motor tambien lo
                # tiene. Antes se cerraba primero y quedaban desincronizados.
                acel = self._acel_efectiva()
                tipo = acel['decodificar']['tipo'] if (acel and acel['decodificar']['usa'] == 'gpu') else None
                try:
                    nuevo = Video(ruta, aceleracion=tipo)
                    info = dict(nuevo.info())
                    tabla = nuevo.tabla_tiempos()
                    if info.get('vfr'):
                        # Con framerate variable el cuadro n no esta en n/fps:
                        # el frontend necesita el segundo real de cada cuadro.
                        info['tiempos'] = tabla
                except SinVideo:
                    nuevo = None
                    tabla = None
                    info = self._datos_solo_audio(ruta)

            # El proyecto guardado se arma ENTERO antes de cambiar el video del visor: si falla (otro de sus videos no se puede leer), el
            # visor y el proyecto abierto siguen siendo los de antes, no una mezcla.
            try:
                self._agregar_espectro(ruta, info)
                preparado = self._preparar_proyecto(_datos_proyecto, ruta, info, tabla) if _datos_proyecto is not None else None
            except BaseException:
                if nuevo is not None:
                    nuevo.cerrar()
                raise
            with self.lock:
                self._soltar_video()
                self.video = nuevo
                self.ruta = ruta
            if preparado is not None:
                self._instalar_proyecto(*preparado)
            else:
                self._armar_proyecto(ruta, info, tabla, foto=_foto)
            with self._lock_proyecto:
                self.ruta_proyecto = _ruta_proyecto
                self._cambios = self._cambios_guardados = 0
            if not _recuperando:
                self._borrar_recuperacion(cancelar=True)      # la copia de lo que ESTA ventana tenia abierto (ya se aceptó descartarlo)
            if not _recuperando and _recordar != '':          # '' (varias fotos): no hay un archivo que reabra lo mismo
                self._recordar(_ruta_proyecto or _recordar or ruta, 'proyecto' if _ruta_proyecto else 'video')
            with self._lock_proyecto:
                info['proyecto'] = self._proyecto_dict()      # la interfaz lo necesita desde el primer cuadro

            info['tira'] = ''
            info['tira_cantidad'] = 0
            info['tira_ancho_mini'] = 0
            info['tira_alto_mini'] = 0
            if not info.get('solo_audio'):
                try:
                    destino = os.path.join(self.temp, 'tira.jpg')
                    t = tira(ruta, destino, info['duracion'], 120, 90)
                    info['tira'] = self._tira_data_uri(t['archivo'])
                    info['tira_cantidad'] = t['cantidad']
                    info['tira_ancho_mini'] = t['ancho_mini']
                    info['tira_alto_mini'] = t['alto_mini']
                except Exception as e:
                    # Sin miniaturas la app sigue siendo usable: el carril queda vacio.
                    _registrar('tira fallo: ' + repr(e))

            info['ruta'] = ruta
            info['fid'] = self.fid_principal
            info['nombre'] = os.path.basename(_foto['ruta'] if _foto else ruta)
            info['es_foto'] = bool(_foto)
            # El WebView rechaza file://, asi que el medio va por el servidor local. Si el
            # navegador no puede reproducir este formato se prepara un proxy en segundo plano.
            self._preparar_reproduccion(ruta, info)
            with self._lock_proyecto:
                self._ultima_apertura = {k: v for k, v in info.items() if k != 'proyecto'}
            return info
        except ErrorEdicion as e:
            return {'error': str(e)}
        except Exception as e:
            _registrar('abrir ' + ruta + os.linesep + traceback.format_exc())
            return {'error': 'No pude abrir el archivo. ' + _explicar(e)}

    # --- proyectos guardados (.moviola) ---

    def _preparar_proyecto(self, datos, ruta_principal, info, tabla):
        """Arma (sin instalarlo) el proyecto GUARDADO. `ruta_principal` es el archivo que va a quedar en el visor (info y tabla son suyos).
        Devuelve lo que necesita `_instalar_proyecto`; si algo falla, no cambio nada."""
        def tiempos_de(f):
            if os.path.abspath(f['ruta']) == ruta_principal:
                return tabla
            with Video(f['ruta']) as v:                       # otro video del proyecto: se lee su tabla de cuadros
                return v.tabla_tiempos()

        p = Proyecto.cargar_dict(datos, tiempos_de)
        picos_f = {}
        for fid, f in p.fuentes.items():
            if os.path.abspath(f['ruta']) == ruta_principal:
                picos_f[fid] = info.get('picos', [])
            elif f['tipo'] == 'audio':
                f['url'] = self.servidor.publicar_extra(f['ruta'])
                try:
                    picos_f[fid] = picos(f['ruta'], 2000).get('picos', [])
                except Exception as e:
                    _registrar('picos del audio extra fallaron: ' + repr(e))
                    picos_f[fid] = []
        problemas = p.validar()
        if problemas:
            _registrar('proyecto guardado invalido: ' + '; '.join(problemas[:5]))
            raise ErrorEdicion('El proyecto guardado está dañado y no se puede abrir.')
        return p, picos_f, ruta_principal

    def _instalar_proyecto(self, p, picos_f, ruta_principal):
        with self._lock_proyecto:
            self.proyecto = p
            self.picos_fuentes = picos_f
            self.fid_principal = next((k for k, f in p.fuentes.items() if os.path.abspath(f['ruta']) == ruta_principal), None)
            self.medios = {}
            self._soltar_proxies()

    def _recordar(self, ruta, tipo):
        """Los ultimos archivos abiertos (para la pantalla de inicio): se guardan junto con los demas ajustes."""
        if gpu_mod is None:
            return
        try:
            def poner(ajustes):
                lista = [x for x in ajustes.get('recientes', []) if isinstance(x, dict) and x.get('ruta') != ruta]
                lista.insert(0, {'ruta': ruta, 'tipo': tipo, 'fecha': time.strftime('%Y-%m-%d %H:%M')})
                ajustes['recientes'] = lista[:12]
            self._cambiar_ajustes(poner)
        except (OSError, ValueError, TypeError) as e:
            _registrar('no pude guardar los recientes: ' + repr(e))

    def reciente_miniatura(self, ruta=None):
        """La miniatura de un reciente: {"imagen": "data:image/jpeg;base64,…"} o {"sin": True}; con "falta": True si el archivo (o el
        medio de un proyecto) ya no está. Solo de archivos que están en la lista «Abiertos hace poco» (no sirve para mirar cualquier
        archivo del disco). Un video: un cuadro; un audio: su tapa o el dibujo de su onda; un proyecto: el cuadro donde empieza su
        primer clip."""
        if gpu_mod is None or not isinstance(ruta, str):
            return {'sin': True}
        ajustes = gpu_mod.leer_ajustes(self.ajustes_ruta)
        if not any(isinstance(x, dict) and x.get('ruta') == ruta for x in ajustes.get('recientes', [])):
            return {'sin': True}                      # no está en la lista: no se mira
        if es_ruta_de_red(ruta):
            return {'sin': True}
        if not os.path.isfile(ruta):
            return {'sin': True, 'falta': True}
        from motor import miniaturas
        if miniaturas.solo_en_la_nube(ruta):
            return {'sin': True, 'nube': True}        # solo en la nube: leerlo (aunque sea un proyecto chico) lo baja; se abre cuando se elige
        if ruta.lower().endswith(EXT_PROYECTO):
            medio = self._medio_de_proyecto(ruta)
            if medio is None:
                return {'sin': True}
            if not medio:
                return {'sin': True, 'falta': True}
            ruta_medio, clase, desde = medio
        else:
            ruta_medio, clase, desde = ruta, ('audio' if ruta.lower().endswith(tuple('.' + e for e in _base._EXT_AUDIO.split(';'))) else 'video'), None
        import base64
        datos = miniaturas.miniatura(ruta_medio, clase, self.cache, desde=desde)
        if not datos:
            return {'sin': True}
        return {'imagen': 'data:image/jpeg;base64,' + base64.b64encode(datos).decode('ascii')}

    def _medio_de_proyecto(self, ruta):
        """Qué mostrar de un proyecto guardado: (ruta del archivo, clase, segundo) del medio de su primer clip, con las mismas
        reglas que al abrirlo (forma revisada, nada de rutas de red, el medio se busca donde estaba o junto al proyecto). None si el
        archivo no se puede leer como proyecto; () si el medio no está."""
        try:
            if os.path.getsize(ruta) > 64 * 1024 * 1024:
                return None
            with open(ruta, encoding='utf-8') as f:
                datos = json.load(f, parse_constant=_no_constante)
        except (OSError, ValueError, RecursionError):
            return None
        if revisar_datos(datos):
            return None
        fuentes = datos['fuentes']
        primera = None
        for pista in datos['pistas']:
            for c in (pista.get('clips') or []) if isinstance(pista, dict) else []:
                if isinstance(c, dict) and c.get('fuente') in fuentes and isinstance(fuentes[c['fuente']], dict):
                    primera = c
                    break
            if primera:
                break
        fid = primera['fuente'] if primera else next((k for k, f in fuentes.items() if f.get('tipo') == 'video'), next(iter(fuentes)))
        f = fuentes[fid]
        desde = primera.get('desde') if primera and primera['fuente'] == fid else None
        if isinstance(desde, bool) or not isinstance(desde, (int, float)):
            desde = None
        hallado = buscar_archivo(f, ruta)
        if hallado:
            return hallado, ('audio' if f.get('tipo') == 'audio' else 'video'), desde
        foto = f.get('foto')
        if isinstance(foto, dict) and isinstance(foto.get('ruta'), str):
            hallada = buscar_archivo({'ruta': foto['ruta']}, ruta)
            if hallada:
                return hallada, 'imagen', None
        return ()

    def recientes(self):
        """Los ultimos proyectos y videos abiertos que todavia existen, el mas nuevo primero."""
        if gpu_mod is None:
            return {'recientes': []}
        ajustes = gpu_mod.leer_ajustes(self.ajustes_ruta)
        out = []
        for x in ajustes.get('recientes', []):
            if isinstance(x, dict) and isinstance(x.get('ruta'), str) and not es_ruta_de_red(x['ruta']) and os.path.isfile(x['ruta']):
                out.append({'ruta': x['ruta'], 'nombre': os.path.basename(x['ruta']), 'carpeta': os.path.dirname(x['ruta']),
                            'tipo': ('proyecto' if x['ruta'].lower().endswith(EXT_PROYECTO) else
                                         'audio' if x['ruta'].lower().endswith(tuple('.' + e for e in _base._EXT_AUDIO.split(';'))) else 'video'), 'fecha': x.get('fecha', '')})
        recup = None
        self._recup_ofrecida = None
        for ruta_r in self._recuperaciones_ajenas():
            try:
                with open(ruta_r, encoding='utf-8') as f:
                    d = json.load(f)
                rutas = [x.get('ruta') for x in d['fuentes'].values()]
                if not rutas or not all(isinstance(x, str) for x in rutas):
                    continue
                # se ofrece aunque falte algun archivo (un disco externo desconectado): al recuperarla se dice cual falta
                origen = d.get('recuperacion_de') if isinstance(d.get('recuperacion_de'), str) else ''
                recup = {'nombre': os.path.basename(origen or rutas[0]),
                         'fecha': time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(ruta_r)))}
                self._recup_ofrecida = ruta_r
                break
            except (OSError, ValueError, KeyError, AttributeError, TypeError):
                continue
        return {'recientes': out[:8], 'recuperacion': recup}

    def abrir_recuperacion(self):
        """Abre la copia del trabajo que quedo sin guardar. Queda sin guardar; si venia de un proyecto que sigue en su lugar,
        «Guardar» vuelve a ese archivo."""
        ruta = getattr(self, '_recup_ofrecida', None)
        if not ruta or not os.path.isfile(ruta):
            ajenas = self._recuperaciones_ajenas()
            ruta = ajenas[0] if ajenas else None
        if not ruta:
            return {'error': 'No hay ningún trabajo para recuperar.'}
        try:
            with open(ruta, encoding='utf-8') as f:
                origen = json.load(f, parse_constant=_no_constante).get('recuperacion_de')
        except (OSError, ValueError, AttributeError, RecursionError):
            origen = None
        r = self.abrir_proyecto(ruta, True)
        if not r.get('error'):
            with self._lock_proyecto:
                self.ruta_proyecto = origen if (isinstance(origen, str) and origen and not es_ruta_de_red(origen)
                                                and os.path.isfile(origen)) else None
                self._cambios_guardados = self._cambios - 1          # distinto de _cambios: figura sin guardar
                r['proyecto'] = self._proyecto_dict()
            # ahora el trabajo es de ESTA ventana: se escribe su copia y recien despues se borra la vieja
            self._escribir_recuperacion()
            if os.path.isfile(self._ruta_recuperacion()):
                try:
                    os.remove(ruta)
                except OSError:
                    pass
            self._recup_ofrecida = None
        return r

    def descartar_recuperacion(self):
        """Descarta la copia de un cierre anterior que se ofrecio en la pantalla de inicio."""
        ruta = getattr(self, '_recup_ofrecida', None)
        if ruta:
            try:
                os.remove(ruta)
            except OSError:
                pass
        self._recup_ofrecida = None
        return {'ok': True}

    def olvidar_reciente(self, ruta):
        if gpu_mod is None:
            return {'ok': True}
        def sacar(ajustes):
            ajustes['recientes'] = [x for x in ajustes.get('recientes', []) if not (isinstance(x, dict) and x.get('ruta') == ruta)]
        try:
            self._cambiar_ajustes(sacar)
        except OSError as e:
            _registrar('no pude guardar los recientes: ' + repr(e))
        return {'ok': True}

    def abrir_proyecto(self, ruta, _recuperando=False):
        """Abre un proyecto guardado: el primer video (o audio) es el principal y el resto de los archivos se buscan donde estaban o
        junto al proyecto. Si falta alguno, no se abre nada y se dice cuales faltan."""
        try:
            ruta = os.path.abspath(ruta)
            if not os.path.isfile(ruta):
                return {'error': 'No encontré el proyecto: ' + ruta}
            try:
                with open(ruta, encoding='utf-8') as f:
                    datos = json.load(f, parse_constant=_no_constante)
            except (OSError, ValueError, RecursionError):
                return {'error': 'No pude leer el proyecto: el archivo está dañado.'}
            # antes de mirar el disco: la forma general y que ninguna ruta sea de red (preguntar si existe ya conecta con el servidor)
            problema = revisar_datos(datos)
            if problema:
                return {'error': problema}
            faltan = []
            for f in datos['fuentes'].values():
                if not os.path.isfile(f['ruta']) and isinstance(f.get('foto'), dict):
                    # el video de una foto vive en el caché: si se borró (o el proyecto viene de otra PC), se arma de nuevo desde la foto
                    foto = f['foto'].get('ruta') if isinstance(f['foto'].get('ruta'), str) else ''
                    if foto and not os.path.isfile(foto):
                        foto = os.path.join(os.path.dirname(ruta), os.path.basename(foto))
                    if os.path.isfile(foto):
                        try:
                            f['ruta'] = fotos_mod.video_de_foto(foto, self._carpeta_fotos(), f.get('ancho') or 1920, f.get('alto') or 1080,
                                                                f.get('fps') or FPS_FOTOS, f['foto'].get('fondo') or 'difuminar')
                            f['foto']['ruta'] = foto
                        except (fotos_mod.ErrorFoto, OSError, TypeError, ValueError):
                            pass
                    if not os.path.isfile(f['ruta']):
                        faltan.append(os.path.basename(foto or f['ruta']))
                        continue
                if not os.path.isfile(f['ruta']):
                    hallado = buscar_archivo(f, ruta)          # por si se movio la carpeta entera (o a otra PC)
                    if hallado:
                        f['ruta'] = hallado
                    else:
                        faltan.append(os.path.basename(f['ruta']))
            if faltan:
                return {'error': 'Faltan estos archivos del proyecto: ' + ', '.join(faltan[:6]) + (' y %d más' % (len(faltan) - 6) if len(faltan) > 6 else '') +
                                 '. Ponelos donde estaban (o junto al proyecto) y volvé a abrirlo.'}
            # Se comprueba el proyecto ENTERO antes de tocar nada: si se descubriera que esta dañado cuando el video ya se cambio, el visor
            # quedaria mostrando un video que no es el del proyecto que sigue abierto.
            try:
                prueba = Proyecto.cargar_dict(copy.deepcopy(datos), None)
                if prueba.validar():
                    return {'error': 'El proyecto guardado está dañado y no se puede abrir.'}
            except Exception as e:
                _registrar('proyecto invalido: ' + repr(e))
                return {'error': 'El proyecto guardado está dañado y no se puede abrir.'}
            cambiado = self._fuente_cambiada(datos)
            if cambiado:
                return {'error': '«%s» no es el mismo archivo que cuando se guardó el proyecto (ahora dura mucho menos). Poné el original '
                                 'en su lugar y volvé a abrirlo.' % cambiado}
            fuentes = list(datos['fuentes'].values())
            principal = next((f for f in fuentes if f.get('tipo') == 'video'), fuentes[0])
            for f in fuentes:
                f['ruta'] = os.path.abspath(f['ruta'])
            return self._abrir(os.path.abspath(principal['ruta']), datos, None if _recuperando else ruta, _recuperando)
        except ErrorEdicion as e:
            return {'error': str(e)}
        except Exception as e:
            _registrar('abrir proyecto ' + str(ruta) + os.linesep + traceback.format_exc())
            return {'error': 'No pude abrir el proyecto. ' + _explicar(e)}

    def _fuente_cambiada(self, datos):
        """El nombre de un archivo del proyecto que hoy dura MUCHO menos de lo que usan sus clips (lo reemplazaron por otro con el mismo
        nombre), o None. Los datos de cada archivo salen del proyecto guardado, no se vuelven a medir: esto ataja el caso grosero. El margen
        es amplio a proposito: la duracion que informa el contenedor de algunos formatos (MPEG-PS) es aproximada."""
        if proxy_mod is None:
            return None
        usado = {}
        for pista in datos.get('pistas') or []:
            for c in (pista.get('clips') or []) if isinstance(pista, dict) else []:
                if isinstance(c, dict) and isinstance(c.get('hasta'), (int, float)) and not isinstance(c.get('hasta'), bool):
                    usado[c.get('fuente')] = max(usado.get(c.get('fuente'), 0.0), float(c['hasta']))
        for fid, f in datos['fuentes'].items():
            if usado.get(fid, 0.0) <= 0:
                continue
            try:
                real, _tipos = proxy_mod._duracion_de(f['ruta'])
            except Exception:
                continue
            if real and real > 0 and usado[fid] > real * 1.25 + 2.0:
                return os.path.basename(f['ruta'])
        return None

    def _guardar_en(self, ruta):
        ruta = os.path.abspath(ruta)
        if not ruta.lower().endswith(EXT_PROYECTO):
            ruta += EXT_PROYECTO
        carpeta = os.path.dirname(ruta)
        if not os.path.isdir(carpeta):
            return {'error': 'La carpeta no existe: ' + carpeta}
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para guardar.'}
            try:
                self.proyecto.guardar(ruta, copia_previa=True)
            except OSError as e:
                return {'error': 'No pude guardar el proyecto. ' + _explicar(e)}
            self.ruta_proyecto = ruta
            self._cambios_guardados = self._cambios
            d = self._proyecto_dict()
        self._borrar_recuperacion()
        self._recordar(ruta, 'proyecto')
        return {'ruta': ruta, 'nombre': os.path.basename(ruta), 'proyecto': d}

    def guardar_proyecto(self):
        """Guarda en el archivo del proyecto; si todavia no tiene, pregunta donde."""
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para guardar.'}
            ruta = self.ruta_proyecto
        if not ruta:
            return self.guardar_proyecto_como()
        return self._guardar_en(ruta)

    def guardar_proyecto_como(self):
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para guardar.'}
            base = os.path.splitext(os.path.basename(self.ruta_proyecto or self.ruta or 'proyecto'))[0]
            carpeta = os.path.dirname(self.ruta_proyecto or self.ruta or '') or os.path.expanduser('~')
        try:
            ruta = _elegir(self.ventana, 'guardar', 'Guardar el proyecto', ('Proyectos de Moviola (*' + EXT_PROYECTO + ')',),
                           carpeta=carpeta, nombre=base + EXT_PROYECTO, extension=EXT_PROYECTO)
        except Exception as e:
            _registrar('guardar como fallo: ' + repr(e))
            return {'error': 'No pude abrir el cuadro para guardar.'}
        if not ruta:
            return {'cancelado': True}
        return self._guardar_en(ruta)
