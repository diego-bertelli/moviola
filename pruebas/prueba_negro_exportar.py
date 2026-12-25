# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Montar entre pistas, medido en el ARCHIVO que sale: tramos en negro en la pista principal y clips que pasan de una línea a otra.

Uso:  python -I -X utf8 pruebas/prueba_negro_exportar.py

  1. un hueco sale negro, con los cuadros justos, y lo que sigue no se corre (también mezclando videos de 25 y de 30 por segundo);
  2. pasar un clip a una pista de arriba sin moverlo deja la película igual, en imagen y en sonido;
  3. la voz de los videos de encima: baja la música, y es la que se transcribe y se mira para cortar silencios donde la principal calla;
  4. la vista previa, los medidores y «sin recodificar» con un hueco.
"""

import os
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.environ.setdefault("EDITOR_SIN_GPU", "1")

from motor import exportar, medidores, previa, silencios, sin_recodificar, subtitulos  # noqa: E402
import prueba_pistas_exportar as X  # noqa: E402
from prueba_pistas_exportar import AZUL, ESQUINA, NEGRO, ROJO, TODA, VERDE, crear, cuadro, es, exportar_a, ffmpeg, goertzel, leer, muestras, plan_de, proyecto, sumar, tramos  # noqa: E402

TMP = X.TMP
fallos = X.fallos
ok = X.ok


def grupo(p, pid, i):
    return p.pista(pid)["clips"][i]["grupo"]


def distinto(a, b, t, atraso=300, n=4000):
    """Cuánto difieren dos sonidos desde el segundo t (0: iguales; 1,4: no tienen nada que ver), con hasta `atraso` muestras entre uno y otro."""
    i = int(t * 48000)
    x = a[i:i + n]
    e = sum(float(v) * v for v in x) or 1.0
    return min((sum((float(u) - v) ** 2 for u, v in zip(x, b[i + k:i + k + n])) / e) ** 0.5 for k in range(0, atraso, 1))


def fuerte(ruta):
    """El mismo video con el sonido a un volumen normal (los de crear() salen 18 dB por debajo del máximo)."""
    otra = ruta[:-4] + "-fuerte.mp4"
    ffmpeg("-i", ruta, "-c:v", "copy", "-af", "volume=12dB", "-c:a", "aac", otra)
    return otra


def negros(m):
    return tramos([x[0][0] for x in m], lambda c: es(c, NEGRO, 12))


def parte_hueco(F):
    print("=== 1. un hueco sale negro, con los cuadros justos ===")
    p, fid, _ = proyecto(F["base"])                          # rojo, 10 s a 30 por segundo; tono que sube 50 Hz por segundo desde 400
    for t in (3.0, 6.0):
        p.dividir(t)
    p.dejar_en_negro(grupo(p, "V1", 1))
    g = plan_de(p).grafo()
    ok("overlay" not in g and g.count("color=c=black") == 1, "(un solo tramo negro, sin nada que componer)")
    r = exportar_a(p, "hueco")
    m = leer(r["archivo"], [ESQUINA], [TODA])
    ok(len(m) == 300 and negros(m) == [(90, 180)], "300 cuadros, negros del 90 al 179", "%d %s" % (len(m), negros(m)))
    mal = [i for i, x in enumerate(m) if not 90 <= i < 180 and x[1][0] != i]
    ok(not mal, "y los demás, cada uno en su lugar", str(mal[:5]))
    s = muestras(r["archivo"])
    ok(goertzel(s, 3.2, 5.8, 550) < 1e-6 and goertzel(s, 7.2, 7.8, 750) > 1e-4, "el sonido también: silencio en el negro, y después lo que toca", "%.1e %.1e" % (goertzel(s, 3.2, 5.8, 550), goertzel(s, 7.2, 7.8, 750)))
    p.deshacer()
    p.dejar_en_negro(grupo(p, "V1", 1), "imagen")
    r = exportar_a(p, "imagen")
    m, s = leer(r["archivo"], [ESQUINA]), muestras(r["archivo"])
    ok(negros(m) == [(90, 180)] and goertzel(s, 4.2, 4.8, 600) > 1e-4, "«solo la imagen»: negro, y la voz sigue", "%s %.1e" % (negros(m), goertzel(s, 4.2, 4.8, 600)))
    p.deshacer()
    p.dejar_en_negro(grupo(p, "V1", 0))
    m = leer(exportar_a(p, "principio")["archivo"], [ESQUINA], [TODA])
    ok(len(m) == 300 and negros(m) == [(0, 90)] and m[90][1][0] == 90, "el principio en negro", str(negros(m)))
    # mezclando cuadros por segundo: el hueco lo llena, en parte, un video de 25
    p, fid, _ = proyecto(F["base"])
    p.dejar_en_negro_rango(2.0, 9.0)
    azul = sumar(p, F["azul25"])
    r = p.insertar_fuente(azul, 2.517)                       # 6 s: entra en 7 y queda negro a los dos lados
    m = leer(exportar_a(p, "mezcla")["archivo"], [ESQUINA], [TODA])
    ini, fin = cuadro("2.517"), cuadro("8.517")
    ok(len(m) == 300 and negros(m) == [(60, ini), (fin, 270)] and tramos([x[0][0] for x in m], lambda c: es(c, AZUL)) == [(ini, fin)] and m[270][1][0] == 270,
       "un video de 25 por segundo soltado en el negro de uno de 30: cada uno en su cuadro", "%s" % negros(m))
    ntsc = sumar(p, F["verde"])
    p.dejar_en_negro(r["grupo"])
    r = p.insertar_fuente(ntsc, 2.0)                         # 5 s a 29,97
    p.recortar_borde(grupo(p, "V1", 2), "inicio", p.fin(p.clip(r["clip"])[1]) + 0.01)
    hueco = p.pista("V1")["clips"][2]["inicio"] - p.fin(p.pista("V1")["clips"][1])
    m = leer(exportar_a(p, "resto")["archivo"], [ESQUINA], [TODA])
    ok(0 <= hueco < 0.05 and negros(m) == [] and len(m) == 300, "un resto de menos de un cuadro no parpadea en negro", "resto de %.4f s, %s" % (hueco, negros(m)))
    # con transiciones y fundidos al lado
    p, fid, _ = proyecto(F["base"])
    p.dividir(8.0)
    p.borrar_rango(3.0, 4.0)                                 # 0-3, 3-7, 7-9
    p.poner_transicion(grupo(p, "V1", 1), "disolver", 1.0)
    p.dejar_en_negro_rango(5.0, 6.0)
    p.fade_grupo(grupo(p, "V1", 2), "in", 0.5)
    m = leer(exportar_a(p, "transicion")["archivo"], [ESQUINA])
    c = [x[0][0] for x in m]
    ok(len(m) == 270 and negros(m)[0][0] == 150 and 180 <= negros(m)[0][1] <= 183 and es(c[90], ROJO) and not es(c[185], ROJO) and es(c[200], ROJO),
       "una cadena con una transición antes del hueco, y un fundido de entrada después", "%d %s" % (len(m), negros(m)))


def parte_lineas(F):
    print("=== 2. pasar un clip a otra línea deja la película igual ===")
    p, fid, _ = proyecto(F["base"])
    for t in (3.0, 6.0):
        p.dividir(t)
    v = p.pista("V1")["clips"][1]
    p.agregar_efecto(v["id"], "voltear", {})
    p.velocidad(v["grupo"], 1.5)
    r0 = exportar_a(p, "antes")
    m0, s0 = leer(r0["archivo"], [ESQUINA, (30, 30)], [TODA]), muestras(r0["archivo"])
    p.pasar_arriba(v["grupo"])
    r1 = exportar_a(p, "arriba")
    m1, s1 = leer(r1["archivo"], [ESQUINA, (30, 30)], [TODA]), muestras(r1["archivo"])
    distintos = [i for i, (a, b) in enumerate(zip(m0, m1)) if a[1] != b[1] or not all(es(x, y, 12) for x, y in zip(a[0], b[0]))]
    ok(len(m0) == len(m1) and not distintos and not negros(m1), "la imagen, cuadro por cuadro, con su efecto y su velocidad", "%d y %d cuadros, distintos: %s" % (len(m0), len(m1), distintos[:5]))
    peor = max(distinto(s0, s1, t) for t in (0.5, 2.5, 3.5, 5.5, 8.5))      # con dos pistas hay un limitador, que atrasa todo 5 ms
    ok(abs(len(s0) - len(s1)) <= 2048 and peor < 0.1, "y el sonido, muestra por muestra", "%d y %d, difieren un %.1f %%" % (len(s0), len(s1), 100 * peor))
    p.bajar_a_la_principal(v["grupo"])
    r2 = exportar_a(p, "vuelta")
    m2 = leer(r2["archivo"], [ESQUINA], [TODA])
    ok([x[1] for x in m2] == [x[1] for x in m0], "bajarlo la deja como al principio")
    # lo que pidió Diego: un pedazo en una línea, el que sigue en la otra, pisándose con una disolvencia, y la principal en negro
    p, fid, _ = proyecto(F["rojo"])
    azul = sumar(p, F["azul25"])
    r = p.insertar_fuente(azul)
    p.pasar_arriba(grupo(p, "V1", 0))
    p.pasar_arriba(r["grupo"], 5.0, "V3")
    p.fade_grupo(r["grupo"], "in", 1.0)
    m = leer(exportar_a(p, "diego")["archivo"], [ESQUINA])
    c = [x[0][0] for x in m]
    ok(p.pista("V1")["clips"] == [] and len(m) == 330 and es(c[10], ROJO) and es(c[149], ROJO) and es(c[165], (128, 0, 128), 45) and es(c[185], AZUL) and es(c[329], AZUL),
       "un pedazo de un video, el que sigue de otro, y una disolvencia entre las dos líneas", "%d: %s %s %s" % (len(m), c[149], c[165], c[185]))


def parte_voz(F):
    print("=== 3. la voz de los videos de encima ===")
    azul25, rojo = fuerte(F["azul25"]), fuerte(F["rojo"])
    musica = os.path.join(TMP, "musica.wav")
    ffmpeg("-f", "lavfi", "-i", "sine=f=250:d=10:r=48000", musica)
    p, fid, _ = proyecto(F["mudo"])                          # la principal no tiene sonido
    azul = sumar(p, azul25)                             # 6 s, 1500 Hz
    p.poner_encima(azul, 2.0)
    f = p.agregar_fuente(musica, "audio", 10.0, None, 1)
    p.agregar_audio(f, 0.0)
    pid = next(x["id"] for x in p.pistas if x["tipo"] == "audio" and x["clips"][0]["fuente"] == f)
    sin = muestras(exportar_a(p, "sin")["archivo"])
    p.ducking(pid, True, 12)
    con = muestras(exportar_a(p, "con")["archivo"])

    def baja(a, b):
        return goertzel(con, a, b, 250) / max(1e-12, goertzel(sin, a, b, 250))
    ok(baja(3.0, 7.5) < 0.3 and baja(0.3, 1.7) > 0.8 and baja(8.8, 9.8) > 0.8, "la música baja mientras habla un video de encima, y vuelve", "%.2f %.2f %.2f" % (baja(0.3, 1.7), baja(3.0, 7.5), baja(8.8, 9.8)))
    ok(goertzel(con, 3.0, 7.5, 1500) > 0.7 * goertzel(sin, 3.0, 7.5, 1500), "y su voz no se toca")
    # con voz en las dos: la de A1 y la de encima
    q, fid, _ = proyecto(rojo)                          # 6 s, 700 Hz
    q.poner_encima(sumar(q, azul25), 7.0)               # de 7 a 13
    f = q.agregar_fuente(musica, "audio", 10.0, None, 1)
    q.agregar_audio(f, 0.0), q.agregar_audio(f, 10.0, 0.0, 3.0)
    pid = next(x["id"] for x in q.pistas if x["tipo"] == "audio" and x["clips"][0]["fuente"] == f)
    sin = muestras(exportar_a(q, "sin2")["archivo"])
    q.ducking(pid, True, 12)
    g = plan_de(q).grafo()
    con = muestras(exportar_a(q, "con2")["archivo"])
    ok(baja(1.0, 5.5) < 0.3 and baja(8.0, 12.5) < 0.3 and baja(6.6, 6.95) > baja(1.0, 5.5) and g.count("sidechaincompress") == 1, "con la de la principal y la de encima, baja con las dos",
       "%.2f %.2f %.2f" % (baja(1.0, 5.5), baja(6.6, 6.95), baja(8.0, 12.5)))
    # qué se transcribe
    ts = [(t["id"], [(round(c["inicio"], 3), round(p.fin(c), 3)) for c in t["clips"]]) for t in subtitulos._pistas_de_voz(p)]
    ok(len(ts) == 1 and ts[0][1] == [(2.0, 8.0)], "se transcribe la voz del video de encima si la principal no tiene sonido", str(ts))
    ts = [(t["id"], [(round(c["inicio"], 3), round(q.fin(c), 3)) for c in t["clips"]]) for t in subtitulos._pistas_de_voz(q)]
    ok([x[1] for x in ts] == [[(0.0, 6.0)], [(7.0, 13.0)]], "y las dos, si la de encima habla donde la principal ya terminó", str(ts))
    q.mover_clip(q.pista("V2")["clips"][0]["id"], 4.0)
    ts = subtitulos._pistas_de_voz(q)
    ok([(round(c["inicio"], 3), round(q.fin(c), 3), round(c["desde"], 3)) for c in ts[1]["clips"]] == [(6.0, 10.0, 2.0)], "donde se pisan, solo la de la principal: de la otra va el resto, desde donde toca",
       str([(c["inicio"], q.fin(c), c["desde"]) for c in ts[1]["clips"]]))
    copia = q.instantanea()
    copia.pistas = ts
    s = muestras(exportar_a(copia, "voz", formato="wav")["archivo"])
    ok(goertzel(s, 4.3, 5.7, 1500) < 1e-6 and goertzel(s, 4.3, 5.7, 700) > 1e-5 and goertzel(s, 6.3, 9.7, 1500) > 1e-5, "y ese es el sonido que recibe whisper")
    q.silenciar(next(x["id"] for x in q.pistas_de_voz()), True)
    ok(len(subtitulos._pistas_de_voz(q)) == 1, "una pista silenciada no se transcribe")
    # silencios
    habla = os.path.join(TMP, "habla.mp4")
    ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=320x180:r=30:d=8", "-f", "lavfi", "-i", "aevalsrc='0.5*sin(2*PI*900*t)*(1-between(t,3,5))':s=48000:d=8:c=mono", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", habla)
    p, fid, _ = proyecto(F["mudo"])
    h = sumar(p, habla)
    p.poner_encima(h, 1.0)
    r = silencios.analizar(p, -35.0, 0.5, 0.0)["silencios"]
    ok(len(r) == 1 and abs(r[0]["inicio"] - 4.0) < 0.1 and abs(r[0]["fin"] - 6.0) < 0.1, "los silencios se buscan en la voz del video de encima si la principal no tiene sonido", str(r))
    p, fid, _ = proyecto(F["mudo"])
    e = None
    try:
        silencios.analizar(p, -35.0, 0.5, 0.0)
    except silencios.ErrorSilencio as x:
        e = str(x)
    ok("no tiene audio" in (e or ""), "y si nadie habla, se dice", str(e))


def parte_resto(F):
    print("=== 4. la vista previa, los medidores y «sin recodificar» ===")
    p, fid, _ = proyecto(F["base"])
    p.dejar_en_negro_rango(2.0, 9.0)
    d = os.path.join(TMP, "salida-previa")
    for t, sale in ((1.0, lambda m, k: negros(m)[0][0] == k + 30), (3.0, lambda m, k: negros(m) == [(0, len(m))] and len(m) >= 150)):
        copia, referencia, desde, hasta = previa.recortar(p, t)
        r = exportar.exportar(copia, d, "previa%d" % t, "original", "recortar", calidad="liviana", previa={"referencia": referencia, "alto": 540})
        m = leer(r["archivo"], [ESQUINA])
        ok(sale(m, round(desde * 30)), "la muestra desde el segundo %d, %s" % (t, "que entra en el negro" if t == 1 else "toda en negro"), "%d %s" % (len(m), negros(m)))
    e = None
    try:
        medidores.medir(p, 5.0)
    except medidores.ErrorMedidor as x:
        e = str(x)
    ok(e == "No hay imagen para medir.", "en el negro no hay nada que medir, y se dice", str(e))
    ok(medidores.medir(p, 9.5, "cuadro")[:4] == b"\x89PNG", "después del negro, sí")
    e = None
    try:
        sin_recodificar._plan(p)
    except sin_recodificar.ErrorCopia as x:
        e = str(x)
    ok("huecos" in (e or ""), "«sin recodificar» dice por qué no puede", str(e))


def main():
    try:
        F = {"base": crear("base.mp4", "red", 10, tono="sube"), "rojo": crear("rojo.mp4", "red", 6, tono=700), "mudo": crear("mudo.mp4", "red", 10),
             "azul25": crear("azul25.mp4", "blue", 6, fps="25", tono=1500), "verde": crear("verde.mp4", "lime", 5, fps="30000/1001")}
        parte_hueco(F)
        parte_lineas(F)
        parte_voz(F)
        parte_resto(F)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print()
    print("TODO BIEN" if not fallos else "FALLARON %d:\n  - " % len(fallos) + "\n  - ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
