# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Claves con curvas en el proyecto: el formato, la edición y lo que sale al exportar. Sin ventana.

1. La versión del archivo: 1 mientras ninguna clave tenga curva (lo abre un Moviola anterior), 2 en cuanto una la tiene, y
   de vuelta 1 si se la sacan. Abrir acepta las dos y nada más.
2. Ida y vuelta: guardar y abrir deja las curvas como estaban; un archivo con una curva inventada no se abre.
3. Editar no pierde curvas: cambiar el valor, mover la clave, dividir el clip, la ganancia de un tramo, deshacer y rehacer.
4. Exportar: con «suave al empezar» el brillo a mitad de camino es el que da la cuenta, no el de la recta; y el resorte no
   se pasa del rango del ajuste. Se mide en los cuadros del video exportado.

Uso:  python -I pruebas/prueba_claves_formato.py
"""

import json
import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

from motor import claves as cl  # noqa: E402
from motor import proyecto as pr  # noqa: E402
from motor.proyecto import ErrorEdicion, Proyecto  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def da_error(f, *a, **k):
    try:
        f(*a, **k)
    except ErrorEdicion as e:
        return str(e)
    return None


def cfr(n=300, fps=30.0):
    return [i / fps for i in range(n)]


def nuevo():
    """Un proyecto de 10 s con un efecto de color en el clip y una música de 8 s en A2 (sin archivos de verdad)."""
    p = Proyecto()
    fid = p.agregar_fuente("x.mp4", "video", 10.0, cfr(), 1)
    p.nuevo_desde_fuente(fid)
    cid = p.pista("V1")["clips"][0]["id"]
    eid = p.agregar_efecto(cid, "color_basico", {})
    musica = p.agregar_fuente("m.mp3", "audio", 20.0, None, 1)
    p.agregar_audio(musica, 1.0, 0.0, 8.0)
    aid = next(x for x in p.pistas if x["tipo"] == "audio" and x["id"] != "A1")["clips"][0]["id"]
    return p, cid, eid, aid


def claves_de(p, cid, eid, param):
    for pista in p.pistas:
        for c in pista["clips"]:
            if c["id"] == cid:
                dueno = next(e for e in c["efectos"] if e["id"] == eid) if eid else c
                return (dueno.get("claves") or {}).get(param)
    return None


def cargar(ruta):
    return Proyecto.cargar(ruta, tiempos_de=lambda f: cfr() if f["tipo"] == "video" else None)


# ------------------------------------------------------------------ 1. la versión

def parte_version(carpeta):
    print("=== 1. la versión del archivo ===")
    p, cid, eid, aid = nuevo()
    p.clave_poner(cid, eid, "brillo", 1.0, -0.2)
    p.clave_poner(cid, eid, "brillo", 4.0, 0.3)
    p.clave_poner(aid, "", "volumen", 2.0, 0.5)
    p.clave_poner(aid, "", "volumen", 5.0, 1.5)
    ok(p.a_dict()["version"] == 1, "con claves pero sin curvas el proyecto sigue siendo versión 1 (lo abre un Moviola anterior)")
    ruta = os.path.join(carpeta, "sin.moviola.json")
    p.guardar(ruta)
    ok(json.load(open(ruta, encoding="utf-8"))["version"] == 1, "y así queda en el archivo")

    p.clave_poner(cid, eid, "brillo", 1.0, -0.2, "suave")
    ok(p.a_dict()["version"] == 2, "en cuanto una clave de un efecto tiene curva, es versión 2")
    p.deshacer()
    ok(p.a_dict()["version"] == 1, "«Deshacer» lo devuelve a 1")
    p.rehacer()
    ok(p.a_dict()["version"] == 2 and claves_de(p, cid, eid, "brillo")[0] == [1.0, -0.2, "suave"], "y «Rehacer», a 2 con la curva")
    p.clave_curva(cid, eid, "brillo", 1.0, "recta")
    ok(p.a_dict()["version"] == 1 and claves_de(p, cid, eid, "brillo")[0] == [1.0, -0.2], "si se le saca la curva vuelve a ser 1, con la clave como las de antes")
    p.clave_curva(aid, "", "volumen", 2.0, "resorte")
    ok(p.a_dict()["version"] == 2, "una curva en el volumen de un clip de audio también lo hace 2")
    ok(pr.version_de(p.pistas) == 2 and pr.VERSIONES_QUE_ABRE == (1, 2, 3, 4, 5),
       "version_de y VERSIONES_QUE_ABRE dicen lo mismo (la 3 es la de las animaciones: prueba_animacion; la 4, la de un video encima de otro: prueba_pistas; la 5, la de los tramos en negro: prueba_negro)")

    base = {"fuentes": {"s1": {}}, "pistas": [], "n": {}}
    for v, abre in ((1, True), (2, True), (3, True), (4, True), (5, True), (6, False), (0, False), (99, False), ("2", False), (2.0, False), (True, False), (None, False), ([2], False)):
        r = pr.revisar_datos(dict(base, version=v))
        ok((r is None or "otra versión" not in r) == abre, "revisar_datos con versión %r: %s" % (v, "la acepta" if abre else "«es de otra versión del programa»"), str(r))
    ok(da_error(Proyecto.cargar_dict, {"version": 6, "fuentes": {}, "pistas": []}) is not None
       and da_error(Proyecto.cargar_dict, {"version": True, "fuentes": {}, "pistas": []}) is not None, "cargar_dict tampoco abre una versión que no conoce")


# ------------------------------------------------------------------ 2. ida y vuelta

def parte_ida_y_vuelta(carpeta):
    print("=== 2. guardar y abrir ===")
    p, cid, eid, aid = nuevo()
    for t, v, c in ((1.0, -0.2, "entra"), (3.0, 0.3, "sale"), (5.0, 0.0, "suave"), (7.0, 0.5, "resorte"), (9.0, -0.5, None)):
        p.clave_poner(cid, eid, "brillo", t, v, c)
    p.clave_poner(aid, "", "volumen", 2.0, 0.5, "suave")
    p.clave_poner(aid, "", "volumen", 5.0, 4.0)
    ruta = os.path.join(carpeta, "con.moviola.json")
    p.guardar(ruta)
    crudo = json.load(open(ruta, encoding="utf-8"))
    ok(crudo["version"] == 2, "el archivo dice versión 2")
    q = cargar(ruta)
    ok(q.a_dict()["pistas"] == p.a_dict()["pistas"] and q.validar() == [], "al abrirlo queda igual, y válido")
    ok(claves_de(q, cid, eid, "brillo") == [[1.0, -0.2, "entra"], [3.0, 0.3, "sale"], [5.0, 0.0, "suave"], [7.0, 0.5, "resorte"], [9.0, -0.5]],
       "las cinco claves, cada una con su curva", str(claves_de(q, cid, eid, "brillo")))
    # (la música empieza en el segundo 1 de la línea: las claves se guardan en segundos de la fuente)
    ok(claves_de(q, aid, "", "volumen") == [[1.0, 0.5, "suave"], [4.0, 4.0]], "y las del volumen", str(claves_de(q, aid, "", "volumen")))
    ruta2 = os.path.join(carpeta, "otra-vez.moviola.json")
    q.guardar(ruta2)
    ok(json.load(open(ruta2, encoding="utf-8"))["pistas"] == crudo["pistas"], "guardarlo de nuevo no cambia nada")

    def no_sirve(archivo):                 # el programa abre con `cargar` y después revisa a fondo con `validar`
        try:
            return bool(cargar(archivo).validar())
        except ErrorEdicion:
            return True

    ok(not no_sirve(ruta), "(el archivo sin tocar pasa esa revisión)")

    def con_cambio(cambiar_clave):
        d = json.load(open(ruta, encoding="utf-8"))
        for pista in d["pistas"]:
            for c in pista["clips"]:
                for e in c.get("efectos") or ():
                    if e.get("claves"):
                        cambiar_clave(e["claves"]["brillo"])
        destino = os.path.join(carpeta, "tocado.moviola.json")
        json.dump(d, open(destino, "w", encoding="utf-8"))
        return destino

    for nombre, f in (("una curva inventada", lambda ks: ks[0].__setitem__(2, "elastica")),
                      ("una curva que no es texto", lambda ks: ks[0].__setitem__(2, 7)),
                      ("un texto que no es un nombre (iría a la expresión de FFmpeg)", lambda ks: ks[0].__setitem__(2, "suave',eval=init")),
                      ("«recta» escrita (no se guarda nunca así)", lambda ks: ks[4].append("recta")),
                      ("una clave con cuatro datos", lambda ks: ks[0].append(0))):
        ok(no_sirve(con_cambio(f)), "un proyecto con %s no pasa la revisión al abrirlo" % nombre)

    # un archivo marcado 1 pero con curvas (editado a mano): se abre, y al guardarlo queda con el número que corresponde
    d = json.load(open(ruta, encoding="utf-8"))
    d["version"] = 1
    mal = os.path.join(carpeta, "marcado-1.moviola.json")
    json.dump(d, open(mal, "w", encoding="utf-8"))
    r = cargar(mal)
    ok(r.validar() == [] and r.a_dict()["version"] == 2, "un archivo marcado 1 que trae curvas se abre y se guarda como 2")


# ------------------------------------------------------------------ 3. editar

def parte_editar():
    print("=== 3. editar no pierde las curvas ===")
    p, cid, eid, aid = nuevo()
    p.clave_poner(cid, eid, "brillo", 2.0, -0.2, "suave")
    p.clave_poner(cid, eid, "brillo", 6.0, 0.4, "resorte")
    p.clave_poner(cid, eid, "brillo", 8.0, 0.0)
    p.clave_poner(cid, eid, "brillo", 2.0, -0.1)
    ok(claves_de(p, cid, eid, "brillo")[0] == [2.0, -0.1, "suave"], "cambiar el valor de una clave le deja la curva")
    p.clave_mover(cid, eid, "brillo", 2.0, 3.0)
    ok(claves_de(p, cid, eid, "brillo") == [[3.0, -0.1, "suave"], [6.0, 0.4, "resorte"], [8.0, 0.0]], "moverla también", str(claves_de(p, cid, eid, "brillo")))
    ok(da_error(p.clave_curva, cid, eid, "brillo", 3.0, "elastica") is not None and da_error(p.clave_curva, cid, eid, "brillo", 3.0, None) is not None
       and da_error(p.clave_poner, cid, eid, "brillo", 3.0, 0.0, "elastica") is not None, "una curva que no existe se rechaza")
    ok(da_error(p.clave_curva, cid, eid, "brillo", 4.5, "suave") is not None, "clave_curva donde no hay clave: error")
    ok(da_error(p.clave_curva, cid, eid, "brillo", 3.0, "suave") is not None, "ponerle la que ya tiene: error (no gasta un «Deshacer»)")
    ok(claves_de(p, cid, eid, "brillo") == [[3.0, -0.1, "suave"], [6.0, 0.4, "resorte"], [8.0, 0.0]] and p.validar() == [], "y nada de eso cambió la lista")
    ok(p.clave_curva(cid, eid, "brillo", 8.0, "entra")[-1] == [8.0, 0.0, "entra"], "la última clave puede tener curva (vale si después se agrega otra)")

    # el valor animado (lo que muestra el panel): con la cuenta de la curva y el recorte del resorte
    lista = claves_de(p, cid, eid, "brillo")
    ok(abs(p.valor_animado(cid, eid, "brillo", 4.5) - cl.valor_en(lista, 4.5)) < 1e-9 and abs(p.valor_animado(cid, eid, "brillo", 4.5) - 0.15) < 1e-9,
       "valor_animado sigue la curva («suave» pasa por el medio a mitad de camino)", "%.4f" % p.valor_animado(cid, eid, "brillo", 4.5))
    p.clave_poner(cid, eid, "brillo", 8.0, -0.5)
    ok(min(p.valor_animado(cid, eid, "brillo", 6.0 + k / 50.0) for k in range(101)) == -0.5
       and min(cl.valor_en(claves_de(p, cid, eid, "brillo"), 6.0 + k / 50.0) for k in range(101)) < -0.55,
       "y el resorte se recorta en el mínimo del ajuste (−0,5) aunque la cuenta sola se pase")

    # el volumen: la ganancia de un tramo multiplica los valores y deja las curvas
    p.clave_poner(aid, "", "volumen", 2.0, 0.5, "sale")
    p.clave_poner(aid, "", "volumen", 6.0, 1.0)
    p.aplicar_a_tramo(1.0, 9.0, "ganancia", 2.0)
    vol = next(c for x in p.pistas if x["tipo"] == "audio" for c in x["clips"] if (c.get("claves") or {}).get("volumen"))["claves"]["volumen"]
    ok(vol == [[1.0, 1.0, "sale"], [5.0, 2.0]], "la ganancia de un tramo deja la curva del volumen", str(vol))
    ok(da_error(p.aplicar_a_tramo, 1.0, 9.0, "ganancia", 3.0) is not None, "y sigue avisando si se pasa del máximo")
    # dividir: las claves van en segundos de la fuente y sirven igual en las dos mitades
    lista = claves_de(p, cid, eid, "brillo")
    antes = len(p.pista("V1")["clips"])
    p.dividir(4.5)
    partes = p.pista("V1")["clips"]
    ok(len(partes) == antes + 1 and all(c["efectos"][0]["claves"]["brillo"] == lista for c in partes) and cl.tiene_curvas(lista),
       "dividir el clip en medio de una curva deja la lista entera, con curvas, en todas las partes", "%d partes" % len(partes))
    segunda = next(c for c in partes if c["inicio"] <= 5.0 < p.fin(c))
    ok(abs(p.valor_animado(segunda["id"], segunda["efectos"][0]["id"], "brillo", 5.0) - cl.valor_en(lista, 5.0, None, -0.5, 0.5)) < 1e-9,
       "y el valor después del corte no pega un salto")

    ok(p.validar() == [], "el proyecto quedó válido")


# ------------------------------------------------------------------ 4. exportar

def parte_exportar(carpeta):
    print("=== 4. lo que sale al exportar ===")
    import av
    from PIL import ImageStat
    import prueba_exportar as ex
    from motor import efectos, exportar

    def luz_por_cuadro(ruta):
        with av.open(ruta) as c:
            return [ImageStat.Stat(f.to_image().convert("L")).mean[0] for f in c.decode(c.streams.video[0])]

    video = ex.crear_fuente(os.path.join(carpeta, "fuente.mp4"), dur=6, fps=30)

    def exportado(nombre, curva, v0, v1):
        p, _, _ = ex.armar(video)
        cid = p.pista("V1")["clips"][0]["id"]
        eid = p.agregar_efecto(cid, "color_basico", {})
        p.clave_poner(cid, eid, "brillo", 1.0, v0, curva)
        p.clave_poner(cid, eid, "brillo", 5.0, v1)
        r = exportar.exportar(p, os.path.join(carpeta, nombre), nombre)
        return p, cid, eid, luz_por_cuadro(r["archivo"])

    _, _, _, plano = exportado("plano", None, 0.0, 0.0)                 # sin cambio de brillo: la luz propia del video
    _, _, _, recta = exportado("recta", None, -0.5, 0.5)                # todo el rango del ajuste, en línea recta: sirve de regla
    _, _, _, entra = exportado("entra", "entra", -0.3, 0.3)
    _, _, _, resorte = exportado("resorte", "resorte", 0.0, 0.45)
    n = min(len(plano), len(recta), len(entra), len(resorte))
    ok(n >= 170, "las cuatro exportaciones tienen sus cuadros", str(n))

    # La luz media de un cuadro no sube en proporción al brillo (lo oscuro y lo claro se saturan). Por eso se mide con una
    # regla: la exportación en línea recta, donde se sabe qué brillo tenía cada cuadro. De ahí sale qué brillo corresponde a
    # cuánta luz de más, y con eso se lee el brillo de los cuadros de las otras exportaciones.
    regla = sorted((recta[i] - plano[i], -0.5 + (i - 30) / 120.0) for i in range(30, 151))
    ok(all(b2 >= b1 - 0.02 for (_, b1), (_, b2) in zip(regla, regla[1:])), "en la recta, más brillo es más luz en cada cuadro (la regla sirve)")

    def brillo(serie, k):
        luz = serie[k] - plano[k]
        if luz <= regla[0][0]:
            return regla[0][1]
        for (l1, b1), (l2, b2) in zip(regla, regla[1:]):
            if luz <= l2:
                return b1 + (b2 - b1) * (luz - l1) / (l2 - l1) if l2 > l1 else b2
        return regla[-1][1]

    ok(abs(brillo(recta, 90)) < 0.01, "recta: a mitad de camino el brillo va por la mitad (0)", "%.3f" % brillo(recta, 90))
    ok(abs(brillo(entra, 90) - (-0.15)) < 0.03, "«suave al empezar»: a mitad de camino va por un cuarto (−0,15), como da la cuenta", "%.3f" % brillo(entra, 90))
    peor = max(abs(brillo(entra, i) - cl.valor_en([[1.0, -0.3, "entra"], [5.0, 0.3]], i / 30.0)) for i in range(35, 146, 5))
    ok(peor < 0.03, "y sigue la curva en todo el tramo, medido en los cuadros exportados", "peor diferencia %.3f" % peor)
    ok(abs(brillo(entra, 20) - (-0.3)) < 0.03 and abs(brillo(entra, 165) - 0.3) < 0.03, "antes de la primera clave y después de la última, el valor de la punta")

    # el resorte va de 0 a 0,45 y se pasaría a 0,53: el ajuste llega hasta 0,5. Se compara cuadro por cuadro con dos
    # exportaciones de brillo fijo: la del máximo del ajuste (no la puede superar) y la del valor de la clave (la tiene que superar)
    lista = [[1.0, 0.0, "resorte"], [5.0, 0.45]]
    libre = [cl.valor_en(lista, i / 30.0) for i in range(n)]
    _, _, _, maximo = exportado("maximo", None, 0.5, 0.5)
    _, _, _, en_clave = exportado("en-clave", None, 0.45, 0.45)
    pico = max(range(30, 151), key=lambda i: libre[i])
    ok(libre[pico] > 0.52, "la cuenta sola se pasa del máximo del ajuste", "llega a %.3f en el cuadro %d" % (libre[pico], pico))
    sobra = max(resorte[i] - maximo[i] for i in range(30, 151))
    ok(sobra < 0.6, "exportado, ningún cuadro tiene más luz que con el brillo al máximo (0,5)", "el que más se acerca: %+.2f" % sobra)
    ok(abs(resorte[pico] - maximo[pico]) < 0.6 and resorte[pico] - en_clave[pico] > 3.0,
       "y en el pico está en el máximo, por encima del valor de la clave (0,45): el rebote se ve",
       "%.1f; al máximo %.1f; en la clave %.1f" % (resorte[pico], maximo[pico], en_clave[pico]))
    expr = efectos.filtro_video("color_basico", {"brillo": 0.0, "contraste": 1.0, "saturacion": 1.0},
                                {"claves": {"brillo": lista}, "fuente_t": lambda var: var})
    ok("clip(" in expr and ",-0.5,0.5)" in expr, "la expresión lleva el recorte con el rango del ajuste", expr[:140])

    # el volumen animado: el rango es 0 a 4
    p2, _, _ = ex.armar(video)
    musica = ex.crear_musica(os.path.join(carpeta, "musica.wav"), dur=6)
    ex.agregar_audio_archivo(p2, musica)
    aid = next(x for x in p2.pistas if x["tipo"] == "audio" and x["id"] != "A1")["clips"][0]["id"]
    p2.clave_poner(aid, "", "volumen", 1.0, 0.2, "resorte")
    p2.clave_poner(aid, "", "volumen", 4.0, 3.9)
    r = exportar.exportar(p2, os.path.join(carpeta, "volumen"), "volumen")
    ok(os.path.getsize(r["archivo"]) > 10000, "un volumen con resorte cerca del máximo exporta sin error")


def main():
    carpeta = tempfile.mkdtemp(prefix="moviola-formato-")
    try:
        parte_version(carpeta)
        parte_ida_y_vuelta(carpeta)
        parte_editar()
        parte_exportar(carpeta)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
