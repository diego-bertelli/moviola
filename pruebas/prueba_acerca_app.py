# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""«Acerca de Moviola»: los datos del motor (version, autoria, licencia, herramientas) y el dialogo en la ventana REAL (boton «i», enlace de la
pantalla de inicio, F1, cerrar, «Ver la licencia»), tambien en un celular.

Uso:  python -I pruebas/prueba_acerca_app.py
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
TMP = tempfile.mkdtemp(prefix="prueba-acerca-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402
from ventana_css import poner  # noqa: E402

fallos = []
HERRAMIENTAS = ["FFmpeg", "Transcribir (whisper)", "Bajar de YouTube (yt-dlp)", "Limpiar la voz (DeepFilterNet)",
                "Mejorar la resolución (Real-ESRGAN)", "Cámara lenta con IA (RIFE)", "Caras (YuNet)",
                "Quitar el fondo (RobustVideoMatting)", "Separar voz y música (Demucs)",
                "Traducir subtítulos (Argos Translate)", "Seguir objetos (SAM 2)"]
abiertos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def js(w, expresion):
    r = w.evaluate_js("JSON.stringify((() => { return " + expresion + "; })())")
    return json.loads(r) if r else None


def esperar(w, condicion, tiempo=20.0, paso=0.2):
    t0 = time.time()
    while time.time() - t0 < tiempo:
        try:
            if js(w, condicion):
                return True
        except Exception:
            pass
        time.sleep(paso)
    return False


def correr(w, api):
    try:
        _correr(w, api)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, api):
    time.sleep(3)
    print("=== 1. los datos del motor ===")
    d = api.acerca_de()
    ok(d["nombre"] == "Moviola" and d["version"] == app.VERSION and d["licencia"].startswith("GNU GPL v3") and "Diego Bertelli" in d["autores"] and "Claude" in d["autores"],
       "nombre, version, licencia y autores", "%s %s" % (d["nombre"], d["version"]))
    ok([h["nombre"] for h in d["herramientas"]] == HERRAMIENTAS and all(isinstance(h["hay"], bool) and h["detalle"] for h in d["herramientas"]),
       "dice si estan FFmpeg, whisper, yt-dlp, DeepFilterNet, Real-ESRGAN y RIFE (y por que no, si faltan)", str([(h["nombre"], h["hay"]) for h in d["herramientas"]]))
    ok(d["herramientas"][0]["hay"], "FFmpeg esta (si no, nada de esto andaria)", d["herramientas"][0]["detalle"])
    ok(any("PyAV" in c["nombre"] for c in d["componentes"]) and any("pywebview" in c["nombre"] for c in d["componentes"]) and all(c["licencia"] for c in d["componentes"]), "lista los componentes libres con su licencia")
    ok({"nombre": "lottie-web 5.13.0", "licencia": "MIT"} in d["componentes"], "entre ellos lottie-web, que va adentro del programa (dibuja las animaciones)")
    ok(os.path.isfile(os.path.join(app.AQUI, "LICENSE")), "el archivo LICENSE esta junto al programa")

    print("=== 2. el dialogo ===")
    ok(js(w, "!document.getElementById('btn-acerca').hidden") and js(w, "!document.getElementById('btn-acerca-inicio').hidden"), "hay un boton «i» en el encabezado y un enlace en la pantalla de inicio")
    w.evaluate_js("document.getElementById('btn-acerca').click()")
    ok(esperar(w, "document.getElementById('dlg-acerca').open"), "el boton «i» abre «Acerca de»")
    e = js(w, "({v: document.getElementById('ac-version').textContent, a: document.getElementById('ac-autores').textContent, l: document.getElementById('ac-licencia').textContent, g: document.getElementById('ac-garantia').textContent, items: [...document.querySelectorAll('#ac-herramientas li')].map(x => [x.className.includes('--si'), x.querySelector('b').textContent]), comp: document.getElementById('ac-componentes').textContent})")
    ok(e["v"].startswith("Versión " + app.VERSION) and "Diego Bertelli" in e["a"] and "GPL" in e["l"] and "SIN NINGUNA GARANTÍA" in e["g"], "muestra la version, quien lo hizo, la licencia y que no tiene garantia", str(e["v"]))
    ok([x[1] for x in e["items"]] == HERRAMIENTAS and [x[0] for x in e["items"]] == [h["hay"] for h in d["herramientas"]], "y que herramientas hay en esta PC, igual que dice el motor", str(e["items"]))
    ok("PyAV" in e["comp"] and "(BSD)" in e["comp"], "con los componentes que usa", e["comp"][:60])
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'F1', bubbles: true, cancelable: true}))")
    time.sleep(0.5)
    ok(not js(w, "document.getElementById('dlg-acerca').open"), "F1 con el dialogo abierto lo cierra")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'F1', bubbles: true, cancelable: true}))")
    ok(esperar(w, "document.getElementById('dlg-acerca').open"), "y F1 lo abre")

    print("=== 3. ver la licencia ===")
    # desde el codigo fuente solo esta LICENSE (sin extension): va al Bloc de notas, no al «¿con que lo abro?» de Windows
    real = getattr(os, "startfile", None)
    real_popen = app.subprocess.Popen
    os.startfile = lambda ruta: abiertos.append(ruta)
    app.subprocess.Popen = lambda args, *a, **k: abiertos.append(list(args))
    try:
        w.evaluate_js("document.getElementById('ac-licencia-ver').click()")
        time.sleep(0.8)
    finally:
        app.subprocess.Popen = real_popen
        if real is not None:
            os.startfile = real
    # en Windows, con el Bloc de notas; en Linux, con lo que tenga el sistema (xdg-open)
    visor = "notepad.exe" if os.name == "nt" else "xdg-open"
    ok(len(abiertos) == 1 and isinstance(abiertos[0], list) and os.path.basename(abiertos[0][0]).lower() == visor
       and abiertos[0][1:] == [os.path.join(app.AQUI, "LICENSE")], "«Ver la licencia» abre LICENSE del programa (y solo ese) con " + visor, str(abiertos))
    ok(js(w, "document.getElementById('ac-error').hidden"), "(sin error)")
    # en el teléfono el archivo esta en la carpeta privada de la app y ninguna otra puede abrirlo: la licencia se lee en el dialogo
    import api.sistema as sistema_mod
    real_android = sistema_mod.es_android
    sistema_mod.es_android = lambda: True
    try:
        w.evaluate_js("document.getElementById('ac-licencia-ver').click()")
        ok(esperar(w, "!document.getElementById('ac-licencia-texto').hidden"), "en el telefono, «Ver la licencia» la muestra en el dialogo")
        ok("GNU GENERAL PUBLIC LICENSE" in js(w, "document.getElementById('ac-licencia-texto').textContent"), "con el texto de la GPL")
        ok(len(abiertos) == 1, "y no abre ninguna otra app", str(abiertos))
        w.evaluate_js("document.getElementById('ac-licencia-ver').click()")
        ok(esperar(w, "document.getElementById('ac-licencia-texto').hidden"), "otro toque la esconde")
    finally:
        sistema_mod.es_android = real_android
    w.evaluate_js("document.getElementById('ac-cerrar').click()")
    time.sleep(0.4)
    ok(not js(w, "document.getElementById('dlg-acerca').open"), "«Cerrar» cierra")
    w.evaluate_js("document.getElementById('btn-acerca-inicio').click()")
    ok(esperar(w, "document.getElementById('dlg-acerca').open"), "el enlace de la pantalla de inicio tambien lo abre")
    w.evaluate_js("document.getElementById('ac-cerrar').click()")
    time.sleep(0.4)

    print("=== 4. en un celular ===")
    poner(w, 390, 844)
    time.sleep(1.0)
    b = js(w, "(() => { const r = document.getElementById('btn-acerca').getBoundingClientRect(); return {l: Math.round(r.left), r: Math.round(r.right), iw: window.innerWidth}; })()")
    ok(b["l"] >= 0 and b["r"] <= b["iw"] + 1, "el boton «i» se ve en un celular", str(b))
    w.evaluate_js("document.getElementById('btn-acerca').click()")
    time.sleep(1.0)
    d2 = js(w, "(() => { const r = document.getElementById('dlg-acerca').getBoundingClientRect(); return {l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), iw: window.innerWidth, ih: window.innerHeight, abierto: document.getElementById('dlg-acerca').open}; })()")
    ok(d2["abierto"] and d2["l"] >= 0 and d2["r"] <= d2["iw"] + 1 and d2["b"] <= d2["ih"] + 1, "y el dialogo entra entero", str(d2))
    w.evaluate_js("document.getElementById('ac-cerrar').click()")
    poner(w, 1400, 900)

    print("=== 5. el idioma, a la vista en la pantalla de inicio ===")
    from motor import idiomas
    VER = ("(() => { const s = document.getElementById('ini-idioma'), r = s.getBoundingClientRect(), t = document.getElementById('bienvenida').getBoundingClientRect();"
           " const m = document.elementFromPoint(r.left + 20, r.top + r.height / 2);"
           " return {opciones: [...s.options].map((o) => [o.value, o.textContent]), valor: s.value, tocable: m === s, adentro: r.left >= t.left && r.right <= t.right + 0.5 && r.top >= t.top && r.bottom <= t.bottom,"
           " abajo: Math.round(r.bottom), alto: innerHeight, lang: document.documentElement.lang}; })()")
    # los botones de la tarjeta: ninguno se sale de ella ni pisa al de al lado
    BOTONES = ("(() => { const t = document.getElementById('bienvenida').getBoundingClientRect(), b = [...document.querySelectorAll('.bienvenida__botones .boton')].filter((x) => x.offsetParent).map((x) => [x.textContent, x.getBoundingClientRect()]);"
               " const mal = b.filter((x) => x[1].left < t.left || x[1].right > t.right).map((x) => x[0]);"
               " b.forEach((x, i) => b.slice(i + 1).forEach((y) => { const p = x[1], q = y[1]; if (p.left < q.right - 1 && q.left < p.right - 1 && p.top < q.bottom - 1 && q.top < p.bottom - 1) mal.push(x[0] + ' / ' + y[0]); }));"
               " return {cuantos: b.length, mal}; })()")
    ok(esperar(w, "innerWidth > 1300", 5), "(la ventana vuelve a su tamano)")
    e = js(w, VER)
    ok(e["opciones"] == [list(x) for x in idiomas.IDIOMAS] and e["valor"] == e["lang"] == "es-AR", "estan los diez idiomas, cada uno con su nombre, y marcado el que esta puesto", str(e["opciones"])[:120])
    ok(e["tocable"] and e["adentro"], "se ve y se puede tocar, adentro de la tarjeta", str({k: e[k] for k in ("tocable", "adentro", "abajo", "alto")}))
    ok(esperar(w, "!document.getElementById('btn-editar-foto').hidden", 10) and js(w, BOTONES) == {"cuantos": 8, "mal": []}, "y los ocho botones entran en la tarjeta sin pisarse", str(js(w, BOTONES)))
    w.evaluate_js("(() => { const s = document.getElementById('ini-idioma'); s.value = 'de'; s.dispatchEvent(new Event('change', {bubbles: true})); })()")
    time.sleep(2.0)                                 # se vuelve a cargar: preguntarle en el medio llena la salida de errores de pywebview
    ok(esperar(w, "document.readyState === 'complete' && document.documentElement.lang === 'de' && document.getElementById('btn-abrir').textContent === 'Ein Video bearbeiten'", 20),
       "elegir «Deutsch» la vuelve a cargar en aleman", str(js(w, "[document.documentElement.lang, document.getElementById('btn-abrir').textContent]")))
    ok(json.load(open(os.environ["EDITOR_AJUSTES"], encoding="utf-8")).get("idioma") == "de" and js(w, "document.getElementById('ini-idioma').value") == "de", "queda guardado y marcado")
    esperar(w, "!document.getElementById('btn-editar-foto').hidden", 10)
    time.sleep(0.5)
    ok(js(w, BOTONES) == {"cuantos": 8, "mal": []}, "en aleman, que es mas largo, los botones tampoco se pisan ni se salen", str(js(w, BOTONES)))
    poner(w, 400, 760)
    time.sleep(0.8)
    e = js(w, VER)
    ok(e["tocable"] and e["adentro"] and e["abajo"] <= e["alto"], "en un celular se ve sin desplazar la pagina", str({k: e[k] for k in ("tocable", "adentro", "abajo", "alto")}))
    ok(js(w, BOTONES)["mal"] == [], "y los botones entran", str(js(w, BOTONES)))
    # si no se puede guardar, lo dice ahi mismo y vuelve al que estaba
    w.evaluate_js("window.__llamar = window.llamar; window.llamar = (n, a) => n === 'idioma_elegir' ? Promise.resolve({error: 'No pude guardar el idioma.'}) : window.__llamar(n, a);"
                  " (() => { const s = document.getElementById('ini-idioma'); s.value = 'fr'; s.dispatchEvent(new Event('change', {bubbles: true})); })()")
    ok(esperar(w, "document.getElementById('avisos').textContent.length > 5 && document.getElementById('ini-idioma').value === 'de' && !document.getElementById('ini-idioma').disabled", 5),
       "si no se pudo guardar, avisa y queda el de antes", str(js(w, "document.getElementById('avisos').textContent")))
    w.evaluate_js("window.llamar = window.__llamar")
    api.idioma_elegir("es-AR")
    poner(w, 1400, 900)

    print("=== 6. errores ===")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=900)
        webview.start(correr, (webview.windows[0], api))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
