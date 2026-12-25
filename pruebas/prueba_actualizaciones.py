# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Buscar versiones nuevas: la comparación, lo que se hace con la respuesta de GitHub y que sin un «sí» no se consulte nada.

Uso:  python -I pruebas/prueba_actualizaciones.py

No usa internet: el pedido se reemplaza.
"""

import json
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
TMP = tempfile.mkdtemp(prefix="prueba-actualizaciones-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

import app  # noqa: E402
import api.sistema as sistema  # noqa: E402
from motor import actualizaciones as ac  # noqa: E402

fallos = []
pedidos = []
respuesta = {"texto": b""}


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (("   " + extra) if extra else ""))
    if not cond:
        fallos.append(etiqueta)


def pedir_falso():
    pedidos.append(1)
    if isinstance(respuesta["texto"], Exception):
        raise respuesta["texto"]
    return respuesta["texto"]


def publicada(etiqueta, **mas):
    respuesta["texto"] = json.dumps(dict(tag_name=etiqueta, **mas)).encode("utf-8")


def ajustes():
    try:
        with open(os.environ["EDITOR_AJUSTES"], encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def main():
    ac._pedir = pedir_falso
    a = app.API()
    a.cache = os.path.join(TMP, "cache")
    esta = app.VERSION
    mayor = "%d.0.0" % (ac.numeros(esta)[0] + 1)

    print("=== comparar ===")
    ok(ac.es_mas_nueva("2.1.0", "2.0.0") and ac.es_mas_nueva("v2.0.10", "2.0.9") and ac.es_mas_nueva("10.0.0", "9.9.9"), "se comparan como números, no como texto")
    ok(not ac.es_mas_nueva("2.0.0", "2.0.0") and not ac.es_mas_nueva("1.9.9", "2.0.0"), "la misma o una anterior no es nueva")
    ok(all(ac.numeros(x) is None for x in ("2.1", "2.1.0-beta", "2.1.0\n", " 2.1.0", "latest", "", None, 210, ["2.1.0"], "99999.0.0")),
       "solo vale X.Y.Z")

    print("=== sin un «sí», no se consulta ===")
    ok(a.actualizaciones_estado() == {"aviso": None}, "al principio no eligió nada")
    publicada("v" + mayor)
    ok(a.actualizaciones_al_abrir() == {"hay": False} and not pedidos, "al abrir no consulta")
    ok(a.actualizaciones_aviso(False) == {"ok": True, "aviso": False} and a.actualizaciones_estado() == {"aviso": False}, "el «no» queda guardado")
    ok(a.actualizaciones_al_abrir() == {"hay": False} and not pedidos, "y con el «no», tampoco")
    a.actualizaciones_aviso("si")
    ok(a.actualizaciones_estado() == {"aviso": False}, "solo un verdadero cuenta como «sí»")

    print("=== buscar a mano ===")
    r = a.actualizaciones_buscar()
    ok(r == {"actual": esta, "ultima": mayor, "hay": True} and len(pedidos) == 1, "a mano se consulta aunque el aviso esté apagado", str(r))
    publicada("v" + esta)
    ok(a.actualizaciones_buscar()["hay"] is False, "la publicada es esta: no hay nada nuevo")
    publicada("v" + mayor, html_url="https://ejemplo.invalid/x", body="<script>")
    ok(set(a.actualizaciones_buscar()) == {"actual", "ultima", "hay"}, "de la respuesta solo pasa el número")
    for mala, que in ((b"no es json", "algo que no es JSON"), (b"[1]", "una lista"), (b'{"tag_name": "<b>"}', "un número raro"),
                      (b"{}", "sin número"), (b"\xff\xfe", "bytes que no son texto"), (OSError("sin red"), "sin internet")):
        respuesta["texto"] = mala
        r = a.actualizaciones_buscar()
        ok(set(r) == {"error"}, "%s: lo dice en palabras claras" % que, str(r))

    print("=== el aviso al abrir ===")
    a.actualizaciones_aviso(True)
    respuesta["texto"] = OSError("sin red")
    pedidos.clear()
    ok(a.actualizaciones_al_abrir() == {"hay": False} and len(pedidos) == 1 and "actualizacion_vista" not in ajustes(),
       "sin internet no dice nada, y no lo da por consultado")
    publicada("v" + mayor)
    ok(a.actualizaciones_al_abrir() == {"hay": True, "ultima": mayor} and len(pedidos) == 2, "con internet, avisa")
    ok(a.actualizaciones_al_abrir() == {"hay": True, "ultima": mayor} and len(pedidos) == 2, "el mismo día no vuelve a consultar, pero sigue avisando")
    guardados = ajustes()
    guardados["actualizacion_vista"] = {"cuando": time.time() - 90000, "ultima": mayor}
    with open(os.environ["EDITOR_AJUSTES"], "w", encoding="utf-8") as f:
        json.dump(guardados, f)
    publicada("v" + esta)
    ok(a.actualizaciones_al_abrir() == {"hay": False, "ultima": esta} and len(pedidos) == 3, "al otro día consulta de nuevo")
    for basura in ("x", {"cuando": "ayer", "ultima": mayor}, {"cuando": time.time() + 10 ** 6, "ultima": mayor}, {"cuando": time.time(), "ultima": "<b>"}):
        guardados["actualizacion_vista"] = basura
        with open(os.environ["EDITOR_AJUSTES"], "w", encoding="utf-8") as f:
            json.dump(guardados, f)
        antes = len(pedidos)
        ok(a.actualizaciones_al_abrir()["hay"] is False and len(pedidos) == antes + 1, "lo guardado que no se entiende se vuelve a consultar", str(basura)[:60])

    print("=== la página de descarga ===")
    abiertos = []
    real_abrir, real_android = sistema.webbrowser.open, sistema.es_android
    sistema.webbrowser.open = lambda url: abiertos.append(url) or True
    try:
        sistema.es_android = lambda: False
        ok(a.actualizaciones_abrir() == {"ok": True} and abiertos == [ac.DESCARGA], "en la computadora abre la página fija en el navegador")
        sistema.es_android = lambda: True
        ok(a.actualizaciones_abrir() == {"enlace": ac.DESCARGA} and len(abiertos) == 1, "en el teléfono se la da a la página, que la abre")
        sistema.es_android = lambda: False
        sistema.webbrowser.open = lambda url: False
        ok(set(a.actualizaciones_abrir()) == {"error"}, "si no se puede abrir, lo dice")
    finally:
        sistema.webbrowser.open, sistema.es_android = real_abrir, real_android
    ok(ac.CONSULTA.startswith("https://api.github.com/") and ac.DESCARGA.startswith("https://github.com/"), "las dos direcciones son fijas, de GitHub y con https")
    a.cerrar()

    print()
    print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), ", ".join(fallos)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
