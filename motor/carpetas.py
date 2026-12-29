# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las carpetas de partida del selector de archivos de Moviola en la PC (api/selector.py, web/selector.js).

En el teléfono el selector solo recorre un puñado de carpetas que arma android/python/arranque.py. En Windows y Linux se arma la
misma lista con lo que el sistema dice que existe, no con rutas escritas a mano:

  - Windows: Escritorio, Documentos, Videos, Imágenes, Música y Descargas, preguntándole la ruta a Windows (si la carpeta se
    sincroniza con la nube, «Documentos» puede estar en otro lado), y cada disco con su letra y su nombre («E: Grande»), también los extraíbles. Las
    unidades de red no entran: Moviola no abre archivos por la red (motor.proyecto.es_ruta_de_red).
  - Linux: la carpeta personal y las del usuario (~/.config/user-dirs.dirs: en castellano se llaman «Vídeos», «Imágenes»), y lo
    que está montado en /media/$USER, /run/media/$USER y /mnt, menos lo que es de la red (cifs, nfs, sshfs…, según
    /proc/self/mounts): igual que en Windows, Moviola no abre archivos por la red y una miniatura por la red es lenta.

Los nombres de las carpetas del usuario son los de siempre en castellano («Videos», «Descargas»…): la página los traduce igual
que en el teléfono. Los discos y los montajes llevan su nombre propio.
"""

from __future__ import annotations

import os
import re

# Sistemas de archivos que viven en otra máquina (lo que en /proc/self/mounts va en la tercera columna). 9p no está: WSL lo usa para
# los discos de Windows, que son locales. rclone, s3fs y gcsfuse son las formas más comunes de montar una nube (Drive, OneDrive, S3):
# abrir un archivo ahí lo baja entero, igual que en Windows con OneDrive.
_DE_RED = frozenset(("cifs", "smb3", "smbfs", "nfs", "nfs4", "fuse.sshfs", "sshfs", "davfs", "fuse.davfs", "fuse.davfs2", "ceph",
                     "fuse.ceph", "glusterfs", "fuse.glusterfs", "fuse.rclone", "fuse.s3fs", "fuse.gcsfuse"))

# (nombre en la lista, KNOWNFOLDERID de Windows, clave de ~/.config/user-dirs.dirs)
_DEL_USUARIO = (
    ("Escritorio", "B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "XDG_DESKTOP_DIR"),
    ("Documentos", "FDD39AD0-238F-46AF-ADB4-6C85480369C7", "XDG_DOCUMENTS_DIR"),
    ("Videos", "18989B1D-99B5-455B-841C-AB7C74E4DDFC", "XDG_VIDEOS_DIR"),
    ("Imágenes", "33E28130-4E1E-4676-835A-98395C3BC3BB", "XDG_PICTURES_DIR"),
    ("Música", "4BD8D571-6D19-48D3-BE97-422220080E43", "XDG_MUSIC_DIR"),
    ("Descargas", "374DE290-123F-4565-9164-39C4925E467B", "XDG_DOWNLOAD_DIR"),
)


def de_partida(extra=()):
    """[(nombre, ruta)] de las carpetas donde puede empezar el selector, solo las que existen y sin repetir. `extra`: más carpetas
    a sumar al final (la del proyecto abierto, la última donde se eligió algo): [(nombre, ruta)]."""
    lista = _windows() if os.name == "nt" else _linux()
    lista = list(lista) + [(n, r) for n, r in extra if r]
    vistas, salida = set(), []
    for nombre, ruta in lista:
        try:
            real = os.path.realpath(ruta)
        except (OSError, ValueError):
            continue
        clave = os.path.normcase(real)
        if clave in vistas or not os.path.isdir(real):
            continue
        vistas.add(clave)
        salida.append((nombre, real))
    return salida


def del_usuario(nombre):
    """La ruta de una carpeta del usuario («Imágenes», «Videos»…, como en _DEL_USUARIO) según el sistema, o None si no la dice, no
    existe o está en la red. En Windows no siempre es la de adentro de la carpeta personal (OneDrive y «Mover…» la cambian de lugar);
    en Linux el nombre depende del idioma del sistema."""
    from motor.proyecto import es_ruta_de_red
    _, guid, clave = next(x for x in _DEL_USUARIO if x[0] == nombre)
    if os.name == "nt":
        ruta = _carpeta_conocida(guid)
        en_red = bool(ruta) and es_ruta_de_red(ruta)
    else:
        casa = os.path.expanduser("~")
        ruta = _user_dirs(casa).get(clave)
        if ruta and os.path.realpath(ruta) == os.path.realpath(casa):       # así marca xdg-user-dirs a la que no se usa
            ruta = None
        en_red = bool(ruta) and _es_de_red(ruta, _montajes_de_red())
    return ruta if ruta and not en_red and os.path.isdir(ruta) else None


# ------------------------------------------------------------------ Windows

def _windows():
    salida = []
    for nombre, guid, _ in _DEL_USUARIO:
        ruta = _carpeta_conocida(guid)
        if ruta:
            salida.append((nombre, ruta))
    salida.extend(_discos())
    return salida


def _carpeta_conocida(guid):
    """La ruta que Windows da a una carpeta conocida (SHGetKnownFolderPath), o None."""
    try:
        import ctypes
        from ctypes import wintypes
        import uuid

        class _GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        u = uuid.UUID(guid)
        g = _GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))
        ruta = ctypes.c_wchar_p()
        r = ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(ruta))
        try:
            return ruta.value if r == 0 and ruta.value else None
        finally:
            ctypes.windll.ole32.CoTaskMemFree(ruta)
    except (OSError, AttributeError, ValueError):
        return None


def _discos():
    """Cada disco local o extraíble, «E: Grande». Las unidades de red, los lectores vacíos y los que no responden, no."""
    import ctypes
    salida = []
    k = ctypes.windll.kernel32
    antes = k.SetErrorMode(0x0001)                  # SEM_FAILCRITICALERRORS: un lector vacío no abre una ventana de Windows
    try:
        mascara = k.GetLogicalDrives()
        for i in range(26):
            if not mascara & (1 << i):
                continue
            raiz = chr(65 + i) + ":\\"
            tipo = k.GetDriveTypeW(raiz)
            if tipo not in (2, 3, 5):               # 2 extraíble, 3 fijo, 5 CD/DVD; 4 es de red, 6 disco de RAM
                continue
            etiqueta = ctypes.create_unicode_buffer(261)
            if not k.GetVolumeInformationW(raiz, etiqueta, 261, None, None, None, None, 0):
                continue                            # sin disco adentro o sin leer: no se muestra
            salida.append((raiz[:2] + (" " + etiqueta.value if etiqueta.value else ""), raiz))
    except (OSError, AttributeError):
        pass
    finally:
        k.SetErrorMode(antes)
    return salida


# ------------------------------------------------------------------ Linux

def _linux(bases=None, montajes="/proc/self/mounts"):
    """Las carpetas de partida de Linux. `bases` y `montajes` son para las pruebas: dónde buscar lo montado y de dónde leer qué es de red."""
    casa = os.path.expanduser("~")
    salida = [("Carpeta personal", casa)]
    usuarias = _user_dirs(casa)
    for nombre, _, clave in _DEL_USUARIO:
        ruta = usuarias.get(clave)
        if ruta and os.path.normcase(os.path.realpath(ruta)) != os.path.normcase(os.path.realpath(casa)):
            salida.append((nombre, ruta))
    usuario = os.environ.get("USER") or os.path.basename(casa)
    de_red = _montajes_de_red(montajes)
    for base in (bases if bases is not None else ("/media/" + usuario, "/run/media/" + usuario, "/mnt")):
        try:
            hijos = sorted(os.listdir(base))
        except OSError:
            continue
        for h in hijos:
            if not h.startswith(".") and not _es_de_red(os.path.join(base, h), de_red):
                salida.append((h, os.path.join(base, h)))
    return salida


def _montajes_de_red(archivo="/proc/self/mounts"):
    """Los puntos de montaje que son de la red (cifs, nfs, sshfs…), según /proc/self/mounts. [] si no se puede leer (otro sistema)."""
    salida = []
    try:
        with open(archivo, encoding="utf-8", errors="replace") as f:
            for linea in f:
                partes = linea.split()
                if len(partes) >= 3 and partes[2] in _DE_RED:
                    # el archivo escribe el espacio, el tabulador, el salto de línea y la barra invertida como \040, \011, \012 y \134
                    salida.append(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), partes[1]))
    except OSError:
        pass
    return salida


def _es_de_red(ruta, montajes):
    """True si `ruta` es un punto de montaje de red o está adentro de uno (resuelve los enlaces: un atajo en /mnt a un NAS también)."""
    try:
        real = os.path.realpath(ruta).replace(os.sep, "/")          # en Linux no cambia nada; en Windows deja correr la prueba
    except (OSError, ValueError):
        return False
    return any(m.strip("/") and (real == m.rstrip("/") or real.startswith(m.rstrip("/") + "/")) for m in montajes)


def montajes_de_red(archivo="/proc/self/mounts"):
    """Los puntos de montaje de red de este sistema (para api/selector.py, que no deja entrar a una carpeta que lo es, aunque esté
    adentro de una local)."""
    return _montajes_de_red(archivo)


def esta_en_red(ruta, montajes):
    """True si `ruta` es un punto de montaje de red o está adentro de uno (ver montajes_de_red)."""
    return _es_de_red(ruta, montajes)


def _user_dirs(casa):
    """{clave: ruta} de ~/.config/user-dirs.dirs (XDG_VIDEOS_DIR="$HOME/Vídeos"). Un archivo ausente o raro da un dict vacío."""
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(casa, ".config")
    salida = {}
    try:
        with open(os.path.join(config, "user-dirs.dirs"), encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea.startswith("#") or "=" not in linea:
                    continue
                clave, valor = linea.split("=", 1)
                valor = valor.strip().strip('"').strip("'")
                valor = valor.replace("$HOME", casa)
                if clave.startswith("XDG_") and os.path.isabs(valor):
                    salida[clave.strip()] = valor
    except (OSError, ValueError):
        pass
    return salida
