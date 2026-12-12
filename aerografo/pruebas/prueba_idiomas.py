# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas de los idiomas de Aerografo: las listas están completas, la página no muestra texto sin traducir y el servidor entrega el idioma."""

import http.client
import json
import os
import re
import sys
import threading
from html.parser import HTMLParser

AQUI = os.path.dirname(os.path.abspath(__file__))
AERO = os.path.dirname(AQUI)
RAIZ = os.path.dirname(AERO)
sys.path.insert(0, AERO)
sys.path.insert(0, RAIZ)

import traducciones
from motor.idiomas import BASE, CODIGOS

PROPIAS = os.path.join(AERO, "web", "idiomas")
fallas = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA"), texto)
    if not cond:
        fallas.append(texto)


propias = traducciones.leer(os.path.join(PROPIAS, "textos.json"), {})
de_moviola = traducciones.leer(os.path.join(RAIZ, "web", "idiomas", "textos.json"), {})
chequear(len(propias) > 100, "Aerografo tiene su lista de frases (%d)" % len(propias))
chequear(not [k for k in propias if k in de_moviola], "ninguna frase está en las dos listas (se mezclan en la página)")

for codigo in CODIGOS:
    if codigo == BASE:
        continue
    faltan, sobran, datos_mal = traducciones.problemas(codigo, PROPIAS)
    chequear(not (faltan or sobran or datos_mal), "%s: lista completa (faltan %d, sobran %d, datos mal %d)" % (codigo, len(faltan), len(sobran), len(datos_mal)))


# --- todo lo que la página muestra tiene que estar en alguna de las dos listas ---
class Textos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.frases = set()
        self.quieto = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.quieto += 1
        for nombre, valor in attrs:
            if nombre in ("title", "placeholder", "aria-label", "alt") and valor:
                self.frases.add(" ".join(valor.split()))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.quieto -= 1

    def handle_data(self, dato):
        if not self.quieto:
            t = " ".join(dato.split())
            if t:
                self.frases.add(t)


def cubierta(t):
    return t in propias or t in de_moviola or not traducciones.es_interfaz(t)


with open(os.path.join(AERO, "web", "index.html"), encoding="utf-8") as f:
    p = Textos()
    p.feed(f.read())
sueltas = sorted(t for t in p.frases if not cubierta(t))
chequear(not sueltas, "todo el texto de la página está en las listas" + ("" if not sueltas else ": " + "; ".join(sueltas[:8])))

with open(os.path.join(AERO, "web", "app.js"), encoding="utf-8") as f:
    js = f.read()
moldes = re.findall(r"\btr\(\s*(['\"])((?:\\.|(?!\1).)*)\1", js)
sin = sorted({m[1].replace("\\'", "'") for m in moldes if not cubierta(m[1].replace("\\'", "'"))})
chequear(len(moldes) >= 8 and not sin, "las frases con tr(…) de app.js están en las listas (%d)" % len(moldes) + ("" if not sin else ": " + "; ".join(sin[:8])))

# --- el servidor entrega el idioma elegido y el traductor de Moviola ---
os.environ["AEROGRAFO_IDIOMA"] = "en"
import servidor

srv, token, estado = servidor.crear(0, "tok")
puerto = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()


def pedir(ruta):
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=20)
    c.request("GET", ruta, headers={"Host": "127.0.0.1:%d" % puerto})
    r = c.getresponse()
    d = r.read()
    c.close()
    return r.status, d.decode("utf-8", "replace")


st, cuerpo = pedir("/tok/idioma.js")
chequear(st == 200 and "Open photo…" in cuerpo and "Export" in cuerpo, "idioma.js trae las frases de Aerografo y las de Moviola en inglés")
st, cuerpo = pedir("/tok/i18n.js")
chequear(st == 200 and "MOVIOLA_FALTANTES" in cuerpo, "i18n.js es el traductor de Moviola")
st, _ = pedir("/otro/idioma.js")
chequear(st in (403, 404), "sin el token no entrega nada")
srv.shutdown()

print()
print("TODO OK" if not fallas else "HAY %d FALLAS" % len(fallas))
sys.exit(1 if fallas else 0)
