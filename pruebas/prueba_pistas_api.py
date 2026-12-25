# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un video encima de otro, por la API (lo que va a usar la página), por HTTP y sin ventana.

Uso:  python -I -X utf8 pruebas/prueba_pistas_api.py

  1. «Poner encima», el proyecto que vuelve (la pista V2, el lugar en la imagen de cada clip) y lo que la página necesita saber
     para armar sus controles (los ajustes del lugar y cuántas pistas de video se pueden armar en este sistema);
  2. el lugar en la imagen y sus claves, con «capa» donde iría el id de un efecto;
  3. mover y cambiar de pista: el tope de pistas lo pone la API, la página no puede pasarlo;
  4. en el teléfono (simulado): dos pistas de video; un proyecto de tres hecho en la computadora se abre, se edita y se exporta;
  5. pegar el recuadro a un objeto del video de abajo;
  6. guardar y abrir, exportar, la vista previa corta y los medidores (compuesto, o un clip solo);
  7. pedidos mal armados: errores claros, nunca un 500.
"""

import base64
import http.client
import io
import json
import os
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ["EDITOR_SIN_GPU"] = "1"
os.environ["EDITOR_AJUSTES"] = os.path.join(tempfile.mkdtemp(prefix="prueba-pistas-"), "ajustes.json")
os.environ.pop("MOVIOLA_ANDROID", None)

import app  # noqa: E402
from PIL import Image  # noqa: E402

TMP = tempfile.mkdtemp(prefix="prueba-pistas-api-")
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


class Cliente:
    def __init__(self, srv):
        self.srv = srv

    def llamar(self, nombre, *args):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.puerto, timeout=120)
        cuerpo = json.dumps(list(args)).encode()
        c.putrequest("POST", "/%s/api/%s" % (self.srv.token, nombre), skip_host=True)
        for k, v in (("Host", "127.0.0.1:%d" % self.srv.puerto), ("Content-Type", "application/json"), ("Content-Length", str(len(cuerpo)))):
            c.putheader(k, v)
        c.endheaders(cuerpo)
        r = c.getresponse()
        d = r.read()
        c.close()
        return r.status, (json.loads(d) if d and d[:1] in b"{[" else d)


def pista(p, pid):
    return next((x for x in p["pistas"] if x["id"] == pid), None)


def clips(p, pid):
    x = pista(p, pid)
    return x["clips"] if x else []


def esperar(c, estado, tope=180):
    fin = time.time() + tope
    while time.time() < fin:
        s, r = c.llamar(estado)
        if r.get("estado") in ("listo", "error", "cancelado"):
            return r
        time.sleep(0.3)
    return {"estado": "no terminó"}


def color(png_url, punto):
    with Image.open(io.BytesIO(base64.b64decode(png_url.split(",", 1)[1]))) as im:
        return im.convert("RGB").getpixel(punto)


def es(c, que, tol=40):
    return all(abs(a - b) <= tol for a, b in zip(c, que))


def main():
    rojo = os.path.join(TMP, "rojo.mp4")
    ffmpeg("-f", "lavfi", "-i", "color=c=red:s=640x360:r=30:d=8", "-f", "lavfi", "-i", "sine=f=440:d=8",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", rojo)
    azul = os.path.join(TMP, "azul.mp4")
    ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=640x360:r=25:d=4", "-f", "lavfi", "-i", "sine=f=1500:d=4",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", azul)
    verde = os.path.join(TMP, "verde.mp4")
    ffmpeg("-f", "lavfi", "-i", "color=c=lime:s=640x360:r=30:d=3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", verde)
    musica = os.path.join(TMP, "musica.mp3")
    ffmpeg("-f", "lavfi", "-i", "sine=f=2000:d=6", "-c:a", "libmp3lame", musica)

    api = app.API()
    srv = app.crear_servidor(api)
    c = Cliente(srv)
    try:
        print("=== 1. poner encima ===")
        s, r = c.llamar("abrir", rojo)
        ok("error" not in r, "(abre el video)", str(r.get("error")))
        s, cat = c.llamar("efectos_catalogo")
        capa = cat.get("capa") or {}
        ok(cat.get("pistas_de_video") == 3 and capa.get("nombre") == "Lugar en la imagen"
           and [x["id"] for x in capa.get("params", [])] == ["modo", "posicion", "x", "y", "tamano", "opacidad", "margen"],
           "el catálogo le dice a la página los ajustes del lugar en la imagen y que acá se arman hasta 3 pistas de video", str(cat.get("pistas_de_video")))
        ok("capa" not in cat["efectos"] and any(o["valor"] == "transparente" for q in cat["efectos"]["quitar_fondo"]["params"] if q["id"] == "fondo" for o in q["opciones"]),
           "el lugar no es un efecto de la lista; y «Quitar el fondo» ofrece poner atrás el video de abajo")
        s, r = c.llamar("agregar_medio", azul)
        f_azul = r["fuente"]
        s, r = c.llamar("agregar_medio", verde)
        f_verde = r["fuente"]
        s, r = c.llamar("editar_poner_encima", f_azul, 2.0)
        ok(s == 200 and "error" not in r and r["resultado"]["pista"] == "V2" and r["resultado"]["inicio"] == 2.0, "editar_poner_encima: el clip va a V2", str(r.get("error") or r.get("resultado")))
        cid, grupo = r["resultado"]["clip"], r["resultado"]["grupo"]
        p = r["proyecto"]
        ok([x["id"] for x in p["pistas"]] == ["V1", "A1", "V2", "A2"] and p["version"] == 4 and abs(p["duracion"] - 8.0) < 0.05,
           "el proyecto que vuelve trae las pistas nuevas y es versión 4", str([x["id"] for x in p["pistas"]]))
        cv = clips(p, "V2")[0]
        ok(cv["capa"]["params"]["modo"] == "completa" and cv["transiciones"]["in"]["max"] > 1 and clips(p, "A2")[0]["grupo"] == cv["grupo"],
           "cada clip de arriba trae su lugar en la imagen, y lo que pueden durar sus transiciones")
        ok(cv.get("forma") == round(640 / 360.0, 6) and "forma" not in clips(p, "V1")[0] and "forma" not in clips(p, "A2")[0],
           "y la forma con que se ve (para dibujar su recuadro); los de la principal y los de sonido, no", str(cv.get("forma")))
        s, r = c.llamar("editar_poner_encima", f_verde, 3.0)
        ok(r["resultado"]["pista"] == "V3", "otro que se pisa con ese va a V3")
        cid3 = r["resultado"]["clip"]
        s, r = c.llamar("editar_poner_encima", f_verde, 3.5)
        ok("error" in r and "ya no entra otro video encima" in r["error"] and "proyecto" in r, "un tercero en el mismo lugar no entra: el error viene con el proyecto", r.get("error"))
        s, r = c.llamar("editar_poner_encima", f_azul, 2.0, 3)
        ok(s == 200 and r.get("error") == "Ese pedido no es válido.", "la página no puede pasar el tope de pistas: lo pone la API", str(r)[:120])
        s, r = c.llamar("agregar_audio", musica, 0.0)
        s, r = c.llamar("editar_poner_encima", r["fuente"], 1.0)
        ok("solo se puede poner un video" in (r.get("error") or ""), "una música no se pone encima", r.get("error"))

        print("=== 2. el lugar en la imagen y sus claves ===")
        s, r = c.llamar("editar_capa_cambiar", cid, {"modo": "recuadro", "posicion": "libre", "tamano": 40, "x": 0.0, "y": 0.0})
        ok("error" not in r and clips(r["proyecto"], "V2")[0]["capa"]["params"]["tamano"] == 40, "editar_capa_cambiar", r.get("error"))
        s, r = c.llamar("editar_capa_cambiar", cid, {"tamano": 500})
        ok("error" in r and clips(r["proyecto"], "V2")[0]["capa"]["params"]["tamano"] == 40, "un valor fuera de rango: error, y el proyecto como estaba", r.get("error"))
        s, r = c.llamar("editar_clave_poner", cid, "capa", "x", 3.0, 0.0)
        s, r = c.llamar("editar_clave_poner", cid, "capa", "x", 5.0, 100.0, "suave")
        ok("error" not in r and clips(r["proyecto"], "V2")[0]["capa"]["claves"]["x"] == [[1.0, 0.0], [3.0, 100.0, "suave"]],
           "las claves del lugar se ponen con «capa» donde iría el id del efecto", str(r.get("error") or clips(r["proyecto"], "V2")[0]["capa"].get("claves")))
        s, r = c.llamar("editar_claves_poner", cid, "capa", 4.0, {"x": 30.0, "y": 60.0})
        ok("error" not in r and len(clips(r["proyecto"], "V2")[0]["capa"]["claves"]["x"]) == 3, "claves_poner (arrastrar el recuadro en el visor)", r.get("error"))
        s, r = c.llamar("editar_clave_mover", cid, "capa", "x", 4.0, 4.2)
        s, r = c.llamar("editar_clave_curva", cid, "capa", "x", 4.2, "resorte")
        s, r = c.llamar("editar_clave_quitar", cid, "capa", "y", 4.0)
        ok("error" not in r, "mover una clave, cambiarle la curva y quitar otra", r.get("error"))
        s, r = c.llamar("editar_claves_borrar", cid, "capa")
        ok("error" not in r and "claves" not in clips(r["proyecto"], "V2")[0]["capa"], "claves_borrar")
        s, r = c.llamar("editar_clave_poner", clips(r["proyecto"], "V1")[0]["id"], "capa", "x", 1.0, 5.0)
        ok("error" in r and "encima de otro video" in r["error"], "a un clip de la pista principal no se le ponen", r.get("error"))
        s, r = c.llamar("editar_deshacer")
        s, r = c.llamar("editar_rehacer")
        ok("error" not in r and r["proyecto"]["puede_deshacer"], "deshacer y rehacer")

        print("=== 3. mover y cambiar de pista ===")
        s, r = c.llamar("editar_mover_clip", cid3, 6.2)
        ok("error" not in r and r["resultado"] == {"inicio": 6.2, "fin": 9.2, "pista": "V3"} and abs(r["proyecto"]["duracion"] - 9.2) < 0.01,
           "mover un clip de arriba: puede seguir después del final de la principal (el proyecto se alarga)", str(r.get("error") or r.get("resultado")))
        s, r = c.llamar("editar_mover_clip", cid3, 6.2, "V2")
        ok("error" not in r and r["resultado"]["pista"] == "V2" and pista(r["proyecto"], "V3") is None, "cambiarlo de pista: a V2, y V3 desaparece", str(r.get("error")))
        s, r = c.llamar("editar_mover_clip", cid3, 6.2, "V3", 3)
        ok(r.get("error") == "Ese pedido no es válido.", "tampoco acá la página puede pasar el tope", str(r)[:100])
        s, r = c.llamar("editar_mover_clip", cid3, 2.5, "V2")
        ok("Se superpone" in (r.get("error") or ""), "a un lugar donde pisa a otro, no", r.get("error"))
        s, r = c.llamar("editar_mover_clip", cid3, 6.2, "V9")
        ok("error" in r, "ni a una pista que no existe", r.get("error"))
        s, r = c.llamar("proyecto_estado")
        musica_cid = next(x["id"] for q in r["proyecto"]["pistas"] if q["tipo"] == "audio" and q["id"] != "A1" for x in q["clips"] if x["grupo"] not in (cv["grupo"],) and len([1 for z in r["proyecto"]["pistas"] for y in z["clips"] if y["grupo"] == x["grupo"]]) == 1)
        s, r = c.llamar("editar_mover_clip", musica_cid, 1.0)
        ok("error" not in r and r["resultado"] is None, "la música se sigue moviendo como siempre, con dos argumentos", str(r.get("error")))
        s, r = c.llamar("editar_recortar_borde", grupo, "fin", 5.013)
        ok("error" not in r and abs(clips(r["proyecto"], "V2")[0]["hasta"] - 3.013) < 1e-6, "acortar un clip de arriba: al instante pedido", r.get("error"))
        s, r = c.llamar("editar_poner_transicion", grupo, "disolver", 0.5)
        cv = clips(r["proyecto"], "V2")[0]
        ok("error" not in r and cv["transicion"] == {"tipo": "disolver", "duracion": 0.5} and "transicion_salida" not in cv, "una transición al entrar, con los argumentos de siempre", r.get("error"))
        s, r = c.llamar("editar_poner_transicion", grupo, "circulo", 0.4, "out")
        cv = clips(r["proyecto"], "V2")[0]
        largo = (cv["hasta"] - cv["desde"]) / cv.get("velocidad", 1.0)
        ok("error" not in r and cv["transicion_salida"] == {"tipo": "circulo", "duracion": 0.4} and abs(cv["transiciones"]["in"]["max"] - min(3.0, largo - 0.4)) < 1e-3
           and abs(cv["transiciones"]["out"]["max"] - min(3.0, largo - 0.5)) < 1e-3, "otra al salir; y se le dice a la página cuánto puede durar cada una", str(cv.get("transiciones")))
        for args, que in ((("pixelar", 0.5), "pista principal"), (("disolver", 0.5, "arriba"), "de entrada o de salida"), (("disolver", 9.0), "La transición dura entre")):
            s, r = c.llamar("editar_poner_transicion", grupo, *args)
            ok(que in (r.get("error") or ""), "no se puede: %s" % (args,), r.get("error"))
        c.llamar("editar_quitar_transicion", grupo, "out")
        s, r = c.llamar("editar_quitar_transicion", grupo)
        cv = clips(r["proyecto"], "V2")[0]
        ok("error" not in r and cv["transicion"] is None and "transicion_salida" not in cv, "y se quitan de a una", r.get("error"))

        print("=== 4. en el teléfono: dos pistas de video ===")
        os.environ["MOVIOLA_ANDROID"] = "1"
        try:
            s, cat = c.llamar("efectos_catalogo")
            ok(cat.get("pistas_de_video") == 2, "el catálogo dice que acá se arman 2 pistas de video", str(cat.get("pistas_de_video")))
            s, r = c.llamar("editar_poner_encima", f_verde, 2.5)
            ok("teléfono" in (r.get("error") or ""), "un video que se pisa con el que ya está encima no entra (no hay tercera pista)", r.get("error"))
            s, r = c.llamar("editar_mover_clip", cid3, 6.2, "V3")
            ok("teléfono" in (r.get("error") or ""), "ni se puede pasar un clip a la tercera pista", r.get("error"))
            s, r = c.llamar("editar_mover_clip", cid3, 6.5)
            ok("error" not in r and r["resultado"]["pista"] == "V2", "pero mover lo que hay, sí", r.get("error"))
        finally:
            os.environ.pop("MOVIOLA_ANDROID", None)
        # un proyecto de tres pistas hecho en la computadora: en el teléfono se abre, se edita y se exporta
        s, r = c.llamar("editar_mover_clip", cid3, 3.0, "V3")
        ok("error" not in r and pista(r["proyecto"], "V3") is not None, "(de vuelta en la computadora: el clip a V3, de 3 a 6)", r.get("error"))
        s, r = c.llamar("editar_capa_cambiar", cid3, {"modo": "recuadro", "posicion": "abajo_derecha", "tamano": 30, "margen": 0})
        guardado = os.path.join(TMP, "tres-pistas.moviola")
        r = api._guardar_en(guardado)                        # por la API pregunta dónde: acá, directo
        ok("error" not in r and os.path.isfile(guardado), "(se guarda)", str(r.get("error")))
        with open(guardado, encoding="utf-8") as fh:
            ok(json.load(fh)["version"] == 4, "el archivo guardado es versión 4")
        os.environ["MOVIOLA_ANDROID"] = "1"
        try:
            s, r = c.llamar("abrir", guardado)
            p = r.get("proyecto") or {}
            ok("error" not in r and [x["id"] for x in p.get("pistas", []) if x["tipo"] == "video"] == ["V1", "V2", "V3"], "en el teléfono se abre con sus tres pistas", str(r.get("error")))
            s, r = c.llamar("editar_mover_clip", cid3, 3.5)
            ok("error" not in r and r["resultado"] == {"inicio": 3.5, "fin": 6.5, "pista": "V3"}, "y el clip de la tercera pista se puede mover en el tiempo", str(r.get("error") or r.get("resultado")))
            s, r = c.llamar("editar_capa_cambiar", cid3, {"opacidad": 0.9})
            ok("error" not in r, "y cambiarle el lugar", r.get("error"))
            s, r = c.llamar("editar_deshacer")
            s, r = c.llamar("editar_deshacer")
        finally:
            os.environ.pop("MOVIOLA_ANDROID", None)

        print("=== 5. pegar el recuadro a un objeto del video de abajo ===")
        s, r = c.llamar("proyecto_estado")
        p = r["proyecto"]
        f_rojo = clips(p, "V1")[0]["fuente"]
        recorrido = [[round(2.0 + 0.2 * i, 4), round(0.05 + 0.04 * i, 4), 0.45, round(0.15 + 0.04 * i, 4), 0.55] for i in range(16)]
        s, r = c.llamar("editar_objeto_poner", f_rojo, {"s": 2.0, "puntos": [[0.1, 0.5, True]]}, recorrido, 5, "La pelota")
        ok("error" not in r, "(un objeto marcado en el video de abajo)", r.get("error"))
        oid = r["resultado"]
        s, r = c.llamar("editar_capa_cambiar", cid, {"tamano": 20})
        s, r = c.llamar("objeto_pegar_capa", cid, oid)
        capa = clips(r.get("proyecto") or p, "V2")[0]["capa"]
        ok("error" not in r and r["resultado"] >= 10 and capa["params"]["posicion"] == "libre" and len(capa["claves"]["x"]) == r["resultado"],
           "objeto_pegar_capa: mide los dos videos y pone las claves de lugar", str(r.get("error") or r.get("resultado")))
        s, r = c.llamar("objeto_pegar_capa", clips(p, "V1")[0]["id"], oid)
        ok("encima de otro video" in (r.get("error") or ""), "con un clip que no es de arriba: error", r.get("error"))
        s, r = c.llamar("objeto_pegar_capa", cid, "o99")
        ok("error" in r, "con un objeto que no está: error", r.get("error"))
        s, r = c.llamar("objeto_pegar_capa", cid, ["o1"])
        ok(r.get("error") == "Pedido no válido.", "con algo que no es un id: error", r.get("error"))
        s, r = c.llamar("editar_claves_borrar", cid, "capa")
        s, r = c.llamar("editar_capa_cambiar", cid, {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 0})

        print("=== 6. exportar, la vista previa y los medidores ===")
        carpeta = os.path.join(TMP, "salida")
        os.makedirs(carpeta)
        s, r = c.llamar("exportar_iniciar", {"carpeta": carpeta, "formato": "original"})
        ok(s == 200 and "error" not in r, "exportar_iniciar", str(r)[:160])
        res = esperar(c, "exportar_estado")
        ok(res.get("estado") == "listo" and os.path.isfile(res.get("archivo", "")) and abs(res.get("duracion", 0) - 8.0) < 0.2, "exporta el proyecto de tres pistas",
           str(res.get("error") or res.get("estado")))
        if os.path.isfile(res.get("archivo", "")):
            import av
            cont = av.open(res["archivo"])
            cuadros = {i: f.to_image() for i, f in enumerate(cont.decode(cont.streams.video[0])) if i in (30, 75, 120, 200)}
            cont.close()
            # a los 2,5 s: el azul (V2, recuadro arriba a la izquierda, 40 %); a los 4 s: además el verde (V3, abajo a la derecha, 30 %)
            ok(es(cuadros[75].getpixel((40, 40)), (0, 0, 255)) and es(cuadros[75].getpixel((600, 340)), (255, 0, 0)) and es(cuadros[30].getpixel((40, 40)), (255, 0, 0)),
               "a los 2,5 s se ve el recuadro de V2 y el resto es la principal", "%s %s" % (cuadros[75].getpixel((40, 40)), cuadros[75].getpixel((600, 340))))
            ok(es(cuadros[120].getpixel((600, 340)), (0, 255, 0)) and es(cuadros[120].getpixel((40, 40)), (0, 0, 255)) and es(cuadros[200].getpixel((40, 40)), (255, 0, 0)),
               "a los 4 s, además el de V3; a los 6,7 s ya no queda ninguno", "%s %s" % (cuadros[120].getpixel((600, 340)), cuadros[200].getpixel((40, 40))))
        s, r = c.llamar("previa_iniciar", 2.0)
        ok(s == 200 and "error" not in r, "previa_iniciar", str(r)[:160])
        fin = esperar(c, "previa_estado")
        ok(fin.get("estado") == "listo" and fin.get("url"), "la vista previa corta sale", str(fin.get("error") or fin.get("estado")))
        s, r = c.llamar("medidor", "histograma", 2.5)
        ok("error" not in r and r.get("png", "").startswith("data:image/png"), "un medidor, sobre la imagen compuesta", r.get("error"))
        s, r = c.llamar("caras_cuadro", 2.5, "alta", False, ["c1"])
        ok(r.get("error") == "Pedido no válido.", "caras_cuadro con un clip que no es un id: error claro", r.get("error"))
        from motor import medidores
        with api._lock_proyecto:
            copia = api.proyecto.instantanea()
        compuesto = medidores.medir(copia, 2.5, "cuadro")
        solo_abajo = medidores.medir(copia, 2.5, "cuadro", solo=clips(p, "V1")[0]["id"])
        solo_arriba = medidores.medir(copia, 2.5, "cuadro", solo=cid)
        url = lambda b: "data:image/png;base64," + base64.b64encode(b).decode("ascii")     # noqa: E731
        ok(es(color(url(compuesto), (40, 40)), (0, 0, 255)) and es(color(url(compuesto), (600, 340)), (255, 0, 0)), "el cuadro compuesto: el recuadro sobre la principal")
        ok(es(color(url(solo_abajo), (40, 40)), (255, 0, 0)), "el cuadro del clip de abajo SOLO: sin el recuadro encima", str(color(url(solo_abajo), (40, 40))))
        ok(es(color(url(solo_arriba), (40, 40)), (0, 0, 255)) and es(color(url(solo_arriba), (600, 340)), (0, 0, 255)), "el cuadro del clip de arriba SOLO: entero, a toda la imagen",
           str(color(url(solo_arriba), (600, 340))))
        try:
            medidores.medir(copia, 2.5, "cuadro", solo="c999")
            ok(False, "un clip que no existe: error")
        except medidores.ErrorMedidor as e:
            ok("ya no existe" in str(e), "un clip que no existe: error", str(e))

        print("=== 7. pedidos mal armados ===")
        mal = []
        for nombre, args in (("editar_poner_encima", []), ("editar_poner_encima", [f_azul]), ("editar_poner_encima", [f_azul, "2"]), ("editar_poner_encima", [None, 2.0]),
                             ("editar_poner_encima", [["s1"], 2.0]), ("editar_poner_encima", [f_azul, -1.0]), ("editar_poner_encima", [f_azul, 1e308]),
                             ("editar_capa_cambiar", [cid]), ("editar_capa_cambiar", [cid, None]), ("editar_capa_cambiar", [cid, {"modo": ["recuadro"]}]),
                             ("editar_capa_cambiar", [cid, {"opacidad": "0.5"}]), ("editar_capa_cambiar", ["c999", {"opacidad": 0.5}]),
                             ("editar_mover_clip", [cid]), ("editar_mover_clip", [cid, "2"]), ("editar_mover_clip", [cid, 2.0, 2]), ("editar_mover_clip", [cid, 2.0, ["V2"]]),
                             ("editar_mover_clip", [cid, 2.0, {"a": 1}]), ("editar_clave_poner", [cid, "capa", "modo", 3.0, 1]), ("editar_clave_poner", [cid, "capa", "x", 3.0, "5"]),
                             ("objeto_pegar_capa", []), ("objeto_pegar_capa", [cid]), ("objeto_pegar_capa", [cid, oid, 1.0])):
            s, r = c.llamar(nombre, *args)
            if s != 200 or not isinstance(r, dict) or "error" not in r:
                mal.append("%s%r -> %s %s" % (nombre, args, s, str(r)[:80]))
        ok(not mal, "veintidós pedidos mal armados: todos contestan con un error claro (200 con «error»), ninguno con un 500", "; ".join(mal[:3]))
        s, r = c.llamar("proyecto_estado")
        with api._lock_proyecto:
            problemas = api.proyecto.validar()
        ok(not problemas, "y el proyecto sigue siendo válido", str(problemas[:2]))

        print("=== 8. la forma con que se ve cada clip de arriba: la que va a usar el exportador ===")
        os.environ.pop("MOVIOLA_ANDROID", None)
        pixeles = os.path.join(TMP, "pixeles.mp4")          # guardado de 480 x 360 con píxeles anchos: se ve de 640 x 360
        ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=480x360:r=25:d=3", "-vf", "setsar=4/3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", pixeles)
        celular = os.path.join(TMP, "celular.mp4")          # guardado de 640 x 360 con la rotación anotada: se ve parado
        ffmpeg("-display_rotation", "90", "-i", verde, "-c", "copy", celular)
        s, r = c.llamar("abrir", rojo)
        ok("error" not in r, "(un proyecto nuevo)", str(r.get("error")))
        formas, fuentes, cids = {}, {}, {}
        for nombre, ruta, t in (("pixeles", pixeles, 0.0), ("celular", celular, 4.0)):
            s, r = c.llamar("agregar_medio", ruta)
            s, r = c.llamar("editar_poner_encima", r["fuente"], t)
            cids[nombre] = r["resultado"]["clip"]
            x = clips(r["proyecto"], "V2")[-1]
            formas[nombre], fuentes[nombre] = x.get("forma"), r["proyecto"]["fuentes"][x["fuente"]]
        ok(formas["pixeles"] == round(640 / 360.0, 6) and (fuentes["pixeles"]["ancho"], fuentes["pixeles"]["alto"]) == (480, 360),
           "un video de píxeles no cuadrados (cámara vieja): la forma es la que se ve, 16:9, aunque el archivo esté guardado de 480 x 360", str(formas["pixeles"]))
        ok(formas["celular"] == round(360 / 640.0, 6), "un video de celular con la rotación anotada: parado", str(formas["celular"]))
        s, r = c.llamar("editar_agregar_efecto", cids["pixeles"], "rotar")
        eid = clips(r["proyecto"], "V2")[0]["efectos"][0]["id"]
        s, r = c.llamar("editar_cambiar_efecto", cids["pixeles"], eid, {"grados": "90"})
        ok(clips(r["proyecto"], "V2")[0]["forma"] == round(360 / 640.0, 6), "con el efecto de girar un cuarto de vuelta, la forma ya girada", str(clips(r["proyecto"], "V2")[0].get("forma")))
        s, r = c.llamar("editar_activar_efecto", cids["pixeles"], eid, False)
        ok(clips(r["proyecto"], "V2")[0]["forma"] == round(640 / 360.0, 6), "y con el efecto apagado, la de antes")
        # si el archivo no está a mano (se movió, un disco que no está puesto), la forma sale de lo que guardó el proyecto
        try:
            os.replace(pixeles, pixeles + ".no")
            movido = True
        except OSError as e:                 # en Windows, si algo lo tiene abierto, no se deja mover
            movido = False
            print("SALTEADA la comprobación sin el archivo a mano: no lo pude mover (%s)" % e)
        if movido:
            try:
                s, r = c.llamar("proyecto_estado")
                ok(s == 200 and clips(r["proyecto"], "V2")[0]["forma"] == round(480 / 360.0, 6),
                   "sin el archivo a mano no falla: usa las medidas que guardó el proyecto", str(clips(r["proyecto"], "V2")[0].get("forma")))
            finally:
                os.replace(pixeles + ".no", pixeles)

        print("=== 9. tramos en negro, y pasar un clip de una línea a otra ===")
        s, r = c.llamar("abrir", rojo)                       # 8 s
        s, r = c.llamar("editar_dividir", 3.0)
        s, r = c.llamar("editar_dividir", 5.0)
        ok("error" not in r and r["proyecto"]["version"] == 1 and len(clips(r["proyecto"], "V1")) == 3, "(un proyecto nuevo, en tres clips)", str(r.get("error")))
        g = [x["grupo"] for x in clips(r["proyecto"], "V1")]
        s, r = c.llamar("editar_dejar_en_negro", g[1])
        ok("error" not in r and r["resultado"] == {"desde": 3.0, "hasta": 5.0, "duracion": 2.0, "al_final": False} and r["proyecto"]["version"] == 5
           and [(x["inicio"]) for x in clips(r["proyecto"], "V1")] == [0.0, 5.0] and abs(r["proyecto"]["duracion"] - 8.0) < 0.05,
           "editar_dejar_en_negro: nada se corre, y el proyecto pasa a la versión 5", str(r.get("error") or r.get("resultado")))
        s, r = c.llamar("editar_cerrar_hueco", 4.0)
        ok("error" not in r and r["proyecto"]["version"] == 1 and abs(r["proyecto"]["duracion"] - 6.0) < 0.05, "editar_cerrar_hueco: se corre lo que sigue y vuelve a la versión 1", str(r.get("error")))
        s, r = c.llamar("editar_deshacer")
        s, r = c.llamar("editar_deshacer")
        s, r = c.llamar("editar_dejar_en_negro_rango", 3.5, 4.5, "imagen")
        ok("error" not in r and [x["inicio"] for x in clips(r["proyecto"], "V1")] == [0.0, 3.0, 4.5, 5.0] and sum(x["hasta"] - x["desde"] for x in clips(r["proyecto"], "A1")) > 7.9,
           "editar_dejar_en_negro_rango, solo la imagen: el sonido sigue entero", str(r.get("error")))
        s, r = c.llamar("editar_deshacer")
        s, r = c.llamar("editar_pasar_arriba", g[1])
        ok("error" not in r and r["resultado"]["pista"] == "V2" and r["resultado"]["inicio"] == 3.0 and clips(r["proyecto"], "V2")[0]["capa"]["params"]["modo"] == "completa"
           and clips(r["proyecto"], "V2")[0].get("forma"), "editar_pasar_arriba: a «Video 2», en el mismo lugar, a pantalla completa y con su forma", str(r.get("error") or r.get("resultado")))
        s, r = c.llamar("editar_pasar_arriba", g[2], 3.5, "V3")
        ok("error" not in r and r["resultado"]["pista"] == "V3" and r["resultado"]["inicio"] == 3.5, "a «Video 3», donde se lo suelta", str(r.get("error")))
        s, r = c.llamar("editar_pasar_arriba", g[0], 0.0, "V2", 3)
        ok(r.get("error") == "Ese pedido no es válido.", "la página no puede pasar el tope de pistas", str(r)[:100])
        s, r = c.llamar("editar_bajar_a_la_principal", g[2], 6.0)
        ok("error" not in r and r["resultado"]["corrio"] is False and r["resultado"]["inicio"] == 6.0 and r["resultado"]["perdio_lugar"] is False, "editar_bajar_a_la_principal, al negro: no corre nada",
           str(r.get("error") or r.get("resultado")))
        s, r = c.llamar("editar_bajar_a_la_principal", g[1], 1.0)
        ok("error" not in r and r["resultado"]["corrio"] is True and r["resultado"]["inicio"] == 0.0, "y sobre un clip: al corte más cercano, corriendo lo que sigue", str(r.get("error") or r.get("resultado")))
        for _ in range(3):
            s, r = c.llamar("editar_deshacer")                # queda: g[1] en V2, g[2] en la principal, y negro de 3 a 5
        os.environ["MOVIOLA_ANDROID"] = "1"
        try:
            s, r = c.llamar("editar_pasar_arriba", g[2], 3.5)
            ok("teléfono entra un solo video encima" in (r.get("error") or ""), "en el teléfono, donde ya hay uno encima no entra otro", r.get("error"))
            s, r = c.llamar("editar_pasar_arriba", g[2], 5.0, "V3")
            ok("teléfono hay una sola pista" in (r.get("error") or ""), "ni se puede pedir la tercera pista", r.get("error"))
            s, r = c.llamar("editar_pasar_arriba", g[2])
            ok("error" not in r and r["resultado"]["pista"] == "V2", "y donde no hay, sí", r.get("error"))
            s, r = c.llamar("editar_deshacer")
        finally:
            os.environ.pop("MOVIOLA_ANDROID", None)
        en_negro = os.path.join(TMP, "en-negro.moviola")
        s, r = c.llamar("editar_eliminar_clip", clips(r["proyecto"], "V2")[0]["id"])
        r = api._guardar_en(en_negro)
        with open(en_negro, encoding="utf-8") as fh:
            v = json.load(fh)["version"]
        s, r = c.llamar("abrir", en_negro)
        ok(v == 5 and "error" not in r and [x["inicio"] for x in clips(r["proyecto"], "V1")] == [0.0, 5.0], "guardado como versión 5 y vuelto a abrir, el hueco sigue", "%s %s" % (v, r.get("error")))
        mal = []
        for nombre, args in (("editar_dejar_en_negro", []), ("editar_dejar_en_negro", ["g999"]), ("editar_dejar_en_negro", [g[0], "nada"]), ("editar_dejar_en_negro", [[g[0]]]),
                             ("editar_dejar_en_negro_rango", [1.0]), ("editar_dejar_en_negro_rango", ["a", 2.0]), ("editar_dejar_en_negro_rango", [3.2, 4.0]), ("editar_dejar_en_negro_rango", [None, 1.0]),
                             ("editar_dejar_en_negro_rango", [0.0, 100.0]),
                             ("editar_cerrar_hueco", []), ("editar_cerrar_hueco", ["4"]), ("editar_cerrar_hueco", [1.0]), ("editar_cerrar_hueco", [None]), ("editar_cerrar_hueco", [True]),
                             ("editar_pasar_arriba", []), ("editar_pasar_arriba", ["g999"]), ("editar_pasar_arriba", [g[0], "1"]), ("editar_pasar_arriba", [g[0], 1e308]), ("editar_pasar_arriba", [g[0], 1.0, "V1"]),
                             ("editar_pasar_arriba", [g[0], 1.0, ["V2"]]), ("editar_bajar_a_la_principal", []), ("editar_bajar_a_la_principal", [g[0]]), ("editar_bajar_a_la_principal", ["g999", 1.0]),
                             ("editar_bajar_a_la_principal", [{"a": 1}])):
            s, r = c.llamar(nombre, *args)
            if s != 200 or not isinstance(r, dict) or "error" not in r:
                mal.append("%s%r -> %s %s" % (nombre, args, s, str(r)[:80]))
        ok(not mal, "veinticuatro pedidos mal armados: todos contestan con un error claro", "; ".join(mal[:3]))
        with api._lock_proyecto:
            problemas = api.proyecto.validar()
        ok(not problemas and [x["inicio"] for x in clips(c.llamar("proyecto_estado")[1]["proyecto"], "V1")] == [0.0, 5.0], "y el proyecto queda como estaba", str(problemas[:2]))
    finally:
        os.environ.pop("MOVIOLA_ANDROID", None)
        api.cerrar()
    print()
    print("TODO BIEN" if not fallos else "FALLARON %d:\n  - " % len(fallos) + "\n  - ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
