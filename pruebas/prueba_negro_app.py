# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Montar entre pistas (2.1) en la página, con la ventana REAL.

Uso:  python -I -X utf8 pruebas/prueba_negro_app.py

  1. «En negro»: el tramo se dibuja, queda elegido y se puede cerrar; el cursor entra, y cada cuadro es el que tiene que ser;
  2. reproducir atravesando el negro: el reloj sigue, el video vuelve a aparecer en su cuadro, y arrancar, pausar y saltar ahí;
  3. «En negro solo la imagen»: el sonido se sigue oyendo;
  4. por tramo, con el teclado, y deshacer;
  5. arrastrar: a un carril de arriba, de vuelta a la principal (al negro y sobre un clip), adentro del negro, y los bordes;
  6. los botones del panel, y los avisos;
  7. una película que empieza en negro, con otro archivo después; editar mientras se reproduce; el teléfono.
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-negro-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_pistas_exportar as pe  # noqa: E402
import ventana_css  # noqa: E402
from prueba_pistas_app import AYUDAS, arrastrar, avisos, es, esperar, ir, js, panel_quieto, punto  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


MAS = """
window.__x = document.createElement('canvas');
// lo que se ve de la película en el visor: [número de cuadro escrito en la imagen, color de una esquina]. Los videos de prueba miden 640 x 360
window.__visto = () => {
  const v = el.capaVideo, n = v.hidden ? document.getElementById('capa-cuadro') : v;
  const w = n.naturalWidth || n.videoWidth, h = n.naturalHeight || n.videoHeight, B = %d;
  if (!w) return null;
  __x.width = w; __x.height = h;
  const x = __x.getContext('2d'); x.drawImage(n, 0, 0, w, h);
  let num = 0;
  const x0 = (640 - 12 * B) / 2;
  for (let i = 0; i < 12; i++) { const d = x.getImageData(Math.floor((x0 + (i + 0.5) * B) / 640 * w), Math.floor(h / 2), 1, 1).data; if (d[0] + d[1] + d[2] > 384) num += (1 << i); }
  const c = x.getImageData(Math.floor(w * 0.95), Math.floor(h * 0.05), 1, 1).data;
  return [num, [c[0], c[1], c[2]]];
};
// el sonido que se oye ahora: qué clips de audio extra andan, y dónde
window.__suenan = () => { const o = {}; previa.extras.forEach((a, id) => { if (!a.paused && !a.muted) { const h = buscarClip(id); o[(h ? h.pista.id : '?') + ':' + id] = a.currentTime; } }); return o; };
// anota lo que pasa mientras se reproduce, desde la página: la prueba tarda en preguntar y se perdería lo que dura poco
window.__grabar = (cada) => {
  clearInterval(window.__reloj);
  window.__cinta = [];
  const t0 = performance.now();
  window.__reloj = setInterval(() => {
    const v = el.capaVideo;
    __cinta.push([Math.round(performance.now() - t0), S.reproduciendo, !!S.negro, tiempoDe(S.cuadro), v.hidden, v.paused, __visto(), __suenan(), v.muted]);
  }, cada || 40);
};
window.__parar = () => { clearInterval(window.__reloj); return window.__cinta; };
window.__play = () => document.getElementById('btn-play').click();
window.__huecos = () => [...document.querySelectorAll('#tira .hueco')].map((d) => [Number(d.dataset.inicio), d.classList.contains('hueco--sel'), d.textContent, d.offsetWidth]);
window.__segs = () => S.segs.map((s) => [Math.round(s.inicio * 1000) / 1000, Math.round(s.fin * 1000) / 1000, !!s.negro]);
""" % pe.BLOQUE


def tocar(w, elemento, espera=0.8):
    w.evaluate_js("document.getElementById(%s).click()" % json.dumps(elemento))
    time.sleep(espera)


def elegir(w, t, pista):
    punto(w, "pointerdown", t, pista)
    punto(w, "pointerup", t, pista)
    time.sleep(0.4)


