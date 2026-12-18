# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Efectos de audio sobre un tramo (marcas de entrada y salida): silencio, ganancia, fundidos, invertir y normalizar.

Se pide por la API como lo hace la página y se MIDE el WAV que sale al exportar (no solo el modelo): el tramo cambia y lo de afuera no.
Un tono de 12 s de volumen conocido: 0,5 de amplitud. Para normalizar, otro con 0,15 los primeros 6 s y 0,5 los siguientes. Los dos son estéreo de verdad (un tono mono, o llevado a estéreo con -ac 2, sale 3 dB más bajo por la ley de mezcla). Se mide con pico_de_tramo.

Uso:  python -I pruebas/prueba_tramo_audio.py
"""

import http.client
import json
import os
import shutil
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-tramo-"), "ajustes.json")

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402
from motor import audio  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


class Cliente:
    def __init__(self, srv):
        self.srv = srv

    def llamar(self, nombre, *args):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.puerto, timeout=120)
        c.putrequest("POST", "/%s/api/%s" % (self.srv.token, nombre), skip_host=True)
        cuerpo = json.dumps(list(args)).encode()
        for k, v in {"Host": "127.0.0.1:%d" % self.srv.puerto, "Content-Type": "application/json", "Content-Length": str(len(cuerpo))}.items():
            c.putheader(k, v)
        c.endheaders(cuerpo)
        r = c.getresponse()
        d = r.read()
        c.close()
        return json.loads(d) if d[:1] in b"{[" else d


def pico(archivo, a, b):
    """El pico del tramo, de 0 a 1, medido con la frecuencia original (picos_rango baja la frecuencia y subestima un tono)."""
    db = audio.pico_de_tramo(archivo, a, b)
    return 0.0 if db is None or db == float("-inf") else 10.0 ** (db / 20.0)


def cerca(x, y, tol=0.04):
    return abs(x - y) <= tol


def main():
    tono = os.path.join(ex.TMP, "tono-tramo.wav")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:r=44100:d=12", "-af", "volume=4,pan=stereo|c0=c0|c1=c0", "-ar", "44100", tono)
    dos = os.path.join(ex.TMP, "dos-niveles.wav")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:r=44100:d=12", "-af", "volume=8,volume='if(lt(t,6),0.15,0.5)':eval=frame,pan=stereo|c0=c0|c1=c0", "-ar", "44100", dos)

    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(prefix="prueba-tramo-cache-"), "cache")
    srv = app.crear_servidor(api)
    c = Cliente(srv)
    salida = os.path.join(ex.TMP, "salida-tramo")
    os.makedirs(salida, exist_ok=True)
    n_exp = [0]

    def exportar():
        n_exp[0] += 1
        c.llamar("exportar_iniciar", {"formato": "wav", "normalizar": False, "carpeta": salida, "nombre": "t%d" % n_exp[0]})
        t0 = time.time()
        while time.time() - t0 < 120:
            e = c.llamar("exportar_estado")
            if e["estado"] in ("listo", "error", "cancelado"):
                break
            time.sleep(0.15)
        assert e["estado"] == "listo", e
        return e["archivo"]

    def abrir(ruta):
        r = c.llamar("abrir", ruta)
        assert not r.get("error"), r

    def estado_clips(r):
        return [(round(k["inicio"], 2), round(k["hasta"] - k["desde"], 2), k["volumen"]) for p in r["proyecto"]["pistas"] if p["tipo"] == "audio" for k in p["clips"]]

    try:
        print("=== 1. silencio ===")
        abrir(tono)
        r = c.llamar("editar_aplicar_a_tramo", 3.0, 5.0, "silencio")
        ok(not r.get("error") and r["resultado"]["clips"] == 1, "silencia el tramo 3-5", str(r.get("error") or r["resultado"]))
        ok(len(estado_clips(r)) == 3, "el clip se partió en tres (antes, el tramo, después)", str(estado_clips(r)))
        f = exportar()
        ok(pico(f, 3.2, 4.8) < 0.01, "en el WAV exportado el tramo está mudo", "%.3f" % pico(f, 3.2, 4.8))
        ok(cerca(pico(f, 0.5, 2.5), 0.5) and cerca(pico(f, 5.5, 11.5), 0.5), "y lo de afuera sigue como estaba", "%.2f / %.2f" % (pico(f, 0.5, 2.5), pico(f, 5.5, 11.5)))
        ok(cerca(audio.picos_rango(f, 0, 12, 10)["hasta"], 12.0, 0.1), "y dura lo mismo (no borra, silencia)")
        r = c.llamar("editar_deshacer")
        ok(len(estado_clips(r)) == 1 and estado_clips(r)[0][2] == 1.0, "un «Deshacer» lo deja como estaba (un solo paso)", str(estado_clips(r)))

        print("=== 2. ganancia ===")
        r = c.llamar("editar_aplicar_a_tramo", 2.0, 4.0, "ganancia", 0.5)
        f = exportar()
        ok(cerca(pico(f, 2.2, 3.8), 0.25) and cerca(pico(f, 5.0, 11.0), 0.5) and cerca(pico(f, 0.2, 1.8), 0.5), "bajar a la mitad: 0,25 adentro, 0,5 afuera",
           "%.2f / %.2f" % (pico(f, 2.2, 3.8), pico(f, 5.0, 11.0)))
        r = c.llamar("editar_aplicar_a_tramo", 6.0, 8.0, "ganancia", 10.0)
        ok("error" in r and "400" in r["error"], "subir de más (por encima de 400 %) se rechaza con un mensaje claro", str(r.get("error")))
        ok(len(estado_clips(r)) == 3, "y el rechazo no deja cortes a medias", str(estado_clips(r)))
        r = c.llamar("editar_aplicar_a_tramo", 6.0, 8.0, "ganancia", 0)
        ok("error" in r, "una ganancia de 0 se rechaza (para eso está el silencio)")
        c.llamar("editar_deshacer")

        print("=== 3. fundidos sobre todo el tramo ===")
        r = c.llamar("editar_aplicar_a_tramo", 4.0, 8.0, "fundido_entrada")
        ok(not r.get("error"), "fundido de entrada en 4-8", str(r.get("error")))
        f = exportar()
        ok(pico(f, 4.0, 4.4) < 0.12 and cerca(pico(f, 5.9, 6.1), 0.25, 0.08) and pico(f, 7.6, 8.0) > 0.4,
           "empieza casi mudo, a mitad vale la mitad y al final llega al volumen entero",
           "%.2f / %.2f / %.2f" % (pico(f, 4.0, 4.4), pico(f, 5.9, 6.1), pico(f, 7.6, 8.0)))
        ok(cerca(pico(f, 0.5, 3.5), 0.5) and cerca(pico(f, 8.5, 11.5), 0.5), "y lo de afuera no cambia")
        c.llamar("editar_deshacer")
        r = c.llamar("editar_aplicar_a_tramo", 4.0, 8.0, "fundido_salida")
        f = exportar()
        ok(pico(f, 4.0, 4.3) > 0.4 and cerca(pico(f, 5.9, 6.1), 0.25, 0.08) and pico(f, 7.7, 8.0) < 0.12,
           "el de salida hace lo contrario", "%.2f / %.2f / %.2f" % (pico(f, 4.0, 4.3), pico(f, 5.9, 6.1), pico(f, 7.7, 8.0)))
        # un tramo que cruza un corte: el fundido sigue siendo uno solo (no dos)
        c.llamar("editar_deshacer")
        c.llamar("editar_dividir", 6.0)
        r = c.llamar("editar_aplicar_a_tramo", 4.0, 8.0, "fundido_entrada")
        f = exportar()
        ok(cerca(pico(f, 5.9, 6.1), 0.25, 0.08) and pico(f, 4.0, 4.4) < 0.12 and pico(f, 7.6, 8.0) > 0.4, "un tramo que cruza un corte hace un solo fundido continuo",
           "%.2f / %.2f / %.2f" % (pico(f, 4.0, 4.4), pico(f, 5.9, 6.1), pico(f, 7.6, 8.0)))
        r = c.llamar("editar_aplicar_a_tramo", 4.5, 7.5, "fundido_salida")
        ok("error" in r and "claves" in r["error"], "y no se pisa un volumen ya animado: avisa", str(r.get("error")))
        c.llamar("editar_deshacer")
        c.llamar("editar_deshacer")

        print("=== 4. invertir ===")
        r = c.llamar("editar_aplicar_a_tramo", 2.0, 6.0, "invertir")
        revs = [k.get("reversa") for p in r["proyecto"]["pistas"] if p["tipo"] == "audio" for k in p["clips"]]
        ok(not r.get("error") and revs.count(True) == 1 and len(revs) == 3, "el tramo queda al revés y lo demás no", str(revs))
        c.llamar("editar_deshacer")

        print("=== 5. normalizar ===")
        abrir(dos)
        r = c.llamar("tramo_normalizar", 0.0, 6.0, -6.0)
        ok(not r.get("error"), "normaliza el tramo suave a -6 dB", str(r.get("error")))
        f = exportar()
        ok(cerca(pico(f, 0.5, 5.5), 0.5, 0.03), "el tramo de 0,15 sube a 0,5 (-6 dB)", "%.3f" % pico(f, 0.5, 5.5))
        ok(cerca(pico(f, 6.5, 11.5), 0.5, 0.03), "y lo que seguía no cambia", "%.3f" % pico(f, 6.5, 11.5))
        r = c.llamar("tramo_normalizar", 6.0, 12.0, -12.0)
        f = exportar()
        ok(cerca(pico(f, 6.5, 11.5), 0.25, 0.03), "uno fuerte baja al nivel pedido (-12 dB: 0,25)", "%.3f" % pico(f, 6.5, 11.5))
        r = c.llamar("tramo_normalizar", 20.0, 25.0, -1.0)
        ok("error" in r, "pasado el final no hay audio: error claro", str(r.get("error")))
        ok("error" in c.llamar("tramo_normalizar", 0.0, 6.0, 5.0), "un nivel por encima de 0 dB se rechaza")

        print("=== 6. pedidos mal hechos ===")
        abrir(tono)
        malos = [("acción desconocida", (1.0, 3.0, "explotar")), ("tramo vacío", (3.0, 3.0, "silencio")), ("texto como tiempo", ("a", 3.0, "silencio")),
                 ("booleano como tiempo", (True, 3.0, "silencio")), ("fuera del audio", (30.0, 40.0, "silencio"))]
        for etiqueta, args in malos:
            r = c.llamar("editar_aplicar_a_tramo", *args)
            ok("error" in r, "se rechaza: " + etiqueta, str(r.get("error")))
        ok(len(estado_clips(c.llamar("editar_aplicar_a_tramo", 0.0, 0.0, "silencio"))) == 1, "y ninguno dejó el proyecto cortado")
        ok(not os.path.exists(os.path.join(RAIZ, "ultimo-error.log")), "no se escribió ultimo-error.log")
    finally:
        api.cerrar()
        shutil.rmtree(salida, ignore_errors=True)


try:
    os.remove(os.path.join(RAIZ, "ultimo-error.log"))
except OSError:
    pass
main()

if fallos:
    print("\nFALLARON %d: %s" % (len(fallos), "; ".join(fallos)))
    sys.exit(1)
print("\nTODO BIEN")
