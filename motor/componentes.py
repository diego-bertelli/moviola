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


def _rutas(clave):
    if clave not in CATALOGO:
        raise ErrorComponente("Ese modelo no está en la lista.")
    c = carpeta()
    if not c:
        raise ErrorComponente("Esta instalación no tiene dónde guardar modelos.")
    archivo, total, suma = CATALOGO[clave]
    return os.path.join(c, archivo), total, suma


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
    """Baja el modelo `clave` y lo deja instalado. Devuelve su ruta. `cancelar` es un threading.Event; `avisar`, una función
    que recibe el avance de 0 a 1. Si ya estaba, no baja nada."""
    destino, total, suma = _rutas(clave)
    avisar = avisar or (lambda f: None)
    if os.path.isfile(destino) and os.path.getsize(destino) == total:
        avisar(1.0)
        return destino
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    parcial = destino + ".parcial"
    try:
        hecho = os.path.getsize(parcial)
    except OSError:
        hecho = 0
    if hecho >= total:                              # un resto que no puede ser de este archivo: de nuevo
        _quitar(parcial)
        hecho = 0
    libre = shutil.disk_usage(os.path.dirname(destino)).free
    if libre < (total - hecho) + MARGEN:
        raise ErrorComponente("No hay lugar para bajarlo: hacen falta %d MB libres." % int((total - hecho + MARGEN) / 1e6 + 1))

    def cortar():
        if cancelar is not None and cancelar.is_set():
            raise Cancelado()

    try:
        h = hashlib.sha256()
        with abrir(URL_MODELOS + CATALOGO[clave][0], hecho) as r:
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
    avisar(1.0)
    return destino


def borrar(clave):
    """Saca un modelo bajado (y lo que haya quedado a medias)."""
    destino, _total, _suma = _rutas(clave)
    _quitar(destino)
    _quitar(destino + ".parcial")


def _quitar(ruta):
    try:
        os.remove(ruta)
    except OSError:
        pass
