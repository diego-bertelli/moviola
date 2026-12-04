# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Claves (keyframes, fase 18), sin ventana.

1. motor/claves.py: interpolación y la expresión de FFmpeg (se evalúa acá mismo y se compara, con listas al azar).
2. El proyecto: poner, cambiar y quitar claves, deshacer, cortar el clip, errores claros, validar().
3. Exportando de verdad y MIDIENDO la salida: un logo rojo que se mueve, crece y se desvanece; el brillo que sube; el volumen
   que baja y vuelve (también con el clip recortado, más rápido y al revés: las claves siguen pegadas al mismo momento de la
   fuente).

Uso:  python -I pruebas/prueba_claves.py
"""

import os
import random
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import av  # noqa: E402
from PIL import Image  # noqa: E402

import prueba_exportar as ex  # noqa: E402
from motor import claves as cl  # noqa: E402
from motor import efectos as fx  # noqa: E402
from motor.proyecto import ErrorEdicion  # noqa: E402

fallos = []
W, H, FPS = 320, 180, 25


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def evaluar(expr, **vars_):
    """Evalúa una expresión de FFmpeg de las que arma motor/claves.py (if, lt, gte, clip y aritmética)."""
    py = re.sub(r"\bif\(", "IF(", expr)
    return eval(py, {"__builtins__": {}}, dict(vars_, IF=lambda c, a, b: a if c else b, lt=lambda a, b: a < b,
                                                gte=lambda a, b: a >= b, clip=lambda x, a, b: min(max(x, a), b)))


def errores(f, *a):
    try:
        f(*a)
    except ErrorEdicion as e:
        return str(e)
    return ""


# ------------------------------------------------------------------ fuentes

def crear_gris(ruta, dur=6):
    """Gris parejo de 320x180 a 25 cps con un tono de 1 kHz constante (a 1/8 de lo máximo): lo que cambie, lo cambiaron las claves."""
    ex.ffmpeg("-f", "lavfi", "-i", "color=c=0x808080:s=%dx%d:r=%d:d=%d" % (W, H, FPS, dur),
              "-f", "lavfi", "-i", "sine=f=1000:d=%d:sample_rate=48000" % dur,
              "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-shortest", ruta)
    return ruta


def crear_logo(ruta):
    Image.new("RGBA", (40, 40), (255, 0, 0, 255)).save(ruta)
    return ruta


def cuadros(ruta, tiempos):
    """{t: imagen RGB} del cuadro que se ve en cada segundo pedido."""
    c = av.open(ruta)
    s = c.streams.video[0]
    pedidos = sorted(tiempos)
    out = {}
    for f in c.decode(s):
        t = float(f.pts * s.time_base)
        while pedidos and t + 0.5 / FPS >= pedidos[0]:
            out[pedidos.pop(0)] = f.to_image().convert("RGB")
        if not pedidos:
            break
    c.close()
    return out


def caja_roja(im):
    """(x0, y0, ancho, alto) de lo rojo, o None."""
    px = im.load()
    xs, ys = [], []
    for y in range(0, im.size[1]):
        for x in range(0, im.size[0]):
            r, g, b = px[x, y]
            if r > 150 and g < 110 and b < 110:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def cerca(a, b, tol):
    return a is not None and abs(a - b) <= tol


# ------------------------------------------------------------------ 1. módulo

def parte_modulo():
    print("=== 1. interpolación y expresión ===")
    lista = [[1.0, 0.0], [3.0, 10.0], [4.0, 10.0], [6.0, -2.0]]
    ok([cl.valor_en(lista, s) for s in (0, 1, 2, 3, 3.5, 5, 6, 9)] == [0.0, 0.0, 5.0, 10.0, 10.0, 4.0, -2.0, -2.0],
       "valor_en: puntas fijas y rectas entre claves")
    ok(cl.valor_en([], 2.0, 7) == 7 and cl.valor_en(None, 1.0, 3) == 3, "sin claves, el valor fijo")
    rnd = random.Random(18)
    peor = 0.0
    for _ in range(300):
        n = rnd.randint(1, 40)
        ss = sorted(rnd.sample(range(0, 20000), n))
        lst = [[s / 1000.0, round(rnd.uniform(-5, 5), 4)] for s in ss]
        ex_ = cl.expresion(lst, "u")
        for _ in range(15):
            u = rnd.uniform(-1, 22)
            peor = max(peor, abs(evaluar(ex_, u=u) - cl.valor_en(lst, u)))
    ok(peor < 1e-5, "la expresión de FFmpeg da lo mismo que valor_en (300 listas al azar)", "peor diferencia %.2g" % peor)
    larga = cl.expresion([[i * 0.1, i % 7] for i in range(500)], "u")
    ok(larga.count("if(") < 520 and len(larga) < 60000, "500 claves: expresión de tamaño razonable", "%d letras" % len(larga))
    u = cl.variable_fuente(2.0, 8.0, 2.0, False, 0.5)
    ok(abs(evaluar(u, t=1.5) - 4.0) < 1e-9, "variable de la fuente: 2 + (1,5 - 0,5) × 2 = 4")
    u = cl.variable_fuente(2.0, 8.0, 1.0, True)
    ok(abs(evaluar(u, t=1.0) - 7.0) < 1e-9, "al revés empieza por el final de la fuente")
    for malo, motivo in (([[1, 2], [1.001, 3]], "dos en el mismo lugar"), ([[1, 9]], "fuera de rango"), ([[-1, 0]], "antes del cero"),
                         ([["a", 1]], "no es número"), ([[1, float("nan")]], "NaN"), ("x", "no es lista")):
        try:
            cl.limpiar(malo, 0, 5)
            ok(False, "limpiar rechaza: " + motivo)
        except cl.ErrorClaves:
            ok(True, "limpiar rechaza: " + motivo)
    ok(cl.limpiar([[3, 1], [1, 2]], 0, 5) == [[1.0, 2.0], [3.0, 1.0]], "limpiar ordena")
    ok(fx.limpiar_claves("superponer", {"tamano": [[1, 20.4]]}) == {"tamano": [[1.0, 20]]}, "un ajuste entero queda entero")
    try:
        fx.limpiar_claves("superponer", {"margen": [[1, 3]]})
        ok(False, "no se anima lo que no es animable")
    except fx.ErrorEfecto:
        ok(True, "no se anima lo que no es animable")
    ok(fx.es_neutro("color_basico", fx.defectos("color_basico")) and
       not fx.es_neutro("color_basico", fx.defectos("color_basico"), {"brillo": [[0, 0.0], [1, 0.3]]}),
       "con el brillo animado el efecto ya no es neutro")


# ------------------------------------------------------------------ 2. proyecto

def parte_proyecto(fuente, logo):
    print("=== 2. el proyecto ===")
    p = ex.armar(fuente)[0]
    v1 = p.pista("V1")["clips"][0]["id"]
    a1 = p.pista("A1")["clips"][0]["id"]
    eid = p.agregar_efecto(v1, "superponer", {"archivo": logo})
    ok("Donde la deje" in errores(p.clave_poner, v1, eid, "x", 1.0, 10.0), "mover con claves pide la posición libre")
    p.cambiar_efecto(v1, eid, {"posicion": "libre"})
    p.clave_poner(v1, eid, "x", 1.0, 10.0)
    p.clave_poner(v1, eid, "x", 3.0, 90.0)
    ok(p.clip(v1)[1]["efectos"][0]["claves"] == {"x": [[1.0, 10.0], [3.0, 90.0]]}, "dos claves guardadas en segundos de la fuente")
    ok(abs(p.valor_animado(v1, eid, "x", 2.0) - 50.0) < 1e-6, "a mitad de camino vale la mitad")
    p.clave_poner(v1, eid, "x", 3.0, 70.0)
    ok(p.clip(v1)[1]["efectos"][0]["claves"]["x"] == [[1.0, 10.0], [3.0, 70.0]], "poner en el mismo lugar cambia el valor")
    p.deshacer()
    ok(p.clip(v1)[1]["efectos"][0]["claves"]["x"][1] == [3.0, 90.0], "«Deshacer» vuelve el valor anterior")
    ok("dentro del clip" in errores(p.clave_poner, v1, eid, "x", 99.0, 10.0), "fuera del clip: error claro")
    ok("va de" in errores(p.clave_poner, v1, eid, "tamano", 1.0, 500), "fuera de rango: error claro")
    ok("no se puede animar" in errores(p.clave_poner, v1, eid, "margen", 1.0, 3), "un ajuste que no se anima: error claro")
    ok("audio" in errores(p.clave_poner, v1, "", "volumen", 1.0, 0.5), "el volumen va en el clip de audio")
    p.clave_poner(a1, "", "volumen", 2.0, 0.5)
    ok(p.clip(a1)[1]["claves"] == {"volumen": [[2.0, 0.5]]}, "clave de volumen en el clip de audio")
    p.dividir(2.5)
    izq, der = p.pista("V1")["clips"]
    ok(izq["efectos"][0]["claves"] == der["efectos"][0]["claves"] and izq["efectos"][0]["claves"] is not der["efectos"][0]["claves"],
       "al cortar, las dos mitades tienen las claves (copias, no la misma lista)")
    ok(abs(p.valor_animado(der["id"], der["efectos"][0]["id"], "x", 2.75) - 80.0) < 1e-6,
       "la mitad de la derecha sigue la misma animación")
    ok(p.validar() == [], "validar() sin quejas", str(p.validar()))
    p.clave_quitar(der["id"], der["efectos"][0]["id"], "x", 3.0)
    ok(der["efectos"][0]["claves"] == {"x": [[1.0, 10.0]]}, "quitar la clave más cercana")
    ok("no hay ninguna" in errores(p.clave_quitar, der["id"], der["efectos"][0]["id"], "x", 2.6), "quitar donde no hay: error claro")
    # mover una clave (arrastrar el rombo en el carril de claves, fase 20)
    dx, de = der["id"], der["efectos"][0]["id"]
    p.clave_poner(dx, de, "x", 2.8, 40.0)
    p.clave_mover(dx, de, "x", 2.8, 3.2)
    k = p.pista("V1")["clips"][1]["efectos"][0]["claves"]
    ok(k["x"] == [[1.0, 10.0], [3.2, 40.0]], "mover una clave: cambia el lugar, no el valor", str(k))
    p.deshacer()
    ok(p.pista("V1")["clips"][1]["efectos"][0]["claves"]["x"] == [[1.0, 10.0], [2.8, 40.0]], "mover es un solo paso de «Deshacer»")
    der = p.pista("V1")["clips"][1]
    p.clave_poner(dx, de, "x", 2.6, 30.0)
    ok("ya hay otra" in errores(p.clave_mover, dx, de, "x", 2.8, 2.6), "mover encima de otra clave: error claro")
    ok("no hay ninguna" in errores(p.clave_mover, dx, de, "x", 3.4, 3.0), "mover donde no hay clave: error claro")
    ok("dentro del clip" in errores(p.clave_mover, dx, de, "x", 2.8, 99.0), "mover fuera del clip: error claro")
    p.clave_quitar(dx, de, "x", 2.6)
    p.clave_quitar(dx, de, "x", 2.8)
    der = p.pista("V1")["clips"][1]
    p.claves_borrar(der["id"], der["efectos"][0]["id"], "x")
    ok("claves" not in p.pista("V1")["clips"][1]["efectos"][0], "borrar todas: el efecto queda sin claves")
    # arrastrar el logo con x animada y sin claves en y: y arranca con su valor fijo donde empieza la animación de x
    v0 = p.pista("V1")["clips"][0]
    e0 = v0["efectos"][0]
    p.clave_poner(v0["id"], e0["id"], "x", 0.5, 20.0)
    p.claves_poner(v0["id"], e0["id"], 2.0, {"x": 80.0, "y": 10.0})
    ok(e0["claves"]["y"] == [[0.5, 50.0], [2.0, 10.0]] and [2.0, 80.0] in e0["claves"]["x"],
       "soltar el logo con x animada: y empieza en su valor fijo donde empieza x", str(e0["claves"]))
    p.deshacer()
    ok("y" not in e0.get("claves", {}) or p.pista("V1")["clips"][0]["efectos"][0].get("claves", {}).get("y") is None,
       "y todo eso es un solo paso de «Deshacer»")
    a = p.pista("A1")["clips"][0]
    a["claves"] = {"volumen": [[1.0, 9.0]]}
    ok(any("claves" in m for m in p.validar()), "validar() ve una clave rota")
    a["claves"] = {"volumen": [[1.0, 0.5]]}
    d = p.a_dict()
    from motor.proyecto import Proyecto
    q = Proyecto.cargar_dict(d)
    ok(q.pista("A1")["clips"][0]["claves"] == {"volumen": [[1.0, 0.5]]}, "se guardan y se abren con el proyecto")


# ------------------------------------------------------------------ 3. exportar

def parte_logo(fuente, logo):
    print("=== 3. el logo se mueve, crece y se desvanece ===")
    p = ex.armar(fuente)[0]
    p.recortar_a(0.5, 6.0)            # el clip empieza en el segundo 0,5 de la fuente: la línea de tiempo va corrida 0,5
    v1 = p.pista("V1")["clips"][0]["id"]
    eid = p.agregar_efecto(v1, "superponer", {"archivo": logo, "posicion": "libre", "x": 0.0, "y": 50.0, "tamano": 10})
    # en la línea de tiempo 0,5 y 4,5 = segundos 1 y 5 de la fuente
    p.clave_poner(v1, eid, "x", 0.5, 0.0)
    p.clave_poner(v1, eid, "x", 4.5, 100.0)
    p.clave_poner(v1, eid, "tamano", 0.5, 10)
    p.clave_poner(v1, eid, "tamano", 4.5, 30)
    r = ex.exportar_a(p, "logo")
    im = cuadros(r["archivo"], [0.2, 2.5, 5.0])
    esperado = {}
    for t in (0.2, 2.5, 5.0):
        s = min(max(t + 0.5, 1.0), 5.0)
        tam = 10 + 20 * (s - 1) / 4.0
        w = int(W * tam / 200) * 2
        x = (W - w) * (100 * (s - 1) / 4.0) / 100
        esperado[t] = (x, w)
    for t in (0.2, 2.5, 5.0):
        caja = caja_roja(im[t])
        x, w = esperado[t]
        ok(caja and cerca(caja[2], w, 3) and cerca(caja[0], x, 4) and cerca(caja[1], (H - caja[3]) / 2, 3),
           "a los %.1f s: ancho %d y x %.0f" % (t, w, x), str(caja))
    print("=== 3b. opacidad ===")
    p = ex.armar(fuente)[0]
    v1 = p.pista("V1")["clips"][0]["id"]
    eid = p.agregar_efecto(v1, "superponer", {"archivo": logo, "posicion": "centro", "tamano": 30})
    p.clave_poner(v1, eid, "opacidad", 1.0, 1.0)
    p.clave_poner(v1, eid, "opacidad", 5.0, 0.05)
    r = ex.exportar_a(p, "opacidad")
    im = cuadros(r["archivo"], [0.5, 3.0, 5.5])
    rojo = {t: im[t].getpixel((W // 2, H // 2))[0] for t in im}
    # rojo puro (255) sobre gris 128: a alfa a da 128 + 127·a
    ok(cerca(rojo[0.5], 255, 14) and cerca(rojo[3.0], 128 + 127 * 0.525, 14) and cerca(rojo[5.5], 128 + 127 * 0.05, 14),
       "el rojo del centro va de lleno a casi nada", str(rojo))


def parte_brillo(fuente):
    print("=== 4. brillo animado ===")
    p = ex.armar(fuente)[0]
    v1 = p.pista("V1")["clips"][0]["id"]
    eid = p.agregar_efecto(v1, "color_basico")
    p.clave_poner(v1, eid, "brillo", 1.0, 0.0)
    p.clave_poner(v1, eid, "brillo", 5.0, 0.4)
    r = ex.exportar_a(p, "brillo")
    im = cuadros(r["archivo"], [0.5, 3.0, 5.5])
    luz = {t: sum(im[t].convert("L").getpixel((x, 90)) for x in range(10, 310, 30)) / 10.0 for t in im}
    ok(cerca(luz[0.5], 128, 8) and luz[3.0] > luz[0.5] + 30 and luz[5.5] > luz[3.0] + 30, "la imagen se aclara de a poco", str(luz))


def parte_volumen(fuente):
    print("=== 5. volumen animado ===")
    casos = []
    p = ex.armar(fuente)[0]
    a1 = p.pista("A1")["clips"][0]["id"]
    for t, v in ((1.0, 1.0), (2.0, 0.0), (4.0, 0.0), (5.0, 1.0)):
        p.clave_poner(a1, "", "volumen", t, v)
    casos.append(("normal", p, lambda s: s))
    p = ex.armar(fuente)[0]
    a1 = p.pista("A1")["clips"][0]["id"]
    for t, v in ((1.0, 1.0), (2.0, 0.0), (4.0, 0.0), (5.0, 1.0)):
        p.clave_poner(a1, "", "volumen", t, v)
    g = p.pista("A1")["clips"][0]["grupo"]
    p.velocidad(g, 2.0)
    casos.append(("al doble", p, lambda s: s / 2.0))
    p = ex.armar(fuente)[0]
    a1 = p.pista("A1")["clips"][0]["id"]
    for t, v in ((1.0, 1.0), (2.0, 0.0), (4.0, 0.0), (5.0, 1.0)):
        p.clave_poner(a1, "", "volumen", t, v)
    p.reversa(p.pista("A1")["clips"][0]["grupo"])
    casos.append(("al revés", p, lambda s: 6.0 - s))
    for nombre, p, linea in casos:
        r = ex.exportar_a(p, "vol-" + nombre.replace(" ", ""))
        m = ex.muestras(r["archivo"])

        def nivel(s0, s1):
            a, b = sorted((linea(s0), linea(s1)))
            return ex.rms(m, a, b)
        lleno, mudo, medio = nivel(0.2, 0.8), nivel(2.3, 3.7), nivel(1.4, 1.6)
        ok(lleno > 0.04 and mudo < 0.01 and 0.25 * lleno < medio < 0.75 * lleno,
           "%s: suena, baja hasta callarse y vuelve, en los segundos de la fuente" % nombre,
           "lleno %.3f, medio %.3f, mudo %.4f" % (lleno, medio, mudo))
        ok(nivel(5.3, 5.9) > 0.9 * lleno, "%s: al final vuelve a sonar" % nombre)


def main():
    parte_modulo()
    fuente = crear_gris(os.path.join(ex.TMP, "gris.mkv"))
    logo = crear_logo(os.path.join(ex.TMP, "logo.png"))
    parte_proyecto(fuente, logo)
    parte_logo(fuente, logo)
    parte_brillo(fuente)
    parte_volumen(fuente)
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
