# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las animaciones Lottie ya dibujadas: las imágenes que el exportador pone encima del video.

A una animación la dibuja lottie-web, que es JavaScript y solo anda adentro de la página (web/animacion.js); FFmpeg no sabe
leerla. Por eso, antes de exportar, la página dibuja cada cuadro en un lienzo y lo manda acá como PNG con transparencia. Acá se
revisa, se vuelve a escribir y se guarda en la caché; el exportador (motor/exportar.py) lee después esa serie de imágenes como
una entrada más de FFmpeg.

    info = leer(ruta)                      # motor/lottie.py la revisa; queda en memoria por si se pide de nuevo
    plan = medidas(info, ancho)            # {ancho, alto, cuadros, paso, fps}: qué hay que dibujar para verla a ese ancho
    serie = buscar(info["huella"], plan)   # la serie guardada que sirve, o None: entonces hay que dibujarla
    pedir(info, plan)                      # abre el lugar; la página manda los cuadros de a uno:
    guardar_cuadro(huella, ancho, n, png)  #   cuántos faltan; con el último, la serie queda guardada

Lo que llega de la página NO se guarda tal cual: cada PNG se abre, se comprueba que tenga el tamaño pedido y se vuelve a
escribir. Así FFmpeg solo lee imágenes escritas por Moviola, y un pedido armado a mano no puede dejar en el disco otra cosa
que imágenes de ese tamaño, en esa carpeta y con nombres que pone este archivo.

