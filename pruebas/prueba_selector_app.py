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
from ventana_css import poner  # noqa: E402

fallos = []
api_en_prueba = []            # la API que corre la ventana, para tocar el ajuste del selector desde acá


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
    # Mientras el selector lee una carpeta (sel.ocupado) la página no atiende «Cancelar» ni «Aceptar»: un clic en ese instante se
    # pierde, y el selector queda abierto con un pedido que después el motor da por cerrado («Ese selector ya se cerró»). Una
    # persona vuelve a tocar; la prueba espera a que termine de leer.
    if ident in ("sel-cancelar", "sel-aceptar"):
        esperar(w, "!sel.ocupado", 10)
    w.evaluate_js("document.getElementById(%s).click()" % json.dumps(ident))


def tocar_fila(w, nombre):
    """Clic en el renglón con ese nombre; False si no está."""
    return js(w, "(() => { const b = [...document.querySelectorAll('#sel-lista .sel__fila')].find((x) => x.querySelector('.sel__nombre-fila').textContent === %s);"
                 " if (!b) return false; b.click(); return true; })()" % json.dumps(nombre))


def tecla(w, tecla_, **mods):
    """Una tecla sobre lo que tenga el foco (como si se apretara)."""
    js(w, "document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {key: %s, bubbles: true, cancelable: true, altKey: %s, ctrlKey: %s}))"
       % (json.dumps(tecla_), json.dumps(bool(mods.get("alt"))), json.dumps(bool(mods.get("ctrl")))))


def con_el_foco(w):
    """El nombre del renglón que tiene el foco, o el id de lo que lo tenga."""
    return js(w, "(() => { const a = document.activeElement; const n = a && a.querySelector && a.querySelector('.sel__nombre-fila'); return n ? n.textContent : (a ? a.id : ''); })()")


def sobre_fila(w, nombre, evento, extra="{}"):
    return js(w, "(() => { const b = [...document.querySelectorAll('#sel-lista .sel__fila')].find((x) => x.querySelector('.sel__nombre-fila').textContent === %s);"
                 " if (!b) return false; b.dispatchEvent(new MouseEvent(%s, Object.assign({bubbles: true}, %s))); return true; })()" % (json.dumps(nombre), json.dumps(evento), extra))


def filas_son(w, esperadas, tiempo=10):
    como_js = json.dumps(esperadas, separators=(",", ":"), ensure_ascii=False)          # igual que JSON.stringify
    return esperar(w, "JSON.stringify(%s) === %s" % (FILAS, json.dumps(como_js)), tiempo)