def clips(w, pid):
    return js(w, "__clips(%s)" % json.dumps(pid)) or []


def son(a, b, tol=0.034):
    return len(a) == len(b) and all(abs(x - y) <= tol for p, q in zip(a, b) for x, y in zip(p, q))


def cinta(w, hasta="!S.reproduciendo", tope=40.0, cada=40):
    """Le da play, espera la condición (o el tope) y devuelve lo anotado mientras se reproducía."""
    w.evaluate_js("__grabar(%d); __play()" % cada)
    esperar(w, "S.reproduciendo", 15, 0.05)
    esperar(w, hasta, tope, 0.1)
    return [m for m in js(w, "__parar()") if m[1]]


def mover_a(w, t0, pista0, t1, pista1, pasos=5):
    """Arrastra de un carril a otro. El carril de destino puede aparecer recién al empezar a arrastrar."""
    w.evaluate_js("window.__p0 = [__px(%r), __y(%s)]" % (float(t0), json.dumps(pista0)))
    w.evaluate_js("__ev('pointerdown', __p0[0], __p0[1])")
    time.sleep(0.1)
    w.evaluate_js("__ev('pointermove', __p0[0], __p0[1] - 14)")
    time.sleep(0.2)
    for k in range(1, pasos + 1):
        w.evaluate_js("(() => { const x = __px(%r), y = __y(%s); __ev('pointermove', __p0[0] + (x - __p0[0]) * %r, __p0[1] + (y - __p0[1]) * %r); })()"
                      % (float(t1), json.dumps(pista1), k / float(pasos), k / float(pasos)))
        time.sleep(0.1)
    vista = js(w, "({cajas: lt.fantasma.children.length, clases: [...lt.fantasma.children].map(d => d.className), pasa: lt.drag && lt.drag.pasa, nuevo: lt.drag && lt.drag.nuevo})")
    w.evaluate_js("__ev('pointerup', __px(%r), __y(%s))" % (float(t1), json.dumps(pista1)))
    time.sleep(0.9)
    return vista