Una serie guardada no se toca más: si hace falta otro tamaño se guarda otra, al lado. `limpiar` borra las que hace mucho que
no se usan. Tampoco se toca un cuadro ya recibido: cada archivo se escribe una sola vez y no se vuelve a abrir para escribir.
"""

import base64
import binascii
import hashlib
import io
import json
import math
import os
import re
import shutil
import threading
import time

from motor import es_android
from motor import lottie as _lottie
from motor.lottie import ErrorLottie

PINTOR = "lottie-web 5.13.0, forma 1"     # si cambia la biblioteca o la forma de dibujar, las series viejas dejan de servir
CARPETA = None                            # dónde se guardan las series: la pone la API al arrancar (la caché de Moviola)

MAX_ANCHO, MAX_ALTO = 3840, 4320          # de la imagen que se dibuja (el exportador la agranda si hiciera falta más)
FPS_MIN = 8.0                             # salteando cuadros no se baja de acá: con menos deja de ser una animación
MAX_TEXTO_CUADRO = 12 * 1024 * 1024       # un PNG en base64 (9 MB de imagen); el servidor no acepta pedidos de más de 16 MB
DIAS_SIN_USO = 30
BYTES_CACHE = 2 * 1024 ** 3
SERIE = "serie.json"
INTENTOS = 100                            # de ponerle el nombre definitivo a una serie, uno cada 0,1 s (ver `_dejar`)
_HUELLA = re.compile(r"[0-9a-f]{32}\Z")
_NOMBRE = re.compile(r"([0-9a-f]{32})-(\d{1,4})\Z")

_candado = threading.Lock()
_leidas = {}                              # ruta -> (marca del archivo, info): las últimas animaciones revisadas
_LEIDAS_MAX = 4
_pedidos = {}                             # (huella, ancho) -> {carpeta, plan, tomados, llegaron, bytes, cuando}
_numero = [0]


def limites():
    """Cuánto se dibuja como mucho de UNA animación: en el teléfono, menos (cuadros, y píxeles sumando todos los cuadros)."""
    if es_android():
        return {"cuadros": 450, "pixeles": 300_000_000, "bytes": 500 * 1024 * 1024}
    return {"cuadros": 1200, "pixeles": 1_200_000_000, "bytes": 2 * 1024 ** 3}


# ---------------------------------------------------------------------------------------------- la animación

def leer(ruta):
    """La animación revisada (lo de motor/lottie.cargar) más su `huella`: lo que la distingue de cualquier otra. Las últimas
    quedan en memoria, porque revisar una grande tarda y se pide varias veces seguidas (al elegirla, al mostrarla, al exportar).
    Si el archivo cambió, se vuelve a revisar. ErrorLottie si no se puede usar."""
    from motor.proyecto import es_ruta_de_red
    if es_ruta_de_red(ruta):
        # antes de tocar el disco: con solo preguntar si existe, Windows ya se presenta ante ese servidor (un proyecto ajeno
        # puede traer la ruta que quiera en el efecto)
        raise ErrorLottie("Moviola no abre archivos de una carpeta de red: copialo a esta PC.", "ruta de red")
    ruta = os.path.abspath(ruta)
    try:
        st = os.stat(ruta)
    except OSError as e:
        raise ErrorLottie("No encuentro la animación: %s" % os.path.basename(ruta), str(e))
    marca = (st.st_mtime_ns, st.st_size)
    with _candado:
        hay = _leidas.get(ruta)
        if hay is not None and hay[0] == marca:
            _leidas[ruta] = _leidas.pop(ruta)              # la más usada, al final
            return hay[1]
    info = _lottie.cargar(ruta)
    info["huella"] = hashlib.sha256((PINTOR + "\n" + info["texto"]).encode("utf-8")).hexdigest()[:32]
    with _candado:
        _leidas.pop(ruta, None)
        _leidas[ruta] = (marca, info)
        while len(_leidas) > _LEIDAS_MAX:
            _leidas.pop(next(iter(_leidas)))
    return info


def cuadros_de(info):
    """Cuántos cuadros enteros tiene la animación (la misma cuenta que hace lottie-web)."""
    return max(1, int(math.floor(info["duracion"] * info["fps"] + 1e-6)))


def medidas(info, ancho, lim=None):
    """Qué hay que dibujar para ver la animación a `ancho` píxeles: {ancho, alto, cuadros, paso, fps}.
    cuadros: cuántas imágenes son; paso: cada cuántos cuadros de la animación se toma uno (1 = todos); fps: los de la serie.
    Una animación larga o muy grande saltea cuadros para no pasar de los topes; si aun así no entra, ErrorLottie."""
    lim = lim or limites()
    total = cuadros_de(info)
    w = min(MAX_ANCHO, max(2, int(ancho) // 2 * 2))
    h = max(2, int(round(w * info["alto"] / float(info["ancho"]) / 2.0)) * 2)
    if h > MAX_ALTO:
        h = MAX_ALTO
        w = max(2, int(h * info["ancho"] / float(info["alto"]) / 2.0) * 2)
    entran = max(1, min(int(lim["cuadros"]), int(lim["pixeles"] // (w * h))))
    paso = max(1, int(math.ceil(total / float(entran))))
    if paso > 1 and info["fps"] / paso < FPS_MIN:
        raise ErrorLottie("La animación «%s» es demasiado larga para ponerla a ese tamaño: achicala o usá una más corta." % info["nombre"],
                          "%d cuadros a %dx%d" % (total, w, h))
    return {"ancho": w, "alto": h, "cuadros": int(math.ceil(total / float(paso))), "paso": paso, "fps": info["fps"] / paso}


# ---------------------------------------------------------------------------------------------- las series guardadas

def _carpeta():
    if not CARPETA:
        raise ErrorLottie("Las animaciones se preparan en la ventana de Moviola: abrí el proyecto ahí y exportalo desde ahí.", "sin caché")
    return CARPETA


def _leer_serie(carpeta):
    """Los datos de una serie guardada, o None si no está entera o no es de este dibujante."""
    try:
        with open(os.path.join(carpeta, SERIE), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("pintor") != PINTOR:
            return None
        ancho, alto, cuadros, paso, fps = int(d["ancho"]), int(d["alto"]), int(d["cuadros"]), int(d["paso"]), float(d["fps"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
    if not (2 <= ancho <= MAX_ANCHO and 2 <= alto <= MAX_ALTO and 1 <= cuadros <= 100000 and paso >= 1 and 0.01 <= fps <= 1000.0):
        return None
    if not os.path.isfile(os.path.join(carpeta, "%05d.png" % (cuadros - 1))):
        return None
    return {"carpeta": carpeta, "ancho": ancho, "alto": alto, "cuadros": cuadros, "paso": paso, "fps": fps}


def _series(huella):
    try:
        raiz = _carpeta()
        nombres = os.listdir(raiz)
    except (ErrorLottie, OSError):
        return []
    out = []
    for n in nombres:
        m = _NOMBRE.match(n)
        if m and m.group(1) == huella:
            s = _leer_serie(os.path.join(raiz, n))
            if s is not None:
                out.append(s)
    return out


def buscar(huella, plan, la_que_haya=False):
    """La serie guardada que sirve para `plan` (lo de `medidas`): igual de ancha o más, y sin saltear más cuadros. De las que
    sirven, la más chica. Si ninguna sirve, None; con `la_que_haya` (exportar sin ventana), la más grande que exista."""
    series = _series(huella)
    sirven = [s for s in series if s["ancho"] >= plan["ancho"] and s["paso"] <= plan["paso"]]
    elegida = min(sirven, key=lambda s: (s["ancho"], s["paso"])) if sirven else None
    if elegida is None and la_que_haya and series:
        elegida = max(series, key=lambda s: (s["ancho"], -s["paso"]))
    if elegida is not None:
        try:
            os.utime(os.path.join(elegida["carpeta"], SERIE), None)        # se usó hoy: `limpiar` no la borra
        except OSError:
            pass
    return elegida


def copiar(serie, destino, prefijo):
    """Lleva los cuadros de una serie a la carpeta de trabajo del exportador, con nombres `prefijo_00000.png`… (sin carpetas,
    para no tener que escapar rutas dentro del filtro). Devuelve el patrón que lee FFmpeg."""
    for n in range(serie["cuadros"]):
        origen = os.path.join(serie["carpeta"], "%05d.png" % n)
        final = os.path.join(destino, "%s_%05d.png" % (prefijo, n))
        try:
            os.remove(final)
        except OSError:
            pass
        try:
            os.link(origen, final)              # en el mismo disco no ocupa lugar ni tarda
        except (OSError, AttributeError, NotImplementedError):
            shutil.copyfile(origen, final)
    return prefijo + "_%05d.png"


# ---------------------------------------------------------------------------------------------- recibir los cuadros

def _borrar(carpeta):
    """Borra una carpeta de cuadros. En Windows puede quedar a medias: el antivirus abre cada archivo recién escrito para
    mirarlo y, mientras lo tiene abierto, el archivo (o la carpeta que lo tiene adentro) no se termina de ir. Se insiste un par
    de segundos; lo que igual quede lo borra `limpiar` otro día."""
    for _ in range(20):
        shutil.rmtree(carpeta, ignore_errors=True)
        if not os.path.lexists(carpeta):
            return True
        time.sleep(0.1)
    return False


def _soltar(clave):
    viejo = _pedidos.pop(clave, None)
    if viejo is not None:
        _borrar(viejo["carpeta"])


def pedir(info, plan):
    """Abre el lugar donde van a llegar los cuadros de una serie. Un pedido igual que hubiera quedado a medias se tira."""
    raiz = _carpeta()
    clave = (info["huella"], plan["ancho"])
    with _candado:
        _soltar(clave)
        _numero[0] += 1
        carpeta = os.path.join(raiz, ".pendiente-%s-%d-%d-%d" % (info["huella"], plan["ancho"], os.getpid(), _numero[0]))
        os.makedirs(carpeta, mode=0o700, exist_ok=True)
        _pedidos[clave] = {"carpeta": carpeta, "plan": dict(plan), "tomados": set(), "llegaron": set(), "bytes": 0, "cuando": time.time()}


def soltar(huella, ancho):
    """La página dejó de dibujar (se canceló o falló): se tira lo que había llegado."""
    with _candado:
        _soltar((huella, ancho))


def soltar_todo():
    with _candado:
        for clave in list(_pedidos):
            _soltar(clave)


def _abrir_png(crudo, ancho, alto):
    """La imagen que mandó la página, ya comprobada: un PNG del tamaño pedido, en RGBA."""
    from PIL import Image
    if crudo[:8] != b"\x89PNG\r\n\x1a\n":
        raise ErrorLottie(_lottie.DANADA, "el cuadro no es un PNG")
    try:
        im = Image.open(io.BytesIO(crudo), formats=("PNG",))
        if im.size != (ancho, alto):
            raise ErrorLottie(_lottie.DANADA, "el cuadro mide %dx%d y se pidió %dx%d" % (im.size + (ancho, alto)))
        im.load()
        return im.convert("RGBA")
    except ErrorLottie:
        raise
    except Exception as e:                  # Pillow avisa de mil maneras que un archivo está mal
        raise ErrorLottie(_lottie.DANADA, "el cuadro no se pudo abrir: %r" % e)


def _dejar(carpeta, definitiva, plan):
    """Le pone su nombre definitivo a una serie que ya tiene todos los cuadros: recién ahí existe para `buscar`, y entera.
    Si ya había una igual (la terminó otra ventana de Moviola), vale la que estaba y esta se tira.

    En Windows el renombre puede fallar un momento: el antivirus abre cada archivo recién escrito para mirarlo y, mientras
    tiene uno abierto, la carpeta no se deja renombrar. Por eso se insiste unos segundos antes de darlo por perdido (lo mismo
    que hace `_borrar` en motor/proxy.py con un archivo que FFmpeg acaba de soltar)."""
    with open(os.path.join(carpeta, SERIE), "w", encoding="utf-8") as f:
        json.dump(dict(plan, pintor=PINTOR), f)
    for intento in range(INTENTOS):
        try:
            os.rename(carpeta, definitiva)
            return
        except OSError:
            if _leer_serie(definitiva) is not None:
                _borrar(carpeta)
                return
            if intento == INTENTOS - 1:
                raise
            shutil.rmtree(definitiva, ignore_errors=True)           # si lo que estorba es un resto que no sirve
            time.sleep(0.1)


def guardar_cuadro(huella, ancho, n, texto):
    """Guarda el cuadro `n` (PNG en base64) de un pedido abierto con `pedir`. Devuelve cuántos cuadros faltan; con el último
    la serie queda guardada y el pedido se cierra. ErrorLottie si el pedido no existe o el cuadro no es lo que se pidió.
    Los cuadros pueden llegar en cualquier orden, pero cada uno una sola vez: el que ya llegó no se recibe de nuevo."""
    if not (isinstance(huella, str) and _HUELLA.match(huella)) or type(ancho) is not int or type(n) is not int or not isinstance(texto, str):
        raise ErrorLottie(_lottie.DANADA, "pedido mal formado")
    clave = (huella, ancho)
    with _candado:
        pedido = _pedidos.get(clave)
        if pedido is None:
            raise ErrorLottie("Ese dibujo ya no se esperaba: probá de nuevo.", "sin pedido")
        plan = pedido["plan"]
        carpeta = pedido["carpeta"]
    if not 0 <= n < plan["cuadros"]:
        raise ErrorLottie(_lottie.DANADA, "cuadro fuera de la serie")
    if len(texto) > MAX_TEXTO_CUADRO:
        raise ErrorLottie(_lottie.PESADA, "un cuadro de más de %d bytes" % MAX_TEXTO_CUADRO)
    try:
        crudo = base64.b64decode(texto, validate=True)
    except (binascii.Error, ValueError):
        raise ErrorLottie(_lottie.DANADA, "el cuadro no es base64")
    im = _abrir_png(crudo, plan["ancho"], plan["alto"])
    with _candado:
        if _pedidos.get(clave) is not pedido:
            raise ErrorLottie("Ese dibujo ya no se esperaba: probá de nuevo.", "pedido reemplazado")
        if n in pedido["tomados"]:
            raise ErrorLottie(_lottie.DANADA, "el cuadro %d ya había llegado" % n)
        pedido["tomados"].add(n)            # desde acá ese archivo es de este pedido y de esta llamada: nadie más lo escribe
    final = os.path.join(carpeta, "%05d.png" % n)
    try:
        # derecho a su nombre, sin archivo provisorio: la carpeta entera es provisoria hasta que llega el último cuadro
        im.save(final, "PNG", compress_level=1)
        pesa = os.path.getsize(final)
    except Exception as e:                  # sin lugar en el disco, o Pillow que no pudo: la serie no se puede completar
        with _candado:
            if _pedidos.get(clave) is pedido:
                _soltar(clave)
        raise ErrorLottie("No pude guardar los cuadros de la animación: ¿queda lugar en el disco?", repr(e))
    with _candado:
        if _pedidos.get(clave) is not pedido:
            raise ErrorLottie("Ese dibujo ya no se esperaba: probá de nuevo.", "pedido reemplazado")
        pedido["llegaron"].add(n)
        pedido["bytes"] += pesa
        if pedido["bytes"] > limites()["bytes"]:
            _soltar(clave)
            raise ErrorLottie(_lottie.PESADA, "la serie pasa de %d bytes" % limites()["bytes"])
        faltan = plan["cuadros"] - len(pedido["llegaron"])
        if faltan:
            return faltan
        del _pedidos[clave]                 # llegó el último y no hay ninguno a medio escribir: la carpeta ya no es de nadie más
    try:
        _dejar(carpeta, os.path.join(os.path.dirname(carpeta), "%s-%d" % clave), plan)
    except OSError as e:
        _borrar(carpeta)
        raise ErrorLottie("No pude guardar los cuadros de la animación: ¿queda lugar en el disco?", str(e))
    return 0


# ---------------------------------------------------------------------------------------------- qué pide un proyecto

def ancho_en(tipo_claves, params, ancho_salida):
    """El ancho en píxeles con el que se ve la animación de un efecto «animacion» en una imagen de `ancho_salida`: el de su
    tamaño más grande (si el tamaño tiene claves, la mayor). Es la misma cuenta que hace el exportador con el logo."""
    tam = float(params.get("tamano", 20))
    for clave in tipo_claves or ():
        if isinstance(clave, (list, tuple)) and len(clave) >= 2 and isinstance(clave[1], (int, float)):
            tam = max(tam, float(clave[1]))
    return max(2, int(ancho_salida * min(100.0, tam) / 100.0 / 2) * 2)


def de_un_proyecto(p, ancho_salida, alto_salida=None):
    """Las animaciones que hacen falta para exportar `p` con una imagen de `ancho_salida` píxeles: [{cid, eid, ruta, ancho}],
    una por cada efecto «animacion» prendido y con archivo de los clips de video que se exportan (la pista principal y las de
    arriba). La animación de un clip de arriba que va en un recuadro se ve a un tamaño relativo AL RECUADRO: con `alto_salida`
    se calcula el ancho de ese recuadro (hay que mirar el archivo del clip); si no se puede, se pide para la imagen entera,
    que sirve igual: el exportador achica la serie que haya."""
    out = []
    for pista in p.pistas:
        if pista["tipo"] != "video":
            continue
        for c in pista["clips"]:
            ancho = None
            for e in c.get("efectos") or ():
                if e.get("tipo") == "animacion" and e.get("activo", True) and e.get("params", {}).get("archivo"):
                    if ancho is None:
                        ancho = _ancho_del_clip(p, c, ancho_salida, alto_salida)
                    out.append({"cid": c["id"], "eid": e["id"], "ruta": e["params"]["archivo"],
                                "ancho": ancho_en((e.get("claves") or {}).get("tamano"), e["params"], ancho)})
    return out


def _ancho_del_clip(p, c, ancho_salida, alto_salida):
    """El ancho de la imagen sobre la que trabajan los efectos de un clip: el de la salida, o el de su recuadro si es un clip de
    una pista de arriba que no va a pantalla completa."""
    capa = c.get("capa")
    if not capa or capa["params"].get("modo") != "recuadro" or not alto_salida or not ancho_salida:
        return ancho_salida
    try:
        from motor import exportar as _ex              # acá adentro: el exportador importa este módulo
        from motor import efectos as _fx
        from motor import proxy as _proxy
        w, h = _ex._dims_del_clip(_proxy.sondear(p.fuentes[c["fuente"]]["ruta"])["video"], c)
        return _fx.lugar_capa(capa, ancho_salida, alto_salida, w / float(h), lambda var: var)[0]
    except Exception:                                   # el archivo no está, o no es un video: lo va a decir el exportador
        return ancho_salida


# ---------------------------------------------------------------------------------------------- limpieza

def _peso(carpeta):
    total = 0
    try:
        for n in os.listdir(carpeta):
            try:
                total += os.path.getsize(os.path.join(carpeta, n))
            except OSError:
                pass
    except OSError:
        pass
    return total


def limpiar(dias=DIAS_SIN_USO, max_bytes=BYTES_CACHE):
    """Al arrancar: borra los pedidos que quedaron a medias de otra vez, las series que hace `dias` que no se usan y, si entre
    todas pasan de `max_bytes`, las menos usadas (nunca una de hoy: puede estar por usarla una exportación). Devuelve cuántas borró."""
    try:
        raiz = _carpeta()
        nombres = os.listdir(raiz)
    except (ErrorLottie, OSError):
        return 0
    ahora = time.time()
    with _candado:
        mias = {p["carpeta"] for p in _pedidos.values()}
    borradas, quedan, tiradas = 0, [], []
    for n in nombres:
        ruta = os.path.join(raiz, n)
        try:
            if n.startswith(".pendiente-"):
                if ruta not in mias and ahora - os.path.getmtime(ruta) > 3600:
                    tiradas.append(ruta)
                continue
            if not _NOMBRE.match(n) or not os.path.isdir(ruta):
                continue
            marca = os.path.join(ruta, SERIE)
            uso = os.path.getmtime(marca) if os.path.isfile(marca) else os.path.getmtime(ruta)
        except OSError:
            continue
        if _leer_serie(ruta) is None or ahora - uso > dias * 86400.0:
            if ahora - uso > 3600:
                tiradas.append(ruta)
                borradas += 1
            continue
        quedan.append((uso, _peso(ruta), ruta))
    total = sum(q[1] for q in quedan)
    for uso, peso, ruta in sorted(quedan):
        if total <= max_bytes:
            break
        if ahora - uso < 86400:
            continue
        tiradas.append(ruta)
        total -= peso
        borradas += 1
    for ruta in tiradas:
        shutil.rmtree(ruta, ignore_errors=True)
    if any(os.path.lexists(ruta) for ruta in tiradas):
        time.sleep(0.3)                     # en Windows un borrado puede quedar a medias un momento (ver `_borrar`): una pasada más
        for ruta in tiradas:
            shutil.rmtree(ruta, ignore_errors=True)
    return borradas
