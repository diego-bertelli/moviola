# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Elegir un objeto con un clic y seguirlo (fase 19), con la ventana REAL y el rastreador de mentira (pruebas/falso_objetos.py).

Uso:  python -I pruebas/prueba_objetos_app.py

El video es el de prueba_objetos.py: un disco rojo que cruza la imagen, y se sabe dónde está en cada segundo. Se comprueba que:
  1. «Marcar uno nuevo en el visor…» abre la barra, un clic sobre el disco lo pinta, y uno afuera o con Mayús dice qué hacer;
  2. «Seguirlo en todo el clip» lo sigue, queda elegido en el efecto, y la mancha del visor va con el disco;
  3. se puede cancelar mientras lo sigue, y salir con Escape sin que quede nada;
  4. el logo se pega al objeto;
  5. sin el modelo, el botón está apagado y dice por qué.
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
TMP = tempfile.mkdtemp(prefix="prueba-objetos-app-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

from PIL import Image  # noqa: E402

import app  # noqa: E402
import prueba_objetos as po  # noqa: E402  (deja puesto el rastreador de mentira)
from prueba_pistas_app import esperar, ir, js  # noqa: E402

fallos = []
AVISOS = "[...document.querySelectorAll('#avisos .aviso__texto')].map((a) => a.textContent).join(' | ')"
TEXTO = "((document.querySelector('.marca-texto') || {}).textContent || '')"
CLIP = "S.proy.pistas.find((p) => p.id === 'V1').clips[0]"


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def tocar_imagen(w, x, y, mayus=False):
    """Un clic en el punto (x, y) de la imagen, en píxeles del video."""
    w.evaluate_js("""((fx, fy, mayus) => { const r = medioVisor().getBoundingClientRect();
        document.getElementById('objetos-visor').dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, cancelable: true, button: 0, shiftKey: mayus,
            clientX: r.left + fx * r.width, clientY: r.top + fy * r.height})); })(%.6f, %.6f, %s)""" % (x / po.W, y / po.H, json.dumps(mayus)))


def boton_de_la_barra(w, texto):
    return js(w, "(() => { const b = [...document.querySelectorAll('.marca-barra button')].find((x) => x.textContent === %s); if (!b || b.disabled) return false; b.click(); return true; })()" % json.dumps(texto))


def tocar(w, final):
    """Aprieta el botón de una tarjeta de efecto, por cómo termina su nombre interno."""
    return js(w, "(() => { const b = [...document.querySelectorAll('button[data-fxk]')].find((x) => x.dataset.fxk.endsWith(%s)); if (!b || b.disabled) return false; b.click(); return true; })()" % json.dumps(final))


def mancha(w):
    """El centro de la mancha del visor, en píxeles del video."""
    return js(w, """(() => { const d = document.querySelector('.mancha-objeto'); if (!d) return null; const r = medioVisor().getBoundingClientRect(), b = d.getBoundingClientRect();
        return [(b.left + b.width / 2 - r.left) / r.width * %d, (b.top + b.height / 2 - r.top) / r.height * %d]; })()""" % (po.W, po.H))


def _correr(w, video):
    time.sleep(3)
    w.evaluate_js("abrir(" + json.dumps(video) + ")")
    ok(esperar(w, "S.proy && S.proy.pistas.some((p) => p.id === 'V1' && p.clips.length === 1) && fx.catalogo && fx.catalogo.difuminar_objeto", 60), "abre el video")
    w.evaluate_js("S.sel = {grupo: %s.grupo, clip: %s.id}; actualizarSeleccion(); operar('agregar_efecto', [%s.id, 'difuminar_objeto'])" % (CLIP, CLIP, CLIP))
    ok(esperar(w, "%s.efectos.length === 1 && [...document.querySelectorAll('button[data-fxk]')].some((b) => b.dataset.fxk.endsWith(':marcar'))" % CLIP, 10), "«Difuminar un objeto», con su botón para marcar")

    print("=== 1. marcar ===")
    ir(w, 2.0)
    time.sleep(0.8)
    ok(tocar(w, ":marcar") and esperar(w, TEXTO + ".startsWith('Tocá el objeto')", 5), "el botón abre la barra y dice qué hacer", js(w, TEXTO))
    ok(js(w, "[...document.querySelectorAll('.marca-barra button')].find((x) => x.textContent === 'Seguirlo en todo el clip').disabled"), "sin marcar nada, «Seguirlo» está apagado")
    cx, cy = po.centro_real(2.0)
    tocar_imagen(w, cx, cy, mayus=True)
    ok(esperar(w, TEXTO + ".includes('sin Mayús')", 5), "un primer clic con Mayús: dice que el primero va sobre el objeto", js(w, TEXTO))
    boton_de_la_barra(w, "Borrar los clics")
    tocar_imagen(w, cx, cy)
    ok(esperar(w, "obj.marca && obj.marca.caja && obj.marca.png", 20), "un clic sobre el disco lo encuentra", js(w, TEXTO))
    caja = js(w, "obj.marca.caja")
    c = ((caja[0] + caja[2]) / 2 * po.W, (caja[1] + caja[3]) / 2 * po.H)
    ok(abs(c[0] - cx) < 6 and abs(c[1] - cy) < 6, "y lo pintado está donde está el disco", "%s, el disco en %s" % ([round(v) for v in c], [round(cx), round(cy)]))
    ok(js(w, "!document.querySelector('.marca-mascara').hidden && document.querySelectorAll('.marca-punto').length === 1"), "se ven la mancha de color y el punto del clic")
    ir(w, 3.0)
    ok(esperar(w, "obj.marca && obj.marca.puntos.length === 0 && !obj.marca.caja", 5), "si se mueve la línea roja, los clics del otro cuadro se borran")
    w.evaluate_js("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
    ok(esperar(w, "!obj.marca && !document.querySelector('.marca-barra') && !document.querySelector('.marca-punto')", 5), "Escape sale y no deja nada puesto")

    print("=== 2. cancelar a mitad de camino ===")
    os.environ["FALSO_OBJETOS_LENTO"] = "0.4"
    ir(w, 2.0)
    time.sleep(0.6)
    tocar(w, ":marcar")
    tocar_imagen(w, cx, cy)
    esperar(w, "obj.marca && obj.marca.caja", 20)
    ok(boton_de_la_barra(w, "Seguirlo en todo el clip") and esperar(w, "obj.siguiendo && " + TEXTO + ".startsWith('Siguiendo el objeto')", 10), "«Seguirlo en todo el clip» muestra el avance", js(w, TEXTO))
    time.sleep(1.0)
    ok(boton_de_la_barra(w, "Cancelar") and esperar(w, "!obj.siguiendo && " + TEXTO + ".startsWith('Cancelado')", 20), "y se puede cancelar", js(w, TEXTO))
    ok(js(w, "Object.keys(S.proy.objetos || {}).length") == 0, "cancelado no guarda ningún objeto")
    os.environ.pop("FALSO_OBJETOS_LENTO")

    print("=== 3. seguirlo ===")
    ok(boton_de_la_barra(w, "Seguirlo en todo el clip") and esperar(w, "Object.keys(S.proy.objetos || {}).length === 1 && !obj.marca", 60), "se vuelve a pedir desde ahí, y lo sigue", js(w, TEXTO))
    ok(esperar(w, "%s.efectos[0].params.objeto === Object.keys(S.proy.objetos)[0]" % CLIP, 10), "el objeto queda elegido en el efecto")
    ok(esperar(w, "(" + AVISOS + ").includes('Listo: lo vi en ')", 5), "y dice en cuántos cuadros lo vio", js(w, AVISOS)[:120])
    lejos = []
    for s in (0.6, 1.5, 2.4, 3.3):
        ir(w, s)
        time.sleep(0.7)
        m, (x, y) = mancha(w), po.centro_real(js(w, "tiempoDe(S.cuadro)"))
        lejos.append(999 if m is None else round(float(max(abs(m[0] - x), abs(m[1] - y))), 1))
    ok(max(lejos) < 14, "la mancha del visor va con el disco", "a %s px en cuatro momentos" % lejos)

    print("=== 4. pegar el logo ===")
    logo = os.path.join(TMP, "logo.png")
    Image.new("RGBA", (60, 60), (30, 200, 60, 255)).save(logo)
    w.evaluate_js("operar('agregar_efecto', [%s.id, 'superponer', {archivo: %s}])" % (CLIP, json.dumps(logo)))
    ok(esperar(w, "%s.efectos.length === 2 && [...document.querySelectorAll('button[data-fxk]')].some((b) => b.dataset.fxk.endsWith(':pegar-ya'))" % CLIP, 10), "el logo ofrece pegarse al objeto")
    ok(tocar(w, ":pegar-ya") and esperar(w, "(" + AVISOS + ").includes('El logo sigue al objeto: ')", 15), "«Pegar» lo hace y lo dice", js(w, AVISOS)[-120:])
    claves = js(w, "%s.efectos[1].claves" % CLIP) or {}
    ok(len(claves) >= 2 and min(len(v) for v in claves.values()) >= 4, "y el logo queda con claves de lugar", str({k: len(v) for k, v in claves.items()}))

    print("=== 5. sin el modelo ===")
    w.evaluate_js("fx.faltaObjetos = 'Falta el modelo de prueba.'; pintarInspector()")
    time.sleep(0.5)
    d = js(w, "(() => { const b = [...document.querySelectorAll('button[data-fxk]')].find((x) => x.dataset.fxk.endsWith(':marcar')); return b && [b.disabled, b.title, b.parentElement.textContent.includes('Falta el modelo de prueba.')]; })()")
    ok(d and d[0] and d[1] == "Falta el modelo de prueba." and d[2], "el botón está apagado y dice por qué", str(d))
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")


def correr(w, video):
    try:
        _correr(w, video)
    except Exception as e:
        ok(False, "la prueba terminó sin excepciones", repr(e))
    finally:
        w.destroy()


def main():
    video = po.crear_video(os.path.join(TMP, "disco.mp4"))
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=950)
        webview.start(correr, (webview.windows[0], video))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
