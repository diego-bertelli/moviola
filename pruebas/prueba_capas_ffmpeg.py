# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Lo que las pistas de video de arriba (Moviola 2.0) le van a pedir a FFmpeg, probado SIN Moviola.

Uso:  python -I -X utf8 pruebas/prueba_capas_ffmpeg.py

No usa el modelo ni el exportador: arma a mano los grafos que el exportador va a armar y mira, cuadro por cuadro, de qué color
queda un punto de la imagen. Sirve para saber, ANTES de escribir el exportador, que el FFmpeg de cada sistema se porta igual
(el diseño se probó con el 6.1.1 de Linux; el de Windows es otro). Lo único que toma de Moviola es dónde está FFmpeg.

Lo que comprueba (son las secciones 3 y 5 del diseño de varias pistas de video):
  1. Islas: los clips de arriba que se tocan se pegan con concat y la isla va encima con UN overlay, corrida un número ENTERO de
     cuadros. Tiene que entrar y salir en el cuadro exacto con cualquier combinación de cuadros por segundo.
  2. El reloj común: una pieza que ocupa de `a` a `b` sale con round(b*fps) - round(a*fps) cuadros (tpad + trim=end_frame).
  3. Transparencia: opacidad fija (lutyuv, y colorchannelmixer por si lutyuv falta), fundidos hacia transparente, y un fundido
     cruzado (xfade) entre dos clips de arriba que no pierde la transparencia.
  4. La opacidad que cambia con el tiempo, con una imagen gris chica puesta como canal alfa (alphamerge).
  5. El recuadro que se mueve (expresiones en overlay) y tres capas en orden.
  6. El sobrante: la pista principal alargada con negro y un clip de arriba encima de ese tramo.
