# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Exportar SIN RECODIFICAR (la idea de LosslessCut): los tramos del video se copian tal cual vienen en el archivo, sin
volver a comprimirlos. Es casi instantáneo y no pierde nada de calidad, pero solo sirve para CORTAR:
- sin efectos, velocidad, fundidos, transiciones, volumen, música ni nada que cambie la imagen o el sonido;
- todos los archivos tienen que estar grabados igual (mismo códec, tamaño y sonido), porque se pegan uno detrás de otro;
- cada tramo empieza en un CUADRO CLAVE (el único lugar donde se puede empezar a copiar): si el corte cae entre dos,
  el tramo arranca en el cuadro clave anterior, o sea un poco antes de lo marcado. `analizar` dice cuánto.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from motor import popen as _popen          # atado a Moviola: si se cierra, se cierra
from motor import vigilar_cancelacion as _vigilar
import tempfile
from motor import prefijo_temporal as _prefijo_temporal

import av

from motor import exportar as _ex
from motor import proxy as _proxy
from motor.proyecto import TOL
from motor import SOLO_ARCHIVOS            # FFmpeg solo abre archivos (nada de direcciones de internet)

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CONTENEDORES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
_memo_claves = {}


class ErrorCopia(_ex.ExportError):
    """No se puede exportar sin recodificar; el mensaje dice por qué."""


def cuadros_clave(ruta):
    """Segundos de ffmpeg (tiempo del contenedor) de cada cuadro clave del video. Solo lee los paquetes, sin decodificar."""
    estado = os.stat(ruta)
    clave = (os.path.abspath(ruta), estado.st_mtime_ns, estado.st_size)
    if clave not in _memo_claves:
        tiempos = []
        with av.open(ruta, options={"protocol_whitelist": "file"}) as c:
            s = c.streams.video[0]
            for paquete in c.demux(s):
                if paquete.is_keyframe and paquete.pts is not None:
                    tiempos.append(float(paquete.pts * s.time_base))
        if len(_memo_claves) > 32:
            _memo_claves.clear()
        _memo_claves[clave] = sorted(tiempos)
    return _memo_claves[clave]


def _anterior(claves, t):
    """El último cuadro clave en t o antes (con una tolerancia de medio milisegundo)."""
    mejor = None
    for k in claves:
        if k <= t + 5e-4:
            mejor = k
        else:
            break
    return mejor


def _firma(info, pista_audio, con_audio):
    v = info["video"] or {}
    firma = (v.get("codec_name"), v.get("width"), v.get("height"), v.get("pix_fmt"), v.get("r_frame_rate"))
    if con_audio:
        a = info["audios"][pista_audio] if pista_audio < len(info["audios"]) else {}
        firma += (a.get("codec_name"), a.get("sample_rate"), a.get("channels"))
    return firma


