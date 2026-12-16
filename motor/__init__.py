# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El motor de Moviola."""
import os
import shutil
import sys

# Seguridad: en Windows, buscar un programa por su nombre mira PRIMERO la carpeta actual. Si Moviola arranca parada en una carpeta ajena
# (doble clic en un proyecto que vino en un zip con un «ffmpeg.exe» al lado), ejecutaria ese programa. Con esta variable, Windows y
# shutil.which dejan de mirar la carpeta actual; ademas `herramienta` nunca devuelve un nombre suelto (CreateProcess tambien la miraria).
os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

# Privacidad: el ONNX Runtime de Linux (1.32.0) trae telemetría de Microsoft. Con solo crear una sesión guarda un identificador
# del equipo en ~/.cache/Microsoft/DeveloperTools/.onnxruntime/ y busca mobile.events.data.microsoft.com para mandar datos (el
# nombre del modelo, el sistema, el procesador). Moviola no manda nada a ningún lado: con esta variable, que la biblioteca lee
# al cargarse, no crea esos archivos ni abre ninguna conexión. Va acá porque todo lo que usa ONNX Runtime carga antes `motor`.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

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
    if es_android():
        if _se_baja_en_el_telefono(carpeta):
            return "Se baja desde la app: «Acerca de Moviola» → «Bajar funciones de IA…»."
        return "Todavía no viene en la versión para el teléfono."
    if os.name == "nt":
        return "Volvé a ejecutar el instalador de Moviola y aceptá «%s», o poné %s en %%LOCALAPPDATA%%\\Programs\\%s." % (
            opcion, archivo, carpeta)
    return "Instalalo con «moviola-componentes» en una terminal, o poné %s en %s." % (archivo, os.path.join(carpeta_programas(), carpeta))


def _se_baja_en_el_telefono(carpeta):
    """¿Ese componente (por la carpeta donde va, dentro de carpeta_programas()) se puede bajar desde la app del teléfono?
    Los modelos de IA de motor/componentes.py, si la app trae ONNX Runtime."""
    if not carpeta:
        return False
    try:
        from motor import componentes, onnx
        primera = str(carpeta).replace("\\", "/").split("/")[0]
        return onnx.disponible() and any(d[2].split("/")[0] == primera for d in componentes.IA.values())
    except Exception:
        return False


def falta_componente(carpeta=None):
    """Lo que se muestra en «Acerca de» al lado de un componente que no está. carpeta: donde va (para saber si en el teléfono
    se puede bajar)."""
    if es_android():
        if _se_baja_en_el_telefono(carpeta):
            return "No está: se baja con «Bajar funciones de IA…», acá abajo."
        return "No viene en la versión para el teléfono."
    if os.name == "nt":
        return "No está instalado: lo instala el instalador de Moviola."
    return "No está instalado: lo instala «moviola-componentes» (en una terminal)."


def abrir_con_el_sistema(ruta, seleccionar=False):
    """Muestra un archivo o una carpeta con lo que use el sistema: el Explorador (con el archivo elegido, si seleccionar) en
    Windows; en Linux, el gestor de archivos con el archivo marcado (D-Bus, org.freedesktop.FileManager1: Nemo, Nautilus,
    Dolphin, Thunar...) o, si no hay quien atienda, xdg-open de la carpeta.
    En Android no hay carpeta que mostrar: el archivo se abre con el reproductor o la galería del teléfono."""
    if es_android():
        from java import jclass                              # el puente con Java de Chaquopy: solo existe en el teléfono
        jclass("io.github.diegobertelli.moviola.Abrir").ver(str(ruta))
        return
    import subprocess
    if os.name == "nt":
        if seleccionar:
            subprocess.Popen([programa_de_windows("explorer"), "/select,", os.path.normpath(ruta)])
        else:
            os.startfile(ruta)
        return
    if seleccionar and _mostrar_por_dbus(ruta):
        return
    destino = os.path.dirname(ruta) if seleccionar else ruta
    xdg = shutil.which("xdg-open")
    if not xdg:
        raise OSError("No encuentro xdg-open para abrir %s" % destino)
    subprocess.Popen([xdg, destino], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def avisar_a_la_galeria(*rutas):
    """En Android, le cuenta al teléfono que hay archivos nuevos, para que aparezcan enseguida en la galería y en «Archivos».
    En el resto no hace nada. Nunca falla: el archivo ya está guardado."""
    if not es_android():
        return
    try:
        from java import jclass                              # el puente con Java de Chaquopy: solo existe en el teléfono
        clase = jclass("io.github.diegobertelli.moviola.Abrir")
        for ruta in rutas:
            clase.avisar(str(ruta))
    except Exception:
        pass


def _mostrar_por_dbus(ruta):
    """Le pide al gestor de archivos que muestre `ruta` marcada (ShowItems de org.freedesktop.FileManager1), con gdbus o
    dbus-send. True si alguno contesto bien (auditoria, L8)."""
    import pathlib
    import subprocess
    try:
        uri = pathlib.Path(os.path.abspath(ruta)).as_uri()
    except ValueError:
        return False
    pedidos = []
    gdbus = shutil.which("gdbus")
    if gdbus and "'" not in uri:
        pedidos.append([gdbus, "call", "--session", "--dest", "org.freedesktop.FileManager1", "--object-path",
                        "/org/freedesktop/FileManager1", "--method", "org.freedesktop.FileManager1.ShowItems", "['%s']" % uri, ""])
    dbus_send = shutil.which("dbus-send")
    if dbus_send and "," not in uri:          # dbus-send separa los elementos de la lista con comas
        pedidos.append([dbus_send, "--session", "--print-reply", "--dest=org.freedesktop.FileManager1", "/org/freedesktop/FileManager1",
                        "org.freedesktop.FileManager1.ShowItems", "array:string:" + uri, "string:"])
    for cmd in pedidos:
        try:
            if subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10).returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    return False


