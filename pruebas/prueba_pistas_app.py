# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un video encima de otro (2.0) en la página, con la ventana REAL.

Uso:  python -I -X utf8 pruebas/prueba_pistas_app.py

  1. «Poner encima» desde el panel de archivos: el carril «Video 2», el clip elegido y la sección «Lugar en la imagen»;
  2. el visor: la capa a pantalla completa y en un recuadro (el lugar que dice el motor), y solo mientras dura el clip;
  3. arrastrar el recuadro en el visor, las claves de lugar y un solo «Deshacer»;
  4. la línea de tiempo: mover el clip de arriba con su audio, recortarle un borde y cambiarlo de carril (arrastrando y con
     los botones del panel); y que lo que se dibuja mientras se arrastra no deje desplazable el panel de los carriles;
  4b. en una ventana baja, donde los carriles se desplazan dentro de su panel: el carril que se arrastra sigue bajo el puntero;
  5. el tramo negro: lo de arriba sigue después del final de la pista principal y el cursor llega hasta ahí;
  6. reproducir: la capa se mueve, el reloj cruza al tramo negro y la película termina donde tiene que; pausar y saltar ahí;
  6b. a otra velocidad, la imagen del clip de arriba y su sonido van a esa velocidad, juntos;
  7. tres pistas: el segundo video va a «Video 3», un tercero no entra; el teléfono (dos pistas);
  8. «Pegar a un objeto» del video de abajo;
  9. borrar, y que no quede ningún error;
  9b. la pista principal vacía con algo arriba: toda la película es tramo negro.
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-pistas-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_pistas_exportar as pe  # noqa: E402
import ventana_css  # noqa: E402
from motor import efectos  # noqa: E402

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


AYUDAS = """
window.__errores = [];
window.addEventListener('error', (e) => { window.__errores.push(String(e.message || e)); });
window.addEventListener('unhandledrejection', (e) => { window.__errores.push('promesa: ' + String(e.reason && e.reason.message || e.reason)); });
window.__ev = (tipo, x, y, extra) => {
  const o = document.elementFromPoint(x, y) || document.body;
  o.dispatchEvent(new PointerEvent(tipo, Object.assign({bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 9, pointerType: 'mouse', button: 0, buttons: tipo === 'pointerup' ? 0 : 1}, extra || {})));
};
window.__px = (t) => { const r = el.carriles.getBoundingClientRect(); return r.left + t / S.duracion * r.width; };
window.__y = (id) => { const n = id === 'V1' ? el.tira : document.querySelector('[data-carril="' + id + '"]'); const r = n.getBoundingClientRect(); return r.top + r.height / 2; };
window.__clips = (id) => { const p = S.proy.pistas.find(x => x.id === id); return p ? p.clips.map(c => [Math.round(c.inicio * 1000) / 1000, Math.round(finClip(c) * 1000) / 1000]) : null; };
window.__arriba = () => pistasDeArriba().map(p => [p.id, p.clips.length]);
// lo que se ve de una pista de arriba en el visor: su caja como fracción de la imagen, su opacidad y qué muestra
window.__capa = (pid) => {
  const k = document.querySelector('.capa-visor[data-pista="' + pid + '"]');
  if (!k || k.hidden) return null;
  const r = k.getBoundingClientRect(), m = medioVisor().getBoundingClientRect();
  const img = k.querySelector('img'), v = k.querySelector('video');
  return {x: (r.left - m.left) / m.width, y: (r.top - m.top) / m.height, w: r.width / m.width, h: r.height / m.height, op: Number(k.style.opacity),
          img: !img.hidden && !!img.getAttribute('src') && img.naturalWidth > 0, video: !!(v && !v.hidden), cid: k.dataset.cid};
};
// el color de un punto (en fracciones) de una imagen o de un video
window.__color = (n, fx, fy) => {
  const w = n.naturalWidth || n.videoWidth, h = n.naturalHeight || n.videoHeight;
  if (!w) return null;
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const x = c.getContext('2d'); x.drawImage(n, 0, 0, w, h);
  const d = x.getImageData(Math.floor(fx * w), Math.floor(fy * h), 1, 1).data;
  return [d[0], d[1], d[2]];
};
// el número de cuadro que los videos de prueba llevan dibujado en el centro: 12 bloques de B píxeles (blanco = 1), el de menos peso a la izquierda,
// en una imagen de W x H. Se lee de la imagen o del video de una capa (lo que esté a la vista)
window.__cuadroDeCapa = (pid, W, H, B) => {
  const k = document.querySelector('.capa-visor[data-pista="' + pid + '"]'); const v = k && k.querySelector('video');
  const n = k ? (v && !v.hidden ? v : k.querySelector('img')) : null;
  const w = n ? (n.naturalWidth || n.videoWidth) : 0, h = n ? (n.naturalHeight || n.videoHeight) : 0;
  if (!w) return null;
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const x = c.getContext('2d'); x.drawImage(n, 0, 0, w, h);
  const x0 = (W - 12 * B) / 2;
  let num = 0;
  for (let i = 0; i < 12; i++) { const d = x.getImageData(Math.floor((x0 + (i + 0.5) * B) / W * w), Math.floor(h / 2), 1, 1).data; if (d[0] + d[1] + d[2] > 384) num += (1 << i); }
  return num;
};
window.__colorCapa = (pid, fx, fy) => { const k = document.querySelector('.capa-visor[data-pista="' + pid + '"]'); const v = k && k.querySelector('video'); return k ? __color(v && !v.hidden ? v : k.querySelector('img'), fx, fy) : null; };
// arrastrar la capa en el visor: dx, dy en fracciones de la imagen
window.__arrastrarCapa = (pid, dx, dy) => {
  const k = document.querySelector('.capa-visor[data-pista="' + pid + '"]');
  const r = k.getBoundingClientRect(), m = medioVisor().getBoundingClientRect();
  const x0 = r.left + r.width / 2, y0 = r.top + r.height / 2;
  const ev = (t, x, y) => k.dispatchEvent(new PointerEvent(t, {bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 7, pointerType: 'mouse', button: 0, buttons: t === 'pointerup' ? 0 : 1}));
  ev('pointerdown', x0, y0);
  for (let i = 1; i <= 4; i++) ev('pointermove', x0 + dx * m.width * i / 4, y0 + dy * m.height * i / 4);
  ev('pointerup', x0 + dx * m.width, y0 + dy * m.height);
};
window.__campo = (nombre) => [...document.querySelectorAll('#capa-cuerpo .campo')].find(c => c.firstChild.textContent.trim().startsWith(nombre));
"""


def punto(w, tipo, t, pista, extra=None, dx=0):
    w.evaluate_js("__ev(%s, __px(%s) + %s, __y(%s), %s)" % (json.dumps(tipo), repr(float(t)), repr(float(dx)), json.dumps(pista), json.dumps(extra or {})))
    time.sleep(0.12)


# lo que el panel de los carriles puede desplazar de más (hacia abajo y hacia la derecha), el ancho de los carriles y las cajas del arrastre
SOBRA = ("(() => { const d = lt.desp; return {abajo: d.scrollHeight - d.clientHeight, derecha: d.scrollWidth - d.clientWidth,"
         " ancho: Math.round(el.carriles.getBoundingClientRect().width * 100) / 100, cajas: lt.fantasma.children.length}; })()")


def arrastrar(w, desde, hasta, pista, pasos=4, dx0=0):
    """Un arrastre en la línea de tiempo. Devuelve lo peor que se midió MIENTRAS se arrastraba, contra lo que había antes de empezar:
    cuánto más se puede desplazar el panel de los carriles hacia abajo y hacia la derecha, cuánto cambió el ancho de los carriles
    y cuántas cajas (el fantasma, lo que se recorta, el borde nuevo) llegó a haber dibujadas."""
    antes = js(w, SOBRA)
    peor = {"abajo": 0, "derecha": 0, "ancho": 0.0, "cajas": 0}
    punto(w, "pointerdown", desde, pista, dx=dx0)
    for k in range(1, pasos + 1):
        punto(w, "pointermove", desde + (hasta - desde) * k / pasos, pista, dx=dx0)
        m = js(w, SOBRA)
        peor = {"abajo": max(peor["abajo"], m["abajo"] - antes["abajo"]), "derecha": max(peor["derecha"], m["derecha"] - antes["derecha"]),
                "ancho": max(peor["ancho"], abs(m["ancho"] - antes["ancho"])), "cajas": max(peor["cajas"], m["cajas"])}
    punto(w, "pointerup", hasta, pista, dx=dx0)
    time.sleep(0.9)
    return peor