def _plan(p):
    """Los tramos a copiar o ErrorCopia con el motivo. Cada tramo: {ruta, pista_audio, desde (cuadro clave), hasta, adelanto} en
    segundos de ffmpeg."""
    v1 = next((t for t in p.pistas if t["id"] == "V1"), None)
    if v1 is None or not v1["clips"]:
        raise ErrorCopia("Sin recodificar sirve para video: este proyecto no tiene imagen.")
    for t in p.pistas:
        if t["tipo"] == "audio" and t["id"] != "A1" and t["clips"] and not t["silenciada"]:
            raise ErrorCopia("Hay sonido en otra pista (%s): para mezclarlo hay que recodificar." % t["id"])
        if t["tipo"] == "video" and t["id"] != "V1" and t["clips"]:
            raise ErrorCopia("Hay más de una pista de video: para combinarlas hay que recodificar.")
    a1 = next((t for t in p.pistas if t["id"] == "A1"), None)
    con_audio = bool(a1 and a1["clips"] and not a1["silenciada"])
    audio_de = {}
    if con_audio:
        for c in a1["clips"]:
            audio_de.setdefault(c["grupo"], []).append(c)

    def sin_cambios(c, que):
        if abs(c.get("velocidad", 1.0) - 1.0) > 1e-9 or c.get("reversa"):
            raise ErrorCopia("Un clip tiene otra velocidad o va al revés: eso hay que recodificarlo.")
        if any(e.get("activo", True) for e in c.get("efectos", [])):
            raise ErrorCopia("Un clip tiene efectos de %s: para aplicarlos hay que recodificar." % que)
        if c.get("fade_in", 0) > TOL or c.get("fade_out", 0) > TOL:
            raise ErrorCopia("Un clip tiene fundidos: para hacerlos hay que recodificar.")

    tramos, firma, fin_anterior = [], None, 0.0
    for c in v1["clips"]:
        if abs(c["inicio"] - fin_anterior) > 1e-3:
            raise ErrorCopia("Hay huecos entre los videos: para rellenarlos con negro hay que recodificar.")
        fin_anterior = p.fin(c)
        sin_cambios(c, "video")
        if c.get("transicion"):
            raise ErrorCopia("Hay transiciones entre clips: para hacerlas hay que recodificar.")
        f = p.fuentes[c["fuente"]]
        pista_audio = 0
        if con_audio:
            pares = audio_de.pop(c["grupo"], [])
            if len(pares) != 1 or pares[0]["fuente"] != c["fuente"] or abs(pares[0]["desde"] - c["desde"]) > 1e-3 \
                    or abs(pares[0]["hasta"] - c["hasta"]) > 1e-3 or abs(pares[0]["inicio"] - c["inicio"]) > 1e-3:
                raise ErrorCopia("El sonido no sigue al video tal cual (está separado, corrido o recortado distinto): hay que recodificar.")
            sin_cambios(pares[0], "audio")
            if abs(pares[0]["volumen"] - 1.0) > 1e-4 or pares[0].get("claves"):
                raise ErrorCopia("Le cambiaste el volumen al sonido: para eso hay que recodificar.")
            pista_audio = pares[0].get("pista_audio") or 0
        if not os.path.isfile(f["ruta"]):
            raise ErrorCopia("No encuentro el archivo original: %s" % f["ruta"])
        info = _proxy.sondear(f["ruta"])
        if info["video"] is None:
            raise ErrorCopia("Sin recodificar sirve para video.")
        este = _firma(info, pista_audio, con_audio)
        if firma is None:
            firma = este
        elif este != firma:
            raise ErrorCopia("Los videos no están grabados igual (códec, tamaño o sonido distintos): para pegarlos hay que recodificar.")
        off = _ex.desfase_de_fuente(f, info)
        desde, hasta = c["desde"] + off, c["hasta"] + off
        k = _anterior(cuadros_clave(f["ruta"]), desde)
        if k is None:
            raise ErrorCopia("No encontré un cuadro clave donde empezar a copiar.")
        tramos.append({"ruta": f["ruta"], "pista_audio": pista_audio, "desde": k, "hasta": hasta, "adelanto": max(0.0, desde - k)})
    if con_audio and audio_de:
        raise ErrorCopia("Hay sonido en A1 que no está debajo de ningún video: hay que recodificar.")
    exts = {os.path.splitext(t["ruta"])[1].lower() for t in tramos}
    ext = exts.pop() if len(exts) == 1 else ".mkv"
    if ext not in CONTENEDORES:
        ext = ".mkv"
    return tramos, con_audio, ext


def analizar(p):
    """Para el diálogo de exportar: {posible, motivo, ext, adelanto_max, cortes} sin exportar nada."""
    try:
        tramos, _, ext = _plan(p)
    except ErrorCopia as e:
        return {"posible": False, "motivo": str(e), "ext": ".mkv", "adelanto_max": 0.0, "cortes": 0}
    except (OSError, _proxy.ProxyError, av.error.FFmpegError) as e:
        return {"posible": False, "motivo": "No pude leer los videos: %s" % e, "ext": ".mkv", "adelanto_max": 0.0, "cortes": 0}
    return {"posible": True, "motivo": "", "ext": ext, "adelanto_max": round(max(t["adelanto"] for t in tramos), 3),
            "cortes": sum(1 for t in tramos if t["adelanto"] > 1e-3)}


