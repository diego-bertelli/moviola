# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Regresion de la auditoria de diciembre de 2026 (la 1.2.3 leida por otra cuenta de Claude). Sin ventana.

Uso:  python -I pruebas/prueba_auditoria_123.py

Cada parte cierra un hallazgo del informe: S1 (filtros de FFmpeg desde un .moviola ajeno), S2 (rutas de red), S3/S4 (servidor),
T2 (deshacer despues de sacar un medio), T3/T5/T9 (la copia de recuperacion), T4 (la copia del proyecto sin objetos), T6 (cerrar
con algo que perder), T8 (guardar seguro), C1 (mas de 32 medios) y las rutas relativas del proyecto.
"""

import http.client
import json
import os
import shutil
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ["EDITOR_SIN_GPU"] = "1"
DATOS = tempfile.mkdtemp(prefix="prueba-auditoria-123-")
os.environ["EDITOR_AJUSTES"] = os.path.join(DATOS, "ajustes.json")

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402
from motor import proyecto as pr  # noqa: E402
from motor import efectos as fx  # noqa: E402
from motor import exportar  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def guardar_json(ruta, d):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(d, f)


class Espia:
    """Mientras dura, anota cada vez que se le pregunta algo al sistema por una ruta de red: si existe, qué es, abrirla o
    copiarla. En Windows cualquiera de esas preguntas ya conecta con el servidor y le presenta las credenciales de la sesión."""

    def __enter__(self):
        import builtins
        self.vistos, self._antes = [], []
        for modulo, nombres in ((os.path, ("isfile", "exists", "isdir", "getmtime", "getsize", "realpath")),
                                (os, ("stat", "lstat", "listdir", "scandir")), (builtins, ("open",)),
                                (shutil, ("copyfile", "copy", "copy2"))):
            for n in nombres:
                self._antes.append((modulo, n, getattr(modulo, n)))
                setattr(modulo, n, self._anotando(n, getattr(modulo, n)))
        return self

    def _anotando(self, nombre, original):
        def f(*a, **k):
            for x in a[:2]:
                if isinstance(x, (str, bytes)) or hasattr(x, "__fspath__"):
                    ruta = os.fsdecode(x)
                    if pr.es_ruta_de_red(ruta):
                        self.vistos.append("%s(%s)" % (nombre, ruta))
            return original(*a, **k)
        return f

    def __exit__(self, *a):
        for modulo, n, original in reversed(self._antes):
            setattr(modulo, n, original)


def pedido(srv, metodo, ruta, cabeceras=None, cuerpo=b"", esperar=10):
    c = http.client.HTTPConnection("127.0.0.1", srv.puerto, timeout=esperar)
    c.putrequest(metodo, ruta, skip_host=True)
    c.putheader("Host", "127.0.0.1:%d" % srv.puerto)
    for k, v in (cabeceras or {}).items():
        c.putheader(k, v)
    c.endheaders(cuerpo or None)
    r = c.getresponse()
    r.read()
    c.close()
    return r.status


def main():
    src = ex.crear_fuente(os.path.join(ex.TMP, "src.mp4"), dur=6)
    otro = ex.crear_fuente(os.path.join(ex.TMP, "otro.mp4"), dur=4)
    p, fid, _ = ex.armar(src)
    base = p.a_dict()

    print("=== S1. un .moviola ajeno no mete filtros en FFmpeg ===")
    for campo, valor in (("curva_in", "tri,ametadata=mode=print:file=/Users/Public/x.txt"), ("curva_out", "nada"),
                         ("color_fundido", "rojo"), ("mantener_tono", "si"),
                         ("transicion", {"tipo": "fundido", "duracion": "1"}), ("efectos", ["texto"])):
        d = json.loads(json.dumps(base))
        d["pistas"][1 if campo in ("curva_in", "curva_out") else 0]["clips"][0][campo] = valor
        q = pr.Proyecto.cargar_dict(d)
        ok(bool(q.validar()), "%s con un valor fuera de su lista: el proyecto se rechaza" % campo, str(q.validar()[:1]))
    d = json.loads(json.dumps(base))
    d["pistas"][0]["clips"][0]["interpolar"] = "minterpolate,ametadata"
    ok(pr.Proyecto.cargar_dict(d).pistas[0]["clips"][0]["interpolar"] is False, "interpolar con otro valor: queda apagado")
    api = app.API()
    api.cache = os.path.join(tempfile.mkdtemp(), "cache")
    srv = app.crear_servidor(api)
    d = json.loads(json.dumps(base))
    d["pistas"][1]["clips"][0]["fade_in"] = 1.0
    d["pistas"][1]["clips"][0]["curva_in"] = "tri,ametadata=mode=print:file=" + os.path.join(ex.TMP, "inyectado.txt").replace("\\", "/")
    malo = os.path.join(ex.TMP, "malo.moviola")
    guardar_json(malo, d)
    r = api.abrir_proyecto(malo)
    ok("error" in r and api.proyecto is None, "abrirlo en la ventana: «dañado», y no queda nada abierto", r.get("error"))
    viejo = pr.Proyecto.cargar_dict(json.loads(json.dumps(base)))
    ok(viejo.pistas[1]["clips"][0]["curva_in"] == "tri", "un proyecto viejo sin esos campos toma los valores de siempre")

    print("=== S2. rutas de red ===")
    for ruta, red in ((r"\\192.0.2.10\x\a.mp4", True), ("//192.0.2.10/x/a.mp4", True), (r"\\?\UNC\srv\x\a.mp4", True),
                      (r"C:\videos\a.mp4", False), ("a.mp4", False)):
        ok(pr.es_ruta_de_red(ruta) == red, "%s %s de red" % (ruta, "es" if red else "no es"))
    d = json.loads(json.dumps(base))
    next(iter(d["fuentes"].values()))["ruta"] = r"\\192.0.2.10\x\a.mp4"
    red = os.path.join(ex.TMP, "red.moviola")
    guardar_json(red, d)
    original = app.os.path.isfile
    preguntados = []
    app.os.path.isfile = lambda x: preguntados.append(x) or original(x)
    try:
        r = api.abrir_proyecto(red)
    finally:
        app.os.path.isfile = original
    ok("error" in r and "red" in r["error"], "un proyecto con una ruta de red no se abre, con un mensaje claro", r.get("error"))
    ok(not any(pr.es_ruta_de_red(x) for x in preguntados), "y nunca se pregunta si ese archivo existe (eso ya conecta con el servidor)",
       str([x for x in preguntados if pr.es_ruta_de_red(x)]))
    from motor import lotes
    try:
        lotes._abrir_moviola(red)
        ok(False, "los presets tambien lo rechazan")
    except lotes.ErrorLote as e:
        ok("red" in str(e), "los presets tambien lo rechazan", str(e))

    # Los archivos de los efectos (un logo, una LUT, una imagen de fondo, una animación) también pueden venir de red en un proyecto
    # ajeno. El proyecto se abre igual, pero a ese archivo no se le pregunta nada, ni si existe: ni al abrir, ni en el visor, ni al
    # exportar. Y elegir uno de red no se puede.
    from PIL import Image
    import animacion_de_prueba as ap
    from motor import fondo as fondo_mod
    with Espia() as espia:
        os.path.isfile(r"\\192.0.2.10\x\a.png")
        os.path.exists("//192.0.2.10/x/a.png")
    ok(any("isfile" in v and "\\" in v for v in espia.vistos) and any("exists" in v and "//" in v for v in espia.vistos),
       "(el espía de la prueba ve cuando sí se pregunta por una ruta de red)", str(espia.vistos))
    locales = os.path.join(ex.TMP, "de-los-efectos")
    os.makedirs(locales)
    logo, lut = os.path.join(locales, "logo.png"), os.path.join(locales, "color.cube")
    Image.new("RGBA", (40, 20), (255, 0, 0, 255)).save(logo)
    with open(lut, "w", encoding="ascii") as f:
        f.write("LUT_3D_SIZE 2\n" + "".join("%d %d %d\n" % (r, g, b) for b in (0, 1) for g in (0, 1) for r in (0, 1)))
    caja = ap.caja(os.path.join(locales, "caja.json"))
    CASOS = (("superponer", {"archivo": logo}, "archivo"), ("lut", {"archivo": lut}, "archivo"),
             ("quitar_fondo", {"fondo": "imagen", "imagen": logo}, "imagen"),
             ("quitar_fondo_ia", {"fondo": "imagen", "imagen": logo}, "imagen"), ("animacion", {"archivo": caja}, "archivo"))

    def de_red(local, forma=0):
        return (r"\\192.0.2.10\x\%s", "//192.0.2.10/x/%s")[forma] % os.path.basename(local)

    p, fid, _ = ex.armar(src)
    cid = p.pistas[0]["clips"][0]["id"]
    eids, rechazos = {}, []
    with Espia() as espia:
        for tipo, params, clave in CASOS:
            eids[tipo] = p.agregar_efecto(cid, tipo, params)                # con un archivo de esta PC entra
            for forma in (0, 1):
                for intento in (lambda: p.agregar_efecto(cid, tipo, dict(params, **{clave: de_red(params[clave], forma)})),
                                lambda: p.cambiar_efecto(cid, eids[tipo], {clave: de_red(params[clave], forma)})):
                    try:
                        intento()
                        rechazos.append("%s: entró" % tipo)
                    except pr.ErrorEdicion as e:
                        if "carpeta de red" not in str(e):
                            rechazos.append("%s: %s" % (tipo, e))
    ok(not rechazos and not p.validar() and len(p.pistas[0]["clips"][0]["efectos"]) == len(CASOS),
       "elegir para un efecto un archivo de una carpeta de red no se puede (logo, LUT, imagen de fondo, animación)", str(rechazos[:2]))
    ok(not espia.vistos, "y se rechaza sin preguntarle nada al sistema por esa ruta", str(espia.vistos[:2]))

    limpio = p.a_dict()
    ajeno = json.loads(json.dumps(limpio))
    for e in ajeno["pistas"][0]["clips"][0]["efectos"]:
        clave = next(c for t, _, c in CASOS if t == e["tipo"])
        e["params"][clave] = de_red(e["params"][clave], len(e["id"]) % 2)
    red_efectos = os.path.join(ex.TMP, "red-efectos.moviola")
    guardar_json(red_efectos, ajeno)
    ok(pr.revisar_datos(ajeno) is None and not pr.Proyecto.cargar_dict(json.loads(json.dumps(ajeno))).validar(),
       "un proyecto con esos archivos en una carpeta de red se puede abrir (los archivos se eligen de nuevo adentro)")
    with Espia() as espia:
        r = api.abrir_proyecto(red_efectos)
        abierto = "error" not in r and api.proyecto is not None and len(api.proyecto.pistas[0]["clips"][0]["efectos"]) == len(CASOS)
        ok(abierto, "abrirlo en la ventana: se abre, con sus efectos", str(r.get("error")))
        r = api.imagen_efecto(cid, eids["superponer"])
        ok("carpeta de red" in r.get("error", "") and "logo.png" in r["error"], "el visor no muestra ese logo, y dice por qué", str(r))
        r = api.objeto_pegar_logo(cid, eids["superponer"], "o1")
        ok("carpeta de red" in r.get("error", ""), "«Pegar a un objeto» no abre ese logo", str(r))
        r = api.animacion_efecto(cid, eids["animacion"])
        ok("carpeta de red" in r.get("error", ""), "la animación no se lee", str(r))
        r = api.fondo_cuadro(0.5, {"fondo": "imagen", "imagen": de_red(logo)})
        ok("error" in r, "«Ver cómo queda en este cuadro» con una imagen de fondo de red no sale", str(r.get("error")))
        try:
            fondo_mod.Fondo({"fondo": "imagen", "imagen": de_red(logo, 1)}, 64, 36)
            ok(False, "el que arma el fondo no abre una imagen de red")
        except fondo_mod.ErrorFondo as e:
            ok("carpeta de red" in str(e) and "logo.png" in str(e), "el que arma el fondo no abre una imagen de red", str(e))
        try:
            lotes._abrir_moviola(red_efectos)
            ok(True, "un preset hecho con ese proyecto se puede leer")
        except lotes.ErrorLote as e:
            ok(False, "un preset hecho con ese proyecto se puede leer", str(e))
        # exportar: cada efecto por separado, para pasar por cada lugar que abre un archivo
        for tipo, params, clave in CASOS:
            d = json.loads(json.dumps(limpio))
            d["pistas"][0]["clips"][0]["efectos"] = [dict(e, params=dict(e["params"], **{clave: de_red(params[clave], 1)}))
                                                     for e in d["pistas"][0]["clips"][0]["efectos"] if e["tipo"] == tipo]
            q = pr.Proyecto.cargar_dict(d)
            try:
                ex.exportar_a(q, "red-" + tipo)
                ok(False, "exportar con «%s» de una carpeta de red: no sale" % fx.definicion(tipo)["nombre"])
            except exportar.ExportError as e:
                ok("carpeta de red" in str(e), "exportar con «%s» de una carpeta de red: no sale, y dice por qué" % fx.definicion(tipo)["nombre"], str(e)[:150])
    ok(not espia.vistos, "en todo eso (abrir, el visor, el fondo, el preset y exportar) nunca se le preguntó nada al sistema por una ruta de red",
       str(espia.vistos[:3]))

    print("=== T2. deshacer despues de sacar un medio ===")
    p, fid, _ = ex.armar(src)
    with ex.Video(otro) as v:
        info, tiempos = v.info(), v.tabla_tiempos()
    fb = p.agregar_fuente(otro, "video", info["duracion"], tiempos, info["pistas_audio"], inicio=info["inicio"])
    p.insertar_fuente(fb)
    p.deshacer()
    p.quitar_fuente(fb)
    if p.puede_rehacer():
        p.rehacer()
    ok(not p.validar() and fb not in p.fuentes, "rehacer no vuelve a poner clips de un archivo que ya no esta", str(p.validar()[:1]))
    while p.puede_deshacer():
        p.deshacer()
        ok(not p.validar(), "y ningun deshacer deja un proyecto invalido", str(p.validar()[:1]))
    ruta_t2 = os.path.join(ex.TMP, "t2.moviola")
    p.guardar(ruta_t2)
    ok(not pr.Proyecto.cargar(ruta_t2).validar(), "lo guardado se vuelve a abrir")

    print("=== T4. una sola copia del proyecto, con los objetos ===")
    p, fid, _ = ex.armar(src)
    p.objetos = {"o1": {"id": "o1", "nombre": "x", "fuente": fid, "marca": {}, "tasa": 5, "pista": []}}
    c = p.instantanea()
    ok(c.objetos == p.objetos and c.objetos is not p.objetos and c.pistas == p.pistas and c.pistas is not p.pistas
       and not c.puede_deshacer(), "instantanea() copia pistas, subtitulos y objetos, sin historial")
    api.proyecto = p
    ok(api._copia_del_proyecto().objetos == p.objetos, "y es la que usan la aplicacion (exportar, presets, escenas)")
    api.proyecto = None

    print("=== T8. guardar ===")
    ruta_g = os.path.join(ex.TMP, "guardado.moviola")
    p.guardar(ruta_g)
    p.guardar(ruta_g, copia_previa=True)
    ok(os.path.isfile(ruta_g + ".bak"), "con copia_previa, el guardado anterior queda como .bak")
    ok(not [x for x in os.listdir(ex.TMP) if x.endswith(".tmp")], "y no quedan temporales")

    print("=== rutas relativas ===")
    viejo_dir = os.path.join(ex.TMP, "proy-viejo")
    os.makedirs(os.path.join(viejo_dir, "medios"))
    shutil.copy(src, os.path.join(viejo_dir, "medios", "clip.mp4"))
    p, fid, _ = ex.armar(os.path.join(viejo_dir, "medios", "clip.mp4"))
    p.guardar(os.path.join(viejo_dir, "p.moviola"))
    nuevo_dir = os.path.join(ex.TMP, "proy-movido")
    shutil.move(viejo_dir, nuevo_dir)
    r = api.abrir_proyecto(os.path.join(nuevo_dir, "p.moviola"))
    ok(not r.get("error") and os.path.normcase(next(iter(api.proyecto.fuentes.values()))["ruta"]) ==
       os.path.normcase(os.path.join(nuevo_dir, "medios", "clip.mp4")),
       "se movio la carpeta del proyecto (con subcarpetas): encuentra sus archivos", r.get("error"))

    print("=== T3, T5, T9. la copia de recuperacion ===")
    ok(app._proceso_vivo(os.getpid()) and not app._proceso_vivo(4000000), "sabe si un proceso sigue vivo")
    ok(api._ruta_recuperacion().endswith("recuperacion-%d.moviola" % os.getpid()), "cada Moviola escribe su propia copia")
    origen = os.path.join(ex.TMP, "trabajo.moviola")
    p, fid, _ = ex.armar(src)
    p.guardar(origen)
    p.dividir(2.0)
    ajena = os.path.join(DATOS, "recuperacion-4000000.moviola")       # de una Moviola que ya no esta abierta
    p.guardar(ajena, extra={"recuperacion_de": origen})
    propia = api._ruta_recuperacion()
    p.guardar(propia)
    r = api.recientes()
    ok(r["recuperacion"] and r["recuperacion"]["nombre"] == "trabajo.moviola", "ofrece la copia de un cierre anterior, con el nombre del proyecto",
       str(r["recuperacion"]))
    ok(api._recuperaciones_ajenas() == [ajena], "y no ofrece la de esta misma ventana", str(api._recuperaciones_ajenas()))
    os.remove(propia)
    r2 = api.abrir(otro)
    ok(not r2.get("error") and os.path.isfile(ajena), "abrir otro archivo NO borra la copia de un cierre anterior (T3)")
    api.recientes()
    d = api.abrir_recuperacion()
    ok(not d.get("error") and d["proyecto"]["sin_guardar"] and api.ruta_proyecto == origen,
       "recuperarla: queda sin guardar, pero «Guardar» vuelve a su proyecto (T9)", str(d.get("error") or api.ruta_proyecto))
    ok(not os.path.isfile(ajena) and os.path.isfile(propia), "la copia vieja pasa a ser la de esta ventana")
    ok(api.motivo_para_no_cerrar() and "sin guardar" in api.motivo_para_no_cerrar(), "cerrar con cambios sin guardar pregunta (T6)",
       api.motivo_para_no_cerrar())
    api.guardar_proyecto()
    ok(not os.path.isfile(propia) and api.motivo_para_no_cerrar() is None, "al guardar: se borra la copia y cerrar no pregunta")
    ok(os.path.isfile(origen + ".bak"), "y el guardado anterior quedo como .bak")
    p.guardar(ajena)
    api.recientes()
    api.descartar_recuperacion()
    ok(not os.path.isfile(ajena), "descartar borra la copia ofrecida")

    print("=== S1 en cada campo de texto (mejora 22) ===")
    p, fid, _ = ex.armar(src)
    p.dividir(3.0)
    puestos = 0
    for tipo, dfx in fx.catalogo().items():
        if dfx.get("requiere") or any(x["tipo"] in ("archivo", "imagen", "objeto") for x in dfx["params"]):
            continue
        try:
            p.agregar_efecto(p.pista("V1" if dfx["categoria"] == "video" else "A1")["clips"][0]["id"], tipo, {})
            puestos += 1
        except pr.ErrorEdicion:
            pass
    base_fx = p.a_dict()

    def hojas(x, camino=()):
        if isinstance(x, dict):
            for k, v in x.items():
                yield from hojas(v, camino + (k,))
        elif isinstance(x, list):
            for i, v in enumerate(x):
                yield from hojas(v, camino + (i,))
        elif isinstance(x, str):
            yield camino
    caminos = [("pistas",) + c for c in hojas(base_fx["pistas"])] + [("salida",) + c for c in hojas(base_fx.get("salida", {}))]
    llegan, probados = [], 0
    for c in caminos:
        d = json.loads(json.dumps(base_fx))
        x = d
        for k in c[:-1]:
            x = x[k]
        x[c[-1]] = "HOSTIL,amovie=x.wav"
        q = pr.Proyecto.cargar_dict(d)
        if q.validar():
            continue
        try:
            g = exportar._Plan(q, "original", "recortar", (0.5, 0.5), None, True, True, trabajo=tempfile.mkdtemp()).grafo()
        except exportar.ExportError:
            continue
        probados += 1
        if "HOSTIL" in g or "amovie" in g:
            llegan.append("/".join(map(str, c)))
    ok(puestos >= 20 and len(caminos) >= 50 and not llegan,
       "texto hostil en cada uno de los %d campos de texto (%d efectos puestos): ninguno llega al grafo de FFmpeg" % (len(caminos), puestos),
       "%d armaron grafo; llegan: %s" % (probados, llegan[:5]))

    print("=== N4. version de FFmpeg ===")
    viejo_v = list(app._FFMPEG_VERSION)
    try:
        app._FFMPEG_VERSION[:] = ["6.1.1-3ubuntu5" if os.name == "nt" else "5.1.6-0+deb12u1"]     # el minimo: 7 en Windows, 6 en Linux
        ok(bool(app._ffmpeg_viejo()), "un FFmpeg anterior al minimo se avisa", app._ffmpeg_viejo())
        r = api.exportar_iniciar({"formato": "original", "carpeta": ex.TMP, "nombre": "x"})
        ok("anterior" in (r.get("error") or "") or "versión" in (r.get("error") or ""), "y exportar no arranca, con ese mensaje", r.get("error"))
        for v in ("7.1.1-full_build-www.gyan.dev", "n8.0", "N-118520-g1a2b3c", ""):
            app._FFMPEG_VERSION[:] = [v]
            ok(app._ffmpeg_viejo() is None, "«%s» no se avisa" % v)
    finally:
        app._FFMPEG_VERSION[:] = viejo_v

    print("=== N5 y N6. contadores de ids ===")
    p, fid, _ = ex.armar(src)
    p.dividir(2.0)
    p.dividir(4.0)
    d = p.a_dict()
    d["n"] = {"clip": 0, "grupo": 0, "fuente": 0}
    q = pr.Proyecto.cargar_dict(d)
    q.dividir(1.0)
    ids = [c["id"] for pi in q.pistas for c in pi["clips"]]
    ok(not q.validar() and len(ids) == len(set(ids)), "contadores en cero: el corte siguiente no repite un id", str(q.validar()[:1]))
    ruta_n = os.path.join(ex.TMP, "contadores.moviola")
    q.guardar(ruta_n)
    ok(not pr.Proyecto.cargar(ruta_n).validar(), "y lo guardado se vuelve a abrir")
    d["n"] = {"clip": "diez", "grupo": None}
    q = pr.Proyecto.cargar_dict(d)
    try:
        q.dividir(1.5)
        ok(not q.validar(), "texto en un contador: se puede seguir editando")
    except TypeError as e:
        ok(False, "texto en un contador: se puede seguir editando", repr(e))
    c = p.instantanea()
    c.borrar_rangos([(0.5, 1.0)])
    ids = [x["id"] for pi in c.pistas for x in pi["clips"]]
    ok(len(ids) == len(set(ids)), "una copia de trabajo (presets, silencios) no repite ids", str(ids))

    print("=== N7. ganchos de prueba ===")
    import motor
    ok(motor.gancho_de_prueba("EDITOR_SIN_GPU") == "1", "corriendo desde el codigo, las pruebas pueden usarlos")
    raiz_vieja = motor._AQUI
    copia = tempfile.mkdtemp(prefix="repartida-")
    open(os.path.join(copia, ".moviola-instalado"), "w").close()
    motor._AQUI = copia
    try:
        os.environ["MOVIOLA_DEEPFILTER"] = sys.executable
        from motor import limpiar_voz, separar as sep_mod
        ok(motor.es_copia_repartida() and limpiar_voz.buscar() != sys.executable,
           "en una copia instalada, MOVIOLA_DEEPFILTER no hace ejecutar otro programa")
        os.environ[sep_mod.ENV] = os.path.join(AQUI, "falso_separar.py")
        ok(sep_mod.buscar() != os.environ[sep_mod.ENV], "ni MOVIOLA_SEPARAR cargar un .py")
    finally:
        motor._AQUI = raiz_vieja
        os.environ.pop("MOVIOLA_DEEPFILTER", None)

    print("=== W1. recargar la pagina ===")
    api_w = app.API()
    api_w.cache = os.path.join(tempfile.mkdtemp(), "cache")
    app.crear_servidor(api_w)
    ok(api_w.retomar().get("nada"), "sin nada abierto, no hay que retomar")
    api_w.abrir(src)
    api_w._editar("dividir", 2.0)
    d = api_w.retomar()
    ok(not d.get("error") and d.get("ruta") == os.path.abspath(src) and len(d["proyecto"]["pistas"][0]["clips"]) == 2
       and d["proyecto"]["sin_guardar"] and d.get("url"), "con un video abierto y un corte: devuelve el video y el proyecto con el corte",
       str({k: d.get(k) for k in ("error", "ruta")}))
    api_w.cerrar()

    print("=== N1. programas por nombre suelto ===")
    import glob
    import re
    sueltos = []
    for f in [os.path.join(RAIZ, "app.py"), os.path.join(RAIZ, "moviola.py")] + glob.glob(os.path.join(RAIZ, "motor", "*.py")):
        for i, linea in enumerate(open(f, encoding="utf-8"), 1):
            # un nombre de programa como primer elemento de una lista de argumentos: ["ffmpeg", ...] o una linea que empieza con «"ffmpeg",»
            if re.search(r"""(\[\s*|^\s*)["'](ffmpeg|ffprobe|powershell|explorer|notepad|yt-dlp|deep-filter|whisper-cli)(\.exe)?["']\s*,""", linea):
                sueltos.append("%s:%d" % (os.path.basename(f), i))
    ok(not sueltos, "ningun programa externo se ejecuta por nombre suelto", str(sueltos[:6]))

    print("=== servidor ===")
    urls = [srv.publicar_extra(os.path.join(ex.TMP, "medio%02d.mp4" % i)) for i in range(40)]
    shutil.copy(src, os.path.join(ex.TMP, "medio00.mp4"))
    camino = urls[0].split(str(srv.puerto), 1)[1]
    ok(pedido(srv, "GET", camino) == 200, "con 40 medios publicados, el primero se sigue sirviendo (C1)")
    ok(pedido(srv, "GET", camino, {"Sec-Fetch-Site": "cross-site"}) == 403, "un pedido desde otro sitio del navegador se rechaza (S3)")
    t0 = time.time()
    s = pedido(srv, "POST", "/token-falso/api/abrir", {"Content-Type": "application/json", "Content-Length": "16000000"})
    ok(s == 404 and time.time() - t0 < 5, "sin el token, un POST enorme se rechaza sin esperar su cuerpo (S4)", "%s en %.1f s" % (s, time.time() - t0))
    s, = (pedido(srv, "POST", "/%s/api/recientes" % srv.token, {"Content-Type": "application/json", "Content-Length": "2"}, b"[]"),)
    ok(s == 200, "con el token, la API sigue andando")
    srv.cerrar()

    print()
    if fallos:
        print("FALLARON %d: %s" % (len(fallos), ", ".join(fallos)))
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