def panel_quieto(peor):
    """Si mientras se arrastraba hubo cajas dibujadas y el panel de los carriles no cambió: ni más para desplazar ni otro ancho."""
    return peor["cajas"] > 0 and peor["abajo"] <= 0 and peor["derecha"] <= 0 and peor["ancho"] < 0.01


def ir(w, t, espera=0.6):
    w.evaluate_js("irA(cuadroDe(%s), ANCHO_NITIDO)" % repr(float(t)))
    time.sleep(espera)


def capa(w, pid="V2"):
    return js(w, "__capa(%s)" % json.dumps(pid))


def cerca(a, b, tol=0.012):
    return a is not None and abs(a - b) <= tol


def es(color, que, tol=45):
    return color is not None and all(abs(a - b) <= tol for a, b in zip(color, que))


def del_motor(clip, ancho=640, alto=360):
    """Dónde pone el exportador a un clip de arriba sobre una imagen de ancho x alto, como fracciones de la imagen: la cuenta de
    motor/efectos.py (lugar_capa), hecha con el lugar del clip y la forma que el motor le mandó a la página. Solo para un
    lugar sin claves: x e y salen como cuentas del filtro overlay con el tamaño de la imagen (W, H) y el del clip (w, h)."""
    w, h, x, y = efectos.lugar_capa({"params": clip["capa"]["params"], "claves": {}}, ancho, alto, clip["forma"], lambda var: var)
    amb = {"W": float(ancho), "H": float(alto), "w": float(w), "h": float(h)}
    return {"x": float(eval(x, {"__builtins__": {}}, amb)) / ancho, "y": float(eval(y, {"__builtins__": {}}, amb)) / alto,
            "w": w / float(ancho), "h": h / float(alto)}


def como_el_motor(k, clip, tol=0.012):
    """Si la capa del visor (k: {x, y, w, h} en fracciones de la imagen) está donde el motor va a poner ese clip."""
    m = del_motor(clip)
    return k is not None and all(abs(k[c] - m[c]) <= tol for c in "xywh")


def arriba(w, pid="V2", i=0):
    return js(w, "(() => { const p = S.proy.pistas.find(x => x.id === %s); return p ? p.clips[%d] : null; })()" % (json.dumps(pid), i))


