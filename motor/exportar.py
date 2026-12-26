# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Exportador: convierte un Proyecto (motor/proyecto.py) en un archivo, con ffmpeg.

Formatos de video: 'original', 'vertical' 9:16 (1080x1920), 'horizontal' 16:9 (1920x1080),
'cuadrado' 1:1 (1080x1080). Si la proporcion no coincide: 'recortar' (llena el cuadro, centrado o
en el punto de foco), 'barras' (entra entero, con barras negras) o 'seguir' (recorta siguiendo a la persona: motor/caras.py). Formatos de audio: wav, mp3,
flac, m4a. Opcional: normalizar el volumen a -14 LUFS (dos pasadas).

Decisiones que importan para que el resultado sea exacto, no solo plausible:
  - Cada clip es una entrada propia con `-ss`/`-t`: cortar 10 s de un video de una hora no
    decodifica la hora entera. Se afina con `trim` y media milesima de tolerancia, para que
    ningun cuadro se pierda ni sobre por redondeo.
  - `-fflags +igndts` en cada entrada: sin eso ffmpeg puede cambiar de criterio de tiempos a
    mitad del archivo (en un video real el proxy quedaba 1,26 s desfasado; ver motor/proxy.py).
  - El cero de la linea de tiempo es el PRIMER CUADRO de la fuente, no el inicio del contenedor:
    se compensa la diferencia al recortar.
  - El filtro se pasa por archivo (`-/filter_complex`): con cientos de cortes no entra en la
    linea de comandos de Windows (32.767 caracteres).
  - Salida siempre a framerate constante (un VFR se lleva a 24/25/30 segun su promedio).
  - Nunca se pisa un archivo: se numeran -v1, -v2... y se escribe a un .parcial que se renombra
    al terminar.
