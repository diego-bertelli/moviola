# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""«Android simulado»: Moviola levantada como la levanta la app de Android, en una PC.

Uso:  python -I pruebas/prueba_android_simulado.py

No reemplaza probar en un teléfono: comprueba, antes de tener el APK, que el programa no necesita nada de lo que en
Android no existe. Un proceso aparte arranca con android/python/arranque.py y con:
  - PyAV, pywebview, tkinter, GTK (gi), pythonnet, onnxruntime y ctranslate2 BLOQUEADOS: importarlos da error;
  - el PATH vacío: ffmpeg y ffprobe solo están donde lo dice el arranque, con nombre de biblioteca (libffmpeg.so);
  - MOVIOLA_ANDROID=1: los datos van a la carpeta de la app, no al lado del programa.
Y hace por HTTP lo mismo que haría el WebView: pide la página, abre un video, pide cuadros, borra un tramo, exporta,
elige un archivo con el selector de la página, abre un audio, mira «Acerca de» y cierra. Después se revisa el archivo exportado y dónde quedó escrito cada cosa.
También corre, contra ese teléfono simulado, el caso de un video encima de otro de la prueba del emulador (android/probar_emulador.py).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)

FALLAS = []
PROHIBIDOS = ("av", "webview", "tkinter", "_tkinter", "gi", "clr", "pythonnet", "onnxruntime", "ctranslate2")


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + detalle if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


