# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fase 15 en la interfaz, con la ventana REAL y el detector de mentira (pruebas/falso_caras.py): «Difuminar caras» con su
botón «Ver las caras en este cuadro», el encuadre «Seguir a la persona» al exportar en vertical, el aviso si no encontró caras
y lo que se ve si falta el modelo.

Uso:  python -I pruebas/prueba_caras_app.py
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-caras-app-"), "ajustes.json")
os.environ["MOVIOLA_CARAS"] = os.path.join(AQUI, "falso_caras.py")

import av  # noqa: E402
import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_caras as pc  # noqa: E402
import prueba_exportar as ex  # noqa: E402

fallos = []
SALIDA = tempfile.mkdtemp(prefix="prueba-caras-app-salida-")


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


def elegir_clip(w):
    w.evaluate_js("""(() => { const c = S.proy.pistas.find(x => x.id === 'V1').clips[0];
                       S.sel = {grupo: c.grupo, clip: c.id}; actualizarSeleccion(); })()""")
    time.sleep(0.6)


def correr(w):
    try:
        _correr(w)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def exportar(w, formato, encuadre):
    w.evaluate_js("document.getElementById('btn-exportar').click()")
    ok(esperar(w, "document.getElementById('dlg-exportar').open && !document.getElementById('exp-armar').hidden", 10), "se abre Exportar")
    w.evaluate_js("document.querySelector('[data-formato=\"%s\"]').click()" % formato)
    w.evaluate_js("document.querySelector('[data-encuadre=\"%s\"]').click()" % encuadre)
    time.sleep(0.3)
    w.evaluate_js("X.carpeta = %s" % json.dumps(SALIDA))
    w.evaluate_js("document.getElementById('exp-iniciar').click()")
    return esperar(w, "!document.getElementById('exp-resultado').hidden", 180)


def _correr(w):
    time.sleep(3)
    video = pc.crear(os.path.join(ex.TMP, "caras-app.mp4"))
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.ruta === " + json.dumps(video) + " && document.getElementById('cargando').hidden", 60), "abre el video")

    print("=== 1. el efecto ===")
    ok(esperar(w, "fx.catalogo && !!fx.catalogo.difuminar_caras", 10), "«Difuminar caras» está en el catálogo")
    e = js(w, "fx.catalogo.difuminar_caras")
    ok([p["id"] for p in e["params"]] == ["forma", "margen", "sensibilidad", "chicas"] and "Ningún detector" in e["aviso"],
       "con forma, margen, qué buscar y caras lejanas, y avisa que se le pueden escapar", str([p["id"] for p in e["params"]]))
    w.evaluate_js("operar('agregar_efecto', [S.proy.pistas.find(x => x.id === 'V1').clips[0].id, 'difuminar_caras', {forma: 'tapar', margen: 50}])")
    ok(esperar(w, "S.proy.pistas.find(x => x.id === 'V1').clips[0].efectos.some(e => e.tipo === 'difuminar_caras')", 10), "se agrega al clip")
    elegir_clip(w)
    ok(esperar(w, "!!document.querySelector('[data-fxk$=\":ver-caras\"]')", 10), "la tarjeta tiene «Ver las caras en este cuadro»")
    w.evaluate_js("irA(30)")
    time.sleep(0.5)
    w.evaluate_js("document.querySelector('[data-fxk$=\":ver-caras\"]').click()")
    ok(esperar(w, "(() => { const i = document.querySelector('.fx__caras-img'); return i && !i.hidden && i.src.startsWith('data:image/png'); })()", 30),
       "muestra el cuadro con las caras marcadas")
    ok(esperar(w, "document.querySelector('.fx__caras [role=status]').textContent.includes('1 cara')", 5), "y dice cuántas encontró",
       js(w, "document.querySelector('.fx__caras [role=status]').textContent"))

    print("=== 2. seguir a la persona ===")
    ok(exportar(w, "vertical", "seguir"), "exporta en vertical siguiendo a la persona")
    salidas = [os.path.join(SALIDA, f) for f in os.listdir(SALIDA) if f.endswith(".mp4")]
    ok(len(salidas) == 1, "dejó el archivo", str(os.listdir(SALIDA)))
    if salidas:
        with av.open(salidas[0]) as c:
            cs = [f.to_ndarray(format="rgb24") for f in c.decode(c.streams.video[0])]
        ok(cs[0].shape[:2] == (1920, 1080) and max(pc.amarillos(x) for x in cs) < 100, "vertical y con la cara tapada", "%s, %d px amarillos" % (cs[0].shape, max(pc.amarillos(x) for x in cs)))
    ok(not js(w, "document.getElementById('exp-resultado-aviso').textContent.includes('ninguna cara')"), "no avisa que faltaron caras")
    w.evaluate_js("document.getElementById('exp-otra').click()")
    time.sleep(0.5)
    e = js(w, """({nota: document.getElementById('exp-seguir-nota').textContent, visible: !document.getElementById('exp-seguir-nota').hidden,
                   foco: !document.getElementById('exp-foco').hidden})""")
    ok(e["visible"] and "detrás de las caras" in e["nota"] and e["foco"], "con «Seguir» explica qué hace y deja elegir la posición", e["nota"][:60])

    print("=== 3. si falta el modelo ===")
    w.evaluate_js("document.getElementById('dlg-exportar').close()")
    os.environ["MOVIOLA_CARAS"] = os.path.join(ex.TMP, "no-existe.onnx")
    w.evaluate_js("cargarCatalogoEfectos()")
    ok(esperar(w, "fx.faltaCaras.includes('YuNet')", 10), "el catálogo dice que falta YuNet")
    elegir_clip(w)
    ok(esperar(w, "!document.querySelector('[data-fxk$=\":ver-caras\"]') && [...document.querySelectorAll('#fx-video .fx__nota')].some(n => n.textContent.includes('YuNet'))", 10),
       "la tarjeta avisa qué falta y no ofrece ver las caras")
    w.evaluate_js("document.getElementById('btn-exportar').click()")
    ok(esperar(w, "document.getElementById('dlg-exportar').open", 10), "se abre Exportar")
    w.evaluate_js("document.querySelector('[data-formato=\"vertical\"]').click()")
    time.sleep(0.3)
    e = js(w, """({apagado: document.querySelector('[data-encuadre="seguir"]').disabled, nota: document.getElementById('exp-seguir-nota').textContent})""")
    ok(e["apagado"] and "YuNet" in e["nota"], "«Seguir a la persona» queda apagado y dice por qué", e["nota"][:70])
    os.environ["MOVIOLA_CARAS"] = os.path.join(AQUI, "falso_caras.py")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-caras-app-cache-"), "cache")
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