def avisos(w):
    return js(w, "[...document.querySelectorAll('#avisos .aviso__texto')].map(p => p.textContent)") or []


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
    base, azul, parado = fuentes
    time.sleep(3)
    ventana_css.poner(w, 1400, 950)
    w.evaluate_js("pedirAbrir(%s)" % json.dumps(base))
    ok(esperar(w, "S.proy && S.ruta && document.getElementById('cargando').hidden", 30), "(se abre el video de abajo: rojo, 6 s)")
    w.evaluate_js(AYUDAS)
    w.evaluate_js("sumarRutas(%s)" % json.dumps([azul, parado]))
    ok(esperar(w, "Object.keys(S.proy.fuentes).length === 3 && Object.keys(S.medios).length === 3 && fx.capa", 40), "(se suman al panel uno azul de 4 s y uno verde, parado, de 3 s)")
    time.sleep(0.5)

    print("=== 1. «Poner encima» ===")
    ok(js(w, "document.getElementById('arriba').hidden") is True, "sin nada encima no hay carriles de arriba")
    ir(w, 2.0)
    w.evaluate_js("elegirPestana('archivos')")
    time.sleep(0.3)
    botones = js(w, "[...document.querySelectorAll('.medio-item')].map(i => [...i.querySelectorAll('.medio__btn')].map(b => b.dataset.accion))")
    ok(all("encima" in b for b in botones), "cada video del panel tiene su botón «Poner encima»", str(botones))
    w.evaluate_js("document.querySelectorAll('.medio-item')[1].querySelector('[data-accion=encima]').click()")
    ok(esperar(w, "pistasDeArriba().length === 1", 10), "«Poner encima» crea la pista de arriba")
    time.sleep(0.8)
    c = arriba(w)
    ok(js(w, "__clips('V2')") == [[2, 6]] and js(w, "__clips('A2')") == [[2, 6]] and js(w, "__clips('V1')") == [[0, 6]],
       "el video va a «Video 2» desde el cursor (2 s), con su audio en una pista de audio, y no corre nada", "%s %s" % (js(w, "__clips('V2')"), js(w, "__clips('A2')")))
    e = js(w, "({sel: S.sel && S.sel.grupo, pest: document.getElementById('props').dataset.pestana, sec: document.getElementById('sec-capa').hidden, titulo: document.getElementById('inspector-titulo').textContent,"
              " color: document.getElementById('campo-color').hidden, orden: document.getElementById('sec-orden').hidden, subir: document.getElementById('btn-subir-pista').disabled,"
              " bajar: document.getElementById('btn-bajar-pista').disabled, antes: document.getElementById('btn-mover-antes').hidden})")
    ok(e["sel"] == c["grupo"] and e["pest"] == "clip" and e["sec"] is False, "queda elegido, y el panel pasa a «Clip», con la sección «Lugar en la imagen»", str(e))
    ok("Video 2" in e["titulo"] and e["color"] is True, "el panel dice de qué pista es, y no ofrece color de fundido (va hacia transparente)", e["titulo"])
    ok(e["orden"] is False and e["subir"] is False and e["bajar"] is True and e["antes"] is True, "ofrece «Subir de pista» (y no «Bajar», ni cambiarlo de orden)", str(e))
    e = js(w, "({oculto: document.getElementById('arriba').hidden, carriles: [...document.querySelectorAll('.pista-arriba')].map(d => [d.dataset.carril, d.querySelector('.carril__rotulo').textContent, d.querySelectorAll('.clip--arriba').length]),"
              " sel: !!document.querySelector('.pista-arriba .clip--sel'), minis: document.querySelectorAll('.pista-arriba .mini').length,"
              " encima: document.getElementById('arriba').getBoundingClientRect().bottom <= document.querySelector('.pelicula').getBoundingClientRect().top + 1})")
    ok(e["oculto"] is False and e["carriles"] == [["V2", "Video 2", 1]] and e["sel"] and e["minis"] >= 2 and e["encima"],
       "aparece el carril «Video 2», encima de la película, con el clip elegido y sus miniaturas", str(e))
    ok(any("quedó encima" in a and "Video 2" in a for a in avisos(w)), "y avisa dónde quedó", str(avisos(w))[-160:])
    campos = js(w, "[...document.querySelectorAll('#capa-cuerpo .campo')].map(c => [c.firstChild.textContent.trim(), c.hidden])")
    ok(campos[0] == ["Cómo se ve", False] and ["Opacidad", False] in campos and ["Posición", True] in campos and ["Tamaño (del ancho)", True] in campos,
       "a pantalla completa, la sección ofrece cómo se ve y la opacidad; lo del recuadro está escondido", str(campos))

    print("=== 2. el visor ===")
    ok(esperar(w, "(__capa('V2') || {}).img", 10), "en el cursor se ve la capa")
    k = capa(w)
    ok(cerca(k["x"], 0) and cerca(k["y"], 0) and cerca(k["w"], 1) and cerca(k["h"], 1) and k["op"] == 1, "a pantalla completa tapa toda la imagen", str(k))
    ok(es(js(w, "__colorCapa('V2', 0.1, 0.1)"), pe.AZUL) and es(js(w, "__color(document.getElementById('capa-cuadro'), 0.1, 0.1)"), pe.ROJO),
       "la capa es el video azul; debajo sigue el rojo", "%s %s" % (js(w, "__colorCapa('V2', 0.1, 0.1)"), js(w, "__color(document.getElementById('capa-cuadro'), 0.1, 0.1)")))
    w.evaluate_js("(() => { const s = document.querySelector('[data-fxk=\"capa:modo\"]'); s.value = 'recuadro'; s.dispatchEvent(new Event('change')); })()")
    ok(esperar(w, "pistasDeArriba()[0].clips[0].capa.params.modo === 'recuadro'", 10), "«En un recuadro»")
    time.sleep(0.6)
    k = capa(w)
    # la cuenta del motor: 30 % del ancho, la forma del clip (16:9, como la imagen) y el margen del 3 % DEL ANCHO en los dos sentidos
    ok(cerca(k["w"], 0.30) and cerca(k["h"], 0.30) and cerca(k["x"], 1 - 0.30 - 0.03) and cerca(k["y"], 1 - 0.30 - 0.03 * 640 / 360.0),
       "el recuadro está donde lo va a poner el exportador: 30 % del ancho, abajo a la derecha, con su margen", str(k))
    ok(como_el_motor(k, arriba(w)), "y es el lugar que da la cuenta del motor (efectos.lugar_capa) para ese clip", "%s / %s" % (k, del_motor(arriba(w))))
    for posicion in ("arriba_izquierda", "centro", "abajo_centro"):
        w.evaluate_js("operar('capa_cambiar', [%s, {posicion: %s, tamano: 45, margen: 8}])" % (json.dumps(c["id"]), json.dumps(posicion)))
        esperar(w, "pistasDeArriba()[0].clips[0].capa.params.posicion === %s" % json.dumps(posicion), 10)
        time.sleep(0.4)
        ok(como_el_motor(capa(w), arriba(w)), "en «%s», al 45 %% y con 8 %% de margen, también" % posicion, "%s / %s" % (capa(w), del_motor(arriba(w))))
    w.evaluate_js("operar('capa_cambiar', [%s, {posicion: 'abajo_derecha', tamano: 30, margen: 3}])" % json.dumps(c["id"]))
    esperar(w, "pistasDeArriba()[0].clips[0].capa.params.posicion === 'abajo_derecha' && pistasDeArriba()[0].clips[0].capa.params.tamano === 30", 10)
    time.sleep(0.4)
    campos = dict(js(w, "[...document.querySelectorAll('#capa-cuerpo .campo')].map(c => [c.firstChild.textContent.trim(), c.hidden])"))
    ok(campos.get("Posición") is False and campos.get("Tamaño (del ancho)") is False and campos.get("Margen") is False and campos.get("Lugar: de izquierda a derecha") is True
       and campos.get("Pegar a un objeto") is False, "la sección muestra ahora posición, tamaño y margen, y «Pegar a un objeto»; el lugar a mano, solo si la posición es libre", str(campos))
    ok(js(w, "document.querySelectorAll('.pista-arriba .clip__recuadro').length") == 1, "el clip lleva en el carril la marca de que va en un recuadro")
    ir(w, 1.0)
    antes = capa(w)
    ir(w, 5.967)
    ultimo = capa(w)
    ok(antes is None and ultimo is not None, "la capa se ve solo mientras dura el clip: antes de que entre, no; en su último cuadro, sí", "%s / %s" % (antes, bool(ultimo)))
    # el borde de entrada, al cuadro: el clip entra a los 2 s (cuadro 60 de la película, que va a 30 por segundo)
    ir(w, 2.0 - 1 / 30.0)
    justo_antes = capa(w)
    ir(w, 2.0)
    ok(justo_antes is None and esperar(w, "(__capa('V2') || {}).img", 5), "entra en el cuadro exacto: en el anterior todavía no está", "%s / %s" % (justo_antes, capa(w)))
    LEER = "__cuadroDeCapa('V2', %d, %d, %d)" % (pe.W, pe.H, pe.BLOQUE)
    ok(esperar(w, LEER + " === 0", 5), "y lo que muestra es el primer cuadro de su archivo (el número que lleva dibujado)", str(js(w, LEER)))
    ir(w, 3.0)
    ok(esperar(w, LEER + " === 25", 5), "un segundo después, el cuadro 25 de su archivo (va a 25 por segundo): la capa muestra el cuadro que toca, no uno cualquiera", str(js(w, LEER)))
    w.evaluate_js("(() => { const r = __campo('Tamaño').querySelector('input[type=range]'); r.value = '50'; r.dispatchEvent(new Event('input')); })()")
    time.sleep(0.3)
    ok(cerca(capa(w)["w"], 0.50) and arriba(w)["capa"]["params"]["tamano"] == 30, "mientras se mueve el deslizador del tamaño el recuadro lo sigue, sin guardar nada todavía", str(capa(w)["w"]))
    w.evaluate_js("__campo('Tamaño').querySelector('input[type=range]').dispatchEvent(new Event('change'))")
    ok(esperar(w, "pistasDeArriba()[0].clips[0].capa.params.tamano === 50", 10) and cerca(capa(w)["w"], 0.50), "y al soltarlo se guarda")
    w.evaluate_js("(() => { const r = __campo('Opacidad').querySelector('input[type=range]'); r.value = '0.5'; r.dispatchEvent(new Event('change')); })()")
    ok(esperar(w, "pistasDeArriba()[0].clips[0].capa.params.opacidad === 0.5", 10) and esperar(w, "__capa('V2').op === 0.5", 5), "la opacidad también se ve en el visor")
    w.evaluate_js("operar('capa_cambiar', [%s, {opacidad: 1, tamano: 30}])" % json.dumps(c["id"]))
    time.sleep(0.6)
    # los fundidos de un clip de arriba van hacia transparente
    w.evaluate_js("operar('fade_grupo', [%s, 'in', 1.0, 'tri', null])" % json.dumps(c["grupo"]))
    time.sleep(0.6)
    ir(w, 2.5)
    ok(cerca(capa(w)["op"], 0.5, 0.03) and js(w, "Number(document.getElementById('fundido-visor').style.opacity)") == 0,
       "con un fundido de entrada de 1 s, a medio segundo la capa se ve a la mitad, y lo de abajo no se oscurece", str(capa(w)["op"]))
    w.evaluate_js("operar('fade_grupo', [%s, 'in', 0, 'tri', null])" % json.dumps(c["grupo"]))
    time.sleep(0.6)

    print("=== 3. arrastrar el recuadro en el visor, y sus claves ===")
    ir(w, 3.0)
    w.evaluate_js("__arrastrarCapa('V2', -0.30, -0.20)")
    ok(esperar(w, "pistasDeArriba()[0].clips[0].capa.params.posicion === 'libre'", 10), "arrastrar el recuadro lo deja en un lugar a mano")
    time.sleep(0.5)
    p, k = arriba(w)["capa"]["params"], capa(w)
    # abajo a la derecha era x = 0,67; se corrió 0,30 a la izquierda: 0,37 de 0,70 que sobra = 52,9 %
    ok(cerca(k["x"], 0.37, 0.015) and cerca(p["x"], 0.37 / 0.70 * 100, 1.5) and cerca(k["x"], (1 - k["w"]) * p["x"] / 100.0, 0.004) and cerca(k["y"], (1 - k["h"]) * p["y"] / 100.0, 0.004),
       "queda donde se soltó, y lo guardado (el % de lo que sobra) es ese lugar", "x %.3f y %.3f, guardado %s %s" % (k["x"], k["y"], p["x"], p["y"]))
    ok(como_el_motor(k, arriba(w)), "que es donde el motor pone un recuadro ubicado a mano", "%s / %s" % (k, del_motor(arriba(w))))
    campos = dict(js(w, "[...document.querySelectorAll('#capa-cuerpo .campo')].map(c => [c.firstChild.textContent.trim(), c.hidden])"))
    ok(campos.get("Lugar: de izquierda a derecha") is False and campos.get("Margen") is False, "ahora la sección muestra los deslizadores del lugar", str(campos))
    x_a = p["x"]
    w.evaluate_js("__campo('Lugar: de izquierda').querySelector('.kf__rombo').click()")
    ok(esperar(w, "(pistasDeArriba()[0].clips[0].capa.claves || {}).x", 10), "◆ pone una clave de lugar en la línea roja")
    ir(w, 5.0)
    w.evaluate_js("__arrastrarCapa('V2', 0.20, 0.10)")
    ok(esperar(w, "(() => { const k = pistasDeArriba()[0].clips[0].capa.claves; return k.x && k.x.length === 2 && k.y && k.y.length === 2; })()", 10),
       "con el lugar animado, soltar el recuadro en otro momento pone la clave de x y la de y", str(arriba(w)["capa"].get("claves")))
    time.sleep(0.4)
    claves = arriba(w)["capa"]["claves"]
    ok(claves["x"][0] == [1.0, x_a] and claves["x"][1][0] == 3.0 and claves["x"][1][1] > x_a + 20, "las claves van en segundos del archivo del clip (1 s y 3 s), con el lugar de cada momento", str(claves))
    ok(claves["y"][0] == [1.0, p["y"]] and claves["y"][1][0] == 3.0 and claves["y"][1][1] > p["y"] + 5,
       "la «y», que no estaba animada, queda con su valor de antes donde empieza la animación: lo anterior no cambia", str(claves["y"]))
    ir(w, 4.0)
    medio = capa(w)["x"]
    esperado = (1 - 0.30) * (x_a + (claves["x"][1][1] - x_a) / 2.0) / 100.0
    ok(cerca(medio, esperado, 0.006), "a mitad de camino entre las dos claves, el recuadro del visor está a mitad de camino", "%.3f, esperado %.3f" % (medio, esperado))
    ok(js(w, "document.querySelectorAll('.pista-arriba .clip__kf').length") == 2 and js(w, "!!document.querySelector('.pista-arriba .clip__kf-abrir')"),      # x e y caen en los mismos dos lugares
       "el clip muestra sus claves en el carril, y el triángulo para abrirlas")
    w.evaluate_js("document.querySelector('.pista-arriba .clip__kf-abrir').click()")
    time.sleep(0.5)
    filas = js(w, "[...document.querySelectorAll('#kf-carriles .kf-carril__rotulo')].map(n => n.textContent)")
    ok(len(filas) == 2 and all("Lugar en la imagen" in f for f in filas) and js(w, "document.querySelectorAll('#kf-carriles .kf-rombo').length") == 4,
       "el triángulo abre una fila por ajuste animado del lugar, con un rombo por clave", str(filas))
    w.evaluate_js("document.querySelector('.pista-arriba .clip__kf-abrir').click()")
    time.sleep(0.3)
    w.evaluate_js("operar('deshacer', [])")
    time.sleep(0.8)
    claves = arriba(w)["capa"].get("claves") or {}
    ok(len(claves.get("x", [])) == 1 and "y" not in claves, "un solo «Deshacer» saca las dos claves que puso el arrastre", str(claves))
    w.evaluate_js("operar('rehacer', [])")
    time.sleep(0.8)
    # las claves de lugar cuentan solo con el recuadro ubicado a mano: en una de las nueve posiciones quedan guardadas, sin usarse
    w.evaluate_js("operar('capa_cambiar', [%s, {posicion: 'arriba_izquierda'}])" % json.dumps(c["id"]))
    esperar(w, "pistasDeArriba()[0].clips[0].capa.params.posicion === 'arriba_izquierda'", 10)
    time.sleep(0.5)
    ir(w, 4.0)
    quieto = arriba(w)
    ok(como_el_motor(capa(w), quieto) and len(quieto["capa"]["claves"]["x"]) == 2 and js(w, "document.querySelectorAll('.pista-arriba .clip__kf').length") == 0,
       "pasado a «arriba a la izquierda», el recuadro va a esa esquina y las claves de lugar no se usan ni se dibujan (pero siguen guardadas)", "%s / %s" % (capa(w), del_motor(quieto)))
    w.evaluate_js("operar('deshacer', [])")
    esperar(w, "pistasDeArriba()[0].clips[0].capa.params.posicion === 'libre'", 10)
    time.sleep(0.5)
    ok(js(w, "document.querySelectorAll('.pista-arriba .clip__kf').length") == 2 and cerca(capa(w)["x"], esperado, 0.006), "(deshacer: de vuelta a mano, con sus claves)", str(capa(w)))

    print("=== 4. la línea de tiempo: mover, recortar y cambiar de carril ===")
    peor = arrastrar(w, 3.0, 4.0, "V2")
    ok(js(w, "__clips('V2')") == [[3, 7]] and js(w, "__clips('A2')") == [[3, 7]] and js(w, "__clips('V1')") == [[0, 6]],
       "arrastrar el clip de arriba lo lleva a donde se suelta, con su audio, sin mover la principal", "%s %s" % (js(w, "__clips('V2')"), js(w, "__clips('A2')")))
    ok(panel_quieto(peor), "mientras se lo arrastra, el fantasma no vuelve desplazable el panel de los carriles ni les cambia el ancho", str(peor))
    arrastrar(w, 4.0, 5.0, "A2")
    ok(js(w, "__clips('V2')") == [[4, 8]] and js(w, "__clips('A2')") == [[4, 8]], "agarrándolo de su audio se mueve igual: son un solo clip", "%s" % js(w, "__clips('V2')"))
    w.evaluate_js("operar('deshacer', [])")
    time.sleep(0.8)
    peor = arrastrar(w, 6.97, 6.5, "V2")
    ok(js(w, "__clips('V2')") == [[3, 6.5]] and js(w, "__clips('A2')") == [[3, 6.5]], "tirar de su borde lo acorta (él y su audio), y no corre nada", "%s" % js(w, "__clips('V2')"))
    # El borde nuevo se dibuja 2 px más alto que el carril, y acá el carril de más abajo es el del audio del clip: lo que asoma por
    # debajo no tiene que dejar el panel desplazable. Si lo deja, donde las barras de desplazamiento ocupan lugar (Windows) aparece
    # la barra, los carriles se angostan mientras se arrastra y el borde termina en otro lado (6,453 en vez de 6,5 con el texto de Windows al 144 %).
    ok(panel_quieto(peor), "mientras se tira del borde, lo que se dibuja (el recorte y el borde nuevo) no vuelve desplazable el panel de los carriles ni les cambia el ancho", str(peor))
    # de carril: mientras se arrastra aparece, vacío, el carril «Video 3»
    w.evaluate_js("(() => { const x = __px(4.5), y = __y('V2'); __ev('pointerdown', x, y); __ev('pointermove', x + 12, y); })()")
    time.sleep(0.3)
    destino = js(w, "[...document.querySelectorAll('.pista-arriba')].map(d => [d.dataset.carril, d.classList.contains('pista-arriba--destino')])")
    ok(destino == [["V3", True], ["V2", False]], "mientras se arrastra un clip de arriba aparece, vacío y encima, el carril «Video 3»", str(destino))
    w.evaluate_js("(() => { const x = __px(4.5) + 12, y = __y('V3'); __ev('pointermove', x, y); __ev('pointermove', x, y); __ev('pointerup', x, y); })()")
    ok(esperar(w, "pistasDeArriba().length === 1 && pistasDeArriba()[0].id === 'V3'", 10), "soltarlo ahí lo pasa a «Video 3»", str(js(w, "__arriba()")))
    time.sleep(0.6)
    e = js(w, "({carriles: [...document.querySelectorAll('.pista-arriba')].map(d => [d.dataset.carril, d.querySelector('.carril__rotulo').textContent, d.classList.contains('pista-arriba--destino')]),"
              " capa: !!document.querySelector('.capa-visor[data-pista=\"V3\"]'), subir: document.getElementById('btn-subir-pista').disabled, bajar: document.getElementById('btn-bajar-pista').disabled})")
    ok(e["carriles"] == [["V3", "Video 3", False]] and e["subir"] is True and e["bajar"] is False, "queda un solo carril, «Video 3», y el panel ahora ofrece «Bajar de pista»", str(e))
    en_v3 = js(w, "__clips('V3')")
    w.evaluate_js("document.getElementById('btn-bajar-pista').click()")
    ok(esperar(w, "pistasDeArriba().length === 1 && pistasDeArriba()[0].id === 'V2'", 10) and js(w, "__clips('V2')") == en_v3,
       "«Bajar de pista» lo devuelve a «Video 2», en el mismo lugar del tiempo", "%s %s" % (en_v3, js(w, "__clips('V2')")))
    time.sleep(0.5)
    w.evaluate_js("document.getElementById('btn-subir-pista').click()")
    ok(esperar(w, "pistasDeArriba().length === 1 && pistasDeArriba()[0].id === 'V3'", 10) and js(w, "__clips('V3')") == en_v3, "«Subir de pista» lo pasa a «Video 3»", str(js(w, "__arriba()")))
    time.sleep(0.5)
    w.evaluate_js("document.getElementById('btn-bajar-pista').click()")
    ok(esperar(w, "pistasDeArriba().length === 1 && pistasDeArriba()[0].id === 'V2'", 10), "(y de vuelta a «Video 2»)", str(js(w, "__arriba()")))
    time.sleep(0.5)

    print("=== 4b. en una ventana baja los carriles se desplazan: el carril que se arrastra no se va de abajo del puntero ===")
    # En una ventana baja los carriles no entran y se desplazan dentro de su panel (estilo.css). Al empezar a arrastrar un clip de
    # arriba aparece el carril vacío «Video 3», ENCIMA: si eso empujara a los demás hacia abajo, el puntero (que no se movió)
    # quedaría sobre el carril nuevo y el clip cambiaría de pista solo. Acá el puntero va a coordenadas FIJAS, como una mano.
    ventana_css.poner(w, 1024, 600)
    time.sleep(1.2)
    w.evaluate_js("document.getElementById('lt-desplazador').scrollTop = 0")
    time.sleep(0.3)
    d = js(w, "(() => { const q = document.getElementById('lt-desplazador'); return {alto: q.clientHeight, todo: q.scrollHeight, fino: matchMedia('(pointer: fine)').matches}; })()")
    if not (d["fino"] and d["todo"] > d["alto"] + 1):
        print("SALTEADA la parte de la ventana baja: acá los carriles entran todos (%s de %s px) o la pantalla es táctil" % (d["alto"], d["todo"]))
    else:
        antes = js(w, "__clips('V2')")
        medio = (antes[0][0] + antes[0][1]) / 2.0
        w.evaluate_js("(() => { window.__fijo = [__px(%s), __y('V2')]; const [x, y] = window.__fijo; __ev('pointerdown', x, y); __ev('pointermove', x + 12, y); __ev('pointermove', x + 30, y); })()" % repr(medio))
        time.sleep(0.4)
        e = js(w, "(() => { const [x, y] = window.__fijo; const bajo = document.elementFromPoint(x + 30, y).closest('[data-carril]');"
                  " return {bajo: bajo ? bajo.dataset.carril : null, destino: lt.drag ? (lt.drag.pista || null) : 'sin arrastre', tipo: lt.drag ? lt.drag.tipo : null,"
                  " carriles: [...document.querySelectorAll('.pista-arriba')].map(q => q.dataset.carril), corrido: Math.round(document.getElementById('lt-desplazador').scrollTop)}; })()")
        ok(e["tipo"] == "mover-arriba" and e["carriles"] == ["V3", "V2"], "(se está arrastrando el clip de «Video 2», y apareció el carril «Video 3»)", str(e))
        ok(e["bajo"] == "V2" and e["destino"] is None, "el carril «Video 2» sigue bajo el puntero: el clip no cambia de pista por haber aparecido el carril vacío", str(e))
        w.evaluate_js("(() => { const [x, y] = window.__fijo; __ev('pointerup', x + 30, y); })()")
        time.sleep(0.9)
        ok(js(w, "__arriba()") == [["V2", 1]] and js(w, "__clips('V2')") != antes, "al soltarlo sigue en «Video 2», corrido en el tiempo", "%s -> %s" % (antes, js(w, "__clips('V2')")))
        w.evaluate_js("document.getElementById('btn-deshacer').click()")
        t0 = time.time()
        while time.time() - t0 < 10 and js(w, "__clips('V2')") != antes:
            time.sleep(0.2)
        ok(js(w, "__clips('V2')") == antes, "(deshacer lo devuelve)", str(js(w, "__clips('V2')")))
    ventana_css.poner(w, 1400, 950)
    time.sleep(1.0)
    lugar = js(w, "__clips('V2')")[0]

    print("=== 5. el tramo negro: lo de arriba sigue después del final de la principal ===")
    e = js(w, "({dur: S.duracion, total: S.totalCuadros, segs: S.segs.map(s => [s.inicio, s.fin, !!s.negro]), fin: tiempoDe(S.totalCuadros - 1)})")
    cola = lugar[1] - 6.0
    ok(cola > 0.2 and e["segs"][-1][2] is True and abs(e["segs"][-1][1] - lugar[1]) < 0.02 and e["total"] == 180 + round(cola * 30) and abs(e["fin"] - (lugar[1] - 1 / 30.0)) < 0.02,
       "la película dura hasta donde llega el clip de arriba: después de los 180 cuadros de la principal hay cuadros negros, de reloj", str(e))
    w.evaluate_js("irA(S.totalCuadros - 3, ANCHO_NITIDO)")
    time.sleep(0.9)
    e = js(w, "({negro: esCuadroNegro(S.cuadro), t: tiempoDe(S.cuadro), color: __color(document.getElementById('capa-cuadro'), 0.5, 0.2), forma: document.getElementById('capa-cuadro').naturalWidth / document.getElementById('capa-cuadro').naturalHeight,"
              " pos: Number(getComputedStyle(el.carriles).getPropertyValue('--pos')), cuadro: document.getElementById('cuadro-actual').textContent, total: document.getElementById('cuadro-total').textContent})")
    ok(e["negro"] and es(e["color"], pe.NEGRO, 10) and abs(e["forma"] - 16 / 9.0) < 0.02 and e["t"] > 6.0, "el cursor llega al tramo negro: la imagen de abajo es negra, con la forma de la película", str(e))
    ok(abs(e["pos"] - e["t"] / js(w, "S.duracion")) < 0.005 and int(e["total"]) == js(w, "S.totalCuadros") - 1, "el cursor de la línea de tiempo y el contador llegan hasta ahí", str(e))
    k = capa(w)
    ok(k is not None and k["img"] and es(js(w, "__colorCapa('V2', 0.1, 0.1)"), pe.AZUL), "y encima se sigue viendo el clip de arriba", str(k))
    w.evaluate_js("document.getElementById('btn-cuadro-fotos').click()")
    time.sleep(0.6)
    ok(any("la pista principal ya terminó" in a for a in avisos(w)), "«Editar en Fotos» en un cuadro negro avisa que ahí no hay cuadro", str(avisos(w))[-140:])
    # un clic en la línea de tiempo, más allá del final de la principal, lleva el cursor ahí
    punto(w, "pointerdown", 6.3, "V1")
    punto(w, "pointerup", 6.3, "V1")
    time.sleep(0.5)
    ok(abs(js(w, "tiempoDe(S.cuadro)") - 6.3) < 0.04 and js(w, "esCuadroNegro(S.cuadro)"), "un clic después del final de la principal lleva el cursor a ese lugar", str(js(w, "tiempoDe(S.cuadro)")))

    print("=== 6. reproducir ===")
    MUESTRA = ("[S.reproduciendo, !!S.negro, tiempoDe(S.cuadro), el.capaVideo.hidden, el.capaVideo.paused,"
               " (() => { const k = document.querySelector('.capa-visor[data-pista=\"V2\"]'); const v = k && k.querySelector('video');"
               " return k && !k.hidden ? [!!(v && !v.hidden), !!(v && !v.paused), v ? v.currentTime : -1] : null; })()]")

    def reproducir_y_mirar(tope=40.0):
        """Le da play y toma muestras hasta que frena sola (o hasta el tope). Devuelve (muestras, segundos que tardó)."""
        w.evaluate_js("document.getElementById('btn-play').click()")
        muestras, t0, empezo = [], time.time(), None
        while time.time() - t0 < tope:
            m = js(w, MUESTRA)
            muestras.append(m)
            if m[0] and empezo is None:
                empezo = time.time()
            if empezo is not None and not m[0]:
                break
            time.sleep(0.25)
        return muestras, (time.time() - empezo) if empezo else -1

    ir(w, 2.5)
    muestras, tardo = reproducir_y_mirar()
    time.sleep(1.2)
    con_video = [m for m in muestras if m[0] and m[5] and m[5][0] and m[5][1]]
    en_hora = [m for m in con_video if abs(m[5][2] - (m[2] - lugar[0])) < 0.8]
    ok(len(con_video) >= 1 and len(en_hora) >= 1, "mientras se reproduce, la capa es un video que anda, en hora con la línea de tiempo",
       "%d muestras con el video a la vista, %d en hora; por ejemplo %s" % (len(con_video), len(en_hora), con_video[:1]))
    en_negro = [m for m in muestras if m[0] and m[1]]
    ok(len(en_negro) >= 1 and all(m[3] and m[4] and m[2] >= 5.9 for m in en_negro) and any(m[5] for m in en_negro),
       "al terminar la principal la reproducción sigue en el tramo negro, con el reloj: su video queda escondido y la capa se sigue viendo", str(en_negro[:2]))
    fin = js(w, "({rep: S.reproduciendo, negro: !!S.negro, cuadro: S.cuadro, total: S.totalCuadros, color: __color(document.getElementById('capa-cuadro'), 0.5, 0.2), oculto: el.capaVideo.hidden})")
    ok(fin["rep"] is False and fin["negro"] is False and fin["cuadro"] == fin["total"] - 1 and es(fin["color"], pe.NEGRO, 10) and fin["oculto"],
       "y termina sola en el último cuadro de la película, que es negro", str(fin))
    ok(2.5 <= tardo <= (lugar[1] - 2.5) + 4.0, "tarda lo que dura ese tramo (unos %.1f s)" % (lugar[1] - 2.5), "%.1f s" % tardo)
    k = capa(w)
    ok(k is not None and k["img"] and not k["video"], "al frenar, la capa vuelve a ser la imagen del cuadro en que quedó", str(k))
    # desde adentro del tramo negro: no hay video de la principal que reproducir, corre el reloj
    ir(w, 6.2)
    muestras, tardo = reproducir_y_mirar(15.0)
    time.sleep(1.0)
    ok(any(m[0] and m[1] for m in muestras) and not any(m[0] and not m[1] for m in muestras) and js(w, "S.cuadro === S.totalCuadros - 1") and tardo < 3.5,
       "dándole play desde el tramo negro, corre el reloj hasta el final", "%.1f s, %s" % (tardo, muestras[:2]))
    # parado en el final, play vuelve a empezar desde el principio, por la principal
    w.evaluate_js("document.getElementById('btn-play').click()")
    ok(esperar(w, "S.reproduciendo && !S.negro && tiempoDe(S.cuadro) < 3 && !el.capaVideo.hidden", 15), "parado en el final, play vuelve a empezar desde el principio")
    # Saltar al tramo negro mientras se reproduce, y pausar ahí. El tramo negro dura medio segundo: lo que pasa adentro se anota
    # desde la página misma, con su reloj, para no depender de cuánto tarda esta prueba en preguntar.
    w.evaluate_js("window.__salto = {}; irA(cuadroDe(6.03)); setTimeout(() => { window.__salto.negro = [S.reproduciendo, !!S.negro, el.capaVideo.hidden];"
                  " pausar().then(() => { window.__salto.pausa = [S.reproduciendo, tiempoDe(S.cuadro), esCuadroNegro(S.cuadro)]; }); }, 200);")
    ok(esperar(w, "window.__salto.pausa", 10), "(se saltó al tramo negro reproduciendo, y se pausó ahí)")
    s = js(w, "window.__salto")
    ok(s.get("negro") == [True, True, True], "saltando al tramo negro mientras se reproduce, pasa al reloj y esconde el video de la principal", str(s))
    ok(s.get("pausa") and s["pausa"][0] is False and 6.0 <= s["pausa"][1] <= lugar[1] and s["pausa"][2] is True, "al pausar ahí, el cursor queda donde iba, en el tramo negro", str(s))
    time.sleep(0.6)
    # y de vuelta: reproduciendo en la principal, se salta al tramo negro y enseguida a la principal otra vez
    ir(w, 1.0)
    w.evaluate_js("document.getElementById('btn-play').click()")
    ok(esperar(w, "S.reproduciendo && !S.negro && !el.capaVideo.hidden && !el.capaVideo.paused", 15), "(reproduciendo en la principal)")
    w.evaluate_js("window.__salto = {}; irA(cuadroDe(6.03)); setTimeout(() => { window.__salto.negro = [S.reproduciendo, !!S.negro]; irA(cuadroDe(1.0)); }, 200);")
    ok(esperar(w, "window.__salto.negro && S.reproduciendo && !S.negro && !el.capaVideo.hidden && !el.capaVideo.paused && tiempoDe(S.cuadro) >= 1.0 && tiempoDe(S.cuadro) < 4", 10)
       and js(w, "window.__salto.negro") == [True, True], "y volviendo del tramo negro a la principal, su video aparece y sigue andando", "%s %s" % (js(w, "window.__salto"), js(w, MUESTRA)))
    w.evaluate_js("pausar()")
    ok(esperar(w, "!S.reproduciendo && el.capaVideo.hidden", 10), "(pausa)")
    time.sleep(0.8)

    # El instante mismo en que el reloj pasa de la principal al tramo negro: el cursor ya tiene que estar ahí. Si se actualizara
    # recién en la vuelta siguiente del bucle, durante ese rato la página diría «tramo negro» con el cursor todavía en la principal
    # (se vio una vez, con la máquina cargada: cuando el aviso de que el video terminó llega antes que el bucle).
    ir(w, 5.0)
    w.evaluate_js("document.getElementById('btn-play').click()")
    ok(esperar(w, "S.reproduciendo && !S.negro && !el.capaVideo.paused", 15), "(reproduciendo cerca del final de la principal)")
    e = js(w, "(() => { pasarAlSiguienteTramo(); return [!!S.negro, tiempoDe(S.cuadro), esCuadroNegro(S.cuadro)]; })()")
    ok(e[0] is True and e[1] >= 6.0 - 1e-6 and e[2] is True, "al pasar al tramo negro el cursor queda en el tramo negro en el mismo instante", str(e))
    w.evaluate_js("pausar()")
    esperar(w, "!S.reproduciendo && el.capaVideo.hidden", 10)
    time.sleep(0.6)

    print("=== 6b. a otra velocidad: la imagen del clip de arriba y su sonido van a esa velocidad, juntos ===")
    c = arriba(w)
    w.evaluate_js("operar('velocidad', [%s, 2, true, 'repetir'])" % json.dumps(c["grupo"]))
    ok(esperar(w, "pistasDeArriba()[0].clips[0].velocidad === 2", 10), "(el clip de arriba, al doble)", str(js(w, "__clips('V2')")))
    time.sleep(0.6)
    ir(w, max(0.0, js(w, "__clips('V2')")[0][0] - 0.4))
    w.evaluate_js("document.getElementById('btn-play').click()")
    # su audio enlazado está en una pista de audio extra: suena por un elemento de audio aparte, como la música
    MIRAR = ("(() => { const ca = S.proy.pistas.find(p => p.id === 'A2').clips[0]; const a = previa.extras.get(ca.id); const v = document.querySelector('.capa-visor[data-pista=\"V2\"] video');"
             " return [S.reproduciendo, a ? [a.paused, a.playbackRate, a.currentTime] : null, v ? [v.paused, v.playbackRate, v.currentTime] : null]; })()")
    visto, t0 = None, time.time()
    while time.time() - t0 < 10:
        m = js(w, MIRAR)
        if m[1] and m[2] and not m[1][0] and not m[2][0] and m[1][2] > 0.3:
            visto = m
            break
        time.sleep(0.15)
    ok(visto is not None and visto[1][1] == 2 and visto[2][1] == 2 and abs(visto[1][2] - visto[2][2]) < 0.6,
       "reproduciendo, el sonido del clip y su imagen van al doble y a la par (antes un audio extra sonaba siempre a velocidad normal)", str(visto or js(w, MIRAR)))
    w.evaluate_js("pausar()")
    esperar(w, "!S.reproduciendo && el.capaVideo.hidden", 10)
    time.sleep(0.6)
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, "pistasDeArriba()[0].clips[0].velocidad === 1", 10) and js(w, "__clips('V2')")[0] == lugar, "(deshacer: a velocidad normal, donde estaba)", str(js(w, "__clips('V2')")))
    time.sleep(0.6)

    print("=== 7. tres pistas, y el teléfono ===")
    ir(w, 4.0)
    w.evaluate_js("elegirPestana('archivos')")
    time.sleep(0.3)
    w.evaluate_js("document.querySelectorAll('.medio-item')[2].querySelector('[data-accion=encima]').click()")
    ok(esperar(w, "pistasDeArriba().length === 2", 10) and js(w, "__clips('V3')") == [[4, 7]], "otro video que se pisa con el de «Video 2» va a «Video 3»", str(js(w, "__arriba()")))
    time.sleep(0.8)
    e = js(w, "({carriles: [...document.querySelectorAll('.pista-arriba')].map(d => d.dataset.carril), capas: [...document.querySelectorAll('.capa-visor')].map(k => k.dataset.pista),"
              " audios: S.proy.pistas.filter(p => p.tipo === 'audio').map(p => p.id), forma: pistasDeArriba()[1].clips[0].forma})")
    ok(e["carriles"] == ["V3", "V2"] and e["capas"] == ["V2", "V3"], "los carriles van como se ven (el de más arriba tapa), y en el visor «Video 3» queda encima de «Video 2»", str(e))
    ok(e["audios"] == ["A1", "A2"] and e["forma"] == 0.5625, "el video parado no tiene sonido (no suma pista de audio), y el motor manda su forma (9:16)", str(e))
    w.evaluate_js("(() => { const s = document.querySelector('[data-fxk=\"capa:modo\"]'); s.value = 'recuadro'; s.dispatchEvent(new Event('change')); })()")
    ok(esperar(w, "pistasDeArriba()[1].clips[0].capa.params.modo === 'recuadro'", 10) and esperar(w, "(__capa('V3') || {}).img", 10), "(el de «Video 3», en un recuadro)")
    time.sleep(0.5)
    k = capa(w, "V3")
    ok(cerca(k["w"], 0.30) and cerca(k["h"], 0.30 * (640 / 360.0) / (360 / 640.0), 0.02) and es(js(w, "__colorCapa('V3', 0.1, 0.1)"), pe.VERDE),
       "el recuadro del video parado tiene su forma: 30 % del ancho y casi todo el alto", str(k))
    ok(como_el_motor(k, arriba(w, "V3"), 0.02), "igual que en la cuenta del motor", "%s / %s" % (k, del_motor(arriba(w, "V3"))))
    # más grande ya no entraría de alto (60 % del ancho, con su forma, sería casi el doble del alto de la imagen): se achica hasta entrar
    c3 = arriba(w, "V3")
    w.evaluate_js("operar('capa_cambiar', [%s, {tamano: 60, margen: 0}])" % json.dumps(c3["id"]))
    esperar(w, "pistasDeArriba()[1].clips[0].capa.params.tamano === 60", 10)
    time.sleep(0.5)
    k = capa(w, "V3")
    ok(cerca(k["h"], 1.0, 0.02) and cerca(k["w"], (360 / 640.0) / (640 / 360.0), 0.02) and como_el_motor(k, arriba(w, "V3"), 0.02),
       "un video parado al 60 % no entraría de alto: el recuadro se achica hasta ocupar todo el alto, como en el motor", "%s / %s" % (k, del_motor(arriba(w, "V3"))))
    w.evaluate_js("operar('deshacer', [])")
    esperar(w, "pistasDeArriba()[1].clips[0].capa.params.tamano === 30", 10)
    time.sleep(0.5)
    ir(w, 4.5)
    w.evaluate_js("elegirPestana('archivos')")
    time.sleep(0.3)
    antes = js(w, "__arriba()")
    w.evaluate_js("document.querySelectorAll('.medio-item')[1].querySelector('[data-accion=encima]').click()")
    ok(esperar(w, "[...document.querySelectorAll('#avisos .aviso__texto')].some(p => p.textContent.includes('ya no entra otro video encima'))", 10) and js(w, "__arriba()") == antes,
       "un tercero en el mismo lugar no entra, y lo dice", str(avisos(w))[-120:])
    # el teléfono: dos pistas de video, y una sola capa en movimiento. Lo dice el motor (efectos_catalogo); acá se le hace decir eso
    w.evaluate_js("fx.pistasDeVideo = 2")
    w.evaluate_js("capasTick(4.5)")
    time.sleep(0.6)
    e = js(w, "({tope: topeDePistasDeVideo(), mueve: capasEnMovimiento(), v3: (() => { const v = document.querySelector('.capa-visor[data-pista=\"V3\"] video'); return !!v && !!v.getAttribute('src'); })(),"
              " v2: (() => { const k = cp.capas.get('V2'); return k.videoCid; })(), v3cid: cp.capas.get('V3').videoCid})")
    ok(e["tope"] == 2 and e["mueve"] == 1 and e["v3"] and e["v3cid"] and e["v2"] is None, "en el teléfono se mueve una sola capa al reproducir: la de más arriba; la otra queda quieta", str(e))
    w.evaluate_js("capasFin(); pintarCapasVisor()")
    time.sleep(0.4)
    punto(w, "pointerdown", 5.0, "V3")
    punto(w, "pointerup", 5.0, "V3")
    time.sleep(0.4)
    w.evaluate_js("accionBorrar()")
    ok(esperar(w, "pistasDeArriba().length === 1 && pistasDeArriba()[0].id === 'V2'", 10), "(se borra el de «Video 3»)")
    time.sleep(0.5)
    punto(w, "pointerdown", 5.0, "V2")
    punto(w, "pointerup", 5.0, "V2")
    time.sleep(0.5)
    ok(js(w, "document.getElementById('btn-subir-pista').disabled") is True, "en el teléfono, con una sola pista arriba, «Subir de pista» está apagado: no hay tercera")
    w.evaluate_js("(() => { const x = __px(5.0), y = __y('V2'); __ev('pointerdown', x, y); __ev('pointermove', x + 12, y); })()")
    time.sleep(0.3)
    ok(js(w, "document.querySelectorAll('.pista-arriba--destino').length") == 0 and js(w, "!!lt.drag"), "y al arrastrar no aparece ningún carril nuevo")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', code: 'Escape', bubbles: true, cancelable: true}))")
    time.sleep(0.3)
    w.evaluate_js("__ev('pointerup', __px(5.0) + 12, __y('V2'))")
    time.sleep(0.4)
    ok(js(w, "__clips('V2')") == [lugar] and js(w, "!lt.drag"), "(Esc cancela el arrastre: el clip no se movió)", str(js(w, "__clips('V2')")))
    w.evaluate_js("fx.pistasDeVideo = 3; pintarInspector()")
    time.sleep(0.3)
    ok(js(w, "document.getElementById('btn-subir-pista').disabled") is False, "(de vuelta en la computadora, «Subir de pista» se prende)")

    print("=== 8. «Pegar a un objeto» del video de abajo ===")
    fid_base = js(w, "S.fidPrincipal")
    pista = [[round(3.0 + 0.2 * i, 3), round(0.25 + 0.4 * i / 15.0, 4), 0.35, round(0.35 + 0.4 * i / 15.0, 4), 0.45] for i in range(16)]      # de 3 a 6 s: el centro va de x = 0,30 a 0,70; y = 0,40
    w.evaluate_js("operar('objeto_poner', [%s, {s: 3.0, puntos: [[0.3, 0.4, true]]}, %s, 5, 'La pelota'])" % (json.dumps(fid_base), json.dumps(pista)))
    ok(esperar(w, "S.proy.objetos && Object.keys(S.proy.objetos).length === 1", 10), "(un objeto seguido en el video de abajo)")
    ir(w, 4.5)
    time.sleep(0.4)
    e = js(w, "(() => { const f = [...document.querySelectorAll('#capa-cuerpo .campo--objeto')].find(c => c.firstChild.textContent.trim() === 'Pegar a un objeto');"
              " return f ? {objetos: [...f.querySelectorAll('option')].map(o => o.textContent), botones: [...f.querySelectorAll('button')].map(b => [b.textContent, b.disabled])} : null; })()")
    ok(e is not None and e["objetos"] == ["La pelota"] and e["botones"][0] == ["Pegar", False], "la fila «Pegar a un objeto» ofrece los objetos del video que está DEBAJO", str(e))
    w.evaluate_js("document.querySelector('[data-fxk=\"capa:pegar-ya\"]').click()")
    ok(esperar(w, "(() => { const k = pistasDeArriba()[0].clips[0].capa.claves || {}; return k.x && k.x.length >= 10 && k.y && k.y.length >= 10; })()", 10)
       and any("El recuadro sigue al objeto" in a for a in avisos(w)), "«Pegar» pone las claves de lugar y avisa cuántas", str(avisos(w))[-100:])
    time.sleep(0.5)
    k = capa(w)
    ok(k is not None and cerca(k["x"] + k["w"] / 2.0, 0.50, 0.02) and cerca(k["y"] + k["h"] / 2.0, 0.40, 0.03),
       "en el visor, el centro del recuadro queda sobre el objeto (a los 4,5 s está en 0,50 y 0,40)", "%.3f %.3f" % (k["x"] + k["w"] / 2.0, k["y"] + k["h"] / 2.0) if k else "")
    ir(w, 5.7)
    k = capa(w)
    ok(k is not None and cerca(k["x"] + k["w"] / 2.0, 0.30 + 0.4 * (5.7 - 3.0) / 3.0, 0.02), "y lo sigue: a los 5,7 s está donde está el objeto", "%.3f" % (k["x"] + k["w"] / 2.0) if k else "")
    w.evaluate_js("operar('deshacer', [])")
    time.sleep(0.8)
    ok(len((arriba(w)["capa"].get("claves") or {}).get("x", [])) == 2, "un solo «Deshacer» saca todas esas claves", str(arriba(w)["capa"].get("claves")))
    # marcar un objeto del video de abajo: mientras se marca, lo de arriba no lo tapa
    ir(w, 4.5)
    w.evaluate_js("obj.marca = {cid: S.proy.pistas[0].clips[0].id, fid: S.fidPrincipal, s: 4.5, puntos: [], caja: null, png: '', alTerminar: null}; pintarMarca()")
    time.sleep(0.4)
    escondida = capa(w)
    w.evaluate_js("salirDeMarca()")
    time.sleep(0.4)
    ok(escondida is None and capa(w) is not None, "mientras se marca un objeto en el visor, la capa de arriba se esconde; al terminar, vuelve")

    print("=== 9. borrar, y los errores ===")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'Delete', code: 'Delete', bubbles: true, cancelable: true}))")
    ok(esperar(w, "pistasDeArriba().length === 0", 10), "Supr borra el clip de arriba elegido")
    time.sleep(0.6)
    e = js(w, "({oculto: document.getElementById('arriba').hidden, pistas: S.proy.pistas.map(p => p.id), total: S.totalCuadros, segs: S.segs.length, capas: [...document.querySelectorAll('.capa-visor')].filter(k => !k.hidden).length,"
              " sec: document.getElementById('sec-capa').hidden, version: S.proy.version})")
    ok(e["oculto"] and e["pistas"] == ["V1", "A1"] and e["total"] == 180 and e["segs"] == 1 and e["capas"] == 0 and e["sec"],
       "se va con su audio, su carril y su capa del visor; la película vuelve a durar lo que la principal", str(e))
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, "pistasDeArriba().length === 1", 10) and esperar(w, "S.totalCuadros > 180", 5), "y «Deshacer» lo trae de vuelta")
    time.sleep(0.5)

    print("=== 9b. la pista principal vacía con algo arriba: toda la película es tramo negro ===")
    c = arriba(w)
    w.evaluate_js("operar('mover_clip', [%s, 5.0])" % json.dumps(c["id"]))
    ok(esperar(w, "__clips('V2')[0][0] === 5", 10), "(el clip de arriba, desde los 5 s: sigue después del final de la principal)", str(js(w, "__clips('V2')")))
    cola = round(js(w, "__clips('V2')")[0][1] - 6.0, 3)
    w.evaluate_js("operar('borrar_grupo', [S.proy.pistas.find(p => p.id === 'V1').clips[0].grupo])")
    ok(esperar(w, "S.proy.pistas.find(p => p.id === 'V1').clips.length === 0", 10), "se borra el único clip de la pista principal")
    time.sleep(1.0)
    e = js(w, "({v2: __clips('V2'), segs: S.segs.map(s => [s.inicio, s.fin, !!s.negro]), total: S.totalCuadros, negros: [0, 1, S.totalCuadros - 1].every(k => esCuadroNegro(k)),"
              " carriles: [...document.querySelectorAll('.pista-arriba')].map(d => d.dataset.carril), tira: document.querySelectorAll('#tira .clip').length})")
    ok(e["v2"] == [[0, cola]] and len(e["segs"]) == 1 and e["segs"][0][2] is True and e["total"] == round(cola * 30) and e["negros"] and e["carriles"] == ["V2"] and e["tira"] == 0,
       "queda lo de arriba que seguía después (se corre al principio), y toda la película es tramo negro", str(e))
    ir(w, 0.5)
    k = capa(w)
    colores = js(w, "[__color(document.getElementById('capa-cuadro'), 0.5, 0.2), __colorCapa('V2', 0.1, 0.1)]")
    ok(k is not None and k["img"] and es(colores[0], pe.NEGRO, 10) and es(colores[1], pe.AZUL),
       "en el visor, negro abajo y la capa encima", "%s, colores %s" % (k, colores))
    muestras, tardo = reproducir_y_mirar(15.0)
    time.sleep(1.0)
    ok(any(m[0] and m[1] for m in muestras) and not any(m[0] and not m[1] for m in muestras) and js(w, "S.cuadro === S.totalCuadros - 1") and tardo < (cola - 0.5) + 3.5,
       "se reproduce de ahí al final con el reloj (no hay video de la principal)", "%.1f s, %s" % (tardo, muestras[:2]))
    for _ in range(2):
        w.evaluate_js("operar('deshacer', [])")
        time.sleep(0.9)
    ok(esperar(w, "S.proy.pistas.find(p => p.id === 'V1').clips.length === 1 && S.segs.length === 2 && !S.segs[0].negro", 10) and js(w, "__clips('V2')")[0][0] == c["inicio"],
       "(deshacer dos veces: la principal vuelve, y el clip de arriba a su lugar)", str(js(w, "[__clips('V1'), __clips('V2')]")))
    time.sleep(0.5)
    ok(js(w, "window.__errores") == [], "la página no tiró ningún error", str(js(w, "window.__errores"))[:300])
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    base = pe.crear("app-base.mp4", "red", 6, tono="sube")
    azul = pe.crear("app-azul.mp4", "blue", 4, fps="25", tono=1500)
    parado = pe.crear("app-parado.mp4", "lime", 3, w=360, h=640)
    api = app.API()
    api.cache = os.path.join(pe.TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=950)
        webview.start(correr, (webview.windows[0], (base, azul, parado)))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
