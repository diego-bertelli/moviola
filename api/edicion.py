# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La API: las ediciones (_editar), el audio extra, los efectos, y medir y analizar lo que hay. Se movió de app.py sin cambios (fase D del plan)."""
from api.base import *  # noqa: F401,F403


class EdicionAPI:
    def _editar(self, nombre, *args):
        """Una operacion de edicion. Devuelve el proyecto con los clips y lo chico completos; los subtitulos y los objetos
        seguidos, solo si cambiaron (respuesta parcial, ver web/parcial.js). Tras un error, el proyecto entero: el modelo
        restaura una copia del estado, asi que la interfaz no tiene que guardar referencias a clips."""
        if any(isinstance(a, float) and not math.isfinite(a) for a in args):      # defensa: el servidor ya los rechaza
            return {'error': 'Ese valor no es válido.'}
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para editar.'}
            antes = self.proyecto.versiones()
            try:
                resultado = getattr(self.proyecto, nombre)(*args)
            except ErrorEdicion as e:
                return {'error': str(e), 'proyecto': self._proyecto_dict()}
            except (TypeError, ValueError, KeyError) as e:
                _registrar('edicion %s%r: %r' % (nombre, args, e))
                return {'error': 'No pude hacer ese cambio.', 'proyecto': self._proyecto_dict()}
            self._marcar_cambio()
            despues = self.proyecto.versiones()
            cambiaron = [k for k in PARTES_PARCIALES if antes.get(k) != despues.get(k)]
            return {'proyecto': self._proyecto_dict(cambiaron), 'resultado': resultado}

    def _tope_de_pistas(self):
        """Cuántas pistas de video puede tener un proyecto que se arma en este sistema: tres (la principal y dos encima); en el
        teléfono, dos. Es un tope para CREAR: un proyecto de tres hecho en la computadora se abre y se exporta igual en el teléfono."""
        return 2 if es_android() else PISTAS_DE_VIDEO_MAX

    def editar_poner_encima(self, fid, t):
        """Pone un video del panel de medios encima de lo que hay, en el segundo t. El tope de pistas lo pone la API."""
        return self._editar('poner_encima', fid, t, self._tope_de_pistas())

    def editar_mover_clip(self, cid, inicio, pista=None):
        """Mueve un clip suelto; un video de arriba puede además cambiar de pista ('V2' o 'V3'). El tope de pistas lo pone la API."""
        return self._editar('mover_clip', cid, inicio, pista, self._tope_de_pistas())

    def editar_pasar_arriba(self, grupo, inicio=None, pista=None):
        """Pasa un clip de la pista principal a una de arriba; su lugar queda en negro. El tope de pistas lo pone la API."""
        return self._editar('pasar_arriba', grupo, inicio, pista, self._tope_de_pistas())

    def tramo_normalizar(self, t0, t1, objetivo=-1.0):
        """Normaliza el tramo [t0, t1] de la linea de tiempo: mide su pico (a la frecuencia original, sin tocar nada) y lo sube o lo
        baja hasta que llegue a `objetivo` dB (0 es el maximo; -1 deja un margen). Es la accion «ganancia» del tramo con la cuenta hecha."""
        for v in (t0, t1, objetivo):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                return {'error': 'Ese valor no es válido.'}
        if not -30.0 <= objetivo <= 0.0:
            return {'error': 'El nivel va de -30 a 0 dB.'}
        a, b = sorted((float(t0), float(t1)))
        medir = []
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para editar.'}
            p = self.proyecto
            for pista in p.pistas:
                if pista['tipo'] != 'audio':
                    continue
                for c in pista['clips']:
                    x0, x1 = max(c['inicio'], a), min(p.fin(c), b)
                    f = p.fuentes.get(c['fuente'])
                    if x1 - x0 <= 1e-4 or not f or c['volumen'] <= 0:
                        continue
                    s0, s1 = sorted((p.a_fuente(c, x0), p.a_fuente(c, x1)))
                    medir.append((f['ruta'], s0, s1, c['volumen']))
        if not medir:
            return {'error': 'En ese tramo no hay audio.'}
        maximo = None
        try:
            for ruta, s0, s1, vol in medir:                       # sin el candado del proyecto: medir un tramo largo tarda
                pico = pico_de_tramo(ruta, s0, s1)
                if pico is not None and pico != float('-inf'):
                    pico += 20.0 * math.log10(vol)
                    maximo = pico if maximo is None else max(maximo, pico)
        except Exception as e:
            _registrar('normalizar el tramo fallo: %r' % (e,))
            return {'error': 'No pude medir ese tramo.'}
        if maximo is None or maximo < -80.0:
            return {'error': 'Ese tramo es casi silencio: no hay nada que subir.'}
        return self._editar('aplicar_a_tramo', a, b, 'ganancia', 10.0 ** ((objetivo - maximo) / 20.0))

    def agregar_audio(self, ruta, inicio=0.0):
        """Pone un audio (otro archivo, musica, locucion) en la linea de tiempo, en una pista extra."""
        # leer el archivo y su espectro (un audio de tres horas tarda) va SIN el candado del proyecto: mientras tanto se puede
        # seguir editando, la pagina pregunta el estado y la copia de recuperacion se escribe
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para editar.'}
        ruta = os.path.abspath(str(ruta))
        if es_ruta_de_red(ruta):
            return {'error': 'Moviola no abre archivos de una carpeta de red: copialo a esta PC.'}
        if not os.path.isfile(ruta):
            with self._lock_proyecto:
                return {'error': 'No encontré el archivo: ' + ruta, 'proyecto': self._proyecto_dict()}
        with self._lock_proyecto:
            ya = self.proyecto is not None and any(f['ruta'] == ruta for f in self.proyecto.fuentes.values())
        datos = lista_picos = None
        if not ya:
            try:
                datos = self._datos_solo_audio(ruta)
            except Exception as e:
                _registrar('agregar audio ' + ruta + ': ' + repr(e))
                with self._lock_proyecto:
                    return {'error': 'No pude usar ese archivo como audio. ' + _explicar(e),
                            'proyecto': self._proyecto_dict() if self.proyecto is not None else None}
            try:
                lista_picos = picos(ruta, 2000).get('picos', [])
            except Exception as e:
                _registrar('picos del audio extra fallaron: ' + repr(e))
                lista_picos = []
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para editar.'}
            try:
                fid = next((k for k, f in self.proyecto.fuentes.items() if f['ruta'] == ruta), None)
                if fid is None:
                    if datos is None:                     # justo lo sacaron mientras se leia: se lee de nuevo, ya sin apuro
                        datos = self._datos_solo_audio(ruta)
                        lista_picos = []
                    fid = self.proyecto.agregar_fuente(
                        ruta, 'audio', datos['duracion'], None, datos['pistas_audio'], codec=datos['codec'],
                        web_compatible=datos['web_compatible'], url=self.servidor.publicar_extra(ruta))
                    self.picos_fuentes[fid] = lista_picos
                cid = self.proyecto.agregar_audio(fid, float(inicio))
            except ErrorEdicion as e:
                return {'error': str(e), 'proyecto': self._proyecto_dict()}
            except Exception as e:
                _registrar('agregar audio ' + ruta + ': ' + repr(e))
                return {'error': 'No pude usar ese archivo como audio. ' + _explicar(e), 'proyecto': self._proyecto_dict()}
            self._marcar_cambio()
            return {'proyecto': self._proyecto_dict(), 'clip': cid, 'fuente': fid}

    def efectos_catalogo(self):
        """Los efectos que se pueden poner en un clip, con sus ajustes: la interfaz arma los controles con esto."""
        efectos = efectos_mod.catalogo()
        faltan = {'deep-filter': limpiar_voz_mod.falta(), 'realesrgan': ia_video_mod.falta('realesrgan') if ia_video_mod else 'Falta Real-ESRGAN.',
                  'caras': caras_mod.falta() if caras_mod else 'No se pueden buscar caras en esta instalación.',
                  'fondo': fondo_mod.falta() if fondo_mod else 'No se puede quitar el fondo en esta instalación.',
                  'demucs': separar_mod.falta() if separar_mod else 'No se puede separar la voz en esta instalación.',
                  'objetos': objetos_mod.falta() if objetos_mod else 'No se pueden seguir objetos en esta instalación.'}
        for d in (efectos if isinstance(efectos, list) else efectos.values()):
            if faltan.get(d.get('requiere')):
                d['aviso'] = faltan[d['requiere']]
            if es_android() and d.get('requiere') == 'fondo':
                d['aviso_telefono'] = 'En el teléfono tarda mucho: solo se puede en clips de hasta 10 segundos.'
            elif es_android() and d.get('requiere') == 'demucs':      # medido en un Poco X7: 1 minuto tardó unos 4 minutos y medio
                d['aviso_telefono'] = 'En el teléfono tarda unas 4 veces la duración del audio: un minuto se lleva unos 4 minutos.'
        rife = ia_video_mod.falta('rife') if ia_video_mod else 'Falta RIFE.'
        return {'efectos': efectos, 'transiciones': efectos_mod.catalogo_transiciones(), 'falta_rife': rife or '',
                # un video encima de otro: los ajustes de su lugar en la imagen y cuántas pistas de video se pueden armar acá
                'capa': efectos_mod.capa(), 'pistas_de_video': self._tope_de_pistas(),
                'falta_caras': faltan['caras'] or '', 'falta_fondo': faltan['fondo'] or '', 'falta_demucs': faltan['demucs'] or '',
                'falta_objetos': faltan['objetos'] or '', 'tasas_objetos': list(objetos_mod.TASAS) if objetos_mod else [],
                'tasa_objetos': objetos_mod.TASA_DEFECTO if objetos_mod else 3}

    def elegir_lut(self, extensiones=None):
        """Dialogo del sistema para elegir un archivo para un efecto: una LUT (.cube / .3dl, por defecto), una imagen o una animación."""
        permitidas = set(efectos_mod.EXTENSIONES_LUT) | set(efectos_mod.EXTENSIONES_IMAGEN) | set(efectos_mod.EXTENSIONES_ANIMACION)
        if not (isinstance(extensiones, list) and extensiones and all(isinstance(e, str) and e in permitidas for e in extensiones)):
            extensiones = list(efectos_mod.EXTENSIONES_LUT)
        es_imagen = extensiones[0] in efectos_mod.EXTENSIONES_IMAGEN
        nombre_tipo = 'Imágenes' if es_imagen else ('Animaciones' if extensiones[0] in efectos_mod.EXTENSIONES_ANIMACION else 'Archivos de color')
        exts = ';'.join('*' + e for e in extensiones)
        try:
            ruta = _elegir(self.ventana, 'uno', nombre_tipo, (nombre_tipo + ' (' + exts + ')', 'Todos los archivos (*.*)'))
            return {'ruta': ruta} if ruta else {'cancelado': True}
        except Exception as e:
            _registrar('elegir lut fallo: ' + repr(e))
            return {'error': 'No pude abrir el selector de archivos.'}

    def imagen_efecto(self, cid, eid):
        """URL de la imagen de un efecto «Logo o imagen encima», para mostrarla en el visor. Solo sirve la imagen que la
        persona eligio para ESE efecto del proyecto abierto. Ojo: esto no es una barrera de seguridad; con el token la API abre y
        escribe archivos donde se le pida (abrir, agregar_medio, exportar_iniciar). La barrera es el token (ver motor/servidor.py)."""
        if not (isinstance(cid, str) and isinstance(eid, str)):
            return {'error': 'Pedido no válido.'}
        with self._lock_proyecto:
            p = self.proyecto
            if p is None:
                return {'error': 'No hay un proyecto abierto.'}
            try:
                _, c = p.clip(cid)
            except Exception:
                return {'error': 'Ese clip ya no existe.'}
            e = next((x for x in c.get('efectos', []) if x.get('id') == eid), None)
            ruta = (e or {}).get('params', {}).get('archivo', '') if e and e.get('tipo') == 'superponer' else ''
        if efectos_mod.aviso_de_red(ruta):              # un proyecto ajeno puede traerla de red: no se pregunta ni si existe
            return {'error': efectos_mod.aviso_de_red(ruta)}
        if not ruta or not os.path.isfile(ruta):
            return {'error': 'No encuentro la imagen.' if ruta else 'Ese efecto no tiene imagen.'}
        try:
            return {'url': self.servidor.publicar_imagen(ruta)}
        except ValueError:
            return {'error': 'Ese archivo no es una imagen.'}

    def analizar_escenas(self, que=None, umbral_escena=10.0, negro_min=0.3, congelado_min=1.0):
        """Busca cambios de escena, tramos negros y tramos congelados en V1, en tiempos de la linea de tiempo actual. No cambia nada:
        para cortar o sacar la interfaz llama a editar_dividir_varios / editar_borrar_rangos."""
        if escenas_mod is None:
            return {'error': 'La detección de escenas no está disponible.'}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto para analizar.'}
        try:
            return escenas_mod.analizar(copia, que or list(escenas_mod.QUE), umbral_escena, negro_min, congelado_min)
        except escenas_mod.ErrorEscena as e:
            return {'error': str(e)}
        except (OSError, KeyError) as e:
            _registrar('analizar escenas fallo: ' + repr(e))
            return {'error': 'No pude analizar el video. ' + _explicar(e)}

    def capitulos_youtube(self, escenas=None, base='escenas', largo_min=60.0):
        """El texto de capitulos para la descripcion de YouTube, con los cambios de escena que encontro analizar_escenas o con las
        pausas de la transcripcion. No cambia nada."""
        if capitulos_mod is None:
            return {'error': 'Los capítulos no están disponibles.'}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto.'}
        if not isinstance(escenas, (list, tuple)) or any(isinstance(t, bool) or not isinstance(t, (int, float)) for t in escenas):
            escenas = []
        try:
            r = capitulos_mod.desde_proyecto(copia, escenas, base, largo_min)
        except capitulos_mod.ErrorCapitulos as e:
            return {'error': str(e)}
        r['hay_transcripcion'] = bool(copia.subtitulos.get('frases'))
        return r

    def medidor(self, que='onda', t=0.0):
        """Forma de onda, vectorscopio o histograma del cuadro en el tiempo t de la linea de tiempo, con los efectos aplicados.
        Devuelve {'png': data URL}. No cambia nada."""
        if medidores_mod is None:
            return {'error': 'Los medidores no están disponibles.'}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto.'}
        try:
            png = medidores_mod.medir(copia, t, que)
        except medidores_mod.ErrorMedidor as e:
            return {'error': str(e)}
        except OSError as e:
            _registrar('medidor fallo: ' + repr(e))
            return {'error': 'No pude medir ese cuadro. ' + _explicar(e)}
        return {'png': 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')}

    def analizar_silencios(self, umbral_db=-35.0, duracion_min=0.5, margen=0.1):
        """Busca los silencios del audio (A1) y los devuelve en tiempos de la linea de tiempo actual. No cambia nada:
        para cortarlos la interfaz llama a editar_borrar_rangos con lo que se vea bien."""
        if silencios_mod is None:
            return {'error': 'La detección de silencios no está disponible.'}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto para analizar.'}
        try:
            return silencios_mod.analizar(copia, umbral_db, duracion_min, margen)
        except silencios_mod.ErrorSilencio as e:
            return {'error': str(e)}
        except (OSError, KeyError) as e:
            _registrar('analizar silencios fallo: ' + repr(e))
            return {'error': 'No pude analizar el audio. ' + _explicar(e)}

    def sincronizar_audio(self, cid):
        """Busca, comparando el sonido, dónde cae un audio extra respecto del audio de la cámara (A1) y lo pone ahí.
        Se puede deshacer. Devuelve el proyecto, lo que se corrió y lo que se recortó del principio."""
        if sincro_mod is None:
            return {'error': 'La sincronización por el sonido no está disponible (falta numpy).'}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto.'}
        try:
            r = sincro_mod.sincronizar(copia, str(cid))
        except (sincro_mod.ErrorSincro, ErrorEdicion) as e:
            return {'error': str(e)}
        except Exception as e:
            _registrar('sincronizar audio fallo: ' + traceback.format_exc())
            return {'error': 'No pude comparar los audios. ' + _explicar(e)}
        res = self._editar('colocar_audio', str(cid), r['inicio'])
        if 'error' not in res:
            res['sincro'] = dict(r, recortado=res.get('resultado', 0.0))
        return res

    def ritmo_buscar(self, cid):
        """Busca el pulso de la música del clip (motor/ritmo.py) y deja las marcas en el proyecto, en un paso de «Deshacer».
        Devuelve el proyecto y {'bpm', 'marcas': cuántas quedaron en ese clip}."""
        if ritmo_mod is None:
            return {'error': 'Buscar el ritmo no está disponible (falta numpy).'}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto.'}
        try:
            r = ritmo_mod.analizar(copia, str(cid))
        except (ritmo_mod.ErrorRitmo, ErrorEdicion) as e:
            return {'error': str(e)}
        except Exception as e:
            _registrar('buscar el ritmo fallo: ' + traceback.format_exc())
            return {'error': 'No pude analizar ese audio. ' + _explicar(e)}
        res = self._editar('ritmo_poner', r['fuente'], r['marcas'], r['desde'], r['hasta'])
        if 'error' not in res:
            res['ritmo'] = {'bpm': r['bpm'], 'marcas': len(r['marcas'])}
        return res

    def medir_volumen(self):
        """Volumen de TODO el proyecto como queda al exportar (con efectos, volumen y fundidos): LUFS, pico y rango."""
        if exportar_mod is None:
            return {'error': 'El exportador no está disponible.'}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto para medir.'}
        try:
            m = exportar_mod._medir_volumen(copia, -14.0, None)
        except exportar_mod.ExportError as e:
            return {'error': str(e)}
        except Exception as e:
            _registrar('medir volumen fallo: ' + traceback.format_exc())
            return {'error': 'No pude medir el volumen. ' + _explicar(e)}
        if not m:
            return {'error': 'No hay sonido para medir (todo está en silencio o silenciado).'}
        return {'lufs': round(float(m['input_i']), 1), 'pico': round(float(m['input_tp']), 1),
                'rango': round(float(m['input_lra']), 1)}
