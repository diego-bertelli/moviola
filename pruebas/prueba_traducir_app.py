# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fase 17 en la interfaz, con la ventana REAL y el traductor de mentira (pruebas/falso_traducir.py): el bloque «Traducir» del
diálogo Subtítulos, que aparece cuando hay frases, ofrece los idiomas que se pueden, traduce con barra de avance, deja todo
en un paso de «Deshacer», y dice qué falta si no hay modelos.

Uso:  python -I pruebas/prueba_traducir_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-traducir-app-"), "ajustes.json")
FALSO = os.path.join(AQUI, "falso_traducir.py")
os.environ["MOVIOLA_ARGOS"] = FALSO

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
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


def correr(w):
    try:
        _correr(w)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def textos(w):
    return js(w, "S.proy.subtitulos.frases.map(f => f.texto)")


def _correr(w):
    time.sleep(3)
    video = ex.crear_fuente(os.path.join(ex.TMP, "traducir-app.mp4"), dur=10)
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.ruta === " + json.dumps(video) + " && document.getElementById('cargando').hidden", 60), "abre el video")

    print("=== 1. sin frases no aparece ===")
    w.evaluate_js("document.getElementById('btn-subtitulos').click()")
    ok(esperar(w, "document.getElementById('dlg-subtitulos').open", 10), "se abre Subtítulos")
    ok(js(w, "document.getElementById('sub-traducir').hidden"), "sin frases, el bloque «Traducir» no se ve")

    print("=== 2. traducir ===")
    for a, b, t in ((0.5, 2.0, "Hola a todos,"), (2.1, 3.5, "esto es una prueba."), (5.0, 6.0, "Chau")):
        w.evaluate_js("operar('subtitulo_agregar', [%s, %s, %s])" % (a, b, json.dumps(t)))
        time.sleep(0.4)
    ok(esperar(w, "S.proy.subtitulos.frases.length === 3 && !document.getElementById('sub-traducir').hidden", 10),
       "con frases, aparece el bloque «Traducir»")
    e = js(w, "({de: [...document.getElementById('sub-trad-de').options].map(o => o.value), a: [...document.getElementById('sub-trad-a').options].map(o => o.value), vde: document.getElementById('sub-trad-de').value, va: document.getElementById('sub-trad-a').value, nombre: document.getElementById('sub-trad-a').selectedOptions[0].textContent})")
    ok(e["de"] == ["en", "es"] and e["vde"] == "es" and e["a"] == ["en", "fr"] and e["va"] == "en" and e["nombre"] == "Inglés",
       "ofrece de español a inglés o francés (por el inglés), y empieza en español → inglés", str(e))
    w.evaluate_js("(() => { const s = document.getElementById('sub-trad-de'); s.value = 'en'; s.dispatchEvent(new Event('change')); })()")
    ok(js(w, "[...document.getElementById('sub-trad-a').options].map(o => o.value)") == ["es", "fr"], "al cambiar el origen, cambian los destinos")
    w.evaluate_js("(() => { const s = document.getElementById('sub-trad-de'); s.value = 'es'; s.dispatchEvent(new Event('change')); document.getElementById('sub-trad-a').value = 'fr'; })()")
    w.evaluate_js("document.getElementById('sub-trad-ya').click()")
    ok(esperar(w, "S.proy.subtitulos.frases[0].texto.endsWith('/fr')", 20), "traduce", str(textos(w)))
    t = textos(w)
    ok(t == ["HOLA/fr A/fr TODOS,/fr", "ESTO/fr ES/fr UNA/fr PRUEBA./fr", "CHAU/fr"], "cada frase con su parte, en francés", str(t))
    ok(js(w, "S.proy.subtitulos.frases.map(f => [f.inicio, f.fin])") == [[0.5, 2.0], [2.1, 3.5], [5.0, 6.0]], "sin tocar los tiempos")
    ok(esperar(w, "[...document.querySelectorAll('#avisos .aviso__texto')].some(x => x.textContent.includes('francés'))", 5), "avisa que quedó en francés")
    ok(js(w, "[...document.querySelectorAll('#sub-lista .sub__texto')].map(x => x.value)") == t, "la lista muestra el texto traducido")
    ok(js(w, "document.getElementById('sub-trad-progreso').hidden && !document.getElementById('sub-trad-ya').hidden"), "la barra se va y vuelve el botón")
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, "S.proy.subtitulos.frases[0].texto === 'Hola a todos,'", 10), "un «Deshacer» vuelve al original", str(textos(w)))

    print("=== 3. sin modelos ===")
    w.evaluate_js("document.getElementById('sub-cerrar').click()")
    os.environ["MOVIOLA_ARGOS"] = tempfile.mkdtemp(prefix="prueba-traducir-vacia-")
    w.evaluate_js("document.getElementById('btn-subtitulos').click()")
    ok(esperar(w, "document.getElementById('dlg-subtitulos').open", 10), "se vuelve a abrir")
    e = js(w, "({motivo: document.getElementById('sub-trad-motivo').textContent, ve: !document.getElementById('sub-trad-motivo').hidden, campos: document.getElementById('sub-campos-trad').hidden, boton: document.getElementById('sub-trad-ya').disabled})")
    ok(e["ve"] and "Argos" in e["motivo"] and e["campos"] and e["boton"], "dice qué falta y no deja traducir", e["motivo"][:70])
    os.environ["MOVIOLA_ARGOS"] = FALSO
    w.evaluate_js("document.getElementById('sub-cerrar').click()")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-traducir-app-cache-"), "cache")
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
