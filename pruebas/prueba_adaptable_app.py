# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La interfaz se adapta a distintas resoluciones y proporciones, con la ventana REAL redimensionada (de 390 x 844, un celular, a 2560 x 1080,
un monitor ultra ancho): nada se pasa del ancho de la ventana (la pagina no se desplaza hacia los costados), los botones principales se ven
completos, y en las pantallas normales el visor y la linea de tiempo tienen lugar de verdad. Tambien la cuenta que decide el tamano con que se
abre la ventana segun la pantalla (app._tamano_ventana).

Uso:  python -I pruebas/prueba_adaptable_app.py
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
TMP = tempfile.mkdtemp(prefix="prueba-adaptable-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402
from ventana_css import poner  # noqa: E402

fallos = []

# (ancho, alto, nombre, modo): modo 'columnas' = herramientas | visor | propiedades; 'apilado' = una sola columna que se desplaza
TAMANOS = [
    (1920, 1080, "Full HD", "columnas"), (2560, 1080, "ultra ancho 21:9", "columnas"), (1360, 768, "el TV de 1360x768", "columnas"),
    (1280, 720, "HD", "columnas"), (1024, 600, "netbook 1024x600", "columnas"), (900, 700, "ventana chica", "columnas"),
    (768, 1024, "tablet vertical", "columnas"), (744, 1133, "tablet chica vertical", "apilado"), (390, 844, "celular vertical", "apilado"), (844, 390, "celular apaisado", "apilado"),
    (1366, 500, "ancha pero baja", "columnas"),
]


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


MEDIR = """(() => {
  const r = (id) => { const n = document.getElementById(id); if (!n) return null; const b = n.getBoundingClientRect(); return {l: Math.round(b.left), r: Math.round(b.right), t: Math.round(b.top), b: Math.round(b.bottom), w: Math.round(b.width), h: Math.round(b.height)}; };
  return {iw: window.innerWidth, ih: window.innerHeight, sw: document.documentElement.scrollWidth, bsw: document.body.scrollWidth,
          barra: r('barra'), exportar: r('btn-exportar'), visor: r('visor'), escena: r('escena'), tiempo: r('zona-tiempo'), carriles: r('carriles'), props: r('props'), edicion: r('edicion'), play: r('btn-play'), transporte: r('transporte'),
          franja: document.getElementById('herramientas').scrollWidth - document.getElementById('edicion').clientWidth,
          plegado: document.getElementById('edicion').dataset.plegado, ultimo: String(franja.tandas.length), mas: document.getElementById('edicion').dataset.mas};
})()"""


def correr(w, src):
    try:
        _correr(w, src)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, src):
    time.sleep(3)

    print("=== 1. la pantalla de inicio en todos los tamanos ===")
    for an, al, nombre, modo in TAMANOS:
        poner(w, an, al)
        time.sleep(0.9)
        m = js(w, MEDIR)
        boton = js(w, "(() => { const b = document.getElementById('btn-crear-proyecto').getBoundingClientRect(); return [Math.round(b.left), Math.round(b.right)]; })()")
        ok(m["sw"] <= m["iw"] + 1 and boton[0] >= 0 and boton[1] <= m["iw"] + 1, "inicio %dx%d (%s): sin desbordar y con los botones a la vista" % (an, al, nombre), "pagina %s de %s px" % (m["sw"], m["iw"]))

    print("=== 2. con un video abierto ===")
    poner(w, 1400, 900)
    time.sleep(0.8)
    w.evaluate_js("abrir(%s)" % json.dumps(src))
    ok(esperar(w, "S.proy && S.ruta && document.getElementById('cargando').hidden", 30), "se abre el video")
    time.sleep(1.0)
    for an, al, nombre, modo in TAMANOS:
        poner(w, an, al)
        time.sleep(1.1)
        m = js(w, MEDIR)
        etiqueta = "%dx%d (%s)" % (an, al, nombre)
        ok(m["sw"] <= m["iw"] + 1 and m["bsw"] <= m["iw"] + 1, etiqueta + ": la pagina no se desplaza hacia los costados", "pagina %s de %s px" % (m["sw"], m["iw"]))
        ok(m["exportar"]["r"] <= m["iw"] + 1 and m["exportar"]["l"] >= 0, etiqueta + ": «Exportar» se ve entero", str(m["exportar"]))
        ok(m["carriles"]["r"] <= m["iw"] + 1 and m["carriles"]["l"] >= 0 and m["carriles"]["w"] > m["iw"] * 0.55, etiqueta + ": la linea de tiempo entra a lo ancho y es util", "%s de %s" % (m["carriles"]["w"], m["iw"]))
        ok(m["play"]["r"] <= m["iw"] + 1 and m["play"]["l"] >= 0, etiqueta + ": el boton de reproducir se ve")
        if modo == "columnas":
            ok(m["props"]["r"] <= m["iw"] + 1 and m["edicion"]["l"] >= 0, etiqueta + ": las herramientas y las propiedades entran en la ventana", "props hasta %s, ventana %s" % (m["props"]["r"], m["iw"]))
            ok(m["edicion"]["r"] <= m["carriles"]["r"] + 1 and m["edicion"]["b"] <= m["carriles"]["t"], etiqueta + ": la franja de herramientas va sobre la linea de tiempo (fase 20)", str(m["edicion"]))
            # entran, o (ultimo recurso de web/franja.js) estan plegadas al maximo y la franja se desplaza con la flecha de «hay mas»
            ok(m["franja"] <= 1 or (m["plegado"] == m["ultimo"] and m["mas"] == "1"), etiqueta + ": las herramientas entran en la franja, o van solo con iconos y la franja avisa que hay mas", "sobran %s px, plegado %s, hay mas %s" % (m["franja"], m["plegado"], m["mas"]))
            ok(m["visor"]["h"] >= 90 and m["visor"]["w"] >= 160, etiqueta + ": el visor tiene lugar de verdad", "%sx%s" % (m["visor"]["w"], m["visor"]["h"]))
            ok(m["tiempo"]["b"] <= m["ih"] + 1, etiqueta + ": la linea de tiempo entra en la altura (no hay que desplazarse)", "hasta %s de %s" % (m["tiempo"]["b"], m["ih"]))
        else:
            ok(m["visor"]["h"] >= 120 and m["escena"]["w"] >= m["iw"] - 50, etiqueta + ": apilado: el visor ocupa el ancho y tiene altura", "%sx%s" % (m["escena"]["w"], m["visor"]["h"]))
            ok(m["props"]["l"] >= 0 and m["props"]["r"] <= m["iw"] + 1, etiqueta + ": las propiedades van abajo, a todo el ancho")
            ok(m["props"]["t"] > m["carriles"]["t"] and m["visor"]["b"] <= m["edicion"]["t"] < m["carriles"]["t"], etiqueta + ": en este orden: visor, herramientas, linea de tiempo, propiedades")
    poner(w, 1400, 900)
    time.sleep(0.8)

    # el TV de Diego (1360x768) con un proyecto sin guardar: todos los botones de arriba y un nombre largo. La barra iba en dos
    # filas y «Exportar» quedaba solo abajo, porque el nombre del archivo medía su ancho entero antes de achicarse.
    for an, al in ((1360, 768), (1280, 720)):
        poner(w, an, al)
        time.sleep(0.9)
        w.evaluate_js("""(() => { const m = document.getElementById('marca-proyecto'); m.hidden = false; m.textContent = 'Proyecto sin guardar';
            ['btn-ir-inicio', 'btn-guardar', 'btn-guardar-como'].forEach((id) => { document.getElementById(id).hidden = false; });
            document.getElementById('nombre-archivo').textContent = 'Campamento de verano en las sierras, día 3 (versión final).mp4'; })()""")
        time.sleep(0.6)
        m = js(w, MEDIR)
        nom = js(w, "(() => { const n = document.getElementById('nombre-archivo'); return [n.clientWidth, n.scrollWidth]; })()")
        ok(m["barra"]["h"] <= 60 and m["exportar"]["t"] < m["barra"]["t"] + 20,
           "%dx%d con un proyecto sin guardar: la barra de arriba va en una sola fila, con «Exportar» arriba" % (an, al), "barra %s px, exportar %s" % (m["barra"]["h"], m["exportar"]))
        ok(nom[0] >= 80, "%dx%d: el nombre del archivo se sigue viendo (cortado con «…»)" % (an, al), "%s de %s px" % tuple(nom))

    # el nombre del proyecto no se cortaba: con uno de largo común y cambios sin guardar, «Exportar» caía solo a otra fila, a la
    # izquierda, en 1280, 1440 y 1600 px. Ahora los dos nombres se reparten el lugar que dejan los botones.
    for nombre in ("Mi proyecto final.moviola", "Campamento de verano en las sierras, día 3 (versión final).moviola"):
        w.evaluate_js("""((n) => { document.getElementById('marca-proyecto').textContent = n + '  •'; document.getElementById('marca-proyecto').classList.add('marca-proyecto--sin');
            document.getElementById('btn-guardar').textContent = 'Guardar •'; document.getElementById('btn-previa').hidden = false; })(%s)""" % json.dumps(nombre))
        for an in (1280, 1366, 1440, 1541, 1600, 1720, 1900):
            poner(w, an, 768)
            time.sleep(0.6)
            m = js(w, MEDIR)
            marca = js(w, "Math.round(document.getElementById('marca-proyecto').getBoundingClientRect().width)")
            ok(m["barra"]["h"] <= 60 and m["exportar"]["t"] < m["barra"]["t"] + 20 and marca >= 60,
               "%d px con el proyecto «%s…»: una sola fila, con «Exportar» arriba, y se ve de qué proyecto es" % (an, nombre[:22]), "barra %s px, marca %s px" % (m["barra"]["h"], marca))
        poner(w, 1100, 768)                              # acá no entra todo: bajan juntos los tres de la derecha
        time.sleep(0.6)
        m = js(w, MEDIR)
        ok(m["exportar"]["r"] > m["iw"] - 40 and m["sw"] <= m["iw"] + 1, "1100 px: si pasa a dos filas, «Exportar» queda a la derecha", "hasta %s de %s" % (m["exportar"]["r"], m["iw"]))
    w.evaluate_js("document.getElementById('btn-guardar').textContent = 'Guardar'")

    print("=== 2c. un video solo: sus carriles van enteros en cualquier ventana, con piso y todo ===")
    # El piso del medio (parte 2b) nunca pide mas que lo que le queda al medio con el proyecto mas simple. Si lo pidiera, en una
    # ventana chica el carril de audio de un video solo quedaba cortado y el panel, con una barra para desplazar esos pocos
    # pixeles. Paso con la ventana con que Moviola se abria con el texto de Windows al 144 %: la pagina media 878x569.
    CARRILES = ("(() => { const d = document.getElementById('lt-desplazador'), q = d.getBoundingClientRect();"
                " const filas = [...document.querySelectorAll('#carriles [data-carril]')].map(x => [x.dataset.carril, Math.round(x.getBoundingClientRect().top - q.top), Math.round(x.getBoundingClientRect().bottom - q.top)]);"
                " return {alto: d.clientHeight, todo: d.scrollHeight, corrido: Math.round(d.scrollTop), filas, fino: matchMedia('(pointer: fine)').matches, barra: getComputedStyle(d).overflowY}; })()")
    fino = js(w, CARRILES)["fino"]
    solo = {}
    if not fino:
        print("SALTEADA la parte de un video solo en ventanas chicas: esta pantalla es tactil y ahi el medio no tiene piso")
    else:
        for an, al, nombre in ((878, 569, "la de Moviola con el texto de Windows al 144 %, antes de agrandarla"), (761, 561, "la mas chica del modo de columnas"), (1011, 657, "una ventana mediana"),
                               (1280, 650, "portatil de 1366x768"), (1100, 520, "ancha pero baja")):
            poner(w, an, al)
            time.sleep(1.1)
            m, c = js(w, MEDIR), js(w, CARRILES)
            solo[(an, al)] = m["visor"]["h"]
            etiqueta = "%dx%d (%s), un video solo" % (an, al, nombre)
            ok(c["todo"] <= c["alto"] and [f[0] for f in c["filas"]] == ["V1", "A1"] and c["filas"][-1][2] <= c["alto"],
               etiqueta + ": la pelicula y su audio se ven enteros y no hay nada para desplazar", "se ven %s de %s px; %s" % (c["alto"], c["todo"], c["filas"]))
            ok(m["tiempo"]["b"] <= m["ih"] + 1 and m["transporte"]["b"] <= m["tiempo"]["t"], etiqueta + ": la linea de tiempo entra en la ventana, debajo de los botones de reproduccion",
               "hasta %s de %s; visor %s px" % (m["tiempo"]["b"], m["ih"], m["visor"]["h"]))
    poner(w, 1400, 900)
    time.sleep(0.6)

    print("=== 2b. con muchos carriles (dos videos encima y sus audios): el visor no se queda sin lugar ===")
    # La linea de tiempo mide lo que miden sus carriles y el visor se queda con el resto. Con seis carriles, en la ventana con
    # que Moviola se abre en un portatil de 1366x768 al visor le quedaban unos 50 px. Ahora el medio tiene un piso y, si los
    # carriles no entran, se desplazan hacia abajo dentro de su panel (solo en el modo de columnas y con mouse).
    poner(w, 1400, 900)
    time.sleep(0.6)
    fid = js(w, "S.fidPrincipal")
    for t in (1.0, 1.5):
        w.evaluate_js("operar('poner_encima', [%s, %s])" % (json.dumps(fid), t))
        time.sleep(1.0)
    ok(esperar(w, "S.proy.pistas.map(p => p.id).join() === 'V1,A1,V2,A2,V3,A3'", 10), "(dos videos puestos encima: seis carriles)", str(js(w, "S.proy.pistas.map(p => p.id)")))
    if not fino:
        print("SALTEADA la parte de muchos carriles: esta pantalla es tactil y ahi los carriles no se desplazan")
    else:
        for an, al, nombre in ((1280, 650, "la ventana con que se abre en un portatil de 1366x768"), (1024, 600, "netbook"), (1366, 500, "ancha pero baja")):
            poner(w, an, al)
            time.sleep(1.1)
            w.evaluate_js("document.getElementById('lt-desplazador').scrollTop = 0")
            time.sleep(0.3)
            m, c = js(w, MEDIR), js(w, CARRILES)
            etiqueta = "%dx%d (%s), seis carriles" % (an, al, nombre)
            ok(m["visor"]["h"] >= 100, etiqueta + ": el visor conserva su lugar", "%s px de alto" % m["visor"]["h"])
            ok(m["tiempo"]["b"] <= m["ih"] + 1 and m["transporte"]["b"] <= m["tiempo"]["t"], etiqueta + ": la linea de tiempo entra en la ventana, debajo de los botones de reproduccion", "hasta %s de %s" % (m["tiempo"]["b"], m["ih"]))
            ok(c["todo"] > c["alto"] + 1 and c["filas"][0][0] == "V3" and c["filas"][0][1] >= 0, etiqueta + ": los carriles no entran todos; arriba se ve el primero", "se ven %s de %s px" % (c["alto"], c["todo"]))
            ok(c["barra"] in ("auto", "scroll"), etiqueta + ": y la persona los puede desplazar (con la rueda o la barra), no solo un programa", c["barra"])
            w.evaluate_js("document.getElementById('lt-desplazador').scrollTop = 99999")
            time.sleep(0.4)
            c = js(w, CARRILES)
            ok(c["corrido"] > 0 and c["filas"][-1][0] == "A3" and c["filas"][-1][2] <= c["alto"] + 1, etiqueta + ": desplazando se llega al ultimo carril", str(c["filas"][-1]))
        # en la ventana chica el piso es lo que le queda al medio con un video solo: con seis carriles el visor mide lo mismo que con uno
        poner(w, 878, 569)
        time.sleep(1.1)
        w.evaluate_js("document.getElementById('lt-desplazador').scrollTop = 0")
        time.sleep(0.3)
        m, c = js(w, MEDIR), js(w, CARRILES)
        ok(abs(m["visor"]["h"] - solo[(878, 569)]) <= 3 and c["todo"] > c["alto"] + 1 and m["tiempo"]["b"] <= m["ih"] + 1,
           "878x569, seis carriles: el visor mide lo mismo que con un video solo (los carriles de mas no lo achican: se desplazan)",
           "visor %s px, con un video solo %s; se ven %s de %s px de carriles" % (m["visor"]["h"], solo[(878, 569)], c["alto"], c["todo"]))
        poner(w, 1920, 1080)
        time.sleep(1.1)
        m, c = js(w, MEDIR), js(w, CARRILES)
        ok(c["todo"] <= c["alto"] + 1 and m["visor"]["h"] >= 250, "en Full HD los seis carriles entran sin desplazarse y el visor sigue grande", "carriles %s de %s, visor %s" % (c["alto"], c["todo"], m["visor"]["h"]))
        poner(w, 390, 844)
        time.sleep(1.1)
        m, c = js(w, MEDIR), js(w, CARRILES)
        ok(c["todo"] <= c["alto"] + 1 and m["visor"]["h"] >= 120, "en un celular nada cambia: los carriles van enteros (se desplaza la pagina) y el visor tiene su altura", "carriles %s de %s, visor %s" % (c["alto"], c["todo"], m["visor"]["h"]))
    poner(w, 1400, 900)
    time.sleep(0.6)
    for _ in range(2):
        w.evaluate_js("document.getElementById('btn-deshacer').click()")
        time.sleep(0.9)
    ok(esperar(w, "S.proy.pistas.map(p => p.id).join() === 'V1,A1'", 10), "(se deshace: de vuelta un video solo)", str(js(w, "S.proy.pistas.map(p => p.id)")))

    print("=== 3. un dialogo en un celular ===")
    poner(w, 390, 844)
    time.sleep(0.9)
    w.evaluate_js("document.getElementById('btn-exportar').click()")
    time.sleep(1.0)
    d = js(w, "(() => { const b = document.getElementById('dlg-exportar').getBoundingClientRect(); return {abierto: document.getElementById('dlg-exportar').open, l: Math.round(b.left), r: Math.round(b.right), t: Math.round(b.top), b: Math.round(b.bottom), iw: window.innerWidth, ih: window.innerHeight}; })()")
    ok(d["abierto"] and d["l"] >= 0 and d["r"] <= d["iw"] + 1 and d["b"] <= d["ih"] + 1, "el dialogo Exportar entra entero en un celular", str(d))
    w.evaluate_js("document.getElementById('exp-cancelar-armar').click()")
    time.sleep(0.5)

    # Esta ventana no es una pantalla de dedo: se le hace creer que si, cambiando en las hojas de estilo la condicion por una que se cumple siempre.
    print("=== 4. con el dedo ===")
    n = js(w, "(() => { let n = 0; for (const h of document.styleSheets) for (const r of h.cssRules) if (r.media && r.media.mediaText.includes('(pointer: coarse)')) {"
              " r.media.mediaText = r.media.mediaText.replace('(pointer: coarse)', '(min-width: 1px)'); n++; } return n; })()")
    ok(n >= 3, "(la pagina cree que la pantalla es de dedo)", str(n))
    for an, al in ((390, 844), (844, 390)):
        poner(w, an, al)
        time.sleep(0.9)
        d = js(w, "(() => { const v = [...document.querySelectorAll('button')].filter((b) => b.offsetParent).map((b) => [b.id || b.className || b.textContent.trim().slice(0, 20), b.getBoundingClientRect()]);"
                  " return {vistos: v.map((x) => x[0]), chicos: v.filter((x) => x[1].width < 43.5 || x[1].height < 43.5).map((x) => x[0] + ' ' + Math.round(x[1].width) + 'x' + Math.round(x[1].height)),"
                  " afuera: v.filter((x) => document.getElementById('barra').contains(document.getElementById(x[0])) && x[1].right > innerWidth + 1).map((x) => x[0]), sw: document.documentElement.scrollWidth, iw: innerWidth}; })()")
        ok({"modo-video", "modo-audio-btn", "btn-acerca"} <= set(d["vistos"]) and not d["chicos"], "%dx%d: ningun boton a la vista mide menos de 44 px (el conmutador Video | Audio | Fotos media 21)" % (an, al), str(d["chicos"]))
        ok(not d["afuera"] and d["sw"] <= d["iw"] + 1, "%dx%d: y la barra sigue entrando en el ancho" % (an, al), "%s, %s de %s" % (d["afuera"], d["sw"], d["iw"]))

    # la botonera abierta («Más»), con las palabras más largas (ruso): los nombres quedaban en un solo renglón, uno encima del otro
    with open(os.path.join(RAIZ, "web", "idiomas", "ru.json"), encoding="utf-8") as f:
        ruso = json.load(f)
    NOMBRES = ("(() => { const r = [...document.querySelectorAll('#herramientas .herr')].filter((b) => b.offsetParent).map((b) => { const g = document.createRange();"
               " g.selectNodeContents(b.querySelector('.herr__txt')); const c = g.getBoundingClientRect(); return [b.textContent.trim(), c.left, c.right, c.top, c.bottom]; });"
               " const p = []; r.forEach((x, i) => r.slice(i + 1).forEach((y) => { if (x[1] < y[2] - 1 && y[1] < x[2] - 1 && x[3] < y[4] - 2 && y[3] < x[4] - 2) p.push(x[0] + ' / ' + y[0]); }));"
               " return {n: r.length, pisan: p, afuera: r.filter((x) => x[1] < 0 || x[2] > innerWidth).map((x) => x[0])}; })()")
    w.evaluate_js("((ru) => { document.querySelectorAll('#herramientas .herr__txt').forEach((t) => { t.dataset.antes = t.textContent; t.textContent = ru[t.textContent.trim()] || t.textContent; });"
                  " abrirHerramientas(true); document.getElementById('btn-mas-herr-txt').textContent = ru['Menos'] || 'Menos'; })(%s)" % json.dumps(ruso.get("textos", ruso)))
    for an in (360, 393):
        poner(w, an, 800)
        w.evaluate_js("pedirAjusteFranja()")
        time.sleep(0.9)
        d = js(w, NOMBRES)
        ok(d["n"] >= 14 and not d["pisan"] and not d["afuera"], "%d px: con la botonera abierta y las palabras más largas, ningún nombre pisa a otro" % an, str(d))
    w.evaluate_js("abrirHerramientas(false); document.querySelectorAll('#herramientas .herr__txt').forEach((t) => { if (t.dataset.antes) t.textContent = t.dataset.antes; })")
    poner(w, 1400, 900)

    print("=== 5. errores ===")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


