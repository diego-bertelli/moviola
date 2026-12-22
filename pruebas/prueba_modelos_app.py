# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Bajar un modelo de subtítulos mejor desde la app (web/modelos.js), en la ventana real. Es solo del teléfono.

Uso:  python -I pruebas/prueba_modelos_app.py

Con la app «en el teléfono» (MOVIOLA_ANDROID=1) y una conexión de mentira que entrega un «modelo» de 3 MB (no se sale a
internet), se hace con clics lo que haría una persona: abrir Subtítulos, ver qué modelo se usa, abrir la lista, bajar el
mediano viendo el avance, cancelar una descarga, ver el error de un archivo cambiado, y borrar el bajado (que pregunta antes).
Al final, lo mismo en la computadora: ahí no aparece nada.

Lo que hay debajo (las sumas, seguir después de un corte, https) lo prueba prueba_componentes.py.
"""

import hashlib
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
TMP = tempfile.mkdtemp(prefix="prueba-modelos-app-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "datos")
os.environ["HOME"] = os.environ["USERPROFILE"] = os.path.join(TMP, "casa")      # que ~/whisper-modelos no encuentre nada de esta PC
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "datos", "moviola")              # Windows: carpeta_programas() sale de acá
os.makedirs(os.environ["HOME"])
os.environ.pop("WHISPER_MODEL", None)

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402
from motor import carpeta_programas, componentes, onnx  # noqa: E402
import prueba_exportar as ex  # noqa: E402
from internet_de_mentira import Internet  # noqa: E402
from onnx_de_mentira import OnnxDeMentira  # noqa: E402

fallos = []
MODELO = bytes(range(256)) * (3 * 4096)
SUMA = hashlib.sha256(MODELO).hexdigest()
CARAS = MODELO[:600_000]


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


def clic(w, ident):
    w.evaluate_js("document.getElementById(%s).click()" % json.dumps(ident))


def abrir(w, ruta):
    w.evaluate_js("abrir(" + json.dumps(ruta) + ")")
    return esperar(w, "S.ruta === " + json.dumps(ruta) + " && document.getElementById('cargando').hidden", 60)


FILAS_IA = ("[...document.querySelectorAll('#mo-ia .mo__fila')].map((f) => ({nombre: f.querySelector('strong').textContent, peso: f.querySelector('.mo__peso').textContent,"
            " nota: f.querySelector('.mo__nota').textContent, boton: f.querySelector('button').textContent, apagado: f.querySelector('button').disabled}))")
FILAS = ("[...document.querySelectorAll('#mo-lista .mo__fila')].map((f) => ({nombre: f.querySelector('strong').textContent, peso: f.querySelector('.mo__peso').textContent,"
         " nota: f.querySelector('.mo__nota').textContent, boton: f.querySelector('button').textContent, apagado: f.querySelector('button').disabled}))")
LINEA = "({oculta: document.getElementById('sub-modelo').hidden, texto: document.getElementById('sub-modelo-uso').textContent})"
ERROR = "document.getElementById('mo-error').hidden ? '' : document.getElementById('mo-error').textContent"


def _tocar(w, lista, nombre):
    """Toca el botón de esa fila, cuando está habilitado (después de una descarga, la página lo habilita al releer la lista)."""
    fila = "[...document.querySelectorAll('%s .mo__fila')].find((f) => f.querySelector('strong').textContent === %s)" % (lista, json.dumps(nombre))
    esperar(w, "!!%s && !%s.querySelector('button').disabled" % (fila, fila), 10)
    w.evaluate_js(fila + ".querySelector('button').click()")


def boton_ia(w, nombre):
    _tocar(w, "#mo-ia", nombre)


def boton_de(w, nombre):
    _tocar(w, "#mo-lista", nombre)


def correr(w):
    try:
        _correr(w)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w):
    ok(esperar(w, "typeof mo === 'object' && typeof abrir === 'function' && !!document.getElementById('btn-subtitulos')", 30), "carga la página")
    time.sleep(2)
    src = ex.crear_fuente(os.path.join(TMP, "src.mp4"), dur=4)
    ok(abrir(w, src), "abre un video")
    carpeta = componentes.carpeta()

    print("=== 1. en el teléfono: la línea del modelo y la lista ===")
    clic(w, "btn-subtitulos")
    ok(esperar(w, "document.getElementById('dlg-subtitulos').open && !document.getElementById('sub-modelo').hidden", 10), "Subtítulos muestra qué modelo se usa")
    ok(js(w, LINEA)["texto"] == "Modelo: Chico (el que trae la app).", "y es el que trae la app", js(w, LINEA))
    caja = js(w, "(() => { const r = document.getElementById('sub-modelo-cambiar').getBoundingClientRect(); return [r.width, r.height]; })()")
    ok(caja[0] > 60 and caja[1] > 20, "con su botón «Cambiar el modelo…»", caja)
    clic(w, "sub-modelo-cambiar")
    ok(esperar(w, "document.getElementById('dlg-modelos').open", 10), "el botón abre la lista de modelos")
    filas = js(w, FILAS)
    ok([f["nombre"] for f in filas] == ["Mediano", "Grande"] and all(f["boton"] == "Bajar el modelo" and not f["apagado"] for f in filas) and all(f["peso"] == "3 MB" for f in filas),
       "los dos modelos, con su peso y su botón «Bajar el modelo»", filas)
    ok(all(len(f["nota"]) > 20 for f in filas), "y una línea que dice qué cambia con cada uno")
    ok(js(w, "document.getElementById('mo-riel').hidden && document.getElementById('mo-cancelar').hidden"), "sin nada bajando no hay barra ni «Cancelar»")
    ok(js(w, "document.getElementById('mo-ia-bloque').hidden"), "sin ONNX Runtime en la app, no aparecen las otras funciones")

    print("=== 2. bajar el mediano ===")
    componentes.abrir = Internet(MODELO, lento=0.25)          # despacio: la barra se mira mientras baja
    # Sin placa de video (una máquina virtual, la de la auditoría), después de abrir un video la ventana pasa unos segundos casi sin
    # dibujar, y la barra avanza con una transición que necesita cuadros: se espera a que la página esté dibujando antes de mirarla
    js(w, """(() => { window.__cuadros = []; const g = () => { window.__cuadros.push(performance.now()); if (window.__cuadros.length > 90) window.__cuadros.shift();
                                                              requestAnimationFrame(g); }; requestAnimationFrame(g); return 1; })()""")
    esperar(w, "window.__cuadros.filter(t => performance.now() - t < 500).length >= 8", 30)
    boton_de(w, "Mediano")
    ok(esperar(w, "!document.getElementById('mo-riel').hidden && /Bajando Mediano: \\d+ %/.test(document.getElementById('mo-estado').textContent)", 10),
       "muestra el avance con el nombre del modelo", js(w, "document.getElementById('mo-estado').textContent"))
    ok(all(f["apagado"] for f in js(w, FILAS)) and not js(w, "document.getElementById('mo-cancelar').hidden"), "mientras baja, los botones de la lista se apagan y aparece «Cancelar la descarga»")
    ok(esperar(w, "parseFloat(document.getElementById('mo-barra').style.width) > 20 && document.getElementById('mo-barra').getBoundingClientRect().width > 10", 15),
       "la barra avanza (y se ve)", js(w, "document.getElementById('mo-barra').style.width"))
    ok(esperar(w, "document.getElementById('mo-riel').hidden", 30), "termina")
    esperar(w, "(" + FILAS + ")[0].boton === 'Borrar' && (" + LINEA + ").texto === 'Modelo: Mediano.'", 10)    # la lista se redibuja un instante después
    filas = js(w, FILAS)
    ok(filas[0]["boton"] == "Borrar" and filas[0]["nota"] == "Instalado. Es el que se usa." and filas[1]["boton"] == "Bajar el modelo" and not filas[1]["apagado"],
       "el mediano queda instalado y en uso; el otro se puede bajar", filas)
    ok(js(w, LINEA)["texto"] == "Modelo: Mediano." and os.listdir(carpeta) == ["ggml-small.bin"], "Subtítulos ya dice que usa el mediano", js(w, LINEA))
    ok(esperar(w, "[...document.querySelectorAll('.aviso, [role=status], [role=alert]')].some((e) => e.textContent.includes('«Mediano»'))", 5), "y avisa que quedó listo")

    print("=== 3. cancelar, y un archivo que no es el esperado ===")
    componentes.abrir = Internet(MODELO, lento=0.6)           # despacio: tiene que dar tiempo a cerrar la ventana, volver y cancelar
    boton_de(w, "Grande")
    ok(esperar(w, "!document.getElementById('mo-cancelar').hidden && /Bajando Grande/.test(document.getElementById('mo-estado').textContent)", 10), "empieza a bajar el grande")
    clic(w, "mo-cerrar")
    time.sleep(0.5)
    clic(w, "sub-modelo-cambiar")
    ok(esperar(w, "document.getElementById('dlg-modelos').open && !document.getElementById('mo-riel').hidden", 10), "cerrar la ventana no la corta: al volver se ve bajando")
    clic(w, "mo-cancelar")
    ok(esperar(w, "document.getElementById('mo-riel').hidden", 10) and js(w, FILAS)[1]["boton"] == "Bajar el modelo" and js(w, ERROR) == "" and os.listdir(carpeta) == ["ggml-small.bin"],
       "«Cancelar la descarga» la corta, sin error y sin dejar nada", os.listdir(carpeta))
    componentes.abrir = Internet(MODELO[:-1] + b"\x00")
    boton_de(w, "Grande")
    ok(esperar(w, "!document.getElementById('mo-error').hidden && /no es el archivo esperado/.test(document.getElementById('mo-error').textContent)", 20),
       "si llega un archivo cambiado, lo dice y no lo instala", js(w, ERROR))
    componentes.abrir = Internet(MODELO, corte=1_000_000)
    boton_de(w, "Grande")
    ok(esperar(w, "/Se cortó la conexión/.test(document.getElementById('mo-error').textContent)", 15) and js(w, FILAS)[1]["boton"] == "Seguir bajando",
       "si se corta, lo dice y el botón pasa a «Seguir bajando»", js(w, FILAS)[1])
    componentes.abrir = red = Internet(MODELO)
    boton_de(w, "Grande")
    ok(esperar(w, "document.getElementById('mo-riel').hidden && [...document.querySelectorAll('#mo-lista button')][1].textContent === 'Borrar'", 20)
       and red.pedidos and red.pedidos[0][1] == 1_000_000 and js(w, LINEA)["texto"] == "Modelo: Grande.", "y sigue desde donde quedó hasta instalarlo", red.pedidos)

    print("=== 4. borrar ===")
    boton_de(w, "Grande")
    ok(esperar(w, "[...document.querySelectorAll('#mo-lista button')][1].textContent === 'Sí, borrarlo'", 5) and "ggml-large-v3-turbo-q5_0.bin" in os.listdir(carpeta),
       "«Borrar» pregunta antes (el botón pasa a «Sí, borrarlo»)")
    boton_de(w, "Grande")
    ok(esperar(w, "[...document.querySelectorAll('#mo-lista button')][1].textContent === 'Bajar el modelo'", 5) and os.listdir(carpeta) == ["ggml-small.bin"]
       and js(w, LINEA)["texto"] == "Modelo: Mediano.", "al confirmar lo borra, y se vuelve a usar el mediano", os.listdir(carpeta))
    ancho = js(w, "document.documentElement.scrollWidth <= window.innerWidth")
    ok(ancho, "la página no se pasa de ancho")
    clic(w, "mo-cerrar")
    ok(esperar(w, "!document.getElementById('dlg-modelos').open && document.getElementById('dlg-subtitulos').open", 5), "«Cerrar» vuelve a Subtítulos")

    print("=== 5. las otras funciones de IA, desde «Acerca de» ===")
    onnx.puente = OnnxDeMentira()
    componentes.abrir = Internet(CARAS, lento=0.05)
    w.evaluate_js("document.getElementById('dlg-subtitulos').close()")
    time.sleep(0.3)
    clic(w, "btn-acerca")
    ok(esperar(w, "document.getElementById('dlg-acerca').open && !document.getElementById('ac-bajar').hidden", 10),
       "en el teléfono, «Acerca de» tiene «Bajar funciones de IA…»")
    clic(w, "ac-bajar")
    ok(esperar(w, "document.getElementById('dlg-modelos').open && !document.getElementById('dlg-acerca').open && !document.getElementById('mo-ia-bloque').hidden", 10),
       "el botón cierra «Acerca de» y abre la lista, con «Otras funciones»")
    ia = js(w, FILAS_IA)
    ok(ia == [{"nombre": "Caras", "peso": "1 MB", "nota": "Tapar o difuminar caras", "boton": "Bajar el modelo", "apagado": False}],
       "cada función con su nombre, su peso, para qué sirve y su botón", ia)
    boton_ia(w, "Caras")
    ok(esperar(w, "/Bajando Caras: \\d+ %/.test(document.getElementById('mo-estado').textContent)", 10), "baja, con el nombre de la función en el avance",
       js(w, "document.getElementById('mo-estado').textContent"))
    ok(esperar(w, "document.getElementById('mo-riel').hidden && [...document.querySelectorAll('#mo-ia .mo__fila')].some((f) => "
                  "f.querySelector('button').textContent === 'Borrar' && f.querySelector('.mo__nota').textContent === 'Instalado.')", 30),
       "termina: queda instalada", js(w, FILAS_IA))
    ok(esperar(w, "[...document.querySelectorAll('.aviso, [role=status], [role=alert]')].some((e) => e.textContent.includes('«Caras» ya se puede usar'))", 5),
       "y avisa que ya se puede usar")
    ok(os.path.isfile(os.path.join(carpeta_programas(), "YuNet", "face_detection_yunet_2023mar.onnx")), "el modelo quedó donde lo busca la función")
    clic(w, "mo-cerrar")
    clic(w, "btn-acerca")
    ok(esperar(w, "document.getElementById('dlg-acerca').open && [...document.querySelectorAll('#ac-herramientas li')].some((li) => "
                  "li.textContent.includes('Caras (YuNet)') && li.classList.contains('ac__item--si'))", 10), "«Acerca de» la muestra como instalada")
    clic(w, "ac-bajar")
    esperar(w, "document.getElementById('dlg-modelos').open", 10)
    boton_ia(w, "Caras")
    boton_ia(w, "Caras")
    ok(esperar(w, "[...document.querySelectorAll('#mo-ia button')][0].textContent === 'Bajar el modelo'", 5)
       and not os.path.exists(os.path.join(carpeta_programas(), "YuNet", "face_detection_yunet_2023mar.onnx")), "y se puede borrar (pregunta antes)")
    clic(w, "mo-cerrar")

    print("=== 6. en la computadora no aparece ===")
    os.environ.pop("MOVIOLA_ANDROID", None)
    w.evaluate_js("document.getElementById('dlg-subtitulos').close()")
    time.sleep(0.3)
    clic(w, "btn-subtitulos")
    ok(esperar(w, "document.getElementById('dlg-subtitulos').open", 10), "Subtítulos se abre")
    time.sleep(1)
    ok(js(w, LINEA)["oculta"] is True, "sin la línea del modelo ni su botón")
    w.evaluate_js("document.getElementById('dlg-subtitulos').close()")
    clic(w, "btn-acerca")
    ok(esperar(w, "document.getElementById('dlg-acerca').open", 10) and (time.sleep(1) or js(w, "document.getElementById('ac-bajar').hidden")),
       "ni «Bajar funciones de IA…» en «Acerca de»")
    errores = js(w, "window.__errores || []")
    ok(not errores, "sin errores de JavaScript", errores)


def main():
    de_verdad = dict(componentes.CATALOGO)
    ia_de_verdad = dict(componentes.IA)
    componentes.IA.clear()
    componentes.IA.update({"caras": ("Caras", "Tapar o difuminar caras", "YuNet", [("https://ejemplo.org/yunet.onnx", "face_detection_yunet_2023mar.onnx",
                                                                                      len(CARAS), hashlib.sha256(CARAS).hexdigest())])})
    componentes.CATALOGO.clear()
    componentes.CATALOGO.update({"small": ("ggml-small.bin", len(MODELO), SUMA), "turbo-q5": ("ggml-large-v3-turbo-q5_0.bin", len(MODELO), SUMA)})
    de_la_app = os.path.join(carpeta_programas(), "whisper-modelos")
    os.makedirs(de_la_app)
    with open(os.path.join(de_la_app, "ggml-base.bin"), "wb") as f:
        f.write(b"base")
    os.environ["MOVIOLA_ANDROID"] = "1"
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1280, height=860)
        webview.start(correr, webview.windows[0])
    finally:
        os.environ.pop("MOVIOLA_ANDROID", None)
        componentes.abrir = componentes._abrir
        componentes.CATALOGO.clear()
        componentes.CATALOGO.update(de_verdad)
        componentes.IA.clear()
        componentes.IA.update(ia_de_verdad)
        onnx.puente = None
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
