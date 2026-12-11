# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Arma el INSTALADOR de Aerografo: una carpeta (y un .zip) que se lleva a otra PC con Windows y se ejecuta con doble clic.

    python construir_instalador.py            arma dist\\Aerografo-instalador\\ y dist\\Aerografo-instalador.zip
    python construir_instalador.py --sin-zip  sin el .zip

No baja nada de internet: COPIA el Python con el que corre esto (sin pruebas ni documentación) y solo las bibliotecas que la app
usa, aislado (python3XX._pth: no mira el Python ni los paquetes de la otra PC). El instalador (PowerShell 5, el que trae Windows;
sin permisos de administrador) copia todo a %LOCALAPPDATA%\\Programs\\Aerografo y crea el acceso en el menú Inicio.
Los modelos de IA (quitar fondo, borrar objetos, mejorar resolución) NO vienen: son opcionales y pesan cientos de MB.
"""

import argparse
import importlib.metadata as md
import os
import re
import shutil
import sys
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(AQUI, "dist")
DESTINO = os.path.join(DIST, "Aerografo-instalador")
MARCA = ".aerografo-instalador"                     # solo se borra una carpeta que tenga esta marca
PAQUETES_RAIZ = ("numpy", "pillow", "pywebview", "onnxruntime-directml", "rawpy", "pillow-heif")
SIN_COPIAR_LIB = {"test", "idlelib", "turtledemo", "lib2to3", "ensurepip", "site-packages", "__pycache__", "venv", "pydoc_data"}
PROGRAMA = ("app.py", "servidor.py", "LICENSE")
CARPETAS = ("fotos", "web", "recursos")

try:
    from packaging.markers import Marker
except ImportError:
    from pip._vendor.packaging.markers import Marker


def normal(n):
    return re.sub(r"[-_.]+", "-", n).lower()


def cierre_de_paquetes():
    por_nombre = {normal(d.metadata["Name"]): d for d in md.distributions() if d.metadata["Name"]}
    pendientes, listos = list(PAQUETES_RAIZ), {}
    while pendientes:
        n = normal(pendientes.pop())
        if n in listos:
            continue
        d = por_nombre.get(n)
        if d is None:
            raise SystemExit("Falta el paquete '%s' en este Python: no puedo armar el instalador." % n)
        listos[n] = d
        for req in d.requires or []:
            m = re.match(r"\s*([A-Za-z0-9_.-]+)", req)
            if not m:
                continue
            if ";" in req:
                try:
                    if not Marker(req.split(";", 1)[1].strip()).evaluate({"extra": ""}):
                        continue
                except Exception:
                    if "extra" in req:
                        continue
            pendientes.append(m.group(1))
    return listos


def copiar_arbol(origen, destino, excluir=(), ext_excluidas=()):
    for raiz, carpetas, archivos in os.walk(origen):
        carpetas[:] = [c for c in carpetas if c not in excluir and c != "__pycache__"]
        rel = os.path.relpath(raiz, origen)
        os.makedirs(os.path.join(destino, rel), exist_ok=True)
        for a in archivos:
            if os.path.splitext(a)[1].lower() not in ext_excluidas:
                shutil.copy2(os.path.join(raiz, a), os.path.join(destino, rel, a))


def copiar_python(paquete, lic):
    base, dest = sys.base_prefix, os.path.join(paquete, "python")
    os.makedirs(dest, exist_ok=True)
    for f in os.listdir(base):
        ruta = os.path.join(base, f)
        if os.path.isfile(ruta) and f.lower().endswith((".exe", ".dll")):
            if f.lower() in ("pythonw.exe", "python.exe") or f.lower().startswith(("python3", "vcruntime", "msvcp", "concrt", "ucrtbase")):
                shutil.copy2(ruta, os.path.join(dest, f))
    copiar_arbol(os.path.join(base, "DLLs"), os.path.join(dest, "DLLs"), ext_excluidas=(".lib", ".pdb"))
    copiar_arbol(os.path.join(base, "Lib"), os.path.join(dest, "Lib"), excluir=SIN_COPIAR_LIB)
    if os.path.isfile(os.path.join(base, "LICENSE.txt")):
        shutil.copy2(os.path.join(base, "LICENSE.txt"), os.path.join(lic, "Python-LICENSE.txt"))
    sp = os.path.join(dest, "Lib", "site-packages")
    os.makedirs(sp, exist_ok=True)
    for n, d in sorted(cierre_de_paquetes().items()):
        cuenta = 0
        for f in d.files or []:
            rel = str(f)
            if rel.startswith("..") or "__pycache__" in rel or rel.endswith((".pyc", ".pdb", ".lib")):
                continue
            origen = d.locate_file(f)
            if not os.path.isfile(origen):
                continue
            destino = os.path.join(sp, rel)
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            shutil.copy2(origen, destino)
            cuenta += 1
            partes = rel.replace("\\", "/").split("/")
            if len(partes) >= 2 and partes[0].endswith(".dist-info") and re.search(r"(licen[sc]e|copying|notice|authors)", partes[-1], re.I):
                shutil.copy2(origen, os.path.join(lic, "%s-%s" % (n, partes[-1])))
        print("  paquete %-22s %-10s %5d archivos" % (n, d.version, cuenta))
    version = "%d%d" % sys.version_info[:2]
    with open(os.path.join(dest, "python%s._pth" % version), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("python%s.zip\nDLLs\nLib\nLib\\site-packages\n..\nimport site\n" % version)


LEEME = """AEROGRAFO - instalador (nombre provisorio)
=========================================

