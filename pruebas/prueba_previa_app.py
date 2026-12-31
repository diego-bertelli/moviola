# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""«Vista previa» (la vista previa corta) en la interfaz, con la ventana REAL.

Uso:  python -I pruebas/prueba_previa_app.py

Se aprieta el botón como una persona y se comprueba que el motor arma el tramo, que el cuadro lo muestra y lo repite, que se puede
cancelar, que la tecla P lo abre y que en un proyecto de solo audio la muestra se escucha.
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-previa-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402

fallos = []
API_EN_USO = None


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


def abrir(w, ruta):
    w.evaluate_js("abrir(" + json.dumps(ruta) + ")")
    return esperar(w, "S.ruta === " + json.dumps(ruta) + " && document.getElementById('cargando').hidden", 60)


def correr(w):
    try:
        _correr(w)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w):
    time.sleep(3)
    src = ex.crear_fuente(os.path.join(ex.TMP, "src.mp4"))
    musica = ex.crear_musica(os.path.join(ex.TMP, "musica.mp3"), 8, 700)

    print("=== 1. el botón ===")
    ok(js(w, "document.getElementById('btn-previa').hidden"), "sin proyecto el botón no se ve")
    ok(abrir(w, src), "abre el video")
    ok(js(w, "!document.getElementById('btn-previa').hidden && !document.getElementById('btn-previa').disabled"), "con un video el botón está")

    print("=== 2. armar y ver el tramo ===")
    w.evaluate_js("irA(Math.round(3 * S.info.fps), 640)")
    time.sleep(0.6)
    w.evaluate_js("document.getElementById('btn-previa').click()")
    ok(esperar(w, "document.getElementById('dlg-previa').open", 5), "el clic abre el cuadro")
    ok(esperar(w, "!document.getElementById('vp-lista').hidden", 90), "termina de armar y muestra el video")
    # lo de arriba no alcanza: con dos elementos de la misma id la prueba miraba el cuadro de «Reel en un clic» y el video no se veía
    ok(js(w, "(() => { const t = [...document.querySelectorAll('[id]')].map(e => e.id); return t.filter((v, i) => t.indexOf(v) !== i).join(','); })()") == "", "ninguna id repetida en la página")
    ok(esperar(w, "document.querySelector('#dlg-previa video').getBoundingClientRect().height > 100", 10), "el video se ve adentro del cuadro")
    ok(js(w, "getComputedStyle(document.getElementById('dlg-previa')).backgroundColor") != "rgb(255, 255, 255)", "el cuadro tiene el fondo de la aplicación")
    e = js(w, "({src: document.getElementById('vp-video').src, desde: pv.desde, hasta: pv.hasta, fallo: !document.getElementById('vp-fallo').hidden})")
    ok(e["src"] and not e["fallo"] and 0 <= e["desde"] < e["hasta"] <= 12.5, "el tramo llegó con su principio y su final", str(e))
    ok(0 < e["hasta"] - e["desde"] <= 5.5, "dura unos 5 segundos", f"{e['hasta'] - e['desde']:.2f}")
    ok(esperar(w, "document.getElementById('vp-video').readyState >= 2 && document.getElementById('vp-video').duration > 0", 20), "el video se carga")
    ok(esperar(w, "document.getElementById('vp-video').currentTime >= pv.desde - 0.05", 10), "arranca en el principio del tramo")
    # se repite solo: se salta cerca del final y tiene que volver al principio
    w.evaluate_js("(() => { const v = document.getElementById('vp-video'); v.muted = true; v.currentTime = pv.hasta - 0.4; v.play(); })()")
    ok(esperar(w, "(() => { const v = document.getElementById('vp-video'); return v.currentTime < pv.hasta - 1.0; })()", 15), "al llegar al final vuelve al principio")
    w.evaluate_js("document.getElementById('vp-cerrar').click()")
    ok(esperar(w, "!document.getElementById('dlg-previa').open && !document.getElementById('vp-video').getAttribute('src')", 5), "Cerrar cierra y suelta el video")

    print("=== 3. la tecla P y cancelar ===")
    w.evaluate_js("document.dispatchEvent(new KeyboardEvent('keydown', {code: 'KeyP', key: 'p', bubbles: true}))")
    ok(esperar(w, "document.getElementById('dlg-previa').open", 5), "la tecla P abre el cuadro")
    w.evaluate_js("document.getElementById('vp-cancelar').click()")
    ok(esperar(w, "!document.getElementById('dlg-previa').open || !document.getElementById('vp-lista').hidden", 60), "se puede cancelar (o ya había terminado)")
    if js(w, "document.getElementById('dlg-previa').open"):
        w.evaluate_js("document.getElementById('vp-cerrar').click()")
    ok(esperar(w, "!document.getElementById('dlg-previa').open", 5), "el cuadro se cierra")
    ok(js(w, "document.getElementById('vp-video').getAttribute('src') === null"), "no queda un video colgado")

    print("=== 4. con efectos de IA avisa antes ===")
    from motor import caras, fondo
    if caras.falta() or fondo.falta():
        print("  SALTEADA  faltan los modelos de caras o de fondo", flush=True)
    else:
        API_EN_USO.proyecto.agregar_efecto(API_EN_USO.proyecto.pistas[0]["clips"][0]["id"], "quitar_fondo_ia", {})
        w.evaluate_js("document.getElementById('btn-previa').click()")
        ok(esperar(w, "document.getElementById('dlg-previa').open && !document.getElementById('vp-aviso').hidden", 30), "primero avisa")
        texto = js(w, "document.getElementById('vp-aviso-texto').textContent")
        ok("puede tardar unos" in texto, "y dice cuánto puede tardar", texto)
        ok(not API_EN_USO.tr_previa.corriendo(), "sin haber empezado nada")
        w.evaluate_js("document.getElementById('vp-no').click()")
        ok(esperar(w, "!document.getElementById('dlg-previa').open", 5) and not API_EN_USO.tr_previa.corriendo(), "Cancelar cierra y no arma nada")
        w.evaluate_js("document.getElementById('btn-previa').click()")
        esperar(w, "!document.getElementById('vp-aviso').hidden && document.getElementById('dlg-previa').open", 30)
        w.evaluate_js("document.getElementById('vp-seguir').click()")
        ok(esperar(w, "!document.getElementById('vp-armando').hidden", 10), "«Armar igual» empieza a armarla")
        ok(abrir(w, musica), "se abre otro archivo mientras arma")
        t0 = time.time()
        while API_EN_USO.tr_previa.corriendo() and time.time() - t0 < 8:
            time.sleep(0.2)
        estado = API_EN_USO.tr_previa.estado()["estado"]
        ok(estado == "cancelado" and not js(w, "document.getElementById('dlg-previa').open"), "se cancela y el cuadro se cierra", estado)

    print("=== 5. agrandar no va en la muestra ===")
    ok(abrir(w, src), "vuelve al video")
    clip_v = API_EN_USO.proyecto.pistas[0]["clips"][0]
    for e in list(clip_v["efectos"]):
        API_EN_USO.proyecto.quitar_efecto(clip_v["id"], e["id"])
    API_EN_USO.proyecto.agregar_efecto(clip_v["id"], "mejorar_resolucion", {"escala": "2"})
    w.evaluate_js("document.getElementById('btn-previa').click()")
    ok(esperar(w, "!document.getElementById('vp-lista').hidden", 90), "arma la muestra sin pedir confirmación")
    ok(js(w, "!document.getElementById('vp-sin-agrandar').hidden"), "y dice que no incluye el agrandado")
    ok(any(e["tipo"] == "mejorar_resolucion" for e in API_EN_USO.proyecto.pistas[0]["clips"][0]["efectos"]), "el proyecto lo conserva")
    w.evaluate_js("document.getElementById('vp-cerrar').click()")
    ok(esperar(w, "!document.getElementById('dlg-previa').open", 5), "se cierra")

    print("=== 6. otro pedido mientras exporta, y solo audio ===")
    ok(abrir(w, musica), "abre un audio")
    ok(js(w, "!document.getElementById('btn-previa').hidden && !document.getElementById('btn-previa').disabled"), "en un proyecto de solo audio el botón está")
    clip_a = next(c for x in API_EN_USO.proyecto.pistas for c in x["clips"])
    API_EN_USO.proyecto.agregar_efecto(clip_a["id"], "ecualizador", {"b400": -9})
    w.evaluate_js("document.dispatchEvent(new KeyboardEvent('keydown', {code: 'KeyP', key: 'p', bubbles: true}))")
    ok(esperar(w, "document.getElementById('dlg-previa').open", 5), "y la tecla P abre el cuadro")
    ok(esperar(w, "!document.getElementById('vp-lista').hidden", 90), "arma la muestra del audio", str(API_EN_USO.tr_previa.estado()))
    ok(esperar(w, "document.getElementById('vp-video').duration > 0 && !document.getElementById('vp-video').error", 20), "y se puede reproducir")
    ok(esperar(w, "document.getElementById('vp-video').currentTime > 0.3", 10), "suena sola", str(js(w, "document.getElementById('vp-video').currentTime")))
    ok(js(w, "document.querySelector('#dlg-previa video').getBoundingClientRect().height < 100"), "sin un cuadro negro vacío")
    ok(js(w, "document.getElementById('sin-audio').hidden"), "no aparece «Este video no tiene pista de audio»")
    w.evaluate_js("document.getElementById('vp-cerrar').click()")
    ok(esperar(w, "!document.getElementById('dlg-previa').open", 5), "se cierra")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    global API_EN_USO
    api = API_EN_USO = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-previa-app-cache-"), "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1280, height=860)
        webview.start(correr, webview.windows[0])
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
