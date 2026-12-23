# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Respuestas parciales (fase C): una edición devuelve los subtítulos y los objetos seguidos solo si cambiaron.

1. web/parcial.js solo, con Node: completa con la copia de la página si la versión coincide, y pide el proyecto entero si no.
2. Ediciones de verdad por la API (cortes, subtítulos, palabras, objetos, marcas de ritmo, deshacer, rehacer, errores): se va armando lo que
   tendría la página con las respuestas parciales, y en cada paso tiene que ser idéntico a proyecto_estado.
3. Una respuesta que se pierde: la página se da cuenta y pide el proyecto entero.
4. El peso: con una transcripción larga, un corte devuelve mucho menos que el proyecto entero.

Sin ventana. Necesita Node (si no está, la prueba lo dice y falla).

Uso:  python -I pruebas/prueba_parcial.py
"""

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ["EDITOR_SIN_GPU"] = "1"
TMPA = tempfile.mkdtemp(prefix="prueba-parcial-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMPA, "ajustes.json")

import app  # noqa: E402
import prueba_exportar as ex  # noqa: E402
import prueba_historial as ph  # noqa: E402

ok = ex.ok
PARCIAL_JS = os.path.join(RAIZ, "web", "parcial.js")

# Lo que hace la página con cada respuesta, en Node: completarParcial y, si falta algo, «pedir el proyecto entero» (aquí: tomar
# el estado completo que la prueba anotó para ese paso).
PLEGAR = r"""
const { completarParcial } = require(process.argv[2]);
const pasos = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
let local = null;
const salida = [];
for (const paso of pasos) {
  let pedidos = 0;
  if (paso.respuesta) {
    const r = completarParcial(paso.respuesta, local);
    local = r.proyecto;
    if (r.falta) { local = paso.entero; pedidos = 1; }
  }
  salida.push({ igual: JSON.stringify(orden(local)) === JSON.stringify(orden(paso.entero)), pedidos: pedidos });
}
function orden(x) {
  if (Array.isArray(x)) return x.map(orden);
  if (x && typeof x === 'object') { const o = {}; for (const k of Object.keys(x).sort()) o[k] = orden(x[k]); return o; }
  return x;
}
console.log(JSON.stringify(salida));
"""


def node():
    return shutil.which("node")


def correr_node(codigo, *args):
    ruta = os.path.join(TMPA, "plegar.js")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(codigo)
    r = subprocess.run([node(), ruta] + list(args), capture_output=True, text=True, encoding="utf-8", timeout=120)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


def solo_js():
    print("=== 1. web/parcial.js solo ===")
    codigo = r"""