PARA INSTALAR
  1. Descomprimí TODO el .zip en una carpeta (no ejecutes nada desde adentro del .zip).
  2. Doble clic en  Instalar-Aerografo.bat
  3. No hace falta ser administrador. Tarda un minuto.

QUE INSTALA
  Aerografo, con su propio Python y sus bibliotecas, en  %LOCALAPPDATA%\\Programs\\Aerografo
  y un acceso «Aerografo» en el menú Inicio (y, si querés, en el Escritorio). Los programas se instalan sin bajar nada de internet.

QUE NO TRAE (es opcional: sin esto, todo lo demás anda igual)
  Los modelos de IA pesan cientos de MB y Aerografo los busca en %LOCALAPPDATA%\\Programs si ya están (por ejemplo, si tenés Moviola):
    Quitar el fondo  ->  RVM y U2-Net      Borrar objetos  ->  LaMa      Elegir objetos tocándolos  ->  SAM 2
    Mejorar resolución  ->  Real-ESRGAN
  Mientras falten, esas pestañas avisan qué falta en vez de fallar.
  Al terminar de instalar, el instalador te pregunta, modelo por modelo, si querés bajarlo (solo si decís que sí). Cada archivo
  se baja de la dirección oficial fija de su autor y se comprueba su tamaño y su SHA-256 antes de dejarlo; si no coincide, se descarta.
  Más adelante podés hacerlo con  Bajar-modelos-IA.bat  (en la carpeta de Aerografo).

PARA DESINSTALAR
  Doble clic en  Desinstalar-Aerografo.bat  (dentro de la carpeta de Aerografo, o en este paquete). Borra el programa y los accesos;
  tus fotos y tus presets (%APPDATA%\\Aerografo) no se tocan.

LICENCIA
  Software libre, GNU GPL v3 o posterior (LICENSE). Las licencias de lo que se incluye están en  licencias\\ . Quien lo reparta tiene
  que mantenerlas y ofrecer el código fuente.