"""

import os
import subprocess
import sys
from fractions import Fraction

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)

from motor import proxy  # noqa: E402

W, H = 320, 180
DENTRO = (W * 3 // 4, H // 4)            # un punto adentro del recuadro (el cuarto de arriba a la derecha)
FUERA = (W // 4, H * 3 // 4)             # y uno afuera
CAJA = "x=%d:y=0" % (W // 2)
SALIDAS = ("25", "30", "30000/1001", "60")
fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def cuadro(t, fps):
    """El número de cuadro de salida del instante t (un texto con decimales, para que la cuenta sea exacta): el más cercano, y
    los medios cuadros justos, para arriba. UNA sola cuenta para todo: con dos maneras de redondear aparece un cuadro de diferencia."""
    return int(Fraction(t) * Fraction(fps) + Fraction(1, 2))


def correr(grafo, dur, puntos=(DENTRO, FUERA)):
    """Corre el grafo (que termina en [vout]) y devuelve, por cuadro, el color (r, g, b) de cada punto. Sin codificar nada:
    de cada cuadro se saca un pixel por punto y se lee crudo."""
    n = len(puntos)
    partes = [grafo, "[vout]split=%d%s" % (n, "".join("[q%d]" % i for i in range(n)))]
    for i, (x, y) in enumerate(puntos):
        partes.append("[q%d]crop=2:2:%d:%d,scale=1:1[p%d]" % (i, x, y, i))
    partes.append("%shstack=inputs=%d[sal]" % ("".join("[p%d]" % i for i in range(n)), n) if n > 1 else "[p0]null[sal]")
    r = subprocess.run([proxy._ffmpeg(), "-v", "error", "-nostdin", "-filter_complex", ";".join(partes), "-map", "[sal]", "-t", str(dur),
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, creationflags=proxy._SIN_VENTANA, timeout=120)
    if r.returncode != 0:
        return None, r.stderr.decode("utf-8", "replace").strip()[-300:]
    d = r.stdout
    paso = 3 * n
    return [[tuple(d[k + 3 * i:k + 3 * i + 3]) for i in range(n)] for k in range(0, len(d) - paso + 1, paso)], ""


def es(color, que, tol=40):
    """Si un color medido es (más o menos) el que se esperaba. Los colores puros de FFmpeg dan 254 o 255 después de ir y volver."""
    return all(abs(a - b) <= tol for a, b in zip(color, que))


ROJO, AZUL, VERDE, AMARILLO, NEGRO = (255, 0, 0), (0, 0, 255), (0, 255, 0), (255, 255, 0), (0, 0, 0)


def tramos(colores, que):
    """Los tramos [desde, hasta) de cuadros seguidos en los que el color es `que`."""
    out, ini = [], None
    for i, c in enumerate(list(colores) + [None]):
        si = c is not None and es(c, que)
        if si and ini is None:
            ini = i
        if not si and ini is not None:
            out.append((ini, i))
            ini = None
    return out


def base(fps, dur, color="red"):
    return "color=c=%s:s=%dx%d:r=%s:d=%s,format=yuv420p,setsar=1[base]" % (color, W, H, fps, dur)


def pieza(etiqueta, color, fps_archivo, a, b, fps, extra=""):
    """Un clip de arriba que ocupa de `a` a `b` (textos, en segundos): de un «archivo» de otros cuadros por segundo, llevado a los de
    salida y con la cantidad EXACTA de cuadros que le toca en el reloj común."""
    largo = Fraction(b) - Fraction(a)
    return ("color=c=%s:s=640x360:r=%s:d=%.6f,format=yuv420p,scale=%d:%d,fps=%s,tpad=stop=3:stop_mode=clone,trim=end_frame=%d,"
            "setpts=PTS-STARTPTS,setsar=1%s[%s]" % (color, fps_archivo, float(largo), W // 2, H // 2, fps, cuadro(b, fps) - cuadro(a, fps), extra, etiqueta))


def correr_isla(k, fps):
    """Lo que corre una isla para empezar en el cuadro k: un número ENTERO de cuadros, en la unidad de tiempo que tenga."""
    return "setpts=PTS-STARTPTS+round(%d/(%s)/TB)" % (k, fps)


def parte_islas():
    print("=== 1. islas: dos clips pegados de distintos cuadros por segundo, y otra isla más adelante ===")
    for fps in SALIDAS:
        piezas = [("k0", "blue", "25", "1.517", "2.517"), ("k1", "lime", "24000/1001", "2.517", "3.35"), ("k2", "yellow", "60", "4.2", "4.9")]
        g = ";".join([base(fps, 6)] + [pieza(e, c, r, a, b, fps) for e, c, r, a, b in piezas] + [
            "[k0][k1]concat=n=2:v=1:a=0,%s[i1]" % correr_isla(cuadro("1.517", fps), fps),
            "[k2]%s[i2]" % correr_isla(cuadro("4.2", fps), fps),
            "[base][i1]overlay=%s:eof_action=pass[m]" % CAJA,
            "[m][i2]overlay=%s:eof_action=pass[vout]" % CAJA])
        cs, err = correr(g, 6)
        if cs is None:
            ok(False, "salida a %s: el grafo corre" % fps, err)
            continue
        adentro, afuera = [c[0] for c in cs], [c[1] for c in cs]
        esperado = {"azul": [(cuadro("1.517", fps), cuadro("2.517", fps))], "verde": [(cuadro("2.517", fps), cuadro("3.35", fps))],
                    "amarillo": [(cuadro("4.2", fps), cuadro("4.9", fps))]}
        visto = {"azul": tramos(adentro, AZUL), "verde": tramos(adentro, VERDE), "amarillo": tramos(adentro, AMARILLO)}
        ok(len(cs) == cuadro("6", fps), "salida a %s: salen todos los cuadros" % fps, "%d de %d" % (len(cs), cuadro("6", fps)))
        ok(visto == esperado, "salida a %s: cada clip entra y sale en su cuadro exacto" % fps, "%s (esperado %s)" % (visto, esperado))
        ok(all(es(c, ROJO) for c in afuera), "salida a %s: afuera del recuadro la imagen de abajo queda intacta" % fps)
        resto = [c for i, c in enumerate(adentro) if not any(a <= i < b for t in esperado.values() for a, b in t)]
        ok(all(es(c, ROJO) for c in resto), "salida a %s: y en los huecos se ve lo de abajo" % fps)


def parte_un_clip():
    print("=== 2. una isla de un solo clip: veinte combinaciones de cuadros por segundo y de lugar ===")
    mal = []
    for fps in SALIDAS:
        for fps_archivo, a, b in (("25", "1.5", "2.5"), ("25", "1.517", "2.477"), ("24000/1001", "0", "1.3"), ("60", "2.013", "2.513"), ("30", "3", "4")):
            g = ";".join([base(fps, 5), pieza("k", "blue", fps_archivo, a, b, fps), "[k]%s[i]" % correr_isla(cuadro(a, fps), fps),
                          "[base][i]overlay=%s:eof_action=pass[vout]" % CAJA])
            cs, err = correr(g, 5)
            esperado = [(cuadro(a, fps), cuadro(b, fps))]
            visto = tramos([c[0] for c in cs], AZUL) if cs else err
            if visto != esperado or len(cs) != cuadro("5", fps) or not all(es(c[1], ROJO) for c in cs):
                mal.append("salida %s, archivo %s, de %s a %s: %s (esperado %s)" % (fps, fps_archivo, a, b, visto, esperado))
    ok(not mal, "las veinte entran y salen en el cuadro exacto", "; ".join(mal[:3]))


def parte_transparencia():
    print("=== 3. transparencia ===")
    fps = "30"
    # opacidad 60 % con fundidos de medio segundo hacia transparente: de 1 s a 3 s
    for nombre, alfa in (("lutyuv", "format=yuva420p,lutyuv=a=val*0.6"), ("colorchannelmixer", "format=rgba,colorchannelmixer=aa=0.6,format=yuva420p")):
        k = ("color=c=blue:s=%dx%d:r=%s:d=2,%s,fade=t=in:st=0:d=0.5:alpha=1,fade=t=out:st=1.5:d=0.5:alpha=1,setsar=1,%s[i]"
             % (W // 2, H // 2, fps, alfa, correr_isla(30, fps)))
        cs, err = correr(";".join([base(fps, 4), k, "[base][i]overlay=%s:eof_action=pass[vout]" % CAJA]), 4)
        if cs is None:
            ok(False, "opacidad con %s: el grafo corre" % nombre, err)
            continue
        c = [x[0] for x in cs]
        ok(es(c[29], ROJO, 8) and es(c[90], ROJO, 8), "opacidad con %s: antes y después del clip se ve lo de abajo" % nombre, "%s %s" % (c[29], c[90]))
        ok(es(c[50], (102, 0, 153), 8) and es(c[70], (102, 0, 153), 8), "opacidad con %s: al 60 %% se mezcla con lo de abajo" % nombre, "%s (esperado 102, 0, 153)" % (c[50],))
        ok(c[33][2] < c[38][2] < c[44][2] <= c[50][2] and c[76][2] > c[82][2] > c[88][2] and all(es(x[1], ROJO, 8) for x in cs),
           "opacidad con %s: los fundidos van hacia transparente, de a poco" % nombre, "azul %s" % [c[i][2] for i in (33, 38, 44, 50, 76, 82, 88)])
    # fundido cruzado de medio segundo entre dos clips de arriba al 50 %: no tiene que perderse la transparencia
    k0 = "color=c=blue:s=%dx%d:r=%s:d=1.5,format=yuva420p,lutyuv=a=val*0.5,setsar=1[k0]" % (W // 2, H // 2, fps)
    k1 = "color=c=lime:s=%dx%d:r=%s:d=1.5,format=yuva420p,lutyuv=a=val*0.5,setsar=1[k1]" % (W // 2, H // 2, fps)
    g = ";".join([base(fps, 4), k0, k1, "[k0][k1]xfade=transition=fade:duration=0.5:offset=1.0,%s[i]" % correr_isla(30, fps),
                  "[base][i]overlay=%s:eof_action=pass[vout]" % CAJA])
    cs, err = correr(g, 4)
    if cs is None:
        ok(False, "fundido cruzado: el grafo corre", err)
    else:
        c = [x[0] for x in cs]
        ok(es(c[40], (127, 0, 127), 10) and es(c[95], (127, 127, 0), 10), "fundido cruzado: antes y después cada clip sigue al 50 %", "%s %s" % (c[40], c[95]))
        ok(es(c[67], (127, 64, 64), 16), "fundido cruzado: en el medio es mitad y mitad de los dos, y sigue dejando ver lo de abajo", "%s (esperado 127, 64, 64)" % (c[67],))
        ok(tramos([x[0] for x in cs], ROJO) == [(0, 30), (105, 120)] and all(es(x[1], ROJO, 8) for x in cs),
           "fundido cruzado: la isla dura lo que tiene que durar (2,5 s) y afuera no toca nada", str(tramos([x[0] for x in cs], ROJO)))


def parte_opacidad_animada():
    print("=== 4. la opacidad que cambia con el tiempo ===")
    fps = "30"
    expr = "if(lt(T,1),T,if(lt(T,1.5),1,1-(T-1.5)))"            # sube en 1 s, se queda medio segundo y baja hasta la mitad

    def valor(k):
        t = (k - 30) / 30.0
        return t if t < 1 else (1.0 if t < 1.5 else 1 - (t - 1.5))

    clip = "color=c=blue:s=%dx%d:r=%s:d=2,format=yuv420p,setsar=1[c]" % (W // 2, H // 2, fps)
    alfa = "color=c=white:s=16x16:r=%s:d=2,format=gray,geq=lum='255*clip(%s,0,1)',scale=%d:%d:flags=neighbor,setsar=1[a]" % (fps, expr, W // 2, H // 2)
    g = ";".join([base(fps, 4), clip, alfa, "[c][a]alphamerge,%s[i]" % correr_isla(30, fps), "[base][i]overlay=%s:eof_action=pass[vout]" % CAJA])
    cs, err = correr(g, 4)
    if cs is None:
        ok(False, "opacidad animada: el grafo corre", err)
        return
    c = [x[0] for x in cs]
    peor = 0
    for k in (30, 37, 45, 52, 59, 60, 70, 75, 80, 89):
        o = valor(k)
        peor = max(peor, max(abs(a - b) for a, b in zip(c[k], (254 * (1 - o), 0, 255 * o))))
    ok(peor <= 6, "en diez cuadros elegidos el color es el de la opacidad pedida", "mayor diferencia: %d de 255" % peor)
    ok(es(c[29], ROJO, 8) and es(c[90], ROJO, 8) and all(es(x[1], ROJO, 8) for x in cs), "y antes, después y afuera no toca nada")


def parte_lugar_y_orden():
    print("=== 5. el recuadro que se mueve, y tres capas ===")
    fps = "30"
    # un recuadro de un cuarto de ancho que va de la izquierda a la derecha en 2 s (de 1 s a 3 s), con una expresión en overlay
    k = "color=c=blue:s=%dx%d:r=%s:d=2,format=yuv420p,setsar=1,%s[i]" % (W // 4, H // 4, fps, correr_isla(30, fps))
    g = ";".join([base(fps, 4), k, "[base][i]overlay=x='(W-w)*clip((t-1)/2,0,1)':y=0:eof_action=pass[vout]"])
    izq, der = (W // 8, H // 8), (W - W // 8, H // 8)
    cs, err = correr(g, 4, (izq, der))
    if cs is None:
        ok(False, "recuadro que se mueve: el grafo corre", err)
    else:
        ok(es(cs[31][0], AZUL) and es(cs[31][1], ROJO) and es(cs[88][0], ROJO) and es(cs[88][1], AZUL),
           "el recuadro arranca a la izquierda y termina a la derecha", "%s %s" % (cs[31], cs[88]))
        ok(es(cs[60][0], ROJO) and es(cs[60][1], ROJO) and es(cs[29][0], ROJO) and es(cs[90][1], ROJO), "en el medio no está en ninguna de las dos puntas, y antes y después no está")
    # tres capas: la de más arriba tapa a la del medio
    c2 = "color=c=blue:s=%dx%d:r=%s:d=2,format=yuv420p,setsar=1,%s[c2]" % (W, H, fps, correr_isla(30, fps))
    c3 = "color=c=lime:s=%dx%d:r=%s:d=1,format=yuv420p,setsar=1,%s[c3]" % (W // 2, H // 2, fps, correr_isla(45, fps))
    g = ";".join([base(fps, 4), c2, c3, "[base][c2]overlay=x=0:y=0:eof_action=pass[m]", "[m][c3]overlay=%s:eof_action=pass[vout]" % CAJA])
    cs, err = correr(g, 4)
    if cs is None:
        ok(False, "tres capas: el grafo corre", err)
    else:
        ok(tramos([x[0] for x in cs], VERDE) == [(45, 75)] and tramos([x[0] for x in cs], AZUL) == [(30, 45), (75, 90)],
           "donde están las tres se ve la de más arriba", "verde %s azul %s" % (tramos([x[0] for x in cs], VERDE), tramos([x[0] for x in cs], AZUL)))
        ok(tramos([x[1] for x in cs], AZUL) == [(30, 90)], "y afuera del recuadro de arriba se ve la del medio", str(tramos([x[1] for x in cs], AZUL)))


def parte_sobrante():
    print("=== 6. el sobrante: la principal termina y lo de arriba sigue, sobre negro ===")
    for fps in ("30", "30000/1001"):
        # la principal dura 2 s; el clip de arriba va de 1,5 s a 3,2 s: la película dura 3,2 s
        fin, n_negro = "3.2", cuadro("3.2", fps) - cuadro("2", fps)
        g = ";".join(["color=c=red:s=%dx%d:r=%s:d=2,format=yuv420p,trim=end_frame=%d,setsar=1[v1]" % (W, H, fps, cuadro("2", fps)),
                      "color=c=black:s=%dx%d:r=%s:d=5,format=yuv420p,trim=end_frame=%d,setsar=1[cola]" % (W, H, fps, n_negro),
                      "[v1][cola]concat=n=2:v=1:a=0[base]", pieza("k", "blue", "25", "1.5", fin, fps), "[k]%s[i]" % correr_isla(cuadro("1.5", fps), fps),
                      "[base][i]overlay=%s:eof_action=pass[vout]" % CAJA])
        cs, err = correr(g, 5)
        if cs is None:
            ok(False, "salida a %s: el grafo corre" % fps, err)
            continue
        ok(len(cs) == cuadro(fin, fps), "salida a %s: la película dura hasta donde llega lo de arriba" % fps, "%d cuadros (esperado %d)" % (len(cs), cuadro(fin, fps)))
        ok(tramos([x[0] for x in cs], AZUL) == [(cuadro("1.5", fps), cuadro(fin, fps))], "salida a %s: el clip de arriba se ve entero" % fps, str(tramos([x[0] for x in cs], AZUL)))
        ok(tramos([x[1] for x in cs], ROJO) == [(0, cuadro("2", fps))] and tramos([x[1] for x in cs], NEGRO) == [(cuadro("2", fps), cuadro(fin, fps))],
           "salida a %s: abajo, la principal hasta su final y después negro" % fps, "rojo %s negro %s" % (tramos([x[1] for x in cs], ROJO), tramos([x[1] for x in cs], NEGRO)))


def main():
    try:
        r = subprocess.run([proxy._ffmpeg(), "-hide_banner", "-version"], capture_output=True, creationflags=proxy._SIN_VENTANA, timeout=30)
        version = r.stdout.decode("utf-8", "replace").split("\n")[0].strip()
    except (OSError, subprocess.SubprocessError) as e:
        print("  FALLA no pude correr FFmpeg: %r" % e)
        sys.exit(1)
    print("FFmpeg: %s" % version)
    cs, err = correr(base("30", 1).replace("[base]", "[vout]"), 1)
    ok(cs is not None and len(cs) == 30 and all(es(c[0], ROJO, 8) and es(c[1], ROJO, 8) for c in cs), "la manera de medir anda: una imagen roja de 1 s da 30 cuadros rojos", err or str(cs and cs[0]))
    if cs is not None:
        parte_islas()
        parte_un_clip()
        parte_transparencia()
        parte_opacidad_animada()
        parte_lugar_y_orden()
        parte_sobrante()
    print()
    if fallos:
        print("FALLARON %d:" % len(fallos))
        for f in fallos:
            print("  - " + f)
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
