# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Seguir objetos (fase 19), sin ventana.

Un video de prueba con un disco rojo que cruza la imagen sobre un fondo de cuadritos. Con un rastreador de mentira
(pruebas/falso_objetos.py: el objeto es el color donde se hizo clic) se comprueba que:
  1. el motor recorre para adelante y para atrás desde la marca, a la tasa pedida, y la pista dice dónde está el disco
     (se compara con dónde se lo dibujó), y que la caja entre dos cuadros analizados se interpola;
  2. el proyecto guarda el objeto (un paso de «Deshacer»), lo valida, lo guarda en el archivo y lo saca;
  3. «Difuminar un objeto» al exportar: el disco queda borroso y el resto no (se mide en la salida), también con el clip
     recortado y al doble de velocidad;
  4. «Pegar el logo al objeto» arma claves de lugar que siguen al disco (se mide el logo en la salida), y lo mismo con una
     animación («Animación encima»).
Al final, si está el modelo de verdad (SAM 2), lo sigue con él en el procesador y mide el error.

Uso:  python -I pruebas/prueba_objetos.py
"""

import base64
import io
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import objetos  # noqa: E402

FALSO = os.path.join(AQUI, "falso_objetos.py")
REAL = objetos.buscar()                    # el modelo de verdad, antes de cambiar MOVIOLA_SAM2
os.environ[objetos.ENV] = FALSO
W, H, FPS, DUR = 640, 360, 25, 4
R = 34                                     # radio del disco
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def centro_real(s):
    """Dónde se dibujó el disco en el segundo s (píxeles)."""
    return 80 + 110 * s, 180 + 50 * np.sin(s * 1.5)


def crear_video(ruta):
    rng = np.random.default_rng(7)
    fondo = (rng.random((H // 20, W // 20, 3)) * 120 + 60).astype(np.uint8)
    fondo[..., 0] = np.minimum(fondo[..., 0], 120)          # sin rojos fuertes en el fondo
    fondo = Image.fromarray(fondo).resize((W, H), Image.NEAREST)
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
                             "-framerate", str(FPS), "-i", "-", "-f", "lavfi", "-i", "sine=f=500:d=%d" % DUR,
                             "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", ruta],
                            stdin=subprocess.PIPE)
    for i in range(DUR * FPS):
        im = fondo.copy()
        cx, cy = centro_real(i / float(FPS))
        ImageDraw.Draw(im).ellipse([cx - R, cy - R, cx + R, cy + R], fill=(235, 25, 25))
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    proc.wait()
    return ruta


def fuente_de(ruta):
    return {"ruta": ruta, "indice": 0, "ancho": W, "alto": H, "prefijo": ""}


def error_pista(pista, desde=0.0, hasta=DUR - 0.1):
    """El peor error (píxeles) entre el centro de la caja y el del disco, en segundos al azar entre desde y hasta."""
    peor = 0.0
    hasta = min(hasta, pista[-1][0])          # después del último cuadro analizado la caja se queda quieta
    desde = max(desde, pista[0][0])
    for s in np.linspace(desde, hasta, 37):
        c = objetos.caja_en(pista, float(s))
        if c is None:
            return 999.0
        cx, cy = (c[0] + c[2]) / 2 * W, (c[1] + c[3]) / 2 * H
        rx, ry = centro_real(float(s))
        peor = max(peor, float(np.hypot(cx - rx, cy - ry)))
    return peor


# ------------------------------------------------------------------ 1. motor

def parte_motor(video):
    print("=== 1. marcar y seguir (rastreador de mentira) ===")
    reg = os.path.join(ex.TMP, "registro-objetos.txt")
    os.environ["FALSO_OBJETOS_REGISTRO"] = reg
    cx, cy = centro_real(2.0)
    avance = []
    pista = objetos.seguir(fuente_de(video), 2.0, [(cx / W, cy / H, True)], 0.0, DUR - 0.04, tasa=5, al_avanzar=avance.append)
    tiempos = [p[0] for p in pista]
    ok(tiempos == sorted(tiempos) and abs(tiempos[0]) < 0.05 and tiempos[-1] > DUR - 0.3, "la pista va del principio al final, en orden",
       "%s ... %s (%d)" % (tiempos[:2], tiempos[-2:], len(tiempos)))
    pasos = np.diff(tiempos)
    ok(len(pista) in range(19, 23) and np.all(np.abs(pasos - 0.2) < 0.02), "5 cuadros por segundo, parejos", str(np.round(pasos, 3)[:8]))
    ok(all(len(p) == 5 for p in pista), "el disco está en todos los cuadros")
    err = error_pista(pista)
    ok(err < 3, "la caja sigue al disco (también entre cuadros analizados, interpolada)", "peor %.1f px" % err)
    with open(reg) as f:
        lineas = f.read().split()
    ok(len(lineas) == len(pista) + 0 and set(lineas) == {"%dx%d" % (W, H)}, "un análisis por cuadro de la pista, a tamaño completo",
       "%d líneas" % len(lineas))
    ok(avance and avance[-1] == 1.0 and avance == sorted(avance), "avisa el avance hasta el final")
    p2 = objetos.seguir(fuente_de(video), 1.0, [(cx / W, cy / H, True)], 0.4, 2.4, tasa=2)
    ok([round(p[0], 2) for p in p2] == [0.5, 1.0, 1.5, 2.0], "solo el tramo pedido, en la grilla de la marca", str([p[0] for p in p2]))
    import threading
    cancelar = threading.Event()
    cancelar.set()
    try:
        objetos.seguir(fuente_de(video), 2.0, [(cx / W, cy / H, True)], 0.0, 3.9, tasa=5, cancelar=cancelar)
        ok(False, "se puede cancelar")
    except Exception as e:
        ok(type(e).__name__ == "Cancelado", "se puede cancelar", type(e).__name__)
    for malo, motivo in (([[0.1]], "1"), ([[1, 0.5, 0.5, 0.2, 0.6]], "caja dada vuelta"), ([[1, 0, 0, 2, 1]], "fuera del cuadro"),
                         ([[float("nan")]], "NaN"), ("x", "texto")):
        try:
            objetos.limpiar_pista(malo)
            ok(motivo == "1", "limpiar_pista: " + motivo)
        except objetos.ErrorObjetos:
            ok(motivo != "1", "limpiar_pista rechaza: " + motivo)
    png, caja = objetos.probar(fuente_de(video), 2.0, [(cx / W, cy / H, True)])
    im = Image.open(__import__("io").BytesIO(png))
    ok(im.size == (W, H) and im.mode == "RGBA" and caja and abs((caja[0] + caja[2]) / 2 * W - cx) < 3,
       "probar: la máscara del objeto marcado, para ver antes de seguir", str(caja))
    os.environ.pop("FALSO_OBJETOS_REGISTRO", None)
    return pista


# ------------------------------------------------------------------ 2. proyecto

def parte_proyecto(video, pista):
    print("=== 2. el proyecto guarda el objeto ===")
    from motor.proyecto import ErrorEdicion, Proyecto
    p, fid, _ = ex.armar(video)
    marca = {"s": 2.0, "puntos": [[0.5, 0.5, True]]}
    oid = p.objeto_poner(fid, marca, pista, 5)
    ok(oid == "o1" and p.objetos[oid]["nombre"] == "Objeto 1" and len(p.objetos[oid]["pista"]) == len(pista), "objeto_poner lo anota", oid)
    for args, motivo in (((fid, marca, [[1.0]], 5), "nunca aparece"), (("f99", marca, pista, 5), "otro video"),
                         ((fid, {"s": 1}, pista, 5), "marca sin puntos"), ((fid, marca, pista, 7), "tasa rara"),
                         ((fid, marca, [[1, 0.5, 0.5, 0.2, 0.6]], 5), "caja dada vuelta")):
        try:
            p.objeto_poner(*args)
            ok(False, "rechaza: " + motivo)
        except ErrorEdicion:
            ok(True, "rechaza: " + motivo)
    p.objeto_nombre(oid, "  La pelota  ")
    ok(p.objetos[oid]["nombre"] == "La pelota", "le cambia el nombre")
    v1 = p.pista("V1")["clips"][0]["id"]
    eid = p.agregar_efecto(v1, "difuminar_objeto", {"objeto": oid})
    ok(p.validar() == [], "valida", str(p.validar()))
    q = Proyecto.cargar_dict(__import__("json").loads(__import__("json").dumps(p.a_dict())))
    ok(q.objetos == p.objetos, "se guarda en el archivo y vuelve igual")
    p.objeto_quitar(oid)
    ok(oid not in p.objetos and not any(e["id"] == eid for e in p.pista("V1")["clips"][0]["efectos"]),
       "quitar el objeto saca también su efecto")
    p.deshacer()
    ok(oid in p.objetos and any(e["id"] == eid for e in p.pista("V1")["clips"][0]["efectos"]), "«Deshacer» los vuelve a poner")
    try:
        p.agregar_efecto(v1, "difuminar_objeto", {"objeto": "o; rm"})
        ok(False, "rechaza un id de objeto raro")
    except Exception:
        ok(True, "rechaza un id de objeto raro")


# ------------------------------------------------------------------ 3. exportar

def gradiente(a, redondo=False):
    """Cuánto cambia la imagen de un píxel al vecino (la nitidez), en promedio. redondo: solo en el círculo inscripto."""
    a = a.astype(float).mean(axis=2)
    g = np.abs(np.diff(a, axis=0))[:, :-1] + np.abs(np.diff(a, axis=1))[:-1, :]
    if redondo:
        n = g.shape[0]
        yy, xx = np.mgrid[0:n, 0:n]
        g = g[(yy - n / 2) ** 2 + (xx - n / 2) ** 2 <= (n / 2) ** 2]
    return float(g.mean())


def cuadro(ruta, t):
    import av
    c = av.open(ruta)
    st = c.streams.video[0]
    out = None
    for f in c.decode(st):
        if float(f.pts * st.time_base) + 0.5 / FPS >= t:
            out = f.to_ndarray(format="rgb24")
            break
    c.close()
    return out


def medir(salida, t, s, rot=False):
    """(nitidez dentro del disco / en la fuente, nitidez lejos del disco / en la fuente) en el segundo t de la salida, que
    muestra el segundo s de la fuente. rot: la salida está girada 90° a la derecha."""
    im = cuadro(salida, t)
    fu = cuadro(FUENTE_VIDEO, s)
    if rot:
        im = np.rot90(im, k=1)             # se la vuelve a poner derecha (rot90 gira a la izquierda)
    cx, cy = centro_real(s)
    m = R + 4                              # el borde del disco (nítido en la fuente), adentro de la mancha
    dentro = (slice(int(cy - m), int(cy + m)), slice(int(cx - m), int(cx + m)))
    lx = 20 if cx > W / 2 else W - 120
    lejos = (slice(130, 230), slice(lx, lx + 100))
    return gradiente(im[dentro], True) / max(1e-6, gradiente(fu[dentro], True)), gradiente(im[lejos]) / max(1e-6, gradiente(fu[lejos]))


FUENTE_VIDEO = None


def parte_exportar(video, pista):
    print("=== 3. «Difuminar un objeto» al exportar ===")
    global FUENTE_VIDEO
    FUENTE_VIDEO = video
    casos = []

    def armar(oval=False):
        p, fid, _ = ex.armar(video)
        oid = p.objeto_poner(fid, {"s": 2.0, "puntos": [[0.5, 0.5, True]]}, pista, 5)
        v1 = p.pista("V1")["clips"][0]["id"]
        p.agregar_efecto(v1, "difuminar_objeto", {"objeto": oid, "forma": "difuminar", "margen": 20, "ovalo": oval})
        return p, v1
    p, _ = armar()
    r = ex.exportar_a(p, "obj-entero")
    for t in (0.5, 2.0, 3.5):
        casos.append(("entero", r["archivo"], t, t, False))
    p, v1 = armar(True)
    p.recortar_a(0.8, 3.6)                 # la línea de tiempo empieza en el segundo 0,8 de la fuente
    r = ex.exportar_a(p, "obj-recortado")
    for t in (0.2, 1.5, 2.6):
        casos.append(("recortado", r["archivo"], t, t + 0.8, False))
    p, v1 = armar()
    p.velocidad(p.pista("V1")["clips"][0]["grupo"], 2.0)
    r = ex.exportar_a(p, "obj-rapido")
    for t in (0.3, 1.0, 1.8):
        casos.append(("al doble", r["archivo"], t, t * 2, False))
    p, v1 = armar()
    p.agregar_efecto(v1, "rotar", {"grados": "90"})
    r = ex.exportar_a(p, "obj-girado")
    for t in (0.6, 2.4):
        casos.append(("girado 90°", r["archivo"], t, t, True))
    for nombre, ruta, t, s, rot in casos:
        d, l = medir(ruta, t, s, rot)
        ok(d < 0.45 and 0.8 < l < 1.25, "%s, a los %.1f s: el disco queda borroso y el resto no" % (nombre, t),
           "disco %.2f, lejos %.2f" % (d, l))
    # control: con la pista corrida 0,6 s la mancha cae al lado del disco, y la medida lo nota
    p, _ = armar()
    o = next(iter(p.objetos.values()))
    o["pista"] = [[q[0] + 0.6] + q[1:] for q in o["pista"]]
    r = ex.exportar_a(p, "obj-corrido")
    d, _l = medir(r["archivo"], 2.0, 2.0)
    ok(d > 0.6, "control: con la pista corrida en el tiempo, el disco queda nítido (la medida sirve)", "disco %.2f" % d)
    from motor.exportar import ExportError
    p, _ = armar()
    p.objetos.clear()
    try:
        ex.exportar_a(p, "obj-sin")
        ok(False, "sin el objeto, avisa claro")
    except ExportError as e:
        ok("objeto" in str(e), "sin el objeto, avisa claro", str(e))


# ------------------------------------------------------------------ 4. pegar el logo

def centro_azul(im):
    a = im.astype(int)
    m = (a[..., 2] > 205) & (a[..., 0] < 70) & (a[..., 1] < 80)        # el fondo no llega a 180 de azul
    if not m.any():
        return None
    ys, xs = np.nonzero(m)
    return float(xs.mean()), float(ys.mean())


def parte_logo(video, pista):
    print("=== 4. pegar el logo al objeto ===")
    from motor.proyecto import ErrorEdicion
    logo = os.path.join(ex.TMP, "logo-azul.png")
    Image.new("RGBA", (60, 30), (20, 40, 240, 255)).save(logo)
    for nombre, recorte in (("entero", None), ("recortado", (0.8, 3.6))):
        p, fid, _ = ex.armar(video)
        if recorte:
            p.recortar_a(*recorte)
        v1 = p.pista("V1")["clips"][0]["id"]
        oid = p.objeto_poner(fid, {"s": 2.0, "puntos": [[0.5, 0.5, True]]}, pista, 5)
        eid = p.agregar_efecto(v1, "superponer", {"archivo": logo, "tamano": 8})
        n = p.objeto_pegar_logo(v1, eid, oid, W / float(H), 2.0)
        e = p.pista("V1")["clips"][0]["efectos"][0]
        ok(n >= 10 and e["params"]["posicion"] == "libre" and len(e["claves"]["x"]) == n == len(e["claves"]["y"]),
           "%s: una clave de lugar por cuadro analizado" % nombre, "%d claves" % n)
        if not recorte:
            p.deshacer()
            ok(not p.pista("V1")["clips"][0]["efectos"][0].get("claves"), "un solo «Deshacer» saca todas")
            p.rehacer()
        r = ex.exportar_a(p, "logo-" + nombre)
        corr = recorte[0] if recorte else 0.0
        for t in (0.4, 1.3, 2.5):
            s_ = t + corr
            c = centro_azul(cuadro(r["archivo"], t))
            rx, ry = centro_real(s_)
            err = 999 if c is None else float(np.hypot(c[0] - rx, c[1] - ry))
            ok(err < 6, "%s, a los %.1f s: el logo está sobre el disco" % (nombre, t), "a %.1f px" % err)
    # una animación («Animación encima») se pega igual: se ubica con el mismo lugar y tamaño que el logo
    import animacion_de_prueba as ap
    from motor import animaciones as an
    an.CARPETA = os.path.join(ex.TMP, "cache-lottie")
    caja = ap.caja(os.path.join(ex.TMP, "caja.json"))
    info = an.leer(caja)
    p, fid, _ = ex.armar(video)
    v1 = p.pista("V1")["clips"][0]["id"]
    oid = p.objeto_poner(fid, {"s": 2.0, "puntos": [[0.5, 0.5, True]]}, pista, 5)
    eid = p.agregar_efecto(v1, "animacion", {"archivo": caja, "tamano": 8})
    n = p.objeto_pegar_logo(v1, eid, oid, W / float(H), info["ancho"] / float(info["alto"]))
    e = p.pista("V1")["clips"][0]["efectos"][0]
    ok(n >= 10 and e["params"]["posicion"] == "libre" and len(e["claves"]["x"]) == n == len(e["claves"]["y"]) and not p.validar(),
       "una animación también: una clave de lugar por cuadro analizado", "%d claves" % n)
    p.deshacer()
    ok(not p.pista("V1")["clips"][0]["efectos"][0].get("claves"), "y un solo «Deshacer» saca todas")
    p.rehacer()
    # los cuadros los dibujaría la página; acá los hace Pillow: un rectángulo azul que llena el lienzo, así su centro es el de la animación
    plan = an.medidas(info, an.de_un_proyecto(p, W)[0]["ancho"])
    lleno = io.BytesIO()
    Image.new("RGBA", (plan["ancho"], plan["alto"]), (20, 40, 240, 255)).save(lleno, "PNG")
    an.pedir(info, plan)
    for k in range(plan["cuadros"]):
        an.guardar_cuadro(info["huella"], plan["ancho"], k, base64.b64encode(lleno.getvalue()).decode("ascii"))
    r = ex.exportar_a(p, "animacion-pegada")
    for t in (0.4, 1.3, 2.5):
        c = centro_azul(cuadro(r["archivo"], t))
        rx, ry = centro_real(t)
        err = 999 if c is None else float(np.hypot(c[0] - rx, c[1] - ry))
        ok(err < 6, "a los %.1f s: la animación está sobre el disco" % t, "a %.1f px" % err)
    p, fid, _ = ex.armar(video)
    v1 = p.pista("V1")["clips"][0]["id"]
    oid = p.objeto_poner(fid, {"s": 2.0, "puntos": [[0.5, 0.5, True]]}, pista, 5)
    bid = p.agregar_efecto(v1, "color_basico", {})
    try:
        p.objeto_pegar_logo(v1, bid, oid, 1.7, 1.0)
        ok(False, "solo con un logo o una animación")
    except ErrorEdicion:
        ok(True, "solo con un logo o una animación")


# ------------------------------------------------------------------ 5. por la API de la app

def parte_app(video):
    print("=== 5. por la API de la app ===")
    import app
    api = app.API()
    try:
        cat = api.efectos_catalogo()
        d = cat["efectos"]["difuminar_objeto"]
        ok(d.get("requiere") == "objetos" and cat["falta_objetos"] == "" and cat["tasas_objetos"] == list(objetos.TASAS),
           "el catálogo trae el efecto, con su motor, y las tasas para elegir")
        ok("error" in api.objeto_probar("f1", 2.0, [[0.5, 0.5, True]]), "sin nada abierto da un error claro")
        api.proyecto, fid, _ = ex.armar(video)
        cx, cy = centro_real(2.0)
        r = api.objeto_probar(fid, 2.0, [[cx / W, cy / H, True]])
        ok(r.get("png", "").startswith("data:image/png;base64,") and r.get("caja") and abs((r["caja"][0] + r["caja"][2]) / 2 * W - cx) < 3,
           "objeto_probar: la máscara y la caja", str(r.get("caja") or r.get("error")))
        for malo, motivo in (([], "sin clics"), ([[0.5, 0.5, False]], "solo negativos"), ([[2, 0.5, True]], "fuera del cuadro"),
                             ([[0.5, 0.5, 1]], "positivo que no es sí o no"), ("x", "texto")):
            ok("error" in api.objeto_probar(fid, 2.0, malo), "objeto_probar rechaza: " + motivo)
        ok("error" in api.objeto_probar("f99", 2.0, [[0.5, 0.5, True]]), "objeto_probar rechaza otro video")
        ok("error" in api.objeto_seguir_iniciar(fid, 2.0, [[cx / W, cy / H, True]], 0.0, 3.9, 7), "rechaza una tasa rara")
        ok("error" in api.objeto_seguir_iniciar(fid, 5.0, [[cx / W, cy / H, True]], 0.0, 3.9, 5), "rechaza una marca fuera del tramo")
        ok(api.objeto_seguir_iniciar(fid, 2.0, [[cx / W, cy / H, True]], 0.0, 3.9, 5, "La pelota").get("ok"), "arranca en segundo plano")
        ok("error" in api.objeto_seguir_iniciar(fid, 2.0, [[cx / W, cy / H, True]], 0.0, 3.9, 5), "no arranca dos a la vez")
        for _ in range(600):
            e = api.objeto_seguir_estado()
            if e["estado"] != "siguiendo":
                break
            time.sleep(0.05)
        ok(e["estado"] == "listo" and e["visto"] == e["total"] >= 19 and e["fid"] == fid and e["tasa"] == 5, "termina con la pista",
           "%s %s/%s" % (e["estado"], e.get("visto"), e.get("total")))
        r = api._editar("objeto_poner", e["fid"], {"s": e["s"], "puntos": e["puntos"]}, e["pista"], e["tasa"], e["nombre"])
        oid = r.get("resultado")
        ok(oid and r["proyecto"]["objetos"][oid]["nombre"] == "La pelota", "se guarda con editar_objeto_poner", str(r.get("error", oid)))
        v1 = api.proyecto.pista("V1")["clips"][0]["id"]
        logo = os.path.join(ex.TMP, "logo-azul.png")
        eid = api._editar("agregar_efecto", v1, "superponer", {"archivo": logo, "tamano": 8})["resultado"]
        r = api.objeto_pegar_logo(v1, eid, oid)
        ok("error" not in r and r["resultado"] >= 19, "objeto_pegar_logo pone las claves (mide el logo y el video)", str(r.get("error", r.get("resultado"))))
        ok("error" in api.objeto_pegar_logo(v1, eid, "o99") and "error" in api.objeto_pegar_logo(v1, "e99", oid), "y rechaza ids que no están")
        aid = api._editar("agregar_efecto", v1, "animacion", {"archivo": os.path.join(ex.TMP, "caja.json"), "tamano": 8})["resultado"]
        r = api.objeto_pegar_logo(v1, aid, oid)
        pegada = next(x for x in api.proyecto.pista("V1")["clips"][0]["efectos"] if x["id"] == aid)
        ok("error" not in r and r["resultado"] >= 19 and len(pegada.get("claves", {}).get("x", [])) == r["resultado"],
           "objeto_pegar_logo con una animación: pone las claves (mide su lienzo sin dibujarla)", str(r.get("error", r.get("resultado"))))
        vacia = api._editar("agregar_efecto", v1, "animacion", {})["resultado"]
        r = api.objeto_pegar_logo(v1, vacia, oid)
        sin_archivo = next(x for x in api.proyecto.pista("V1")["clips"][0]["efectos"] if x["id"] == vacia)
        ok("animación" in r.get("error", "") and not sin_archivo.get("claves"), "y con una animación sin archivo avisa, sin tocar nada", str(r)[:120])
        # cancelar: con un rastreador lento de mentira
        os.environ["FALSO_OBJETOS_LENTO"] = "0.2"
        api._rastreador = None
        api.objeto_seguir_iniciar(fid, 2.0, [[cx / W, cy / H, True]], 0.0, 3.9, 5)
        time.sleep(0.5)
        ok(api.ocupada(), "mientras sigue, la app está ocupada")
        api.objeto_seguir_cancelar()
        for _ in range(100):
            e = api.objeto_seguir_estado()
            if e["estado"] != "siguiendo":
                break
            time.sleep(0.05)
        ok(e["estado"] == "cancelado", "se puede cancelar", e["estado"])
        os.environ.pop("FALSO_OBJETOS_LENTO", None)
        h = next((x for x in api.acerca_de()["herramientas"] if x["nombre"].startswith("Seguir objetos")), None)
        ok(h and h["hay"], "«Acerca de» lo nombra", str(h))
    finally:
        api.cerrar()


# ------------------------------------------------------------------ real

def parte_real(video):
    print("=== 9. el modelo de verdad (SAM 2, en el procesador) ===")
    if not REAL or REAL.endswith(".py"):
        print("  (no está el modelo: se saltea)")
        return
    r = objetos.Rastreador(REAL, gpu=False)
    cx, cy = centro_real(2.0)
    t0 = time.time()
    pista = objetos.seguir(fuente_de(video), 2.0, [(cx / W, cy / H, True)], 0.0, DUR - 0.04, tasa=2, rastreador=r)
    seg = time.time() - t0
    err = error_pista(pista, 0.0, DUR - 0.3)
    ok(len(pista) >= 7 and err < 25, "SAM 2 sigue el disco para los dos lados (2 cuadros por segundo; la caja se interpola)",
       "peor %.1f px, %d cuadros en %.0f s (%.1f s por cuadro)" % (err, len(pista), seg, seg / max(1, len(pista))))
    peor_analizado = max(float(np.hypot((p[1] + p[3]) / 2 * W - centro_real(p[0])[0], (p[2] + p[4]) / 2 * H - centro_real(p[0])[1]))
                         for p in pista if len(p) == 5)
    ok(peor_analizado < 4, "en los cuadros analizados, el centro está donde se dibujó el disco", "peor %.1f px" % peor_analizado)


def main():
    video = crear_video(os.path.join(ex.TMP, "disco.mp4"))
    pista = parte_motor(video)
    parte_proyecto(video, pista)
    parte_exportar(video, pista)
    parte_logo(video, pista)
    parte_app(video)
    if "--sin-real" not in sys.argv:
        parte_real(video)
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
