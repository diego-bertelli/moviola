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

EXE = ".exe" if os.name == "nt" else ""      # el final del nombre de un programa en este sistema


def carpeta_programas():
    """Donde el instalador pone los programas y modelos de IA (whisper, DeepFilterNet, los modelos de caras...).
    Windows: %LOCALAPPDATA%\\Programs (vacío si no hay perfil). Linux: ~/.local/share/moviola/programas (lo llena
    `moviola-componentes`, sin permisos de administrador)."""
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA", "")
        return os.path.join(local, "Programs") if local else ""
    return os.path.join(carpeta_datos_usuario(), "programas")


def carpeta_datos_usuario():
    """La carpeta de Moviola en el perfil: ajustes, registro, caché y recuperación cuando no se pueden escribir al lado del
    programa. Windows: %LOCALAPPDATA%\\Moviola. Linux: $XDG_DATA_HOME/moviola (~/.local/share/moviola)."""
    if os.name == "nt":
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Moviola")
    datos = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(datos, "moviola")


ONNX_PIP = "onnxruntime-directml" if os.name == "nt" else "onnxruntime"      # para los avisos «pip install ...»


def como_conseguir(opcion, archivo, carpeta):
    """La segunda mitad de un aviso «Falta X»: cómo se instala en este sistema. opcion: el nombre del componente en el
    instalador de Windows («Caras»); archivo y carpeta: qué poner a mano y dónde (dentro de carpeta_programas())."""
    if os.name == "nt":
        return "Volvé a ejecutar el instalador de Moviola y aceptá «%s», o poné %s en %%LOCALAPPDATA%%\\Programs\\%s." % (
            opcion, archivo, carpeta)
    return "Instalalo con «moviola-componentes» en una terminal, o poné %s en %s." % (archivo, os.path.join(carpeta_programas(), carpeta))


def falta_componente():
    """Lo que se muestra en «Acerca de» al lado de un componente que no está."""
    if os.name == "nt":
        return "No está instalado: lo instala el instalador de Moviola."
    return "No está instalado: lo instala «moviola-componentes» (en una terminal)."


def abrir_con_el_sistema(ruta, seleccionar=False):
    """Muestra un archivo o una carpeta con lo que use el sistema: el Explorador (con el archivo elegido, si seleccionar) en
    Windows; en Linux, xdg-open de la carpeta (no todos los gestores de archivos saben marcar un archivo)."""
    import subprocess
    if os.name == "nt":
        if seleccionar:
            subprocess.Popen([programa_de_windows("explorer"), "/select,", os.path.normpath(ruta)])
        else:
            os.startfile(ruta)
        return
    destino = os.path.dirname(ruta) if seleccionar else ruta
    xdg = shutil.which("xdg-open")
    if not xdg:
        raise OSError("No encuentro xdg-open para abrir %s" % destino)
    subprocess.Popen([xdg, destino], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def herramienta(nombre):
    """Ruta COMPLETA de un programa externo (ffmpeg, ffprobe...) buscado en el PATH, nunca en la carpeta actual. Si no esta, devuelve la
    ruta donde deberia estar dentro del programa (bin\\nombre.exe): al ejecutarla falla con «no encontrado» en vez de buscar en otro lado."""
    ruta = shutil.which(nombre)
    if ruta and os.path.isabs(ruta):
        return ruta
    return os.path.join(_AQUI, "bin", nombre + (".exe" if os.name == "nt" else ""))



MARCAS_REPARTIDA = (".moviola-portatil", ".moviola-instalado", ".moviola-deb")     # las dejan el paquete, el instalador y el .deb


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


_ffmpeg_mayor = []


def ffmpeg_mayor():
    """El número grande de la versión del ffmpeg que se usa (7 para «7.1.1»), o None si no se sabe (una versión de desarrollo
    «N-12345-g...» no lo dice: se asume nueva)."""
    if not _ffmpeg_mayor:
        import re
        import subprocess
        n = None
        try:
            r = subprocess.run([herramienta("ffmpeg"), "-hide_banner", "-version"], capture_output=True, text=True, timeout=15,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            m = re.search(r"ffmpeg version n?(\d+)\.", r.stdout or "")
            n = int(m.group(1)) if m else None
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        _ffmpeg_mayor.append(n)
    return _ffmpeg_mayor[0]


def opcion_grafo_en_archivo():
    """La opción de ffmpeg para leer el grafo de filtros de un archivo: «-/filter_complex» desde FFmpeg 7; antes,
    «-filter_complex_script» (Linux Mint 22 trae FFmpeg 6.1)."""
    n = ffmpeg_mayor()
    return "-filter_complex_script" if n is not None and n < 7 else "-/filter_complex"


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


_hijos = None          # en Linux: los programas lanzados con popen que siguen vivos (se cierran al salir de Moviola)


def _cerrar_hijos():
    for proc in list(_hijos or ()):
        try:
            if proc.poll() is None:
                proc.kill()
        except Exception:
            pass


def popen(*args, **kwargs):
    """subprocess.Popen, pero el programa queda atado a Moviola (ver _job): si Moviola se cierra, se cierra tambien.
    En Linux no hay «Job Object»: se recuerdan los programas y se cierran al salir (si Moviola muere de golpe, con un
    kill -9, pueden quedar; en Windows tampoco pasa eso)."""
    import subprocess
    global _hijos
    proc = subprocess.Popen(*args, **kwargs)
    if os.name != "nt":
        if _hijos is None:
            import atexit
            import weakref
            _hijos = weakref.WeakSet()
            atexit.register(_cerrar_hijos)
        _hijos.add(proc)
        return proc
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
