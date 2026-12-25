# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las transiciones de un video de encima (2.1) en la página, con la ventana REAL.

Uso:  python -I -X utf8 pruebas/prueba_transiciones_encima_app.py

  1. el panel: una al entrar y otra al salir, con las ocho que sirven, y las marcas en el clip;
  2. el visor: cada una se ve mientras pasa el cursor, y también reproduciendo;
  3. en la pista principal sigue habiendo una sola, la de entrada; al bajar el clip a la principal se avisa que se fueron;
  4. ningún error.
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-transiciones-encima-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_pistas_exportar as pe  # noqa: E402
import ventana_css  # noqa: E402
from prueba_pistas_app import AYUDAS, avisos, esperar, ir, js, punto  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


MAS = """
window.__panel = () => ({
  oculto: fx.seccionTrans.hidden, resumen: fx.seccionTrans.querySelector('summary').textContent,
  titulos: [...fx.cuerpoTrans.querySelectorAll('h4')].map((h) => h.textContent),
  tipos: [...fx.cuerpoTrans.querySelectorAll('select')].map((s) => [...s.options].map((o) => o.value)),
  duraciones: [...fx.cuerpoTrans.querySelectorAll('input')].map((r) => [Number(r.value), Number(r.max)]),
  botones: [...fx.cuerpoTrans.querySelectorAll('button')].map((b) => b.textContent)
});
window.__de = (k) => fx.cuerpoTrans.querySelector('[data-fxk="' + k + '"]');
window.__marcas = () => [...document.querySelectorAll('#carriles .clip__trans')].map((m) => [m.classList.contains('clip__trans--sale'), m.title]);
window.__capa = () => {
  const c = document.querySelector('.capa-visor[data-pista="V2"]');
  if (!c || c.hidden) return null;
  const g = getComputedStyle(c), n = [...c.children].find((x) => !x.hidden);
  return { opacidad: Number(g.opacity), recorte: g.clipPath || '', mascara: c.style.webkitMaskImage || c.style.maskImage || '', mueve: c.style.transform, fondo: g.backgroundColor,
           tinta: n ? Number(getComputedStyle(n).opacity) : null };
};
"""


