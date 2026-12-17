# Aerografo (nombre provisorio)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Un proyecto = una foto abierta + lo que se le hizo (estado) + el historial para deshacer y rehacer.

La foto original nunca se modifica. Exportar escribe un archivo nuevo, sin pisar nada (-v1, -v2...), en PNG o JPG:
nunca WebP. Si llega una foto en WebP se abre igual y se guarda en PNG o JPG.
"""

import copy
import os
import re
import tempfile
import threading

import numpy as np
from PIL import Image, ImageFile, ImageFilter

from fotos import formatos, ampliar as _ampliar, capas as _capas, borrar as _borrar, fondo as _fondo, imagen, seleccion as _seleccion

LADO_VISTA = 1600       # lado largo de la copia chica que se usa para la vista previa
TOPE_HISTORIAL = 200
LADO_IMAGEN_CAPA = 4096   # lado largo máximo de una imagen puesta en una capa
MAX_IMAGENES_CAPA = 20
FORMATOS = {"jpg": (".jpg", "JPEG"), "png": (".png", "PNG")}


class ErrorProyecto(ValueError):
    pass


def nombre_seguro(nombre):
    """Nombre de archivo sin carpetas ni caracteres que Windows no acepta."""
    base = os.path.splitext(os.path.basename(str(nombre).replace("\\", "/")))[0]
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip(" .")
    return (base or "foto")[:120]


_CANDADO_NOMBRES = threading.Lock()


def _exif_con_medidas(crudo, tam):
    """El EXIF copiado con el ancho y el alto de la foto que se guarda (no los de la original)."""
    ex = Image.Exif()
    try:
        ex.load(crudo)
    except Exception:
        return crudo
    for etiqueta, valor in ((256, tam[0]), (257, tam[1])):
        if etiqueta in ex:
            ex[etiqueta] = valor
    sub = ex.get_ifd(0x8769)
    for etiqueta, valor in ((40962, tam[0]), (40963, tam[1])):
        if etiqueta in sub:
            sub[etiqueta] = valor
    return ex.tobytes()


SIN_IA_EN_EL_TELEFONO = "En el teléfono todavía no está la inteligencia artificial de Fotos."
AGRANDAR_NO_EN_EL_TELEFONO = "En el teléfono todavía no se puede agrandar con IA."


def _sin_ia_en_el_telefono(info):
    """En Android, en vez de «falta instalar…» (que en un teléfono no se puede) se dice que no está. Con ONNX Runtime (la app lo
    trae: motor/onnx.py), elegir un objeto, quitar el fondo y borrar dicen lo suyo (si falta el modelo, que se baja desde la
    app); agrandar usa Real-ESRGAN, que en el teléfono todavía no está."""
    try:
        from motor import es_android, onnx
    except ImportError:
        return info
    if es_android():
        sin_onnx = not onnx.disponible()
        for k in ("falta_borrar", "falta_ampliar", "falta_objeto"):
            if sin_onnx or k == "falta_ampliar":
                info[k] = SIN_IA_EN_EL_TELEFONO if sin_onnx else AGRANDAR_NO_EN_EL_TELEFONO
        if sin_onnx:
            info["falta_fondo"] = {m: SIN_IA_EN_EL_TELEFONO for m in info["falta_fondo"]}
    return info



def _exif_crudo(img):
    """Los bytes del EXIF de la foto, o b"" si no se pueden leer (el EXIF roto no debe impedir abrir la foto)."""
    try:
        return img.getexif().tobytes()
    except Exception:
        return b""


def _donde(e):
    """«ZeroDivisionError en imagen.py:165»: la clase del error y la línea donde ocurrió, para poder ubicarlo sin adivinar."""
    tb = e.__traceback__
    while tb is not None and tb.tb_next is not None:
        tb = tb.tb_next
    if tb is None:
        return e.__class__.__name__
    return "%s en %s:%d" % (e.__class__.__name__, os.path.basename(tb.tb_frame.f_code.co_filename), tb.tb_lineno)


class Proyecto:
    def __init__(self, img, nombre="foto", metadatos=None):
        self.original = imagen.preparar(img)
        self.nombre = nombre_seguro(nombre)
        self.estado = imagen.estado_defecto()
        self._deshacer, self._rehacer = [], []
        self._base_vista = imagen.reducir(self.original, LADO_VISTA)
        # un perfil CMYK no sirve en una foto que se guarda en RGB: otro programa la vería con colores mal
        self._icc = img.info.get("icc_profile") if img.mode != "CMYK" else None
        self._exif = metadatos
        self.mascara = None                    # la de «quitar el fondo»; se calcula una vez y se reusa
        self.parches = []                      # retoques de «borrar objetos»: cada uno es una lista de (caja, antes, después)
        self._aplicados = 0                    # cuántos de esos parches están pegados en self.original ahora
        self.imagenes = {}                     # imágenes de las capas de tipo «imagen»: id → PIL RGBA (nunca se sacan: así deshacer vuelve)
        self._sig_imagen = 0
        self.mascara_modelo = None             # con qué modelo se calculó: «persona», «general» u «objeto»
        self._mascaras = {}                    # id → (máscara, modelo): cada paso del historial recuerda la suya, así deshacer la devuelve
        self._sig_mascara = 0
        self._cache_mascara = None             # (máscara, modelo, retoques) de la última calculada: sirve si nada cambió
        self.seleccion = None                  # máscara (uint8 0/255) del objeto elegido tocándolo, con el tamaño de la copia de trabajo
        self._selector = None                  # SAM 2 con la foto ya mirada (tarda unos segundos: se hace una vez)
        self._selector_clave = None            # con qué retoques estaba la foto cuando se miró
        self.version = 0                       # sube con cada cambio: la interfaz lo usa para saber si su vista quedó vieja
        self.version_exportada = 0             # la versión que se exportó por última vez (0: la foto como se abrió)
        self.candado = threading.RLock()

    @classmethod
    def desde_bytes(cls, datos, nombre="foto"):
        try:
            if formatos.es_raw(nombre):
                img, ex = formatos.abrir_raw(datos), formatos.exif_de(datos)   # LibRaw ya aplica el giro
                crudo = ex.tobytes() if ex is not None else b""
            else:
                img = formatos.abrir_foto(datos)
                crudo = _exif_crudo(img)
            exif = Image.Exif()                # copia: preparar() todavía necesita el giro original
            try:
                if crudo:
                    exif.load(crudo)
                if 274 in exif:
                    del exif[274]              # el giro ya está aplicado: si no, otros programas la girarían de nuevo
                exif_final = exif.tobytes() if len(exif) else None
            except Exception:                  # el EXIF de algunas cámaras viene roto (p. ej. un racional x/0): sin él la foto se abre igual
                exif_final = None
            return cls(img, nombre, exif_final)
        except (Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise ErrorProyecto("La imagen es demasiado grande.")
        except formatos.ErrorFormato as e:
            raise ErrorProyecto(str(e))
        except Exception as e:
            raise ErrorProyecto("No pude abrir ese archivo como imagen (%s)." % (_donde(e),))

    # ------------------------------------------------------------------------------------------------ estado
    def sin_exportar(self):
        """True si la foto tiene cambios que no están en ninguna exportación (cerrar los perdería)."""
        return self.version != self.version_exportada

    def info(self):
        return _sin_ia_en_el_telefono({"nombre": self.nombre, "ancho": self.original.width, "alto": self.original.height,
                "alfa": self.original.mode == "RGBA", "estado": copy.deepcopy(self.estado), "defecto": imagen.estado_defecto(),
                "retoques": self.estado["retoques"], "falta_borrar": _borrar.falta(), "falta_ampliar": _ampliar.falta(), "fuentes": _capas.tipografias(),
                "imagenes": {str(k): [v.width, v.height] for k, v in self.imagenes.items()},
                "tiene_mascara": self.mascara is not None, "mascara_modelo": self.mascara_modelo,
                "falta_fondo": _fondo.disponibles(), "falta_objeto": _seleccion.falta(),
                "puede_deshacer": bool(self._deshacer), "puede_rehacer": bool(self._rehacer), "version": self.version,
                "sin_exportar": self.sin_exportar()})

    def recorte_para_preset(self):
        """El recorte actual en el formato de los presets, o None si la foto no está recortada."""
        with self.candado:
            geo = self.estado["geo"]
            if not geo["recorte"]:
                return None
            gw, gh = imagen.marco(self.original.width, self.original.height, geo)
            x, y, w, h = geo["recorte"]
            return {"rect": list(geo["recorte"]), "proporcion": (w * gw) / (h * gh), "marco": gw / gh}

    def aplicar_preset(self, cont, conservar_capas_de_imagen=True):
        """Pone en esta foto lo que guarda el preset (ajustes, capas y, si lo tiene, el recorte). Es un paso del historial."""
        with self.candado:
            capas = [dict(c) for c in cont["capas"]]
            capas = [{k: v for k, v in c.items() if k != "id"} for c in capas]
            if conservar_capas_de_imagen:
                capas = [c for c in self.estado["capas"] if c["tipo"] == "imagen"] + capas
            cambio = {"aj": cont["aj"], "capas": capas}
            if cont.get("recorte"):
                cambio["geo"] = {"recorte": imagen.recorte_de_preset(cont["recorte"], self.original.width, self.original.height, self.estado["geo"])}
        return self.cambiar(cambio)

    def cambiar(self, parcial):
        """Mezcla un cambio parcial ({'aj': {...}, 'geo': {...}}) con el estado actual. Devuelve True si algo cambió."""
        if not isinstance(parcial, dict):
            raise ErrorProyecto("Cambio inválido.")
        with self.candado:
            mezcla = copy.deepcopy(self.estado)
            for grupo in ("aj", "geo", "fondo"):
                if grupo in parcial:
                    if not isinstance(parcial[grupo], dict):
                        raise ErrorProyecto("Cambio inválido.")
                    mezcla[grupo].update(parcial[grupo])
            if "capas" in parcial:
                mezcla["capas"] = parcial["capas"]       # la lista entera reemplaza a la anterior
            try:
                nuevo = imagen.normalizar(mezcla)
            except imagen.ErrorImagen as e:
                raise ErrorProyecto(str(e))
            for c in nuevo["capas"]:
                if c["tipo"] == "imagen" and c["img"] not in self.imagenes:
                    raise ErrorProyecto("Esa imagen no está cargada: subila de nuevo.")
            if nuevo["fondo"]["modo"] == "imagen" and nuevo["fondo"]["img"] not in self.imagenes:
                raise ErrorProyecto("Elegí la imagen que va de fondo.")
            if nuevo == self.estado:
                return False
            self._deshacer.append(self.estado)
            del self._deshacer[:-TOPE_HISTORIAL]
            self._rehacer.clear()
            self.estado = nuevo
            self.version += 1
            return True

    def agregar_imagen(self, datos):
        """Guarda una imagen para usar en una capa (un logo, otra foto). Devuelve su id. No es un paso del historial: la capa que
        la usa sí lo es."""
        if len(self.imagenes) >= MAX_IMAGENES_CAPA:
            raise ErrorProyecto("Ya hay demasiadas imágenes en capas (el máximo es %d)." % MAX_IMAGENES_CAPA)
        try:
            img = formatos.abrir_foto(datos)
            img = imagen.preparar(img)
        except (Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise ErrorProyecto("La imagen es demasiado grande.")
        except formatos.ErrorFormato as e:
            raise ErrorProyecto(str(e))
        except Exception as e:
            raise ErrorProyecto("No pude abrir ese archivo como imagen (%s)." % (_donde(e),))
        img = imagen.reducir(img, LADO_IMAGEN_CAPA).convert("RGBA")
        with self.candado:
            self._sig_imagen += 1
            self.imagenes[self._sig_imagen] = img
            return self._sig_imagen

    def cajas_capas(self, estado=None):
        """Cajas [x0,y0,x1,y1] (fracciones de la foto final) de cada capa, para que el editor sepa dónde tocar."""
        with self.candado:
            est = copy.deepcopy(self.estado if estado is None else estado)
            base = self._base_vista
        W, H = imagen.aplicar_geometria(imagen.reducir(base, 400), est["geo"], True).size
        ancho = 1200
        with self.candado:
            imgs = dict(self.imagenes)
        return _capas.cajas(ancho, max(1, round(ancho * H / W)), est["capas"], imgs)

    def deshacer(self):
        with self.candado:
            if not self._deshacer:
                return False
            self._rehacer.append(self.estado)
            self.estado = self._deshacer.pop()
            self._sincronizar()
            self.version += 1
            return True

    def rehacer(self):
        with self.candado:
            if not self._rehacer:
                return False
            self._deshacer.append(self.estado)
            self.estado = self._rehacer.pop()
            self._sincronizar()
            self.version += 1
            return True

    def restablecer(self):
        with self.candado:
            nuevo = imagen.estado_defecto()
            if nuevo == self.estado:
                return False
            self._deshacer.append(self.estado)
            del self._deshacer[:-TOPE_HISTORIAL]
            self._rehacer.clear()
            self.estado = nuevo
            self._sincronizar()
            self.version += 1
            return True

    def _guardar_mascara(self, m, modelo):
        self._sig_mascara += 1
        self._mascaras[self._sig_mascara] = (m, modelo)
        return self._sig_mascara

    def _paso(self, nuevo):
        """Pone `nuevo` como estado actual y lo suma al historial (si cambió). Con el candado tomado."""
        if nuevo == self.estado:
            return
        self._deshacer.append(self.estado)
        del self._deshacer[:-TOPE_HISTORIAL]
        self._rehacer.clear()
        self.estado = nuevo

    def _sincronizar(self):
        """Pega o saca parches de self.original hasta que haya `estado['retoques']`, y rehace la copia chica de la vista.
        También vuelve a poner la máscara del fondo que corresponde a ese paso."""
        m = self._mascaras.get(self.estado["mascara"])
        self.mascara, self.mascara_modelo = m if m else (None, None)
        quiero = min(self.estado["retoques"], len(self.parches))
        cambio = quiero != self._aplicados
        while self._aplicados < quiero:
            for caja, _, despues in self.parches[self._aplicados]:
                self.original.paste(despues, caja[:2])
            self._aplicados += 1
        while self._aplicados > quiero:
            self._aplicados -= 1
            for caja, antes, _ in reversed(self.parches[self._aplicados]):
                self.original.paste(antes, caja[:2])
        if cambio:
            self._base_vista = imagen.reducir(self.original, LADO_VISTA)
            self.seleccion = None

    # ------------------------------------------------------------------------------------------------ elegir objetos
    def seleccionar(self, toques, trazos=None, caja=None):
        """toques: [(x, y, positivo)] en fracciones de la foto. trazos: [{"r": radio en fracciones del ancho, "mas": bool,
        "p": [[x, y], ...]}] pintados a mano sobre el resultado, en orden (sumar o restar). Calcula la máscara del objeto y la
        guarda en self.seleccion. caja: (x0, y0, x1, y1) en fracciones, opcional."""
        trazos = trazos or []
        if not toques and not trazos and not caja:
            raise ErrorProyecto("Tocá el objeto que querés elegir.")
        problema = _seleccion.falta() if (toques or caja) else None
        if problema:
            raise ErrorProyecto(problema)
        with self.candado:
            clave = self._aplicados
            selector = self._selector if self._selector_clave == clave else None
            base = self.original.copy() if (selector is None and (toques or caja)) else None
            ancho, alto = self.original.size
        try:
            if toques or caja:
                if selector is None:
                    rgb = base.convert("RGB")
                    if max(rgb.size) > _seleccion.LADO_TRABAJO:
                        rgb.thumbnail((_seleccion.LADO_TRABAJO, _seleccion.LADO_TRABAJO), Image.Resampling.LANCZOS)
                    selector = _seleccion.Selector()
                    selector.fijar(np.asarray(rgb))
                m = selector.mascara(toques, caja)
            else:
                k = min(1.0, _seleccion.LADO_TRABAJO / float(max(ancho, alto)))
                m = np.zeros((max(1, round(alto * k)), max(1, round(ancho * k))), np.uint8)
        except _seleccion.ErrorSeleccion as e:
            raise ErrorProyecto(str(e))
        if trazos:
            m = _seleccion.pintar(m, trazos)
        with self.candado:
            if toques or caja:
                self._selector, self._selector_clave = selector, clave
            self.seleccion = m
            return m

    def _exigir_seleccion(self):
        if self.seleccion is None or not self.seleccion.any():
            raise ErrorProyecto("Primero tocá el objeto que querés elegir.")

    def seleccion_como_fondo(self):
        """Deja solo lo elegido y pone el resto en transparente (o lo que esté en «Fondo»). Es un paso del historial."""
        with self.candado:
            self._exigir_seleccion()
            self.mascara, self.mascara_modelo = self.seleccion.copy(), "objeto"
            self.seleccion = None
            nuevo = copy.deepcopy(self.estado)
            nuevo["mascara"] = self._guardar_mascara(self.mascara, "objeto")
            if nuevo["fondo"]["modo"] == "ninguno":
                nuevo["fondo"]["modo"] = "transparente"
            self._paso(nuevo)         # un paso del historial: Ctrl+Z devuelve la máscara de antes
            self.version += 1

    def seleccion_borrar(self, gpu=None):
        """Borra lo elegido con LaMa, agrandando un poco el borde para no dejar el contorno. Es un paso del historial."""
        with self.candado:
            self._exigir_seleccion()
            m = Image.fromarray(self.seleccion, "L")
        m = m.filter(ImageFilter.MaxFilter(2 * max(2, round(max(m.size) / 250)) + 1))
        self.borrar(m, gpu=gpu)
        self.seleccion = None

    def borrar(self, mascara, gpu=None):
        """Rellena lo pintado en `mascara` (PIL «L» con la proporción de la foto, blanco = borrar). Es un paso del historial."""
        with self.candado:
            base = self.original.copy()
        try:
            pegados = _borrar.rellenar(base.convert("RGB"), mascara, gpu=gpu)
        except _borrar.ErrorBorrar as e:
            raise ErrorProyecto(str(e))
        parche = []
        with self.candado:
            trabajo = self.original
            for caja, relleno in pegados:
                antes = trabajo.crop(caja)
                despues = relleno.convert(trabajo.mode)
                if trabajo.mode == "RGBA":
                    despues.putalpha(antes.getchannel("A"))
                parche.append((caja, antes, despues))
                trabajo.paste(despues, caja[:2])
            del self.parches[self._aplicados:]
            self.parches.append(parche)
            self._aplicados = len(self.parches)
            self._deshacer.append(self.estado)
            del self._deshacer[:-TOPE_HISTORIAL]
            self._rehacer.clear()
            nuevo = copy.deepcopy(self.estado)
            nuevo["retoques"] = self._aplicados
            self.estado = nuevo
            if self.mascara is not None and self.mascara_modelo in _fondo.MODELOS:
                # la silueta de lo borrado ya no es primer plano: se calcula de nuevo (si no se puede, queda la vieja)
                try:
                    m2 = _fondo.mascara(self.original, self.mascara_modelo, gpu=gpu)
                    self.mascara = m2
                    self._cache_mascara = (m2, self.mascara_modelo, self._aplicados)
                    nuevo["mascara"] = self._guardar_mascara(m2, self.mascara_modelo)
                except Exception:
                    pass
            self._base_vista = imagen.reducir(self.original, LADO_VISTA)
            self.version += 1

    def quitar_fondo(self, modelo="persona", gpu=None, recalcular=False):
        """Calcula la máscara (unos segundos) y pone el fondo en transparente. Si ya había una calculada con otro modelo,
        la cambia. Es un paso del historial."""
        if modelo not in _fondo.MODELOS:
            raise ErrorProyecto("No conozco ese modelo para quitar el fondo.")
        with self.candado:
            c = self._cache_mascara
            m = c[0] if c and c[1] == modelo and c[2] == self._aplicados and not recalcular else None
            foto = self.original
        if m is None:
            try:
                m = _fondo.mascara(foto, modelo, gpu=gpu)
            except _fondo.ErrorFondo as e:
                raise ErrorProyecto(str(e))
        with self.candado:
            anterior = self.mascara              # se mira ANTES de cambiarla: después, «no es la misma» nunca daba verdadero
            self._cache_mascara = (m, modelo, self._aplicados)
            self.mascara, self.mascara_modelo = m, modelo
            nuevo = copy.deepcopy(self.estado)
            if recalcular or anterior is not m or self.estado["mascara"] == 0:
                nuevo["mascara"] = self._guardar_mascara(m, modelo)       # si ya es la que se está usando, no se guarda otra
            if nuevo["fondo"]["modo"] == "ninguno":
                nuevo["fondo"]["modo"] = "transparente"
            self._paso(nuevo)
            self.version += 1

    # ------------------------------------------------------------------------------------------------ imágenes
    def vista(self, estado=None, lado=1200, con_recorte=True):
        """Vista previa (PIL) con el estado dado, o con el actual. Reduce ANTES de ajustar: es lo que la hace rápida."""
        with self.candado:
            est = self.estado if estado is None else imagen.normalizar(estado)
            imgs = dict(self.imagenes)
        img = imagen.renderizar(self._base_vista, est, con_recorte, self.mascara, imgs)
        return imagen.reducir(img, lado)

    def muestra_ampliar(self, factor, modelo="foto", cx=0.5, cy=0.5, lado=160):
        """Para ver cómo quedaría «mejorar resolución» sin agrandar la foto entera: toma un cuadrado de `lado` píxeles de la foto
        final (con todo lo que se le hizo) centrado en (cx, cy) —fracciones— y lo agranda. Devuelve (antes, después): el recorte
        llevado al mismo tamaño con LANCZOS, y el recorte agrandado por la inteligencia artificial."""
        if isinstance(factor, bool) or factor not in (2, 4) or modelo not in _ampliar.MODELOS:
            raise ErrorProyecto("Mejorar resolución: elegí ×2 o ×4 y «foto» o «dibujo».")
        for v in (cx, cy):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1:
                raise ErrorProyecto("La zona de la muestra no es válida.")
        problema = _ampliar.falta()
        if problema:
            raise ErrorProyecto(problema)
        with self.candado:
            est = copy.deepcopy(self.estado)
            imgs = dict(self.imagenes)
            foto, masc = self.original.copy(), self.mascara
        img = imagen.renderizar(foto, est, True, masc, imgs)
        w, h = img.size
        lado = min(lado, w, h)
        x0 = min(max(0, round(cx * w - lado / 2)), w - lado)
        y0 = min(max(0, round(cy * h - lado / 2)), h - lado)
        trozo = img.crop((x0, y0, x0 + lado, y0 + lado))
        try:
            despues = _ampliar.ampliar(trozo, factor, modelo)
        except _ampliar.ErrorAmpliar as e:
            raise ErrorProyecto(str(e))
        antes = trozo.resize(despues.size, Image.Resampling.LANCZOS)
        return antes, despues

    def exportar(self, carpeta, formato="jpg", calidad=92, lado_max=None, metadatos=False, nombre=None, ampliar=None, al_progresar=None, cancelar=None):
        """Aplica el estado a la foto COMPLETA y la guarda en `carpeta` sin pisar nada. Devuelve la ruta.
        al_progresar(fracción 0..1, texto) y cancelar() (devuelve True para parar) son opcionales."""
        avisar = al_progresar or (lambda f, t: None)
        if formato not in FORMATOS:
            raise ErrorProyecto("Formato no admitido: solo JPG o PNG.")
        if isinstance(calidad, bool) or not isinstance(calidad, int) or not 1 <= calidad <= 100:
            raise ErrorProyecto("La calidad es un número entero de 1 a 100.")
        if lado_max is not None and (isinstance(lado_max, bool) or not isinstance(lado_max, int) or not 16 <= lado_max <= 100000):
            raise ErrorProyecto("El tamaño máximo es un número entero de 16 a 100000.")
        factor, tipo = 1, "foto"
        if ampliar is not None:
            if not isinstance(ampliar, dict) or set(ampliar) - {"factor", "modelo"}:
                raise ErrorProyecto("Los datos de «mejorar resolución» no son válidos.")
            factor, tipo = ampliar.get("factor", 1), ampliar.get("modelo", "foto")
            if isinstance(factor, bool) or factor not in _ampliar.FACTORES or tipo not in _ampliar.MODELOS:
                raise ErrorProyecto("Mejorar resolución: elegí ×2 o ×4 y «foto» o «dibujo».")
        if factor > 1:
            problema = _ampliar.falta()
            if problema:
                raise ErrorProyecto(problema)
        carpeta = os.path.abspath(os.path.expanduser(str(carpeta)))
        try:
            os.makedirs(carpeta, exist_ok=True)
        except OSError as e:
            raise ErrorProyecto("No pude crear la carpeta: %s" % e.strerror)
        with self.candado:
            est = copy.deepcopy(self.estado)
            imgs = dict(self.imagenes)
            foto, masc = self.original.copy(), self.mascara     # una copia: deshacer puede estar pegando parches mientras se exporta
        avisar(0.03, "Preparando la foto…")
        version = self.version
        img = imagen.renderizar(foto, est, True, masc, imgs)
        if cancelar is not None and cancelar():
            raise ErrorProyecto("Cancelado.")
        if factor > 1:
            avisar(0.12, "Mejorando la resolución…")
            try:
                img = _ampliar.ampliar(img, factor, tipo, lambda f: avisar(0.12 + 0.78 * f, "Mejorando la resolución…"), cancelar)
            except _ampliar.ErrorAmpliar as e:
                raise ErrorProyecto(str(e))
        if lado_max:
            img = imagen.reducir(img, lado_max)
        avisar(0.92, "Guardando…")
        if cancelar is not None and cancelar():
            raise ErrorProyecto("Cancelado.")
        ext, nombre_pil = FORMATOS[formato]
        opciones = {}
        if self._icc:
            opciones["icc_profile"] = self._icc
        if metadatos and self._exif:
            opciones["exif"] = _exif_con_medidas(self._exif, img.size)
        if formato == "jpg":
            if img.mode == "RGBA":
                fondo = Image.new("RGB", img.size, (255, 255, 255))
                fondo.paste(img, mask=img.getchannel("A"))
                img = fondo
            opciones.update(quality=calidad, optimize=True, subsampling=0 if calidad >= 90 else 2, comment=b"")   # sin el comentario del original
            # Pillow reserva un bloque fijo para el JPG optimizado; una foto con grano pesa más y falla con «broken data stream»
            ImageFile.MAXBLOCK = max(ImageFile.MAXBLOCK, img.size[0] * img.size[1] * 4 + (1 << 20))
        else:
            opciones.update(optimize=False, compress_level=6)
        base = nombre_seguro(nombre or self.nombre)
        parcial = None
        try:
            # la extensión va al final: desde Android 11, «Imágenes» solo deja crear archivos de foto (un «.parcial» a secas no entra)
            fd, parcial = tempfile.mkstemp(prefix=base + ".", suffix=".parcial" + ext, dir=carpeta)
            os.close(fd)
            img.save(parcial, nombre_pil, **opciones)
            with _CANDADO_NOMBRES:          # elegir el nombre y ponerlo es un solo paso: dos exportaciones no se pisan
                n = 1
                while True:
                    destino = os.path.join(carpeta, "%s-v%d%s" % (base, n, ext))
                    if not os.path.exists(destino):
                        break
                    n += 1
                os.replace(parcial, destino)   # nunca queda un archivo a medias con el nombre final
        except OSError as e:
            raise ErrorProyecto("No pude guardar la foto: %s" % (e.strerror or e))
        finally:
            if parcial and os.path.exists(parcial):
                os.remove(parcial)
        self.version_exportada = max(self.version_exportada, version)
        return destino
