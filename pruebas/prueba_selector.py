# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El selector de archivos de la página (api/selector.py), sin la página: lo que lista, lo que deja elegir y lo que no.

Uso:  python -I pruebas/prueba_selector.py

Se arma un «teléfono» de mentira (Movies, Download, una carpeta privada al lado) y se comprueba que el selector no sale
de las carpetas permitidas —ni con «..», ni con una ruta suelta, ni por un enlace simbólico—, que filtra por tipo de
archivo, que cada modo (uno, varios, carpeta, guardar) devuelve lo mismo que el selector del sistema, y que por la API
(con la llave) hace lo mismo. La parte que se ve la prueba pruebas/prueba_selector_app.py.
"""

import http.client
import json
import os
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
TMP = tempfile.mkdtemp(prefix="prueba-selector-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

from api import selector  # noqa: E402

FALLAS = []
TIPOS = ("Video y audio (*.mp4;*.MOV;*.mp3)", )
TODOS = ("Proyectos de Moviola (*.moviola)", "Todos los archivos (*.*)")


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + detalle if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


def tocar(*partes):
    ruta = os.path.join(TMP, *partes)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(b"x" * 10)
    return ruta


def pedir_en_hilo(s, *args, **kw):
    """Hace el pedido como lo hace _elegir (se queda esperando) y devuelve una caja donde aparece la respuesta."""
    caja = {}
    h = threading.Thread(target=lambda: caja.update(valor=s.pedir(*args, **kw)), daemon=True)
    h.start()
    p = None
    for _ in range(100):
        p = s.esperar(0.05)
        if p:
            break
    caja["pedido"], caja["hilo"] = p, h
    return caja


def enlazar(destino, enlace):
    """Un enlace a `destino`. En Windows crear un enlace simbólico pide un privilegio que casi nadie tiene: una carpeta se enlaza con
    una unión (mklink /J, que no lo pide y es lo que Windows usa de verdad); un archivo, si no se puede, no se enlaza."""
    try:
        os.symlink(destino, enlace)
        return True
    except OSError:
        if os.name == "nt" and os.path.isdir(destino):
            import subprocess
            return subprocess.run(["cmd", "/c", "mklink", "/J", enlace, destino], capture_output=True).returncode == 0
        return False


def respuesta(caja):
    caja["hilo"].join(5)
    return caja.get("valor", "SIGUE ESPERANDO")


def seccion_pc():
    print("=== 10. el selector en la PC (Windows y Linux) ===")
    base = os.path.join(TMP, "pc")
    pelis, otra = os.path.join(base, "Videos"), os.path.join(base, "Otra")
    os.makedirs(pelis)
    os.makedirs(otra)
    uno = tocar("pc", "Videos", "uno.mp4")
    afuera = tocar("pc", "Fuera", "dos.mp4")
    s = selector.SelectorEnPagina([("Videos", pelis)], windows=True)
    if os.name == "nt":
        r = s.listar(pelis.upper())
        ok("error" not in r and [x["nombre"] for x in r["entradas"]] == ["uno.mp4"], "en Windows las mayúsculas no importan (C:\\VIDEOS es C:\\Videos)", str(r)[:100])
        r = s.listar(os.path.dirname(pelis).upper())
        ok("error" in r, "…pero la carpeta de al lado sigue afuera aunque se escriba distinto")
        ok(s._dentro(afuera.swapcase()) is None, "y un archivo de afuera con otras mayúsculas tampoco entra")
        con_union = os.path.join(pelis, "union")
        if enlazar(os.path.dirname(afuera), con_union):
            nombres = [x["nombre"] for x in s.listar(pelis)["entradas"]]
            ok("union" not in nombres and "error" in s.listar(con_union), "una unión de carpetas que lleva afuera no se lista ni se recorre", str(nombres))
        oculto = tocar("pc", "Videos", "escondido.mp4")
        import subprocess
        subprocess.run(["attrib", "+h", oculto], capture_output=True)
        ok("escondido.mp4" not in [x["nombre"] for x in s.listar(pelis)["entradas"]], "un archivo marcado como oculto en Windows no se muestra")
        ok(s._dentro("\\\\servidor\\recurso\\x.mp4") is None, "una ruta de red no entra")
    print("  (las pruebas de mayúsculas, uniones y ocultos solo corren en Windows)" if os.name != "nt" else "", end="")
    # nombres al guardar
    for nombre, bien in (("CON", False), ("con.moviola", False), ("Aux.txt", False), ("COM1", False), ("LPT9.mp4", False), ("nul", False), ("COM", True),
                         ("sin espacio ", True), ("termina.", True), ("a" * 40 + ".moviola", True), ("normal", True)):
        caja = pedir_en_hilo(s, "guardar", "Guardar", (), pelis, "x", ".moviola")
        r = s.responder(caja["pedido"]["id"], {"carpeta": pelis, "nombre": nombre})
        s.responder(caja["pedido"]["id"], None) if "error" in r else None
        ok(("error" not in r) == bien, "guardar «%s»: %s" % (nombre, "se acepta" if bien else "Windows no lo deja"), str(r)[:90])
    caja = pedir_en_hilo(s, "guardar", "Guardar", (), pelis, "x", ".moviola")
    tope, selector.MAX_RUTA_WINDOWS = selector.MAX_RUTA_WINDOWS, len(os.path.realpath(pelis)) + 20          # el tope de verdad (259) no se alcanza con un nombre de 180 letras
    try:
        r = s.responder(caja["pedido"]["id"], {"carpeta": pelis, "nombre": "n" * 40})
    finally:
        selector.MAX_RUTA_WINDOWS = tope
    ok("error" in r and "larga" in r["error"], "una ruta que pasa el tope de Windows se avisa", str(r)[:80])
    s.responder(caja["pedido"]["id"], None)
    # el del sistema
    resultado = {}

    def pedir():
        try:
            resultado["v"] = s.pedir("uno", "Abrir", TIPOS)
        except selector.UsarElDelSistema:
            resultado["v"] = "SISTEMA"
    h = threading.Thread(target=pedir, daemon=True)
    h.start()
    p = None
    for _ in range(100):
        p = s.esperar(0.05)
        if p:
            break
    ok(s.usar_el_del_sistema(p["id"]) == {"ok": True}, "«Usar el selector del sistema…» contesta el pedido en curso")
    h.join(5)
    ok(resultado.get("v") == "SISTEMA", "y quien lo pidió se entera para abrir el del sistema", str(resultado))
    ok("error" in s.usar_el_del_sistema(p["id"]), "con el pedido ya cerrado no hace nada")
    # volver a preguntar las carpetas en cada pedido (un pendrive que se enchufa)
    lista = [("Videos", pelis)]
    s2 = selector.SelectorEnPagina(lista, rearmar=lambda: list(lista))
    lista.append(("Pendrive", otra))
    caja = pedir_en_hilo(s2, "uno", "Abrir", TIPOS)
    ok([n for n, _ in s2.raices] == ["Videos", "Pendrive"], "las carpetas de partida se vuelven a preguntar en cada pedido", str(s2.raices))
    s2.responder(caja["pedido"]["id"], None)
    # una carpeta enorme
    enorme = os.path.join(base, "Videos", "enorme")
    os.makedirs(enorme)
    for i in range(8):
        tocar("pc", "Videos", "enorme", "v%d.mp4" % i)
    antes = selector.MAX_ENTRADAS
    selector.MAX_ENTRADAS = 5
    try:
        r = s.listar(enorme)
    finally:
        selector.MAX_ENTRADAS = antes
    ok(r.get("truncada") is True and len(r["entradas"]) == 5, "una carpeta con demasiados archivos se corta y lo dice", str((r.get("truncada"), len(r["entradas"]))))
    ok(s.listar(enorme).get("truncada") is False, "una normal no se marca")
    miles = os.path.join(base, "Videos", "miles")
    os.makedirs(miles)
    for i in range(5000):
        with open(os.path.join(miles, "f%05d.mp4" % i), "wb") as f:
            f.write(b"x")
    t0 = time.time()
    r = s.listar(miles)
    demora = time.time() - t0
    ok(len(r["entradas"]) == 5000 and r["truncada"] is False and demora < 1.0, "una carpeta con 5.000 archivos se lista en menos de un segundo", "%.2f s" % demora)
    ok(uno in [os.path.join(os.path.realpath(pelis), x["nombre"]) for x in s.listar(pelis)["entradas"]], "y lo de siempre sigue andando")
    # cómo lo arma el arranque (app.main): las carpetas del sistema, la preferencia leída de los ajustes
    import app
    from api import base
    try:
        with open(os.environ["EDITOR_AJUSTES"], "w", encoding="utf-8") as f:
            json.dump({"selector": "sistema"}, f)
        app._selector_de_la_pc(app.API())
        ok(isinstance(base.SELECTOR, selector.SelectorEnPagina) and len(base.SELECTOR.raices) >= 1, "el arranque arma el selector de la PC con las carpetas del sistema",
           str([n for n, _ in base.SELECTOR.raices]) if base.SELECTOR else "no hay")
        ok(base.PREFIERE_EL_DEL_SISTEMA is True, "y lee del ajuste que se dejó fijo el del sistema")
    finally:
        base.SELECTOR = None
        base.PREFIERE_EL_DEL_SISTEMA = False
        os.remove(os.environ["EDITOR_AJUSTES"])


def escribir(ruta, n):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(b"x" * n)
    return ruta


def seccion_nube():
    """Dos cosas que solo se ven en Windows con OneDrive y que se prueban en cualquier sistema: una ruta de red no se resuelve (realpath
    ya conecta con el servidor y le manda las credenciales) y un archivo que está solo en la nube no se abre para hacerle la miniatura."""
    print("=== 11. rutas de red y archivos solo en la nube ===")
    from api import base
    from motor import cuadros, miniaturas
    pelis = os.path.join(TMP, "nube", "Videos")
    os.makedirs(pelis)
    s = selector.SelectorEnPagina([("Videos", pelis)])

    # --- ruta de red: ni siquiera se le pregunta a Windows qué es
    llamadas = []
    de_verdad = os.path.realpath

    def espia(p, *a, **k):
        llamadas.append(str(p))
        return de_verdad(p, *a, **k)
    os.path.realpath = espia
    try:
        for nombre, ruta in (("con barras invertidas", "\\\\servidor\\recurso\\x.mp4"), ("con barras comunes", "//servidor/recurso/x.mp4"),
                             ("con prefijo largo", "\\\\?\\UNC\\servidor\\recurso\\x.mp4"), ("de un dispositivo", "\\\\.\\C:\\x.mp4")):
            ok(s._dentro(ruta) is None, "una ruta de red %s no entra" % nombre)
        ok("error" in s.listar("//servidor/recurso/carpeta"), "y no se lista")
        ok(s.archivo_permitido("//servidor/recurso/x.mp4") is None, "ni se pide su miniatura")
    finally:
        os.path.realpath = de_verdad
    de_red = [x for x in llamadas if x.replace("/", "\\").startswith("\\\\")]
    ok(not de_red, "a ninguna ruta de red se le llamó a realpath (en Windows ya conecta con el servidor)", str(de_red))

    # --- solo en la nube
    escribir(os.path.join(pelis, "en_la_nube.mp4"), 11)
    escribir(os.path.join(pelis, "local.mp4"), 10)
    ok(miniaturas.atributos_en_la_nube(0x400000) and miniaturas.atributos_en_la_nube(0x40000) and miniaturas.atributos_en_la_nube(0x1000),
       "los tres atributos de «está en la nube» de Windows se reconocen")
    ok(not miniaturas.atributos_en_la_nube(0x20) and not miniaturas.atributos_en_la_nube(0x6) and not miniaturas.atributos_en_la_nube(None)
       and not miniaturas.atributos_en_la_nube("x"), "y un archivo común, uno oculto o un dato raro, no")
    viejo = selector._en_la_nube
    selector._en_la_nube = lambda datos: datos.st_size == 11
    try:
        por = {x["nombre"]: x for x in s.listar(pelis)["entradas"]}
    finally:
        selector._en_la_nube = viejo
    ok(por["en_la_nube.mp4"].get("nube") is True and "nube" not in por["local.mp4"], "la lista marca lo que está solo en la nube (y nada más)", str(por))

    # que no se abra: ni la imagen, ni la duración de un audio
    abiertos = []
    guardado = (miniaturas._de_foto, miniaturas._de_video, miniaturas._de_audio, cuadros.datos_audio, selector.solo_en_la_nube, miniaturas.atributos_en_la_nube)
    miniaturas._de_foto = miniaturas._de_video = miniaturas._de_audio = lambda *a, **k: abiertos.append(a) or None
    cuadros.datos_audio = lambda ruta: abiertos.append(ruta) or {"duracion": 3.0}
    selector.solo_en_la_nube = lambda ruta: os.path.basename(ruta).startswith("nube")
    miniaturas.atributos_en_la_nube = lambda atributos: atributos == 7
    api, base.SELECTOR = __import__("app").API(), s
    try:
        escribir(os.path.join(pelis, "nube.mp3"), 10)
        escribir(os.path.join(pelis, "voz.mp3"), 10)
        r = api.selector_miniatura(os.path.join(pelis, "nube.mp3"))
        ok(r == {"sin": True, "nube": True} and not abiertos, "de un audio solo en la nube no se lee ni la tapa ni la duración", "%s %s" % (r, abiertos))
        r = api.selector_miniatura(os.path.join(pelis, "voz.mp3"))
        ok(r.get("duracion") == 3.0 and abiertos, "y de uno que sí está en el disco, sí", str(r))
    finally:
        miniaturas._de_foto, miniaturas._de_video, miniaturas._de_audio, cuadros.datos_audio, selector.solo_en_la_nube, miniaturas.atributos_en_la_nube = guardado
        base.SELECTOR = None
        api.cerrar()

    # miniatura_y_origen con una foto de verdad: en la nube no se hace; si ya estaba guardada, se entrega
    from PIL import Image
    foto = os.path.join(pelis, "foto.png")
    Image.new("RGB", (40, 30), (200, 40, 40)).save(foto)
    cache = os.path.join(TMP, "nube", "cache")
    atributos = {"v": 0}
    real_stat = os.stat

    class Visto:
        def __init__(self, st):
            self._st = st
            self.st_file_attributes = atributos["v"]

        def __getattr__(self, nombre):
            return getattr(self._st, nombre)
    os.stat = lambda ruta, *a, **k: Visto(real_stat(ruta, *a, **k)) if str(ruta) == foto else real_stat(ruta, *a, **k)
    try:
        atributos["v"] = 0x400000
        datos, origen = miniaturas.miniatura_y_origen(foto, "imagen", cache)
        ok(datos is None and origen == "nube", "la miniatura de una foto solo en la nube no se arma", str((datos, origen)))
        ok(not os.path.isdir(os.path.join(cache, "miniaturas")), "y no deja nada anotado en el caché (cuando se baje, se arma)")
        atributos["v"] = 0
        datos, origen = miniaturas.miniatura_y_origen(foto, "imagen", cache)
        ok(datos and origen == "motor", "con la foto en el disco sí se arma", str((bool(datos), origen)))
        atributos["v"] = 0x400000
        datos, origen = miniaturas.miniatura_y_origen(foto, "imagen", cache)
        ok(datos and origen == "guardada", "y si ya estaba guardada se entrega aunque ahora esté en la nube (no se abre el archivo)", str((bool(datos), origen)))
    finally:
        os.stat = real_stat

    # «Abiertos hace poco»
    api = __import__("app").API()
    try:
        with open(os.environ["EDITOR_AJUSTES"], "w", encoding="utf-8") as f:
            json.dump({"recientes": [{"ruta": os.path.join(pelis, "nube.mp3"), "tipo": "audio"}, {"ruta": os.path.join(pelis, "voz.mp3"), "tipo": "audio"}]}, f)
        viejo = miniaturas.solo_en_la_nube
        miniaturas.solo_en_la_nube = lambda ruta: os.path.basename(ruta).startswith("nube")
        try:
            r = api.reciente_miniatura(os.path.join(pelis, "nube.mp3"))
            r2 = api.reciente_miniatura(os.path.join(pelis, "voz.mp3"))
        finally:
            miniaturas.solo_en_la_nube = viejo
        ok(r == {"sin": True, "nube": True}, "un reciente solo en la nube no se abre: sale marcado", str(r))
        ok("nube" not in r2, "y uno en el disco sigue su camino", str(r2))
    finally:
        api.cerrar()
        os.remove(os.environ["EDITOR_AJUSTES"])

    # en Windows, con el atributo de verdad (el que le pone OneDrive a un archivo que no bajó)
    if os.name == "nt":
        import ctypes
        real = escribir(os.path.join(pelis, "con_atributo.mp4"), 12)
        k = ctypes.windll.kernel32
        k.GetFileAttributesW.restype = ctypes.c_uint32
        antes = k.GetFileAttributesW(real)
        puesto = bool(k.SetFileAttributesW(real, antes | 0x1000))
        try:
            ok(puesto and miniaturas.solo_en_la_nube(real) is True, "en Windows, un archivo con el atributo «sin conexión» se reconoce de verdad", "puesto=%s" % puesto)
            por = {x["nombre"]: x for x in s.listar(pelis)["entradas"]}
            ok(por["con_atributo.mp4"].get("nube") is True and "nube" not in por["local.mp4"], "y la lista lo marca sin mirar su contenido")
        finally:
            k.SetFileAttributesW(real, antes)
        ok(miniaturas.solo_en_la_nube(real) is False, "al sacarle el atributo vuelve a ser uno común")
    else:
        print("  (la prueba con el atributo de Windows de verdad solo corre en Windows)")


def seccion_montajes():
    """Linux: un montaje de red (rclone, nfs, sshfs…) que está ADENTRO de una carpeta local no se muestra ni se entra: leerlo con
    miniaturas baja cada archivo. Se prueba en cualquier sistema con una lista de montajes de mentira."""
    print("=== 12. montajes de red adentro de una carpeta local ===")
    base = os.path.join(TMP, "montajes", "mnt")
    local = os.path.join(base, "local")
    remoto = os.path.join(base, "nube")                       # un montaje de red metido adentro de la carpeta local «base»
    os.makedirs(os.path.join(local, "sub"))
    os.makedirs(remoto)
    for ruta, nombre in ((local, "propio.mp4"), (remoto, "ajeno.mp4")):
        with open(os.path.join(ruta, nombre), "wb") as f:
            f.write(b"x" * 64)
    real = os.path.realpath
    montajes = [real(remoto).replace(os.sep, "/")]
    s = selector.SelectorEnPagina([("Base", base)], montajes=lambda: list(montajes))
    r = s.listar(base)
    nombres = [e["nombre"] for e in r["entradas"]]
    ok("local" in nombres and "nube" not in nombres, "la carpeta que es un montaje de red no se muestra en la lista de su carpeta de arriba", str(nombres))
    ok(s.listar(remoto).get("error") and s.listar(os.path.join(remoto, "x")).get("error"), "y no se puede entrar, ni a lo que tiene adentro")
    ok(s.archivo_permitido(os.path.join(remoto, "ajeno.mp4")) is None, "ni pedirle la miniatura a un archivo de adentro")
    ok(s.archivo_permitido(os.path.join(local, "propio.mp4")) is not None, "pero lo local de al lado sí se abre")
    ok(s.listar(local)["entradas"] != [], "y la carpeta local se lista igual")
    if enlazar(remoto, os.path.join(local, "atajo")):       # en Windows, una unión (sin el privilegio de los enlaces simbólicos)
        s2 = selector.SelectorEnPagina([("Base", base)], montajes=lambda: list(montajes))
        ok("atajo" not in [e["nombre"] for e in s2.listar(local)["entradas"]], "un atajo que lleva al montaje tampoco se muestra")
        ok(s2.listar(os.path.join(local, "atajo")).get("error"), "ni se entra por él")
    else:
        print("SALTEADA: no se pudo crear un enlace ni una unión en esta computadora (la parte del atajo al montaje)", flush=True)
    # sin montajes de red (Windows, o un sistema sin /proc/self/mounts) no cambia nada
    s3 = selector.SelectorEnPagina([("Base", base)])
    ok("nube" in [e["nombre"] for e in s3.listar(base)["entradas"]], "sin lista de montajes, no se saca nada")
    s4 = selector.SelectorEnPagina([("Base", base)], montajes=lambda: (_ for _ in ()).throw(OSError("sin /proc")))
    ok("nube" in [e["nombre"] for e in s4.listar(base)["entradas"]], "y si leer los montajes falla, tampoco se saca nada ni se cae")
    # la lista se vuelve a leer: un montaje que aparece después de abrir el selector
    montajes.clear()
    s5 = selector.SelectorEnPagina([("Base", base)], montajes=lambda: list(montajes))
    ok("nube" in [e["nombre"] for e in s5.listar(base)["entradas"]], "sin montajes, la carpeta se ve como cualquiera")


def main():
    movies, descargas, privada = os.path.join(TMP, "tel", "Movies"), os.path.join(TMP, "tel", "Download"), os.path.join(TMP, "privada")
    v1, v2 = tocar("tel", "Movies", "viaje 2.mp4"), tocar("tel", "Movies", "viaje 10.MOV")
    tocar("tel", "Movies", "notas.txt"); tocar("tel", "Movies", ".oculto.mp4"); tocar("tel", "Movies", "Sub", "adentro.mp4")
    tocar("tel", "Download", "tema.mp3"); proy = tocar("tel", "Download", "corto.moviola")
    os.makedirs(os.path.join(descargas, "carpeta.moviola"))
    secreto = tocar("privada", "llave.mp4")
    enlazar(privada, os.path.join(movies, "atajo"))
    enlazar(secreto, os.path.join(movies, "atajo.mp4"))
    s = selector.SelectorEnPagina([("Videos", movies), ("Descargas", descargas), ("No existe", os.path.join(TMP, "nada")), ("Repetida", movies)])
    real = os.path.realpath

    print("=== 1. las carpetas permitidas ===")
    ok([n for n, _ in s.raices] == ["Videos", "Descargas"], "quedan las que existen, sin repetir", str(s.raices))
    r = s.listar()
    ok(r["carpeta"] is None and [x["nombre"] for x in r["raices"]] == ["Videos", "Descargas"] and r["entradas"] == [], "sin carpeta: solo el punto de partida")
    ok(s.esperar(0.05) is None, "sin pedido, esperar() devuelve None al rato")

    print("=== 2. listar ===")
    caja = pedir_en_hilo(s, "uno", "Abrir", TIPOS)
    p = caja["pedido"]
    ok(p and p["modo"] == "uno" and p["titulo"] == "Abrir" and p["extensiones"] == [".mov", ".mp3", ".mp4"], "el pedido llega a la página con sus tipos", str(p))
    r = s.listar(movies)
    nombres = [x["nombre"] for x in r["entradas"]]
    ok(nombres == ["Sub", "viaje 2.mp4", "viaje 10.MOV"], "carpetas primero, después los archivos del tipo pedido, en orden natural (2 antes que 10)", str(nombres))
    ok("notas.txt" not in nombres and ".oculto.mp4" not in nombres, "ni los de otro tipo ni los ocultos")
    ok("atajo" not in nombres and "atajo.mp4" not in nombres, "ni los enlaces que apuntan afuera de lo permitido")
    ok(r["arriba"] is None and r["carpeta"] == real(movies), "desde una carpeta permitida no se sube más")
    sub = s.listar(os.path.join(movies, "Sub"))
    ok(sub["arriba"] == real(movies) and [x["nombre"] for x in sub["entradas"]] == ["adentro.mp4"], "una subcarpeta: su contenido y por dónde volver")
    for nombre, ruta in (("la de al lado (privada)", privada), ("con «..»", os.path.join(movies, "..", "..", "privada")), ("la raíz", os.sep),
                         ("por el enlace", os.path.join(movies, "atajo")), ("una ruta relativa", "tel/Movies"), ("algo que no es texto", 7),
                         ("la carpeta de arriba de todas", os.path.join(TMP, "tel"))):
        r = s.listar(ruta)
        ok("error" in r, "no lista %s" % nombre, str(r)[:80])

    print("=== 3. elegir uno ===")
    for nombre, valor in (("un archivo de afuera", secreto), ("por el enlace", os.path.join(movies, "atajo.mp4")), ("con «..»", os.path.join(movies, "..", "..", "privada", "llave.mp4")),
                          ("uno de otro tipo", os.path.join(movies, "notas.txt")), ("una carpeta", movies), ("uno que no existe", os.path.join(movies, "no.mp4")),
                          ("una lista", [v1]), ("un número", 5)):
        r = s.responder(p["id"], valor)
        ok("error" in r, "no deja elegir %s" % nombre, str(r)[:70])
    ok("valor" not in caja, "y el pedido sigue esperando")
    ok("error" in s.responder(p["id"] + 7, v1), "una respuesta para otro pedido no vale")
    ok(s.responder(p["id"], v1) == {"ok": True} and respuesta(caja) == real(v1), "elegir uno bueno devuelve su ruta", str(caja.get("valor")))
    ok("error" in s.responder(p["id"], v2), "y ese pedido ya no acepta otra respuesta")

    print("=== 4. varios, carpeta, cancelar ===")
    caja = pedir_en_hilo(s, "varios", "Agregar", TIPOS)
    p = caja["pedido"]
    ok(p["carpeta"] == real(movies), "el siguiente selector abre en la carpeta donde se eligió la última vez", str(p["carpeta"]))
    ok("error" in s.responder(p["id"], []) and "error" in s.responder(p["id"], [v1, secreto]) and "error" in s.responder(p["id"], v1), "varios: ni vacío, ni con uno de afuera, ni suelto")
    ok(s.responder(p["id"], [v2, v1]) == {"ok": True} and respuesta(caja) == [real(v2), real(v1)], "varios: la lista, en el orden elegido")
    caja = pedir_en_hilo(s, "carpeta", "Carpeta de destino")
    p = caja["pedido"]
    ok([x["nombre"] for x in s.listar(movies)["entradas"]] == ["Sub"], "elegir carpeta: solo se ven carpetas")
    ok("error" in s.responder(p["id"], privada) and "error" in s.responder(p["id"], v1), "carpeta: ni una de afuera ni un archivo")
    ok(s.responder(p["id"], descargas) == {"ok": True} and respuesta(caja) == real(descargas), "carpeta: devuelve la carpeta")
    caja = pedir_en_hilo(s, "uno", "Abrir un proyecto", TODOS)
    p = caja["pedido"]
    ok(p["extensiones"] == [".moviola"] and [x["nombre"] for x in s.listar(descargas)["entradas"]] == ["carpeta.moviola", "corto.moviola"],
       "con «Proyectos» y «Todos los archivos» se ven los proyectos (y las carpetas)", str(p["extensiones"]))
    ok(selector._extensiones(("Todos los archivos (*.*)",)) is None and selector._extensiones(()) is None, "solo sin ningún tipo con nombre se ve todo")
    ok(s.responder(p["id"], None) == {"ok": True} and respuesta(caja) == "", "cancelar devuelve '' (como el selector del sistema)")
    caja = pedir_en_hilo(s, "varios", "Agregar", TIPOS)
    s.responder(caja["pedido"]["id"], None)
    ok(respuesta(caja) == [], "cancelar con «varios» devuelve la lista vacía")

    print("=== 5. guardar ===")
    caja = pedir_en_hilo(s, "guardar", "Guardar el proyecto", ("Proyectos de Moviola (*.moviola)",), carpeta=descargas, nombre="mi corto", extension=".moviola")
    p = caja["pedido"]
    ok(p["carpeta"] == real(descargas) and p["nombre"] == "mi corto" and p["extension"] == ".moviola", "llega con la carpeta, el nombre y la extensión de partida", str(p))
    for nombre, valor in (("sin nombre", {"carpeta": descargas, "nombre": "  "}), ("con una barra", {"carpeta": descargas, "nombre": "a/b"}),
                          ("que sube con «..»", {"carpeta": descargas, "nombre": "..\\..\\x"}), ("oculto", {"carpeta": descargas, "nombre": ".x"}),
                          ("en una carpeta de afuera", {"carpeta": privada, "nombre": "x"}), ("larguísimo", {"carpeta": descargas, "nombre": "x" * 300}),
                          ("que es una carpeta", {"carpeta": descargas, "nombre": "carpeta"}), ("que no es un objeto", "x")):
        r = s.responder(p["id"], valor)
        ok("error" in r, "guardar: no acepta un nombre %s" % nombre, str(r)[:70])
    r = s.responder(p["id"], {"carpeta": descargas, "nombre": "corto"})
    ok(r == {"existe": True, "nombre": "corto.moviola"} and "valor" not in caja, "si ya existe avisa y espera la confirmación", str(r))
    ok(s.responder(p["id"], {"carpeta": descargas, "nombre": "corto", "reemplazar": True}) == {"ok": True} and respuesta(caja) == real(proy),
       "confirmado, devuelve esa ruta", str(caja.get("valor")))
    caja = pedir_en_hilo(s, "guardar", "Guardar", (), carpeta=privada, nombre="x", extension=".moviola")
    ok(caja["pedido"]["carpeta"] == real(descargas), "una carpeta de partida de afuera no se usa (abre en la última)", str(caja["pedido"]["carpeta"]))
    s.responder(caja["pedido"]["id"], {"carpeta": movies, "nombre": "nuevo.MOVIOLA"})
    ok(respuesta(caja) == os.path.join(real(movies), "nuevo.MOVIOLA"), "un nombre nuevo, con la extensión ya puesta, no la repite", str(caja.get("valor")))

    print("=== 6. uno a la vez, y cerrar ===")
    primera = pedir_en_hilo(s, "uno", "Abrir", TIPOS)
    segunda = pedir_en_hilo(s, "uno", "Abrir", TIPOS)
    ok(respuesta(primera) == "" and "valor" not in segunda, "un pedido nuevo cancela al anterior")
    s.cancelar()
    ok(respuesta(segunda) == "", "cancelar() (al cerrar Moviola) suelta al que esperaba")
    caja = {}
    h = threading.Thread(target=lambda: caja.update(r=s.esperar(30), t=time.time()), daemon=True)
    t0 = time.time()
    h.start()
    time.sleep(0.3)
    s.cancelar()
    h.join(5)
    ok(caja.get("r", "sigue") is None and caja.get("t", t0 + 99) - t0 < 3, "y también a la página que esperaba un pedido (no deja un pedido colgado 20 s)")

    print("=== 7. carpetas que solo aceptan una clase de archivo (Android 11 o más nuevo) ===")
    # como las arma la app: en «Videos» (Movies) solo se pueden crear videos; en «Música», audio; en «Descargas», cualquier cosa
    musica = os.path.join(TMP, "tel", "Music")
    os.makedirs(musica)
    t = selector.SelectorEnPagina([("Videos", movies, "video"), ("Música", musica, "audio"), ("Descargas", descargas, "todo")])
    ok([selector.clase_de(x) for x in (".MP4", "mp3", ".png", ".moviola", "", ".srt")] == ["video", "audio", "imagen", "otro", "otro", "otro"], "cada extensión, su clase")
    caja = pedir_en_hilo(t, "guardar", "Guardar el proyecto", ("Proyectos de Moviola (*.moviola)",), carpeta=movies, nombre="corto", extension=".moviola")
    p = caja["pedido"]
    ok(p["carpeta"] == real(descargas), "guardar un proyecto al lado de un video de «Videos»: empieza en la primera carpeta donde sí se puede", str(p["carpeta"]))
    ok([x["nombre"] for x in t.listar()["raices"]] == ["Descargas"] and [x["nombre"] for x in t.listar(descargas)["raices"]] == ["Descargas"],
       "y solo ofrece esa", str(t.listar()["raices"]))
    r = t.responder(p["id"], {"carpeta": movies, "nombre": "corto"})
    ok(r == {"error": selector.NO_SE_PUEDE_ACA} and "valor" not in caja, "si igual se pide guardarlo en «Videos», lo dice claro y sigue abierto", str(r))
    ok(t.responder(p["id"], {"carpeta": descargas, "nombre": "nuevo corto"}) == {"ok": True} and respuesta(caja) == os.path.join(real(descargas), "nuevo corto.moviola"),
       "en «Descargas» sí", str(caja.get("valor")))
    caja = pedir_en_hilo(t, "guardar", "Guardar el audio", ("Audio (*.mp3)",), carpeta=movies, nombre="tema", extension=".mp3")
    ok(caja["pedido"]["carpeta"] == real(descargas) and [x["nombre"] for x in t.listar()["raices"]] == ["Música", "Descargas"],
       "un mp3: «Música» o «Descargas», no «Videos» (abre en la última usada, que sirve)", str(caja["pedido"]["carpeta"]))
    t.responder(caja["pedido"]["id"], None)
    respuesta(caja)
    caja = pedir_en_hilo(t, "guardar", "Guardar el video", ("Video (*.mp4)",), carpeta=movies, nombre="peli", extension=".mp4")
    ok(caja["pedido"]["carpeta"] == real(movies) and [x["nombre"] for x in t.listar()["raices"]] == ["Videos", "Descargas"], "un video: «Videos» o «Descargas»")
    t.responder(caja["pedido"]["id"], None)
    respuesta(caja)
    caja = pedir_en_hilo(t, "uno", "Abrir", TIPOS)
    ok([x["nombre"] for x in t.listar()["raices"]] == ["Videos", "Música", "Descargas"], "para ABRIR no hay restricción: se ofrecen todas")
    t.responder(caja["pedido"]["id"], None)
    respuesta(caja)
    caja = pedir_en_hilo(s, "guardar", "Guardar el proyecto", (), carpeta=movies, nombre="x", extension=".moviola")
    ok(caja["pedido"]["carpeta"] == real(movies) and len(s.listar()["raices"]) == 2, "sin clases declaradas (una PC) no cambia nada: cualquier carpeta sirve")
    s.responder(caja["pedido"]["id"], None)
    respuesta(caja)

    print("=== 8. traer un archivo de afuera («Buscar en otra app…») ===")
    def entrega(valor, espera=0.3):
        """Hace de la app: abre «el selector de Android» y, un rato después, entrega lo que se eligió."""
        def lanzar():
            threading.Timer(espera, lambda: s.traido(*(valor if isinstance(valor, list) else [valor]))).start()
            return True
        return lanzar

    r = s.traer(entrega(v1))
    ok(r == {"ruta": real(v1), "nombre": "viaje 2.mp4", "carpeta": real(movies), "clase": "video"}, "lo que entrega la app llega con su ruta, su carpeta y su clase", str(r))
    ok(s.traer(entrega("")) == {"cancelado": True}, "si no se eligió nada, «cancelado»")
    r = s.traer(entrega([v1, v2]))
    ok(r.get("rutas") == [real(v1), real(v2)] and r.get("ruta") == real(v1) and "faltan" not in r, "si se eligen varios, llegan todos", str(r))
    r = s.traer(entrega([v1, "", secreto]))
    ok(r.get("rutas") == [real(v1)] and r.get("faltan") is True, "de varios, los que no sirven se descartan y se avisa", str(r))
    ok("error" in s.traer(entrega(["", ""])), "si no sirvió ninguno de los varios, error")
    r = [s.traer(entrega(x)) for x in (secreto, os.path.join(movies, "..", "..", "privada", "llave.mp4"), movies, os.path.join(movies, "no-esta.mp4"), "viaje 2.mp4")]
    ok(all("error" in x and "ruta" not in x for x in r), "si la app entrega algo de afuera de las carpetas permitidas (o una carpeta, o nada que exista), error", str(r)[:120])
    ok("error" in s.traer(lambda: False) and "error" in s.traer(lambda: 1 / 0), "si el selector de Android no se pudo abrir, error (sin quedarse esperando)")
    t0 = time.time()
    ok(s.traer(lambda: True, espera=0.4) == {"cancelado": True} and time.time() - t0 < 3, "si la app nunca contesta, se da por cancelado al pasar el tiempo")
    s.traido(v1)                                     # una respuesta que llega tarde, sin nadie esperando
    ok(s.traer(entrega("")) == {"cancelado": True}, "una respuesta que llegó tarde no se le entrega al pedido siguiente")

    print("=== 9. por la API ===")
    import app
    from api import base
    api = app.API()
    srv = app.crear_servidor(api)

    def llamar(nombre, *args, espera=60):
        c = http.client.HTTPConnection("127.0.0.1", srv.puerto, timeout=espera)
        cuerpo = json.dumps(list(args)).encode()
        c.putrequest("POST", "/%s/api/%s" % (srv.token, nombre), skip_host=True)
        for k, v in {"Host": "127.0.0.1:%d" % srv.puerto, "Content-Type": "application/json", "Content-Length": str(len(cuerpo))}.items():
            c.putheader(k, v)
        c.endheaders(cuerpo)
        r = c.getresponse()
        d = r.read()
        c.close()
        return json.loads(d) if d[:1] in b"{[" else {"http": r.status}

    try:
        ok(llamar("selector_esperar") == {"activo": False} and "error" in llamar("selector_listar", movies) and "error" in llamar("selector_responder", 1, v1)
           and "error" in llamar("selector_traer"), "en una PC (sin selector de la página) contestan que no hay, enseguida")
        base.SELECTOR = s
        caja = {}
        h = threading.Thread(target=lambda: caja.update(r=llamar("elegir_archivo")), daemon=True)
        h.start()
        r = llamar("selector_esperar")
        p = r.get("pedido") or {}
        ok(r.get("activo") is True and p.get("modo") == "uno" and str(p.get("titulo")).startswith("Abrir"), "«Abrir» deja el pedido y la página lo recibe", str(p)[:120])
        ok("viaje 2.mp4" in [x["nombre"] for x in llamar("selector_listar", movies).get("entradas", [])], "lista por la API")
        ok("traer" not in llamar("selector_listar", movies) and "error" in llamar("selector_traer"), "en una PC no se ofrece «Buscar en otra app…», y pedirlo da error")
        selector.buscar_afuera = entrega(v2)
        try:
            ok(llamar("selector_listar", movies).get("traer") is True and llamar("selector_traer").get("ruta") == real(v2),
               "donde la app puede abrir el selector de Android se ofrece, y lo elegido llega por la API")
        finally:
            selector.buscar_afuera = None
        ok("error" in llamar("selector_listar", privada) and "error" in llamar("selector_responder", p.get("id"), secreto), "tampoco por la API sale de lo permitido")
        ok("error" in llamar("selector_responder", "1", v1) and "error" in llamar("selector_responder", True, v1) and "error" in llamar("selector_responder"),
           "un pedido mal armado: error claro")
        ok(llamar("selector_responder", p.get("id"), v1) == {"ok": True}, "elegir por la API")
        h.join(10)
        ok(caja.get("r") == {"ruta": real(v1)}, "y «Abrir» devuelve la ruta elegida, igual que con el selector del sistema", str(caja.get("r")))
        h = threading.Thread(target=lambda: caja.update(c=llamar("elegir_carpeta")), daemon=True)
        h.start()
        p = llamar("selector_esperar").get("pedido") or {}
        llamar("selector_responder", p.get("id"), None)
        h.join(10)
        ok(p.get("modo") == "carpeta" and "ruta" not in (caja.get("c") or {"ruta": 1}), "«Elegir carpeta» y cancelar: no devuelve ninguna ruta", str(caja.get("c")))
        t0 = time.time()
        vieja, selector.ESPERA_PAGINA = selector.ESPERA_PAGINA, 0.3
        try:
            s2 = selector.SelectorEnPagina([("Videos", movies)])
            base.SELECTOR = s2
            r = {"activo": True, "pedido": s2.esperar(selector.ESPERA_PAGINA)}
        finally:
            selector.ESPERA_PAGINA = vieja
        ok(r == {"activo": True, "pedido": None} and time.time() - t0 < 5, "sin pedidos, esperar vuelve con «nada» (la página vuelve a preguntar)")
    finally:
        base.SELECTOR = None
        s.cancelar()
        api.cerrar()

    seccion_pc()
    seccion_nube()
    seccion_montajes()

    print()
    if FALLAS:
        print("FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS)))
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
