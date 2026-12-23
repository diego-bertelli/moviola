# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El ritmo en la interfaz, con la ventana REAL: buscarlo, ver las marcas, y que el imán y el cursor se peguen a ellas.

Uso:  python -I pruebas/prueba_ritmo_app.py

Con una música de pulso conocido (musica_de_prueba.py) puesta sobre un video: el panel «Ritmo» del clip elegido, «Buscar el
ritmo», las marcas dibujadas donde van (y corridas cuando se mueve el clip), el imán (un clip arrastrado se pega a una marca; con
Alt o con el imán apagado no; un corte de video gana si está al lado), el cursor, «Doble», «Mitad», la marca a mano (botón y
tecla M), el raleo cuando las marcas quedarían pegadas, «Quitar» y «Deshacer», y un audio sin pulso.
Los arrastres se hacen con eventos de puntero sobre las coordenadas reales, como en prueba_linea_tiempo_app.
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
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-ritmo-app-"), "ajustes.json")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import musica_de_prueba as mus  # noqa: E402
import prueba_exportar as ex  # noqa: E402
from ventana_css import poner  # noqa: E402
from prueba_linea_tiempo_app import AYUDAS, arrastrar, clips, punto  # noqa: E402

TMP = tempfile.mkdtemp(prefix="prueba-ritmo-app-cache-")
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


def elegir(w, pista):
    w.evaluate_js("""(() => { const c = S.proy.pistas.find(p => p.id === %s).clips[0];
                       S.sel = {grupo: c.grupo, clip: c.id}; actualizarSeleccion(); })()""" % json.dumps(pista))
    time.sleep(0.4)


