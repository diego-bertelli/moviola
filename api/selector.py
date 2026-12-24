# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El selector de archivos dentro de la página, para donde no hay uno del sistema que entregue rutas (Android).

En Android no hay un selector del sistema que entregue rutas (entrega direcciones content:// que FFmpeg no puede abrir):
la página dibuja el suyo (web/selector.js) y esto le contesta qué hay en cada carpeta. En Windows y Linux se usa el mismo,
con las carpetas de partida que arma motor/carpetas.py; el selector del sistema (pywebview o tkinter: api.base._elegir) queda
para quien lo pida con el botón «Usar el del sistema…», o como salida si este falla.

Solo se pueden recorrer las carpetas que se le dieron al crearlo (en el teléfono, las de videos, cámara, descargas…; en la PC,
las de partida y los discos): ni lo que se lista ni lo que se devuelve puede quedar afuera, tampoco a través de un enlace
simbólico, una unión de carpetas de Windows o «..». En Windows las rutas se comparan sin distinguir mayúsculas, y nada que
resuelva a una ruta de red (\\servidor\recurso) se recorre: Moviola no abre archivos por la red.

Cómo funciona: _elegir llama a pedir(), que deja el pedido y espera. La página, que tiene siempre un selector_esperar()
pendiente, lo recibe, muestra el selector, recorre con selector_listar() y contesta con selector_responder(); ahí pedir()
devuelve lo mismo que devolvería el selector del sistema.
"""

from __future__ import annotations

import os
import re
import threading
import time

from motor.carpetas import esta_en_red
from motor.miniaturas import atributos_en_la_nube, solo_en_la_nube
from motor.proyecto import es_ruta_de_red

ESPERA_PAGINA = 20.0             # segundos que selector_esperar() se queda esperando un pedido antes de contestar «nada»
ESPERA_PERSONA = 3600.0          # una hora sin elegir nada: se da por cancelado
MAX_ENTRADAS = 20000            # lo que se lee de una carpeta; la página dibuja de a poco (selector.js)
MAX_VARIOS = 500
_NADA = object()
_PROHIBIDOS = re.compile(r'[\x00-\x1f/\\:*?"<>|]')
_RESERVADOS_WINDOWS = frozenset(["CON", "PRN", "AUX", "NUL"] + ["COM%d" % i for i in range(1, 10)] + ["LPT%d" % i for i in range(1, 10)])
MAX_RUTA_WINDOWS = 259           # lo que Windows acepta sin rutas largas: 260 con el \0 del final
SISTEMA = object()               # la respuesta de «Usar el del sistema…»: pedir() lo avisa con UsarElDelSistema

# Qué clase de archivo es cada extensión, para las carpetas que solo aceptan una clase (ver SelectorEnPagina)
CLASES = {
    "video": frozenset(".mp4 .mov .m4v .mkv .avi .webm .mpg .mpeg .ts .mts .m2ts .wmv .flv .3gp .mxf .ogv .vob .asf .divx".split()),
    "audio": frozenset(".mp3 .wav .flac .m4a .aac .ogg .oga .opus .wma .aiff .aif .ac3 .amr .mka".split()),
    # además de las de siempre: HEIC y las fotos RAW de cámara (las que el modo Fotos abre en la PC; la miniatura sale de su imagen interna)
    "imagen": frozenset(".jpg .jpeg .png .bmp .gif .tif .tiff .webp .heic .heif .cr2 .cr3 .nef .nrw .arw .srf .sr2 .dng .raf .orf .rw2 .pef .srw .x3f "
                        ".3fr .erf .kdc .mrw .raw .rwl .iiq".split()),
}
NO_SE_PUEDE_ACA = "En esa carpeta el teléfono no deja guardar este tipo de archivo. Elegí otra."
ESPERA_TRAER = 900.0             # un cuarto de hora para elegir algo en el selector de Android; después se da por cancelado
buscar_afuera = None             # las pruebas ponen acá una función () -> bool en lugar de la que abre el selector de Android


def clase_de(extension):
    """'video', 'audio', 'imagen' u 'otro' según la extensión (con o sin punto)."""
    e = "." + str(extension or "").lower().lstrip(".")
    for clase, extensiones in CLASES.items():
        if e in extensiones:
            return clase
    return "otro"


class UsarElDelSistema(Exception):
    """La persona pidió el selector del sistema en lugar de este (api.base._elegir lo abre con el mismo pedido)."""


def nombre_para_windows(nombre):
    """Un texto que explica por qué Windows no deja ese nombre de archivo, o None si sirve."""
    base = nombre.split(".")[0].rstrip(" ").upper()
    if base in _RESERVADOS_WINDOWS:
        return "Windows no deja usar «%s» como nombre. Probá con otro." % nombre.split(".")[0]
    return None


def _en_la_nube(datos):
    """True si lo que devolvió stat() es de un archivo que está solo en la nube (OneDrive «Archivos a petición» y parecidos). Las
    pruebas lo reemplazan para probarlo fuera de Windows."""
    return atributos_en_la_nube(getattr(datos, "st_file_attributes", 0))


def oculto_en_windows(entrada):
    """True si el archivo o la carpeta está marcado como oculto o de sistema ($RECYCLE.BIN, System Volume Information…)."""
    try:
        return bool(entrada.stat(follow_symlinks=False).st_file_attributes & 0x6)
    except (OSError, AttributeError):
        return False


class SelectorEnPagina:
    def __init__(self, carpetas, windows=None, rearmar=None, montajes=None):
        """carpetas: [(nombre, ruta)] o [(nombre, ruta, clases)] — lo único que se puede recorrer. Las que no existen se saltean.

        clases dice qué se puede CREAR en esa carpeta: nada o "todo" = cualquier archivo; si no, palabras entre "video", "audio"
        e "imagen" (juntas, separadas por espacios). Hace falta en Android 11 o más nuevo: ahí Movies solo acepta videos, Music
        solo audio, DCIM y Pictures fotos y videos, y solo Download y Documents aceptan cualquier cosa (un proyecto .moviola,
        por ejemplo). Abrir no tiene esa restricción: esto solo se mira al GUARDAR."""
        self.windows = (os.name == "nt") if windows is None else bool(windows)       # reglas de nombres y de ocultos de Windows
        self._rearmar = rearmar      # () -> carpetas: en la PC se vuelve a preguntar en cada pedido (un pendrive que se enchufó)
        self._montajes = montajes    # () -> puntos de montaje de red (Linux): una carpeta que lo es no se muestra ni se entra, aunque esté adentro de una local
        self._montajes_ultimos = (0.0, [])
        self.raices = []
        self._crea = {}              # carpeta real -> None (cualquier archivo) o el conjunto de clases que acepta
        self._poner_raices(carpetas)
        self._cond = threading.Condition()
        self._pedido = None
        self._n = 0
        self._cierres = 0            # cuántas veces se llamó a cancelar(): despierta a la página que esperaba un pedido
        self._ultima = None          # la última carpeta donde se eligió algo: el próximo selector abre ahí
        self._traer = 0              # cuántas veces se pidió un archivo de afuera (traer): cada pedido espera el suyo
        self._traido = _NADA         # lo que contestó la app para el pedido en curso

    def _poner_raices(self, carpetas):
        raices, crea = [], {}
        for carpeta in carpetas:
            nombre, ruta = carpeta[0], carpeta[1]
            clases = str(carpeta[2]).split() if len(carpeta) > 2 and carpeta[2] else []
            real = os.path.realpath(str(ruta))
            if os.path.isdir(real) and all(real != r for _, r in raices):
                raices.append((str(nombre), real))
                crea[real] = None if not clases or "todo" in clases else frozenset(clases)
        self._crea = crea            # primero esto: quien lea self.raices a mitad de camino no encuentra una raíz sin su entrada
        self.raices = raices

    # ------------------------------------------------------------ del lado del programa

    def pedir(self, modo, titulo, tipos=(), carpeta=None, nombre=None, extension=None):
        """Lo mismo que el selector del sistema: la ruta ('' si se canceló) o, con modo 'varios', la lista."""
        if modo not in ("uno", "varios", "carpeta", "guardar"):
            raise ValueError("modo de selector desconocido")
        if self._rearmar is not None:
            try:
                self._poner_raices(self._rearmar())
            except Exception:
                pass                                       # si no se puede volver a preguntar, quedan las de antes
        with self._cond:
            if self._pedido is not None:
                self._pedido["respuesta"] = None           # uno a la vez: el anterior queda cancelado
                self._cond.notify_all()
            self._n += 1
            inicial = self._dentro(carpeta) if carpeta else None
            ultima = self._ultima
            if modo == "guardar":
                # dónde se puede crear un archivo de esa clase: si la carpeta propuesta no sirve (un proyecto al lado de un
                # video de la cámara, en Android), se empieza en la primera que sí
                sirven = [r for _, r in self.raices if self._acepta(r, extension)]
                inicial = inicial if inicial and self._acepta(inicial, extension) else None
                ultima = ultima if ultima and self._acepta(ultima, extension) else None
                if not inicial and not ultima and sirven and len(sirven) < len(self.raices):
                    inicial = sirven[0]
            pedido = {"id": self._n, "modo": modo, "titulo": str(titulo or ""), "extensiones": _extensiones(tipos),
                      "carpeta": inicial or ultima, "nombre": str(nombre or ""), "extension": str(extension or ""),
                      "respuesta": _NADA}
            self._pedido = pedido
            self._cond.notify_all()
            self._cond.wait_for(lambda: pedido["respuesta"] is not _NADA, ESPERA_PERSONA)
            if self._pedido is pedido:
                self._pedido = None
            r = pedido["respuesta"]
        if r is SISTEMA:
            raise UsarElDelSistema()
        if r is _NADA or r is None:
            return [] if modo == "varios" else ""
        return r

    def usar_el_del_sistema(self, numero):
        """«Usar el del sistema…»: el pedido en curso se contesta con SISTEMA y quien lo pidió abre el selector del sistema."""
        with self._cond:
            p = self._pedido
            if p is None or p["id"] != numero or p["respuesta"] is not _NADA:
                return {"error": "Ese selector ya se cerró."}
            p["respuesta"] = SISTEMA
            self._cond.notify_all()
            return {"ok": True}

    def cancelar(self):
        """Al cerrar Moviola: quien estuviera esperando un selector recibe «cancelado», y el esperar() de la página vuelve
        enseguida (si no, el servidor tendría un pedido colgado hasta 20 s más)."""
        with self._cond:
            if self._pedido is not None:
                self._pedido["respuesta"] = None
            self._cierres += 1
            self._cond.notify_all()

    # ------------------------------------------------------------ del lado de la página

    def esperar(self, espera=ESPERA_PAGINA):
        """El pedido que hay que mostrar, o None si en `espera` segundos no hubo ninguno."""
        with self._cond:
            cierres = self._cierres
            self._cond.wait_for(lambda: (self._pedido is not None and self._pedido["respuesta"] is _NADA) or self._cierres != cierres, espera)
            p = self._pedido
            if p is None or p["respuesta"] is not _NADA:
                return None
            return {k: p[k] for k in ("id", "modo", "titulo", "extensiones", "carpeta", "nombre", "extension")}

    def listar(self, carpeta=None):
        """Lo que hay en una carpeta: {"carpeta", "arriba", "entradas": [{"nombre", "ruta", "carpeta"?, "tamano"?, "fecha"?,
        "clase"?}], "raices"}. Sin carpeta, solo las raíces (el punto de partida). Los archivos, solo los de las extensiones del
        pedido en curso; de cada uno, además, cuándo se modificó (segundos) y qué es («video», «audio», «imagen» u «otro»): con
        eso la página los ordena por fecha y sabe a cuáles pedirles la miniatura (selector_miniatura)."""
        with self._cond:
            p = self._pedido
            modo = p["modo"] if p else "uno"
            extensiones = p["extensiones"] if p else None
            extension = p["extension"] if p else ""
        # al guardar, solo las carpetas donde se puede crear un archivo de esa clase
        raices = [{"nombre": n, "ruta": r} for n, r in self.raices if modo != "guardar" or self._acepta(r, extension)]
        if not carpeta:
            return {"carpeta": None, "arriba": None, "entradas": [], "raices": raices}
        real = self._dentro(carpeta)
        if real is None or not os.path.isdir(real):
            return {"error": "No pude leer esa carpeta."}
        carpetas, archivos = [], []
        truncada = False
        montados = set(self._de_red())                      # las carpetas de `real` que son un montaje de red no se muestran
        try:
            with os.scandir(real) as it:
                for e in it:
                    if e.name.startswith(".") or (self.windows and oculto_en_windows(e)):
                        continue
                    try:
                        # `real` ya está adentro: solo lo que puede llevar a otro lado (un enlace, una unión) se resuelve. Hacerlo con cada
                        # archivo de una carpeta de miles era lo que más tardaba.
                        enlace = e.is_symlink() or bool(getattr(e, "is_junction", lambda: False)())
                        if e.is_dir():
                            if (not enlace or self._dentro(e.path)) and os.path.join(real, e.name).replace(os.sep, "/") not in montados:
                                carpetas.append({"nombre": e.name, "ruta": os.path.join(real, e.name), "carpeta": True})
                        elif e.is_file() and modo != "carpeta" and (not enlace or self._dentro(e.path)):
                            extension = os.path.splitext(e.name)[1].lower()
                            if extensiones is None or extension in extensiones:
                                datos = e.stat()
                                entrada = {"nombre": e.name, "ruta": os.path.join(real, e.name), "tamano": datos.st_size,
                                           "fecha": int(datos.st_mtime), "clase": clase_de(extension)}
                                if _en_la_nube(datos):
                                    entrada["nube"] = True        # solo en la nube: la página no pide su miniatura (Windows lo bajaría entero)
                                archivos.append(entrada)
                    except OSError:
                        continue
                    if len(carpetas) + len(archivos) >= MAX_ENTRADAS:
                        truncada = True
                        break
        except PermissionError:
            return {"error": "No se puede abrir esta carpeta."}
        except OSError:
            return {"error": "No pude leer esa carpeta."}
        orden = lambda x: [int(t) if t.isdigit() else t.casefold() for t in re.split(r"(\d+)", x["nombre"])]   # noqa: E731
        arriba = self._dentro(os.path.dirname(real)) if all(real != r for _, r in self.raices) else None
        return {"carpeta": real, "arriba": arriba, "entradas": sorted(carpetas, key=orden) + sorted(archivos, key=orden), "raices": raices,
                "truncada": truncada}

    def traer(self, lanzar, espera=ESPERA_TRAER):
        """Un archivo que las carpetas permitidas no muestran (está en la nube, en otra app, o es un proyecto traído de la PC).
        lanzar() abre el selector del sistema y devuelve False si no pudo; la app averigua la ruta del archivo elegido —o lo
        copia a una carpeta permitida— y la entrega con traido(). Devuelve {"ruta", "nombre", "carpeta", "clase"}, {"cancelado":
        True} o {"error"}. Si llegaron varios, suma "rutas" (todas las que sirven; lo demás es de la primera) y "faltan" si alguna
        no sirvió. Lo que llega se comprueba igual que todo: tiene que ser un archivo de las carpetas permitidas."""
        with self._cond:
            self._traer += 1
            yo, cierres = self._traer, self._cierres
            self._traido = _NADA
        try:
            abierto = bool(lanzar())
        except Exception:
            abierto = False
        if not abierto:
            return {"error": "No pude abrir el selector del teléfono."}
        with self._cond:
            self._cond.wait_for(lambda: self._traido is not _NADA or self._traer != yo or self._cierres != cierres, espera)
            valor = self._traido if self._traer == yo else _NADA
            if self._traer == yo:
                self._traido = _NADA
        if valor is _NADA or valor in ([], [""]):
            return {"cancelado": True}
        permitidos = [p for p in (self.archivo_permitido(v) for v in valor if v) if p is not None]
        if not permitidos:
            return {"error": "No pude traer ese archivo."}
        real, clase = permitidos[0]
        r = {"ruta": real, "nombre": os.path.basename(real), "carpeta": os.path.dirname(real), "clase": clase}
        if len(valor) > 1:
            r["rutas"] = [ruta for ruta, _ in permitidos]
            if len(permitidos) < len(valor):
                r["faltan"] = True
        return r

    def traido(self, *rutas):
        """Lo llama la app (android/python/arranque.py) con la ruta de cada cosa que se eligió afuera; "" si no se eligió nada."""
        with self._cond:
            self._traido = [str(r or "") for r in rutas]
            self._cond.notify_all()

    def acepta_varios(self):
        """True si el pedido abierto admite elegir varios archivos."""
        with self._cond:
            return self._pedido is not None and self._pedido["modo"] == "varios"

    def archivo_permitido(self, ruta):
        """(ruta real, clase) si `ruta` es un archivo de las carpetas permitidas; si no, None. Es la misma cerca que listar():
        ni «..» ni un enlace simbólico la saltan. La usa selector_miniatura."""
        real = self._dentro(ruta)
        if real is None or not os.path.isfile(real):
            return None
        return real, clase_de(os.path.splitext(real)[1])

    def responder(self, numero, valor):
        """Lo que eligió la persona (None = canceló). {"ok": True}, {"existe": True} (guardar sobre un archivo que ya está:
        hay que confirmar con "reemplazar") o {"error"}; con error o «existe» el selector sigue abierto."""
        with self._cond:
            p = self._pedido
            if p is None or p["id"] != numero or p["respuesta"] is not _NADA:
                return {"error": "Ese selector ya se cerró."}
            if valor is None:
                p["respuesta"] = None
                self._cond.notify_all()
                return {"ok": True}
            try:
                r = self._validar(p, valor)
            except ValueError as e:
                return {"error": str(e)}
            if isinstance(r, dict):
                return r
            p["respuesta"] = r
            primero = r[0] if isinstance(r, list) else r
            self._ultima = primero if p["modo"] == "carpeta" else os.path.dirname(primero)
            self._cond.notify_all()
            return {"ok": True}

    # ------------------------------------------------------------ por dentro

    def _de_red(self):
        """Los puntos de montaje de red de ahora, leídos como mucho cada 2 segundos (un enlace por entrada de una carpeta no puede leer el
        archivo de montajes cada vez)."""
        if self._montajes is None:
            return []
        ahora = time.monotonic()
        if ahora - self._montajes_ultimos[0] > 2.0:
            try:
                lista = list(self._montajes())
            except (OSError, ValueError):
                lista = []
            self._montajes_ultimos = (ahora, lista)
        return self._montajes_ultimos[1]

    def _dentro(self, ruta):
        """La ruta real si queda dentro de alguna de las carpetas permitidas; si no, None."""
        if not isinstance(ruta, str) or not ruta or "\x00" in ruta or not os.path.isabs(ruta):
            return None
        if es_ruta_de_red(ruta):
            return None                                      # \\servidor\recurso tal cual: antes del realpath, que en Windows ya se conecta y manda las credenciales
        real = os.path.realpath(ruta)
        if es_ruta_de_red(real):
            return None                                      # un enlace o una unidad de red que resuelve a \\servidor\recurso
        if esta_en_red(real, self._de_red()):
            return None                                      # Linux: un montaje de red (rclone, nfs, sshfs…) adentro de una carpeta local
        comparable = os.path.normcase(real)                  # en Windows, «C:\Videos» y «c:\videos» son la misma carpeta
        for _, raiz in self.raices:
            r = os.path.normcase(raiz)
            if comparable == r or comparable.startswith(r.rstrip(os.sep) + os.sep):
                return real
        return None

    def _acepta(self, carpeta, extension):
        """¿Se puede crear un archivo con esa extensión en esa carpeta (o en la carpeta permitida que la contiene)?"""
        for _, raiz in self.raices:
            if os.path.normcase(carpeta) == os.path.normcase(raiz) or os.path.normcase(carpeta).startswith(os.path.normcase(raiz).rstrip(os.sep) + os.sep):
                clases = self._crea.get(raiz)
                return clases is None or clase_de(extension) in clases
        return False

    def _archivo(self, p, ruta):
        real = self._dentro(ruta)
        if real is None or not os.path.isfile(real):
            raise ValueError("Ese archivo no se puede elegir.")
        if p["extensiones"] is not None and os.path.splitext(real)[1].lower() not in p["extensiones"]:
            raise ValueError("Ese tipo de archivo no sirve acá.")
        return real

    def _validar(self, p, valor):
        modo = p["modo"]
        if modo == "uno":
            return self._archivo(p, valor)
        if modo == "varios":
            if not isinstance(valor, list) or not 1 <= len(valor) <= MAX_VARIOS:
                raise ValueError("Elegí al menos un archivo.")
            return [self._archivo(p, x) for x in valor]
        if modo == "carpeta":
            real = self._dentro(valor)
            if real is None or not os.path.isdir(real):
                raise ValueError("Esa carpeta no se puede elegir.")
            return real
        # guardar: {"carpeta", "nombre", "reemplazar"?}
        if not isinstance(valor, dict):
            raise ValueError("Falta el nombre del archivo.")
        carpeta = self._dentro(valor.get("carpeta"))
        nombre = valor.get("nombre")
        if carpeta is None or not os.path.isdir(carpeta):
            raise ValueError("Esa carpeta no se puede elegir.")
        if not isinstance(nombre, str):
            raise ValueError("Falta el nombre del archivo.")
        nombre = nombre.strip().rstrip(".")
        if not nombre or len(nombre) > 180 or nombre.startswith(".") or _PROHIBIDOS.search(nombre):
            raise ValueError("Ese nombre no sirve: probá sin signos como / \\ : * ? \" < > |")
        if self.windows:
            malo = nombre_para_windows(nombre)
            if malo:
                raise ValueError(malo)
        if p["extension"] and not nombre.lower().endswith(p["extension"].lower()):
            nombre += p["extension"]
        if not self._acepta(carpeta, os.path.splitext(nombre)[1]):
            raise ValueError(NO_SE_PUEDE_ACA)
        destino = os.path.join(carpeta, nombre)
        if self.windows and len(destino) > MAX_RUTA_WINDOWS:
            raise ValueError("La ruta queda demasiado larga para Windows (más de 259 letras). Probá con un nombre más corto o una carpeta más cerca de la raíz.")
        if os.path.isdir(destino) or self._dentro(destino) is None:
            raise ValueError("Ese nombre no sirve.")
        if os.path.lexists(destino) and valor.get("reemplazar") is not True:
            return {"existe": True, "nombre": nombre}
        return destino


def _extensiones(tipos):
    """('Videos (*.mp4;*.mov)', 'Todos los archivos (*.*)') -> ['.mov', '.mp4']: los tipos con nombre. «Todos los archivos»
    es, en el selector del sistema, una opción aparte que acá no hay: se muestra lo que sirve. Solo si no hay ningún tipo
    con nombre devuelve None (cualquier archivo)."""
    juntas = set()
    for t in tipos or ():
        m = re.search(r"\(([^()]*)\)\s*$", str(t))
        if not m:
            continue
        for patron in re.split(r"[;\s]+", m.group(1)):
            if patron.startswith("*.") and len(patron) > 2 and patron != "*.*":
                juntas.add(patron[1:].lower())
    return sorted(juntas) if juntas else None


def _buscar_en_android():
    from java import jclass                                          # el puente con Java de Chaquopy: solo existe en el teléfono
    from api import base
    varios = base.SELECTOR is not None and base.SELECTOR.acepta_varios()
    return bool(jclass("io.github.diegobertelli.moviola.Recibir").buscar(varios))


def selector_de_la_pc(api):
    """El selector de la PC: las carpetas de partida del sistema (motor/carpetas.py) más la del proyecto abierto, vueltas a preguntar
    en cada pedido (un pendrive que se enchufó después de abrir Moviola)."""
    from motor import carpetas

    def partida():
        extra = []
        for ruta in (getattr(api, "ruta_proyecto", None), getattr(api, "ruta", None)):
            if isinstance(ruta, str) and ruta:
                extra.append(("Carpeta del proyecto", os.path.dirname(os.path.abspath(ruta))))
                break
        return carpetas.de_partida(extra)

    return SelectorEnPagina(partida(), rearmar=partida, montajes=None if os.name == "nt" else carpetas.montajes_de_red)


class SelectorAPI:
    """Lo que la página puede pedir (ver app.API.metodos). Sin selector en la página (Windows, Linux), contestan que no hay."""

    def selector_esperar(self):
        from api import base
        s = base.SELECTOR
        if s is None:
            return {"activo": False}
        return {"activo": True, "pedido": s.esperar()}

    def selector_listar(self, carpeta=None):
        from api import base
        s = base.SELECTOR
        if s is None:
            return {"error": "Acá se usa el selector de archivos del sistema."}
        r = s.listar(carpeta if isinstance(carpeta, str) else None)
        if base.es_android() and "error" not in r:
            r["telefono"] = True                                     # la página aclara el permiso que hace falta para ver archivos
        if (base.es_android() or buscar_afuera is not None) and "error" not in r:
            r["traer"] = True                                        # y ofrece «Buscar en otra app…» (selector_traer)
        if not base.es_android() and "error" not in r:
            r["pc"] = True                                           # en la PC ofrece «Usar el del sistema…» (selector_del_sistema)
        return r

    def selector_del_sistema(self, numero=None):
        """«Usar el del sistema…»: cierra el selector de Moviola y el pedido sigue con el del sistema (api.base._elegir)."""
        from api import base
        s = base.SELECTOR
        if s is None or base.es_android():
            return {"error": "Acá se usa el selector de archivos de Moviola."}
        if not isinstance(numero, int) or isinstance(numero, bool):
            return {"error": "Ese pedido no es válido."}
        return s.usar_el_del_sistema(numero)

    def selector_traer(self):
        """«Buscar en otra app…»: abre el selector de Android y espera lo que se elija. Solo en el teléfono."""
        from api import base
        s = base.SELECTOR
        lanzar = buscar_afuera or (_buscar_en_android if base.es_android() else None)
        if s is None or lanzar is None:
            return {"error": "Acá se usa el selector de archivos del sistema."}
        return s.traer(lanzar)

    def selector_miniatura(self, ruta=None):
        """La miniatura de una foto, un video o un audio de los que muestra el selector: {"imagen": "data:image/jpeg;base64,…",
        "origen"}, o {"sin": True} si de ese archivo no hay imagen (un video roto, un audio sin tapa). Un audio además dice cuánto
        dura ("duracion", en segundos): la página dibuja un ícono con ese tiempo cuando no hay tapa. Solo de lo que está en las
        carpetas permitidas. origen dice quién la armó («telefono», «motor» o «guardada»): lo mira la prueba del emulador."""
        from api import base
        s = base.SELECTOR
        if s is None:
            return {"error": "Acá se usa el selector de archivos del sistema."}
        permitido = s.archivo_permitido(ruta) if isinstance(ruta, str) else None
        if permitido is None:
            return {"error": "Ese archivo no se puede elegir."}
        real, clase = permitido
        if clase not in ("video", "imagen", "audio"):
            return {"sin": True}
        if solo_en_la_nube(real):
            return {"sin": True, "nube": True}                       # ni miniatura ni duración: leerlo lo bajaría entero
        import base64
        from motor import miniaturas
        extra = {}
        if clase == "audio":
            try:
                from motor import cuadros
                extra["duracion"] = round(float(cuadros.datos_audio(real).get("duracion") or 0), 1)
            except Exception:
                pass                                                 # sin duración: queda el ícono solo
        datos, origen = miniaturas.miniatura_y_origen(real, "tapa" if clase == "audio" else clase, self.cache)
        if not datos:
            return dict(extra, sin=True)
        return dict(extra, imagen="data:image/jpeg;base64," + base64.b64encode(datos).decode("ascii"), origen=origen)

    def selector_preferencia(self, sistema=None):
        """Con `sistema` (True o False): deja fijo el selector del sistema (True) o el de Moviola (False). Sin argumento, solo
        contesta cuál está: {"sistema": bool, "hay": bool} (hay = si este programa tiene el selector de Moviola)."""
        from api import base
        if sistema is not None:
            if not isinstance(sistema, bool):
                return {"error": "Ese ajuste no es válido."}
            base.PREFIERE_EL_DEL_SISTEMA = sistema
            try:
                self._cambiar_ajustes(lambda a: a.__setitem__("selector", "sistema" if sistema else "moviola"))
            except OSError as e:
                return {"error": "No pude guardar el ajuste. " + str(e)}
        return {"sistema": base.PREFIERE_EL_DEL_SISTEMA, "hay": base.SELECTOR is not None and not base.es_android()}

    def selector_responder(self, numero, valor=None):
        from api import base
        s = base.SELECTOR
        if s is None:
            return {"error": "Acá se usa el selector de archivos del sistema."}
        if not isinstance(numero, int) or isinstance(numero, bool):
            return {"error": "Ese pedido no es válido."}
        return s.responder(numero, valor)
