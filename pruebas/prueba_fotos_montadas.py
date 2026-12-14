# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El modo Fotos dentro de Moviola: app.montar_fotos cuelga aerografo/ del servidor local, perezoso y sin aflojar la política de la página.

Uso:  python -I pruebas/prueba_fotos_montadas.py
No abre ventana. La prueba de ventana (que entra a Fotos y vuelve) está en prueba_fotos_app.py.
"""

import http.client
import json
import os
import re
import sys
import threading

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.environ["AEROGRAFO_DATOS"] = os.path.join(os.environ.get("TEMP", AQUI), "prueba-fotos-montadas")

import app  # noqa: E402
from motor.servidor import ServidorLocal, CSP  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (("   " + extra) if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


sl = ServidorLocal(os.path.join(RAIZ, "web"), {"hola": lambda: {"ok": True}}, lambda *a, **k: None)
P, B = sl.puerto, "/%s/" % sl.token


def pedir(metodo, ruta, cuerpo=None, cab=None):
    c = http.client.HTTPConnection("127.0.0.1", P, timeout=30)
    h = {"Host": "127.0.0.1:%d" % P}
    h.update(cab or {})
    c.request(metodo, ruta, body=cuerpo, headers=h)
    r = c.getresponse()
    d = r.read()
    c.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, d


print("=== el montaje es perezoso ===")
ok(app.montar_fotos(sl) is True, "montar_fotos cuelga el modo Fotos")
ok("fotos" not in sys.modules and "servidor" not in sys.modules, "al montar todavía no se cargó nada de Fotos (Pillow, numpy, ONNX Runtime)")
camino = list(sys.path)
resultados = []


def primero():
    resultados.append(pedir("GET", B + "aerografo/")[0])


hilos = [threading.Thread(target=primero) for _ in range(8)]
[h.start() for h in hilos]
[h.join() for h in hilos]
ok(resultados == [200] * 8, "ocho primeros pedidos a la vez: todos 200 (la carga perezosa tiene candado)", str(resultados))
ok("fotos" in sys.modules and "servidor" in sys.modules, "el primer pedido carga Fotos")
carpeta = os.path.join(RAIZ, "aerografo")
ok(carpeta in sys.path and sys.path.index(carpeta) == len(sys.path) - 1, "su carpeta va al final del camino: no tapa nombres de Moviola")

print("=== la página y la política ===")
s, h, d = pedir("GET", B + "aerografo/?dentro=1")
ok(s == 200 and b"Aerografo" in d, "la página de Fotos sale por /aerografo/ (con ?dentro=1)")
csp_f = h.get("content-security-policy", "")
ok("frame-ancestors 'self'" in csp_f and "form-action 'none'" in csp_f, "Fotos solo se puede enmarcar desde este servidor", csp_f)
s, h, d = pedir("GET", B + "index.html")
csp_m = h.get("content-security-policy", "")
ok(s == 200 and b'id="modo-fotos-btn"' in d and b'src="modo.js"' in d, "la página de Moviola trae el conmutador Fotos | Audio | Video")
ok(csp_m == CSP and "frame-src 'self'" in csp_m and "frame-ancestors 'none'" in csp_m and "default-src 'none'" in csp_m,
   "la política de Moviola solo suma frame-src 'self'", csp_m)
SIN_MARCO = CSP.replace("frame-src 'self'; ", "")
ok(SIN_MARCO == ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; "
                 "connect-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
   "el resto de la política queda como estaba")
ok(pedir("GET", B + "modo.js")[0] == 200, "modo.js se sirve")

print("=== un solo aspecto ===")
def variables(ruta, nombres):
    t = open(ruta, encoding="utf-8").read()
    return {n: re.search(r"--%s:\s*(#[0-9A-Fa-f]{6})" % re.escape(n), t).group(1).upper() for n in nombres}
vm = variables(os.path.join(RAIZ, "web", "estilo.css"), ["lienzo", "panel", "panel-alto", "borde", "texto-1", "texto-2", "coral", "coral-claro", "menta", "rosa"])
vf = variables(os.path.join(RAIZ, "aerografo", "web", "estilo.css"), ["fondo", "panel", "panel-2", "linea", "texto", "suave", "acento", "acento-2", "ok", "error"])
ok(list(vm.values()) == list(vf.values()), "las 10 variables de color de Fotos son las de Moviola", "%s / %s" % (vm, vf))

print("=== lo de siempre sigue rechazando ===")
ok(pedir("GET", "/mal/aerografo/")[0] == 404, "sin el token no hay Fotos")
ok(pedir("GET", B + "aerografo/", cab={"Host": "evil.com"})[0] == 421, "Host ajeno: rechazado")
ok(pedir("GET", B + "aerografo/", cab={"Sec-Fetch-Site": "cross-site"})[0] == 403, "pedido de otro sitio: 403")
ok(pedir("POST", B + "aerografo/api/estado", b"{}", {"Content-Type": "application/json", "Origin": "http://evil.com"})[0] == 403, "Origin ajeno: 403")
s, _, d = pedir("POST", B + "api/hola", b"[]", {"Content-Type": "application/json"})
ok(s == 200 and json.loads(d)["ok"], "la API de Moviola sigue andando")
s, _, d = pedir("POST", B + "aerografo/api/estado", b"{}", {"Content-Type": "application/json"})
ok(s == 200 and json.loads(d)["ok"], "y la de Fotos, por el mismo servidor")

# el servidor de verdad: crear_servidor monta Fotos y lo enlaza con la API
print("=== abrir una foto por su ruta, y cerrar ===")
import tempfile
from PIL import Image
api = app.API()
real = app.crear_servidor(api)
ok("aerografo" in real.montajes, "crear_servidor monta Fotos")
ok(api.fotos_app is None and api.motivo_para_no_cerrar() is None, "antes de usar Fotos no hay nada que preguntar al cerrar")
carp = tempfile.mkdtemp(prefix="fotos-u3-")
foto = os.path.join(carp, "playa.png")
Image.new("RGB", (120, 80), (200, 90, 60)).save(foto)
txt = os.path.join(carp, "notas.txt")
open(txt, "w").write("hola")


def post(ruta, cuerpo):
    c = http.client.HTTPConnection("127.0.0.1", real.puerto, timeout=30)
    c.request("POST", "/%s/aerografo/api/%s" % (real.token, ruta), body=json.dumps(cuerpo).encode(),
              headers={"Host": "127.0.0.1:%d" % real.puerto, "Content-Type": "application/json"})
    r = c.getresponse()
    d = json.loads(r.read() or b"{}")
    c.close()
    return r.status, d


s, d = post("abrir_ruta", {"ruta": foto})
ok(s == 200 and d["ok"] and d["proyecto"]["nombre"] == "playa" and d["proyecto"]["ancho"] == 120, "abrir_ruta abre la foto por su ruta", str(d)[:120])
ok(api.fotos_app is not None and not api.fotos_app.sin_exportar(), "la foto recién abierta no tiene cambios sin exportar")
ok(post("abrir_ruta", {"ruta": txt})[0] == 400, "abrir_ruta rechaza lo que no es una foto")
ok(post("abrir_ruta", {"ruta": os.path.join(carp, "no.png")})[0] == 400, "y lo que no existe")
ok(post("abrir_ruta", {"ruta": 5})[0] == 400 and post("abrir_ruta", {})[0] == 400, "y una ruta que no es texto")
ok(api.fotos_app.estado.proyecto.nombre == "playa", "los rechazos no tocan la foto abierta")
ok(api.abrir(foto) == {"foto": {"ruta": os.path.abspath(foto)}}, "API.abrir con una foto la entrega a Fotos (sin tocar el video)")

s, d = post("cambiar", {"aj": {"exposicion": 0.5}})
ok(s == 200 and api.fotos_app.sin_exportar(), "un cambio deja la foto «sin exportar»", str(d)[:100])
ok("foto con cambios sin exportar" in (api.motivo_para_no_cerrar() or ""), "y cerrar pregunta por ella", str(api.motivo_para_no_cerrar()))
s, d = post("exportar", {"carpeta": os.path.join(carp, "salida"), "formato": "jpg", "calidad": 90})
ok(s == 200 and d["ok"] and not api.fotos_app.sin_exportar() and api.motivo_para_no_cerrar() is None, "exportar la deja al día: cerrar ya no pregunta", str(d)[:100])
post("cambiar", {"aj": {"exposicion": 0.8}})
ok(api.fotos_app.sin_exportar(), "un cambio nuevo vuelve a marcarla")
ok(any(t.descripcion == "un lote de fotos" for t in api._todos_los_trabajos()) and any(t.descripcion == "una exportación" for t in api._todos_los_trabajos()),
   "la exportación y el lote de Fotos entran a los trabajos de Moviola")
# un lote andando: ocupada() lo ve y _cancelar_todo() lo corta
entrada = os.path.join(carp, "lote"); os.makedirs(entrada)
for i in range(3):
    Image.new("RGB", (3000, 2000), (i * 40, 90, 60)).save(os.path.join(entrada, "f%d.png" % i))
s, d = post("lote_iniciar", {"entrada": entrada, "preset": "", "salida": os.path.join(carp, "lote-salida"), "formato": "png", "calidad": 90})
ok(s == 200, "se inicia un lote", str(d)[:100])
visto = api.ocupada()
api._cancelar_todo()
ok(visto or not api.fotos_app.lote.estado()["activo"], "con el lote andando, ocupada() lo ve (o ya terminó)")
ok(not api.fotos_app.lote.estado()["activo"], "_cancelar_todo() deja el lote parado")
api.cerrar()
real.cerrar()
sl.cerrar()

print()
print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), fallos))
sys.exit(1 if fallos else 0)