MARCAS = "((S.proy.ritmo || {})[S.proy.pistas.find(p => p.id === 'A2').clips[0].fuente] || {marcas: []}).marcas"
EN_LINEA = "(ritmoClips().find(x => x.clip.id === S.proy.pistas.find(p => p.id === 'A2').clips[0].id) || {tiempos: []}).tiempos"
DIBUJADAS = "(() => { const p = document.querySelector('#lt-ritmo .lt-ritmo__lineas path'); return p ? (p.getAttribute('d').match(/M/g) || []).length : 0; })()"
BOTONES = "[...document.querySelectorAll('#ritmo-cuerpo button')].map(b => b.id)"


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
    src, musica, tono, verdad = fuentes
    time.sleep(3)
    poner(w, 1400, 950)      # con la pantalla al 125 %, la ventana pedida da una página más angosta y las cuentas en píxeles cambian
    w.evaluate_js("pedirAbrir(%s)" % json.dumps(src))
    ok(esperar(w, "S.proy && S.ruta && document.getElementById('cargando').hidden", 30), "se abre el video (24 s)")
    w.evaluate_js(AYUDAS)

    print("=== 1. el panel ===")
    ok(js(w, "document.getElementById('sec-ritmo').hidden"), "sin nada elegido, la sección «Ritmo» no está")
    w.evaluate_js("llamar('agregar_audio', [%s, 1.0]).then(r => aplicarProyecto(r.proyecto))" % json.dumps(musica))
    ok(esperar(w, "S.proy.pistas.some(p => p.id === 'A2')", 15), "se agrega la música en A2, desde el segundo 1")
    time.sleep(0.8)
    elegir(w, "A2")
    ok(js(w, "!document.getElementById('sec-ritmo').hidden") and js(w, BOTONES) == ["btn-ritmo-buscar", "btn-ritmo-marca"],
       "con la música elegida: «Buscar el ritmo» y la marca a mano, nada más", str(js(w, BOTONES)))
    ok(js(w, "document.getElementById('btn-ritmo-buscar').textContent") == "Buscar el ritmo" and js(w, "document.getElementById('lt-ritmo').childElementCount") == 0,
       "y todavía no hay marcas dibujadas")

    print("=== 2. buscar el ritmo ===")
    w.evaluate_js("document.getElementById('btn-ritmo-buscar').click()")
    ok(esperar(w, MARCAS + ".length > 20 && !ritmo.ocupado", 60), "«Buscar el ritmo» deja las marcas en el proyecto")
    time.sleep(0.6)
    n = js(w, MARCAS + ".length")
    dato = js(w, "document.getElementById('ritmo-dato').textContent")
    ok(dato == "120 pulsos por minuto · %d marcas" % n, "el panel dice el tempo y cuántas marcas son", dato)
    ok(js(w, BOTONES) == ["btn-ritmo-mitad", "btn-ritmo-doble", "btn-ritmo-buscar", "btn-ritmo-marca", "btn-ritmo-quitar"]
       and js(w, "document.getElementById('btn-ritmo-buscar').textContent") == "Buscar el ritmo de nuevo", "y aparecen «Mitad», «Doble» y «Quitar las marcas»", str(js(w, BOTONES)))
    en_linea = js(w, EN_LINEA)
    nivel, acierto, corrimiento = mus.mejor_nivel(en_linea, [1.0 + t for t in verdad])
    ok(nivel == "igual" and acierto >= 0.95 and abs(corrimiento) < 0.03, "las marcas caen sobre los pulsos, un segundo más adelante (donde está el clip)",
       "%s %.2f %.1f ms" % (nivel, acierto, 1000 * corrimiento))
    ok(js(w, DIBUJADAS) == n and js(w, "document.querySelectorAll('#lt-ritmo svg').length") == 2, "y están todas dibujadas (las rayas y las puntas)", str(js(w, DIBUJADAS)))
    caja = js(w, "(() => { const s = document.querySelector('#lt-ritmo .lt-ritmo__lineas').getBoundingClientRect(), c = el.carriles.getBoundingClientRect(); return [s.width, c.width, s.height, c.height]; })()")
    ok(abs(caja[0] - caja[1]) < 2 and caja[2] > 40, "el dibujo ocupa el ancho de los carriles", str(caja))
    ok(js(w, "S.proy.puede_deshacer"), "y se puede deshacer")

    print("=== 3. las marcas siguen al clip ===")
    cid = js(w, "S.proy.pistas.find(p => p.id === 'A2').clips[0].id")
    w.evaluate_js("operar('mover_clip', [%s, 3.0])" % json.dumps(cid))
    ok(esperar(w, "Math.abs(%s[0] - %f) < 0.01" % (EN_LINEA, en_linea[0] + 2.0), 10), "mover la música dos segundos corre las marcas dos segundos")
    primera = js(w, "(() => { const p = document.querySelector('#lt-ritmo .lt-ritmo__lineas path'); return parseFloat(p.getAttribute('d').slice(1)); })()")
    ok(abs(primera - (en_linea[0] + 2.0)) < 0.01, "y el dibujo también", str(primera))
    w.evaluate_js("operar('deshacer', [])")
    esperar(w, "Math.abs(%s[0] - %f) < 0.01" % (EN_LINEA, en_linea[0]), 10)

    print("=== 4. el imán ===")
    w.evaluate_js("llamar('agregar_audio', [%s, 12.0]).then(r => aplicarProyecto(r.proyecto))" % json.dumps(tono))
    ok(esperar(w, "S.proy.pistas.filter(p => p.tipo === 'audio').length === 3", 15), "se agrega otro audio (un tono de 6 s) en el segundo 12")
    time.sleep(0.8)
    otra = js(w, "S.proy.pistas.filter(p => p.tipo === 'audio')[2].id")
    umbral = js(w, "UMBRAL_IMAN_PX / pxPorSeg()")
    marca = min((t for t in en_linea if 8.0 < t < 9.5), key=lambda t: abs(t - 8.7))        # una marca lejos de todo borde
    ok(umbral < 0.24, "con este zoom el imán alcanza menos que la mitad de un pulso", "%.3f s" % umbral)
    inicio = clips(w, otra)[0][0]
    arrastrar(w, 13.0, 13.0 + (marca - inicio) + umbral * 0.5, pista=otra)
    ok(abs(clips(w, otra)[0][0] - marca) < 0.002, "arrastrar un clip cerca de una marca: empieza justo en la marca", "%s, marca %.3f" % (clips(w, otra)[0], marca))
    w.evaluate_js("operar('deshacer', [])")
    time.sleep(0.9)
    arrastrar(w, 13.0, 13.0 + (marca - inicio) + umbral * 0.5, pista=otra, extra={"altKey": True})
    ok(abs(clips(w, otra)[0][0] - (marca + umbral * 0.5)) < 0.01, "con Alt apretado no se pega", str(clips(w, otra)[0]))
    w.evaluate_js("operar('deshacer', [])")
    time.sleep(0.9)
    w.evaluate_js("document.getElementById('lt-iman').click()")
    arrastrar(w, 13.0, 13.0 + (marca - inicio) + umbral * 0.5, pista=otra)
    ok(abs(clips(w, otra)[0][0] - (marca + umbral * 0.5)) < 0.01, "con el imán apagado tampoco", str(clips(w, otra)[0]))
    w.evaluate_js("operar('deshacer', [])")
    w.evaluate_js("document.getElementById('lt-iman').click()")
    time.sleep(0.9)
    # un corte del video al lado de la marca: gana el corte aunque la marca esté más cerca
    corte = js(w, "tiempoDe(cuadroDe(%f))" % (marca + umbral * 0.6))
    w.evaluate_js("operar('dividir', [%f])" % corte)
    time.sleep(0.9)
    arrastrar(w, 13.0, 13.0 + (marca - inicio) + (corte - marca) * 0.3, pista=otra)
    ok(abs(clips(w, otra)[0][0] - corte) < 0.002, "si hay un corte del video al lado, el clip se pega al corte y no a la marca", "%s, corte %.3f, marca %.3f" % (clips(w, otra)[0], corte, marca))
    w.evaluate_js("operar('deshacer', [])")
    time.sleep(0.9)
    w.evaluate_js("operar('deshacer', [])")
    time.sleep(0.9)
    # la música no se pega a sus propias marcas (se mueven con ella): corrida medio segundo y un poco más, su principio queda al
    # lado de donde estaba su segunda marca
    m0 = clips(w, "A2")[0]
    arrastrar(w, 5.0, 5.0 + 0.5 + umbral * 0.3, pista="A2")
    ok(abs(clips(w, "A2")[0][0] - (m0[0] + 0.5 + umbral * 0.3)) < 0.01, "la música no se pega a sus propias marcas", str(clips(w, "A2")[0]))
    w.evaluate_js("operar('deshacer', [])")
    time.sleep(0.9)

    print("=== 5. el cursor ===")
    otra_marca = min((t for t in en_linea if 15.0 < t < 16.5), key=lambda t: abs(t - 15.7))
    cuadro = 1.0 / 30
    punto(w, "pointerdown", otra_marca + umbral * 0.5)
    punto(w, "pointerup", otra_marca + umbral * 0.5)
    time.sleep(0.5)
    ok(abs(js(w, "tiempoDe(S.cuadro)") - otra_marca) <= cuadro / 2 + 1e-3, "un clic cerca de una marca deja el cursor en el cuadro de la marca",
       "%.3f, marca %.3f" % (js(w, "tiempoDe(S.cuadro)"), otra_marca))
    punto(w, "pointerdown", otra_marca + umbral * 0.5, extra={"altKey": True})
    punto(w, "pointerup", otra_marca + umbral * 0.5, extra={"altKey": True})
    time.sleep(0.5)
    ok(abs(js(w, "tiempoDe(S.cuadro)") - (otra_marca + umbral * 0.5)) <= cuadro + 1e-3, "con Alt, el cursor queda donde se hizo clic",
       "%.3f" % js(w, "tiempoDe(S.cuadro)"))
    punto(w, "pointerdown", otra_marca + 0.25)
    punto(w, "pointerup", otra_marca + 0.25)
    time.sleep(0.5)
    ok(abs(js(w, "tiempoDe(S.cuadro)") - (otra_marca + 0.25)) <= cuadro + 1e-3, "y lejos de toda marca, también")

    print("=== 6. doble, mitad y la marca a mano ===")
    elegir(w, "A2")
    w.evaluate_js("document.getElementById('btn-ritmo-doble').click()")
    ok(esperar(w, MARCAS + ".length === %d" % (2 * n - 1), 10), "«Doble»: una marca más entre cada dos")
    time.sleep(0.4)
    ok(js(w, "document.getElementById('ritmo-dato').textContent") == "240 pulsos por minuto · %d marcas" % (2 * n - 1), "y el panel lo dice",
       js(w, "document.getElementById('ritmo-dato').textContent"))
    w.evaluate_js("irA(cuadroDe(%f), 640)" % otra_marca)
    time.sleep(0.4)
    w.evaluate_js("document.getElementById('btn-ritmo-mitad').click()")
    ok(esperar(w, MARCAS + ".length === %d" % n, 10), "«Mitad» con el cursor sobre una marca original: vuelven las de antes")
    time.sleep(0.4)
    ok(max(abs(a - b) for a, b in zip(js(w, EN_LINEA), en_linea)) < 0.001, "en el mismo lugar")
    w.evaluate_js("irA(cuadroDe(%f), 640)" % (otra_marca + 0.25))
    time.sleep(0.4)
    w.evaluate_js("document.getElementById('btn-ritmo-marca').click()")
    ok(esperar(w, MARCAS + ".length === %d" % (n + 1), 10), "el botón pone una marca en el cursor")
    time.sleep(0.4)
    w.evaluate_js("document.dispatchEvent(new KeyboardEvent('keydown', {code: 'KeyM', key: 'm', bubbles: true, cancelable: true}))")
    ok(esperar(w, MARCAS + ".length === %d" % n, 10), "la tecla M, en el mismo lugar, la saca")
    time.sleep(0.4)
    w.evaluate_js("(() => { const i = document.createElement('input'); i.id = '__campo'; document.body.appendChild(i); i.focus(); i.dispatchEvent(new KeyboardEvent('keydown', {code: 'KeyM', key: 'm', bubbles: true, cancelable: true})); })()")
    time.sleep(0.8)
    ok(js(w, MARCAS + ".length") == n, "escribiendo una «m» en un campo no se pone ninguna marca")
    w.evaluate_js("document.getElementById('__campo').remove()")

    print("=== 7. con las marcas muy juntas se dibuja una de cada dos ===")
    for veces in (1, 2, 3):
        w.evaluate_js("document.getElementById('btn-ritmo-doble').click()")
        esperar(w, MARCAS + ".length === %d" % ((n - 1) * 2 ** veces + 1), 10)
        time.sleep(0.3)
    total = js(w, MARCAS + ".length")
    separacion = js(w, "ritmoPaso(%s) * pxPorSeg()" % EN_LINEA)
    dibujadas = js(w, DIBUJADAS)
    ok(separacion < 5 and total == (n - 1) * 8 + 1 and abs(dibujadas - (total + 1) // 2) <= 1, "a menos de 5 px entre marcas, se dibuja la mitad (el imán las sigue teniendo todas)",
       "%.1f px, %d marcas, %d dibujadas" % (separacion, total, dibujadas))
    ok(js(w, "ritmoPuntos('ninguno').length") == total, "el imán las tiene todas")
    w.evaluate_js("document.getElementById('lt-mas').click()")
    time.sleep(0.4)
    w.evaluate_js("document.getElementById('lt-mas').click()")
    time.sleep(0.8)
    ok(esperar(w, "(%s) === %d" % (DIBUJADAS, total), 10), "y al acercar con el zoom (2,25 veces) vuelven a dibujarse todas", str(js(w, DIBUJADAS)))
    w.evaluate_js("document.getElementById('lt-ajustar').click()")
    for _ in range(3):
        w.evaluate_js("operar('deshacer', [])")
        time.sleep(0.6)
    ok(esperar(w, MARCAS + ".length === %d" % n, 10), "«Deshacer» tres veces vuelve a las marcas de antes")

    print("=== 8. quitar, y un audio sin pulso ===")
    w.evaluate_js("document.getElementById('btn-ritmo-quitar').click()")
    ok(esperar(w, MARCAS + ".length === 0", 10), "«Quitar las marcas» las saca")
    time.sleep(0.4)
    ok(js(w, "document.getElementById('lt-ritmo').childElementCount") == 0 and js(w, BOTONES) == ["btn-ritmo-buscar", "btn-ritmo-marca"],
       "no queda nada dibujado y el panel vuelve al principio")
    w.evaluate_js("operar('deshacer', [])")
    ok(esperar(w, MARCAS + ".length === %d" % n, 10) and esperar(w, DIBUJADAS + " === %d" % n, 5), "«Deshacer» las devuelve, dibujadas")
    elegir(w, "V1")
    ok(js(w, "!document.getElementById('sec-ritmo').hidden") and js(w, BOTONES) == ["btn-ritmo-buscar", "btn-ritmo-marca"],
       "con el clip de video elegido, la sección es la de su audio (que no tiene marcas)", str(js(w, BOTONES)))
    elegir(w, otra)
    w.evaluate_js("window.__avisos = []; const __avisar = avisar; avisar = function (t, tipo) { window.__avisos.push(String(t)); return __avisar(t, tipo); };")
    w.evaluate_js("document.getElementById('btn-ritmo-buscar').click()")
    ok(esperar(w, "window.__avisos.length > 0 && !ritmo.ocupado", 60), "buscarle el ritmo a un tono parejo termina con un aviso")
    avisos = js(w, "window.__avisos")
    ok(avisos and "No encontré un ritmo claro" in avisos[-1] and js(w, "Object.keys(S.proy.ritmo).length") == 1, "dice que no encontró un ritmo claro y no pone marcas", str(avisos))
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    src = ex.crear_fuente(os.path.join(ex.TMP, "src.mp4"), dur=24)
    x, verdad = mus.tema(120, 30, "bailable", semilla=4)
    wav = mus.escribir_wav(os.path.join(ex.TMP, "tema.wav"), x)
    musica = os.path.join(ex.TMP, "tema.mp3")
    ex.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "128k", musica)
    tono = ex.crear_musica(os.path.join(ex.TMP, "tono.mp3"), 6, 700)
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=950)
        webview.start(correr, (webview.windows[0], (src, musica, tono, verdad)))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
