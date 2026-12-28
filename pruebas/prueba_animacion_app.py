# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El efecto «Animación encima» con la ventana REAL: lottie-web dibuja de verdad, en el visor y para exportar.

Uso:  python -I pruebas/prueba_animacion_app.py

La animación de prueba (animacion_de_prueba.py) es un cuadrado rojo que cruza de izquierda a derecha en 30 cuadros: en cada
momento se sabe dónde tiene que estar, así que se puede medir lo que dibujó lottie-web.
  1. elegir el archivo desde la tarjeta del efecto (y uno que no sirve);
  2. el visor: el lienzo en su lugar y a su tamaño, el cuadro que toca según la línea roja, el color después de agrandarla
     (lottie-web pinta de negro si se le cambia el tamaño al lienzo: por eso se abre de nuevo), «Repetir», «Aparece a los»,
     arrastrarla con el mouse y que avance al reproducir;
  3. exportar desde el cuadro de siempre: primero «Preparando la animación…», después el video, y en el video el cuadrado
     donde va en cada cuadro; la segunda vez no hay nada que preparar;
  4. cancelar la preparación, un error de lottie-web al dibujar o al armar la animación y una demasiado lenta: no queda nada a medias;
  5. la vista previa corta también la prepara;
  6. no se pidió nada afuera y no hubo errores en la página.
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-animacion-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import animacion_de_prueba as ap  # noqa: E402
from prueba_animacion import comparar, cuadro_que_toca, fuente_gris, rojos  # noqa: E402
from ventana_css import poner  # noqa: E402

TMP = tempfile.mkdtemp(prefix="prueba-animacion-app-")
DESTINO = os.path.join(TMP, "salida")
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


def clic(w, selector):
    w.evaluate_js("document.querySelector(%s).click()" % json.dumps(selector))
    time.sleep(0.25)


EFECTO = "S.proy.pistas.find(x => x.id === 'V1').clips[0].efectos[0]"
LIENZO = "document.querySelector('#logos-visor canvas')"
# lo que hay dibujado en el lienzo del visor: dónde está el centro de lo pintado (de 0 a 1 del ancho), de qué color y cuánto ocupa
PINTADO = """(() => { const c = %s; if (!c) return null; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    let n = 0, sx = 0, r = 0, g = 0, b = 0, x0 = 1e9, x1 = -1;
    for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) { const i = (y * c.width + x) * 4;
        if (d[i + 3] > 128) { n++; sx += x; r += d[i]; g += d[i + 1]; b += d[i + 2]; if (x < x0) x0 = x; if (x > x1) x1 = x; } }
    return n ? {centro: (sx / n + 0.5) / c.width, lado: (x1 - x0 + 1) / c.width, rojo: r / n, verde: g / n, azul: b / n, ancho: c.width, alto: c.height} : {vacio: true, ancho: c.width}; })()""" % LIENZO


def ir(w, cuadro):
    w.evaluate_js("irA(%d)" % cuadro)
    time.sleep(0.5)


def cambiar(w, params):
    w.evaluate_js("operar('cambiar_efecto', [S.proy.pistas.find(x => x.id === 'V1').clips[0].id, %s.id, %s])" % (EFECTO, json.dumps(params)))
    time.sleep(0.7)


def donde(w):
    return js(w, PINTADO)


def centro_en_lienzo(k, cuadros=ap.CUADROS):
    return ap.centro_de(k, cuadros) / float(ap.ANCHO)


def centro_lottie(k, ancho_en_video, x0, cuadros=ap.CUADROS):
    """La columna del video donde cae el centro del cuadrado que dibujó lottie-web en el cuadro k."""
    return x0 + ap.centro_de(k, cuadros) * ancho_en_video / float(ap.ANCHO) - 0.5


def series():
    try:
        return sorted(os.listdir(app.animaciones_mod.CARPETA))
    except OSError:
        return []


def pasos_exportar(w):
    return js(w, """({abierto: document.getElementById('dlg-exportar').open, armar: !document.getElementById('exp-armar').hidden,
                      progreso: !document.getElementById('exp-progreso').hidden, resultado: !document.getElementById('exp-resultado').hidden,
                      error: document.getElementById('exp-error').hidden ? '' : document.getElementById('exp-error').textContent})""")