def correr(w, tel):
    try:
        _correr(w, tel, api_en_prueba[0])
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, tel, api):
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
    ok(js(w, "document.getElementById('sel-arriba').disabled"), "ahí no hay «carpeta de arriba»")
    tocar_fila(w, "Videos")
    ok(filas_son(w, ["Viaje", "clip 10.mp4", "clip 2.mp4"]), "Videos: la carpeta primero y los videos, el más nuevo antes", str(js(w, FILAS)))
    ok("MB" in js(w, "document.querySelector('#sel-lista .sel__peso').textContent") or "KB" in js(w, "document.querySelector('#sel-lista .sel__peso').textContent"), "cada archivo con su tamaño")
    tocar_fila(w, "Viaje")
    ok(filas_son(w, ["playa.mp4"]) and js(w, "document.getElementById('sel-carpeta').textContent") == "Viaje", "entra a una subcarpeta y dice dónde está", js(w, "document.getElementById('sel-carpeta').textContent"))
    clic(w, "sel-arriba")
    ok(filas_son(w, ["Viaje", "clip 10.mp4", "clip 2.mp4"]), "«Carpeta de arriba» vuelve")
    clic(w, "sel-arriba")
    ok(filas_son(w, ["Videos", "Descargas"]), "y desde una carpeta del teléfono, al punto de partida")
    tocar_fila(w, "Descargas")
    ok(filas_son(w, ["tema.mp3"]), "Descargas: solo lo que se puede abrir (el .txt no aparece)", str(js(w, FILAS)))
    w.evaluate_js("[...document.querySelectorAll('#sel-raices button')][0].click()")
    ok(filas_son(w, ["Viaje", "clip 10.mp4", "clip 2.mp4"]), "los botones de arriba saltan de una carpeta del teléfono a otra")
    tocar_fila(w, "clip 2.mp4")
    ok(js(w, ABIERTO) and js(w, "document.getElementById('sel-aceptar').hidden") is False and js(w, "document.querySelector('#sel-lista .sel__fila[aria-pressed=true]') !== null"),
       "en la PC tocar un video lo marca, sin abrirlo (se abre con «Abrir», Enter o doble clic)")
    clic(w, "sel-aceptar")
    ok(esperar(w, "!" + ABIERTO, 10), "«Abrir» abre el marcado y cierra el selector")
    ok(esperar(w, "S.proy && S.ruta && document.getElementById('cargando').hidden", 40), "y el video se abre")
    ok(js(w, "S.ruta") == real(os.path.join(movies, "clip 2.mp4")), "es el que se eligió", str(js(w, "S.ruta")))

    print("=== 2. sumar dos archivos a la vez ===")
    antes = js(w, "Object.keys(S.proy.fuentes).length")
    clic(w, "btn-agregar-videos")
    ok(esperar(w, ABIERTO, 10), "«Agregar videos» muestra el selector")
    ok(filas_son(w, ["Viaje", "clip 10.mp4", "clip 2.mp4"]), "abre en la carpeta donde se eligió la última vez", str(js(w, FILAS)))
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
    ok(filas_son(w, ["Viaje", "clip 10.mp4", "clip 2.mp4"]) and js(w, "[...document.querySelectorAll('#sel-lista .sel__fila[aria-pressed=\\\"true\\\"]')].length") == 1,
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
    cerrado = esperar(w, "!" + ABIERTO, 10)
    hasta = time.time() + 20                       # el selector se cierra antes de que el guardado termine (se escribe un .tmp y se renombra)
    while not os.path.isfile(proyecto) and time.time() < hasta:
        time.sleep(0.2)
    ok(cerrado and os.path.isfile(proyecto), "guarda mi corto.moviola en la carpeta elegida", str(os.listdir(descargas)))
    # La página no atiende otro «Guardar como» mientras el guardado anterior no terminó del lado de ella (espera la respuesta del
    # motor: pr.ocupado), y el archivo aparece en el disco un poco antes. Sin esperar, el segundo clic a veces se perdía y lo que
    # sigue miraba el selector cerrado, con la lista de antes (vacía). Pasó una vez en la suite completa de Linux; demorando un
    # segundo esa respuesta se repite siempre.
    ok(esperar(w, "!pr.ocupado", 10), "(la página terminó de guardar: ya atiende otro «Guardar como»)")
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
    poner(w, 390, 844)
    time.sleep(1.2)
    m = js(w, """(() => { const r = (n) => { const b = n.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]; };
        return {iw: window.innerWidth, ih: window.innerHeight, sw: document.documentElement.scrollWidth, dlg: r(document.getElementById('dlg-selector')),
                cancelar: r(document.getElementById('sel-cancelar')), aceptar: r(document.getElementById('sel-aceptar')),
                fila: (document.querySelector('#sel-lista .sel__fila') || document.getElementById('sel-arriba')).getBoundingClientRect().height,
                raiz: r(document.querySelector('#sel-raices button'))}; })()""")
    ok(m["dlg"][0] >= 0 and m["dlg"][2] <= m["iw"] + 1 and m["dlg"][3] <= m["ih"] + 1 and m["sw"] <= m["iw"] + 1, "en 390 x 844 el selector entra entero en la pantalla", "%s en una ventana de %sx%s, ancho de la página %s" % (m["dlg"], m["iw"], m["ih"], m["sw"]))
    ok(m["cancelar"][3] <= m["ih"] and m["aceptar"][2] <= m["iw"] and m["aceptar"][3] - m["aceptar"][1] >= 44, "los botones de abajo se ven y se pueden tocar (44 px o más de alto)", str(m["aceptar"]))
    clic(w, "sel-arriba")
    time.sleep(0.6)
    alto = js(w, "document.querySelector('#sel-lista .sel__fila').getBoundingClientRect().height")
    ok(alto >= 47.5, "cada renglón mide 48 px o más (se toca con el dedo)", str(alto))
    clic(w, "sel-cancelar")
    ok(esperar(w, "!" + ABIERTO, 10) and js(w, "document.getElementById('exp-carpeta').textContent.includes('Viaje')"), "«Cancelar» cierra y no cambia nada")
    avisos = js(w, "document.getElementById('avisos').textContent.trim()")
    ok("No pude" not in avisos and "selector" not in avisos, "sin ningún aviso de error", avisos)
    poner(w, 1280, 800)
    time.sleep(1.0)
    clic(w, "exp-cancelar-armar")
    ok(esperar(w, "!document.getElementById('dlg-exportar').open", 10), "(se cierra «Exportar» para seguir)")

    print("=== 6. las miniaturas, la fecha y el orden ===")
    CON_IMAGEN = "[...document.querySelectorAll('#sel-lista .sel__mini img')].filter((i) => i.naturalWidth > 0).length"
    from PIL import Image
    os.makedirs(os.path.join(movies, "Muchas"))
    for i in range(60):                              # una carpeta con muchas fotos: no se piden todas las miniaturas de entrada
        Image.new("RGB", (320, 240), (i * 4, 80, 255 - i * 4)).save(os.path.join(movies, "Muchas", "foto %02d.jpg" % i))
        os.utime(os.path.join(movies, "Muchas", "foto %02d.jpg" % i), (1_796_000_000 + i, 1_796_000_000 + i))
    clic(w, "btn-abrir")
    esperar(w, ABIERTO, 10)
    clic_raiz = "(() => { const b = [...document.querySelectorAll('#sel-raices button')].find((x) => x.textContent === %s); if (!b) return false; b.click(); return true; })()"
    js(w, clic_raiz % json.dumps("Videos"))
    ok(filas_son(w, ["Muchas", "Viaje", "clip 10.mp4", "clip 2.mp4"]), "Videos, con los más nuevos primero", str(js(w, FILAS)))
    ok(esperar(w, CON_IMAGEN + " === 2", 30), "cada video muestra su miniatura", str(js(w, CON_IMAGEN)))
    d = js(w, """(() => { const l = document.getElementById('sel-lista'); const f = [...l.querySelectorAll('.sel__fila')];
        const de = (n) => f.find((x) => x.querySelector('.sel__nombre-fila').textContent === n);
        const img = de('clip 2.mp4').querySelector('.sel__mini img');
        return {cuadricula: l.classList.contains('sel__lista--cuadricula'), carpeta: !!de('Viaje').querySelector('.sel__mini'), src: img.src.slice(0, 23),
                ancho: img.naturalWidth, alto: img.naturalHeight, dato: de('clip 2.mp4').querySelector('.sel__peso').textContent,
                orden: document.getElementById('sel-orden').textContent, oculto: document.getElementById('sel-orden').hidden,
                lado: Math.round(de('clip 2.mp4').getBoundingClientRect().height), anchoFila: Math.round(de('Viaje').getBoundingClientRect().width),
                anchoCelda: Math.round(de('clip 2.mp4').getBoundingClientRect().width)}; })()""")
    ok(d["cuadricula"] and not d["carpeta"] and d["anchoFila"] > d["anchoCelda"] * 2, "los archivos van en cuadrícula; las carpetas, de lado a lado y sin miniatura", str(d))
    ok(d["src"] == "data:image/jpeg;base64," and (d["ancho"], d["alto"]) == (256, 144), "la miniatura es un JPEG de 256 de lado que llega dentro de la respuesta (sin otra dirección)", str((d["src"], d["ancho"], d["alto"])))
    ok(" · " in d["dato"] and "MB" in d["dato"] or "KB" in d["dato"], "debajo, el peso y la fecha", d["dato"])
    ok(d["orden"] == "Más nuevos primero" and not d["oculto"] and d["lado"] >= 48, "el botón del orden dice cómo están ordenados", str((d["orden"], d["lado"])))
    clic(w, "sel-orden")
    ok(filas_son(w, ["Muchas", "Viaje", "clip 2.mp4", "clip 10.mp4"]) and js(w, "document.getElementById('sel-orden').textContent") == "Por nombre",
       "un toque y quedan por nombre (el 2 antes que el 10)", str(js(w, FILAS)))
    ok(esperar(w, CON_IMAGEN + " === 2", 10), "y las miniaturas ya pedidas no se piden de nuevo: aparecen enseguida")
    clic(w, "sel-orden")                             # en la PC hay un orden más: por tamaño
    ok(js(w, "document.getElementById('sel-orden').textContent") == "Más grandes primero", "otro toque y quedan por tamaño")
    clic(w, "sel-orden")
    ok(filas_son(w, ["Muchas", "Viaje", "clip 10.mp4", "clip 2.mp4"]), "y otro más, vuelven por fecha")
    w.evaluate_js("llamar = ((de_verdad) => (m, a) => { if (m === 'selector_miniatura') window.__minis = (window.__minis || 0) + 1; return de_verdad(m, a); })(llamar)")
    tocar_fila(w, "Muchas")
    ok(esperar(w, "document.querySelectorAll('#sel-lista .sel__fila').length === 60", 10) and js(w, FILAS)[0] == "foto 59.jpg", "una carpeta con 60 fotos, la más nueva arriba", str((js(w, FILAS) or [""])[0]))
    ok(esperar(w, CON_IMAGEN + " >= 6", 30), "las que se ven cargan")
    time.sleep(2.5)
    primeras = js(w, "window.__minis || 0")
    ok(6 <= primeras < 45, "las que no se ven todavía no se piden", "%d de 60" % primeras)
    w.evaluate_js("document.getElementById('sel-lista').scrollTop = 1e6")
    ok(esperar(w, "(() => { const f = [...document.querySelectorAll('#sel-lista .sel__fila')].pop().querySelector('.sel__mini img'); return !!f && f.naturalWidth > 0; })()", 30),
       "al desplazar hasta abajo, la última carga")
    pedidas = js(w, "window.__minis || 0")
    ok(pedidas > primeras, "(se pidieron al llegar)", str(pedidas))
    js(w, clic_raiz % json.dumps("Descargas"))
    listo = filas_son(w, ["mi corto.moviola", "tema.mp3"])
    time.sleep(0.8)                                  # lo que estaba en viaje de la carpeta anterior termina de llegar
    pedidas = js(w, "window.__minis")
    time.sleep(1.5)
    esperar(w, "!!document.querySelector('#sel-lista .sel__mini--audio .sel__duracion')", 15)
    d = [listo, js(w, "document.getElementById('sel-lista').classList.contains('sel__lista--cuadricula')"),
         js(w, "[...document.querySelectorAll('#sel-lista .sel__mini')].map((m) => m.className.replace('sel__mini ', ''))"),
         js(w, "(document.querySelector('#sel-lista .sel__mini--audio .sel__nota') || {}).textContent"),
         js(w, "(document.querySelector('#sel-lista .sel__mini--audio .sel__duracion') || {}).textContent")]
    ok(d == [True, True, ["sel__mini--audio"], "♪", "0:03"], "un audio sin tapa va en la cuadrícula con un ícono de nota y lo que dura (el proyecto, no)", str(d) + " " + str(js(w, FILAS)))
    ok(js(w, "document.getElementById('sel-traer').hidden") is True, "en una PC no aparece «Buscar en otra app…»")
    clic(w, "sel-cancelar")
    ok(esperar(w, "!" + ABIERTO, 10), "«Cancelar» cierra")

    print("=== 7. «Buscar en otra app…» (el selector de Android, acá de mentira) ===")
    import threading
    afuera = {"valor": ""}

    def abrir_el_de_android():                       # hace de la app: un rato después «la persona eligió» lo que diga afuera["valor"]
        v = afuera["valor"]
        threading.Timer(0.6, lambda: base.SELECTOR.traido(*(v if isinstance(v, list) else [v]))).start()
        return True

    selector.buscar_afuera = abrir_el_de_android
    try:
        clic(w, "btn-abrir")
        esperar(w, ABIERTO, 10)
        js(w, clic_raiz % json.dumps("Videos"))
        ok(esperar(w, "!document.getElementById('sel-traer').hidden", 10) and js(w, "document.getElementById('sel-traer').getBoundingClientRect().height") >= 43.5,
           "donde la app puede abrir el selector de Android aparece el botón, y se puede tocar con el dedo")
        clic(w, "sel-traer")
        time.sleep(1.6)
        ok(js(w, ABIERTO) and js(w, "document.getElementById('sel-error').hidden"), "si allá no se elige nada, el selector sigue abierto y sin error")
        afuera["valor"] = os.path.join(os.path.dirname(tel), "afuera.mp4")
        clic(w, "sel-traer")
        ok(esperar(w, "!document.getElementById('sel-error').hidden", 10) and js(w, ABIERTO), "si llega algo de afuera de las carpetas permitidas, lo dice y no lo abre",
           js(w, "document.getElementById('sel-error').textContent"))
        afuera["valor"] = os.path.join(movies, "Viaje", "playa.mp4")
        clic(w, "sel-traer")
        ok(esperar(w, "!" + ABIERTO, 15) and esperar(w, "S.ruta === %s" % json.dumps(real(os.path.join(movies, "Viaje", "playa.mp4"))), 30),
           "lo que se elige allá se abre como si se hubiera tocado en la lista", str(js(w, "S.ruta")))
        clic(w, "btn-agregar-videos")
        esperar(w, ABIERTO, 10)
        js(w, clic_raiz % json.dumps("Descargas"))        # desde otra carpeta: al traerlo se va a la del archivo
        time.sleep(0.6)
        afuera["valor"] = os.path.join(movies, "clip 2.mp4")
        clic(w, "sel-traer")
        ok(esperar(w, CUANTOS + " === '1 elegido'", 10) and filas_son(w, ["Muchas", "Viaje", "clip 10.mp4", "clip 2.mp4"])
           and js(w, "[...document.querySelectorAll('#sel-lista .sel__fila[aria-pressed=\\\"true\\\"]')].map((b) => b.querySelector('.sel__nombre-fila').textContent)") == ["clip 2.mp4"],
           "al elegir varios, lo traído queda marcado y se muestra su carpeta", str(js(w, CUANTOS)))
        afuera["valor"] = [os.path.join(movies, "clip 2.mp4"), os.path.join(movies, "clip 10.mp4"), ""]
        clic(w, "sel-traer")
        ok(esperar(w, CUANTOS + " === '2 elegidos'", 10) and esperar(w, "!document.getElementById('sel-error').hidden", 10),
           "si allá se marcan varios, quedan todos marcados, y avisa del que no pudo", str(js(w, CUANTOS)))
        clic(w, "sel-cancelar")
        ok(esperar(w, "!" + ABIERTO, 10), "«Cancelar» cierra")
    finally:
        selector.buscar_afuera = None

    print("=== 8. en la PC: «Usar el selector del sistema…» y el ajuste para dejarlo fijo ===")
    del_sistema = []
    elegido = os.path.join(movies, "clip 10.mp4")
    original = base._con_tk                          # el selector del sistema (tkinter, en modo navegador): acá contesta lo que diga `elegido`
    base._con_tk = lambda dialogo: (del_sistema.append(1), elegido)[1]
    try:
        clic(w, "btn-abrir")
        ok(esperar(w, ABIERTO, 10), "«Abrir» muestra el selector de Moviola")
        ok(esperar(w, "!document.getElementById('sel-sistema').hidden", 10) and js(w, "document.getElementById('sel-sistema').getBoundingClientRect().height") >= 43.5,
           "con el botón «Usar el selector del sistema…» a la vista")
        clic(w, "sel-sistema")
        ok(esperar(w, "!" + ABIERTO, 10) and esperar(w, "S.ruta === %s" % json.dumps(real(elegido)), 30) and del_sistema == [1],
           "el botón cierra el de Moviola y sigue el mismo pedido con el del sistema", str((js(w, "S.ruta"), del_sistema)))
        r = api.selector_preferencia(True)
        ok(r == {"sistema": True, "hay": True} and base.PREFIERE_EL_DEL_SISTEMA is True, "el ajuste deja fijo el selector del sistema", str(r))
        ok(json.load(open(os.environ["EDITOR_AJUSTES"], encoding="utf-8")).get("selector") == "sistema", "y queda guardado en los ajustes")
        del_sistema.clear()
        clic(w, "btn-abrir")
        time.sleep(2.5)
        ok(js(w, ABIERTO) is False and del_sistema == [1], "con el ajuste, «Abrir» va directo al del sistema y no muestra el de Moviola", str(del_sistema))
        w.evaluate_js("abrirAcerca()")
        ok(esperar(w, "document.getElementById('dlg-acerca').open && !document.getElementById('ac-selector-fila').hidden", 10)
           and js(w, "document.getElementById('ac-selector').checked") is True, "«Acerca de» muestra la casilla, tildada")
        clic(w, "ac-selector")
        ok(esperar(w, "true", 1) and any(time.sleep(0.3) or base.PREFIERE_EL_DEL_SISTEMA is False for _ in range(20)), "destildarla vuelve al selector de Moviola")
        w.evaluate_js("cerrarAcerca()")
        ok("error" in api.selector_preferencia("si"), "un valor que no es sí o no se rechaza")
        clic(w, "btn-abrir")
        ok(esperar(w, ABIERTO, 10), "y «Abrir» muestra otra vez el de Moviola")
        clic(w, "sel-cancelar")
        esperar(w, "!" + ABIERTO, 10)
    finally:
        base._con_tk = original
        base.PREFIERE_EL_DEL_SISTEMA = False
    _pc(w, tel, api, real)
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")


def _pc(w, tel, api, real):
    movies, descargas = os.path.join(tel, "Movies"), os.path.join(tel, "Download")
    VIDEOS = ["Muchas", "Viaje", "clip 10.mp4", "clip 2.mp4"]
    cuadro = lambda: js(w, "S.cuadro")

    CUANTOS = "document.getElementById('sel-cuantos').textContent"
    A_RAIZ = "(() => { const b = [...document.querySelectorAll('#sel-raices button')].find((x) => x.textContent === %s); if (!b) return false; b.click(); return true; })()"

    def abrir_en_videos(boton="btn-abrir"):
        clic(w, boton)
        esperar(w, ABIERTO, 10)
        js(w, A_RAIZ % json.dumps("Videos"))
        listo = filas_son(w, VIDEOS) and esperar(w, "document.activeElement.classList.contains('sel__fila')", 5)
        time.sleep(0.7)                                    # que termine todo lo que estaba en viaje
        return listo

    print("=== 9. en la PC: el teclado, el mouse y soltar archivos ===")
    js(w, "window.__errores = []; window.addEventListener('error', (e) => window.__errores.push(e.message)); window.addEventListener('unhandledrejection', (e) => window.__errores.push(String(e.reason)))")
    clic(w, "btn-abrir")
    ok(esperar(w, ABIERTO, 10) and esperar(w, "document.activeElement.classList.contains('sel__fila')", 10), "«Abrir» muestra el selector, con el foco en la lista", con_el_foco(w))
    js(w, A_RAIZ % json.dumps("Videos"))
    ok(filas_son(w, VIDEOS) and esperar(w, "document.activeElement.classList.contains('sel__fila')", 5) and con_el_foco(w) == "Muchas", "al elegir una carpeta de arriba el foco pasa a su primer renglón", con_el_foco(w))
    tecla(w, "ArrowDown")
    ok(con_el_foco(w) == "Viaje", "flecha abajo baja un renglón", con_el_foco(w))
    tecla(w, "ArrowUp")
    ok(con_el_foco(w) == "Muchas", "flecha arriba, sube", con_el_foco(w))
    antes = cuadro()
    for k in ("ArrowRight", "ArrowLeft", "ArrowRight", "ArrowLeft"):
        tecla(w, k)
    ok(cuadro() == antes, "las flechas no mueven el video que hay detrás del selector", "%s -> %s" % (antes, cuadro()))
    tecla(w, "Home")
    tecla(w, "ArrowDown")
    tecla(w, "Enter")
    ok(filas_son(w, ["playa.mp4"]) and con_el_foco(w) == "playa.mp4", "Enter entra a la carpeta y el foco queda en su primer renglón", con_el_foco(w))
    tecla(w, "Backspace")
    ok(filas_son(w, VIDEOS) and con_el_foco(w) == "Viaje", "Retroceso sube, y el foco queda en la carpeta de la que se salió", con_el_foco(w))
    tecla(w, "ArrowDown")
    ok(con_el_foco(w) in ("clip 10.mp4", "clip 2.mp4"), "flecha abajo pasa de las carpetas a la primera fila de la cuadrícula", con_el_foco(w))
    tecla(w, "End")
    ok(con_el_foco(w) == "clip 2.mp4", "Fin va al último", con_el_foco(w))
    tecla(w, "Home")
    ok(con_el_foco(w) == "Muchas", "Inicio, al primero", con_el_foco(w))
    for letra in "clip 2":
        tecla(w, letra)
    ok(con_el_foco(w) == "clip 2.mp4", "escribir «clip 2» salta al archivo que empieza así", con_el_foco(w))
    tecla(w, "Enter")
    ok(esperar(w, "!" + ABIERTO, 10) and esperar(w, "S.ruta === %s" % json.dumps(real(os.path.join(movies, "clip 2.mp4"))), 30), "Enter sobre un archivo lo abre", str(js(w, "S.ruta")))

    ok(abrir_en_videos(), "(de nuevo en Videos)")
    tecla(w, "ArrowUp", alt=True)
    ok(filas_son(w, ["Videos", "Descargas"]), "Alt + flecha arriba también sube", str((js(w, FILAS), con_el_foco(w), js(w, "document.getElementById('sel-error').textContent"), js(w, "JSON.stringify([sel.ocupado, sel.arriba.disabled, sel.subir, sel.carpeta, sel.pc, window.__errores])"))))
    clic(w, "sel-cancelar")
    esperar(w, "!" + ABIERTO, 10)

    ok(abrir_en_videos(), "(otra vez en Videos)")
    ok(js(w, "document.getElementById('sel-ruta').hidden") is False and js(w, "document.getElementById('sel-ruta').value") == real(movies),
       "arriba se ve la ruta entera, en un campo", js(w, "document.getElementById('sel-ruta').value"))
    js(w, "document.getElementById('sel-ruta').value = %s" % json.dumps(os.path.join(movies, "Viaje")))
    js(w, "document.getElementById('sel-ruta').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true}))")
    ok(filas_son(w, ["playa.mp4"]), "escribir o pegar una ruta y Enter lleva a esa carpeta", str((js(w, FILAS), js(w, "document.getElementById('sel-error').textContent"), js(w, "document.getElementById('sel-ruta').value"))))
    js(w, "document.getElementById('sel-ruta').value = %s" % json.dumps(os.path.dirname(tel)))
    js(w, "document.getElementById('sel-ruta').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true}))")
    ok(esperar(w, "!document.getElementById('sel-error').hidden", 10) and filas_son(w, ["playa.mp4"])
       and js(w, "document.getElementById('sel-ruta').value") == real(os.path.join(movies, "Viaje")), "una ruta de afuera de las carpetas permitidas no entra, y el campo vuelve a la de siempre",
       js(w, "document.getElementById('sel-ruta').value"))
    clic(w, "sel-arriba")
    ok(filas_son(w, VIDEOS), "(arriba, otra vez en Videos)")

    ok(js(w, "document.getElementById('sel-orden').textContent") == "Más nuevos primero", "los más nuevos primero")
    clic(w, "sel-orden")
    ok(js(w, "document.getElementById('sel-orden').textContent") == "Por nombre", "después, por nombre")
    clic(w, "sel-orden")
    por_peso = sorted(["clip 10.mp4", "clip 2.mp4"], key=lambda n: -os.path.getsize(os.path.join(movies, n)))
    ok(js(w, "document.getElementById('sel-orden').textContent") == "Más grandes primero" and filas_son(w, ["Muchas", "Viaje"] + por_peso), "y por tamaño (en la PC)", str(js(w, FILAS)))
    clic(w, "sel-orden")
    ok(js(w, "document.getElementById('sel-orden').textContent") == "Más nuevos primero", "y vuelta a empezar")

    ok(js(w, "document.getElementById('sel-vista').hidden") is False and js(w, "document.getElementById('sel-lista').classList.contains('sel__lista--cuadricula')"),
       "con miniaturas hay un botón para cambiar la vista, y arranca en cuadrícula")
    clic(w, "sel-vista")
    ok(not js(w, "document.getElementById('sel-lista').classList.contains('sel__lista--cuadricula')") and js(w, "document.getElementById('sel-vista').textContent") == "Ver en cuadrícula"
       and js(w, "document.querySelectorAll('#sel-lista .sel__mini').length") == 2, "«Ver en lista»: una fila por archivo, con su miniatura chica", js(w, "document.getElementById('sel-vista').textContent"))
    tecla(w, "ArrowDown")
    clic(w, "sel-vista")
    ok(js(w, "document.getElementById('sel-lista').classList.contains('sel__lista--cuadricula')"), "y se vuelve a la cuadrícula")

    sobre_fila(w, "clip 10.mp4", "click")
    ok(js(w, "document.getElementById('sel-aceptar').disabled") is False and js(w, ABIERTO), "(un clic marca)")
    sobre_fila(w, "clip 2.mp4", "dblclick")
    ok(esperar(w, "!" + ABIERTO, 10) and esperar(w, "S.ruta === %s" % json.dumps(real(os.path.join(movies, "clip 2.mp4"))), 30), "doble clic abre ese archivo", str(js(w, "S.ruta")))

    # doble clic en una carpeta: el segundo clic cae sobre lo que quedó debajo, ya en la otra carpeta. Abría un archivo cualquiera
    for boton, modo in (("btn-abrir-barra", "uno"), ("btn-agregar-videos", "varios")):
        abrir_en_videos(boton)
        antes = js(w, "S.ruta")
        sobre_fila(w, "Viaje", "click", "{detail: 1}")
        ok(filas_son(w, ["playa.mp4"]), "(%s) un clic entra en la carpeta" % modo, str(js(w, FILAS)))
        sobre_fila(w, "playa.mp4", "click", "{detail: 2}")
        sobre_fila(w, "playa.mp4", "dblclick", "{detail: 2}")
        time.sleep(0.5)
        ok(js(w, ABIERTO) and js(w, "S.ruta") == antes and js(w, "document.getElementById('sel-aceptar').disabled") and js(w, "sel.elegidos.length") == 0,
           "(%s) el segundo clic de un doble clic no marca ni abre lo que quedó debajo" % modo, str(js(w, "[sel.marcado, sel.elegidos, S.ruta]")))
        time.sleep(0.4)
        sobre_fila(w, "playa.mp4", "click", "{detail: 1}")
        ok(js(w, "document.getElementById('sel-aceptar').disabled") is False, "(%s) y después, un clic lo marca como siempre" % modo)
        clic(w, "sel-cancelar")
        esperar(w, "!" + ABIERTO, 10)
    # con el dedo, dos toques seguidos son dos clics sueltos (detail 1)
    abrir_en_videos("btn-agregar-videos")
    sobre_fila(w, "Viaje", "click", "{detail: 1}")
    sobre_fila(w, "clip 2.mp4", "click", "{detail: 1}")
    ok(js(w, "sel.elegidos.length") == 0 and filas_son(w, ["playa.mp4"]), "dos toques seguidos: entra en la carpeta y no elige nada", str(js(w, "sel.elegidos")))
    clic(w, "sel-cancelar")
    esperar(w, "!" + ABIERTO, 10)

    ok(abrir_en_videos("btn-agregar-videos"), "(para sumar varios)")
    sobre_fila(w, "clip 10.mp4", "click")
    sobre_fila(w, "clip 2.mp4", "click", "{shiftKey: true}")
    ok(esperar(w, CUANTOS + " === '2 elegidos'", 5), "Mayús + clic elige todo lo que hay entre uno y otro", str(js(w, CUANTOS)))
    clic(w, "sel-cancelar")
    esperar(w, "!" + ABIERTO, 10)
    abrir_en_videos("btn-agregar-videos")
    tecla(w, "a", ctrl=True)
    ok(esperar(w, CUANTOS + " === '2 elegidos'", 5), "Ctrl + A elige todos los archivos de la carpeta (sin las carpetas)", str(js(w, CUANTOS)))
    clic(w, "sel-cancelar")
    esperar(w, "!" + ABIERTO, 10)

    clic(w, "btn-abrir")
    esperar(w, ABIERTO, 10)
    filas_son(w, ["Videos", "Descargas"])
    abierto = js(w, "S.ruta")
    afuera_del_selector = js(w, "window.soltadosDesdePython([%s]); 1" % json.dumps(os.path.join(movies, "clip 10.mp4")))
    time.sleep(1.0)
    ok(esperar(w, "!!document.querySelector('#sel-lista .sel__fila[aria-pressed=true]')", 10) and filas_son(w, VIDEOS) and js(w, "S.ruta") == abierto,
       "soltar un archivo con el selector abierto lo marca en su carpeta, sin abrirlo en el editor", str(js(w, "S.ruta")))
    ok(js(w, "document.querySelector('#sel-lista .sel__fila[aria-pressed=true] .sel__nombre-fila').textContent") == "clip 10.mp4", "y es el que se soltó")
    clic(w, "sel-aceptar")
    cerro = esperar(w, "!" + ABIERTO, 10)
    ok(cerro and esperar(w, "S.ruta === %s" % json.dumps(real(os.path.join(movies, "clip 10.mp4"))), 30), "«Abrir» lo abre", str((cerro, js(w, "S.ruta"), js(w, "document.getElementById('sel-error').textContent"))))

    print("=== 10. en la PC: un archivo que está solo en la nube ===")
    from api import selector as selector_mod
    tam = os.path.getsize(os.path.join(movies, "clip 10.mp4"))
    ok(tam != os.path.getsize(os.path.join(movies, "clip 2.mp4")), "(los dos videos pesan distinto: así se marca uno solo)")
    FILA = "[...document.querySelectorAll('#sel-lista .sel__fila')].find((b) => b.querySelector('.sel__nombre-fila').textContent === %s)"
    viejo = selector_mod._en_la_nube
    selector_mod._en_la_nube = lambda datos: datos.st_size == tam                    # lo que le pone OneDrive a un archivo que no bajó
    js(w, "window.__minis = []; window.__llamar0 = window.llamar; window.llamar = (n, a) => { if (n === 'selector_miniatura') window.__minis.push(String(a && a[0])); return window.__llamar0(n, a); }; 1")
    try:
        ok(abrir_en_videos(), "(abre el selector en Videos)")
        nube = FILA % json.dumps("clip 10.mp4")
        ok(js(w, "!!(%s).querySelector('.sel__nube')" % nube) is True, "el archivo que está solo en la nube muestra una nube en lugar de su miniatura")
        ok(js(w, "(%s).title" % nube) == "En la nube: se baja al abrirlo", "con la aclaración de que se baja al abrirlo", str(js(w, "(%s).title" % nube)))
        ok(js(w, "!(%s).querySelector('img')" % nube) is True, "sin imagen")
        ok(js(w, "document.querySelectorAll('#sel-lista .sel__nube').length") == 1, "y solo ese: el otro video sigue con su miniatura")
        time.sleep(0.5)
        pedidas = js(w, "window.__minis")
        ok(not any(p.endswith("clip 10.mp4") for p in pedidas), "la página ni le pidió la miniatura (leerlo lo bajaría entero)", str(pedidas))
        clic(w, "sel-cancelar")
        esperar(w, "!" + ABIERTO, 10)
    finally:
        selector_mod._en_la_nube = viejo
        js(w, "window.llamar = window.__llamar0; 1")


def main():
    tel = os.path.join(TMP, "tel")
    for carpeta in ("Movies/Viaje", "Download"):
        os.makedirs(os.path.join(tel, carpeta))
    ex.crear_fuente(os.path.join(tel, "Movies", "clip 2.mp4"), dur=4)
    ex.crear_fuente(os.path.join(tel, "Movies", "clip 10.mp4"), dur=3)
    ex.crear_fuente(os.path.join(tel, "Movies", "Viaje", "playa.mp4"), dur=3)
    os.utime(os.path.join(tel, "Movies", "clip 2.mp4"), (1_796_000_000, 1_796_000_000))        # el 2 es más viejo que el 10:
    os.utime(os.path.join(tel, "Movies", "clip 10.mp4"), (1_797_000_000, 1_797_000_000))       # por fecha y por nombre quedan al revés
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=3", "-c:a", "libmp3lame", os.path.join(tel, "Download", "tema.mp3"))
    with open(os.path.join(tel, "Download", "notas.txt"), "w") as f:
        f.write("no es un video")
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    api_en_prueba.append(api)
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
