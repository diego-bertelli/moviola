# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El arranque de Moviola dentro de la app de Android.

En Windows y Linux, app.main() abre una ventana (pywebview) o el navegador. En Android la ventana es el WebView de la app:
acá solo se levanta lo de siempre —la API y el servidor local— y se le devuelve a la app la dirección que tiene que
cargar. No hay pywebview, ni tkinter, ni PyAV (ver motor/cuadros.py).

La app (Kotlin, con Chaquopy) lo usa así, una sola vez, desde su servicio en primer plano:

    arranque = Python.getInstance().getModule("arranque")
    url = arranque.callAttr("iniciar", filesDir.path, cacheDir.path,
                            mapOf("ffmpeg" to "$nativeLibraryDir/libffmpeg.so",
                                  "ffprobe" to "$nativeLibraryDir/libffprobe.so"),
                            listOf(listOf("Videos", "/storage/emulated/0/Movies"), …)).toString()
    webView.loadUrl(url)

y al cerrarse: arranque.callAttr("cerrar"). Mientras arranque.callAttr("ocupada") sea verdadero hay una exportación o un
trabajo largo en curso: el servicio no tiene que detenerse.

pruebas/prueba_android_simulado.py lo corre en una PC con todo lo que en Android no existe bloqueado.
"""

import os
import sys
import tempfile
import threading

_estado = {}
_candado = threading.Lock()


def _raiz(programa=None):
    """La carpeta donde están app.py, api/, motor/ y web/. En la app, la que copia al arrancar (Programa.java: web/ tiene que ser una
    carpeta de verdad); en el repositorio, dos más arriba."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    for carpeta in ((str(programa),) if programa else ()) + (aqui, os.path.dirname(os.path.dirname(aqui))):
        if os.path.isfile(os.path.join(carpeta, "app.py")) and os.path.isdir(os.path.join(carpeta, "web")):
            return carpeta
    raise RuntimeError("no encuentro el programa (app.py y web/) al lado de arranque.py")


def iniciar(datos, cache, programas, carpetas=(), programa=None, idiomas=""):
    """Levanta Moviola y devuelve la dirección que tiene que cargar el WebView (lleva la llave de la API: no se registra
    ni se muestra). Si ya estaba levantada, devuelve la misma.

    datos: carpeta privada de la app que dura (ajustes, registro, proyectos recientes, copias de recuperación).
    cache: carpeta privada que el sistema puede vaciar (copias livianas, temporales).
    programas: {"ffmpeg": ruta, "ffprobe": ruta} y, si el APK los trae, "whisper-cli", "qjs" y "deep-filter"; las rutas completas
        dentro de la app.
    carpetas: [[nombre, ruta], …] o [[nombre, ruta, clases], …] — las carpetas del teléfono donde se puede abrir y guardar
        (Videos, Cámara, Descargas…). clases: qué se puede crear ahí ("todo", o "video", "audio", "imagen"; api/selector.py).
        Con ellas los «Elegir…» muestran el selector de archivos de la página (api/selector.py), que no sale de ahí.
    programa: la carpeta con app.py, api/, motor/ y web/ (la app los copia a su carpeta; sin esto, se busca al lado de este archivo).
    idiomas: los del teléfono, en el orden en que los prefiere la persona («de-DE,en-US»). Moviola arranca en el primero que tenga,
        mientras no se elija otro (motor/idiomas.py). Android no los pone en el entorno: si no vienen, no hay forma de saberlos."""
    with _candado:
        if _estado:
            return _estado["servidor"].url_inicio()
        datos, cache = os.path.abspath(str(datos)), os.path.abspath(str(cache))
        temporales = os.path.join(cache, "tmp")
        for carpeta in (datos, cache, temporales):
            os.makedirs(carpeta, mode=0o700, exist_ok=True)
        # Antes de importar nada de Moviola: al importarse decide dónde escribe.
        os.environ["HOME"] = datos
        os.environ["XDG_DATA_HOME"] = os.path.join(datos, "datos")
        os.environ["XDG_STATE_HOME"] = os.path.join(datos, "estado")
        os.environ["XDG_CACHE_HOME"] = cache
        os.environ["TMPDIR"] = temporales
        # el modo Fotos: sus presets, en la carpeta de la app; lo que exporta, por defecto en «Imágenes» del teléfono (se ve en la galería)
        os.environ["AEROGRAFO_DATOS"] = os.path.join(datos, "aerografo")
        for c in carpetas:
            if str(c[0]) == "Videos":                                  # lo que se baja de YouTube: a la vista en el teléfono
                os.environ["MOVIOLA_DESCARGAS"] = os.path.join(str(c[1]), "Moviola descargas")
            if str(c[0]) == "Música":
                os.environ["MOVIOLA_DESCARGAS_AUDIO"] = os.path.join(str(c[1]), "Moviola descargas")
            if str(c[0]) == "Imágenes":
                os.environ["AEROGRAFO_SALIDA"] = os.path.join(str(c[1]), "Moviola")
        if idiomas:
            os.environ["MOVIOLA_IDIOMA_SISTEMA"] = str(idiomas)
        tempfile.tempdir = None                       # que tempfile vuelva a mirar TMPDIR

        raiz = _raiz(programa)
        if raiz not in sys.path:
            sys.path.insert(0, raiz)
        import motor
        for nombre in ("ffmpeg", "ffprobe"):
            motor.fijar_herramienta(nombre, str(dict(programas)[nombre]))
        if "qjs" in dict(programas):                  # opcional: el motor de JavaScript que pide YouTube
            motor.fijar_herramienta("qjs", str(dict(programas)["qjs"]))
        if "whisper-cli" in dict(programas):          # opcional: el que transcribe para los subtítulos
            motor.fijar_herramienta("whisper-cli", str(dict(programas)["whisper-cli"]))
        if "deep-filter" in dict(programas):          # opcional: el que limpia la voz (DeepFilterNet), si este APK lo trae
            motor.fijar_herramienta("deep-filter", str(dict(programas)["deep-filter"]))

        import app
        threading.Thread(target=app.limpiar_temporales_huerfanos, name="limpiar-temporales", daemon=True).start()
        api = app.API()
        servidor = app.crear_servidor(api)
        if carpetas:
            from api import base
            from api.selector import SelectorEnPagina
            base.SELECTOR = SelectorEnPagina([tuple(str(x) for x in c) for c in carpetas])
        _estado.update(api=api, servidor=servidor)
        return servidor.url_inicio()


def traido(*rutas):
    """Lo llama la app (Recibir.java) cuando la persona eligió con el selector de Android, después de «Buscar en otra app…»:
    la ruta de cada archivo (el original, o la copia que hizo la app), o "" si no eligió nada o ese no se pudo. Nunca falla."""
    try:
        from api import base
        if base.SELECTOR is not None:
            base.SELECTOR.traido(*rutas)
    except Exception:
        pass


def ocupada():
    """True si hay una exportación u otro trabajo largo en curso (la app no tiene que cortar el servicio)."""
    api = _estado.get("api")
    return bool(api is not None and api.ocupada())


def cerrar():
    """Cierra el servidor y borra los temporales de la sesión. Después se puede volver a iniciar."""
    with _candado:
        api = _estado.get("api")
        _estado.clear()
        if api is not None:
            from api import base
            if base.SELECTOR is not None:
                base.SELECTOR.cancelar()              # quien esperaba un selector recibe «cancelado»
                base.SELECTOR = None
            api.cerrar()