class P:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.width, self.height = x, y, w, h


def tamano_de_ventana():
    print("=== 0. el tamano con que se abre la ventana, segun la pantalla ===")
    tv = [P(-1280, 0, 1280, 1024), P(0, 0, 1360, 768)]          # el equipo de Diego: un monitor a la izquierda y el TV de 1360x768 de principal
    a, h = app._tamano_ventana(None, pantallas=tv)
    ok(a <= 1360 * 0.94 + 1 and h <= 768 - 80, "TV 1360x768 (con otro monitor a la izquierda): cabe en la pantalla principal", "%dx%d" % (a, h))
    ok(app._tamano_ventana(None, pantallas=[P(0, 0, 1920, 1080)]) == (1280, 860), "en Full HD sigue siendo 1280x860")
    ok(app._tamano_ventana(None, pantallas=[P(0, 0, 1366, 768)])[1] <= 678, "portatil 1366x768: no pasa de 678 de alto")
    a, h = app._tamano_ventana(None, pantallas=[P(0, 0, 1024, 600)])
    ok(a <= 1024 and h <= 600 - 80, "pantalla de 1024x600: cabe", "%dx%d" % (a, h))
    ok(app._tamano_ventana(None, pantallas=[]) == (1280, 860), "sin datos de la pantalla: el de siempre")

    class Rota:
        @property
        def screens(self):
            raise RuntimeError("sin pantallas")
    ok(app._tamano_ventana(Rota()) == (1280, 860), "si pywebview falla al medir: el de siempre (no rompe el arranque)")

    # El «Tamaño del texto» de Accesibilidad de Windows agranda la pagina entera (WebView2 lo aplica asi): con el texto al 144 %, la
    # ventana de 1280x860 dejaba una pagina de 878x569 en una pantalla de 2560x1440. La ventana se agranda en esa proporcion, hasta
    # donde da la pantalla.
    diego = [P(0, 0, 2560, 1440), P(-1366, 0, 1366, 768)]       # el equipo de Diego hoy: un monitor de 2560x1440 y, a la izquierda, uno de 1366x768
    ok(app._tamano_ventana(None, pantallas=diego, texto=1.44) == (1843, 1238), "con el texto de Windows al 144 %, la ventana se abre 1,44 veces mas grande",
       str(app._tamano_ventana(None, pantallas=diego, texto=1.44)))
    ok(app._tamano_ventana(None, pantallas=diego) == (1280, 860) and app._tamano_ventana(None, pantallas=diego, texto=1.0) == (1280, 860), "con el texto al 100 %, la de siempre")
    ok(app._tamano_ventana(None, pantallas=[P(0, 0, 1920, 1080)], texto=1.44) == (1804, 990), "en Full HD con el texto al 144 % se agranda hasta donde da la pantalla",
       str(app._tamano_ventana(None, pantallas=[P(0, 0, 1920, 1080)], texto=1.44)))
    ok(app._tamano_ventana(None, pantallas=[], texto=1.44) == (1280, 860) and app._tamano_ventana(Rota(), texto=1.44) == (1280, 860),
       "sin poder medir la pantalla no se agranda: queda la de siempre")
    # en Windows la ventana se abre en la pantalla donde esta el puntero, y el tamano se calcula para esa
    ok(app._tamano_ventana(None, pantallas=diego, texto=1.44, puntero=(-700, 300)) == (1284, 678), "con el puntero en la pantalla chica, la ventana cabe en esa",
       str(app._tamano_ventana(None, pantallas=diego, texto=1.44, puntero=(-700, 300))))
    ok(app._tamano_ventana(None, pantallas=diego, puntero=(-700, 300)) == (1280, 678), "tambien con el texto al 100 %",
       str(app._tamano_ventana(None, pantallas=diego, puntero=(-700, 300))))
    ok(app._tamano_ventana(None, pantallas=diego, texto=1.44, puntero=(1200, 700)) == (1843, 1238) and app._tamano_ventana(None, pantallas=diego, texto=1.44, puntero=(9999, 9999)) == (1843, 1238),
       "con el puntero en la principal, o fuera de toda pantalla, se calcula para la principal")

    # lo que se le pide a pywebview: en Windows va tambien la pantalla, la misma para la que se calculo el tamano
    antes = sys.platform
    try:
        sys.platform = "win32"
        o = app._opciones_ventana(None, pantallas=diego, texto=1.44, puntero=(-700, 300))
        ok(o == {"width": 1284, "height": 678, "min_size": (480, 360), "screen": diego[1]}, "Windows: la ventana se pide en la pantalla del puntero y con el tamano que entra ahi", str(o))
        o = app._opciones_ventana(None, pantallas=diego, texto=1.44, puntero=(1200, 700))
        ok(o["screen"] is diego[0] and (o["width"], o["height"]) == (1843, 1238), "Windows: y en la grande, con el puntero ahi", str(o))
        ok("screen" not in app._opciones_ventana(Rota(), puntero=(0, 0)), "Windows: sin poder medir las pantallas no se pide ninguna")
        sys.platform = "linux"
        ok("screen" not in app._opciones_ventana(None, pantallas=diego), "en Linux donde se abre lo decide el sistema, como hasta ahora")
    finally:
        sys.platform = antes

    # lo que se le pregunta al sistema: el factor del texto y el puntero. En Windows, los de verdad; en otro sistema, 1 y nada
    f, p = app._tamano_del_texto(), app._puntero()
    if os.name == "nt":
        ok(1.0 <= f <= 2.25 and isinstance(p, tuple) and len(p) == 2, "Windows: el tamano del texto es un factor entre 1 y 2,25, y se sabe donde esta el puntero", "%s %s" % (f, p))
    else:
        ok(f == 1.0 and p is None, "fuera de Windows no hay nada que agrandar ni puntero que mirar", "%s %s" % (f, p))

    # la lectura del registro de Windows, con un registro de mentira (asi se prueba en cualquier sistema)
    class Clave:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def con_registro(valor):
        class Registro:
            HKEY_CURRENT_USER = object()

            @staticmethod
            def OpenKey(raiz, ruta):
                if valor is None:
                    raise FileNotFoundError(ruta)
                Registro.ruta = ruta
                return Clave()

            @staticmethod
            def QueryValueEx(clave, nombre):
                Registro.nombre = nombre
                return (valor, 4)
        antes_modulo, antes_sistema = sys.modules.get("winreg"), sys.platform
        sys.modules["winreg"], sys.platform = Registro, "win32"
        try:
            return app._tamano_del_texto(), getattr(Registro, "ruta", None), getattr(Registro, "nombre", None)
        finally:
            sys.platform = antes_sistema
            if antes_modulo is None:
                del sys.modules["winreg"]
            else:
                sys.modules["winreg"] = antes_modulo
    f, ruta, nombre = con_registro(144)
    ok(f == 1.44 and ruta == r"Software\Microsoft\Accessibility" and nombre == "TextScaleFactor", "el factor sale del registro: TextScaleFactor = 144 es 1,44", "%s %s %s" % (f, ruta, nombre))
    ok(con_registro(None)[0] == 1.0, "si el ajuste nunca se toco (no esta en el registro), 1")
    ok(con_registro(100)[0] == 1.0 and con_registro(225)[0] == 2.25 and con_registro(400)[0] == 2.25 and con_registro(50)[0] == 1.0 and con_registro("x")[0] == 1.0,
       "y nunca sale de entre 1 y 2,25, diga lo que diga el registro")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    tamano_de_ventana()
    src = ex.crear_fuente(os.path.join(ex.TMP, "src.mp4"), dur=6)
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=900)
        webview.start(correr, (webview.windows[0], src))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
