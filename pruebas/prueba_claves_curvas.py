# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Claves con curvas: la cuenta está en tres lados y tiene que dar lo mismo. Sin ventana.

1. La forma de cada curva (motor/claves.py): puntas, que no se salga de entre las dos claves, el resorte y su recorte.
2. Lo de antes no cambia: una lista sin curvas da el mismo valor y la MISMA expresión que antes de que existieran.
3. limpiar y poner: la curva se valida, «recta» no se guarda, y donde todavía no se aceptan curvas siguen siendo un error.
4. Las tres implementaciones con listas al azar:
     valor_en (Python)  ==  valorEnClaves (web/claves.js, corrido con Node)  ==  expresion (evaluada por FFMPEG DE VERDAD)
   FFmpeg evalúa la expresión como fuente de audio (aevalsrc) y cada muestra de la salida es el valor en ese instante.

Uso:  python -I pruebas/prueba_claves_curvas.py
"""

import json
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)

from motor import claves as cl  # noqa: E402

CLAVES_JS = os.path.join(RAIZ, "web", "claves.js")
MUESTRAS = 200                      # por segundo, al evaluar con FFmpeg
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def rechaza(f, *a, **k):
    try:
        f(*a, **k)
    except cl.ErrorClaves:
        return True
    return False


# ------------------------------------------------------------------ las otras dos implementaciones

# Corre con Node el pedazo de web/claves.js que hace la cuenta (el archivo entero necesita la página). Lee por la entrada
# {"casos": [[lista, [s, ...], minimo, maximo], ...]} y devuelve los valores y la lista de curvas que conoce la página.
CON_NODE = r"""
const fs = require('fs');
const fuente = fs.readFileSync(process.argv[2], 'utf8');
const desde = fuente.indexOf('const CURVAS_CLAVE'), hasta = fuente.indexOf('/* el valor de un ajuste en el segundo tl');
if (desde < 0 || hasta < desde) { console.log(JSON.stringify({error: 'no encuentro la cuenta de las curvas en claves.js'})); process.exit(0); }
const m = new Function(fuente.slice(desde, hasta) + '\nreturn {valorEnClaves, CURVAS_CLAVE, RESORTE_FRENO, RESORTE_GIRO};')();
const pedido = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify({curvas: m.CURVAS_CLAVE, freno: m.RESORTE_FRENO, giro: m.RESORTE_GIRO,
  valores: pedido.casos.map(([lista, ss, mn, mx]) => ss.map((s) => m.valorEnClaves(lista, s, null, mn, mx)))}));
