# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Modelo de edicion: pistas con clips, cortes, borrado con cierre, fundidos, volumen,
audio extra y deshacer/rehacer. Python puro, sin ffmpeg ni interfaz: se prueba a fondo solo.

Conceptos
  fuente   un archivo (video o audio) ya leido: duracion y, si es video, el segundo de cada cuadro.
  pista    'V1' video, 'A1' audio del video, 'A2'... audio extra (musica, locucion),
           'V2' y 'V3' video ENCIMA del de V1 (V3 tapa a V2, que tapa a V1).
  clip     un tramo de una fuente puesto en la linea de tiempo:
           desde/hasta = segundos DE LA FUENTE, inicio = segundo de la LINEA DE TIEMPO.
  grupo    clips enlazados (el video y su audio): se cortan y se borran juntos.

El bloque principal y los clips sueltos
  V1 con A1 es el BLOQUE PRINCIPAL: borrar cierra el hueco, y cambiarle el largo a un clip corre todo lo que sigue, en todas las
  pistas. Un HUECO en V1 se ve negro y no es un clip: es la falta de uno. Aparece solo si se lo pide (dejar_en_negro, o pasar un
  clip a una pista de arriba); ninguna otra operacion lo crea en una principal que no tiene. Al lado de un hueco, tirar de un
  borde usa el negro y no corre nada; soltar un clip en el negro, tampoco. Todo lo demas es SUELTO: un grupo que no tiene ningun clip en V1 ni en A1 (la musica, y los
  videos de V2 y V3 con su audio, que va a una pista de audio extra que no comparte con la musica). Un clip suelto se pone donde uno quiere y no empuja
  a nadie: moverlo, acortarlo o borrarlo no mueve nada mas.
  Un clip de V2 o V3 lleva ademas su «capa»: como se ve sobre lo de abajo (a pantalla completa o en un recuadro, con su
  lugar, tamaño y opacidad, que se pueden animar con claves). Tiene la forma de un efecto pero no es uno (motor/efectos.CAPA).
  La grilla de cuadros la da V1: un corte cae en un limite de cuadro del video principal, y un clip de arriba se corta en
  ese instante exacto, sin llevarlo a un cuadro suyo (igual que el audio). Que cuadro se ve lo resuelve el exportador.

Garantias que se verifican en pruebas/prueba_proyecto.py (incluye pruebas de propiedades al azar):
  - un corte cae siempre en un limite de CUADRO real de la fuente (tambien en video de framerate variable);
  - borrar un tramo lo saca de TODAS las pistas y cierra el hueco en todas a la vez: la sincronia
    entre video y audio no se pierde;
  - una operacion que falla no deja el proyecto a medias;
  - deshacer y rehacer devuelven exactamente el estado anterior;
  - un hueco en la pista principal aparece solo con las operaciones que lo piden;
  - despues de cualquier secuencia de operaciones, validar() no encuentra problemas.
