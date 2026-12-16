# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los modelos de subtítulos que el teléfono baja desde la app (motor/componentes.py y los métodos modelo_* de la API).

Uso:  python -I pruebas/prueba_componentes.py

No sale a internet: en el lugar de la conexión va una de mentira, que entrega un «modelo» de 3 MB y que puede cortarse,
no aceptar que se siga desde la mitad, o mandar otra cosa. Se comprueba:

  1. que el catálogo es el del instalador: los mismos archivos, tamaños y sumas que linux/moviola_componentes.py e
     instalar.ps1, y la misma revisión fija del repositorio;
  2. que lo que llega solo se instala si el tamaño y la suma coinciden, y que lo demás no deja nada;
  3. que un corte deja lo que llegó, y la vez siguiente se sigue desde ahí (o de nuevo, si el servidor no deja seguir);
  4. cancelar, la falta de lugar, y que solo se sale por https (también después de una redirección);
  5. que el modelo bajado es el que pasa a usarse, y que al borrarlo se vuelve al de la app;
  6. por la API: en la computadora no hay nada de esto; en el teléfono (acá, MOVIOLA_ANDROID=1) se baja, se ve el avance, se
     cancela y se borra, y mientras baja la app figura ocupada (así el teléfono no la duerme).

Lo que NO prueba: la conexión de verdad (que el teléfono llegue al repositorio y sus certificados).
"""

import hashlib
import http.client
import importlib.util
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
TMP = tempfile.mkdtemp(prefix="prueba-componentes-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "datos")
os.environ["HOME"] = os.environ["USERPROFILE"] = os.path.join(TMP, "casa")      # que ~/whisper-modelos no encuentre nada de esta PC
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "datos", "moviola")              # Windows: carpeta_programas() sale de acá
os.environ.pop("WHISPER_MODEL", None)
os.makedirs(os.environ["HOME"])

from motor import carpeta_programas, componentes, subtitulos, onnx, caras, fondo, objetos, separar  # noqa: E402
from internet_de_mentira import Internet, Respuesta  # noqa: E402
from onnx_de_mentira import OnnxDeMentira  # noqa: E402

IA_DE_VERDAD = dict(componentes.IA)

FALLAS = []
MODELO = bytes(range(256)) * (3 * 4096)                    # 3 MB que no se repiten de a un bloque
SUMA = hashlib.sha256(MODELO).hexdigest()


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + str(detalle) if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


class VariasDirecciones:
    """La conexión de mentira para un componente de varios archivos: cada dirección, con lo suyo."""

    def __init__(self, por_url, **kw):
        self.por_url, self.kw, self.pedidos = por_url, kw, []

    def __call__(self, url, desde):
        self.pedidos.append((url, desde))
        return Internet(self.por_url[url], **self.kw)(url, desde)


def seccion_ia(llamar, esperar, linux):
    """7. Los modelos de las funciones de IA (ONNX), que también se bajan en el teléfono."""
    print("=== 7. los modelos de IA ===")
    sys.path.insert(0, os.path.join(RAIZ, "aerografo"))
    from fotos import fondo as f_fondo, borrar as f_borrar, seleccion as f_sel
    sam2 = [(linux.SAM2_BASE + ruta, archivo, b, s) for ruta, archivo, b, s in linux.SAM2]
    instalador = {"caras": [linux.YUNET], "fondo": [linux.RVM], "demucs": [linux.DEMUCS], "u2net": [linux.U2NET], "lama": [linux.LAMA]}
    iguales = all([(u, b, s) for u, _a, b, s in IA_DE_VERDAD[k][3]] == [tuple(x) for x in v] for k, v in instalador.items())
    ok(iguales and [x for x in IA_DE_VERDAD["objetos"][3]] == sam2, "cada modelo de IA tiene la dirección, el tamaño y la suma del instalador de Linux")
    donde = {"caras": (caras.CARPETA, [caras.MODELO]), "fondo": (fondo.CARPETA, [fondo.MODELO]), "demucs": (separar.CARPETA, [separar.MODELO]),
             "objetos": (objetos.CARPETA + "/" + objetos.VERSION, None), "u2net": (f_fondo.MODELOS["general"]["carpeta"], [f_fondo.MODELOS["general"]["archivo"]]),
             "lama": (f_borrar.MODELO["carpeta"], [f_borrar.MODELO["archivo"]])}
    ok(all(IA_DE_VERDAD[k][2] == c and (a is None or [x[1] for x in IA_DE_VERDAD[k][3]] == a) for k, (c, a) in donde.items())
       and f_sel.CARPETA + "/" + f_sel.VERSION == IA_DE_VERDAD["objetos"][2] and f_fondo.MODELOS["persona"]["carpeta"] == IA_DE_VERDAD["fondo"][2],
       "y cada uno va a la carpeta y con el nombre que busca su módulo (también los del modo Fotos)")
    ok([m["megas"] for m in [{"megas": sum(x[2] for x in v[3])} for v in IA_DE_VERDAD.values()]] == sorted(sum(x[2] for x in v[3]) for v in IA_DE_VERDAD.values()),
       "del más liviano al más pesado")

    # de acá en más, modelos de mentira: uno de un archivo y otro de tres (como SAM 2)
    a, b1, b2, b3 = MODELO[:300_000], MODELO[:1_000_000], MODELO[1_000_000:1_400_000], MODELO[:500]
    sha = lambda x: hashlib.sha256(x).hexdigest()  # noqa: E731
    componentes.IA.clear()
    componentes.IA.update({
        "caras": ("Caras", "Tapar caras", caras.CARPETA, [("https://ejemplo.org/yunet.onnx", caras.MODELO, len(a), sha(a))]),
        "objetos": ("Seguir un objeto", "Seguir", objetos.CARPETA + "/" + objetos.VERSION,
                    [("https://ejemplo.org/1", "uno.onnx", len(b1), sha(b1)), ("https://ejemplo.org/2", "dos.onnx", len(b2), sha(b2)),
                     ("https://ejemplo.org/3", "constants.json", len(b3), sha(b3))])})
    datos = {"https://ejemplo.org/yunet.onnx": a, "https://ejemplo.org/1": b1, "https://ejemplo.org/2": b2, "https://ejemplo.org/3": b3}
    sam = os.path.join(carpeta_programas(), objetos.CARPETA, objetos.VERSION)
    ok(onnx.cargar() is None and "ONNX Runtime" in (caras.falta() or ""), "sin ONNX Runtime en el teléfono, la función dice que falta eso", caras.falta())
    e = llamar("modelos_estado")
    ok(e.get("ia") == [] and "no está en la lista" in str(llamar("modelo_bajar", "caras").get("error")),
       "sin ONNX Runtime en la app, la API no ofrece ni baja los modelos de IA", e.get("ia"))

    onnx.puente = OnnxDeMentira()
    e = llamar("modelos_estado")
    ok([(m["clave"], m["nombre"], m["instalado"], m["a_medias"]) for m in e.get("ia", [])] == [("caras", "Caras", False, 0), ("objetos", "Seguir un objeto", False, 0)]
       and [m["megas"] for m in e["ia"]] == [1, 1], "con ONNX Runtime, la lista de IA (con nombre, para qué sirve y peso)", e.get("ia"))
    ok("Se baja desde la app" in (caras.falta() or ""), "y el aviso de la función dice dónde se baja", caras.falta())
    componentes.abrir = red = VariasDirecciones(datos)
    ok(llamar("modelo_bajar", "caras") == {"ok": True} and esperar(("listo", "error", "cancelado")).get("estado") == "listo", "baja un modelo de IA")
    ok(caras.buscar() == os.path.join(carpeta_programas(), caras.CARPETA, caras.MODELO) and caras.falta() is None,
       "y la función lo encuentra donde lo busca siempre", caras.falta())
    avances = []
    componentes.abrir = red = VariasDirecciones(datos, corte=200_000)
    err = falla_de(componentes.bajar, "objetos", None, avances.append)
    componentes.abrir = red = VariasDirecciones(datos)
    componentes.bajar("objetos", None, avances.append)
    ok(isinstance(err, componentes.ErrorComponente) and red.pedidos[0] == ("https://ejemplo.org/1", 200_000)
       and sorted(os.listdir(sam)) == ["constants.json", "dos.onnx", "uno.onnx"], "uno de varios archivos: se corta, sigue desde ahí y quedan los tres",
       red.pedidos)
    for nombre, contenido in (("uno.onnx", b1), ("dos.onnx", b2), ("constants.json", b3)):
        with open(os.path.join(sam, nombre), "rb") as f:
            ok(f.read() == contenido, "  %s, entero y bien" % nombre)
    ok(avances == sorted(avances) and avances[-1] == 1.0, "el avance cuenta los tres archivos y no retrocede")
    with open(os.path.join(sam, "dos.onnx"), "wb") as f:
        f.write(b"x")                                            # uno de los tres, dañado
    est = {m["clave"]: m for m in componentes.estado_ia()}
    componentes.abrir = red = VariasDirecciones(datos)
    componentes.bajar("objetos")
    ok(not est["objetos"]["instalado"] and [u for u, _ in red.pedidos] == ["https://ejemplo.org/2"], "si falta uno, se baja ese solo", red.pedidos)
    with open(os.path.join(sam, "otro-que-estaba.txt"), "w") as f:
        f.write("no es de Moviola")
    ok(llamar("modelo_borrar", "objetos") == {"ok": True} and os.listdir(sam) == ["otro-que-estaba.txt"],
       "borrar saca sus archivos y nada más", os.listdir(sam))
    ok(llamar("modelo_borrar", "caras") == {"ok": True} and caras.buscar() is None and "Se baja desde la app" in (caras.falta() or ""),
       "y la función vuelve a decir dónde se baja")


def falla_de(funcion, *args):
    try:
        funcion(*args)
        return None
    except (componentes.ErrorComponente, componentes.Cancelado) as e:
        return e


def main():
    print("=== 1. el catálogo es el del instalador ===")
    spec = importlib.util.spec_from_file_location("moviola_componentes", os.path.join(RAIZ, "linux", "moviola_componentes.py"))
    linux = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(linux)
    ok(componentes.URL_MODELOS == linux.URL_MODELOS and re.fullmatch(r"https://huggingface\.co/ggerganov/whisper\.cpp/resolve/[0-9a-f]{40}/", componentes.URL_MODELOS) is not None,
       "la dirección es la del instalador de Linux, con la revisión fija", componentes.URL_MODELOS)
    ok(all(linux.CATALOGO.get(k, ())[:3] == v for k, v in componentes.CATALOGO.items()) and len(componentes.CATALOGO) >= 2,
       "cada modelo tiene el archivo, el tamaño y la suma del instalador de Linux", sorted(componentes.CATALOGO))
    with open(os.path.join(RAIZ, "instalador", "instalar.ps1"), encoding="utf-8-sig") as f:
        ps1 = f.read()
    ok(all(re.search(r"archivo\s*=\s*'%s';\s*bytes\s*=\s*%d;\s*sha\s*=\s*'%s'" % (re.escape(a), b, s), ps1) for a, b, s in componentes.CATALOGO.values())
       and componentes.URL_MODELOS.split("/resolve/")[1].strip("/") in ps1, "y los del instalador de Windows")
    ok(all(re.fullmatch(r"[0-9a-f]{64}", s) and b > 100 << 20 and a.startswith("ggml-") and a.endswith(".bin") for a, b, s in componentes.CATALOGO.values()),
       "todos con su suma SHA-256 y su tamaño")

    # de acá en más, un catálogo de mentira: un «modelo» de 3 MB
    de_verdad = dict(componentes.CATALOGO)
    componentes.CATALOGO.clear()
    componentes.CATALOGO.update({"small": ("ggml-small.bin", len(MODELO), SUMA), "turbo-q5": ("ggml-large-v3-turbo-q5_0.bin", len(MODELO), SUMA)})
    carpeta = componentes.carpeta()
    destino = os.path.join(carpeta, "ggml-small.bin")
    parcial = destino + ".parcial"
    ok(carpeta == os.path.join(carpeta_programas(), "whisper-bajados"), "los bajados van a su carpeta, aparte de los de la app", carpeta)

    print("=== 2. solo se instala lo que coincide ===")
    avances = []
    componentes.abrir = red = Internet(MODELO)
    r = componentes.bajar("small", None, avances.append)
    with open(destino, "rb") as f:
        ok(r == destino and f.read() == MODELO and not os.path.exists(parcial), "baja el modelo y lo deja con su nombre")
    ok(red.pedidos == [(componentes.URL_MODELOS + "ggml-small.bin", 0)], "lo pide a la dirección del catálogo", red.pedidos)
    ok(avances == sorted(avances) and avances[-1] == 1.0 and 0 < avances[0] < 0.2 and len(avances) >= 10, "avisa el avance, de a poco, hasta el final", "%d avisos" % len(avances))
    ok([m for m in componentes.estado() if m["clave"] == "small"][0] == {"clave": "small", "archivo": "ggml-small.bin", "megas": 3, "instalado": True, "a_medias": 0},
       "el estado dice que está instalado", componentes.estado())
    componentes.abrir = red = Internet(MODELO)
    componentes.bajar("small")
    ok(red.pedidos == [], "si ya está, no baja nada")
    componentes.borrar("small")
    ok(not os.path.exists(destino) and not componentes.estado()[0]["instalado"], "borrar lo saca")

    cambiado = MODELO[:-1] + b"\x00"
    componentes.abrir = Internet(cambiado)
    e = falla_de(componentes.bajar, "small")
    ok(isinstance(e, componentes.ErrorComponente) and "no es el archivo esperado" in str(e) and os.listdir(carpeta) == [],
       "un archivo del mismo tamaño con otro contenido no se instala, y no queda nada", e)
    componentes.abrir = Internet(MODELO + b"de mas")
    e = falla_de(componentes.bajar, "small")
    ok(isinstance(e, componentes.ErrorComponente) and "no es el archivo esperado" in str(e) and os.listdir(carpeta) == [], "uno más largo, tampoco", e)
    componentes.abrir = Internet(MODELO[:1000])
    e = falla_de(componentes.bajar, "small")
    ok(isinstance(e, componentes.ErrorComponente) and "Se cortó la conexión" in str(e) and not os.path.exists(destino), "uno que termina antes se toma como un corte", e)
    componentes.borrar("small")
    ok(isinstance(falla_de(componentes.bajar, "large"), componentes.ErrorComponente) and isinstance(falla_de(componentes.bajar, "../../etc/passwd"), componentes.ErrorComponente),
       "lo que no está en el catálogo no se baja")

    print("=== 3. un corte, y seguir desde ahí ===")
    componentes.abrir = Internet(MODELO, corte=1_000_000)
    e = falla_de(componentes.bajar, "small")
    ok(isinstance(e, componentes.ErrorComponente) and "tocá «Seguir bajando»" in str(e), "si se corta, lo dice", e)
    ok(os.path.getsize(parcial) == 1_000_000 and not os.path.exists(destino) and componentes.estado()[0]["a_medias"] == 1, "y lo que llegó queda guardado",
       componentes.estado()[0])
    avances = []
    componentes.abrir = red = Internet(MODELO)
    componentes.bajar("small", None, avances.append)
    with open(destino, "rb") as f:
        ok(f.read() == MODELO and red.pedidos == [(componentes.URL_MODELOS + "ggml-small.bin", 1_000_000)] and avances[0] > 0.3,
           "la vez siguiente pide desde donde quedó, y el archivo sale entero y bien", "%s, primer aviso %.2f" % (red.pedidos, avances[0]))
    componentes.borrar("small")

    componentes.abrir = Internet(MODELO, corte=1_000_000)
    falla_de(componentes.bajar, "small")
    componentes.abrir = red = Internet(MODELO, sigue=False)          # un servidor que no deja seguir: manda todo de nuevo
    componentes.bajar("small")
    with open(destino, "rb") as f:
        ok(f.read() == MODELO and red.pedidos[0][1] == 1_000_000, "si el servidor no deja seguir, empieza de nuevo y sale bien igual")
    componentes.borrar("small")

    componentes.abrir = Internet(MODELO, corte=1_000_000)
    falla_de(componentes.bajar, "small")
    with open(parcial, "r+b") as f:                          # lo guardado se dañó
        f.seek(500)
        f.write(b"roto")
    componentes.abrir = Internet(MODELO)
    e = falla_de(componentes.bajar, "small")
    ok(isinstance(e, componentes.ErrorComponente) and "no es el archivo esperado" in str(e) and os.listdir(carpeta) == [],
       "si lo guardado estaba dañado, la suma lo descubre: no se instala y se borra", e)
    componentes.abrir = Internet(MODELO)
    componentes.bajar("small")
    ok(os.path.getsize(destino) == len(MODELO), "y al intento siguiente baja de nuevo, entero")
    componentes.borrar("small")
    with open(parcial, "wb") as f:
        f.write(b"x" * (len(MODELO) + 10))                   # un resto más grande que el modelo: no puede ser de este archivo
    componentes.abrir = red = Internet(MODELO)
    componentes.bajar("small")
    ok(red.pedidos[0][1] == 0 and os.path.getsize(destino) == len(MODELO), "un resto que no puede ser de este archivo se descarta")
    componentes.borrar("small")

    print("=== 4. cancelar, el lugar y https ===")
    evento = threading.Event()
    componentes.abrir = Internet(MODELO, lento=0.02)
    threading.Timer(0.15, evento.set).start()
    t0 = time.perf_counter()
    e = falla_de(componentes.bajar, "small", evento)
    ok(isinstance(e, componentes.Cancelado) and time.perf_counter() - t0 < 2 and os.listdir(carpeta) == [], "cancelar corta enseguida y no deja nada",
       "%.2f s" % (time.perf_counter() - t0))
    margen = componentes.MARGEN
    componentes.MARGEN = 1 << 60
    componentes.abrir = red = Internet(MODELO)
    e = falla_de(componentes.bajar, "small")
    componentes.MARGEN = margen
    ok(isinstance(e, componentes.ErrorComponente) and "No hay lugar" in str(e) and red.pedidos == [], "sin lugar no empieza a bajar, y lo dice", e)
    componentes.abrir = Internet(MODELO, falla=urllib.error.URLError("sin red"))
    e = falla_de(componentes.bajar, "small")
    ok(isinstance(e, componentes.ErrorComponente) and "Se cortó la conexión" in str(e), "sin conexión da un error para la persona", e)
    componentes.abrir = componentes._abrir
    try:
        componentes._abrir("http://127.0.0.1:9/ggml-small.bin", 0)
        ok(False, "no sale por http")
    except urllib.error.URLError as e:
        ok("https" in str(e), "no sale por http", e)
    pedido = urllib.request.Request("https://huggingface.co/x")
    try:
        componentes._SoloHttps().redirect_request(pedido, None, 302, "Found", {}, "http://otro.example/modelo.bin")
        ok(False, "una redirección a http se rechaza")
    except urllib.error.URLError:
        ok(True, "una redirección a http se rechaza")
    nuevo = componentes._SoloHttps().redirect_request(pedido, None, 302, "Found", {}, "https://cdn.example/modelo.bin")
    ok(nuevo is not None and nuevo.full_url == "https://cdn.example/modelo.bin", "y una a otra dirección https se sigue")
    ok(componentes._empieza_en(Respuesta(b"", 206, "bytes 100-999/1000"), 100) and not componentes._empieza_en(Respuesta(b"", 206, "bytes 0-999/1000"), 100)
       and not componentes._empieza_en(Respuesta(b"", 200, "bytes 100-999/1000"), 100), "solo se sigue si el servidor confirma desde qué byte manda")

    print("=== 5. el modelo bajado es el que se usa ===")
    de_la_app = os.path.join(carpeta_programas(), "whisper-modelos")
    os.makedirs(de_la_app)
    with open(os.path.join(de_la_app, "ggml-base.bin"), "wb") as f:
        f.write(b"base")
    ok(os.path.basename(subtitulos.buscar_modelo() or "") == "ggml-base.bin", "sin nada bajado se usa el de la app")
    componentes.abrir = Internet(MODELO)
    componentes.bajar("small")
    ok(subtitulos.buscar_modelo() == destino, "bajado uno más grande, se usa ese", subtitulos.buscar_modelo())
    componentes.bajar("turbo-q5")
    ok(os.path.basename(subtitulos.buscar_modelo()) == "ggml-large-v3-turbo-q5_0.bin", "y con los dos, el mejor")
    componentes.abrir = Internet(MODELO, corte=500_000)
    componentes.borrar("turbo-q5")
    falla_de(componentes.bajar, "turbo-q5")
    ok(subtitulos.buscar_modelo() == destino, "uno a medias no se usa", os.listdir(carpeta))
    componentes.borrar("turbo-q5")
    componentes.borrar("small")
    ok(os.path.basename(subtitulos.buscar_modelo() or "") == "ggml-base.bin" and os.listdir(carpeta) == [], "al borrarlos se vuelve al de la app")

    print("=== 6. por la API ===")
    import app
    api = app.API()
    srv = app.crear_servidor(api)

    def llamar(nombre, *args):
        c = http.client.HTTPConnection("127.0.0.1", srv.puerto, timeout=60)
        cuerpo = json.dumps(list(args)).encode()
        c.putrequest("POST", "/%s/api/%s" % (srv.token, nombre), skip_host=True)
        for k, v in {"Host": "127.0.0.1:%d" % srv.puerto, "Content-Type": "application/json", "Content-Length": str(len(cuerpo))}.items():
            c.putheader(k, v)
        c.endheaders(cuerpo)
        r = c.getresponse()
        d = r.read()
        c.close()
        return json.loads(d) if d[:1] in b"{[" else {"http": r.status}

    def esperar(estados, segundos=20):
        fin = time.time() + segundos
        while time.time() < fin:
            e = llamar("modelo_bajar_estado")
            if e.get("estado") in estados:
                return e
            time.sleep(0.05)
        return llamar("modelo_bajar_estado")

    try:
        os.environ.pop("MOVIOLA_ANDROID", None)
        ok(llamar("modelos_estado") == {"disponible": False, "modelos": [], "ia": []}, "en la computadora no se ofrece", llamar("modelos_estado"))
        componentes.abrir = red = Internet(MODELO)
        ok("instalador" in str(llamar("modelo_bajar", "small").get("error")) and "instalador" in str(llamar("modelo_borrar", "small").get("error")) and red.pedidos == [],
           "ni se puede bajar ni borrar")
        os.environ["MOVIOLA_ANDROID"] = "1"
        e = llamar("modelos_estado")
        ok(e.get("disponible") is True and [m["clave"] for m in e["modelos"]] == ["small", "turbo-q5"] and e.get("en_uso") == "ggml-base.bin"
           and not any(m["instalado"] for m in e["modelos"]), "en el teléfono: la lista, qué está y cuál se usa", e)
        ok("error" in llamar("modelo_bajar", "large") and "error" in llamar("modelo_bajar", None) and "error" in llamar("modelo_bajar", ["small"])
           and "error" in llamar("modelo_borrar", "../x"), "lo que no está en la lista se rechaza")
        componentes.abrir = Internet(MODELO, lento=0.03)
        ok(llamar("modelo_bajar", "small") == {"ok": True}, "empieza a bajar")
        time.sleep(0.3)
        e = llamar("modelo_bajar_estado")
        ok(e.get("estado") == "bajando" and e.get("clave") == "small" and 0 < e.get("progreso", 0) < 1, "se ve el avance", e)
        ok(api.ocupada() and "modelo" in str(api.trabajo_en_curso()), "mientras baja, la app figura ocupada (el teléfono no la duerme)", api.trabajo_en_curso())
        ok("Ya se está bajando" in str(llamar("modelo_bajar", "turbo-q5").get("error")), "de a uno por vez")
        ok("esperá" in str(llamar("modelo_borrar", "small").get("error")), "mientras baja no se puede borrar")
        e = esperar(("listo", "error", "cancelado"))
        ok(e.get("estado") == "listo" and e.get("clave") == "small" and llamar("modelos_estado").get("en_uso") == "ggml-small.bin" and not api.ocupada(),
           "termina, y el modelo nuevo pasa a ser el que se usa", e)
        componentes.abrir = Internet(MODELO, lento=0.03)
        llamar("modelo_bajar", "turbo-q5")
        time.sleep(0.2)
        ok(llamar("modelo_bajar_cancelar") == {"ok": True} and esperar(("cancelado", "listo", "error")).get("estado") == "cancelado"
           and sorted(os.listdir(carpeta)) == ["ggml-small.bin"], "cancelar la corta y no deja nada a medias", os.listdir(carpeta))
        componentes.abrir = Internet(MODELO[:-1] + b"\x00")
        llamar("modelo_bajar", "turbo-q5")
        e = esperar(("error", "listo", "cancelado"))
        ok(e.get("estado") == "error" and "no es el archivo esperado" in str(e.get("error")), "un archivo cambiado: el error llega a la página", e)
        ok(llamar("modelo_borrar", "small") == {"ok": True} and llamar("modelos_estado").get("en_uso") == "ggml-base.bin", "borrar vuelve al modelo de la app")

        seccion_ia(llamar, esperar, linux)
    finally:
        os.environ.pop("MOVIOLA_ANDROID", None)
        componentes.abrir = componentes._abrir
        componentes.CATALOGO.clear()
        componentes.CATALOGO.update(de_verdad)
        componentes.IA.clear()
        componentes.IA.update(IA_DE_VERDAD)
        onnx.puente = None
        srv.cerrar()
        api.cerrar()

    print("\n" + ("TODO BIEN" if not FALLAS else "FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS))))
    return 1 if FALLAS else 0


if __name__ == "__main__":
    sys.exit(main())
