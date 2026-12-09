# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Prueba del APK en un emulador de Android (la corre .github/workflows/android.yml; hace falta `adb` con un emulador andando).

Uso:  python3 android/probar_emulador.py <apk>

Instala el APK de prueba (el «debug»), lo abre, lee la dirección de su servidor local (el APK de prueba la deja en un archivo que se lee
con `run-as`; el de verdad no), y desde esta PC hace por HTTP, a través de `adb forward`, lo que haría la página: abrir un video de
«Cámara», pedir un cuadro, borrar un tramo y exportar a «Videos». Después baja lo exportado y lo revisa con ffprobe.
Sale con 0 si todo anduvo; si no, 1 (e imprime el registro de la app).
"""

import http.client
import json
import os
import subprocess
import sys
import tempfile
import time

PAQUETE = "io.github.diegobertelli.moviola"
fallas = []


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + (("   " + str(detalle)) if detalle else ""), flush=True)
    if not cond:
        fallas.append(nombre)


def adb(*args, **kw):
    return subprocess.run(["adb", *args], capture_output=True, text=True, timeout=kw.pop("timeout", 120), **kw)


def terminar(codigo):
    if codigo:
        print("\n--- registro de la app (logcat) ---", flush=True)
        pid = adb("shell", "pidof", PAQUETE).stdout.strip()
        print("pid de la app:", pid or "(no está corriendo)")
        todo = adb("logcat", "-d", "-t", "3000").stdout.splitlines()
        claves = ("moviola", "python", "chaquo", "androidruntime", "fatal", "libffmpeg", "avc:", "dlopen", "linker")
        vistas = [l for l in todo if (pid and (" %s " % pid) in l) or any(c in l.lower() for c in claves)]
        print(chr(10).join(vistas[-250:])[-12000:])
        print("--- ventana en primer plano ---")
        print(adb("shell", "dumpsys", "window").stdout.count("mCurrentFocus"), [l.strip() for l in adb("shell", "dumpsys", "window").stdout.splitlines() if "mCurrentFocus" in l][:2])
        print("--- servicios ---")
        print(adb("shell", "dumpsys", "activity", "services", PAQUETE).stdout[-1500:])
    sys.exit(codigo)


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
    for permiso in ("READ_MEDIA_VIDEO", "READ_MEDIA_AUDIO", "READ_MEDIA_IMAGES", "POST_NOTIFICATIONS", "READ_EXTERNAL_STORAGE"):
        adb("shell", "pm", "grant", PAQUETE, "android.permission." + permiso)      # los que el sistema no tiene (según la versión) dan error: no importa
    adb("logcat", "-c")
    r = adb("shell", "am", "start", "-W", "-n", PAQUETE + "/.MainActivity")
    ok(r.returncode == 0 and "Error" not in r.stdout, "abrir la app", r.stdout.strip()[-120:])

    url = ""
    t0 = time.time()
    while time.time() - t0 < 180 and not url.startswith("http"):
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

    print("=== abrir, mirar, editar ===")
    lista = llamar("selector_listar", "/sdcard/DCIM/Camera")
    nombres = [x.get("nombre") for x in lista.get("entradas", [])]
    ok("prueba.mp4" in nombres, "el selector ve el video en «Cámara» (permisos de medios)", str(lista)[:200])
    r = llamar("abrir", "/sdcard/DCIM/Camera/prueba.mp4")
    info = r.get("info") or r
    ok(not r.get("error") and info.get("ancho") == 640 and info.get("alto") == 360, "abre el video (FFmpeg de la app lo lee por la ruta)", str(r)[:200])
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
    if os.path.isfile(salida):
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format=duration", "-of", "json", salida], capture_output=True, text=True)
        datos = json.loads(p.stdout or "{}")
        dur = float(datos.get("format", {}).get("duration", 0))
        codecs = sorted(s.get("codec_name") for s in datos.get("streams", []))
        ok(abs(dur - 5.0) < 0.3 and "h264" in codecs, "lo exportado dura 5 s y es H.264", "%s %.2f s" % (codecs, dur))

    print("=== sigue viva ===")
    ok(llamar("latido") is not None, "la API sigue respondiendo")
    ok(not llamar("acerca_de").get("error"), "«Acerca de» responde")

    print()
    print("TODO BIEN" if not fallas else "FALLARON %d: %s" % (len(fallas), "; ".join(fallas)))
    terminar(1 if fallas else 0)


if __name__ == "__main__":
    main()
