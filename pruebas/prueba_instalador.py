# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El instalador (Instalar-Moviola.bat / instalar.ps1 / desinstalar.ps1), ejecutado de verdad pero SIN internet y SIN tocar el perfil del usuario
(sin accesos directos ni registro de Windows: eso se prueba a mano porque pisaria una instalacion real).

Cubre: los scripts se leen bien en PowerShell 5 (sintaxis, UTF-8 con BOM, el .bat en ASCII); una instalacion deja el programa andando (su Python
importa av, pywebview y Pillow, FFmpeg incluido, la marca con la version); sin conexion avisa y sigue; instalar de nuevo ACTUALIZA sin perder los
ajustes; no toca una carpeta ajena; reconoce lo que ya hay (whisper, modelo); las sumas de verificacion fijadas en el script tienen forma de SHA-256;
el desinstalador borra solo lo que tiene la marca y respeta lo ajeno.

Uso:  python -I pruebas/prueba_instalador.py        (arma el instalador: ~1-2 minutos)
"""

import os
import re
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
os.chdir(RAIZ)
INST = os.path.join(RAIZ, "dist", "Moviola-instalador")
TMP = tempfile.mkdtemp(prefix="prueba-instalador-")
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def ps(argumentos, entorno_extra=None, timeout=900):
    entorno = dict(os.environ, MOVIOLA_SIN_PAUSA="1", MOVIOLA_SIN_INTERNET="1")
    entorno.update(entorno_extra or {})
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass"] + argumentos, capture_output=True, timeout=timeout, env=entorno)
    return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")


PERFIL = os.path.join(TMP, "perfil")          # hace de %LOCALAPPDATA%: el instalador rescata ahi los ajustes, sin tocar los de verdad
DATOS = os.path.join(PERFIL, "Moviola")


def instalar(destino, *extra):
    os.makedirs(PERFIL, exist_ok=True)
    return ps(["-File", os.path.join(INST, "instalador", "instalar.ps1"), "-Silencioso", "-SinAccesos", "-SinWebView2", "-Destino", destino,
               "-Whisper", os.path.join(TMP, "whisper"), "-Modelos", os.path.join(TMP, "modelos")] + list(extra),
              {"LOCALAPPDATA": PERFIL})


def apartadas():
    return [n for n in os.listdir(TMP) if ".anterior-" in n]


def main():
    print("=== armando el instalador ===")
    r = subprocess.run([sys.executable, "-I", os.path.join(RAIZ, "construir_instalador.py"), "--sin-zip"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok(r.returncode == 0 and os.path.isfile(os.path.join(INST, "Instalar-Moviola.bat")), "construir_instalador.py arma la carpeta", (r.stdout or r.stderr)[-120:].strip())
    if r.returncode != 0:
        return 1

    print("=== 1. los scripts ===")
    for nombre in ("instalar.ps1", "desinstalar.ps1", "idioma.ps1"):
        ruta = os.path.join(INST, "instalador", nombre)
        crudo = open(ruta, "rb").read()
        ok(crudo.startswith(b"\xef\xbb\xbf"), nombre + ": UTF-8 con BOM (sin BOM PowerShell 5 rompe las tildes)")
        ok(b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b""), nombre + ": fin de linea de Windows")
        c, s = ps(["-Command", "$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('%s',[ref]$null,[ref]$e); $e.Count" % ruta])
        ok(s.strip().endswith("0"), nombre + ": PowerShell lo lee sin errores de sintaxis", s.strip()[-80:])
    bat = open(os.path.join(INST, "Instalar-Moviola.bat"), "rb").read()
    ok(all(b < 128 for b in bat) and b"%*" in bat and b"instalar.ps1" in bat, "Instalar-Moviola.bat: ASCII y pasa los argumentos (%*) al script")
    ok(os.path.isfile(os.path.join(INST, "paquete", "moviola.ico")) and os.path.isfile(os.path.join(INST, "LEEME-INSTALADOR.txt")), "trae el icono y el LEEME")
    texto = open(os.path.join(INST, "instalador", "instalar.ps1"), encoding="utf-8-sig").read()
    shas = re.findall(r"sha\s*=\s*'([0-9a-f]+)'", texto)
    ok(len(shas) == 23 and all(re.fullmatch(r"[0-9a-f]{64}", s) for s in shas), "las 23 sumas SHA-256 fijadas (4 modelos, whisper, yt-dlp, Deno, DeepFilterNet, Real-ESRGAN, RIFE, YuNet, RVM, U2-Net, LaMa, Demucs, 2 de traducir y 6 de SAM 2) tienen forma de SHA-256", str(len(shas)))
    leeme = open(os.path.join(INST, "LEEME-INSTALADOR.txt"), encoding="utf-8-sig").read()
    documentadas = set(re.findall(r"(?<![\w-])-(Silencioso|SinWhisper|SinYtdlp|SinVoz|SinIAImagen|SinCaras|SinFondo|SinDemucs|SinTraducir|SinObjetos|SinWebView2|SinAccesos|SinEscritorio|SinAsociar|Forzar|Idioma|Destino|Whisper|Modelos|Modelo|DeepFilter|RealESRGAN|RIFE|Caras|Fondo|Demucs|Traducir|Objetos)", leeme))
    declaradas = set(re.findall(r"\[(?:switch|string|ValidateSet[^\]]*\]\[string)\]\$(\w+)", texto))
    ok(len(documentadas) == 28 and documentadas <= declaradas, "todas las opciones que explica el LEEME existen en instalar.ps1", str(sorted(documentadas - declaradas)))

    print("=== 2. instalar (sin internet) ===")
    destino = os.path.join(TMP, "Moviola")
    c, s = instalar(destino)
    ok(c == 0, "termina bien aunque no haya conexion", "codigo %s" % c)
    ok("No hay conexión" in s and "falta whisper-cli" in s, "avisa que sin conexion no pudo bajar whisper, el modelo ni yt-dlp y lo deja dicho")
    ok("no puedo bajar DeepFilterNet" in s and "Limpiar la voz (DeepFilterNet)" in s, "ni DeepFilterNet, y lo dice en el resumen")
    ok("no puedo bajar la IA para la imagen" in s and "IA para la imagen (Real-ESRGAN y RIFE)" in s, "ni Real-ESRGAN y RIFE, y también lo dice")
    ok("no puedo bajar el modelo para detectar caras" in s and "Caras (YuNet)" in s, "ni el modelo de caras, y también lo dice")
    ok("no puedo bajar el modelo para quitar el fondo" in s and "no puedo bajar el modelo para separar la voz" in s
       and "Quitar el fondo (RobustVideoMatting)" in s and "Separar voz y música (Demucs)" in s, "ni los de quitar el fondo y separar la voz")
    ok("no puedo bajar el modelo para seguir objetos" in s and "Seguir objetos (SAM 2)" in s, "ni el de seguir objetos")
    ok("no puedo bajar los modelos para traducir" in s and "Traducir subtítulos (Argos Translate)" in s, "ni los de traducir")
    ok(all(os.path.exists(os.path.join(destino, x)) for x in ("app.py", "moviola.py", "api", "motor", "web", "python/pythonw.exe", "bin/ffmpeg.exe", "bin/ffprobe.exe", "LICENSE.txt", "licencias", "Desinstalar-Moviola.bat", "instalador/desinstalar.ps1", ".moviola-instalado")),
       "quedan el programa, su Python, FFmpeg, las licencias y el desinstalador")
    import json
    man = json.load(open(os.path.join(destino, ".moviola-instalado"), encoding="utf-8"))
    version = re.search(r"^VERSION\s*=\s*'([^']+)'", open(os.path.join(RAIZ, "api", "base.py"), encoding="utf-8").read(), re.M).group(1)
    ok(man["version"] == version, "la marca anota la version instalada", man["version"])
    r = subprocess.run([os.path.join(destino, "python", "python.exe"), "-I", "-c", "import av, webview, PIL, numpy; print('importa')"], capture_output=True, text=True)
    ok("importa" in r.stdout, "el Python instalado importa av, pywebview y Pillow", (r.stderr or r.stdout)[-100:])
    # Aerografo viaja en la subcarpeta aerografo/ y arranca con el Python y el `motor` de Moviola; las fotos RAW y HEIC andan
    texto_ps = open(os.path.join(RAIZ, "instalador", "instalar.ps1"), encoding="utf-8-sig").read()
    ok("Nuevo-Acceso (Join-Path $inicio 'Aerografo.lnk')" not in texto_ps and "Remove-Item -LiteralPath (Join-Path $inicio 'Aerografo.lnk')" in texto_ps,
       "el instalador no crea el acceso «Aerografo» y saca el de una versión anterior")
    ok(all(os.path.exists(os.path.join(destino, "aerografo", x)) for x in ("app.py", "servidor.py", "fotos", "web", "recursos/aerografo.ico")), "Aerografo está en su subcarpeta")
    # se carga app.py como lo hace el acceso directo (sin sumar a mano ninguna carpeta al sys.path: el Python instalado no suma la del script)
    codigo = ("import runpy, sys, os; runpy.run_path(r'%s', run_name='probar'); import servidor, rawpy, pillow_heif, motor; "
              "from fotos import fondo; import urllib.request; ini = servidor.iniciar(); assert ini, 'sin servidor de Moviola'; "
              "assert b'Aerografo' in urllib.request.urlopen(ini[0], timeout=30).read(); ini[1](); "
              "print('motor de Moviola' if os.path.samefile(motor.__file__, r'%s') else 'MOTOR AJENO', motor.es_copia_repartida())"
              % (os.path.join(destino, "aerografo", "app.py"), os.path.join(destino, "motor", "__init__.py")))
    r = subprocess.run([os.path.join(destino, "python", "python.exe"), "-I", "-c", codigo], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=destino)
    ok(r.returncode == 0 and "motor de Moviola True" in r.stdout, "Aerografo importa (con rawpy, pillow_heif y el motor de Moviola) y sabe que es copia repartida", (r.stdout + r.stderr).strip()[-160:])
    r = subprocess.run([os.path.join(destino, "python", "python.exe"), os.path.join(destino, "moviola.py"), "herramientas"], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=destino)
    ok(destino.lower() in r.stdout.lower() and "ffmpeg" in r.stdout.lower(), "moviola.py herramientas encuentra el FFmpeg incluido", r.stdout.strip().splitlines()[0][:100] if r.stdout.strip() else r.stderr[-100:])

    print("=== 3. instalar de nuevo = actualizar ===")
    with open(os.path.join(destino, "ajustes.json"), "w", encoding="utf-8") as f:
        f.write('{"mio": true}')
    huerfano = os.path.join(destino, "motor", "viejo_que_ya_no_existe.py")
    open(huerfano, "w").write("x = 1\n")
    os.makedirs(os.path.join(destino, "cache"))
    open(os.path.join(destino, "cache", "algo.bin"), "wb").write(b"x")
    c, s = instalar(destino)
    ok(c == 0 and "la borro entera" in s and "Versión anterior" in s and "borrada" in s, "el segundo pase borra la version anterior y pone la nueva", "codigo %s" % c)
    ok(not os.path.exists(huerfano) and not os.path.exists(os.path.join(destino, "cache")), "no queda nada de la version anterior (ni archivos viejos ni la cache)")
    ok(os.path.isfile(os.path.join(DATOS, "ajustes.json")) and open(os.path.join(DATOS, "ajustes.json"), encoding="utf-8").read() == '{"mio": true}',
       "los ajustes que estaban al lado del programa se rescatan en %LOCALAPPDATA%\\Moviola")
    ok(not os.path.exists(os.path.join(destino, "ajustes.json")) and apartadas() == [], "y no queda la carpeta apartada", str(apartadas()))

    print("=== 3b. una instalacion que se corto a la mitad (sin la marca) ===")
    os.remove(os.path.join(destino, ".moviola-instalado"))
    app_py = os.path.join(destino, "api", "base.py")              # donde está la versión (antes de la 1.2.3, en app.py)
    viejo = re.sub(r"(?m)^VERSION\s*=\s*'[^']+'", "VERSION = '1.1.0'", open(app_py, encoding="utf-8").read())
    open(app_py, "w", encoding="utf-8").write(viejo)
    import time
    time.sleep(1.1)
    with open(os.path.join(destino, "ajustes.json"), "w", encoding="utf-8") as f:      # sin la marca, la app los guardaba aca
        f.write('{"mio": "nuevo"}')
    open(os.path.join(destino, "recuperacion.moviola"), "w", encoding="utf-8").write("{}")
    c, s = instalar(destino)
    ok(c == 0 and "Moviola 1.1.0 de una instalación que no llegó al final" in s and "la borro entera" in s,
       "reconoce una carpeta de Moviola sin la marca y la reemplaza", "codigo %s" % c)
    man = json.load(open(os.path.join(destino, ".moviola-instalado"), encoding="utf-8"))
    ok(man["version"] == version and "incompleta" not in man, "al terminar deja la marca completa", str(man)[:120])
    ok(open(os.path.join(DATOS, "ajustes.json"), encoding="utf-8").read() == '{"mio": "nuevo"}' and os.path.isfile(os.path.join(DATOS, "recuperacion.moviola")),
       "se rescatan los ajustes mas nuevos y la copia de recuperacion")

    print("=== 3c. si algo tiene tomada la carpeta, no se rompe nada ===")
    tomado = open(os.path.join(destino, "web", "index.html"), "rb")
    try:
        c, s = instalar(destino)
    finally:
        tomado.close()
    ok(c == 1 and "algo la está usando" in s, "avisa que la carpeta esta en uso", "codigo %s" % c)
    ok(os.path.isfile(os.path.join(destino, ".moviola-instalado")) and os.path.isfile(app_py) and apartadas() == [],
       "y la version anterior queda entera, como estaba")
    c, s = instalar(destino)
    ok(c == 0, "al soltarla, se instala bien", "codigo %s" % c)
    texto_ps = open(os.path.join(INST, "instalador", "instalar.ps1"), encoding="utf-8-sig").read()
    i_marca = texto_ps.find("incompleta = $true")
    i_whisper = texto_ps.find("[3/8]")
    ok(0 < i_marca < i_whisper, "la marca provisoria se escribe apenas se copian los archivos, antes de bajar whisper")

    print("=== 4. lo ajeno no se toca ===")
    ajena = os.path.join(TMP, "ajena")
    os.makedirs(ajena)
    open(os.path.join(ajena, "mis-cosas.txt"), "w").write("importante")
    c, s = instalar(ajena)
    ok(c == 1 and "no la toco" in s and os.path.isfile(os.path.join(ajena, "mis-cosas.txt")) and not os.path.exists(os.path.join(ajena, "app.py")),
       "una carpeta con archivos que no armo el instalador se rechaza y queda intacta")

    print("=== 5. reconoce lo que ya hay ===")
    os.makedirs(os.path.join(TMP, "whisper"))
    os.makedirs(os.path.join(TMP, "modelos"))
    open(os.path.join(TMP, "whisper", "whisper-cli.exe"), "wb").write(b"no es un programa de verdad")
    open(os.path.join(TMP, "modelos", "ggml-base.bin"), "wb").write(b"x")
    c, s = instalar(os.path.join(TMP, "Moviola2"))
    ok("whisper-cli ya está" in s and "Ya hay un modelo de whisper: ggml-base.bin" in s, "si whisper y un modelo ya estan, no los baja")

    print("=== 5b. en otro idioma ===")
    ok(all(os.path.isfile(os.path.join(INST, "instalador", "idiomas", c + ".json")) for c in ("textos", "es", "en", "pt-BR", "fr", "de", "it", "zh-CN", "ja", "ru")),
       "el instalador trae los mensajes en los 9 idiomas")
    c, s = instalar(os.path.join(TMP, "Moviola2"), "-Idioma", "en")
    ok(c == 0 and "Copying the files" in s and "whisper-cli is already there" in s and "No connection: I can't download DeepFilterNet." in s and "What got installed" in s
       and "Transcribe (whisper)" in s and "No connection: I can't download the face detection model." in s, "con -Idioma en, los mensajes salen en inglés", "codigo %s" % c)
    quedan = [x for x in ("No hay conexión", "Bajando", "Se omite", "Qué quedó", "ya está", "Copiando") if x in s]
    ok(not quedan, "y no queda ningún mensaje en castellano", str(quedan))
    ajustes = json.load(open(os.path.join(DATOS, "ajustes.json"), encoding="utf-8"))
    ok(ajustes.get("idioma") == "en" and ajustes.get("mio") == "nuevo", "el idioma queda guardado para Moviola, sin perder los demás ajustes", str(ajustes))
    c, s = instalar(os.path.join(TMP, "Moviola2"))
    ok(c == 0 and "What got installed" in s, "con -Silencioso y sin -Idioma usa el que ya estaba elegido", "codigo %s" % c)
    roto = os.path.join(TMP, "perfil-roto")
    os.makedirs(os.path.join(roto, "Moviola"))
    open(os.path.join(roto, "Moviola", "ajustes.json"), "w", encoding="utf-8").write("{roto")
    c, s = ps(["-File", os.path.join(INST, "instalador", "instalar.ps1"), "-Silencioso", "-SinAccesos", "-SinWebView2", "-Idioma", "de",
               "-Destino", os.path.join(TMP, "Moviola3"), "-Whisper", os.path.join(TMP, "whisper"), "-Modelos", os.path.join(TMP, "modelos")],
              {"LOCALAPPDATA": roto})
    ok(c == 0 and open(os.path.join(roto, "Moviola", "ajustes.json"), encoding="utf-8").read() == "{roto"
       and "Die gewählte Sprache ließ sich nicht speichern" in s, "un ajustes.json roto no se pisa: avisa y sigue", "codigo %s" % c)

    print("=== 6. desinstalar ===")
    # los accesos de la Moviola instalada de verdad (si hay) no se tocan: antes desinstalar una copia los borraba
    _ps = lambda: [os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Moviola")]
    def accesos_reales():
        out = []
        for d in _ps():
            if os.path.isdir(d):
                out += sorted(os.path.join(d, x) for x in os.listdir(d))
        c0, esc = ps(["-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"])
        lnk = os.path.join(esc.strip(), "Moviola.lnk")
        if os.path.isfile(lnk):
            out.append(lnk)
        return out
    antes_accesos = accesos_reales()
    c, s = ps(["-File", os.path.join(INST, "instalador", "desinstalar.ps1"), "-Destino", ajena, "-Silencioso"])      # el del instalador (no el instalado: ese siempre quita su propia carpeta)
    ok(c == 1 and os.path.isfile(os.path.join(ajena, "mis-cosas.txt")), "no borra una carpeta que no tiene la marca del instalador")
    c, s = ps(["-File", os.path.join(destino, "instalador", "desinstalar.ps1"), "-Silencioso"], {"LOCALAPPDATA": PERFIL})
    ok(c == 0 and not os.path.exists(destino), "desinstalar desde la carpeta instalada la borra entera (aunque el script viva adentro)", "codigo %s" % c)
    ok("Moviola was removed from this PC." in s, "y habla en el idioma que se eligió al instalar", (s.strip().splitlines() or [""])[-1][:80])
    ok(os.path.isdir(os.path.join(TMP, "Moviola2")) and os.path.isfile(os.path.join(TMP, "modelos", "ggml-base.bin")), "y no toca otra instalacion ni los modelos")
    ok(accesos_reales() == antes_accesos, "y no borra los accesos del menu Inicio ni del Escritorio de otra instalacion", "%s -> %s" % (antes_accesos, accesos_reales()))

    print("=== 7. basura ===")
    ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribio ultimo-error.log")
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)

    print()
    print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), ", ".join(fallos)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
