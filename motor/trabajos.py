# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Trabajos largos en segundo plano (exportar, presets, transcribir, traducir, seguir un objeto, fotos, bajar un video).

Antes cada uno repetía a mano lo mismo: un diccionario de estado, un candado, un evento para cancelar, un hilo y tres funciones.
Varios errores de la auditoría eran ese esquema mal copiado en uno solo (no marcaba «ocupado» a tiempo, no se cancelaba al cerrar).
Ahora el esquema está escrito una vez, acá.

Uso:
    t = Trabajo('bajando', 'una descarga', ocupado='Ya hay una descarga en curso.', fallo='No pude bajar el video. ',
                conocidos=(ErrorDescarga,), cancelado=(Cancelado,))
    t.iniciar(funcion, arg1, arg2)      # -> None si arrancó, o {'error': ...}
    funcion(trabajo, evento, arg1, arg2) corre en otro hilo: mira evento.is_set() (o se lo pasa al motor), informa con
    trabajo.avance(fraccion) o trabajo.actualizar(clave=valor) y devuelve lo que se agrega al estado «listo» (o un estado
    completo, con su propia clave 'estado').
    t.estado()                          # copia del estado, sin las claves internas (las que empiezan con «_»)
    t.cancelar()
"""
import copy
import itertools
import threading
import traceback

_ORDEN = itertools.count()          # dos trabajos que se excluyen toman sus candados siempre en el orden en que se crearon


class Trabajo:
    def __init__(self, activo, descripcion, ocupado, fallo, conocidos=(), cancelado=(), inicial='ninguna',
                 registrar=None, explicar=None, registrar_conocidos=False, al_fallar=None):
        self.activo = activo                    # la palabra del estado mientras corre: 'exportando', 'bajando'...
        self.descripcion = descripcion          # «una exportación»: para «Hay una exportación en curso»
        self.ocupado_msg = ocupado
        self.fallo = fallo                      # el comienzo del mensaje ante un error inesperado
        self.conocidos = tuple(conocidos)       # errores con un mensaje ya pensado para la persona: se muestra tal cual
        self.cancelado = tuple(cancelado)
        self.inicial = inicial
        self.registrar = registrar or (lambda texto: None)
        self.explicar = explicar or (lambda e: str(e))
        self.registrar_conocidos = registrar_conocidos
        self.al_fallar = dict(al_fallar or {})  # claves que se agregan al estado de error (el preset agrega 'resultados': [])
        self.lock = threading.Lock()
        self.evento = None
        self.hilo = None
        self.excluye = []                       # [(otro Trabajo, mensaje si el otro está corriendo)]
        self._orden = next(_ORDEN)
        self._estado = {'estado': inicial, 'progreso': 0.0}

    # --- lo que usa la API ---

    def iniciar(self, funcion, *args, extra=None):
        """Arranca funcion(self, evento, *args) en otro hilo. Devuelve None si arrancó o {'error': ...} si no puede."""
        evento = threading.Event()
        candados = sorted([self] + [otro for otro, _ in self.excluye], key=lambda t: t._orden)
        for t in candados:
            t.lock.acquire()
        try:
            for otro, mensaje in self.excluye:
                if otro._corriendo():
                    return {'error': mensaje}
            if self._corriendo():
                return {'error': self.ocupado_msg}
            self.evento = evento
            self._estado = dict({'estado': self.activo, 'progreso': 0.0}, **(extra or {}))
            # El hilo se crea adentro del candado: así nadie ve «corriendo» sin un hilo que lo vaya a terminar.
            self.hilo = threading.Thread(target=self._correr, daemon=True, args=(funcion, evento, args))
            self.hilo.start()
        finally:
            for t in reversed(candados):
                t.lock.release()
        return None

    def estado(self):
        with self.lock:
            return {k: copy.deepcopy(v) for k, v in self._estado.items() if not k.startswith('_')}

    def datos(self):
        """El estado completo, con las claves internas (para quien lo consume adentro de la app)."""
        with self.lock:
            return dict(self._estado)

    def tomar(self):
        """Si terminó bien, devuelve el estado completo y vuelve al inicial (el resultado se usa una sola vez); si no, None."""
        with self.lock:
            if self._estado.get('estado') != 'listo':
                return None
            d, self._estado = self._estado, {'estado': self.inicial, 'progreso': 0.0}
            return d

    def cancelar(self):
        """Pide cancelar. La función lo ve en su evento; el estado pasa a «cancelado» cuando ella termina."""
        with self.lock:
            evento = self.evento if self._corriendo() else None
        if evento is not None:
            evento.set()
        return {'ok': True}

    def corriendo(self):
        with self.lock:
            return self._corriendo()

    def excluir_con(self, otro, mensaje_aca, mensaje_alla):
        """Los dos trabajos no pueden ir a la vez: mensaje_aca es el error al iniciar este con el otro corriendo."""
        self.excluye.append((otro, mensaje_aca))
        otro.excluye.append((self, mensaje_alla))

    # --- lo que usa la función que corre ---

    def avance(self, fraccion):
        self.actualizar(progreso=round(float(fraccion), 3))

    def actualizar(self, **cambios):
        with self.lock:
            if self._corriendo():
                self._estado.update(cambios)

    # --- por dentro ---

    def _corriendo(self):
        return self._estado.get('estado') == self.activo

    def _correr(self, funcion, evento, args):
        try:
            r = funcion(self, evento, *args)
            if isinstance(r, dict) and 'estado' in r:
                final = dict(r)
                final.setdefault('progreso', 1.0 if final['estado'] == 'listo' else 0.0)
            else:
                final = dict({'estado': 'listo', 'progreso': 1.0}, **(r or {}))
        except self.cancelado:
            final = {'estado': 'cancelado', 'progreso': 0.0}
        except self.conocidos as e:
            if self.registrar_conocidos:
                self.registrar('%s fallo: %s' % (self.activo, e))
            final = dict({'estado': 'error', 'progreso': 0.0, 'error': str(e)}, **self.al_fallar)
        except Exception as e:
            self.registrar('%s fallo: %s' % (self.activo, traceback.format_exc()))
            final = dict({'estado': 'error', 'progreso': 0.0, 'error': self.fallo + self.explicar(e)}, **self.al_fallar)
        with self.lock:
            self._estado = final
            self.evento = None