HIJO = r'''
import http.client, importlib.abc, json, os, sys, time, traceback
raiz, datos, cache, libs, src, audio, destino = sys.argv[1:8]
PROHIBIDOS = tuple(sys.argv[8].split(","))
sal = {"pasos": {}}

class Bloqueo(importlib.abc.MetaPathFinder):
    def find_spec(self, nombre, ruta, destino=None):
        if nombre.split(".")[0] in PROHIBIDOS:
            raise ImportError("en Android no existe «%s»" % nombre)
sys.meta_path.insert(0, Bloqueo())

def paso(nombre, valor):
    sal["pasos"][nombre] = valor

try:
    sys.path.insert(0, os.path.join(raiz, "android", "python"))
    import arranque
    programas = {"ffmpeg": os.path.join(libs, "libffmpeg.so"), "ffprobe": os.path.join(libs, "libffprobe.so")}
    if os.path.isfile(os.path.join(libs, "libdeep-filter.so")):          # si en esta PC hay un deep-filter: como lo pasa la app
        programas["deep-filter"] = os.path.join(libs, "libdeep-filter.so")
    url = arranque.iniciar(datos, cache, programas,
                           [["Videos", destino], ["No existe", os.path.join(destino, "no")], ["Imágenes", os.path.join(destino, "Pictures")]],
                           None, "nl-NL,de-DE,en-US")
    paso("url", url.startswith("http://127.0.0.1:") and url.endswith("/index.html"))
    paso("iniciar_dos_veces", arranque.iniciar(datos, cache, {}) == url)
    puerto = int(url.split(":")[2].split("/")[0]); token = url.split("/")[3]

    def pedir(metodo, ruta, cuerpo=None):
        c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=120)
        c.putrequest(metodo, "/%s/%s" % (token, ruta), skip_host=True)
        c.putheader("Host", "127.0.0.1:%d" % puerto)
        if cuerpo is not None:
            c.putheader("Content-Type", "application/json"); c.putheader("Content-Length", str(len(cuerpo)))
        c.endheaders(cuerpo)
        r = c.getresponse(); d = r.read(); c.close()
        return r.status, dict(r.getheaders()), d

    def llamar(nombre, *args):
        s, _, d = pedir("POST", "api/" + nombre, json.dumps(list(args)).encode())
        return json.loads(d) if d[:1] in b"{[" else {"error": "HTTP %d %r" % (s, d[:80])}

    s, cab, d = pedir("GET", "index.html")
    paso("pagina", s == 200 and b"<html" in d.lower() and "script-src 'self'" in (cab.get("Content-Security-Policy") or ""))
    paso("idioma", [('"idioma": "%s"' % x).encode() in pedir("GET", "idioma.js")[2] for x in ("de", "es-AR")])
    paso("estaticos", [pedir("GET", x)[0] for x in ("app.js", "estilo.css", "idioma.js", "linea-tiempo.js")])
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=10); c.request("GET", "/llave-falsa/index.html"); paso("llave_falsa", c.getresponse().status); c.close()
    paso("latido", llamar("latido"))

    # «Abrir» sin selector del sistema: el pedido queda para la página, que elige el video
    import threading
    caja = {}
    h = threading.Thread(target=lambda: caja.update(r=llamar("elegir_archivo")), daemon=True); h.start()
    e = llamar("selector_esperar")
    pedido = e.get("pedido") or {}
    lista = llamar("selector_listar", destino)
    paso("selector", [e.get("activo"), pedido.get("modo"), sorted(x["nombre"] for x in lista.get("entradas", [])), [x["nombre"] for x in lista.get("raices", [])]])
    paso("selector_afuera", ["error" in llamar("selector_listar", datos), "error" in llamar("selector_responder", pedido.get("id"), os.path.join(libs, "libffmpeg.so"))])
    m = llamar("selector_miniatura", src)
    paso("miniatura", [str(m.get("imagen", ""))[:27], m.get("origen"), "error" in llamar("selector_miniatura", os.path.join(libs, "libffmpeg.so")),
                       llamar("selector_miniatura", os.path.join(destino, "voz.mp3"))])
    import arranque as _arranque
    _arranque.traido("no hay nadie esperando")                       # no tiene que fallar
    paso("traer", [llamar("selector_listar", destino).get("traer"), llamar("selector_traer")])
    llamar("selector_responder", pedido.get("id"), src); h.join(20)
    paso("selector_elegido", caja.get("r"))
    r = llamar("abrir", (caja.get("r") or {}).get("ruta") or src)
    paso("abrir", r.get("error") or "ok")
    info = r.get("info") or r
    paso("info", {k: info.get(k) for k in ("ancho", "alto", "total_cuadros", "decodifica_con")})
    cuadros = [pedir("GET", "frame?n=%d&w=320" % n) for n in (0, 37, 99)]
    paso("cuadros", [[s, d[:3] == b"\xff\xd8\xff", len(d) > 1500] for s, _, d in cuadros])
    paso("cuadros_distintos", len({d for _, _, d in cuadros}) == 3)
    paso("borrar", llamar("editar_borrar_rango", 1.0, 2.0).get("error") or "ok")
    o = llamar("exportar_opciones")
    paso("opciones", [o.get("tiene_video"), o.get("tiene_audio"), round(o.get("duracion") or 0, 2)])
    paso("iniciar_export", llamar("exportar_iniciar", {"formato": "original", "normalizar": False, "carpeta": destino, "nombre": "android"}))
    visto_ocupada = False
    t0 = time.time(); e = {}
    while time.time() - t0 < 240:
        e = llamar("exportar_estado")
        visto_ocupada = visto_ocupada or arranque.ocupada()
        if e.get("estado") in ("listo", "error", "cancelado"):
            break
        time.sleep(0.1)
    paso("export", [e.get("estado"), e.get("error"), e.get("archivo"), e.get("dimensiones"), e.get("respaldo")])
    paso("ocupada", [visto_ocupada, arranque.ocupada()])
    r = llamar("exportar_iniciar", {"formato": "mp3", "normalizar": True, "carpeta": destino, "nombre": "android"})
    t0 = time.time()
    while time.time() - t0 < 120:
        e = llamar("exportar_estado")
        if e.get("estado") in ("listo", "error", "cancelado"):
            break
        time.sleep(0.1)
    paso("export_audio", [e.get("estado"), e.get("error"), e.get("archivo")])
    r = llamar("abrir", audio)
    paso("abrir_audio", r.get("error") or bool((r.get("info") or r).get("solo_audio")))
    a = llamar("acerca_de")
    paso("acerca", a.get("error") or sorted(a.keys())[:4])

    # el modo Fotos en el teléfono: montado, avisa que es Android, exporta a «Imágenes», dice que la IA no está y abre por ruta
    from PIL import Image as _Im
    foto = os.path.join(destino, "foto.png"); _Im.new("RGB", (64, 48), (200, 90, 60)).save(foto)
    def fotos(op, cuerpo):
        s, _, d = pedir("POST", "aerografo/api/" + op, json.dumps(cuerpo).encode())
        return json.loads(d)
    paso("fotos_hay", [llamar("hay_modo_fotos"), pedir("GET", "aerografo/?dentro=1")[0]])
    est = fotos("estado", {})
    ab = fotos("abrir_ruta", {"ruta": foto})
    inf = ab.get("proyecto") or {}
    paso("fotos", [est.get("android"), est.get("salida"), ab.get("ok"), inf.get("falta_borrar"), inf.get("falta_ampliar")])
    from motor import limpiar_voz
    paso("deep_filter", [limpiar_voz.buscar(), limpiar_voz.falta()])
    ex = fotos("exportar", {"carpeta": est.get("salida"), "formato": "jpg", "calidad": 90})
    paso("fotos_export", [ex.get("ok"), ex.get("error"), bool(ex.get("ruta")) and os.path.isfile(ex["ruta"])])
    paso("fotos_modulos", sorted(m for m in sys.modules if m.split(".")[0] in ("onnxruntime", "tkinter")))
    paso("modulos_prohibidos", sorted(m for m in sys.modules if m.split(".")[0] in PROHIBIDOS))
    from motor import cuadros, herramienta, es_android, es_copia_repartida
    paso("motor", [cuadros.HAY_PYAV, cuadros.Video.__module__, os.path.basename(herramienta("ffmpeg")), os.path.basename(herramienta("ffprobe")), es_android()])
    import api.base as base
    import tempfile
    paso("datos", [base.DATOS, tempfile.gettempdir()])

    # un video encima de otro: el MISMO caso que corre en el emulador (android/probar_emulador.py), contra este teléfono simulado.
    # Ahí los archivos van y vienen con adb; acá se copian a la carpeta «Videos» y desde ella.
    import contextlib, io, shutil
    sys.path.insert(0, os.path.join(raiz, "android"))
    import probar_emulador
    def subir(local, nombre):
        shutil.copyfile(local, os.path.join(destino, nombre))
        return os.path.join(destino, nombre)
    def traer(remoto, local):
        try:
            shutil.copyfile(remoto, local)
            return True
        except OSError:
            return False
    dicho = io.StringIO()
    with contextlib.redirect_stdout(dicho):
        probar_emulador.dos_pistas(llamar, subir, traer, programas["ffmpeg"], tempfile.mkdtemp(prefix="dos-pistas-"), destino)
    paso("dos_pistas", [list(probar_emulador.fallas), dicho.getvalue().splitlines()])
    paso("modulos_prohibidos_al_final", sorted(m for m in sys.modules if m.split(".")[0] in PROHIBIDOS))
    arranque.cerrar()
    try:
        pedir("GET", "index.html"); paso("cerrado", False)
    except OSError:
        paso("cerrado", True)
except Exception as e:
    sal["excepcion"] = traceback.format_exc()[-1500:]
print("\n" + json.dumps(sal)); sys.stdout.flush(); os._exit(0)
'''


