# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Diálogo del sistema para elegir una carpeta (el servidor no tiene ventana propia: abre el diálogo en otro proceso).

En Windows usa el selector de carpetas de siempre por PowerShell; en otros sistemas, tkinter. Devuelve la ruta elegida, o ""
si la persona cancela. AEROGRAFO_DIALOGO (solo para las pruebas) es la respuesta que se da sin abrir nada.
"""

import os
import subprocess
import sys
import threading

from motor import gancho_de_prueba

_candado = threading.Lock()

_PS = r"""
Add-Type -AssemblyName System.Windows.Forms
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$dueno = New-Object Windows.Forms.Form
$dueno.TopMost = $true
$d = New-Object Windows.Forms.FolderBrowserDialog
$d.Description = $env:AEROGRAFO_TITULO
$d.ShowNewFolderButton = $true
if ($env:AEROGRAFO_INICIAL -and (Test-Path -LiteralPath $env:AEROGRAFO_INICIAL)) { $d.SelectedPath = $env:AEROGRAFO_INICIAL }
if ($d.ShowDialog($dueno) -eq [Windows.Forms.DialogResult]::OK) { [Console]::Out.Write($d.SelectedPath) }
"""

_TK = ("import sys, tkinter\nfrom tkinter import filedialog\nr = tkinter.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
       "sys.stdout.buffer.write(filedialog.askdirectory(title=sys.argv[1], initialdir=sys.argv[2] or None).encode('utf-8'))\n")


class ErrorDialogo(RuntimeError):
    pass


def elegir_carpeta(inicial="", titulo="Elegí una carpeta", espera=900):
    falso = gancho_de_prueba("AEROGRAFO_DIALOGO")
    if falso is not None:
        return falso
    if not _candado.acquire(blocking=False):
        raise ErrorDialogo("Ya hay una ventana abierta para elegir la carpeta.")
    try:
        inicial = inicial if isinstance(inicial, str) and os.path.isdir(inicial) else ""
        if sys.platform == "win32":
            env = dict(os.environ, AEROGRAFO_TITULO=titulo, AEROGRAFO_INICIAL=inicial)
            cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass", "-Command", _PS]
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            env, flags = None, 0
            cmd = [sys.executable, "-c", _TK, titulo, inicial]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=espera, env=env, creationflags=flags)
        except (OSError, subprocess.TimeoutExpired):
            raise ErrorDialogo("No pude abrir la ventana para elegir la carpeta: escribí la ruta a mano.")
        ruta = r.stdout.decode("utf-8", "replace").strip()
        if r.returncode != 0 and not ruta:
            raise ErrorDialogo("No pude abrir la ventana para elegir la carpeta: escribí la ruta a mano.")
        return ruta
    finally:
        _candado.release()
