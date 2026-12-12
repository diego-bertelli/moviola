# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fase 21: fotos como clips.

  1. motor/fotos.py: la foto se acomoda al cuadro (de costado según el EXIF, sin deformarse, con fondo difuminado o negro, con
     transparencia), el video dura un minuto a los cuadros pedidos, y se reusa del caché si la foto no cambió.
  2. El proyecto: una fuente que es una foto arranca con un clip de `largo` segundos, se guarda y se abre igual.
  3. Por la API: crear un proyecto desde varias fotos (en segundo plano, con transición y zoom lento), abrir una foto suelta con
     el tamaño de la foto, sumar una foto a un proyecto de video, y abrir un proyecto con el caché borrado (se rearma).
  4. Exportar: el video sale con la duración de los clips y con cada foto en su lugar.
Sin ventana. python pruebas/prueba_fotos.py
"""
import os
import shutil
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

TMP = tempfile.mkdtemp(prefix="prueba-fotos-")
os.environ["EDITOR_AJUSTES"] = os.path.join(TMP, "ajustes.json")       # los recientes de la prueba no van a los de la persona
os.environ["EDITOR_SIN_GPU"] = "1"

import av  # noqa: E402
from PIL import Image  # noqa: E402

from motor import fotos  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def foto(nombre, w, h, color, orientacion=None, alfa=False):
    """Una foto de un color con un cuadrado blanco arriba a la izquierda (para ver si se giró)."""
    im = Image.new("RGBA" if alfa else "RGB", (w, h), color + ((0,) if alfa else ()))
    marca = Image.new(im.mode, (w // 5, h // 5), (255, 255, 255) + ((255,) if alfa else ()))
    im.paste(marca, (0, 0))
    if alfa:
        centro = Image.new("RGBA", (w // 2, h // 2), color + (255,))
        im.paste(centro, (w // 4, h // 4))
    ruta = os.path.join(TMP, nombre)
    if orientacion:
        exif = Image.Exif()
        exif[0x0112] = orientacion
        im.save(ruta, exif=exif)
    else:
        im.save(ruta)
    return ruta


def cuadro_en(ruta, t):
    with av.open(ruta) as c:
        s = c.streams.video[0]
        for fr in c.decode(s):
            if fr.time is not None and fr.time >= t - 1e-3:
                return fr.to_image().convert("RGB")
    return None


def cerca(a, b, tol=30):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


ROJO, AZUL, VERDE = (200, 30, 30), (30, 40, 200), (30, 170, 60)


def parte_motor():
    print("=== 1. la foto se vuelve video ===")
    h_ = foto("horizontal.png", 800, 600, ROJO)
    v_ = foto("vertical.jpg", 600, 900, AZUL)
    g_ = foto("girada.jpg", 900, 600, VERDE, orientacion=6)       # el celular la guarda acostada; el EXIF dice «girar 90°»
    t_ = foto("transparente.png", 400, 400, ROJO, alfa=True)
    ok(fotos.es_foto("a.JPG") and fotos.es_foto("b.png") and not fotos.es_foto("c.mp4"), "reconoce las fotos por la extensión")
    im = fotos.componer(v_, 1920, 1080, "negro")
    ok(im.size == (1920, 1080) and im.getpixel((100, 540)) == (0, 0, 0) and cerca(im.getpixel((960, 700)), AZUL),
       "una foto vertical en un cuadro horizontal: centrada, con barras negras")
    im = fotos.componer(v_, 1920, 1080, "difuminar")
    lado = im.getpixel((100, 540))
    ok(lado != (0, 0, 0) and lado[2] > lado[0], "con fondo difuminado, los costados tienen el color de la foto", str(lado))
    im = fotos.componer(g_, 600, 900, "negro")
    ok(cerca(im.getpixel((540, 60)), (255, 255, 255)) and cerca(im.getpixel((300, 450)), VERDE),
       "una foto con el EXIF de costado se endereza", str(im.getpixel((540, 60))))
    im = fotos.componer(t_, 400, 400, "negro")
    ok(im.getpixel((10, 390)) == (0, 0, 0) and cerca(im.getpixel((200, 200)), ROJO), "lo transparente queda sobre el fondo")
    ok(fotos.medidas(1921, 1081) == (1920, 1080) and fotos.medidas(8000, 4000) == (4096, 2048), "el cuadro queda par y con un tope")

    carpeta = os.path.join(TMP, "cache")
    t0 = time.time()
    mp4 = fotos.video_de_foto(h_, carpeta, 640, 360, 25, "difuminar")
    dur = time.time() - t0
    with av.open(mp4) as c:
        s = c.streams.video[0]
        n = sum(1 for _ in c.demux(s) if _.size)
        ok(abs(float(c.duration / 1e6) - fotos.DURACION) < 0.1 and s.width == 640 and s.height == 360 and abs(float(s.average_rate) - 25) < 0.01
           and n == int(fotos.DURACION * 25), "un minuto de video, del tamaño y los cuadros pedidos", "%s cuadros, %.2f s" % (n, c.duration / 1e6))
    ok(cerca(cuadro_en(mp4, 30.0).getpixel((320, 180)), ROJO), "a la mitad sigue siendo la foto")
    t0 = time.time()
    otra = fotos.video_de_foto(h_, carpeta, 640, 360, 25, "difuminar")
    ok(otra == mp4 and time.time() - t0 < 0.5, "la misma foto otra vez: se reusa (%.1f s la primera)" % dur)
    ok(fotos.video_de_foto(h_, carpeta, 640, 360, 25, "negro") != mp4, "otro fondo, otro video")
    os.utime(h_, (time.time() + 5, time.time() + 5))
    ok(fotos.ruta_video(h_, carpeta, 640, 360, 25) != mp4, "si la foto cambia, no se reusa el video viejo")
    ok(not [x for x in os.listdir(carpeta) if "parcial" in x or x.startswith("foto-") is False and os.path.isdir(os.path.join(carpeta, x))],
       "no quedan archivos a medias")
    for malo, motivo in ((os.path.join(TMP, "no-existe.jpg"), "una foto que no está"),):
        try:
            fotos.video_de_foto(malo, carpeta, 640, 360, 25)
            ok(False, "error claro: " + motivo)
        except fotos.ErrorFoto:
            ok(True, "error claro: " + motivo)
    roto = os.path.join(TMP, "rota.jpg")
    open(roto, "wb").write(b"esto no es una foto")
    try:
        fotos.video_de_foto(roto, carpeta, 640, 360, 25)
        ok(False, "una foto rota da un error claro")
    except fotos.ErrorFoto as e:
        ok("rota.jpg" in str(e), "una foto rota da un error claro", str(e))
    return h_, v_, g_


def parte_proyecto(mp4_foto, ruta_foto):
    print("=== 2. el proyecto ===")
    from motor.proyecto import Proyecto
    p = Proyecto()
    fid = p.agregar_fuente(mp4_foto, "video", 60.0, None, 0, ancho=640, alto=360, fps=25.0, foto={"ruta": ruta_foto, "fondo": "negro", "largo": 3.0})
    p.nuevo_desde_fuente(fid)
    c = p.pista("V1")["clips"][0]
    ok(abs(c["hasta"] - c["desde"] - 3.0) < 1e-6 and not any(x["id"] == "A1" for x in p.pistas),
       "el clip de una foto dura lo pedido (3 s), sin pista de audio")
    fid2 = p.agregar_fuente(mp4_foto, "video", 60.0, None, 0, ancho=640, alto=360, fps=25.0, foto={"ruta": ruta_foto, "fondo": "negro"})
    p.insertar_fuente(fid2)
    ok(abs(p.duracion() - (3.0 + fotos.LARGO_INICIAL)) < 1e-6, "sin largo, la foto entra con %g s" % fotos.LARGO_INICIAL)
    ok(p.validar() == [], "validar() sin quejas", str(p.validar()))
    q = Proyecto.cargar_dict(p.a_dict())
    sin_hist = lambda d: {k: v for k, v in d.items() if k not in ("puede_deshacer", "puede_rehacer")}
    ok(q.fuentes[fid]["foto"]["ruta"] == ruta_foto and sin_hist(q.a_dict()) == sin_hist(p.a_dict()), "se guarda y se abre igual")
    p.fuentes[fid]["foto"] = "x"
    ok(any("foto" in m for m in p.validar()), "validar() ve una foto rota")


def esperar(f, segundos=120):
    t = time.time()
    while time.time() - t < segundos:
        e = f()
        if e.get("estado") not in ("armando",):
            return e
        time.sleep(0.2)
    return {}


def parte_app(h_, v_, g_):
    print("=== 3. por la API de la app ===")
    import app
    api = app.API()
    api.cache = os.path.join(TMP, "cache-app")
    app.crear_servidor(api)
    try:
        ok("error" in api.fotos_iniciar([], {}), "sin fotos: error claro")
        open(os.path.join(TMP, "notas.txt"), "w").close()
        ok("error" in api.fotos_iniciar([h_, os.path.join(TMP, "notas.txt")], {}), "un archivo que no es foto ni video: error claro")
        ok("error" in api.fotos_iniciar([h_, os.path.join(TMP, "no-esta.mp4")], {}), "un video que no está: error claro")
        ok("error" in api.fotos_iniciar([h_], {"formato": "panoramico"}), "un formato raro: error claro")
        ok("error" in api.fotos_iniciar([h_], {"segundos": 0}), "una duración de cero: error claro")
        ok("error" in api.fotos_iniciar([h_], {"transicion": "tirabuzon"}), "una transición que no existe: error claro")
        r = api.fotos_iniciar([h_, v_, g_], {"formato": "vertical", "segundos": 2.5, "fondo": "difuminar", "transicion": "disolver", "zoom": True})
        ok(r.get("ok") and r.get("total") == 3, "arranca en segundo plano", str(r))
        e = esperar(api.fotos_estado)
        ok(e.get("estado") == "listo" and e.get("hechas") == 3 and "_lista" not in e, "termina, sin mostrar lo interno", str(e))
        info = api.fotos_abrir()
        ok(not info.get("error") and not info.get("aviso"), "arma el proyecto", str(info.get("error") or info.get("aviso")))
        p = api.proyecto
        clips = p.pista("V1")["clips"]
        nombres = [info["proyecto"]["fuentes"][c["fuente"]]["nombre"] for c in clips]
        ok(len(clips) == 3 and nombres == ["horizontal.png", "vertical.jpg", "girada.jpg"], "las tres fotos en orden, con su nombre", str(nombres))
        f0 = p.fuentes[clips[0]["fuente"]]
        ok((f0["ancho"], f0["alto"]) == (1080, 1920), "en formato vertical", "%sx%s" % (f0["ancho"], f0["alto"]))
        ok(all(any(e["tipo"] == "zoom_lento" for e in c.get("efectos", [])) for c in clips), "cada foto con zoom lento")
        ok(all(c.get("transicion") and c["transicion"]["tipo"] == "disolver" for c in clips[1:]) and not clips[0].get("transicion"),
           "disolvencia entre una foto y la siguiente")
        ok(abs(p.duracion() - 7.5) < 1e-6, "dura 3 x 2,5 s (la transición no cambia la duración)", str(p.duracion()))
        ok(api.proyecto._deshacer == [], "armarlo no deja pasos para deshacer")
        ok(not any(x["tipo"] == "audio" and x["clips"] for x in p.pistas), "sin pista de audio")

        print("=== 3b. una foto suelta ===")
        info = api.abrir(v_)
        ok(info == {"foto": {"ruta": os.path.abspath(v_)}}, "abrir una foto sola (con el modo Fotos) no arma un video: la entrega al modo Fotos", str(info))
        info = api._abrir_fotos([os.path.abspath(v_)], {"formato": "foto"}, recordar=os.path.abspath(v_))
        f0 = api.proyecto.fuentes[api.fid_principal]
        ok(not info.get("error") and info.get("nombre") == "vertical.jpg" and (f0["ancho"], f0["alto"]) == (1280, 1920),
           "y «Video con una foto» sigue armando un proyecto con la forma de la foto", str(info.get("error") or (f0["ancho"], f0["alto"])))
        ok(abs(api.proyecto.duracion() - fotos.LARGO_INICIAL) < 1e-6, "y dura %g s" % fotos.LARGO_INICIAL)

        print("=== 3c. sumar una foto a un proyecto de video ===")
        import prueba_exportar as ex
        video = ex.crear_video(os.path.join(TMP, "video.mp4")) if hasattr(ex, "crear_video") else None
        if video is None:
            video = os.path.join(TMP, "video.mp4")
            from motor import herramienta
            import subprocess
            subprocess.run([herramienta("ffmpeg"), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=3",
                            "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                            "-shortest", video], check=True)
        info = api.abrir(video)
        r = api.agregar_medio(h_)
        ok(not r.get("error") and not r.get("repetido"), "suma la foto al panel", str(r.get("error")))
        f = api.proyecto.fuentes[r["fuente"]]
        ok((f["ancho"], f["alto"]) == (640, 360) and abs(f["fps"] - 25) < 0.01, "con el cuadro y los cuadros por segundo del video", str((f["ancho"], f["alto"], f["fps"])))
        ok(r["proyecto"]["fuentes"][r["fuente"]]["nombre"] == "horizontal.png", "con el nombre de la foto")
        ok(api.agregar_medio(h_).get("repetido"), "la misma foto otra vez: ya estaba")
        res = api._editar("insertar_fuente", r["fuente"])
        ok(not res.get("error") and abs(api.proyecto.duracion() - 3.0 - fotos.LARGO_INICIAL) < 0.05, "al final de la línea de tiempo, con %g s" % fotos.LARGO_INICIAL,
           str(res.get("error") or api.proyecto.duracion()))

        print("=== 3d. guardar, borrar el caché y abrir ===")
        destino = os.path.join(TMP, "con-foto.moviola")
        api.ruta_proyecto = destino
        g = api.guardar_proyecto()
        ok(not g.get("error") and os.path.isfile(destino), "se guarda", str(g.get("error")))
        shutil.rmtree(os.path.join(TMP, "cache-app"))
        info = api.abrir_proyecto(destino)
        f = api.proyecto.fuentes[r["fuente"]]
        ok(not info.get("error") and os.path.isfile(f["ruta"]), "se abre aunque el caché se haya borrado: el video de la foto se rearma",
           str(info.get("error")))
        os.rename(h_, h_ + ".movida")
        shutil.rmtree(os.path.join(TMP, "cache-app"))
        info = api.abrir_proyecto(destino)
        ok("horizontal.png" in (info.get("error") or ""), "sin la foto ni el caché: dice qué foto falta", str(info.get("error")))
        os.rename(h_ + ".movida", h_)

        print("=== 3e. fotos y videos mezclados ===")
        for orden, nombres_esperados in (([h_, video, v_, g_], ["horizontal.png", "video.mp4", "vertical.jpg", "girada.jpg"]),
                                          ([video, h_], ["video.mp4", "horizontal.png"])):
            r = api.fotos_iniciar(orden, {"formato": "horizontal", "segundos": 2.0, "fondo": "negro", "transicion": "disolver", "zoom": True})
            ok(r.get("ok") and r.get("total") == len(orden), "acepta fotos y videos juntos", str(r))
            e = esperar(api.fotos_estado)
            ok(e.get("estado") == "listo", "prepara solo las fotos y termina", str(e))
            info = api.fotos_abrir()
            ok(not info.get("error") and not info.get("aviso"), "arma el proyecto", str(info.get("error") or info.get("aviso")))
            p = api.proyecto
            clips = p.pista("V1")["clips"]
            fu = api._proyecto_dict()["fuentes"]
            nombres = [fu[c["fuente"]]["nombre"] for c in clips]
            ok(nombres == nombres_esperados, "en el orden elegido", str(nombres))
            es_foto = [isinstance(p.fuentes[c["fuente"]].get("foto"), dict) for c in clips]
            largos = [round(c["fin"] - c["inicio"], 2) if "fin" in c else None for c in clips]
            ok(all(any(x["tipo"] == "zoom_lento" for x in c.get("efectos", [])) == f for c, f in zip(clips, es_foto)),
               "zoom lento solo en las fotos")
            # Un video entra entero: no le sobra imagen a los lados del corte, así que la transición va solo entre dos fotos.
            quiere = [i > 0 and es_foto[i] and es_foto[i - 1] for i in range(len(clips))]
            ok([bool(c.get("transicion")) for c in clips] == quiere, "transición entre fotos seguidas (con un video entero no entra)",
               str([bool(c.get("transicion")) for c in clips]))
            ok(abs(p.duracion() - (2.0 * sum(es_foto) + 3.0)) < 0.1, "las fotos 2 s y el video entero (3 s)", str((p.duracion(), largos)))
            audio = [c for x in p.pistas if x["tipo"] == "audio" for c in x["clips"]]
            ok(len(audio) == 1 and fu[audio[0]["fuente"]]["nombre"] == "video.mp4", "el video entra con su sonido",
               str([fu[c["fuente"]]["nombre"] for c in audio]))
            ok(p._deshacer == [], "armarlo no deja pasos para deshacer")
        return destino
    finally:
        api._cancelar_todo(1.0) if hasattr(api, "_cancelar_todo") else None


def parte_exportar(destino):
    print("=== 4. exportar ===")
    import json
    from motor import exportar
    from motor.proyecto import Proyecto
    with open(destino, encoding="utf-8") as f:
        d = json.load(f)
    import app
    api = app.API()
    api.cache = os.path.join(TMP, "cache-app")
    app.crear_servidor(api)
    info = api.abrir_proyecto(destino)
    ok(not info.get("error"), "el proyecto con la foto se abre", str(info.get("error")))
    r = exportar.exportar(api.proyecto, TMP, "con-foto", formato="original")
    with av.open(r["archivo"]) as c:
        largo = c.duration / 1e6
    ok(abs(largo - (3.0 + fotos.LARGO_INICIAL)) < 0.15, "dura lo que el video más la foto", "%.2f s" % largo)
    ok(cerca(cuadro_en(r["archivo"], 5.5).getpixel((320, 180)), ROJO, 40), "y en el tramo de la foto se ve la foto",
       str(cuadro_en(r["archivo"], 5.5).getpixel((320, 180))))


def main():
    try:
        h_, v_, g_ = parte_motor()
        mp4 = fotos.video_de_foto(h_, os.path.join(TMP, "cache"), 640, 360, 25, "negro")
        parte_proyecto(mp4, h_)
        destino = parte_app(h_, v_, g_)
        parte_exportar(destino)
    except Exception:
        import traceback
        traceback.print_exc()
        ok(False, "la prueba termino sin excepciones")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