def correr(w, fuentes):
    try:
        _correr(w, fuentes)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, fuentes):
    base, azul = fuentes
    time.sleep(3)
    ventana_css.poner(w, 1400, 950)
    w.evaluate_js("pedirAbrir(%s)" % json.dumps(base))
    ok(esperar(w, "S.proy && S.ruta && document.getElementById('cargando').hidden", 30), "(se abre un video rojo de 9 s)")
    w.evaluate_js(AYUDAS)
    w.evaluate_js(MAS)
    w.evaluate_js("sumarRutas(%s)" % json.dumps([azul]))
    ok(esperar(w, "Object.keys(S.proy.fuentes).length === 2 && Object.keys(S.medios).length === 2 && fx.capa", 40), "(se suma al panel uno azul de 4 s)")
    ok(esperar(w, "S.info.reproducible && Object.values(S.medios).every(m => m.reproducible)", 60), "(los dos se pueden reproducir)")
    for t in (3.0, 6.0):
        w.evaluate_js("operar('dividir', [%r])" % t)
    ok(esperar(w, "__clips('V1').length === 3", 10), "(cortado en tres pedazos de 3 s)")

    print("=== 1. «En negro» ===")
    ok(js(w, "document.getElementById('btn-negro').disabled && !document.getElementById('btn-negro').hidden"), "sin nada elegido, el botón está apagado")
    elegir(w, 4.5, "V1")
    ok(js(w, "!document.getElementById('btn-negro').disabled"), "con un clip elegido, se puede tocar")
    tocar(w, "btn-negro")
    ok(clips(w, "V1") == [[0, 3], [6, 9]] == clips(w, "A1"), "saca el clip y su sonido, y lo que sigue no se corre", "%s" % clips(w, "V1"))
    e = js(w, "({h: __huecos(), segs: __segs(), total: S.totalCuadros, panel: !document.getElementById('hueco-panel').hidden, insp: document.getElementById('inspector').hidden,"
              " vacio: getComputedStyle(document.getElementById('props-vacio')).display, dura: document.getElementById('hueco-dura').textContent})")
    ok(len(e["h"]) == 1 and e["h"][0][0] == 3 and e["h"][0][1] and e["h"][0][2] and e["h"][0][3] > 100, "el tramo se dibuja en la línea de tiempo y queda elegido", str(e["h"]))
    ok(e["panel"] and e["insp"] and e["vacio"] == "none" and "3,0" in e["dura"], "el panel dice cuánto dura y ofrece cerrarlo", str(e))
    ok(e["segs"] == [[0, 3, False], [3, 6, True], [6, 9, False]] and e["total"] == 270, "la página tiene los mismos 270 cuadros, con el tramo negro en el medio", str(e["segs"]))
    vistos = []
    for t, n in ((0.0, 0), (2.9667, 89), (3.0, None), (4.5, None), (5.9667, None), (6.0, 180), (8.9667, 269)):
        ir(w, t)
        esperar(w, "S.ultimoPintado && S.ultimoPintado.n === S.cuadro", 5)
        v = js(w, "[__visto(), tiempoDe(S.cuadro), esCuadroNegro(S.cuadro), S.cuadro]")
        bien = abs(v[1] - t) < 0.002 and (es(v[0][1], pe.NEGRO, 12) and v[0][0] == 0 and v[2] if n is None else v[0][0] == n and es(v[0][1], pe.ROJO) and not v[2])
        vistos.append((t, bien, v))
    ok(all(x[1] for x in vistos), "el cursor entra en el negro, y antes y después se ve el cuadro que toca", str([x for x in vistos if not x[1]][:2]))
    e = js(w, "(() => { irA(cuadroDe(1.5)); const r = []; for (let i = 0; i < 4; i++) { irAlCorte(1); r.push(Math.round(tiempoDe(S.cuadro) * 100) / 100); } return r; })()")
    ok(e[:2] == [3.0, 6.0], "las flechas entre cortes paran en los dos bordes del negro", str(e))
    ir(w, 4.0)
    tocar(w, "btn-cuadro-fotos", 0.6)
    ok(any("la pista principal está en negro" in a for a in avisos(w)), "«Editar en Fotos» ahí avisa que no hay cuadro", str(avisos(w))[-120:])
    elegir(w, 1.0, "V1")
    ok(js(w, "document.getElementById('hueco-panel').hidden && !document.getElementById('inspector').hidden && __huecos()[0][1] === false"), "elegir un clip deja de elegir el negro")
    elegir(w, 5.0, "V1")
    ok(js(w, "S.hueco && !S.sel && __huecos()[0][1] && document.getElementById('inspector').hidden") and abs(js(w, "tiempoDe(S.cuadro)") - 5.0) < 0.05, "un clic en el negro lo elige y lleva el cursor ahí")
    tocar(w, "btn-cerrar-hueco")
    ok(clips(w, "V1") == [[0, 3], [3, 6]] and js(w, "__huecos().length === 0 && S.hueco === null && document.getElementById('hueco-panel').hidden"), "«Cerrar el hueco» corre lo que sigue", str(clips(w, "V1")))
    w.evaluate_js("operar('deshacer')")
    ok(esperar(w, "__huecos().length === 1", 10), "y «Deshacer» lo trae de vuelta")

    print("=== 2. reproducir atravesando el negro ===")
    ir(w, 2.0)
    m = cinta(w, "!S.reproduciendo", 25)
    antes, negro, despues = [x for x in m if not x[2] and x[3] < 3.1], [x for x in m if x[2]], [x for x in m if not x[2] and x[3] >= 5.9]
    ok(len(antes) > 2 and len(negro) > 8 and len(despues) > 8, "antes, durante y después del negro", "%d %d %d" % (len(antes), len(negro), len(despues)))
    dur = (negro[-1][0] - negro[0][0]) / 1000.0 if negro else 0
    ok(2.5 < dur < 3.4 and all(x[4] and x[5] for x in negro) and all(es(x[6][1], pe.NEGRO, 12) for x in negro if x[6]), "el negro dura sus 3 segundos: el video queda escondido y frenado, y se ve negro", "%.2f s" % dur)
    ts = [x[3] for x in m]
    ok(all(b >= a - 1e-6 for a, b in zip(ts, ts[1:])), "el cursor nunca vuelve para atrás", str([(round(a, 2), round(b, 2)) for a, b in zip(ts, ts[1:]) if b < a - 1e-6][:3]))
    arranca = next((x for x in despues if not x[4] and x[6] and x[6][0] > 181), None)      # el video ya avanzó: se ve en el número del cuadro
    pausa = (arranca[0] - negro[-1][0]) / 1000.0 if arranca and negro else 99
    ok(pausa < 0.9, "al salir del negro el video sigue enseguida", "%.2f s" % pausa)
    primeros = [x[6][0] for x in despues if not x[4] and x[6]]
    ok(primeros and 180 <= primeros[0] <= 200 and all(180 <= n <= 269 for n in primeros), "y lo que se ve es el clip que sigue, desde su principio (nunca otro cuadro)", str(primeros[:6]))
    total = (m[-1][0] - m[0][0]) / 1000.0
    ok(6.3 < total < 9.0 and js(w, "S.cuadro === S.totalCuadros - 1"), "la película termina en su último cuadro, y tarda lo que dura", "%.1f s" % total)
    # arrancar adentro del negro: el video no sonó nunca en esta vuelta
    ir(w, 5.0)
    m = cinta(w, "!S.reproduciendo || tiempoDe(S.cuadro) > 7.2", 15)
    w.evaluate_js("pausar()")
    esperar(w, "!S.reproduciendo", 10)
    negro, despues = [x for x in m if x[2]], [x for x in m if not x[2]]
    ok(negro and despues and 4.95 <= negro[0][3] and despues[-1][3] > 7.0 and any(not x[4] and not x[5] for x in despues), "dándole play adentro del negro, sigue con el clip que viene",
       "%d y %d, hasta %.2f; %s ... %s" % (len(negro), len(despues), despues[-1][3] if despues else -1, negro[:1], despues[-2:]))
    ok(not any(x[7] for x in negro) and all(x[5] or x[8] for x in negro), "y mientras está en negro no se oye nada: el video está frenado, o mudo", str([x for x in negro if x[7] or not (x[5] or x[8])][:2]))
    time.sleep(0.5)
    # pausar adentro, y saltar de un lado a otro
    ir(w, 3.5)
    w.evaluate_js("__play()")
    esperar(w, "S.reproduciendo && tiempoDe(S.cuadro) > 4.2", 10, 0.05)
    w.evaluate_js("pausar()")
    esperar(w, "!S.reproduciendo", 10)
    time.sleep(0.5)
    e = js(w, "[tiempoDe(S.cuadro), esCuadroNegro(S.cuadro), __visto()[1], el.capaVideo.hidden]")
    ok(4.1 < e[0] < 5.2 and e[1] and es(e[2], pe.NEGRO, 12) and e[3], "pausar adentro del negro deja el cursor donde iba", str(e))
    w.evaluate_js("__play()")
    esperar(w, "S.reproduciendo && S.negro", 10, 0.05)
    w.evaluate_js("irA(cuadroDe(1.0))")
    ok(esperar(w, "S.reproduciendo && !S.negro && !el.capaVideo.hidden && !el.capaVideo.paused && tiempoDe(S.cuadro) > 1.2 && tiempoDe(S.cuadro) < 3", 10, 0.05), "saltando del negro a un clip, el video sigue desde ahí", str(js(w, "tiempoDe(S.cuadro)")))
    w.evaluate_js("irA(cuadroDe(4.0))")
    ok(esperar(w, "S.reproduciendo && S.negro && el.capaVideo.hidden && tiempoDe(S.cuadro) >= 4", 5, 0.05), "y de un clip al negro, corre el reloj")
    ok(esperar(w, "S.reproduciendo && !S.negro && tiempoDe(S.cuadro) > 6.3 && !el.capaVideo.hidden", 10, 0.05), "que también sale solo", str(js(w, "tiempoDe(S.cuadro)")))
    w.evaluate_js("pausar()")
    esperar(w, "!S.reproduciendo", 10)
    time.sleep(0.5)

    print("=== 3. «En negro solo la imagen» ===")
    w.evaluate_js("operar('deshacer')")
    esperar(w, "__clips('V1').length === 3", 10)
    elegir(w, 4.5, "V1")
    ok(js(w, "!document.getElementById('btn-negro-imagen').hidden && document.getElementById('btn-negro-imagen').offsetParent !== null"), "el botón está en el panel del clip")
    tocar(w, "btn-negro-imagen")
    ok(clips(w, "V1") == [[0, 3], [6, 9]] and clips(w, "A1") == [[0, 3], [3, 6], [6, 9]], "la imagen se va y el sonido queda", "%s %s" % (clips(w, "V1"), clips(w, "A1")))
    ir(w, 2.4)
    m = cinta(w, "!S.reproduciendo || tiempoDe(S.cuadro) > 7", 15)
    w.evaluate_js("pausar()")
    esperar(w, "!S.reproduciendo", 10)
    negro = [x for x in m if x[2]]
    con = [x for x in negro if x[7]]
    en_hora = [x for x in con if abs(list(x[7].values())[0] - x[3]) < 0.35]
    ok(len(con) > 0.7 * len(negro) > 5 and len(en_hora) > 0.8 * len(con) and all(k.startswith("A1:") for x in con for k in x[7]), "en el negro el sonido se sigue oyendo, en hora", "%d de %d, en hora %d; %s" % (len(con), len(negro), len(en_hora), con[:1]))
    fuera = [x for x in m if not x[2] and x[7] and not (2.9 < x[3] < 3.1 or 5.9 < x[3] < 6.2)]
    ok(not fuera, "y fuera del negro lo da el video, no los dos a la vez", str(fuera[:2]))
    elegir(w, 4.5, "A1")
    w.evaluate_js("window.dispatchEvent(new KeyboardEvent('keydown', {code: 'Delete', key: 'Delete', bubbles: true}))")
    ok(esperar(w, "__clips('A1').length === 2 && __clips('V1')[1][0] === 6", 10), "borrar después ese sonido no corre nada", str(clips(w, "V1")))
    for _ in range(2):
        w.evaluate_js("operar('deshacer')")
    esperar(w, "__clips('V1').length === 3", 10)

    print("=== 4. por tramo y con el teclado ===")
    w.evaluate_js("S.marcaIn = 1; S.marcaOut = 2; pintarMarcas(); actualizarHerramientas()")
    w.evaluate_js("window.dispatchEvent(new KeyboardEvent('keydown', {code: 'Delete', key: 'Delete', shiftKey: true, bubbles: true}))")
    ok(esperar(w, "__huecos().length === 1", 10) and clips(w, "V1") == [[0, 1], [2, 3], [3, 6], [6, 9]] and js(w, "S.marcaIn === null && S.hueco && Math.abs(S.hueco.inicio - 1) < 0.01"),
       "Mayús+Supr con un tramo marcado: queda en negro y elegido", str(clips(w, "V1")))
    w.evaluate_js("window.dispatchEvent(new KeyboardEvent('keydown', {code: 'Delete', key: 'Delete', bubbles: true}))")
    ok(esperar(w, "__huecos().length === 0", 10) and clips(w, "V1") == [[0, 1], [1, 2], [2, 5], [5, 8]], "Supr con el negro elegido lo cierra", str(clips(w, "V1")))
    for _ in range(2):
        w.evaluate_js("operar('deshacer')")
    ok(esperar(w, "__clips('V1').length === 3", 10), "(deshacer)")
    elegir(w, 8.0, "V1")
    tocar(w, "btn-negro")
    ok(clips(w, "V1") == [[0, 3], [3, 6]] and any("ahora termina antes" in a for a in avisos(w)) and js(w, "S.hueco === null"), "con lo último de la película avisa que ahora termina antes", str(avisos(w))[-120:])
    w.evaluate_js("operar('deshacer')")
    esperar(w, "__clips('V1').length === 3", 10)

    print("=== 5. arrastrar entre líneas ===")
    v = mover_a(w, 4.5, "V1", 4.5, "V2")
    ok(v["pasa"] == "arriba" and clips(w, "V2") == [[3, 6]] and clips(w, "V1") == [[0, 3], [6, 9]] and clips(w, "A2") == [[3, 6]] and js(w, "S.sel && S.sel.clip === pistasDeArriba()[0].clips[0].id"),
       "un clip de la principal, llevado hacia arriba, pasa a «Video 2» con su sonido, en el mismo momento", "%s %s" % (v, clips(w, "V2")))
    ok(js(w, "__huecos().length === 1") and js(w, "document.querySelectorAll('.pista-arriba--destino').length === 0 && lt.fantasma.children.length === 0"), "su lugar queda en negro, y no queda nada dibujado del arrastre")
    ir(w, 4.0)
    ok(es(js(w, "__colorCapa('V2', 0.95, 0.05)"), pe.ROJO), "y se sigue viendo lo mismo, ahora desde la pista de arriba", str(js(w, "__colorCapa('V2', 0.95, 0.05)")))
    v = mover_a(w, 4.5, "V2", 5.0, "V2")
    ok(son(clips(w, "V2"), [[3.5, 6.5]]), "(se lo corre medio segundo)", str(clips(w, "V2")))
    v = mover_a(w, 4.0, "V2", 3.6, "V1")
    ok(v["pasa"] == "principal" and son(clips(w, "V1"), [[0, 3], [3, 6], [6, 9]]) and js(w, "pistasDeArriba().length === 0") and son(clips(w, "A1"), [[0, 3], [3, 6], [6, 9]]),
       "soltarlo en el negro de la principal lo pone ahí, sin correr nada", "%s %s" % (v, clips(w, "V1")))
    mover_a(w, 4.5, "V1", 4.5, "V2")
    mover_a(w, 4.5, "V2", 1.0, "V1")
    ok(son(clips(w, "V1"), [[0, 3], [3, 6], [9, 12]]) and any("entró en el corte más cercano" in a for a in avisos(w)), "sobre un clip entra en el corte más cercano, corre lo que sigue y lo dice", str(clips(w, "V1")))
    for _ in range(2):
        w.evaluate_js("operar('deshacer')")
    ok(esperar(w, "__clips('V1').length === 3 && __huecos().length === 0", 10), "(deshacer)")
    # adentro de la principal
    w.evaluate_js("operar('dejar_en_negro', [S.proy.pistas.find(p => p.id === 'V1').clips[1].grupo])")
    esperar(w, "__huecos().length === 1", 10)
    w.evaluate_js("operar('dividir', [1.0])")
    esperar(w, "__clips('V1').length === 3", 10)
    peor = arrastrar(w, 0.5, 4.5, "V1")
    ok(son(clips(w, "V1"), [[1, 3], [4, 5], [6, 9]]) and js(w, "__huecos().length") == 3, "un clip de 1 s soltado en el medio del negro queda ahí, y deja negro donde estaba", str(clips(w, "V1")))
    ok(peor["cajas"] > 0 and peor["derecha"] <= 0 and peor["ancho"] < 0.01, "mientras se arrastra, los carriles no cambian de ancho", str(peor))
    # los bordes al lado del negro
    peor = arrastrar(w, 5.0, 5.5, "V1", dx0=-3)
    ok(son(clips(w, "V1"), [[1, 3], [4, 5.5], [6, 9]], 0.06) and panel_quieto(peor), "tirar de un borde usa el negro y no corre nada", "%s %s" % (clips(w, "V1"), peor))
    arrastrar(w, clips(w, "V1")[1][1], 8.0, "V1", dx0=-3)
    ok(son(clips(w, "V1")[2:], [[6, 9]]) and clips(w, "V1")[1][1] <= 6.0005 and js(w, "__huecos().length") == 2, "y se para donde empieza el otro clip", str(clips(w, "V1")))
    n = len(avisos(w))
    v = mover_a(w, 8.0, "V1", 3.5, "V1")
    ok("lt__fantasma--no" in " ".join(v["clases"]) and son(clips(w, "V1")[2:], [[6, 9]]) and any("No entra en ese lugar en negro" in a for a in avisos(w)[n - len(avisos(w)):] or avisos(w)),
       "uno que no entra en el negro se dibuja distinto, no se mueve y dice cuánto sobra", "%s %s" % (v, avisos(w)[-1:]))
    w.evaluate_js("(async () => { while (S.proy.puede_deshacer) await operar('deshacer'); })()")
    ok(esperar(w, "!S.proy.puede_deshacer && __clips('V1').length === 1", 15), "(deshacer todo)")

    print("=== 6. los botones del panel ===")
    w.evaluate_js("operar('dividir', [4.0])")
    esperar(w, "__clips('V1').length === 2", 10)
    elegir(w, 2.0, "V1")
    e = js(w, "['btn-pasar-arriba', 'btn-a-principal', 'btn-negro-imagen', 'btn-subir-pista', 'btn-mover-despues'].map(i => document.getElementById(i).offsetParent !== null)")
    ok(e == [True, False, True, False, True], "un clip de la principal ofrece pasarlo encima y dejar solo la imagen en negro", str(e))
    tocar(w, "btn-pasar-arriba")
    ok(clips(w, "V2") == [[0, 4]] and clips(w, "V1") == [[4, 9]] and js(w, "S.sel && S.sel.clip === pistasDeArriba()[0].clips[0].id"), "«Pasar encima»", str(clips(w, "V2")))
    e = js(w, "['btn-pasar-arriba', 'btn-a-principal', 'btn-negro-imagen', 'btn-mover-despues'].map(i => document.getElementById(i).offsetParent !== null)")
    ok(e == [False, True, False, False] and js(w, "document.getElementById('btn-negro').disabled"), "uno de encima ofrece bajarlo a la principal", str(e))
    w.evaluate_js("operar('capa_cambiar', [pistasDeArriba()[0].clips[0].id, {modo: 'recuadro'}])")
    esperar(w, "pistasDeArriba()[0].clips[0].capa.params.modo === 'recuadro'", 10)
    tocar(w, "btn-a-principal")
    ok(clips(w, "V1") == [[0, 4], [4, 9]] and js(w, "pistasDeArriba().length === 0") and any("se ve a pantalla completa" in a for a in avisos(w)), "«Bajar a la principal», y avisa que perdió el recuadro", str(avisos(w)[-1:]))

    print("=== 7. empezar en negro, otro archivo después, editar mientras se reproduce ===")
    w.evaluate_js("(async () => { while (S.proy.puede_deshacer) await operar('deshacer'); await operar('dejar_en_negro_rango', [0, 7]);"
                  " const f = Object.values(S.proy.fuentes).find(x => /azul/.test(x.nombre)); await operar('insertar_fuente', [f.id, 1.5]); })()")
    ok(esperar(w, "__clips('V1').length === 2 && __clips('V1')[0][0] === 1.5", 15), "(negro de 0 a 1,5; el azul hasta 5,5; negro hasta 7; el rojo)", str(clips(w, "V1")))
    w.evaluate_js("S.medidasCuadro = null; imagenesNegras.clear(); irA(1, ANCHO_NITIDO)")
    time.sleep(0.8)
    e = js(w, "[medidasDePelicula(), S.proy.pistas[0].clips[0].forma, document.getElementById('capa-cuadro').naturalWidth / document.getElementById('capa-cuadro').naturalHeight]")
    ok(e[1] and abs(e[2] - 640 / 360.0) < 0.02, "el negro del principio tiene la forma de la película, aunque no se haya visto ninguna imagen", str(e))
    for vuelta in range(3):          # varias veces: que el archivo que sigue no vuelva solo a empezar (WebKitGTK) sale cada tanto
        ir(w, 0.0)
        m = cinta(w, "!S.reproduciendo", 30)
        total = (m[-1][0] - m[0][0]) / 1000.0 if m else 0
        ok(8.2 < total < 11.5 and all(b[3] >= a[3] - 1e-6 for a, b in zip(m, m[1:])), "vuelta %d: tarda lo que dura la película y el cursor nunca vuelve atrás" % (vuelta + 1), "%.1f s" % total)
        time.sleep(0.6)
    colores = "".join(("N" if es(x[6][1], pe.NEGRO, 14) else "A" if es(x[6][1], pe.AZUL) else "R" if es(x[6][1], pe.ROJO) else "?") for x in m if x[6])
    orden = "".join(c for i, c in enumerate(colores) if i == 0 or colores[i - 1] != c)
    ok(orden == "NANR", "se ve negro, el azul, negro y el rojo, sin que se cuele otra imagen", orden + " " + str(len(colores)))
    # cerrar el hueco mientras se reproduce adentro
    ir(w, 5.6)
    w.evaluate_js("__play()")
    esperar(w, "S.reproduciendo && S.negro", 10, 0.05)
    w.evaluate_js("operar('cerrar_hueco', [6.0])")
    ok(esperar(w, "S.reproduciendo && !S.negro && __clips('V1')[1][0] === 5.5 && !el.capaVideo.hidden && !el.capaVideo.paused && tiempoDe(S.cuadro) > 5.7", 10, 0.05), "cerrando el hueco mientras se lo reproduce, sigue con el clip que quedó ahí",
       str(js(w, "[S.reproduciendo, !!S.negro, tiempoDe(S.cuadro), el.capaVideo.hidden]")))
    w.evaluate_js("pausar()")
    esperar(w, "!S.reproduciendo", 10)
    # el teléfono: una sola pista encima
    os.environ["MOVIOLA_ANDROID"] = "1"
    try:
        elegir(w, 3.0, "V1")
        tocar(w, "btn-pasar-arriba")
        ok(len(clips(w, "V2")) == 1, "(teléfono simulado) «Pasar encima» lo pasa a «Video 2»", str(clips(w, "V2")))
        n = len(avisos(w))
        w.evaluate_js("operar('mover_clip', [pistasDeArriba()[0].clips[0].id, 6.0])")
        time.sleep(0.8)
        elegir(w, 6.5, "V1")
        tocar(w, "btn-pasar-arriba")
        ok(len(avisos(w)) > n and "teléfono" in avisos(w)[-1] and js(w, "pistasDeArriba().length") == 1, "y donde ya hay uno, explica por qué no", str(avisos(w)[-1:]))
    finally:
        os.environ.pop("MOVIOLA_ANDROID", None)
    ok(js(w, "window.__errores") == [], "la página no tiró ningún error", str(js(w, "window.__errores"))[:300])
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    base = pe.crear("app-base.mp4", "red", 9, tono="sube")
    azul = pe.crear("app-azul.mp4", "blue", 4, fps="25", tono=1500)
    api = app.API()
    api.cache = os.path.join(pe.TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=950)
        webview.start(correr, (webview.windows[0], (base, azul)))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
