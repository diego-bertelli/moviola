# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Con qué se leen los archivos de video y audio: PyAV si está, y si no, ffprobe y ffmpeg.

En Windows y Linux está PyAV y todo sigue como siempre (motor/video.py). En Android no hay PyAV: ahí se usa
motor/video_cli.py y, para los datos sueltos que el resto del motor le pedía a PyAV, las versiones con ffprobe de acá.
Es el ÚNICO módulo, junto con motor/video.py, que nombra a PyAV: los demás piden lo que necesitan acá.

Cada función tiene las dos versiones y pruebas/prueba_cuadros.py las compara sobre los mismos archivos: tienen que dar
lo mismo. Para probar el camino sin PyAV en una PC: MOVIOLA_SIN_PYAV=1 (solo en la copia de desarrollo).
"""

from __future__ import annotations

import json
import os
import subprocess
import time

from motor import OPCIONES_SOLO_ARCHIVOS, SOLO_ARCHIVOS, gancho_de_prueba, herramienta

try:
    if gancho_de_prueba("MOVIOLA_SIN_PYAV"):
        raise ImportError("camino sin PyAV pedido para probar")
    import av as _av
except ImportError:
    _av = None

HAY_PYAV = _av is not None
VERSION_PYAV = getattr(_av, "__version__", "sin PyAV")

if HAY_PYAV:
    from motor.video import SinVideo, Video                   # noqa: F401  (se piden acá)
    ERRORES_DE_LECTURA = (OSError, _av.error.FFmpegError)
else:
    from motor.video_cli import SinVideo, Video               # noqa: F401
    ERRORES_DE_LECTURA = (OSError, RuntimeError)

_ESPERA = 600


def aceleradores_de_decodificacion():
    """Los aceleradores de decodificación que PyAV ve en esta PC (nombres, como «cuda» o «d3d11va»). Solo con PyAV."""
    from av.codec.hwaccel import hwdevices_available
    return set(hwdevices_available())


def decodificar_y_contar(ruta, tipo=None):
    """Decodifica todo el video con el acelerador `tipo` (None = procesador) y devuelve (cuadros, segundos). Es lo que mide la
    sonda de la aceleración (motor/gpu.py); sin acelerador por software, nunca cae al procesador a escondidas."""
    from av.codec.hwaccel import HWAccel
    t0 = time.perf_counter()
    if tipo is None:
        cont = _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS))
    else:
        cont = _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS), hwaccel=HWAccel(device_type=tipo, allow_software_fallback=False))
    flujo = cont.streams.video[0]
    flujo.thread_type = "AUTO"
    n = sum(1 for _ in cont.decode(flujo))
    cont.close()
    return n, time.perf_counter() - t0


class SinAudio(ValueError):
    """El archivo no tiene ninguna pista de audio que se pueda leer."""


def _ffprobe(*args):
    extra = {"creationflags": 0x08000000} if os.name == "nt" else {}          # sin ventana de consola
    p = subprocess.run([herramienta("ffprobe"), "-v", "error", *SOLO_ARCHIVOS, *args], stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=_ESPERA, **extra)
    if p.returncode != 0:
        from motor.video_cli import error_de_lectura
        raise error_de_lectura(p.stderr.decode("utf-8", "replace"))
    return p.stdout.decode("utf-8", "replace")


def _fraccion(texto) -> float:
    try:
        if "/" in str(texto):
            a, b = str(texto).split("/", 1)
            return float(a) / float(b) if float(b) else 0.0
        return float(texto)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------- un archivo de audio

def datos_audio(ruta):
    """{"duracion", "pistas", "codec", "canales", "frecuencia"} de un archivo con audio (su primera pista de audio).
    Levanta SinAudio si no tiene ninguna. "codec" es el nombre con que lo llama cada motor (PyAV dice «mp3float» donde
    ffprobe dice «mp3»): quien lo compare tiene que aceptar los dos."""
    if HAY_PYAV:
        with _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS)) as contenedor:
            pistas = list(contenedor.streams.audio)
            if not pistas:
                raise SinAudio("el archivo no tiene audio")
            pista = pistas[0]
            contexto = pista.codec_context
            duracion = 0.0
            if contenedor.duration:
                duracion = float(contenedor.duration) / _av.time_base
            elif pista.duration is not None and pista.time_base:
                duracion = float(pista.duration * pista.time_base)
            try:
                canales = len(contexto.layout.channels)
            except Exception:
                canales = getattr(contexto, "channels", 0) or 0
            return {"duracion": duracion, "pistas": len(pistas), "codec": (contexto.name or "").lower(),
                    "canales": canales, "frecuencia": int(contexto.sample_rate or 0)}
    datos = json.loads(_ffprobe("-show_streams", "-show_format", "-of", "json", ruta) or "{}")
    pistas = [f for f in datos.get("streams") or [] if f.get("codec_type") == "audio"]
    if not pistas:
        raise SinAudio("el archivo no tiene audio")
    pista = pistas[0]
    duracion = _fraccion((datos.get("format") or {}).get("duration")) or _fraccion(pista.get("duration"))
    return {"duracion": duracion, "pistas": len(pistas), "codec": (pista.get("codec_name") or "").lower(),
            "canales": int(pista.get("channels") or 0), "frecuencia": int(_fraccion(pista.get("sample_rate")))}


def tiene_imagen(ruta):
    """True si el archivo tiene una pista de video de verdad (la tapa de un disco no cuenta). Solo lee la descripción del
    archivo, sin armar el índice de cuadros: sirve para clasificar muchos archivos de una vez («Crear un proyecto»)."""
    if HAY_PYAV:
        from motor.video import pista_de_video
        with _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS)) as contenedor:
            return pista_de_video(contenedor) is not None
    from motor.video_cli import _es_portada
    datos = json.loads(_ffprobe("-show_streams", "-of", "json", ruta) or "{}")
    return any(f.get("codec_type") == "video" and not _es_portada(f) for f in datos.get("streams") or [])


# ---------------------------------------------------------------- los paquetes de la pista de video

def _paquetes(ruta, indice, campos):
    """(base de tiempo, [renglones de ffprobe]) de la pista de video pedida (None = la primera). Solo lee los paquetes."""
    cual = str(indice) if indice is not None else "v:0"
    salida = _ffprobe("-fflags", "+genpts", "-select_streams", cual, "-show_entries",
                      "packet=%s:stream=time_base" % campos, "-of", "csv=p=1", ruta)
    base, filas = 0.0, []
    for renglon in salida.splitlines():
        partes = renglon.strip().split(",")
        if partes[0] == "stream" and len(partes) > 1:
            base = _fraccion(partes[1])
        elif partes[0] == "packet":
            filas.append(partes[1:])
    if not base:
        raise OSError("el archivo no tiene pista de video")
    return base, filas


def tabla_de_tiempos(ruta, indice=None):
    """Segundo de cada cuadro de la pista de video (contando desde el primero), sin decodificar."""
    if HAY_PYAV:
        with _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS, fflags="+genpts")) as contenedor:
            flujo = next(f for f in contenedor.streams
                         if (f.index == indice if indice is not None else f.type == "video"))
            pts = sorted(p.pts for p in contenedor.demux(flujo) if p.size and p.pts is not None)
            base = float(flujo.time_base)
    else:
        base, filas = _paquetes(ruta, indice, "pts,size")
        pts = []
        for f in filas:
            try:
                if int(f[1]) > 0:
                    pts.append(int(f[0]))
            except (ValueError, IndexError):
                continue
        pts.sort()
    if not pts:
        return []
    return [(x - pts[0]) * base for x in pts]


def cuadros_clave(ruta):
    """Segundos (tiempo del contenedor) de cada cuadro clave de la primera pista de video, ordenados. Sin decodificar."""
    if HAY_PYAV:
        tiempos = []
        with _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS)) as c:
            s = c.streams.video[0]
            for paquete in c.demux(s):
                if paquete.is_keyframe and paquete.pts is not None:
                    tiempos.append(float(paquete.pts * s.time_base))
        return sorted(tiempos)
    base, filas = _paquetes(ruta, None, "pts,flags")
    tiempos = []
    for f in filas:
        try:
            if "K" in f[1]:
                tiempos.append(int(f[0]) * base)
        except (ValueError, IndexError):
            continue
    return sorted(tiempos)


# ---------------------------------------------------------------- cuadros sin comprimir (para seguir objetos)

class NoAbre(OSError):
    """No se pudo abrir el archivo para leer sus cuadros."""


def _mas_cercanos(tiempos, metas):
    """Para cada meta (segundos), el número del cuadro REAL más cercano por su marca de tiempo. `tiempos` ordenados.
    Una meta después del último cuadro se queda con el último si está a menos de medio segundo; las siguientes, sin nada."""
    from bisect import bisect_left
    elegidos = []
    for meta in metas:
        j = bisect_left(tiempos, meta - 1e-6)
        if j >= len(tiempos):
            if tiempos and meta - tiempos[-1] < 0.5:
                elegidos.append(len(tiempos) - 1)
            break
        if j > 0 and meta - tiempos[j - 1] < tiempos[j] - meta:
            j -= 1
        elegidos.append(j)
    return elegidos


def cuadros_rgb(ruta, indice, ancho, alto, metas, cero=0.0, cancelar=None):
    """Va entregando (i, cuadro) para cada meta: el cuadro real más cercano a metas[i] (segundos de la fuente, cuyo cero es
    el segundo `cero` del contenedor), como matriz de numpy alto x ancho x 3 (rgb), SIN girar (como está guardado). De a
    uno, sin juntarlos en memoria. Si `cancelar` se enciende, deja de entregar. Levanta NoAbre si el archivo no abre."""
    import numpy as np
    if not metas:
        return
    if HAY_PYAV:
        try:
            cont = _av.open(ruta, options=dict(OPCIONES_SOLO_ARCHIVOS))      # una lista de reproducción no puede pedir direcciones de internet
        except Exception as e:
            raise NoAbre(str(e))
        try:
            st = next((x for x in cont.streams.video if x.index == indice), None) or cont.streams.video[0]
            st.thread_type = "AUTO"
            try:
                cont.seek(int(max(0.0, metas[0] + cero - 1.0) / st.time_base), stream=st, backward=True)
            except Exception:
                cont.seek(0)
            previo = None                                     # (segundo, cuadro)
            i = 0
            for cuadro in cont.decode(st):
                if cancelar is not None and cancelar.is_set():
                    return
                if cuadro.time is None:
                    continue
                s = float(cuadro.time) - cero
                actual = (s, cuadro)
                while i < len(metas) and s >= metas[i] - 1e-6:
                    elegido = previo if previo is not None and metas[i] - previo[0] < s - metas[i] else actual
                    yield i, elegido[1].to_ndarray(width=ancho, height=alto, format="rgb24")
                    i += 1
                if i >= len(metas):
                    break
                previo = actual
            if i < len(metas) and previo is not None and metas[i] - previo[0] < 0.5:
                yield i, previo[1].to_ndarray(width=ancho, height=alto, format="rgb24")      # el último cuadro del archivo
        finally:
            cont.close()
        return

    # Sin PyAV: ffmpeg decodifica desde el primer cuadro que hace falta y los manda sin comprimir por la salida; qué cuadro
    # es cada uno se sabe por la tabla de tiempos (salen en orden, uno por cada marca).
    import tempfile
    from motor import popen
    try:
        try:
            base, filas = _paquetes(ruta, indice, "pts,size")
            flujo = indice
        except OSError:
            base, filas = _paquetes(ruta, None, "pts,size")
            flujo = None
        formato = (json.loads(_ffprobe("-show_entries", "format=start_time,format_name", "-of", "json", ruta) or "{}")).get("format") or {}
    except Exception as e:
        raise NoAbre(str(e))
    pts = []
    for f in filas:
        try:
            if int(f[1]) > 0:
                pts.append(int(f[0]))
        except (ValueError, IndexError):
            continue
    pts.sort()
    absolutos = [p * base for p in pts]
    elegidos = _mas_cercanos([t - cero for t in absolutos], metas)
    if not elegidos:
        return
    primero, ultimo = elegidos[0], elegidos[-1]
    t = absolutos[primero]
    t -= 0.5 * (t - absolutos[primero - 1]) if primero > 0 and t > absolutos[primero - 1] else 0.02
    exacto = any(x in (formato.get("format_name") or "") for x in ("mp4", "mov", "matroska", "webm"))
    desde = t - _fraccion(formato.get("start_time")) - (0.0 if exacto else 2.0)
    orden = [herramienta("ffmpeg"), "-nostdin", "-hide_banner", "-v", "error", *SOLO_ARCHIVOS, "-noautorotate"]
    if desde > 0:
        orden += ["-ss", "%.6f" % desde]
    orden += ["-copyts", "-i", ruta, "-map", ("0:%d" % flujo) if flujo is not None else "0:v:0", "-an", "-sn", "-dn",
              "-vf", "select='gte(t,%.6f)',scale=%d:%d:flags=bilinear" % (t, ancho, alto), "-fps_mode", "passthrough",
              "-frames:v", str(ultimo - primero + 1), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    extra = {"creationflags": 0x08000000} if os.name == "nt" else {}
    tam = ancho * alto * 3
    with tempfile.TemporaryFile() as errores:
        try:
            proc = popen(orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errores, **extra)
        except OSError as e:
            raise NoAbre(str(e))
        try:
            i, n = 0, primero
            while i < len(elegidos):
                if cancelar is not None and cancelar.is_set():
                    return
                bloque = bytearray(tam)
                vista, leido = memoryview(bloque), 0
                while leido < tam:
                    k = proc.stdout.readinto(vista[leido:])
                    if not k:
                        break
                    leido += k
                if leido < tam:
                    if i == 0:
                        errores.seek(0)
                        raise OSError((errores.read().decode("utf-8", "replace").strip().splitlines() or ["ffmpeg no entregó cuadros"])[-1])
                    return                                  # el archivo se terminó antes: se entrega lo que hubo
                if elegidos[i] == n:
                    cuadro = np.frombuffer(bloque, dtype=np.uint8).reshape(alto, ancho, 3)
                    while i < len(elegidos) and elegidos[i] == n:
                        yield i, cuadro
                        i += 1
                n += 1
        finally:
            try:
                proc.stdout.close()
            except OSError:
                pass
            if proc.poll() is None:
                proc.kill()
            try:
                proc.wait(timeout=10)
            except Exception:
                pass
