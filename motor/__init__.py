# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El motor de Moviola."""
import os
import shutil

# Seguridad: en Windows, buscar un programa por su nombre mira PRIMERO la carpeta actual. Si Moviola arranca parada en una carpeta ajena
# (doble clic en un proyecto que vino en un zip con un «ffmpeg.exe» al lado), ejecutaria ese programa. Con esta variable, Windows y
# shutil.which dejan de mirar la carpeta actual; ademas `herramienta` nunca devuelve un nombre suelto (CreateProcess tambien la miraria).
os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

_AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def herramienta(nombre):
    """Ruta COMPLETA de un programa externo (ffmpeg, ffprobe...) buscado en el PATH, nunca en la carpeta actual. Si no esta, devuelve la
    ruta donde deberia estar dentro del programa (bin\\nombre.exe): al ejecutarla falla con «no encontrado» en vez de buscar en otro lado."""
    ruta = shutil.which(nombre)
    if ruta and os.path.isabs(ruta):
        return ruta
    return os.path.join(_AQUI, "bin", nombre + (".exe" if os.name == "nt" else ""))



MARCAS_REPARTIDA = (".moviola-portatil", ".moviola-instalado")     # las deja el armado del paquete y el instalador


def es_copia_repartida():
    """True en el paquete portatil y en la copia instalada (no cuando se corre desde el codigo)."""
    return any(os.path.isfile(os.path.join(_AQUI, m)) for m in MARCAS_REPARTIDA)


def gancho_de_prueba(nombre):
    """El valor de una variable de entorno que solo usan las pruebas para cambiar un modelo o un programa por uno de mentira
    (MOVIOLA_SEPARAR, MOVIOLA_DEEPFILTER...). En una copia repartida se ignora: una variable del usuario no tiene que alcanzar
    para que Moviola ejecute otro programa o cargue un .py."""
    if es_copia_repartida():
        return None
    return os.environ.get(nombre)


def programa_de_windows(nombre):
    """Ruta completa de un programa de Windows (powershell, explorer): nunca por nombre suelto, que depende de la carpeta actual."""
    raiz = os.environ.get("SystemRoot") or r"C:\Windows"
    rutas = {"powershell": os.path.join(raiz, "System32", "WindowsPowerShell", "v1.0", "powershell.exe"),
             "explorer": os.path.join(raiz, "explorer.exe")}
    return rutas[nombre]


# Lo mismo para PyAV (av.open): solo archivos
OPCIONES_SOLO_ARCHIVOS = {"protocol_whitelist": "file"}

# FFmpeg solo puede abrir ARCHIVOS: un «video» que en realidad es una lista de reproduccion no puede hacerle pedir direcciones de internet.
SOLO_ARCHIVOS = ["-protocol_whitelist", "file"]


# ------------------------------------------------------------------ programas externos atados a Moviola

_trabajo_windows = None


def _job():
    """Un «Job Object» de Windows con KILL_ON_JOB_CLOSE: los programas que se meten ahi se cierran solos cuando Moviola termina
    (aunque termine de golpe, desde el Administrador de tareas). Sin esto un ffmpeg podia quedar trabajando huerfano."""
    global _trabajo_windows
    if _trabajo_windows is not None or os.name != "nt":
        return _trabajo_windows or None
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        h = k32.CreateJobObjectW(None, None)
        if not h:
            _trabajo_windows = 0
            return None

        class _Basico(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

        class _Io(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in ("a", "b", "c", "d", "e", "f")]

        class _Extendido(ctypes.Structure):
            _fields_ = [("Basic", _Basico), ("Io", _Io), ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        info = _Extendido()
        info.Basic.LimitFlags = 0x2000                     # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k32.SetInformationJobObject(wintypes.HANDLE(h), 9, ctypes.byref(info), ctypes.sizeof(info)):   # JobObjectExtendedLimitInformation
            _trabajo_windows = 0
            return None
        _trabajo_windows = h
        return h
    except Exception:
        _trabajo_windows = 0
        return None


def popen(*args, **kwargs):
    """subprocess.Popen, pero el programa queda atado a Moviola (ver _job): si Moviola se cierra, se cierra tambien."""
    import subprocess
    proc = subprocess.Popen(*args, **kwargs)
    h = _job()
    if h:
        try:
            import ctypes
            from ctypes import wintypes
            ctypes.windll.kernel32.AssignProcessToJobObject(wintypes.HANDLE(h), wintypes.HANDLE(int(proc._handle)))
        except Exception:
            pass                                           # sin el atado el programa anda igual
    return proc


def vigilar_cancelacion(proc, cancelar):
    """Un hilo que mata `proc` apenas se pide cancelar, aunque el programa no escriba nada (un analisis sin progreso). Devuelve la
    funcion que lo apaga (llamarla al terminar)."""
    import threading
    listo = threading.Event()
    if cancelar is None:
        return listo.set

    def mirar():
        while not listo.is_set():
            if cancelar.wait(0.2):
                if proc.poll() is None:
                    try:
                        proc.kill()
                    except OSError:
                        pass
                return
    threading.Thread(target=mirar, daemon=True).start()
    return listo.set
