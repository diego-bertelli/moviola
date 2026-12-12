# SPDX-License-Identifier: GPL-3.0-or-later
"""Aerografo montado en el servidor de Moviola (motor/servidor.py): la misma API, y los mismos ataques de siempre rechazados."""

import http.client
import io
import json
import os
import sys
import threading

AQUI = os.path.dirname(os.path.abspath(__file__))
AERO = os.path.dirname(AQUI)
RAIZ = os.path.dirname(AERO)
sys.path.insert(0, AERO)
sys.path.insert(0, RAIZ)
os.environ["AEROGRAFO_IDIOMA"] = "en"

from PIL import Image

import servidor
from motor.servidor import ServidorLocal

fallas = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA"), texto)
    if not cond:
        fallas.append(texto)


sl = ServidorLocal(os.path.join(AERO, "sin-web"), {}, lambda *a, **k: None)
app = servidor.montar(sl)
P = sl.puerto
HOST = "127.0.0.1:%d" % P
B = "/%s/aerografo/" % sl.token


def pedir(metodo, ruta, cuerpo=None, cab=None, host=HOST):
    c = http.client.HTTPConnection("127.0.0.1", P, timeout=20)
    h = {"Host": host}
    h.update(cab or {})
    c.request(metodo, ruta, body=cuerpo, headers=h)
    r = c.getresponse()
    d = r.read()
    out = (r.status, dict(r.getheaders()), d)
    c.close()
    return out


def api(op, cuerpo=None):
    s, h, d = pedir("POST", B + "api/" + op, json.dumps(cuerpo or {}).encode(), {"Content-Type": "application/json"})
    return s, json.loads(d or b"{}")


s, h, d = pedir("GET", B)
chequear(s == 200 and b"Aerografo" in d and h.get("Content-Type", "").startswith("text/html"), "la página sale por el servidor de Moviola")
chequear("default-src 'self'" in h.get("Content-Security-Policy", ""), "con la política de Aerografo")
chequear(all(x in h.get("Content-Security-Policy", "") for x in ("frame-ancestors 'self'", "base-uri 'none'", "form-action 'none'")),
         "que solo deja enmarcarla desde este servidor, sin <base> ni formularios hacia afuera")
s, h, d = pedir("GET", "/%s/aerografo" % sl.token)
chequear(s == 301 and h.get("Location") == B, "sin la barra final redirige")
for archivo in ("app.js", "estilo.css", "idioma.js", "i18n.js"):
    s, _, d = pedir("GET", B + archivo)
    chequear(s == 200 and len(d) > 100, archivo + " se sirve")
chequear(b"Open photo" in pedir("GET", B + "idioma.js")[2], "idioma.js trae el idioma elegido")

# lo de siempre: token, Host, Origen, rutas
chequear(pedir("GET", "/mal/aerografo/")[0] == 404, "token incorrecto: 404")
chequear(pedir("GET", B, host="evil.com")[0] == 421, "Host ajeno rechazado (DNS rebinding)")
chequear(pedir("GET", B, cab={"Sec-Fetch-Site": "cross-site"})[0] == 403, "pedido de otro sitio: 403")
chequear(pedir("POST", B + "api/estado", b"{}", {"Content-Type": "application/json", "Origin": "http://evil.com"})[0] == 403, "Origin ajeno: 403")
chequear(pedir("GET", B + "..%2f..%2fapp.py")[0] == 404 and pedir("GET", B + "app.py")[0] == 404, "no se escapa de web/")
chequear(pedir("HEAD", B)[0] == 405, "HEAD no")
chequear(pedir("GET", "/%s/aerografo/x/y" % sl.token)[0] == 404, "ruta desconocida: 404")

# la API
s, d = api("estado")
chequear(s == 200 and d["ok"] and d["proyecto"] is None, "estado sin foto")
chequear(api("cambiar", {"aj": {}})[0] == 409, "cambiar sin foto: 409")
chequear(pedir("GET", B + "vista")[0] == 409, "vista sin foto: 409")
chequear(pedir("POST", B + "api/estado", b"{}", {"Content-Type": "text/plain"})[0] == 415, "tipo de contenido inválido: 415")
chequear(api("inventada")[0] in (404, 409), "operación desconocida rechazada")

img = io.BytesIO()
Image.new("RGB", (120, 80), (200, 90, 60)).save(img, "PNG")
s, h, d = pedir("POST", B + "api/subir", img.getvalue(), {"Content-Type": "application/octet-stream", "X-Nombre": "foto.png"})
chequear(s == 200 and json.loads(d)["ok"], "se sube una foto (octet-stream) por lo montado")
s, h, d = pedir("POST", B + "api/subir", img.getvalue(), {"Content-Type": "application/json"})
chequear(s == 415, "la subida con otro tipo se rechaza")
s, h, d = pedir("GET", B + "vista?lado=200")
chequear(s == 200 and d[:2] == b"\xff\xd8" and "X-Ancho" in h, "la vista previa es un JPEG con sus medidas")
s, d = api("cambiar", {"aj": {"exposicion": 0.5}})
chequear(s == 200 and d["ok"], "cambiar con foto")
chequear(api("deshacer")[1]["ok"], "deshacer")
s, d = api("presets")
chequear(s == 200 and d["ok"], "presets")

# el servidor sigue atendiendo, también por la misma conexión
c = http.client.HTTPConnection("127.0.0.1", P, timeout=20)
for _ in range(3):
    c.request("POST", B + "api/estado", body=b"{}", headers={"Host": HOST, "Content-Type": "application/json"})
    r = c.getresponse()
    r.read()
    chequear(r.status == 200, "misma conexión, otro pedido")
c.close()

# lo propio de Moviola sigue en su lugar
chequear(pedir("POST", "/%s/api/latido" % sl.token, b"[]", {"Content-Type": "application/json"})[0] == 200, "la API de Moviola sigue (latido)")
try:
    sl.montar("api", lambda *a: None)
    chequear(False, "un montaje no puede pisar rutas de Moviola")
except ValueError:
    chequear(True, "un montaje no puede pisar rutas de Moviola")

sl.cerrar()
print()
print("TODO OK" if not fallas else "HAY %d FALLAS" % len(fallas))
sys.exit(1 if fallas else 0)