"""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
from motor import es_android as _es_android
from motor import prefijo_temporal
from motor import opcion_grafo_en_archivo      # «-/filter_complex» (FFmpeg 7) o «-filter_complex_script» (FFmpeg 6)
from motor import popen as _popen          # atado a Moviola: si se cierra, se cierra
from motor import vigilar_cancelacion as _vigilar
import tempfile
from fractions import Fraction

from motor import animaciones as _an
from motor import capacidades as _capacidades
from motor import caras as _caras
from motor import claves as _cl
from motor import efectos as _fx
from motor import letras as _letras
from motor import fondo as _fondo
from motor import gpu as _gpu
from motor import ia_video as _ia
from motor import proxy as _proxy
from motor import limpiar_voz as _voz
from motor import separar as _separar
from motor import subtitulos as _sub
from motor.proyecto import HUECO_MINIMO, TOL, hay_huecos
from motor import SOLO_ARCHIVOS            # FFmpeg solo abre archivos (nada de direcciones de internet)

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

FORMATOS_VIDEO = {"original": None, "vertical": (1080, 1920), "horizontal": (1920, 1080), "cuadrado": (1080, 1080)}
FORMATOS_AUDIO = {
    "wav": (".wav", ["-c:a", "pcm_s16le"]),
    "mp3": (".mp3", ["-c:a", "libmp3lame", "-q:a", "2"]),
    "flac": (".flac", ["-c:a", "flac"]),
    "m4a": (".m4a", ["-c:a", "aac", "-b:a", "192k"]),
    "opus": (".opus", ["-c:a", "libopus", "-b:a", "128k"]),
    "ogg": (".ogg", ["-c:a", "libvorbis", "-q:a", "5"]),
}

CALIDADES = ("alta", "equilibrada", "liviana")


def _crf(a, b, c_):
    return {"alta": str(a), "equilibrada": str(b), "liviana": str(c_)}


# Perfiles de salida de VIDEO: contenedor + codec. `video(calidad)` son los argumentos del codec; `crf` solo existe en los que
# comprimen con perdida (ProRes y GIF no tienen «calidad» para elegir).
PERFILES = {
    "mp4_h264": {"nombre": "MP4 · H.264", "ext": ".mp4", "audio": ["-c:a", "aac", "-b:a", "192k"], "gpu": "h264", "mov": True,
                 "nota": "El más compatible: sirve para redes y casi cualquier equipo.",
                 "video": lambda q: ["-c:v", "libx264", "-preset", "medium", "-crf", _crf(18, 23, 28)[q], "-profile:v", "high", "-pix_fmt", "yuv420p"]},
    "mp4_h265": {"nombre": "MP4 · H.265 (HEVC)", "ext": ".mp4", "audio": ["-c:a", "aac", "-b:a", "192k"], "gpu": "hevc", "mov": True,
                 "nota": "Archivos más chicos con la misma calidad. No lo abre todo (equipos y navegadores viejos).",
                 "video": lambda q: ["-c:v", "libx265", "-preset", "medium", "-crf", _crf(22, 26, 31)[q], "-pix_fmt", "yuv420p", "-tag:v", "hvc1"]},
    "mp4_av1": {"nombre": "MP4 · AV1", "ext": ".mp4", "audio": ["-c:a", "aac", "-b:a", "192k"], "gpu": None, "mov": True,
                "nota": "El más chico de todos; tarda más en exportar y lo abren solo los equipos recientes.",
                "video": lambda q: ["-c:v", "libsvtav1", "-preset", "8", "-crf", _crf(28, 35, 42)[q], "-pix_fmt", "yuv420p"]},
    "webm_vp9": {"nombre": "WebM · VP9", "ext": ".webm", "audio": ["-c:a", "libopus", "-b:a", "128k"], "gpu": None, "mov": False,
                 "nota": "Para la web (sitios y navegadores). Con sonido Opus.",
                 "video": lambda q: ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", _crf(28, 34, 41)[q], "-row-mt", "1", "-cpu-used", "4", "-pix_fmt", "yuv420p"]},
    "mov_prores": {"nombre": "MOV · ProRes 422", "ext": ".mov", "audio": ["-c:a", "pcm_s16le"], "gpu": None, "mov": True, "calidad": False,
                   "nota": "Para seguir editando en otro programa. Casi sin pérdida, pero los archivos son enormes.",
                   "video": lambda q: ["-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0", "-pix_fmt", "yuv422p10le"]},
    "mkv_h264": {"nombre": "MKV · H.264", "ext": ".mkv", "audio": ["-c:a", "aac", "-b:a", "192k"], "gpu": "h264", "mov": False,
                 "nota": "H.264 en un contenedor Matroska (lo abren VLC y la mayoría de los reproductores; las redes, no).",
                 "video": lambda q: ["-c:v", "libx264", "-preset", "medium", "-crf", _crf(18, 23, 28)[q], "-profile:v", "high", "-pix_fmt", "yuv420p"]},
    "gif": {"nombre": "GIF animado", "ext": ".gif", "audio": None, "gpu": None, "mov": False, "calidad": False,
            "nota": "Sin sonido, hasta 2 minutos. Pesa mucho: conviene chico y corto.",
            "video": lambda q: ["-loop", "0"]},
}
GIF_ANCHO = (120, 1920)
GIF_FPS = (10, 15, 20, 25)
GIF_DURACION_MAX = 120.0
FPS_PARA_VFR = (24, 25, 30)

Cancelado = _proxy.Cancelado


# «Quitar el fondo» corre en el procesador del teléfono, cuadro por cuadro: en un Poco X7 un clip de 17 s tardó 4 o 5 minutos.
# Por eso en el teléfono se limita el largo del clip (Diego, 17/12/2026).
LIMITE_FONDO_TELEFONO = 10.0


class ExportError(RuntimeError):
    """No se pudo exportar; el mensaje se le muestra a la persona."""


# ----------------------------------------------------------------- utilidades

def _fraccion(texto):
    try:
        a, b = str(texto).split("/")
        return float(a) / float(b) if float(b) else 0.0
    except (ValueError, ZeroDivisionError):
        try:
            return float(texto)
        except (TypeError, ValueError):
            return 0.0


def fps_de_salida(video):
    """Framerate constante de la salida, como cadena que ffmpeg entiende."""
    avg = _fraccion(video.get("avg_frame_rate"))
    r = _fraccion(video.get("r_frame_rate"))
    if avg <= 0:
        avg = r if r > 0 else 30.0
    # r_frame_rate es el maximo: si es muy distinto del promedio, el video es de framerate variable.
    if r > 0 and abs(r - avg) / avg > 0.05:
        return str(min(FPS_PARA_VFR, key=lambda c: abs(c - avg)))
    texto = video.get("avg_frame_rate") or video.get("r_frame_rate") or "30"
    return texto if "/" in str(texto) and _fraccion(texto) > 0 else str(round(avg, 3))


def _dims_visibles(video):
    """Ancho y alto con que se ve el video (con la rotacion de celular y los pixeles no cuadrados aplicados)."""
    w, h = int(video.get("width") or 0), int(video.get("height") or 0)
    rot = 0
    for dato in video.get("side_data_list") or []:
        if "rotation" in dato:
            try:
                rot = abs(int(round(float(dato["rotation"])))) % 360
            except (TypeError, ValueError):
                rot = 0
    if rot in (90, 270):
        w, h = h, w
    sar = _sar(video)
    if sar != 1.0 and rot not in (90, 270):
        w = int(round(w * sar))
    return w - w % 2, h - h % 2


def _dims_del_clip(v, clip):
    """El tamaño de la imagen de un clip YA con sus efectos que lo cambian (rotar, recortar bordes): es el de la salida «original»."""
    w, h = _dims_visibles(v)
    for e in clip.get("efectos", []):
        if e.get("activo", True) and _fx.categoria(e["tipo"]) == "video" and _fx.etapa(e["tipo"]) == "antes":
            w, h = _fx.dims_tras(e["tipo"], e["params"], w, h)
    return w, h


def tamano_de_salida(p, formato="original", referencia=None):
    """(ancho, alto) de la imagen que arma el exportador para ese formato, sin armar nada más; None si la salida no tiene video.
    Lo usa quien tiene que preparar algo a medida ANTES de exportar (las animaciones: motor/animaciones.py).
    referencia: el clip que da el tamaño (la vista previa corta usa el primero del proyecto entero); si no, el primero de `p`."""
    if formato not in FORMATOS_VIDEO:
        return None
    if FORMATOS_VIDEO[formato]:
        return FORMATOS_VIDEO[formato]
    if referencia is None:
        pista = _pista_de_referencia(p)
        if pista is None:
            return None
        referencia = _fusionar(pista["clips"])[0]
    f = p.fuentes[referencia["fuente"]]
    if not os.path.isfile(f["ruta"]):
        raise ExportError("No encuentro el archivo original: %s" % f["ruta"])
    return _dims_del_clip(_proxy.sondear(f["ruta"])["video"], referencia)


def _pista_de_referencia(p):
    """La pista de video cuyo primer clip da el tamaño y los cuadros por segundo de la salida: la principal (V1); si quedó vacía
    y hay videos en las pistas de arriba, la de más abajo que tenga algo. None si el proyecto no tiene imagen."""
    con = [t for t in p.pistas if t["tipo"] == "video" and t["clips"]]
    return min(con, key=lambda t: t["id"]) if con else None


def _sar(video):
    txt = video.get("sample_aspect_ratio") or "1:1"
    try:
        a, b = txt.split(":")
        v = float(a) / float(b)
        return v if v > 0 else 1.0
    except (ValueError, ZeroDivisionError):
        return 1.0


def _fusionar(clips, audio=False):
    """Une clips seguidos que salen de la misma fuente sin interrupcion y sin fundido en la union:
    se exportan como uno solo (menos entradas, mismo resultado)."""
    out = []
    for c in clips:
        if out:
            a = out[-1]
            if (not c.get("transicion") and not a.get("transicion_salida") and a["fuente"] == c["fuente"] and abs(a["hasta"] - c["desde"]) < 1e-6
                    and a.get("velocidad", 1.0) == c.get("velocidad", 1.0) and not a.get("reversa") and not c.get("reversa")
                    and a.get("mantener_tono", True) == c.get("mantener_tono", True) and a.get("interpolar") == c.get("interpolar")
                    and abs((a["inicio"] + (a["hasta"] - a["desde"]) / a.get("velocidad", 1.0)) - c["inicio"]) < TOL
                    and a["fade_out"] == 0 and c["fade_in"] == 0
                    and _fx.firma(a.get("efectos", [])) == _fx.firma(c.get("efectos", []))
                    and (not audio or (a["volumen"] == c["volumen"] and a.get("pista_audio") == c.get("pista_audio")
                                       and _cl.firma(a.get("claves")) == _cl.firma(c.get("claves"))))
                    and (audio or a.get("color_fundido") == c.get("color_fundido"))
                    and a.get("capa") == c.get("capa")):          # en una pista de arriba: el mismo lugar en la imagen, con las mismas claves
                a = dict(a, hasta=c["hasta"], fade_out=c["fade_out"], curva_out=c["curva_out"])
                if c.get("transicion_salida"):          # la de un video de encima, al salir
                    a["transicion_salida"] = c["transicion_salida"]
                out[-1] = a
                continue
        out.append(dict(c))
    return out


def _opacidad(valor):
    """El filtro que le baja la opacidad a una imagen que ya tiene transparencia (yuva420p): multiplica su canal alfa, sin pasar
    por RGB. Si a este FFmpeg le faltara `lutyuv`, lo mismo con el filtro que ya usa el logo (ida y vuelta por RGB)."""
    if _capacidades.tiene_filtro("lutyuv"):
        return "lutyuv=a=val*%.4f" % valor
    return "format=rgba,colorchannelmixer=aa=%.4f,format=yuva420p" % valor


# Cómo se hace cada transición de un video de encima (motor/efectos.TRANSICIONES_ENCIMA). Las que no están en ninguna de las dos listas son
# fundidos (_fundido_encima).
_DESLIZAR = ("deslizar_izquierda", "deslizar_derecha")
_CON_MASCARA = ("granulado", "cortina_izquierda", "circulo")


# Las transiciones (xfade) trabajan con el color a tamaño completo y el video lo guarda a la mitad. Dejado a FFmpeg, el ida y vuelta ablandaba
# el color de los dos clips ENTEROS, no solo en la transición. Así es exacto: al agrandar se repite cada punto y al achicar se promedian los
# cuatro iguales (medido con FFmpeg 6.1 y 9.0: ni un punto distinto).
_COLOR_GRANDE, _COLOR_CHICO = "scale=flags=neighbor,format=yuv%s444p", "scale=flags=area,format=yuv%s420p"


def _a_blanco(filtros):
    """Los mismos fundidos (filtros fade a negro), pero a blanco: a negro con la imagen en negativo. Con `color=white`, fade pasa el clip
    ENTERO a RGB y lo devuelve: los colores cambiaban en todos sus cuadros, no solo en el fundido. El negativo de un negativo es exacto."""
    return ["negate"] + filtros + ["negate"] if filtros else []


def _fundido_encima(tipo, lado, largo, d):
    """Los filtros de una transición de un video de encima que es un fundido: (los que van sobre su imagen, los que van sobre su
    transparencia). Por negro y por blanco son dos pasos: el color tapa lo de abajo y después aparece el clip (al salir, al revés). Las
    curvas siguen a las de xfade (fadeblack, fadewhite), que es lo que usa la pista principal: medido, ningún punto difiere más de 25/255."""
    en, fuera = "fade=t=in:st=%.6f:d=%.6f", "fade=t=out:st=%.6f:d=%.6f"
    if tipo == "disolver":
        return [], [(en % (0, d) if lado == "in" else fuera % (largo - d, d)) + ":alpha=1"]
    if tipo not in ("fundido_negro", "fundido_blanco"):
        return [], []
    if lado == "in":
        imagen, alfa = [en % (0, 0.7 * d), en % (0, d)], [en % (0, 0.18 * d) + ":alpha=1"]
    else:
        imagen, alfa = [fuera % (largo - d, 0.18 * d)], [fuera % (largo - 0.78 * d, 0.76 * d) + ":alpha=1"]
    return (_a_blanco(imagen) if tipo == "fundido_blanco" else imagen), alfa


def _cadena_atempo(v):
    """Filtros que cambian la velocidad del audio a `v` veces SIN cambiar el tono (cada atempo va de 0,5 a 100)."""
    out = []
    while v < 0.5 - 1e-9:
        out.append("atempo=0.5")
        v /= 0.5
    out.append("atempo=%.6f" % v)
    return out


def desfase_de_fuente(f, info):
    """Segundos entre el inicio del contenedor y el cero de la linea de tiempo de esa fuente (el primer cuadro).
    Un tiempo de ffmpeg es el tiempo de la fuente MAS este desfase."""
    inicio = f.get("inicio")
    if inicio is not None:
        return float(inicio) - info["inicio_contenedor"]
    if info["video"] is not None:
        return _proxy._numero(info["video"].get("start_time")) - info["inicio_contenedor"]
    return 0.0


def siguiente_destino(carpeta, base, extension, acompanantes=()):
    """Primer nombre libre: base-v1.ext, base-v2.ext... Nunca pisa un archivo existente. `acompanantes`: otras extensiones que se
    escriben al lado (.srt, .vtt): el nombre tampoco sirve si alguno de esos ya existe."""
    n = 1
    while any(os.path.exists(os.path.join(carpeta, "%s-v%d%s" % (base, n, e))) for e in (extension,) + tuple(acompanantes)):
        n += 1
    return os.path.join(carpeta, "%s-v%d%s" % (base, n, extension))


def _nombre_seguro(texto):
    return re.sub(r"[^\w\-. ]+", "_", texto).strip(" ._")[:60] or "montaje"


# ------------------------------------------------------------- el grafo

class _Plan:
    """Todo lo que hace falta para armar el comando: entradas, grafo, duracion."""

    def __init__(self, p, formato, encuadre, foco, fps, con_video, con_audio, medir=None, normalizar=None, trabajo=None, subtitulos=None, gif=None,
                 previa=None):
        self.p = p
        self.previa = previa              # vista previa corta (motor/previa.py): el clip que da tamaño y fps, y el alto máximo
        self.subs = subtitulos            # {'frases', 'estilo'} para quemar sobre el video, o None
        self.gif = gif                    # {'ancho', 'fps'} si la salida es un GIF (la paleta se arma dentro del grafo)
        self.trabajo = trabajo            # carpeta temporal: ahi viven las copias de archivos externos (LUT) y los analisis
        self.preparaciones = []           # pasadas de analisis que hay que correr ANTES de exportar (estabilizar bien)
        self.sin_caras = 0                # clips con «Difuminar caras» donde no se encontro ninguna (se avisa al terminar)
        self._copias = {}
        self._animaciones = {}            # (huella, ancho) -> la serie de imágenes de una animación, ya en la carpeta de trabajo
        self._familias = {}              # clave de letra -> familia del archivo que se usa (para el .ass)
        self.formato = formato
        self.encuadre = encuadre
        self.foco = foco
        self.con_video = con_video
        self.con_audio = con_audio
        self.entradas = []
        self._clave = {}
        self.lineas = []
        self.fuentes = {}
        self.fps = fps
        self.capas = False                # hay video en las pistas de arriba (V2, V3) o huecos en la principal: todo va en el reloj común
        self._fps_exacto = None
        self.ancho = self.alto = 0
        self.duracion = 0.0
        self.tiene_audio = False
        self.medir = medir
        self.normalizar = normalizar
        self._n = 0
        try:
            self._construir()
        except _fx.ErrorEfecto as e:               # un ajuste que no se puede armar (por ejemplo, falta elegir la imagen de fondo)
            raise ExportError(str(e))

    # -- fuentes
    def _fuente(self, fid):
        if fid not in self.fuentes:
            f = self.p.fuentes[fid]
            if not os.path.isfile(f["ruta"]):
                raise ExportError("No encuentro el archivo original: %s" % f["ruta"])
            info = _proxy.sondear(f["ruta"])
            self.fuentes[fid] = {"ruta": f["ruta"], "info": info, "off": desfase_de_fuente(f, info)}
        return self.fuentes[fid]

    def _entrada(self, ruta, a, b, inicio):
        """(indice de entrada, x). a y b son tiempos de ffmpeg; x es donde se hace el -ss. `inicio` es dónde va en la línea de tiempo: solo
        comparten una entrada las piezas que suenan y se ven a la vez (el video y su audio). Con el mismo pedazo en dos lugares, FFmpeg
        lo leería para el primero y guardaría en memoria todos sus cuadros hasta que le tocara al segundo: unos 90 MB por segundo de
        video en 1080p. Repetir un clip de un minuto pedía más de 5 GB."""
        x = max(0.0, a - 0.5)
        clave = (ruta, round(x, 6), round(b, 6), round(inicio, 3))
        if clave not in self._clave:
            self._clave[clave] = len(self.entradas)
            self.entradas.append({"ruta": ruta, "ss": x, "t": (b - x) + 0.1})
        return self._clave[clave], x

    def _trans_con(self, clips, i):
        """Transicion REAL (tipo, duracion) en la entrada del clip i de una lista de clips (None si no hay o no se puede).
        La duracion se redondea para abajo a una cantidad PAR de cuadros cuando se conoce el framerate: asi cada mitad es
        de cuadros enteros, y el video, el audio y la cuenta de cuadros siguen exactos."""
        if i <= 0:
            return None
        a, b = clips[i - 1], clips[i]
        t = b.get("transicion")
        if not t or abs(self.p.fin(a) - b["inicio"]) > 1e-3:
            return None
        d = float(t["duracion"])
        if self.fps is not None:
            dt = 1.0 / _fraccion(self.fps)
            d = 2 * dt * int(d / (2 * dt) + 1e-9)
        return (t["tipo"], d) if d >= 0.04 else None

    def _extensiones(self, clips, i):
        """(segundos que se agregan antes, y despues) del clip i para las transiciones de sus dos bordes."""
        ent = self._trans_con(clips, i)
        sal = self._trans_con(clips, i + 1) if i + 1 < len(clips) else None
        return (ent[1] / 2 if ent else 0.0), (sal[1] / 2 if sal else 0.0)

    def _etiqueta(self, prefijo):
        self._n += 1
        return "%s%d" % (prefijo, self._n)

    def _cuadro(self, t):
        """El número de cuadro de salida del segundo t de la línea de tiempo: el más cercano, y los medios cuadros justos, para
        arriba. Es EL RELOJ COMÚN de un proyecto con pistas de arriba: toda pieza que ocupa de `a` a `b` sale con
        _cuadro(b) - _cuadro(a) cuadros, así el cuadro k de cada pista es el mismo instante. Una sola cuenta, con fracciones
        exactas: con dos maneras de redondear, un borde que cae justo en medio cuadro queda corrido un cuadro."""
        if self._fps_exacto is None:
            self._fps_exacto = Fraction(str(self.fps))
        return int(Fraction(str(round(t, 6))) * self._fps_exacto + Fraction(1, 2))

    # -- armado
    def _construir(self):
        p = self.p
        pistas_v = [t for t in p.pistas if t["tipo"] == "video" and t["clips"]]
        # la muestra corta de un proyecto con pistas de arriba (motor/previa.py) trae su largo: puede no tener ningún clip (un tramo negro)
        muestra = getattr(p, "muestra_de_capas", None)
        # un hueco en la pista principal va también por el reloj común: cuenta los cuadros justos aunque se mezclen videos de 25 y de 30
        self.capas = any(t["id"] != "V1" for t in pistas_v) or muestra is not None or hay_huecos(p.pistas)
        if self.con_video:
            if not pistas_v and muestra is None:
                raise ExportError("Este proyecto no tiene video: elegí un formato de audio.")
            if self.capas:
                # la película dura hasta donde llegue la imagen, sea de la pista principal o de una de arriba
                self.duracion = max([p.fin(c) for t in pistas_v for c in t["clips"]] + [muestra or 0.0])
            else:
                self.duracion = max(p.fin(c) for c in pistas_v[0]["clips"])
        else:
            self.duracion = p.duracion()
        if self.duracion < TOL:
            raise ExportError("No hay nada para exportar.")
        if self.con_video:
            if self.capas:
                self._video(next((t for t in pistas_v if t["id"] == "V1"), None))
            else:
                self._video(pistas_v[0])
        if self.con_audio:
            self._audio()

    def _destino_dims(self, primer_clip):
        meta = FORMATOS_VIDEO[self.formato]
        if meta:
            return meta
        return _dims_del_clip(self._fuente(primer_clip["fuente"])["info"]["video"], primer_clip)

    def _copiar_externo(self, ruta):
        """Lleva un archivo externo (una LUT) a la carpeta de trabajo y devuelve un nombre SIN carpetas: asi no hay que
        escapar rutas de Windows dentro del filtro."""
        if ruta in self._copias:
            return self._copias[ruta]
        de_red = _fx.aviso_de_red(ruta)             # antes de preguntar si existe: un proyecto ajeno puede traer una ruta de red
        if de_red:
            raise ExportError(de_red)
        if not os.path.isfile(ruta):
            raise ExportError("No encuentro el archivo: %s" % ruta)
        if self.trabajo is None:
            raise ExportError("No se pueden usar archivos externos en este tipo de exportacion.")
        nombre = "externo%d%s" % (len(self._copias) + 1, os.path.splitext(ruta)[1].lower())
        shutil.copyfile(ruta, os.path.join(self.trabajo, nombre))
        self._copias[ruta] = nombre
        return nombre

    def _animacion(self, ruta, ancho):
        """Los cuadros ya dibujados de una animación Lottie para verla a `ancho` píxeles (motor/animaciones.py), puestos en la
        carpeta de trabajo: {patron, fps, cuadros}. Los dibuja la página antes de exportar; acá solo se buscan. Si la página no
        pasó por acá (un preset sobre otro proyecto) se usa la serie que haya quedado de esa animación, del tamaño que sea."""
        if self.trabajo is None:
            raise ExportError("No se pueden usar archivos externos en este tipo de exportacion.")
        try:
            info = _an.leer(ruta)
            clave = (info["huella"], ancho)
            if clave not in self._animaciones:
                serie = _an.buscar(info["huella"], _an.medidas(info, ancho), la_que_haya=True)
                if serie is None:
                    raise ExportError("La animación «%s» todavía no está preparada: abrí el proyecto en la ventana de Moviola y exportalo "
                                      "desde ahí." % info["nombre"])
                patron = _an.copiar(serie, self.trabajo, "animacion%d" % (len(self._animaciones) + 1))
                self._animaciones[clave] = {"patron": patron, "fps": serie["fps"], "cuadros": serie["cuadros"]}
        except _an.ErrorLottie as e:
            raise ExportError(str(e))
        except OSError as e:
            raise ExportError("No pude leer los cuadros de la animación: %s" % e)
        return self._animaciones[clave]

    def _escribir_texto(self, texto):
        """El texto de un titulo va en un archivo de la carpeta de trabajo (UTF-8): asi no hay que escapar nada en el filtro."""
        if self.trabajo is None:
            raise ExportError("No se puede escribir texto en este tipo de exportacion.")
        nombre = "texto%d.txt" % (len(self._copias) + 1)
        self._copias["#" + nombre] = nombre
        with io.open(os.path.join(self.trabajo, nombre), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(texto)
        return nombre

    def _fuente_letra(self, clave):
        """Copia la letra elegida a la carpeta de trabajo y devuelve su nombre. En Linux puede ser una libre parecida (letras.py):
        su familia queda en self._familias para el .ass de los subtítulos."""
        if "@" + clave in self._copias:
            return self._copias["@" + clave]
        hallada = _letras.buscar(clave)
        if not hallada:
            raise ExportError("Esta computadora no tiene la letra «%s»: elegí otra." % _fx.FUENTES[clave][0])
        if self.trabajo is None:
            raise ExportError("No se puede escribir texto en este tipo de exportacion.")
        ruta, familia = hallada
        ext = os.path.splitext(ruta)[1].lower()
        nombre = "letra%d%s" % (len(self._copias) + 1, ext if ext in _letras.EXTENSIONES else ".ttf")
        shutil.copyfile(ruta, os.path.join(self.trabajo, nombre))
        self._copias["@" + clave] = nombre
        self._familias[clave] = familia
        return nombre

    def _video(self, pista):
        clips = _fusionar(pista["clips"]) if pista is not None else []
        if self.previa:
            referencia = self.previa["referencia"]
        elif clips:
            referencia = clips[0]
        else:                               # la principal quedó vacía y hay video arriba: manda el primer clip de la pista de más abajo
            referencia = _fusionar(_pista_de_referencia(self.p)["clips"])[0]
        primera = self._fuente(referencia["fuente"])["info"]["video"]
        if self.fps is None:
            self.fps = fps_de_salida(primera)
        self.ancho, self.alto = self._destino_dims(referencia)
        quemar = bool(self.subs and self.subs["frases"] and self.trabajo is not None)
        if self.capas:
            self._video_con_capas(clips, "vcat" if (quemar or self.gif) else "vout")
        else:
            self._video_sola(clips, "vcat" if (quemar or self.gif) else "vout")
        ultimo = "vcat"
        if quemar:
            # los subtitulos se quemaban sobre el video YA armado: sus tiempos son los de la linea de tiempo
            est = self.subs["estilo"]
            self._fuente_letra(est["fuente"])          # la letra viaja a la carpeta de trabajo: libass la busca ahi (fontsdir)
            with io.open(os.path.join(self.trabajo, "subs.ass"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(_sub.a_ass(self.subs["frases"], est, self.ancho, self.alto, self.duracion, self.subs.get("palabras"),
                                    familia=self._familias.get(est["fuente"])))
            self.lineas.append("[vcat]ass=filename=subs.ass:fontsdir=.[%s]" % ("vsub" if self.gif else "vout"))
            ultimo = "vsub"
        if self.gif:
            # GIF: se baja a los cuadros por segundo y al ancho pedidos y se arma la MEJOR paleta de 256 colores de ESTE video
            self.lineas.append("[%s]fps=%d,scale=%d:-2:flags=lanczos,split[g1][g2];[g1]palettegen=stats_mode=diff[gp];[g2][gp]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle[vout]"
                               % (ultimo, self.gif["fps"], self.gif["ancho"]))
        if self.previa:
            # se arma a tamaño real (los efectos se ven como al exportar) y recién al final se achica, para que tarde menos
            self.lineas[-1] = self.lineas[-1].replace("[vout]", "[vpre]")
            self.lineas.append("[vpre]scale=-2:'min(%d,ih)'[vout]" % self.previa["alto"])

    def _video_sola(self, clips, salida):
        """La imagen de un proyecto de una sola pista de video: sus clips, uno detrás del otro, en `salida`. Es lo de siempre: un
        proyecto sin pistas de arriba tiene que dar el mismo grafo que antes de que existieran (pruebas/prueba_grafos_referencia.py)."""
        piezas, t = [], 0.0
        cadena = None                       # (etiqueta, duracion, si tiene transiciones) del tramo que se va armando: los clips pegados con transicion se encadenan

        def cerrar():
            nonlocal cadena
            if cadena is not None:
                if cadena[2]:
                    e = self._etiqueta("vk")
                    self.lineas.append("[%s]%s[%s]" % (cadena[0], _COLOR_CHICO % "", e))
                    cadena = (e,)
                piezas.append(cadena[0])
                cadena = None

        for i, c in enumerate(clips):
            hueco = c["inicio"] - t
            if hueco > 1e-3:
                cerrar()
                e = self._etiqueta("vh")
                self.lineas.append("color=c=black:s=%dx%d:r=%s:d=%.6f,format=yuv420p,setsar=1[%s]"
                                   % (self.ancho, self.alto, self.fps, hueco, e))
                piezas.append(e)
            ext_ini, ext_fin = self._extensiones(clips, i)
            seg = self._clip_video(c, ext_ini, ext_fin)
            largo_seg = (c["hasta"] - c["desde"]) / c.get("velocidad", 1.0) + ext_ini + ext_fin
            tr = self._trans_con(clips, i)
            if tr is not None and cadena is not None and hueco <= 1e-3:
                x = self._etiqueta("vx")
                self.lineas.append("[%s][%s]xfade=transition=%s:duration=%.6f:offset=%.6f[%s]"
                                   % (cadena[0], seg, _fx.TRANSICIONES[tr[0]]["xfade"], tr[1], cadena[1] - tr[1], x))
                cadena = (x, cadena[1] + largo_seg - tr[1], True)
            else:
                cerrar()
                cadena = (seg, largo_seg, ext_ini > 0.0 or ext_fin > 0.0)
            t = self.p.fin(c)
        cerrar()
        self.lineas.append("%sconcat=n=%d:v=1:a=0[%s]" % ("".join("[%s]" % s for s in piezas), len(piezas), salida))

    # -- un video encima de otro (las pistas de arriba)
    def _negro(self, cuadros):
        """Un tramo negro de exactamente `cuadros` cuadros."""
        e = self._etiqueta("vh")
        self.lineas.append("color=c=black:s=%dx%d:r=%s:d=%.6f,trim=end_frame=%d,format=yuv420p,setsar=1[%s]"
                           % (self.ancho, self.alto, self.fps, (cuadros + 2) / float(self._fps_exacto), cuadros, e))
        return e

    def _video_con_capas(self, clips, salida):
        """La imagen de un proyecto con video en las pistas de arriba. Abajo va la pista principal (`clips`, que puede estar
        vacía), armada como siempre pero EN EL RELOJ COMÚN: cada pieza (hueco, clip, cadena de clips con transiciones) sale con
        la cantidad exacta de cuadros que le toca (ver _cuadro), y si lo de arriba sigue después de su final se alarga con
        negro hasta ahí. Encima van las pistas de arriba (_poner_capas). Un espacio de menos de HUECO_MINIMO entre dos clips no se
        pinta de negro (sería un parpadeo): sigue el último cuadro del que termina."""
        piezas, t = [], 0.0

        def fin_visto(i):
            fin = self.p.fin(clips[i])
            if i + 1 < len(clips) and TOL < clips[i + 1]["inicio"] - fin <= HUECO_MINIMO:
                return clips[i + 1]["inicio"]
            return fin
        cadena = None                       # [etiqueta, duracion, inicio] de una cadena de clips pegados con transiciones

        def cerrar():
            nonlocal cadena
            if cadena is not None:
                e = self._etiqueta("vk")
                self.lineas.append("[%s]%s,tpad=stop=-1:stop_mode=clone,trim=end_frame=%d[%s]"
                                   % (cadena[0], _COLOR_CHICO % "", self._cuadro(t) - self._cuadro(cadena[2]), e))
                piezas.append(e)
                cadena = None

        for i, c in enumerate(clips):
            tr = self._trans_con(clips, i)
            ext_ini, ext_fin = self._extensiones(clips, i)
            if tr is None:
                cerrar()
                hueco = self._cuadro(c["inicio"]) - self._cuadro(t)
                if hueco > 0:
                    piezas.append(self._negro(hueco))
            if ext_ini == 0.0 and ext_fin == 0.0:
                if self._cuadro(fin_visto(i)) > self._cuadro(c["inicio"]):       # uno que no llega a ocupar un cuadro no se arma
                    piezas.append(self._clip_video(c, hasta=fin_visto(i)))
            else:
                seg = self._clip_video(c, ext_ini, ext_fin)
                largo_seg = (c["hasta"] - c["desde"]) / c.get("velocidad", 1.0) + ext_ini + ext_fin
                if tr is not None:
                    x = self._etiqueta("vx")
                    self.lineas.append("[%s][%s]xfade=transition=%s:duration=%.6f:offset=%.6f[%s]"
                                       % (cadena[0], seg, _fx.TRANSICIONES[tr[0]]["xfade"], tr[1], cadena[1] - tr[1], x))
                    cadena = [x, cadena[1] + largo_seg - tr[1], cadena[2]]
                else:
                    cadena = [seg, largo_seg, c["inicio"]]
            t = fin_visto(i)
        cerrar()
        resto = self._cuadro(self.duracion) - self._cuadro(t)
        if resto > 0:                       # lo de arriba sigue después del final de la principal: negro hasta ahí
            piezas.append(self._negro(resto))
        if not piezas:
            raise ExportError("No hay nada para exportar.")
        capas = self._capas_por_poner()
        abajo = salida if not capas else self._etiqueta("vb")
        self.lineas.append("%sconcat=n=%d:v=1:a=0[%s]" % ("".join("[%s]" % s for s in piezas), len(piezas), abajo))
        for i, isla in enumerate(capas):
            abajo = self._poner_isla(isla, abajo, salida if i == len(capas) - 1 else None)

    def _lugar(self, c):
        """Cómo va sobre la imagen un clip de una pista de arriba (su «capa»: motor/efectos.CAPA): {completa, ancho, alto (el
        tamaño con que se arma), x, y (expresiones de overlay), opacidad, claves (las que cuentan), alfa (lleva transparencia)}."""
        capa = c.get("capa") or {"params": _fx.defectos(_fx.TIPO_CAPA)}
        params, claves = capa["params"], _fx.claves_capa(capa)
        completa = params["modo"] != "recuadro"
        forma = None
        if not completa:
            vw, vh = _dims_del_clip(self._fuente(c["fuente"])["info"]["video"], c)
            forma = vw / float(vh)
        vel, rev = c.get("velocidad", 1.0), bool(c.get("reversa"))
        # en el overlay el tiempo es el de la película: el clip empieza en su «inicio»
        w, h, x, y = _fx.lugar_capa(capa, self.ancho, self.alto, forma,
                                    lambda var: _cl.variable_fuente(c["desde"], c["hasta"], vel, rev, c["inicio"], var))
        deja_ver = any(e.get("activo", True) and e["tipo"] == "quitar_fondo" and e["params"]["fondo"] == "transparente" for e in c.get("efectos", []))
        trans = {"in": c.get("transicion"), "out": c.get("transicion_salida")}
        for lado, t in trans.items():
            if t and completa and t["tipo"] in _DESLIZAR:       # a pantalla completa deslizarse es moverlo: ni transparencia hace falta
                x = self._deslizado(x, c, lado, t)
        con_alfa = any(t and not (completa and t["tipo"] in _DESLIZAR) for t in trans.values())
        return {"trans": trans, "completa": completa, "ancho": w, "alto": h, "x": x, "y": y, "opacidad": float(params["opacidad"]), "claves": claves,
                "alfa": bool(claves.get("opacidad")) or params["opacidad"] < 0.999 or c["fade_in"] > TOL or c["fade_out"] > TOL or deja_ver or con_alfa}

    def _deslizado(self, x, c, lado, t):
        """La `x` del overlay de un clip a pantalla completa que entra o sale deslizándose por encima. Mismo recorrido que la transición de la
        pista principal, pero sin empujar lo de abajo. El tiempo del overlay es el de la película, y el clip empieza en su cuadro exacto."""
        fps = _fraccion(self.fps)
        borde = self._cuadro(c["inicio"] if lado == "in" else self.p.fin(c)) / fps
        d, signo = t["duracion"], 1 if t["tipo"] == "deslizar_izquierda" else -1
        if lado == "in":                    # deslizar a la izquierda: entra desde la derecha
            return "(%s)+%d*W*max(0,1-(t-%.6f)/%.6f)" % (x, signo, borde, d)
        return "(%s)-%d*W*max(0,(t-%.6f)/%.6f)" % (x, signo, borde - d, d)

    def _capas_por_poner(self):
        """Las ISLAS de las pistas de arriba, en el orden en que se pintan (V2, después V3; en cada una, por tiempo). Una isla es
        un tramo de clips de una pista que se tocan y van en el mismo lugar, sin claves: se pegan entre sí y se ponen encima
        con UN solo overlay (cuesta lo mismo que un clip; ver el diseño de las pistas de video). Un clip con claves en su lugar
        es una isla él solo: su lugar depende de su propio tiempo. En los huecos entre islas no hay nada: ni relleno ni mezcla."""
        islas = []
        for pista in self.p.pistas_de_arriba():
            previa = None
            for c in _fusionar(pista["clips"]):
                ini, fin = self._cuadro(c["inicio"]), self._cuadro(self.p.fin(c))
                if fin <= ini:              # no llega a ocupar un cuadro
                    continue
                lugar = self._lugar(c)
                geo = (lugar["ancho"], lugar["alto"], lugar["x"], lugar["y"])
                if previa is not None and not lugar["claves"] and not previa["claves"] and previa["fin"] == ini and previa["geo"] == geo:
                    previa["clips"].append((c, lugar))
                    previa["fin"] = fin
                    previa["alfa"] = previa["alfa"] or lugar["alfa"]
                else:
                    previa = {"clips": [(c, lugar)], "ini": ini, "fin": fin, "geo": geo, "claves": bool(lugar["claves"]), "alfa": lugar["alfa"]}
                    islas.append(previa)
        return islas

    def _poner_isla(self, isla, abajo, salida=None):
        """Pone una isla encima de la imagen `abajo` y devuelve la etiqueta del resultado (`salida`, si se da). La isla empieza
        en su cuadro exacto: se corre un número ENTERO de cuadros (con un corrimiento en segundos, un clip de 25 por segundo
        sobre un video de 30 entra un cuadro antes: está medido en pruebas/prueba_capas_ffmpeg.py)."""
        piezas = [self._clip_video(c, lugar=dict(lugar, alfa=isla["alfa"])) for c, lugar in isla["clips"]]
        e = self._etiqueta("vi")
        pegar = "%sconcat=n=%d:v=1:a=0," % ("".join("[%s]" % s for s in piezas), len(piezas)) if len(piezas) > 1 else "[%s]" % piezas[0]
        self.lineas.append("%ssetpts=PTS-STARTPTS+round(%d/(%s)/TB)[%s]" % (pegar, isla["ini"], self.fps, e))
        salida = salida or self._etiqueta("vo")
        self.lineas.append("[%s][%s]overlay=x='%s':y='%s':eof_action=pass[%s]" % (abajo, e, isla["geo"][2], isla["geo"][3], salida))
        return salida

    def _clip_video(self, c, ext_ini=0.0, ext_fin=0.0, lugar=None, hasta=None):
        """Arma un clip de video y devuelve la etiqueta de su imagen. `lugar` (solo para un clip de una pista de arriba; ver
        _lugar): el tamaño al que se arma y su transparencia. Sin `lugar` es un clip de la pista principal: tapa toda la imagen.
        `hasta` (en el reloj común): hasta qué segundo de la película se ve, si es más que su final (queda su último cuadro)."""
        f = self._fuente(c["fuente"])
        v = f["info"]["video"]
        vel = c.get("velocidad", 1.0)
        # las extensiones de las transiciones estan en segundos de la LINEA DE TIEMPO: en la fuente son `vel` veces mas
        a, b = c["desde"] + f["off"] - ext_ini * vel, c["hasta"] + f["off"] + ext_fin * vel
        largo = (c["hasta"] - c["desde"]) / vel + ext_ini + ext_fin
        efectos_activos = [e for e in c.get("efectos", []) if e.get("activo", True) and _fx.categoria(e["tipo"]) == "video"]
        if _es_android() and largo > LIMITE_FONDO_TELEFONO + 0.05 and any(e["tipo"] == "quitar_fondo_ia" for e in efectos_activos):
            raise ExportError("«Quitar el fondo (IA)» en el teléfono funciona con clips de hasta %d segundos, y este dura %d. "
                              "Dividí el clip o hacelo en la computadora." % (LIMITE_FONDO_TELEFONO, round(largo)))
        # lo que deja la imagen «cruda» lista: sin entrelazado y con pixeles cuadrados
        base = []
        if f["info"]["entrelazado"]:
            base.append("yadif=mode=0:parity=-1:deint=1")
        sar = _sar(v)
        if abs(sar - 1.0) > 1e-3:
            base.append("scale=w='trunc(iw*sar/2)*2':h=ih,setsar=1")
        vw, vh = _dims_visibles(v)
        mejora = next((e for e in efectos_activos if _fx.es_preparado_video(e["tipo"])), None)
        ia_lenta = c.get("interpolar") == "ia" and vel < 1.0
        preparado = bool(mejora or ia_lenta)
        fps_fuente = fps_de_salida(v)
        x0 = max(0.0, a - 0.5)
        img_prep = None
        if preparado:
            # IA (motor/ia_video.py): el MISMO tramo que la entrada normal, procesado antes en un video aparte
            if not self.trabajo:
                raise ExportError("Falta la carpeta de trabajo para preparar la imagen.")
            escala = int(mejora["params"]["escala"]) if mejora else 0
            if escala and (max(vw, vh) * escala > _ia.MAX_LADO[0] or min(vw, vh) * escala > _ia.MAX_LADO[1]):
                raise ExportError("Agrandar %d veces un video de %dx%d lo dejaría más grande que 8K: elegí menos." % (escala, vw, vh))
            prep = {"tipo": "imagen", "ruta": f["ruta"], "ss": x0, "t": (b - x0) + 0.1, "indice": v["index"],
                    "prefijo": ",".join(base + ([_proxy._TONEMAP] if f["info"]["hdr"] else [])), "fps": fps_fuente,
                    "escala": escala, "modelo": mejora["params"]["tipo"] if mejora else "",
                    "interpolar": _ia.factor_interpolacion(vel, _fraccion(fps_fuente), _fraccion(self.fps)) if ia_lenta else 0}
            huella = hashlib.sha1(json.dumps([prep[x] for x in ("ruta", "indice", "prefijo", "fps", "escala", "modelo", "interpolar")]
                                             + [round(prep["ss"], 6), round(prep["t"], 6)]).encode("utf-8")).hexdigest()[:16]
            prep["salida"] = "img-%s.mkv" % huella
            if not any(q.get("salida") == prep["salida"] for q in self.preparaciones):
                self.preparaciones.append(prep)
            img_prep = prep
            if escala:
                vw, vh = _fx.dims_tras(mejora["tipo"], mejora["params"], vw, vh)
        # caras (motor/caras.py): tapar las caras y/o recortar siguiendo a la persona. Tambien es una preparacion: trabaja
        # sobre la imagen con los efectos que cambian el tamano ya puestos (rotar, recortar bordes), asi el recorte final
        # se elige mirando la imagen tal como va a quedar.
        tapa = next((e for e in efectos_activos if e["tipo"] == "difuminar_caras"), None)
        quita = next((e for e in efectos_activos if e["tipo"] == "quitar_fondo_ia"), None)
        tapa_obj = [e for e in efectos_activos if e["tipo"] == "difuminar_objeto" and not _fx.es_neutro(e["tipo"], e["params"])]
        antes_hechos = False
        caras_prep = None
        # el tamaño al que se arma: el de la salida, o el de su recuadro si es un clip de arriba que no va a pantalla completa
        # (ahí no hay encuadre que elegir: el clip entra entero, con su forma, y «seguir a la persona» no se aplica)
        en_recuadro = lugar is not None and not lugar["completa"]
        dw, dh = (lugar["ancho"], lugar["alto"]) if lugar is not None else (self.ancho, self.alto)
        seguir = self.encuadre == "seguir" and not en_recuadro
        if (tapa or quita or tapa_obj or seguir) and self.con_video:
            pre, w2, h2 = [], vw, vh
            mini = {"fps": self.fps, "fps_n": _fraccion(self.fps), "largo": largo, "t0": ext_ini}
            for e in efectos_activos:
                if _fx.etapa(e["tipo"]) == "antes":
                    fx = _fx.filtro_video(e["tipo"], e["params"], dict(mini, ancho=w2, alto=h2))
                    if fx:
                        pre.append(fx)
                        w2, h2 = _fx.dims_tras(e["tipo"], e["params"], w2, h2)
            sigue = None
            if seguir and self.ancho and abs(w2 / float(h2) - self.ancho / float(self.alto)) > 0.01:
                sigue = _caras.ventana(w2, h2, self.ancho / float(self.alto))
            objs = None
            if tapa_obj:
                # objetos seguidos (motor/objetos.py): la pista se marco sobre la fuente; se lleva a la imagen que llega aca
                objs = []
                antes = [e for e in efectos_activos if _fx.etapa(e["tipo"]) == "antes" and not _fx.es_preparado_video(e["tipo"])]
                for e in tapa_obj:
                    o = (getattr(self.p, "objetos", None) or {}).get(e["params"]["objeto"])
                    if not o or not o.get("pista"):
                        raise ExportError("«Difuminar un objeto»: el objeto ya no está (o no se siguió). Elegí otro en el efecto.")
                    if o.get("fuente") != c["fuente"]:
                        raise ExportError("«Difuminar un objeto»: «%s» se marcó en otro video. Elegí uno de este clip." % o.get("nombre", ""))
                    pista = []
                    for q in o["pista"]:
                        if len(q) == 5:
                            caja = list(q[1:])
                            for e2 in antes:
                                caja = _fx.caja_tras(e2["tipo"], e2["params"], caja)
                            pista.append([q[0]] + [round(v, 5) for v in caja])
                        else:
                            pista.append([q[0]])
                    objs.append({"pista": pista, "forma": e["params"].get("forma", "difuminar"),
                                 "margen": float(e["params"].get("margen", 15)), "ovalo": bool(e["params"].get("ovalo"))})
            if tapa or sigue or quita or objs:
                if not self.trabajo:
                    raise ExportError("Falta la carpeta de trabajo para preparar el video cuadro por cuadro.")
                if img_prep:
                    r = Fraction(str(fps_fuente)).limit_denominator(100000) * (img_prep["interpolar"] or 1)
                    origen = {"ruta": os.path.join(self.trabajo, img_prep["salida"]), "ss": 0.0, "indice": 0, "prefijo": "",
                              "fps": "%d/%d" % (r.numerator, r.denominator)}
                else:
                    origen = {"ruta": f["ruta"], "ss": x0, "indice": v["index"], "fps": fps_fuente,
                              "prefijo": ",".join(base + ([_proxy._TONEMAP] if f["info"]["hdr"] else []))}
                pp = tapa["params"] if tapa else {}
                pf = quita["params"] if quita else {}
                fondo = None
                if quita:
                    fondo = {"fondo": pf.get("fondo", "difuminar"), "cuanto": float(pf.get("cuanto", 60)), "imagen": ""}
                    if fondo["fondo"] == "imagen":
                        img = pf.get("imagen") or ""
                        if _fx.aviso_de_red(img):
                            raise ExportError(_fx.aviso_de_red(img))
                        if not img or not os.path.isfile(img):
                            raise ExportError("«Quitar el fondo»: falta la imagen de fondo (o se movió de lugar). Elegila de nuevo en el efecto.")
                        fondo["imagen"] = img
                        fondo["fecha"] = os.path.getmtime(img)      # si la imagen cambia, se vuelve a preparar
                caras_prep = dict(origen, tipo="caras", t=(b - x0) + 0.1, ancho=w2, alto=h2,
                                  prefijo=",".join(x for x in [origen["prefijo"]] + pre if x),
                                  difuminar={"forma": pp.get("forma", "difuminar"), "margen": float(pp.get("margen", 30)),
                                             "sensibilidad": pp.get("sensibilidad", "alta"), "chicas": bool(pp.get("chicas"))} if tapa else None,
                                  seguir={"ancho": sigue[0], "alto": sigue[1], "foco": [round(self.foco[0], 4), round(self.foco[1], 4)]} if sigue else None,
                                  fondo=fondo, objetos=objs, s0=round(x0 - f["off"], 6))
                huella = hashlib.sha1(json.dumps([caras_prep[x] for x in ("ruta", "indice", "prefijo", "fps", "ancho", "alto", "difuminar", "seguir", "fondo", "objetos", "s0")]
                                                 + [round(caras_prep["ss"], 6), round(caras_prep["t"], 6)], sort_keys=True).encode("utf-8")).hexdigest()[:16]
                caras_prep["salida"] = "caras-%s.mkv" % huella
                if not any(q.get("salida") == caras_prep["salida"] for q in self.preparaciones):
                    self.preparaciones.append(caras_prep)
                vw, vh = sigue or (w2, h2)
                antes_hechos = True
                preparado = True
        if caras_prep or img_prep:
            k, x = self._entrada(os.path.join(self.trabajo, (caras_prep or img_prep)["salida"]), a - x0, b - x0, c["inicio"])
            a, b = a - x0, b - x0
            base = []
        else:
            k, x = self._entrada(f["ruta"], a, b, c["inicio"])
        cad = ["trim=start=%.6f:end=%.6f" % (a - x - 0.0005, b - x - 0.0005), "setpts=PTS-STARTPTS"]
        if abs(vel - 1.0) > 1e-9:
            cad.append("setpts=PTS/%.6f" % vel)
        cad += base

        def ctx(ancho, alto, e=None):
            def preparacion(tipo, params):
                # el analisis ve la imagen EXACTAMENTE como llega a este efecto (todo lo que va antes en la cadena)
                nombre = "estab%d.trf" % (len(self.preparaciones) + 1)
                self.preparaciones.append({"ruta": self.entradas[k]["ruta"], "ss": self.entradas[k]["ss"], "t": self.entradas[k]["t"],
                                           "indice": 0 if preparado else v["index"], "prefijo": ",".join(cad), "trf": nombre})
                return nombre
            return {"ancho": ancho, "alto": alto, "copiar": self._copiar_externo, "animacion": self._animacion, "preparacion": preparacion,
                    "fuente": self._fuente_letra, "escribir_texto": self._escribir_texto, "fps": self.fps,
                    "encima": lugar is not None,          # un clip de una pista de arriba: debajo hay otro video

                    "fps_n": _fraccion(self.fps), "largo": largo, "t0": ext_ini,
                    # solo en la vista previa corta: lo que se le sacó adelante al clip (motor/previa.py)
                    "antes": c.get("_antes", 0.0), "antes_zoom": c.get("_antes_zoom", 0.0), "largo_zoom": c.get("_largo_zoom", largo),
                    # claves (keyframes): segundo de la fuente en cada cuadro. Los efectos van antes de `reverse`, asi que aca
                    # la imagen todavia va para adelante aunque el clip este al reves
                    "claves": (e or {}).get("claves") or {},
                    "fuente_t": lambda var: _cl.variable_fuente(c["desde"], c["hasta"], vel, False, ext_ini, var)}

        entrada = "%d:%d" % (k, 0 if preparado else v["index"])

        # 1) los que cambian el tamano de la imagen, ANTES de encuadrar
        for e in efectos_activos:
            if _fx.etapa(e["tipo"]) == "antes" and not antes_hechos:
                fx = _fx.filtro_video(e["tipo"], e["params"], ctx(vw, vh))
                if fx:
                    cad.append(fx)
                    vw, vh = _fx.dims_tras(e["tipo"], e["params"], vw, vh)
        if en_recuadro:
            if (vw, vh) != (dw, dh):
                cad.append("scale=%d:%d" % (dw, dh))            # el recuadro ya tiene la forma del clip: no hay nada que recortar
        elif (vw, vh) != (self.ancho, self.alto):
            if self.encuadre == "barras":
                cad.append("scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black"
                           % (self.ancho, self.alto, self.ancho, self.alto))
            else:
                cad.append("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d:x='(iw-ow)*%.4f':y='(ih-oh)*%.4f'"
                           % (self.ancho, self.alto, self.ancho, self.alto, self.foco[0], self.foco[1]))
        if f["info"]["hdr"] and not preparado:
            cad.append(_proxy._TONEMAP)
        if c.get("interpolar") is True and vel < 1.0:
            # camara lenta suave: se inventan los cuadros que faltan entre los de la fuente (lento, pero se ve mucho mejor)
            cad.append("minterpolate=fps=%s:mi_mode=mci:mc_mode=aobmc:vsbmc=1" % self.fps)
        cad += ["fps=%s" % self.fps, "setsar=1", "format=yuv420p"]
        # 2) el resto de los efectos del clip, en orden, despues de encuadrar y antes de los fundidos
        # Un clip de arriba puede quedar con TRANSPARENCIA propia en el medio de la cadena (la pantalla verde quitada, con «el
        # video de abajo» atrás). De ahí en adelante la imagen la lleva consigo, salvo por los efectos que solo cambian el
        # color: a esos se les aparta antes y se les repone después (ver efectos.SOLO_COLOR).
        con_alfa, apartada = False, None
        for e in efectos_activos:
            if _fx.etapa(e["tipo"]) == "despues":
                complejo = _fx.es_complejo(e["tipo"])
                if apartada is not None and (complejo or not _fx.solo_color(e["tipo"])):
                    entrada, cad, apartada = self._reponer_alfa(entrada, cad, apartada), [], None
                if complejo:
                    # trae una entrada extra (una imagen, un fondo): se cierra la cadena que va y se arma un subgrafo aparte
                    if not _fx.es_neutro(e["tipo"], e["params"], e.get("claves")):
                        deja_ver = lugar is not None and e["tipo"] == "quitar_fondo" and e["params"]["fondo"] == "transparente"
                        previa_alfa = None
                        if deja_ver and con_alfa:       # ya traía transparencia (otro color quitado antes): se junta con la nueva
                            sig, previa_alfa = self._apartar_alfa(entrada, cad)
                        else:
                            sig = self._etiqueta("vc")
                            self.lineas.append("[%s]%s[%s]" % (entrada, ",".join(cad) or "null", sig))
                        lineas, entrada = _fx.subgrafo(e["tipo"], e["params"], ctx(dw, dh, e), sig, self._etiqueta)
                        self.lineas += lineas
                        cad = []
                        if previa_alfa is not None:
                            imagen, nueva = self._apartar_alfa(entrada, [])
                            junta = self._etiqueta("va")
                            self.lineas.append("[%s][%s]blend=all_mode=multiply[%s]" % (previa_alfa, nueva, junta))
                            entrada = self._reponer_alfa(imagen, [], junta)
                        if e["tipo"] == "quitar_fondo":
                            con_alfa = deja_ver         # con cualquier otro fondo, la imagen vuelve a tapar todo
                    continue
                fx = _fx.filtro_video(e["tipo"], e["params"], ctx(dw, dh, e))
                if fx:
                    if con_alfa and apartada is None and _fx.solo_color(e["tipo"]):
                        entrada, apartada = self._apartar_alfa(entrada, cad)
                        cad = []
                    cad.append(fx)
        if apartada is not None:
            entrada, cad = self._reponer_alfa(entrada, cad, apartada), []
        if c.get("reversa"):
            # `reverse` guarda TODOS los cuadros del clip en memoria: se avisa antes de que ffmpeg se quede sin ella
            if largo * _fraccion(self.fps) * dw * dh * 1.5 > 3.0e9:
                raise ExportError("Un clip al revés tan largo y pesado usa demasiada memoria: cortalo en tramos más cortos.")
            cad.append("reverse")
        if self.capas:
            # con pistas de arriba, TODAS las piezas van en el reloj común (ver _cuadro). Las de una cadena con transiciones se
            # cuentan juntas, al cerrar la cadena (_video_con_capas)
            cuadros = self._cuadro(self.p.fin(c) if hasta is None else hasta) - self._cuadro(c["inicio"])
            if ext_ini == 0.0 and ext_fin == 0.0:
                cad.append("tpad=stop=-1:stop_mode=clone,trim=end_frame=%d" % max(1, cuadros))
        elif (abs(vel - 1.0) > 1e-9 or c.get("reversa")) and ext_ini == 0.0 and ext_fin == 0.0:
            # cantidad EXACTA de cuadros: con otra velocidad el largo del clip no es un multiplo del cuadro de salida y el
            # redondeo de cada clip se acumularia (el video terminaria corrido del audio). Se cuenta sobre el tiempo acumulado.
            fps_n = _fraccion(self.fps)
            n = int(round(self.p.fin(c) * fps_n)) - int(round(c["inicio"] * fps_n))
            cad.append("tpad=stop=3:stop_mode=clone,trim=end_frame=%d" % max(1, n))
        if lugar is not None:
            return self._terminar_capa(c, lugar, entrada, cad, largo, max(1, cuadros), con_alfa)
        fundidos = []
        if c["fade_in"] > TOL:
            fundidos.append("fade=t=in:st=0:d=%.6f:color=black" % c["fade_in"])
        if c["fade_out"] > TOL:
            fundidos.append("fade=t=out:st=%.6f:d=%.6f:color=black" % (largo - c["fade_out"], c["fade_out"]))
        cad += _a_blanco(fundidos) if c.get("color_fundido") == "blanco" else fundidos
        if ext_ini > 0.0 or ext_fin > 0.0:      # va en una cadena de transiciones: vuelve a su color de siempre al cerrarla
            cad.append(_COLOR_GRANDE % "")
        e = self._etiqueta("v")
        self.lineas.append("[%s]%s[%s]" % (entrada, ",".join(cad) or "null", e))
        return e

    def _apartar_alfa(self, entrada, cad):
        """Cierra la cadena de una imagen con transparencia y aparta esa transparencia: (etiqueta de la imagen, etiqueta de su alfa)."""
        imagen, copia, alfa = self._etiqueta("vc"), self._etiqueta("vc"), self._etiqueta("va")
        self.lineas.append("[%s]%ssplit[%s][%s]" % (entrada, "".join(x + "," for x in cad), imagen, copia))
        self.lineas.append("[%s]alphaextract[%s]" % (copia, alfa))
        return imagen, alfa

    def _reponer_alfa(self, entrada, cad, alfa):
        """Cierra la cadena y le pone a la imagen la transparencia `alfa` (la que se apartó). Devuelve la etiqueta."""
        if cad:
            imagen = self._etiqueta("vc")
            self.lineas.append("[%s]%s[%s]" % (entrada, ",".join(cad), imagen))
            entrada = imagen
        e = self._etiqueta("vc")
        self.lineas.append("[%s][%s]alphamerge[%s]" % (entrada, alfa, e))
        return e

    def _terminar_capa(self, c, lugar, entrada, cad, largo, cuadros, con_alfa=False):
        """El final de la cadena de un clip de una pista de arriba: su transparencia y, si el tamaño tiene claves, el tamaño de
        cada cuadro. Los fundidos de un clip de arriba van hacia TRANSPARENTE (dejan ver lo de abajo), no hacia negro o blanco.
        Sin nada de eso el clip queda como está (opaco): componerlo cuesta menos. `con_alfa`: la imagen ya trae transparencia
        propia (la pantalla verde quitada); la opacidad se le suma, no la reemplaza.
        El tiempo de estos filtros es el del clip (empieza en 0), y las claves van en segundos de su archivo."""
        vel, rev = c.get("velocidad", 1.0), bool(c.get("reversa"))
        claves = lugar["claves"]

        def animado(pid, var):
            spec = _fx.animables(_fx.TIPO_CAPA)[pid]
            return _cl.expresion(claves[pid], _cl.variable_fuente(c["desde"], c["hasta"], vel, rev, 0.0, var), spec["min"], spec["max"])

        # Las transiciones contra lo que se ve debajo se hacen con la transparencia del clip, sin copiar lo de abajo: con una copia, diez
        # clips en 1080p pasaban de 5 GB de memoria (docs/desarrollo/DECISIONES.md). Las de deslizarse a pantalla completa ya van en el
        # overlay (_deslizado): acá llegan las que son adentro de un recuadro.
        trans = {lado: t for lado, t in lugar["trans"].items() if t and not (lugar["completa"] and t["tipo"] in _DESLIZAR)}
        desliza = {lado: t for lado, t in trans.items() if t["tipo"] in _DESLIZAR}
        cola = []                           # lo que va después de darle transparencia al clip
        if lugar["alfa"]:
            if c["fade_in"] > TOL:
                cola.append("fade=t=in:st=0:d=%.6f:alpha=1" % c["fade_in"])
            if c["fade_out"] > TOL:
                cola.append("fade=t=out:st=%.6f:d=%.6f:alpha=1" % (largo - c["fade_out"], c["fade_out"]))
        for lado, t in trans.items():
            color, alfa = _fundido_encima(t["tipo"], lado, largo, t["duracion"])
            cad += color
            cola += alfa
        tamano = []
        if claves.get("tamano"):
            # el clip se armó al tamaño más grande que toma; acá se lleva al de cada cuadro. Va al final: después de este filtro
            # la imagen cambia de tamaño cuadro a cuadro, y eso solo lo entiende el overlay que la pone encima
            tope = _fx.tamano_capa(100, self.ancho, self.alto, lugar["ancho"] / float(lugar["alto"]))[0]
            tamano.append("scale=w='min(%d,max(2,trunc(%d*(%s)/200)*2))':h=-2:eval=frame" % (tope, self.ancho, animado("tamano", "t")))
        if not desliza:
            cola += tamano
        e = self._etiqueta("v")
        mascara = self._mascara({lado: t for lado, t in trans.items() if t["tipo"] in _CON_MASCARA}, lugar, largo, cuadros)
        if lugar["alfa"] and claves.get("opacidad"):
            # la opacidad cambia con el tiempo: una imagen gris chica, cuyo brillo es la opacidad de ese cuadro, agrandada y puesta
            # como transparencia del clip. Hacer la cuenta en cada píxel del video (geq, como en el logo) tarda unas 30 veces más
            propia = None
            if con_alfa:
                imagen, propia = self._apartar_alfa(entrada, cad)
            else:
                imagen = self._etiqueta("vc")
                self.lineas.append("[%s]%s[%s]" % (entrada, ",".join(cad) or "null", imagen))
            gris = self._etiqueta("va")
            self.lineas.append("color=c=white:s=16x16:r=%s:d=%.6f,format=gray,geq=lum='255*clip(%s,0,1)',scale=%d:%d:flags=neighbor,"
                               "trim=end_frame=%d,setsar=1[%s]" % (self.fps, largo + 1.0, animado("opacidad", "T"), lugar["ancho"], lugar["alto"], cuadros, gris))
            for otra in (propia, mascara):
                if otra is not None:
                    gris = self._multiplicar(otra, gris)
            self.lineas.append("[%s][%s]alphamerge%s[%s]" % (imagen, gris, "".join("," + x for x in cola), e))
        elif mascara is not None:
            if con_alfa:
                imagen, propia = self._apartar_alfa(entrada, cad)
                mascara = self._multiplicar(propia, mascara)
            else:
                imagen = self._etiqueta("vc")
                self.lineas.append("[%s]%s[%s]" % (entrada, ",".join(cad) or "null", imagen))
            if lugar["opacidad"] < 0.999:
                cola.insert(0, _opacidad(lugar["opacidad"]))
            self.lineas.append("[%s][%s]alphamerge%s[%s]" % (imagen, mascara, "".join("," + x for x in cola), e))
        else:
            if lugar["alfa"]:
                cad.append("format=yuva420p")
                if lugar["opacidad"] < 0.999:
                    cad.append(_opacidad(lugar["opacidad"]))
            self.lineas.append("[%s]%s[%s]" % (entrada, ",".join(cad + cola) or "null", e))
        for lado, t in desliza.items():
            e = self._deslizar_adentro(e, lado, t, lugar, largo, cuadros)
        if desliza and tamano:
            sig = self._etiqueta("v")
            self.lineas.append("[%s]%s[%s]" % (e, ",".join(tamano), sig))
            e = sig
        return e

    def _multiplicar(self, a, b):
        """Junta dos transparencias (imágenes grises) en una."""
        junta = self._etiqueta("va")
        self.lineas.append("[%s][%s]blend=all_mode=multiply[%s]" % (a, b, junta))
        return junta

    def _mascara(self, trans, lugar, largo, cuadros):
        """La transparencia de un clip de arriba que entra o sale con una de _CON_MASCARA, como imagen gris: la misma transición de la pista
        principal, hecha entre negro (se ve lo de abajo) y blanco (se ve el clip). None si no tiene. El gris se escribe con geq, como la
        opacidad con claves: pedido por el nombre del color, el blanco salía en 235 y el clip quedaba un 8 % transparente."""
        if not trans:
            return None

        def plano(valor, dura):
            x = self._etiqueta("va")
            self.lineas.append("color=c=black:s=16x16:r=%s:d=%.6f,format=gray,geq=lum=%d,scale=%d:%d:flags=neighbor,setsar=1[%s]"
                               % (self.fps, dura, valor, lugar["ancho"], lugar["alto"], x))
            return x
        e = plano(255, largo + 1.0)
        for lado in ("in", "out"):
            t = trans.get(lado)
            if t:
                # el que se termina dura justo lo de la transición, como en la pista principal: si sigue, xfade tarda dos cuadros más en
                # soltarlo, y la cortina deja una columna sin descubrir
                negro, junta = plano(0, t["duracion"] + (0.0 if lado == "in" else 1.0)), self._etiqueta("va")
                self.lineas.append("[%s][%s]xfade=transition=%s:duration=%.6f:offset=%.6f[%s]"
                                   % (negro if lado == "in" else e, e if lado == "in" else negro, _fx.TRANSICIONES[t["tipo"]]["xfade"], t["duracion"],
                                      0.0 if lado == "in" else largo - t["duracion"], junta))
                e = junta
        final = self._etiqueta("va")
        self.lineas.append("[%s]trim=end_frame=%d[%s]" % (e, cuadros, final))
        return final

    def _deslizar_adentro(self, e, lado, t, lugar, largo, cuadros):
        """Un clip en un recuadro que entra o sale deslizándose: se corre adentro de su recuadro, contra una imagen transparente."""
        nada, grande, junta = self._etiqueta("va"), self._etiqueta("vc"), self._etiqueta("v")
        self.lineas.append("color=c=black@0:s=%dx%d:r=%s:d=%.6f,format=yuva444p,setsar=1[%s]" % (lugar["ancho"], lugar["alto"], self.fps, t["duracion"] + (0.0 if lado == "in" else 1.0), nada))
        self.lineas.append("[%s]%s[%s]" % (e, _COLOR_GRANDE % "a", grande))
        self.lineas.append("[%s][%s]xfade=transition=%s:duration=%.6f:offset=%.6f,%s,trim=end_frame=%d[%s]"
                           % (nada if lado == "in" else grande, grande if lado == "in" else nada, _fx.TRANSICIONES[t["tipo"]]["xfade"], t["duracion"],
                              0.0 if lado == "in" else largo - t["duracion"], _COLOR_CHICO % "a", cuadros, junta))
        return junta

    def _audio(self):
        p = self.p
        pistas = [t for t in p.pistas if t["tipo"] == "audio" and not t["silenciada"] and t["clips"]]
        salidas = []
        for t in pistas:
            piezas, fin = [], 0.0
            cadena = None
            clips = _fusionar(t["clips"], audio=True)

            def cerrar():
                nonlocal cadena
                if cadena is not None:
                    piezas.append(cadena)
                    cadena = None

            for i, c in enumerate(clips):
                hueco = c["inicio"] - fin
                if hueco > 1e-3:
                    cerrar()
                    e = self._etiqueta("ah")
                    self.lineas.append("anullsrc=r=48000:cl=stereo:d=%.6f,aformat=sample_rates=48000:channel_layouts=stereo[%s]" % (hueco, e))
                    piezas.append(e)
                ext_ini, ext_fin = self._extensiones(clips, i)
                seg = self._clip_audio(c, ext_ini, ext_fin)
                tr = self._trans_con(clips, i)
                if tr is not None and cadena is not None and hueco <= 1e-3:
                    x = self._etiqueta("ax")
                    self.lineas.append("[%s][%s]acrossfade=d=%.6f:c1=tri:c2=tri[%s]" % (cadena, seg, tr[1], x))
                    cadena = x
                else:
                    cerrar()
                    cadena = seg
                fin = p.fin(c)
            cerrar()
            e = self._etiqueta("at")
            self.lineas.append("%sconcat=n=%d:v=0:a=1[%s]" % ("".join("[%s]" % s for s in piezas), len(piezas), e))
            salidas.append(e)
        # ducking: las pistas de musica con "bajar cuando habla el audio del video" se comprimen con la voz como disparador: la de A1 y la
        # de las pistas donde suenan los videos de encima
        if salidas:
            etiquetas = {pistas[i]["id"]: salidas[i] for i in range(len(salidas))}
            fines = {t["id"]: max(p.fin(c) for c in t["clips"]) for t in pistas}
            de_voz = {t["id"] for t in p.pistas_de_voz()} | {"A1"}
            voces = [pid for pid in etiquetas if pid in de_voz]
            duck = [pid for pid in etiquetas if pid not in de_voz and (self.p.pista(pid).get("ducking") or {}).get("activo")]
            if voces and duck:
                disparos = [self._etiqueta("ak") for _ in duck]
                if len(voces) == 1:
                    voz_m = self._etiqueta("am")
                    self.lineas.append("[%s]asplit=%d[%s]%s" % (etiquetas[voces[0]], len(duck) + 1, voz_m, "".join("[%s]" % d for d in disparos)))
                    etiquetas[voces[0]] = voz_m
                else:
                    copias = []
                    for pid in voces:
                        voz_m, copia = self._etiqueta("am"), self._etiqueta("ac")
                        self.lineas.append("[%s]asplit=2[%s][%s]" % (etiquetas[pid], voz_m, copia))
                        etiquetas[pid] = voz_m
                        copias.append(copia)
                    self.lineas.append("%samix=inputs=%d:duration=longest:normalize=0,asplit=%d%s"
                                       % ("".join("[%s]" % x for x in copias), len(copias), len(duck), "".join("[%s]" % d for d in disparos)))
                fin_voz = max(fines[pid] for pid in voces)
                for pid, disparo in zip(duck, disparos):
                    red = float(self.p.pista(pid)["ducking"]["reduccion"])
                    razon = 1.0 / (1.0 - min(red, 19.0) / 20.0)          # con una voz ~20 dB sobre el umbral, la razon da la reduccion pedida
                    # el compresor termina cuando termina cualquiera de sus dos entradas: si la voz se acaba antes que la música (la
                    # película sigue con una foto o con un video sin sonido), la música se cortaba ahí. La voz sigue en silencio
                    if fin_voz < fines[pid] - 1e-3:
                        y = self._etiqueta("ay")
                        self.lineas.append("[%s]apad[%s]" % (disparo, y))
                        disparo = y
                    x = self._etiqueta("ad")
                    self.lineas.append("[%s][%s]sidechaincompress=threshold=0.05:ratio=%.2f:attack=20:release=300:makeup=1[%s]"
                                       % (etiquetas[pid], disparo, razon, x))
                    etiquetas[pid] = x
                salidas = [etiquetas[pistas[i]["id"]] for i in range(len(salidas))]
        if not salidas:
            return
        self.tiene_audio = True
        d = self.duracion
        if len(salidas) == 1:
            mezcla = "[%s]atrim=end=%.6f,apad=whole_dur=%.6f" % (salidas[0], d, d)
        else:
            mezcla = "%samix=inputs=%d:duration=longest:normalize=0,alimiter=limit=0.95,atrim=end=%.6f,apad=whole_dur=%.6f" % (
                "".join("[%s]" % s for s in salidas), len(salidas), d, d)
        if self.medir is not None:
            mezcla += ",loudnorm=I=%.1f:TP=-1.5:LRA=11:print_format=json" % self.medir
        elif self.normalizar:
            m = self.normalizar
            mezcla += (",loudnorm=I=%.1f:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:"
                       "offset=%s:linear=true") % (m["objetivo"], m["input_i"], m["input_tp"], m["input_lra"],
                                                   m["input_thresh"], m["target_offset"])
        self.lineas.append(mezcla + "[aout]")

    def _clip_audio(self, c, ext_ini=0.0, ext_fin=0.0):
        f = self._fuente(c["fuente"])
        vel = c.get("velocidad", 1.0)
        a, b = c["desde"] + f["off"] - ext_ini * vel, c["hasta"] + f["off"] + ext_fin * vel
        pista_entrada = c.get("pista_audio") or 0
        activos = [e for e in c.get("efectos", []) if e.get("activo", True)]
        sep = next((e for e in activos if e["tipo"] == "separar_voz"), None)
        voz = next((e for e in activos if e["tipo"] == "limpiar_voz"), None)
        if sep is not None or voz is not None:
            # «Separar voz y música» y «Limpiar la voz» (IA): el MISMO tramo que la entrada normal, pero preparado antes en
            # un .wav aparte. Si están los dos, primero se separa y después se limpia lo separado.
            if not self.trabajo:
                raise ExportError("Falta la carpeta de trabajo para preparar el audio.")
            x0 = max(0.0, a - 0.5)
            t = (b - x0) + 0.1
            ruta, ss, pista, prep = f["ruta"], x0, pista_entrada, None
            if sep is not None:
                prep = {"tipo": "separar", "ruta": ruta, "ss": ss, "t": t, "pista": pista,
                        "voz": float(sep["params"].get("voz", 100)), "musica": float(sep["params"].get("musica", 0))}
                huella = hashlib.sha1(json.dumps(["separar", ruta, round(ss, 6), round(t, 6), pista, prep["voz"], prep["musica"]]).encode("utf-8")).hexdigest()[:16]
                prep["salida"] = "separado-%s.wav" % huella
                if not any(q.get("salida") == prep["salida"] for q in self.preparaciones):
                    self.preparaciones.append(prep)
                ruta, ss, pista = os.path.join(self.trabajo, prep["salida"]), 0.0, 0
            if voz is not None:
                prep = {"tipo": "voz", "ruta": ruta, "ss": ss, "t": t, "pista": pista, "cuanto": voz["params"]["cuanto"]}
                huella = hashlib.sha1(json.dumps([prep["ruta"], round(ss, 6), round(t, 6), pista, prep["cuanto"]]).encode("utf-8")).hexdigest()[:16]
                prep["salida"] = "voz-%s.wav" % huella
                if not any(q.get("salida") == prep["salida"] for q in self.preparaciones):
                    self.preparaciones.append(prep)
            k, _ = self._entrada(os.path.join(self.trabajo, prep["salida"]), 0.0, t, c["inicio"])
            a_rel, b_rel = a - x0, b - x0
            pista_entrada = 0
        else:
            k, x = self._entrada(f["ruta"], a, b, c["inicio"])
            a_rel, b_rel = a - x, b - x
        largo = (c["hasta"] - c["desde"]) / vel + ext_ini + ext_fin
        cad = ["atrim=start=%.6f:end=%.6f" % (a_rel, b_rel), "asetpts=PTS-STARTPTS",
               "aformat=sample_rates=48000:channel_layouts=stereo"]
        con_efecto = voz is not None
        if abs(vel - 1.0) > 1e-9:
            con_efecto = True                                   # la velocidad tambien agrega o quita milisegundos
            if c.get("mantener_tono", True):
                cad += _cadena_atempo(vel)                      # cambia la velocidad SIN cambiar el tono
            else:
                cad += ["asetrate=%d" % int(round(48000 * vel)), "aresample=48000"]     # como una cinta: el tono sube o baja
        if c.get("reversa"):
            cad.append("areverse")
            con_efecto = True
        # efectos del clip, en orden, antes del volumen y los fundidos
        for e in c.get("efectos", []):
            if e.get("activo", True):
                fx = _fx.filtro_audio(e["tipo"], e["params"], self._etiqueta("fx") if e["tipo"] == "reverb" else "fx")
                if fx:
                    cad.append(fx)
                    con_efecto = True
        if con_efecto:
            # Algunos efectos agregan o quitan unos milisegundos (eco, tono): el clip tiene que durar EXACTAMENTE
            # lo mismo, o todo lo que viene despues se corre y el audio se desfasa del video.
            cad.append("apad=whole_dur=%.6f,atrim=end=%.6f" % (largo, largo))
        claves_vol = (c.get("claves") or {}).get("volumen")
        if claves_vol:
            # volumen con claves: se calcula en cada bloque de muestras. Aca el audio ya esta dado vuelta si el clip va al reves
            u = _cl.variable_fuente(c["desde"], c["hasta"], vel, bool(c.get("reversa")), ext_ini)
            cad.append("volume=eval=frame:volume='%s'" % _cl.expresion(claves_vol, u, 0.0, 4.0))
        elif abs(c["volumen"] - 1.0) > 1e-4:
            cad.append("volume=%.4f" % c["volumen"])
        if c["fade_in"] > TOL:
            cad.append("afade=t=in:st=0:d=%.6f:curve=%s" % (c["fade_in"], c["curva_in"]))
        if c["fade_out"] > TOL:
            cad.append("afade=t=out:st=%.6f:d=%.6f:curve=%s" % (largo - c["fade_out"], c["fade_out"], c["curva_out"]))
        e = self._etiqueta("a")
        self.lineas.append("[%d:a:%d]%s[%s]" % (k, pista_entrada, ",".join(cad), e))
        return e

    def grafo(self):
        return ";\n".join(self.lineas)


# --------------------------------------------------------------- ejecucion

def _escribir_grafo(texto):
    fd, ruta = tempfile.mkstemp(prefix=prefijo_temporal("grafo"), suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(texto)
    return ruta


def _comando_base(plan, grafo_ruta):
    cmd = [_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin"]
    for e in plan.entradas:
        cmd += ["-fflags", "+igndts", "-ss", "%.6f" % e["ss"], "-t", "%.6f" % e["t"], *SOLO_ARCHIVOS, "-i", e["ruta"]]
    cmd += [opcion_grafo_en_archivo(), grafo_ruta]
    return cmd


def _medir_volumen(p, objetivo, cancelar, trabajo=None):
    """Primera pasada de loudnorm: mide la mezcla final sin escribir nada. `trabajo`: la carpeta de la exportación
    (lo que se prepare para medir, como la voz limpia, queda ahí y la exportación lo reusa); si no se da, se usa una propia."""
    if trabajo is None:
        propia = tempfile.mkdtemp(prefix=prefijo_temporal("medir"))
        try:
            return _medir_volumen(p, objetivo, cancelar, propia)
        finally:
            shutil.rmtree(propia, ignore_errors=True)
    plan = _Plan(p, "original", "recortar", (0.5, 0.5), None, False, True, medir=objetivo, trabajo=trabajo)
    if not plan.tiene_audio:
        return None
    _correr_preparaciones(plan, cancelar)
    grafo = _escribir_grafo(plan.grafo())
    try:
        cmd = _comando_base(plan, grafo)
        cmd[1:3] = ["-hide_banner", "-loglevel", "info"]
        cmd += ["-map", "[aout]", "-f", "null", "-"]
        proc = _popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", creationflags=_SIN_VENTANA)
        salida = []
        for linea in proc.stdout:
            if cancelar is not None and cancelar.is_set():
                proc.kill()
                proc.wait()
                raise Cancelado()
            salida.append(linea)
        proc.wait()
    finally:
        _proxy._borrar(grafo)
    bloques = re.findall(r"\{[^{}]*\}", "".join(salida))
    if proc.returncode != 0 or not bloques:
        return None
    try:
        datos = json.loads(bloques[-1])
        if float(datos["input_i"]) < -70:           # silencio: no hay nada que normalizar
            return None
        datos["objetivo"] = objetivo
        return datos
    except (ValueError, KeyError):
        return None


def _correr(cmd, total_us, avisar, cancelar, parcial, cwd=None):
    proc = _popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", creationflags=_SIN_VENTANA, cwd=cwd)
    errores = []
    apagar = _vigilar(proc, cancelar)          # un analisis (estabilizar) no escribe nada: cancelar no puede esperar a la proxima linea
    try:
        for linea in proc.stdout:
            linea = linea.strip()
            if cancelar is not None and cancelar.is_set():
                proc.kill()
                raise Cancelado()
            if linea.startswith("out_time_us="):
                valor = linea.split("=", 1)[1]
                if avisar is not None and valor.lstrip("-").isdigit():
                    avisar(min(0.999, max(0.0, int(valor) / total_us)))
            elif linea and not _proxy._RUIDO.match(linea):
                errores.append(linea)
        proc.wait()
        if cancelar is not None and cancelar.is_set():
            raise Cancelado()
    except BaseException:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        if parcial:
            _proxy._borrar(parcial)
        raise
    finally:
        apagar()
    if proc.returncode != 0:
        if parcial:
            _proxy._borrar(parcial)
        if any("/filter_complex" in e and "nrecognized option" in e for e in errores):
            raise ExportError("No pude exportar: el FFmpeg de esta computadora es demasiado viejo para Moviola. "
                              + ("Instalá Moviola con su instalador (trae el suyo) o actualizá FFmpeg." if os.name == "nt" else
                                 "Necesita FFmpeg 6 o más nuevo (Linux Mint 22 o Ubuntu 24.04 lo traen)."))
        from motor import capacidades as _cap
        falta = _cap.que_falta(errores)            # el FFmpeg de Android puede venir sin alguna parte: se dice cuál, con palabras
        if falta:
            raise ExportError("No pude exportar. " + falta)
        detalle = (errores[-1] if errores else "ffmpeg terminó con error %s" % proc.returncode)
        detalle = re.sub(r"\[[^\]]*\]\s*", "", detalle)[:200]      # sin los prefijos tecnicos de ffmpeg
        raise ExportError("No pude exportar. %s" % detalle)


def _correr_preparaciones(plan, cancelar, al_avanzar=None):
    """Las pasadas de analisis que algunos efectos piden antes de exportar (estabilizar bien: detectar el movimiento de
    camara). Cada una ve la imagen exactamente como llega al efecto. Las de imagen con IA van PRIMERO (las demas pueden leer
    su resultado: estabilizar un clip agrandado analiza el video agrandado). Devuelve True si alguna IA uso el procesador."""
    orden = {"imagen": 0, "caras": 1, "separar": 2}
    imagenes = [q for q in plan.preparaciones if q.get("tipo") in orden]
    imagenes.sort(key=lambda q: orden[q["tipo"]])          # las de caras pueden leer lo que arma la IA
    cpu = False
    detector = recortador = separador = None
    for i, prep in enumerate(imagenes):
        if os.path.isfile(os.path.join(plan.trabajo, prep["salida"])):
            continue
        avance = (lambda f, i=i: al_avanzar((i + f) / len(imagenes))) if al_avanzar else None
        try:
            if prep["tipo"] == "imagen":
                cpu |= _ia.preparar(prep, plan.trabajo, cancelar, avance)["cpu"]
            elif prep["tipo"] == "separar":
                separador = separador or _separar.Separador()
                _separar.preparar(prep, plan.trabajo, cancelar, separador, avance)
            else:
                if prep.get("difuminar") or prep.get("seguir"):
                    detector = detector or _caras.Detector()
                if prep.get("fondo"):
                    recortador = recortador or _fondo.Recortador()
                r = _caras.preparar(prep, plan.trabajo, cancelar, avance, detector, recortador)
                cpu |= r["cpu"]
                if prep.get("difuminar") and r["caras"] == 0:
                    plan.sin_caras += 1
        except _ia.ErrorIA as e:
            raise ExportError(str(e))
        except (_caras.ErrorCaras, _fondo.ErrorFondo, _separar.ErrorSeparar) as e:
            raise ExportError(str(e))
    for prep in plan.preparaciones:
        if prep.get("tipo") in orden:
            continue
        if prep.get("tipo") == "voz":
            if os.path.isfile(os.path.join(plan.trabajo, prep["salida"])):
                continue                                # ya se limpio (al medir el volumen, por ejemplo)
            try:
                _voz.preparar(prep, plan.trabajo, cancelar)
            except _voz.ErrorVoz as e:
                raise ExportError(str(e))
            continue
        grafo = _escribir_grafo("[0:%d]%s,vidstabdetect=shakiness=5:accuracy=9:mincontrast=0.1:result=%s[o]" % (prep["indice"], prep["prefijo"], prep["trf"]))
        try:
            cmd = [_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-fflags", "+igndts", "-ss", "%.6f" % prep["ss"], "-t", "%.6f" % prep["t"],
                   *SOLO_ARCHIVOS, "-i", prep["ruta"], opcion_grafo_en_archivo(), grafo, "-map", "[o]", "-f", "null", "-"]
            _correr(cmd, None, None, cancelar, None, cwd=plan.trabajo)
        finally:
            _proxy._borrar(grafo)
        if not os.path.isfile(os.path.join(plan.trabajo, prep["trf"])):
            raise ExportError("No pude analizar el movimiento de la camara para estabilizar.")
    return cpu


def _duracion_de(ruta):
    d, tipos = _proxy._duracion_de(ruta)
    return d, tipos


def exportar(p, carpeta, nombre_base=None, formato="original", encuadre="recortar", foco=(0.5, 0.5),
             normalizar=False, lufs=-14.0, fps=None, codificador=None, al_progresar=None, cancelar=None, subtitulos=None,
             perfil="mp4_h264", calidad="alta", gif=None, previa=None):
    """Exporta el proyecto. Devuelve un dict con archivo, duracion, formato, tamano, fps, usado, respaldo,
    motivo_respaldo y normalizacion.

    formato: 'original' | 'vertical' | 'horizontal' | 'cuadrado' | 'wav' | 'mp3' | 'flac' | 'm4a'.
    encuadre: 'recortar' | 'barras' | 'seguir' (solo cuando la proporcion no coincide).
    foco: (x, y) de 0 a 1, centro del recorte cuando se recorta.
    codificador: codificador H.264 por hardware (motor/gpu.py) o None para el procesador; si falla, se repite
      con el procesador y se avisa en 'respaldo'.
    perfil: contenedor + codec del video (ver PERFILES: 'mp4_h264', 'mp4_h265', 'mp4_av1', 'webm_vp9', 'mov_prores', 'mkv_h264', 'gif').
      Los formatos de solo audio ignoran el perfil. calidad: 'alta' | 'equilibrada' | 'liviana' (no cuenta en ProRes ni en GIF).
      gif: {'ancho', 'fps'} (por defecto 480 de ancho y 10 cuadros por segundo). `codificador` (GPU) solo se usa con H.264 y H.265.
    subtitulos: {'quemar': bool, 'srt': bool, 'vtt': bool} sobre las frases del proyecto (p.subtitulos): 'quemar' las dibuja
      sobre el video; 'srt' y 'vtt' escriben un archivo al lado con el mismo nombre. Se devuelven en 'subtitulos'.
    """
    if formato not in FORMATOS_VIDEO and formato not in FORMATOS_AUDIO:
        raise ExportError("Formato de exportación desconocido.")
    if perfil == "copia" and formato not in FORMATOS_AUDIO:
        # Sin recodificar: los tramos se copian tal cual (motor/sin_recodificar.py)
        if formato != "original":
            raise ExportError("Sin recodificar solo exporta con el tamaño original: para pasarlo a otra forma hay que recodificar.")
        if normalizar:
            raise ExportError("Sin recodificar no puede nivelar el volumen: eso hay que recodificarlo.")
        if subtitulos and any(subtitulos.get(k) for k in ("quemar", "srt", "vtt")):
            raise ExportError("Sin recodificar no lleva subtítulos: los cortes se corren a los cuadros clave y no coincidirían.")
        from motor import sin_recodificar as _copia
        return _copia.exportar(p, carpeta, nombre_base, al_progresar, cancelar)
    if encuadre not in ("recortar", "barras", "seguir"):
        raise ExportError("El encuadre es 'recortar', 'barras' o 'seguir'.")
    es_audio = formato in FORMATOS_AUDIO
    if perfil not in PERFILES:
        raise ExportError("Ese tipo de archivo de video no existe.")
    if calidad not in CALIDADES:
        raise ExportError("La calidad es alta, equilibrada o liviana.")
    if perfil == "gif" and not es_audio:
        gif = dict(gif or {})
        gif.setdefault("ancho", 480)
        gif.setdefault("fps", 10)
        if isinstance(gif["ancho"], bool) or not isinstance(gif["ancho"], (int, float)) or not GIF_ANCHO[0] <= gif["ancho"] <= GIF_ANCHO[1]:
            raise ExportError("El ancho del GIF va de %d a %d." % GIF_ANCHO)
        if gif["fps"] not in GIF_FPS:
            raise ExportError("Los cuadros por segundo del GIF son %s." % ", ".join(str(x) for x in GIF_FPS))
        gif["ancho"] = int(gif["ancho"]) // 2 * 2
        if p.duracion() > GIF_DURACION_MAX:
            raise ExportError("Un GIF de más de %d minutos pesaría muchísimo: exportá un tramo más corto o elegí otro tipo de archivo." % (GIF_DURACION_MAX // 60))
    else:
        gif = None
    if perfil == "gif" and not es_audio and codificador:
        codificador = None
    if not es_audio and codificador and PERFILES[perfil]["gpu"] is None:
        codificador = None
    os.makedirs(carpeta, exist_ok=True)
    if nombre_base is None:
        primera = next(iter(p.fuentes.values()), None)
        nombre_base = os.path.splitext(os.path.basename(primera["ruta"]))[0] if primera else "montaje"
    nombre_base = _nombre_seguro(nombre_base)
    extension = FORMATOS_AUDIO[formato][0] if es_audio else PERFILES[perfil]["ext"]
    al_lado = tuple(ext for clave, ext in (("srt", ".srt"), ("vtt", ".vtt")) if subtitulos and subtitulos.get(clave))
    destino = siguiente_destino(carpeta, nombre_base, extension, al_lado)
    parcial = destino[:-len(extension)] + ".parcial" + extension
    _proxy._borrar(parcial)

    avance = [0.0]

    def avisar(fraccion):
        if al_progresar and fraccion >= avance[0]:
            avance[0] = fraccion
            al_progresar(fraccion)

    trabajo = tempfile.mkdtemp(prefix=prefijo_temporal("export"))
    try:
        medicion = None
        if normalizar:
            medicion = _medir_volumen(p, float(lufs), cancelar, trabajo)
        return _exportar(p, carpeta, nombre_base, formato, encuadre, foco, es_audio, extension, destino, parcial, medicion,
                         fps, codificador, avisar, cancelar, trabajo, subtitulos, perfil, calidad, gif, previa)
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)


def _exportar(p, carpeta, nombre_base, formato, encuadre, foco, es_audio, extension, destino, parcial, medicion,
              fps, codificador, avisar, cancelar, trabajo, subtitulos=None, perfil="mp4_h264", calidad="alta", gif=None, previa=None):
    subtitulos = subtitulos or {}
    al_lado = tuple(ext for clave, ext in (("srt", ".srt"), ("vtt", ".vtt")) if subtitulos.get(clave))
    pf = PERFILES[perfil]
    frases = p.subtitulos["frases"] if hasattr(p, "subtitulos") else []
    if (subtitulos.get("quemar") or subtitulos.get("srt") or subtitulos.get("vtt")) and not frases:
        raise ExportError("Pediste subtítulos pero no hay ninguna frase: transcribí o escribí alguna primero.")
    plan = _Plan(p, formato, encuadre, (float(foco[0]), float(foco[1])), fps, not es_audio, not gif,
                 normalizar=medicion, trabajo=trabajo, gif=gif, previa=previa,
                 subtitulos=({"frases": frases, "estilo": p.subtitulos["estilo"], "palabras": p.subtitulos.get("palabras", [])} if (subtitulos.get("quemar") and not es_audio) else None))
    if es_audio and not plan.tiene_audio:
        raise ExportError("No hay audio para exportar (todas las pistas están silenciadas o no hay ninguna).")
    total_us = plan.duracion * 1_000_000
    grafo = _escribir_grafo(plan.grafo())

    grafos_gpu = []

    def lanzar(cod):
        antes, subir = _gpu.entrada_codificador(cod) if (cod and not es_audio) else ([], "")
        if subir:
            # VA-API, Vulkan y D3D12: la imagen terminada se sube a la placa ([vout] -> [vgpu]) y la placa se abre antes de las entradas
            g = _escribir_grafo(plan.grafo() + ";\n[vout]%s[vgpu]" % subir)
            grafos_gpu.append(g)
            cmd = _comando_base(plan, g)
            cmd[1:1] = antes
        else:
            cmd = _comando_base(plan, grafo)
        if not es_audio:
            cmd += ["-map", "[vgpu]" if subir else "[vout]"]
            if cod:
                cmd += _gpu.args_codificador(cod, "final")
                if perfil == "mp4_h265":
                    cmd += ["-tag:v", "hvc1"]
            else:
                cmd += pf["video"](calidad)
            cmd += ["-fps_mode", "passthrough"] + (["-movflags", "+faststart"] if pf["mov"] else [])
        else:
            cmd += ["-vn"]
        if plan.tiene_audio:
            cmd += ["-map", "[aout]"]
            cmd += (pf["audio"] if not es_audio else FORMATOS_AUDIO[formato][1])
            cmd += ["-ar", "48000", "-ac", "2"]
        else:
            cmd += ["-an"]
        cmd += ["-progress", "pipe:1", "-nostats", parcial]
        _correr(cmd, total_us, avisar_cod, cancelar, parcial, cwd=trabajo)

    # con IA para la imagen, preparar es lo que mas tarda: se lleva el 80 % de la barra
    hay_ia = any(q.get("tipo") in ("imagen", "caras", "separar") for q in plan.preparaciones)
    avisar_cod = (lambda f: avisar(0.8 + 0.2 * f)) if hay_ia else avisar
    usado, respaldo, motivo = "cpu", False, ""
    ia_cpu = False
    try:
        # los analisis previos (estabilizar bien, IA); una sola vez aunque haya respaldo de GPU
        ia_cpu = _correr_preparaciones(plan, cancelar, (lambda f: avisar(0.8 * f)) if hay_ia else None)
        if codificador and not es_audio:
            try:
                lanzar(codificador)
                usado = "gpu"
            except ExportError:
                # El detalle de ffmpeg no le sirve a la persona: se le dice lo que paso.
                respaldo, motivo = True, "El codificador por hardware (%s) no funcionó en esta PC." % codificador
                _proxy._borrar(parcial)
        if usado == "cpu":
            lanzar(None)
        duracion, tipos = _duracion_de(parcial)
        if duracion <= 0 or not tipos:
            raise ExportError("El archivo exportado salió vacío.")
        # Una duracion distinta de la esperada ya no borra el archivo (despues de una exportacion de horas el costo era alto): se
        # guarda y se avisa, para que la persona lo revise. Solo si falta casi todo se considera fallida.
        aviso_duracion = ""
        if abs(duracion - plan.duracion) > (0.25 if not gif else max(0.25, 0.04 * plan.duracion)):
            if duracion < 0.5 * plan.duracion:
                raise ExportError("El archivo exportado dura %.2f s y tenía que durar %.2f s." % (duracion, plan.duracion))
            aviso_duracion = ("El archivo dura %.2f s y tenía que durar %.2f s: revisalo antes de publicarlo (puede faltar o sobrar "
                              "un pedacito al final)." % (duracion, plan.duracion)).replace(".", ",", 2)
        # nunca se pisa nada: si mientras tanto aparecio el video o uno de los subtitulos con ese nombre, se usa el siguiente
        final = destino
        if any(os.path.exists(final[:-len(extension)] + e) for e in (extension,) + al_lado):
            final = siguiente_destino(carpeta, nombre_base, extension, al_lado)
        os.replace(parcial, final)
        escritos = []
        for clave, ext, hacer in (("srt", ".srt", _sub.a_srt), ("vtt", ".vtt", _sub.a_vtt)):
            if subtitulos.get(clave):
                ruta_sub = os.path.splitext(final)[0] + ext
                with io.open(ruta_sub, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(hacer(frases, plan.duracion))
                escritos.append(ruta_sub)
    finally:
        _proxy._borrar(grafo)
        for g in grafos_gpu:
            _proxy._borrar(g)
        if os.path.exists(parcial):
            _proxy._borrar(parcial)
    avisar(1.0)
    return {"archivo": final, "duracion": duracion, "formato": formato, "tamano": (plan.ancho, plan.alto) if not es_audio else None,
            "fps": plan.fps if not es_audio else None, "usado": usado, "respaldo": respaldo, "motivo_respaldo": motivo,
            "normalizacion": medicion, "subtitulos": escritos, "ia_cpu": bool(ia_cpu),
            "sin_caras": plan.sin_caras, "aviso_duracion": aviso_duracion}
