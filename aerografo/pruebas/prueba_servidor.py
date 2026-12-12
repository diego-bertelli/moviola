# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del servidor local: la API de punta a punta y los ataques típicos contra un servidor en localhost."""

import http.client
import io
import json
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image

import servidor

fallas = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA"), texto)
    if not cond:
        fallas.append(texto)


srv, token, estado = servidor.crear(0, "tok")
puerto = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
HOST = "127.0.0.1:%d" % puerto


def pedir(metodo, ruta, cuerpo=None, cab=None, host=HOST):
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=20)
    h = {"Host": host}
    h.update(cab or {})
    c.request(metodo, ruta, body=cuerpo, headers=h)
    r = c.getresponse()
    datos = r.read()
    c.close()
    return r.status, dict(r.getheaders()), datos


def api(op, dato=None, **kw):
    cuerpo = json.dumps(dato or {}).encode()
    s, h, d = pedir("POST", "/tok/api/" + op, cuerpo, {"Content-Type": "application/json"}, **kw)
    return s, json.loads(d)


foto = io.BytesIO()
Image.new("RGB", (640, 480), (40, 120, 200)).save(foto, "PNG")

with tempfile.TemporaryDirectory() as tmp:
    s, h, d = pedir("GET", "/tok/")
    chequear(s == 200 and b"Aerografo" in d and h["Content-Type"].startswith("text/html"), "sirve la interfaz")
    chequear("default-src 'self'" in h["Content-Security-Policy"], "CSP que prohíbe salir")
    chequear(pedir("GET", "/mal/")[0] == 404, "token incorrecto: 404")
    chequear(pedir("GET", "/")[0] == 404, "sin token: 404")
    chequear(pedir("GET", "/tok/", host="evil.com")[0] == 403, "Host ajeno: 403 (DNS rebinding)")
    chequear(pedir("GET", "/tok/", cab={"Origin": "http://evil.com"})[0] == 403, "Origin ajeno: 403")
    chequear(pedir("GET", "/tok/..%2fservidor.py")[0] == 404 and pedir("GET", "/tok/%2e%2e/servidor.py")[0] == 404, "no se escapa de web/")
    chequear(pedir("GET", "/tok/app.py")[0] == 404, "solo extensiones permitidas")
    s, d = api("estado")
    chequear(s == 200 and d["proyecto"] is None, "estado sin foto")
    chequear(api("cambiar", {"aj": {}})[0] == 409, "cambiar sin foto: 409")
    chequear(pedir("GET", "/tok/vista")[0] == 409, "vista sin foto: 409")

    s, h, d = pedir("POST", "/tok/api/subir", b"no soy una imagen", {"Content-Type": "application/octet-stream", "X-Nombre": "x.png"})
    chequear(s == 400 and "imagen" in json.loads(d)["error"], "archivo que no es imagen: error claro")
    s, h, d = pedir("POST", "/tok/api/subir", foto.getvalue(), {"Content-Type": "application/json"})
    chequear(s == 415, "subir exige octet-stream")
    s, h, d = pedir("POST", "/tok/api/subir", foto.getvalue(), {"Content-Type": "application/octet-stream", "X-Nombre": "..%2F..%2Fmi%20foto.png"})
    r = json.loads(d)
    chequear(s == 200 and r["proyecto"]["ancho"] == 640 and r["proyecto"]["nombre"] == "mi foto", "sube la foto y limpia el nombre (%s)" % r["proyecto"]["nombre"])

    s, h, d = pedir("GET", "/tok/vista?lado=300")
    img = Image.open(io.BytesIO(d))
    chequear(s == 200 and h["Content-Type"] == "image/jpeg" and img.size == (300, 225), "vista previa %s" % (img.size,))
    est = json.dumps({"aj": {"exposicion": 1.0}})
    s, h, d = pedir("GET", "/tok/vista?lado=300&s=" + est.replace(" ", "%20"))
    chequear(Image.open(io.BytesIO(d)).convert("RGB").getpixel((50, 50))[2] > img.convert("RGB").getpixel((50, 50))[2] + 10 or Image.open(io.BytesIO(d)).convert("RGB").getpixel((50, 50))[0] > img.convert("RGB").getpixel((50, 50))[0] + 10, "la vista con estado propio aclara")
    s, h, d = pedir("GET", "/tok/vista?lado=300&orig=1&s=" + est.replace(" ", "%20"))
    chequear(abs(Image.open(io.BytesIO(d)).convert("RGB").getpixel((50, 50))[2] - img.convert("RGB").getpixel((50, 50))[2]) <= 2, "orig=1 ignora el estado")
    chequear(pedir("GET", "/tok/vista?s=%7Bmal")[0] == 400, "estado roto en la vista: 400")
    chequear(pedir("GET", "/tok/vista?s=%7B%22aj%22%3A%7B%22exposicion%22%3A%22x%22%7D%7D")[0] == 400, "estado inválido en la vista: 400")
    chequear(pedir("GET", "/tok/vista?lado=99999999")[0] == 200, "el lado de la vista se acota")

    s, d = api("cambiar", {"aj": {"exposicion": 0.5}, "geo": {"giro": 1}})
    chequear(s == 200 and d["proyecto"]["estado"]["aj"]["exposicion"] == 0.5 and d["proyecto"]["puede_deshacer"], "cambiar")
    chequear((d["proyecto"]["ancho"], d["proyecto"]["alto"]) == (640, 480), "info trae el tamaño del original")
    chequear(api("cambiar", {"aj": {"exposicion": "mucho"}})[0] == 400, "cambio inválido: 400")
    chequear(api("cambiar", {"aj": {"exposicion": 1}})[1]["proyecto"]["estado"]["aj"]["exposicion"] == 1.0, "un entero vale como número")
    s, h, d = pedir("POST", "/tok/api/cambiar", b'{"aj": {"exposicion": NaN}}', {"Content-Type": "application/json"})
    chequear(s == 400, "NaN en el JSON: 400")
    s, h, d = pedir("POST", "/tok/api/cambiar", b"[1,2]", {"Content-Type": "application/json"})
    chequear(s == 400, "JSON que no es un objeto: 400")
    s, h, d = pedir("POST", "/tok/api/cambiar", b"{}", {"Content-Type": "text/plain"})
    chequear(s == 415, "tipo de contenido inválido: 415")
    s, h, d = pedir("POST", "/tok/api/cambiar", b"x" * (9 * 1024 * 1024), {"Content-Type": "application/json"})
    chequear(s == 413, "JSON enorme: 413")
    chequear(api("deshacer")[1]["proyecto"]["estado"]["aj"]["exposicion"] == 0.5, "deshacer")
    chequear(api("rehacer")[1]["proyecto"]["estado"]["aj"]["exposicion"] == 1.0, "rehacer")
    chequear(api("restablecer")[1]["proyecto"]["estado"]["geo"]["giro"] == 0, "restablecer")
    chequear(api("inventada")[0] == 404, "operación desconocida: 404")

    api("cambiar", {"geo": {"recorte": [0, 0, 0.5, 0.5]}})
    s, d = api("exportar", {"formato": "jpg", "calidad": 85, "carpeta": os.path.join(tmp, "fotos")})
    chequear(s == 200 and os.path.isfile(d["ruta"]) and Image.open(d["ruta"]).size == (320, 240), "exporta recortado a 320x240")
    s, d2 = api("exportar", {"formato": "jpg", "calidad": 85, "carpeta": os.path.join(tmp, "fotos")})
    chequear(d2["ruta"].endswith("-v2.jpg"), "la segunda exportación no pisa la primera")
    chequear(api("exportar", {"formato": "webp", "carpeta": tmp})[0] == 400, "WebP no se exporta")
    chequear(api("exportar", {"formato": "jpg", "carpeta": ""})[0] in (200, 400), "carpeta vacía usa la de salida o falla claro")
    s, d = api("estado")
    chequear(d["salida"] == os.path.join(tmp, "fotos"), "recuerda la última carpeta de salida")

    # ---- quitar el fondo (con el modelo de mentira)
    from fotos import fondo as _fondo
    os.environ[_fondo.ENV] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "falso_fondo.py")
    rojo = Image.new("RGB", (200, 100), (30, 60, 200))
    rojo.paste((220, 30, 30), (60, 20, 140, 80))
    b = io.BytesIO()
    rojo.save(b, "PNG")
    pedir("POST", "/tok/api/subir", b.getvalue(), {"Content-Type": "application/octet-stream", "X-Nombre": "r.png"})
    s, d = api("estado")
    chequear(d["proyecto"]["tiene_mascara"] is False and d["proyecto"]["defecto"]["fondo"]["modo"] == "ninguno", "estado informa que no hay máscara y trae los valores por defecto")
    s, d = api("quitar_fondo", {"modelo": "inventado"})
    chequear(s == 400, "quitar_fondo con un modelo desconocido: 400")
    s, d = api("quitar_fondo")
    chequear(s == 200 and d["proyecto"]["tiene_mascara"] and d["proyecto"]["mascara_modelo"] == "persona" and d["proyecto"]["estado"]["fondo"]["modo"] == "transparente", "quitar_fondo")
    s, d = api("cambiar", {"fondo": {"modo": "color", "color": "#00ff00"}})
    chequear(s == 200 and d["proyecto"]["estado"]["fondo"]["color"] == "#00ff00", "cambiar acepta el grupo «fondo»")
    s, h, d = pedir("GET", "/tok/vista?lado=200")
    chequear(Image.open(io.BytesIO(d)).convert("RGB").getpixel((5, 5)) [1] > 200, "la vista muestra el fondo de color")
    chequear(api("cambiar", {"fondo": {"modo": "magia"}})[0] == 400, "modo de fondo inválido: 400")
    api("cambiar", {"fondo": {"modo": "transparente"}})
    s, h, d = pedir("GET", "/tok/vista?lado=200")
    chequear(s == 200 and Image.open(io.BytesIO(d)).mode == "RGB", "la vista transparente se muestra sobre un tablero")
    os.environ[_fondo.ENV] = os.path.join(tmp, "no_existe.onnx")
    pedir("POST", "/tok/api/subir", b.getvalue(), {"Content-Type": "application/octet-stream", "X-Nombre": "r.png"})
    s, d = api("quitar_fondo")
    chequear(s == 400 and ("modelo" if _fondo.hay_motor() else "ONNX Runtime") in d["error"], "sin modelo: 400 que explica qué falta")

    # ---- borrar objetos (con el modelo de mentira)
    import base64
    from fotos import borrar as _borrar
    os.environ[_borrar.ENV] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "falso_borrar.py")
    gris = Image.new("RGB", (300, 200), (90, 90, 90))
    b = io.BytesIO()
    gris.save(b, "PNG")
    pedir("POST", "/tok/api/subir", b.getvalue(), {"Content-Type": "application/octet-stream", "X-Nombre": "g.png"})
    m = Image.new("L", (150, 100), 0)
    m.paste(255, (60, 40, 90, 60))
    mb = io.BytesIO()
    m.save(mb, "PNG")
    s, d = api("borrar", {"mascara": "data:image/png;base64," + base64.b64encode(mb.getvalue()).decode()})
    chequear(s == 200 and d["proyecto"]["retoques"] == 1 and d["proyecto"]["puede_deshacer"], "borrar: acepta la máscara y suma un retoque")
    s, h, d = pedir("GET", "/tok/vista?lado=300&neutra=1")
    chequear(Image.open(io.BytesIO(d)).convert("RGB").getpixel((150, 100))[1] > 200, "la vista muestra lo borrado")
    chequear(api("borrar", {"mascara": "esto no es base64!!"})[0] == 400, "máscara que no es base64: 400")
    chequear(api("borrar", {"mascara": base64.b64encode(b"no es una imagen").decode()})[0] == 400, "máscara que no es imagen: 400")
    chequear(api("borrar", {})[0] == 400, "sin máscara: 400")
    vacia = io.BytesIO()
    Image.new("L", (150, 100), 0).save(vacia, "PNG")
    s, d = api("borrar", {"mascara": base64.b64encode(vacia.getvalue()).decode()})
    chequear(s == 400 and "Pintá" in d["error"], "máscara vacía: 400 que dice qué hacer")
    chequear(api("deshacer")[1]["proyecto"]["retoques"] == 0, "deshacer el borrado")
    s, h, d = pedir("GET", "/tok/vista?lado=300&neutra=1&sinrec=1")
    chequear(s == 200 and Image.open(io.BytesIO(d)).convert("RGB").getpixel((150, 100))[1] < 120, "y la vista vuelve a mostrarlo")

    # ---- capas
    s, d = api("cambiar", {"capas": [{"tipo": "rect", "color": "#ff0000", "ancho": 0.2, "alto": 0.2}]})
    chequear(s == 200 and d["proyecto"]["estado"]["capas"][0]["id"] == 1 and "fuentes" in d["proyecto"], "cambiar acepta capas y les pone id")
    s, d = api("cajas", {})
    chequear(s == 200 and len(d["cajas"]) == 1 and abs((d["cajas"][0][0] + d["cajas"][0][2]) / 2 - 0.5) < 0.01, "cajas: devuelve dónde está cada capa")
    chequear(api("cambiar", {"capas": [{"tipo": "mal"}]})[0] == 400, "capas inválidas: 400")
    chequear(api("cambiar", {"capas": "x"})[0] == 400, "capas que no son lista: 400")
    s, h, d = pedir("GET", "/tok/vista?lado=300")
    chequear(Image.open(io.BytesIO(d)).convert("RGB").getpixel((150, 100))[0] > 200, "la vista muestra la capa")
    s, h, d = pedir("GET", "/tok/vista?lado=300&neutra=1")
    chequear(Image.open(io.BytesIO(d)).convert("RGB").getpixel((150, 100))[0] < 150, "y no en la vista neutra del recorte/borrado")
    # ---- capa de imagen
    api("cambiar", {"capas": []})
    lg = io.BytesIO(); Image.new("RGB", (200, 100), (0, 255, 0)).save(lg, "PNG")
    s, h, d = pedir("POST", "/tok/api/subir_capa", lg.getvalue(), {"Content-Type": "application/octet-stream"})
    j = json.loads(d)
    chequear(s == 200 and j["ok"] and j["id"] >= 1 and j["proyecto"]["imagenes"][str(j["id"])] == [200, 100], "subir_capa: guarda el logo")
    chequear(pedir("POST", "/tok/api/subir_capa", b"x", {"Content-Type": "application/json"})[0] == 415, "subir_capa: tipo equivocado 415")
    chequear(pedir("POST", "/tok/api/subir_capa", b"no soy imagen", {"Content-Type": "application/octet-stream"})[0] == 400, "subir_capa: no es imagen 400")
    chequear(api("cambiar", {"capas": [{"tipo": "imagen", "img": 99}]})[0] == 400, "capa con imagen que no existe: 400")
    s, d = api("cambiar", {"capas": [{"tipo": "imagen", "img": j["id"], "ancho": 0.5}]})
    chequear(s == 200 and d["proyecto"]["estado"]["capas"][0]["tipo"] == "imagen", "cambiar acepta la capa de imagen")
    s, h, dd = pedir("GET", "/tok/vista?lado=300")
    px = Image.open(io.BytesIO(dd)).convert("RGB").getpixel((150, 100))
    chequear(px[1] > 200 and px[0] < 80, "la vista muestra el logo")
    s, d = api("cajas", {})
    chequear(s == 200 and abs((d["cajas"][0][0] + d["cajas"][0][2]) / 2 - 0.5) < 0.01, "cajas de la imagen")
    # ---- presets y lote
    os.environ["AEROGRAFO_DATOS"] = os.path.join(tmp, "datos")
    api("restablecer", {})
    api("cambiar", {"aj": {"exposicion": 0.7}, "capas": [{"tipo": "texto", "texto": "Hola"}]})
    s, d = api("preset_guardar", {"nombre": "Prueba"})
    chequear(s == 200 and d["presets"] == ["Prueba"], "preset_guardar")
    chequear(api("preset_guardar", {"nombre": ""})[0] == 400, "preset sin nombre: 400")
    api("restablecer", {})
    s, d = api("preset_aplicar", {"nombre": "Prueba"})
    chequear(s == 200 and d["proyecto"]["estado"]["aj"]["exposicion"] == 0.7 and len(d["proyecto"]["estado"]["capas"]) == 1, "preset_aplicar vuelve los ajustes y la capa")
    chequear(api("preset_aplicar", {"nombre": "nada"})[0] == 400, "preset inexistente: 400")
    ent = os.path.join(tmp, "lote"); os.makedirs(ent)
    Image.new("RGB", (100, 80), (90, 90, 90)).save(os.path.join(ent, "a.jpg"))
    chequear(api("lote_iniciar", {"entrada": os.path.join(tmp, "no"), "preset": "Prueba"})[0] == 400, "lote: carpeta inexistente 400")
    chequear(api("lote_iniciar", {"entrada": ent, "calidad": 1000})[0] == 400, "lote: calidad inválida 400")
    s, d = api("lote_iniciar", {"entrada": ent, "preset": "Prueba"})
    chequear(s == 200 and d["lote"]["total"] == 1, "lote_iniciar")
    import time
    for _ in range(100):
        s, d = api("lote_estado", {})
        if not d["lote"]["activo"]:
            break
        time.sleep(0.1)
    chequear(d["lote"]["hechas"] == 1 and not d["lote"]["fallas"] and os.path.isfile(os.path.join(ent, "Aerografo", "a-v1.jpg")), "lote: procesó y guardó")
    import time as _t
    sal_e = os.path.join(tmp, "sal_e")
    s, d = api("exportar_iniciar", {"carpeta": sal_e, "formato": "png"})
    chequear(s == 200, "exportar_iniciar")
    for _ in range(100):
        s, d = api("exportar_estado", {})
        if not d["exportacion"]["activo"]:
            break
        _t.sleep(0.1)
    chequear(d["exportacion"]["ruta"] and os.path.isfile(d["exportacion"]["ruta"]) and d["exportacion"]["fraccion"] == 1.0, "exportar_estado: terminó con ruta")
    chequear(api("exportar_cancelar", {})[0] == 200, "exportar_cancelar sin trabajo: no rompe")
    api("exportar_iniciar", {"carpeta": sal_e, "formato": "bmp"})
    for _ in range(100):
        d = api("exportar_estado", {})[1]
        if not d["exportacion"]["activo"]:
            break
        _t.sleep(0.1)
    chequear(d["exportacion"]["error"] and "Formato" in d["exportacion"]["error"], "exportar_iniciar con formato malo: el error llega por el estado")
    os.environ["AEROGRAFO_DIALOGO"] = os.path.join(tmp, "elegida")
    s, d = api("elegir_carpeta", {"inicial": tmp, "para": "entrada"})
    chequear(s == 200 and d["ruta"] == os.path.join(tmp, "elegida"), "elegir_carpeta: devuelve lo que se eligió")
    os.environ["AEROGRAFO_DIALOGO"] = ""
    chequear(api("elegir_carpeta", {})[1]["ruta"] == "", "elegir_carpeta: cancelar devuelve vacío")
    del os.environ["AEROGRAFO_DIALOGO"]
    chequear(api("preset_borrar", {"nombre": "Prueba"})[1]["presets"] == [], "preset_borrar")

    # pedidos mal formados: error claro, sin cortar la conexión ni devolver «JSON inválido» de más
    for op, dato in (("quitar_fondo", {"modelo": ["persona"]}), ("exportar_iniciar", {"formato": ["png"], "carpeta": tmp}),
                     ("cambiar", {"estado": "no soy un objeto", "cambio": ["x"]}), ("deshacer", {"x": {"a": [1, 2]}})):
        s, d = api(op, dato)
        chequear(s in (200, 400, 409) and d.get("ok") is not None, "pedido mal formado a %s: responde ordenado (%s)" % (op, s))
    s, d = api("quitar_fondo", {"modelo": ["persona"]})
    chequear(s == 400 and "JSON inv" not in d.get("error", ""), "lista en «modelo»: error propio, no «JSON inválido»")
    pedir("POST", "/tok/api/subir", foto.getvalue(), {"Content-Type": "application/octet-stream", "X-Nombre": "a.png"})
    # conexión reusada tras un rechazo con cuerpo sin leer: el pedido que sigue tiene que salir bien
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=20)
    c.request("POST", "/tok/api/subir", body=b"x" * 5000, headers={"Host": HOST, "Content-Type": "application/json"})
    r1 = c.getresponse(); r1.read()
    c.request("POST", "/tok/api/estado", body=b"{}", headers={"Host": HOST, "Content-Type": "application/json"})
    r2 = c.getresponse(); d2 = r2.read(); c.close()
    chequear(r1.status == 415 and r2.status == 200 and b'"ok": true' in d2, "tras un 415 con cuerpo sin leer, la conexión no se desfasa")
    # vista por POST (muchas capas no entran en la dirección)
    s, h, d = pedir("POST", "/tok/api/vista", json.dumps({"lado": 300, "s": estado.proyecto.estado}).encode(), {"Content-Type": "application/json"})
    chequear(s == 200 and h["Content-Type"] == "image/jpeg" and d[:2] == b"\xff\xd8", "vista por POST devuelve el JPG")
    try:
        s = pedir("GET", "/tok/vista?lado=300&s=" + "x" * 70000)[0]
    except (ConnectionError, http.client.HTTPException, OSError):
        s = 414                              # el servidor corta antes de que termine de llegar: también es un rechazo limpio
    chequear(s in (400, 414), "dirección enorme: rechazo limpio (%s)" % s)
    chequear(api("estado")[0] == 200, "el servidor sigue atendiendo después")

print()
print("TODO OK" if not fallas else "FALLARON %d: %s" % (len(fallas), fallas))
srv.shutdown()
sys.exit(1 if fallas else 0)
