# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Prueba del APK en un emulador de Android (la corre .github/workflows/android.yml; hace falta `adb` con un emulador andando).

Uso:  python3 android/probar_emulador.py <apk>

Instala el APK de prueba (el «debug»), lo abre, lee la dirección de su servidor local (el APK de prueba la deja en un archivo que se lee
con `run-as`; el de verdad no), y desde esta PC hace por HTTP, a través de `adb forward`, lo que haría la página: abrir un video de
«Cámara», pedir un cuadro, borrar un tramo y exportar a «Videos». Después baja lo exportado y lo revisa con ffprobe.
El caso de un video encima de otro (`dos_pistas`) también lo corre pruebas/prueba_android_simulado.py, en una PC.
Sale con 0 si todo anduvo; si no, 1 (e imprime el registro de la app, también si se cortó a mitad de camino).
"""

import base64
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback

PAQUETE = "io.github.diegobertelli.moviola"
fallas = []


# Una foto HEIC de 64 x 48 (mitad roja, mitad verde), hecha con pillow-heif: para ver que el teléfono la decodifica para Fotos.
HEIC = ("AAAAHGZ0eXBoZWljAAAAAG1pZjFoZWljbWlhZgAAAX1tZXRhAAAAAAAAACFoZGxyAAAAAAAAAABwaWN0AAAAAAAAAAAAAAAAAAAAACJpbG9jAAAAAERAAAEA"
        "AQAAAAABoQABAAAAAAAAAG4AAAAjaWluZgAAAAAAAQAAABVpbmZlAgAAAAABAABodmMxAAAAAA5waXRtAAAAAAABAAAA/WlwcnAAAADdaXBjbwAAAHZodmND"
        "AQNwAAAAkAAAAAAAHvAA/P34+AAADwNgAAEAGEABDAH//wNwAAADAJAAAAMAAAMAHroCQGEAAQAqQgEBA3AAAAMAkAAAAwAAAwAeoCCBBZbq5Ka5uAhoMCAA"
        "AAMDIAAAAwAhYgABAAZEAcFzwIkAAAATY29scm5jbHgAAQANAAaAAAAAFGlzcGUAAAAAAAAAQAAAAEAAAAAoY2xhcAAAAEAAAAABAAAAMAAAAAEAAAAAAAAA"
        "Av////AAAAACAAAAEHBpeGkAAAAAAwgICAAAABhpcG1hAAAAAAAAAAEAAQWBAgMFhAAAAHZtZGF0AAAAaigBrwngOSMkv//40n//9/QeQ/YKWcE4/KFB84//"
        "/GCnURjWLKhaUu84FrrLaCrEY73gFHbP3hKLsz8Wuz5udMoxek1Y/DDH33Ut5C/TGijde7PGSC4ve73FWAcue8Z+HzebUSOwCdcjlbc=")


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + (("   " + str(detalle)) if detalle else ""), flush=True)
    if not cond:
        fallas.append(nombre)


def adb(*args, **kw):
    return subprocess.run(["adb", *args], capture_output=True, text=True, timeout=kw.pop("timeout", 120), **kw)


def _mostrar(titulo, sacar, limite):
    """Un dato del emulador para el registro. Si el emulador no contesta, se dice y se sigue con el próximo."""
    print("--- " + titulo + " ---", flush=True)
    try:
        print(sacar()[-limite:] or "(nada)", flush=True)
    except Exception as e:
        print("(no se pudo leer: %r)" % (e,), flush=True)


def memoria():
    """La memoria que le queda al emulador, en MB (None si no se pudo leer)."""
    try:
        for l in adb("shell", "cat", "/proc/meminfo").stdout.splitlines():
            if l.startswith("MemAvailable:"):
                return int(l.split()[1]) // 1024
    except Exception:
        pass
    return None


def terminar(codigo):
    if codigo:
        def renglones(texto, *palabras):
            return "\n".join(l for l in texto.splitlines() if any(p in l for p in palabras))
        print("\n--- registro de la app (logcat) ---", flush=True)
        # Lo primero: si la app sigue viva. Si no está, por qué: Android anota si la mató por falta de memoria o si se cayó sola.
        _mostrar("¿el emulador contesta?", lambda: adb("devices", timeout=30).stdout, 400)
        _mostrar("pid de la app", lambda: adb("shell", "pidof", PAQUETE, timeout=30).stdout.strip() or "(no está corriendo)", 200)
        _mostrar("memoria libre (MB)", lambda: str(memoria()), 100)
        _mostrar("procesos que terminaron", lambda: renglones(adb("logcat", "-b", "events", "-d").stdout, "am_proc_died", "am_kill", "am_crash", "am_low_memory", "killinfo"), 5000)
        _mostrar("falta de memoria", lambda: renglones(adb("logcat", "-b", "all", "-d").stdout, "lowmemorykiller", "lmkd", "OutOfMemory", "has died", "Fatal signal"), 5000)
        _mostrar("cómo terminó la app las últimas veces (Android 11 o posterior)", lambda: adb("shell", "dumpsys", "activity", "exit-info", PAQUETE).stdout, 3000)
        _mostrar("registro de la app (por etiqueta, todo el registro)",
                 lambda: adb("logcat", "-d", "-s", "Moviola", "python.stderr", "python.stdout", "AndroidRuntime", "Chaquopy", "DEBUG").stdout, 9000)
        _mostrar("archivos de la app", lambda: adb("shell", "run-as", PAQUETE, "ls", "-la", "files", "files/programa").stdout, 1500)
        _mostrar("servicio", lambda: renglones(adb("shell", "dumpsys", "activity", "services", PAQUETE).stdout, "MoviolaService", "isForeground"), 1500)
    sys.exit(codigo)


def _punto(ffmpeg, archivo, segundo, x, y):
    """El color (r, g, b) del punto (x, y) del cuadro que se ve en ese segundo del archivo; None si ahí ya no hay imagen."""
    p = subprocess.run([ffmpeg, "-v", "error", "-ss", "%.3f" % segundo, "-i", archivo, "-frames:v", "1", "-vf", "crop=2:2:%d:%d" % (x, y),
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    return tuple(p.stdout[:3]) if len(p.stdout) == 12 else None


def _es(color, cual):
    """Si un color leído de un video (con su pérdida) es el rojo de abajo, el azul de arriba o la mezcla de los dos por mitades."""
    if color is None:
        return False
    r, g, b = color
    return {"rojo": r > 170 and g < 90 and b < 90, "azul": b > 170 and r < 90 and g < 90, "mezcla": 70 < r < 190 and 70 < b < 190 and g < 90}[cual]


def dos_pistas(llamar, subir, traer, ffmpeg, tmp, carpeta):
    """Un video encima de otro (Moviola 2.0), con el FFmpeg del teléfono: lo que la página le va a pedir a la API, y lo exportado
    mirado punto por punto. Dos exportaciones de 6 s de 640 x 360: un recuadro quieto y opaco, y uno que se mueve y se va haciendo
    transparente (claves de lugar y de opacidad), que es lo que más le pide al FFmpeg.

    No sabe de `adb`: recibe cómo llamar a la API (`llamar`), cómo dejar un archivo de esta PC en el teléfono (`subir(local, nombre)`,
    que devuelve la ruta que quedó) y cómo traer uno (`traer(ruta, local)`, verdadero si pudo). Así pruebas/prueba_android_simulado.py
    corre ESTE MISMO caso en una PC, contra Moviola levantada como en el teléfono, y un cambio de la API que lo rompa se ve antes de
    armar el APK. Lo que solo se sabe en el emulador es si el FFmpeg del teléfono hace lo mismo con estos filtros."""
    print("=== un video encima de otro (dos pistas de video) ===", flush=True)
    abajo, encima = os.path.join(tmp, "abajo.mp4"), os.path.join(tmp, "encima.mp4")
    hechos = [subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=%s:s=640x360:r=%d:d=%d" % (color, fps, dur),
                              "-f", "lavfi", "-i", "sine=f=%d:d=%d" % (tono, dur), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", ruta]).returncode
              for ruta, color, fps, dur, tono in ((abajo, "red", 25, 6, 440), (encima, "blue", 30, 3, 1500))]
    ok(hechos == [0, 0], "armar en esta PC los dos videos de prueba (uno rojo de 6 s y uno azul de 3 s)", str(hechos))
    r = llamar("abrir", subir(abajo, "abajo.mp4")) or {}
    ok(not r.get("error"), "abre el video de abajo", r.get("error") or "")
    cat = llamar("efectos_catalogo") or {}
    ok(cat.get("pistas_de_video") == 2, "en el teléfono se arman dos pistas de video (en la computadora, tres)", str(cat.get("pistas_de_video")))
    r = llamar("agregar_medio", subir(encima, "encima.mp4")) or {}
    fid = r.get("fuente")
    ok(fid is not None and not r.get("error"), "suma el otro video al proyecto", r.get("error") or "")
    r = llamar("editar_poner_encima", fid, 1.0) or {}
    res = r.get("resultado") or {}
    cid = res.get("clip")
    ok(not r.get("error") and res.get("pista") == "V2" and res.get("inicio") == 1.0, "lo pone encima, en «Video 2», desde el segundo 1", str(r.get("error") or res))
    r = llamar("editar_capa_cambiar", cid, {"modo": "recuadro", "posicion": "arriba_derecha", "tamano": 50, "margen": 0}) or {}
    ok(not r.get("error"), "lo deja en un recuadro de la mitad del ancho, arriba a la derecha", r.get("error") or "")
    r = llamar("editar_poner_encima", fid, 2.0) or {}
    arriba = [[len(x.get("clips") or []) for x in (r.get("proyecto") or {}).get("pistas", []) if x.get("id") == pid] for pid in ("V2", "V3")]
    # sin mirar el texto del aviso: la app habla el idioma del teléfono
    ok(bool(r.get("error")) and arriba == [[1], []], "otro que se pisa con ese no entra: en el teléfono no hay tercera pista de video", "%s %s" % (arriba, str(r.get("error"))[:120]))

    def exportar(nombre, que):
        r = llamar("exportar_iniciar", {"formato": "original", "normalizar": False, "carpeta": carpeta, "nombre": nombre}) or {}
        e, t0 = {"estado": "error", "error": r.get("error")}, time.time()
        while not r.get("error") and time.time() - t0 < 600:
            e = llamar("exportar_estado") or {}
            if e.get("estado") in ("listo", "error", "cancelado"):
                break
            time.sleep(1)
        local = os.path.join(tmp, nombre + ".mp4")
        ok(e.get("estado") == "listo" and traer(str(e.get("archivo") or ""), local), que, "%s %s (%.0f s)" % (e.get("estado"), e.get("error") or "", time.time() - t0))
        print("  DATO  exportar 6 s de 640 x 360 con un video encima: %.0f s" % (time.time() - t0), flush=True)
        return local if os.path.isfile(local) else None

    def colores(archivo, puntos):
        return [_punto(ffmpeg, archivo, s, x, y) for s, x, y in puntos]

    # los momentos caen en la mitad de un cuadro (a 25 por segundo), lejos de donde el clip de arriba entra (1 s) y sale (4 s)
    quieto = exportar("prueba-dos-pistas", "exporta con el video de arriba en su recuadro")
    if quieto:
        c = colores(quieto, [(0.5, 480, 90), (2.5, 480, 90), (2.5, 160, 270), (5.02, 480, 90), (5.82, 160, 270), (6.5, 160, 270)])
        ok(_es(c[1], "azul") and _es(c[2], "rojo"), "mientras está el clip de arriba, su recuadro tapa esa parte de la imagen y nada más", str(c[1:3]))
        ok(_es(c[0], "rojo") and _es(c[3], "rojo"), "antes de que entre y después de que sale se ve el video de abajo", str([c[0], c[3]]))
        ok(_es(c[4], "rojo") and c[5] is None, "y lo exportado dura lo que la pista principal (6 s)", str(c[4:]))

    r = llamar("editar_capa_cambiar", cid, {"posicion": "libre", "x": 100.0, "y": 0.0}) or {}
    claves = [llamar("editar_clave_poner", cid, "capa", param, t, valor) or {} for param, t, valor in (("x", 1.0, 100.0), ("x", 3.5, 0.0), ("opacidad", 1.0, 1.0), ("opacidad", 3.5, 0.5))]
    ok(not r.get("error") and not any(k.get("error") for k in claves), "le pone claves: de la derecha a la izquierda, y de opaco a medio transparente",
       str([x for x in [r.get("error")] + [k.get("error") for k in claves] if x] or ""))
    movido = exportar("prueba-dos-pistas-claves", "exporta con el recuadro animado")
    if movido:
        c = colores(movido, [(1.22, 560, 90), (1.22, 100, 90), (3.82, 100, 90), (3.82, 560, 90), (5.02, 100, 90)])
        ok(_es(c[0], "azul") and _es(c[1], "rojo"), "al entrar el recuadro está a la derecha, casi opaco", str(c[0:2]))
        ok(_es(c[2], "mezcla") and _es(c[3], "rojo"), "al final llegó a la izquierda y deja ver la mitad del video de abajo", str(c[2:4]))
        ok(_es(c[4], "rojo"), "y cuando sale no queda nada", str(c[4]))


def main():
    apk = os.path.abspath(sys.argv[1])
    ffmpeg = "ffmpeg"
    tmp = tempfile.mkdtemp(prefix="emulador-")
    video = os.path.join(tmp, "prueba.mp4")
    r = subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=6", "-f", "lavfi", "-i", "sine=f=440:d=6",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", video])
    ok(r.returncode == 0, "armar el video de prueba en esta PC")

    print("=== instalar y abrir ===")
    print("  Android", adb("shell", "getprop", "ro.build.version.release").stdout.strip(), "ABI", adb("shell", "getprop", "ro.product.cpu.abi").stdout.strip())
    r = adb("install", "-r", "-g", apk, timeout=300)
    ok(r.returncode == 0 and "Success" in r.stdout, "instalar el APK", (r.stdout + r.stderr).strip()[-200:])
    if fallas:
        terminar(1)
    adb("shell", "mkdir", "-p", "/sdcard/DCIM/Camera", "/sdcard/Movies")
    adb("push", video, "/sdcard/DCIM/Camera/prueba.mp4")
    for permiso in ("READ_MEDIA_VIDEO", "READ_MEDIA_AUDIO", "READ_MEDIA_IMAGES", "POST_NOTIFICATIONS", "READ_EXTERNAL_STORAGE", "WRITE_EXTERNAL_STORAGE"):
        adb("shell", "pm", "grant", PAQUETE, "android.permission." + permiso)      # los que el sistema no tiene (según la versión) dan error: no importa
    adb("logcat", "-c")
    r = adb("shell", "am", "start", "-W", "-n", PAQUETE + "/.MainActivity")
    ok(r.returncode == 0 and "Error" not in r.stdout, "abrir la app", r.stdout.strip()[-120:])

    url = ""
    t0 = time.time()
    while time.time() - t0 < 120 and not url.startswith("http"):
        url = adb("shell", "run-as", PAQUETE, "cat", "files/url-debug.txt").stdout.strip()
        if not url.startswith("http"):
            time.sleep(2)
    ok(url.startswith("http://127.0.0.1:") and url.endswith("/index.html"), "el programa arrancó y dio su dirección (127.0.0.1, con la llave)", "%.0f s" % (time.time() - t0))
    if not url.startswith("http"):
        terminar(1)
    puerto = int(url.split(":")[2].split("/")[0])
    token = url.split("/")[3]
    r = adb("forward", "tcp:%d" % puerto, "tcp:%d" % puerto)
    ok(r.returncode == 0, "adb forward")

    def pedir(metodo, ruta, cuerpo=None):
        c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=180)
        c.putrequest(metodo, "/%s/%s" % (token, ruta), skip_host=True)
        c.putheader("Host", "127.0.0.1:%d" % puerto)
        if cuerpo is not None:
            c.putheader("Content-Type", "application/json")
            c.putheader("Content-Length", str(len(cuerpo)))
        c.endheaders(cuerpo)
        resp = c.getresponse()
        datos = resp.read()
        c.close()
        return resp.status, dict(resp.getheaders()), datos

    def llamar(nombre, *args):
        s, _, d = pedir("POST", "api/" + nombre, json.dumps(list(args)).encode())
        return json.loads(d) if d[:1] in (b"{", b"[") else {"error": "HTTP %d %r" % (s, d[:80])}

    print("=== la página ===")
    s, cab, d = pedir("GET", "index.html")
    ok(s == 200 and b"<html" in d.lower() and "script-src 'self'" in (cab.get("Content-Security-Policy") or ""), "sirve la página, con su política de seguridad")
    ok(all(pedir("GET", x)[0] == 200 for x in ("app.js", "estilo.css", "idioma.js", "selector.js")), "sirve sus archivos (web/ está copiada como archivos de verdad)")
    ok(llamar("latido") is not None, "la API responde")
    # el idioma del teléfono llega desde Java (MoviolaService): Android no lo pone en el entorno, y sin eso arrancaba siempre en castellano
    del_telefono = next((x for x in (adb("shell", "getprop", p).stdout.strip() for p in ("persist.sys.locale", "ro.product.locale")) if x), "")
    puesto = json.loads(pedir("GET", "idioma.js")[2].decode("utf-8").split("=", 1)[1].strip().rstrip(";")).get("idioma")
    if del_telefono.startswith("en"):
        ok(puesto == "en", "arranca en el idioma del teléfono", "teléfono %s, Moviola %s" % (del_telefono, puesto))
    else:
        print("  --    idioma del teléfono %r, Moviola %r (no se comprueba: el emulador de siempre está en inglés)" % (del_telefono, puesto), flush=True)

    print("=== abrir, mirar, editar ===")
    lista = llamar("selector_listar", "/sdcard/DCIM/Camera")
    nombres = [x.get("nombre") for x in lista.get("entradas", [])]
    ok("prueba.mp4" in nombres, "el selector ve el video en «Cámara» (permisos de medios)", str(lista)[:200])
    m = llamar("selector_miniatura", "/sdcard/DCIM/Camera/prueba.mp4") or {}
    ok(str(m.get("imagen", "")).startswith("data:image/jpeg;base64,/9j/"), "el selector entrega la miniatura del video", str(m)[:120])
    # no es una falla si la armó el motor (FFmpeg): es el respaldo. Pero acá se ve si el camino del teléfono (Miniaturas.java) anda.
    print("  --    la miniatura la armó: " + str(m.get("origen")) + " («telefono» = Miniaturas.java; «motor» = FFmpeg, el respaldo)", flush=True)
    ok("error" in (llamar("selector_miniatura", "/data/data/" + PAQUETE + "/files/datos/ajustes.json") or {}), "y no la de un archivo de afuera de las carpetas del teléfono")
    r = llamar("abrir", "/sdcard/DCIM/Camera/prueba.mp4")
    info = r.get("info") or r
    ok(not r.get("error") and info.get("ancho") == 640 and info.get("alto") == 360, "abre el video (FFmpeg de la app lo lee por la ruta)", str(r)[:200])
    rec = llamar("recientes") or {}
    ruta_rec = next((x.get("ruta") for x in rec.get("recientes", []) if str(x.get("ruta", "")).endswith("prueba.mp4")), None)
    ok(ruta_rec is not None, "«Abiertos hace poco» lista el video que se abrió", str(rec)[:200])
    mr = llamar("reciente_miniatura", ruta_rec or "/sdcard/DCIM/Camera/prueba.mp4") or {}
    ok(str(mr.get("imagen", "")).startswith("data:image/jpeg;base64,/9j/"), "y le da miniatura (lo que ve la pantalla de inicio)", str(mr)[:200])
    s, _, d = pedir("GET", "frame?n=10&w=320")
    ok(s == 200 and d[:3] == b"\xff\xd8\xff" and len(d) > 1500, "entrega un cuadro (JPEG)", "HTTP %d, %d bytes" % (s, len(d)))
    ok(not llamar("editar_borrar_rango", 1.0, 2.0).get("error"), "borra un segundo")

    print("=== exportar ===")
    r = llamar("exportar_iniciar", {"formato": "original", "normalizar": False, "carpeta": "/sdcard/Movies", "nombre": "prueba-emulador"})
    ok(not (r or {}).get("error"), "empieza a exportar a «Videos»", str(r)[:200])
    e = {}
    t0 = time.time()
    while time.time() - t0 < 600:
        e = llamar("exportar_estado")
        if e.get("estado") in ("listo", "error", "cancelado"):
            break
        time.sleep(1)
    ok(e.get("estado") == "listo", "termina de exportar", "%s %s (%.0f s)" % (e.get("estado"), e.get("error") or "", time.time() - t0))
    archivo = e.get("archivo") or "/sdcard/Movies/prueba-emulador.mp4"
    salida = os.path.join(tmp, "exportado.mp4")
    r = adb("pull", archivo, salida)
    ok(r.returncode == 0 and os.path.isfile(salida), "el archivo quedó escrito en «Videos»", archivo)
    time.sleep(5)                                   # el aviso a la galería va por su cuenta
    indice = adb("shell", "content", "query", "--uri", "content://media/external/video/media", "--projection", "_data").stdout
    ok(os.path.basename(archivo) in indice, "lo exportado aparece en la galería del teléfono", indice[-300:])
    if os.path.isfile(salida):
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format=duration", "-of", "json", salida], capture_output=True, text=True)
        datos = json.loads(p.stdout or "{}")
        dur = float(datos.get("format", {}).get("duration", 0))
        codecs = sorted(s.get("codec_name") for s in datos.get("streams", []))
        ok(abs(dur - 5.0) < 0.3 and "h264" in codecs, "lo exportado dura 5 s y es H.264", "%s %.2f s" % (codecs, dur))

    print("=== guardar el proyecto y exportar solo el audio (dónde deja escribir cada cosa el teléfono) ===")
    # «Guardar como» pasa por el selector de la página: se pide en un hilo, se mira qué carpeta propone y se contesta
    caja = {}
    hilo = threading.Thread(target=lambda: caja.update(r=llamar("guardar_proyecto_como")), daemon=True)
    hilo.start()
    pedido = (llamar("selector_esperar") or {}).get("pedido") or {}
    raices = [x.get("nombre") for x in (llamar("selector_listar") or {}).get("raices", [])]
    ok(pedido.get("modo") == "guardar" and bool(pedido.get("carpeta")), "«Guardar como» llega al selector de la página con una carpeta propuesta", str(pedido)[:200])
    api_nivel = int(adb("shell", "getprop", "ro.build.version.sdk").stdout.strip() or 0)
    if api_nivel >= 30:
        ok("Videos" not in raices and "Documentos" in raices and "Camera" not in str(pedido.get("carpeta")),
           "desde Android 11 no ofrece guardar el proyecto en «Cámara» ni en «Videos» (el teléfono lo rechaza)", "%s, propone %s" % (raices, pedido.get("carpeta")))
    r = llamar("selector_responder", pedido.get("id"), {"carpeta": pedido.get("carpeta"), "nombre": "prueba-emulador", "reemplazar": True})
    hilo.join(60)
    guardado = (caja.get("r") or {})
    ok(r == {"ok": True} and not guardado.get("error"), "guarda el proyecto en la carpeta propuesta", "%s %s" % (r, str(guardado)[:160]))
    proyecto = str(pedido.get("carpeta")) + "/prueba-emulador.moviola"
    ok("prueba-emulador.moviola" in adb("shell", "ls", str(pedido.get("carpeta"))).stdout, "el .moviola quedó escrito", proyecto)
    adb("logcat", "-c")
    r = llamar("mostrar_en_carpeta")
    time.sleep(5)
    registro = adb("logcat", "-d", "-s", "ActivityTaskManager:I").stdout
    ok(r.get("ok") is True and "android.intent.action.VIEW" in registro and "content://media" in registro,
       "«Ver» abre lo exportado con la app del teléfono", "%s %s" % (r.get("error") or "", registro[-400:]))
    adb("shell", "input", "keyevent", "KEYCODE_HOME")
    adb("shell", "am", "start", "-W", "-n", PAQUETE + "/.MainActivity")                  # y se vuelve a Moviola

    adb("shell", "mkdir", "-p", "/sdcard/Music")
    r = llamar("exportar_iniciar", {"formato": "wav", "normalizar": False, "carpeta": "/sdcard/Music", "nombre": "prueba-emulador"})
    ok(not (r or {}).get("error"), "empieza a exportar el audio a «Música»", str(r)[:200])
    t0 = time.time()
    while time.time() - t0 < 300:
        e = llamar("exportar_estado")
        if e.get("estado") in ("listo", "error", "cancelado"):
            break
        time.sleep(1)
    ok(e.get("estado") == "listo" and str(e.get("archivo")).endswith(".wav"), "termina de exportar el audio", "%s %s" % (e.get("estado"), e.get("error") or ""))
    r = llamar("exportar_iniciar", {"formato": "wav", "normalizar": False, "carpeta": "/sdcard/Movies", "nombre": "prueba-emulador"})
    print("  DATO  un .wav en «Videos»: " + ("el teléfono lo rechaza (" + str(r.get("error")) + ")" if (r or {}).get("error") else "el teléfono lo acepta"), flush=True)
    if not (r or {}).get("error"):
        llamar("exportar_cancelar")
    print("  DATO  qué tipos de archivo ofrece exportar: " + str([p.get("clave") for p in (llamar("exportar_opciones") or {}).get("perfiles", [])])
          + ", sin audio en: " + str((llamar("exportar_opciones") or {}).get("sin_formato")), flush=True)
    # Los tipos de archivo que suma el FFmpeg completo (CON_EXTRAS, en android/ffmpeg/construir.sh): cada uno que este APK
    # ofrezca se exporta de verdad. El que no se ofrece es porque esa parte no entró al armar FFmpeg: se anota y se sigue.
    ofrecidos = [p.get("clave") for p in (llamar("exportar_opciones") or {}).get("perfiles", [])]
    ffprobe = shutil.which("ffprobe")
    for perfil, codec in (("mp4_h265", "hevc"), ("mp4_av1", "av1"), ("webm_vp9", "vp9")):
        if perfil not in ofrecidos:
            print("  DATO  este APK no ofrece %s: a su FFmpeg le falta esa parte" % perfil, flush=True)
            continue
        r = llamar("exportar_iniciar", {"formato": "original", "perfil": perfil, "normalizar": False, "carpeta": "/sdcard/Movies", "nombre": "prueba-" + perfil})
        t0 = time.time()
        e = {"estado": "error", "error": (r or {}).get("error")}
        while not (r or {}).get("error") and time.time() - t0 < 900:
            e = llamar("exportar_estado")
            if e.get("estado") in ("listo", "error", "cancelado"):
                break
            time.sleep(1)
        ok(e.get("estado") == "listo", "exporta en %s" % perfil, "%s %s (%.0f s)" % (e.get("estado"), e.get("error") or "", time.time() - t0))
        local = os.path.join(tmp, "prueba-" + perfil + os.path.splitext(str(e.get("archivo") or ".mp4"))[1])
        if e.get("estado") == "listo" and ffprobe and adb("pull", str(e.get("archivo")), local).returncode == 0:
            p = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", local],
                               capture_output=True, text=True)
            ok(p.stdout.strip() == codec, "y el archivo es %s" % codec, p.stdout.strip() or p.stderr.strip()[-200:])
    # deep-filter (etapa 8) es un experimento: si el APK lo trae, «Limpiar la voz» no tiene que avisar que falta
    efectos = (llamar("efectos_catalogo") or {}).get("efectos") or []
    efectos = list(efectos.values()) if isinstance(efectos, dict) else efectos      # el catálogo puede venir como lista o como dict
    limpiar = [d for d in efectos if isinstance(d, dict) and d.get("requiere") == "deep-filter"]
    aviso = (limpiar[0].get("aviso") if limpiar else "") or ""
    if "Todavía no viene" in aviso:
        print("  DATO  este APK no trae deep-filter (la receta de Actions no salió): «Limpiar la voz» sigue sin estar", flush=True)
    else:
        ok(bool(limpiar) and not aviso, "«Limpiar la voz» está: la app trae deep-filter (libdeep-filter.so)", aviso)

    # La IA con ONNX Runtime de Java (Onnx.java, motor/onnx.py): se baja de verdad el modelo de caras (230 KB) y se corre por el
    # puente sobre un cuadro del video abierto. Lo que tarda se anota: es la medida del puente que pedía el plan.
    e = llamar("modelos_estado") or {}
    ok(any(m.get("clave") == "caras" for m in e.get("ia", [])), "ofrece bajar los modelos de IA (la app trae ONNX Runtime)", str(e.get("ia"))[:200])
    r = llamar("modelo_bajar", "caras") or {}
    t0 = time.time()
    e = {"estado": "error", "error": r.get("error")}
    while not r.get("error") and time.time() - t0 < 180:
        e = llamar("modelo_bajar_estado") or {}
        if e.get("estado") in ("listo", "error", "cancelado"):
            break
        time.sleep(1)
    if e.get("estado") == "error" and "conexión" in str(e.get("error")):
        print("  DATO  el emulador no llegó a internet: no se pudo bajar el modelo de caras (%s)" % e.get("error"), flush=True)
    else:
        ok(e.get("estado") == "listo", "baja el modelo de caras, comprobado por su suma", "%s %s" % (e.get("estado"), e.get("error") or ""))
        tiempos = []
        for _ in range(3):
            t0 = time.time()
            c = llamar("caras_cuadro", 1.0, "alta", False) or {}
            tiempos.append(time.time() - t0)
        ok(str(c.get("png", "")).startswith("data:image/png;base64,") and isinstance(c.get("cantidad"), int),
           "busca caras en un cuadro con ONNX Runtime de Java (por el puente)", str(c.get("error") or c.get("cantidad")))
        print("  DATO  buscar caras en un cuadro: la primera vez %.1f s (abre el modelo), después %.2f y %.2f s" % tuple(tiempos), flush=True)
        acerca = llamar("acerca_de") or {}
        ok(any("Caras" in h.get("nombre", "") and h.get("hay") for h in acerca.get("herramientas", [])), "«Acerca de» la muestra como instalada")
        ok(llamar("modelo_borrar", "caras") == {"ok": True}, "y se puede borrar")
    # Etapa 9: cuánto tarda exportar, con el procesador y con el codificador del teléfono (MediaCodec) si en este Android anda.
    # Diez segundos de 1080p; los números se anotan (son de un emulador: en un teléfono hay que medirlos de nuevo).
    hd = os.path.join(tmp, "hd.mp4")
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=10", "-f", "lavfi", "-i", "sine=f=330:d=10",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", hd])
    adb("push", hd, "/sdcard/DCIM/Camera/hd.mp4")
    t0 = time.time()
    g = llamar("gpu_estado") or {}
    while not g.get("listo") and time.time() - t0 < 120:
        time.sleep(1)
        g = llamar("gpu_estado") or {}
    res = g.get("resumen") or {}
    print("  DATO  codificador del teléfono: %s. %s" % (res.get("titulo"), " ".join(res.get("lineas") or [])), flush=True)
    # El motivo dice qué pasó; el porqué está en el renglón de error de FFmpeg, que se guarda con la detección (files/datos/moviola/ajustes.json de la app)
    try:
        det = json.loads(adb("shell", "run-as", PAQUETE, "cat", "files/datos/moviola/ajustes.json").stdout or "{}").get("deteccion") or {}
    except ValueError:
        det = {}
    sdk = adb("shell", "getprop", "ro.build.version.sdk").stdout.strip()
    for nombre in ("h264_mediacodec", "hevc_mediacodec"):
        c = (det.get("codificadores") or {}).get(nombre) or {}
        print("  DATO  %s (API %s): ok=%s, %s%s" % (nombre, sdk, c.get("ok"), c.get("motivo") or "", (" · FFmpeg: " + c["error"]) if c.get("error") else ""),
              flush=True)
    ok(g.get("listo") and res.get("titulo") in ("El codificador del teléfono está disponible", "Codificación por el teléfono no disponible"),
       "la detección prueba el codificador del teléfono (MediaCodec) y dice si anda", str(res)[:200])

    def exportar_hd(nombre):
        r = llamar("abrir", "/sdcard/DCIM/Camera/hd.mp4") or {}
        r = llamar("exportar_iniciar", {"formato": "original", "perfil": "mp4_h264", "normalizar": False, "carpeta": "/sdcard/Movies", "nombre": nombre})
        t0 = time.time()
        e = {"estado": "error", "error": (r or {}).get("error")}
        while not (r or {}).get("error") and time.time() - t0 < 900:
            e = llamar("exportar_estado") or {}
            if e.get("estado") in ("listo", "error", "cancelado"):
                break
            time.sleep(1)
        return e, time.time() - t0

    llamar("gpu_modo", "cpu")
    print("  DATO  memoria libre antes de exportar en 1080p: %s MB" % memoria(), flush=True)
    e, seg_cpu = exportar_hd("hd-procesador")
    ok(e.get("estado") == "listo", "exporta 10 s de 1080p con el procesador", "%.0f s %s" % (seg_cpu, e.get("error") or ""))
    print("  DATO  10 s de 1080p con el procesador (x264): %.0f s" % seg_cpu, flush=True)
    if res.get("puede_codificar"):
        llamar("gpu_modo", "gpu")
        e, seg_tel = exportar_hd("hd-telefono")
        ok(e.get("estado") == "listo" and e.get("usado") != "cpu", "y con el codificador del teléfono", "%.0f s %s %s" % (seg_tel, e.get("usado"), e.get("error") or ""))
        print("  DATO  10 s de 1080p con el codificador del teléfono: %.0f s (%.1f veces más rápido)" % (seg_tel, seg_cpu / max(seg_tel, 0.1)), flush=True)
        local = os.path.join(tmp, "hd-telefono.mp4")
        if shutil.which("ffprobe") and adb("pull", str(e.get("archivo")), local).returncode == 0:
            p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,width,height", "-of", "csv=p=0", local],
                               capture_output=True, text=True)
            ok(p.stdout.strip() == "h264,1920,1080", "lo exportado por el teléfono es H.264 de 1920 x 1080", p.stdout.strip())
        llamar("gpu_modo", "cpu")
    # las exportaciones de arriba abrieron hd.mp4: la parte de subtítulos vuelve al video de prueba, con el mismo segundo borrado
    # que tenía cuando se exportó «exportado.mp4» (contra ese archivo se compara el cuadro)
    llamar("abrir", "/sdcard/DCIM/Camera/prueba.mp4")
    llamar("editar_borrar_rango", 1.0, 2.0)
    listado = adb("shell", "run-as", PAQUETE, "ls", "files").stdout.split()
    ok("datos" in listado, "los ajustes van a la carpeta de datos de la app (no a la del programa, que se pisa al actualizar)", str(listado))

    print("=== subtítulos quemados y letras ===")
    adb("logcat", "-c")
    r = llamar("editar_subtitulos_poner", [{"inicio": 0.3, "fin": 4.7, "texto": "Hola Moviola desde el teléfono"}], [])
    ok(not (r or {}).get("error"), "pone una frase de subtítulo a mano", str(r)[:160])
    letras = adb("shell", "run-as", PAQUETE, "ls", "files/datos/fonts").stdout.split()
    ok("LiberationSans-Bold.ttf" in letras and "DejaVuSans.ttf" in letras, "las letras libres viajan en el APK y se copiaron donde Moviola las busca", str(letras))
    r = llamar("exportar_iniciar", {"formato": "original", "normalizar": False, "carpeta": "/sdcard/Movies", "nombre": "prueba-subtitulos", "subtitulos": {"quemar": True}})
    ok(not (r or {}).get("error"), "empieza a exportar con los subtítulos quemados", str(r)[:200])
    t0 = time.time()
    while time.time() - t0 < 600:
        e = llamar("exportar_estado")
        if e.get("estado") in ("listo", "error", "cancelado"):
            break
        time.sleep(1)
    ok(e.get("estado") == "listo", "termina de exportar con subtítulos", "%s %s (%.0f s)" % (e.get("estado"), e.get("error") or "", time.time() - t0))
    con = os.path.join(tmp, "subtitulado.mp4")
    r = adb("pull", e.get("archivo") or "/sdcard/Movies/prueba-subtitulos.mp4", con)
    if r.returncode == 0 and os.path.isfile(con) and os.path.isfile(salida):
        def cuadro(ruta):
            p = subprocess.run([ffmpeg, "-v", "error", "-ss", "2.5", "-i", ruta, "-frames:v", "1", "-vf", "scale=160:90,format=gray", "-f", "rawvideo", "-"],
                               capture_output=True)
            return p.stdout if len(p.stdout) == 160 * 90 else b""
        a, c = cuadro(salida), cuadro(con)
        if a and c:
            arriba = sum(abs(x - y) for x, y in zip(a[:160 * 30], c[:160 * 30])) / (160 * 30)
            abajo = sum(abs(x - y) for x, y in zip(a[160 * 60:], c[160 * 60:])) / (160 * 30)
            ok(abajo > 2 * arriba + 1.0, "el subtítulo quedó dibujado en el video (abajo cambia, arriba no)", "diferencia arriba %.2f, abajo %.2f" % (arriba, abajo))
        else:
            ok(False, "el subtítulo quedó dibujado en el video", "no pude sacar los cuadros")
    else:
        ok(False, "el subtítulo quedó dibujado en el video", "no pude traer el archivo exportado")
    falta = [l for l in adb("logcat", "-d", "-s", "python.stderr", "python.stdout").stdout.splitlines() if "no tiene la letra" in l.lower()]
    ok(not falta, "no avisa que falte una letra", str(falta)[:160])

    def subir(local, nombre):
        adb("push", local, "/sdcard/DCIM/Camera/" + nombre)
        return "/sdcard/DCIM/Camera/" + nombre

    def traer(remoto, local):
        return bool(remoto) and adb("pull", remoto, local).returncode == 0 and os.path.isfile(local)

    dos_pistas(llamar, subir, traer, ffmpeg, tmp, "/sdcard/Movies")

    print("=== transcribir lo que se dice (whisper dentro del APK) ===")
    # El registro (logcat) del emulador se llena y tira las líneas viejas: la línea «no se duerme» puede perderse. Por eso se
    # mira también el candado de energía vivo, mientras la transcripción trabaja.
    retuvo = False
    if shutil.which("espeak-ng"):
        voz = os.path.join(tmp, "voz.wav")
        habla = "Hello world. This is a test of the subtitles on the phone."
        subprocess.run(["espeak-ng", "-v", "en", "-s", "130", "-w", voz, habla], check=False)
        con_voz = os.path.join(tmp, "voz.mp4")
        r = subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25", "-i", voz, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-shortest", con_voz])
        ok(r.returncode == 0 and os.path.isfile(con_voz), "armar el video con voz sintética en esta PC")
        adb("push", con_voz, "/sdcard/DCIM/Camera/voz.mp4")
        r = llamar("abrir", "/sdcard/DCIM/Camera/voz.mp4")
        ok(not (r or {}).get("error"), "abre el video con voz", str(r)[:160])
        r = llamar("transcribir_iniciar", "en", 32)
        ok(not (r or {}).get("error"), "empieza a transcribir (whisper-cli y el modelo están en la app)", str(r)[:300])
        t0 = time.time()
        e = {}
        while time.time() - t0 < 900:
            e = llamar("transcribir_estado")
            if e.get("estado") in ("listo", "error", "cancelado"):
                break
            if not retuvo:
                retuvo = any("Moviola:trabajo" in l and "PARTIAL_WAKE_LOCK" in l for l in adb("shell", "dumpsys", "power").stdout.splitlines())
            time.sleep(2)
        texto = " ".join(str(f.get("texto", "")) for f in (e.get("frases") or [])).lower()
        ok(e.get("estado") == "listo" and any(x in texto for x in ("hello", "world", "test", "subtitle", "phone")), "transcribe lo que se dice",
           "%s %s %r (%.0f s)" % (e.get("estado"), e.get("error") or "", texto[:120], time.time() - t0))
    else:
        print("  DATO  sin espeak-ng en esta PC: no se probó la transcripción", flush=True)

    time.sleep(5)
    registro = adb("logcat", "-d", "-s", "Moviola").stdout
    ok(("no se duerme" in registro or retuvo) and "puede dormir" in registro, "mientras trabaja no deja dormir el teléfono, y al terminar lo suelta",
       "candado visto trabajando: %s; registro: %s" % (retuvo, registro[-300:]))
    # solo lo que está retenido AHORA: desde Android 13, «dumpsys power» trae además un historial con lo ya soltado
    retenido = [l.strip() for l in adb("shell", "dumpsys", "power").stdout.splitlines() if "Moviola:trabajo" in l and "PARTIAL_WAKE_LOCK" in l]
    ok(not retenido, "sin trabajos no queda reteniendo el procesador", str(retenido)[:300])

    print("=== modo Fotos ===")
    def fotos(op, cuerpo):
        s, _, d = pedir("POST", "aerografo/api/" + op, json.dumps(cuerpo).encode())
        return json.loads(d) if d[:1] == b"{" else {"ok": False, "error": "HTTP %d %r" % (s, d[:80])}
    ok(llamar("hay_modo_fotos") == {"hay": True} and pedir("GET", "aerografo/?dentro=1")[0] == 200, "el modo Fotos está montado")
    adb("shell", "screencap", "-p", "/sdcard/DCIM/Camera/pantalla.png")           # una foto de verdad del teléfono
    est = fotos("estado", {})
    ab = fotos("abrir_ruta", {"ruta": "/sdcard/DCIM/Camera/pantalla.png"})
    ok(est.get("android") is True and ab.get("ok") is True, "abre una foto del teléfono", str(ab.get("error") or ""))
    ok("Se baja desde la app" in str((ab.get("proyecto") or {}).get("falta_borrar")), "lo que necesita IA dice que todavía no está (y dónde se baja)", str((ab.get("proyecto") or {}).get("falta_borrar"))[:160])
    ex = fotos("exportar", {"carpeta": est.get("salida"), "formato": "jpg", "calidad": 90})
    ok(ex.get("ok") is True and "Pictures/Moviola" in str(ex.get("ruta")), "exporta a «Imágenes»", "%s %s" % (ex.get("ruta"), ex.get("error") or ""))
    ok(bool(ex.get("ruta")) and adb("shell", "ls", str(ex.get("ruta"))).returncode == 0, "el JPG quedó escrito en el teléfono")
    # HEIC: el Python de la app no la sabe abrir; la decodifica el teléfono (Fotos.java) desde Android 9
    heic = os.path.join(tempfile.gettempdir(), "prueba.heic")
    with open(heic, "wb") as f:
        f.write(base64.b64decode(HEIC))
    adb("push", heic, "/sdcard/DCIM/Camera/prueba.heic")
    ab = fotos("abrir_ruta", {"ruta": "/sdcard/DCIM/Camera/prueba.heic"})
    if ab.get("error") == "El teléfono no pudo abrir esa foto HEIC.":
        # el pedido llegó a Fotos.java y volvió con «no pude»: este emulador no decodifica HEIC (o es anterior a Android 9)
        print("  DATO  este emulador no decodifica HEIC: no se pudo ver una abierta", flush=True)
    else:
        # 64 x 48 si el decodificador respeta el recorte (clap) de la imagen; 64 x 64 (lo que mide la imagen codificada) si no:
        # el emulador de Android 14 da 64 x 64. Lo que se comprueba es que el teléfono la abrió, no el recorte.
        p = ab.get("proyecto") or {}
        ok(ab.get("ok") is True and [p.get("ancho"), p.get("alto")] in ([64, 48], [64, 64]), "abre una foto HEIC (la decodifica el teléfono)",
           "%s %s" % (ab.get("error") or "", {k: p.get(k) for k in ("ancho", "alto")}))

    print("=== bajar de YouTube (sin salir a internet) ===")
    d = llamar("descarga_herramienta")
    ok(d.get("disponible") is True, "está disponible sin instalar nada", str(d.get("motivo") or d.get("error") or ""))
    ok("Movies" in str(d.get("carpeta")) and "Music" in str(d.get("carpeta_audio")), "el video se guarda en «Videos» y el audio en «Música»",
       "%s | %s" % (d.get("carpeta"), d.get("carpeta_audio")))
    a = llamar("acerca_de")
    ok(any(str(c.get("nombre")).startswith("yt-dlp 2") for c in a.get("componentes") or []), "«Acerca de» dice qué yt-dlp trae")
    libs = [l.split("=", 1)[1].strip() for l in adb("shell", "dumpsys", "package", PAQUETE).stdout.splitlines() if "legacyNativeLibraryDir=" in l]
    abi = adb("shell", "getprop", "ro.product.cpu.abi").stdout.strip()
    r = adb("shell", "%s/%s/libqjs.so -e 'print(6*7)'" % (libs[0], abi)) if libs else None
    if r is not None and r.stdout.strip() != "42":                     # la carpeta se llama como la familia, no como la ABI
        r = adb("shell", "%s/%s/libqjs.so -e 'print(6*7)'" % (libs[0], {"arm64-v8a": "arm64"}.get(abi, abi)))
    ok(r is not None and r.stdout.strip() == "42", "QuickJS corre en el teléfono", "%s %s" % (libs, r and (r.stdout + r.stderr)[-200:]))

    print("=== el selector aclara el permiso ===")
    l = llamar("selector_listar", None)
    ok(l.get("telefono") is True, "el selector sabe que está en el teléfono y muestra la aclaración", str(l.get("error") or sorted(l)))
    rutas = [str(x.get("ruta")) for x in l.get("raices", [])]
    ok(l.get("traer") is True and any(x.rstrip("/").endswith("/Recibidos") for x in rutas), "ofrece «Buscar en otra app…» y tiene la carpeta «Recibidos»", str(rutas)[:300])
    print("  --    carpetas del selector: " + ", ".join(rutas), flush=True)

    print("=== sigue viva ===")
    ok(llamar("latido") is not None, "la API sigue respondiendo")
    ok(not llamar("acerca_de").get("error"), "«Acerca de» responde")

    print("=== recién instalada, se explica el permiso antes de que Android lo pida ===")
    adb("shell", "pm", "clear", PAQUETE)                                # como recién instalada: sin permisos ni datos
    adb("shell", "am", "start", "-W", "-n", PAQUETE + "/.MainActivity")
    pantalla = ""
    for _ in range(15):
        time.sleep(2)
        adb("shell", "uiautomator", "dump", "/sdcard/pantalla.xml")
        pantalla = adb("shell", "cat", "/sdcard/pantalla.xml").stdout
        if "Before you start" in pantalla or "Antes de empezar" in pantalla:
            break
    ok("Before you start" in pantalla or "Antes de empezar" in pantalla, "muestra la explicación al abrirla por primera vez", pantalla[-300:])
    ok("permissioncontroller" not in pantalla, "el pedido de Android no aparece hasta tocar «Continuar»")

    print()
    print("TODO BIEN" if not fallas else "FALLARON %d: %s" % (len(fallas), "; ".join(fallas)))
    terminar(1 if fallas else 0)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # se cortó a mitad de camino (por ejemplo, la app dejó de contestar): sin esto salía sin el registro y no se sabía por qué
        traceback.print_exc()
        print("  FALLA la prueba se cortó antes de terminar", flush=True)
        terminar(1)