def modelo(w, pid="V2"):
    return js(w, "S.proy.pistas.find((p) => p.id === %s).clips[0]" % json.dumps(pid))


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

    print("=== 1. el panel ===")
    w.evaluate_js("operar('poner_encima', [Object.keys(S.proy.fuentes)[1], 2.0])")
    ok(esperar(w, "S.proy.pistas.some((p) => p.id === 'V2')", 10), "(encima, de 2 a 6)")
    punto(w, "pointerdown", 4.0, "V2"), punto(w, "pointerup", 4.0, "V2")
    time.sleep(0.6)
    p = js(w, "__panel()")
    ok(not p["oculto"] and p["resumen"] == "Transiciones" and p["titulos"] == ["Al entrar", "Al salir"], "un video de encima tiene dos: al entrar y al salir", str(p)[:200])
    ok(all(len(t) == 8 and "pixelar" not in t and "zoom" not in t for t in p["tipos"]) and p["duraciones"] == [[1, 3], [1, 3]] and p["botones"] == ["Agregar la transición"] * 2,
       "con las ocho que sirven, un segundo ofrecido y hasta tres", str(p["duraciones"]))
    w.evaluate_js("__de('trans:accion').click()")
    ok(esperar(w, "(S.proy.pistas.find((p) => p.id === 'V2').clips[0].transicion || {}).duracion === 1", 10), "«Agregar la transición», al entrar")
    w.evaluate_js("(() => { __de('trans:sale:tipo').value = 'circulo'; const r = __de('trans:sale:duracion'); r.value = 0.5; __de('trans:sale:accion').click(); })()")
    ok(esperar(w, "(S.proy.pistas.find((p) => p.id === 'V2').clips[0].transicion_salida || {}).tipo === 'circulo'", 10), "y al salir, con otro tipo y otro largo")
    c, p = modelo(w), js(w, "__panel()")
    ok(c["transicion"] == {"tipo": "disolver", "duracion": 1} and c["transicion_salida"] == {"tipo": "circulo", "duracion": 0.5} and p["botones"] == ["Quitar la transición"] * 2, "cada una en su lugar", str(c["transicion_salida"]))
    m = js(w, "__marcas()")
    ok(m == [[False, "Transición de entrada: Disolvencia, 1,0 s"], [True, "Transición de salida: Círculo que se abre, 0,5 s"]], "dos marcas en el clip, una de cada lado", str(m))
    ancho = js(w, "[...document.querySelectorAll('#carriles .clip__fundido')].map((f) => [f.className, f.style.width])")
    ok(ancho[:2] == [["clip__fundido clip__fundido--in", "25.00%"], ["clip__fundido clip__fundido--out", "12.50%"]] or ancho[:2] == [["clip__fundido clip__fundido--in", "25%"], ["clip__fundido clip__fundido--out", "12.5%"]],
       "y se dibuja lo que dura cada una", str(ancho[:4]))
    w.evaluate_js("(() => { const s = __de('trans:tipo'); s.value = 'granulado'; s.dispatchEvent(new Event('change')); })()")
    ok(esperar(w, "S.proy.pistas.find((p) => p.id === 'V2').clips[0].transicion.tipo === 'granulado'", 10), "cambiar el tipo de la que ya está la cambia")

    print("=== 2. el visor ===")
    g = c["grupo"]

    def ver(tipo, lado, t):
        w.evaluate_js("operar('poner_transicion', %s)" % json.dumps([g, tipo, 1.0, lado]))
        campo = "transicion" if lado == "in" else "transicion_salida"
        esperar(w, "(S.proy.pistas.find((p) => p.id === 'V2').clips[0].%s || {}).tipo === %s" % (campo, json.dumps(tipo)), 10, 0.05)
        ir(w, t, 0.35)
        return js(w, "__capa()")
    k = ver("disolver", "in", 2.5)
    ok(k and abs(k["opacidad"] - 0.5) < 0.03 and k["tinta"] == 1, "disolver, a la mitad: medio transparente", str(k))
    ir(w, 3.2, 0.3)
    k = js(w, "__capa()")
    ok(k["opacidad"] == 1 and k["recorte"] in ("", "none") and not k["mueve"] and not k["mascara"], "y después, entero", str(k))
    k = ver("cortina_izquierda", "in", 2.4)
    ok("60" in k["recorte"].split("%")[-2] and k["opacidad"] == 1, "la cortina lo descubre desde la derecha", k["recorte"])
    k = ver("deslizar_izquierda", "in", 2.4)
    ok(k["mueve"].startswith("translateX(60") and "60" in k["recorte"], "deslizar a la izquierda: viene desde la derecha", str(k))
    k = ver("deslizar_derecha", "in", 2.4)
    ok(k["mueve"].startswith("translateX(-60"), "a la derecha: desde la izquierda", k["mueve"])
    k = ver("circulo", "in", 2.5)
    ok("radial-gradient" in k["mascara"] and k["mascara"].index("rgb(0, 0, 0)" if "rgb(0, 0, 0)" in k["mascara"] else "#000") < k["mascara"].index("transparent" if "transparent" in k["mascara"] else "rgba(0, 0, 0, 0)"), "el círculo se abre desde el centro", k["mascara"])
    k = ver("fundido_negro", "in", 2.4)
    ok(k["fondo"] == "rgb(0, 0, 0)" and k["opacidad"] == 1 and 0.1 < k["tinta"] < 0.35, "por negro: el negro ya tapó lo de abajo y el video empieza a aclararse", str(k))
    k = ver("fundido_blanco", "out", 5.4)
    ok(k["fondo"] == "rgb(255, 255, 255)" and k["tinta"] == 0 and 0.5 < k["opacidad"] < 0.95, "por blanco, al salir: ya es blanco, y se va", str(k))
    k = ver("cortina_izquierda", "out", 5.6)
    ok("60" in k["recorte"].split("%")[0] and k["opacidad"] == 1, "la cortina de salida lo tapa desde la derecha", k["recorte"])
    k = ver("deslizar_izquierda", "out", 5.6)
    ok(k["mueve"].startswith("translateX(-60"), "deslizar a la izquierda, al salir: se va por la izquierda", k["mueve"])
    k = ver("circulo", "out", 5.5)
    ok("radial-gradient" in k["mascara"], "el círculo de salida", k["mascara"])
    # reproduciendo
    ver("disolver", "in", 1.6)
    ventana_css.poner(w, 900, 600)                          # sin placa de video, pintar una ventana grande lleva medio segundo por cuadro
    # se anota cada vez que la página pone la capa en su lugar: mirando desde afuera, el reloj puede ir un cuadro adelante de lo pintado
    w.evaluate_js("(() => { window.__c = []; const poner = colocarCapa; window.colocarCapa = (k, c, tl, a, b) => { poner(k, c, tl, a, b); __c.push([tl, Number(k.caja.style.opacity)]); }; document.getElementById('btn-play').click(); })()")
    esperar(w, "tiempoDe(S.cuadro) > 3.4", 20, 0.1)
    w.evaluate_js("document.getElementById('btn-play').click()")
    cinta = js(w, "__c")
    dentro = [(t, o) for t, o in cinta if 2.05 < t < 2.95]
    ok(len({t for t, _ in dentro}) >= 2 and all(abs(o - (t - 2.0)) < 0.01 for t, o in dentro) and cinta[-1][1] == 1, "reproduciendo también aparece de a poco", str([(round(t, 2), round(o, 2)) for t, o in dentro][:6]))
    time.sleep(0.5)

    ventana_css.poner(w, 1400, 950)
    time.sleep(0.5)

    print("=== 3. la pista principal ===")
    w.evaluate_js("__de('trans:accion').click()")
    ok(esperar(w, "!S.proy.pistas.find((p) => p.id === 'V2').clips[0].transicion", 10) and modelo(w).get("transicion_salida"), "«Quitar la transición» saca solo la de ese lado")
    w.evaluate_js("operar('dividir', [7.0, %s])" % json.dumps(modelo(w, "V1")["grupo"]))
    ok(esperar(w, "S.proy.pistas.find((p) => p.id === 'V1').clips.length === 2", 10), "(la principal, cortada en 7)")
    w.evaluate_js("operar('recortar_borde', [S.proy.pistas.find((p) => p.id === 'V1').clips[1].grupo, 'inicio', 8.0])")
    time.sleep(0.8)
    punto(w, "pointerdown", 7.5, "V1"), punto(w, "pointerup", 7.5, "V1")
    time.sleep(0.6)
    p = js(w, "__panel()")
    ok(p["resumen"] == "Transición de entrada" and p["titulos"] == [] and [len(t) for t in p["tipos"]] in ([10], []), "un clip de la principal tiene una sola, con las diez", str(p)[:200])
    w.evaluate_js("bajarALaPrincipal(%s, 0)" % json.dumps(g))
    ok(esperar(w, "!S.proy.pistas.some((p) => p.id === 'V2')", 10), "(baja a la principal)")
    time.sleep(0.5)
    a = avisos(w)
    ok(any("se sacaron las que tenía este" in x for x in a), "y se avisa que sus transiciones se fueron", str(a)[:200])

    print("=== 4. los errores ===")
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
