# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Lo que Moviola baja DESPUÉS de instalada, en el teléfono: por ahora, modelos de subtítulos más grandes que el que trae.

En la computadora nada de esto se usa: ahí los componentes los baja el instalador (instalar.ps1, moviola-componentes) y Moviola
no descarga nada mientras se usa. En el teléfono no hay instalador: el APK trae el modelo «base» y los otros no entran.

Las reglas son las del instalador:
- Solo se baja lo que está en CATALOGO: la dirección se arma acá, con la revisión fija del repositorio de los modelos, y nunca
  llega de la página. Siempre por https, también después de una redirección.
- Cada archivo tiene escrito su tamaño y su suma SHA-256 (los mismos de linux/moviola_componentes.py e instalar.ps1: lo
  comprueba prueba_componentes). Lo que llega se escribe en un «.parcial», y solo cuando el tamaño y la suma coinciden pasa a
  llamarse como el modelo. Lo que no coincide se borra.
- Si la conexión se corta, el «.parcial» queda y la próxima vez se sigue desde ahí (la suma se calcula sobre el archivo entero).

Los modelos bajados van a programas/whisper-bajados y no a whisper-modelos: esa la vuelve a armar la app cada vez que se
actualiza (Programa.java), y se los llevaría.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import urllib.error
import urllib.parse
import urllib.request

from motor import carpeta_programas

# La revisión fija del repositorio de los modelos (la del 29 de octubre de 2024), la misma del instalador.
URL_MODELOS = "https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/"
# clave -> (archivo, bytes, SHA-256). El orden es el de la lista que ve la persona: del más liviano al más pesado.
CATALOGO = {
    "small": ("ggml-small.bin", 487601967, "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b"),
    "turbo-q5": ("ggml-large-v3-turbo-q5_0.bin", 574041195, "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2"),
}
# Los modelos de las funciones de inteligencia artificial (ONNX: motor/onnx.py), para el teléfono. Las mismas direcciones,
# tamaños y sumas que linux/moviola_componentes.py (lo comprueba prueba_componentes) y la misma carpeta donde los busca cada
# módulo: programas/<carpeta>/<archivo>. Del más liviano al más pesado, que es el orden en que se muestran.
# clave -> (nombre para la persona, para qué sirve, carpeta, [(dirección, archivo, bytes, SHA-256), …])
_SAM2 = "https://huggingface.co/auiphc/sam2.1-tiny-video-onnx/resolve/9c0fe421b91085029b6fa896471b93c7336c8758/"
IA = {
    "caras": ("Caras", "Tapar o difuminar caras, y seguir a la persona al recortar", "YuNet",
              [("https://github.com/opencv/opencv_zoo/raw/f12e12798e8314f7c074a6656816c048dcc95b7a/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
                "face_detection_yunet_2023mar.onnx", 232589, "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4")]),
    "fondo": ("Quitar el fondo de un video", "Recortar a la persona del fondo (y en Fotos, la opción «persona»)", "RVM",
              [("https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx",
                "rvm_mobilenetv3_fp32.onnx", 14975696, "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828")]),
    "objetos": ("Seguir un objeto", "Seguir un objeto en un video, y elegir un objeto en Fotos", "SAM2/sam2.1-tiny-w8",
                [(_SAM2 + "int8/w8/vision_encoder.onnx", "vision_encoder.onnx", 53065217,
                  "946b521f869e1db916d915a7dbb7dfd031149ab8b46ccf8b1898f5ee63744007"),
                 (_SAM2 + "int8/w8/mask_decoder.onnx", "mask_decoder.onnx", 4775969,
                  "f52a359227f83e18046de798ca1b59d806d8c8c62e70c95966a1bf2e5e233bef"),
                 (_SAM2 + "int8/w8/memory_attention.onnx", "memory_attention.onnx", 14659629,
                  "1480d10d79d3cf87c7b26572ad1f93adf4f728494e63967eebdfad8467228420"),
                 (_SAM2 + "int8/w8/memory_encoder.onnx", "memory_encoder.onnx", 1506814,
                  "4a5356ffa889c0d90d57d008b3444f284ce266ec368a71eb7e9377b997c2360f"),
                 (_SAM2 + "int8/w8/pointer_tpos.onnx", "pointer_tpos.onnx", 18917,
                  "c1534704701e19df26ea1a75c838ed1f4ed3fe6d05990cadcd9ca56c9bc5a958"),
                 (_SAM2 + "constants.json", "constants.json", 9922,
                  "172edc70e892aab0aef6caedf97b8e4091fbf6c5d26dac5fd9ea69d093d927d3")]),
    "demucs": ("Separar voz y música", "Separar la voz de la música en un audio", "Demucs",
               [("https://huggingface.co/StemSplitio/htdemucs-onnx/resolve/d54ed9eb60e258ea82131c6ee14578628816456a/htdemucs_fp16weights.onnx",
                 "htdemucs_fp16weights.onnx", 165612636, "d05c269d0178d2a72ad484b10b11dd370193fc923201c3b27a99f848745db70a")]),
    "u2net": ("Quitar el fondo de una foto", "En Fotos, quitar el fondo de cualquier cosa (no solo de personas)", "U2Net",
              [("https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx",
                "u2net.onnx", 175997641, "8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491")]),
    "lama": ("Borrar en Fotos", "En Fotos, borrar un objeto y rellenar lo que había detrás", "LaMa",
             [("https://huggingface.co/Carve/LaMa-ONNX/resolve/c3c0c9e468934d62e79c329e35d82dd09ff8c444/lama_fp32.onnx",
               "lama_fp32.onnx", 208044816, "1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6")]),
}

