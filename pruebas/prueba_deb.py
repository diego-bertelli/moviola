# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El paquete para Linux (construir_deb.py) y lo que lo acompaña, probado desde Windows (sin dpkg):

  1. El .deb: el formato «ar» con sus tres partes en orden, la ficha (control) con los campos que pide dpkg, el md5sums que coincide,
     dueño root y permisos (programas 755, lo demás 644), sin .pyc, sin rutas raras ni datos personales, y cada .py compila con la
     sintaxis de Python 3.10 (Linux Mint 21).
  1b. Armado dos veces sale idéntico (la fecha de adentro es la del commit) y «--comprobar» compara uno ya armado con el código.
  2. Los scripts (postinst, prerm, postrm, los lanzadores): con «#!/bin/sh», fin de línea de Unix y sintaxis válida (sh -n, si hay sh).
  3. El .desktop y el tipo de archivo .moviola.
  4. Lo que cambia según el sistema: carpeta de programas y de datos, «.exe», la opción del grafo con FFmpeg 6 y los avisos.
  5. moviola-componentes: baja con un servidor local, verifica tamaño y suma (y no deja nada si no coinciden), no baja lo que no
     tiene suma, y al sacar de un .zip no escribe fuera de la carpeta.
Sin ventana. python pruebas/prueba_deb.py
"""
import ast
import gzip
import hashlib
import http.server
import io
import lzma
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import threading
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "linux"))

TMP = tempfile.mkdtemp(prefix="prueba-deb-")
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def leer_ar(ruta):
    with open(ruta, "rb") as f:
        datos = f.read()
    assert datos[:8] == b"!<arch>\n"
    i, partes = 8, []
    while i < len(datos):
        cab = datos[i:i + 60]
        nombre = cab[:16].decode().strip().rstrip("/")
        tam = int(cab[48:58].decode().strip())
        assert cab[58:60] == b"`\n"
        partes.append((nombre, datos[i + 60:i + 60 + tam], cab))
        i += 60 + tam + (tam % 2)
    return partes


def parte_deb():
    print("=== 1. el .deb ===")
    import construir_deb
    ruta = construir_deb.armar(os.path.join(TMP, "moviola.deb"))
    partes = leer_ar(ruta)
    ok([p[0] for p in partes] == ["debian-binary", "control.tar.gz", "data.tar.xz"], "las tres partes, en el orden que pide dpkg",
       str([p[0] for p in partes]))
    ok(partes[0][1] == b"2.0\n", "debian-binary dice 2.0")
    ok(all(len(p[2]) == 60 for p in partes), "cabeceras ar de 60 bytes")

    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(partes[1][1]))) as t:
        ctl = {m.name: (m, t.extractfile(m).read() if m.isfile() else None) for m in t.getmembers()}
    ficha = ctl["./control"][1].decode()
    campos = dict(linea.split(": ", 1) for linea in ficha.splitlines() if ": " in linea and not linea.startswith(" "))
    v = construir_deb.version()
    ok(all(k in campos for k in ("Package", "Version", "Architecture", "Maintainer", "Description", "Depends", "Installed-Size")),
       "la ficha tiene los campos obligatorios", ", ".join(campos))
    ok(campos.get("Package") == "moviola" and campos.get("Version") == v and campos.get("Architecture") == "amd64",
       "moviola %s para amd64" % v)
    ok("ffmpeg" in campos["Depends"] and "gir1.2-webkit2-4.1 | gir1.2-webkit2-4.0" in campos["Depends"] and "python3-venv" in campos["Depends"],
       "depende de ffmpeg, WebKit (4.1 o 4.0) y python3-venv")
    ok("python3-setuptools" in campos["Depends"] and "python3-wheel" in campos["Depends"],
       "depende de python3-setuptools y python3-wheel (sin wheel, el setuptools 68 de Mint 22 no arma proxy-tools)")
    ok(ficha.endswith("\n") and "\r" not in ficha, "la ficha termina en salto de línea y sin \\r")
    for s in ("./postinst", "./prerm", "./postrm"):
        m = ctl[s][0]
        ok(m.mode == 0o755 and m.uid == 0 and ctl[s][1].startswith(b"#!/bin/sh\n") and b"\r" not in ctl[s][1],
           "%s: 755, root, #!/bin/sh y sin \\r" % s[2:])
    ok(all(x in campos["Depends"] for x in ("debconf", "git", "cmake", "build-essential")),
       "depende de debconf (el cartel) y de git, cmake y build-essential (compilar whisper.cpp al instalar)")
    ok("./config" in ctl and ctl["./config"][0].mode == 0o755 and b"db_input high moviola/aviso" in ctl["./config"][1],
       "config: muestra el aviso antes de instalar")
    pl = ctl["./templates"][1].decode("utf-8") if "./templates" in ctl else ""
    ok(pl.startswith("Template: moviola/aviso\nType: note\nDescription: ") and "\r" not in pl and "boolean" not in pl,
       "templates: un aviso, no una pregunta (se instala todo sin preguntar)")
    cuerpo = pl.split("Description: ", 1)[-1].splitlines()[1:]
    ok(cuerpo and all(r.startswith(" ") for r in cuerpo), "templates: el texto largo con el formato de debconf")
    sys.path.insert(0, os.path.join(RAIZ, "linux"))
    import moviola_componentes as mc
    renglones, total = mc.cartel()
    ok(len(renglones) == len(mc.componentes(mc.MODELO_POR_DEFECTO)) and all(("  - " + r) in pl for r in renglones),
       "el cartel nombra TODOS los componentes, cada uno con su peso", "%d renglones" % len(renglones))
    ok(("Total de los componentes: unos " + mc.megas(total)) in pl and total == sum(d[2] for d in mc.descargas_previstas()) and total > 1e9
       and "150 MB" in pl and ("unos " + mc.megas(total + 150e6)) in pl.splitlines()[2],
       "y dice el total, también sumando las bibliotecas de Python en el título", mc.megas(total))

    with tarfile.open(fileobj=io.BytesIO(lzma.decompress(partes[2][1]))) as t:
        miembros = t.getmembers()
        contenido = {m.name[2:]: t.extractfile(m).read() for m in miembros if m.isfile()}
    ok(all(m.uid == 0 and m.gid == 0 and m.uname == "root" for m in miembros), "todo es de root")
    con_cr = [n for n, d in contenido.items() if n.endswith((".py", ".js", ".css", ".html", ".json")) and b"\r\n" in d]
    ok(not con_cr, "los textos van con fin de línea de Unix", ", ".join(con_cr[:5]))
    ok(all(m.name.startswith("./") and ".." not in m.name.split("/") and "\\" not in m.name for m in miembros), "rutas limpias")
    programas = {"usr/bin/moviola", "usr/bin/moviola-cli", "usr/bin/moviola-componentes"}
    ok(all((m.mode == 0o755) == (m.isdir() or m.name[2:] in programas) for m in miembros), "programas y carpetas 755, lo demás 644")
    for n in ("opt/moviola/app.py", "opt/moviola/api/base.py", "opt/moviola/motor/proyecto.py", "opt/moviola/web/index.html",
              "opt/moviola/moviola_componentes.py", "opt/moviola/requirements-linux.txt", "opt/moviola/LICENSE", "opt/moviola/.moviola-deb",
              "usr/share/applications/moviola.desktop", "usr/share/mime/packages/moviola.xml",
              "usr/share/icons/hicolor/256x256/apps/moviola.png", "usr/share/doc/moviola/copyright",
              "opt/moviola/aerografo/app.py", "opt/moviola/aerografo/servidor.py", "opt/moviola/aerografo/fotos/__init__.py",
              "opt/moviola/aerografo/fotos/proyecto.py", "opt/moviola/aerografo/web/index.html",
              ):
        ok(n in contenido, "trae " + n)
    ok(not [n for n in contenido if "aerografo" in n.lower() and not n.startswith("opt/moviola/aerografo/")],
       "el modo Fotos no tiene acceso propio: ni /usr/bin/aerografo, ni .desktop, ni ícono")
    ok(not any(n.startswith("opt/moviola/aerografo/") and n.endswith(".ico") for n in contenido),
       "Aerografo sin el .ico de Windows")
    # Aerografo carga el `motor` de Moviola que está en la carpeta de arriba (opt/moviola), y su propio paquete se llama `fotos`:
    # si hubiera un `motor` dentro de aerografo/ taparía al de Moviola.
    ok(not any(n.startswith("opt/moviola/aerografo/motor") for n in contenido), "Aerografo no trae un `motor` propio que tape al de Moviola")
    ok("opt/moviola/motor/__init__.py" in contenido and b".moviola-deb" in contenido["opt/moviola/motor/__init__.py"],
       "el motor de Moviola reconoce la copia del .deb (para que Aerografo sepa que está repartido)")
    # las bibliotecas fijadas de Linux: cada una con versión exacta y sumas; Aerografo necesita estas dos
    req = contenido["opt/moviola/requirements-linux.txt"].decode()
    import re as _re
    fijadas = dict(_re.findall(r"^([a-z0-9-]+)==(\S+) \\$", req, _re.M))
    ok("rawpy" in fijadas and "pillow-heif" in fijadas and all(len(_re.findall("--hash=sha256:[0-9a-f]{64}", b)) >= 3
       for b in _re.findall(r"^(?:rawpy|pillow-heif)==.*?(?=^\S|\Z)", req, _re.M | _re.S)),
       "requirements-linux.txt fija rawpy y pillow-heif, con una suma por cada Python (3.12, 3.13 y 3.14)")
    # pillow-heif 1.9 pide Pillow >= 13; con Pillow 12 hay que usar la 1.8 (si alguien sube una sin la otra, pip no puede instalar)
    p_mayor = int(fijadas["pillow"].split(".")[0]); h_menor = int(fijadas["pillow-heif"].split(".")[1])
    ok(p_mayor >= 13 or h_menor <= 8, "pillow-heif y Pillow fijados son compatibles entre sí",
       "pillow %s + pillow-heif %s" % (fijadas["pillow"], fijadas["pillow-heif"]))
    ok(not any(n.endswith((".pyc", ".pyo")) or "__pycache__" in n for n in contenido), "sin .pyc ni __pycache__")
    md5 = dict(reversed(linea.split("  ", 1)) for linea in ctl["./md5sums"][1].decode().splitlines())
    ok(set(md5) == set(contenido) and all(hashlib.md5(contenido[n]).hexdigest() == md5[n] for n in contenido),
       "md5sums lista cada archivo con su suma")
    ok(abs(int(campos["Installed-Size"]) - sum(len(c) for c in contenido.values()) // 1024) <= 1, "Installed-Size en KB")

    # lo de la PC donde se arma: el nombre de usuario, la carpeta de arriba del proyecto y una ruta de OneDrive (sin escribirlos: el repo es publico).
    # La palabra suelta no se busca: el programa la nombra a proposito (los archivos que OneDrive tiene solo en la nube); lo que no puede
    # quedar es una ruta que la lleve, como «\OneDrive\Escritorio».
    # Un nombre de cuenta genérico (root en un contenedor o en CI) no es un dato personal y aparece en cualquier CSS («:root»):
    # ahí se busca la carpeta personal entera en vez del nombre suelto.
    casa = os.path.expanduser("~")
    usuario = os.path.basename(casa)
    privados = [x.encode() for x in {casa if usuario.lower() in ("root", "runner", "user", "ubuntu", "admin") else usuario,
                                     os.path.dirname(os.path.dirname(AQUI)), "\\OneDrive", "/OneDrive", "OneDrive\\", "OneDrive/"} if len(x) > 3]
    con_datos = [n for n, c in contenido.items() for p in privados if p in c]
    ok(not con_datos, "sin datos personales ni rutas de esta PC", str(con_datos[:5]))

    malos = []
    for n, c in contenido.items():
        if n.endswith(".py"):
            try:
                ast.parse(c.decode("utf-8"), filename=n, feature_version=(3, 10))
            except SyntaxError as e:
                malos.append("%s: %s" % (n, e))
    ok(not malos, "cada .py compila con la sintaxis de Python 3.10", "; ".join(malos[:3]))
    return contenido


def parte_repetible(ruta):
    """El paquete se puede repetir y comprobar: la fecha de adentro es la del commit, no la hora del armado."""
    print("=== 1b. el mismo código da el mismo .deb ===")
    import construir_deb
    reloj, antes = construir_deb.time.time, os.environ.get("SOURCE_DATE_EPOCH")
    try:
        os.environ["SOURCE_DATE_EPOCH"] = "1700000000"
        construir_deb.time.time = lambda: 1.0e9
        uno = open(construir_deb.armar(os.path.join(TMP, "uno.deb")), "rb").read()
        construir_deb.time.time = lambda: 2.0e9
        dos = open(construir_deb.armar(os.path.join(TMP, "dos.deb")), "rb").read()
        ok(uno == dos, "armado dos veces, con el reloj en otra hora, sale idéntico byte a byte")
        partes = leer_ar(os.path.join(TMP, "uno.deb"))
        with tarfile.open(fileobj=io.BytesIO(lzma.decompress(partes[2][1]))) as t:
            fechas = {m.mtime for m in t.getmembers()}
        ok(fechas == {1700000000} and all(int(p[2][16:28].decode().strip()) == 1700000000 for p in partes),
           "y todas las fechas de adentro son la pedida (SOURCE_DATE_EPOCH)", str(sorted(fechas)[:3]))
        del os.environ["SOURCE_DATE_EPOCH"]
        git = shutil.which("git")
        r = subprocess.run([git, "-C", RAIZ, "log", "-1", "--format=%ct"], capture_output=True, text=True) if git else None
        if r is not None and r.returncode == 0 and r.stdout.strip().isdigit():
            ok(construir_deb.fecha_del_paquete() == int(r.stdout.strip()), "sin esa variable, la fecha es la del último commit")
        else:
            print("  SALTEADA  la fecha del último commit (esta copia no es un repositorio de git, o no hay git)")
            ok(construir_deb.fecha_del_paquete() == 2000000000, "sin git, la fecha es la hora del armado")
    finally:
        construir_deb.time.time = reloj
        if antes is None:
            os.environ.pop("SOURCE_DATE_EPOCH", None)
        else:
            os.environ["SOURCE_DATE_EPOCH"] = antes

    # comprobar un .deb ya armado contra el código: lo que se hace con el publicado antes de dar por buena una versión
    ok(construir_deb.comprobar(ruta) == [], "comprobar: el .deb recién armado es el que sale de este código", str(construir_deb.comprobar(ruta)[:3]))
    ok(construir_deb.comprobar(os.path.join(TMP, "uno.deb")) == [], "y no depende de la fecha con que se armó")
    real = construir_deb.archivos_del_programa
    try:
        lista = real()
        tocado = next(i for i, (r, c, m) in enumerate(lista) if r == "opt/moviola/app.py")
        sacado = next(i for i, (r, c, m) in enumerate(lista) if r == "opt/moviola/LICENSE")
        otra = [(r, (c + b"# otro\n") if i == tocado else c, m) for i, (r, c, m) in enumerate(lista) if i != sacado]
        otra.append(("opt/moviola/nuevo.py", b"pass\n", 0o644))
        otra = [(r, c, 0o755 if r == "opt/moviola/moviola.py" else m) for r, c, m in otra]
        construir_deb.archivos_del_programa = lambda: otra
        dif = construir_deb.comprobar(ruta)
    finally:
        construir_deb.archivos_del_programa = real
    esperadas = {"data: opt/moviola/app.py: distinto contenido", "data: opt/moviola/LICENSE: está en el .deb y no en este código",
                 "data: opt/moviola/nuevo.py: falta en el .deb", "data: opt/moviola/moviola.py: permisos 644, esperaba 755",
                 "control: control: distinto contenido", "control: md5sums: distinto contenido"}
    ok(set(dif) == esperadas, "con el código cambiado dice qué archivo cambió, cuál falta, cuál sobra y qué permiso es otro", str(sorted(set(dif) ^ esperadas)[:4]))
    roto = os.path.join(TMP, "roto.deb")
    with open(roto, "wb") as f:
        f.write(b"esto no es un paquete")
    try:
        construir_deb.comprobar(roto)
        ok(False, "comprobar: un archivo que no es un .deb da un error claro")
    except ValueError as e:
        ok("no es un .deb" in str(e), "comprobar: un archivo que no es un .deb da un error claro", str(e))
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(RAIZ, "construir_deb.py"), "--comprobar", ruta], capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok(r.returncode == 0 and "Es el paquete que sale de este código" in r.stdout, "desde la consola: --comprobar dice que es el mismo", (r.stdout + r.stderr)[-200:])
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(RAIZ, "construir_deb.py"), "--comprobar", roto], capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok(r.returncode != 0 and "No pude leer" in (r.stdout + r.stderr), "y con un archivo que no sirve termina con error, sin traza", (r.stdout + r.stderr)[-200:])


def parte_scripts(contenido):
    print("=== 2. los scripts ===")
    sh = shutil.which("sh")
    for n in ("usr/bin/moviola", "usr/bin/moviola-cli", "usr/bin/moviola-componentes"):
        c = contenido[n]
        ok(c.startswith(b"#!/bin/sh\n") and b"\r" not in c and b"/opt/moviola/venv/bin/python" in c, n + ": sh, sin \\r, usa el venv")
    if not sh:
        print("  (sin sh en esta PC: no reviso la sintaxis)")
        return
    for n in ("postinst", "prerm", "postrm", "moviola", "moviola-cli", "moviola-componentes"):
        r = subprocess.run([sh, "-n", os.path.join(RAIZ, "linux", n)], capture_output=True, text=True)
        ok(r.returncode == 0, "sh -n " + n, r.stderr.strip()[:120])
    pi = open(os.path.join(RAIZ, "linux", "postinst"), encoding="utf-8").read()
    ok("--system-site-packages" in pi and "requirements-linux.txt" in pi and "exit 1" in pi,
       "postinst arma el venv con los paquetes del sistema (GTK) y falla claro si pip no puede")
    ok(". /usr/share/debconf/confmodule" in pi and all(">&2" in r or ">/dev/null" in r for r in pi.splitlines() if r.strip().startswith("echo ")),
       "postinst usa debconf y todo lo que le dice a la persona va por la salida de errores")
    ok(pi.index(': > "$LISTO"') < pi.index("moviola-componentes --todo' </dev/null >&2 || ") and "db_get" not in pi,
       "los componentes se bajan al final, sin preguntar, como quien instala y sin frenar la instalación si algo falla")
    ok(all(x in pi for x in ("SUDO_USER", "PKEXEC_UID", "loginctl list-sessions", "$3 >= 1000")),
       "postinst busca quién instala: sudo, pkexec, la sesión gráfica en uso o la única persona de la PC")
    if os.name != "nt":
        with tempfile.TemporaryDirectory() as t:
            fn = pi[pi.index("# --- quien_instala: inicio"):pi.index("# --- quien_instala: fin")] + "\nquien_instala\n"
            guion = os.path.join(t, "q.sh")
            open(guion, "w", encoding="utf-8").write(fn)
            os.makedirs(os.path.join(t, "bin"))
            falso = os.path.join(t, "bin", "loginctl")
            open(falso, "w").write("#!/bin/sh\ncase \"$1\" in list-sessions) echo 'c1 120 lightdm seat0 tty7'; echo ' 3 1000 ana seat0 tty7';;\n"
                                   " show-session) case \"$2\" in c1) printf 'Name=lightdm\\nActive=no\\nClass=greeter\\nRemote=no\\nType=x11\\n';;\n"
                                   " 3) printf 'Name=ana\\nActive=yes\\nClass=user\\nRemote=no\\nType=x11\\n';; esac;; esac\n")
            os.chmod(falso, 0o755)
            limpio = {k: v for k, v in os.environ.items() if k not in ("SUDO_USER", "PKEXEC_UID")}
            q = lambda **e: subprocess.run([sh, guion], capture_output=True, text=True, env=dict(limpio, **e)).stdout.strip()   # noqa: E731
            ok(q(SUDO_USER="pepe") == "pepe", "quien instala con sudo: ese usuario")
            ok(q(PATH=os.path.join(t, "bin") + os.pathsep + limpio.get("PATH", "")) == "ana",
               "instalador gráfico (ni sudo ni pkexec): el dueño de la sesión gráfica en uso, no el de la pantalla de ingreso")
    marca = ".moviola-listo"
    ok(pi.index('rm -f "$LISTO"') < pi.index("pip install") < pi.index("import av, numpy") < pi.index(': > "$LISTO"'),
       "postinst borra la marca al empezar y la deja recién cuando las bibliotecas cargan")
    ok("rawpy" in pi and "pillow_heif" in pi and pi.index("rawpy") < pi.index(': > "$LISTO"'),
       "postinst comprueba que cargan rawpy y pillow_heif (Aerografo) antes de dar la instalación por lista")
    for n in ("usr/bin/moviola", "usr/bin/moviola-cli"):
        c = contenido[n].decode()
        ok(marca in c and "no terminó de instalarse" in c and c.index(marca) < c.index("exec "),
           n + ": si la instalación quedó a medias lo dice, en vez de mostrar un error de Python")
    if os.name != "nt":
        lanzador = open(os.path.join(RAIZ, "linux", "moviola"), encoding="utf-8").read()
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "bin"))
            casa = os.path.join(t, "casa")
            escritorio = os.path.join(casa, "Escritorio")
            os.makedirs(escritorio)
            falso = os.path.join(t, "bin", "python")
            with open(falso, "w") as fh:
                fh.write("#!/bin/sh\necho ARRANCO\n")
            os.chmod(falso, 0o755)
            guion = os.path.join(t, "moviola")
            with open(guion, "w", encoding="utf-8") as fh:
                fh.write(lanzador.replace("/opt/moviola/venv", t)
                         .replace("/usr/share/applications/moviola.desktop", os.path.join(RAIZ, "linux", "moviola.desktop"))
                         .replace('[ "$(id -u)" != 0 ]', "true")           # para poder probarlo también como root
                         .replace("/usr/bin/moviola-componentes", os.path.join(t, "bin", "componentes"))
                         .replace("x-terminal-emulator", "terminal-de-mentira"))
            for nombre, cuerpo in (("componentes", 'if [ "$1" = --faltan ]; then [ -e "%s/completo" ]; exit $?; fi\n' % t),
                                   ("terminal-de-mentira", 'echo "$@" >> "%s/terminal.txt"\n' % t)):
                with open(os.path.join(t, "bin", nombre), "w") as fh:
                    fh.write("#!/bin/sh\n" + cuerpo)
                os.chmod(os.path.join(t, "bin", nombre), 0o755)
            entorno = dict(os.environ, HOME=casa, XDG_DATA_HOME=os.path.join(casa, "datos"),
                           PATH=os.path.join(t, "bin") + ":/usr/bin:/bin")
            entorno.pop("XDG_CONFIG_HOME", None)
            correr = lambda *a: subprocess.run([sh, guion, *a], capture_output=True, text=True, env=entorno)   # noqa: E731
            icono = os.path.join(escritorio, "moviola.desktop")
            r = correr()
            ok(r.returncode == 1 and "no terminó de instalarse" in r.stderr and "ARRANCO" not in r.stdout,
               "con el entorno creado pero sin la marca, el lanzador avisa y no arranca", (r.stdout + r.stderr).strip()[:120])
            ok(not os.path.exists(icono), "y no deja nada en el Escritorio")
            open(os.path.join(t, marca), "w").close()
            r = correr()
            ok(r.returncode == 0 and "ARRANCO" in r.stdout, "con la marca, arranca", (r.stdout + r.stderr).strip()[:120])
            ok(os.path.isfile(icono) and os.access(icono, os.X_OK) and "Exec=moviola" in open(icono, encoding="utf-8").read(),
               "la primera vez deja «Moviola» en el Escritorio, ejecutable")
            pedido = os.path.join(t, "terminal.txt")
            time.sleep(0.5)
            dicho = open(pedido).read().split() if os.path.exists(pedido) else []
            ok(dicho[:1] == ["-e"] and dicho[-1:] == ["--primera-vez"] and dicho[1].endswith("componentes"),
               "si faltan componentes, la primera vez los baja sola, en una terminal y sin preguntar", str(dicho))
            os.remove(icono)
            correr()
            time.sleep(0.5)
            ok(len(open(pedido).read().splitlines()) == 1, "y no insiste cada vez que se abre (una vez por día)")
            open(os.path.join(t, "completo"), "w").close()
            os.remove(os.path.join(casa, "datos", "moviola", ".componentes-intento"))
            os.remove(pedido)
            correr()
            time.sleep(0.5)
            ok(not os.path.exists(pedido) and os.path.exists(os.path.join(casa, "datos", "moviola", ".componentes-completos")),
               "con todos los componentes, no abre nada y lo anota para no mirar más")
            ok(not os.path.exists(icono), "si el usuario lo borra, no vuelve a aparecer")
            r = correr("--acceso-directo")
            ok(r.returncode == 0 and os.path.isfile(icono) and "ARRANCO" not in r.stdout, "«moviola --acceso-directo» lo rehace, sin abrir Moviola")
            shutil.rmtree(escritorio)
            shutil.rmtree(os.path.join(casa, "datos"))
            r = correr()
            ok(r.returncode == 0 and "ARRANCO" in r.stdout, "sin carpeta de Escritorio, arranca igual", (r.stdout + r.stderr).strip()[:120])
        ok("--acceso-directo-primera-vez" in pi and "SUDO_USER" in pi and "PKEXEC_UID" in pi and "|| true" in pi,
           "postinst deja el acceso directo a quien instala (sudo o pkexec) y nunca frena la instalación")

def parte_escritorio(contenido):
    print("=== 3. el menú y el tipo de archivo ===")
    d = contenido["usr/share/applications/moviola.desktop"].decode()
    ok(d.startswith("[Desktop Entry]\n"), ".desktop empieza con [Desktop Entry]")
    claves = dict(linea.split("=", 1) for linea in d.splitlines()[1:] if "=" in linea)
    ok(claves.get("Type") == "Application" and claves.get("Exec", "").startswith("moviola ") and claves.get("Icon") == "moviola",
       "Type, Exec y Icon")
    ok("application/x-moviola" in claves.get("MimeType", "") and claves.get("Categories", "").endswith(";"),
       "abre los proyectos .moviola; Categories termina en ;")
    import xml.etree.ElementTree as ET
    x = ET.fromstring(contenido["usr/share/mime/packages/moviola.xml"])
    ns = "{http://www.freedesktop.org/standards/shared-mime-info}"
    t = x.find(ns + "mime-type")
    ok(t is not None and t.get("type") == "application/x-moviola" and t.find(ns + "glob").get("pattern") == "*.moviola",
       "el tipo application/x-moviola es *.moviola")
    from PIL import Image
    im = Image.open(io.BytesIO(contenido["usr/share/icons/hicolor/256x256/apps/moviola.png"]))
    ok(im.size == (256, 256) and im.format == "PNG", "ícono PNG de 256x256")


def parte_aerografo_desplegado(contenido):
    """Desempaqueta lo que trae el .deb en una carpeta y arranca Aerografo desde ahí, como lo hace Moviola al montarlo (con el Python
    del entorno, que no suma la carpeta del script al camino de búsqueda). Detecta lo que falte en el paquete: un archivo que no
    se copió, o un `import` que solo andaba desde el proyecto. Necesita numpy, Pillow, rawpy y pillow-heif en este Python."""
    print("=== 3c. Aerografo desempaquetado del .deb ===")
    try:
        import numpy, PIL, rawpy, pillow_heif  # noqa: F401
    except ImportError as e:
        print("  (este Python no tiene %s: no pruebo Aerografo desempaquetado)" % e.name)
        return
    raiz = os.path.join(TMP, "deb-desempaquetado")
    for n, datos in contenido.items():
        if n.startswith("opt/moviola/") and "/venv/" not in n:
            destino = os.path.join(raiz, *n.split("/"))
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            with open(destino, "wb") as f:
                f.write(datos)
    opt = os.path.join(raiz, "opt", "moviola")
    codigo = (
        "import runpy, sys, os, threading, urllib.request\n"
        "runpy.run_path(r'%s', run_name='probar')\n"
        "import servidor, motor\n"
        "assert os.path.samefile(motor.__file__, r'%s'), 'MOTOR AJENO: ' + motor.__file__\n"
        "assert motor.es_copia_repartida(), 'no se reconoce como copia repartida'\n"
        "srv, token, _ = servidor.crear(0)\n"
        "threading.Thread(target=srv.serve_forever, daemon=True).start()\n"
        "html = urllib.request.urlopen('http://127.0.0.1:%%d/%%s/' %% (srv.server_address[1], token), timeout=30).read().decode()\n"
        "srv.shutdown()\n"
        "ini = servidor.iniciar()\n"
        "assert ini, 'no encuentra el servidor de Moviola'\n"
        "html2 = urllib.request.urlopen(ini[0], timeout=30).read().decode()\n"
        "ini[1]()\n"
        "print('PAGINA' if 'Aerografo' in html and 'data-p=\"resolucion\"' in html and html2 == html else 'PAGINA MALA')\n"
        % (os.path.join(opt, "aerografo", "app.py"), os.path.join(opt, "motor", "__init__.py")))
    env = dict(os.environ, AEROGRAFO_DATOS=os.path.join(TMP, "aero-datos"))
    env.pop("PYTHONPATH", None)
    r = subprocess.run([sys.executable, "-I", "-c", codigo], capture_output=True, text=True, timeout=180, env=env, cwd=TMP)
    ok(r.returncode == 0 and "PAGINA" in r.stdout.split() and "MALA" not in r.stdout,
       "Aerografo arranca desde lo desempaquetado, con el motor de Moviola, y sirve su página", (r.stderr or r.stdout).strip()[-300:])


def parte_sistema():
    print("=== 4. lo que cambia según el sistema ===")
    import motor
    nombre = os.name
    viejo_mayor = list(motor._ffmpeg_mayor)
    xdg = os.environ.pop("XDG_DATA_HOME", None)
    try:
        os.name = "posix"
        casa = os.path.expanduser("~")
        ok(motor.carpeta_datos_usuario() == os.path.join(casa, ".local", "share", "moviola"), "Linux: datos en ~/.local/share/moviola",
           motor.carpeta_datos_usuario())
        ok(motor.carpeta_programas() == os.path.join(casa, ".local", "share", "moviola", "programas"),
           "Linux: programas en ~/.local/share/moviola/programas")
        os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
        ok(motor.carpeta_datos_usuario() == os.path.join(TMP, "xdg", "moviola"), "respeta XDG_DATA_HOME")
        t = motor.como_conseguir("Caras", "m.onnx", "YuNet")
        ok("moviola-componentes" in t and "LOCALAPPDATA" not in t, "Linux: el aviso dice moviola-componentes", t)
        ok("moviola-componentes" in motor.falta_componente(), "y «Acerca de» también")
        motor._ffmpeg_mayor[:] = [6]
        ok(motor.opcion_grafo_en_archivo() == "-filter_complex_script", "FFmpeg 6: -filter_complex_script")
        motor._ffmpeg_mayor[:] = [7]
        ok(motor.opcion_grafo_en_archivo() == "-/filter_complex", "FFmpeg 7: -/filter_complex")
        motor._ffmpeg_mayor[:] = [None]
        ok(motor.opcion_grafo_en_archivo() == "-/filter_complex", "sin saber la versión: la nueva")
    finally:
        os.name = nombre
        motor._ffmpeg_mayor[:] = viejo_mayor
        os.environ.pop("XDG_DATA_HOME", None)
        if xdg is not None:
            os.environ["XDG_DATA_HOME"] = xdg
    if os.name == "nt":
        ok("LOCALAPPDATA" in motor.como_conseguir("Caras", "m.onnx", "YuNet"), "Windows: el aviso sigue igual")
    ok(motor.EXE == ".exe" if os.name == "nt" else motor.EXE == "", "el final de los programas según el sistema")
    from motor import gpu
    ok("vaapi" not in gpu.ACELERADORES if os.name == "nt" else "vaapi" in gpu.ACELERADORES, "aceleradores de este sistema")


class _Servidor(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def parte_componentes():
    print("=== 5. moviola-componentes ===")
    import moviola_componentes as mc
    web = os.path.join(TMP, "web")
    os.makedirs(web)
    datos = os.urandom(300000)
    open(os.path.join(web, "modelo.bin"), "wb").write(datos)
    sha = hashlib.sha256(datos).hexdigest()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: _Servidor(*a, directory=web, **k))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/modelo.bin" % srv.server_address[1]
    try:
        destino = os.path.join(TMP, "prog", "a", "modelo.bin")
        mc.bajar(url, destino, len(datos), sha)
        ok(os.path.isfile(destino) and mc.suma(destino) == sha and not os.path.exists(destino + ".parcial"), "baja y verifica la suma")
        otro = os.path.join(TMP, "prog", "b", "modelo.bin")
        for etiqueta, tam, s in (("una suma distinta", len(datos), "0" * 64), ("un tamaño distinto", len(datos) + 1, sha)):
            try:
                mc.bajar(url, otro, tam, s)
                ok(False, "con %s no lo instala" % etiqueta)
            except mc.Falla:
                ok(not os.path.exists(otro) and not os.path.exists(otro + ".parcial"), "con %s no lo instala ni deja nada" % etiqueta)
        try:
            mc.bajar(url, otro, len(datos), None)
            ok(False, "sin suma no baja nada")
        except mc.Falla as e:
            ok("suma" in str(e) and not os.path.exists(otro), "sin suma no baja nada")
    finally:
        srv.shutdown()

    z = os.path.join(TMP, "argos.zip")
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("en_es/metadata.json", "{}")
        f.writestr("en_es/model/model.bin", "x")
        f.writestr("en_es/stanza/tokenizer.pt", "x")
        f.writestr("en_es/README.md", "x")
    carpeta = os.path.join(TMP, "argos")
    n = mc.extraer_partes(z, carpeta, "en_es/", mc.ARGOS_QUEDARSE)
    ok(n == 3 and os.path.isfile(os.path.join(carpeta, "model", "model.bin")) and not os.path.exists(os.path.join(carpeta, "stanza")),
       "del .zip saca solo lo que usa Moviola, sin el prefijo")
    malo = os.path.join(TMP, "malo.zip")
    with zipfile.ZipFile(malo, "w") as f:
        f.writestr("model/../../afuera.txt", "x")
    try:
        mc.extraer_partes(malo, os.path.join(TMP, "dentro"), "", ["model"])
        ok(False, "un .zip con «..» no escribe fuera de la carpeta")
    except mc.Falla:
        ok(not os.path.exists(os.path.join(TMP, "afuera.txt")), "un .zip con «..» no escribe fuera de la carpeta")
    ok(all(len(c[2]) == 64 for c in mc.CATALOGO.values()) and len(mc.YTDLP[2]) == 64 and len(mc.WHISPER_COMMIT) == 40
       and all(c[2] and len(c[2]) == 64 for c in (mc.DEEPFILTER, mc.ESRGAN, mc.RIFE, mc.U2NET, mc.LAMA)),
       "los modelos, yt-dlp, DeepFilterNet, Real-ESRGAN, RIFE, U²-Net, LaMa y whisper.cpp tienen su suma o su commit")
    ok(all(x in [c[0] for c in mc.componentes(mc.MODELO_POR_DEFECTO)] for x in ("u2net", "lama")),
       "u2net y lama (Aerografo) son componentes: se bajan con «--todo» y con «--solo»")
    ok("/resolve/main/" not in mc.LAMA[0] and len(mc.LAMA[0].split("/resolve/")[1].split("/")[0]) == 40,
       "LaMa se baja de una revisión fija del repositorio, no de «main»")
    ok("/resolve/main/" not in mc.URL_MODELOS and len(mc.URL_MODELOS.split("/resolve/")[1].split("/")[0]) == 40,
       "los modelos de whisper se bajan de una revisión fija del repositorio, no de «main»")
    ok(mc.main(["--lista"]) == 2 if os.name == "nt" else True, "en Windows dice que es para Linux")


def main():
    try:
        contenido = parte_deb()
        parte_repetible(os.path.join(TMP, "moviola.deb"))
        parte_scripts(contenido)
        parte_escritorio(contenido)
        parte_aerografo_desplegado(contenido)
        parte_sistema()
        parte_componentes()
    except Exception:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
