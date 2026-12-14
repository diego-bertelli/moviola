# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""«Crear un proyecto» desde la pantalla de inicio, con la ventana REAL: se eligen varios videos, quedan uno detras de otro en la linea de
tiempo (con su audio) y se ofrece guardar el proyecto. Los cuadros del sistema se reemplazan por respuestas fijas.

Uso:  python -I pruebas/prueba_crear_proyecto_app.py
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
os.environ.setdefault("MOVIOLA_IDIOMA", "es-AR")   # los textos que se comparan son los de acá, no los del idioma de la PC
TMP = tempfile.mkdtemp(prefix="prueba-crear-proyecto-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402

fallos = []
ELECCION = {}                        # lo que «elige» el cuadro de «Crear un proyecto» (el servidor ya tiene tomado el método)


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


def correr(w, api, rutas, destino):
    try:
        _correr(w, api, rutas, destino)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, api, rutas, destino):
    time.sleep(3)
    print("=== 1. el boton ===")
    e = js(w, "({hay: !!document.getElementById('btn-crear-proyecto'), visible: !document.getElementById('btn-crear-proyecto').hidden, texto: document.getElementById('btn-crear-proyecto').textContent, orden: [...document.querySelectorAll('.bienvenida__botones button')].map(b => b.textContent)})")
    ok(e["hay"] and e["visible"] and e["texto"] == "Crear un proyecto", "la pantalla de inicio tiene «Crear un proyecto»", str(e["orden"]))
    ok(e["orden"] == ["Crear un proyecto", "Abrir un proyecto", "Editar una foto", "Editar un audio", "Editar un video", "Procesar varios", "Video con fotos", "Bajar de YouTube"], "tres columnas: Proyectos (crear, abrir), Editar (foto, audio, video, varios) y Desde otras cosas (fotos, YouTube)", str(e["orden"]))
    # Sin rótulos a la vista (repetían lo que dice cada botón): el grupo se nombra para los lectores de pantalla.
    cols = js(w, "[...document.querySelectorAll('.bienvenida__columna')].map(c => [c.getAttribute('aria-label'), Math.round(c.getBoundingClientRect().left), [...c.querySelectorAll('button')].length])")
    ok([c[0] for c in cols] == ["Proyectos", "Editar", "Desde otras cosas"] and cols[0][1] < cols[1][1] < cols[2][1] and [c[2] for c in cols] == [2, 4, 2], "con su nombre accesible y una al lado de la otra (de izquierda a derecha)", str(cols))
    ok(js(w, "document.querySelectorAll('.bienvenida__rotulo').length === 0 && document.querySelector('#bienvenida .titular').previousElementSibling.classList.contains('bienvenida__logo')"),
       "sin rótulos encima del título ni de los botones")

    print("=== 2. crear el proyecto con 3 videos ===")
    w.evaluate_js("document.getElementById('btn-crear-proyecto').click()")
    ok(esperar(w, "S.proy && Object.keys(S.proy.fuentes).length === 3 && S.proy.pistas[0].clips.length === 3", 60), "se arma el proyecto: 3 archivos y 3 clips en V1")
    e = js(w, "({v1: S.proy.pistas.find(p => p.id === 'V1').clips.map(c => [S.proy.fuentes[c.fuente].nombre, c.inicio, c.hasta - c.desde]), a1: S.proy.pistas.find(p => p.id === 'A1').clips.length, dur: S.proy.duracion})")
    ok([x[0] for x in e["v1"]] == ["a.mp4", "b.mp4", "c.mp4"] and [x[1] for x in e["v1"]] == [0, 2, 4], "uno detras de otro, en el orden elegido (0 s, 2 s, 4 s)", str(e["v1"]))
    ok(e["a1"] == 3 and abs(e["dur"] - 6.0) < 0.01, "cada uno con su audio, y el proyecto dura 6 s", str(e))
    ok(esperar(w, "S.proy.archivo_proyecto === 'mi-proyecto.moviola' && S.proy.sin_guardar === false", 15), "al final ofrece guardarlo y queda guardado")
    ok(os.path.isfile(destino), "el archivo .moviola existe", destino)
    ok("mi-proyecto" in js(w, "document.getElementById('marca-proyecto').textContent"), "y la barra muestra su nombre", js(w, "document.getElementById('marca-proyecto').textContent"))

    print("=== 3. «Editar un audio» ===")
    w.evaluate_js("document.getElementById('btn-editar-audio').click()")
    ok(esperar(w, "S.info && S.info.solo_audio === true && /musica\\.mp3$/.test(S.ruta || '')", 30), "el botón abre el audio elegido, como solo audio", str(js(w, "[S.ruta, S.info && S.info.solo_audio]")))
    ok(esperar(w, "(() => { const c = document.getElementById('onda-grande-lienzo'); return !!c && c.offsetParent !== null && c.getBoundingClientRect().height > 100; })()", 15), "con la forma de onda grande a la vista")
    ok(esperar(w, "getComputedStyle(document.getElementById('btn-subtitulos')).display === 'none'", 10), "y sin el botón de subtítulos")

    MARCADO = "[...document.querySelectorAll('.modos__op')].map(b => b.textContent + ':' + b.getAttribute('aria-pressed')).join(' ')"
    ok(esperar(w, MARCADO + " === 'Fotos:false Audio:true Video:false'", 10), "y el selector de arriba marca «Audio»", str(js(w, MARCADO)))
    w.evaluate_js("document.getElementById('modo-video').click()")
    if js(w, "[...document.querySelectorAll('dialog[open]')].map(d => d.textContent).join(' ')"):
        w.evaluate_js("[...document.querySelectorAll('dialog[open] button')].find(b => /sin guardar|descartar/i.test(b.textContent))?.click()")
    ok(esperar(w, "S.info && S.info.solo_audio !== true && " + MARCADO + " === 'Fotos:false Audio:false Video:true'", 30), "«Video» con un audio abierto pide un video, lo abre y queda marcado", str(js(w, "[S.ruta, " + MARCADO + "]")))
    ok(esperar(w, "getComputedStyle(document.getElementById('btn-subtitulos')).display !== 'none'", 10), "y con un video el botón de subtítulos vuelve")
    w.evaluate_js("document.getElementById('modo-audio-btn').click()")
    if js(w, "[...document.querySelectorAll('dialog[open]')].map(d => d.textContent).join(' ')"):
        w.evaluate_js("[...document.querySelectorAll('dialog[open] button')].find(b => /sin guardar|descartar/i.test(b.textContent))?.click()")
    ok(esperar(w, "S.info && S.info.solo_audio === true && " + MARCADO + " === 'Fotos:false Audio:true Video:false'", 30), "y «Audio» vuelve a pedir un audio", str(js(w, "[S.ruta, " + MARCADO + "]")))

    print("=== 4. crear un proyecto con foto, audio y video ===")
    foto = os.path.join(ex.TMP, "foto.png")
    from PIL import Image
    Image.new("RGB", (800, 600), (200, 80, 80)).save(foto)
    musica = os.path.join(ex.TMP, "musica.mp3")
    for caso, lista, clases, v1 in (("empieza con una foto", [foto, musica, rutas[0]], ["foto", "audio", "video"], 2),
                                    ("empieza con un video", [musica, rutas[0], foto], ["audio", "video", "foto"], 2)):
        ELECCION.update(rutas=lista, tipos=clases)
        w.evaluate_js("document.getElementById('btn-ir-inicio').click()")
        w.evaluate_js("window.__antes = S.proy; document.getElementById('btn-crear-proyecto').click()")
        time.sleep(1)
        w.evaluate_js("[...document.querySelectorAll('dialog[open] button')].find(b => /sin guardar|descartar/i.test(b.textContent))?.click()")
        cond = "!S.soloAudio && S.proy.pistas.find(p => p.id === 'V1') && S.proy.pistas.find(p => p.id === 'V1').clips.length === %d && S.proy.pistas.some(p => p.tipo === 'audio' && p.id !== 'A1' && p.clips.length === 1)" % v1
        ok(esperar(w, cond, 60), caso + ": foto y video en la pista de video, y el audio en una pista de audio",
           str(js(w, "S.proy.pistas.map(p => [p.id, p.clips.map(c => [S.proy.fuentes[c.fuente].nombre, c.inicio])])")))
        time.sleep(2)

    print("=== 5. si el primer archivo no se puede abrir, el proyecto que estaba abierto no se toca ===")
    roto = os.path.join(ex.TMP, "roto.mp4")
    with open(roto, "w") as f:
        f.write("esto no es un video")
    PISTAS = "JSON.stringify(S.proy.pistas.map(p => [p.id, p.clips.map(c => c.fuente)]))"
    antes = js(w, PISTAS)
    ELECCION.update(rutas=[roto, rutas[0], musica], tipos=["video", "video", "audio"])
    w.evaluate_js("document.getElementById('btn-ir-inicio').click()")
    w.evaluate_js("document.getElementById('btn-crear-proyecto').click()")
    time.sleep(1)
    w.evaluate_js("[...document.querySelectorAll('dialog[open] button')].find(b => /sin guardar|descartar/i.test(b.textContent))?.click()")
    ok(esperar(w, "[...document.querySelectorAll('.aviso')].some(a => /No pude abrir|No lo reconozco/.test(a.textContent))", 30), "avisa que ese archivo no se pudo abrir")
    time.sleep(4)
    ok(js(w, PISTAS) == antes, "y no le suma el resto de los archivos al proyecto anterior", str(js(w, PISTAS))[:160])

    print("=== 6. con muchas fotos: se ve el avance y se puede detener sin tocar lo que estaba abierto ===")
    from motor import fotos as fotos_mod
    lentas = []
    for i in range(4):
        x = os.path.join(ex.TMP, "lenta%d.png" % i)
        Image.new("RGB", (640, 480), (40 * i, 120, 160)).save(x)
        lentas.append(x)
    de_verdad = fotos_mod.video_de_foto
    fotos_mod.video_de_foto = lambda *a, **k: (time.sleep(3), de_verdad(*a, **k))[1]
    try:
        antes = js(w, PISTAS)
        ELECCION.update(rutas=lentas, tipos=["foto"] * 4)
        w.evaluate_js("document.getElementById('btn-ir-inicio').click()")
        w.evaluate_js("document.getElementById('btn-crear-proyecto').click()")
        time.sleep(1)
        w.evaluate_js("[...document.querySelectorAll('dialog[open] button')].find(b => /sin guardar|descartar/i.test(b.textContent))?.click()")
        VISTO = "({abierto: document.getElementById('dlg-fotos').open, titulo: document.getElementById('fo-titulo').textContent, texto: document.getElementById('fo-progreso-texto').textContent, boton: document.getElementById('fo-cancelar').textContent})"
        ok(esperar(w, "document.getElementById('dlg-fotos').open && /de 4/.test(document.getElementById('fo-progreso-texto').textContent)", 20), "muestra por qué foto va", str(js(w, VISTO)))
        e = js(w, VISTO)
        ok(e["titulo"] == "Crear un proyecto" and e["boton"] == "Detener", "con su título y el botón «Detener»", str(e))
        w.evaluate_js("document.getElementById('fo-cancelar').click()")
        ok(esperar(w, "!document.getElementById('dlg-fotos').open", 30), "«Detener» cierra el avance")
        time.sleep(1)
        ok(js(w, PISTAS) == antes and js(w, "document.getElementById('fo-titulo').textContent === 'Video con fotos'"), "y el proyecto abierto queda como estaba", str(js(w, PISTAS))[:160])
    finally:
        fotos_mod.video_de_foto = de_verdad

    print("=== 7. errores ===")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    rutas = []
    for nombre, dur in (("a.mp4", 2), ("b.mp4", 2), ("c.mp4", 2)):
        rutas.append(ex.crear_fuente(os.path.join(ex.TMP, nombre), dur=dur))
    destino = os.path.join(TMP, "mi-proyecto.moviola")
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    ELECCION.update(rutas=rutas, tipos=["video"] * len(rutas))
    api.elegir_medios = lambda: dict(ELECCION)
    musica = ex.crear_musica(os.path.join(ex.TMP, "musica.mp3"), dur=4)
    api.elegir_audio = lambda: {"ruta": musica}
    api.elegir_archivo = lambda: {"ruta": rutas[0]}
    api.guardar_proyecto_como = lambda: api._guardar_en(destino)
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=900)
        webview.start(correr, (webview.windows[0], api, rutas, destino))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
