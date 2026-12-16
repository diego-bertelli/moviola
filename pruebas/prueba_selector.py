# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El selector de archivos de la página (api/selector.py), sin la página: lo que lista, lo que deja elegir y lo que no.

Uso:  python -I pruebas/prueba_selector.py

Se arma un «teléfono» de mentira (Movies, Download, una carpeta privada al lado) y se comprueba que el selector no sale
de las carpetas permitidas —ni con «..», ni con una ruta suelta, ni por un enlace simbólico—, que filtra por tipo de
archivo, que cada modo (uno, varios, carpeta, guardar) devuelve lo mismo que el selector del sistema, y que por la API
(con la llave) hace lo mismo. La parte que se ve la prueba pruebas/prueba_selector_app.py.
"""

import http.client
import json
import os
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
TMP = tempfile.mkdtemp(prefix="prueba-selector-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

from api import selector  # noqa: E402

FALLAS = []
TIPOS = ("Video y audio (*.mp4;*.MOV;*.mp3)", )
TODOS = ("Proyectos de Moviola (*.moviola)", "Todos los archivos (*.*)")


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + detalle if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


def tocar(*partes):
    ruta = os.path.join(TMP, *partes)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(b"x" * 10)
    return ruta


def pedir_en_hilo(s, *args, **kw):
    """Hace el pedido como lo hace _elegir (se queda esperando) y devuelve una caja donde aparece la respuesta."""
    caja = {}
    h = threading.Thread(target=lambda: caja.update(valor=s.pedir(*args, **kw)), daemon=True)
    h.start()
    p = None
    for _ in range(100):
        p = s.esperar(0.05)
        if p:
            break
    caja["pedido"], caja["hilo"] = p, h
    return caja


def respuesta(caja):
    caja["hilo"].join(5)
    return caja.get("valor", "SIGUE ESPERANDO")


def main():
    movies, descargas, privada = os.path.join(TMP, "tel", "Movies"), os.path.join(TMP, "tel", "Download"), os.path.join(TMP, "privada")
    v1, v2 = tocar("tel", "Movies", "viaje 2.mp4"), tocar("tel", "Movies", "viaje 10.MOV")
    tocar("tel", "Movies", "notas.txt"); tocar("tel", "Movies", ".oculto.mp4"); tocar("tel", "Movies", "Sub", "adentro.mp4")
    tocar("tel", "Download", "tema.mp3"); proy = tocar("tel", "Download", "corto.moviola")
    os.makedirs(os.path.join(descargas, "carpeta.moviola"))
    secreto = tocar("privada", "llave.mp4")
    os.symlink(privada, os.path.join(movies, "atajo"))
    os.symlink(secreto, os.path.join(movies, "atajo.mp4"))
    s = selector.SelectorEnPagina([("Videos", movies), ("Descargas", descargas), ("No existe", os.path.join(TMP, "nada")), ("Repetida", movies)])
    real = os.path.realpath

    print("=== 1. las carpetas permitidas ===")
    ok([n for n, _ in s.raices] == ["Videos", "Descargas"], "quedan las que existen, sin repetir", str(s.raices))
    r = s.listar()
    ok(r["carpeta"] is None and [x["nombre"] for x in r["raices"]] == ["Videos", "Descargas"] and r["entradas"] == [], "sin carpeta: solo el punto de partida")
    ok(s.esperar(0.05) is None, "sin pedido, esperar() devuelve None al rato")

    print("=== 2. listar ===")
    caja = pedir_en_hilo(s, "uno", "Abrir", TIPOS)
    p = caja["pedido"]
    ok(p and p["modo"] == "uno" and p["titulo"] == "Abrir" and p["extensiones"] == [".mov", ".mp3", ".mp4"], "el pedido llega a la página con sus tipos", str(p))
    r = s.listar(movies)
    nombres = [x["nombre"] for x in r["entradas"]]
    ok(nombres == ["Sub", "viaje 2.mp4", "viaje 10.MOV"], "carpetas primero, después los archivos del tipo pedido, en orden natural (2 antes que 10)", str(nombres))
    ok("notas.txt" not in nombres and ".oculto.mp4" not in nombres, "ni los de otro tipo ni los ocultos")
    ok("atajo" not in nombres and "atajo.mp4" not in nombres, "ni los enlaces que apuntan afuera de lo permitido")
    ok(r["arriba"] is None and r["carpeta"] == real(movies), "desde una carpeta permitida no se sube más")
    sub = s.listar(os.path.join(movies, "Sub"))
    ok(sub["arriba"] == real(movies) and [x["nombre"] for x in sub["entradas"]] == ["adentro.mp4"], "una subcarpeta: su contenido y por dónde volver")
    for nombre, ruta in (("la de al lado (privada)", privada), ("con «..»", os.path.join(movies, "..", "..", "privada")), ("la raíz", os.sep),
                         ("por el enlace", os.path.join(movies, "atajo")), ("una ruta relativa", "tel/Movies"), ("algo que no es texto", 7),
                         ("la carpeta de arriba de todas", os.path.join(TMP, "tel"))):
        r = s.listar(ruta)
        ok("error" in r, "no lista %s" % nombre, str(r)[:80])

    print("=== 3. elegir uno ===")
    for nombre, valor in (("un archivo de afuera", secreto), ("por el enlace", os.path.join(movies, "atajo.mp4")), ("con «..»", os.path.join(movies, "..", "..", "privada", "llave.mp4")),
                          ("uno de otro tipo", os.path.join(movies, "notas.txt")), ("una carpeta", movies), ("uno que no existe", os.path.join(movies, "no.mp4")),
                          ("una lista", [v1]), ("un número", 5)):
        r = s.responder(p["id"], valor)
        ok("error" in r, "no deja elegir %s" % nombre, str(r)[:70])
    ok("valor" not in caja, "y el pedido sigue esperando")
    ok("error" in s.responder(p["id"] + 7, v1), "una respuesta para otro pedido no vale")
    ok(s.responder(p["id"], v1) == {"ok": True} and respuesta(caja) == real(v1), "elegir uno bueno devuelve su ruta", str(caja.get("valor")))
    ok("error" in s.responder(p["id"], v2), "y ese pedido ya no acepta otra respuesta")

    print("=== 4. varios, carpeta, cancelar ===")
    caja = pedir_en_hilo(s, "varios", "Agregar", TIPOS)
    p = caja["pedido"]
    ok(p["carpeta"] == real(movies), "el siguiente selector abre en la carpeta donde se eligió la última vez", str(p["carpeta"]))
    ok("error" in s.responder(p["id"], []) and "error" in s.responder(p["id"], [v1, secreto]) and "error" in s.responder(p["id"], v1), "varios: ni vacío, ni con uno de afuera, ni suelto")
    ok(s.responder(p["id"], [v2, v1]) == {"ok": True} and respuesta(caja) == [real(v2), real(v1)], "varios: la lista, en el orden elegido")
    caja = pedir_en_hilo(s, "carpeta", "Carpeta de destino")
    p = caja["pedido"]
    ok([x["nombre"] for x in s.listar(movies)["entradas"]] == ["Sub"], "elegir carpeta: solo se ven carpetas")
    ok("error" in s.responder(p["id"], privada) and "error" in s.responder(p["id"], v1), "carpeta: ni una de afuera ni un archivo")
    ok(s.responder(p["id"], descargas) == {"ok": True} and respuesta(caja) == real(descargas), "carpeta: devuelve la carpeta")
    caja = pedir_en_hilo(s, "uno", "Abrir un proyecto", TODOS)
    p = caja["pedido"]
    ok(p["extensiones"] == [".moviola"] and [x["nombre"] for x in s.listar(descargas)["entradas"]] == ["carpeta.moviola", "corto.moviola"],
       "con «Proyectos» y «Todos los archivos» se ven los proyectos (y las carpetas)", str(p["extensiones"]))
    ok(selector._extensiones(("Todos los archivos (*.*)",)) is None and selector._extensiones(()) is None, "solo sin ningún tipo con nombre se ve todo")
    ok(s.responder(p["id"], None) == {"ok": True} and respuesta(caja) == "", "cancelar devuelve '' (como el selector del sistema)")
    caja = pedir_en_hilo(s, "varios", "Agregar", TIPOS)
    s.responder(caja["pedido"]["id"], None)
    ok(respuesta(caja) == [], "cancelar con «varios» devuelve la lista vacía")

    print("=== 5. guardar ===")
    caja = pedir_en_hilo(s, "guardar", "Guardar el proyecto", ("Proyectos de Moviola (*.moviola)",), carpeta=descargas, nombre="mi corto", extension=".moviola")
    p = caja["pedido"]
    ok(p["carpeta"] == real(descargas) and p["nombre"] == "mi corto" and p["extension"] == ".moviola", "llega con la carpeta, el nombre y la extensión de partida", str(p))
    for nombre, valor in (("sin nombre", {"carpeta": descargas, "nombre": "  "}), ("con una barra", {"carpeta": descargas, "nombre": "a/b"}),
                          ("que sube con «..»", {"carpeta": descargas, "nombre": "..\\..\\x"}), ("oculto", {"carpeta": descargas, "nombre": ".x"}),
                          ("en una carpeta de afuera", {"carpeta": privada, "nombre": "x"}), ("larguísimo", {"carpeta": descargas, "nombre": "x" * 300}),
                          ("que es una carpeta", {"carpeta": descargas, "nombre": "carpeta"}), ("que no es un objeto", "x")):
        r = s.responder(p["id"], valor)
        ok("error" in r, "guardar: no acepta un nombre %s" % nombre, str(r)[:70])
    r = s.responder(p["id"], {"carpeta": descargas, "nombre": "corto"})
    ok(r == {"existe": True, "nombre": "corto.moviola"} and "valor" not in caja, "si ya existe avisa y espera la confirmación", str(r))
    ok(s.responder(p["id"], {"carpeta": descargas, "nombre": "corto", "reemplazar": True}) == {"ok": True} and respuesta(caja) == real(proy),
       "confirmado, devuelve esa ruta", str(caja.get("valor")))
    caja = pedir_en_hilo(s, "guardar", "Guardar", (), carpeta=privada, nombre="x", extension=".moviola")
    ok(caja["pedido"]["carpeta"] == real(descargas), "una carpeta de partida de afuera no se usa (abre en la última)", str(caja["pedido"]["carpeta"]))
    s.responder(caja["pedido"]["id"], {"carpeta": movies, "nombre": "nuevo.MOVIOLA"})
    ok(respuesta(caja) == os.path.join(real(movies), "nuevo.MOVIOLA"), "un nombre nuevo, con la extensión ya puesta, no la repite", str(caja.get("valor")))

    print("=== 6. uno a la vez, y cerrar ===")
    primera = pedir_en_hilo(s, "uno", "Abrir", TIPOS)
    segunda = pedir_en_hilo(s, "uno", "Abrir", TIPOS)
    ok(respuesta(primera) == "" and "valor" not in segunda, "un pedido nuevo cancela al anterior")
    s.cancelar()
    ok(respuesta(segunda) == "", "cancelar() (al cerrar Moviola) suelta al que esperaba")
    caja = {}
    h = threading.Thread(target=lambda: caja.update(r=s.esperar(30), t=time.time()), daemon=True)
    t0 = time.time()
    h.start()
    time.sleep(0.3)
    s.cancelar()
    h.join(5)
    ok(caja.get("r", "sigue") is None and caja.get("t", t0 + 99) - t0 < 3, "y también a la página que esperaba un pedido (no deja un pedido colgado 20 s)")

    print("=== 7. carpetas que solo aceptan una clase de archivo (Android 11 o más nuevo) ===")
    # como las arma la app: en «Videos» (Movies) solo se pueden crear videos; en «Música», audio; en «Descargas», cualquier cosa
    musica = os.path.join(TMP, "tel", "Music")
    os.makedirs(musica)
    t = selector.SelectorEnPagina([("Videos", movies, "video"), ("Música", musica, "audio"), ("Descargas", descargas, "todo")])
    ok([selector.clase_de(x) for x in (".MP4", "mp3", ".png", ".moviola", "", ".srt")] == ["video", "audio", "imagen", "otro", "otro", "otro"], "cada extensión, su clase")
    caja = pedir_en_hilo(t, "guardar", "Guardar el proyecto", ("Proyectos de Moviola (*.moviola)",), carpeta=movies, nombre="corto", extension=".moviola")
    p = caja["pedido"]
    ok(p["carpeta"] == real(descargas), "guardar un proyecto al lado de un video de «Videos»: empieza en la primera carpeta donde sí se puede", str(p["carpeta"]))
    ok([x["nombre"] for x in t.listar()["raices"]] == ["Descargas"] and [x["nombre"] for x in t.listar(descargas)["raices"]] == ["Descargas"],
       "y solo ofrece esa", str(t.listar()["raices"]))
    r = t.responder(p["id"], {"carpeta": movies, "nombre": "corto"})
    ok(r == {"error": selector.NO_SE_PUEDE_ACA} and "valor" not in caja, "si igual se pide guardarlo en «Videos», lo dice claro y sigue abierto", str(r))
    ok(t.responder(p["id"], {"carpeta": descargas, "nombre": "nuevo corto"}) == {"ok": True} and respuesta(caja) == os.path.join(real(descargas), "nuevo corto.moviola"),
       "en «Descargas» sí", str(caja.get("valor")))
    caja = pedir_en_hilo(t, "guardar", "Guardar el audio", ("Audio (*.mp3)",), carpeta=movies, nombre="tema", extension=".mp3")
    ok(caja["pedido"]["carpeta"] == real(descargas) and [x["nombre"] for x in t.listar()["raices"]] == ["Música", "Descargas"],
       "un mp3: «Música» o «Descargas», no «Videos» (abre en la última usada, que sirve)", str(caja["pedido"]["carpeta"]))
    t.responder(caja["pedido"]["id"], None)
    respuesta(caja)
    caja = pedir_en_hilo(t, "guardar", "Guardar el video", ("Video (*.mp4)",), carpeta=movies, nombre="peli", extension=".mp4")
    ok(caja["pedido"]["carpeta"] == real(movies) and [x["nombre"] for x in t.listar()["raices"]] == ["Videos", "Descargas"], "un video: «Videos» o «Descargas»")
    t.responder(caja["pedido"]["id"], None)
    respuesta(caja)
    caja = pedir_en_hilo(t, "uno", "Abrir", TIPOS)
    ok([x["nombre"] for x in t.listar()["raices"]] == ["Videos", "Música", "Descargas"], "para ABRIR no hay restricción: se ofrecen todas")
    t.responder(caja["pedido"]["id"], None)
    respuesta(caja)
    caja = pedir_en_hilo(s, "guardar", "Guardar el proyecto", (), carpeta=movies, nombre="x", extension=".moviola")
    ok(caja["pedido"]["carpeta"] == real(movies) and len(s.listar()["raices"]) == 2, "sin clases declaradas (una PC) no cambia nada: cualquier carpeta sirve")
    s.responder(caja["pedido"]["id"], None)
    respuesta(caja)

    print("=== 8. traer un archivo de afuera («Buscar en otra app…») ===")
    def entrega(valor, espera=0.3):
        """Hace de la app: abre «el selector de Android» y, un rato después, entrega lo que se eligió."""
        def lanzar():
            threading.Timer(espera, lambda: s.traido(valor)).start()
            return True
        return lanzar

    r = s.traer(entrega(v1))
    ok(r == {"ruta": real(v1), "nombre": "viaje 2.mp4", "carpeta": real(movies), "clase": "video"}, "lo que entrega la app llega con su ruta, su carpeta y su clase", str(r))
    ok(s.traer(entrega("")) == {"cancelado": True}, "si no se eligió nada, «cancelado»")
    r = [s.traer(entrega(x)) for x in (secreto, os.path.join(movies, "..", "..", "privada", "llave.mp4"), movies, os.path.join(movies, "no-esta.mp4"), "viaje 2.mp4")]
    ok(all("error" in x and "ruta" not in x for x in r), "si la app entrega algo de afuera de las carpetas permitidas (o una carpeta, o nada que exista), error", str(r)[:120])
    ok("error" in s.traer(lambda: False) and "error" in s.traer(lambda: 1 / 0), "si el selector de Android no se pudo abrir, error (sin quedarse esperando)")
    t0 = time.time()
    ok(s.traer(lambda: True, espera=0.4) == {"cancelado": True} and time.time() - t0 < 3, "si la app nunca contesta, se da por cancelado al pasar el tiempo")
    s.traido(v1)                                     # una respuesta que llega tarde, sin nadie esperando
    ok(s.traer(entrega("")) == {"cancelado": True}, "una respuesta que llegó tarde no se le entrega al pedido siguiente")

    print("=== 9. por la API ===")
    import app
    from api import base
    api = app.API()
    srv = app.crear_servidor(api)

    def llamar(nombre, *args, espera=60):
        c = http.client.HTTPConnection("127.0.0.1", srv.puerto, timeout=espera)
        cuerpo = json.dumps(list(args)).encode()
        c.putrequest("POST", "/%s/api/%s" % (srv.token, nombre), skip_host=True)
        for k, v in {"Host": "127.0.0.1:%d" % srv.puerto, "Content-Type": "application/json", "Content-Length": str(len(cuerpo))}.items():
            c.putheader(k, v)
        c.endheaders(cuerpo)
        r = c.getresponse()
        d = r.read()
        c.close()
        return json.loads(d) if d[:1] in b"{[" else {"http": r.status}

    try:
        ok(llamar("selector_esperar") == {"activo": False} and "error" in llamar("selector_listar", movies) and "error" in llamar("selector_responder", 1, v1)
           and "error" in llamar("selector_traer"), "en una PC (sin selector de la página) contestan que no hay, enseguida")
        base.SELECTOR = s
        caja = {}
        h = threading.Thread(target=lambda: caja.update(r=llamar("elegir_archivo")), daemon=True)
        h.start()
        r = llamar("selector_esperar")
        p = r.get("pedido") or {}
        ok(r.get("activo") is True and p.get("modo") == "uno" and str(p.get("titulo")).startswith("Abrir"), "«Abrir» deja el pedido y la página lo recibe", str(p)[:120])
        ok("viaje 2.mp4" in [x["nombre"] for x in llamar("selector_listar", movies).get("entradas", [])], "lista por la API")
        ok("traer" not in llamar("selector_listar", movies) and "error" in llamar("selector_traer"), "en una PC no se ofrece «Buscar en otra app…», y pedirlo da error")
        selector.buscar_afuera = entrega(v2)
        try:
            ok(llamar("selector_listar", movies).get("traer") is True and llamar("selector_traer").get("ruta") == real(v2),
               "donde la app puede abrir el selector de Android se ofrece, y lo elegido llega por la API")
        finally:
            selector.buscar_afuera = None
        ok("error" in llamar("selector_listar", privada) and "error" in llamar("selector_responder", p.get("id"), secreto), "tampoco por la API sale de lo permitido")
        ok("error" in llamar("selector_responder", "1", v1) and "error" in llamar("selector_responder", True, v1) and "error" in llamar("selector_responder"),
           "un pedido mal armado: error claro")
        ok(llamar("selector_responder", p.get("id"), v1) == {"ok": True}, "elegir por la API")
        h.join(10)
        ok(caja.get("r") == {"ruta": real(v1)}, "y «Abrir» devuelve la ruta elegida, igual que con el selector del sistema", str(caja.get("r")))
        h = threading.Thread(target=lambda: caja.update(c=llamar("elegir_carpeta")), daemon=True)
        h.start()
        p = llamar("selector_esperar").get("pedido") or {}
        llamar("selector_responder", p.get("id"), None)
        h.join(10)
        ok(p.get("modo") == "carpeta" and "ruta" not in (caja.get("c") or {"ruta": 1}), "«Elegir carpeta» y cancelar: no devuelve ninguna ruta", str(caja.get("c")))
        t0 = time.time()
        vieja, selector.ESPERA_PAGINA = selector.ESPERA_PAGINA, 0.3
        try:
            s2 = selector.SelectorEnPagina([("Videos", movies)])
            base.SELECTOR = s2
            r = {"activo": True, "pedido": s2.esperar(selector.ESPERA_PAGINA)}
        finally:
            selector.ESPERA_PAGINA = vieja
        ok(r == {"activo": True, "pedido": None} and time.time() - t0 < 5, "sin pedidos, esperar vuelve con «nada» (la página vuelve a preguntar)")
    finally:
        base.SELECTOR = None
        s.cancelar()
        api.cerrar()

    print()
    if FALLAS:
        print("FALLARON %d: %s" % (len(FALLAS), "; ".join(FALLAS)))
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
