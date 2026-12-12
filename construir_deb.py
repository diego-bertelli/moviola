# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Arma el paquete de Moviola para Linux (Debian, Ubuntu, Linux Mint): dist/moviola_<version>_amd64.deb.

Uso (desde cualquier sistema, no hace falta dpkg):   python construir_deb.py [destino.deb] [--version=1.3.0+prueba1]

Un .deb es un archivo «ar» con tres partes: debian-binary («2.0»), control.tar.gz (la ficha del paquete y los scripts que corren al
instalar y desinstalar) y data.tar.xz (los archivos, con la ruta donde van). Se arma a mano con tarfile para poder fijar el dueño
(root) y los permisos de cada archivo, que en Windows no existen.

Lo que instala:
    /opt/moviola/                        el programa (app.py, api/, motor/, web/, moviola.py) y la licencia
    /opt/moviola/venv/                   lo arma postinst al instalar: un entorno de Python con av, numpy, pillow, pywebview... (pip)
    /opt/moviola/aerografo/              Aerografo, el editor de fotos (usa el motor y el entorno de Python de Moviola)
    /usr/bin/moviola                     abre el editor
    /usr/bin/aerografo                   abre el editor de fotos
    /usr/bin/moviola-cli                 la línea de comandos (moviola.py)
    /usr/bin/moviola-componentes         instala los programas y modelos de IA en ~/.local/share/moviola/programas
    /usr/share/applications/moviola.desktop y aerografo.desktop, los íconos y el tipo de archivo .moviola (doble clic en un proyecto)
