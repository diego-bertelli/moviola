# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Arrastrar un archivo a la ventana, en Linux (app._arrastre_gtk, api/medios.py: rutas_soltadas, y el «drop» de las dos páginas).

En la ventana de GTK pywebview no puede registrar el evento «drop» (lo arma con eval() y la política de la página lo rechaza),
y GTK WebKit le avisa a la página que soltaron algo pero no le entrega el archivo, ni su nombre. Por eso lo que se arrastra y
el momento en que se suelta se anotan del lado de GTK, y la página pide la ruta cuando recibe el «drop». Se verifica:

  1. que de lo que entrega GTK (direcciones file://, o texto) salgan las rutas, y solo las de archivos de esta computadora;
  2. que rutas_soltadas conteste solo lo que se acaba de soltar, una vez; que sin ventana conteste enseguida; que un arrastre
     que salió sin soltar no se mezcle con el siguiente; y que no reviente con datos raros;
  3. en la ventana REAL de Linux: que las señales de GTK queden conectadas; que soltar un archivo lo abra; que soltar en
     «Archivos» lo sume; que en el modo Fotos la foto se abra en Fotos (antes la ventana entera navegaba al archivo); que
     siga andando después de recargar la página; y que, si la ruta no se sabe, el aviso no hable del navegador.

Lo que NO hace: mover el mouse. El arrastre de verdad lo entrega el servidor gráfico; acá se llama a las funciones que GTK
llama (con un dato de mentira) y la página recibe un «drop» armado a mano, sin archivos, como el de GTK WebKit. En Windows el
arrastre lo registra pywebview por su cuenta y la parte 3 no corre.

Uso:  python -I pruebas/prueba_arrastre_app.py
"""

import json
import os
import shutil
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
os.environ.setdefault("MOVIOLA_IDIOMA", "es-AR")
TMP = tempfile.mkdtemp(prefix="prueba-arrastre-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402

fallos = []
NO_PUDE = "No pude leer la ruta del archivo soltado. Usá el botón Abrir."
NAVEGADOR = "Desde el navegador no puedo leer la ruta de un archivo soltado. Usá el botón Abrir."


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def js(w, expresion):
    r = w.evaluate_js("JSON.stringify((() => { return " + expresion + "; })())")
    return json.loads(r) if r else None


def esperar(w, condicion, tiempo=30.0, paso=0.2):
    t0 = time.time()
    while time.time() - t0 < tiempo:
        try:
            if js(w, condicion):
                return True
        except Exception:
            pass
        time.sleep(paso)
    return False


class Dato:
    """Lo que GTK le pasa a «drag-data-received»: una lista de direcciones o un texto, según el programa de origen."""
    def __init__(self, uris=None, texto=None):
        self.uris, self.texto = uris or [], texto

    def get_uris(self):
        return self.uris

    def get_text(self):
        return self.texto


def soltar_en(w, donde, nombres=()):
    """Un «drop» armado a mano sobre `donde` (una expresión de la página). Sin nombres, como llega en GTK WebKit: la página se
    entera de que soltaron algo y nada más."""
    w.evaluate_js("(() => { const e = new Event('drop', {bubbles: true, cancelable: true});"
                  " Object.defineProperty(e, 'dataTransfer', {value: {types: ['text/uri-list'], files: " + json.dumps([{"name": n} for n in nombres]) + "}});"
                  " (" + donde + ").dispatchEvent(e); })()")


def gtk_suelta(estado, dato):
    """Lo que GTK le avisa a la ventana en un arrastre que termina soltando: los datos, que salió y que soltó."""
    estado["datos"](None, None, 0, 0, dato, 0, 0)
    estado["salio"](None, None, 0)
    estado["solto"](None, None, 0, 0, 0)


AVISOS = "[...document.querySelectorAll('.aviso')].filter(e => e.offsetParent !== null).map(e => e.textContent)"


def parte_1(rutas):
    print("=== 1. de lo que entrega GTK a las rutas ===")
    r = app.rutas_de_arrastre
    if os.name == "nt":
        ok(r(None, None) == [] and r([], "") == [], "sin datos, nada (en Windows las rutas de GTK no se usan)")
        return
    from urllib.parse import quote
    raro = rutas["raro"]
    ok(r(["file://" + quote(raro)], None) == [raro], "una dirección file:// con espacios, eñe y acento", quote(raro)[-40:])
    ok(r(["file://localhost" + quote(rutas["a"])], None) == [rutas["a"]], "file://localhost/… es esta computadora")
    ok(r(["file://otra-pc" + quote(rutas["a"])], None) == [], "file://otra-pc/… no: es de otra máquina")
    ok(r([], rutas["a"] + "\n" + rutas["b"] + "\n") == [rutas["a"], rutas["b"]], "texto con una ruta por renglón")
    ok(r(None, "file://" + quote(rutas["a"]) + "\r\n") == [rutas["a"]], "texto con una dirección y fin de línea de Windows")
    ok(r(["file://" + quote(rutas["a"])], rutas["a"]) == [rutas["a"]], "lo mismo por los dos caminos: una sola vez")
    ok(r(["https://ejemplo.com/video.mp4", "ftp://x/y", "trash:///a"], "hola\nvideo.mp4") == [], "ni direcciones de internet ni texto suelto")
    ok(r(["file://" + quote(os.path.join(TMP, "no-existe.mp4"))], os.path.join(TMP, "tampoco.mp4")) == [], "un archivo que no existe, no")
    ok(r(["file://" + quote(TMP)], TMP) == [], "una carpeta, no")
    ok(r(None, None) == [] and r([], "") == [], "sin datos, nada")


def parte_2(api, rutas):
    print("=== 2. rutas_soltadas ===")
    ok("rutas_soltadas" in api.metodos() and "anotar_arrastre" not in api.metodos(), "la página puede pedir las rutas, no anotarlas")

    def soltar(*lista):
        api.anotar_arrastre("datos", list(lista))
        api.anotar_arrastre("salio")
        api.anotar_arrastre("solto")

    soltar(rutas["a"])
    t0 = time.time()
    r = api.rutas_soltadas([])
    ok(r == {"error": NAVEGADOR, "ventana": False} and time.time() - t0 < 0.5,
       "sin una ventana que anote (el navegador, Windows, el teléfono): contesta enseguida que no, aunque haya algo anotado", "%.2f s" % (time.time() - t0))
    api._arrastre = True                    # lo que deja app._arrastre_gtk
    ok(api.rutas_soltadas([]) == {"rutas": [rutas["a"]]}, "con ventana: contesta lo que se soltó, sin pedir el nombre")
    t0 = time.time()
    r = api.rutas_soltadas([])
    ok(r == {"error": NO_PUDE, "ventana": True} and 1 < time.time() - t0 < 4, "una sola vez: después espera un momento y avisa", "%.1f s" % (time.time() - t0))
    ok(api.rutas_soltadas() == {"error": NO_PUDE, "ventana": True}, "(sin argumentos, igual)")
    soltar(rutas["a"])
    for raro in ("a.mp4", [1], [""], ["x" * 300], ["a.mp4"] * 65, {"a": 1}, [["a.mp4"]], 7):
        r = api.rutas_soltadas(raro)
        ok(isinstance(r, dict) and r.get("error") == NO_PUDE, "datos raros: el aviso", repr(raro)[:30])
    ok(api.rutas_soltadas([]) == {"rutas": [rutas["a"]]}, "(y lo soltado sigue ahí para el pedido bueno)")

    soltar(rutas["a"], rutas["b"], rutas["raro"])
    r = api.rutas_soltadas([os.path.basename(rutas["raro"]), "a.mp4"])
    ok(r == {"rutas": [rutas["raro"], rutas["a"]]}, "con nombres: solo esos, en el orden pedido", str(r)[:80])
    soltar(rutas["a"])
    ok(api.rutas_soltadas(["../a.mp4"]).get("error") == NO_PUDE, "solo por el nombre: con carpetas, no")
    soltar(rutas["a"])
    ok(api.rutas_soltadas([rutas["a"]]).get("error") == NO_PUDE, "ni con la ruta entera")

    api.anotar_arrastre("datos", [rutas["a"]])
    ok(api.rutas_soltadas([]).get("error") == NO_PUDE, "lo que se arrastra sobre la ventana pero todavía no se soltó, no se contesta")
    api.anotar_arrastre("salio")                               # ese arrastre se fue sin soltar
    soltar(rutas["b"])
    ok(api.rutas_soltadas([]) == {"rutas": [rutas["b"]]}, "un arrastre que salió sin soltar no se mezcla con el siguiente")

    api.anotar_arrastre("salio")                               # hay programas que mandan los datos recién al soltar
    api.anotar_arrastre("solto")
    api.anotar_arrastre("datos", [rutas["raro"]])
    ok(api.rutas_soltadas([]) == {"rutas": [rutas["raro"]]}, "si los datos llegan justo después de soltar, también")

    soltar(rutas["a"])
    with api._lock_soltados:
        api._arrastrado["solto"] -= 11                         # como si hubiera pasado un rato
    ok(api.rutas_soltadas([]).get("error") == NO_PUDE, "lo que se soltó hace más de diez segundos ya no se contesta")
    soltar(rutas["b"])
    ok(api.rutas_soltadas([]) == {"rutas": [rutas["b"]]}, "(y no se le suma a lo que venga después)")

    borrado = shutil.copy(rutas["a"], os.path.join(TMP, "se-va.mp4"))
    soltar(borrado)
    os.remove(borrado)
    ok(api.rutas_soltadas([]).get("error") == NO_PUDE, "un archivo que ya no está no se contesta")
    api.anotar_arrastre("datos", [os.path.join(TMP, "x%d.mp4" % i) for i in range(200)])
    ok(len(api._arrastrado["rutas"]) <= 64, "lo anotado no crece sin fin", len(api._arrastrado["rutas"]))
    api.anotar_arrastre("salio")
    api.anotar_arrastre("datos", [])
    api._arrastre = False


def correr(w, api, rutas):
    try:
        _correr(w, api, rutas)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, api, rutas):
    from urllib.parse import quote
    time.sleep(3)
    print("=== 3. la ventana de Linux ===")
    ok(not api._arrastre and js(w, "!window.__soltarEnPython"), "antes de enganchar, nadie anota lo que se suelta")
    soltar_en(w, "window")
    ok(esperar(w, AVISOS + ".some(t => t.includes('Desde el navegador'))", 6), "así, soltar avisa que desde el navegador no se puede")
    w.evaluate_js("limpiarAvisos()")

    estado = app._arrastre_gtk(api, w)
    t0 = time.time()
    while not estado["conexiones"] and time.time() - t0 < 10:
        time.sleep(0.1)
    ok(len(estado["conexiones"]) == 3 and all(estado["vista"].handler_is_connected(c) for c in estado["conexiones"]),
       "la ventana queda escuchando qué se arrastra, si sale y cuándo se suelta (tres señales de GTK)")
    ok(api._arrastre is True, "y la API sabe que hay una ventana anotando")
    ok(js(w, "!window.__soltarEnPython"), "(sin el camino de Windows)")

    raro = rutas["raro"]
    gtk_suelta(estado, Dato(uris=["file://" + quote(raro)]))
    soltar_en(w, "window")
    ok(esperar(w, "!!S.proy && S.ruta === " + json.dumps(raro)), "soltar un video lo abre (nombre con espacios, eñe y acento)", str(js(w, "S.ruta")))
    ok(js(w, AVISOS) == [], "sin avisos", str(js(w, AVISOS)))

    gtk_suelta(estado, Dato(texto=rutas["a"] + "\n" + rutas["foto"]))
    antes = js(w, "S.proy.pistas.reduce((n, p) => n + p.clips.length, 0)")
    medios = js(w, "Object.keys(S.proy.fuentes).length")
    soltar_en(w, "document.getElementById('sec-medios')")
    ok(esperar(w, "Object.keys(S.proy.fuentes).length === %d" % (medios + 2)), "soltar un video y una foto en «Archivos» los suma al panel",
       str(js(w, "Object.keys(S.proy.fuentes).length")))
    ok(js(w, "S.ruta === " + json.dumps(raro)) and js(w, "S.proy.pistas.reduce((n, p) => n + p.clips.length, 0)") == antes,
       "sin abrir otro proyecto ni tocar la línea de tiempo")

    # recargar la página (pasa al cambiar de idioma) no desengancha nada: no hay ninguna marca en la página que se pierda
    w.evaluate_js("location.reload()")
    time.sleep(1.5)
    ok(esperar(w, "typeof S === 'object' && !!S.proy && typeof rutasSoltadas === 'function'", 40), "(se recarga la página: retoma el proyecto)")
    gtk_suelta(estado, Dato(uris=["file://" + quote(rutas["b"])]))
    soltar_en(w, "window", ["b.mp4"])                    # con nombre, como en los navegadores que sí lo dan
    if esperar(w, "!!document.querySelector('dialog[open] #conf-descartar')", 8):       # «Hay cambios sin guardar»: se sumaron archivos
        w.evaluate_js("document.getElementById('conf-descartar').click()")
    ok(esperar(w, "!!S.proy && S.ruta === " + json.dumps(rutas["b"])), "después de recargar la página, soltar otro video lo abre igual", str(js(w, "S.ruta")))

    w.evaluate_js("limpiarAvisos()")
    soltar_en(w, "window")
    ok(esperar(w, AVISOS + ".some(t => t.includes(" + json.dumps(NO_PUDE) + "))", 8), "si la ruta no se sabe, avisa y manda a «Abrir»")
    ok(not js(w, AVISOS + ".some(t => t.includes('navegador'))"), "y con ventana no habla del navegador")
    ok(js(w, "S.ruta === " + json.dumps(rutas["b"])), "sin soltar lo que estaba abierto")
    w.evaluate_js("limpiarAvisos()")
    soltar_en(w, "document.getElementById('sec-medios')")
    ok(esperar(w, AVISOS + ".some(t => t.includes('Agregar videos o fotos'))", 8), "en «Archivos», lo mismo: manda a «Agregar videos o fotos…»")

    if not api.hay_modo_fotos().get("hay"):
        print("  --    esta copia no trae el modo Fotos: no se prueba soltar ahí")
        return
    FOTOS = "document.querySelector('iframe').contentWindow"
    w.evaluate_js("window.Modo.poner('fotos')")
    ok(esperar(w, "!!document.querySelector('iframe') && !!" + FOTOS + ".Fotos && " + FOTOS + ".document.readyState === 'complete'", 40),
       "(se pasa al modo Fotos)")
    time.sleep(1)
    frenado = js(w, "(() => { const e = new Event('dragover', {bubbles: true, cancelable: true});"
                    " Object.defineProperty(e, 'dataTransfer', {value: {types: ['text/uri-list', 'text/html'], files: []}});"
                    " " + FOTOS + ".dispatchEvent(e); return e.defaultPrevented; })()")
    ok(frenado is True, "en Fotos, un archivo que llega como dirección (sin «Files») se acepta: si no, la ventana navegaba al archivo")
    gtk_suelta(estado, Dato(uris=["file://" + quote(rutas["foto"])]))
    soltar_en(w, FOTOS)
    ok(esperar(w, FOTOS + ".Fotos.estado().hay === true && " + FOTOS + ".Fotos.estado().nombre.includes('foto')", 30),
       "soltar una foto en el modo Fotos la abre en Fotos", str(js(w, FOTOS + ".Fotos.estado()")))
    ok(js(w, "window.Modo.actual()") == "fotos" and js(w, "location.pathname.endsWith('index.html') || location.pathname.endsWith('/')"),
       "y la ventana sigue siendo Moviola")
    soltar_en(w, FOTOS)
    ok(esperar(w, "(() => { const a = " + FOTOS + ".document.getElementById('aviso'); return !a.hidden && a.textContent.includes('No pude leer la ruta'); })()", 8),
       "en Fotos, si la ruta no se sabe, avisa")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    rutas = {"a": ex.crear_fuente(os.path.join(TMP, "a.mp4"), dur=2), "b": ex.crear_fuente(os.path.join(TMP, "b.mp4"), dur=2)}
    rutas["raro"] = shutil.copy(rutas["b"], os.path.join(TMP, "mi video del ñandú á.mp4"))
    rutas["foto"] = os.path.join(TMP, "foto.png")
    ex.ffmpeg("-f", "lavfi", "-i", "color=c=teal:s=320x240", "-frames:v", "1", rutas["foto"])
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    try:
        parte_1(rutas)
        parte_2(api, rutas)
        if os.name == "nt":
            print("=== 3. la ventana de Linux ===")
            print("  --    en Windows el arrastre lo registra pywebview con los eventos de la página: esta parte no corre")
        else:
            import webview
            srv = app.crear_servidor(api)
            webview.create_window("prueba", srv.url_inicio(), width=1400, height=900)
            webview.start(correr, (webview.windows[0], api, rutas))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
