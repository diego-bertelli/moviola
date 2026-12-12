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
ok(s == 200 and b'id="modo-fotos-btn"' in d and b'src="modo.js"' in d, "la página de Moviola trae el conmutador Video | Fotos")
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

# el servidor de verdad: crear_servidor monta Fotos
class _Api:
    servidor = None
    def metodos(self): return {}
    def cuadro_jpeg(self, *a, **k): return None
    def _idioma_js(self): return b""
real = app.crear_servidor(_Api())
ok("aerografo" in real.montajes, "crear_servidor monta Fotos")
real.cerrar()
sl.cerrar()

print()
print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), fallos))
sys.exit(1 if fallos else 0)