FFmpeg, GTK y WebKit (la ventana) y tkinter vienen del sistema (Depends).
"""
import gzip
import hashlib
import io
import os
import re
import sys
import tarfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
LINUX = os.path.join(AQUI, "linux")
DIST = os.path.join(AQUI, "dist")
PREFIJO = "opt/moviola"
CARPETAS = ("api", "motor", "web")
SUELTOS = ("app.py", "moviola.py")
AERO_SUELTOS = ("app.py", "servidor.py")              # Aerografo: lo mismo que arma construir_portatil.py para Windows
AERO_CARPETAS = ("fotos", "web", "recursos")
AERO_SIN_COPIAR = (".pyc", ".pyo", ".ico")             # el .ico es del acceso directo de Windows
SIN_COPIAR = {"__pycache__"}

# python3 >= 3.12: las bibliotecas van con versión y suma fijas, para 3.12, 3.13 y 3.14 (linux/requirements-linux.txt).
# ffmpeg >= 6 (7:6.0 con la «época» de Debian): con el 4.4 de Mint 21 y Ubuntu 22.04 o el 5.1 de Debian 12 no se puede exportar.
# python3-setuptools y python3-wheel: arman proxy-tools (pywebview), que no publica ruedas, sin bajar nada más. Con el setuptools 68
# de Mint 22 y Ubuntu 24.04, sin python3-wheel el armado falla («invalid command 'bdist_wheel'») y la instalación queda a medias.
# debconf: el cartel de la instalación (qué se va a bajar). git, cmake y build-essential: compilar whisper.cpp al instalar.
DEPENDE = ("debconf (>= 0.5) | debconf-2.0, git, cmake, build-essential, python3 (>= 3.12), python3-venv, python3-setuptools, python3-wheel, python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1 | gir1.2-webkit2-4.0, "
           "python3-tk, ffmpeg (>= 7:6.0), xdg-utils, gstreamer1.0-plugins-good, gstreamer1.0-libav, "     # GStreamer: la ventana reproduce H.264 y AAC
           "fontconfig, fonts-liberation2 | fonts-liberation, fonts-dejavu-core, "     # letras libres en lugar de Arial, Times, Segoe UI (motor/letras.py)
           "util-linux")     # setpriv: cada programa que lanza Moviola muere con ella (motor.popen)
RECOMIENDA = "pciutils, va-driver-all, mesa-vulkan-drivers"      # VA-API y Vulkan: cualquier placa

DESCRIPCION = """Editor de video local, simple y libre
 Moviola corta, ordena, subtitula y exporta videos en tu computadora, sin
 subir nada: varias pistas, efectos, transiciones, cortar silencios, editar
 por texto, subtítulos con whisper, reels en un clic y bajar de YouTube.
 .
 Las funciones con IA (transcribir, limpiar la voz, quitar el fondo, separar
 voz y música, traducir, seguir objetos) usan programas y modelos que se
 instalan aparte, sin sudo, con «moviola-componentes».
 .
 Trae también Aerografo, un editor de fotos con la misma idea: luz, color,
 detalle, recortes, quitar el fondo, borrar objetos, capas, fotos RAW y
 HEIC, mejorar la resolución con IA y procesar carpetas enteras, todo en tu
 computadora."""


def version():
    texto = open(os.path.join(AQUI, "api", "base.py"), encoding="utf-8").read()
    return re.search(r"^VERSION\s*=\s*'([^']+)'", texto, re.M).group(1)


def _info(nombre, tamano, modo, mtime, tipo=tarfile.REGTYPE):
    ti = tarfile.TarInfo(nombre)
    ti.size, ti.mode, ti.mtime, ti.type = tamano, modo, mtime, tipo
    ti.uid = ti.gid = 0
    ti.uname = ti.gname = "root"
    return ti


class Tar:
    """Un tar con las carpetas intermedias agregadas una sola vez, todo de root."""

    def __init__(self, f, modo, mtime):
        self.t = tarfile.open(fileobj=f, mode=modo, format=tarfile.GNU_FORMAT)
        self.mtime = mtime
        self.hechas = set()

    def carpeta(self, ruta):
        partes = ruta.strip("/").split("/")
        for i in range(1, len(partes) + 1):
            r = "/".join(partes[:i])
            if r and r not in self.hechas:
                self.hechas.add(r)
                self.t.addfile(_info("./" + r + "/", 0, 0o755, self.mtime, tarfile.DIRTYPE))

    def archivo(self, ruta, datos, modo=0o644):
        self.carpeta(os.path.dirname(ruta))
        self.t.addfile(_info("./" + ruta, len(datos), modo, self.mtime), io.BytesIO(datos))

    def cerrar(self):
        self.t.close()


TEXTOS = (".py", ".js", ".css", ".html", ".json", ".md", ".txt", ".svg")     # van con fin de línea de Unix


def _leer(ruta):
    with open(ruta, "rb") as f:
        return f.read()


def _texto_lf(ruta):
    """Los scripts y textos de linux/ con fin de línea de Unix (un \\r rompe «#!/bin/sh»)."""
    return _leer(ruta).replace(b"\r\n", b"\n")


def iconos(origen=("logo", "moviola-icono-2026.png"), nombre="moviola"):
    """El ícono (por defecto el de Moviola) en los tamaños del tema hicolor (PNG)."""
    from PIL import Image
    im = Image.open(os.path.join(AQUI, *origen)).convert("RGBA")
    salida = {}
    for lado in (48, 128, 256, 512):
        b = io.BytesIO()
        im.resize((lado, lado), Image.LANCZOS).save(b, "PNG", optimize=True)
        salida["usr/share/icons/hicolor/%dx%d/apps/%s.png" % (lado, lado, nombre)] = b.getvalue()
    return salida


def archivos_del_programa():
    """(ruta dentro del paquete, bytes, modo) de todo lo que va."""
    v = version()
    lista = []
    for n in SUELTOS:
        ruta_suelto = os.path.join(AQUI, n)
        lista.append(("%s/%s" % (PREFIJO, n), _texto_lf(ruta_suelto) if n.lower().endswith(TEXTOS) else _leer(ruta_suelto), 0o644))
    for c in CARPETAS:
        for raiz, carpetas, nombres in os.walk(os.path.join(AQUI, c)):
            carpetas[:] = sorted(d for d in carpetas if d not in SIN_COPIAR)
            for n in sorted(nombres):
                if n.endswith((".pyc", ".pyo")):
                    continue
                origen = os.path.join(raiz, n)
                rel = os.path.relpath(origen, AQUI).replace(os.sep, "/")
                datos = _texto_lf(origen) if n.lower().endswith(TEXTOS) else _leer(origen)     # sin finales de Windows
                lista.append(("%s/%s" % (PREFIJO, rel), datos, 0o644))
    # Aerografo (editor de fotos): en su carpeta, con su propio `fotos`; usa el `motor` de Moviola que está en /opt/moviola
    for n in AERO_SUELTOS:
        lista.append(("%s/aerografo/%s" % (PREFIJO, n), _texto_lf(os.path.join(AQUI, "aerografo", n)), 0o644))
    for c in AERO_CARPETAS:
        for raiz, carpetas, nombres in os.walk(os.path.join(AQUI, "aerografo", c)):
            carpetas[:] = sorted(d for d in carpetas if d not in SIN_COPIAR)
            for n in sorted(nombres):
                if n.endswith(AERO_SIN_COPIAR):
                    continue
                origen = os.path.join(raiz, n)
                rel = os.path.relpath(origen, os.path.join(AQUI, "aerografo")).replace(os.sep, "/")
                datos = _texto_lf(origen) if n.lower().endswith(TEXTOS) else _leer(origen)
                lista.append(("%s/aerografo/%s" % (PREFIJO, rel), datos, 0o644))
    lista.append(("%s/moviola_componentes.py" % PREFIJO, _texto_lf(os.path.join(LINUX, "moviola_componentes.py")), 0o644))
    lista.append(("%s/requirements-linux.txt" % PREFIJO, _texto_lf(os.path.join(LINUX, "requirements-linux.txt")), 0o644))
    licencia = _leer(os.path.join(AQUI, "LICENSE"))
    lista.append(("%s/LICENSE" % PREFIJO, licencia, 0o644))
    lista.append(("%s/.moviola-deb" % PREFIJO, ("moviola %s\n" % v).encode(), 0o644))   # la copia instalada: datos en el perfil
    for n in ("moviola", "moviola-cli", "moviola-componentes", "aerografo"):
        lista.append(("usr/bin/" + n, _texto_lf(os.path.join(LINUX, n)), 0o755))
    lista.append(("usr/share/applications/moviola.desktop", _texto_lf(os.path.join(LINUX, "moviola.desktop")), 0o644))
    lista.append(("usr/share/applications/aerografo.desktop", _texto_lf(os.path.join(LINUX, "aerografo.desktop")), 0o644))
    lista.append(("usr/share/mime/packages/moviola.xml", _texto_lf(os.path.join(LINUX, "moviola-mime.xml")), 0o644))
    for ruta, datos in list(iconos().items()) + list(iconos(("aerografo", "recursos", "icono-1024.png"), "aerografo").items()):
        lista.append((ruta, datos, 0o644))
    copyright = ("Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/\n"
                 "Upstream-Name: Moviola\nSource: https://github.com/diego-bertelli/moviola\n\n"
                 "Files: *\nCopyright: 2026 Diego Bertelli y Claude (Anthropic)\nLicense: GPL-3.0-or-later\n"
                 " El texto completo está en /opt/moviola/LICENSE y en /usr/share/common-licenses/GPL-3.\n").encode()
    lista.append(("usr/share/doc/moviola/copyright", copyright, 0o644))
    return lista


def control(v, lista):
    kb = (sum(len(d) for _, d, _ in lista) + 1023) // 1024
    return ("Package: moviola\nVersion: %s\nSection: video\nPriority: optional\nArchitecture: amd64\n"
            "Maintainer: Diego Bertelli <diego-bertelli@users.noreply.github.com>\nInstalled-Size: %d\nDepends: %s\nRecommends: %s\n"
            "Homepage: https://github.com/diego-bertelli/moviola\nDescription: %s\n" % (v, kb, DEPENDE, RECOMIENDA, DESCRIPCION)).encode()


def plantilla_debconf():
    """El cartel de la instalación (debconf): todo lo que se va a bajar, con su peso. Es un aviso, no una
    pregunta: se instala todo. Los renglones salen de linux/moviola_componentes.py, las mismas constantes que usa la instalación."""
    import importlib.util
    espec = importlib.util.spec_from_file_location("moviola_componentes", os.path.join(LINUX, "moviola_componentes.py"))
    mc = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(mc)
    renglones, total = mc.cartel()
    lineas = ["Template: moviola/aviso", "Type: note",
              "Description: Moviola va a bajar unos %s de internet" % mc.megas(total + 150e6),
              " Para terminar de instalarse, Moviola baja sola todo lo que necesita. No hay que hacer nada más: al terminar,",
              " está completa.",
              " .",
              " Sus bibliotecas de Python: unos 150 MB.",
              " .",
              " Los programas y modelos para transcribir, bajar de YouTube, limpiar la voz y las funciones con IA (también las de",
              " Aerografo, el editor de fotos), cada archivo",
              " verificado con su suma SHA-256:",
              " ."]
    lineas += ["  - " + r for r in renglones]
    lineas += [" .",
               " Total de los componentes: unos %s. Puede tardar un buen rato, según tu conexión; no cierres el instalador." % mc.megas(total),
               " .",
               " Los componentes van a la carpeta personal de quien instala. Si algo no se pudo bajar, o si otra persona usa",
               " esta PC con su usuario, se bajan solos la primera vez que se abra Moviola."]
    return ("\n".join(lineas) + "\n").encode("utf-8")


def _miembro_ar(nombre, datos, mtime):
    cab = "%-16s%-12d%-6d%-6d%-8s%-10d`\n" % (nombre, mtime, 0, 0, "100644", len(datos))
    assert len(cab) == 60
    return cab.encode("ascii") + datos + (b"\n" if len(datos) % 2 else b"")


def armar(destino=None, v=None):
    """v: otra version para el paquete (por ejemplo 1.3.0+prueba1, para probar antes de publicar: apt la toma como mas nueva
    que la 1.3.0)."""
    v = v or version()
    mtime = int(time.time())
    lista = archivos_del_programa()

    datos = io.BytesIO()
    t = Tar(datos, "w:xz", mtime)
    for ruta, contenido, modo in lista:
        t.archivo(ruta, contenido, modo)
    t.cerrar()

    md5 = "".join("%s  %s\n" % (hashlib.md5(c).hexdigest(), r) for r, c, _ in lista).encode()
    ctl_bytes = io.BytesIO()
    with gzip.GzipFile(fileobj=ctl_bytes, mode="wb", mtime=mtime) as gz:
        c = Tar(gz, "w", mtime)
        c.t.addfile(_info("./", 0, 0o755, mtime, tarfile.DIRTYPE))
        c.hechas.add("")
        c.archivo("control", control(v, lista))
        c.archivo("md5sums", md5)
        for n in ("config", "postinst", "prerm", "postrm"):
            c.archivo(n, _texto_lf(os.path.join(LINUX, n)), 0o755)
        c.archivo("templates", plantilla_debconf())
        c.cerrar()

    destino = destino or os.path.join(DIST, "moviola_%s_amd64.deb" % v)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino + ".parcial", "wb") as f:
        f.write(b"!<arch>\n")
        f.write(_miembro_ar("debian-binary", b"2.0\n", mtime))
        f.write(_miembro_ar("control.tar.gz", ctl_bytes.getvalue(), mtime))
        f.write(_miembro_ar("data.tar.xz", datos.getvalue(), mtime))
    os.replace(destino + ".parcial", destino)
    return destino


if __name__ == "__main__":
    otra = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--version=")), None)
    if otra and not re.fullmatch(r"[0-9][0-9A-Za-z.+~]*", otra):
        sys.exit("--version: solo números, letras y . + ~ (por ejemplo 1.3.0+prueba1)")
    sueltos = [a for a in sys.argv[1:] if not a.startswith("--")]
    ruta = armar(sueltos[0] if sueltos else None, otra)
    print("Listo: %s  (%.1f MB)" % (ruta, os.path.getsize(ruta) / 1e6))
    with open(ruta, "rb") as f:
        print("SHA-256: " + hashlib.sha256(f.read()).hexdigest())
