# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Medidores de imagen: forma de onda, vectorscopio e histograma de UN cuadro de la línea de tiempo, CON los efectos aplicados
(lo mismo que saldría al exportar). Sirven para corregir el color mirando números y no solo a ojo.

Cómo: una copia del proyecto recortada a ese cuadro pasa por el mismo armado que la exportación (motor/exportar.py, solo la
imagen) y al final se le agrega el filtro del medidor de ffmpeg. Sale un PNG por la tubería, sin archivos intermedios.
Lo que necesita un análisis previo de todo el clip (estabilizar bien) o la IA (agrandar, cámara lenta) se mide sin eso: no
cambia el color.
"""

import shutil
import subprocess
import tempfile
from motor import prefijo_temporal as _prefijo_temporal

from motor import exportar as _ex
from motor import proxy as _proxy

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# El filtro de cada medidor (después del cuadro ya armado). Se achica antes la imagen: el medidor no necesita 4K y así es rápido.
FILTROS = {
    "onda": "scale=640:-2:flags=area,format=yuv444p,waveform=mode=column:intensity=0.06:graticule=green:flags=numbers+dots:scale=ire:"
            "components=1:display=overlay,scale=640:300",
    "vectorscopio": "scale=640:-2:flags=area,format=yuv444p,vectorscope=mode=color3:graticule=color:flags=name:intensity=0.03:"
                    "bgopacity=0.85,scale=300:300",
    "histograma": "scale=640:-2:flags=area,format=gbrp,histogram=display_mode=overlay:level_height=220:levels_mode=linear:"
                  "components=7:fgopacity=0.75:bgopacity=0.9,scale=640:220",
    "cuadro": "format=rgb24",           # el cuadro tal cual (para buscar caras en él: motor/caras.py)
}
NOMBRES = {"onda": "Forma de onda", "vectorscopio": "Vectorscopio", "histograma": "Histograma"}
PNG = b"\x89PNG\r\n\x1a\n"


class ErrorMedidor(Exception):
    pass


def _sin_preparaciones(p):
    """Saca los efectos que piden un análisis previo de todo el clip (no cambian el color, y analizarlo para un cuadro no tiene sentido)."""
    from motor import efectos as _fx
    for pista in p.pistas:
        for c in pista["clips"]:
            if c.get("efectos"):
                c["efectos"] = [e for e in c["efectos"] if not _fx.es_preparado(e.get("tipo")) and not _fx.es_preparado_video(e.get("tipo"))
                                and not _fx.es_caras(e.get("tipo")) and e.get("tipo") != "estabilizar"]
            if c.get("interpolar") == "ia":
                c["interpolar"] = False


def _dejar_solo(copia, cid):
    """Deja en la copia nada más que la pista de video del clip `cid`, puesta como principal: lo que se mide es ESE video, entero y
    solo (sin lo que tenga encima ni debajo, y sin su recuadro si es un clip de arriba). Para ver cómo le queda un efecto a un clip."""
    try:
        suya, _ = copia.clip(cid)
    except Exception:
        raise ErrorMedidor("Ese clip ya no existe.")
    if suya["tipo"] != "video":
        raise ErrorMedidor("Ese clip no tiene imagen.")
    clips = suya["clips"]
    for pista in copia.pistas:
        if pista["tipo"] == "video":
            pista["clips"] = []
    for c in clips:
        c.pop("capa", None)
    principal = next((x for x in copia.pistas if x["id"] == "V1"), None)
    if principal is None:
        principal = {"id": "V1", "tipo": "video", "nombre": "Video", "silenciada": False, "clips": []}
        copia.pistas.insert(0, principal)
    principal["clips"] = clips


def medir(p, t, que="onda", cancelar=None, espera=60, solo=None):
    """PNG (bytes) del medidor `que` en el tiempo `t` de la línea de tiempo del proyecto `p` (no se modifica: se trabaja sobre una copia).
    Se mide lo que se VE en ese momento: con un video encima de otro, la imagen ya compuesta. `solo`: el id de un clip de video,
    para medir nada más que ese video (la pista de ese clip, sin las otras)."""
    if que not in FILTROS:
        raise ErrorMedidor("Los medidores son: forma de onda, vectorscopio e histograma.")      # (y «cuadro», el cuadro solo)
    if isinstance(t, bool) or not isinstance(t, (int, float)):
        raise ErrorMedidor("Falta el momento a medir.")
    dur = p.duracion()
    # se mide lo que se VE: con video en las pistas de arriba, la imagen ya compuesta (la arma el exportador de siempre)
    if not any(x["tipo"] == "video" and x["clips"] for x in p.pistas) or dur <= 0:
        raise ErrorMedidor("No hay imagen para medir.")
    copia = p.instantanea()                                  # sin el historial de deshacer: recortarla no toca el original
    if solo is not None:
        _dejar_solo(copia, solo)
    _sin_preparaciones(copia)
    largo = 0.2                                              # unos pocos cuadros: se toma el primero
    a = min(max(0.0, float(t)), max(0.0, dur - largo))
    try:
        copia.recortar_a(a, min(dur, a + largo))
    except Exception as e:
        raise ErrorMedidor("No pude tomar ese cuadro: %s" % e)
    if not any(x["tipo"] == "video" and x["clips"] for x in copia.pistas):       # un tramo en negro
        raise ErrorMedidor("No hay imagen para medir.")
    trabajo = tempfile.mkdtemp(prefix=_prefijo_temporal("medidor"))
    try:
        try:
            plan = _ex._Plan(copia, "original", "recortar", (0.5, 0.5), None, True, False, trabajo=trabajo)
        except _ex.ExportError as e:
            raise ErrorMedidor(str(e))
        if plan.preparaciones:
            raise ErrorMedidor("Este cuadro necesita un análisis previo: no se puede medir así.")
        grafo = plan.grafo() + ";\n[vout]%s[med]" % FILTROS[que]
        ruta = _ex._escribir_grafo(grafo)
        try:
            cmd = _ex._comando_base(plan, ruta) + ["-map", "[med]", "-frames:v", "1", "-an", "-f", "image2pipe", "-c:v", "png", "-"]
            r = subprocess.run(cmd, capture_output=True, cwd=trabajo, timeout=espera, creationflags=_SIN_VENTANA)
        finally:
            _proxy._borrar(ruta)
    except subprocess.TimeoutExpired:
        raise ErrorMedidor("El medidor tardó demasiado.")
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
    if r.returncode != 0 or not r.stdout.startswith(PNG):
        detalle = r.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] if r.stderr else []
        raise ErrorMedidor("No pude medir ese cuadro." + (" (%s)" % detalle[0][:200] if detalle else ""))
    return r.stdout