def exportar_por_el_cuadro(w, nombre):
    """Abre «Exportar», pone el nombre y aprieta el botón. Devuelve cuando se ve el resultado o vuelve al formulario con un error."""
    if not js(w, "document.getElementById('dlg-exportar').open"):
        clic(w, "#btn-exportar")
        esperar(w, "document.getElementById('dlg-exportar').open && document.getElementById('exp-archivo').textContent !== ''", 10)
        clic(w, "#exp-cambiar")
        esperar(w, "document.getElementById('exp-carpeta').textContent !== ''", 5)
    w.evaluate_js("(() => { const n = document.getElementById('exp-nombre'); n.value = %s; n.dispatchEvent(new Event('input', {bubbles: true})); })()" % json.dumps(nombre))
    time.sleep(0.5)
    w.evaluate_js("window.__textos = []")
    clic(w, "#exp-iniciar")
    esperar(w, "!document.getElementById('exp-resultado').hidden || (!document.getElementById('exp-armar').hidden && !document.getElementById('exp-iniciar').disabled)", 90)
    time.sleep(0.3)
    return pasos_exportar(w)


def correr(w, datos):
    try:
        _correr(w, datos)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, datos):
    gris, caja, rota, larga, con_sonido, sin_opacidad, sin_color, con_imagen, imagen_sin_color = datos
    time.sleep(3)
    poner(w, 1400, 950)
    w.evaluate_js("""window.__errores = []; window.addEventListener('error', (e) => window.__errores.push(String(e.message)));
                     window.addEventListener('unhandledrejection', (e) => window.__errores.push('promesa: ' + String(e.reason && e.reason.message || e.reason)));""")
    w.evaluate_js("pedirAbrir(%s)" % json.dumps(gris))
    ok(esperar(w, "S.proy && S.ruta && document.getElementById('cargando').hidden", 30), "se abre el video (4 s, 640x360)")
    time.sleep(1.5)
    w.evaluate_js("""(() => { const c = S.proy.pistas.find(x => x.id === 'V1').clips[0]; S.sel = {grupo: c.grupo, clip: c.id}; actualizarSeleccion(); })()""")
    time.sleep(0.5)
    # el texto del avance, cada vez que cambia: la preparación de una animación chica dura menos que una mirada
    w.evaluate_js("""(() => { window.__textos = []; ['exp-progreso-texto', 'vp-estado'].forEach((id) => { const el = document.getElementById(id);
        new MutationObserver(() => window.__textos.push(el.textContent)).observe(el, {childList: true, characterData: true, subtree: true}); }); })()""")

    print("=== 1. elegir la animación ===")
    ok(js(w, "typeof window.lottie") == "undefined", "lottie-web no se carga hasta que hace falta")
    w.evaluate_js("""(() => { const s = document.querySelector('#fx-video .fx__agregar select'); s.value = 'animacion'; document.querySelector('[data-fxk="video:agregar"]').click(); })()""")
    ok(esperar(w, "S.proy.pistas.find(x => x.id === 'V1').clips[0].efectos.length === 1", 5), "«Animación encima» está en la lista de efectos de video y se agrega")
    time.sleep(0.5)
    t = js(w, """(() => { const f = document.querySelector('#fx-video .fx'); return {nombre: f.querySelector('.fx__nombre').textContent, archivo: f.querySelector('.fx__archivo').textContent,
                      nota: f.querySelector('.fx__nota--animacion').textContent, oculta: f.querySelector('.fx__nota--animacion').hidden, repetir: f.querySelector('input[data-fxk$=":repetir"]').checked,
                      veAlExportar: /Mientras editás no se ve/.test(f.textContent)}; })()""")
    ok(t["nombre"] == "Animación encima" and t["archivo"] == "Ningún archivo" and t["repetir"] is True, "la tarjeta se arma sola: sin archivo todavía y con «Repetir» marcado", str(t))
    ok("Lottie JSON" in t["nota"] and not t["oculta"] and not t["veAlExportar"], "y dice qué archivo elegir (no dice que no se ve: el visor la muestra)", t["nota"])
    ok(js(w, LIENZO) is None, "sin archivo, en el visor no hay nada")
    PEGAR = """(() => { const b = document.querySelector('#fx-video .fx [data-fxk$=":pegar-marcar"]');
                return b && {texto: b.textContent, titulo: b.title, apagado: b.disabled, falta: fx.faltaObjetos || ''}; })()"""
    # lo mismo, como lo ve una PC que tiene el modelo que sigue los objetos (acá puede faltar): se redibuja sin ese aviso y se deja como estaba
    PEGAR_CON_MODELO = """(() => { const era = fx.faltaObjetos; fx.faltaObjetos = ''; pintarEfectos();
                const b = document.querySelector('#fx-video .fx [data-fxk$=":pegar-marcar"]');
                const r = b && {titulo: b.title, apagado: b.disabled};
                fx.faltaObjetos = era; pintarEfectos(); return r; })()"""
    t = js(w, PEGAR)
    ok(bool(t) and t["texto"] == "Marcar uno en el visor…" and t["apagado"] and t["titulo"] == (t["falta"] or "Elegí antes el archivo de la animación"),
       "la tarjeta trae «Pegar a un objeto», como la del logo: apagado hasta que haya un archivo", str(t))
    t = js(w, PEGAR_CON_MODELO)
    ok(bool(t) and t["apagado"] and t["titulo"] == "Elegí antes el archivo de la animación", "con el modelo puesto, dice que primero hay que elegir la animación", str(t))
    # el selector del sistema no se puede manejar: se reemplaza llamar() y se mira qué se pide
    w.evaluate_js("""(() => { window.__pedido = null; window.__elegir = %s; const orig = window.llamar;
                       window.llamar = async (m, a) => { if (m === 'elegir_lut') { window.__pedido = a; return {ruta: window.__elegir}; } return orig(m, a); }; })()""" % json.dumps(rota))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    ok(esperar(w, "!!document.querySelector('.aviso__texto')", 5), "con un archivo que no es una animación, avisa")
    ok(js(w, "window.__pedido") == [[".json"]], "el selector se abre pidiendo archivos .json", str(js(w, "window.__pedido")))
    ok("no es una animación Lottie" in (js(w, "document.querySelector('.aviso__texto').textContent") or "") and js(w, EFECTO + ".params.archivo") == "",
       "dice por qué, y el efecto queda sin archivo", str(js(w, "document.querySelector('.aviso__texto').textContent")))
    w.evaluate_js("document.querySelectorAll('.aviso').forEach(a => a.remove()); window.__elegir = %s" % json.dumps(caja))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    ok(esperar(w, EFECTO + ".params.archivo === " + json.dumps(caja), 5), "con la de prueba, queda en el efecto")
    time.sleep(0.6)
    t = js(w, """(() => { const f = document.querySelector('#fx-video .fx'); return {archivo: f.querySelector('.fx__archivo').textContent, oculta: f.querySelector('.fx__nota--animacion').hidden}; })()""")
    ok(t["archivo"] == "caja.json" and t["oculta"], "con su nombre a la vista y sin avisos", str(t))
    t = js(w, PEGAR)
    ok(bool(t) and t["apagado"] == bool(t["falta"])
       and t["titulo"] == (t["falta"] or "Hacé clic sobre el objeto en el visor; después se sigue solo y la animación va con él"),
       "y «Pegar a un objeto» queda listo para marcar el objeto en el visor (si está el modelo que los sigue)", str(t))
    t = js(w, PEGAR_CON_MODELO)
    ok(bool(t) and not t["apagado"] and t["titulo"] == "Hacé clic sobre el objeto en el visor; después se sigue solo y la animación va con él",
       "con el modelo puesto, el botón se prende y habla de la animación, no del logo", str(t))
    ok(js(w, "S.proy.version") in (3, None), "el proyecto pasa a ser del formato 3" if js(w, "S.proy.version") else "el proyecto sigue abierto")

    print("=== 2. en el visor ===")
    ok(esperar(w, "!!%s && [...anim.vivos.values()].some(f => f.ficha)" % LIENZO, 15), "la animación aparece en el visor")
    ok(js(w, "typeof window.lottie") == "object" and js(w, "window.lottie.version") == "5.13.0", "la dibuja lottie-web 5.13.0, cargada de la propia carpeta de Moviola")
    time.sleep(0.5)
    caja_v = js(w, """(() => { const i = %s.getBoundingClientRect(); const m = medioVisor().getBoundingClientRect();
                       return {iw: i.width, ih: i.height, cx: i.left + i.width / 2 - m.left, cy: i.top + i.height / 2 - m.top, mw: m.width, mh: m.height}; })()""" % LIENZO)
    ok(abs(caja_v["iw"] - caja_v["mw"] * 0.30) < 2 and abs(caja_v["ih"] - caja_v["iw"] / 2) < 2 and abs(caja_v["cx"] - caja_v["mw"] / 2) < 2 and abs(caja_v["cy"] - caja_v["mh"] / 2) < 2,
       "con la misma cuenta que al exportar: 30 % del ancho, con su forma (2 a 1), en el centro", str(caja_v))
    ir(w, 0)
    p0 = donde(w)
    ok(p0 and not p0.get("vacio") and abs(p0["centro"] - centro_en_lienzo(0)) < 0.012 and abs(p0["lado"] - 0.2) < 0.02,
       "en el cuadro 0 el cuadrado está a la izquierda, del tamaño que va (un quinto del ancho)", str(p0))
    ok(p0["rojo"] > 240 and p0["verde"] < 15 and p0["azul"] < 15, "y es rojo", str(p0))
    ir(w, 15)
    p15 = donde(w)
    ok(abs(p15["centro"] - centro_en_lienzo(15)) < 0.012, "con la línea roja en el cuadro 15, a mitad de camino", str(p15))
    ir(w, 29)
    ok(abs(donde(w)["centro"] - centro_en_lienzo(29)) < 0.012, "en el 29, a la derecha")
    ir(w, 45)
    ok(abs(donde(w)["centro"] - centro_en_lienzo(15)) < 0.012, "y en el 45 dio la vuelta: otra vez a mitad de camino (se repite)")
    # agrandarla: el lienzo es otro (más píxeles) y el cuadrado sigue siendo ROJO
    ancho_antes = donde(w)["ancho"]
    w.evaluate_js("""(() => { const r = document.querySelector('#fx-video .fx input[data-fxk$=":tamano"]'); r.value = '80'; r.dispatchEvent(new Event('change', {bubbles: true})); })()""")
    ok(esperar(w, EFECTO + ".params.tamano === 80", 5), "el deslizador de tamaño la lleva al 80 %")
    ok(esperar(w, "(() => { const c = %s; return c && c.width > %d * 2 && [...anim.vivos.values()].some(f => f.ficha && !f.abriendo); })()" % (LIENZO, ancho_antes), 10),
       "y el lienzo pasa a tener más píxeles (se abre de nuevo a ese tamaño)", str(js(w, LIENZO + ".width")))
    time.sleep(0.6)
    pg = donde(w)
    ok(not pg.get("vacio") and pg["rojo"] > 240 and pg["verde"] < 15 and abs(pg["centro"] - centro_en_lienzo(15)) < 0.012,
       "sigue roja y en su lugar (si el lienzo cambiara de tamaño sin abrirla de nuevo, lottie-web la pintaría de negro)", str(pg))
    cambiar(w, {"tamano": 30})
    esperar(w, "(() => { const c = %s; return c && c.width < %d * 1.5 && [...anim.vivos.values()].some(f => f.ficha && !f.abriendo); })()" % (LIENZO, ancho_antes), 10)
    time.sleep(0.5)
    pc = donde(w)
    ok(pc["rojo"] > 240 and abs(pc["centro"] - centro_en_lienzo(15)) < 0.012, "y al achicarla de nuevo, también", str(pc))
    # «Repetir» apagado: pasa una vez y queda en el último cuadro
    clic(w, '#fx-video .fx input[data-fxk$=":repetir"]')
    ok(esperar(w, EFECTO + ".params.repetir === false", 5), "la casilla «Repetir» se apaga")
    time.sleep(0.5)
    ok(abs(donde(w)["centro"] - centro_en_lienzo(29)) < 0.012, "y en el cuadro 45 queda quieta en el final")
    ir(w, 10)
    ok(abs(donde(w)["centro"] - centro_en_lienzo(10)) < 0.012, "antes del final, sigue por donde va")
    cambiar(w, {"repetir": True, "desde": 1.0})
    ir(w, 15)
    ok(esperar(w, "!%s" % LIENZO, 5), "con «Aparece a los 1 s», antes no se la ve")
    ir(w, 36)
    ok(esperar(w, "!!%s" % LIENZO, 5) and abs(donde(w)["centro"] - centro_en_lienzo(6)) < 0.012, "y al segundo 1,2 va por su cuadro 6: empieza cuando aparece")
    cambiar(w, {"desde": 0.0})
    ir(w, 15)
    esperar(w, "!!%s" % LIENZO, 5)
    # arrastrarla hasta la esquina de arriba a la izquierda
    w.evaluate_js("""(() => { const i = %s; const r = i.getBoundingClientRect();
        const ev = (t, x, y) => i.dispatchEvent(new PointerEvent(t, {clientX: x, clientY: y, button: 0, pointerId: 7, bubbles: true}));
        ev('pointerdown', r.left + 10, r.top + 10); ev('pointermove', r.left - 30, r.top - 30); ev('pointermove', -500, -500); ev('pointerup', -500, -500); })()""" % LIENZO)
    ok(esperar(w, EFECTO + ".params.posicion === 'libre'", 5), "se arrastra con el mouse como el logo: la posición pasa a «donde la deje»")
    pr = js(w, EFECTO + ".params")
    time.sleep(0.4)
    lugar = js(w, "(() => { const i = %s.getBoundingClientRect(); const m = medioVisor().getBoundingClientRect(); return {dx: i.left - m.left, dy: i.top - m.top}; })()" % LIENZO)
    ok(pr["x"] == 0 and pr["y"] == 0 and abs(lugar["dx"]) < 2 and abs(lugar["dy"]) < 2, "y queda contra la esquina de arriba a la izquierda", str(lugar))
    ok(abs(donde(w)["centro"] - centro_en_lienzo(15)) < 0.012 and js(w, "document.querySelectorAll('#logos-visor canvas').length") == 1, "con el mismo lienzo y el mismo cuadro")
    cambiar(w, {"posicion": "centro"})
    # al reproducir, avanza
    ir(w, 0)
    antes = js(w, "[...anim.vivos.values()][0].cuadro")
    w.evaluate_js("document.getElementById('btn-play').click()")
    avanzo = esperar(w, "S.reproduciendo && [...anim.vivos.values()][0].cuadro > 3", 10, 0.05)
    pares = []
    t0 = time.time()
    while time.time() - t0 < 1.5:
        pares.append(tuple(js(w, "[S.cuadro, [...anim.vivos.values()][0].cuadro]")))      # la línea roja y el cuadro dibujado, en el mismo instante
        time.sleep(0.05)
    w.evaluate_js("if (S.reproduciendo) document.getElementById('btn-play').click()")
    time.sleep(0.6)
    distintos = sorted(set(pares))
    ok(antes == 0 and avanzo and len(distintos) >= 2 and all(a == cuadro_que_toca(c, 30, 30, 30) for c, a in distintos),
       "al reproducir, la animación avanza con el video: en cada momento muestra el cuadro que le toca a la línea roja", str(distintos[:6]))
    # la variante con sonido muestra su aviso en la tarjeta
    w.evaluate_js("window.__elegir = %s" % json.dumps(con_sonido))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    ok(esperar(w, "(() => { const n = document.querySelector('#fx-video .fx .fx__nota--animacion'); return n && !n.hidden && /sonido/.test(n.textContent); })()", 10),
       "una animación con sonido se acepta y la tarjeta avisa que se usa solo la imagen", str(js(w, "document.querySelector('#fx-video .fx .fx__nota--animacion').textContent")))
    # una sin las opacidades escritas (así salen las de los stickers de Telegram): el programa las completa y se dibuja
    w.evaluate_js("window.__elegir = %s" % json.dumps(sin_opacidad))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    esperar(w, EFECTO + ".params.archivo === " + json.dumps(sin_opacidad), 5)
    ir(w, 15)
    ok(esperar(w, "(() => { const f = [...anim.vivos.values()].find(x => x.ruta === %s); return f && f.ficha && f.cuadro === 15; })()" % json.dumps(sin_opacidad), 10),
       "una animación que no trae escritas las opacidades (como las de stickers de Telegram) se dibuja igual")
    ps = donde(w)
    ok(ps and not ps.get("vacio") and ps["rojo"] > 240 and abs(ps["centro"] - centro_en_lienzo(15)) < 0.012, "con su cuadrado rojo donde va", str(ps))
    # una con una IMAGEN incluida en el archivo: lottie-web termina de armarla cuando la imagen carga
    w.evaluate_js("window.__elegir = %s" % json.dumps(con_imagen))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    esperar(w, EFECTO + ".params.archivo === " + json.dumps(con_imagen), 5)
    ok(esperar(w, "(() => { const f = [...anim.vivos.values()].find(x => x.ruta === %s); return f && f.ficha && f.cuadro === 15; })()" % json.dumps(con_imagen), 10),
       "una animación con una imagen incluida en el archivo se abre")
    punto = """(() => { const c = %s; const p = (x, y) => Array.from(c.getContext('2d').getImageData(Math.round(x / 200 * c.width), Math.round(y / 100 * c.height), 1, 1).data);
                 return {imagen: p(20, 20), cuadrado: p(%f, 50), vacio: p(180, 15)}; })()""" % (LIENZO, ap.centro_de(15))
    pi = js(w, punto)
    ok(pi["imagen"][2] > 240 and pi["imagen"][0] < 15 and pi["imagen"][3] > 240 and pi["cuadrado"][0] > 240 and pi["cuadrado"][2] < 15 and pi["vacio"][3] == 0,
       "y se dibuja con su imagen (azul, arriba a la izquierda) y su cuadrado rojo", str(pi))
    w.evaluate_js("window.__elegir = %s" % json.dumps(caja))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    esperar(w, EFECTO + ".params.archivo === " + json.dumps(caja), 5)
    ir(w, 0)
    time.sleep(0.5)

    print("=== 3. exportar ===")
    ok(series() == [], "todavía no hay ninguna serie dibujada")
    e = exportar_por_el_cuadro(w, "uno")
    ok(e["resultado"] and not e["error"], "exportar desde el cuadro de siempre termina bien", str(e))
    textos = js(w, "window.__textos")
    ok(any(t.startswith("Preparando la animación") for t in textos) and any("Preparando la animación… 100 %" == t for t in textos),
       "antes de exportar pasó por «Preparando la animación…», con su porcentaje", str(textos[:6]))
    ok(any(t.startswith("Exportando") or t == "Preparando…" for t in textos[textos.index("Preparando la animación… 100 %"):]), "y después siguió con la exportación de siempre")
    ok(len(series()) == 1 and series()[0].endswith("-192") and len(os.listdir(os.path.join(app.animaciones_mod.CARPETA, series()[0]))) == 31,
       "quedó guardada la serie: 30 cuadros de 192 de ancho (el 30 % de 640)", str(series()))
    from PIL import Image
    with Image.open(os.path.join(app.animaciones_mod.CARPETA, series()[0], "00015.png")) as im:
        fila = [im.getpixel((x, 48)) for x in range(192)]
        rojas = [x for x, px in enumerate(fila) if px[3] > 128]
        ok(im.size == (192, 96) and rojas and all(fila[x][0] > 240 and fila[x][1] < 15 for x in rojas[2:-2]) and fila[2][3] == 0
           and abs((rojas[0] + rojas[-1]) / 2.0 - (ap.centro_de(15) * 0.96 - 0.5)) < 1.0,
           "el cuadro 15 guardado: 192x96, fondo transparente y el cuadrado rojo en su lugar", "%s…%s" % (rojas[:1], rojas[-1:]))
    archivo = os.path.join(DESTINO, "uno-v1.mp4")
    ok(os.path.isfile(archivo), "y está el video", str(os.listdir(DESTINO)))
    v = rojos(archivo)
    X0 = (640 - 192) / 2.0
    esperado = [centro_lottie(cuadro_que_toca(n, 30, 30, 30), 192, X0) for n in range(len(v))]
    mal = comparar(v, esperado, 1.5)
    ok(len(v) == 120 and not mal, "en cada uno de los 120 cuadros del video el cuadrado está donde va: lo mismo que mostraba el visor", str(mal[:4]))
    ok(v[0][1] in (37, 38, 39, 40) and v[0][3] > 200, "con su tamaño y su color", str(v[0]))
    clic(w, "#exp-otra") if js(w, "!!document.getElementById('exp-otra')") else None
    time.sleep(0.4)
    e = exportar_por_el_cuadro(w, "dos")
    textos = js(w, "window.__textos")
    ok(e["resultado"] and not any(t.startswith("Preparando la animación") for t in textos) and len(series()) == 1,
       "la segunda vez no hay nada que preparar: exporta directo", str(textos[:4]))

    print("=== 4. cuando algo sale mal ===")
    # una animación larga, al 100 %: da tiempo a cancelar
    clic(w, "#exp-cerrar")
    time.sleep(0.4)
    w.evaluate_js("window.__elegir = %s" % json.dumps(larga))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    esperar(w, EFECTO + ".params.archivo === " + json.dumps(larga), 5)
    cambiar(w, {"tamano": 100})
    clic(w, "#btn-exportar")
    esperar(w, "document.getElementById('dlg-exportar').open && document.getElementById('exp-archivo').textContent !== ''", 10)
    w.evaluate_js("(() => { const n = document.getElementById('exp-nombre'); n.value = 'cancelada'; n.dispatchEvent(new Event('input', {bubbles: true})); })()")
    time.sleep(0.5)
    w.evaluate_js("window.__textos = []")
    clic(w, "#exp-iniciar")
    ok(esperar(w, "window.__textos.some(t => /Preparando la animación… [1-9]/.test(t))", 30, 0.05), "con una animación larga (600 cuadros a 640 de ancho) se la ve avanzar")
    e = js(w, "(() => { const ev = new Event('cancel', {cancelable: true}); document.getElementById('dlg-exportar').dispatchEvent(ev); return ev.defaultPrevented; })()")
    ok(e is True and js(w, "animPreparando()") is True, "mientras prepara, Esc no cierra el cuadro")
    pendientes = [n for n in series() if n.startswith(".pendiente-")]
    clic(w, "#exp-cancelar-export")
    ok(esperar(w, "!document.getElementById('exp-armar').hidden && !animPreparando()", 15), "«Cancelar» la corta y vuelve al formulario")
    time.sleep(0.8)
    e = pasos_exportar(w)
    ok(len(pendientes) == 1 and e["armar"] and not e["error"] and js(w, "document.getElementById('exp-iniciar').disabled") is False, "sin ningún cartel de error y con el botón listo de nuevo", str(e))
    ok(not [n for n in series() if n.startswith(".pendiente-")] and len(series()) == 1, "de la serie a medias no queda nada", str(series()))
    ok(js(w, "window.__estado = null, llamar('exportar_estado').then(e => { window.__estado = e.estado; }), true") and esperar(w, "window.__estado !== null", 5)
       and js(w, "window.__estado") != "exportando" and not os.path.exists(os.path.join(DESTINO, "cancelada-v1.mp4")), "y no arrancó ninguna exportación")
    # lottie-web avisa de un error al dibujar el cuarto cuadro
    w.evaluate_js("""(() => { window.__real = window.lottie.loadAnimation; window.lottie.loadAnimation = function (o) { const it = window.__real.call(window.lottie, o);
        const ir = it.goToAndStop.bind(it); let n = 0; it.goToAndStop = function (c, f) { n += 1; if (n > 3) { it.triggerRenderFrameError(new Error('de prueba')); return; } return ir(c, f); }; return it; }; })()""")
    e = exportar_por_el_cuadro(w, "con-error")
    ok(e["armar"] and "No pude dibujar la animación «larga»" in e["error"], "si lottie-web falla al dibujar un cuadro, no se exporta y lo dice", str(e))
    w.evaluate_js("window.lottie.loadAnimation = window.__real")
    time.sleep(0.6)
    ok(not [n for n in series() if n.startswith(".pendiente-")] and len(series()) == 1 and not os.path.exists(os.path.join(DESTINO, "con-error-v1.mp4")), "y tampoco queda nada a medias")
    # una animación que tarda demasiado por cuadro
    w.evaluate_js("anim.topes.msCuadro = -1")
    e = exportar_por_el_cuadro(w, "lenta")
    ok(e["armar"] and "demasiado pesada para este equipo" in e["error"], "si un cuadro tarda demasiado, se corta y dice que es demasiado pesada", str(e))
    w.evaluate_js("anim.topes.msCuadro = 4000")
    time.sleep(0.6)
    ok(not [n for n in series() if n.startswith(".pendiente-")] and len(series()) == 1, "sin dejar nada")
    # una animación que pasa la revisión pero que lottie-web no puede armar (le falta el color del relleno): se nota enseguida
    clic(w, "#exp-cancelar-armar")
    time.sleep(0.4)
    w.evaluate_js("window.__elegir = %s" % json.dumps(sin_color))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    ok(esperar(w, EFECTO + ".params.archivo === " + json.dumps(sin_color), 5), "una animación a la que le falta un dato que lottie-web necesita pasa la revisión y entra")
    t0 = time.time()
    ok(esperar(w, "(() => { const n = document.querySelector('#fx-video .fx .fx__nota--animacion'); return n && !n.hidden && /No pude dibujar esta animación/.test(n.textContent); })()", 8)
       and time.time() - t0 < 8 and js(w, LIENZO) is None, "pero en el visor no aparece y la tarjeta lo dice enseguida (no a los 15 segundos de espera)",
       "%.1f s" % (time.time() - t0))
    t0 = time.time()
    e = exportar_por_el_cuadro(w, "sin-color")
    ok(e["armar"] and "No pude dibujar la animación «sin-color»" in e["error"] and time.time() - t0 < 10, "y al exportar, lo mismo: lo dice y no exporta", str(e) + " %.1f s" % (time.time() - t0))
    ok(not [n for n in series() if n.startswith(".pendiente-")] and len(series()) == 1, "sin dejar nada")
    # lo mismo con una imagen incluida: ahí lottie-web falla más tarde, cuando la imagen carga, y sin ayuda nadie se enteraría
    clic(w, "#exp-cancelar-armar")
    time.sleep(0.3)
    w.evaluate_js("window.__elegir = %s" % json.dumps(imagen_sin_color))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    esperar(w, EFECTO + ".params.archivo === " + json.dumps(imagen_sin_color), 5)
    t0 = time.time()
    ok(esperar(w, "(() => { const n = document.querySelector('#fx-video .fx .fx__nota--animacion'); return n && !n.hidden && /No pude dibujar esta animación/.test(n.textContent); })()", 8)
       and time.time() - t0 < 8, "si además trae una imagen (lottie-web falla recién cuando la imagen carga), también se nota enseguida", "%.1f s" % (time.time() - t0))
    ok(js(w, "window.__errores") == [], "y no queda como un error suelto de la página", str(js(w, "window.__errores")))
    w.evaluate_js("window.__elegir = %s" % json.dumps(larga))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    esperar(w, EFECTO + ".params.archivo === " + json.dumps(larga), 5)
    # el archivo desaparece entre que se eligió y se exporta
    movida = larga + ".se-fue"
    os.rename(larga, movida)
    e = exportar_por_el_cuadro(w, "sin-archivo")
    os.rename(movida, larga)
    ok(e["armar"] and "No encuentro la animación" in e["error"], "si el .json ya no está al exportar, lo dice", str(e))
    clic(w, "#exp-cancelar-armar")
    time.sleep(0.4)

    print("=== 5. la vista previa corta ===")
    w.evaluate_js("window.__elegir = %s" % json.dumps(caja))
    clic(w, '#fx-video .fx button[data-fxk$=":archivo"]')
    esperar(w, EFECTO + ".params.archivo === " + json.dumps(caja), 5)
    cambiar(w, {"tamano": 40})
    ir(w, 0)
    w.evaluate_js("window.__textos = []")
    clic(w, "#btn-previa")
    ok(esperar(w, "document.getElementById('dlg-previa').open && !document.getElementById('vp-lista').hidden", 60), "la vista previa corta se arma")
    textos = js(w, "window.__textos")
    ok(any(t.startswith("Preparando la animación") for t in textos) and sorted(n[-4:] for n in series()) == ["-192", "-256"],
       "y antes dibujó la serie que le faltaba (al 40 %: 256 de ancho)", str(textos[:4]) + str(series()))
    ok(esperar(w, "document.getElementById('vp-video').videoWidth > 0", 10), "con su video")
    clic(w, "#vp-cerrar")
    time.sleep(0.5)

    print("=== 6. nada afuera y sin errores ===")
    pedidos = js(w, "performance.getEntriesByType('resource').map(r => r.name)")
    afuera = [p for p in pedidos if not p.startswith("http://127.0.0.1:") and not p.startswith("data:") and not p.startswith("blob:")]
    ok(any("terceros/lottie_light_canvas.min.js" in p for p in pedidos) and not afuera, "todo lo que pidió la página fue a Moviola: nada afuera", str(afuera[:3]))
    ok(js(w, "window.__errores") == [], "la página no tuvo errores", str(js(w, "window.__errores")))
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")
    with open(os.path.join(RAIZ, "web", "animacion.js"), encoding="utf-8") as f:
        fuente = f.read()
    from motor import servidor
    ok("'terceros/lottie_light_canvas.min.js'" in fuente and "eval(" not in fuente and "innerHTML" not in fuente and "http" not in fuente.split("'use strict'")[1],
       "web/animacion.js carga lottie-web de su propia carpeta, no arma código ni HTML a partir de texto y no nombra ninguna dirección")
    ok("script-src 'self'" in servidor.CSP and "unsafe-eval" not in servidor.CSP and "https:" not in servidor.CSP and "worker-src" not in servidor.CSP,
       "y la política de la página es la de siempre: scripts solo propios, nada de afuera")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    os.makedirs(DESTINO)
    gris = fuente_gris(os.path.join(TMP, "gris.mp4"))
    caja = ap.caja(os.path.join(TMP, "caja.json"))
    rota = os.path.join(TMP, "rota.json")
    with open(rota, "w") as f:
        f.write('{"v": "5", "layers": 3}')
    larga = ap.caja(os.path.join(TMP, "larga.json"), cuadros=600, nombre="larga")
    con_sonido = ap.caja(os.path.join(TMP, "con-sonido.json"), sonido=True, nombre="con-sonido")
    sin_opacidad = ap.caja(os.path.join(TMP, "sin-opacidad.json"), sin_opacidad=True, nombre="sin-opacidad")
    sin_color = ap.caja(os.path.join(TMP, "sin-color.json"), sin_color=True, nombre="sin-color")
    con_imagen = ap.caja(os.path.join(TMP, "con-imagen.json"), imagen=True, nombre="con-imagen")
    imagen_sin_color = ap.caja(os.path.join(TMP, "imagen-sin-color.json"), imagen=True, sin_color=True, nombre="imagen-sin-color")
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    app.animaciones_mod.CARPETA = os.path.join(api.cache, "lottie")
    api.elegir_carpeta = lambda: {"ruta": DESTINO}          # el selector del sistema no se puede manejar desde acá
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=950)
        webview.start(correr, (webview.windows[0], (gris, caja, rota, larga, con_sonido, sin_opacidad, sin_color, con_imagen, imagen_sin_color)))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