def _correr(cmd, cancelar):
    proc = _popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", creationflags=_SIN_VENTANA)
    lineas = []
    apagar = _vigilar(proc, cancelar)          # la copia corre con «-v error»: puede no escribir nada hasta terminar
    try:
        for linea in proc.stdout:
            if cancelar is not None and cancelar.is_set():
                proc.kill()
                raise _proxy.Cancelado()
            if linea.strip():
                lineas.append(linea.strip())
        proc.wait()
        if cancelar is not None and cancelar.is_set():
            raise _proxy.Cancelado()
    except BaseException:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        raise
    finally:
        apagar()
    if proc.returncode != 0:
        raise ErrorCopia("No pude copiar el video. " + (lineas[-1][:200] if lineas else ""))


def exportar(p, carpeta, nombre_base=None, al_progresar=None, cancelar=None):
    """Copia los tramos y los pega. Devuelve {archivo, duracion, formato, tamano, fps, usado, adelanto_max, ...} como exportar."""
    tramos, con_audio, ext = _plan(p)
    os.makedirs(carpeta, exist_ok=True)
    if nombre_base is None:
        nombre_base = os.path.splitext(os.path.basename(tramos[0]["ruta"]))[0]
    nombre_base = _ex._nombre_seguro(nombre_base)
    destino = _ex.siguiente_destino(carpeta, nombre_base, ext)
    parcial = destino[:-len(ext)] + ".parcial" + ext
    trabajo = tempfile.mkdtemp(prefix=_prefijo_temporal("copia"))
    try:
        partes = []
        for i, t in enumerate(tramos):
            parte = os.path.join(trabajo, "tramo%03d%s" % (i, ext))
            cmd = [_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-ss", "%.6f" % t["desde"], *SOLO_ARCHIVOS, "-i", t["ruta"],
                   "-t", "%.6f" % (t["hasta"] - t["desde"]), "-map", "0:v:0"]
            if con_audio:
                cmd += ["-map", "0:a:%d" % t["pista_audio"]]
            cmd += ["-c", "copy", "-avoid_negative_ts", "make_zero", "-map_metadata", "0", parte]
            _correr(cmd, cancelar)
            partes.append(parte)
            if al_progresar:
                al_progresar(0.9 * (i + 1) / len(tramos))
        lista = os.path.join(trabajo, "lista.txt")
        with open(lista, "w", encoding="utf-8", newline="\n") as fh:
            for parte in partes:
                fh.write("file '%s'\n" % parte.replace("\\", "/").replace("'", "'\\''"))
        cmd = [_proxy._ffmpeg(), "-v", "error", "-y", "-nostdin", "-f", "concat", "-safe", "0", *SOLO_ARCHIVOS, "-i", lista,
               "-map", "0", "-c", "copy"]
        if ext in (".mp4", ".mov", ".m4v"):
            cmd += ["-movflags", "+faststart"]
        cmd.append(parcial)
        _correr(cmd, cancelar)
        duracion, tipos = _ex._duracion_de(parcial)
        esperada = sum(t["hasta"] - t["desde"] for t in tramos)
        if duracion <= 0 or not tipos:
            raise ErrorCopia("El archivo exportado salió vacío.")
        if abs(duracion - esperada) > 0.5:
            raise ErrorCopia("El archivo copiado dura %.2f s y tenía que durar %.2f s." % (duracion, esperada))
        final = destino if not os.path.exists(destino) else _ex.siguiente_destino(carpeta, nombre_base, ext)
        os.replace(parcial, final)
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
        if os.path.exists(parcial):
            _proxy._borrar(parcial)
    if al_progresar:
        al_progresar(1.0)
    info = _proxy.sondear(tramos[0]["ruta"])["video"]
    return {"archivo": final, "duracion": duracion, "formato": "original", "tamano": (info.get("width"), info.get("height")),
            "fps": info.get("avg_frame_rate") or info.get("r_frame_rate"), "usado": "copia", "respaldo": False, "motivo_respaldo": "",
            "normalizacion": None, "subtitulos": [], "adelanto_max": round(max(t["adelanto"] for t in tramos), 3)}