"""

import copy
import hashlib
import itertools
import math
import json
import marshal
import os
import pickle
import shutil
from bisect import bisect_left

from motor import claves as _cl
from motor import efectos as _fx
from motor import subtitulos as _sub

ACCIONES_TRAMO = ("silencio", "ganancia", "fundido_entrada", "fundido_salida", "invertir")
TOL = 1e-4            # dos tiempos que difieren menos que esto son "el mismo"
HISTORIAL_MAX = 200
HISTORIAL_BYTES = 300 * 1024 * 1024      # además de los 200 pasos: si el historial ocupa más que esto, se borran los pasos más viejos
PARTES_HISTORIAL = ("pistas", "subtitulos", "objetos", "ritmo")      # las que pueden ser grandes: se copian solo si cambiaron
PARTES_PARCIALES = ("subtitulos", "objetos", "ritmo")      # las que una edicion devuelve a la pagina solo si cambiaron (ver versiones)
_VERSIONES = itertools.count(1)                   # unico en todo el programa: dos proyectos nunca comparten un numero
# Un espacio mas corto que esto entre dos clips de la principal no es un tramo en negro: es el resto que queda al llenar un hueco con un
# video de otros cuadros por segundo (su largo es de cuadros enteros SUYOS). Se sigue viendo el ultimo cuadro del que termina.
HUECO_MINIMO = 0.05
DURACION_TRANSICION_MAX = 3.0
VELOCIDAD = (0.25, 4.0)            # de un cuarto a cuatro veces la velocidad original
VECES_REPETIR = (2, 20)
REDUCCION_DUCKING = (3, 24)        # dB que baja una pista de musica cuando habla el audio del video
CURVAS = ("tri", "qsin", "hsin", "log", "exp", "par", "cub", "squ")
COLORES_FUNDIDO = ("negro", "blanco")
RITMO_MARCAS_MAX = 20000           # marcas de ritmo por archivo (20 minutos a 215 por minuto, dos veces «Doble», y sobra)
RITMO_JUNTAS = 0.03                # dos marcas a menos de esto (segundos de la fuente) son la misma
RITMO_CERCA = 0.06                 # «la marca del cursor»: la que está a menos de esto
RITMO_HUECO = 1.75                 # un salto de más de esto por el paso normal entre marcas separa dos tramos (no se rellena ni se cuenta)


def es_ruta_de_red(ruta):
    """Una ruta de red: dos barras al principio (servidor y recurso compartido). Con solo preguntar si existe, Windows ya intenta
    autenticarse contra ese servidor con las credenciales de la sesion: un proyecto ajeno no puede llevar rutas asi."""
    r = str(ruta).replace("/", "\\")
    return r.startswith("\\\\")


def buscar_archivo(f, ruta_proyecto):
    """Donde esta hoy el archivo de una fuente de un proyecto guardado: donde estaba, o en el mismo lugar relativo a la carpeta del
    proyecto (si se movio la carpeta entera), o junto al proyecto. None si no aparece. Nunca devuelve una ruta de red."""
    carpeta = os.path.dirname(os.path.abspath(ruta_proyecto))
    candidatos = [f.get("ruta")]
    rel = f.get("ruta_relativa")
    if isinstance(rel, str) and rel and not os.path.isabs(rel) and "\x00" not in rel:
        candidatos.append(os.path.normpath(os.path.join(carpeta, rel)))
    if isinstance(f.get("ruta"), str):
        candidatos.append(os.path.join(carpeta, os.path.basename(f["ruta"].replace("\\", "/"))))
    for c in candidatos:
        if isinstance(c, str) and c and not es_ruta_de_red(c) and os.path.isfile(c):
            return c
    return None


# El formato del archivo de proyecto. La versión 2 es la 1 más las curvas de las claves ([s, valor, curva], ver motor/claves.py).
# Un proyecto se guarda como 2 SOLO si alguna clave tiene curva: así todo lo que no las usa lo sigue abriendo un Moviola anterior
# (que a un «2» le contesta «es de otra versión del programa» en vez de abrirlo y perder las curvas sin avisar).
# La versión 3 es la 2 más el efecto «Animación encima» (una animación Lottie), con la misma regla: se guarda como 3 SOLO el
# proyecto que lo usa. Un Moviola anterior no conoce ese efecto y diría que el proyecto «está dañado»; con el 3 dice lo que pasa.
# La versión 4 es la de un video encima de otro: clips en las pistas de video de arriba (V2, V3), con su lugar en la imagen, o
# un fondo de color quitado para dejar ver «el video de abajo». Con la misma regla: se guarda como 4 SOLO el proyecto que lo usa.
# La versión 5 es la de un hueco en la pista principal (un tramo en negro), con la misma regla. Hasta la 2.0 el archivo se abría sin
# avisar y la página se salteaba el hueco: se veía una película distinta de la que se exportaba.
VERSIONES_QUE_ABRE = (1, 2, 3, 4, 5)
PISTAS_DE_ARRIBA = ("V2", "V3")            # las pistas de video sueltas, de abajo hacia arriba
# Hasta qué segundo se puede poner un video de arriba. La película dura hasta donde llegue la imagen, así que un clip de arriba
# puesto en un lugar absurdo (un número que llega mal de la interfaz) la alargaría con días de negro. Es el tope de un archivo.
LUGAR_MAX = 1e6
# Qué hace un audio suelto (la música, una voz, el sonido separado de su video) cuando la pista principal cambia de orden o de largo:
# "video": va con lo que se ve debajo, y si cruza un corte que se separa, se corta ahí, igual que el sonido propio del video;
# "fijo": se queda en su segundo de la película. Es un campo del clip que una Moviola anterior ignora (no cambia la versión).
ANCLAS = ("video", "fijo")
COLGADO_MAX = 1.0                          # lo que un audio puede asomar del otro lado de un corte sin que se lo parta ahí (segundos)
PISTAS_DE_VIDEO_MAX = 1 + len(PISTAS_DE_ARRIBA)      # tope del formato; el teléfono deja crear una menos (lo decide la API)
CAPA = _fx.TIPO_CAPA                       # lo que va en el lugar del id de un efecto para hablar del lugar en la imagen de un clip de arriba


def restar_tramos(tramos, sacar):
    """Lo que queda de `tramos` (ordenados, sin pisarse) después de sacarles `sacar` (igual)."""
    out = []
    for a, b in tramos:
        for x, y in sacar:
            if y <= a or x >= b:
                continue
            if x > a:
                out.append((a, x))
            a = max(a, y)
            if a >= b:
                break
        if b > a:
            out.append((a, b))
    return out


def hay_huecos(pistas):
    """Si la pista principal tiene algún espacio sin clip antes de su final, por corto que sea. Vacía del todo no cuenta: es una
    película hecha solo con videos de arriba, que ya existía en la versión 4."""
    t = 0.0
    for pista in pistas:
        if pista.get("id") == "V1":
            for c in pista["clips"]:
                if c["inicio"] > t + TOL:
                    return True
                t = Proyecto.fin(c)
    return False


def version_de(pistas):
    """La versión del formato que hace falta para guardar estas pistas."""
    if hay_huecos(pistas):
        return 5
    if any(pista.get("id") in PISTAS_DE_ARRIBA and (c.get("transicion") or c.get("transicion_salida")) for pista in pistas for c in pista["clips"]):
        return 5                               # una transición en un video de encima: la 2.0 diría que el proyecto está dañado
    if any(pista.get("id") in PISTAS_DE_ARRIBA and pista["clips"] for pista in pistas):
        return 4                               # video en una pista de arriba: una Moviola anterior no sabría qué hacer con él
    version = 1
    for pista in pistas:
        for c in pista["clips"]:
            if any(_cl.tiene_curvas(lista) for lista in (c.get("claves") or {}).values()):
                version = max(version, 2)
            for e in c.get("efectos") or ():
                if e.get("tipo") == "quitar_fondo" and (e.get("params") or {}).get("fondo") == "transparente":
                    return 4                   # una opción que una Moviola anterior no conoce (diría que el proyecto está dañado)
                if e.get("tipo") == "animacion":
                    version = max(version, 3)
                if any(_cl.tiene_curvas(lista) for lista in (e.get("claves") or {}).values()):
                    version = max(version, 2)
    return version


def revisar_datos(datos):
    """Primera revision de un proyecto leido de disco, ANTES de buscar sus archivos: la forma general y que ninguna ruta sea de red.
    Devuelve un mensaje de error o None. La revision a fondo (cada campo de cada clip) la hace `validar` despues de cargarlo."""
    if (not isinstance(datos, dict) or type(datos.get("version")) is not int or datos["version"] not in VERSIONES_QUE_ABRE
            or not isinstance(datos.get("fuentes"), dict) or not datos["fuentes"]):
        return "Ese archivo no es un proyecto de Moviola (o es de otra versión del programa)."
    if not isinstance(datos.get("pistas"), list) or not isinstance(datos.get("n"), dict):
        return "El proyecto está dañado y no se puede abrir."
    for f in datos["fuentes"].values():
        if not isinstance(f, dict) or not isinstance(f.get("ruta"), str) or not f["ruta"] or "\x00" in f["ruta"]:
            return "El proyecto está dañado y no se puede abrir."
        foto = f.get("foto")
        if foto is not None and (not isinstance(foto, dict) or not isinstance(foto.get("ruta", ""), str)):
            return "El proyecto está dañado y no se puede abrir."
        if es_ruta_de_red(f["ruta"]) or (foto and es_ruta_de_red(foto.get("ruta", ""))):
            return "El proyecto usa archivos de una carpeta de red. Por seguridad Moviola no los abre: copialos a esta PC y volvé a agregarlos."
    return None


def _no_es_numero(nombre):
    raise ValueError("el proyecto trae un valor que no es un numero (%s)" % nombre)


def _peso(valor):
    """Bytes aproximados que ocupa en memoria una copia guardada en el historial. marshal mide el contenido en pocos milisegundos;
    un diccionario o una lista de Python ocupan unas tres veces eso (medido con tracemalloc: 2,85)."""
    try:
        return 3 * len(marshal.dumps(valor))
    except ValueError:
        return 3 * len(pickle.dumps(valor, 5))


def ritmo_paso(marcas):
    """Los segundos entre una marca de ritmo y la siguiente (0 si no hay dos). Primero la mediana, que un hueco entre dos tramos no
    mueve; después, sobre la tirada más larga de pasos parecidos a esa mediana, la recta que mejor pasa por todas sus marcas
    (mínimos cuadrados): con 60 marcas, lo que se erra al ubicar cada una casi no pesa, y un tema a 120 no sale «120,2»."""
    pasos = [b - a for a, b in zip(marcas, marcas[1:])]
    if not pasos:
        return 0.0
    mediana = sorted(pasos)[len(pasos) // 2]
    mejor, desde = (0, 0), None
    for i, p in enumerate(pasos + [0.0]):
        parecido = 0.75 * mediana <= p <= 1.34 * mediana
        if parecido and desde is None:
            desde = i
        if not parecido and desde is not None:
            if i - desde > mejor[1] - mejor[0]:
                mejor = (desde, i)
            desde = None
    if mejor[1] - mejor[0] < 2:
        return mediana
    tirada = marcas[mejor[0]:mejor[1] + 1]
    centro, medio = (len(tirada) - 1) / 2.0, sum(tirada) / len(tirada)
    return sum((i - centro) * (t - medio) for i, t in enumerate(tirada)) / sum((i - centro) ** 2 for i in range(len(tirada)))


def ritmo_bpm(marcas):
    """Pulsos por minuto de una lista de marcas (0 si no alcanza para saberlo)."""
    paso = ritmo_paso(marcas)
    return round(60.0 / paso, 1) if paso > 0 else 0.0


def ritmo_limpio(dato, fuentes):
    """El ritmo de un proyecto leído de disco, sin nada raro: solo archivos que existen, y marcas que son números crecientes y
    separados, con tope. Lo que no sirve se descarta sin romper el proyecto: las marcas son una guía y se vuelven a buscar."""
    limpio = {}
    if not isinstance(dato, dict):
        return limpio
    for fid, r in dato.items():
        if fid not in fuentes or not isinstance(r, dict) or not isinstance(r.get("marcas"), list):
            continue
        marcas = []
        for m in r["marcas"][:RITMO_MARCAS_MAX]:
            if isinstance(m, bool) or not isinstance(m, (int, float)) or not math.isfinite(m) or m < 0 or m > 1e7:
                continue
            marcas.append(round(float(m), 4))
        marcas.sort()
        separadas = []
        for m in marcas:
            if not separadas or m - separadas[-1] >= RITMO_JUNTAS:
                separadas.append(m)
        if separadas:
            limpio[fid] = {"bpm": ritmo_bpm(separadas), "marcas": separadas}
    return limpio


class ErrorEdicion(ValueError):
    """Algo que la persona hizo no se puede; el mensaje se le muestra tal cual."""


def _r(t):
    return round(float(t), 6)


class Proyecto:
    def __init__(self):
        self.fuentes = {}
        self.pistas = []
        self.salida = {"formato": "original"}
        self._n = {"clip": 0, "grupo": 0, "fuente": 0, "efecto": 0, "sub": 0, "pal": 0, "objeto": 0}
        self.subtitulos = {"frases": [], "estilo": _sub.estilo_por_defecto(), "huella": "", "palabras": []}
        self.objetos = {}          # objetos seguidos (fase 19, motor/objetos.py): {id: {id, nombre, fuente, marca, tasa, pista}}
        self.ritmo = {}            # el pulso de la música de cada archivo (motor/ritmo.py): {fuente: {"bpm", "marcas": [segundos de la fuente]}}
        self._deshacer = []
        self._rehacer = []
        self._congeladas = {}      # parte -> la última copia guardada en el historial (ver _estado)
        self._pesos = {}           # id(copia) -> (copia, bytes aproximados)
        self._version = {}         # parte -> numero que cambia cada vez que cambia la copia guardada de esa parte

    # ------------------------------------------------------------ historial

    def _estado(self):
        """Una foto del proyecto para el historial. Cada parte grande se copia SOLO si cambió desde la última copia: si no, el paso
        nuevo comparte la copia del anterior (un corte no vuelve a copiar la transcripción entera). Para saber si cambió se la
        compara con esa copia: comparar es unas 30 veces más rápido que copiar y no depende de que cada operación avise qué tocó
        (un cambio hecho por fuera de una edición también se ve). Las copias guardadas no se modifican nunca."""
        return {"pistas": self._congelar("pistas"), "n": dict(self._n), "salida": dict(self.salida),
                "subtitulos": self._congelar("subtitulos"), "objetos": self._congelar("objetos"), "ritmo": self._congelar("ritmo")}

    def _congelar(self, parte):
        vivo = getattr(self, parte)
        ultima = self._congeladas.get(parte)
        if ultima is not None and ultima == vivo:
            return ultima
        copia = copy.deepcopy(vivo)
        self._congeladas[parte] = copia
        self._version[parte] = next(_VERSIONES)
        self._pesos[id(copia)] = (copia, _peso(copia))
        return copia

    def versiones(self):
        """Un numero por parte grande que cambia cuando la parte cambia (fase C: la pagina sabe si su copia sigue al dia).
        Puede cambiar sin que cambie el contenido (al deshacer a algo igual): eso solo hace mandar la parte de nuevo."""
        return {parte: (self._congelar(parte), self._version[parte])[1] for parte in PARTES_HISTORIAL}

    def _restaurar(self, e):
        for parte in PARTES_HISTORIAL:
            guardada = e.get(parte, {} if parte in ("objetos", "ritmo") else None)
            # si lo que hay ahora ya es igual a lo guardado (lo común: un deshacer de un corte no tocó los subtítulos), no se copia
            if guardada is self._congeladas.get(parte) and guardada == getattr(self, parte):
                continue
            setattr(self, parte, copy.deepcopy(guardada))
            if parte in e and self._congeladas.get(parte) is not guardada:
                self._congeladas[parte] = guardada
                self._version[parte] = next(_VERSIONES)
        self._n = dict(e["n"])
        self.salida = dict(e["salida"])
        # un objeto de un archivo que se sacó del proyecto después no vuelve con «Deshacer»
        self.objetos = {k: o for k, o in self.objetos.items() if o.get("fuente") in self.fuentes}
        self.ritmo = {k: r for k, r in self.ritmo.items() if k in self.fuentes}

    def peso_historial(self):
        """Cuánta memoria ocupa el historial, aproximado: cada copia guardada cuenta una sola vez aunque la compartan muchos pasos."""
        vistas, total = {}, 0
        for pila in (self._deshacer, self._rehacer):
            for e in pila:
                for parte in PARTES_HISTORIAL:
                    v = e.get(parte)
                    if v is None or id(v) in vistas:
                        continue
                    par = self._pesos.get(id(v))
                    peso = par[1] if par is not None and par[0] is v else _peso(v)
                    vistas[id(v)] = (v, peso)
                    total += peso
        self._pesos = vistas            # se olvidan los pesos de copias que ya no están en el historial
        for parte, v in self._congeladas.items():
            if id(v) not in vistas:
                self._pesos[id(v)] = (v, _peso(v))
        return total

    def _recortar_historial(self):
        """Los dos topes: HISTORIAL_MAX pasos y HISTORIAL_BYTES de memoria. Siempre queda al menos un paso para deshacer."""
        while len(self._deshacer) > HISTORIAL_MAX:
            self._deshacer.pop(0)
        while len(self._deshacer) > 1 and self.peso_historial() > HISTORIAL_BYTES:
            self._deshacer.pop(0)

    def _transaccion(self):
        return _Transaccion(self)

    def instantanea(self):
        """Una copia para trabajar aparte (exportar, medir, transcribir) sin el historial de deshacer: todo lo que hace falta para
        armar el video, objetos seguidos incluidos. Es la UNICA forma de copiar un proyecto: una copia hecha a mano en cada lugar
        se olvido una vez de los objetos y «Difuminar un objeto» fallaba al exportar."""
        copia = Proyecto()
        copia.fuentes = dict(self.fuentes)                  # las fuentes no se modifican al trabajar sobre la copia
        copia.pistas = copy.deepcopy(self.pistas)
        copia.subtitulos = copy.deepcopy(self.subtitulos)
        copia.objetos = copy.deepcopy(self.objetos)
        copia.ritmo = copy.deepcopy(self.ritmo)
        copia.salida = dict(self.salida)
        copia._n = dict(self._n)
        return copia

    def puede_deshacer(self):
        return bool(self._deshacer)

    def puede_rehacer(self):
        return bool(self._rehacer)

    def deshacer(self):
        if not self._deshacer:
            raise ErrorEdicion("No hay nada para deshacer.")
        self._rehacer.append(self._estado())
        self._restaurar(self._deshacer.pop())

    def rehacer(self):
        if not self._rehacer:
            raise ErrorEdicion("No hay nada para rehacer.")
        self._deshacer.append(self._estado())
        self._restaurar(self._rehacer.pop())

    # -------------------------------------------------------------- fuentes

    def agregar_fuente(self, ruta, tipo, duracion, tiempos=None, pistas_audio=0, **extra):
        """tipo: 'video' o 'audio'. tiempos: segundo de cada cuadro (solo video).
        pistas_audio: cuantas pistas de audio tiene el archivo."""
        if tipo not in ("video", "audio"):
            raise ErrorEdicion("Tipo de fuente desconocido.")
        if duracion <= 0:
            raise ErrorEdicion("El archivo no tiene duración.")
        self._n["fuente"] += 1
        fid = "s%d" % self._n["fuente"]
        self.fuentes[fid] = dict(extra, id=fid, ruta=ruta, tipo=tipo, duracion=_r(duracion),
                                 tiempos=list(tiempos) if tiempos else None, pistas_audio=int(pistas_audio))
        return fid

    def nuevo_desde_fuente(self, fid):
        """Arma el proyecto con una fuente entera: V1 (si es video) y A1 (si tiene audio), enlazados."""
        f = self.fuentes[fid]
        self.pistas = []
        self._deshacer, self._rehacer = [], []
        grupo = self._nuevo_grupo()
        if f["tipo"] == "video":
            self.pistas.append({"id": "V1", "tipo": "video", "nombre": "Video", "silenciada": False,
                                "clips": [self._clip(fid, *self._tramo_inicial(f), 0.0, grupo)]})
        if f["pistas_audio"] > 0 or f["tipo"] == "audio":
            self.pistas.append({"id": "A1", "tipo": "audio", "nombre": "Audio", "silenciada": False,
                                "clips": [self._clip(fid, *self._tramo_inicial(f), 0.0, grupo, pista_audio=0)]})

    @staticmethod
    def _tramo_inicial(f):
        """(desde, hasta) del clip de una fuente al ponerla entera: toda, salvo una foto (fase 21). Su video dura un minuto y es
        siempre la misma imagen: el clip dura `largo` (LARGO_INICIAL si no dice) y empieza MARGEN segundos adentro, así hay
        material antes del corte para una transición y para alargarlo tirando del borde de la izquierda."""
        if isinstance(f.get("foto"), dict):
            from motor import fotos as _fotos
            largo = f["foto"].get("largo")
            if isinstance(largo, bool) or not isinstance(largo, (int, float)) or not largo > 0:
                largo = _fotos.LARGO_INICIAL
            desde = min(_fotos.MARGEN, f["duracion"] / 4.0)
            return desde, min(f["duracion"], desde + float(largo))
        return 0.0, f["duracion"]

    # ---------------------------------------------------------------- ids

    def _nuevo_grupo(self):
        self._n["grupo"] += 1
        return "g%d" % self._n["grupo"]

    def _clip(self, fuente, desde, hasta, inicio, grupo, pista_audio=None):
        self._n["clip"] += 1
        c = {"id": "c%d" % self._n["clip"], "fuente": fuente, "desde": _r(desde), "hasta": _r(hasta),
             "inicio": _r(inicio), "grupo": grupo, "volumen": 1.0,
             "fade_in": 0.0, "fade_out": 0.0, "curva_in": "tri", "curva_out": "tri", "color_fundido": "negro",
             "efectos": [], "transicion": None,
             # tiempo: velocidad (1 = normal), si el audio mantiene el tono, interpolar cuadros en camara lenta, reversa
             "velocidad": 1.0, "mantener_tono": True, "interpolar": False, "reversa": False}
        if pista_audio is not None:
            c["pista_audio"] = int(pista_audio)
        return c

    # ------------------------------------------------------------ consultas

    @staticmethod
    def largo(c):
        """Lo que DURA en la linea de tiempo: el tramo de la fuente dividido por la velocidad."""
        return _r((c["hasta"] - c["desde"]) / c.get("velocidad", 1.0))

    @staticmethod
    def fin(c):
        return _r(c["inicio"] + (c["hasta"] - c["desde"]) / c.get("velocidad", 1.0))

    def duracion(self):
        return max((self.fin(c) for p in self.pistas for c in p["clips"]), default=0.0)

    def pista(self, pid):
        for p in self.pistas:
            if p["id"] == pid:
                return p
        raise ErrorEdicion("No existe la pista %s." % pid)

    def clip(self, cid):
        for p in self.pistas:
            for c in p["clips"]:
                if c["id"] == cid:
                    return p, c
        raise ErrorEdicion("Ese clip ya no existe.")

    def clips_del_grupo(self, grupo):
        return [(p, c) for p in self.pistas for c in p["clips"] if c["grupo"] == grupo]

    @staticmethod
    def es_de_arriba(pista):
        """Si es una pista de video de las de arriba (V2, V3): sus clips son sueltos y llevan «capa»."""
        return pista["tipo"] == "video" and pista["id"] != "V1"

    @staticmethod
    def _suelto(clips):
        """Si un grupo (la lista de clips_del_grupo) es suelto: ningún clip suyo está en el bloque principal (V1 y A1)."""
        return not any(p["id"] in ("V1", "A1") for p, _ in clips)

    def _de_arriba(self, clips):
        """Si un grupo tiene video en una pista de arriba."""
        return any(self.es_de_arriba(p) for p, _ in clips)

    def grupos_de_arriba(self):
        """Los grupos que tienen un video en una pista de arriba (con su audio enlazado, si lo tiene)."""
        return {c["grupo"] for p in self.pistas if self.es_de_arriba(p) for c in p["clips"]}

    def pistas_de_voz(self):
        """Las pistas de audio, ademas de A1, donde suena la voz de un video: todos sus clips estan enlazados a uno (de arriba, o de la
        principal que quedo con su sonido en otra pista). Una pista que baja con la voz no es de voz."""
        con_video = {c["grupo"] for p in self.pistas if p["tipo"] == "video" for c in p["clips"]}
        return [p for p in self.pistas if p["tipo"] == "audio" and p["id"] != "A1" and p["clips"]
                and not (p.get("ducking") or {}).get("activo") and all(c["grupo"] in con_video for c in p["clips"])]

    def voz_de_arriba(self):
        """La voz de la pelicula donde la principal no tiene sonido: [(pista, clip, desde, hasta)], en segundos de la linea de tiempo, en
        orden. Es el sonido enlazado a los videos de encima, y solo en los momentos en que A1 no tiene ningun clip: donde lo tiene,
        la voz es la de A1 (un detalle puesto encima de alguien que habla trae ruido, no lo que se dice)."""
        con_video = {c["grupo"] for p in self.pistas if p["tipo"] == "video" for c in p["clips"]}
        a1 = [(c["inicio"], self.fin(c)) for p in self.pistas if p["id"] == "A1" for c in p["clips"]]
        out = []
        for p in self.pistas:
            if p["tipo"] != "audio" or p["id"] == "A1":
                continue
            for c in p["clips"]:
                if c["grupo"] in con_video:
                    out += [(p, c, x, y) for x, y in restar_tramos([(c["inicio"], self.fin(c))], a1) if y - x > TOL]
        return sorted(out, key=lambda v: (v[2], v[0]["id"]))

    def pistas_de_arriba(self):
        """Las pistas de video de arriba que hay, de abajo hacia arriba (V2, después V3): el orden en que se pintan. En la lista
        `pistas` quedan en el orden en que se crearon, que puede ser otro."""
        return sorted((p for p in self.pistas if self.es_de_arriba(p)), key=lambda p: p["id"])

    def huecos(self):
        """Los tramos en negro de la pista principal, en orden: [(desde, hasta)]. Lo que sigue despues de su ultimo clip no es uno: ahi la
        pelicula se termina, o sigue en negro solo hasta donde llegue lo de arriba."""
        out, t = [], 0.0
        for c in next((p["clips"] for p in self.pistas if p["id"] == "V1"), []):
            if c["inicio"] - t > HUECO_MINIMO:
                out.append((t, c["inicio"]))
            t = self.fin(c)
        return out

    def clip_en(self, pid, t):
        """Clip de la pista pid que esta en pantalla en el segundo t de la linea de tiempo (None si hay un hueco).
        En el instante final exacto de la pista se devuelve el ultimo clip."""
        clips = self.pista(pid)["clips"]
        for c in clips:
            if c["inicio"] - TOL <= t < self.fin(c) - TOL:
                return c
        if clips and abs(t - self.fin(clips[-1])) < TOL:
            return clips[-1]
        return None

    def a_fuente(self, c, t):
        """Segundo de la FUENTE que corresponde al segundo t de la linea de tiempo, dentro del clip c."""
        v = c.get("velocidad", 1.0)
        if c.get("reversa"):
            return _r(c["hasta"] - (t - c["inicio"]) * v)
        return _r(c["desde"] + (t - c["inicio"]) * v)

    def a_linea(self, c, ts):
        """Segundo de la LINEA DE TIEMPO que corresponde al segundo ts de la fuente, dentro del clip c."""
        v = c.get("velocidad", 1.0)
        if c.get("reversa"):
            return _r(c["inicio"] + (c["hasta"] - ts) / v)
        return _r(c["inicio"] + (ts - c["desde"]) / v)

    def segmentos_video(self):
        """Lo que se ve en la pista principal, en orden: [{inicio, fin, fuente, desde, hasta, clip}]. Para reproducir saltando lo borrado."""
        out = []
        for p in self.pistas:
            if p["id"] == "V1":
                for c in p["clips"]:
                    out.append({"inicio": c["inicio"], "fin": self.fin(c), "fuente": c["fuente"],
                                "desde": c["desde"], "hasta": c["hasta"], "clip": c["id"],
                                "velocidad": c.get("velocidad", 1.0), "reversa": bool(c.get("reversa"))})
        return sorted(out, key=lambda s: s["inicio"])

    # --------------------------------------------------- limites de cuadro

    def _limite_cuadro(self, fid, t):
        """Lleva t (segundos de la fuente) al limite de cuadro MAS CERCANO: el inicio de un cuadro o el final."""
        f = self.fuentes[fid]
        tiempos = f.get("tiempos")
        t = min(max(t, 0.0), f["duracion"])
        if not tiempos:
            return _r(t)
        i = bisect_left(tiempos, t)
        cand = [f["duracion"]]
        if i < len(tiempos):
            cand.append(tiempos[i])
        if i > 0:
            cand.append(tiempos[i - 1])
        return _r(min(cand, key=lambda c: abs(c - t)))

    def _cuadro_adentro(self, fid, t, lado):
        """El limite de cuadro mas cercano a t (segundos de la fuente) que no se pasa: el anterior si `lado` es -1, el siguiente si es 1."""
        x = self._limite_cuadro(fid, t)
        if (x - t) * lado >= -TOL:
            return x
        tiempos = self.fuentes[fid].get("tiempos")
        if not tiempos:
            return x
        i = bisect_left(tiempos, x - TOL) + lado                 # el limite vecino, del lado pedido
        if i < 0:
            return _r(tiempos[0])
        return _r(tiempos[i]) if i < len(tiempos) else self.fuentes[fid]["duracion"]

    def _video_en(self, t, grupo=None):
        """El clip de la pista PRINCIPAL que cruza t (de ese grupo, si se da). La grilla de cuadros es la de V1: un clip de arriba
        no la da (se corta por tiempo), así que para un grupo de arriba esto devuelve None y el corte queda donde se pidió."""
        for p in self.pistas:
            if p["id"] != "V1":
                continue
            for c in p["clips"]:
                if (grupo is None or c["grupo"] == grupo) and c["inicio"] + TOL < t < self.fin(c) - TOL:
                    return c
        return None

    def ajustar(self, t, grupo=None):
        """El segundo de la linea de tiempo mas cercano a t que cae justo en un limite de cuadro."""
        t = _r(t)
        c = self._video_en(t, grupo)
        if c is None:
            # en el borde exacto de un clip de video ya es un limite de cuadro
            return t
        ts = self._limite_cuadro(c["fuente"], self.a_fuente(c, t))
        return self.a_linea(c, ts)

    # --------------------------------------------------------------- cortes

    def _partir(self, pista, c, t, mapa, con_cuadros):
        # ajustar() ya llevo t a un limite de cuadro, pero ida y vuelta por la linea de tiempo (con velocidad) el segundo de la
        # fuente puede quedar 1e-7 corrido: se vuelve a llevar al limite EXACTO (validar() lo exige igual).
        # con_cuadros: los grupos que tienen un clip en V1. Los demás (un video de arriba y su audio, la música, el audio separado de
        # su video) se cortan en el instante exacto: sus cuadros no tienen por qué coincidir con los de V1, y si cada mitad se llevara
        # a un cuadro propio quedarían separadas o pisadas (y un proyecto con dos clips pisados no se podía volver a abrir)
        if c["grupo"] in con_cuadros and self.fuentes[c["fuente"]].get("tiempos"):
            corte = self._limite_cuadro(c["fuente"], self.a_fuente(c, t))
        else:
            corte = self.a_fuente(c, t)
        nuevo_g = mapa.setdefault(c["grupo"], self._nuevo_grupo())
        self._n["clip"] += 1
        # la transición de salida de un video de encima (la de entrada queda en la mitad izquierda) se va con la derecha
        der = dict(c, id="c%d" % self._n["clip"], inicio=_r(t), grupo=nuevo_g,
                   fade_in=0.0, efectos=self._copiar_efectos(c.get("efectos", [])), transicion=None)
        if c.get("claves"):
            der["claves"] = copy.deepcopy(c["claves"])       # las claves van en segundos de la fuente: sirven igual en las dos mitades
        if c.get("capa"):
            der["capa"] = copy.deepcopy(c["capa"])           # lo mismo el lugar en la imagen, con sus claves
        if c.get("reversa"):
            # al reves, lo que pasa PRIMERO en la linea de tiempo es el final de la fuente: la mitad izquierda se queda
            # con el tramo de adelante (corte..hasta) y la derecha con el de atras (desde..corte)
            der["hasta"] = corte
            c["desde"] = corte
        else:
            der["desde"] = corte
            c["hasta"] = corte
        c["fade_out"] = 0.0
        c.pop("transicion_salida", None)
        # Cada mitad es mas corta que el clip original: sus fundidos no pueden pasar de su largo nuevo.
        self._acotar_fundidos(c)
        self._acotar_fundidos(der)
        pista["clips"].insert(pista["clips"].index(c) + 1, der)

    def _copiar_efectos(self, lista):
        out = copy.deepcopy(lista)
        for e in out:
            e["id"] = self._nuevo_efecto_id()
        return out

    def _nuevo_efecto_id(self):
        self._n["efecto"] = self._n.get("efecto", 0) + 1
        return "e%d" % self._n["efecto"]

    def _acotar_fundidos(self, c):
        largo = self.largo(c)
        c["fade_in"] = _r(min(c["fade_in"], largo))
        c["fade_out"] = _r(min(c["fade_out"], max(0.0, largo - c["fade_in"])))

    def _dividir_en(self, t, grupo=None):
        """Parte en t todo clip que lo cruce. Devuelve True si partio algo."""
        t = self.ajustar(t, grupo)
        mapa, partio = {}, False
        con_cuadros = {c["grupo"] for p in self.pistas if p["id"] == "V1" for c in p["clips"]}
        for p in self.pistas:
            for c in list(p["clips"]):
                if grupo is not None and c["grupo"] != grupo:
                    continue
                if c["inicio"] + TOL < t < self.fin(c) - TOL:
                    self._partir(p, c, t, mapa, con_cuadros)
                    partio = True
        return partio

    def dividir(self, t, grupo=None):
        """Corta en el segundo t (ajustado al cuadro mas cercano). Corta todas las pistas, o solo el grupo dado."""
        with self._transaccion():
            t = self.ajustar(t, grupo)
            if not (0 + TOL < t < self.duracion() - TOL):
                raise ErrorEdicion("Ahí no hay nada para cortar: está en el borde del video.")
            if not self._dividir_en(t, grupo):
                raise ErrorEdicion("Ahí ya hay un corte.")
            return t

    def borrar_rango(self, t0, t1):
        """Saca el tramo [t0, t1) de TODAS las pistas y cierra el hueco en todas a la vez."""
        with self._transaccion():
            a, b = sorted((float(t0), float(t1)))
            dur = self.duracion()
            a, b = max(a, 0.0), min(b, dur)
            a, b = self.ajustar(a), self.ajustar(b)
            if b - a < TOL:
                raise ErrorEdicion("Elegí un tramo con duración.")
            al_dia = self._palabras_al_dia()
            self._dividir_en(a)
            self._dividir_en(b)
            delta = _r(b - a)
            for p in self.pistas:
                restantes = []
                for c in p["clips"]:
                    if c["inicio"] >= a - TOL and self.fin(c) <= b + TOL:
                        continue                      # estaba adentro del tramo
                    if c["inicio"] >= b - TOL:
                        c["inicio"] = _r(c["inicio"] - delta)
                    restantes.append(c)
                p["clips"] = restantes
            self._podar_pistas()
            if al_dia:
                # las frases se transcribieron con palabras medidas y el montaje no habia cambiado: se corren con el corte y siguen al dia
                self._correr_palabras(a, b)
                self.subtitulos["huella"] = self.huella_linea()
            return {"desde": a, "hasta": b, "duracion": delta}

    def borrar_rangos(self, rangos):
        """Borra VARIOS tramos de una vez (por ejemplo, todos los silencios), cerrando cada hueco, en un solo paso de
        deshacer. Los tramos se dan en segundos de la linea de tiempo de ANTES de empezar; los que se tocan se unen y los
        que quedan en menos de un cuadro se saltean. Devuelve {"tramos", "duracion"} (lo realmente sacado)."""
        with self._transaccion():
            lista = []
            for r in rangos:
                a, b = sorted((float(r[0]), float(r[1])))
                lista.append((a, b))
            if not lista:
                raise ErrorEdicion("No hay tramos para borrar.")
            unidos = []
            for a, b in sorted(lista):
                if unidos and a <= unidos[-1][1] + TOL:
                    unidos[-1] = (unidos[-1][0], max(unidos[-1][1], b))
                else:
                    unidos.append((a, b))
            total, hechos = 0.0, 0
            # de atras para adelante: borrar uno no mueve los que vienen ANTES
            for a, b in reversed(unidos):
                dur = self.duracion()
                a2, b2 = self.ajustar(max(a, 0.0)), self.ajustar(min(b, dur))
                if b2 - a2 < TOL:
                    continue
                total += self.borrar_rango(a, b)["duracion"]
                hechos += 1
            if not hechos:
                raise ErrorEdicion("Esos tramos son más cortos que un cuadro: no hay nada para borrar.")
            return {"tramos": hechos, "duracion": _r(total)}

    def borrar_grupo(self, grupo):
        """Borra un clip con su audio y cierra el hueco. Un video de arriba no deja hueco que cerrar: se saca y nada más."""
        clips = self.clips_del_grupo(grupo)
        if not clips:
            raise ErrorEdicion("Ese clip ya no existe.")
        c = clips[0][1]
        if self._de_arriba(clips):
            self.eliminar_clip(c["id"])
            return {"desde": c["inicio"], "hasta": self.fin(c), "duracion": 0.0}
        if all(p["id"] == "A1" for p, _ in clips) and self._sobre_negro(c):
            # el sonido que quedó solo sobre un tramo en negro: se saca y el negro queda (cerrarlo es otra cosa: cerrar_hueco)
            self._dejar_en_negro(c["inicio"], self.fin(c), "todo", grupo)
            return {"desde": c["inicio"], "hasta": self.fin(c), "duracion": 0.0}
        return self.borrar_rango(c["inicio"], self.fin(c))

    def _sobre_negro(self, c):
        """Si durante todo este clip la pista principal esta en negro (un hueco, o despues de su ultimo clip)."""
        fin_v = self._fin_v1()
        return fin_v is not None and any(a - TOL <= c["inicio"] and self.fin(c) <= b + TOL for a, b in self.huecos() + [(fin_v, math.inf)])

    def dejar_en_negro(self, grupo, que="todo"):
        """Saca un clip de la pista principal y deja su lugar en negro: no corre nada, en ninguna pista. `que`: "todo" (la imagen y su
        audio enlazado) o "imagen" (el sonido sigue). Un audio de la principal que quedo solo se saca igual, y deja silencio.
        Devuelve {"desde", "hasta", "duracion", "al_final"}; `al_final`: era lo ultimo que se veia, asi que ahi no queda negro (la
        pelicula termina antes)."""
        clips = self.clips_del_grupo(grupo)
        if not clips:
            raise ErrorEdicion("Ese clip ya no existe.")
        if self._suelto(clips):
            raise ErrorEdicion("Eso es para los clips de la pista principal: uno de encima, o un audio, se saca con «Borrar» y no corre nada.")
        c = clips[0][1]
        return self._dejar_en_negro(c["inicio"], self.fin(c), que, grupo)

    def dejar_en_negro_rango(self, t0, t1, que="todo"):
        """Lo mismo con el tramo [t0, t1) de la pista principal. La musica y los videos de encima no se tocan."""
        a, b = sorted((float(t0), float(t1)))
        return self._dejar_en_negro(max(a, 0.0), min(b, self.duracion()), que)

    def _dejar_en_negro(self, a, b, que, grupo=None):
        if que not in ("todo", "imagen"):
            raise ErrorEdicion("Se puede sacar todo, o solo la imagen.")
        with self._transaccion():
            a, b = self.ajustar(a), self.ajustar(b)
            if b - a < TOL:
                raise ErrorEdicion("Elegí un tramo con duración.")

            def del_tramo():
                """Los grupos de la principal que estan (al menos en parte) en el tramo."""
                return {c["grupo"] for p in self.pistas if p["id"] in (("V1", "A1") if que == "todo" else ("V1",)) for c in p["clips"]
                        if (grupo is None or c["grupo"] == grupo) and c["inicio"] < b - TOL and self.fin(c) > a + TOL}
            al_dia = bool(self.subtitulos["frases"] or self.subtitulos["palabras"]) and self.subtitulos["huella"] == self.huella_linea()
            for g in sorted(del_tramo()):
                self._dividir_en(a, g)
            for g in sorted(del_tramo()):
                self._dividir_en(b, g)
            sacar = del_tramo()
            if not sacar:
                raise ErrorEdicion("Ahí la pista principal ya está en negro.")
            fin_antes = max((self.fin(c) for p in self.pistas if p["tipo"] == "video" for c in p["clips"]), default=0.0)
            for p in self.pistas:
                if que == "todo" or p["id"] == "V1":
                    p["clips"] = [c for c in p["clips"] if c["grupo"] not in sacar]
            fin_ahora = max((self.fin(c) for p in self.pistas if p["tipo"] == "video" for c in p["clips"]), default=0.0)
            if fin_ahora < TOL:
                raise ErrorEdicion("Es lo único que se ve en la película: si queda en negro no queda nada.")
            if que == "imagen" and fin_ahora < fin_antes - TOL:
                raise ErrorEdicion("Es el final de la película: sin imagen termina ahí, y ese sonido no saldría. Para terminar en negro, "
                                   "poné una foto negra al final.")
            self._podar_pistas()
            if al_dia:                                            # nada se corrio: lo que se dice en el resto sigue en su lugar
                if que == "todo":
                    self._correr_palabras(a, b, cerrar=False)
                self.subtitulos["huella"] = self.huella_linea()
            return {"desde": a, "hasta": b, "duracion": _r(b - a), "al_final": fin_ahora < fin_antes - TOL}

    def cerrar_hueco(self, t):
        """Saca el tramo en negro de la pista principal que esta en el segundo t: lo que sigue se corre, en todas las pistas. La musica que
        habia en ese tramo se corta, como al borrar. No se puede si ahi hay un video de encima o sigue el sonido de la principal: se
        irian con el tramo, y suele ser justo lo que se dejo a proposito."""
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t):
            raise ErrorEdicion("Ese lugar no es válido.")
        hueco = next(((a, b) for a, b in self.huecos() if a - TOL <= t < b - TOL), None)
        if hueco is None:
            raise ErrorEdicion("Ahí no hay un tramo en negro para cerrar.")
        a, b = hueco

        def ocupado(p):
            return any(c["inicio"] < b - TOL and self.fin(c) > a + TOL for c in p["clips"])
        if any(self.es_de_arriba(p) and ocupado(p) for p in self.pistas):
            raise ErrorEdicion("En ese tramo hay un video de encima: si se cierra, se va con él. Corré ese video primero.")
        if any(p["id"] == "A1" and ocupado(p) for p in self.pistas):
            raise ErrorEdicion("En ese tramo sigue el sonido del video: si se cierra, se corta. Sacá ese sonido primero.")
        return self.borrar_rango(a, b)

    def recortar_a(self, t0, t1):
        """Se queda solo con [t0, t1) y borra el resto."""
        with self._transaccion():
            a, b = sorted((float(t0), float(t1)))
            dur = self.duracion()
            if b - a < TOL:
                raise ErrorEdicion("Elegí un tramo con duración.")
            if b < dur - TOL:
                self.borrar_rango(b, dur)
            if a > TOL:
                self.borrar_rango(0.0, a)

    # ------------------------------------------------------- fundidos, volumen

    def fade(self, cid, lado, segundos, curva=None, color=None):
        """Fundido de entrada ('in') o de salida ('out') de un clip. 0 lo quita."""
        with self._transaccion():
            if lado not in ("in", "out"):
                raise ErrorEdicion("El fundido es de entrada o de salida.")
            pista_c, c = self.clip(cid)
            segundos = max(0.0, float(segundos))
            if segundos > 0.0:
                i = pista_c["clips"].index(c)
                sig = pista_c["clips"][i + 1] if i + 1 < len(pista_c["clips"]) else None
                if (lado == "in" and c.get("transicion")) or (lado == "out" and sig is not None and not self.es_de_arriba(pista_c) and sig.get("transicion")
                                                              and abs(self.fin(c) - sig["inicio"]) < TOL):
                    raise ErrorEdicion("Ese borde tiene una transición: ya hace de fundido. Quitala si querés un fundido.")
                if lado == "out" and c.get("transicion_salida"):
                    raise ErrorEdicion("Ese borde tiene una transición: ya hace de fundido. Quitala si querés un fundido.")
            otro = self._usado_en(pista_c, c, "out" if lado == "in" else "in")
            if segundos + otro > self.largo(c) + TOL:
                segundos = max(0.0, self.largo(c) - otro)
            c["fade_" + lado] = _r(segundos)
            if curva:
                if curva not in CURVAS:
                    raise ErrorEdicion("Curva de fundido desconocida.")
                c["curva_" + lado] = curva
            if color:
                if color not in COLORES_FUNDIDO:
                    raise ErrorEdicion("El fundido es a negro o a blanco.")
                c["color_fundido"] = color
            return c["fade_" + lado]

    def fade_grupo(self, grupo, lado, segundos, curva=None, color=None):
        """El mismo fundido en el video y en su audio."""
        with self._transaccion():
            clips = self.clips_del_grupo(grupo)
            if not clips:
                raise ErrorEdicion("Ese clip ya no existe.")
            # un video de encima con una transición de ese lado: el fundido es el de su sonido, que va aparte
            campo = "transicion" if lado == "in" else "transicion_salida"
            solo_sonido = [x for x in clips if not (self.es_de_arriba(x[0]) and x[1].get(campo))]
            return [self.fade(c["id"], lado, segundos, curva, color) for _, c in (solo_sonido or clips)][0]

    def volumen(self, cid, valor):
        with self._transaccion():
            p, c = self.clip(cid)
            if p["tipo"] != "audio":
                raise ErrorEdicion("El volumen es de los clips de audio.")
            valor = float(valor)
            if not 0.0 <= valor <= 4.0:
                raise ErrorEdicion("El volumen va de 0 a 400 %.")
            c["volumen"] = round(valor, 4)

    def aplicar_a_tramo(self, t0, t1, accion, valor=None):
        """Aplica una acción de audio solo al tramo [t0, t1] de la línea de tiempo (las marcas de entrada y salida): parte los clips en
        los dos bordes y cambia los que quedan adentro, en un solo paso de «Deshacer». Acciones:
          silencio          el tramo queda mudo;
          ganancia          sube o baja el volumen del tramo `valor` veces (hasta el máximo de 400 %);
          fundido_entrada   del silencio al volumen del tramo, en línea recta, en todo el tramo;
          fundido_salida    al revés;
          invertir          el tramo suena de atrás para adelante.
        Solo toca audio. Devuelve {"desde", "hasta", "clips"}."""
        with self._transaccion():
            for v in (t0, t1):
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                    raise ErrorEdicion("El tramo tiene que ser dos números.")
            if accion not in ACCIONES_TRAMO:
                raise ErrorEdicion("Esa acción no se puede aplicar a un tramo.")
            if accion == "ganancia" and (isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor) or not 0.0 < valor <= 1000.0):
                raise ErrorEdicion("La ganancia tiene que ser un número mayor que cero.")
            a, b = sorted((float(t0), float(t1)))
            a, b = max(a, 0.0), min(b, self.duracion())
            a, b = self.ajustar(a), self.ajustar(b)
            if b - a < TOL:
                raise ErrorEdicion("Elegí un tramo con duración.")
            self._dividir_en(a)
            self._dividir_en(b)
            clips = [c for p in self.pistas if p["tipo"] == "audio" for c in p["clips"] if c["inicio"] >= a - TOL and self.fin(c) <= b + TOL]
            if not clips:
                raise ErrorEdicion("En ese tramo no hay audio.")
            if accion == "silencio":
                for c in clips:
                    c["volumen"] = 0.0
                    self._sin_claves_de_volumen(c)
            elif accion == "ganancia":
                for c in clips:
                    nuevo = c["volumen"] * valor
                    claves = (c.get("claves") or {}).get("volumen")
                    if nuevo > 4.0 + 1e-9 or (claves and max(k[1] for k in claves) * valor > 4.0 + 1e-9):
                        raise ErrorEdicion("Eso sube el volumen por encima del máximo (400 %): probá con menos.")
                    c["volumen"] = round(nuevo, 4)
                    if claves:
                        c["claves"]["volumen"] = [[k[0], round(k[1] * valor, 4)] + list(k[2:]) for k in claves]     # la curva queda
            elif accion in ("fundido_entrada", "fundido_salida"):
                for c in clips:
                    if (c.get("claves") or {}).get("volumen"):
                        raise ErrorEdicion("Ese tramo ya tiene el volumen animado con claves: sacalas antes para hacer el fundido.")
                for c in clips:
                    base = c["volumen"]
                    for t in (c["inicio"], self.fin(c)):
                        f = (min(max(t, a), b) - a) / (b - a)
                        self.clave_poner(c["id"], None, "volumen", t, round(base * (f if accion == "fundido_entrada" else 1.0 - f), 4))
            else:                                                     # invertir
                for g in sorted({c["grupo"] for c in clips}):
                    self.reversa(g, True)
            return {"desde": a, "hasta": b, "clips": len(clips)}

    @staticmethod
    def _sin_claves_de_volumen(c):
        claves = c.get("claves")
        if claves:
            claves.pop("volumen", None)
            if not claves:
                c.pop("claves", None)

    def silenciar(self, pid, si=True):
        with self._transaccion():
            p = self.pista(pid)
            if p["tipo"] != "audio":
                raise ErrorEdicion("Solo se silencian las pistas de audio.")
            p["silenciada"] = bool(si)

    def cambiar_pista_audio(self, cid, n):
        """Elegir cual de las pistas de audio del archivo suena (por si trae varias)."""
        with self._transaccion():
            p, c = self.clip(cid)
            if p["tipo"] != "audio":
                raise ErrorEdicion("Eso no es un clip de audio.")
            if not 0 <= int(n) < max(1, self.fuentes[c["fuente"]]["pistas_audio"]):
                raise ErrorEdicion("Ese archivo no tiene esa pista de audio.")
            c["pista_audio"] = int(n)

    # ------------------------------------------------------------- efectos

    def _clip_con_efectos(self, cid):
        p, c = self.clip(cid)
        c.setdefault("efectos", [])
        return p, c

    def _efecto(self, c, eid):
        for e in c["efectos"]:
            if e["id"] == eid:
                return e
        raise ErrorEdicion("Ese efecto ya no está.")

    def agregar_efecto(self, cid, tipo, params=None):
        """Agrega un efecto al final de la lista del clip. Un efecto de video solo va en un clip de video, y uno de
        audio en un clip de audio. Devuelve el id del efecto."""
        with self._transaccion():
            p, c = self._clip_con_efectos(cid)
            try:
                if _fx.categoria(tipo) != p["tipo"]:
                    raise ErrorEdicion("Un efecto de %s no se puede poner en un clip de %s."
                                       % (_fx.categoria(tipo), p["tipo"]))
                valores = _fx.limpiar_params(tipo, params or {}, comprobar_archivos=True)
            except _fx.ErrorEfecto as e:
                raise ErrorEdicion(str(e))
            self._comprobar_objeto(c, valores)
            e = {"id": self._nuevo_efecto_id(), "tipo": tipo, "activo": True, "params": valores}
            c["efectos"].append(e)
            return e["id"]

    def quitar_efecto(self, cid, eid):
        with self._transaccion():
            _, c = self._clip_con_efectos(cid)
            c["efectos"].remove(self._efecto(c, eid))

    def cambiar_efecto(self, cid, eid, params):
        """Cambia algunos valores de un efecto (un dict parcial: solo lo que cambia)."""
        with self._transaccion():
            _, c = self._clip_con_efectos(cid)
            e = self._efecto(c, eid)
            try:
                e["params"] = _fx.limpiar_params(e["tipo"], params, base=e["params"], comprobar_archivos=True)
            except _fx.ErrorEfecto as err:
                raise ErrorEdicion(str(err))
            self._comprobar_objeto(c, e["params"])

    def _comprobar_objeto(self, c, valores):
        """Un efecto que usa un objeto seguido (fase 19) tiene que apuntar a uno que exista y que sea del video del clip."""
        oid = valores.get("objeto")
        if not oid:
            return
        o = self.objetos.get(oid)
        if o is None:
            raise ErrorEdicion("Ese objeto ya no está: elegí otro o marcá uno nuevo.")
        if o["fuente"] != c["fuente"]:
            raise ErrorEdicion("Ese objeto se marcó en otro video: elegí uno de este clip.")

    def activar_efecto(self, cid, eid, si=True):
        """Prende o apaga un efecto sin perder sus valores."""
        with self._transaccion():
            _, c = self._clip_con_efectos(cid)
            self._efecto(c, eid)["activo"] = bool(si)

    def mover_efecto(self, cid, eid, desplazamiento):
        """Sube (-1) o baja (+1) un efecto en la lista: el orden cambia el resultado."""
        with self._transaccion():
            _, c = self._clip_con_efectos(cid)
            e = self._efecto(c, eid)
            i = c["efectos"].index(e)
            j = i + int(desplazamiento)
            if not 0 <= j < len(c["efectos"]):
                raise ErrorEdicion("Ya está en el extremo de la lista.")
            c["efectos"][i], c["efectos"][j] = c["efectos"][j], c["efectos"][i]

    # ------------------------------------------------------------ claves (keyframes)

    def _dueno_de_claves(self, p, c, eid):
        """De quién son las claves que se piden: un efecto del clip (su id), el lugar en la imagen de un clip de arriba (CAPA) o
        el clip mismo (sin id: el volumen de un clip de audio). Los dos primeros tienen la misma forma: `params` y `claves`."""
        if eid == CAPA:
            if not self.es_de_arriba(p) or "capa" not in c:
                raise ErrorEdicion("El lugar en la imagen es de los clips que están encima de otro video.")
            return c["capa"]
        return self._efecto(c, eid) if eid else c

    def _lugar_clave(self, cid, eid, param):
        """(clip, dict de claves donde va el parámetro, spec del parámetro, dueño del dict) para poner o quitar claves."""
        p, c = self._clip_con_efectos(cid)
        if eid:
            e = self._dueno_de_claves(p, c, eid)
            spec = _fx.animables(CAPA if eid == CAPA else e["tipo"]).get(param)
            if spec is None:
                raise ErrorEdicion("Ese ajuste no se puede animar.")
            return c, e, spec
        if param != "volumen":
            raise ErrorEdicion("Ese ajuste no se puede animar.")
        if p["tipo"] != "audio":
            raise ErrorEdicion("El volumen es de los clips de audio.")
        return c, c, {"id": "volumen", "min": 0.0, "max": 4.0, "defecto": 1.0}

    def _segundo_de_clave(self, c, t):
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t):
            raise ErrorEdicion("El lugar de la clave no es válido.")
        if not c["inicio"] - TOL <= t <= self.fin(c) + TOL:
            raise ErrorEdicion("La clave tiene que caer dentro del clip.")
        return self.a_fuente(c, min(max(float(t), c["inicio"]), self.fin(c)))

    def clave_poner(self, cid, eid, param, t, valor, curva=None):
        """Pone una clave (keyframe) en el segundo t de la LINEA DE TIEMPO: el ajuste `param` vale `valor` ahí. eid: el efecto
        (o vacío para el volumen del clip de audio). Si ya había una clave en ese lugar, le cambia el valor.
        curva: cómo va el valor desde esta clave hasta la siguiente (una de motor/claves.CURVAS); None deja la que tenía.
        Se guarda en segundos de la fuente (ver motor/claves.py). Devuelve la lista de claves del ajuste."""
        with self._transaccion():
            c, dueno, spec = self._lugar_clave(cid, eid, param)
            if curva is not None and (not isinstance(curva, str) or curva not in _cl.CURVAS):
                raise ErrorEdicion("Una clave tiene una curva que no existe.")
            if eid == CAPA and param != "opacidad" and dueno["params"].get("modo") != "recuadro":
                raise ErrorEdicion("Para animar el lugar o el tamaño, elegí antes «En un recuadro».")
            if eid and param in ("x", "y") and dueno["params"].get("posicion") != "libre":
                if eid == CAPA:
                    raise ErrorEdicion("Para mover el recuadro con claves, elegí antes la posición «Donde la deje con el mouse».")
                raise ErrorEdicion("Para mover el logo con claves, elegí antes la posición «Donde la deje con el mouse».")
            if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
                raise ErrorEdicion("El valor de la clave tiene que ser un número.")
            if not spec["min"] - 1e-9 <= valor <= spec["max"] + 1e-9:
                raise ErrorEdicion("El valor va de %s a %s." % (_fx._coma(spec["min"]), _fx._coma(spec["max"])))
            valor = round(float(valor), 4) if isinstance(spec["defecto"], float) else int(round(valor))
            ts = self._segundo_de_clave(c, t)
            claves = dueno.setdefault("claves", {})
            lista = _cl.poner(claves.get(param), ts, valor, curva)
            if len(lista) > _cl.MAX_CLAVES:
                raise ErrorEdicion("Ya hay demasiadas claves en ese ajuste (hasta %d)." % _cl.MAX_CLAVES)
            claves[param] = lista
            return [list(x) for x in lista]

    def clave_curva(self, cid, eid, param, t, curva):
        """Cambia la curva de la clave más cercana al segundo t de la línea de tiempo: cómo va el valor desde ella hasta la
        siguiente. `curva` es una de motor/claves.CURVAS («recta» es la de siempre). Un paso de «Deshacer». Devuelve la lista."""
        with self._transaccion():
            c, dueno, _ = self._lugar_clave(cid, eid, param)
            if not isinstance(curva, str) or curva not in _cl.CURVAS:
                raise ErrorEdicion("Una clave tiene una curva que no existe.")
            lista = (dueno.get("claves") or {}).get(param)
            ts = self._segundo_de_clave(c, t)
            if not lista or _cl.quitar(lista, ts, cerca=0.02 * c.get("velocidad", 1.0) + 1e-6) is None:
                raise ErrorEdicion("Ahí no hay ninguna clave.")
            i = min(range(len(lista)), key=lambda k: abs(lista[k][0] - ts))
            if _cl.curva_de(lista[i]) == curva:
                raise ErrorEdicion("Esa clave ya tiene esa curva.")
            nueva = [list(k) for k in lista]
            nueva[i] = nueva[i][:2] + ([curva] if curva != "recta" else [])
            dueno["claves"][param] = nueva
            return [list(x) for x in nueva]

    def claves_poner(self, cid, eid, t, valores):
        """Varias claves en el mismo lugar y en un solo paso de «Deshacer» (al soltar el logo en el visor: x e y juntas).
        valores: {param: valor}. Si uno de los ajustes todavía no tiene claves y otro sí (se animó x y se arrastra el logo, que
        también cambia y), antes se le pone una clave con su valor fijo donde empieza la animación del otro: así lo que ya
        estaba hasta ahí no cambia."""
        if not isinstance(valores, dict) or not valores:
            raise ErrorEdicion("No hay valores para las claves.")
        with self._transaccion():
            p, c = self._clip_con_efectos(cid)
            dueno = self._dueno_de_claves(p, c, eid)
            existentes = dueno.get("claves") or {}
            primeras = [existentes[k][0][0] for k in valores if existentes.get(k)]
            if primeras:
                s0 = min(primeras)
                for k in valores:
                    if not existentes.get(k):
                        fijo = dueno["params"].get(k) if eid else c["volumen"]
                        if fijo is not None and abs(s0 - self._segundo_de_clave(c, t)) >= _cl.JUNTAR:
                            self.clave_poner(cid, eid, k, min(max(self.a_linea(c, s0), c["inicio"]), self.fin(c)), fijo)
            for k, v in valores.items():
                self.clave_poner(cid, eid, k, t, v)

    def clave_quitar(self, cid, eid, param, t):
        """Quita la clave más cercana al segundo t de la línea de tiempo (a menos de medio cuadro de 25 fps de la fuente)."""
        with self._transaccion():
            c, dueno, _ = self._lugar_clave(cid, eid, param)
            ts = self._segundo_de_clave(c, t)
            lista = _cl.quitar((dueno.get("claves") or {}).get(param), ts, cerca=0.02 * c.get("velocidad", 1.0) + 1e-6)
            if lista is None:
                raise ErrorEdicion("Ahí no hay ninguna clave.")
            if lista:
                dueno["claves"][param] = lista
            else:
                del dueno["claves"][param]
            if not dueno["claves"]:
                del dueno["claves"]

    def clave_mover(self, cid, eid, param, t, t_nuevo):
        """Lleva la clave más cercana al segundo t de la línea de tiempo al segundo t_nuevo (los dos dentro del clip), con el
        mismo valor: es arrastrar el rombo en el carril de claves (fase 20). Un paso de «Deshacer». Devuelve la lista."""
        with self._transaccion():
            c, dueno, _ = self._lugar_clave(cid, eid, param)
            lista = (dueno.get("claves") or {}).get(param)
            ts = self._segundo_de_clave(c, t)
            sin = _cl.quitar(lista, ts, cerca=0.02 * c.get("velocidad", 1.0) + 1e-6)
            if sin is None:
                raise ErrorEdicion("Ahí no hay ninguna clave.")
            i = min(range(len(lista)), key=lambda k: abs(lista[k][0] - ts))
            tn = round(self._segundo_de_clave(c, t_nuevo), 4)
            if any(abs(p[0] - tn) < _cl.JUNTAR for p in sin):
                raise ErrorEdicion("Ahí ya hay otra clave de ese ajuste.")
            nueva = sorted(sin + [[tn] + list(lista[i][1:])], key=lambda p: p[0])      # con su valor y su curva
            dueno["claves"][param] = nueva
            return [list(x) for x in nueva]

    def claves_borrar(self, cid, eid, param=None):
        """Saca todas las claves de un ajuste (o de todo el efecto / el volumen, si param es None): vuelve al valor fijo."""
        with self._transaccion():
            if param is None:
                p, c = self._clip_con_efectos(cid)
                dueno = self._dueno_de_claves(p, c, eid)
                if not dueno.get("claves"):
                    raise ErrorEdicion("No tiene claves.")
                del dueno["claves"]
                return
            _, dueno, _ = self._lugar_clave(cid, eid, param)
            if not (dueno.get("claves") or {}).get(param):
                raise ErrorEdicion("Ese ajuste no tiene claves.")
            del dueno["claves"][param]
            if not dueno["claves"]:
                del dueno["claves"]

    def valor_animado(self, cid, eid, param, t):
        """El valor del ajuste en el segundo t de la línea de tiempo (interpolado entre las claves, o el fijo)."""
        c, dueno, spec = self._lugar_clave(cid, eid, param)
        fijo = dueno["params"].get(param) if eid else c["volumen"]
        return _cl.valor_en((dueno.get("claves") or {}).get(param), self.a_fuente(c, t), fijo, spec["min"], spec["max"])

    # ------------------------------------------------------------ el lugar en la imagen de un clip de arriba

    def capa_cambiar(self, cid, valores):
        """Cambia el lugar en la imagen de un clip de una pista de arriba (un dict parcial: solo lo que cambia; los ajustes son los
        de motor/efectos.CAPA). Las claves se ponen con clave_poner y las demás, con CAPA en el lugar del id del efecto."""
        with self._transaccion():
            p, c = self.clip(cid)
            capa = self._dueno_de_claves(p, c, CAPA)
            try:
                capa["params"] = _fx.limpiar_params(CAPA, valores, base=capa["params"])
            except _fx.ErrorEfecto as err:
                raise ErrorEdicion(str(err))

    # ------------------------------------------------------------ objetos seguidos (fase 19)

    def objeto_poner(self, fuente, marca, pista, tasa, nombre=None):
        """Guarda un objeto ya seguido (motor/objetos.py hace el trabajo pesado; esto solo lo anota, en un paso de «Deshacer»).
        marca: {"s", "puntos": [[x, y, positivo]]} (fracciones del cuadro); pista: [[s, x0, y0, x1, y1] | [s]] en segundos de la
        fuente. Devuelve el id."""
        from motor import objetos as _obj
        with self._transaccion():
            if fuente not in self.fuentes or self.fuentes[fuente]["tipo"] != "video":
                raise ErrorEdicion("Ese video no está en el proyecto.")
            try:
                pista = _obj.limpiar_pista(pista)
            except _obj.ErrorObjetos as e:
                raise ErrorEdicion(str(e))
            if not any(len(p) == 5 for p in pista):
                raise ErrorEdicion("El objeto no aparece en ningún cuadro: probá marcarlo de nuevo.")
            if (not isinstance(marca, dict) or not isinstance(marca.get("puntos"), list) or not marca["puntos"]
                    or isinstance(marca.get("s"), bool) or not isinstance(marca.get("s"), (int, float))):
                raise ErrorEdicion("La marca del objeto no es válida.")
            if tasa not in _obj.TASAS:
                raise ErrorEdicion("Esa cantidad de cuadros por segundo no se puede elegir.")
            self._n["objeto"] = self._n.get("objeto", 0) + 1
            oid = "o%d" % self._n["objeto"]
            if not isinstance(nombre, str) or not nombre.strip():
                nombre = "Objeto %d" % self._n["objeto"]
            self.objetos[oid] = {"id": oid, "nombre": nombre.strip()[:60], "fuente": fuente, "tasa": tasa,
                                 "marca": {"s": round(float(marca["s"]), 4),
                                           "puntos": [[round(float(x), 5), round(float(y), 5), bool(b)] for x, y, b in marca["puntos"]][:20]},
                                 "pista": pista}
            return oid

    def objeto_nombre(self, oid, nombre):
        with self._transaccion():
            if oid not in self.objetos:
                raise ErrorEdicion("Ese objeto ya no está.")
            if not isinstance(nombre, str) or not nombre.strip():
                raise ErrorEdicion("Escribí un nombre.")
            self.objetos[oid]["nombre"] = nombre.strip()[:60]

    def objeto_quitar(self, oid):
        """Saca el objeto y los efectos que lo usan (si no, quedarían apuntando a algo que no existe)."""
        with self._transaccion():
            if oid not in self.objetos:
                raise ErrorEdicion("Ese objeto ya no está.")
            del self.objetos[oid]
            for p in self.pistas:
                for c in p["clips"]:
                    c["efectos"] = [e for e in c.get("efectos", []) if e["params"].get("objeto") != oid]

    def objeto_pegar_logo(self, cid, eid, oid, aspecto_cuadro, aspecto_logo):
        """«Pegar a un objeto»: el logo o la animación (efecto superponer o animacion `eid` del clip `cid`) sigue al objeto
        `oid` con claves de lugar (x e y), una por cuadro analizado del objeto dentro del clip, en un solo paso de «Deshacer».
        Las claves de lugar que hubiera se reemplazan. aspecto_cuadro: ancho/alto de la imagen del video tal como se ve (antes
        de sus efectos); aspecto_logo: ancho/alto de la imagen del logo o del lienzo de la animación. El centro del logo va al
        centro del objeto (lo que no entra, al borde). Donde el objeto no se ve, el logo se queda donde estaba. Devuelve
        cuántas claves puso."""
        for v in (aspecto_cuadro, aspecto_logo):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0.05 <= v <= 20:
                raise ErrorEdicion("No pude medir la imagen del logo o del video.")
        with self._transaccion():
            _, c = self._clip_con_efectos(cid)
            e = self._efecto(c, eid)
            if e["tipo"] not in ("superponer", "animacion"):       # los dos se ubican igual: lugar (x, y) y tamaño
                raise ErrorEdicion("Solo un logo o una animación se pueden pegar a un objeto.")
            o = self.objetos.get(oid)
            if o is None:
                raise ErrorEdicion("Ese objeto ya no está.")
            if o["fuente"] != c["fuente"]:
                raise ErrorEdicion("Ese objeto se marcó en otro video: elegí uno de este clip.")
            # la caja se marcó sobre la fuente; el logo va sobre la imagen ya girada o recortada por los efectos 'antes'
            antes = [x for x in c.get("efectos", []) if x.get("activo", True) and _fx.categoria(x["tipo"]) == "video"
                     and _fx.etapa(x["tipo"]) == "antes"]
            w, h = 1000.0 * aspecto_cuadro, 1000.0
            for x in antes:
                w, h = _fx.dims_tras(x["tipo"], x["params"], w, h)
            asp = w / float(h)
            lo, hi = min(c["desde"], c["hasta"]), max(c["desde"], c["hasta"])
            muestras = [q for q in o["pista"] if len(q) == 5 and lo - 1e-6 <= q[0] <= hi + 1e-6]
            if not muestras:
                raise ErrorEdicion("El objeto no aparece en este clip.")
            if len(muestras) > _cl.MAX_CLAVES:
                paso = len(muestras) / float(_cl.MAX_CLAVES)
                muestras = [muestras[min(len(muestras) - 1, int(i * paso))] for i in range(_cl.MAX_CLAVES)]
            tam_claves = (e.get("claves") or {}).get("tamano")
            tam_spec = _fx.animables(e["tipo"])["tamano"]
            xs, ys = [], []
            for q in muestras:
                caja = list(q[1:])
                for x in antes:
                    caja = _fx.caja_tras(x["tipo"], x["params"], caja)
                cx, cy = (caja[0] + caja[2]) / 2.0, (caja[1] + caja[3]) / 2.0
                wf = float(_cl.valor_en(tam_claves, q[0], e["params"].get("tamano", tam_spec["defecto"]), tam_spec["min"], tam_spec["max"])) / 100.0
                hf = wf * asp / aspecto_logo
                vx = 50.0 if wf >= 0.999 else (cx - wf / 2.0) / (1.0 - wf) * 100.0
                vy = 50.0 if hf >= 0.999 else (cy - hf / 2.0) / (1.0 - hf) * 100.0
                xs.append([round(q[0], 4), round(min(100.0, max(0.0, vx)), 4)])
                ys.append([round(q[0], 4), round(min(100.0, max(0.0, vy)), 4)])
            e["params"]["posicion"] = "libre"
            claves = e.setdefault("claves", {})
            claves["x"] = _cl.limpiar(xs, 0.0, 100.0)
            claves["y"] = _cl.limpiar(ys, 0.0, 100.0)
            return len(xs)

    def objeto_pegar_capa(self, cid, oid, aspecto_cuadro, aspecto_capa):
        """«Pegar a un objeto» para un video de arriba: su recuadro sigue al objeto `oid`, que es DEL VIDEO DE ABAJO (se marcó
        sobre un archivo de la pista principal), con claves de lugar (x e y) en un solo paso de «Deshacer». Las claves de lugar
        que hubiera se reemplazan, y el clip pasa a verse en un recuadro que se ubica a mano.
        El objeto está medido en segundos de SU archivo y las claves del recuadro van en segundos del archivo del clip de
        arriba: cada muestra pasa por la línea de tiempo (a_linea del clip de abajo, a_fuente del de arriba). Solo cuentan los
        tramos donde el clip de arriba está sobre un clip principal de ese archivo.
        aspecto_cuadro: ancho/alto de la imagen del video de abajo tal como se ve (antes de sus efectos); aspecto_capa: lo mismo
        del video de arriba. El centro del recuadro va al centro del objeto (lo que no entra, al borde). Devuelve cuántas claves puso."""
        for v in (aspecto_cuadro, aspecto_capa):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0.05 <= v <= 20:
                raise ErrorEdicion("No pude medir la imagen de alguno de los dos videos.")
        with self._transaccion():
            p, c = self.clip(cid)
            capa = self._dueno_de_claves(p, c, CAPA)
            o = self.objetos.get(oid)
            if o is None:
                raise ErrorEdicion("Ese objeto ya no está.")

            def antes_de(clip):
                return [x for x in clip.get("efectos", []) if x.get("activo", True) and _fx.categoria(x["tipo"]) == "video"
                        and _fx.etapa(x["tipo"]) == "antes"]

            # la forma del recuadro: la imagen del clip de arriba ya girada o recortada por sus efectos «antes»
            w, h = 1000.0 * aspecto_capa, 1000.0
            for x in antes_de(c):
                w, h = _fx.dims_tras(x["tipo"], x["params"], w, h)
            forma = w / float(h)
            ini, fin = c["inicio"], self.fin(c)
            tam_claves = (capa.get("claves") or {}).get("tamano")
            tam_spec = _fx.animables(CAPA)["tamano"]
            puntos = {}
            for abajo in self.pista("V1")["clips"] if any(x["id"] == "V1" for x in self.pistas) else []:
                if abajo["fuente"] != o["fuente"] or abajo["inicio"] >= fin - TOL or self.fin(abajo) <= ini + TOL:
                    continue
                antes = antes_de(abajo)
                w, h = 1000.0 * aspecto_cuadro, 1000.0
                for x in antes:
                    w, h = _fx.dims_tras(x["tipo"], x["params"], w, h)
                asp = w / float(h)
                lo, hi = min(abajo["desde"], abajo["hasta"]), max(abajo["desde"], abajo["hasta"])
                for q in o["pista"]:
                    if len(q) != 5 or not lo - 1e-6 <= q[0] <= hi + 1e-6:
                        continue
                    t = self.a_linea(abajo, min(max(q[0], lo), hi))
                    if not ini - TOL <= t <= fin + TOL:
                        continue
                    s = self.a_fuente(c, min(max(t, ini), fin))
                    caja = list(q[1:])
                    for x in antes:
                        caja = _fx.caja_tras(x["tipo"], x["params"], caja)
                    cx, cy = (caja[0] + caja[2]) / 2.0, (caja[1] + caja[3]) / 2.0
                    wf, hf = _fx.fraccion_capa(_cl.valor_en(tam_claves, s, capa["params"]["tamano"], tam_spec["min"], tam_spec["max"]), asp, forma)
                    vx = 50.0 if wf >= 0.999 else (cx - wf / 2.0) / (1.0 - wf) * 100.0
                    vy = 50.0 if hf >= 0.999 else (cy - hf / 2.0) / (1.0 - hf) * 100.0
                    puntos[round(s, 4)] = (round(min(100.0, max(0.0, vx)), 4), round(min(100.0, max(0.0, vy)), 4))
            if not puntos:
                raise ErrorEdicion("Ese objeto no aparece debajo de este clip: tiene que estar marcado en el video que queda abajo.")
            orden = []
            for s in sorted(puntos):                            # dos muestras casi en el mismo instante: queda la primera
                if not orden or s - orden[-1] >= 2 * _cl.JUNTAR:
                    orden.append(s)
            if len(orden) > _cl.MAX_CLAVES:
                paso = len(orden) / float(_cl.MAX_CLAVES)
                orden = [orden[min(len(orden) - 1, int(i * paso))] for i in range(_cl.MAX_CLAVES)]
            capa["params"] = dict(capa["params"], modo="recuadro", posicion="libre")
            claves = capa.setdefault("claves", {})
            claves["x"] = _cl.limpiar([[s, puntos[s][0]] for s in orden], 0.0, 100.0)
            claves["y"] = _cl.limpiar([[s, puntos[s][1]] for s in orden], 0.0, 100.0)
            return len(claves["x"])

    # ------------------------------------------------------------ tiempo

    def _correr(self, desde_t, delta, excepto, sueltos=True):
        """Corre `delta` segundos los clips de todas las pistas que empiezan en `desde_t` o despues, menos los de los grupos en
        `excepto`. Es lo que pasa en una linea de tiempo cuando un clip se hace mas largo o mas corto. Los audios sueltos hacen lo que
        diga su ancla: los fijos no se mueven, y los que van con el video se cortan en `desde_t` si lo cruzan. `sueltos`=False: los
        audios sueltos no se tocan (se acomodan aparte)."""
        con_video, fijos = self._audios_sueltos(aun_vacia=not sueltos)
        if sueltos and con_video - excepto:
            self._cortar_sueltos([desde_t], con_video - excepto)
            con_video, fijos = self._audios_sueltos()
        for p in self.pistas:
            for c in p["clips"]:
                if c["grupo"] in excepto or c["grupo"] in fijos or (c["grupo"] in con_video and not sueltos):
                    continue
                if (self._medio(c) if c["grupo"] in con_video else c["inicio"]) >= desde_t - TOL:
                    c["inicio"] = _r(max(0.0, c["inicio"] + delta))

    def _medio(self, c):
        """El segundo del medio de un audio: dice a qué clip acompaña cuando asoma un poco sobre el de al lado."""
        return (c["inicio"] + self.fin(c)) / 2.0

    def _audios_sueltos(self, aun_vacia=False):
        """Los grupos que son solo audio, sin imagen: (los que van con el video, los fijos). Sin nada en la pista principal no hay
        con qué ir: los dos vacíos. `aun_vacia`: en medio de un cambio de lugar, cuando el único clip está sacado, cuentan igual."""
        if not aun_vacia and not any(p["id"] == "V1" and p["clips"] for p in self.pistas):
            return set(), set()
        con_imagen = {c["grupo"] for p in self.pistas if p["tipo"] == "video" for c in p["clips"]}
        con_video, fijos = set(), set()
        for p in self.pistas:
            for c in p["clips"]:
                if c["grupo"] not in con_imagen:
                    (fijos if c.get("ancla") == "fijo" else con_video).add(c["grupo"])
        return con_video - fijos, fijos

    def _ancla_para(self, a, b):
        """El ancla con la que arranca un audio al que nadie le eligió una: va con el video si entra en el clip (o el tramo en negro)
        sobre el que empieza; queda fijo si pasa por varios, o si acompaña a toda la película (la música de fondo). [a, b): dónde suena."""
        v1 = next((p["clips"] for p in self.pistas if p["id"] == "V1"), [])
        if not v1:
            return "fijo"
        fin_v = self._fin_v1()
        if a <= HUECO_MINIMO and b >= fin_v - COLGADO_MAX:
            return "fijo"
        bordes = sorted({x for v in v1 for x in (v["inicio"], self.fin(v))})
        techo = next((x for x in bordes if x > a + HUECO_MINIMO), math.inf)
        return "video" if b <= techo + COLGADO_MAX else "fijo"

    def anclar_audio(self, cid, ancla):
        """Elige si un audio suelto va con el video ("video") o queda fijo en la película ("fijo"). Vale también para los pedazos
        pegados del mismo archivo (una música cortada). Devuelve cuántos clips cambió. No mueve nada."""
        if ancla not in ANCLAS:
            raise ErrorEdicion("Un audio va con el video o queda fijo.")
        with self._transaccion():
            p, c = self.clip(cid)
            if p["tipo"] != "audio" or any(q["tipo"] == "video" for q, _ in self.clips_del_grupo(c["grupo"])):
                raise ErrorEdicion("Ese sonido está enlazado a su video: usá «Separar audio» primero.")
            con_imagen = {x["grupo"] for q in self.pistas if q["tipo"] == "video" for x in q["clips"]}
            clips = sorted(p["clips"], key=lambda x: x["inicio"])
            i = j = next(k for k, x in enumerate(clips) if x is c)

            def seguidos(x, y):
                return x["fuente"] == y["fuente"] and abs(self.fin(x) - y["inicio"]) < HUECO_MINIMO and not {x["grupo"], y["grupo"]} & con_imagen
            while i > 0 and seguidos(clips[i - 1], clips[i]):
                i -= 1
            while j + 1 < len(clips) and seguidos(clips[j], clips[j + 1]):
                j += 1
            for x in clips[i:j + 1]:
                x["ancla"] = ancla
            return j - i + 1

    def _ubicar(self, c, inicio, piso=0.0):
        """Lleva un audio a `inicio`. Si quedaría antes de `piso`, pierde ese principio en vez de correrse: lo demás sigue justo
        donde va con la imagen."""
        sobra = piso - inicio
        if sobra > TOL and sobra < self.largo(c) - TOL:
            pedazo = sobra * c.get("velocidad", 1.0)
            if c.get("reversa"):
                c["hasta"] = _r(c["hasta"] - pedazo)
            else:
                c["desde"] = _r(c["desde"] + pedazo)
            self._acotar_fundidos(c)
        c["inicio"] = _r(max(piso, inicio))

    def _tramos_v1(self):
        return [(c["inicio"], self.fin(c)) for p in self.pistas if p["id"] == "V1" for c in p["clips"]]

    def _cortar_sueltos(self, tiempos, grupos, colgado=COLGADO_MAX, tramos=None):
        """Corta los audios de `grupos` en cada uno de `tiempos` que crucen. Uno que apenas asoma del otro lado (menos de `colgado`)
        no se corta: es la cola de un sonido, y va entero con el clip donde tiene la mayor parte. Pero si lo que asoma tiene debajo un
        clip entero (uno muy corto), es el sonido de ese clip y sí se corta. `tramos`: donde estaban los clips de la principal ANTES
        del cambio, si ya se movieron."""
        tramos = self._tramos_v1() if tramos is None else tramos
        ts = sorted(set(tiempos))
        for x, y in zip(ts, ts[1:]):
            if y - x > TOL:
                colgado = min(colgado, (y - x) / 2.0)
        for p in self.pistas:
            if p["tipo"] != "audio":
                continue
            for c in [c for c in p["clips"] if c["grupo"] in grupos]:
                a, b = c["inicio"], self.fin(c)
                for t in reversed(ts):                             # de atrás para adelante: `c` sigue siendo la mitad izquierda
                    if t - a < TOL or b - t < TOL:
                        continue
                    if all(largo > colgado + TOL or any(x >= desde - TOL and y <= hasta + TOL for x, y in tramos)
                           for largo, desde, hasta in ((t - a, a, t), (b - t, t, b))):
                        self._partir(p, c, t, {}, set())

    def _acompanar_borde(self, a, b, delta, lado, tramos):
        """Los audios que van con el video, después de que el clip principal que ocupaba [a, b) cambió `delta` segundos por ese lado.
        Al alargarse, se abre el lugar. Al acortarse, un audio que acompaña al clip entero (la grabación de un micrófono aparte) pierde
        el mismo pedazo que el video; uno que no (un efecto, una frase) queda entero."""
        if delta >= 0:
            t = b if lado == "fin" else a
            self._cortar_sueltos([t], self._audios_sueltos()[0], tramos=tramos)
            for _, c in self._con_el_video():
                if self._medio(c) >= t - TOL:
                    c["inicio"] = _r(c["inicio"] + delta)
            return
        x, y = (b + delta, b) if lado == "fin" else (a, a - delta)       # lo que se sacó
        enteros = self._enteros(a, b)
        antes = {c["id"] for _, c in self._con_el_video() if c["grupo"] not in enteros}
        self._cortar_sueltos([x, y], enteros, 0.0)
        for p, c in self._con_el_video():
            if c["id"] not in antes and x - TOL <= c["inicio"] and self.fin(c) <= y + TOL:
                p["clips"].remove(c)                               # el pedazo que se fue con el video
            elif self._medio(c) >= y - TOL:
                self._ubicar(c, c["inicio"] + delta, min(c["inicio"], a))

    def _enteros(self, a, b):
        """Los audios que van con el video y acompañan al clip de [a, b) de punta a punta (o casi)."""
        return {c["grupo"] for _, c in self._con_el_video() if self._es_entero(c, a, b)}

    def _es_entero(self, c, a, b):
        colgado = min(COLGADO_MAX, (b - a) / 4.0)
        return c["inicio"] <= a + colgado and self.fin(c) >= b - colgado

    def _con_el_video(self):
        """[(pista, clip)] de los audios sueltos que van con el video."""
        grupos = self._audios_sueltos()[0]
        return [(p, c) for p in self.pistas if p["tipo"] == "audio" for c in p["clips"] if c["grupo"] in grupos]

    def _despejar(self):
        """Si después de un cambio de tiempo un audio suelto quedó encima de otro sonido en su pista, pasa a otra pista de audio con los
        mismos ajustes (silenciada, «bajar cuando habla»): suenan los dos y la operación se puede hacer igual."""
        con_video, fijos = self._audios_sueltos()
        sueltos = con_video | fijos
        con_imagen = {c["grupo"] for p in self.pistas if p["tipo"] == "video" for c in p["clips"]}

        def ajustes(p):
            return bool(p.get("silenciada")), p.get("ducking") or None

        def libre(p, c):
            return not any(o["inicio"] < self.fin(c) - TOL and c["inicio"] < self.fin(o) - TOL for o in p["clips"])
        for p in [p for p in self.pistas if p["tipo"] == "audio"]:
            while True:
                p["clips"].sort(key=lambda x: x["inicio"])
                par = next(((x, y) for i, x in enumerate(p["clips"]) for y in p["clips"][i + 1:]
                            if y["inicio"] < self.fin(x) - TOL and (x["grupo"] in sueltos or y["grupo"] in sueltos)), None)
                if par is None:
                    break
                c = min((x for x in par if x["grupo"] in sueltos), key=self.largo)
                p["clips"].remove(c)
                otra = next((q for q in self.pistas if q["tipo"] == "audio" and q["id"] != "A1" and q is not p and ajustes(q) == ajustes(p)
                             and not any(o["grupo"] in con_imagen for o in q["clips"]) and libre(q, c)), None)
                if otra is None:
                    n = 2
                    while any(q["id"] == "A%d" % n for q in self.pistas):
                        n += 1
                    otra = {"id": "A%d" % n, "tipo": "audio", "nombre": "Audio %d" % n, "silenciada": bool(p.get("silenciada")), "clips": []}
                    if p.get("ducking"):
                        otra["ducking"] = copy.deepcopy(p["ducking"])
                    self.pistas.append(otra)
                otra["clips"].append(c)
                otra["clips"].sort(key=lambda x: x["inicio"])

    def _sin_pisarse(self):
        """Si despues de un cambio de tiempo dos clips de una misma pista se pisan, la operacion no se puede."""
        for p in self.pistas:
            p["clips"].sort(key=lambda x: x["inicio"])
            for a, b in zip(p["clips"], p["clips"][1:]):
                if b["inicio"] < self.fin(a) - TOL:
                    raise ErrorEdicion("Eso haría que dos clips de la pista %s se pisen (por ejemplo, la música): movelos antes." % p["id"])

    def velocidad(self, grupo, valor, mantener_tono=True, interpolar=False):
        """Cambia la velocidad de un clip y de su audio enlazado (0,25 a 4 veces). El clip dura mas o menos en la linea de
        tiempo. Si es del bloque principal, todo lo que viene despues se corre (en todas las pistas, para no perder la sincronia).
        Si es suelto (la musica, un video de arriba) no corre nada: si al alargarse pisa al que le sigue en su pista, no se puede."""
        with self._transaccion():
            valor = float(valor)
            lo, hi = VELOCIDAD
            if not lo - 1e-9 <= valor <= hi + 1e-9:
                raise ErrorEdicion("La velocidad va de %s a %s veces." % (str(lo).replace(".", ","), str(hi).replace(".", ",")))
            clips = self.clips_del_grupo(grupo)
            if not clips:
                raise ErrorEdicion("Ese clip ya no existe.")
            valor = _r(valor)
            fin_viejo = max(self.fin(c) for _, c in clips)
            largo_viejo = max(self.largo(c) for _, c in clips)
            principal, viejo, inicio = any(p["id"] == "V1" for p, _ in clips), clips[0][1].get("velocidad", 1.0), clips[0][1]["inicio"]
            tramos = self._tramos_v1()
            for _, c in clips:
                c["velocidad"] = valor
                c["mantener_tono"] = bool(mantener_tono)
                c["interpolar"] = "ia" if interpolar == "ia" else bool(interpolar)     # True: FFmpeg; "ia": RIFE
            if principal:
                self._acompanar_velocidad(inicio, fin_viejo, valor / viejo, mantener_tono, tramos)
            if principal or not (self._suelto(clips) or self._solo_audio(clips)):
                self._correr(fin_viejo, max(self.largo(c) for _, c in clips) - largo_viejo, {grupo}, sueltos=not principal)
            for _, c in clips:
                self._acotar_fundidos(c)
            self._despejar()
            self._sin_pisarse()
            return round(max(self.largo(c) for _, c in clips), 3)

    def _solo_audio(self, clips):
        """Si un grupo es un audio sin imagen en una película que tiene pista principal (también el sonido separado, que sigue en A1)."""
        return bool({c["grupo"] for _, c in clips} & set().union(*self._audios_sueltos()))

    def _acompanar_velocidad(self, a, b, razon, mantener_tono, tramos):
        """Los audios que van con el video, cuando el clip principal de [a, b) pasa a andar `razon` veces más rápido: el que acompaña al
        clip entero cambia de velocidad con él (es su sonido); un efecto o una frase siguen a su velocidad, en el mismo momento de la
        imagen; y lo que viene después se corre."""
        enteros = self._enteros(a, b)
        self._cortar_sueltos([a, b], enteros, 0.0)
        self._cortar_sueltos([a, b], self._audios_sueltos()[0], tramos=tramos)
        lo, hi = VELOCIDAD
        delta = (b - a) / razon - (b - a)
        for _, c in self._con_el_video():
            m = self._medio(c)
            if m >= b - TOL:
                self._ubicar(c, c["inicio"] + delta)
            elif m >= a - TOL:
                v = _r(c.get("velocidad", 1.0) * razon)
                if self._es_entero(c, a, b) and lo - 1e-9 <= v <= hi + 1e-9:
                    c["velocidad"], c["mantener_tono"] = v, bool(mantener_tono)
                    self._acotar_fundidos(c)
                c["inicio"] = _r(max(0.0, a + (c["inicio"] - a) / razon if c["inicio"] > a else c["inicio"]))

    def reversa(self, grupo, si=True):
        """Pone o saca la reversa (el clip y su audio se reproducen de atras para adelante). No cambia lo que dura."""
        with self._transaccion():
            clips = self.clips_del_grupo(grupo)
            if not clips:
                raise ErrorEdicion("Ese clip ya no existe.")
            for pista, c in clips:
                if self.es_de_arriba(pista):
                    continue                        # las de un video de encima no usan imagen de más: al revés andan igual
                i = pista["clips"].index(c)
                sig = pista["clips"][i + 1] if i + 1 < len(pista["clips"]) else None
                if si and (c.get("transicion") or (sig is not None and sig.get("transicion") and abs(self.fin(c) - sig["inicio"]) < TOL)):
                    raise ErrorEdicion("Un clip al revés no puede tener una transición en sus bordes: quitala primero.")
            for _, c in clips:
                c["reversa"] = bool(si)

    def repetir_grupo(self, grupo, veces):
        """Repite un clip (y su audio) `veces` veces seguidas: agrega las copias a continuacion y, si es del bloque principal,
        corre lo que sigue. Uno suelto no corre nada: las copias tienen que entrar en el lugar que haya despues."""
        with self._transaccion():
            veces = int(veces)
            lo, hi = VECES_REPETIR
            if not lo <= veces <= hi:
                raise ErrorEdicion("Se puede repetir entre %d y %d veces." % (lo, hi))
            clips = self.clips_del_grupo(grupo)
            if not clips:
                raise ErrorEdicion("Ese clip ya no existe.")
            largo = max(self.largo(c) for _, c in clips)
            fin_viejo = max(self.fin(c) for _, c in clips)
            if not (self._suelto(clips) or self._solo_audio(clips)):
                self._correr(fin_viejo, (veces - 1) * largo, {grupo})
            originales = [(p, c) for p, c in clips]
            for k in range(1, veces):
                nuevo_g = self._nuevo_grupo()
                for p, c in originales:
                    self._n["clip"] += 1
                    copia = dict(copy.deepcopy(c), id="c%d" % self._n["clip"], grupo=nuevo_g, inicio=_r(c["inicio"] + k * largo),
                                 transicion=None, efectos=self._copiar_efectos(c.get("efectos", [])))
                    if k < veces - 1:
                        copia["fade_out"] = 0.0          # un fundido de salida solo va al final de la ultima repeticion
                        copia.pop("transicion_salida", None)
                    copia["fade_in"] = 0.0               # y uno de entrada solo al principio de la primera
                    p["clips"].append(copia)
            for p, c in originales:
                if veces > 1:
                    c["fade_out"] = 0.0                  # la primera ya no es la ultima
                    c.pop("transicion_salida", None)
            self._despejar()
            self._sin_pisarse()
            return {"veces": veces, "duracion": _r(veces * largo)}

    def ducking(self, pista_id, activo=True, reduccion=12):
        """En una pista de musica o locucion (no A1): que baje sola `reduccion` dB mientras suena el audio del video (A1)."""
        with self._transaccion():
            p = self.pista(pista_id)
            if p["tipo"] != "audio" or p["id"] == "A1":
                raise ErrorEdicion("Eso se pone en una pista de música o locución, no en el audio del video.")
            lo, hi = REDUCCION_DUCKING
            reduccion = float(reduccion)
            if not lo <= reduccion <= hi:
                raise ErrorEdicion("La música baja entre %d y %d dB." % (lo, hi))
            p["ducking"] = {"activo": bool(activo), "reduccion": int(round(reduccion))}

    # ------------------------------------------------------ varios videos

    def _fin_v1(self):
        v1 = next((p for p in self.pistas if p["id"] == "V1"), None)
        return max([self.fin(c) for c in v1["clips"]], default=0.0) if v1 else None

    def _corte_cercano(self, t):
        """El borde de clip de la pista principal mas cercano a t: donde empieza o termina un clip (o el cero)."""
        clips = self.pista("V1")["clips"]
        bordes = [0.0] + [c["inicio"] for c in clips]
        bordes += [x for x in map(self.fin, clips) if all(abs(x - y) > TOL for y in bordes)]        # el final de uno que tiene negro despues
        return min(sorted(bordes), key=lambda b: abs(b - t))

    def _en_el_negro(self, t, dur, a, b):
        """Donde empieza un clip de `dur` segundos que se suelta en el segundo t de un tramo en negro que va de a hasta b (que puede no tener
        fin). Se arrima si t lo dejaria afuera, o a menos de un cuadro de un borde. Si no entra, no se puede."""
        if dur > b - a + TOL:
            raise ErrorEdicion("No entra en ese lugar en negro: sobran %s segundos. Acortalo primero."
                               % str(math.ceil((dur - (b - a)) * 10 - 1e-6) / 10.0).replace(".", ","))
        inicio = max(a, min(t, b - dur))
        if inicio - a < HUECO_MINIMO:
            inicio = a
        elif b - (inicio + dur) < HUECO_MINIMO:
            inicio = b - dur
        return _r(inicio)

    def _lugar_en_principal(self, t, dur):
        """Donde empieza un clip de `dur` segundos que se suelta en t sobre la pista principal, y si hay que abrirle lugar corriendo lo que
        sigue: (inicio, corre). En un tramo en negro (o despues del ultimo clip), ahi. Sobre un clip, en el corte mas cercano; si ese
        corte da a un tramo en negro donde entra, en el negro."""
        fin_v = self._fin_v1()
        if t >= fin_v - TOL:
            return self._en_el_negro(t, dur, fin_v, math.inf), False
        huecos = self.huecos()
        for a, b in huecos:
            if a - TOL <= t < b - TOL:
                return self._en_el_negro(t, dur, a, b), False
        corte = self._corte_cercano(t)
        if corte >= fin_v - TOL:
            return _r(fin_v), False
        for a, b in huecos:
            if dur <= b - a + TOL and (abs(a - corte) < TOL or abs(b - corte) < TOL):
                return self._en_el_negro(a if abs(a - corte) < TOL else b - dur, dur, a, b), False
        return corte, True

    def insertar_fuente(self, fid, t=None):
        """Pone un video del panel de medios en la linea de tiempo (con su audio, enlazado). Sin `t` (o con t al final) va despues del
        ultimo clip; en un tramo en negro, ahi, sin correr nada (si entra); en otro lugar, en el borde de clip MAS CERCANO, y todo lo que
        sigue se corre (en todas las pistas)."""
        f = self.fuentes.get(fid)
        if f is None:
            raise ErrorEdicion("Ese archivo no está en el proyecto.")
        if f["tipo"] != "video":
            raise ErrorEdicion("Un audio se pone con «Agregar audio».")
        if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float)) or t != t or t < 0):
            raise ErrorEdicion("El lugar donde ponerlo no es válido.")
        with self._transaccion():
            fin_v = self._fin_v1()
            desde, hasta = self._tramo_inicial(f)
            dur = hasta - desde
            corre = True
            if fin_v is None:                                      # proyecto de solo audio: el video va despues de todo lo que hay (o en un borde)
                todos = {0.0, self.duracion()} | {c["inicio"] for p in self.pistas for c in p["clips"]}
                destino = self.duracion() if t is None else min(sorted(todos), key=lambda b: abs(b - t))
            elif t is None or (t >= fin_v - TOL and (fin_v > TOL or not self.grupos_de_arriba())):
                destino = fin_v
            else:                                                  # (una principal vacia, con videos arriba, es todo negro)
                destino, corre = self._lugar_en_principal(t, dur)
            if corre and destino < (fin_v if fin_v is not None else self.duracion()) - TOL:
                self._correr(destino, dur, set())                  # se abre el lugar
            grupo = self._nuevo_grupo()
            if fin_v is None:
                self.pistas.insert(0, {"id": "V1", "tipo": "video", "nombre": "Video", "silenciada": False, "clips": []})
            cv = self._clip(fid, desde, hasta, destino, grupo)
            self.pista("V1")["clips"].append(cv)
            self.pista("V1")["clips"].sort(key=lambda x: x["inicio"])
            if f["pistas_audio"] > 0:
                if not any(p["id"] == "A1" for p in self.pistas):
                    i = next(i for i, p in enumerate(self.pistas) if p["id"] == "V1") + 1
                    self.pistas.insert(i, {"id": "A1", "tipo": "audio", "nombre": "Audio", "silenciada": False, "clips": []})
                ca = self._clip(fid, desde, hasta, destino, grupo, pista_audio=0)
                self.pista("A1")["clips"].append(ca)
                self.pista("A1")["clips"].sort(key=lambda x: x["inicio"])
            if fin_v is None:                                      # era un proyecto de solo audio: el audio manda, y las imágenes se acomodan a él
                for _, c in self._con_el_video():
                    c.setdefault("ancla", "fijo")
            self._despejar()
            self._sin_pisarse()
            return {"clip": cv["id"], "grupo": grupo, "inicio": _r(destino), "fin": self.fin(cv)}

    def _pista_de_arriba_libre(self, inicio, fin, tope, preferida=None, excepto=None):
        """Una pista de video de arriba donde el tramo inicio..fin no pisa nada: la preferida primero, después de abajo hacia
        arriba, creando la que falte. `tope`: cuántas pistas de video puede haber en total (la principal cuenta). None si no hay lugar."""
        def libre(p):
            return not any(c is not excepto and c["inicio"] < fin - TOL and inicio < self.fin(c) - TOL for c in p["clips"])
        ids = list(PISTAS_DE_ARRIBA[:max(0, tope - 1)])
        if preferida in ids:
            ids.sort(key=lambda x: x != preferida)
        for pid in ids:
            p = next((x for x in self.pistas if x["id"] == pid), None)
            if p is None:
                # las de arriba van al final de la lista: la principal sigue siendo la primera pista de video que se encuentra
                p = {"id": pid, "tipo": "video", "nombre": "Video %s" % pid[1:], "silenciada": False, "clips": []}
                self.pistas.append(p)
                return p
            if libre(p):
                return p
        return None

    @staticmethod
    def _tope_valido(tope):
        if isinstance(tope, bool) or not isinstance(tope, int) or not 2 <= tope <= PISTAS_DE_VIDEO_MAX:
            raise ErrorEdicion("La cantidad de pistas de video no es válida.")

    def poner_encima(self, fid, t, tope=PISTAS_DE_VIDEO_MAX):
        """Pone un video del panel de medios ENCIMA de lo que hay, en el segundo t de la línea de tiempo: en la primera pista de
        arriba que tenga ese tramo libre (V2, después V3; se crea la que falte), entero, a pantalla completa y con su audio
        enlazado en una pista de audio extra. No corre nada. `tope`: cuántas pistas de video puede haber en total en este sistema
        (3 en la computadora, 2 en el teléfono: lo dice quien llama). Devuelve {"clip", "grupo", "pista", "inicio", "fin"}."""
        f = self.fuentes.get(fid)
        if f is None:
            raise ErrorEdicion("Ese archivo no está en el proyecto.")
        if f["tipo"] != "video":
            raise ErrorEdicion("Encima de otro video solo se puede poner un video.")
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t) or not 0 <= t <= LUGAR_MAX:
            raise ErrorEdicion("El lugar donde ponerlo no es válido.")
        self._tope_valido(tope)
        with self._transaccion():
            v1 = next((p for p in self.pistas if p["id"] == "V1"), None)
            if v1 is None or not v1["clips"]:
                raise ErrorEdicion("Primero tiene que haber un video en la línea de tiempo: el de encima va sobre ese.")
            desde, hasta = self._tramo_inicial(f)
            inicio = _r(t)
            fin = _r(inicio + (hasta - desde))
            destino = self._pista_de_arriba_libre(inicio, fin, tope)
            if destino is None:
                if tope < PISTAS_DE_VIDEO_MAX:
                    raise ErrorEdicion("En el teléfono entra un solo video encima a la vez: en ese lugar ya hay uno.")
                raise ErrorEdicion("En ese lugar ya no entra otro video encima: corré o acortá los que hay.")
            grupo = self._nuevo_grupo()
            cv = self._clip(fid, desde, hasta, inicio, grupo)
            cv["capa"] = {"params": _fx.defectos(CAPA)}
            destino["clips"].append(cv)
            destino["clips"].sort(key=lambda x: x["inicio"])
            if f["pistas_audio"] > 0:
                pa = self._pista_extra_libre(inicio, fin, de_arriba=True)
                pa["clips"].append(self._clip(fid, desde, hasta, inicio, grupo, pista_audio=0))
                pa["clips"].sort(key=lambda x: x["inicio"])
            self._podar_pistas()
            return {"clip": cv["id"], "grupo": grupo, "pista": destino["id"], "inicio": inicio, "fin": self.fin(cv)}

    def _negro_para(self, c, t):
        """El tramo en negro de la pista principal, contando el lugar que deja el clip `c` de esa pista, donde cae t: (desde, hasta), o None.
        El lugar de `c` solo, sin negro al lado, no cuenta: soltarlo ahi es no moverlo. El ultimo clip puede correrse para adelante todo lo
        que quiera, pero solo si ya tiene negro antes: en una principal sin huecos, llevarlo mas alla del final no hace nada."""
        a, b = c["inicio"], self.fin(c)
        otros = [x for x in self.pista("V1")["clips"] if x is not c]
        desde = max([self.fin(x) for x in otros if x["inicio"] < a], default=0.0)
        hasta = min([x["inicio"] for x in otros if x["inicio"] > a], default=math.inf)
        if a - desde > HUECO_MINIMO or (hasta != math.inf and hasta - b > HUECO_MINIMO):
            if desde - TOL <= t < hasta - TOL:
                return desde, hasta
        return next((h for h in self.huecos() if h[0] - TOL <= t < h[1] - TOL and (h[1] <= desde + TOL or h[0] >= hasta - TOL)), None)

    def mover_grupo(self, grupo, t):
        """Cambia de lugar un clip de video (con su audio) a otro borde de clip: el hueco que deja se cierra y se abre uno donde cae.
        Si `t` cae en un tramo en negro, el clip empieza ahí, deja negro donde estaba y no se corre nada.
        Los videos de arriba que EMPIEZAN sobre ese clip viajan con él (con su audio), a la misma distancia de su inicio.
        Los audios sueltos hacen lo que diga su ancla: los fijos no se mueven; los que van con el video lo siguen, cortados si hace falta."""
        clips = self.clips_del_grupo(grupo)
        if not clips:
            raise ErrorEdicion("Ese clip ya no existe.")
        if not any(p["id"] == "V1" for p, _ in clips):
            raise ErrorEdicion("Solo se pueden reordenar los clips de video.")
        if isinstance(t, bool) or not isinstance(t, (int, float)) or t != t:
            raise ErrorEdicion("El lugar donde ponerlo no es válido.")
        with self._transaccion():
            base = next(c for p, c in clips if p["id"] == "V1")
            a, dur, tramos = base["inicio"], self.largo(base), self._tramos_v1()
            # los pasajeros: cada video de arriba que empieza sobre este clip, con todo su grupo. Se bajan antes de cerrar el hueco
            pasajeros = []
            for g in sorted({c["grupo"] for p in self.pistas if self.es_de_arriba(p) for c in p["clips"]
                             if a - TOL <= c["inicio"] < a + dur - TOL}):
                for p, c in self.clips_del_grupo(g):
                    pasajeros.append((p, c, c["inicio"] - a))
                    p["clips"].remove(c)
            negro = self._negro_para(base, float(t))
            for p, c in clips:
                p["clips"].remove(c)
            if negro:
                destino = self._en_el_negro(float(t), dur, *negro)
            else:
                self._correr(a, -dur, set(), sueltos=False)       # se cierra el hueco
                t = float(t) - (dur if t > a else 0.0)            # el destino se medía con el clip todavia adentro
                destino = self._corte_cercano(t)
            if abs(destino - a) < TOL:
                raise ErrorEdicion("Ya está en ese lugar.")
            if not negro:
                self._correr(destino, dur, set(), sueltos=False)  # se abre el lugar
            for p, c in clips:
                c["inicio"] = _r(destino)
                p["clips"].append(c)
                p["clips"].sort(key=lambda x: x["inicio"])
            for p, c, distancia in pasajeros:
                c["inicio"] = _r(destino + distancia)
                if p not in self.pistas:                          # no pasa (las pistas no se podan en el medio), pero no se pierde un clip
                    self.pistas.append(p)
                p["clips"].append(c)
                p["clips"].sort(key=lambda x: x["inicio"])
            # los audios que van con el video hacen el mismo cambio de lugar que la imagen que tienen debajo
            cortes = [a, a + dur] + ([] if negro else [destino if destino < a else destino + dur])
            self._cortar_sueltos(cortes, self._audios_sueltos()[0], tramos=tramos)
            for _, c in self._con_el_video():
                m = self._medio(c)
                if a - TOL <= m < a + dur - TOL:
                    corre = destino - a
                elif negro:
                    corre = 0.0
                else:
                    corre = -dur if m >= a + dur - TOL else 0.0
                    corre += dur if m + corre >= destino - TOL else 0.0
                self._ubicar(c, c["inicio"] + corre)
            self._despejar()
            self._sin_pisarse()
            self._podar_pistas()
            return _r(destino)

    def recortar_borde(self, grupo, lado, t):
        """Tira del borde de un clip (y del de su audio enlazado) hasta el segundo `t` de la linea de tiempo.

        lado: 'inicio' o 'fin'. Acortar saca material de ese borde; alargar usa material que SOBRA de la fuente (hasta donde alcance).
        - Un clip del bloque principal (video y su audio): el clip empieza donde empezaba y lo que sigue se corre (en todas las pistas,
          como al borrar un tramo): no quedan huecos ni se pisan clips. Si de ese lado hay un tramo en negro, no se corre nada: el
          borde usa el negro (hasta donde empieza el otro clip) o lo agranda.
        - Uno suelto (musica, locucion, audio separado, un video de arriba con su audio): el resto no se mueve; si se tira del
          inicio, el clip empieza mas tarde (o antes) y la imagen y el sonido quedan en el mismo lugar.
        El borde de un clip principal cae en un limite de cuadro; el de uno de arriba, en el instante pedido.
        Devuelve {"inicio", "fin", "cambio"} (segundos que cambio el largo del clip)."""
        if lado not in ("inicio", "fin"):
            raise ErrorEdicion("El borde es el inicio o el final del clip.")
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t):
            raise ErrorEdicion("El lugar donde poner el borde no es válido.")
        clips = self.clips_del_grupo(grupo)
        if not clips:
            raise ErrorEdicion("Ese clip ya no existe.")
        with self._transaccion():
            pista0, base = next(((p, c) for p, c in clips if p["tipo"] == "video"), clips[0])
            arriba = self.es_de_arriba(pista0)
            principal = not arriba and (len(clips) > 1 or pista0["id"] == "V1")
            f = self.fuentes[base["fuente"]]
            v = base.get("velocidad", 1.0)
            rev = bool(base.get("reversa"))
            a, b = base["inicio"], self.fin(base)
            tope = None                                             # hasta donde llega el negro que hay de ese lado, si hay
            if principal and pista0["id"] == "V1":
                otros = [c for c in pista0["clips"] if c is not base]
                if lado == "fin":
                    tope = min([c["inicio"] for c in otros if c["inicio"] > a], default=None)
                    tope = tope if tope is not None and tope - b > HUECO_MINIMO else None
                    t = t if tope is None else min(t, tope)
                else:
                    tope = max([self.fin(c) for c in otros if c["inicio"] < a], default=0.0)
                    tope = tope if a - tope > HUECO_MINIMO else None
                    t = t if tope is None else max(t, tope)
            dt = float(t) - (b if lado == "fin" else a)
            # que borde de la FUENTE se mueve, y para que lado: sin reversa el final de la fuente es el final del clip; al reves, el inicio
            if not rev:
                campo, signo = ("hasta", 1) if lado == "fin" else ("desde", 1)
            else:
                campo, signo = ("desde", -1) if lado == "fin" else ("hasta", -1)
            bruto = base[campo] + signo * dt * v
            if pista0["tipo"] == "video" and not arriba and f.get("tiempos"):
                nuevo = self._limite_cuadro(base["fuente"], bruto)
                en_linea = (b if lado == "fin" else a) + signo * (nuevo - base[campo]) / v
                if tope is not None and (en_linea - tope) * (1 if lado == "fin" else -1) > TOL:      # el cuadro mas cercano pisaria al otro clip
                    nuevo = self._cuadro_adentro(base["fuente"], bruto, -1 if campo == "hasta" else 1)
            else:
                nuevo = _r(min(max(bruto, 0.0), f["duracion"]))
            if abs(nuevo - base[campo]) < TOL:
                raise ErrorEdicion("El borde ya está ahí (o no hay más material para estirarlo).")
            d, h = (nuevo, base["hasta"]) if campo == "desde" else (base["desde"], nuevo)
            if d < -TOL or h > f["duracion"] + TOL:
                raise ErrorEdicion("No sobra más material de ese lado.")
            if (h - d) / v < 0.05:
                raise ErrorEdicion("El clip quedaría casi sin duración: para sacarlo usá «Borrar».")
            largo_viejo, tramos = self.largo(base), self._tramos_v1()
            corrimiento = signo * (nuevo - base[campo]) / v          # lo que se movio el borde en la linea de tiempo (hacia adelante, +)
            for _, c in clips:
                c[campo] = nuevo
            if principal and tope is None:
                self._correr(b, self.largo(base) - largo_viejo, {grupo}, sueltos=False)
                self._acompanar_borde(a, b, self.largo(base) - largo_viejo, lado, tramos)
            elif lado == "inicio":
                for _, c in clips:                              # uno solo, o un video de arriba con su audio
                    c["inicio"] = _r(a + corrimiento)
                    if c["inicio"] < -TOL:
                        raise ErrorEdicion("No se puede empezar antes del principio.")
            for _, c in clips:
                self._acotar_fundidos(c)
            if principal:
                self._despejar()
            self._sin_pisarse()
            self._podar_pistas()
            return {"inicio": base["inicio"], "fin": self.fin(base), "cambio": _r(self.largo(base) - largo_viejo)}

    def quitar_fuente(self, fid):
        """Saca un archivo del panel de medios. Solo si ningun clip lo usa."""
        if fid not in self.fuentes:
            raise ErrorEdicion("Ese archivo ya no está en el proyecto.")
        if any(c["fuente"] == fid for p in self.pistas for c in p["clips"]):
            raise ErrorEdicion("Ese archivo se usa en la línea de tiempo: borrá sus clips antes de sacarlo.")
        del self.fuentes[fid]                                      # no es una edicion de la linea de tiempo: no entra al historial
        self.objetos = {k: o for k, o in self.objetos.items() if o["fuente"] != fid}
        self.ritmo.pop(fid, None)
        # Deshacer o rehacer no pueden volver a un estado con clips de ese archivo (quedaria un proyecto que no se puede abrir):
        # el historial se corta en el ultimo estado que lo usa. Lo que se hizo despues se sigue pudiendo deshacer.
        def usa(e):
            return any(c["fuente"] == fid for p in e["pistas"] for c in p["clips"])
        for pila in (self._deshacer, self._rehacer):
            ultimo = max((i for i, e in enumerate(pila) if usa(e)), default=-1)
            del pila[:ultimo + 1]

    # ------------------------------------------------------------ ritmo (el pulso de la música)
    # Las marcas son del ARCHIVO, en segundos de la fuente: cada clip de ese archivo muestra las que caen en su tramo, y siguen
    # al clip si se lo mueve, se lo corta o se le cambia la velocidad. No cambian lo que se exporta: son una guía para cortar
    # (el imán de la línea de tiempo se pega a ellas). Por eso no suben la versión del formato: un Moviola anterior abre el
    # proyecto igual, sin mostrarlas.

    def _clip_con_sonido(self, cid):
        pista, c = self.clip(cid)
        if pista["tipo"] != "audio":
            raise ErrorEdicion("Elegí un clip con sonido: la música, o el audio de un video.")
        return c

    def _ritmo_anotar(self, fid, marcas):
        """Deja las marcas de la fuente ordenadas, sin repetidas ni pegadas, y el BPM que les corresponde. Sin marcas, sin entrada."""
        limpias = []
        for m in sorted(marcas):
            if not limpias or m - limpias[-1] >= RITMO_JUNTAS:
                limpias.append(round(m, 4))
        if len(limpias) > RITMO_MARCAS_MAX:
            raise ErrorEdicion("Son demasiadas marcas de ritmo para un solo archivo.")
        if not limpias:
            self.ritmo.pop(fid, None)
            return
        self.ritmo[fid] = {"bpm": ritmo_bpm(limpias), "marcas": limpias}

    def _ritmo_del_tramo(self, c):
        """(marcas del tramo de la fuente que usa el clip, las demás) del archivo del clip."""
        todas = (self.ritmo.get(c["fuente"]) or {}).get("marcas", [])
        a, b = c["desde"] - TOL, c["hasta"] + TOL
        return [m for m in todas if a <= m <= b], [m for m in todas if not a <= m <= b]

    def ritmo_poner(self, fid, marcas, desde=None, hasta=None):
        """Guarda el pulso que se encontró en el archivo `fid` (motor/ritmo.py hace el análisis; esto lo anota, en un paso de
        «Deshacer»). marcas: segundos de la fuente. Con desde/hasta reemplaza solo las de ese tramo y conserva las de afuera
        (otro clip del mismo archivo, analizado antes)."""
        with self._transaccion():
            if fid not in self.fuentes:
                raise ErrorEdicion("Ese archivo ya no está en el proyecto.")
            if not isinstance(marcas, (list, tuple)) or len(marcas) > RITMO_MARCAS_MAX:
                raise ErrorEdicion("Esas marcas de ritmo no son válidas.")
            tope = float(self.fuentes[fid].get("duracion") or 0.0) + 1.0
            nuevas = []
            for m in marcas:
                if isinstance(m, bool) or not isinstance(m, (int, float)) or not math.isfinite(m):
                    raise ErrorEdicion("Esas marcas de ritmo no son válidas.")
                if 0.0 <= m <= tope:
                    nuevas.append(float(m))
            viejas = (self.ritmo.get(fid) or {}).get("marcas", [])
            if desde is not None and hasta is not None:
                for x in (desde, hasta):
                    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
                        raise ErrorEdicion("Ese tramo no es válido.")
                nuevas = [m for m in nuevas if desde - TOL <= m <= hasta + TOL] + [m for m in viejas if not desde - TOL <= m <= hasta + TOL]
            self._ritmo_anotar(fid, nuevas)
            return len((self.ritmo.get(fid) or {}).get("marcas", []))

    def ritmo_quitar(self, cid):
        """Saca las marcas de ritmo del tramo del archivo que usa el clip."""
        with self._transaccion():
            c = self._clip_con_sonido(cid)
            adentro, afuera = self._ritmo_del_tramo(c)
            if not adentro:
                raise ErrorEdicion("Ese clip no tiene marcas de ritmo.")
            self._ritmo_anotar(c["fuente"], afuera)

    def ritmo_doble(self, cid):
        """Una marca más entre cada dos: para cuando el pulso quedó marcado a la mitad de lo que es."""
        with self._transaccion():
            c = self._clip_con_sonido(cid)
            adentro, afuera = self._ritmo_del_tramo(c)
            if len(adentro) < 2:
                raise ErrorEdicion("Ese clip no tiene marcas de ritmo para duplicar.")
            paso = ritmo_paso(adentro)
            if paso < 4 * RITMO_JUNTAS:
                raise ErrorEdicion("Las marcas ya están demasiado juntas.")
            medias = [(a + b) / 2.0 for a, b in zip(adentro, adentro[1:]) if b - a <= RITMO_HUECO * paso]
            self._ritmo_anotar(c["fuente"], adentro + medias + afuera)

    def ritmo_mitad(self, cid, t=None):
        """Deja una marca de cada dos: para cuando el pulso quedó marcado al doble. De las dos mitades posibles queda la que
        tiene la marca más cercana al segundo t de la línea de tiempo (el cursor); sin t, la de la primera marca."""
        with self._transaccion():
            c = self._clip_con_sonido(cid)
            if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t)):
                raise ErrorEdicion("Ese instante no es válido.")
            adentro, afuera = self._ritmo_del_tramo(c)
            if len(adentro) < 3:
                raise ErrorEdicion("Ese clip no tiene marcas de ritmo para sacar la mitad.")
            paso = ritmo_paso(adentro)
            ancla = adentro[0]
            if t is not None and self.largo(c) > 0 and c["inicio"] - TOL <= t <= self.fin(c) + TOL:
                ts = self.a_fuente(c, t)
                ancla = min(adentro, key=lambda m: abs(m - ts))
            quedan, anterior, numero = [], None, 0
            for m in adentro:
                # cada marca tiene su número de pulso; después de un hueco se cuenta cuántos pulsos entraban en el hueco
                if anterior is not None:
                    numero += 1 if m - anterior <= RITMO_HUECO * paso else max(1, int(round((m - anterior) / paso)))
                anterior = m
                quedan.append((numero, m))
            par = next(n for n, m in quedan if m == ancla) % 2
            self._ritmo_anotar(c["fuente"], [m for n, m in quedan if n % 2 == par] + afuera)

    def ritmo_marca(self, cid, t):
        """Pone una marca de ritmo en el segundo t de la línea de tiempo (el cursor), sobre el clip; si ahí ya hay una, la saca.
        Devuelve True si la puso y False si la sacó."""
        with self._transaccion():
            c = self._clip_con_sonido(cid)
            if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t):
                raise ErrorEdicion("Ese instante no es válido.")
            if not c["inicio"] - TOL <= t <= self.fin(c) + TOL:
                raise ErrorEdicion("Llevá el cursor a un lugar de ese clip para poner o sacar una marca.")
            ts = min(max(self.a_fuente(c, t), c["desde"]), c["hasta"])
            todas = list((self.ritmo.get(c["fuente"]) or {}).get("marcas", []))
            cerca = min(todas, key=lambda m: abs(m - ts)) if todas else None
            if cerca is not None and abs(cerca - ts) <= RITMO_CERCA:
                todas.remove(cerca)
                self._ritmo_anotar(c["fuente"], todas)
                return False
            if len(todas) >= RITMO_MARCAS_MAX:
                raise ErrorEdicion("Son demasiadas marcas de ritmo para un solo archivo.")
            self._ritmo_anotar(c["fuente"], todas + [ts])
            return True

    # ----------------------------------------------------------- subtitulos

    def huella_linea(self, todas=False, solo_a1=False):
        """Una firma de COMO esta armada la voz (que clip, de donde a donde, a que velocidad y donde empieza). Las frases y las palabras
        salen de A1 y, donde A1 no tiene sonido, del de los videos de encima (voz_de_arriba): sumar musica en otra pista, mover algo en V1
        o poner un detalle encima de alguien que habla no corre los subtitulos. Pasar un clip a una pista de arriba sin moverlo de lugar
        tampoco: la voz es la misma. Si cambia despues de transcribir, las frases pueden haber quedado corridas.
        `solo_a1`: como se calculaba hasta la 2.0; `todas`: hasta la 1.0. Sirven para reconocer proyectos viejos."""
        datos, sueltos = [], []
        if not todas and not solo_a1:
            for _, c, x, y in self.voz_de_arriba():
                entero = abs(x - c["inicio"]) < TOL and abs(y - self.fin(c)) < TOL
                desde, hasta = (c["desde"], c["hasta"]) if entero else sorted((self.a_fuente(c, x), self.a_fuente(c, y)))
                sueltos.append(dict(c, desde=desde, hasta=hasta, inicio=x))
        pistas = self.pistas
        if sueltos:
            de_a1 = [c for p in pistas if p["id"] == "A1" for c in p["clips"]]
            pistas = [{"id": "A1", "clips": sorted(de_a1 + sueltos, key=lambda c: (c["inicio"], c["fuente"], c["desde"]))}]
        for pista in pistas:
            if pista["id"] != "A1" and not todas:
                continue
            tramos = []
            for c in pista["clips"]:
                t = [c["fuente"], round(c["desde"], 4), round(c["hasta"], 4), round(c["inicio"], 4), c.get("velocidad", 1.0), bool(c.get("reversa"))]
                previo = tramos[-1] if tramos else None
                # dos clips que siguen uno del otro (misma fuente, misma velocidad, sin hueco) son el mismo montaje que uno solo: cortar no lo cambia
                if (previo and not t[5] and not previo[5] and previo[0] == t[0] and previo[4] == t[4]
                        and abs(previo[2] - t[1]) < 2e-4 and abs(previo[3] + (previo[2] - previo[1]) / previo[4] - t[3]) < 2e-4):
                    previo[2] = t[2]
                else:
                    tramos.append(t)
            datos.append([pista["id"], tramos])
        return hashlib.md5(json.dumps(datos).encode("utf-8")).hexdigest()[:12]

    def _palabras_al_dia(self):
        return bool(self.subtitulos["palabras"]) and self.subtitulos["huella"] == self.huella_linea()

    def _marca_de_voz(self):
        """Lo que hay que saber ANTES de una operacion para que los subtitulos sigan al dia si no le tocan la voz: None si no hay frases o
        ya no lo estaban; si no, la firma de A1 y los tramos donde la voz es la de un video de encima."""
        s = self.subtitulos
        if not (s["frases"] or s["palabras"]) or s["huella"] != self.huella_linea():
            return None
        return self.huella_linea(solo_a1=True), [(x, y) for _, _, x, y in self.voz_de_arriba()]

    def _seguir_al_dia(self, marca):
        """Despues de una operacion: si la voz de A1 es la misma y lo que cambio arriba no tenia ninguna palabra (se puso un video encima,
        se corrio uno que no habla), las frases siguen al dia."""
        s = self.subtitulos
        if marca is None or s["huella"] == self.huella_linea() or self.huella_linea(solo_a1=True) != marca[0]:
            return
        if any(x <= (w["inicio"] + w["fin"]) / 2.0 < y for w in list(s["palabras"]) + list(s["frases"]) for x, y in marca[1]):
            return
        s["huella"] = self.huella_linea()

    def subtitulos_desactualizados(self):
        return bool(self.subtitulos["frases"]) and self.subtitulos["huella"] != self.huella_linea()

    def _frase_id(self):
        self._n["sub"] += 1
        return "s%d" % self._n["sub"]

    def _frase(self, inicio, fin, texto):
        try:
            a, b, x = _sub.limpiar_frase(inicio, fin, texto, self.duracion())
        except _sub.ErrorSubtitulo as e:
            raise ErrorEdicion(str(e))
        b = min(b, round(self.duracion(), 3))
        if b - a < 0.1:
            raise ErrorEdicion("La frase queda fuera del video (o dura menos de una décima).")
        return {"id": self._frase_id(), "inicio": a, "fin": b, "texto": x}

    def _ordenar_frases(self):
        self.subtitulos["frases"].sort(key=lambda f: (f["inicio"], f["fin"]))

    def _palabras_limpias(self, palabras):
        """Valida las palabras medidas de una transcripcion y las devuelve con su id."""
        if not isinstance(palabras, list) or len(palabras) > _sub.PALABRAS_MAX:
            raise ErrorEdicion("Las palabras tienen que ser una lista de hasta %d." % _sub.PALABRAS_MAX)
        dur = round(self.duracion(), 3)
        out, ultimo = [], -1.0
        for w in palabras:
            if not isinstance(w, dict):
                raise ErrorEdicion("Cada palabra tiene texto, inicio y final.")
            t = w.get("texto")
            if not isinstance(t, str) or not t.strip() or len(t.strip()) > _sub.PALABRA_MAX_LETRAS or "\x00" in t or len(t.split()) != 1:
                raise ErrorEdicion("Cada palabra es un texto de hasta %d letras, sin espacios." % _sub.PALABRA_MAX_LETRAS)
            tiempos = []
            for k in ("inicio", "fin", "voz", "habla"):
                v = w.get(k, w.get("inicio") if k == "voz" else (w.get("fin") if k == "habla" else None))
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                    raise ErrorEdicion("El tiempo de una palabra tiene que ser un número.")
                tiempos.append(round(float(v), 3))
            ini, fin, voz, habla = tiempos
            if ini < 0 or fin < ini or ini < ultimo - 1e-6 or ini > dur + 1e-3:
                raise ErrorEdicion("Los tiempos de las palabras tienen que ir en orden y dentro del video.")
            fin = min(fin, dur)
            voz, habla = min(max(voz, ini), fin), min(max(habla, ini), fin)
            ultimo = ini
            self._n["pal"] += 1
            out.append({"id": "w%d" % self._n["pal"], "texto": t.strip(), "inicio": ini, "fin": fin, "voz": voz, "habla": habla})
        return out

    def subtitulos_poner(self, frases, palabras=None):
        """Reemplaza TODAS las frases (lo que devuelve la transcripcion). Cada una: {inicio, fin, texto} y, si la transcripcion midio las
        palabras, `palabras` con los indices de las suyas dentro de `palabras` ([{texto, inicio, fin, voz, habla}]): eso permite
        editar por texto y resaltar la palabra que se dice."""
        if not isinstance(frases, list) or len(frases) > _sub.FRASES_MAX:
            raise ErrorEdicion("Las frases tienen que ser una lista de hasta %d." % _sub.FRASES_MAX)
        with self._transaccion():
            pals = self._palabras_limpias(palabras) if palabras else []
            nuevas = []
            for f in frases:
                if not isinstance(f, dict):
                    raise ErrorEdicion("Cada frase tiene inicio, final y texto.")
                nf = self._frase(f.get("inicio"), f.get("fin"), f.get("texto"))
                idx = f.get("palabras")
                if idx:
                    if (not isinstance(idx, list) or any(isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < len(pals) for i in idx)
                            or idx != sorted(set(idx))):
                        raise ErrorEdicion("Las palabras de una frase no son válidas.")
                    nf["palabras"] = [pals[i]["id"] for i in idx]
                nuevas.append(nf)
            self.subtitulos["frases"] = nuevas
            self.subtitulos["palabras"] = pals
            self._ordenar_frases()
            self.subtitulos["huella"] = self.huella_linea()
            return len(nuevas)

    def _correr_palabras(self, a, b, cerrar=True):
        """El tramo [a, b] de la linea de tiempo ya se sacó: las palabras y las frases se corren con el corte. Una palabra cuyo centro caía
        adentro del tramo se va (se mira el medio de lo que suena, no el de sus pausas); las demás se acortan o se corren. Una frase con palabras medidas se rearma con las que le quedan.
        Con `cerrar` en False el tramo quedó en negro: nada se corre, y las frases escritas a mano se quedan donde estaban."""
        sub = self.subtitulos
        delta = b - a

        def mapa(t):
            if not cerrar:
                return t
            return t if t <= a else (a if t < b else t - delta)

        quitadas, quedan = set(), []
        for w in sub["palabras"]:
            if a <= (w.get("voz", w["inicio"]) + w.get("habla", w["fin"])) / 2.0 < b:       # el centro de lo que SUENA de la palabra
                quitadas.add(w["id"])
                continue
            w2 = dict(w)
            for k in ("inicio", "fin", "voz", "habla"):
                w2[k] = round(mapa(w[k]), 3)
            quedan.append(w2)
        por_id = {w["id"]: w for w in quedan}
        frases = []
        for f in sub["frases"]:
            g = dict(f)
            if f.get("palabras"):
                ids = [i for i in f["palabras"] if i in por_id]
                if not ids:
                    continue
                g["palabras"] = ids
                if len(ids) != len(f["palabras"]):
                    g["texto"] = " ".join(por_id[i]["texto"] for i in ids)
                    g["inicio"], g["fin"] = por_id[ids[0]]["inicio"], por_id[ids[-1]]["fin"]
                else:
                    g["inicio"], g["fin"] = round(mapa(f["inicio"]), 3), round(mapa(f["fin"]), 3)
            else:
                g["inicio"], g["fin"] = round(mapa(f["inicio"]), 3), round(mapa(f["fin"]), 3)
            if g["fin"] - g["inicio"] < 0.1:
                g["fin"] = round(g["inicio"] + 0.1, 3)
                if g["fin"] > round(self.duracion(), 3) + 1e-6:
                    continue
            frases.append(g)
        sub["palabras"], sub["frases"] = quedan, frases
        self._ordenar_frases()

    def palabras_borrar(self, ids):
        """Edicion por texto: saca del montaje las palabras elegidas (el video, el audio y todas las pistas, cerrando el hueco, en un solo
        paso del historial). Cada palabra va de un corte al siguiente: sale con la mitad de la pausa de cada lado, así lo que queda suena natural."""
        if not isinstance(ids, list) or not ids or len(ids) > _sub.PALABRAS_MAX or not all(isinstance(i, str) for i in ids):
            raise ErrorEdicion("Elegí las palabras que querés sacar.")
        with self._transaccion():
            por_id = {w["id"]: w for w in self.subtitulos["palabras"]}
            if any(i not in por_id for i in ids):
                raise ErrorEdicion("Alguna de esas palabras ya no existe.")
            if self.subtitulos_desactualizados():
                raise ErrorEdicion("El video cambió después de transcribir: los tiempos de las palabras ya no coinciden. Volvé a transcribir.")
            rangos = sorted((por_id[i]["inicio"], por_id[i]["fin"]) for i in set(ids))
            r = self.borrar_rangos(rangos)
            return {"palabras": len(set(ids)), "tramos": r["tramos"], "duracion": r["duracion"]}

    def pausas(self, minimo=0.0):
        """Las pausas entre palabras: [{palabra, inicio, fin}] donde `inicio` es cuando deja de sonar la palabra y `fin` cuando empieza la siguiente.
        `minimo`: solo las que duran al menos eso (segundos)."""
        ws = self.subtitulos["palabras"]
        out = []
        for i in range(len(ws) - 1):
            a, b = ws[i]["habla"], ws[i + 1]["voz"]
            if b - a >= minimo - 1e-9 and b - a > 0.0:
                out.append({"palabra": ws[i]["id"], "inicio": a, "fin": b})
        return out

    def palabras_acortar_pausas(self, minimo=0.8, dejar=0.3, ids=None):
        """Acorta las pausas de al menos `minimo` segundos hasta que queden en `dejar` segundos (la mitad a cada lado del corte). Con `ids`,
        solo las que siguen a esas palabras. En un solo paso del historial. Sin `ids` se saltean las pausas donde suena un video de encima
        (acortarlas lo cortaria a el): `salteadas` dice cuantas."""
        for nombre, v, lo, hi in (("La pausa mínima", minimo, 0.2, 30.0), ("La pausa que queda", dejar, 0.0, 5.0)):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
                raise ErrorEdicion("%s va de %s a %s segundos." % (nombre, lo, hi))
        if dejar >= minimo:
            raise ErrorEdicion("La pausa que queda tiene que ser más corta que la mínima.")
        if ids is not None and (not isinstance(ids, list) or not all(isinstance(i, str) for i in ids)):
            raise ErrorEdicion("Esas palabras no son válidas.")
        with self._transaccion():
            if self.subtitulos_desactualizados():
                raise ErrorEdicion("El video cambió después de transcribir: los tiempos de las palabras ya no coinciden. Volvé a transcribir.")
            rangos = [(x["inicio"] + dejar / 2.0, x["fin"] - dejar / 2.0) for x in self.pausas(minimo) if ids is None or x["palabra"] in ids]
            if not rangos:
                raise ErrorEdicion("No hay pausas de %s segundos o más." % str(minimo).replace(".", ","))
            habia = len(rangos)
            if ids is None:
                suena = self.sonido_de_arriba()
                rangos = [(a, b) for a, b in rangos if not any(x < b - TOL and a < y - TOL for x, y in suena)]
            if not rangos:
                raise ErrorEdicion("En esas pausas suena un video de encima: para no cortarlo, quedaron como estaban.")
            r = self.borrar_rangos(rangos)
            return {"pausas": r["tramos"], "duracion": r["duracion"], "salteadas": habia - len(rangos)}

    def sonido_de_arriba(self):
        """Los tramos donde suena un video de encima mientras la voz es la de A1: [(desde, hasta)]. Donde la voz es la de ese mismo video
        (voz_de_arriba) no cuentan: ahi las pausas son las suyas."""
        propios = {}
        for _, c, x, y in self.voz_de_arriba():
            propios.setdefault(c["id"], []).append((x, y))
        arriba = self.grupos_de_arriba()
        return [t for p in self.pistas if p["tipo"] == "audio" and not p.get("silenciada") for c in p["clips"]
                if c["grupo"] in arriba and c["volumen"] > 0 for t in restar_tramos([(c["inicio"], self.fin(c))], propios.get(c["id"], []))]

    def palabra_cambiar(self, wid, texto):
        """Corrige el texto de UNA palabra transcripta (sin cambiarle el tiempo). La frase que la tiene se rearma con el texto nuevo."""
        if not isinstance(texto, str):
            raise ErrorEdicion("La palabra tiene que ser un texto.")
        texto = texto.strip()
        if not texto or len(texto.split()) != 1 or len(texto) > _sub.PALABRA_MAX_LETRAS or "\x00" in texto:
            raise ErrorEdicion("Una palabra son hasta %d letras, sin espacios." % _sub.PALABRA_MAX_LETRAS)
        with self._transaccion():
            w = next((x for x in self.subtitulos["palabras"] if x["id"] == wid), None)
            if w is None:
                raise ErrorEdicion("Esa palabra ya no existe.")
            w["texto"] = texto
            por_id = {x["id"]: x for x in self.subtitulos["palabras"]}
            for f in self.subtitulos["frases"]:
                if wid in (f.get("palabras") or []):
                    f["texto"] = " ".join(por_id[i]["texto"] for i in f["palabras"])[: _sub.TEXTO_MAX]

    def subtitulo_agregar(self, inicio, fin, texto):
        with self._transaccion():
            if len(self.subtitulos["frases"]) >= _sub.FRASES_MAX:
                raise ErrorEdicion("Hay demasiadas frases (el máximo es %d)." % _sub.FRASES_MAX)
            f = self._frase(inicio, fin, texto)
            self.subtitulos["frases"].append(f)
            self._ordenar_frases()
            if not self.subtitulos["huella"]:
                self.subtitulos["huella"] = self.huella_linea()
            return f["id"]

    def subtitulo_cambiar(self, sid, campos):
        """campos: cualquiera de inicio, fin, texto."""
        if not isinstance(campos, dict) or not campos or any(k not in ("inicio", "fin", "texto") for k in campos):
            raise ErrorEdicion("Se puede cambiar el inicio, el final o el texto.")
        with self._transaccion():
            f = next((x for x in self.subtitulos["frases"] if x["id"] == sid), None)
            if f is None:
                raise ErrorEdicion("Esa frase ya no existe.")
            n = self._frase(campos.get("inicio", f["inicio"]), campos.get("fin", f["fin"]), campos.get("texto", f["texto"]))
            if n["texto"].split() != f["texto"].split():
                f.pop("palabras", None)               # le cambiaron el texto a mano: ya no coincide con las palabras medidas
            f["inicio"], f["fin"], f["texto"] = n["inicio"], n["fin"], n["texto"]
            self._ordenar_frases()

    def subtitulos_traducidos(self, cambios):
        """Pone la traduccion (motor/traducir.py) en un solo paso del historial. cambios = [{id, texto, fin?}] o [{id, quitar: True}]:
        cada frase conserva sus tiempos (salvo `fin`, cuando absorbe a una que quedo sin palabras). Las frases traducidas ya no
        coinciden con las palabras medidas: pierden el karaoke, como al cambiarles el texto a mano."""
        if not isinstance(cambios, list) or not cambios or len(cambios) > _sub.FRASES_MAX:
            raise ErrorEdicion("No hay nada traducido para poner.")
        with self._transaccion():
            por_id = {x["id"]: x for x in self.subtitulos["frases"]}
            quitar = set()
            for c in cambios:
                if not isinstance(c, dict) or c.get("id") not in por_id:
                    raise ErrorEdicion("Los subtítulos cambiaron mientras se traducían. Volvé a traducir.")
                f = por_id[c["id"]]
                if c.get("quitar"):
                    quitar.add(c["id"])
                    continue
                n = self._frase(f["inicio"], c.get("fin", f["fin"]), c.get("texto"))
                f.pop("palabras", None)
                f["fin"], f["texto"] = n["fin"], n["texto"]
            self.subtitulos["frases"] = [x for x in self.subtitulos["frases"] if x["id"] not in quitar]
            self._ordenar_frases()
            return {"frases": len(self.subtitulos["frases"])}

    def subtitulo_quitar(self, sid):
        with self._transaccion():
            antes = len(self.subtitulos["frases"])
            self.subtitulos["frases"] = [x for x in self.subtitulos["frases"] if x["id"] != sid]
            if len(self.subtitulos["frases"]) == antes:
                raise ErrorEdicion("Esa frase ya no existe.")

    def subtitulos_borrar(self):
        with self._transaccion():
            self.subtitulos["frases"] = []
            self.subtitulos["palabras"] = []
            self.subtitulos["huella"] = ""

    def subtitulos_estilo(self, params):
        with self._transaccion():
            try:
                self.subtitulos["estilo"] = _sub.limpiar_estilo(params, self.subtitulos["estilo"])
            except _sub.ErrorSubtitulo as e:
                raise ErrorEdicion(str(e))

    def subtitulos_al_dia(self):
        """La persona confirma que las frases estan bien aunque el montaje haya cambiado."""
        with self._transaccion():
            self.subtitulos["huella"] = self.huella_linea()

    def dividir_varios(self, tiempos):
        """Corta en todos los segundos dados (por ejemplo, en los cambios de escena), en UN solo paso del historial."""
        if not isinstance(tiempos, list) or not tiempos or len(tiempos) > 2000 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in tiempos):
            raise ErrorEdicion("Los cortes tienen que ser una lista de segundos.")
        with self._transaccion():
            hechos = 0
            for x in sorted(set(round(float(v), 3) for v in tiempos)):
                if not (0 + TOL < x < self.duracion() - TOL):
                    continue
                if self._dividir_en(x, None):
                    hechos += 1
            if not hechos:
                raise ErrorEdicion("En esos lugares no había nada para cortar.")
            return hechos

    # ---------------------------------------------------------- transiciones

    def _vecinos(self, pista, i):
        """(clip anterior pegado al i, o None)."""
        if i <= 0:
            return None
        a, c = pista["clips"][i - 1], pista["clips"][i]
        return a if abs(self.fin(a) - c["inicio"]) < TOL else None

    def _limite_transicion(self, pista, i):
        """Duracion maxima de la transicion de entrada del clip i de la pista (0 si no se puede), SIN contar la que ya tenga.
        Esta centrada en el corte: usa la mitad de la duracion de imagen/sonido que SOBRA a cada lado (fuera del tramo usado)
        y esa mitad tambien tiene que caber dentro de cada clip, junto con la mitad de las otras transiciones del clip."""
        a = self._vecinos(pista, i)
        if a is None:
            return 0.0
        c = pista["clips"][i]
        if a.get("reversa") or c.get("reversa"):
            return 0.0                              # una transicion sobre material al reves no tiene sentido (y confunde los bordes)
        sobra_a = (self.fuentes[a["fuente"]]["duracion"] - a["hasta"]) / a.get("velocidad", 1.0)
        sobra_b = c["desde"] / c.get("velocidad", 1.0)
        previa_a = (a.get("transicion") or {}).get("duracion", 0.0) / 2 if i - 1 > 0 else 0.0       # su propia entrada
        sig = pista["clips"][i + 1] if i + 1 < len(pista["clips"]) else None
        salida_c = ((sig.get("transicion") or {}).get("duracion", 0.0) / 2
                    if sig is not None and abs(self.fin(c) - sig["inicio"]) < TOL else 0.0)
        mitad = min(sobra_a, sobra_b, self.largo(a) - previa_a, self.largo(c) - salida_c)
        return max(0.0, min(DURACION_TRANSICION_MAX, _r(2 * mitad - 1e-6)))

    def forma_de_clip(self, cid):
        """La forma (ancho / alto) con que se ve la imagen de un clip de video: la de su archivo (como se ve: con el giro del
        celular) después de los efectos que la cambian (rotar, recortar los bordes). None si del archivo no se saben las medidas
        (un proyecto viejo). La página la usa para dibujar el recuadro de un video de encima con la misma forma que el exportador."""
        _, c = self.clip(cid)
        f = self.fuentes.get(c["fuente"]) or {}
        w, h = f.get("ancho"), f.get("alto")
        if isinstance(w, bool) or isinstance(h, bool) or not isinstance(w, (int, float)) or not isinstance(h, (int, float)) or w <= 0 or h <= 0:
            return None
        for e in c.get("efectos", []):
            if e.get("activo", True) and _fx.categoria(e["tipo"]) == "video" and _fx.etapa(e["tipo"]) == "antes":
                w, h = _fx.dims_tras(e["tipo"], e["params"], w, h)
        return round(w / float(h), 6) if h > 0 else None

    def transicion_maxima(self, cid):
        """Lo que la interfaz necesita saber para ofrecer (o no) una transicion en la entrada de este clip."""
        p, c = self.clip(cid)
        if self.es_de_arriba(p):
            return 0.0                                  # la de un video de encima es otra cosa: ver transiciones_de_arriba
        return round(self._limite_transicion(p, p["clips"].index(c)), 3)

    # Un video de encima (V2, V3) tiene hasta dos transiciones, contra lo que se vea debajo en ese momento: `transicion` al entrar, como
    # los demás, y `transicion_salida` al salir. No usan otro clip ni imagen de más: duran lo que duran, adentro del clip.

    @staticmethod
    def _campo_transicion(lado):
        if lado not in ("in", "out"):
            raise ErrorEdicion("La transición es de entrada o de salida.")
        return "transicion" if lado == "in" else "transicion_salida"

    def _usado_en(self, pista, c, lado):
        """Los segundos que ya ocupan, en ese borde del clip, un fundido o (en un video de encima) una transición."""
        t = c.get("transicion" if lado == "in" else "transicion_salida") if self.es_de_arriba(pista) else None
        return max(c["fade_" + lado], (t or {}).get("duracion", 0.0))

    def transiciones_de_arriba(self, cid):
        """Para el panel de un video de encima, por lado ("in" y "out"): {"max": lo que puede durar, "ofrece": lo que dura el rato en que
        se pisa con el clip de abajo que termina (o empieza) ahí; 1 segundo si el de abajo sigue}."""
        p, c = self.clip(cid)
        out = {}
        for lado in ("in", "out"):
            tope = max(0.0, min(DURACION_TRANSICION_MAX, self.largo(c) - self._usado_en(p, c, "out" if lado == "in" else "in")))
            cruces = [n for _, _, n in self._los_de_abajo(p, c, lado) if n >= _fx.DURACION_TRANSICION[0]]
            out[lado] = {"max": round(tope, 3), "ofrece": round(min(tope, max(cruces) if cruces else 1.0), 3)}
        return out

    def _los_de_abajo(self, pista, c, lado):
        """Los clips de video de más abajo que terminan cuando entra (lado "in") o empiezan cuando sale ("out") el clip `c`: a no más de lo
        que puede durar una transición de ese borde. [(pista, clip, segundos que se pisan)]. Uno que sigue en otro pegado no termina ahí."""
        ini, fin = c["inicio"], self.fin(c)
        out = []
        for p in self.pistas:
            if p["tipo"] != "video" or p["id"] >= pista["id"]:
                continue
            for i, x in enumerate(p["clips"]):
                if lado == "in":
                    sig = p["clips"][i + 1] if i + 1 < len(p["clips"]) else None
                    n, pegado = self.fin(x) - ini, sig is not None and sig["inicio"] - self.fin(x) < HUECO_MINIMO
                else:
                    n, pegado = fin - x["inicio"], i > 0 and x["inicio"] - self.fin(p["clips"][i - 1]) < HUECO_MINIMO
                if TOL < n <= min(DURACION_TRANSICION_MAX, self.largo(c)) + TOL and not pegado:
                    out.append((p, x, n))
        return out

    def _cruzar_sonido(self, clips, lado, antes, ahora):
        """El sonido acompaña a la transición de un video de encima con fundidos comunes: el suyo, y el del clip de abajo que termina (o
        empieza) en ese rato. Solo toca un fundido que no estaba, o que había puesto la transición de antes (el mismo largo)."""
        pv, v = next((p, c) for p, c in clips if self.es_de_arriba(p))

        def poner(c, l, valor):
            if c["fade_" + l] < TOL or (antes > 0 and abs(c["fade_" + l] - antes) < 1e-3):
                otro = c["fade_out" if l == "in" else "fade_in"]
                c["fade_" + l] = _r(max(0.0, min(valor, self.largo(c) - otro)))
        for p, c in clips:
            if p["tipo"] == "audio":
                poner(c, lado, ahora)
        for _, x, _n in self._los_de_abajo(pv, v, lado):
            for p, c in self.clips_del_grupo(x["grupo"]):
                if p["tipo"] == "audio" and abs(c["inicio"] - x["inicio"]) < TOL and abs(self.fin(c) - self.fin(x)) < 0.1:
                    poner(c, "out" if lado == "in" else "in", ahora)

    def poner_transicion(self, grupo, tipo, duracion, lado="in"):
        """Pone (o cambia) la transicion de ENTRADA de un clip (y de su audio enlazado) desde el clip pegado que le precede.
        No cambia la duracion del proyecto. Los fundidos de los dos bordes que se unen se sacan (la transicion ya los reemplaza).
        En un video de encima, `lado` dice si es al entrar ("in") o al salir ("out")."""
        with self._transaccion():
            if tipo not in _fx.TRANSICIONES:
                raise ErrorEdicion("Esa transición no existe.")
            campo = self._campo_transicion(lado)
            duracion = float(duracion)
            lo, hi = _fx.DURACION_TRANSICION
            if not lo <= duracion <= hi:
                raise ErrorEdicion("La transición dura entre %s y %s s." % (str(lo).replace(".", ","), str(hi).replace(".", ",")))
            clips = self.clips_del_grupo(grupo)
            if not clips:
                raise ErrorEdicion("Ese clip ya no existe.")
            if self._de_arriba(clips):
                pista, c = next((p, x) for p, x in clips if self.es_de_arriba(p))
                if tipo not in _fx.TRANSICIONES_ENCIMA:
                    raise ErrorEdicion("Esa transición es solo para la pista principal.")
                tope = self.transiciones_de_arriba(c["id"])[lado]["max"]
                if duracion > tope + 1e-6:
                    raise ErrorEdicion("Ahí solo entra una transición de hasta %s s: el clip no da para más." % str(math.floor(tope * 10 + 1e-6) / 10.0).replace(".", ","))
                antes = (c.get(campo) or {}).get("duracion", 0.0)
                c[campo] = {"tipo": tipo, "duracion": _r(duracion)}
                c["fade_" + lado] = 0.0
                self._cruzar_sonido(clips, lado, antes, _r(duracion))
                return
            if lado != "in":
                raise ErrorEdicion("En la pista principal la transición se pone en la entrada del clip que sigue.")
            puesta, maximo = False, 0.0
            for pista, c in clips:
                i = pista["clips"].index(c)
                tope = self._limite_transicion(pista, i)
                maximo = max(maximo, tope)
                if tope <= 0.0:
                    continue
                if duracion > tope + 1e-6:
                    raise ErrorEdicion("Ahí solo entra una transición de hasta %s s: no sobra más imagen o sonido a los lados del corte."
                                       % str(round(tope, 1)).replace(".", ","))
                a = self._vecinos(pista, i)
                c["transicion"] = {"tipo": tipo, "duracion": _r(duracion)}
                c["fade_in"] = 0.0
                a["fade_out"] = 0.0
                puesta = True
            if not puesta:
                raise ErrorEdicion("Para una transición hace falta otro clip pegado antes y que sobre imagen o sonido a los lados del corte.")

    def quitar_transicion(self, grupo, lado="in"):
        with self._transaccion():
            campo = self._campo_transicion(lado)
            clips = self.clips_del_grupo(grupo)
            if not clips:
                raise ErrorEdicion("Ese clip ya no existe.")
            if not any(c.get(campo) for _, c in clips):
                raise ErrorEdicion("Ese clip no tiene transición de entrada." if lado == "in" else "Ese clip no tiene transición de salida.")
            if self._de_arriba(clips):
                c = next(x for p, x in clips if self.es_de_arriba(p))
                antes = c[campo]["duracion"]
                self._sacar_transicion(c, campo)
                self._cruzar_sonido(clips, lado, antes, 0.0)
                return
            for _, c in clips:
                c["transicion"] = None

    @staticmethod
    def _sacar_transicion(c, campo):
        if campo == "transicion":
            c["transicion"] = None
        else:
            c.pop("transicion_salida", None)            # el campo existe solo en el clip que la tiene

    def _normalizar_transiciones(self):
        """Saca las transiciones que dejaron de tener sentido (se borro el clip anterior, ya no estan pegados, o no sobra
        material). Se llama al terminar cada operacion, dentro de su mismo paso de deshacer."""
        for pista in self.pistas:
            for i, c in enumerate(pista["clips"]):
                if self.es_de_arriba(pista):
                    self._acotar_transiciones(c)
                    continue
                t = c.get("transicion")
                if t and (self._vecinos(pista, i) is None or t["duracion"] > self._limite_transicion(pista, i) + 1e-4):
                    c["transicion"] = None

    def _acotar_transiciones(self, c):
        """Un video de encima que quedó más corto: sus transiciones y fundidos no pueden pasar de su largo. Primero cede la salida."""
        libre = self.largo(c)
        for lado, campo in (("in", "transicion"), ("out", "transicion_salida")):
            t = c.get(campo)
            if not t:
                libre = max(0.0, libre - c["fade_" + lado])
                continue
            otro = c["fade_out"] if lado == "in" and not c.get("transicion_salida") else 0.0
            d = min(t["duracion"], max(0.0, libre - otro))
            if d < _fx.DURACION_TRANSICION[0] - 1e-6:
                self._sacar_transicion(c, campo)
                continue
            if d < t["duracion"] - 1e-9:
                c[campo] = dict(t, duracion=_r(math.floor(d * 1e6) / 1e6))
            libre -= c[campo]["duracion"]

    def _podar_pistas(self):
        """Una pista extra que se quedo sin clips desaparece: las de audio (A2...) y las de video de arriba (V2, V3). V1 y A1 son
        fijas. Deshacer la devuelve."""
        self.pistas = [p for p in self.pistas if p["clips"] or p["id"] in ("V1", "A1")]

    # ---------------------------------------------------------- audio extra

    def agregar_audio(self, fid, inicio=0.0, desde=0.0, hasta=None):
        """Pone un audio (otro archivo, o las pistas de uno) en la linea de tiempo, en una pista extra."""
        with self._transaccion():
            f = self.fuentes[fid]
            if f["pistas_audio"] < 1 and f["tipo"] != "audio":
                raise ErrorEdicion("Ese archivo no tiene audio.")
            hasta = f["duracion"] if hasta is None else min(float(hasta), f["duracion"])
            desde = max(0.0, float(desde))
            if hasta - desde < TOL:
                raise ErrorEdicion("Ese tramo de audio no tiene duración.")
            inicio = max(0.0, float(inicio))
            destino = self._pista_extra_libre(inicio, inicio + (hasta - desde))
            c = self._clip(fid, desde, hasta, inicio, self._nuevo_grupo(), pista_audio=0)
            c["ancla"] = self._ancla_para(c["inicio"], self.fin(c))
            destino["clips"].append(c)
            destino["clips"].sort(key=lambda x: x["inicio"])
            return c["id"]

    def _pista_extra_libre(self, inicio, fin, preferida=None, excepto=None, de_arriba=False, silenciada=False):
        """Una pista de audio extra donde el tramo inicio..fin no pisa nada (la preferida primero); si no hay, una nueva.

        `de_arriba`: es para el sonido de un video de arriba. Ese sonido y los audios sueltos (la música, una locución) no comparten
        pista: silenciar una pista, o que baje cuando habla la voz, vale para la pista entera, y la voz de un video puesto encima
        quedaba muda o bajaba junto con la música. Tampoco se lo pone en una pista silenciada o que baja con la voz; si ya estaba
        en una así (la silenció la persona), ahí se queda. `silenciada`: al revés, que esté silenciada (el sonido viene de una que lo está)."""
        arriba = self.grupos_de_arriba()

        def libre(p):
            if any(c is not excepto and c["inicio"] < fin - TOL and inicio < self.fin(c) - TOL for c in p["clips"]):
                return False
            if not de_arriba:
                return p is preferida or not any(c["grupo"] in arriba for c in p["clips"])
            if any(c is not excepto and c["grupo"] not in arriba for c in p["clips"]):
                return False
            return p is preferida or (bool(p.get("silenciada")) == silenciada and not (p.get("ducking") or {}).get("activo"))
        extras = [p for p in self.pistas if p["tipo"] == "audio" and p["id"] != "A1"]
        if preferida is not None:
            extras.sort(key=lambda p: p is not preferida)
        for p in extras:
            if libre(p):
                return p
        usados = {p["id"] for p in self.pistas}
        n = 2
        while "A%d" % n in usados:
            n += 1
        destino = {"id": "A%d" % n, "tipo": "audio", "nombre": "Audio %d" % n, "silenciada": silenciada, "clips": []}
        self.pistas.append(destino)
        return destino

    def colocar_audio(self, cid, inicio):
        """Pone un audio extra en un lugar exacto (lo usa «Sincronizar por el sonido»). Si el lugar queda antes del cero
        (la grabación arrancó antes que la cámara), se le recorta el principio. Si pisa otro audio de su pista, pasa a otra.
        Devuelve lo que se recortó, en segundos."""
        with self._transaccion():
            p, c = self.clip(cid)
            if p["tipo"] != "audio" or p["id"] == "A1" or len(self.clips_del_grupo(c["grupo"])) > 1:
                raise ErrorEdicion("Solo se puede colocar un audio de una pista extra que no esté enlazado al video.")
            inicio = float(inicio)
            recorte = 0.0
            if inicio < 0:
                recorte = -inicio
                if c["desde"] + recorte * c.get("velocidad", 1.0) >= c["hasta"] - TOL:
                    raise ErrorEdicion("Ese audio termina antes de que empiece el video: no hay nada en común.")
                c["desde"] = _r(c["desde"] + recorte * c.get("velocidad", 1.0))
                self._acotar_fundidos(c)
                inicio = 0.0
            c["inicio"] = _r(inicio)
            c["ancla"] = "video"                                   # es el sonido de lo que se ve: tiene que ir con la imagen
            destino = self._pista_extra_libre(c["inicio"], self.fin(c), preferida=p, excepto=c)
            if destino is not p:
                p["clips"].remove(c)
                destino["clips"].append(c)
            destino["clips"].sort(key=lambda x: x["inicio"])
            self._podar_pistas()
            return _r(recorte)

    def mover_clip(self, cid, inicio, pista=None, tope=PISTAS_DE_VIDEO_MAX):
        """Mueve un clip suelto: un audio extra que no esté enlazado a video, o un video de arriba, que se mueve con su audio.
        `pista` (solo para un video de arriba): a qué pista de arriba va ("V2" o "V3"); sin eso se queda en la suya. `tope`:
        cuántas pistas de video puede haber en total en este sistema. Si pisa otro clip, no se puede; el audio enlazado de un
        video de arriba, si no entra en su pista, pasa a otra."""
        with self._transaccion():
            p, c = self.clip(cid)
            clips = self.clips_del_grupo(c["grupo"])
            if self._de_arriba(clips):
                return self._mover_de_arriba(clips, inicio, pista, tope)
            if pista is not None:
                raise ErrorEdicion("Solo un video de encima se puede cambiar de pista.")
            if p["tipo"] != "audio" or len(clips) > 1:
                raise ErrorEdicion("Ese clip está enlazado al video: cortalo o borralo con el video.")
            inicio = max(0.0, float(inicio))
            fin = inicio + self.largo(c)
            for o in p["clips"]:
                if o is not c and o["inicio"] < fin - TOL and inicio < self.fin(o) - TOL:
                    raise ErrorEdicion("Se superpone con otro audio de la misma pista.")
            c["inicio"] = _r(inicio)
            p["clips"].sort(key=lambda x: x["inicio"])

    def _mover_de_arriba(self, clips, inicio, pista, tope):
        """Lleva un video de arriba (con su audio) a `inicio`, y a la pista de arriba `pista` si se pide. Dentro de una transacción."""
        if isinstance(inicio, bool) or not isinstance(inicio, (int, float)) or not math.isfinite(inicio) or inicio > LUGAR_MAX:
            raise ErrorEdicion("El lugar donde ponerlo no es válido.")
        self._tope_valido(tope)
        self._pista_de_arriba_valida(pista, tope)
        pv, cv = next((p, c) for p, c in clips if self.es_de_arriba(p))
        inicio = _r(max(0.0, float(inicio)))
        fin = _r(inicio + self.largo(cv))
        # la imagen: en la pista pedida (o en la suya), sin pisar a nadie
        destino = pv if pista in (None, pv["id"]) else next((x for x in self.pistas if x["id"] == pista), None)
        if destino is None:
            destino = {"id": pista, "tipo": "video", "nombre": "Video %s" % pista[1:], "silenciada": False, "clips": []}
            self.pistas.append(destino)
        if any(o is not cv and o["inicio"] < fin - TOL and inicio < self.fin(o) - TOL for o in destino["clips"]):
            raise ErrorEdicion("Se superpone con otro video de esa pista.")
        if destino is not pv:
            pv["clips"].remove(cv)
            destino["clips"].append(cv)
        cv["inicio"] = inicio
        destino["clips"].sort(key=lambda x: x["inicio"])
        # el sonido enlazado va con ella; si en su pista no entra, pasa a otra de audio extra
        for p, c in clips:
            if c is cv:
                continue
            c["inicio"] = inicio
            otra = self._pista_extra_libre(inicio, self.fin(c), preferida=p, excepto=c, de_arriba=True)
            if otra is not p:
                p["clips"].remove(c)
                otra["clips"].append(c)
            otra["clips"].sort(key=lambda x: x["inicio"])
        self._podar_pistas()
        return {"inicio": inicio, "fin": fin, "pista": destino["id"]}

    def pasar_arriba(self, grupo, inicio=None, pista=None, tope=PISTAS_DE_VIDEO_MAX):
        """Pasa un clip de la pista principal a una de arriba, con su sonido: su lugar queda en negro y no se corre nada. Entra a pantalla
        completa, con sus efectos, su velocidad y sus fundidos (que arriba dejan ver lo de abajo). `inicio`: donde va (sin eso, en el
        mismo instante). `pista`: "V2" o "V3" (sin eso, la primera con lugar). `tope`: cuantas pistas de video puede haber en este
        sistema. Devuelve {"clip", "grupo", "pista", "inicio", "fin"}."""
        clips = self.clips_del_grupo(grupo)
        if not clips:
            raise ErrorEdicion("Ese clip ya no existe.")
        v = next((c for p, c in clips if p["id"] == "V1"), None)
        if v is None:
            raise ErrorEdicion("Eso es para un clip de video de la pista principal.")
        self._tope_valido(tope)
        self._pista_de_arriba_valida(pista, tope)
        if inicio is not None and (isinstance(inicio, bool) or not isinstance(inicio, (int, float)) or not math.isfinite(inicio) or inicio > LUGAR_MAX):
            raise ErrorEdicion("El lugar donde ponerlo no es válido.")
        with self._transaccion():
            inicio = v["inicio"] if inicio is None else _r(max(0.0, float(inicio)))
            fin = _r(inicio + self.largo(v))
            self.pista("V1")["clips"].remove(v)
            destino = self._pista_de_arriba_libre(inicio, fin, tope, preferida=pista)
            if destino is None:
                if tope < PISTAS_DE_VIDEO_MAX:
                    raise ErrorEdicion("En el teléfono entra un solo video encima a la vez: en ese lugar ya hay uno.")
                raise ErrorEdicion("En ese lugar ya no entra otro video encima: corré o acortá los que hay.")
            if pista is not None and destino["id"] != pista:
                raise ErrorEdicion("Se superpone con otro video de esa pista.")
            v["capa"] = {"params": _fx.defectos(CAPA)}
            v["inicio"], v["transicion"] = inicio, None
            destino["clips"].append(v)
            destino["clips"].sort(key=lambda x: x["inicio"])
            for p, c in clips:
                if c is v:
                    continue
                p["clips"].remove(c)
                c["inicio"], c["transicion"] = inicio, None
                otra = self._pista_extra_libre(inicio, fin, preferida=None if p["id"] == "A1" else p, de_arriba=True, silenciada=bool(p.get("silenciada")))
                otra["clips"].append(c)
                otra["clips"].sort(key=lambda x: x["inicio"])
            self._podar_pistas()
            return {"clip": v["id"], "grupo": grupo, "pista": destino["id"], "inicio": inicio, "fin": fin}

    def bajar_a_la_principal(self, grupo, t=None):
        """Pasa un video de arriba a la pista principal, con su sonido. Empieza en el segundo `t` (sin eso, donde estaba): en un tramo en
        negro, ahi, sin correr nada (si no entra, no se puede); sobre un clip, en el corte mas cercano, y lo que sigue se corre en todas
        las pistas (si ese corte da a un tramo en negro donde entra, usa el negro). En la principal va a pantalla completa: pierde su
        recuadro, su opacidad y las claves de su lugar (`perdio_lugar`). Sus bordes se llevan a un cuadro, siempre para adentro.
        Devuelve {"clip", "grupo", "inicio", "fin", "corrio", "perdio_lugar", "perdio_transicion"}."""
        clips = self.clips_del_grupo(grupo)
        if not clips:
            raise ErrorEdicion("Ese clip ya no existe.")
        pv, v = next(((p, c) for p, c in clips if self.es_de_arriba(p)), (None, None))
        if v is None:
            raise ErrorEdicion("Eso es para un video de encima.")
        if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t) or not 0 <= t <= LUGAR_MAX):
            raise ErrorEdicion("El lugar donde ponerlo no es válido.")
        with self._transaccion():
            al_dia = self._marca_de_voz() is not None
            antes = v["inicio"]
            desde, hasta = self._cuadro_adentro(v["fuente"], v["desde"], 1), self._cuadro_adentro(v["fuente"], v["hasta"], -1)
            if hasta - desde < TOL:
                raise ErrorEdicion("Ese pedazo no llega a un cuadro: no se puede poner en la pista principal.")
            inicio = float(t) if t is not None else antes + ((v["hasta"] - hasta) if v.get("reversa") else (desde - v["desde"])) / v.get("velocidad", 1.0)
            perdio = v["capa"]["params"] != _fx.defectos(CAPA) or bool(v["capa"].get("claves"))
            for _, c in clips:
                c["desde"], c["hasta"] = desde, hasta
                self._acotar_fundidos(c)
            pv["clips"].remove(v)
            del v["capa"]
            perdio_transicion = bool(v.get("transicion") or v.get("transicion_salida"))        # eran contra lo de abajo: en la principal van entre dos clips
            v["transicion"] = None
            v.pop("transicion_salida", None)
            if not any(p["id"] == "V1" for p in self.pistas):
                self.pistas.insert(0, {"id": "V1", "tipo": "video", "nombre": "Video", "silenciada": False, "clips": []})
            dur = self.largo(v)
            destino, corre = self._lugar_en_principal(inicio, dur)
            if corre:
                self._correr(destino, dur, {grupo})
            v["inicio"] = destino
            v1 = self.pista("V1")
            v1["clips"].append(v)
            v1["clips"].sort(key=lambda x: x["inicio"])
            for p, c in clips:
                if c is v:
                    continue
                c["inicio"] = destino
                a1 = next((x for x in self.pistas if x["id"] == "A1"), None)
                if a1 is None:
                    a1 = {"id": "A1", "tipo": "audio", "nombre": "Audio", "silenciada": bool(p.get("silenciada")), "clips": []}
                    self.pistas.insert(self.pistas.index(v1) + 1, a1)
                ocupada = any(o["inicio"] < self.fin(c) - TOL and destino < self.fin(o) - TOL for o in a1["clips"])
                if ocupada or bool(a1.get("silenciada")) != bool(p.get("silenciada")):
                    # ahi ya suena algo de la principal, o una de las dos esta silenciada: el sonido se queda en su pista (o en otra)
                    a1 = self._pista_extra_libre(destino, self.fin(c), preferida=p, excepto=c, de_arriba=True, silenciada=bool(p.get("silenciada")))
                if a1 is not p:
                    p["clips"].remove(c)
                    a1["clips"].append(c)
                a1["clips"].sort(key=lambda x: x["inicio"])
            self._despejar()
            self._sin_pisarse()
            self._podar_pistas()
            if al_dia and not corre and abs(destino - antes) < 0.1:      # a lo sumo se arrimo a un cuadro: lo que se dice sigue en su lugar
                self.subtitulos["huella"] = self.huella_linea()
            return {"clip": v["id"], "grupo": grupo, "inicio": destino, "fin": self.fin(v), "corrio": corre, "perdio_lugar": perdio, "perdio_transicion": perdio_transicion}

    def _pista_de_arriba_valida(self, pista, tope):
        if pista is not None and pista not in PISTAS_DE_ARRIBA[:tope - 1]:
            if pista in PISTAS_DE_ARRIBA:
                raise ErrorEdicion("En el teléfono hay una sola pista de video encima.")
            raise ErrorEdicion("Esa pista no es una de las de encima.")

    def eliminar_clip(self, cid):
        """Saca un clip suelto SIN cerrar el hueco (no mueve nada mas): un audio extra, o un video de arriba con su audio."""
        with self._transaccion():
            p, c = self.clip(cid)
            clips = self.clips_del_grupo(c["grupo"])
            if self._de_arriba(clips):
                suyos = {clip["id"] for _, clip in clips}
                hablaba = [(x, y) for _, clip, x, y in self.voz_de_arriba() if clip["id"] in suyos] if self._marca_de_voz() else None
                for pista, clip in clips:
                    pista["clips"].remove(clip)
                self._podar_pistas()
                if hablaba:                                   # lo que decia se va con el; el resto sigue en su lugar
                    for x, y in hablaba:
                        self._correr_palabras(x, y, cerrar=False)
                    self.subtitulos["huella"] = self.huella_linea()
                return
            if p["tipo"] != "audio" or len(clips) > 1:
                raise ErrorEdicion("Ese clip está enlazado al video: borralo con el video.")
            p["clips"].remove(c)
            self._podar_pistas()

    def desenlazar(self, grupo):
        with self._transaccion():
            clips = self.clips_del_grupo(grupo)
            if len(clips) < 2:
                raise ErrorEdicion("Ese clip no está enlazado a nada.")
            for _, c in clips[1:]:
                c["grupo"] = self._nuevo_grupo()
                if any(p["tipo"] == "audio" and c is x for p, x in clips):
                    c["ancla"] = "video"                           # separado para cortarlo aparte, pero sigue en su lugar con la imagen

    # ----------------------------------------------------------- validacion

    def validar(self):
        """Lista de problemas (vacia si todo esta bien). Las pruebas la llaman despues de cada operacion."""
        malos = []

        def numero(x):
            return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

        # Primero los tipos: un proyecto guardado puede venir dañado (o armado a proposito) con NaN, textos donde va un numero o valores
        # absurdos; las comparaciones de abajo los dejarian pasar (toda comparacion con NaN da falso).
        if not isinstance(self.salida, dict) or not isinstance(self.salida.get("formato", "original"), str):
            malos.append("formato de salida invalido")
        for fid, f in self.fuentes.items():
            if isinstance(f, dict) and isinstance(f.get("ruta"), str) and es_ruta_de_red(f["ruta"]):
                malos.append("fuente %s: ruta de red" % fid)
            if (not isinstance(f, dict) or f.get("tipo") not in ("video", "audio") or not isinstance(f.get("ruta"), str)
                    or not numero(f.get("duracion")) or not 0 <= f["duracion"] <= 1e6):
                malos.append("fuente %s: datos invalidos" % fid)
            elif "foto" in f and (not isinstance(f["foto"], dict) or not isinstance(f["foto"].get("ruta"), str)):
                malos.append("fuente %s: la foto no es valida" % fid)
        for p in self.pistas:
            if not isinstance(p, dict) or p.get("tipo") not in ("video", "audio") or not isinstance(p.get("clips"), list):
                malos.append("pista invalida")
                continue
            if p["tipo"] == "video" and p.get("id") != "V1" and p.get("id") not in PISTAS_DE_ARRIBA:
                # tambien es el tope: tres pistas de video (un proyecto armado a proposito no puede pedir cientos de capas)
                malos.append("pista de video desconocida: %s" % (p.get("id"),))
                continue
            for c in p["clips"]:
                if not isinstance(c, dict) or not isinstance(c.get("id"), str):
                    malos.append("clip invalido")
                    continue
                for campo in ("inicio", "desde", "hasta", "fade_in", "fade_out", "volumen"):
                    if not numero(c.get(campo)):
                        malos.append("%s: «%s» no es un numero" % (c["id"], campo))
                if numero(c.get("volumen")) and not 0.0 <= c["volumen"] <= 4.0:
                    malos.append("%s: volumen fuera de rango" % c["id"])
                if numero(c.get("fade_in")) and numero(c.get("fade_out")) and (c["fade_in"] < 0 or c["fade_out"] < 0):
                    malos.append("%s: fundido negativo" % c["id"])
                if "claves" in c:
                    try:
                        cl = c["claves"]
                        if (not isinstance(cl, dict) or not cl or set(cl) != {"volumen"} or p["tipo"] != "audio"
                                or _cl.limpiar(cl["volumen"], 0.0, 4.0, curvas=True) != cl["volumen"] or not cl["volumen"]):
                            malos.append("%s: claves invalidas" % c["id"])
                    except _cl.ErrorClaves:
                        malos.append("%s: claves invalidas" % c["id"])
                # los campos que llegan como texto al grafo de FFmpeg: solo valores de su lista
                if c.get("curva_in", "tri") not in CURVAS or c.get("curva_out", "tri") not in CURVAS:
                    malos.append("%s: curva de fundido desconocida" % c["id"])
                if c.get("color_fundido", "negro") not in COLORES_FUNDIDO:
                    malos.append("%s: color de fundido desconocido" % c["id"])
                if not isinstance(c.get("fuente"), str) or not isinstance(c.get("grupo", ""), str):
                    malos.append("%s: fuente o grupo invalidos" % c["id"])
                for campo in ("mantener_tono", "reversa"):
                    if not isinstance(c.get(campo, False), bool):
                        malos.append("%s: «%s» no es si o no" % (c["id"], campo))
                if c.get("interpolar", False) not in (False, True, "ia") or isinstance(c.get("interpolar"), int) and not isinstance(c.get("interpolar"), bool):
                    malos.append("%s: interpolar invalido" % c["id"])
                t = c.get("transicion")
                if t is not None and (not isinstance(t, dict) or t.get("tipo") not in _fx.TRANSICIONES or not numero(t.get("duracion"))
                                      or not 0 < t["duracion"] <= DURACION_TRANSICION_MAX + 1e-3):
                    malos.append("%s: transicion invalida" % c["id"])
                ef = c.get("efectos", [])
                if not isinstance(ef, list) or not all(isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("tipo"), str)
                                                       and isinstance(e.get("params"), dict) for e in ef):
                    malos.append("%s: efectos invalidos" % c["id"])
                if "ancla" in c and (p["tipo"] != "audio" or c["ancla"] not in ANCLAS):
                    malos.append("%s: ancla invalida" % c["id"])
                if "pista_audio" in c and (isinstance(c["pista_audio"], bool) or not isinstance(c["pista_audio"], int) or not 0 <= c["pista_audio"] < 64):
                    malos.append("%s: pista de audio invalida" % c["id"])
                # el lugar en la imagen: lo llevan todos los clips de las pistas de video de arriba, y nadie mas
                if self.es_de_arriba(p):
                    capa = c.get("capa")
                    try:
                        if (not isinstance(capa, dict) or set(capa) - {"params", "claves"} or not isinstance(capa.get("params"), dict)
                                or _fx.limpiar_params(CAPA, capa["params"], base={}) != capa["params"]
                                or set(capa["params"]) != set(_fx.defectos(CAPA))
                                or ("claves" in capa and (not capa["claves"] or _fx.limpiar_claves(CAPA, capa["claves"]) != capa["claves"]))):
                            malos.append("%s: el lugar en la imagen no es valido" % c["id"])
                    except _fx.ErrorEfecto:
                        malos.append("%s: el lugar en la imagen no es valido" % c["id"])
                    ts = c.get("transicion_salida")
                    if ts is not None and (not isinstance(ts, dict) or not numero(ts.get("duracion")) or not 0 < ts["duracion"] <= DURACION_TRANSICION_MAX + 1e-3):
                        malos.append("%s: transicion de salida invalida" % c["id"])
                    if any(isinstance(x, dict) and (x.get("tipo") not in _fx.TRANSICIONES_ENCIMA or set(x) != {"tipo", "duracion"}) for x in (t, ts)):
                        malos.append("%s: una transicion que no va en un video de encima" % c["id"])
                    if c["inicio"] > LUGAR_MAX:
                        malos.append("%s: un video de arriba demasiado lejos" % c["id"])
                elif "capa" in c:
                    malos.append("%s: lugar en la imagen en un clip que no esta en una pista de video de arriba" % c["id"])
                elif "transicion_salida" in c:
                    malos.append("%s: transicion de salida en un clip que no esta en una pista de video de arriba" % c["id"])
        if malos:
            return malos
        ids = set()
        ids_pista = [p["id"] for p in self.pistas]
        if len(ids_pista) != len(set(ids_pista)):
            malos.append("ids de pista repetidos: %s" % ids_pista)
        for p in self.pistas:
            previo = None
            for c in p["clips"]:
                if c["id"] in ids:
                    malos.append("id repetido %s" % c["id"])
                ids.add(c["id"])
                f = self.fuentes.get(c["fuente"])
                if f is None:
                    malos.append("%s: fuente inexistente" % c["id"])
                    continue
                if c["hasta"] - c["desde"] < TOL:
                    malos.append("%s: clip sin duracion" % c["id"])
                v = c.get("velocidad", 1.0)
                if not isinstance(v, (int, float)) or isinstance(v, bool) or not VELOCIDAD[0] - 1e-6 <= v <= VELOCIDAD[1] + 1e-6:
                    malos.append("%s: velocidad fuera de rango (%s)" % (c["id"], v))
                if c.get("reversa") and c.get("transicion") and not self.es_de_arriba(p):
                    malos.append("%s: un clip al reves con transicion" % c["id"])
                if c["desde"] < -TOL or c["hasta"] > f["duracion"] + TOL:
                    malos.append("%s: se sale de la fuente (%s-%s de %s)" % (c["id"], c["desde"], c["hasta"], f["duracion"]))
                if c["inicio"] < -TOL:
                    malos.append("%s: empieza antes de cero" % c["id"])
                if previo is not None and c["inicio"] < self.fin(previo) - TOL:
                    malos.append("%s: se superpone con %s" % (c["id"], previo["id"]))
                if c["fade_in"] + c["fade_out"] > self.largo(c) + TOL:
                    malos.append("%s: los fundidos pasan del largo del clip" % c["id"])
                if p["id"] == "V1" and f["tipo"] == "video" and f.get("tiempos"):          # los de arriba se cortan por tiempo
                    for borde in (c["desde"], c["hasta"]):
                        if self._limite_cuadro(c["fuente"], borde) != _r(borde):
                            malos.append("%s: el borde %s no cae en un limite de cuadro" % (c["id"], borde))
                previo = c
        ids_efecto = set()
        for p in self.pistas:
            for c in p["clips"]:
                for e in c.get("efectos", []):
                    if e["id"] in ids_efecto:
                        malos.append("id de efecto repetido %s" % e["id"])
                    ids_efecto.add(e["id"])
                    try:
                        if _fx.categoria(e["tipo"]) != p["tipo"]:
                            malos.append("%s: el efecto %s no es de %s" % (c["id"], e["tipo"], p["tipo"]))
                        _fx.limpiar_params(e["tipo"], e["params"], base=_fx.defectos(e["tipo"]))
                        if "claves" in e and (not e["claves"] or _fx.limpiar_claves(e["tipo"], e["claves"]) != e["claves"]):
                            malos.append("%s: claves del efecto %s mal guardadas" % (c["id"], e["id"]))
                    except _fx.ErrorEfecto as err:
                        malos.append("%s: efecto %s invalido (%s)" % (c["id"], e.get("tipo"), err))
        for p in self.pistas:
            for i, c in enumerate(p["clips"]):
                if self.es_de_arriba(p):
                    if (c.get("transicion") or c.get("transicion_salida")) and self._usado_en(p, c, "in") + self._usado_en(p, c, "out") > self.largo(c) + 1e-3:
                        malos.append("%s: las transiciones duran mas que el clip" % c["id"])
                    continue
                t = c.get("transicion")
                if not t:
                    continue
                if t.get("tipo") not in _fx.TRANSICIONES or not isinstance(t.get("duracion"), (int, float)):
                    malos.append("%s: transicion invalida" % c["id"])
                elif self._vecinos(p, i) is None:
                    malos.append("%s: transicion sin clip pegado antes" % c["id"])
                elif t["duracion"] > self._limite_transicion(p, i) + 1e-3:
                    malos.append("%s: la transicion dura mas de lo que sobra a los lados del corte" % c["id"])
        # los clips enlazados tienen que coincidir
        grupos = {}
        for p in self.pistas:
            for c in p["clips"]:
                grupos.setdefault(c["grupo"], []).append(c)
        arriba = self.grupos_de_arriba()
        for p in self.pistas:
            for c in p["clips"]:
                if c["grupo"] in arriba and p["id"] in ("V1", "A1"):
                    malos.append("grupo %s: mezcla el bloque principal con una pista de video de arriba" % c["grupo"])
        for g, cs in grupos.items():
            if g in arriba and sum(1 for p in self.pistas if self.es_de_arriba(p) for c in p["clips"] if c["grupo"] == g) > 1:
                malos.append("grupo %s: mas de un video de arriba" % g)
            if len(cs) > 1:
                base = cs[0]
                for o in cs[1:]:
                    if abs(o["inicio"] - base["inicio"]) > TOL or abs(self.largo(o) - self.largo(base)) > TOL:
                        malos.append("grupo %s: los clips enlazados no coinciden" % g)
                    if o["fuente"] == base["fuente"] and abs(o["desde"] - base["desde"]) > TOL:
                        malos.append("grupo %s: el video y el audio salen de instantes distintos de la fuente" % g)
        from motor import objetos as _obj
        for oid, o in self.objetos.items():
            try:
                if (not isinstance(o, dict) or o.get("id") != oid or o.get("fuente") not in self.fuentes
                        or _obj.limpiar_pista(o.get("pista")) != o["pista"]):
                    malos.append("objeto %s invalido" % oid)
            except _obj.ErrorObjetos:
                malos.append("objeto %s con la pista mala" % oid)
        for p in self.pistas:
            for c in p["clips"]:
                for e in c.get("efectos", []):
                    if e["params"].get("objeto") and e["params"]["objeto"] not in self.objetos:
                        malos.append("%s: el efecto %s usa un objeto que no existe" % (c["id"], e["id"]))
        if self.ritmo != ritmo_limpio(self.ritmo, self.fuentes):
            malos.append("ritmo: hay marcas invalidas, desordenadas o de un archivo que no esta")
        vistas = set()
        for f in self.subtitulos["frases"]:
            if f["id"] in vistas:
                malos.append("frase repetida: %s" % f["id"])
            vistas.add(f["id"])
            if not (isinstance(f["inicio"], (int, float)) and isinstance(f["fin"], (int, float)) and 0 <= f["inicio"] < f["fin"]):
                malos.append("frase %s con tiempos malos" % f["id"])
            if not isinstance(f["texto"], str) or not f["texto"].strip():
                malos.append("frase %s sin texto" % f["id"])
        if [f["inicio"] for f in self.subtitulos["frases"]] != sorted(f["inicio"] for f in self.subtitulos["frases"]):
            malos.append("las frases no estan en orden")
        pals = self.subtitulos.get("palabras", [])
        ids_p = [w["id"] for w in pals]
        if len(set(ids_p)) != len(ids_p):
            malos.append("palabras repetidas")
        for w in pals:
            if not (isinstance(w["texto"], str) and w["texto"].strip() and 0 <= w["inicio"] <= w["fin"]
                    and w["inicio"] - 1e-6 <= w["voz"] <= w["habla"] <= w["fin"] + 1e-6):
                malos.append("palabra %s con datos malos" % w["id"])
        if [w["inicio"] for w in pals] != sorted(w["inicio"] for w in pals):
            malos.append("las palabras no estan en orden")
        for f in self.subtitulos["frases"]:
            for i in f.get("palabras") or []:
                if i not in ids_p:
                    malos.append("la frase %s usa una palabra que no existe (%s)" % (f["id"], i))
        return malos

    # ------------------------------------------------------------ guardado

    def a_dict(self, partes=PARTES_PARCIALES):
        """Todo el proyecto como datos simples (sin la tabla de tiempos de cada fuente, que es enorme).
        partes: cuales de PARTES_PARCIALES van (las demas siempre van). Los subtitulos y los objetos que van son las copias
        guardadas del historial (no se copian de nuevo si no cambiaron): quien use el resultado NO los puede modificar."""
        d = {"version": version_de(self.pistas),
             "fuentes": {k: {a: b for a, b in v.items() if a != "tiempos"} for k, v in self.fuentes.items()},
             "pistas": copy.deepcopy(self.pistas), "duracion": self.duracion(), "salida": dict(self.salida),
             "n": dict(self._n), "subtitulos_desactualizados": self.subtitulos_desactualizados(),
             "puede_deshacer": self.puede_deshacer(), "puede_rehacer": self.puede_rehacer()}
        for parte in partes:
            d[parte] = self._congelar(parte)
        return d

    def guardar(self, ruta, copia_previa=False, extra=None):
        """Escribe el proyecto en `ruta` sin dejarlo nunca a medias: primero a un archivo temporal, asegurado en el disco, y despues
        lo reemplaza. Con `copia_previa`, el guardado anterior queda como <nombre>.bak. `extra`: datos que viajan aparte (la
        recuperacion anota de que proyecto venia)."""
        d = self.a_dict()
        carpeta = os.path.dirname(os.path.abspath(ruta))
        for f in d["fuentes"].values():
            f.pop("url", None)                      # la direccion local de un audio cambia en cada sesion: no se guarda
            # ademas de la ruta completa, la ruta desde la carpeta del proyecto: se puede mover la carpeta entera a otro disco o
            # a otra PC (con subcarpetas) y el proyecto encuentra sus archivos
            try:
                f["ruta_relativa"] = os.path.relpath(f["ruta"], carpeta).replace(os.sep, "/")
            except (ValueError, TypeError):
                f.pop("ruta_relativa", None)        # otra unidad: no hay ruta relativa
        d.pop("subtitulos_desactualizados", None)
        d.pop("puede_deshacer", None)
        d.pop("puede_rehacer", None)
        if not d.get("ritmo"):
            d.pop("ritmo", None)                    # sin marcas de ritmo el archivo queda igual que el de un Moviola anterior
        if extra:
            d.update(extra)
        tmp = "%s.%d.tmp" % (ruta, os.getpid())     # con el numero de proceso: dos Moviola abiertas no comparten el temporal
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
                f.flush()
                os.fsync(f.fileno())                # que este en el disco antes de reemplazar: un corte de luz no deja el proyecto vacio
            if copia_previa and os.path.isfile(ruta):
                try:
                    shutil.copyfile(ruta, ruta + ".bak")
                except OSError:
                    pass                            # sin copia previa se guarda igual
            os.replace(tmp, ruta)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    @classmethod
    def cargar(cls, ruta, tiempos_de=None):
        """tiempos_de(fuente_dict) -> lista de segundos de cada cuadro (se vuelve a leer del archivo)."""
        try:
            with open(ruta, encoding="utf-8") as f:
                d = json.load(f, parse_constant=_no_es_numero)       # NaN o Infinity: proyecto dañado, igual que al abrir en la ventana
        except (OSError, ValueError, RecursionError) as e:
            raise ErrorEdicion("No pude leer el archivo del proyecto: %s" % e)
        return cls.cargar_dict(d, tiempos_de)

    @classmethod
    def cargar_dict(cls, d, tiempos_de=None):
        """Igual que `cargar`, con los datos ya leidos (el programa puede cambiar de lugar un archivo antes de abrir el proyecto)."""
        if (not isinstance(d, dict) or type(d.get("version")) is not int or d["version"] not in VERSIONES_QUE_ABRE
                or not isinstance(d.get("fuentes"), dict) or not isinstance(d.get("pistas"), list)):
            raise ErrorEdicion("Este archivo no es un proyecto de Moviola (o es de otra versión del programa).")
        # El proyecto nuevo se queda con lo que recibe y lo va a modificar: se copia, por si `d` es de otro proyecto (a_dict
        # entrega las copias guardadas del historial, que no se pueden tocar).
        d = copy.deepcopy(d)
        p = cls()
        for k, v in d["fuentes"].items():
            v = dict(v)
            v.pop("ruta_relativa", None)            # solo sirve para encontrar el archivo al abrir; se vuelve a calcular al guardar
            v["tiempos"] = tiempos_de(v) if (tiempos_de and v["tipo"] == "video") else None
            p.fuentes[k] = v
        p.pistas = d["pistas"]
        for pista in p.pistas:
            for clip in pista["clips"]:
                if pista.get("tipo") == "video" and pista.get("id") != "V1":
                    clip.setdefault("capa", {"params": _fx.defectos(CAPA)})     # un archivo escrito a mano: a pantalla completa
                clip.setdefault("efectos", [])
                clip.setdefault("transicion", None)
                clip.setdefault("velocidad", 1.0)
                clip.setdefault("mantener_tono", True)
                clip.setdefault("interpolar", False)
                if clip["interpolar"] not in (False, True, "ia"):
                    clip["interpolar"] = False
                clip.setdefault("reversa", False)
                clip.setdefault("curva_in", "tri")
                clip.setdefault("curva_out", "tri")
                clip.setdefault("color_fundido", "negro")
        p._despisar()
        p._anclar_viejos()
        p.salida = d.get("salida", {"formato": "original"})
        n = d.get("n") if isinstance(d.get("n"), dict) else {}
        p._n = {k: (v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0)
                for k, v in ((k, n.get(k, 0)) for k in ("clip", "grupo", "fuente", "efecto", "sub", "pal", "objeto"))}
        p.objetos = d.get("objetos") if isinstance(d.get("objetos"), dict) else {}
        p.ritmo = ritmo_limpio(d.get("ritmo"), p.fuentes)
        sub = d.get("subtitulos")
        if sub:
            p.subtitulos = {"frases": list(sub.get("frases", [])), "estilo": _sub.limpiar_estilo(sub.get("estilo", {})), "huella": sub.get("huella", ""),
                            "palabras": list(sub.get("palabras", []))}
            # un proyecto guardado con la 1.0 tiene la huella de TODAS las pistas, y hasta la 2.0 la de A1 sola: si coincide, las frases
            # estan al dia
            if p.subtitulos["huella"] and p.subtitulos["huella"] in (p.huella_linea(todas=True), p.huella_linea(solo_a1=True)):
                p.subtitulos["huella"] = p.huella_linea()
        p._ajustar_contadores()
        return p

    def _despisar(self):
        """Hasta la 2.0 un corte podia dejar pisadas, por menos de un cuadro, las dos mitades de un audio separado de su video (ver
        _partir). Ese proyecto se guardaba bien y despues no se podia abrir. Se las reconoce porque la segunda sigue en la fuente justo
        donde termina la primera. La primera pasa a terminar donde empieza la segunda, que es donde se pidio el corte. Un proyecto
        mal armado de otra manera sigue sin abrirse (lo revisa `validar`)."""
        for pista in self.pistas:
            if not isinstance(pista, dict) or pista.get("id") == "V1" or not isinstance(pista.get("clips"), list):
                continue
            for a, b in zip(pista["clips"], pista["clips"][1:]):
                try:
                    sobra = self.fin(a) - b["inicio"]
                    pegadas = (a["desde"], b["hasta"]) if a.get("reversa") else (a["hasta"], b["desde"])
                    if (sobra <= TOL or a["fuente"] != b["fuente"] or abs(pegadas[0] - pegadas[1]) > 1e-6 or self.largo(a) <= sobra + TOL
                            or len(self.clips_del_grupo(a["grupo"])) > 1):
                        continue
                    if a.get("reversa"):
                        a["desde"] = _r(a["desde"] + sobra * a.get("velocidad", 1.0))
                    else:
                        a["hasta"] = _r(a["hasta"] - sobra * a.get("velocidad", 1.0))
                    self._acotar_fundidos(a)
                except (KeyError, TypeError, ValueError, ZeroDivisionError):
                    continue                          # un clip mal escrito: lo dice validar()

    def _anclar_viejos(self):
        """Un proyecto de antes de que se pudiera elegir: cada audio suelto recibe el ancla que tendria si se lo agregara ahora. Los
        pedazos pegados de un mismo archivo (una musica cortada) se miran como uno solo."""
        try:
            seguidos = []                             # [[pista, clips]]
            for p, c in sorted(((p, c) for p, c in self._con_el_video() if "ancla" not in c), key=lambda x: (x[0]["id"], x[1]["inicio"])):
                previo = seguidos[-1] if seguidos else None
                if previo and previo[0] is p and previo[1][-1]["fuente"] == c["fuente"] and abs(self.fin(previo[1][-1]) - c["inicio"]) < HUECO_MINIMO:
                    previo[1].append(c)
                else:
                    seguidos.append([p, [c]])
            for _, cs in seguidos:
                ancla = self._ancla_para(cs[0]["inicio"], self.fin(cs[-1]))
                for c in cs:
                    c["ancla"] = ancla
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            pass                                      # un clip mal escrito: lo dice validar()

    def _ajustar_contadores(self):
        """Los contadores nunca quedan por debajo de un id que ya existe: un archivo con «n» en cero (o editado a mano) haria que el
        proximo corte repita un id, y desde ahi el proyecto ya no se puede volver a abrir."""
        def mirar(x, letras, campos=("id",)):
            """letras: {prefijo: contador} de lo que se recorre (las frases de subtitulos y los medios usan las dos «s»)."""
            if isinstance(x, dict):
                for k, v in x.items():
                    if k in campos and isinstance(v, str) and v[:1] in letras and v[1:].isdigit():
                        nombre = letras[v[:1]]
                        self._n[nombre] = max(self._n.get(nombre, 0), int(v[1:]))
                    else:
                        mirar(v, letras, campos)
            elif isinstance(x, list):
                for v in x:
                    mirar(v, letras, campos)

        mirar(self.pistas, {"c": "clip", "g": "grupo", "e": "efecto"}, ("id", "grupo"))
        mirar(self.objetos, {"o": "objeto"})
        mirar(self.subtitulos, {"s": "sub", "w": "pal"})
        mirar([{"id": k} for k in self.fuentes], {"s": "fuente"})


class _Transaccion:
    """Guarda el estado antes de una operacion: si falla, se restaura; si sale bien, queda en el historial.
    Las operaciones pueden llamarse unas a otras: solo la mas externa escribe el historial."""

    def __init__(self, proyecto):
        self.p = proyecto

    def __enter__(self):
        self.externa = not getattr(self.p, "_en_transaccion", False)
        if self.externa:
            self.p._en_transaccion = True
            self.previo = self.p._estado()
            self.voz = self.p._marca_de_voz()
        return self

    def __exit__(self, tipo, valor, rastro):
        if not self.externa:
            return False
        self.p._en_transaccion = False
        if tipo is not None:
            self.p._restaurar(self.previo)       # la operacion fallo: nada queda a medias
            return False
        for _, c in self.p._con_el_video():
            c.setdefault("ancla", "video")         # un sonido que quedo solo (en negro solo la imagen): sigue yendo con el video
        self.p._normalizar_transiciones()          # un corte o un borrado puede dejar una transicion sin clip pegado: se quita
        self.p._seguir_al_dia(self.voz)
        self.p._deshacer.append(self.previo)
        self.p._rehacer = []
        self.p._recortar_historial()
        return False