def herramienta(nombre):
    """Ruta COMPLETA de un programa externo (ffmpeg, ffprobe...) buscado en el PATH, nunca en la carpeta actual. Si no esta, devuelve la
    ruta donde deberia estar dentro del programa (bin\\nombre.exe): al ejecutarla falla con «no encontrado» en vez de buscar en otro lado."""
    fija = _HERRAMIENTAS_FIJAS.get(nombre)
    if fija:
        return fija
    ruta = shutil.which(nombre)
    if ruta and os.path.isabs(ruta):
        return ruta
    return os.path.join(_AQUI, "bin", nombre + (".exe" if os.name == "nt" else ""))


_HERRAMIENTAS_FIJAS = {}
_ANDROID = hasattr(sys, "getandroidapilevel")        # el Python que va dentro de la app de Android


def herramienta_fijada(nombre):
    """La ruta que `fijar_herramienta` dejó para ese programa, o None (en la PC nadie fija nada)."""
    return _HERRAMIENTAS_FIJAS.get(nombre)


def fijar_herramienta(nombre, ruta):
    """Dice dónde está un programa externo cuando no se lo puede buscar en el PATH. Lo usa el arranque de Android
    (android/python/arranque.py): ahí ffmpeg y ffprobe van dentro de la app con nombre de biblioteca (libffmpeg.so), que es
    lo único que Android deja ejecutar. Solo se llama desde el código: ninguna variable de entorno llega hasta acá."""
    ruta = os.path.abspath(ruta)
    if not os.path.isfile(ruta):
        raise OSError("no está el programa %s en %s" % (nombre, ruta))
    _HERRAMIENTAS_FIJAS[nombre] = ruta


def es_android():
    """True dentro de la app de Android. En la copia de desarrollo, también con MOVIOLA_ANDROID=1: así las pruebas corren en
    una PC lo que cambia en el teléfono (dónde van los datos, el selector de archivos, sin setpriv)."""
    return _ANDROID or gancho_de_prueba("MOVIOLA_ANDROID") == "1"



MARCAS_REPARTIDA = (".moviola-portatil", ".moviola-instalado", ".moviola-deb")     # las dejan el paquete, el instalador y el .deb


def es_copia_repartida():
    """True en el paquete portatil y en la copia instalada (no cuando se corre desde el codigo)."""
    return _ANDROID or any(os.path.isfile(os.path.join(_AQUI, m)) for m in MARCAS_REPARTIDA)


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


import threading as _threading
_lock_lanzador = _threading.Lock()
_hijos = None          # en Linux: los programas lanzados con popen que siguen vivos (se cierran al salir de Moviola)


def _cerrar_hijos():
    for proc in list(_hijos or ()):
        try:
            if proc.poll() is None:
                proc.kill()
        except Exception:
            pass


_lanzador = None       # en Linux: la cola del hilo fijo que lanza los programas (ver popen)
_setpriv = None        # ruta de setpriv ("" si no esta); se busca una sola vez


def _atar_a_moviola():
    """En Linux, el prefijo con el que se lanza cada programa para que el nucleo lo mate (SIGKILL) si muere quien lo lanzo
    (prctl PR_SET_PDEATHSIG): «setpriv --pdeathsig KILL -- programa ...». Asi un FFmpeg no queda trabajando solo si Moviola
    se cierra de golpe (auditoria, L5). setpriv es de util-linux, que esta en todo Debian, Ubuntu y Mint.

    NO se usa preexec_fn: corre codigo de Python en el hijo, entre el fork y el exec, y con otros hilos vivos el hijo puede
    quedar esperando para siempre un candado que nadie va a soltar (lo avisa la documentacion de subprocess). Pasaba siempre
    en pruebas/prueba_audio.py: «Cortar silencios» no volvia nunca. None si no hay setpriv (queda el cierre al salir)."""
    global _setpriv
    import sys
    if not sys.platform.startswith("linux") or es_android():      # Android no trae setpriv (queda el cierre al salir)
        return None
    if _setpriv is None:
        import shutil
        _setpriv = shutil.which("setpriv", path="/usr/bin:/bin:/usr/sbin:/sbin") or ""
    return [_setpriv, "--pdeathsig", "KILL", "--"] if _setpriv else None