"""


def con_node(casos, carpeta):
    ruta = os.path.join(carpeta, "curvas.js")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(CON_NODE)
    r = subprocess.run([shutil.which("node"), ruta, CLAVES_JS], input=json.dumps({"casos": casos}), capture_output=True,
                       text=True, encoding="utf-8", timeout=120)
    if r.returncode != 0:
        return {"error": (r.stderr or "").strip()[-300:]}
    return json.loads(r.stdout)


def con_ffmpeg(expr, dur):
    """Los valores de la expresión (en función de t) en t = 0, 1/MUESTRAS, 2/MUESTRAS... evaluados por FFmpeg."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "aevalsrc=exprs='%s':s=%d:d=%s" % (expr, MUESTRAS, dur),
                        "-c:a", "pcm_f64le", "-f", "f64le", "-"], capture_output=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or b"").decode("utf-8", "replace").strip()[-300:])
    return struct.unpack("<%dd" % (len(r.stdout) // 8), r.stdout)


def lista_al_azar(rnd, n, minimo, maximo, con_curvas=True):
    ss = sorted(rnd.sample(range(0, 8000), n))                    # milésimas: hasta 8 s
    lista = []
    for s in ss:
        clave = [s / 1000.0, round(rnd.uniform(minimo, maximo), 4)]
        curva = rnd.choice(cl.CURVAS) if con_curvas else "recta"
        if curva != "recta":
            clave.append(curva)
        lista.append(clave)
    return lista


# ------------------------------------------------------------------ 1. la forma

def parte_forma():
    print("=== 1. la forma de cada curva ===")
    ok(cl.CURVAS == ("recta", "entra", "sale", "suave", "resorte"), "son cinco y fijas", str(cl.CURVAS))
    ws = [i / 400.0 for i in range(401)]
    for curva in cl.CURVAS:
        ok(abs(cl.avance(curva, 0.0)) < 1e-12 and abs(cl.avance(curva, 1.0) - 1.0) < 1e-12, f"{curva}: sale de la primera clave y llega justo a la segunda")
    for curva in ("recta", "entra", "sale", "suave"):
        ps = [cl.avance(curva, w) for w in ws]
        ok(all(b >= a - 1e-12 for a, b in zip(ps, ps[1:])) and min(ps) >= 0 and max(ps) <= 1 + 1e-12,
           f"{curva}: siempre avanza y nunca se sale de entre las dos claves")
    ok(cl.avance("entra", 0.25) < 0.25 < cl.avance("sale", 0.25), "«entra» arranca despacio y «sale» arranca rápido")
    ok(abs(cl.avance("suave", 0.5) - 0.5) < 1e-12 and cl.avance("suave", 0.1) < 0.1 and cl.avance("suave", 0.9) > 0.9,
       "«suave» es despacio en las dos puntas y pasa por el medio a mitad de camino")
    ps = [cl.avance("resorte", w) for w in ws]
    ok(1.12 < max(ps) < 1.25 and min(ps) >= -1e-12, "el resorte se pasa entre un 12 y un 25 % y nunca arranca para atrás", "se pasa %.1f %%" % (100 * (max(ps) - 1)))
    cruce = next(w for w, p in zip(ws, ps) if p >= 1.0)
    ok(0.15 < cruce < 0.3 and min(ps[ws.index(cruce):]) > 0.9, "llega al valor cerca de un quinto del camino y el rebote es chico",
       "llega en %.2f; después no baja de %.3f" % (cruce, min(ps[ws.index(cruce):])))

    # el recorte al rango del ajuste: una opacidad que va de 0 a 100 con resorte no pasa de 100
    lista = [[1.0, 0.0, "resorte"], [3.0, 100.0]]
    libre = [cl.valor_en(lista, 1.0 + 2.0 * w) for w in ws]
    tope = [cl.valor_en(lista, 1.0 + 2.0 * w, None, 0.0, 100.0) for w in ws]
    ok(max(libre) > 110 and max(tope) == 100.0 and min(tope) >= 0.0, "con el rango del ajuste, el resorte se recorta (no pasa de 100)",
       "sin rango llega a %.1f" % max(libre))
    ok(all(abs(a - b) < 1e-12 for a, b in zip(libre, tope) if a <= 100.0), "y donde no se pasa, da lo mismo que sin recortar")
    medio = [[1.0, 20.0, "resorte"], [3.0, 60.0]]
    ok(max(cl.valor_en(medio, 1.0 + 2.0 * w, None, 0.0, 100.0) for w in ws) > 65, "lejos del tope el rebote se ve entero")
    suave = [[0.0, 0.0, "suave"], [2.0, 100.0]]
    ok(cl.valor_en(suave, 0.5, None, 0.0, 50.0) == cl.valor_en(suave, 0.5) and cl.valor_en(suave, 1.9, None, 0.0, 50.0) > 50,
       "el recorte es solo del resorte: las otras curvas no se tocan aunque el rango esté mal pasado")
    ok(cl.valor_en([[1.0, 5.0], [2.0, 9.0, "resorte"]], 1.5) == 7.0 and cl.valor_en([[1.0, 5.0], [2.0, 9.0, "resorte"]], 7.0) == 9.0,
       "la curva de la última clave no hace nada (no hay una siguiente)")
    ok(cl.valor_en([[1.0, 5.0, "suave"]], 0.0) == 5.0 and cl.valor_en([[1.0, 5.0, "suave"]], 3.0) == 5.0, "una sola clave con curva: valor fijo")


# ------------------------------------------------------------------ 2. lo de antes

def parte_compatibilidad():
    print("=== 2. sin curvas, todo como antes ===")
    lista = [[1.0, 0.0], [3.0, 10.0], [4.0, 10.0], [6.0, -2.0]]
    ok([cl.valor_en(lista, s) for s in (0, 1, 2, 3, 3.5, 5, 6, 9)] == [0.0, 0.0, 5.0, 10.0, 10.0, 4.0, -2.0, -2.0], "valor_en: las mismas rectas")
    # la expresión, letra por letra, como la armaba la versión 1.5.6 (así un proyecto viejo exporta idéntico)
    ok(cl.expresion(lista, "t") == "if(lt((t),1),0,if(gte((t),6),-2,if(lt((t),3),0+5*((t)-1),if(lt((t),4),10,10+-6*((t)-4)))))",
       "expresion: letra por letra la de la 1.5.6", cl.expresion(lista, "t"))
    ok(cl.expresion(lista, "t", 0.0, 100.0) == cl.expresion(lista, "t"), "pasarle el rango no cambia nada si no hay resorte")
    ok(cl.expresion([[1.0, 0.0, "resorte"], [2.0, 5.0]], "t", 0.0, 5.0).count("clip(") == 1
       and "clip(" not in cl.expresion([[1.0, 0.0, "resorte"], [2.0, 5.0]], "t"), "el recorte va en la expresión solo si hay resorte y rango")
    ok(cl.firma({"x": [[1.0, 2.0, "suave"], [2.0, 3.0]]}) != cl.firma({"x": [[1.0, 2.0], [2.0, 3.0]]}),
       "dos clips que solo difieren en la curva no son iguales para el exportador")
    larga = cl.expresion([[i * 0.1, i % 7, "resorte"] for i in range(500)], "2+(t-0)*1", 0, 6)
    ok(len(larga) < 200000, "500 claves, todas con resorte: expresión de tamaño razonable", "%d letras" % len(larga))


# ------------------------------------------------------------------ 3. limpiar y poner

def parte_validar():
    print("=== 3. validar y poner ===")
    con = [[1, 2, "suave"], [3, 4]]
    ok(rechaza(cl.limpiar, con, 0, 5), "donde todavía no se aceptan curvas, una clave con curva es un error (como en la 1.5.6)")
    ok(cl.limpiar(con, 0, 5, curvas=True) == [[1.0, 2.0, "suave"], [3.0, 4.0]], "con curvas=True se acepta y queda como vino")
    ok(cl.limpiar([[3, 4, "recta"], [1, 2, "resorte"]], 0, 5, curvas=True) == [[1.0, 2.0, "resorte"], [3.0, 4.0]],
       "«recta» no se guarda: una lista sin curvas es igual a una de antes")
    ok(cl.limpiar([[1, 2.4, "entra"]], 0, 5, entero=True, curvas=True) == [[1.0, 2, "entra"]], "un ajuste entero con curva queda entero")
    for malo, motivo in (([[1, 2, "elastica"]], "una curva que no existe"), ([[1, 2, 3]], "la curva no es texto"), ([[1, 2, None]], "la curva es nula"),
                         ([[1, 2, "suave", 0]], "cuatro datos"), ([[1, 2, ["suave"]]], "la curva es una lista"), ([[1, 2, "Suave"]], "mayúsculas"),
                         ([[1, 2, "suave'"]], "una comilla (iría a parar a la expresión de FFmpeg)")):
        ok(rechaza(cl.limpiar, malo, 0, 5, curvas=True), "limpiar rechaza: " + motivo)
    ok(rechaza(cl.limpiar, [[1, 9, "suave"]], 0, 5, curvas=True) and rechaza(cl.limpiar, [[1, 2, "suave"], [1.001, 3]], 0, 5, curvas=True),
       "y lo de siempre sigue valiendo con curvas: fuera de rango, dos en el mismo lugar")
    base = [[1.0, 2.0, "suave"], [3.0, 4.0]]
    ok(cl.poner(base, 1.0, 2.5) == [[1.0, 2.5, "suave"], [3.0, 4.0]], "poner: cambiar el valor de una clave no le saca la curva")
    ok(cl.poner(base, 2.0, 9.0) == [[1.0, 2.0, "suave"], [2.0, 9.0], [3.0, 4.0]], "una clave nueva nace recta")
    ok(cl.poner(base, 3.0, 4.0, "resorte") == [[1.0, 2.0, "suave"], [3.0, 4.0, "resorte"]], "se le puede poner la curva")
    ok(cl.poner(base, 1.0, 2.0, "recta") == [[1.0, 2.0], [3.0, 4.0]], "y sacársela con «recta»")
    ok(rechaza(cl.poner, base, 1.0, 2.0, "elastica"), "poner rechaza una curva que no existe")
    ok(base == [[1.0, 2.0, "suave"], [3.0, 4.0]], "poner no toca la lista que recibe")
    ok(cl.quitar(base, 3.0) == [[1.0, 2.0, "suave"]], "quitar conserva la curva de las que quedan")


# ------------------------------------------------------------------ 4. las tres implementaciones

def parte_tres(carpeta):
    print("=== 4. Python, la página y FFmpeg dan lo mismo ===")
    rnd = random.Random(160)
    casos = []                                   # (lista, minimo, maximo)
    for curva in cl.CURVAS[1:]:                  # una de cada una, sola, con y sin recorte
        casos.append(([[0.5, -3.0, curva], [2.5, 4.0]], None, None))
        casos.append(([[0.5, 0.0, curva], [2.5, 100.0], [4.0, 0.0, curva], [4.3, 100.0]], 0.0, 100.0))
    for _ in range(40):
        mn, mx = rnd.choice(((0.0, 100.0), (-1.0, 1.0), (0.0, 4.0), (-5.0, 5.0)))
        con_rango = rnd.random() < 0.7
        casos.append((lista_al_azar(rnd, rnd.randint(1, 12), mn, mx), mn if con_rango else None, mx if con_rango else None))
    casos.append((lista_al_azar(rnd, 300, 0.0, 100.0), 0.0, 100.0))          # larga: el árbol de la expresión
    casos.append((lista_al_azar(rnd, 20, -5.0, 5.0, con_curvas=False), None, None))   # sin curvas

    dur = 8.5
    n = int(dur * MUESTRAS)
    tiempos = [i / MUESTRAS for i in range(n)]

    # --- la página
    js = con_node([[lista, tiempos, mn, mx] for lista, mn, mx in casos], carpeta)
    ok("error" not in js, "web/claves.js se pudo correr con Node", js.get("error", ""))
    if "error" in js:
        return
    ok(tuple(js["curvas"]) == cl.CURVAS, "la página conoce las mismas curvas, con los mismos nombres", str(js["curvas"]))
    ok(js["freno"] == cl.RESORTE_FRENO and js["giro"] == cl.RESORTE_GIRO, "y las mismas constantes del resorte")

    peor_js = peor_ff = 0.0
    donde_js = donde_ff = ""
    cortos = []
    for k, (lista, mn, mx) in enumerate(casos):
        py = [cl.valor_en(lista, t, None, mn, mx) for t in tiempos]
        for t, a, b in zip(tiempos, py, js["valores"][k]):
            if abs(a - b) > peor_js:
                peor_js, donde_js = abs(a - b), "caso %d, t=%.3f" % (k, t)
        ff = con_ffmpeg(cl.expresion(lista, "t", mn, mx), dur)
        if len(ff) != n:
            cortos.append("caso %d: %d muestras" % (k, len(ff)))
        for t, a, b in zip(tiempos, py, ff):
            if abs(a - b) > peor_ff:
                peor_ff, donde_ff = abs(a - b), "caso %d, t=%.3f" % (k, t)
    total = len(casos) * n
    ok(peor_js < 1e-9, "valorEnClaves (página) == valor_en (Python) en %d puntos de %d listas" % (total, len(casos)),
       "peor diferencia %.2g (%s)" % (peor_js, donde_js))
    ok(not cortos, "FFmpeg evaluó todas las muestras de todas las listas", "; ".join(cortos[:3]))
    # la expresión lleva los números con seis decimales: en un rango de 100 la diferencia posible es del orden de 1e-6
    ok(peor_ff < 1e-4, "la expresión evaluada por FFmpeg == valor_en (Python) en esos mismos puntos",
       "peor diferencia %.2g (%s)" % (peor_ff, donde_ff))

    # con la variable de la fuente de un clip recortado y acelerado (así llega la expresión al exportador)
    lista = [[2.0, 0.0, "resorte"], [4.0, 100.0, "suave"], [7.0, 20.0]]
    u = cl.variable_fuente(1.5, 9.0, 2.0, False, 0.25)
    ff = con_ffmpeg(cl.expresion(lista, u, 0.0, 100.0), 4.0)
    peor = max(abs(v - cl.valor_en(lista, 1.5 + (i / MUESTRAS - 0.25) * 2.0, None, 0.0, 100.0)) for i, v in enumerate(ff))
    ok(len(ff) == 4 * MUESTRAS and peor < 1e-4, "y también con el clip recortado y al doble de velocidad", "peor diferencia %.2g" % peor)
    ok(max(ff) == 100.0 and any(v == 100.0 for v in ff[int(0.6 * MUESTRAS):int(1.0 * MUESTRAS)]),
       "en FFmpeg el resorte también queda recortado en 100")


def main():
    parte_forma()
    parte_compatibilidad()
    parte_validar()
    if not shutil.which("node"):
        ok(False, "Node está instalado (hace falta para probar web/claves.js)")
    elif not shutil.which("ffmpeg"):
        ok(False, "FFmpeg está instalado")
    else:
        with tempfile.TemporaryDirectory(prefix="moviola-curvas-") as carpeta:
            parte_tres(carpeta)
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