const { completarParcial } = require(process.argv[2]);
const local = { versiones: { subtitulos: 5, objetos: 7, ritmo: 3 }, subtitulos: { frases: [1] }, objetos: { o1: {} }, ritmo: { s1: {} }, pistas: [1] };
const out = {};
let r = completarParcial({ parcial: true, versiones: { subtitulos: 5, objetos: 7, ritmo: 3 }, pistas: [2] }, local);
out.reusa = !r.falta && r.proyecto.subtitulos === local.subtitulos && r.proyecto.objetos === local.objetos && r.proyecto.ritmo === local.ritmo && r.proyecto.pistas[0] === 2 && !('parcial' in r.proyecto);
r = completarParcial({ parcial: true, versiones: { subtitulos: 6, objetos: 7, ritmo: 3 }, subtitulos: { frases: [9] }, pistas: [2] }, local);
out.trae = !r.falta && r.proyecto.subtitulos.frases[0] === 9 && r.proyecto.objetos === local.objetos && r.proyecto.ritmo === local.ritmo;
r = completarParcial({ parcial: true, versiones: { subtitulos: 5, objetos: 7, ritmo: 4 }, ritmo: { s2: {} }, pistas: [2] }, local);
out.trae_ritmo = !r.falta && r.proyecto.ritmo.s2 !== undefined && r.proyecto.subtitulos === local.subtitulos;
r = completarParcial({ parcial: true, versiones: { subtitulos: 5, objetos: 7, ritmo: 4 }, pistas: [2] }, local);
out.falta_ritmo = r.falta && r.proyecto.versiones.ritmo === -1 && r.proyecto.ritmo === local.ritmo;
r = completarParcial({ parcial: true, versiones: { subtitulos: 6, objetos: 7, ritmo: 3 }, pistas: [2] }, local);
out.falta = r.falta && r.proyecto.versiones.subtitulos === -1;
const siguiente = completarParcial({ parcial: true, versiones: { subtitulos: 6, objetos: 7, ritmo: 3 }, pistas: [3] }, r.proyecto);
out.sigue_faltando = siguiente.falta;
r = completarParcial({ parcial: true, versiones: { subtitulos: 1, objetos: 1, ritmo: 1 }, pistas: [] }, null);
out.sin_local = r.falta && Array.isArray(r.proyecto.subtitulos.frases) && Object.keys(r.proyecto.ritmo).length === 0;
const entero = { versiones: { subtitulos: 1 }, subtitulos: {}, pistas: [] };
r = completarParcial(entero, local);
out.entero = !r.falta && r.proyecto === entero;
console.log(JSON.stringify(out));
"""
    r = correr_node(codigo, PARCIAL_JS)
    ok(r["reusa"], "misma versión: usa la copia de la página y saca la marca «parcial»")
    ok(r["trae"], "lo que vino en la respuesta se usa")
    ok(r["trae_ritmo"] and r["falta_ritmo"], "las marcas de ritmo viajan igual: se usan si vinieron, y si cambiaron y no vinieron se pide todo")
    ok(r["falta"], "otra versión y sin la parte: pide el proyecto entero")
    ok(r["sigue_faltando"], "y hasta que llegue, la próxima parcial tampoco se da por buena")
    ok(r["sin_local"], "sin copia en la página: pide el proyecto entero")
    ok(r["entero"], "una respuesta entera pasa tal cual")


def armar_api():
    src = ex.crear_fuente(os.path.join(ex.TMP, "src.mp4"), dur=60)
    api = app.API()
    api.cache = os.path.join(TMPA, "cache")
    app.crear_servidor(api)
    api.abrir(src)
    # una transcripción larga (lo que hace pesada la respuesta)
    ph.transcripcion(api.proyecto, 150, 6)
    api.proyecto._deshacer, api.proyecto._rehacer = [], []
    return api


def edicion(api, az):
    p = api.proyecto
    dur = p.duracion()
    t = lambda: round(az.uniform(0.2, max(0.3, dur - 0.2)), 3)          # noqa: E731
    clips = ph.clips(p)
    c = az.choice(clips)
    frases = p.subtitulos["frases"]
    pals = p.subtitulos["palabras"]
    ops = [("dividir", (t(),)), ("dividir", (t(),)), ("borrar_rango", (lambda a: (a, round(a + 0.5, 3)))(t())),
           ("mover_clip", (c["id"], t())), ("fade", (c["id"], "in", 0.5)), ("volumen", (c["id"], 0.8)),
           ("subtitulo_agregar", (lambda a: (a, round(a + 0.5, 3), "nueva"))(t())),
           ("subtitulos_estilo", ({"tamano": az.randint(20, 80)},)),
           ("objeto_poner", ("s1", {"s": 1.0, "puntos": [[0.5, 0.5, 1]]}, [[0.0, 0.1, 0.1, 0.4, 0.4], [1.0, 0.2, 0.2, 0.5, 0.5]], 10)),
           ("deshacer", ()), ("deshacer", ()), ("rehacer", ()),
           ("eliminar_clip", ("c999",))]                         # falla: devuelve el proyecto entero
    sonoros = [x for pista in p.pistas if pista["tipo"] == "audio" for x in pista["clips"]]
    if sonoros:
        s = az.choice(sonoros)
        ops += [("ritmo_marca", (s["id"], round(az.uniform(s["inicio"], p.fin(s)), 3))), ("ritmo_marca", (s["id"], round(az.uniform(s["inicio"], p.fin(s)), 3))),
                ("ritmo_doble", (s["id"],)), ("ritmo_mitad", (s["id"],)), ("ritmo_quitar", (s["id"],))]
    if frases:
        ops.append(("subtitulo_cambiar", (az.choice(frases)["id"], {"texto": "cambiada"})))
    if pals:
        ops.append(("palabra_cambiar", (az.choice(pals)["id"], "otra")))
    if p.objetos:
        ops.append(("objeto_nombre", (az.choice(sorted(p.objetos)), "pelota")))
    return az.choice(ops)


def por_la_api(n=120, perder=None):
    api = armar_api()
    az = random.Random(5)
    pasos = [{"respuesta": api.proyecto_estado()["proyecto"], "entero": api.proyecto_estado()["proyecto"]}]
    tamanos = {"parcial": [], "entero": []}
    for i in range(n):
        nombre, args = edicion(api, az)
        r = api._editar(nombre, *args)
        entero = api.proyecto_estado()["proyecto"]
        resp = r.get("proyecto")
        if resp is not None and nombre == "dividir" and "error" not in r:
            tamanos["parcial"].append(len(json.dumps(resp)))
            tamanos["entero"].append(len(json.dumps(entero)))
        if perder is not None and i in perder:
            resp = None                                  # la respuesta no llegó a la página
        pasos.append({"respuesta": resp, "entero": entero, "nombre": nombre})
    ruta = os.path.join(TMPA, "pasos.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(pasos, f)
    return correr_node(PLEGAR, PARCIAL_JS, ruta), pasos, tamanos


def main():
    if not node():
        ok(False, "Node está instalado (hace falta para probar web/parcial.js)")
        print("FALLARON 1")
        return 1
    solo_js()

    print("=== 2. ediciones de verdad: lo que arma la página es idéntico a proyecto_estado ===")
    res, pasos, tamanos = por_la_api()
    malos = [i for i, x in enumerate(res) if not x["igual"]]
    parciales = sum(1 for p in pasos if p["respuesta"] and p["respuesta"].get("parcial"))
    sin_subs = sum(1 for p in pasos if p["respuesta"] and p["respuesta"].get("parcial") and "subtitulos" not in p["respuesta"])
    ok(not malos, "en cada uno de los %d pasos, lo armado con respuestas parciales es igual al proyecto entero" % len(res),
       "distintos en %s" % [(i, pasos[i].get("nombre")) for i in malos[:5]])
    ok(sum(x["pedidos"] for x in res) == 0, "sin respuestas perdidas, nunca hace falta pedir el proyecto entero",
       str(sum(x["pedidos"] for x in res)))
    ok(parciales > 60 and sin_subs > 30, "la mayoría de las respuestas son parciales y muchas no traen los subtítulos",
       "%d parciales, %d sin subtítulos" % (parciales, sin_subs))
    fallida = [p for p in pasos if p.get("nombre") == "eliminar_clip"]
    ok(fallida and all(not p["respuesta"].get("parcial") and "subtitulos" in p["respuesta"] for p in fallida),
       "una edición que falla devuelve el proyecto entero, como antes")

    print("=== 3. una respuesta que se pierde ===")
    api = armar_api()
    entero = lambda: api.proyecto_estado()["proyecto"]          # noqa: E731
    pasos = [{"respuesta": entero(), "entero": entero()}]
    w = api.proyecto.subtitulos["palabras"][3]["id"]
    for nombre, args, llega in (("palabra_cambiar", (w, "perdida"), False),       # cambia los subtítulos y no llega
                                ("dividir", (10.0,), True),                        # un corte: no trae los subtítulos
                                ("dividir", (20.0,), True),
                                ("deshacer", (), True)):
        r = api._editar(nombre, *args)
        pasos.append({"respuesta": r["proyecto"] if llega else None, "entero": entero(), "nombre": nombre})
    ok(pasos[2]["respuesta"].get("parcial") and "subtitulos" not in pasos[2]["respuesta"], "(el corte vino sin los subtítulos)")
    ruta = os.path.join(TMPA, "perdida.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(pasos, f)
    res = correr_node(PLEGAR, PARCIAL_JS, ruta)
    ok(res[2]["pedidos"] == 1, "la página se da cuenta en la respuesta siguiente y pide el proyecto entero", str([x["pedidos"] for x in res]))
    ok(all(x["igual"] for i, x in enumerate(res) if i != 1), "y después de cada respuesta que sí llegó, lo que muestra es el proyecto de verdad",
       str([x["igual"] for x in res]))
    ok(sum(x["pedidos"] for x in res) == 1, "lo pide una sola vez")

    print("=== 4. el peso ===")
    if tamanos["parcial"]:
        a = sum(tamanos["parcial"]) / len(tamanos["parcial"])
        b = sum(tamanos["entero"]) / len(tamanos["entero"])
        ok(a < b / 4, "un corte devuelve menos de la cuarta parte del proyecto entero", "%.0f KB contra %.0f KB" % (a / 1024, b / 1024))
    else:
        ok(False, "hubo cortes para medir")
    print()
    print("TODO BIEN" if not ex.fallos else f"FALLARON {len(ex.fallos)}: " + ", ".join(ex.fallos))
    return 0 if not ex.fallos else 1


if __name__ == "__main__":
    sys.exit(main())
