# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los proyectos con que se vigila lo que el exportador decide: los de UNA sola pista de video, que tienen que exportarse igual
que antes de que existieran las pistas de arriba (2.0), y, desde que existen, los de un video encima de otro (CON_CAPAS).

Cada caso arma un proyecto con las operaciones del modelo y dice con qué opciones se exporta. `firma()` devuelve, sin correr
FFmpeg, todo lo que el exportador decide para ese proyecto: tamaño, cuadros por segundo, duración, las entradas (qué tramo de qué
archivo) y el grafo de filtros, línea por línea. `pruebas/prueba_grafos_referencia.py` compara eso con lo guardado en grafos.json.

No hacen falta medios de verdad: los archivos son de mentira (vacíos) y lo que FFmpeg diría de ellos (`proxy.sondear`) está
escrito acá abajo, en MEDIOS. Por eso da lo mismo en cualquier sistema y tarda menos de un segundo. Ver README.md.
"""

import contextlib
import json
import os
import re
import shutil
import tempfile

from motor import capacidades, exportar, proxy
from motor import previa as _previa
from motor.proyecto import CAPA, Proyecto

AQUI = os.path.dirname(os.path.abspath(__file__))
REFERENCIA = os.path.join(os.path.dirname(AQUI), "proyectos_referencia")


def _video(indice, ancho, alto, fps, sar="1:1", inicio="0.000000", r_fps=None, extra=None):
    return dict({"index": indice, "codec_type": "video", "width": ancho, "height": alto, "avg_frame_rate": fps,
                 "r_frame_rate": r_fps or fps, "sample_aspect_ratio": sar, "start_time": inicio}, **(extra or {}))


def _audios(*indices):
    return [{"index": i, "codec_type": "audio"} for i in indices]


def _parejos(fps, cuadros):
    return [round(i / float(fps), 6) for i in range(cuadros)]


def _desparejos(cuadros):
    """Tiempos de un video de cuadros por segundo variables (un celular): cerca de 30, nunca parejos, siempre los mismos."""
    t, out = 0.0, []
    for i in range(cuadros):
        out.append(round(t, 6))
        t += (0.0300, 0.0367, 0.0333, 0.0351, 0.0316)[i % 5]
    return out


# Lo que el programa sabe de cada archivo: "sondeo" es lo que devuelve proxy.sondear (FFmpeg); el resto, lo que guarda el proyecto.
MEDIOS = {
    "fuente.mp4": {"tipo": "video", "duracion": 6.0, "pistas_audio": 1, "inicio": 0.0, "tiempos": _parejos(30, 180),
                   "sondeo": {"duracion": 6.0, "inicio_contenedor": 0.0, "video": _video(0, 640, 360, "30/1"), "audios": _audios(1),
                              "hdr": False, "entrelazado": False}},
    # otro tamaño, otros cuadros por segundo, dos pistas de sonido y un contenedor que no empieza en cero
    "otra.mp4": {"tipo": "video", "duracion": 4.0, "pistas_audio": 2, "inicio": 0.08, "tiempos": _parejos(25, 100),
                 "sondeo": {"duracion": 4.12, "inicio_contenedor": 0.04, "video": _video(0, 1280, 720, "25/1", inicio="0.080000"),
                            "audios": _audios(1, 2), "hdr": False, "entrelazado": False}},
    # de celular: parado (girado 90 grados), HDR y con cuadros por segundo de televisión
    "celular.mov": {"tipo": "video", "duracion": 5.0, "pistas_audio": 1, "inicio": 0.0, "tiempos": _parejos(30000 / 1001.0, 150),
                    "sondeo": {"duracion": 5.005, "inicio_contenedor": 0.0,
                               "video": _video(0, 1920, 1080, "30000/1001", extra={"side_data_list": [{"rotation": -90}], "color_transfer": "arib-std-b67"}),
                               "audios": _audios(1), "hdr": True, "entrelazado": False}},
    # de cámara vieja: entrelazado y con pixeles que no son cuadrados
    "vieja.mpg": {"tipo": "video", "duracion": 5.0, "pistas_audio": 1, "inicio": 0.0, "tiempos": _parejos(25, 125),
                  "sondeo": {"duracion": 5.0, "inicio_contenedor": 0.0, "video": _video(0, 720, 576, "25/1", sar="16:15", extra={"field_order": "tt"}),
                             "audios": _audios(1), "hdr": False, "entrelazado": True}},
    # cuadros por segundo variables
    "variable.mp4": {"tipo": "video", "duracion": 5.0, "pistas_audio": 1, "inicio": 0.0, "tiempos": _desparejos(150),
                     "sondeo": {"duracion": 5.0, "inicio_contenedor": 0.0, "video": _video(0, 1280, 720, "2997/100", r_fps="60/1"),
                                "audios": _audios(1), "hdr": False, "entrelazado": False}},
    "musica.mp3": {"tipo": "audio", "duracion": 6.0, "pistas_audio": 1,
                   "sondeo": {"duracion": 6.0, "inicio_contenedor": 0.0, "video": None, "audios": _audios(0), "hdr": False, "entrelazado": False}},
    "locucion.wav": {"tipo": "audio", "duracion": 3.0, "pistas_audio": 1,
                     "sondeo": {"duracion": 3.0, "inicio_contenedor": 0.0, "video": None, "audios": _audios(0), "hdr": False, "entrelazado": False}},
}


class Banco:
    """Una carpeta temporal con los archivos de mentira, y `proxy.sondear` contestando lo de MEDIOS mientras dura el `with`."""

    def __enter__(self):
        self.carpeta = tempfile.mkdtemp(prefix="grafos-")
        for nombre in MEDIOS:
            open(os.path.join(self.carpeta, nombre), "wb").close()
        # los archivos de un efecto: el exportador los copia a su carpeta de trabajo, no los abre
        from PIL import Image
        Image.new("RGBA", (64, 32), (20, 40, 240, 255)).save(os.path.join(self.carpeta, "logo.png"))
        Image.new("RGB", (320, 180), (40, 160, 60)).save(os.path.join(self.carpeta, "fondo.png"))
        with open(os.path.join(self.carpeta, "color.cube"), "w", encoding="ascii", newline="\n") as f:
            f.write("LUT_3D_SIZE 2\n" + "".join("%d %d %d\n" % (r, g, b) for b in (0, 1) for g in (0, 1) for r in (0, 1)))
        self._sondear = proxy.sondear
        proxy.sondear = self.sondear
        # qué filtros tiene FFmpeg tampoco se le pregunta al de esta computadora: se supone el completo
        self._tiene_filtro = capacidades.tiene_filtro
        capacidades.tiene_filtro = lambda nombre: True
        return self

    def __exit__(self, *_):
        proxy.sondear = self._sondear
        capacidades.tiene_filtro = self._tiene_filtro
        shutil.rmtree(self.carpeta, ignore_errors=True)

    def sondear(self, ruta):
        return MEDIOS[os.path.basename(ruta)]["sondeo"]

    def ruta(self, nombre):
        return os.path.join(self.carpeta, nombre)

    def fuente(self, p, nombre):
        m = MEDIOS[nombre]
        extra = {"inicio": m["inicio"]} if m["tipo"] == "video" else {}
        return p.agregar_fuente(self.ruta(nombre), m["tipo"], m["duracion"], m.get("tiempos"), m["pistas_audio"], **extra)

    def proyecto(self, nombre="fuente.mp4"):
        p = Proyecto()
        p.nuevo_desde_fuente(self.fuente(p, nombre))
        return p

    def archivo(self, nombre):
        """Un proyecto de referencia guardado (pruebas/proyectos_referencia), abierto con los archivos de mentira."""
        with open(os.path.join(REFERENCIA, nombre + ".moviola"), encoding="utf-8") as f:
            d = json.load(f)
        for f in d["fuentes"].values():
            f["ruta"] = self.ruta(os.path.basename(f["ruta"]))
        return Proyecto.cargar_dict(d, lambda f: MEDIOS[os.path.basename(f["ruta"])].get("tiempos"))


def v1(p):
    return p.pista("V1")["clips"]


def a1(p):
    return p.pista("A1")["clips"]


def musica(b, p, nombre="musica.mp3", **kw):
    """Agrega un audio suelto y devuelve (id de su clip, id de su pista)."""
    cid = p.agregar_audio(b.fuente(p, nombre), **kw)
    pista, _ = p.clip(cid)
    return cid, pista["id"]


# ------------------------------------------------------------------------------------------------------------- los casos
# Cada uno devuelve el proyecto, o (proyecto, opciones de firma()).

def entero(b):
    return b.proyecto()


def cortes(b):
    p = b.proyecto()
    p.dividir(2.0)
    p.dividir(4.0)
    p.borrar_rango(2.0, 4.0)
    p.dividir(1.0)
    p.fade(v1(p)[0]["id"], "in", 0.5)
    p.fade(v1(p)[-1]["id"], "out", 0.8, color="blanco")
    p.fade(a1(p)[0]["id"], "in", 0.5, curva="qsin")
    p.fade(a1(p)[-1]["id"], "out", 0.8, curva="exp")
    p.volumen(a1(p)[1]["id"], 0.6)
    return p


def tramos_de_audio(b):
    p = b.proyecto()
    p.aplicar_a_tramo(0.5, 1.0, "silencio")
    p.aplicar_a_tramo(1.5, 2.0, "ganancia", 1.8)
    p.aplicar_a_tramo(2.5, 3.0, "fundido_entrada")
    p.aplicar_a_tramo(3.5, 4.0, "fundido_salida")
    p.aplicar_a_tramo(4.5, 5.0, "invertir")
    return p


def tiempo(b):
    p = b.proyecto()
    p.dividir(1.0)
    p.dividir(2.0)
    p.dividir(3.0)
    p.dividir(4.0)
    g = [c["grupo"] for c in v1(p)]
    p.velocidad(g[0], 2.0)
    p.velocidad(g[1], 0.5, True, True)                # cámara lenta con cuadros inventados
    p.reversa(g[2])
    p.velocidad(g[3], 1.5, False)                     # como una cinta: cambia el tono
    p.repetir_grupo(g[4], 2)
    return p


def transiciones(b):
    p = b.proyecto()
    p.dividir(1.5)
    p.dividir(3.0)
    p.dividir(4.5)
    g = [c["grupo"] for c in v1(p)]
    p.poner_transicion(g[1], "disolver", 1.0)
    p.poner_transicion(g[2], "deslizar_izquierda", 0.5)
    p.poner_transicion(g[3], "circulo", 0.6)
    p.fade(v1(p)[0]["id"], "in", 0.4)
    return p


def todas_las_transiciones(b):
    from motor import efectos
    p = b.proyecto()
    tipos = list(efectos.TRANSICIONES)
    paso = 6.0 / (len(tipos) + 1)
    for i in range(1, len(tipos) + 1):
        p.dividir(round(i * paso * 30) / 30.0)
    grupos = [c["grupo"] for c in v1(p)]
    for g, tipo in zip(grupos[1:], tipos):
        p.poner_transicion(g, tipo, 0.2)
    return p


def claves(b):
    p = b.proyecto()
    cid = v1(p)[0]["id"]
    e = p.agregar_efecto(cid, "color_basico", {"brillo": 0.05})
    p.clave_poner(cid, e, "brillo", 0.0, 0.0)
    p.clave_poner(cid, e, "brillo", 2.0, 0.1, "suave")
    p.clave_poner(cid, e, "brillo", 4.0, -0.1, "resorte")
    p.clave_poner(cid, e, "saturacion", 1.0, 0.5, "entra")
    p.clave_poner(cid, e, "saturacion", 5.0, 1.5, "sale")
    z = p.agregar_efecto(cid, "zoom_lento", {})
    assert z
    cm, _ = musica(b, p)
    p.volumen(cm, 0.5)
    p.clave_poner(cm, "", "volumen", 0.0, 1.0)
    p.clave_poner(cm, "", "volumen", 3.0, 0.2, "suave")
    p.dividir(3.0)                                     # las claves siguen en las dos mitades
    p.velocidad(v1(p)[1]["grupo"], 2.0)                # y con otra velocidad
    return p


def efectos_de_imagen(b):
    p = b.proyecto()
    for t in (1.0, 2.0, 3.0, 4.0, 5.0):
        p.dividir(t)
    c = [x["id"] for x in v1(p)]
    p.agregar_efecto(c[0], "color_basico", {"brillo": 0.1, "contraste": 1.2, "saturacion": 0.8})
    p.agregar_efecto(c[0], "voltear", {"horizontal": True})
    p.agregar_efecto(c[1], "temperatura", {"kelvin": 4500})
    p.agregar_efecto(c[1], "curvas_luz", {"sombras": 0.2, "luces": -0.1})
    p.agregar_efecto(c[2], "reducir_ruido_imagen", {})
    p.agregar_efecto(c[2], "enfocar", {})
    p.agregar_efecto(c[3], "lente", {"k1": -0.2, "k2": 0.05})
    p.agregar_efecto(c[3], "enderezar", {"angulo": 2.0})
    p.agregar_efecto(c[4], "recortar_bordes", {"izquierda": 10, "derecha": 5, "arriba": 0, "abajo": 8})
    apagado = p.agregar_efecto(c[4], "voltear", {"vertical": True})
    p.activar_efecto(c[4], apagado, False)            # un efecto apagado no entra
    p.agregar_efecto(c[5], "zoom_lento", {})
    p.agregar_efecto(c[5], "estabilizar", {})
    return p


def girado(b):
    p = b.proyecto()
    p.agregar_efecto(v1(p)[0]["id"], "rotar", {"grados": "90"})       # cambia el tamaño de la salida «original»
    return p


def efectos_con_archivo(b):
    p = b.proyecto()
    p.dividir(2.0)
    p.dividir(4.0)
    c = [x["id"] for x in v1(p)]
    p.agregar_efecto(c[0], "lut", {"archivo": b.ruta("color.cube")})
    p.agregar_efecto(c[0], "superponer", {"archivo": b.ruta("logo.png")})
    logo = p.agregar_efecto(c[1], "superponer", {"archivo": b.ruta("logo.png"), "posicion": "libre", "x": 30.0, "y": 60.0, "tamano": 25,
                                                 "opacidad": 0.6, "desde": 0.5, "hasta": 1.5})
    p.clave_poner(c[1], logo, "x", 2.2, 10.0)
    p.clave_poner(c[1], logo, "x", 3.5, 90.0, "suave")
    p.clave_poner(c[1], logo, "tamano", 2.2, 10)
    p.clave_poner(c[1], logo, "tamano", 3.5, 40)
    p.clave_poner(c[1], logo, "opacidad", 2.2, 0.2)
    p.clave_poner(c[1], logo, "opacidad", 3.5, 1.0)
    p.agregar_efecto(c[2], "quitar_fondo", {"similitud": 0.15})
    p.agregar_efecto(c[2], "quitar_fondo", {"fondo": "imagen", "imagen": b.ruta("fondo.png"), "similitud": 0.15})
    return p


def efectos_de_sonido(b):
    p = b.proyecto()
    for t in (1.0, 2.0, 3.0, 4.0, 5.0):
        p.dividir(t)
    c = [x["id"] for x in a1(p)]
    for i, tipos in enumerate((("pasa_altos", "pasa_bajos", "graves_agudos"), ("quitar_ruido", "quitar_clics", "nivelar_voz"),
                               ("compresor", "puerta", "limitador"), ("eco", "reverb"), ("vinilo", "radio_am"), ("tono", "invertir_audio"))):
        for tipo in tipos:
            p.agregar_efecto(c[i], tipo, {})
    p.agregar_efecto(c[0], "reverb", {"cantidad": 60})          # dos reverberaciones: cada una con sus etiquetas
    return p


def con_musica(b):
    p = b.proyecto()
    p.dividir(2.0)
    p.dividir(3.0)
    p.borrar_rango(2.0, 3.0)
    cm, pista = musica(b, p, inicio=0.5, desde=1.0, hasta=5.0)
    p.fade(cm, "in", 1.0)
    p.fade(cm, "out", 1.0, curva="log")
    p.volumen(cm, 0.4)
    p.ducking(pista, True, 15)
    cl, _ = musica(b, p, "locucion.wav", inicio=1.0)            # se pisa con la música: va a otra pista
    p.agregar_efecto(cl, "compresor", {})
    return p


def audio_del_video_mudo(b):
    p = b.proyecto()
    musica(b, p)
    p.silenciar("A1")
    return p


def dos_archivos(b):
    p = b.proyecto()
    p.dividir(3.0)
    r = p.insertar_fuente(b.fuente(p, "otra.mp4"), 3.0)          # en el medio: otro tamaño y otros cuadros por segundo
    p.dividir(4.0)
    otra = [c for c in a1(p) if c["grupo"] == r["grupo"]][0]
    p.cambiar_pista_audio(otra["id"], 1)                        # la segunda pista de sonido de ese archivo
    return p


def vertical_recortado(b):
    return dos_archivos(b), {"formato": "vertical", "encuadre": "recortar", "foco": (0.3, 0.5)}


def horizontal_con_barras(b):
    return dos_archivos(b), {"formato": "horizontal", "encuadre": "barras"}


def cuadrado_a_24(b):
    return dos_archivos(b), {"formato": "cuadrado", "fps": "24"}


def celular_y_camara_vieja(b):
    p = b.proyecto("celular.mov")
    p.insertar_fuente(b.fuente(p, "vieja.mpg"))
    p.dividir(2.0)
    return p


def camara_vieja_sola(b):
    return b.proyecto("vieja.mpg")


def cuadros_variables(b):
    p = b.proyecto("variable.mp4")
    p.dividir(2.0)
    p.borrar_rango(1.0, 2.0)
    return p


def solo_audio(b):
    p = b.proyecto("musica.mp3")
    p.dividir(2.0)
    p.borrar_rango(2.0, 3.0)
    return p, {"formato": "mp3"}


def sonido_de_un_video(b):
    return cortes(b), {"formato": "wav"}


def nivelado_medir(b):
    return con_musica(b), {"medir": -14.0}


def nivelado_final(b):
    return con_musica(b), {"normalizar": {"objetivo": -14.0, "input_i": "-23.50", "input_tp": "-5.20", "input_lra": "6.10",
                                          "input_thresh": "-33.90", "target_offset": "0.30"}}


def gif(b):
    return cortes(b), {"gif": {"ancho": 320, "fps": 15}}


def vista_previa(b):
    return transiciones(b), {"previa": 2.0}


def titulo(b):
    p = b.proyecto()
    p.agregar_efecto(v1(p)[0]["id"], "texto", {"texto": "Hola, ¿qué tal? 100 %: «sí»", "desde": 1.0, "hasta": 4.0})
    return p


def subtitulos_quemados(b):
    p = b.proyecto()
    p.subtitulos_poner([{"inicio": 0.5, "fin": 2.0, "texto": "Primera frase"}, {"inicio": 2.5, "fin": 4.0, "texto": "Segunda, con ñ y acentos: áéíóú"}])
    return p, {"subtitulos": True}


def _archivo(nombre):
    def caso(b):
        return b.archivo(nombre)
    return caso


# ------------------------------------------------------------------------------- un video encima de otro (pistas de arriba)
# Lo que cada mecanismo hace está MEDIDO en el archivo exportado (pruebas/prueba_pistas_exportar.py). Acá se guarda el grafo que arma el
# exportador para proyectos más enredados, para que un cambio no pase sin que alguien lo mire.

def capas_encima(b):
    p = b.proyecto()
    r = p.poner_encima(b.fuente(p, "otra.mp4"), 1.517)       # a pantalla completa; otro tamaño, otros cuadros por segundo, dos pistas de sonido
    p.recortar_borde(r["grupo"], "fin", 4.0)
    return p


def capas_recuadro(b):
    p = b.proyecto()
    r = p.poner_encima(b.fuente(p, "otra.mp4"), 0.5)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "abajo_derecha", "tamano": 30, "margen": 4, "opacidad": 0.8})
    p.fade(r["clip"], "in", 0.5)
    p.fade(r["clip"], "out", 0.8)
    r = p.poner_encima(b.fuente(p, "celular.mov"), 1.0)      # se pisa con el otro: va a V3. Parado y HDR: al 60 % no entra de alto
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "centro", "tamano": 60})
    return p


def capas_claves(b):
    p = b.proyecto()
    cid = p.poner_encima(b.fuente(p, "otra.mp4"), 1.0)["clip"]
    p.capa_cambiar(cid, {"modo": "recuadro", "posicion": "libre", "tamano": 25, "x": 10.0, "y": 20.0})
    p.clave_poner(cid, CAPA, "x", 1.5, 0.0, "suave")
    p.clave_poner(cid, CAPA, "x", 3.5, 100.0)
    p.clave_poner(cid, CAPA, "y", 1.5, 0.0, "resorte")
    p.clave_poner(cid, CAPA, "y", 3.0, 60.0)
    p.clave_poner(cid, CAPA, "y", 4.5, 20.0)
    p.clave_poner(cid, CAPA, "tamano", 2.0, 20, "entra")
    p.clave_poner(cid, CAPA, "tamano", 4.0, 55)
    p.clave_poner(cid, CAPA, "opacidad", 1.2, 0.3, "sale")
    p.clave_poner(cid, CAPA, "opacidad", 2.2, 1.0)
    p.fade(cid, "out", 0.4)
    return p


def capas_islas(b):
    p = b.proyecto()
    r = p.poner_encima(b.fuente(p, "otra.mp4"), 0.5)         # de 0,5 a 4,5
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_izquierda", "tamano": 35})
    for desde, hasta in ((3.6, 4.0), (2.2, 2.7), (1.0, 1.4)):     # como después de «Cortar silencios»: cuatro pedazos pegados, UNA isla
        p.borrar_rango(desde, hasta)
    r = p.poner_encima(b.fuente(p, "vieja.mpg"), 3.4)        # en la misma pista, más adelante y en otro lugar: otra isla
    p.recortar_borde(r["grupo"], "fin", 4.4)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "centro", "tamano": 45})
    r = p.poner_encima(next(iter(p.fuentes)), 0.2)           # y uno en V3, que tapa a los de V2
    p.recortar_borde(r["grupo"], "fin", 1.5)
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "arriba_derecha", "tamano": 20, "margen": 1})
    return p


def capas_sobrante(b):
    p = b.proyecto()                                         # 6 s
    p.borrar_rango(2.0, 3.0)
    segundo = v1(p)[1]["grupo"]
    p.poner_transicion(segundo, "disolver", 0.5)
    p.velocidad(segundo, 1.25)                               # la principal queda de 4,4 s, con una cadena de dos clips
    r = p.poner_encima(b.fuente(p, "otra.mp4"), 3.3)         # y el de arriba sigue casi tres segundos después de su final
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "centro", "tamano": 50})
    return p


def capas_principal_vacia(b):
    p = b.proyecto()
    p.poner_encima(b.fuente(p, "otra.mp4"), 6.5)
    p.borrar_rango(0.0, 6.0)                                 # se borra toda la principal: queda el clip de arriba, sobre negro
    return p


def capas_pantalla_verde(b):
    p = b.proyecto()
    cid = p.poner_encima(b.fuente(p, "otra.mp4"), 1.0)["clip"]
    p.agregar_efecto(cid, "color_basico", {"contraste": 1.1})                 # antes de quitar el fondo: un filtro más de la cadena
    p.agregar_efecto(cid, "quitar_fondo", {"fondo": "transparente", "similitud": 0.15})
    p.agregar_efecto(cid, "temperatura", {"kelvin": 4500})                    # dos que solo cambian el color: se aparta la transparencia
    p.agregar_efecto(cid, "enfocar", {"cantidad": 1.5})
    p.agregar_efecto(cid, "voltear", {})                                      # uno que mueve la imagen: la lleva consigo
    p.agregar_efecto(cid, "quitar_fondo", {"fondo": "transparente", "color": "azul", "similitud": 0.15})   # otro color: se junta con la anterior
    p.clave_poner(cid, CAPA, "opacidad", 2.0, 0.4)
    p.clave_poner(cid, CAPA, "opacidad", 3.0, 1.0)
    p.agregar_efecto(v1(p)[0]["id"], "quitar_fondo", {"fondo": "transparente", "similitud": 0.15})   # en la principal no hay nada abajo: negro
    return p


def capas_tiempo(b):
    p = b.proyecto()
    r = p.poner_encima(b.fuente(p, "variable.mp4"), 0.7)     # de cuadros por segundo variables
    p.recortar_borde(r["grupo"], "fin", 3.7)
    p.velocidad(r["grupo"], 1.5)
    p.reversa(r["grupo"])
    p.capa_cambiar(r["clip"], {"modo": "recuadro", "posicion": "libre", "tamano": 40, "x": 0.0, "y": 100.0})
    p.clave_poner(r["clip"], CAPA, "x", 1.0, 0.0)
    p.clave_poner(r["clip"], CAPA, "x", 2.5, 100.0)
    return p


def capas_transiciones(b):
    """Una por mecanismo: un fundido, por un color, con máscara y deslizando; a pantalla completa, en un recuadro, y con claves."""
    p = b.proyecto()
    otra = b.fuente(p, "otra.mp4")
    casos = (("disolver", "fundido_negro", {}), ("deslizar_izquierda", "deslizar_derecha", {}), ("circulo", "granulado", {}),
             ("deslizar_derecha", "cortina_izquierda", {"modo": "recuadro", "tamano": 40}), ("fundido_blanco", "circulo", {"modo": "recuadro", "tamano": 40}))
    for i, (entra, sale, capa) in enumerate(casos):
        r = p.poner_encima(otra, (0.5, 0.8, 2.6, 4.4, 6.2)[i])         # el segundo se pisa con el primero: va a V3
        p.recortar_borde(r["grupo"], "fin", p.clip(r["clip"])[1]["inicio"] + 1.5)
        if capa:
            p.capa_cambiar(r["clip"], capa)
        p.poner_transicion(r["grupo"], entra, 0.5)
        p.poner_transicion(r["grupo"], sale, 0.4, "out")
    c = p.clip(r["clip"])[1]                                  # la última, además, con la opacidad y el tamaño animados
    for t, op, tam in ((c["inicio"], 0.4, 20), (c["inicio"] + 1.0, 1.0, 60)):
        p.clave_poner(c["id"], CAPA, "opacidad", t, op)
        p.clave_poner(c["id"], CAPA, "tamano", t, tam)
    return p


def capas_vertical(b):
    return capas_recuadro(b), {"formato": "vertical", "encuadre": "barras"}


def capas_a_60(b):
    return capas_islas(b), {"fps": "60"}


def capas_gif(b):
    return capas_encima(b), {"gif": {"ancho": 320, "fps": 15}}


def capas_vista_previa(b):
    return capas_sobrante(b), {"previa": 3.0}


def capas_solo_audio(b):
    return capas_sobrante(b), {"formato": "mp3"}


def capas_subtitulos(b):
    p = capas_encima(b)
    p.subtitulos_poner([{"inicio": 1.0, "fin": 3.0, "texto": "Encima de todo"}])
    return p, {"subtitulos": True}


def capas_voz_ecualizador(b):
    p = capas_encima(b)
    c = a1(p)[0]["id"]
    p.agregar_efecto(c, "ecualizador", {"b60": 4.0, "b2400": -3.0})
    p.agregar_efecto(c, "voz", {"cual": "robot"})
    return p


CASOS = {
    "entero": entero, "cortes": cortes, "tramos-de-audio": tramos_de_audio, "tiempo": tiempo, "transiciones": transiciones,
    "todas-las-transiciones": todas_las_transiciones, "claves": claves,
    "efectos-de-imagen": efectos_de_imagen, "girado": girado, "efectos-con-archivo": efectos_con_archivo, "efectos-de-sonido": efectos_de_sonido,
    "con-musica": con_musica, "audio-del-video-mudo": audio_del_video_mudo, "dos-archivos": dos_archivos,
    "vertical-recortado": vertical_recortado, "horizontal-con-barras": horizontal_con_barras, "cuadrado-a-24": cuadrado_a_24,
    "celular-y-camara-vieja": celular_y_camara_vieja, "camara-vieja-sola": camara_vieja_sola, "cuadros-variables": cuadros_variables,
    "solo-audio": solo_audio, "sonido-de-un-video": sonido_de_un_video, "nivelado-medir": nivelado_medir, "nivelado-final": nivelado_final,
    "gif": gif, "vista-previa": vista_previa, "titulo": titulo, "subtitulos-quemados": subtitulos_quemados,
    # los proyectos guardados de pruebas/proyectos_referencia, abiertos como los abre el programa
    "archivo-cortes": _archivo("cortes"), "archivo-cortes-formato-viejo": _archivo("cortes-formato-viejo"), "archivo-claves": _archivo("claves"),
    "archivo-transicion": _archivo("transicion"), "archivo-velocidad-reversa": _archivo("velocidad-reversa"),
    "archivo-musica": _archivo("musica"), "archivo-subtitulos": _archivo("subtitulos"),
    # un video encima de otro
    "capas-encima": capas_encima, "capas-recuadro": capas_recuadro, "capas-claves": capas_claves, "capas-islas": capas_islas,
    "capas-sobrante": capas_sobrante, "capas-principal-vacia": capas_principal_vacia, "capas-pantalla-verde": capas_pantalla_verde,
    "capas-tiempo": capas_tiempo, "capas-vertical": capas_vertical, "capas-a-60": capas_a_60, "capas-gif": capas_gif,
    "capas-vista-previa": capas_vista_previa, "capas-solo-audio": capas_solo_audio, "capas-subtitulos": capas_subtitulos, "capas-voz-ecualizador": capas_voz_ecualizador,
    "capas-archivo-dos-pistas": _archivo("dos-pistas"), "capas-transiciones": capas_transiciones,
}
# los que tienen video en las pistas de arriba (o lo dejan ver): no existían en la 1.7
CON_CAPAS = tuple(n for n in CASOS if n.startswith("capas-"))
# los de una sola pista que se volvieron a guardar a propósito después de la 1.7, y por qué. Lo que se ve y se
# oye no cambió, salvo el color, que ahora sale como en el video original
_BLANCO = "2.1: el fundido a blanco se hace en negativo (antes FFmpeg pasaba el clip entero a RGB)"
_COLOR = "2.1: las transiciones agrandan y achican el color de forma exacta (antes ablandaban el de los dos clips enteros)"
REHECHOS = {"tiempo": "2.1: cada repetición de un clip lee el archivo por su cuenta (antes FFmpeg guardaba el clip entero en memoria)",
            "cortes": _BLANCO, "gif": _BLANCO, "transiciones": _COLOR, "todas-las-transiciones": _COLOR, "vista-previa": _COLOR,
            "archivo-transicion": _COLOR}
# los que dependen de una letra instalada en la computadora: si no está, ese caso no se puede armar ahí
CON_LETRA = ("titulo", "subtitulos-quemados", "capas-subtitulos")
# los efectos que no están en ningún caso: preparan antes un archivo cuyo nombre depende de la ruta (los de IA), o necesitan cuadros
# ya dibujados (la animación). Si se agrega un efecto al catálogo, va en un caso o va acá, con su motivo.
SIN_CASO = ("mejorar_resolucion", "difuminar_caras", "difuminar_objeto", "quitar_fondo_ia", "animacion", "limpiar_voz", "separar_voz")


class FaltaLetra(Exception):
    pass


def firma(b, p, formato="original", encuadre="recortar", foco=(0.5, 0.5), fps=None, medir=None, normalizar=None, subtitulos=False,
          gif=None, previa=None):
    """Todo lo que el exportador decide para exportar `p` con esas opciones, como una lista de líneas de texto.
    Arma el plan igual que motor/exportar.py (_exportar, _medir_volumen) y api/exportar.py (la vista previa), sin correr FFmpeg."""
    problemas = p.validar()
    assert not problemas, problemas[:3]
    trabajo = tempfile.mkdtemp(prefix="trabajo-", dir=b.carpeta)
    es_audio = formato in exportar.FORMATOS_AUDIO
    extra = {}
    if previa is not None:
        p, referencia, _, _ = _previa.recortar(p, previa)
        extra["previa"] = {"referencia": referencia, "alto": 540}
    subs = None
    if subtitulos and not es_audio:
        subs = {"frases": p.subtitulos["frases"], "estilo": p.subtitulos["estilo"], "palabras": p.subtitulos.get("palabras", [])}
    try:
        if medir is not None:
            plan = exportar._Plan(p, "original", "recortar", (0.5, 0.5), None, False, True, medir=medir, trabajo=trabajo)
        else:
            plan = exportar._Plan(p, formato, encuadre, (float(foco[0]), float(foco[1])), fps, not es_audio, not gif,
                                  normalizar=normalizar, trabajo=trabajo, gif=gif, subtitulos=subs, **extra)
    except exportar.ExportError as e:
        if "no tiene la letra" in str(e):
            raise FaltaLetra(str(e))
        raise
    lineas = ["imagen: %s" % ("%dx%d a %s cuadros por segundo" % (plan.ancho, plan.alto, plan.fps) if plan.ancho else "no"),
              "duracion: %.6f" % plan.duracion,
              "sonido: %s" % ("si" if plan.tiene_audio else "no"),
              "preparaciones: %s" % (", ".join(sorted(q.get("tipo") or ("estabilizar" if q.get("trf") else "?") for q in plan.preparaciones)) or "ninguna"),
              "entradas:"]
    for i, e in enumerate(plan.entradas):
        lineas.append("  %d: %s desde %.6f, %.6f s" % (i, os.path.basename(e["ruta"]), e["ss"], e["t"]))
    lineas.append("grafo:")
    for linea in plan.grafo().split(";\n"):
        # la letra que se copia depende de la computadora (.ttf, .otf, .ttc): se deja solo su número
        lineas.append("  " + re.sub(r"(letra\d+)\.\w+", r"\1.LETRA", linea))
    return lineas


def armar(b, nombre):
    """La firma del caso `nombre` (lista de líneas). FaltaLetra si necesita una letra que esta computadora no tiene."""
    r = CASOS[nombre](b)
    p, opciones = r if isinstance(r, tuple) else (r, {})
    return firma(b, p, **opciones)


@contextlib.contextmanager
def banco():
    with Banco() as b:
        yield b
