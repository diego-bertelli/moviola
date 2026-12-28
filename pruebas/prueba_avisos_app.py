# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Que lo que dice la pantalla sea lo que pasa, en la computadora y en el teléfono, en la ventana REAL.

Uso:  python -I pruebas/prueba_avisos_app.py

Salió de revisar un curso hecho con la app: enseñaba cosas equivocadas porque la app las decía. Se comprueba:
  1. el tiempo total es lo que va a durar el video exportado, aunque la música siga después de la última imagen;
  2. lo que no se ve ni se oye mientras se edita manda al botón «Vista previa», que sí lo muestra; y donde ese botón no está (solo
     audio) o no incluye el efecto (mejorar la resolución), no lo nombra;
  3. los números de Fotos van con coma, como en el resto (y con punto en los idiomas que escriben punto);
  4. en el teléfono (el navegador dice «Android»), nada habla de la computadora, de soltar un archivo en la ventana ni de Mayús.

La parte 4 necesita otra ventana, con otro nombre de navegador: se corre en un proceso aparte (prueba_avisos_app.py telefono).
"""

import json
import os
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
TELEFONO = sys.argv[1:] == ["telefono"]
os.environ.setdefault("EDITOR_SIN_GPU", "1")
TMP = tempfile.mkdtemp(prefix="prueba-avisos-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")
os.environ["AEROGRAFO_DATOS"] = os.path.join(TMP, "aero")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402

fallos = []
NAVEGADOR = "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/120.0.0.0 Mobile Safari/537.36"


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def js(w, expresion):
    r = w.evaluate_js("JSON.stringify((() => { return " + expresion + "; })())")
    return json.loads(r) if r else None


def esperar(w, condicion, tiempo=30.0, paso=0.1):
    t0 = time.time()
    while time.time() - t0 < tiempo:
        try:
            if js(w, condicion):
                return True
        except Exception:
            pass
        time.sleep(paso)
    return False


def abrir(w, ruta):
    w.evaluate_js("abrir(" + json.dumps(ruta) + ")")
    return esperar(w, "S.ruta === " + json.dumps(ruta) + " && document.getElementById('cargando').hidden && !!S.proy", 60)


def pedir(w, nombre, *args):
    """Una operación del motor, como la hace la página: el proyecto que contesta se aplica. Devuelve el error, si hubo."""
    w.evaluate_js("window.__r = null; llamar(%s, %s).then((r) => { if (r.proyecto) aplicarProyecto(r.proyecto); window.__r = {error: r.error || ''}; }, "
                  "(e) => { window.__r = {error: String(e)}; })" % (json.dumps(nombre), json.dumps(list(args))))
    esperar(w, "!!window.__r", 30)
    return js(w, "window.__r.error")


def total(w):
    return js(w, "document.getElementById('tiempo-total').textContent")


def elegir(w, pista):
    """Toca el primer clip de una pista, y espera a que el panel lo muestre."""
    w.evaluate_js("(() => { const c = S.proy.pistas.find((p) => p.id === %s).clips[0]; S.sel = {grupo: c.grupo, clip: c.id}; actualizarSeleccion(); })()" % json.dumps(pista))
    return esperar(w, "!document.getElementById('inspector').hidden", 10)


NOTAS = "[...document.querySelectorAll('#inspector .fx__nota')].map((n) => n.textContent)"
AVISOS = "[...document.querySelectorAll('.aviso, [role=status], [role=alert]')].map((n) => n.textContent).join(' | ')"


def correr(w, api):
    try:
        ok(esperar(w, "typeof abrir === 'function' && typeof fx === 'object' && !!fx.catalogo", 30), "carga la página")
        time.sleep(1)
        (en_el_telefono if TELEFONO else en_la_computadora)(w, api)
        errores = js(w, "window.__errores || []")
        ok(not errores, "sin errores de JavaScript", errores or "")
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def fotos(w):
    """Entra a Fotos y devuelve cómo nombrar su página."""
    w.evaluate_js("document.getElementById('btn-editar-foto').click()")
    d = "document.getElementById('modo-fotos').contentDocument"
    ok(esperar(w, "!!%s && !!%s.querySelector('.ctl[data-rango=\"angulo\"] .ctl__valor')" % (d, d), 30), "entra a Fotos")
    return d


def en_la_computadora(w, api):
    video = ex.crear_fuente(os.path.join(TMP, "video.mp4"), dur=4)
    musica = os.path.join(TMP, "musica.wav")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=500:d=10", musica)

    print("=== 1. la pantalla de inicio ===")
    ok(js(w, "document.getElementById('ini-arrastrar').offsetParent !== null"), "ofrece arrastrar el archivo a la ventana")
    ok(js(w, "document.querySelector('.bajada').textContent.includes('Todo corre en tu dispositivo')"), "y dice «dispositivo»: sirve para la computadora y el teléfono")

    print("=== 2. el tiempo total es el de la película ===")
    ok(abrir(w, video), "abre un video de 4 s")
    solo = total(w)
    ok(solo == "00:04,000", "el total dice 4 s", solo)
    ok(pedir(w, "agregar_audio", musica, 0) == "" and js(w, "S.duracion") == 10, "se le suma una música de 10 s, y la línea de tiempo llega hasta los 10")
    dura = api.exportar_opciones()["duracion"]
    ok(total(w) == "00:04,000" and abs(dura - 4) < 0.05, "el total sigue diciendo 4 s, que es lo que se exporta", "%s, %s s" % (total(w), dura))
    fid = js(w, "S.fidPrincipal")
    ok(pedir(w, "editar_poner_encima", fid, 2.0) == "" and total(w) == "00:06,000" and abs(api.exportar_opciones()["duracion"] - 6) < 0.05,
       "con un video encima que termina a los 6 s, dice 6: hasta ahí llega la imagen", "%s, %s s" % (total(w), api.exportar_opciones()["duracion"]))

    print("=== 3. lo que no se ve mientras se edita ===")
    nota = "Mientras editás no se ve: tocá «Vista previa» para ver cómo queda."
    ok(elegir(w, "V1"), "se elige el clip")
    notas = js(w, NOTAS)
    ok("Los efectos de audio no se oyen mientras editás: tocá «Vista previa» para escuchar cómo quedan." in notas, "los de audio mandan a «Vista previa»", notas)
    ok(js(w, "document.getElementById('btn-previa').offsetParent !== null"), "que está a la vista")
    cid = js(w, "S.proy.pistas.find((p) => p.id === 'V1').clips[0].id")
    ok(pedir(w, "editar_agregar_efecto", cid, "color_basico") == "" and nota not in js(w, NOTAS), "un efecto que el visor muestra (el color) no lleva la nota")
    ok(pedir(w, "editar_agregar_efecto", cid, "texto") == "" and js(w, NOTAS).count(nota) == 1, "un texto, que el visor no muestra, sí", js(w, NOTAS))
    ok(pedir(w, "editar_agregar_efecto", cid, "mejorar_resolucion") == "" and js(w, NOTAS).count(nota) == 1,
       "«Mejorar la resolución», que la muestra no incluye, no manda ahí", js(w, NOTAS))
    catalogo = api.efectos_catalogo()["efectos"]
    ok([t for t, d in catalogo.items() if not d["en_la_muestra"]] == ["mejorar_resolucion"], "es el único que la muestra deja afuera")
    ok(not [t for t, d in catalogo.items() if "la vista previa" in d["aviso"].lower().replace("«vista previa»", "")], "ningún aviso confunde el visor con el botón")

    print("=== 4. solo audio: ahí no hay «Vista previa» ===")
    ok(abrir(w, musica) and js(w, "S.soloAudio && document.getElementById('btn-previa').offsetParent === null"), "abre un audio, y el botón no está")
    ok(elegir(w, "A1"), "se elige el clip")
    notas = js(w, NOTAS)
    ok("Los efectos de audio no se oyen mientras editás: se oyen al exportar." in notas and not [n for n in notas if "Vista previa" in n], "la nota dice que se oyen al exportar, y no nombra un botón que no está", notas)
    ok(pedir(w, "editar_aplicar_a_tramo", 0, 10, "invertir", None) == "", "se invierte entero")
    w.evaluate_js("alternarReproduccion()")
    ok(esperar(w, "(" + AVISOS + ").includes('Ese tramo está al revés y mientras editás no suena: se oye al exportar.')", 10), "al reproducirlo lo explica", js(w, AVISOS)[:200])

    print("=== 5. los números de Fotos ===")
    d = fotos(w)
    ok(js(w, d + ".querySelector('.ctl[data-rango=\"angulo\"] .ctl__valor').textContent") == "0,0°", "el ángulo, con coma")
    marco = "document.getElementById('modo-fotos').contentWindow"
    ok(js(w, "[%s.decimales(0.6, 2), %s.decimales(-1.5, 1)]" % (marco, marco)) == ["0,60", "-1,5"], "y los demás")
    ok(js(w, "(() => { const f = %s, i = f.idiomaActual; f.idiomaActual = 'en'; const r = f.decimales(0.6, 2); f.idiomaActual = i; return r; })()" % marco) == "0.60",
       "en inglés, con punto")
    ok(js(w, d + ".querySelector('.vacio__titulo').textContent") == "Soltá una foto acá" and js(w, d + ".getElementById('b-abrir2').textContent") == "o elegila de tus carpetas",
       "en la computadora se puede soltar una foto")

    print("=== 6. en el teléfono (otra ventana) ===")
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.abspath(__file__), "telefono"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    salida = r.stdout.decode("utf-8", "replace")
    print(salida, end="")
    ok(r.returncode == 0 and "TODO BIEN" in salida, "la parte del teléfono")


def en_el_telefono(w, api):
    ok(js(w, "/Android/.test(navigator.userAgent)"), "el navegador dice que es Android")
    ok(js(w, "document.getElementById('ini-arrastrar').offsetParent === null"), "la pantalla de inicio no ofrece arrastrar un archivo a la ventana")
    musica = os.path.join(TMP, "musica.wav")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=500:d=3", musica)
    ok(abrir(w, musica) and js(w, "document.getElementById('tramo-aviso').textContent") == "Marcá un tramo con Entrada y Salida.", "el tramo se marca con los botones: no nombra la tecla Mayús",
       js(w, "document.getElementById('tramo-aviso').textContent"))
    # lo que la persona lee sin tocar nada: los textos sueltos de la página, sin los de los diálogos que en el teléfono no se abren
    visibles = js(w, "[...document.querySelectorAll('#bienvenida p, #props-vacio, #dlg-acerca .rotulo')].map((p) => p.textContent.replace(/\\s+/g, ' ').trim())")
    ok(len(visibles) > 5 and not [t for t in visibles if "computadora" in t or "un clic" in t], "ni la bienvenida, ni el panel, ni «Acerca de» hablan de la computadora", visibles)
    d = fotos(w)
    ok(esperar(w, d + ".querySelector('.vacio__titulo').textContent === 'Abrí una foto' && " + d + ".getElementById('b-abrir2').textContent === 'elegila de tus carpetas'", 10),
       "Fotos invita a abrir una foto, no a soltarla", js(w, d + ".querySelector('.vacio__marco').textContent.replace(/\\s+/g, ' ')"))
    ok(not js(w, d + ".body.textContent.includes('computadora')"), "y no nombra la computadora")


def main():
    if TELEFONO:
        os.environ["MOVIOLA_ANDROID"] = "1"
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1280, height=860)
        webview.start(correr, (webview.windows[0], api), user_agent=NAVEGADOR if TELEFONO else None)
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