def main():
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        from motor import herramienta
        ffmpeg, ffprobe = herramienta("ffmpeg"), herramienta("ffprobe")
    t = tempfile.mkdtemp(prefix="prueba-android-")
    p = lambda *n: os.path.join(t, *n)   # noqa: E731
    for carpeta in ("app-datos", "app-cache", "lib", "path-vacio", "Movies"):
        os.makedirs(p(carpeta))
    # como en el APK: los programas van con nombre de biblioteca, en una sola carpeta
    shutil.copy2(ffmpeg, p("lib", "libffmpeg.so"))
    shutil.copy2(ffprobe, p("lib", "libffprobe.so"))
    from motor import limpiar_voz
    deep_filter = limpiar_voz.buscar()                            # el de esta PC, si está: como si viniera en el APK
    hecho = subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=4", "-f", "lavfi", "-i", "sine=f=440:d=4",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-bf", "2", "-c:a", "aac", "-shortest", p("Movies", "video.mp4")]).returncode == 0
    hecho = hecho and subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=330:d=3", "-c:a", "libmp3lame", p("Movies", "voz.mp3")]).returncode == 0
    ok(hecho, "armar el video y el audio de prueba")
    antes = set(os.listdir(RAIZ))

    entorno = {"PATH": p("path-vacio"), "MOVIOLA_ANDROID": "1", "EDITOR_SIN_GPU": "1", "LANG": "C.UTF-8", "HOME": p("no-es-esta")}
    if sys.platform == "win32":                                  # sin SystemRoot, Windows no puede abrir un socket (WinError 10106)
        entorno["SystemRoot"] = os.environ.get("SystemRoot", "C:\\Windows")
        # Windows no lee HOME ni XDG_*, que es lo que fija arranque.iniciar: busca LOCALAPPDATA y USERPROFILE. Sin ellos, motor.carpeta_datos_usuario()
        # devolvia «~\\Moviola» y la prueba escribia una carpeta llamada «~» dentro del repositorio. Se las damos como las tendria el telefono.
        entorno["LOCALAPPDATA"] = p("app-datos", "datos")
        entorno["USERPROFILE"] = p("no-es-esta")
    if deep_filter:
        shutil.copy2(deep_filter, p("lib", "libdeep-filter.so"))
    r = subprocess.run([sys.executable, "-I", "-B", "-c", HIJO, RAIZ, p("app-datos"), p("app-cache"), p("lib"), p("Movies", "video.mp4"),
                        p("Movies", "voz.mp3"), p("Movies"), ",".join(PROHIBIDOS)], capture_output=True, text=True, env=entorno, timeout=600)
    try:
        sal = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        sal = {"pasos": {}, "excepcion": (r.stderr or r.stdout)[-1500:]}
    ps = sal["pasos"]
    if sal.get("excepcion"):
        print(sal["excepcion"])
    ok(not sal.get("excepcion"), "el recorrido completo no levantó ninguna excepción")

    print("=== arranca sin ventana ===")
    ok(ps.get("url") is True, "arranque.iniciar devuelve la dirección para el WebView (127.0.0.1, con la llave)")
    if deep_filter:
        ok(ps.get("deep_filter") == [p("lib", "libdeep-filter.so"), None], "limpiar la voz usa el deep-filter que trae la app (libdeep-filter.so)",
           str(ps.get("deep_filter")))
    else:
        ok((ps.get("deep_filter") or [1])[0] is None and "Todavía no viene" in str((ps.get("deep_filter") or ["", ""])[1]),
           "sin deep-filter en la app, limpiar la voz dice que todavía no viene", str(ps.get("deep_filter")))
    ok(ps.get("iniciar_dos_veces") is True, "llamarlo de nuevo devuelve la misma (no levanta otro servidor)")
    ok(ps.get("pagina") is True and ps.get("estaticos") == [200, 200, 200, 200], "sirve la página con su política de seguridad, y sus archivos", str(ps.get("estaticos")))
    ok(ps.get("idioma") == [True, False], "arranca en el idioma del telefono: con holandes, aleman e ingles, en aleman (el primero que Moviola tiene)", str(ps.get("idioma")))
    ok(ps.get("llave_falsa") == 404 and ps.get("latido") == {"ok": True}, "sin la llave no entrega nada; con la llave, responde", str(ps.get("llave_falsa")))

    print("=== elegir un archivo sin selector del sistema ===")
    ok(ps.get("selector") == [True, "uno", ["video.mp4", "voz.mp3"], ["Videos"]], "«Abrir» deja el pedido para la página, que ve la carpeta del teléfono", str(ps.get("selector")))
    ok(ps.get("selector_afuera") == [True, True], "ni la carpeta de datos de la app ni sus programas se pueden recorrer o elegir", str(ps.get("selector_afuera")))
    ok(ps.get("selector_elegido") == {"ruta": os.path.realpath(p("Movies", "video.mp4"))}, "y «Abrir» recibe el archivo elegido (sin tkinter)", str(ps.get("selector_elegido")))
    ok(ps.get("miniatura") == ["data:image/jpeg;base64,/9j/", "motor", True, {"sin": True, "duracion": 3.0}],
       "el selector entrega la miniatura del video (sin Java, la arma el FFmpeg de la app), no la de un programa de la app, y de un audio sin tapa dice que no hay imagen pero cuánto dura", str(ps.get("miniatura")))

    ok(ps.get("traer") == [True, {"error": "No pude abrir el selector del teléfono."}],
       "en el teléfono se ofrece «Buscar en otra app…»; acá no hay Java que abra el selector de Android, y lo dice sin quedarse esperando", str(ps.get("traer")))

    print("=== abrir, ver, editar y exportar ===")
    ok(ps.get("abrir") == "ok", "abre un video", str(ps.get("abrir")))
    ok(ps.get("info") == {"ancho": 640, "alto": 360, "total_cuadros": 100, "decodifica_con": "cpu"}, "con sus datos (640 x 360, 100 cuadros)", str(ps.get("info")))
    ok(ps.get("cuadros") == [[200, True, True]] * 3 and ps.get("cuadros_distintos") is True, "entrega tres cuadros (JPEG) y son distintos", str(ps.get("cuadros")))
    ok(ps.get("borrar") == "ok" and ps.get("opciones") == [True, True, 3.0], "borrar un segundo: quedan 3 s con video y audio", str(ps.get("opciones")))
    e = ps.get("export") or [None] * 5
    ok(ps.get("iniciar_export") == {"ok": True} and e[0] == "listo", "exporta el video", str(e[:2]))
    ok(e[4] is False and e[3] == [640, 360], "640 x 360, sin haber tenido que reintentar", str(e[3:]))
    ok(ps.get("ocupada") == [True, False], "arranque.ocupada(): verdadero mientras exporta, falso después", str(ps.get("ocupada")))
    if e[2] and os.path.isfile(e[2]):
        d = json.loads(subprocess.run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", e[2]], capture_output=True, text=True).stdout or "{}")
        tipos = sorted(f.get("codec_type") for f in d.get("streams", []))
        dur = float((d.get("format") or {}).get("duration") or 0)
        ok(tipos == ["audio", "video"] and abs(dur - 3.0) < 0.15 and os.path.dirname(e[2]) == p("Movies"),
           "el archivo exportado tiene video y audio, dura 3 s y quedó en la carpeta pedida", "%s %.2f" % (tipos, dur))
    else:
        ok(False, "el archivo exportado existe", str(e[2]))
    ea = ps.get("export_audio") or [None] * 3
    ok(ea[0] == "listo" and str(ea[2]).endswith(".mp3") and os.path.isfile(str(ea[2])), "exporta solo el audio (mp3, normalizado)", str(ea[:2]))
    ok(ps.get("abrir_audio") is True, "abre un archivo de audio", str(ps.get("abrir_audio")))
    ok(isinstance(ps.get("acerca"), list), "«Acerca de» responde", str(ps.get("acerca")))
    ok(ps.get("fotos_hay") == [{"hay": True}, 200], "el modo Fotos está montado", str(ps.get("fotos_hay")))
    f = ps.get("fotos") or [None] * 5
    ok(f[0] is True and str(f[1]).endswith(os.path.join("Pictures", "Moviola")) and f[2] is True, "en el teléfono: se sabe que es Android, exporta a «Imágenes» y abre una foto por su ruta", str(f))
    ok(f[3] == f[4] and "teléfono" in str(f[3]), "lo que necesita IA dice que en el teléfono todavía no está (no pide instalar nada)", str(f[3:]))
    ok((ps.get("fotos_export") or [None])[0] is True and ps["fotos_export"][2] is True, "exporta la foto", str(ps.get("fotos_export")))
    ok(ps.get("fotos_modulos") == [], "Fotos anda sin ONNX Runtime ni tkinter (rawpy y pillow-heif no están en el APK; en esta PC sí)", str(ps.get("fotos_modulos")))

    print("=== un video encima de otro: el caso de la prueba del emulador (android/probar_emulador.py), acá ===")
    dp = ps.get("dos_pistas") or [["no corrió"], []]
    for linea in dp[1][1:]:
        print("  " + linea)
    ok(dp[0] == [] and sum(1 for linea in dp[1] if linea.strip().startswith("OK")) >= 15,
       "pasa entero: dos pistas en el teléfono, el recuadro quieto y el animado, exportados y mirados punto por punto", str(dp[0])[:300])

    print("=== sin nada de lo que en Android no existe ===")
    ok(ps.get("modulos_prohibidos") == [] and ps.get("modulos_prohibidos_al_final") == [], "no se cargó PyAV, pywebview, tkinter, GTK, onnxruntime ni ctranslate2",
       str([ps.get("modulos_prohibidos"), ps.get("modulos_prohibidos_al_final")]))
    m = ps.get("motor") or [None] * 5
    ok(m[0] is False and m[1] == "motor.video_cli", "los cuadros los leyó el motor sin PyAV", str(m[:2]))
    ok(m[2:4] == ["libffmpeg.so", "libffprobe.so"], "ffmpeg y ffprobe: los de la app, con nombre de biblioteca (el PATH estaba vacío)", str(m[2:4]))

    print("=== dónde escribe ===")
    d = ps.get("datos") or ["", ""]
    ok(str(d[0]).startswith(p("app-datos")), "ajustes y registro: en la carpeta de datos de la app", str(d[0]))
    ok(str(d[1]).startswith(p("app-cache")), "los temporales: en la carpeta de caché de la app", str(d[1]))
    ok(set(os.listdir(RAIZ)) == antes, "nada nuevo al lado del programa", str(sorted(set(os.listdir(RAIZ)) - antes)))
    ok(not os.path.exists(p("no-es-esta")), "nada en la carpeta personal que había antes de arrancar")
    ok(ps.get("cerrado") is True, "arranque.cerrar() baja el servidor")
    resto = [x for x in os.listdir(p("app-cache", "tmp")) if x.startswith("moviola-")] if os.path.isdir(p("app-cache", "tmp")) else ["?"]
    ok(resto == [], "y no deja temporales de la sesión", str(resto))

    shutil.rmtree(t, ignore_errors=True)
    print()
    if FALLAS:
        print("FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS)))
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