BLOQUE = 1 << 18                 # de a 256 KB: así «Cancelar» se nota enseguida
MARGEN = 64 << 20                # lugar que tiene que quedar libre además de lo que se baja
ESPERA = 30                      # segundos sin que llegue nada antes de dar la conexión por cortada


class ErrorComponente(Exception):
    """Con un mensaje ya pensado para la persona."""


class Cancelado(Exception):
    pass


def carpeta():
    """Donde quedan los modelos bajados, o None si esta instalación no tiene carpeta de programas."""
    base = carpeta_programas()
    return os.path.join(base, "whisper-bajados") if base else None


def _archivos(clave):
    """[(dirección, ruta de destino, bytes, suma)] de un componente, sea un modelo de subtítulos o uno de IA."""
    base = carpeta_programas()
    if not base:
        raise ErrorComponente("Esta instalación no tiene dónde guardar modelos.")
    if clave in CATALOGO:
        archivo, total, suma = CATALOGO[clave]
        return [(URL_MODELOS + archivo, os.path.join(base, "whisper-bajados", archivo), total, suma)]
    if clave in IA:
        _nombre, _para, sub, archivos = IA[clave]
        return [(url, os.path.join(base, *sub.split("/"), archivo), total, suma) for url, archivo, total, suma in archivos]
    raise ErrorComponente("Ese modelo no está en la lista.")


def _instalado(ruta, total):
    try:
        return os.path.isfile(ruta) and os.path.getsize(ruta) == total
    except OSError:
        return False


def _a_medias(ruta, total):
    try:
        n = os.path.getsize(ruta + ".parcial")
    except OSError:
        return 0
    return n if 0 < n < total else 0


def estado_ia():
    """Los modelos de IA para mostrar: [{"clave", "nombre", "para", "megas", "instalado", "a_medias" (megas ya bajados)}]."""
    lista = []
    for clave, (nombre, para, _sub, _lista) in IA.items():
        partes = _archivos(clave) if carpeta_programas() else []
        total = sum(p[2] for p in IA[clave][3])
        instalado = bool(partes) and all(_instalado(p[1], p[2]) for p in partes)
        llegado = sum(p[2] if _instalado(p[1], p[2]) else _a_medias(p[1], p[2]) for p in partes)
        lista.append({"clave": clave, "nombre": nombre, "para": para, "megas": max(1, int(round(total / 1e6))),
                      "instalado": instalado, "a_medias": 0 if instalado else int(llegado / 1e6)})
    return lista


def estado():
    """La lista para mostrar: [{"clave", "archivo", "megas", "instalado", "a_medias" (megas ya bajados, o 0)}]."""
    lista = []
    for clave, (archivo, total, _suma) in CATALOGO.items():
        c = carpeta()
        ruta = os.path.join(c, archivo) if c else None
        parcial = 0
        try:
            parcial = os.path.getsize(ruta + ".parcial") if ruta else 0
        except OSError:
            pass
        lista.append({"clave": clave, "archivo": archivo, "megas": int(round(total / 1e6)),
                      "instalado": bool(ruta and os.path.isfile(ruta) and os.path.getsize(ruta) == total),
                      "a_medias": int(parcial / 1e6) if 0 < parcial < total else 0})
    return lista


