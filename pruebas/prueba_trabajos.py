# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los trabajos en segundo plano (motor/trabajos.py): lo mismo para los nueve, en un solo lugar.

1. La clase Trabajo sola: iniciar dos veces (y ocho a la vez), cancelar enseguida, cancelar al final, un error conocido, uno
   inesperado, el avance, las claves internas, y exportar y los presets que no pueden ir juntos.
2. Los nueve de la API: cada *_estado y *_cancelar mira su trabajo, «¿cerrar igual?» los nombra, y cerrar Moviola en el medio
   los cancela a todos y espera a que terminen.

Uso:  python -I pruebas/prueba_trabajos.py
"""

import os
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ["EDITOR_SIN_GPU"] = "1"
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-trabajos-"), "ajustes.json")

import app  # noqa: E402
from motor.trabajos import Trabajo  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


class Conocido(Exception):
    pass


class Corte(Exception):
    pass


def esperar(t, tiempo=10):
    t0 = time.time()
    while t.corriendo() and time.time() - t0 < tiempo:
        time.sleep(0.02)
    return t.estado()


def nuevo(registro=None, **kw):
    return Trabajo('trabajando', 'una prueba', 'Ya hay una prueba en curso.', 'No pude probar. ', conocidos=(Conocido,),
                   cancelado=(Corte,), registrar=(registro.append if registro is not None else None), **kw)


def espera_cancelar(t, evento, n=200):
    """Lo que hace un trabajo de verdad: avanza de a poco y, si le piden cancelar, corta con la excepcion del motor."""
    for i in range(n):
        if evento.is_set():
            raise Corte()
        t.avance(i / float(n))
        time.sleep(0.01)
    return {'resultado': 42}


def clase():
    print("=== 1. la clase Trabajo ===")
    t = nuevo()
    ok(t.estado() == {'estado': 'ninguna', 'progreso': 0.0} and not t.corriendo(), "empieza quieto")

    soltar = threading.Event()
    r = t.iniciar(lambda t, e: soltar.wait(10) and {'x': 1})
    ok(r is None and t.corriendo() and t.estado()['estado'] == 'trabajando', "iniciar devuelve enseguida y marca «trabajando»")
    ok(t.iniciar(lambda t, e: None) == {'error': 'Ya hay una prueba en curso.'}, "iniciar otra vez: el error de siempre")
    soltar.set()
    e = esperar(t)
    ok(e == {'estado': 'listo', 'progreso': 1.0, 'x': 1}, "al terminar: «listo», progreso 1 y lo que devolvio la funcion", str(e))
    ok(t.evento is None, "al terminar ya no guarda el evento de cancelar")

    # ocho pedidos a la vez: arranca uno solo
    t = nuevo()
    soltar = threading.Event()
    res = []
    barrera = threading.Barrier(8)

    def pedir():
        barrera.wait()
        res.append(t.iniciar(lambda t, e: soltar.wait(10) and None))
    hilos = [threading.Thread(target=pedir) for _ in range(8)]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    ok(sum(1 for x in res if x is None) == 1 and sum(1 for x in res if x and 'en curso' in x['error']) == 7,
       "ocho pedidos a la vez: arranca uno y siete reciben «en curso»", str(res))
    soltar.set()
    esperar(t)

    # cancelar enseguida
    t = nuevo()
    t.iniciar(espera_cancelar)
    t.cancelar()
    e = esperar(t)
    ok(e == {'estado': 'cancelado', 'progreso': 0.0}, "cancelar enseguida: queda «cancelado»", str(e))

    # el avance, y que no pise el estado final
    t = nuevo()
    t.iniciar(espera_cancelar, )
    time.sleep(0.5)
    p = t.estado()['progreso']
    ok(0 < p < 1, "mientras corre, el progreso avanza", str(p))
    e = esperar(t)
    ok(e == {'estado': 'listo', 'progreso': 1.0, 'resultado': 42}, "termina bien", str(e))
    t.avance(0.3)
    t.actualizar(otra=1)
    ok(t.estado() == e, "un avance que llega tarde no cambia el estado final")

    # cancelar al final: no cambia nada
    r = t.cancelar()
    ok(r == {'ok': True} and t.estado() == e, "cancelar cuando ya termino no cambia el resultado")

    # cancelar sin nada corriendo
    ok(nuevo().cancelar() == {'ok': True}, "cancelar sin nada corriendo responde ok")

    # error conocido: el mensaje tal cual, sin registrar
    reg = []
    t = nuevo(reg)

    def conocido(t, e):
        raise Conocido('Ese archivo no tiene video.')
    t.iniciar(conocido)
    e = esperar(t)
    ok(e == {'estado': 'error', 'progreso': 0.0, 'error': 'Ese archivo no tiene video.'} and not reg,
       "un error conocido se muestra tal cual y no se registra", str(e))

    # error inesperado: se registra con el detalle y se explica
    t = nuevo(reg, al_fallar={'resultados': []})

    def roto(t, e):
        return 1 / 0
    t.iniciar(roto)
    e = esperar(t)
    ok(e['estado'] == 'error' and e['error'].startswith('No pude probar. ') and e.get('resultados') == [],
       "un error inesperado: «No pude …» más la explicación, y las claves de al_fallar", str(e))
    ok(len(reg) == 1 and 'ZeroDivisionError' in reg[0], "y queda en el registro con el detalle")
    ok(t.iniciar(lambda t, e: None) is None, "después de un error se puede volver a empezar")
    esperar(t)

    # un estado completo devuelto por la funcion
    t = nuevo()
    t.iniciar(lambda t, e: {'estado': 'cancelado', 'resultados': [1]})
    e = esperar(t)
    ok(e == {'estado': 'cancelado', 'progreso': 0.0, 'resultados': [1]}, "la función puede devolver su propio estado final", str(e))

    # claves internas y tomar()
    t = nuevo()
    t.iniciar(lambda t, e: {'_lista': [1, 2], 'hechas': 2})
    e = esperar(t)
    ok(e == {'estado': 'listo', 'progreso': 1.0, 'hechas': 2}, "estado() no muestra las claves internas", str(e))
    ok(t.datos().get('_lista') == [1, 2], "datos() sí las tiene")
    d = t.tomar()
    ok(d and d['_lista'] == [1, 2] and t.estado() == {'estado': 'ninguna', 'progreso': 0.0} and t.tomar() is None,
       "tomar() entrega el resultado una sola vez y vuelve al principio")

    # la copia que devuelve estado() no es el estado de adentro
    t = nuevo()
    t.iniciar(lambda t, e: {'resultados': [{'a': 1}]})
    esperar(t)
    c = t.estado()
    c['resultados'][0]['a'] = 99
    ok(t.estado()['resultados'][0]['a'] == 1, "cambiar lo que devolvió estado() no cambia el trabajo")

    # extra al iniciar
    t = nuevo()
    soltar = threading.Event()
    t.iniciar(lambda t, e: soltar.wait(10) and None, extra={'n': 3, 'formato': 'mp4'})
    ok(t.estado() == {'estado': 'trabajando', 'progreso': 0.0, 'n': 3, 'formato': 'mp4'}, "extra se suma al estado inicial")
    soltar.set()
    esperar(t)

    print("=== 2. dos trabajos que no pueden ir juntos ===")
    a, b = nuevo(), Trabajo('procesando', 'otra', 'Ya hay otra.', 'No pude. ')
    a.excluir_con(b, 'Está la otra.', 'Está la primera.')
    soltar = threading.Event()
    a.iniciar(lambda t, e: soltar.wait(10) and None)
    ok(b.iniciar(lambda t, e: None) == {'error': 'Está la primera.'}, "con el primero corriendo, el segundo no arranca")
    soltar.set()
    esperar(a)
    soltar.clear()                 # antes de arrancarlo: si se bajaba después, el trabajo podía ver la señal todavía arriba y terminar
    b.iniciar(lambda t, e: soltar.wait(10) and None)
    b2 = b.iniciar(lambda t, e: None)
    ok(a.iniciar(lambda t, e: None) == {'error': 'Está la otra.'} and b2 == {'error': 'Ya hay otra.'}, "y al revés")
    soltar.set()
    esperar(b)
    # a la vez, desde los dos lados, muchas veces: nunca corren juntos ni se traban
    juntos = 0
    trabado = False
    for _ in range(50):
        soltar = threading.Event()
        res = {}
        barrera = threading.Barrier(2)

        def pedir(t, k, soltar=soltar, res=res, barrera=barrera):
            barrera.wait()
            res[k] = t.iniciar(lambda t, e: soltar.wait(10) and None)
        h = [threading.Thread(target=pedir, args=(a, 'a')), threading.Thread(target=pedir, args=(b, 'b'))]
        [x.start() for x in h]
        [x.join(5) for x in h]
        trabado = trabado or any(x.is_alive() for x in h)
        if a.corriendo() and b.corriendo():
            juntos += 1
        soltar.set()
        esperar(a)
        esperar(b)
    ok(juntos == 0 and not trabado, "50 veces los dos a la vez: nunca corren juntos y nunca se traban", f"juntos={juntos}")


def api_ocho():
    print("=== 3. los nueve trabajos de la API ===")
    api = app.API()
    nombres = {
        'tr_export': ('exportar_estado', 'exportar_cancelar', 'exportando', 'una exportación'),
        'tr_lote': ('lote_estado', 'lote_cancelar', 'procesando', 'un preset sobre varios archivos'),
        'tr_transcripcion': ('transcribir_estado', 'transcribir_cancelar', 'transcribiendo', 'una transcripción'),
        'tr_traduccion': ('traducir_estado', 'traducir_cancelar', 'traduciendo', 'una traducción'),
        'tr_seguimiento': ('objeto_seguir_estado', 'objeto_seguir_cancelar', 'siguiendo', 'el seguimiento de un objeto'),
        'tr_fotos': ('fotos_estado', 'fotos_cancelar', 'armando', 'el video con fotos'),
        'tr_descarga': ('descargar_estado', 'descargar_cancelar', 'bajando', 'una descarga'),
        'tr_modelo': ('modelo_bajar_estado', 'modelo_bajar_cancelar', 'bajando', 'la descarga de un modelo de subtítulos'),
        'tr_previa': ('previa_estado', 'previa_cancelar', 'armando', 'una vista previa'),
    }
    ok(len(api.trabajos) == 9 and set(id(t) for t in api.trabajos) == set(id(getattr(api, n)) for n in nombres),
       "la API tiene los nueve trabajos en su lista")
    metodos = api.metodos()
    for attr, (m_estado, m_cancelar, activo, texto) in nombres.items():
        t = getattr(api, attr)
        ok(m_estado in metodos and m_cancelar in metodos, f"{attr}: la interfaz puede llamar a {m_estado} y {m_cancelar}")
        ok(t.activo == activo and t.descripcion == texto, f"{attr}: «{activo}», «{texto}»")
        ok(api.trabajo_en_curso() is None, f"{attr}: antes de empezar nada está ocupado")
        t.iniciar(espera_cancelar_app, 400)
        e = getattr(api, m_estado)()
        ok(e.get('estado') == activo, f"{attr}: {m_estado} lo ve corriendo", str(e))
        motivo = api.motivo_para_no_cerrar() or ''
        ok(api.ocupada() and ('Hay %s en curso' % texto) in motivo, f"{attr}: «¿cerrar igual?» lo nombra", motivo)
        getattr(api, m_cancelar)()
        e = esperar(t)
        e = getattr(api, m_estado)()
        ok(e.get('estado') == 'cancelado' and not api.ocupada(), f"{attr}: {m_cancelar} lo cancela", str(e))

    ok(api.exportar_iniciar({'formato': 'horizontal', 'carpeta': tempfile.gettempdir()}).get('error') is not None,
       "exportar sin nada abierto da un error (no arranca un trabajo vacío)")
    ok(not api.tr_export.corriendo(), "y no queda marcado como corriendo")

    print("=== 4. cerrar Moviola en el medio ===")
    for t in api.trabajos:
        t.excluye_guardado, t.excluye = t.excluye, []          # para poder arrancar exportar y presets a la vez en esta prueba
        t.iniciar(espera_cancelar_app, 2000)
    ok(all(t.corriendo() for t in api.trabajos), "los nueve corriendo a la vez")
    t0 = time.time()
    api._cancelar_todo(espera=6.0)
    dt = time.time() - t0
    estados = [t.estado()['estado'] for t in api.trabajos]
    ok(all(x == 'cancelado' for x in estados) and not api.ocupada() and dt < 3,
       "al cerrar se cancelan los nueve y se espera a que terminen", "%s en %.1f s" % (estados, dt))
    for t in api.trabajos:
        t.excluye = t.excluye_guardado


def espera_cancelar_app(t, evento, n):
    for i in range(n):
        if evento.is_set():
            time.sleep(0.2)                    # lo que tarda en matar a su programa y borrar el archivo a medias
            raise app._Cancelado()
        t.avance(i / float(n))
        time.sleep(0.01)
    return {}


def main():
    clase()
    api_ocho()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
