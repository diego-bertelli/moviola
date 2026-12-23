# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La API: transcribir, traducir, seguir objetos, caras y fondo. Se movió de app.py sin cambios (fase D del plan)."""
from api.base import *  # noqa: F401,F403


class IAAPI:
    def caras_cuadro(self, t=0.0, sensibilidad='alta', chicas=False, cid=None):
        """Busca caras en el cuadro del tiempo t de la linea de tiempo (con los efectos) y lo devuelve con cada cara marcada:
        {'png': data URL, 'cantidad': n}. Sirve para ver, antes de exportar, que «Difuminar caras» las encuentra. No cambia nada.
        `cid`: el clip que tiene el efecto; con un video encima de otro, se mira ese video solo y no la imagen compuesta."""
        if cid is not None and not isinstance(cid, str):
            return {'error': 'Pedido no válido.'}
        if caras_mod is None or medidores_mod is None:
            return {'error': 'No se pueden buscar caras en esta instalación.'}
        falta = caras_mod.falta()
        if falta:
            return {'error': falta}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto.'}
        umbral = caras_mod.UMBRALES.get(str(sensibilidad), caras_mod.UMBRALES['alta'])
        try:
            png = medidores_mod.medir(copia, t, 'cuadro', solo=cid)
            with self._lock_modelos:           # dos clics rapidos no cargan el modelo dos veces ni lo usan a la vez
                if self._detector_caras is None:
                    self._detector_caras = caras_mod.Detector()
                marcado, n = caras_mod.marcar(png, umbral, bool(chicas), self._detector_caras)
        except medidores_mod.ErrorMedidor as e:
            return {'error': str(e)}
        except caras_mod.ErrorCaras as e:
            return {'error': str(e)}
        except (OSError, ValueError) as e:
            _registrar('caras cuadro fallo: ' + repr(e))
            return {'error': 'No pude buscar caras en ese cuadro. ' + _explicar(e)}
        return {'png': 'data:image/png;base64,' + base64.b64encode(marcado).decode('ascii'), 'cantidad': n}

    def fondo_cuadro(self, t=0.0, params=None, cid=None):
        """El cuadro del tiempo t de la linea de tiempo con el fondo cambiado como dicen `params` (los de «Quitar el fondo»):
        {'png': data URL}. Sirve para ver, antes de exportar, como queda. No cambia nada.
        `cid`: el clip que tiene el efecto; con un video encima de otro, se mira ese video solo y no la imagen compuesta."""
        if cid is not None and not isinstance(cid, str):
            return {'error': 'Pedido no válido.'}
        if fondo_mod is None or medidores_mod is None:
            return {'error': 'No se puede quitar el fondo en esta instalación.'}
        falta = fondo_mod.falta()
        if falta:
            return {'error': falta}
        if not isinstance(params, dict):
            params = {}
        p = {'fondo': str(params.get('fondo') or 'difuminar'), 'imagen': str(params.get('imagen') or ''), 'cuanto': 60}
        try:
            p['cuanto'] = max(10.0, min(100.0, float(params.get('cuanto', 60))))
        except (TypeError, ValueError):
            pass
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto.'}
        try:
            from PIL import Image
            import numpy as np
            png = medidores_mod.medir(copia, t, 'cuadro', solo=cid)
            with Image.open(io.BytesIO(png)) as im:
                rgb = np.asarray(im.convert('RGB'))
            with self._lock_modelos:           # el Recortador guarda estado entre cuadros: de a un pedido por vez
                if self._recortador is None:
                    self._recortador = fondo_mod.Recortador()
                sal = fondo_mod.un_cuadro(rgb, p, self._recortador)
            buf = io.BytesIO()
            Image.fromarray(sal).save(buf, 'PNG')
        except medidores_mod.ErrorMedidor as e:
            return {'error': str(e)}
        except fondo_mod.ErrorFondo as e:
            return {'error': str(e)}
        except (OSError, ValueError) as e:
            _registrar('fondo cuadro fallo: ' + repr(e))
            return {'error': 'No pude quitar el fondo de ese cuadro. ' + _explicar(e)}
        return {'png': 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')}

    # --- subtitulos ---

    def subtitulos_catalogo(self):
        """Los ajustes de estilo, los idiomas y si esta PC puede transcribir (con el motivo si no)."""
        if subtitulos_mod is None:
            return {'error': 'Los subtítulos no están disponibles.'}
        return {'catalogo': subtitulos_mod.catalogo(), 'transcripcion': subtitulos_mod.estado_transcripcion(),
                'traduccion': self._estado_traduccion()}

    def _estado_traduccion(self):
        if traducir_mod is None:
            return {'disponible': False, 'motivo': 'La traducción no está disponible en esta instalación.', 'nombres': {}, 'destinos': {}}
        motivo = traducir_mod.falta()
        d = traducir_mod.idiomas() if not motivo else {'nombres': {}, 'destinos': {}}
        d.update({'disponible': not motivo, 'motivo': motivo or ''})
        return d

    def traducir_iniciar(self, de='es', a='en'):
        """Traduce las frases de los subtítulos en segundo plano, sobre una copia de las de este momento. Cuando termina, la
        interfaz pone el resultado con editar_subtitulos_traducidos (un solo paso del historial)."""
        if traducir_mod is None:
            return {'error': 'La traducción no está disponible en esta instalación.'}
        motivo = traducir_mod.falta()
        if motivo:
            return {'error': motivo}
        if not (isinstance(de, str) and isinstance(a, str)) or de == a:
            return {'error': 'Elegí dos idiomas distintos.'}
        if traducir_mod.camino(de, a) is None:
            return {'error': 'No hay un modelo para traducir de %s a %s.' % (traducir_mod.NOMBRES.get(de, de), traducir_mod.NOMBRES.get(a, a))}
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto.'}
            frases = copy.deepcopy(self.proyecto.subtitulos['frases'])
        if not frases:
            return {'error': 'No hay subtítulos para traducir: transcribí primero o agregá frases.'}
        return self.tr_traduccion.iniciar(self._traducir, frases, de, a) or {'ok': True}

    def _traducir(self, trabajo, evento, frases, de, a):
        with self._lock_modelos:
            if self._traductor is None:
                self._traductor = traducir_mod.Traductor()
        cambios = traducir_mod.traducir_frases(frases, de, a, self._traductor, evento, trabajo.avance)
        return {'cambios': cambios, 'de': de, 'a': a}

    def traducir_estado(self):
        return self.tr_traduccion.estado()

    def traducir_cancelar(self):
        return self.tr_traduccion.cancelar()

    # --- objetos seguidos (fase 19, motor/objetos.py) ---

    def _fuente_objeto(self, fid):
        """Lo que motor/objetos.py necesita para leer los cuadros de un video del proyecto, o un texto con el error."""
        with self._lock_proyecto:
            f = self.proyecto.fuentes.get(fid) if (self.proyecto is not None and isinstance(fid, str)) else None
            if f is None or f['tipo'] != 'video':
                return 'Ese video no está en el proyecto.'
            ruta, inicio = f['ruta'], f.get('inicio')
        if not os.path.isfile(ruta):
            return 'No encuentro el archivo: ' + ruta
        info = proxy_mod.sondear(ruta)
        v = info.get('video')
        if not v:
            return 'Ese archivo no tiene imagen.'
        w, h = exportar_mod._dims_visibles(v)
        giro = 0
        for dato in v.get('side_data_list') or []:
            if 'rotation' in dato:
                try:
                    giro = int(round(float(dato['rotation'])))
                except (TypeError, ValueError):
                    giro = 0
        cero = float(inicio) if inicio is not None else proxy_mod._numero(v.get('start_time'))
        return {'ruta': ruta, 'indice': v['index'], 'ancho': w, 'alto': h, 'cero': cero, 'giro': giro}

    def _puntos_objeto(self, puntos):
        if not isinstance(puntos, list) or not 1 <= len(puntos) <= 20:
            return None
        out = []
        for q in puntos:
            if not (isinstance(q, list) and len(q) == 3 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in q[:2])
                    and isinstance(q[2], bool) and all(math.isfinite(v) and 0 <= v <= 1 for v in q[:2])):
                return None
            out.append((float(q[0]), float(q[1]), q[2]))
        return out if any(q[2] for q in out) else None

    def _motor_objetos(self):
        if objetos_mod is None:
            return 'No se pueden seguir objetos en esta instalación.'
        return objetos_mod.falta()

    def objeto_probar(self, fid, s, puntos):
        """La máscara del objeto marcado con esos clics en el segundo s de la fuente fid, para verla antes de seguirlo:
        {'png': data URL (el objeto pintado, lo demás transparente), 'caja': [x0, y0, x1, y1] o None}. No cambia nada."""
        motivo = self._motor_objetos()
        if motivo:
            return {'error': motivo}
        pts = self._puntos_objeto(puntos)
        if pts is None:
            return {'error': 'Hacé clic sobre el objeto (y, si hace falta, con Mayús sobre lo que no es).'}
        if isinstance(s, bool) or not isinstance(s, (int, float)) or not math.isfinite(s) or s < 0:
            return {'error': 'Ese momento no es válido.'}
        fuente = self._fuente_objeto(fid)
        if isinstance(fuente, str):
            return {'error': fuente}
        if not self._lock_rastreador.acquire(blocking=False):
            return {'error': 'Esperá a que termine de seguir el objeto.'}
        try:
            if self._rastreador is None:
                self._rastreador = objetos_mod.Rastreador()
            png, caja = objetos_mod.probar(fuente, float(s), pts, self._rastreador)
        except objetos_mod.ErrorObjetos as e:
            return {'error': str(e)}
        except Exception as e:
            _registrar('objeto probar fallo: ' + traceback.format_exc())
            return {'error': 'No pude marcar el objeto. ' + _explicar(e)}
        finally:
            self._lock_rastreador.release()
        return {'png': 'data:image/png;base64,' + base64.b64encode(png).decode('ascii'),
                'caja': [round(float(v), 5) for v in caja] if caja else None}

    def objeto_seguir_iniciar(self, fid, s, puntos, desde, hasta, tasa=None, nombre=None):
        """Sigue en segundo plano el objeto marcado en el segundo s de la fuente fid, entre desde y hasta (segundos de la
        fuente). Cuando termina, la interfaz lo guarda con editar_objeto_poner (un solo paso de «Deshacer»)."""
        motivo = self._motor_objetos()
        if motivo:
            return {'error': motivo}
        pts = self._puntos_objeto(puntos)
        if pts is None:
            return {'error': 'Hacé clic sobre el objeto antes de seguirlo.'}
        tasa = objetos_mod.TASA_DEFECTO if tasa is None else tasa
        if tasa not in objetos_mod.TASAS:
            return {'error': 'Esa cantidad de cuadros por segundo no se puede elegir.'}
        nums = (s, desde, hasta)
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 for v in nums):
            return {'error': 'Ese tramo no es válido.'}
        if not desde - 1e-6 <= s <= hasta + 1e-6:
            return {'error': 'La marca tiene que estar dentro del clip.'}
        fuente = self._fuente_objeto(fid)
        if isinstance(fuente, str):
            return {'error': fuente}
        datos = {'fid': fid, 's': float(s), 'puntos': [list(q) for q in pts], 'tasa': tasa,
                 'nombre': nombre if isinstance(nombre, str) else None}
        return self.tr_seguimiento.iniciar(self._seguir_objeto, fuente, float(s), pts, float(desde), float(hasta), tasa, datos) or {'ok': True}

    def _seguir_objeto(self, trabajo, evento, fuente, s, pts, desde, hasta, tasa, datos):
        with self._lock_rastreador:
            if self._rastreador is None:
                self._rastreador = objetos_mod.Rastreador()
            pista = objetos_mod.seguir(fuente, s, pts, desde, hasta, tasa, self._rastreador, evento, trabajo.avance)
        return dict(datos, pista=pista, visto=sum(1 for q in pista if len(q) == 5), total=len(pista))

    def objeto_seguir_estado(self):
        return self.tr_seguimiento.estado()

    def objeto_seguir_cancelar(self):
        return self.tr_seguimiento.cancelar()

    def objeto_pegar_logo(self, cid, eid, oid):
        """El logo o la animación (efecto `eid` del clip `cid`) sigue al objeto `oid`: claves de lugar en un paso de «Deshacer»."""
        if not all(isinstance(x, str) for x in (cid, eid, oid)):
            return {'error': 'Pedido no válido.'}
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para editar.'}
            try:
                _, c = self.proyecto._clip_con_efectos(cid)
                e = self.proyecto._efecto(c, eid)
            except ErrorEdicion as ex:
                return {'error': str(ex)}
            fid, archivo, animada = c['fuente'], e['params'].get('archivo') or '', e['tipo'] == 'animacion'
        if efectos_mod.aviso_de_red(archivo):           # antes de abrirla: ver efectos.aviso_de_red
            return {'error': efectos_mod.aviso_de_red(archivo)}
        fuente = self._fuente_objeto(fid)
        if isinstance(fuente, str):
            return {'error': fuente}
        if animada:
            # una animación: la forma de su lienzo sale del archivo revisado (motor/animaciones.py), sin dibujar nada
            if animaciones_mod is None:
                return {'error': 'Esta instalación de Moviola no puede mostrar animaciones.'}
            if not archivo:
                return {'error': 'Elegí antes el archivo de la animación'}
            try:
                info = animaciones_mod.leer(archivo)
                aspecto_logo = info['ancho'] / float(info['alto'])
            except animaciones_mod.ErrorLottie as ex:
                return {'error': str(ex)}
        else:
            try:
                from motor.fotos import abrir_imagen
                with abrir_imagen(archivo) as im:
                    aspecto_logo = im.width / float(im.height)
            except (OSError, ValueError, ZeroDivisionError):
                return {'error': 'No pude abrir la imagen del logo: elegila de nuevo en el efecto.'}
        return self._editar('objeto_pegar_logo', cid, eid, oid, fuente['ancho'] / float(fuente['alto']), aspecto_logo)

    def objeto_pegar_capa(self, cid, oid):
        """El recuadro de un video puesto encima de otro (el clip `cid`, de una pista de video de arriba) sigue al objeto `oid`,
        que se marcó en el video de ABAJO: claves de lugar en un solo paso de «Deshacer»."""
        if not all(isinstance(x, str) for x in (cid, oid)):
            return {'error': 'Pedido no válido.'}
        with self._lock_proyecto:
            if self.proyecto is None:
                return {'error': 'No hay nada abierto para editar.'}
            try:
                _, c = self.proyecto.clip(cid)
            except ErrorEdicion as ex:
                return {'error': str(ex)}
            o = self.proyecto.objetos.get(oid)
            if o is None:
                return {'error': 'Ese objeto ya no está.'}
            arriba, abajo = c['fuente'], o['fuente']
        medidas = []
        for fid in (abajo, arriba):                     # la forma de cada imagen, como se ve (con el giro del celular)
            fuente = self._fuente_objeto(fid)
            if isinstance(fuente, str):
                return {'error': fuente}
            medidas.append(fuente['ancho'] / float(fuente['alto']))
        return self._editar('objeto_pegar_capa', cid, oid, medidas[0], medidas[1])

    # --- los modelos que se bajan desde la app (solo en el teléfono: ver motor/componentes.py): los de subtítulos y los de IA ---

    def modelos_estado(self):
        """Qué modelos se pueden bajar acá, cuáles están, cuál de subtítulos se usa y cómo va la descarga. 'ia': los modelos de
        las funciones de inteligencia artificial, solo si esta app trae ONNX Runtime (motor/onnx.py). En la computadora (donde
        los instala el instalador), {'disponible': False}."""
        if componentes_mod is None or subtitulos_mod is None or not es_android() or not componentes_mod.carpeta():
            return {'disponible': False, 'modelos': [], 'ia': []}
        en_uso = subtitulos_mod.buscar_modelo()
        from motor import onnx as onnx_mod
        return {'disponible': True, 'modelos': componentes_mod.estado(), 'en_uso': os.path.basename(en_uso) if en_uso else '',
                'ia': componentes_mod.estado_ia() if onnx_mod.disponible() else [], 'bajando': self.tr_modelo.estado()}

    def _clave_de_modelo(self, clave):
        """La clave, si es de un modelo que se puede bajar acá; si no, None."""
        if not isinstance(clave, str):
            return None
        if clave in componentes_mod.CATALOGO:
            return clave
        if clave in componentes_mod.IA and self.modelos_estado()['ia']:
            return clave
        return None

    def modelo_bajar(self, clave):
        """Baja en segundo plano un modelo de la lista (y de ningún otro lado: la dirección y la suma están en el programa)."""
        if not self.modelos_estado()['disponible']:
            return {'error': 'En la computadora, los modelos los instala el instalador de Moviola.'}
        if self._clave_de_modelo(clave) is None:
            return {'error': 'Ese modelo no está en la lista.'}
        return self.tr_modelo.iniciar(self._bajar_modelo, clave, extra={'clave': clave}) or {'ok': True}

    def _bajar_modelo(self, trabajo, evento, clave):
        componentes_mod.bajar(clave, evento, trabajo.avance)
        return {'clave': clave}

    def modelo_bajar_estado(self):
        return self.tr_modelo.estado()

    def modelo_bajar_cancelar(self):
        return self.tr_modelo.cancelar()

    def modelo_borrar(self, clave):
        """Saca un modelo bajado: se vuelve a usar el mejor de los que queden (el que trae la app, si no hay otro)."""
        if not self.modelos_estado()['disponible']:
            return {'error': 'En la computadora, los modelos los instala el instalador de Moviola.'}
        if self._clave_de_modelo(clave) is None:
            return {'error': 'Ese modelo no está en la lista.'}
        if self.tr_transcripcion.corriendo():
            return {'error': 'Hay una transcripción en curso: esperá a que termine.'}
        if clave in componentes_mod.IA and any(t.corriendo() for t in self._todos_los_trabajos() if t is not self.tr_modelo):
            return {'error': 'Hay un trabajo en curso que puede estar usándolo: esperá a que termine.'}
        if self.tr_modelo.corriendo():
            return {'error': 'Se está bajando un modelo: esperá a que termine o cancelalo.'}
        try:
            componentes_mod.borrar(clave)
        except componentes_mod.ErrorComponente as e:
            return {'error': str(e)}
        return {'ok': True}

    def transcribir_iniciar(self, idioma='es', max_letras=32):
        """Transcribe el audio de A1 en segundo plano, sobre una COPIA del proyecto de este momento. Cuando termina, la interfaz
        pone las frases con editar_subtitulos_poner (si el montaje cambio mientras tanto, se avisa)."""
        if subtitulos_mod is None:
            return {'error': 'Los subtítulos no están disponibles.'}
        est = subtitulos_mod.estado_transcripcion()
        if not est['disponible']:
            return {'error': est['motivo']}
        copia = self._copia_del_proyecto()
        if copia is None:
            return {'error': 'No hay nada abierto para transcribir.'}
        with self._lock_proyecto:
            huella = self.proyecto.huella_linea() if self.proyecto is not None else ''
        return self.tr_transcripcion.iniciar(self._transcribir, copia, idioma, max_letras, huella) or {'ok': True}

    def _transcribir(self, trabajo, evento, copia, idioma, max_letras, huella):
        r = subtitulos_mod.transcribir_completo(copia, idioma, max_letras, evento, trabajo.avance)
        return {'frases': r['frases'], 'palabras': r['palabras'], 'huella': huella}

    def transcribir_estado(self):
        d = self.tr_transcripcion.estado()
        with self._lock_proyecto:
            actual = self.proyecto.huella_linea() if self.proyecto is not None else ''
        if d.get('estado') == 'listo':
            d['montaje_cambio'] = d.get('huella') != actual
        return d

    def transcribir_cancelar(self):
        return self.tr_transcripcion.cancelar()
