# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Exportar con un video encima de otro (las pistas de video de arriba), medido en el ARCHIVO que sale.

Uso:  python -I -X utf8 pruebas/prueba_pistas_exportar.py

Los videos de prueba son de un solo color y llevan el número de cada cuadro en un código de barras en el centro (como los de
prueba_exportar). Así se sabe, cuadro por cuadro, QUÉ video se ve en cada punto de la imagen y qué cuadro suyo es. Las cuentas
de lo que tiene que salir (en qué cuadro entra un clip, dónde queda el recuadro, qué color da una opacidad) se hacen acá, a
mano, sin llamar a las del motor.

Lo que se comprueba:
  1. el reloj común: un clip de arriba entra y sale en su cuadro exacto, con otros cuadros por segundo y en lugares que no caen
     en un cuadro; la película tiene la cantidad de cuadros que le toca y lo de abajo no se corre;
  2. el recuadro: su tamaño y su lugar (las nueve posiciones, a mano, un video parado que no entra, uno girado y uno de
     celular, que se guarda acostado con la rotación anotada);
  3. el orden de las tres pistas;
  4. la transparencia: opacidad fija y con claves, y los fundidos, que van hacia transparente;
  5. el recuadro con claves de lugar y de tamaño, y pegado a un objeto del video de abajo;
  6. las islas: clips de arriba que se tocan se ponen con UN solo overlay, y siguen entrando en su cuadro;
  7. lo de arriba sigue después del final de la principal (sobre negro), y la principal vacía;
  8. la pista principal con transiciones y con otra velocidad, en el reloj común;
  9. un clip de arriba más rápido y al revés; sus efectos, en el tamaño del recuadro;
 10. el sonido de los clips de arriba; subtítulos quemados y GIF; la vista previa corta; los medidores;
 11. la pantalla verde con «el video de abajo» atrás: la transparencia pasa por los demás efectos del clip.