class _SoloHttps(urllib.request.HTTPRedirectHandler):
    """Sigue las redirecciones (el repositorio manda a su almacén de archivos), pero solo a otra dirección https."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https":
            raise urllib.error.URLError("redirección a una dirección que no es https")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _abrir(url, desde):
    """La respuesta de pedir `url` desde el byte `desde`. Las pruebas la cambian por una que no sale a internet."""
    if urllib.parse.urlsplit(url).scheme != "https":
        raise urllib.error.URLError("la dirección no es https")
    pedido = urllib.request.Request(url, headers={"User-Agent": "Moviola"})
    if desde > 0:
        pedido.add_header("Range", "bytes=%d-" % desde)
    return urllib.request.build_opener(_SoloHttps()).open(pedido, timeout=ESPERA)


abrir = _abrir


def _empieza_en(respuesta, desde):
    """¿La respuesta trae el archivo desde el byte `desde`? (206 con «Content-Range: bytes desde-…»)."""
    if getattr(respuesta, "status", 200) != 206:
        return False
    rango = (respuesta.headers.get("Content-Range") or "").strip().lower()
    return rango.startswith("bytes %d-" % desde)


def bajar(clave, cancelar=None, avisar=None):
    """Baja el componente `clave` (un modelo de subtítulos o uno de IA) y lo deja instalado. Devuelve la ruta (la del primer
    archivo). `cancelar` es un threading.Event; `avisar`, una función que recibe el avance de 0 a 1. Lo que ya estaba no se
    baja de nuevo."""
    partes = _archivos(clave)
    avisar = avisar or (lambda f: None)
    total = sum(p[2] for p in partes)
    faltan = [p for p in partes if not _instalado(p[1], p[2])]
    if not faltan:
        avisar(1.0)
        return partes[0][1]
    os.makedirs(os.path.dirname(faltan[0][1]), exist_ok=True)
    resto = sum(p[2] - _a_medias(p[1], p[2]) for p in faltan)
    libre = shutil.disk_usage(os.path.dirname(faltan[0][1])).free
    if libre < resto + MARGEN:
        raise ErrorComponente("No hay lugar para bajarlo: hacen falta %d MB libres." % int((resto + MARGEN) / 1e6 + 1))
    listo = total - sum(p[2] for p in faltan)       # lo que ya estaba (en un componente de varios archivos)
    for url, destino, tam, suma in faltan:
        _bajar_uno(url, destino, tam, suma, cancelar, lambda f, base=listo, tam=tam: avisar(min(0.99, (base + f * tam) / total)))
        listo += tam
    avisar(1.0)
    return partes[0][1]


def _bajar_uno(url, destino, total, suma, cancelar, avisar):
    """Un archivo: a un «.parcial», siguiendo desde donde quedó, y a su nombre solo si el tamaño y la suma coinciden."""
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    parcial = destino + ".parcial"
    try:
        hecho = os.path.getsize(parcial)
    except OSError:
        hecho = 0
    if hecho >= total:                              # un resto que no puede ser de este archivo: de nuevo
        _quitar(parcial)
        hecho = 0

    def cortar():
        if cancelar is not None and cancelar.is_set():
            raise Cancelado()

    try:
        h = hashlib.sha256()
        with abrir(url, hecho) as r:
            if hecho and not _empieza_en(r, hecho):
                hecho = 0                           # el servidor manda el archivo entero: se empieza de nuevo
            elif hecho:
                with open(parcial, "rb") as f:      # la suma es del archivo entero: primero, lo que ya estaba
                    while True:
                        cortar()
                        bloque = f.read(1 << 20)
                        if not bloque:
                            break
                        h.update(bloque)
            with open(parcial, "ab" if hecho else "wb") as f:
                while True:
                    cortar()
                    bloque = r.read(BLOQUE)
                    if not bloque:
                        break
                    hecho += len(bloque)
                    if hecho > total:
                        break                       # más de lo que mide: no es el archivo
                    f.write(bloque)
                    h.update(bloque)
                    avisar(min(0.99, hecho / total))
    except Cancelado:
        _quitar(parcial)                            # cancelar es querer: no se guarda el resto (ya cerrado el archivo: en Windows no se borra abierto)
        raise
    except (OSError, ValueError) as e:              # urllib.error.URLError y los cortes de la conexión son OSError
        if isinstance(e, OSError) and getattr(e, "errno", None) == 28:
            _quitar(parcial)
            raise ErrorComponente("Se llenó la memoria del teléfono mientras bajaba.")
        raise ErrorComponente("Se cortó la conexión. Lo que llegó queda guardado: tocá «Seguir bajando».")
    if hecho < total:                               # se cerró antes de tiempo sin dar error
        raise ErrorComponente("Se cortó la conexión. Lo que llegó queda guardado: tocá «Seguir bajando».")
    if hecho != total or h.hexdigest() != suma:
        _quitar(parcial)
        raise ErrorComponente("Lo que llegó no es el archivo esperado (no coincide su suma). No se instaló: probá de nuevo.")
    os.replace(parcial, destino)


def borrar(clave):
    """Saca un componente bajado (y lo que haya quedado a medias). Solo sus archivos: no la carpeta, por si hay algo más."""
    for _url, destino, _total, _suma in _archivos(clave):
        _quitar(destino)
        _quitar(destino + ".parcial")


def _quitar(ruta):
    try:
        os.remove(ruta)
    except OSError:
        pass
