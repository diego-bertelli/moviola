# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El selector de archivos de la página (web/selector.js), en la ventana real: el que se usa en Android.

Uso:  python -I pruebas/prueba_selector_app.py

Con el selector de la página activado (como lo activa android/python/arranque.py) y un «teléfono» de mentira (Movies,
Download), se hace con clics lo que haría una persona: abrir un video recorriendo carpetas, sumar dos archivos a la vez,
guardar el proyecto (y pisarlo), elegir la carpeta de la exportación con el diálogo de exportar abierto, cancelar; y en
tamaño de celular se mide que el selector entra en la pantalla y que cada renglón se puede tocar con el dedo.
"""

import json
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
TMP = tempfile.mkdtemp(prefix="prueba-selector-app-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
from api import base, selector  # noqa: E402
import prueba_exportar as ex  # noqa: E402

fallos = []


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


ABIERTO = "document.getElementById('dlg-selector').open"
FILAS = "[...document.querySelectorAll('#sel-lista .sel__fila')].map((b) => b.querySelector('.sel__nombre-fila').textContent)"
RAICES = "[...document.querySelectorAll('#sel-raices button')].map((b) => b.textContent)"


def clic(w, ident):
    w.evaluate_js("document.getElementById(%s).click()" % json.dumps(ident))


def tocar_fila(w, nombre):
    """Clic en el renglón con ese nombre; False si no está."""
    return js(w, "(() => { const b = [...document.querySelectorAll('#sel-lista .sel__fila')].find((x) => x.querySelector('.sel__nombre-fila').textContent === %s);"
                 " if (!b) return false; b.click(); return true; })()" % json.dumps(nombre))


def filas_son(w, esperadas, tiempo=10):
    como_js = json.dumps(esperadas, separators=(",", ":"), ensure_ascii=False)          # igual que JSON.stringify
    return esperar(w, "JSON.stringify(%s) === %s" % (FILAS, json.dumps(como_js)), tiempo)


def correr(w, tel):
    try:
        _correr(w, tel)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, tel):
    movies, descargas = os.path.join(tel, "Movies"), os.path.join(tel, "Download")
    real = os.path.realpath
    ok(esperar(w, "typeof sel === 'object' && !!document.getElementById('btn-abrir')", 30), "carga la página con el selector")
    time.sleep(1.5)
    ok(js(w, ABIERTO) is False, "sin que nadie pida un archivo, el selector no se muestra")

    print("=== 1. abrir un video recorriendo carpetas ===")
    clic(w, "btn-abrir")
    ok(esperar(w, ABIERTO, 10), "«Abrir» muestra el selector de la página")
    ok(js(w, "document.getElementById('sel-titulo').textContent").startswith("Abrir"), "con su título", js(w, "document.getElementById('sel-titulo').textContent"))
    ok(js(w, RAICES) == ["Videos", "Descargas"] and filas_son(w, ["Videos", "Descargas"]), "empieza por las carpetas del teléfono", str(js(w, FILAS)))
    ok(js(w, "document.getElementById('sel-arriba').disabled && document.getElementById('sel-aceptar').hidden"), "ahí no hay «carpeta de arriba», y para un solo archivo no hace falta botón (se toca el archivo)")
    tocar_fila(w, "Videos")
    ok(filas_son(w, ["Viaje", "clip 2.mp4", "clip 10.mp4"]), "Videos: la carpeta primero y los videos en orden", str(js(w, FILAS)))
    ok("MB" in js(w, "document.querySelector('#sel-lista .sel__peso').textContent") or "KB" in js(w, "document.querySelector('#sel-lista .sel__peso').textContent"), "cada archivo con su tamaño")
    tocar_fila(w, "Viaje")
    ok(filas_son(w, ["playa.mp4"]) and js(w, "document.getElementById('sel-carpeta').textContent") == "Viaje", "entra a una subcarpeta y dice dónde está", js(w, "document.getElementById('sel-carpeta').textContent"))
    clic(w, "sel-arriba")
    ok(filas_son(w, ["Viaje", "clip 2.mp4", "clip 10.mp4"]), "«Carpeta de arriba» vuelve")
    clic(w, "sel-arriba")
    ok(filas_son(w, ["Videos", "Descargas"]), "y desde una carpeta del teléfono, al punto de partida")
    tocar_fila(w, "Descargas")
    ok(filas_son(w, ["tema.mp3"]), "Descargas: solo lo que se puede abrir (el .txt no aparece)", str(js(w, FILAS)))
    w.evaluate_js("[...document.querySelectorAll('#sel-raices button')][0].click()")
    ok(filas_son(w, ["Viaje", "clip 2.mp4", "clip 10.mp4"]), "los botones de arriba saltan de una carpeta del teléfono a otra")
    tocar_fila(w, "clip 2.mp4")
    ok(esperar(w, "!" + ABIERTO, 10), "tocar un video cierra el selector")
    ok(esperar(w, "S.proy && S.ruta && document.getElementById('cargando').hidden", 40), "y el video se abre")
    ok(js(w, "S.ruta") == real(os.path.join(movies, "clip 2.mp4")), "es el que se eligió", str(js(w, "S.ruta")))

    print("=== 2. sumar dos archivos a la vez ===")
    antes = js(w, "Object.keys(S.proy.fuentes).length")
    clic(w, "btn-agregar-videos")
    ok(esperar(w, ABIERTO, 10), "«Agregar videos» muestra el selector")
    ok(filas_son(w, ["Viaje", "clip 2.mp4", "clip 10.mp4"]), "abre en la carpeta donde se eligió la última vez", str(js(w, FILAS)))
    ok(js(w, "!document.getElementById('sel-aceptar').hidden && document.getElementById('sel-aceptar').disabled"), "para varios hay botón «Abrir», apagado hasta elegir")
    tocar_fila(w, "clip 10.mp4")
    tocar_fila(w, "clip 2.mp4")
    tocar_fila(w, "clip 2.mp4")          # se arrepiente de uno
    ok(js(w, "[...document.querySelectorAll('#sel-lista .sel__fila[aria-pressed=\"true\"]')].length") == 1, "tocar marca y volver a tocar desmarca")
    CUANTOS = "document.getElementById('sel-cuantos').textContent"
    tocar_fila(w, "Viaje")
    ok(filas_son(w, ["playa.mp4"]) and js(w, "!document.getElementById('sel-aceptar').disabled") and esperar(w, CUANTOS + " === '1 elegido'", 5),
       "al cambiar de carpeta lo elegido sigue elegido, y se dice cuántos son", str(js(w, CUANTOS)))
    tocar_fila(w, "playa.mp4")
    ok(esperar(w, CUANTOS + " === '2 elegidos'", 5), "uno más de otra carpeta: 2 elegidos", str(js(w, CUANTOS)))
    clic(w, "sel-arriba")
    ok(filas_son(w, ["Viaje", "clip 2.mp4", "clip 10.mp4"]) and js(w, "[...document.querySelectorAll('#sel-lista .sel__fila[aria-pressed=\\\"true\\\"]')].length") == 1,
       "y al volver, el elegido aparece marcado")
    clic(w, "sel-aceptar")
    ok(esperar(w, "!" + ABIERTO, 10), "«Abrir» cierra el selector")
    ok(esperar(w, "Object.keys(S.proy.fuentes).length === %d" % (antes + 2), 30), "y suma lo elegido en las dos carpetas",
       str(js(w, "Object.keys(S.proy.fuentes).length")))

    print("=== 3. guardar el proyecto ===")
    clic(w, "btn-guardar-como")
    ok(esperar(w, ABIERTO, 10), "«Guardar como» muestra el selector")
    ok(js(w, "!document.getElementById('sel-nombre-campo').hidden && document.getElementById('sel-nombre').value.length > 0"), "con el nombre propuesto", js(w, "document.getElementById('sel-nombre').value"))
    w.evaluate_js("[...document.querySelectorAll('#sel-raices button')][1].click()")
    ok(filas_son(w, []), "en Descargas todavía no hay proyectos (el mp3 y el txt no se muestran al guardar un proyecto)", str(js(w, FILAS)))
    w.evaluate_js("(() => { const i = document.getElementById('sel-nombre'); i.value = 'mi corto'; i.dispatchEvent(new Event('input', {bubbles: true})); })()")
    clic(w, "sel-aceptar")
    proyecto = os.path.join(descargas, "mi corto.moviola")
    ok(esperar(w, "!" + ABIERTO, 10) and os.path.isfile(proyecto), "guarda mi corto.moviola en la carpeta elegida", str(os.listdir(descargas)))
    clic(w, "btn-guardar-como")
    esperar(w, ABIERTO, 10)
    ok(filas_son(w, ["mi corto.moviola"]), "al guardar de nuevo se ven los proyectos que ya hay ahí", str(js(w, FILAS)))
    tocar_fila(w, "mi corto.moviola")
    ok(js(w, "document.getElementById('sel-nombre').value") == "mi corto.moviola", "tocar uno pone su nombre")
    clic(w, "sel-aceptar")
    ok(esperar(w, "!document.getElementById('sel-error').hidden && document.getElementById('sel-aceptar').textContent === 'Reemplazar'", 10) and js(w, ABIERTO),
       "si ya existe, avisa y el botón pasa a «Reemplazar»", js(w, "document.getElementById('sel-error').textContent"))
    tam = os.path.getmtime(proyecto)
    time.sleep(1.1)
    clic(w, "sel-aceptar")
    ok(esperar(w, "!" + ABIERTO, 10) and os.path.getmtime(proyecto) > tam, "confirmado, lo pisa")

    print("=== 4. la carpeta de la exportación, con otro diálogo abierto ===")
    clic(w, "btn-exportar")
    ok(esperar(w, "document.getElementById('dlg-exportar').open", 15), "se abre «Exportar»")
    time.sleep(0.8)
    clic(w, "exp-cambiar")
    ok(esperar(w, ABIERTO, 10), "«Cambiar…» muestra el selector encima")
    ok(js(w, "document.getElementById('sel-aceptar').textContent") == "Elegir esta carpeta", "con el botón «Elegir esta carpeta»")
    w.evaluate_js("[...document.querySelectorAll('#sel-raices button')][0].click()")
    ok(filas_son(w, ["Viaje"]), "para elegir carpeta solo se ven carpetas", str(js(w, FILAS)))
    tocar_fila(w, "Viaje")
    ok(filas_son(w, []) and js(w, "!document.getElementById('sel-vacia').hidden"), "una carpeta sin subcarpetas dice que está vacía")
    clic(w, "sel-aceptar")
    ok(esperar(w, "!" + ABIERTO + " && document.getElementById('exp-carpeta').textContent.includes('Viaje')", 10), "y «Exportar» queda con la carpeta elegida",
       js(w, "document.getElementById('exp-carpeta').textContent"))
    ok(js(w, "document.getElementById('dlg-exportar').open"), "«Exportar» sigue abierto")

    print("=== 5. cancelar, y en tamaño de celular ===")
    clic(w, "exp-cambiar")
    esperar(w, ABIERTO, 10)
    w.resize(390, 844)
    time.sleep(1.2)
    m = js(w, """(() => { const r = (n) => { const b = n.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]; };
        return {iw: window.innerWidth, ih: window.innerHeight, sw: document.documentElement.scrollWidth, dlg: r(document.getElementById('dlg-selector')),
                cancelar: r(document.getElementById('sel-cancelar')), aceptar: r(document.getElementById('sel-aceptar')),
                fila: (document.querySelector('#sel-lista .sel__fila') || document.getElementById('sel-arriba')).getBoundingClientRect().height,
                raiz: r(document.querySelector('#sel-raices button'))}; })()""")
    ok(m["dlg"][0] >= 0 and m["dlg"][2] <= m["iw"] + 1 and m["dlg"][3] <= m["ih"] + 1 and m["sw"] <= m["iw"] + 1, "en 390 x 844 el selector entra entero en la pantalla", str(m["dlg"]))
    ok(m["cancelar"][3] <= m["ih"] and m["aceptar"][2] <= m["iw"] and m["aceptar"][3] - m["aceptar"][1] >= 44, "los botones de abajo se ven y se pueden tocar (44 px o más de alto)", str(m["aceptar"]))
    clic(w, "sel-arriba")
    time.sleep(0.6)
    alto = js(w, "document.querySelector('#sel-lista .sel__fila').getBoundingClientRect().height")
    ok(alto >= 48, "cada renglón mide 48 px o más (se toca con el dedo)", str(alto))
    clic(w, "sel-cancelar")
    ok(esperar(w, "!" + ABIERTO, 10) and js(w, "document.getElementById('exp-carpeta').textContent.includes('Viaje')"), "«Cancelar» cierra y no cambia nada")
    avisos = js(w, "document.getElementById('avisos').textContent.trim()")
    ok("No pude" not in avisos and "selector" not in avisos, "sin ningún aviso de error", avisos)
    w.resize(1280, 800)


def main():
    tel = os.path.join(TMP, "tel")
    for carpeta in ("Movies/Viaje", "Download"):
        os.makedirs(os.path.join(tel, carpeta))
    ex.crear_fuente(os.path.join(tel, "Movies", "clip 2.mp4"), dur=4)
    ex.crear_fuente(os.path.join(tel, "Movies", "clip 10.mp4"), dur=3)
    ex.crear_fuente(os.path.join(tel, "Movies", "Viaje", "playa.mp4"), dur=3)
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=3", "-c:a", "libmp3lame", os.path.join(tel, "Download", "tema.mp3"))
    with open(os.path.join(tel, "Download", "notas.txt"), "w") as f:
        f.write("no es un video")
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    base.SELECTOR = selector.SelectorEnPagina([("Videos", os.path.join(tel, "Movies")), ("Descargas", os.path.join(tel, "Download"))])
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1280, height=800)
        webview.start(correr, (webview.windows[0], tel))
    finally:
        base.SELECTOR.cancelar()
        base.SELECTOR = None
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
