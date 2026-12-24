# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El modo Fotos en la ventana REAL: el conmutador Video | Fotos, el marco, abrir una foto, volver al video sin perder nada, y volver a Fotos.

Uso:  python -I pruebas/prueba_fotos_app.py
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
TMP = tempfile.mkdtemp(prefix="prueba-fotos-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")
os.environ["AEROGRAFO_DATOS"] = os.path.join(TMP, "aero")

import webview  # noqa: E402
if os.name != "nt":
    os.environ.setdefault("MOVIOLA_PRUEBA_EVAL", "1")      # Linux: evaluate_js usa eval() y la CSP lo frena

import app  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def js(w, expresion):
    r = w.evaluate_js("JSON.stringify((() => { return " + expresion + "; })())")
    return json.loads(r) if r else None


def esperar(w, condicion, tiempo=30.0, paso=0.25):
    t0 = time.time()
    while time.time() - t0 < tiempo:
        try:
            if js(w, condicion):
                return True
        except Exception:
            pass
        time.sleep(paso)
    return False


MARCO = "document.getElementById('modo-fotos')"


def correr(w, api):
    try:
        _correr(w, api)
    except Exception as e:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones", repr(e))
    finally:
        w.destroy()


def _correr(w, api):
    time.sleep(3)
    print("=== 1. al abrir, Video y sin marco ===")
    ok(api.hay_modo_fotos() == {'hay': True} and esperar(w, "!document.getElementById('modos').hidden && !document.getElementById('btn-editar-foto').hidden"),
       "esta copia trae Fotos: se ven el conmutador y «Editar una foto»")
    ok(js(w, "document.getElementById('modo-video').getAttribute('aria-pressed') === 'true' && document.getElementById('modo-fotos') === null"),
       "arranca en Video y el marco todavía no existe (no se carga Fotos si no se usa)")
    ok(js(w, "!!document.getElementById('btn-editar-foto')"), "la bienvenida tiene «Editar una foto»")
    w.evaluate_js("window.__teclas = 0; window.addEventListener('keydown', () => { window.__teclas++; })")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'x', bubbles: true}))")
    ok(js(w, "window.__teclas") == 1, "en Video las teclas llegan a la página")

    print("=== 2. entrar a Fotos ===")
    w.evaluate_js("document.getElementById('btn-editar-foto').click()")
    ok(esperar(w, MARCO + " && !" + MARCO + ".hidden && document.body.classList.contains('modo-fotos')"), "«Editar una foto» entra a Fotos y crea el marco")
    ok(esperar(w, MARCO + ".contentDocument && " + MARCO + ".contentDocument.title === 'Aerografo' && !!" + MARCO + ".contentWindow.subir"),
       "el marco carga la página de Fotos en esta ventana (mismo servidor)")
    caja = js(w, "(() => { const r = " + MARCO + ".getBoundingClientRect(); const b = document.getElementById('barra').getBoundingClientRect(); "
                 "return {top: Math.round(r.top), barra: Math.round(b.bottom), ancho: Math.round(r.width), iw: window.innerWidth, ih: window.innerHeight, alto: Math.round(r.height)}; })()")
    ok(abs(caja["top"] - caja["barra"]) <= 2 and caja["ancho"] >= caja["iw"] - 2 and caja["top"] + caja["alto"] <= caja["ih"] + 2, "el marco ocupa lo que queda debajo de la barra", str(caja))
    ok(js(w, "document.getElementById('espacio').offsetParent === null"), "el espacio del video no se ve (pero sigue ahí)")
    ok(js(w, "document.getElementById('modo-fotos-btn').getAttribute('aria-pressed') === 'true' && document.getElementById('modo-video').getAttribute('aria-pressed') === 'false'"),
       "el conmutador marca Fotos")
    w.evaluate_js("window.__teclas = 0")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'x', bubbles: true}))")
    ok(js(w, "window.__teclas") == 0, "con Fotos a la vista, los atajos del video no actúan")

    print("=== 3. abrir una foto adentro ===")
    w.evaluate_js("""(async () => {
        const c = document.createElement('canvas'); c.width = 160; c.height = 100; const x = c.getContext('2d');
        x.fillStyle = '#c85a3c'; x.fillRect(0, 0, 160, 100); x.fillStyle = '#3c78c8'; x.fillRect(40, 20, 60, 50);
        const blob = await new Promise(r => c.toBlob(r, 'image/png'));
        const f = %s.contentWindow;
        window.__subida = f.subir(new f.File([blob], 'prueba.png', {type: 'image/png'}));
    })()""" % MARCO)
    ok(esperar(w, "(() => { const d = " + MARCO + ".contentDocument; return !!d && !d.getElementById('lienzo').hidden && d.getElementById('foto').naturalWidth > 0; })()"),
       "la foto se abre en Fotos y se ve")

    print("=== 3b. una sola barra ===")
    D = MARCO + ".contentDocument"
    ok(js(w, D + ".documentElement.classList.contains('dentro') && " + D + ".querySelector('.marca').offsetParent === null && "
             + D + ".querySelector('.barra__der').offsetParent === null"), "con ?dentro=1 Fotos esconde su marca, «Abrir foto…» y «Exportar…»")
    ok(js(w, D + ".getElementById('b-deshacer').offsetParent !== null && " + D + ".getElementById('b-antes').offsetParent !== null"),
       "y deja solo la tira con Deshacer, Rehacer, Ver original y Restablecer")
    ok(esperar(w, "document.getElementById('nombre-archivo').textContent === 'prueba' && !document.getElementById('btn-exportar').disabled"),
       "la barra de Moviola muestra el nombre de la foto y habilita «Exportar…»")
    ok(js(w, "['btn-guardar', 'btn-guardar-como', 'btn-ir-inicio', 'btn-presets'].every((i) => document.getElementById(i).offsetParent === null) && document.querySelector('#barra .acel').offsetParent === null"),
       "se esconde lo del video: guardar, aceleración y presets")
    ok(js(w, "['btn-abrir-barra', 'btn-exportar', 'btn-acerca', 'modos'].every((i) => document.getElementById(i).offsetParent !== null)"),
       "quedan: conmutador, «Abrir…», «Exportar…» y «Acerca de»")
    ok(js(w, "getComputedStyle(" + D + ".body).backgroundColor === getComputedStyle(document.body).backgroundColor"), "Fotos y Moviola tienen el mismo fondo")
    w.evaluate_js("document.getElementById('btn-exportar').click()")
    ok(esperar(w, D + ".getElementById('d-exportar').open"), "«Exportar…» de la barra abre la exportación de la foto")
    w.evaluate_js(D + ".getElementById('d-exportar').close()")

    print("=== 4. volver al video no pierde nada ===")
    w.evaluate_js("document.getElementById('modo-video').click()")
    ok(esperar(w, MARCO + ".hidden && !document.body.classList.contains('modo-fotos')"), "«Video» oculta el marco y vuelve el espacio del video")
    ok(js(w, "document.getElementById('nombre-archivo').textContent === 'Ningún video abierto' && document.getElementById('btn-exportar').disabled"),
       "la barra vuelve a lo del video (nombre y «Exportar…» como estaban)")
    ok(js(w, "document.getElementById('espacio').offsetParent !== null"), "el espacio del video se ve otra vez")
    w.evaluate_js("document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'x', bubbles: true}))")
    ok(js(w, "window.__teclas") == 1, "y las teclas vuelven a llegarle")
    w.evaluate_js("document.getElementById('modo-fotos-btn').click()")
    ok(esperar(w, "!" + MARCO + ".hidden"), "«Fotos» muestra el marco otra vez")
    ok(js(w, "(() => { const d = " + MARCO + ".contentDocument; return !d.getElementById('lienzo').hidden && d.getElementById('foto').naturalWidth > 0; })()"),
       "la foto sigue abierta: el marco no se recargó")
    ok(js(w, "document.querySelectorAll('iframe#modo-fotos').length") == 1, "hay un solo marco")

    print("=== 5. un solo «Abrir…»: elige el modo por el archivo ===")
    import subprocess
    from PIL import Image
    from motor import herramienta
    foto = os.path.join(TMP, "montana.png")
    Image.new("RGB", (200, 120), (30, 120, 200)).save(foto)
    video = os.path.join(TMP, "clip.mp4")
    subprocess.run([herramienta("ffmpeg"), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=25:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", video], check=True)
    w.evaluate_js("document.getElementById('modo-video').click()")
    time.sleep(0.5)
    w.evaluate_js("abrir(%s)" % json.dumps(foto))
    ok(esperar(w, "document.body.classList.contains('modo-fotos') && document.getElementById('nombre-archivo').textContent === 'montana'"),
       "abrir una foto sola pasa a Fotos y la abre ahí (no arma un video)")
    ok(esperar(w, MARCO + ".contentDocument.getElementById('foto').naturalWidth > 0 && !" + MARCO + ".contentDocument.getElementById('lienzo').hidden"), "la foto se ve en el marco")
    ok(api.video is None, "el video no se tocó")
    ok(api.motivo_para_no_cerrar() is None, "recién abierta: cerrar no pregunta nada")
    w.evaluate_js(MARCO + ".contentWindow.fetch('api/cambiar', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({aj: {exposicion: 0.4}})})")
    ok(esperar(w, "true") and any(time.sleep(0.2) or api.motivo_para_no_cerrar() for _ in range(10)) and "sin exportar" in api.motivo_para_no_cerrar(),
       "con la foto cambiada, cerrar avisa de la foto sin exportar", str(api.motivo_para_no_cerrar()))
    w.evaluate_js("abrir(%s)" % json.dumps(video))
    ok(esperar(w, "!document.body.classList.contains('modo-fotos') && S.fidPrincipal != null", 40), "abrir un video vuelve a Video y lo abre")
    ok(api.video is not None, "el video quedó abierto")

    print("=== 6. ida y vuelta: video -> Fotos -> video ===")
    ok(esperar(w, "!document.getElementById('btn-cuadro-fotos').hidden", 10), "con un video abierto aparece «Editar en Fotos»")
    r = api.cuadro_a_fotos(5)
    im = Image.open(r["ruta"])
    ok(not r.get("error") and im.size == (320, 180) and im.format == "PNG" and "clip-cuadro-5" in r["ruta"],
       "cuadro_a_fotos entrega el cuadro entero en PNG", str(r.get("error") or (im.size, im.format, r["ruta"])))
    # la foto de antes (montana) quedó con un cambio sin exportar: abrir otra pregunta, y «Cancelar» la deja como estaba
    DLG = MARCO + ".contentDocument.getElementById('d-descartar')"
    w.evaluate_js("document.getElementById('btn-cuadro-fotos').click()")
    ok(esperar(w, DLG + ".open", 20), "con una foto sin exportar, abrir otra pregunta antes")
    w.evaluate_js(DLG + ".querySelector('button[value=\"\"]').click()")
    time.sleep(1.0)
    ok(js(w, "document.getElementById('nombre-archivo').textContent") == "montana", "«Cancelar» deja la foto como estaba")
    w.evaluate_js("document.getElementById('modo-video').click()")
    ok(esperar(w, "!document.getElementById('btn-cuadro-fotos').hidden", 10), "de vuelta en Video")
    w.evaluate_js("document.getElementById('btn-cuadro-fotos').click()")
    ok(esperar(w, DLG + ".open", 20), "vuelve a preguntar")
    w.evaluate_js(DLG + ".querySelector('button[value=abrir]').click()")
    ok(esperar(w, "document.body.classList.contains('modo-fotos') && document.getElementById('nombre-archivo').textContent === 'clip-cuadro-0'", 20),
       # fallo una vez en Windows (24/12/2026), en la suite completa, y sola no: si vuelve a pasar, esto dice en que paso se quedo
       "«Editar en Fotos» abre en Fotos el cuadro que se ve", str(js(w, "[document.getElementById('nombre-archivo').textContent, document.body.className, "
       + DLG + ".open, " + DLG + ".returnValue, " + MARCO + ".contentDocument.getElementById('aviso').textContent, "
       + MARCO + ".contentDocument.getElementById('cargando').hidden, document.getElementById('avisos').textContent]")))
    ok(api.fotos_app.estado.proyecto.original.size == (320, 180), "a tamaño completo")
    ok(esperar(w, "document.getElementById('btn-usar-en-video').offsetParent !== null && !document.getElementById('btn-usar-en-video').disabled", 10),
       "en Fotos aparece «Usar en el video»")
    clips_antes = len(api.proyecto.pista("V1")["clips"])
    w.evaluate_js("document.getElementById('btn-usar-en-video').click()")
    ok(esperar(w, "!document.body.classList.contains('modo-fotos') && S.proy.pistas[0].clips.length === %d" % (clips_antes + 1), 30),
       "«Usar en el video» exporta la foto, la pone como clip al final y vuelve a Video")
    exportada = [f for f in os.listdir(TMP) if f.startswith("clip-cuadro-0-v")]
    ok(len(exportada) == 1 and exportada[0].endswith(".jpg"), "la exportó a la carpeta del video, sin pisar nada", str(exportada))
    ok(api.motivo_para_no_cerrar() is None or "foto" not in api.motivo_para_no_cerrar(), "y la foto ya no cuenta como «sin exportar»")
    ok(esperar(w, "(() => { const f = fidDe(S.cuadro) || S.fidPrincipal; const x = S.proy.fuentes[f]; return !!(x && x.foto); })()", 10),
       "el cursor quedó sobre el clip de la foto")
    w.evaluate_js("document.getElementById('btn-cuadro-fotos').click()")
    ok(esperar(w, "document.body.classList.contains('modo-fotos') && document.getElementById('nombre-archivo').textContent === 'clip-cuadro-0-v1'", 20),
       "en un clip que es una foto, «Editar en Fotos» abre la foto original", js(w, "document.getElementById('nombre-archivo').textContent"))

    # lo que flota sobre el video no queda encima de Fotos, y al volver está como estaba
    FLOTAN = "['panel-texto', 'dlg-medidores', 'panel-acel'].map(i => getComputedStyle(document.getElementById(i)).display)"
    w.evaluate_js("document.getElementById('modo-video').click()")
    w.evaluate_js("document.getElementById('panel-texto').hidden = false; document.getElementById('dlg-medidores').show(); document.getElementById('panel-acel').hidden = false")
    w.evaluate_js("document.getElementById('modo-fotos-btn').click()")
    ok(js(w, FLOTAN) == ["none"] * 3, "en Fotos no se ven «Por texto», los medidores ni el menú de la placa", str(js(w, FLOTAN)))
    w.evaluate_js("document.getElementById('modo-video').click()")
    ok("none" not in js(w, FLOTAN)[:2], "al volver a Video siguen ahí (el menú de la placa se cierra solo al hacer clic afuera)", str(js(w, FLOTAN)))
    w.evaluate_js("document.getElementById('panel-texto').hidden = true; document.getElementById('dlg-medidores').close(); document.getElementById('panel-acel').hidden = true")
    w.evaluate_js("document.getElementById('modo-fotos-btn').click()")

    print("=== 7. una sola carpeta de exportación ===")
    w.evaluate_js("CarpetaExport.poner(%s)" % json.dumps(os.path.join(TMP, "salidas")))
    w.evaluate_js(MARCO + ".contentWindow.Fotos.exportar()")
    ok(esperar(w, MARCO + ".contentDocument.getElementById('x-carpeta').value === %s" % json.dumps(os.path.join(TMP, "salidas")), 10),
       "Fotos propone la última carpeta de exportación de Moviola")
    w.evaluate_js(MARCO + ".contentDocument.getElementById('d-exportar').close()")

    print("=== 8. errores ===")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")


def main():
    try:
        os.remove(os.path.join(RAIZ, "ultimo-error.log"))
    except OSError:
        pass
    api = app.API()
    api.cache = os.path.join(TMP, "cache")
    srv = app.crear_servidor(api)
    try:
        webview.create_window("prueba", srv.url_inicio(), width=1400, height=900)
        webview.start(correr, (webview.windows[0], api))
    finally:
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