def _lanzar_desde_hilo_fijo(args, kwargs):
    """PR_SET_PDEATHSIG mira el HILO que lanzo el programa, no el proceso: un FFmpeg lanzado desde el hilo de un pedido (que
    termina enseguida) moriria con el. Por eso en Linux todos se lanzan desde un hilo que dura lo que dura Moviola."""
    global _lanzador
    import queue
    import threading
    if _lanzador is None:
        with _lock_lanzador:
            if _lanzador is None:
                cola = queue.Queue()

                def atender():
                    import subprocess
                    while True:
                        a, k, caja, listo = cola.get()
                        try:
                            caja["proc"] = subprocess.Popen(*a, **k)
                        except BaseException as e:      # noqa: B902 - se relanza en quien pidio
                            caja["error"] = e
                        listo.set()
                threading.Thread(target=atender, name="moviola-lanzador", daemon=True).start()
                _lanzador = cola
    caja, listo = {}, threading.Event()
    _lanzador.put((args, kwargs, caja, listo))
    listo.wait()
    if "error" in caja:
        raise caja["error"]
    return caja["proc"]


def popen(*args, **kwargs):
    """subprocess.Popen, pero el programa queda atado a Moviola: si Moviola se cierra, se cierra tambien.
    Windows: un «Job Object» (ver _job). Linux: PR_SET_PDEATHSIG (el nucleo lo mata aunque Moviola muera de golpe) y, por las
    dudas, se recuerdan los programas y se cierran al salir. En otros Unix, solo lo segundo."""
    import subprocess
    global _hijos
    if os.name != "nt":
        orden = args[0] if args else kwargs.get("args")
        atar = None if (kwargs.get("shell") or kwargs.get("executable") or not isinstance(orden, (list, tuple))) \
            else _atar_a_moviola()
        if atar:
            if args:
                args = (atar + list(orden),) + tuple(args[1:])
            else:
                kwargs["args"] = atar + list(orden)
            proc = _lanzar_desde_hilo_fijo(args, kwargs)
        else:
            proc = subprocess.Popen(*args, **kwargs)
        if _hijos is None:
            import atexit
            import weakref
            _hijos = weakref.WeakSet()
            atexit.register(_cerrar_hijos)
        _hijos.add(proc)
        return proc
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


# --------------------------------------------------------------- carpetas temporales

def prefijo_temporal(tipo):
    """El comienzo del nombre de una carpeta o archivo temporal de Moviola: moviola-<tipo>-<pid>-. Con el numero de proceso, una
    Moviola que arranca sabe cuales quedaron de una que ya no esta (ver limpiar_temporales_huerfanos)."""
    return "moviola-%s-%d-" % (tipo, os.getpid())


def _proceso_vivo(pid):
    if pid == os.getpid():
        return True
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return ctypes.GetLastError() == 5         # acceso denegado: existe (de otro usuario)
            try:
                codigo = ctypes.c_ulong()
                return bool(k.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == 259     # STILL_ACTIVE
            finally:
                k.CloseHandle(h)
        except Exception:
            return True                                    # ante la duda, no se borra
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True                                        # existe, de otro usuario


def limpiar_temporales_huerfanos(carpeta=None, edad=600):
    """Borra las carpetas y archivos moviola-<tipo>-<pid>-* de la carpeta temporal cuyo proceso ya no existe y que tienen mas de
    `edad` segundos: lo que dejo una Moviola que se corto a mitad de una exportacion (auditoria, L5). Devuelve cuantos borro."""
    import tempfile
    carpeta = carpeta or tempfile.gettempdir()
    try:
        nombres = os.listdir(carpeta)
    except OSError:
        return 0
    import re
    import time
    borrados = 0
    for n in nombres:
        m = re.match(r"^moviola-[a-z]+-(\d+)-", n)
        if not m:
            continue
        ruta = os.path.join(carpeta, n)
        try:
            if time.time() - os.path.getmtime(ruta) < edad or _proceso_vivo(int(m.group(1))):
                continue
            if os.path.isdir(ruta) and not os.path.islink(ruta):
                shutil.rmtree(ruta, ignore_errors=True)
            else:
                os.remove(ruta)
            borrados += 1
        except OSError:
            pass
    return borrados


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