"""

BAT_MODELOS = '@echo off\r\nchcp 65001 >nul\r\ntitle Modelos de IA de Aerografo\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0modelos.ps1" %*\r\necho.\r\npause\r\n'
BAT_LANZAR = '@echo off\r\ncd /d "%~dp0"\r\nstart "" "%~dp0python\\pythonw.exe" app.py %*\r\n'
BAT_CONSOLA = '@echo off\r\ncd /d "%~dp0"\r\n"%~dp0python\\python.exe" app.py --navegador %*\r\npause\r\n'
BAT_INSTALAR = '@echo off\r\nchcp 65001 >nul\r\ntitle Instalador de Aerografo\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalador\\instalar.ps1" %*\r\nset "COD=%errorlevel%"\r\necho.\r\nif not "%AEROGRAFO_SIN_PAUSA%"=="1" pause\r\nexit /b %COD%\r\n'
BAT_DESINSTALAR = '@echo off\r\nchcp 65001 >nul\r\ntitle Desinstalar Aerografo\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalador\\desinstalar.ps1" %*\r\nset "COD=%errorlevel%"\r\necho.\r\nif not "%AEROGRAFO_SIN_PAUSA%"=="1" pause\r\nexit /b %COD%\r\n'


def escribir(ruta, texto):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        f.write(texto)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sin-zip", action="store_true")
    a = ap.parse_args()
    if os.path.isdir(DESTINO):
        if not os.path.isfile(os.path.join(DESTINO, MARCA)):
            raise SystemExit("%s existe y no lo armó este script: no lo toco." % DESTINO)
        shutil.rmtree(DESTINO)
    paquete, lic = os.path.join(DESTINO, "paquete"), os.path.join(DESTINO, "paquete", "licencias")
    os.makedirs(lic)
    escribir(os.path.join(DESTINO, MARCA), "")
    print("Copiando Python y bibliotecas…")
    copiar_python(paquete, lic)
    for f in PROGRAMA:
        shutil.copy2(os.path.join(AQUI, f), os.path.join(paquete, f))
    for c in CARPETAS:
        copiar_arbol(os.path.join(AQUI, c), os.path.join(paquete, c))
    # la base común de Moviola que usa `fotos` (dónde están los modelos, los ganchos de prueba, la clase Trabajo): solo estos dos archivos
    os.makedirs(os.path.join(paquete, "motor"))
    for f in ("__init__.py", "trabajos.py"):
        shutil.copy2(os.path.join(os.path.dirname(AQUI), "motor", f), os.path.join(paquete, "motor", f))
    escribir(os.path.join(paquete, "Aerografo.bat"), BAT_LANZAR)
    escribir(os.path.join(paquete, "Aerografo-consola.bat"), BAT_CONSOLA)
    shutil.copytree(os.path.join(AQUI, "instalador"), os.path.join(DESTINO, "instalador"))
    escribir(os.path.join(DESTINO, "Instalar-Aerografo.bat"), BAT_INSTALAR)
    escribir(os.path.join(paquete, "Desinstalar-Aerografo.bat"), BAT_DESINSTALAR.replace("%~dp0instalador\\", "%~dp0"))
    shutil.copy2(os.path.join(AQUI, "instalador", "desinstalar.ps1"), os.path.join(paquete, "desinstalar.ps1"))
    escribir(os.path.join(paquete, "Bajar-modelos-IA.bat"), BAT_MODELOS)
    shutil.copy2(os.path.join(AQUI, "instalador", "modelos.ps1"), os.path.join(paquete, "modelos.ps1"))
    escribir(os.path.join(DESTINO, "LEEME-INSTALADOR.txt"), LEEME)
    tam = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(DESTINO) for f in fs)
    print("Listo: %s (%.0f MB)" % (DESTINO, tam / 1e6))
    if not a.sin_zip:
        z = DESTINO + ".zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for r, _, fs in os.walk(DESTINO):
                for f in fs:
                    p = os.path.join(r, f)
                    zf.write(p, os.path.join("Aerografo-instalador", os.path.relpath(p, DESTINO)))
        print("Zip: %s (%.0f MB)" % (z, os.path.getsize(z) / 1e6))


if __name__ == "__main__":
    main()
