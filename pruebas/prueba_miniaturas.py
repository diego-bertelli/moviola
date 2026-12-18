# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las miniaturas del selector de archivos de la página (motor/miniaturas.py y selector_miniatura), sin la página.

Uso:  python -I pruebas/prueba_miniaturas.py

Con un «teléfono» de mentira (Cámara y una carpeta privada al lado) se comprueba:

  1. que de una foto y de un video sale un JPEG chico, enderezado, y de lo que no tiene imagen no sale nada;
  2. que se guardan: la segunda vez no se llama a FFmpeg, si el archivo cambia se rehace, lo que falló no se reintenta, y
     el tope de miniaturas guardadas se respeta;
  3. el camino del teléfono (Miniaturas.java, acá de mentira): si entrega un JPEG se usa ese; si no, se sigue con FFmpeg;
  4. por la API: solo de lo que está en las carpetas permitidas, y lo que lista el selector trae la fecha y la clase.

Lo que NO prueba: la clase de Java (corre solo en el teléfono) ni cómo se ven en la página (prueba_selector_app.py).
"""

import base64
import http.client
import io
import json
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)
os.environ.setdefault("EDITOR_SIN_GPU", "1")
TMP = tempfile.mkdtemp(prefix="prueba-miniaturas-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")

from PIL import Image  # noqa: E402

from motor import miniaturas  # noqa: E402
import prueba_exportar as ex  # noqa: E402

FALLAS = []


def ok(cond, nombre, detalle=""):
    print(("  OK    " if cond else "  FALLA ") + nombre + ("   " + str(detalle) if detalle else ""), flush=True)
    if not cond:
        FALLAS.append(nombre)


def medidas(jpeg):
    with Image.open(io.BytesIO(jpeg)) as im:
        return im.format, im.size, im.convert("RGB").getpixel((im.width // 2, im.height // 2))


def main():
    camara = os.path.join(TMP, "telefono", "DCIM", "Camera")
    privada = os.path.join(TMP, "privada")
    cache = os.path.join(TMP, "cache")
    for c in (camara, privada):
        os.makedirs(c)
    video = ex.crear_fuente(os.path.join(camara, "VID_20261215_103244.mp4"), dur=3, w=1280, h=720)
    corto = ex.crear_fuente(os.path.join(camara, "corto.mp4"), dur=1, w=640, h=360)
    foto = os.path.join(camara, "IMG_1.jpg")
    Image.new("RGB", (4000, 3000), (200, 40, 40)).save(foto, quality=90)
    girada = os.path.join(camara, "girada.jpg")              # una foto vertical como la guarda un teléfono: apaisada y con la marca de giro
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (1200, 800), (40, 200, 40)).save(girada, exif=exif)
    con_alfa = os.path.join(camara, "logo.png")
    im = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    im.paste((250, 220, 30, 255), (200, 200, 400, 400))
    im.save(con_alfa)
    audio = os.path.join(camara, "voz.mp3")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440", "-t", "1", audio)
    tapa = os.path.join(camara, "tapa.png")
    Image.new("RGB", (200, 200), (20, 30, 220)).save(tapa)
    con_tapa = os.path.join(camara, "con-tapa.mp3")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=2", "-i", tapa, "-map", "0:a", "-map", "1:v", "-c:a", "libmp3lame", "-c:v", "mjpeg",
              "-id3v2_version", "3", "-disposition:v", "attached_pic", con_tapa)
    heic = os.path.join(camara, "IMG_2.heic")
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
        Image.new("RGB", (800, 600), (210, 30, 30)).save(heic)
    except Exception:
        heic = None                                          # sin pillow-heif en esta PC no hay con qué armar la prueba
    roto = os.path.join(camara, "roto.mp4")
    with open(roto, "wb") as f:
        f.write(b"esto no es un video")
    falsa = os.path.join(camara, "falsa.jpg")
    with open(falsa, "wb") as f:
        f.write(b"ni esto una foto")
    secreto = os.path.join(privada, "secreto.jpg")
    Image.new("RGB", (64, 64), (1, 2, 3)).save(secreto)

    print("=== 1. de una foto y de un video ===")
    if heic:
        j = miniaturas.miniatura(heic, "imagen", cache)
        f = medidas(j) if j else None
        ok(f and f[0] == "JPEG" and f[1] == (256, 192) and f[2][0] > 150 > f[2][1], "una foto HEIC: su miniatura (rojo), como cualquier otra", f)
    else:
        print("  (sin pillow-heif: la HEIC no se prueba)")
    falso_raw = os.path.join(camara, "rota.dng")
    with open(falso_raw, "wb") as f:
        f.write(b"esto no es un RAW")
    ok(miniaturas.miniatura(falso_raw, "imagen", cache) is None, "un RAW roto (o que no es RAW): sin miniatura, sin romper")
    import io
    import types

    class _Miniatura:
        def __init__(self, formato, datos):
            self.format, self.data = formato, datos

    jpg = io.BytesIO()
    Image.new("RGB", (160, 120), (30, 210, 30)).save(jpg, "JPEG")
    falso = types.ModuleType("rawpy")
    falso.ThumbFormat = types.SimpleNamespace(JPEG=1, BITMAP=2)
    falso.LibRawNoThumbnailError = type("LibRawNoThumbnailError", (Exception,), {})
    falso.LibRawUnsupportedThumbnailError = type("LibRawUnsupportedThumbnailError", (Exception,), {})
    modo = {"v": "jpeg"}

    class _Raw:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_thumb(self):
            if modo["v"] == "jpeg":
                return _Miniatura(1, jpg.getvalue())
            raise falso.LibRawNoThumbnailError()

        def postprocess(self, **kw):
            import numpy
            return numpy.full((90, 120, 3), (210, 30, 210), dtype="uint8")

    falso.imread = lambda ruta: _Raw()
    import sys as _sys
    verdadero = _sys.modules.get("rawpy")
    _sys.modules["rawpy"] = falso
    try:
        dng = os.path.join(camara, "IMG_3.dng")
        with open(dng, "wb") as f:
            f.write(b"II*\x00")
        j = miniaturas.miniatura(dng, "imagen", cache)
        f = medidas(j) if j else None
        ok(f and f[1] == (160, 120) and f[2][1] > 150, "un RAW: la imagen que trae adentro (verde), sin revelarlo", f)
        modo["v"] = "sin"
        j = miniaturas.miniatura(os.path.join(camara, "IMG_4.nef"), "imagen", cache)
        ok(j is None, "un RAW que no existe: nada")
        nef = os.path.join(camara, "IMG_4.nef")
        with open(nef, "wb") as f:
            f.write(b"II*\x00")
        j = miniaturas.miniatura(nef, "imagen", cache)
        f = medidas(j) if j else None
        ok(f and f[1] == (120, 90) and f[2][0] > 150 and f[2][2] > 150, "un RAW sin imagen adentro: se revela a media resolución (violeta)", f)
    finally:
        if verdadero is not None:
            _sys.modules["rawpy"] = verdadero
        else:
            del _sys.modules["rawpy"]
    j = miniaturas.miniatura(foto, "imagen", cache)
    f = medidas(j) if j else None
    ok(f and f[0] == "JPEG" and max(f[1]) == miniaturas.LADO and f[1] == (256, 192) and f[2][0] > 150 > f[2][1], "una foto de 12 megapíxeles: un JPEG de 256 de lado", f)
    ok(j and len(j) < 40000, "y pesa poco", len(j or b""))
    j = miniaturas.miniatura(girada, "imagen", cache)
    f = medidas(j) if j else None
    ok(f and f[1][1] > f[1][0], "una foto con marca de giro sale enderezada (vertical)", f)
    j = miniaturas.miniatura(con_alfa, "imagen", cache)
    f = medidas(j) if j else None
    ok(f and f[2][0] > 200 and f[2][2] < 90, "un PNG con transparencia: el dibujo sobre un fondo oscuro, no negro sobre negro", f)
    j = miniaturas.miniatura(video, "video", cache)
    f = medidas(j) if j else None
    ok(f and f[0] == "JPEG" and f[1] == (256, 144), "un video 16:9: un cuadro de 256 x 144", f)
    j = miniaturas.miniatura(corto, "video", cache)
    ok(bool(j) and medidas(j)[1] == (256, 144), "un video de un segundo, sin cuadro clave después del comienzo: su primer cuadro")
    j = miniaturas.miniatura(con_tapa, "tapa", cache)
    f = medidas(j) if j else None
    ok(f and f[2][2] > 150 > f[2][0], "un audio con tapa: su tapa (azul)", f)
    ok(miniaturas.miniatura(audio, "tapa", cache) is None, "uno sin tapa: nada (el selector pone un ícono)")
    a = miniaturas.miniatura(audio, "audio", cache)
    ok(bool(a) and medidas(a)[0] == "JPEG", "un audio (clase «audio», la de «Abiertos hace poco»): el dibujo de su onda, si no trae tapa")
    ok(miniaturas.miniatura(foto, "otro", cache) is None, "de otra clase de archivo, nada")
    v1 = miniaturas.miniatura(video, "video", cache, desde=0.2)
    v2 = miniaturas.miniatura(video, "video", cache, desde=0.8)
    ok(bool(v1) and bool(v2), "un video en un segundo dado: se arma (y se guarda aparte de la miniatura de siempre)")
    ok(miniaturas.miniatura(roto, "video", cache) is None and miniaturas.miniatura(falsa, "imagen", cache) is None, "de un video roto o de una foto falsa, nada (sin error)")
    ok(miniaturas.miniatura(os.path.join(camara, "no-esta.mp4"), "video", cache) is None, "de un archivo que no existe, nada")
    ok(len(miniaturas.miniatura(foto, "imagen", cache, lado=64)) < len(miniaturas.miniatura(foto, "imagen", cache)) and
       max(medidas(miniaturas.miniatura(foto, "imagen", cache, lado=99999))[1]) == 1024, "el lado se respeta, con un tope")

    print("=== 2. se guardan ===")
    lanzados = []
    de_verdad = miniaturas.popen

    def contar(*a, **k):
        lanzados.append(a[0][0])
        return de_verdad(*a, **k)

    miniaturas.popen = contar
    try:
        t0 = time.perf_counter()
        j1 = miniaturas.miniatura(video, "video", cache)
        dt = time.perf_counter() - t0
        ok(bool(j1) and not lanzados and dt < 0.2, "la segunda vez sale del disco, sin llamar a FFmpeg", "%.0f ms" % (dt * 1000))
        miniaturas.miniatura(roto, "video", cache)
        ok(not lanzados, "lo que no dio imagen queda anotado: no se reintenta cada vez")
        antes = os.stat(video)
        os.utime(video, ns=(antes.st_atime_ns, antes.st_mtime_ns + 5_000_000_000))
        j2 = miniaturas.miniatura(video, "video", cache)
        ok(bool(j2) and 1 <= len(lanzados) <= 2, "si el archivo cambia (otra fecha), se rehace", lanzados)
        ok(os.path.basename(lanzados[0]).startswith("ffmpeg") or os.path.basename(lanzados[0]).startswith("libffmpeg"), "y el que se llama es el FFmpeg de Moviola", lanzados[:1])
    finally:
        miniaturas.popen = de_verdad
    orden = []
    de_verdad = miniaturas.popen

    def anotar(*a, **k):
        orden.append(list(a[0]))
        return de_verdad(*a, **k)

    miniaturas.popen = anotar
    try:
        otro_cache = os.path.join(TMP, "cache2")
        miniaturas.miniatura(video, "video", otro_cache)
    finally:
        miniaturas.popen = de_verdad
    o = orden[0] if orden else []
    ok("-protocol_whitelist" in o and o[o.index("-protocol_whitelist") + 1] == "file" and o.index("-protocol_whitelist") < o.index("-i"),
       "FFmpeg solo puede abrir archivos (la lista de protocolos va antes de la entrada)", " ".join(o[:12]))
    ok("-skip_frame" in o and "-nostdin" in o and o[-1] == "pipe:1" and o[o.index("-t") + 1] == "30", "decodifica solo un cuadro clave, mira como mucho medio minuto y no deja nada en disco")
    de_verdad = miniaturas.popen
    espera = miniaturas.ESPERA_FFMPEG
    lentos = []

    def colgado(*a, **k):                           # la primera búsqueda se cuelga; la segunda (el primer cuadro) anda
        lentos.append(1)
        if len(lentos) == 1:
            return de_verdad([sys.executable, "-c", "import time; time.sleep(30)"], **{x: y for x, y in k.items() if x != "creationflags"})
        return de_verdad(*a, **k)

    miniaturas.popen, miniaturas.ESPERA_FFMPEG = colgado, 1.0
    try:
        t0 = time.perf_counter()
        j = miniaturas.miniatura(video, "video", os.path.join(TMP, "cache-colgado"))
        dt = time.perf_counter() - t0
    finally:
        miniaturas.popen, miniaturas.ESPERA_FFMPEG = de_verdad, espera
    ok(bool(j) and len(lentos) == 2 and dt < 8, "si FFmpeg se cuelga se lo corta al pasar el tiempo, y se prueba con el primer cuadro", "%.1f s" % dt)
    guardadas = [os.path.join(c, n) for c, _, ns in os.walk(os.path.join(cache, "miniaturas")) for n in ns]
    ok(len(guardadas) >= 8 and all(n.endswith(".jpg") for n in guardadas) and not any(video in n or "VID_" in n for n in guardadas),
       "en disco quedan con un nombre que no dice de qué archivo son", len(guardadas))
    for i, ruta in enumerate(sorted(guardadas)):
        os.utime(ruta, (1_700_000_000 + i, 1_700_000_000 + i))
    borradas = miniaturas.limpiar(cache, maximo=5)
    quedan = [os.path.join(c, n) for c, _, ns in os.walk(os.path.join(cache, "miniaturas")) for n in ns]
    ok(borradas == len(guardadas) - 4 and len(quedan) == 4 and min(os.stat(r).st_mtime for r in quedan) > 1_700_000_000 + len(guardadas) - 5.5,
       "pasado el tope se borran las más viejas (y se baja un poco más, para no limpiar en cada una)", "%d borradas, quedan %d" % (borradas, len(quedan)))
    ok(miniaturas.limpiar(cache, maximo=5) == 0 and miniaturas.limpiar(os.path.join(TMP, "no-existe")) == 0, "sin nada de más no borra nada")

    print("=== 3. el camino del teléfono (de mentira) ===")
    pedidos = []
    marca = io.BytesIO()
    Image.new("RGB", (100, 60), (10, 20, 240)).save(marca, "JPEG")
    try:
        cache3 = os.path.join(TMP, "cache3")
        miniaturas.nativa = lambda ruta, lado, es_video: (pedidos.append((os.path.basename(ruta), lado, es_video)), base64.b64encode(marca.getvalue()).decode())[1]
        j = miniaturas.miniatura(video, "video", cache3)
        ok(j == marca.getvalue() and pedidos == [("VID_20261215_103244.mp4", 256, True)], "si el teléfono entrega la miniatura, se usa esa", pedidos)
        ok(miniaturas.miniatura_y_origen(corto, "video", cache3)[1] == "telefono" and miniaturas.miniatura_y_origen(corto, "video", cache3)[1] == "guardada",
           "y queda dicho de dónde salió: del teléfono la primera vez, guardada la segunda")
        miniaturas.miniatura(foto, "imagen", cache3)
        ok(pedidos[-1] == ("IMG_1.jpg", 256, False), "y se le dice si es una foto o un video")
        for nombre, falsa_nativa in (("no puede (null)", lambda *a: None), ("tira un error", lambda *a: 1 / 0), ("entrega basura", lambda *a: "esto no es base64 ni un JPEG"),
                                     ("entrega otra cosa en base64", lambda *a: base64.b64encode(b"GIF89a....").decode())):
            miniaturas.nativa = falsa_nativa
            j = miniaturas.miniatura(video, "video", os.path.join(TMP, "cache-" + str(len(nombre))))
            ok(bool(j) and medidas(j)[1] == (256, 144), "si el teléfono %s, se arma con FFmpeg" % nombre)
        ok(miniaturas.miniatura_y_origen(corto, "video", os.path.join(TMP, "cache-origen"))[1] == "motor", "y entonces el origen es el motor")
    finally:
        miniaturas.nativa = None

    print("=== 4. por la API, y lo que lista el selector ===")
    import app
    from api import base
    from api.selector import SelectorEnPagina
    api = app.API()
    api.cache = os.path.join(TMP, "cache-api")
    srv = app.crear_servidor(api)

    def llamar(nombre, *args):
        c = http.client.HTTPConnection("127.0.0.1", srv.puerto, timeout=60)
        cuerpo = json.dumps(list(args)).encode()
        c.putrequest("POST", "/%s/api/%s" % (srv.token, nombre), skip_host=True)
        for k, v in {"Host": "127.0.0.1:%d" % srv.puerto, "Content-Type": "application/json", "Content-Length": str(len(cuerpo))}.items():
            c.putheader(k, v)
        c.endheaders(cuerpo)
        r = c.getresponse()
        d = r.read()
        c.close()
        return json.loads(d) if d[:1] in b"{[" else {"http": r.status}

    try:
        ok("error" in llamar("selector_miniatura", foto), "en una PC (sin selector de la página) contesta que no hay")
        base.SELECTOR = SelectorEnPagina([("Cámara", camara, "video imagen")])
        r = llamar("selector_miniatura", foto)
        dato = r.get("imagen", "")
        ok(dato.startswith("data:image/jpeg;base64,") and medidas(base64.b64decode(dato.split(",", 1)[1]))[1] == (256, 192),
           "la miniatura llega como una dirección data: (la política de la página ya las permite en imágenes)", str(r)[:60])
        r = llamar("selector_miniatura", video)
        ok(r.get("imagen", "").startswith("data:image/jpeg;base64,/9j/") and r.get("origen") == "motor" and llamar("selector_miniatura", video).get("origen") == "guardada",
           "la de un video también, con su origen (en una PC, el motor; la segunda vez, guardada)", r.get("origen"))
        r = llamar("selector_miniatura", audio)
        ok(r.get("sin") is True and 0.9 <= r.get("duracion", 0) <= 1.2 and "imagen" not in r, "de un audio sin tapa: sin imagen, pero con lo que dura", str(r))
        r = llamar("selector_miniatura", con_tapa)
        ok(r.get("imagen", "").startswith("data:image/jpeg;base64,") and 1.9 <= r.get("duracion", 0) <= 2.2, "de uno con tapa: su tapa y lo que dura", str(r)[:90])
        ok(llamar("selector_miniatura", roto) == {"sin": True}, "de un video roto: «sin» imagen, sin error")
        if heic:
            ok(llamar("selector_miniatura", heic).get("imagen", "").startswith("data:image/jpeg;base64,"), "de una foto HEIC: su miniatura")
        enlace = os.path.join(camara, "enlace.jpg")
        try:
            os.symlink(secreto, enlace)
        except (OSError, NotImplementedError):
            enlace = None
        afuera = [secreto, os.path.join(camara, "..", "..", "..", "privada", "secreto.jpg"), "secreto.jpg", camara, os.path.join(camara, "no-esta.jpg")] + ([enlace] if enlace else [])
        r = [llamar("selector_miniatura", x) for x in afuera]
        ok(all("error" in x and "imagen" not in x for x in r), "de afuera de las carpetas permitidas, nada: ni con «..», ni por un enlace simbólico, ni de una carpeta", str(r)[:120])
        r = [llamar("selector_miniatura", x) for x in (None, 7, ["a"], {"ruta": foto}, "", "\x00")] + [llamar("selector_miniatura")]
        ok(all("error" in x for x in r), "un pedido mal armado: error claro", str(r)[:100])
        ok(not os.path.isdir(os.path.join(api.cache, "miniaturas")) or not any("secreto" in n for _, _, ns in os.walk(api.cache) for n in ns), "y de lo de afuera no queda nada guardado")
        lista = llamar("selector_listar", camara).get("entradas", [])
        por_nombre = {x["nombre"]: x for x in lista}
        v = por_nombre.get("VID_20261215_103244.mp4", {})
        ok(v.get("clase") == "video" and por_nombre.get("IMG_1.jpg", {}).get("clase") == "imagen" and por_nombre.get("voz.mp3", {}).get("clase") == "audio",
           "lo que lista el selector dice qué es cada archivo", {n: x.get("clase") for n, x in por_nombre.items()})
        ok(isinstance(v.get("fecha"), int) and abs(v["fecha"] - os.stat(video).st_mtime) < 2 and v.get("tamano") == os.path.getsize(video),
           "y cuándo se modificó (para ordenar por más nuevos)", v.get("fecha"))
    finally:
        base.SELECTOR = None
        srv.cerrar()
        api.cerrar()

    print()
    print("TODO BIEN" if not FALLAS else "FALLARON %d: %s" % (len(FALLAS), ", ".join(FALLAS)))
    return 1 if FALLAS else 0


if __name__ == "__main__":
    sys.exit(main())