"""

import io
import os
import shutil
import sys
import tempfile
from fractions import Fraction

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.environ.setdefault("EDITOR_SIN_GPU", "1")

import av  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402

from motor import capacidades, efectos, exportar, medidores, previa  # noqa: E402
from motor.proyecto import CAPA, version_de  # noqa: E402
from motor.video import Video  # noqa: E402
from prueba_exportar import BLOQUE, armar, esperados, ffmpeg, goertzel, muestras, sondear  # noqa: E402

TMP = tempfile.mkdtemp(prefix="prueba-pistas-exportar-")
W, H = 640, 360
ROJO, AZUL, VERDE, AMARILLO, NEGRO, MAGENTA = (255, 0, 0), (0, 0, 255), (0, 255, 0), (255, 255, 0), (0, 0, 0), (255, 0, 255)
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def cuadro(t, fps=30):
    """El número de cuadro del segundo t: el más cercano, y los medios justos, para arriba (la cuenta del diseño, hecha acá)."""
    return int(Fraction(str(t)) * Fraction(str(fps)) + Fraction(1, 2))


def es(color, que, tol=40):
    return all(abs(a - b) <= tol for a, b in zip(color, que))


def tramos(valores, si):
    """Los tramos [desde, hasta) de cuadros seguidos donde si(valor) es verdad."""
    out, ini = [], None
    for i, v in enumerate(list(valores) + [None]):
        vale = v is not None and si(v)
        if vale and ini is None:
            ini = i
        if not vale and ini is not None:
            out.append((ini, i))
            ini = None
    return out


def crear(nombre, color, dur, fps="30", w=W, h=H, tono=None):
    """Un video de un solo color con el número de cada cuadro en el centro y, si se pide, un tono (fijo, de esa frecuencia, o
    «sube»). De un solo color para que el color de un punto diga, sin dudas, qué video se ve ahí."""
    ruta = os.path.join(TMP, nombre)
    cx0, cy0 = (w - 12 * BLOQUE) // 2, (h - BLOQUE) // 2
    barra = "if(between(X,%d,%d)*between(Y,%d,%d),255*mod(floor(N/pow(2,floor((X-%d)/%d))),2),%%s(X,Y))" % (
        cx0, cx0 + 12 * BLOQUE - 1, cy0, cy0 + BLOQUE - 1, cx0, BLOQUE)
    vf = "color=c=%s:s=%dx%d:r=%s:d=%s,format=gbrp,geq=r='%s':g='%s':b='%s',format=yuv420p" % (
        color, w, h, fps, dur, barra % "r", barra % "g", barra % "b")
    args = ["-f", "lavfi", "-i", vf]
    if tono == "sube":                    # como el de prueba_exportar: 400 Hz, y 50 más cada segundo
        args += ["-f", "lavfi", "-i", "aevalsrc='0.5*sin(2*PI*(400+50*floor(t))*t)':s=48000:d=%s:c=mono" % dur]
    elif tono:
        args += ["-f", "lavfi", "-i", "sine=f=%d:d=%s:r=48000" % (tono, dur)]
    args += ["-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p"] + (["-c:a", "aac", "-shortest"] if tono else ["-an"])
    ffmpeg(*args, ruta)
    return ruta


def sumar(p, ruta):
    """Agrega un archivo al panel de medios del proyecto y devuelve su id."""
    with Video(ruta) as v:
        info, tiempos = v.info(), v.tabla_tiempos()
    return p.agregar_fuente(ruta, "video", info["duracion"], tiempos, info["pistas_audio"], inicio=info["inicio"])


def proyecto(base):
    p, fid, tiempos = armar(base)
    return p, fid, tiempos


def leer(ruta, puntos=(), codigos=()):
    """Recorre el archivo y devuelve, por cuadro, (colores en cada punto, número leído en cada código). `codigos`: cajas
    (x0, y0, ancho, alto[, ancho del video, alto del video]) donde está, ENTERA, la imagen de uno de los videos de prueba."""
    c = av.open(ruta)
    out = []
    for f in c.decode(c.streams.video[0]):
        img = f.to_image()
        gris = img.convert("L")
        numeros = []
        for caja in codigos:
            x0, y0, bw, bh = caja[:4]
            sw, sh = (caja[4], caja[5]) if len(caja) > 4 else (W, H)
            cx0, cy0 = (sw - 12 * BLOQUE) // 2, (sh - BLOQUE) // 2
            n = 0
            for k in range(12):
                x = x0 + (cx0 + BLOQUE * k + BLOQUE / 2.0) * bw / float(sw)
                y = y0 + (cy0 + BLOQUE / 2.0) * bh / float(sh)
                if gris.getpixel((int(x), int(y))) > 128:
                    n |= 1 << k
            numeros.append(n)
        out.append(([img.getpixel(q) for q in puntos], numeros))
    c.close()
    return out


def exportar_a(p, nombre, **kw):
    return exportar.exportar(p, os.path.join(TMP, "salida-" + nombre), nombre, **kw)


def plan_de(p, **kw):
    return exportar._Plan(p, kw.get("formato", "original"), "recortar", (0.5, 0.5), None, True, True, trabajo=kw.get("trabajo"))


TODA = (0, 0, W, H)                       # la caja de un video que ocupa toda la imagen
ESQUINA = (600, 330)                      # un punto lejos del centro y de los recuadros de arriba a la izquierda


def parte_reloj(F):
    print("=== 1. el reloj común: un clip de 25 por segundo sobre un video de 30, en un lugar que no cae en un cuadro ===")
    p, fid, tiempos = proyecto(F["base"])
    azul = sumar(p, F["azul25"])
    r = p.poner_encima(azul, 1.517)                          # entra en el cuadro 46 (1,517 x 30 = 45,51)
    p.recortar_borde(r["grupo"], "fin", 4.0)                 # y sale en el 120
    plan = plan_de(p)
    g = plan.grafo()
    ok(g.count("overlay=") == 1 and "yuva420p" not in g and len(plan.entradas) == 2 and abs(plan.duracion - 10.0) < 1e-6,
       "el plan: una entrada por clip, UN overlay y, como el clip es opaco, sin transparencia")
    res = exportar_a(p, "reloj")
    m = leer(res["archivo"], [ESQUINA], [TODA])
    ok(len(m) == 300, "la película tiene los 300 cuadros que le tocan", str(len(m)))
    azules = tramos([x[0][0] for x in m], lambda c: es(c, AZUL))
    ok(azules == [(46, 120)], "el clip de arriba entra y sale en su cuadro exacto (46 a 119)", str(azules))
    fuera = [i for i, x in enumerate(m) if not 46 <= i < 120 and x[1][0] != i]
    ok(not fuera, "antes y después se ve la principal, cada cuadro en su lugar: lo de arriba no la corre", str(fuera[:5]))
    dentro = [x[1][0] for x in m[46:120]]
    mal = [(i, n) for i, n in enumerate(dentro) if abs(n - i * 25 / 30.0) > 1.01]
    ok(not mal and dentro == sorted(dentro) and dentro[0] == 0, "y del clip de arriba se ven sus cuadros, en orden y desde el primero (25 por segundo repartidos en 30)",
       "%s ... %s %s" % (dentro[:6], dentro[-3:], mal[:3]))
    # el mismo proyecto a otros cuadros por segundo de salida: la cuenta cambia, la regla no
    for fps in ("25", "60"):
        plan = exportar._Plan(p, "original", "recortar", (0.5, 0.5), fps, True, False)
        d = os.path.join(TMP, "salida-reloj" + fps)
        res = exportar.exportar(p, d, "reloj" + fps, fps=fps)
        m = leer(res["archivo"], [ESQUINA])
        azules = tramos([x[0][0] for x in m], lambda c: es(c, AZUL))
        ok(len(m) == cuadro(10, fps) and azules == [(cuadro("1.517", fps), cuadro(4, fps))] and plan.fps == fps,
           "a %s cuadros por segundo: %d cuadros, y el clip de arriba del %d al %d" % (fps, cuadro(10, fps), cuadro("1.517", fps), cuadro(4, fps) - 1),
           "%d %s" % (len(m), azules))


def caja_esperada(tamano, forma=16 / 9.0, posicion="arriba_izquierda", margen=3, x=50.0, y=50.0):
    """(x0, y0, ancho, alto) del recuadro, con la cuenta del diseño hecha acá: `tamano` % del ancho (par, para abajo), el alto por
    la forma del clip (si no entra, se achica hasta entrar) y el lugar por la posición con su margen (% del ancho) o a mano."""
    w = int(W * tamano / 100.0 / 2) * 2
    h = int(round(w / forma / 2.0)) * 2
    if w / forma > H:
        h = H
        w = int(H * forma / 2) * 2
    mx = int(round(W * margen / 100.0))
    if posicion == "libre":
        return int((W - w) * x / 100.0), int((H - h) * y / 100.0), w, h
    vert, _, horiz = posicion.partition("_")
    if posicion == "centro":
        vert = horiz = "centro"
    x0 = {"izquierda": mx, "centro": (W - w) // 2, "derecha": W - w - mx}[horiz]
    y0 = {"arriba": mx, "centro": (H - h) // 2, "abajo": H - h - mx}[vert]
    return x0, y0, w, h


def bordes(caja, m=7):
    """Puntos para medir un recuadro: (adentro: cuatro esquinas, corridas m píxeles hacia el centro; afuera: cuatro puntos a m
    píxeles de cada lado, los que caen dentro de la imagen)."""
    x0, y0, w, h = caja
    adentro = [(x0 + m, y0 + m), (x0 + w - m, y0 + m), (x0 + m, y0 + h - m), (x0 + w - m, y0 + h - m)]
    # a un cuarto del lado, no al medio: en el centro de la imagen está el código de barras del video de abajo
    afuera = [q for q in ((x0 - m, y0 + h // 4), (x0 + w + m, y0 + h // 4), (x0 + w // 4, y0 - m), (x0 + w // 4, y0 + h + m))
              if 0 <= q[0] < W and 0 <= q[1] < H]
    return adentro, afuera


def parte_recuadro(F):
    print("=== 2. en un recuadro: el tamaño y el lugar ===")
    p, fid, tiempos = proyecto(F["rojo"])                    # abajo, todo rojo: el color dice quién está en cada punto
    azul = sumar(p, F["azul25"])
    r = p.poner_encima(azul, 1.0)
    p.recortar_borde(r["grupo"], "fin", 2.0)
    cid = r["clip"]
    casos = [("arriba_izquierda", 40, 3), ("arriba_derecha", 40, 3), ("abajo_izquierda", 30, 5), ("abajo_derecha", 30, 0), ("centro", 50, 3),
             ("arriba_centro", 25, 10), ("abajo_centro", 60, 2), ("centro_izquierda", 35, 4), ("centro_derecha", 35, 4)]
    mal = []
    for posicion, tamano, margen in casos:
        p.capa_cambiar(cid, {"modo": "recuadro", "posicion": posicion, "tamano": tamano, "margen": margen})
        caja = caja_esperada(tamano, posicion=posicion, margen=margen)
        adentro, afuera = bordes(caja)
        res = exportar_a(p, "recuadro-" + posicion)
        m = leer(res["archivo"], adentro + afuera, [caja])
        en, fu = m[45][0][:4], m[45][0][4:]
        if not (all(es(c, AZUL) for c in en) and all(es(c, ROJO) for c in fu) and all(es(c, ROJO) for c in m[20][0])):
            mal.append("%s al %d %%: caja esperada %s, adentro %s, afuera %s" % (posicion, tamano, caja, en, fu))
        elif abs(m[45][1][0] - 15 * 25 / 30.0) > 1.01:
            mal.append("%s: el código del recuadro dice %d" % (posicion, m[45][1][0]))
    ok(not mal, "las nueve posiciones, con distintos tamaños y márgenes: el recuadro está justo donde tiene que estar, con la imagen entera adentro", "; ".join(mal[:2]))
    # ubicado a mano
    p.capa_cambiar(cid, {"modo": "recuadro", "posicion": "libre", "tamano": 30, "x": 25.0, "y": 80.0})
    caja = caja_esperada(30, posicion="libre", x=25.0, y=80.0)
    adentro, afuera = bordes(caja)
    m = leer(exportar_a(p, "recuadro-libre")["archivo"], adentro + afuera)
    ok(all(es(c, AZUL) for c in m[45][0][:4]) and all(es(c, ROJO) for c in m[45][0][4:]), "ubicado a mano (25 % y 80 % del lugar que sobra)", "%s %s" % (caja, m[45][0]))
    # un video parado (9:16) al 60 % del ancho no entra de alto: se achica hasta entrar
    p.capa_cambiar(cid, {"modo": "completa"})
    parado = sumar(p, F["parado"])
    p.eliminar_clip(cid)
    r = p.poner_encima(parado, 1.0)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "centro", "tamano": 60})
    caja = caja_esperada(60, forma=9 / 16.0, posicion="centro")
    adentro, afuera = bordes(caja)
    m = leer(exportar_a(p, "recuadro-parado")["archivo"], adentro + afuera, [caja + (360, 640)])
    ok(caja[2:] == (202, 360) and all(es(c, AMARILLO) for c in m[45][0][:4]) and all(es(c, ROJO) for c in m[45][0][4:]) and abs(m[45][1][0] - 15) <= 1,
       "un video parado que no entra de alto se achica hasta entrar (202 x 360), con su forma y la imagen entera", "%s %s cód %s" % (caja, m[45][0], m[45][1]))
    p.capa_cambiar(r["clip"], {"tamano": 20})
    caja = caja_esperada(20, forma=9 / 16.0, posicion="centro")
    adentro, afuera = bordes(caja)
    m = leer(exportar_a(p, "recuadro-parado-chico")["archivo"], adentro + afuera)
    ok(caja[2:] == (128, 228) and all(es(c, AMARILLO) for c in m[45][0][:4]) and all(es(c, ROJO) for c in m[45][0][4:]), "y más chico, mide lo que dice su tamaño (128 x 228)", str(m[45][0]))
    # con un efecto que le cambia la forma (girado 90 grados), el recuadro toma la forma nueva
    p.eliminar_clip(r["clip"])
    r = p.poner_encima(azul, 1.0)
    p.recortar_borde(r["grupo"], "fin", 2.0)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "centro_izquierda", "tamano": 20, "margen": 5})
    p.agregar_efecto(r["clip"], "rotar", {"grados": "90"})
    caja = caja_esperada(20, forma=9 / 16.0, posicion="centro_izquierda", margen=5)
    adentro, afuera = bordes(caja)
    m = leer(exportar_a(p, "recuadro-girado")["archivo"], adentro + afuera)
    ok(all(es(c, AZUL) for c in m[45][0][:4]) and all(es(c, ROJO) for c in m[45][0][4:]), "un clip girado va en un recuadro parado", "%s %s" % (caja, m[45][0]))
    # un video de celular: guardado acostado (640 x 360) con la rotación ANOTADA, se ve parado. Es el caso de todos los días (la
    # cara en una esquina sobre la pantalla grabada): el recuadro toma la forma con que se VE, y adentro la imagen va derecha
    p.eliminar_clip(r["clip"])
    celular = os.path.join(TMP, "celular.mp4")
    ffmpeg("-display_rotation", "90", "-i", F["azul"], "-c", "copy", celular)
    r = p.poner_encima(sumar(p, celular), 1.0)
    p.recortar_borde(r["grupo"], "fin", 2.0)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "abajo_derecha", "tamano": 30, "margen": 0})
    caja = caja_esperada(30, forma=9 / 16.0, posicion="abajo_derecha", margen=0)
    adentro, afuera = bordes(caja)
    res = exportar_a(p, "recuadro-celular")
    m = leer(res["archivo"], adentro + afuera)
    ok(caja[2:] == (192, 342) and all(es(c, AZUL) for c in m[45][0][:4]) and all(es(c, ROJO) for c in m[45][0][4:]),
       "un video de celular (guardado acostado, con la rotación anotada) va en un recuadro parado: la forma con que se ve", "%s %s" % (caja, m[45][0]))
    # adentro va derecho: el centro del recuadro (donde quedó, parado, el código de barras del cuadro 15) se compara con lo que
    # FFmpeg muestra de ese archivo, y con eso mismo cabeza abajo
    x0, y0, w, h = caja
    ref, visto = os.path.join(TMP, "celular-ref.png"), os.path.join(TMP, "celular-visto.png")
    ffmpeg("-i", celular, "-vf", "select=eq(n\\,15),scale=%d:%d" % (w, h), "-frames:v", "1", ref)
    ffmpeg("-i", res["archivo"], "-vf", "select=eq(n\\,45),crop=%d:%d:%d:%d" % (w, h, x0, y0), "-frames:v", "1", visto)
    centro = (w // 2 - 3, h // 2 - 48, w // 2 + 3, h // 2 + 48)
    with Image.open(ref) as a, Image.open(visto) as b:
        a, b = a.convert("L"), b.convert("L").crop(centro)
        derecha = sum(ImageChops.difference(a.crop(centro), b).getdata()) / float(b.size[0] * b.size[1])
        cabeza_abajo = sum(ImageChops.difference(a.rotate(180).crop(centro), b).getdata()) / float(b.size[0] * b.size[1])
    ok(derecha < 20 and cabeza_abajo > 60, "y adentro del recuadro la imagen va derecha, no acostada ni cabeza abajo", "diferencia %.1f; cabeza abajo sería %.1f" % (derecha, cabeza_abajo))


def parte_orden(F):
    print("=== 3. tres pistas: la de más arriba tapa a la del medio ===")
    p, fid, tiempos = proyecto(F["rojo"])
    azul, verde = sumar(p, F["azul25"]), sumar(p, F["verde"])
    a = p.poner_encima(azul, 1.0)                            # V2, a pantalla completa: 1 a 3
    p.recortar_borde(a["grupo"], "fin", 3.0)
    b = p.poner_encima(verde, 1.5)                           # V3, en un recuadro: 1,5 a 2,5
    p.recortar_borde(b["grupo"], "fin", 2.5)
    p.capa_cambiar(b["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 3})
    ok(a["pista"] == "V2" and b["pista"] == "V3", "(el segundo fue a V3)")
    caja = caja_esperada(40)
    dentro = (caja[0] + 20, caja[1] + 20)
    m = leer(exportar_a(p, "orden")["archivo"], [dentro, ESQUINA])
    en, fu = [x[0][0] for x in m], [x[0][1] for x in m]
    ok(tramos(en, lambda c: es(c, VERDE)) == [(45, 75)] and tramos(en, lambda c: es(c, AZUL)) == [(30, 45), (75, 90)],
       "en el recuadro se ve la pista de más arriba mientras está, y si no la del medio", "verde %s azul %s" % (tramos(en, lambda c: es(c, VERDE)), tramos(en, lambda c: es(c, AZUL))))
    ok(tramos(fu, lambda c: es(c, AZUL)) == [(30, 90)] and tramos(fu, lambda c: es(c, ROJO)) == [(0, 30), (90, 180)],
       "afuera del recuadro, la del medio mientras está y si no la principal", str(tramos(fu, lambda c: es(c, AZUL))))
    # el orden no depende de cuál pista se creó primero: se pasa el de V2 a V3 y el otro a V2
    p.mover_clip(b["clip"], 4.0)                             # V3 de 4 a 5
    p.mover_clip(a["clip"], 1.0, "V3")                       # ahora el azul (a pantalla completa) está en V3, de 1 a 3
    p.mover_clip(b["clip"], 1.5, "V2")                       # y el verde, en V2: de 1,5 a 2,5 (V2 se vuelve a crear, DESPUÉS de V3)
    ok([x["id"] for x in p.pistas if x["tipo"] == "video"] == ["V1", "V3", "V2"] and not p.validar(), "(en la lista de pistas, V3 quedó antes que V2)")
    m = leer(exportar_a(p, "orden2")["archivo"], [dentro])
    ok(tramos([x[0][0] for x in m], lambda c: es(c, AZUL)) == [(30, 90)] and not tramos([x[0][0] for x in m], lambda c: es(c, VERDE)),
       "con el clip a pantalla completa en V3, tapa al recuadro de V2: manda el nombre de la pista, no el orden en que se crearon")


def parte_transparencia(F):
    print("=== 4. transparencia: opacidad, fundidos y claves de opacidad ===")
    p, fid, tiempos = proyecto(F["rojo"])
    azul = sumar(p, F["azul"])
    r = p.poner_encima(azul, 1.0)
    p.recortar_borde(r["grupo"], "fin", 3.0)                 # de 1 a 3: cuadros 30 a 89
    cid = r["clip"]
    p.capa_cambiar(cid, {"opacidad": 0.6})
    g = plan_de(p).grafo()
    ok("yuva420p" in g and ("lutyuv=a=val*0.6000" in g or "colorchannelmixer=aa=0.6000" in g), "con opacidad, el clip lleva transparencia")
    m = leer(exportar_a(p, "opacidad")["archivo"], [ESQUINA])
    c = [x[0][0] for x in m]
    ok(es(c[29], ROJO, 12) and es(c[90], ROJO, 12) and all(es(x, (102, 0, 153), 14) for x in c[30:90]),
       "al 60 % se mezcla con lo de abajo en todos sus cuadros (rojo 102, azul 153), y antes y después no está", "%s %s %s" % (c[29], c[45], c[90]))
    # fundidos de medio segundo: hacia TRANSPARENTE (se ve lo de abajo), no hacia negro
    p.capa_cambiar(cid, {"opacidad": 1.0})
    p.fade(cid, "in", 0.5)
    p.fade(cid, "out", 0.5)
    m = leer(exportar_a(p, "fundidos")["archivo"], [ESQUINA])
    c = [x[0][0] for x in m]
    sube, baja = [c[i][2] for i in (31, 35, 39, 43, 50)], [c[i][2] for i in (70, 76, 80, 84, 88)]
    ok(sube == sorted(sube) and sube[0] < 40 and sube[-1] > 240 and baja == sorted(baja, reverse=True) and baja[0] > 240 and baja[-1] < 40,
       "el fundido de entrada y el de salida van de a poco", "azul %s / %s" % (sube, baja))
    suma = [c[i][0] + c[i][2] for i in (31, 35, 39, 43, 76, 80, 84, 88)]
    ok(all(220 <= s <= 290 for s in suma) and all(x[1] < 30 for x in c[30:90]), "y hacia TRANSPARENTE: lo que el clip pierde lo gana lo de abajo (no pasa por negro)",
       "rojo + azul en los fundidos: %s" % suma)
    # el color del fundido («a blanco») no cuenta en un clip de arriba
    p.fade(cid, "in", 0.5, None, "blanco")
    m2 = leer(exportar_a(p, "fundidos-blanco")["archivo"], [ESQUINA])
    ok(all(x[0][0][1] < 30 for x in m2[30:90]), "aunque el fundido del clip diga «a blanco»", str(m2[36][0][0]))
    # claves de opacidad: 0,2 hasta el medio segundo, sube a 1 en un segundo y se queda
    p.fade(cid, "in", 0.0)
    p.fade(cid, "out", 0.0)
    p.clave_poner(cid, CAPA, "opacidad", 1.5, 0.2)
    p.clave_poner(cid, CAPA, "opacidad", 2.5, 1.0)
    g = plan_de(p).grafo()
    ok("alphamerge" in g and "geq=lum=" in g and "s=16x16" in g, "con claves, la opacidad sale de una imagen gris chica (no de una cuenta por cada píxel del video)")
    m = leer(exportar_a(p, "opacidad-claves")["archivo"], [ESQUINA])
    c = [x[0][0] for x in m]
    peor, donde = 0, None
    for k in (30, 37, 44, 45, 50, 55, 60, 65, 70, 74, 75, 80, 89):
        t = k / 30.0
        o = 0.2 if t <= 1.5 else (1.0 if t >= 2.5 else 0.2 + 0.8 * (t - 1.5))
        d = max(abs(c[k][0] - 255 * (1 - o)), abs(c[k][2] - 255 * o))
        if d > peor:
            peor, donde = d, (k, c[k], round(o, 3))
    ok(peor <= 14 and es(c[29], ROJO, 12) and es(c[90], ROJO, 12), "en trece cuadros elegidos el color es el de la opacidad de ese instante", "mayor diferencia %d de 255 en %s" % (peor, donde))
    ok(abs(p.valor_animado(cid, CAPA, "opacidad", 2.0) - 0.6) < 1e-6, "(y el modelo dice lo mismo: 0,6 a los 2 s)")
    # con una curva suave la cuenta es otra: a mitad de camino vale lo mismo, a un cuarto vale menos
    p.clave_curva(cid, CAPA, "opacidad", 1.5, "suave")
    m = leer(exportar_a(p, "opacidad-curva")["archivo"], [ESQUINA])
    c = [x[0][0] for x in m]
    esperado = {k: p.valor_animado(cid, CAPA, "opacidad", k / 30.0) for k in (52, 60, 68)}
    ok(all(abs(c[k][2] - 255 * o) <= 14 for k, o in esperado.items()) and esperado[52] < 0.2 + 0.8 * (52 / 30.0 - 1.5) - 0.05,
       "con una curva «suave» sigue a la curva", str({k: (c[k][2], round(255 * o)) for k, o in esperado.items()}))


def parte_claves_de_lugar(F):
    print("=== 5. el recuadro que se mueve y que cambia de tamaño ===")
    p, fid, tiempos = proyecto(F["rojo"])
    azul = sumar(p, F["azul"])
    r = p.poner_encima(azul, 1.0)
    p.recortar_borde(r["grupo"], "fin", 4.0)                 # de 1 a 4
    cid = r["clip"]
    p.capa_cambiar(cid, {"modo": "recuadro", "posicion": "libre", "tamano": 25, "x": 0.0, "y": 0.0})
    p.clave_poner(cid, CAPA, "x", 1.5, 0.0)
    p.clave_poner(cid, CAPA, "x", 3.5, 100.0)
    p.clave_poner(cid, CAPA, "y", 1.5, 0.0)
    p.clave_poner(cid, CAPA, "y", 3.5, 50.0)
    res = exportar_a(p, "mueve")
    c = av.open(res["archivo"])
    imagenes = {i: f.to_image() for i, f in enumerate(c.decode(c.streams.video[0])) if i in (31, 45, 60, 75, 90, 105, 119, 29, 121)}
    c.close()
    mal = []
    for k in (31, 45, 60, 75, 90, 105, 119):
        t = k / 30.0
        u = min(1.0, max(0.0, (t - 1.5) / 2.0))
        x0, y0 = (W - 160) * u, (H - 90) * 0.5 * u
        img = imagenes[k]
        en = [img.getpixel((int(x0 + dx), int(y0 + dy))) for dx, dy in ((8, 8), (152, 8), (8, 82), (152, 82))]
        fu = [img.getpixel(q) for q in ((int(x0) - 8, int(y0) + 45), (int(x0) + 168, int(y0) + 45), (int(x0) + 80, int(y0) + 98)) if 0 <= q[0] < W and 0 <= q[1] < H]
        if not (all(es(q, AZUL) for q in en) and all(es(q, ROJO) for q in fu)):
            mal.append("cuadro %d: esperado en (%d, %d); adentro %s afuera %s" % (k, x0, y0, en, fu))
    ok(not mal, "en siete cuadros el recuadro está donde dicen las claves de ese instante (de una esquina al borde derecho, bajando)", "; ".join(mal[:2]))
    ok(es(imagenes[29].getpixel((20, 20)), ROJO) and es(imagenes[121].getpixel((600, 100)), ROJO), "y antes y después del clip no está")
    ok(plan_de(p).grafo().count("overlay=") == 1, "(un clip con claves es una isla él solo: un overlay)")
    # el tamaño con claves: del 20 % al 60 % en dos segundos, anclado arriba a la izquierda
    p.claves_borrar(cid, CAPA)
    p.capa_cambiar(cid, {"posicion": "arriba_izquierda", "margen": 0})
    p.clave_poner(cid, CAPA, "tamano", 1.5, 20)
    p.clave_poner(cid, CAPA, "tamano", 3.5, 60)
    g = plan_de(p).grafo()
    ok("eval=frame" in g and "scale=384:216" in g, "el clip se arma al tamaño más grande que toma (60 %: 384 x 216) y se achica cuadro por cuadro")
    res = exportar_a(p, "agranda")
    c = av.open(res["archivo"])
    imagenes = {i: f.to_image() for i, f in enumerate(c.decode(c.streams.video[0])) if i in (31, 45, 60, 75, 90, 105, 119)}
    c.close()
    mal = []
    for k in (31, 45, 60, 75, 90, 105, 119):
        t = k / 30.0
        tam = 20 + 40 * min(1.0, max(0.0, (t - 1.5) / 2.0))
        w = int(W * tam / 200.0) * 2
        h = w * 9 / 16.0
        img = imagenes[k]
        en = [img.getpixel((int(w - 8), 6)), img.getpixel((6, int(h - 8)))]
        fu = [img.getpixel((int(w + 10), 6)), img.getpixel((6, int(h + 10)))]
        if not (all(es(q, AZUL) for q in en) and all(es(q, ROJO) for q in fu)):
            mal.append("cuadro %d: esperado %d x %d; adentro %s afuera %s" % (k, w, h, en, fu))
    ok(not mal, "en siete cuadros el recuadro mide lo que dicen las claves de ese instante (128 a 384 de ancho)", "; ".join(mal[:2]))
    # si se lo vuelve a pantalla completa, las claves de lugar y de tamaño quedan guardadas pero no cuentan
    p.capa_cambiar(cid, {"modo": "completa"})
    g = plan_de(p).grafo()
    m = leer(exportar_a(p, "completa-con-claves")["archivo"], [ESQUINA, (10, 10)])
    ok("eval=frame" not in g and all(es(x[0][0], AZUL) and es(x[0][1], AZUL) for x in m[30:120]), "a pantalla completa, las claves de tamaño que tenía no cuentan")


def parte_pegado(F):
    print("=== 5b. el recuadro pegado a un objeto del video de abajo ===")
    p, fid, tiempos = proyecto(F["rojo"])
    # un «objeto» que cruza la imagen en diagonal entre los 1,5 s y los 4,5 s del video de abajo (lo que mediría el seguimiento:
    # una caja cada 0,1 s, en fracciones de la imagen). Su centro va de (0,2; 0,25) a (0,8; 0,7)
    recorrido = []
    for i in range(31):
        u = i / 30.0
        cx, cy = 0.2 + 0.6 * u, 0.25 + 0.45 * u
        recorrido.append([round(1.5 + 0.1 * i, 4), round(cx - 0.05, 4), round(cy - 0.05, 4), round(cx + 0.05, 4), round(cy + 0.05, 4)])
    oid = p.objeto_poner(fid, {"s": 1.5, "puntos": [[0.2, 0.25, True]]}, recorrido, 10, "El objeto")
    azul = sumar(p, F["azul"])
    r = p.poner_encima(azul, 1.0)
    p.recortar_borde(r["grupo"], "fin", 5.0)                 # de 1 a 5: el objeto aparece medio segundo después y se va medio segundo antes
    p.capa_cambiar(r["clip"], {"tamano": 20})
    n = p.objeto_pegar_capa(r["clip"], oid, 16 / 9.0, 16 / 9.0)
    ok(n == 31, "(una clave de lugar por cada muestra del objeto)", str(n))
    res = exportar_a(p, "pegado")
    cont = av.open(res["archivo"])
    quiero = (50, 60, 75, 90, 105, 120, 130)
    imagenes = {i: f.to_image() for i, f in enumerate(cont.decode(cont.streams.video[0])) if i in quiero}
    cont.close()
    mal = []
    for k in quiero:
        u = min(1.0, max(0.0, (k / 30.0 - 1.5) / 3.0))
        cx, cy = (0.2 + 0.6 * u) * W, (0.25 + 0.45 * u) * H        # el centro del objeto en ese cuadro, en píxeles
        img = imagenes[k]
        en = [img.getpixel((int(cx + dx), int(cy + dy))) for dx, dy in ((0, -25), (-50, 20), (50, 20), (-55, -28), (55, 28))]      # adentro de un recuadro de 128 x 72 centrado ahí
        fu = [img.getpixel(q) for q in ((int(cx - 78), int(cy)), (int(cx + 78), int(cy)), (int(cx), int(cy - 50)), (int(cx), int(cy + 50))) if 0 <= q[0] < W and 0 <= q[1] < H]
        if not (all(es(q, AZUL) for q in en) and all(es(q, ROJO) for q in fu)):
            mal.append("cuadro %d: el objeto está en (%d, %d); adentro %s, afuera %s" % (k, cx, cy, en, fu))
    ok(not mal, "en siete cuadros el recuadro (128 x 72) está centrado sobre el objeto, midiendo el archivo exportado", "; ".join(mal[:2]))


def parte_islas(F):
    print("=== 6. islas: los clips de arriba que se tocan van con un solo overlay ===")
    p, fid, tiempos = proyecto(F["base"])
    azul, verde = sumar(p, F["azul25"]), sumar(p, F["verde"])
    a = p.poner_encima(azul, 2.0)
    p.recortar_borde(a["grupo"], "fin", 3.5)                 # azul de 2 a 3,5
    b = p.poner_encima(verde, 3.5)
    p.recortar_borde(b["grupo"], "fin", 5.0)                 # verde de 3,5 a 5, pegado
    for r in (a, b):
        p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 3})
    ok(a["pista"] == b["pista"] == "V2", "(los dos en V2, pegados)")
    plan = plan_de(p)
    g = plan.grafo()
    ok(g.count("overlay=") == 1 and "concat=n=2:v=1:a=0,setpts=PTS-STARTPTS+round(60/" in g, "dos clips pegados en el mismo lugar: una isla, un overlay")
    caja = caja_esperada(40)
    m = leer(exportar_a(p, "isla")["archivo"], [(caja[0] + 20, caja[1] + 20)], [TODA, caja])
    c = [x[0][0] for x in m]
    ok(tramos(c, lambda q: es(q, AZUL)) == [(60, 105)] and tramos(c, lambda q: es(q, VERDE)) == [(105, 150)],
       "cada uno en sus cuadros exactos: azul del 60 al 104, verde del 105 al 149", "%s %s" % (tramos(c, lambda q: es(q, AZUL)), tramos(c, lambda q: es(q, VERDE))))
    ok(all(x[1][0] == i for i, x in enumerate(m)) and len(m) == 300, "y la principal, que se ve entera alrededor del recuadro, no se corrió ni un cuadro")
    ok(m[105][1][1] == 0 and abs(m[149][1][1] - 44) <= 1, "el segundo clip de la isla empieza por su primer cuadro", "%s %s" % (m[105][1][1], m[149][1][1]))
    # si el lugar es distinto, son dos islas
    p.capa_cambiar(b["clip"], {"posicion": "abajo_derecha"})
    ok(plan_de(p).grafo().count("overlay=") == 2, "con otro lugar, dos islas (dos overlay)")
    p.capa_cambiar(b["clip"], {"posicion": "arriba_izquierda"})

    print("=== 6b. como después de «Cortar silencios»: un clip de arriba cortado en pedazos que quedan pegados ===")
    p, fid, tiempos = proyecto(F["base"])
    azul = sumar(p, F["azul25"])
    r = p.poner_encima(azul, 1.0)                            # de 1 a 7
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 3})
    for a, b in ((6.0, 6.5), (4.2, 5.0), (2.5, 3.1), (1.3, 1.6)):     # de atrás para adelante: se sacan cuatro tramos
        p.borrar_rango(a, b)
    v2 = [c for x in p.pistas if x["id"] == "V2" for c in x["clips"]]
    ok(len(v2) == 5 and not p.validar(), "(el clip de arriba quedó en cinco pedazos pegados)", str([(c["inicio"], round(p.fin(c), 3)) for c in v2]))
    plan = plan_de(p)
    g = plan.grafo()
    ok(g.count("overlay=") == 1 and "concat=n=5:v=1:a=0,setpts=" in g, "los cinco pedazos son UNA isla: un solo overlay")
    res = exportar_a(p, "silencios")
    m = leer(res["archivo"], [(caja[0] + 20, caja[1] + 20)], [TODA, caja])
    esperado = esperados(p, tiempos)
    ok([x[1][0] for x in m] == esperado, "la principal sale con los cuadros que dice el proyecto, uno por uno (%d)" % len(esperado), "%d cuadros" % len(m))
    mal = []
    for i, x in enumerate(m):
        t = i / 30.0
        c = next((c for c in v2 if cuadro(round(c["inicio"], 6)) <= i < cuadro(round(p.fin(c), 6))), None)
        if (c is not None) != es(x[0][0], AZUL):
            mal.append("cuadro %d: %s" % (i, "falta el recuadro" if c is not None else "sobra el recuadro"))
        elif c is not None and abs(x[1][1] - p.a_fuente(c, max(t, c["inicio"])) * 25) > 2.05:
            mal.append("cuadro %d: se ve el cuadro %d del clip de arriba y tocaba el %.1f" % (i, x[1][1], p.a_fuente(c, t) * 25))
    ok(not mal, "y en el recuadro se ve, en cada cuadro, el momento del clip de arriba que dice el proyecto (con dos cuadros de margen)", "; ".join(mal[:3]))


def parte_sobrante(F):
    print("=== 7. lo de arriba sigue después del final de la principal ===")
    p, fid, tiempos = proyecto(F["base"])                    # 10 s
    azul = sumar(p, F["azul25"])                             # tono de 1500 Hz
    r = p.poner_encima(azul, 8.8)
    p.recortar_borde(r["grupo"], "fin", 11.8)                # de 8,8 a 11,8: 1,8 s más que la principal
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 3})
    caja = caja_esperada(40)
    plan = plan_de(p)
    ok(abs(plan.duracion - 11.8) < 1e-6 and abs(p.duracion() - 11.8) < 1e-6, "la película dura hasta donde llega lo de arriba (11,8 s)", str(plan.duracion))
    res = exportar_a(p, "sobrante")
    m = leer(res["archivo"], [(caja[0] + 20, caja[1] + 20), ESQUINA], [TODA])
    en, fu = [x[0][0] for x in m], [x[0][1] for x in m]
    ok(len(m) == 354 and tramos(en, lambda c: es(c, AZUL)) == [(264, 354)], "354 cuadros, y el recuadro del 264 hasta el final", "%d %s" % (len(m), tramos(en, lambda c: es(c, AZUL))))
    ok(tramos(fu, lambda c: es(c, NEGRO, 12)) == [(300, 354)] and all(x[1][0] == i for i, x in enumerate(m[:300])),
       "abajo, la principal entera y después negro", str(tramos(fu, lambda c: es(c, NEGRO, 12))))
    v, a, dur = sondear(res["archivo"])
    s = muestras(res["archivo"])
    ok(abs(dur - 11.8) < 0.1 and abs(len(s) / 48000.0 - 11.8) < 0.1, "el archivo dura 11,8 s, también su sonido", "%.2f %.2f" % (dur, len(s) / 48000.0))
    ok(goertzel(s, 10.5, 11.5, 1500) > 50 * goertzel(s, 5.0, 6.0, 1500) and goertzel(s, 10.5, 11.5, 1500) > 1e-4,
       "y en ese tramo se oye el clip de arriba (su tono de 1500 Hz)", "%.2e contra %.2e" % (goertzel(s, 10.5, 11.5, 1500), goertzel(s, 5.0, 6.0, 1500)))
    # la principal vacía: todo negro abajo; el tamaño y los cuadros por segundo salen del clip de arriba
    p.borrar_rango(0.0, 10.0)
    v1 = next(x for x in p.pistas if x["id"] == "V1")
    ok(not v1["clips"] and not p.validar(), "(se borró toda la principal: queda el clip de arriba, que se corrió al principio)")
    plan = plan_de(p)
    ok(plan.fps == "25/1" and (plan.ancho, plan.alto) == (640, 360) and exportar.tamano_de_salida(p) == (640, 360), "sin principal, mandan los cuadros por segundo y el tamaño del clip de arriba", str(plan.fps))
    res = exportar_a(p, "sin-principal")
    m = leer(res["archivo"], [(caja[0] + 20, caja[1] + 20), ESQUINA])
    ok(len(m) == cuadro(1.8, 25) and all(es(x[0][0], AZUL) and es(x[0][1], NEGRO, 12) for x in m), "y se exporta: el recuadro sobre negro", "%d cuadros" % len(m))
    # sin principal y con DOS pistas arriba, manda la de más abajo (V2) aunque en la lista esté después: V3 se creó primero
    p, fid, tiempos = proyecto(F["base"])
    azul, parado = sumar(p, F["azul25"]), sumar(p, F["parado"])      # el parado: 360 x 640, a 30 por segundo
    a = p.poner_encima(azul, 8.5)                            # V2
    b = p.poner_encima(parado, 9.0)                          # se pisa con el azul: va a V3 (de 9 a 13)
    p.eliminar_clip(a["clip"])                               # V2 queda vacía y desaparece
    c = p.poner_encima(azul, 13.5)                           # no pisa a nadie: va a la pista más baja, V2, que se vuelve a crear
    p.borrar_rango(0.0, 10.0)                                # y se borra toda la principal: lo de arriba se corre al principio
    ok(b["pista"] == "V3" and c["pista"] == "V2" and [x["id"] for x in p.pistas if x["tipo"] == "video" and x["clips"]] == ["V3", "V2"] and not p.validar(),
       "(arriba quedaron V3, creada primero, con un video parado, y V2 con uno acostado de 25 por segundo)", str([x["id"] for x in p.pistas]))
    plan = plan_de(p)
    ok(plan.fps == "25/1" and (plan.ancho, plan.alto) == (640, 360) and exportar.tamano_de_salida(p) == (640, 360),
       "el tamaño y los cuadros por segundo son los de la pista de más abajo (V2), no los de la que se creó primero", "%s %dx%d" % (plan.fps, plan.ancho, plan.alto))


def parte_principal(F):
    print("=== 8. la principal con una transición y con otra velocidad, en el reloj común ===")
    p, fid, tiempos = proyecto(F["base"])
    p.borrar_rango(4.0, 6.0)                                 # dos clips: 0-4 y 4-8 (sobra material a los dos lados del corte)
    g2 = p.pista("V1")["clips"][1]["grupo"]
    p.poner_transicion(g2, "disolver", 0.6)
    p.velocidad(g2, 1.5)                                     # el segundo dura 4 / 1,5 = 2,667 s: la película, 6,667 s
    azul = sumar(p, F["azul25"])
    r = p.poner_encima(azul, 3.013)
    p.recortar_borde(r["grupo"], "fin", 5.557)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 3})
    caja = caja_esperada(40)
    dur = p.duracion()
    plan = plan_de(p)
    g = plan.grafo()
    ok("xfade=" in g and g.count("tpad=stop=-1:stop_mode=clone,trim=end_frame=%d" % cuadro(round(dur, 6))) == 1,
       "la cadena de la transición se cuenta entera: %d cuadros" % cuadro(round(dur, 6)))
    res = exportar_a(p, "principal")
    m = leer(res["archivo"], [(caja[0] + 20, caja[1] + 20)], [TODA])
    c = [x[0][0] for x in m]
    ok(len(m) == cuadro(round(dur, 6)), "la película tiene los cuadros que le tocan", "%d de %d" % (len(m), cuadro(round(dur, 6))))
    ok(tramos(c, lambda q: es(q, AZUL)) == [(cuadro("3.013"), cuadro("5.557"))], "el clip de arriba entra y sale en su cuadro (90 a 166)", str(tramos(c, lambda q: es(q, AZUL))))
    ok(all(m[i][1][0] == i for i in range(0, 100)) and abs(m[len(m) - 1][1][0] - 299) <= 2, "y la principal empieza y termina donde tiene que", "%s ... %s" % (m[5][1][0], m[-1][1][0]))


    print("=== 8b. la principal en pedazos que no son múltiplos del cuadro de salida (30 por segundo exportado a 25) ===")
    # diez pedazos de 0,3 s (9 cuadros de 30: siete y medio de 25) y un resto largo. Si cada pedazo saliera con «los cuadros que
    # le den», el error de cada uno se sumaría y lo de abajo quedaría corrido de lo de arriba y del sonido
    p, fid, tiempos = proyecto(F["base"])
    for i in range(10, 0, -1):
        p.borrar_rango(0.3 + (i - 1) * 0.5, 0.5 + (i - 1) * 0.5)
    v1 = p.pista("V1")["clips"]
    ok(len(v1) == 11 and abs(p.duracion() - 8.0) < 1e-6, "(once clips en la principal: diez de 0,3 s y uno de 5 s)", "%d clips, %.3f s" % (len(v1), p.duracion()))
    p.poner_transicion(v1[4]["grupo"], "disolver", 0.2)      # y una transición en el medio: una cadena
    azul = sumar(p, F["azul25"])
    r = p.poner_encima(azul, 1.0)
    p.recortar_borde(r["grupo"], "fin", 2.5)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 3})
    d = os.path.join(TMP, "salida-pedazos")
    res = exportar.exportar(p, d, "pedazos", fps="25")
    m = leer(res["archivo"], [(caja[0] + 20, caja[1] + 20)], [TODA])
    ok(len(m) == 200, "a 25 por segundo la película tiene sus 200 cuadros", str(len(m)))
    ok(tramos([x[0][0] for x in m], lambda q: es(q, AZUL)) == [(25, 63)], "el clip de arriba entra en el cuadro 25 y sale en el 63 (2,5 s x 25 = 62,5)", str(tramos([x[0][0] for x in m], lambda q: es(q, AZUL))))
    corridos = []
    for j, x in enumerate(m):
        t = j / 25.0
        c = p.clip_en("V1", t)
        if c is None or abs(t - c["inicio"]) < 0.11 and c.get("transicion"):      # en la transición se ven dos cuadros mezclados
            continue
        toca = p.a_fuente(c, t) * 30
        if abs(x[1][0] - toca) > 1.6:
            corridos.append("cuadro %d: se ve el %d de la principal y tocaba el %.1f" % (j, x[1][0], toca))
    ok(not corridos, "y en cada cuadro se ve el momento de la principal que dice el proyecto: no se va corriendo", "%d corridos; %s" % (len(corridos), "; ".join(corridos[:2])))
    s = muestras(res["archivo"])
    ok(abs(len(s) / 48000.0 - 8.0) < 0.06, "el sonido dura lo mismo que la imagen", "%.3f s" % (len(s) / 48000.0))


def parte_velocidad(F):
    print("=== 9. un clip de arriba más rápido y al revés; sus efectos ===")
    p, fid, tiempos = proyecto(F["base"])
    azul = sumar(p, F["azul25"])
    r = p.poner_encima(azul, 1.0)
    p.recortar_borde(r["grupo"], "fin", 5.0)                 # 4 s del archivo
    p.velocidad(r["grupo"], 2.0)                             # en 2 s: de 1 a 3
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 3})
    caja = caja_esperada(40)
    m = leer(exportar_a(p, "rapido")["archivo"], [(caja[0] + 20, caja[1] + 20)], [TODA, caja])
    c = [x[0][0] for x in m]
    cod = [x[1][1] for x in m[30:90]]
    ok(tramos(c, lambda q: es(q, AZUL)) == [(30, 90)] and all(abs(n - i * 50 / 30.0) <= 2.05 for i, n in enumerate(cod)) and cod[-1] >= 96,
       "al doble: dura la mitad y pasa el doble de cuadros (llega al 98)", "%s ... %s" % (cod[:5], cod[-3:]))
    p.reversa(r["grupo"])
    m = leer(exportar_a(p, "reversa")["archivo"], [(caja[0] + 20, caja[1] + 20)], [TODA, caja])
    cod = [x[1][1] for x in m[30:90]]
    ok(cod == sorted(cod, reverse=True) and cod[0] >= 96 and cod[-1] <= 3 and all(x[1][0] == i for i, x in enumerate(m)),
       "al revés: empieza por el final y termina en el principio; la principal, igual que siempre", "%s ... %s" % (cod[:4], cod[-4:]))
    # las claves del lugar siguen al cuadro del archivo: al revés, el movimiento también va al revés
    p.capa_cambiar(r["clip"], {"posicion": "libre", "tamano": 25, "x": 0.0, "y": 0.0})
    p.reversa(r["grupo"], False)
    p.clave_poner(r["clip"], CAPA, "x", 1.0, 0.0)            # al doble de velocidad: en 1 s de película pasan 2 s del archivo
    p.clave_poner(r["clip"], CAPA, "x", 3.0, 100.0)
    ida = leer(exportar_a(p, "claves-ida")["archivo"], [(30, 45), (610, 45)])
    p.reversa(r["grupo"])
    vuelta = leer(exportar_a(p, "claves-vuelta")["archivo"], [(30, 45), (610, 45)])
    ok(es(ida[32][0][0], AZUL) and es(ida[87][0][1], AZUL) and es(vuelta[32][0][1], AZUL) and es(vuelta[87][0][0], AZUL),
       "con claves de lugar: para adelante va de izquierda a derecha, y al revés, de derecha a izquierda", "%s %s / %s %s" % (ida[32][0], ida[87][0], vuelta[32][0], vuelta[87][0]))

    print("=== 9b. los efectos de un clip en un recuadro trabajan al tamaño del recuadro ===")
    p, fid, tiempos = proyecto(F["rojo"])
    azul = sumar(p, F["azul"])
    r = p.poner_encima(azul, 1.0)
    p.recortar_borde(r["grupo"], "fin", 2.0)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "abajo_derecha", "tamano": 50, "margen": 0})
    logo = os.path.join(TMP, "logo.png")
    Image.new("RGBA", (200, 100), (255, 255, 0, 255)).save(logo)
    p.agregar_efecto(r["clip"], "superponer", {"archivo": logo, "posicion": "arriba_izquierda", "tamano": 50, "margen": 0, "opacidad": 1.0})
    trabajo = tempfile.mkdtemp(prefix="prueba-pistas-exportar-plan-")
    try:
        g = plan_de(p, trabajo=trabajo).grafo()
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
    ok("scale=160:-2" in g, "el logo de un clip al 50 % mide la mitad DEL RECUADRO (160 de ancho), no de la imagen")
    m = leer(exportar_a(p, "efecto")["archivo"], [(320 + 20, 180 + 20), (320 + 140, 180 + 60), (320 + 180, 180 + 40), (320 + 80, 180 + 100), (300, 170)])
    q = m[45][0]
    ok(es(q[0], AMARILLO) and es(q[1], AMARILLO) and es(q[2], AZUL) and es(q[3], AZUL) and es(q[4], ROJO),
       "y va en la esquina del recuadro: amarillo donde está el logo, azul en el resto del recuadro, rojo afuera", str(q))


def parte_resto(F):
    print("=== 10. el sonido, los subtítulos quemados, el GIF, la vista previa y los medidores ===")
    p, fid, tiempos = proyecto(F["base"])                    # tono que sube de 400 a 850 Hz
    azul = sumar(p, F["azul25"])                             # 1500 Hz
    r = p.poner_encima(azul, 2.0)
    p.recortar_borde(r["grupo"], "fin", 4.0)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 40, "margen": 3})
    caja = caja_esperada(40)
    dentro = (caja[0] + 20, caja[1] + 20)
    res = exportar_a(p, "sonido")
    s = muestras(res["archivo"])
    con, sin = goertzel(s, 2.3, 3.7, 1500), max(goertzel(s, 0.3, 1.7, 1500), goertzel(s, 4.5, 6.0, 1500))
    ok(con > 1e-4 and con > 100 * sin, "el sonido del clip de arriba se oye mientras está y no antes ni después", "%.2e contra %.2e" % (con, sin))
    ok(goertzel(s, 2.3, 2.7, 500) > 1e-4, "junto con el de la principal (500 Hz a los 2 s)", "%.2e" % goertzel(s, 2.3, 2.7, 500))
    # subtítulos quemados: van ENCIMA de todo
    p.capa_cambiar(r["clip"], {"modo": "completa"})
    p.subtitulos_poner([{"inicio": 2.2, "fin": 3.6, "texto": "ENCIMA DE TODO"}])
    res = exportar_a(p, "subtitulos", subtitulos={"quemar": True})
    c = av.open(res["archivo"])
    imagenes = {i: f.to_image() for i, f in enumerate(c.decode(c.streams.video[0])) if i in (50, 90, 115)}
    c.close()

    def blancos(img):
        datos = img.crop((80, 250, 560, 350)).convert("RGB").tobytes()
        return sum(1 for i in range(0, len(datos), 3) if min(datos[i:i + 3]) > 200)

    ok(blancos(imagenes[90]) > 300 and blancos(imagenes[50]) < 30 and blancos(imagenes[115]) < 30 and es(imagenes[90].getpixel((30, 30)), AZUL),
       "los subtítulos quemados se ven sobre el clip de arriba, y solo mientras dura la frase", "%d %d %d" % (blancos(imagenes[50]), blancos(imagenes[90]), blancos(imagenes[115])))
    p.subtitulos_borrar()
    p.capa_cambiar(r["clip"], {"modo": "recuadro"})
    # GIF
    res = exportar_a(p, "gif", perfil="gif", gif={"ancho": 320, "fps": 10})
    with Image.open(res["archivo"]) as im:
        n = getattr(im, "n_frames", 1)
        im.seek(30)
        en = im.convert("RGB").getpixel((dentro[0] // 2, dentro[1] // 2))
        im.seek(10)
        antes = im.convert("RGB").getpixel((dentro[0] // 2, dentro[1] // 2))
    ok(n == 100 and es(en, AZUL, 60) and not es(antes, AZUL, 60), "el GIF: 100 cuadros, con el recuadro donde y cuando tiene que estar", "%d %s %s" % (n, en, antes))
    # la vista previa corta: la muestra de unos segundos desde el cursor
    copia, referencia, desde, hasta = previa.recortar(p, 3.0)
    d = os.path.join(TMP, "salida-previa")
    res = exportar.exportar(copia, d, "previa", "original", "recortar", subtitulos={"quemar": False}, calidad="liviana", previa={"referencia": referencia, "alto": 540})
    m = leer(res["archivo"], [dentro], [TODA])
    k0 = round(desde * 30)
    ok(abs(len(m) - round((hasta - desde) * 30)) <= round(desde * 30) + 2 and len(m) >= 150, "la vista previa desde los 3 s tiene sus 5 segundos", "%d cuadros, de %.3f a %.3f" % (len(m), desde, hasta))
    c = [x[0][0] for x in m]
    ok(tramos(c, lambda q: es(q, AZUL)) == [(0, k0 + 30)] and m[k0][1][0] == 90 and m[k0 + 60][1][0] == 150,
       "y muestra lo mismo que la exportación: el recuadro hasta los 4 s y la principal en su cuadro", "%s, cuadro %d" % (tramos(c, lambda q: es(q, AZUL)), m[k0][1][0]))
    # la muestra de un tramo donde no hay nada arriba, y la de la cola negra
    copia, referencia, desde, hasta = previa.recortar(p, 6.0)
    res = exportar.exportar(copia, d, "previa2", "original", "recortar", calidad="liviana", previa={"referencia": referencia, "alto": 540})
    m = leer(res["archivo"], [dentro], [TODA])
    ok(len(m) >= 119 and not tramos([x[0][0] for x in m], lambda q: es(q, AZUL)) and m[round(desde * 30)][1][0] == 180, "la muestra de un tramo sin nada arriba es la principal sola", str(len(m)))
    p.mover_clip(r["clip"], 13.0)                            # el clip de arriba, lejos: de 13 a 15. Entre 10 y 13 no hay nada: negro
    copia, referencia, desde, hasta = previa.recortar(p, 10.5)
    res = exportar.exportar(copia, d, "previa3", "original", "recortar", calidad="liviana", previa={"referencia": referencia, "alto": 540})
    m = leer(res["archivo"], [dentro, ESQUINA])
    ok(len(m) >= 60 and all(es(x[0][1], NEGRO, 12) for x in m[:60]), "la muestra del tramo negro entre el final de la principal y un clip de arriba que está más adelante, también sale",
       "%d cuadros" % len(m))
    # y si el clip de arriba está tan lejos que en la muestra no entra NINGÚN clip (de 20 a 22: la muestra va de 10,5 a 15,5),
    # la muestra igual sale, toda negra y con su largo: por eso la copia lleva anotado cuánto dura
    p.mover_clip(r["clip"], 20.0)
    copia, referencia, desde, hasta = previa.recortar(p, 10.5)
    sin_clips = not any(x["clips"] for x in copia.pistas if x["tipo"] == "video")
    res = exportar.exportar(copia, d, "previa4", "original", "recortar", calidad="liviana", previa={"referencia": referencia, "alto": 540})
    m = leer(res["archivo"], [dentro, ESQUINA])
    ok(sin_clips and abs(len(m) - 150) <= 2 and all(es(x[0][0], NEGRO, 12) and es(x[0][1], NEGRO, 12) for x in m),
       "la muestra de un tramo donde no hay ningún clip (todo negro, lejos de lo que sigue) sale con sus 5 segundos", "%d cuadros, sin clips: %s" % (len(m), sin_clips))
    p.mover_clip(r["clip"], 2.0)
    # los medidores miden lo que se ve: la imagen compuesta
    png = medidores.medir(p, 3.0, "cuadro")
    with Image.open(io.BytesIO(png)) as im:
        en, fu = im.convert("RGB").getpixel(dentro), im.convert("RGB").getpixel(ESQUINA)
    ok(es(en, AZUL) and es(fu, ROJO), "el cuadro que toman los medidores es el compuesto: con el recuadro", "%s %s" % (en, fu))


def parte_pantalla_verde(F):
    print("=== 11. pantalla verde sobre el video de abajo ===")
    CENTRO, RINCON, IZQ, DER = (320, 130), (40, 40), (160, 180), (480, 180)
    p, fid, tiempos = proyecto(F["rojo"])
    medio = sumar(p, F["verde_medio"])                       # fondo verde con un cuadrado magenta en el medio
    r = p.poner_encima(medio, 1.0)
    p.recortar_borde(r["grupo"], "fin", 3.0)                 # de 1 a 3: cuadros 30 a 89
    cid = r["clip"]
    ok(version_de(p.pistas) == 4, "(con un video encima es versión 4)")
    eid = p.agregar_efecto(cid, "quitar_fondo", {"fondo": "transparente"})
    g = plan_de(p).grafo()
    ok("chromakey=" in g and "color=c=black" not in g and g.count("overlay=") == 1, "con «El video de abajo» atrás no se arma ningún fondo: la imagen sale con transparencia y se compone")
    m = leer(exportar_a(p, "verde")["archivo"], [CENTRO, RINCON, (600, 320)])
    ok(all(es(x[0][0], MAGENTA) and es(x[0][1], ROJO) and es(x[0][2], ROJO) for x in m[30:90]) and es(m[29][0][0], ROJO) and es(m[90][0][0], ROJO),
       "donde estaba el verde se ve el video de abajo, y el cuadrado sigue ahí, en todos los cuadros del clip", "%s %s" % (m[45][0], m[29][0][0]))
    # con otros efectos DESPUÉS de quitar el fondo: los que solo cambian el color (uno de ellos, reducir ruido, usa un filtro que
    # no entiende la transparencia), y los que mueven la imagen
    p.agregar_efecto(cid, "color_basico", {"saturacion": 0.0})
    p.agregar_efecto(cid, "reducir_ruido_imagen", {})
    g = plan_de(p).grafo()
    ok(g.count("alphaextract") == 1 and g.count("alphamerge") == 1 and "eq=" in g and "hqdn3d" in g, "a los efectos de color seguidos se les aparta la transparencia una sola vez y se les repone después")
    m = leer(exportar_a(p, "verde-color")["archivo"], [CENTRO, RINCON])
    q = m[45][0]
    ok(es(q[1], ROJO) and abs(q[0][0] - q[0][2]) < 25 and abs(q[0][0] - q[0][1]) < 25 and not es(q[0], ROJO, 60),
       "sin saturación y con reducción de ruido: el cuadrado queda gris y alrededor se sigue viendo el video de abajo (no vuelve el verde)", str(q))
    p2, fid2, _ = proyecto(F["rojo"])
    izq = sumar(p2, F["verde_izq"])                          # el cuadrado, a la izquierda
    r2 = p2.poner_encima(izq, 1.0)
    p2.recortar_borde(r2["grupo"], "fin", 3.0)
    p2.agregar_efecto(r2["clip"], "quitar_fondo", {"fondo": "transparente"})
    p2.agregar_efecto(r2["clip"], "voltear", {"horizontal": True})
    m = leer(exportar_a(p2, "verde-volteado")["archivo"], [IZQ, DER])
    ok(es(m[45][0][0], ROJO) and es(m[45][0][1], MAGENTA), "volteado después de quitar el fondo: el cuadrado pasa al otro lado, y su transparencia con él", str(m[45][0]))
    # todos los efectos simples que mueven la imagen o dibujan sobre ella, juntos: alrededor tiene que seguir viéndose lo de abajo
    simples = {k for k, d in efectos.EFECTOS.items() if d["categoria"] == "video" and efectos.etapa(k) == "despues" and not efectos.es_complejo(k)}
    mueven = {"voltear", "estabilizar", "lente", "enderezar", "texto", "zoom_lento"}
    ok(simples == set(efectos.SOLO_COLOR) | mueven and not set(efectos.SOLO_COLOR) & mueven,
       "cada efecto simple está anotado: o solo cambia el color, o mueve la imagen (uno nuevo hay que anotarlo en efectos.SOLO_COLOR o acá)", str(sorted(simples - set(efectos.SOLO_COLOR) - mueven)))
    p3, fid3, _ = proyecto(F["rojo"])
    r3 = p3.poner_encima(sumar(p3, F["verde_medio"]), 1.0)
    p3.recortar_borde(r3["grupo"], "fin", 3.0)
    p3.agregar_efecto(r3["clip"], "quitar_fondo", {"fondo": "transparente"})
    p3.agregar_efecto(r3["clip"], "lente", {"k1": -0.1})
    p3.agregar_efecto(r3["clip"], "enderezar", {"angulo": 3.0})
    p3.agregar_efecto(r3["clip"], "zoom_lento", {"zoom": 1.2})
    p3.agregar_efecto(r3["clip"], "texto", {"texto": "ARRIBA", "posicion": "abajo_centro"})
    if capacidades.tiene_filtro("vidstabtransform") and capacidades.tiene_filtro("vidstabdetect"):
        p3.agregar_efecto(r3["clip"], "estabilizar", {})
    else:
        print("  SALTEADA estabilizar un clip con transparencia: a este FFmpeg le falta vid.stab")
    m = leer(exportar_a(p3, "verde-mueven")["archivo"], [CENTRO, (30, 100), (610, 100)])
    q = m[60][0]
    ok(es(q[0], MAGENTA) and es(q[1], ROJO) and es(q[2], ROJO) and len(m) == 180,
       "corregir la lente, enderezar, zoom lento, texto y estabilizar llevan la transparencia: a los costados se sigue viendo el video de abajo", str(q))
    # la opacidad con claves se SUMA a la transparencia propia (no la reemplaza)
    for e in list(p.pista("V2")["clips"][0]["efectos"]):
        if e["id"] != eid:
            p.quitar_efecto(cid, e["id"])
    p.clave_poner(cid, CAPA, "opacidad", 1.5, 0.5)
    g = plan_de(p).grafo()
    ok("blend=all_mode=multiply" in g and g.count("alphamerge") == 1, "con claves de opacidad, las dos transparencias se multiplican")
    m = leer(exportar_a(p, "verde-opacidad")["archivo"], [CENTRO, RINCON])
    q = m[60][0]
    ok(es(q[0], (255, 0, 127), 16) and es(q[1], ROJO, 12), "al 50 %: el cuadrado, mitad y mitad con lo de abajo; alrededor, lo de abajo entero", str(q))
    p.claves_borrar(cid, CAPA)
    p.capa_cambiar(cid, {"opacidad": 0.5})
    m = leer(exportar_a(p, "verde-opacidad-fija")["archivo"], [CENTRO, RINCON])
    q = m[60][0]
    ok(es(q[0], (255, 0, 127), 16) and es(q[1], ROJO, 12), "y lo mismo con la opacidad fija", str(q))
    p.capa_cambiar(cid, {"opacidad": 1.0, "modo": "recuadro", "posicion": "abajo_derecha", "tamano": 50, "margen": 0})
    m = leer(exportar_a(p, "verde-recuadro")["archivo"], [(320 + 160, 180 + 65), (320 + 20, 180 + 20), (100, 100)])
    q = m[60][0]
    ok(es(q[0], MAGENTA) and es(q[1], ROJO) and es(q[2], ROJO), "en un recuadro: el cuadrado, a la mitad de tamaño, y a su alrededor el video de abajo", str(q))
    # dos colores quitados, uno después del otro: lo que sacó el primero no vuelve
    p4, fid4, _ = proyecto(F["rojo"])
    r4 = p4.poner_encima(sumar(p4, F["verde_azul"]), 1.0)    # mitad izquierda verde, mitad derecha azul, cuadrado magenta al medio
    p4.recortar_borde(r4["grupo"], "fin", 3.0)
    p4.agregar_efecto(r4["clip"], "quitar_fondo", {"fondo": "transparente", "color": "verde"})
    p4.agregar_efecto(r4["clip"], "quitar_fondo", {"fondo": "transparente", "color": "azul"})
    m = leer(exportar_a(p4, "verde-y-azul")["archivo"], [CENTRO, (60, 60), (580, 60)])
    q = m[60][0]
    ok(es(q[0], MAGENTA) and es(q[1], ROJO) and es(q[2], ROJO), "quitar el verde y después el azul: se van los dos", str(q))
    # en un clip de la pista PRINCIPAL no hay nada abajo: queda negro. Y el proyecto, versión 4 (la opción no existía)
    p5, fid5, _ = proyecto(F["verde_medio"])
    c5 = p5.pista("V1")["clips"][0]["id"]
    ok(version_de(p5.pistas) == 1, "(una pantalla verde sola es versión 1)")
    p5.agregar_efecto(c5, "quitar_fondo", {"fondo": "negro"})
    ok(version_de(p5.pistas) == 1, "(con fondo negro, también)")
    p5.cambiar_efecto(c5, p5.pista("V1")["clips"][0]["efectos"][0]["id"], {"fondo": "transparente"})
    ok(version_de(p5.pistas) == 4 and p5.a_dict()["version"] == 4 and not p5.validar(), "un proyecto que usa «El video de abajo» se guarda como versión 4, aunque tenga una sola pista")
    m = leer(exportar_a(p5, "verde-principal")["archivo"], [CENTRO, RINCON])
    ok(es(m[45][0][0], MAGENTA) and es(m[45][0][1], NEGRO, 14) and len(m) == 120, "y en la pista principal, donde estaba el verde queda negro", str(m[45][0]))


def pantalla(nombre, fondo, cuadrado_x=220):
    """Un video de 4 s para probar la pantalla verde: un fondo liso (o dos mitades) con un cuadrado magenta de 200 x 200."""
    ruta = os.path.join(TMP, nombre)
    if fondo == "mitades":
        base = "color=c=0x00FF00:s=%dx%d:r=30:d=4,drawbox=x=%d:y=0:w=%d:h=%d:color=0x0000FF:t=fill" % (W, H, W // 2, W // 2, H)
    else:
        base = "color=c=%s:s=%dx%d:r=30:d=4" % (fondo, W, H)
    ffmpeg("-f", "lavfi", "-i", base + ",drawbox=x=%d:y=80:w=200:h=200:color=magenta:t=fill,format=yuv420p" % cuadrado_x,
           "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-an", ruta)
    return ruta


def main():
    try:
        F = {"base": crear("base.mp4", "red", 10, tono="sube"),
             "rojo": crear("rojo.mp4", "red", 6, tono=700),
             "azul25": crear("azul25.mp4", "blue", 6, fps="25", tono=1500),
             "azul": crear("azul.mp4", "blue", 6),
             "verde": crear("verde.mp4", "lime", 5, fps="30000/1001"),
             "parado": crear("parado.mp4", "yellow", 4, w=360, h=640),
             "verde_medio": pantalla("verde-medio.mp4", "0x00FF00"), "verde_izq": pantalla("verde-izq.mp4", "0x00FF00", 60),
             "verde_azul": pantalla("verde-azul.mp4", "mitades")}
        parte_reloj(F)
        parte_recuadro(F)
        parte_orden(F)
        parte_transparencia(F)
        parte_claves_de_lugar(F)
        parte_pegado(F)
        parte_islas(F)
        parte_sobrante(F)
        parte_principal(F)
        parte_velocidad(F)
        parte_resto(F)
        parte_pantalla_verde(F)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print()
    print("TODO BIEN" if not fallos else "FALLARON %d:\n  - " % len(fallos) + "\n  - ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
