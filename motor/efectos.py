# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Catálogo de efectos por clip. Python puro: no usa ffmpeg ni la interfaz.

Un efecto es una entrada de la lista `efectos` de un clip: {"id", "tipo", "activo", "params"}.
Este módulo sabe DOS cosas de cada tipo:
  - qué parámetros tiene (nombre, rango, valor por defecto): con eso se validan los pedidos y la
    interfaz arma sola los controles, sin código nuevo por efecto;
  - cómo se traduce a un filtro de ffmpeg (`filtro_video` / `filtro_audio`).

Para agregar un efecto hay que sumar UNA entrada a EFECTOS y, si hace falta, su traducción acá abajo.
Los efectos se aplican en el orden de la lista, DESPUÉS de encuadrar/escalar y ANTES de los fundidos
(un fundido a negro tiene que oscurecer también el color ya corregido).

Efectos que cambian la duración o el tiempo (velocidad, reversa...) NO van por acá: rompen la cuenta
de cuadros exacta y necesitan su propio diseño (fase 4 del plan).

Etapa de un efecto de video (clave "etapa"): los que cambian el TAMAÑO de la imagen (rotar 90°, recortar bordes)
van "antes" de encuadrar: así el encuadre final (recortar o dejar barras, 9:16, 16:9...) trabaja ya con la imagen
nueva y todos los clips salen del mismo tamaño. El resto va "despues" (es el valor por defecto).
Un efecto puede declarar "vista_previa": True si el visor sabe mostrarlo (si no, la interfaz manda al botón
«Vista previa») y "aviso" con una nota para la persona (por ejemplo, que es lento).
"""

import math
import os
import random

from motor import claves as _cl

EXTENSIONES_LUT = (".cube", ".3dl")
EXTENSIONES_IMAGEN = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
EXTENSIONES_ANIMACION = (".json",)

# El archivo de un efecto (un logo, una LUT, una imagen de fondo, una animación) no puede estar en una carpeta de red
RED_AL_ELEGIR = "Moviola no abre archivos de una carpeta de red: copialo a esta PC."
RED_EN_USO = "«%s» está en una carpeta de red. Moviola no abre esos archivos: copialo a esta PC y elegilo de nuevo en el efecto."


def aviso_de_red(ruta):
    """Lo que hay que decir si el archivo de un efecto está en una carpeta de red; None si no lo está.

    Con solo preguntarle a Windows si un archivo de red existe, la sesión ya se presenta ante ese servidor con las credenciales
    de quien la abrió (motor.proyecto.es_ruta_de_red), y el archivo de un efecto puede venir escrito en un proyecto ajeno. Por
    eso TODO lo que abre el archivo de un efecto (el exportador, el visor, «Quitar el fondo») llama a esto antes de tocar el
    disco, y si contesta algo no pregunta ni si existe."""
    from motor.proyecto import es_ruta_de_red           # acá adentro: motor/proyecto.py importa este módulo
    if isinstance(ruta, str) and ruta and es_ruta_de_red(ruta):
        return RED_EN_USO % os.path.basename(ruta.replace("\\", "/").rstrip("/"))
    return None


# Efectos que arman un subgrafo con una entrada extra (una imagen, un color de fondo): no son un filtro mas de la cadena.
COMPLEJOS = ("superponer", "quitar_fondo", "animacion")
POSICIONES = [{"valor": v, "nombre": n} for v, n in (
    ("arriba_izquierda", "Arriba a la izquierda"), ("arriba_centro", "Arriba al centro"), ("arriba_derecha", "Arriba a la derecha"),
    ("centro_izquierda", "Al centro a la izquierda"), ("centro", "En el centro"), ("centro_derecha", "Al centro a la derecha"),
    ("abajo_izquierda", "Abajo a la izquierda"), ("abajo_centro", "Abajo al centro"), ("abajo_derecha", "Abajo a la derecha"))]
# El logo, ademas, se puede dejar donde se lo suelte con el mouse en el visor (x, y: 0 = contra el borde izquierdo/de arriba, 100 = contra el otro).
POSICIONES_LOGO = POSICIONES + [{"valor": "libre", "nombre": "Donde la deje con el mouse"}]
FUENTES = {"segoeui": ("Segoe UI", "segoeui.ttf"), "segoeuib": ("Segoe UI negrita", "segoeuib.ttf"), "arial": ("Arial", "arial.ttf"),
           "arialbd": ("Arial negrita", "arialbd.ttf"), "georgia": ("Georgia", "georgia.ttf"), "impact": ("Impact", "impact.ttf"),
           "times": ("Times New Roman", "times.ttf"), "verdana": ("Verdana", "verdana.ttf")}
COLORES_TEXTO = {"blanco": "white", "amarillo": "yellow", "negro": "black", "coral": "0xFF6D5A", "celeste": "0x7FD8FF", "verde": "0x5FD6A6"}

# tipo: {nombre, categoria, descripcion, params: [{id, nombre, tipo, ...}]}
# tipo de parámetro: "num" (min, max, paso, defecto, unidad) o "bool" (defecto)
EFECTOS = {
    # ------------------------------------------------------------------ video
    "color_basico": {
        "nombre": "Brillo, contraste y saturación",
        "categoria": "video",
        "descripcion": "Corrige la luz y el color del clip.",
        "vista_previa": True,
        "neutro": {"brillo": 0.0, "contraste": 1.0, "saturacion": 1.0},
        "params": [
            {"id": "brillo", "nombre": "Brillo", "tipo": "num", "min": -0.5, "max": 0.5, "paso": 0.01, "defecto": 0.0, "unidad": "", "animable": True},
            {"id": "contraste", "nombre": "Contraste", "tipo": "num", "min": 0.5, "max": 2.0, "paso": 0.01, "defecto": 1.0, "unidad": "×", "animable": True},
            {"id": "saturacion", "nombre": "Saturación", "tipo": "num", "min": 0.0, "max": 2.0, "paso": 0.01, "defecto": 1.0, "unidad": "×", "animable": True},
        ],
    },
    "voltear": {
        "nombre": "Voltear",
        "categoria": "video",
        "descripcion": "Da vuelta la imagen como en un espejo.",
        "vista_previa": True,
        "neutro": {"horizontal": False, "vertical": False},
        "params": [
            {"id": "horizontal", "nombre": "Izquierda con derecha", "tipo": "bool", "defecto": True},
            {"id": "vertical", "nombre": "Arriba con abajo", "tipo": "bool", "defecto": False},
        ],
    },
    "temperatura": {
        "nombre": "Temperatura de color",
        "categoria": "video",
        "descripcion": "Más baja = imagen más cálida (anaranjada); más alta = más fría (azulada).",
        "neutro": {"kelvin": 6500},
        "params": [
            {"id": "kelvin", "nombre": "Temperatura", "tipo": "num", "min": 2000, "max": 12000, "paso": 100, "defecto": 6500, "unidad": "K"},
        ],
    },
    "curvas_luz": {
        "nombre": "Curvas de luz",
        "categoria": "video",
        "descripcion": "Aclara u oscurece las sombras y las luces por separado (una curva en S da más contraste).",
        "neutro": {"sombras": 0.0, "luces": 0.0},
        "params": [
            {"id": "sombras", "nombre": "Sombras", "tipo": "num", "min": -0.2, "max": 0.2, "paso": 0.01, "defecto": 0.0, "unidad": ""},
            {"id": "luces", "nombre": "Luces", "tipo": "num", "min": -0.2, "max": 0.2, "paso": 0.01, "defecto": 0.0, "unidad": ""},
        ],
    },
    "lut": {
        "nombre": "LUT de color (.cube)",
        "categoria": "video",
        "descripcion": "Aplica un look de color guardado en un archivo .cube o .3dl (los traen muchos paquetes de color).",
        "neutro": {"archivo": ""},
        "params": [
            {"id": "archivo", "nombre": "Archivo", "tipo": "archivo", "extensiones": list(EXTENSIONES_LUT), "defecto": ""},
        ],
    },
    "reducir_ruido_imagen": {
        "nombre": "Reducir ruido de imagen",
        "categoria": "video",
        "descripcion": "Limpia el grano de las tomas con poca luz.",
        "aviso": "El método fino (nlmeans) es mucho más lento al exportar.",
        "params": [
            {"id": "metodo", "nombre": "Método", "tipo": "opcion", "defecto": "rapido",
             "opciones": [{"valor": "rapido", "nombre": "Rápido"}, {"valor": "fino", "nombre": "Fino (lento)"}]},
            {"id": "fuerza", "nombre": "Fuerza", "tipo": "num", "min": 1, "max": 10, "paso": 1, "defecto": 4, "unidad": ""},
        ],
    },
    "enfocar": {
        "nombre": "Enfocar o suavizar",
        "categoria": "video",
        "descripcion": "Más de 0 enfoca los detalles; menos de 0 suaviza la imagen.",
        "neutro": {"cantidad": 0.0},
        "params": [
            {"id": "cantidad", "nombre": "Cantidad", "tipo": "num", "min": -1.5, "max": 3.0, "paso": 0.1, "defecto": 1.0, "unidad": ""},
        ],
    },
    "estabilizar": {
        "nombre": "Estabilizar",
        "categoria": "video",
        "descripcion": "Calma las sacudidas de una toma hecha a mano. Una fuerza mayor suaviza movimientos más lentos, pero acerca un poco la imagen.",
        "aviso": "Se calcula al exportar, en una pasada de análisis aparte: por eso tarda más.",
        "params": [
            {"id": "fuerza", "nombre": "Fuerza", "tipo": "num", "min": 1, "max": 30, "paso": 1, "defecto": 10, "unidad": ""},
        ],
    },
    "mejorar_resolucion": {
        "nombre": "Mejorar la resolución (IA)",
        "categoria": "video",
        "etapa": "antes",
        "descripcion": "Agranda la imagen y recupera detalle con una red neuronal (Real-ESRGAN): para un video chico o viejo. Con «Original» el video sale más grande; con otro formato, se ve más nítido.",
        "aviso": "Se calcula al exportar, cuadro por cuadro con la placa de video: puede tardar mucho. «Vista previa» no lo incluye: se ve en el archivo exportado.",
        "requiere": "realesrgan",
        "params": [
            {"id": "escala", "nombre": "Agrandar", "tipo": "opcion", "defecto": "2",
             "opciones": [{"valor": "2", "nombre": "2 veces"}, {"valor": "3", "nombre": "3 veces"}, {"valor": "4", "nombre": "4 veces"}]},
            {"id": "tipo", "nombre": "La imagen es", "tipo": "opcion", "defecto": "filmacion",
             "opciones": [{"valor": "filmacion", "nombre": "Filmación (mejor, más lento)"}, {"valor": "animacion", "nombre": "Dibujos o animación (rápido)"}]},
        ],
    },
    "difuminar_caras": {
        "nombre": "Difuminar caras",
        "categoria": "video",
        "etapa": "antes",
        "descripcion": "Busca las caras en cada cuadro y las tapa: para publicar un video sin mostrar quién aparece. Una cara que se pierde un instante sigue tapada un rato.",
        "aviso": "Se calcula al exportar, cuadro por cuadro: usá «Ver las caras en este cuadro» y revisá el resultado. Ningún detector encuentra todas las caras: las de perfil, muy chicas o tapadas se le pueden escapar.",
        "requiere": "caras",
        "params": [
            {"id": "forma", "nombre": "Tapar con", "tipo": "opcion", "defecto": "difuminar",
             "opciones": [{"valor": "difuminar", "nombre": "Difuminado"}, {"valor": "pixelar", "nombre": "Pixelado"}, {"valor": "tapar", "nombre": "Negro"}]},
            {"id": "margen", "nombre": "Agrandar la mancha", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 30, "unidad": "%"},
            {"id": "sensibilidad", "nombre": "Buscar", "tipo": "opcion", "defecto": "alta",
             "opciones": [{"valor": "normal", "nombre": "Solo caras claras"}, {"valor": "alta", "nombre": "También dudosas"},
                          {"valor": "maxima", "nombre": "Todo lo que parezca una cara"}]},
            {"id": "chicas", "nombre": "Caras lejanas (más lento)", "tipo": "bool", "defecto": False},
        ],
    },
    "difuminar_objeto": {
        "nombre": "Difuminar un objeto",
        "categoria": "video",
        "etapa": "antes",
        "descripcion": "Tapa algo que marcás con un clic en el visor (una patente, un cartel, una persona) y lo sigue por todo el clip.",
        "aviso": "Marcar y seguir el objeto lleva su tiempo (unos segundos por cada cuadro analizado). El visor muestra dónde va la mancha; el difuminado de verdad se hace al exportar.",
        "requiere": "objetos",
        "vista_previa": True,
        "neutro": {"objeto": ""},
        "params": [
            {"id": "objeto", "nombre": "Objeto", "tipo": "objeto", "defecto": ""},
            {"id": "forma", "nombre": "Tapar con", "tipo": "opcion", "defecto": "difuminar",
             "opciones": [{"valor": "difuminar", "nombre": "Difuminado"}, {"valor": "pixelar", "nombre": "Pixelado"}, {"valor": "tapar", "nombre": "Negro"}]},
            {"id": "margen", "nombre": "Agrandar la mancha", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 15, "unidad": "%"},
            {"id": "ovalo", "nombre": "Mancha ovalada (si no, rectangular)", "tipo": "bool", "defecto": False},
        ],
    },
    "quitar_fondo_ia": {
        "nombre": "Quitar el fondo (IA)",
        "categoria": "video",
        "etapa": "antes",
        "descripcion": "Separa a la persona del fondo sin pantalla verde y pone otro atrás: el mismo fondo difuminado, un color o una imagen.",
        "aviso": "Se calcula al exportar, cuadro por cuadro: usá «Ver cómo queda en este cuadro». Funciona mejor con personas; con cosas que se mueven rápido o pelo suelto el borde puede quedar imperfecto.",
        "requiere": "fondo",
        "params": [
            {"id": "fondo", "nombre": "Poner atrás", "tipo": "opcion", "defecto": "difuminar",
             "opciones": [{"valor": "difuminar", "nombre": "El mismo fondo, difuminado"}, {"valor": "negro", "nombre": "Negro"},
                          {"valor": "blanco", "nombre": "Blanco"}, {"valor": "gris", "nombre": "Gris"},
                          {"valor": "verde", "nombre": "Verde (para recortar en otro programa)"}, {"valor": "imagen", "nombre": "Una imagen"}]},
            {"id": "cuanto", "nombre": "Cuánto difuminar", "tipo": "num", "min": 10, "max": 100, "paso": 5, "defecto": 60, "unidad": "%",
             "solo_si": {"fondo": "difuminar"}},
            {"id": "imagen", "nombre": "Imagen de fondo", "tipo": "archivo", "extensiones": list(EXTENSIONES_IMAGEN), "defecto": "",
             "solo_si": {"fondo": "imagen"}},
        ],
    },
    "rotar": {
        "nombre": "Rotar",
        "categoria": "video",
        "etapa": "antes",
        "descripcion": "Gira la imagen de a 90 grados (un video grabado de costado, por ejemplo).",
        "params": [
            {"id": "grados", "nombre": "Girar", "tipo": "opcion", "defecto": "90",
             "opciones": [{"valor": "90", "nombre": "90° a la derecha"}, {"valor": "180", "nombre": "180°"}, {"valor": "270", "nombre": "90° a la izquierda"}]},
        ],
    },
    "recortar_bordes": {
        "nombre": "Recortar bordes",
        "categoria": "video",
        "etapa": "antes",
        "descripcion": "Saca una franja de cada lado (barras negras, un micrófono que se coló en el cuadro). Después se encuadra al formato de salida.",
        "neutro": {"izquierda": 0.0, "derecha": 0.0, "arriba": 0.0, "abajo": 0.0},
        "params": [
            {"id": "izquierda", "nombre": "Izquierda", "tipo": "num", "min": 0.0, "max": 45.0, "paso": 0.5, "defecto": 0.0, "unidad": "%"},
            {"id": "derecha", "nombre": "Derecha", "tipo": "num", "min": 0.0, "max": 45.0, "paso": 0.5, "defecto": 0.0, "unidad": "%"},
            {"id": "arriba", "nombre": "Arriba", "tipo": "num", "min": 0.0, "max": 45.0, "paso": 0.5, "defecto": 0.0, "unidad": "%"},
            {"id": "abajo", "nombre": "Abajo", "tipo": "num", "min": 0.0, "max": 45.0, "paso": 0.5, "defecto": 0.0, "unidad": "%"},
        ],
    },
    "lente": {
        "nombre": "Corregir distorsión de lente",
        "categoria": "video",
        "descripcion": "Endereza las líneas curvas de un gran angular (positivo) o de un teleobjetivo (negativo).",
        "neutro": {"k1": 0.0, "k2": 0.0},
        "params": [
            {"id": "k1", "nombre": "Distorsión principal", "tipo": "num", "min": -0.5, "max": 0.5, "paso": 0.01, "defecto": 0.0, "unidad": ""},
            {"id": "k2", "nombre": "Distorsión en los bordes", "tipo": "num", "min": -0.5, "max": 0.5, "paso": 0.01, "defecto": 0.0, "unidad": ""},
        ],
    },
    "enderezar": {
        "nombre": "Enderezar el horizonte",
        "categoria": "video",
        "descripcion": "Gira un poco la imagen y la amplía lo justo para que no queden esquinas negras.",
        "neutro": {"angulo": 0.0},
        "params": [
            {"id": "angulo", "nombre": "Ángulo", "tipo": "num", "min": -15.0, "max": 15.0, "paso": 0.1, "defecto": 0.0, "unidad": "°"},
            {"id": "ampliar", "nombre": "Ampliar", "tipo": "num", "min": 1.0, "max": 1.6, "paso": 0.01, "defecto": 1.1, "unidad": "×"},
        ],
    },
    "superponer": {
        "nombre": "Logo o imagen encima",
        "categoria": "video",
        "descripcion": "Pone una imagen (un logo, una marca de agua) encima del video, en la posición, el tamaño y la transparencia que elijas. "
                       "Se puede arrastrar con el mouse en el visor y hacer aparecer solo en un tramo del clip. Sirve .png con fondo transparente.",
        "vista_previa": True,
        "neutro": {"archivo": ""},
        "params": [
            {"id": "archivo", "nombre": "Imagen", "tipo": "archivo", "extensiones": list(EXTENSIONES_IMAGEN), "defecto": ""},
            {"id": "posicion", "nombre": "Posición", "tipo": "opcion", "defecto": "abajo_derecha", "opciones": POSICIONES_LOGO},
            {"id": "x", "nombre": "Lugar: de izquierda a derecha", "tipo": "num", "min": 0.0, "max": 100.0, "paso": 0.5, "defecto": 50.0, "unidad": "%",
             "solo_si": {"posicion": "libre"}, "animable": True},
            {"id": "y", "nombre": "Lugar: de arriba a abajo", "tipo": "num", "min": 0.0, "max": 100.0, "paso": 0.5, "defecto": 50.0, "unidad": "%",
             "solo_si": {"posicion": "libre"}, "animable": True},
            {"id": "tamano", "nombre": "Tamaño (del ancho)", "tipo": "num", "min": 3, "max": 100, "paso": 1, "defecto": 20, "unidad": "%", "animable": True},
            {"id": "opacidad", "nombre": "Opacidad", "tipo": "num", "min": 0.05, "max": 1.0, "paso": 0.05, "defecto": 1.0, "unidad": "", "animable": True},
            {"id": "margen", "nombre": "Margen", "tipo": "num", "min": 0, "max": 20, "paso": 1, "defecto": 3, "unidad": "%"},
            {"id": "desde", "nombre": "Aparece a los", "tipo": "num", "min": 0.0, "max": 3600.0, "paso": 0.1, "defecto": 0.0, "unidad": "s"},
            {"id": "hasta", "nombre": "Desaparece a los (0 = al final)", "tipo": "num", "min": 0.0, "max": 3600.0, "paso": 0.1, "defecto": 0.0, "unidad": "s"},
        ],
    },
    "animacion": {
        "nombre": "Animación encima",
        "categoria": "video",
        "descripcion": "Pone una animación Lottie (.json) encima del video: un sticker, una flecha, un cartel de «suscribite». Se mueve sola; "
                       "elegís dónde va, de qué tamaño y en qué tramo del clip aparece. Se puede arrastrar con el mouse en el visor.",
        "vista_previa": True,
        "neutro": {"archivo": ""},
        "params": [
            {"id": "archivo", "nombre": "Animación", "tipo": "archivo", "extensiones": list(EXTENSIONES_ANIMACION), "defecto": "", "contenido": "lottie"},
            {"id": "posicion", "nombre": "Posición", "tipo": "opcion", "defecto": "centro", "opciones": POSICIONES_LOGO},
            {"id": "x", "nombre": "Lugar: de izquierda a derecha", "tipo": "num", "min": 0.0, "max": 100.0, "paso": 0.5, "defecto": 50.0, "unidad": "%",
             "solo_si": {"posicion": "libre"}, "animable": True},
            {"id": "y", "nombre": "Lugar: de arriba a abajo", "tipo": "num", "min": 0.0, "max": 100.0, "paso": 0.5, "defecto": 50.0, "unidad": "%",
             "solo_si": {"posicion": "libre"}, "animable": True},
            {"id": "tamano", "nombre": "Tamaño (del ancho)", "tipo": "num", "min": 3, "max": 100, "paso": 1, "defecto": 30, "unidad": "%", "animable": True},
            {"id": "opacidad", "nombre": "Opacidad", "tipo": "num", "min": 0.05, "max": 1.0, "paso": 0.05, "defecto": 1.0, "unidad": "", "animable": True},
            {"id": "margen", "nombre": "Margen", "tipo": "num", "min": 0, "max": 20, "paso": 1, "defecto": 3, "unidad": "%"},
            {"id": "desde", "nombre": "Aparece a los", "tipo": "num", "min": 0.0, "max": 3600.0, "paso": 0.1, "defecto": 0.0, "unidad": "s"},
            {"id": "hasta", "nombre": "Desaparece a los (0 = al final)", "tipo": "num", "min": 0.0, "max": 3600.0, "paso": 0.1, "defecto": 0.0, "unidad": "s"},
            {"id": "repetir", "nombre": "Repetir mientras se ve", "tipo": "bool", "defecto": True},
        ],
    },
    "quitar_fondo": {
        "nombre": "Quitar el fondo verde o azul",
        "categoria": "video",
        "descripcion": "Vuelve transparente un fondo de color liso (pantalla verde) y pone otro fondo atrás: un color o una imagen.",
        "params": [
            {"id": "color", "nombre": "Color a quitar", "tipo": "opcion", "defecto": "verde",
             "opciones": [{"valor": "verde", "nombre": "Verde"}, {"valor": "azul", "nombre": "Azul"}]},
            # 0,26: con 0,15 salía el verde puro de un dibujo, pero de una tela de verdad (#00B140, #3C9646) quedaba entre la mitad y todo.
            # Medido en pruebas/prueba_composicion.py. Más alto se empieza a comer la ropa verde oliva y el jean (con fondo azul)
            {"id": "similitud", "nombre": "Cuánto se parece", "tipo": "num", "min": 0.01, "max": 0.5, "paso": 0.01, "defecto": 0.26, "unidad": ""},
            {"id": "mezcla", "nombre": "Suavizar el borde", "tipo": "num", "min": 0.0, "max": 0.5, "paso": 0.01, "defecto": 0.05, "unidad": ""},
            {"id": "fondo", "nombre": "Poner atrás", "tipo": "opcion", "defecto": "negro",
             "opciones": [{"valor": "negro", "nombre": "Negro"}, {"valor": "blanco", "nombre": "Blanco"}, {"valor": "gris", "nombre": "Gris"},
                          {"valor": "imagen", "nombre": "Una imagen"},
                          # solo para un clip puesto encima de otro video: no se le pone nada atrás y se ve lo de abajo. En un clip de
                          # la pista principal no hay nada abajo: queda negro. El proyecto que lo usa se guarda como versión 4
                          {"valor": "transparente", "nombre": "El video de abajo"}]},
            {"id": "imagen", "nombre": "Imagen de fondo", "tipo": "archivo", "extensiones": list(EXTENSIONES_IMAGEN), "defecto": ""},
        ],
    },
    "texto": {
        "nombre": "Texto o título",
        "categoria": "video",
        "descripcion": "Escribe un texto sobre la imagen (un título, un nombre, una frase). Se puede hacer aparecer solo en un tramo del clip.",
        "neutro": {"texto": ""},
        "params": [
            {"id": "texto", "nombre": "Texto", "tipo": "texto", "max": 300, "defecto": ""},
            {"id": "fuente", "nombre": "Letra", "tipo": "opcion", "defecto": "segoeuib",
             "opciones": [{"valor": k, "nombre": v[0]} for k, v in FUENTES.items()]},
            {"id": "tamano", "nombre": "Tamaño (del alto)", "tipo": "num", "min": 2, "max": 30, "paso": 1, "defecto": 8, "unidad": "%"},
            {"id": "color", "nombre": "Color", "tipo": "opcion", "defecto": "blanco",
             "opciones": [{"valor": k, "nombre": k.capitalize()} for k in COLORES_TEXTO]},
            {"id": "contorno", "nombre": "Con contorno negro", "tipo": "bool", "defecto": True},
            {"id": "caja", "nombre": "Con fondo oscuro", "tipo": "bool", "defecto": False},
            {"id": "posicion", "nombre": "Posición", "tipo": "opcion", "defecto": "abajo_centro", "opciones": POSICIONES},
            {"id": "margen", "nombre": "Margen", "tipo": "num", "min": 0, "max": 20, "paso": 1, "defecto": 5, "unidad": "%"},
            {"id": "desde", "nombre": "Aparece a los", "tipo": "num", "min": 0.0, "max": 3600.0, "paso": 0.1, "defecto": 0.0, "unidad": "s"},
            {"id": "hasta", "nombre": "Desaparece a los (0 = al final)", "tipo": "num", "min": 0.0, "max": 3600.0, "paso": 0.1, "defecto": 0.0, "unidad": "s"},
        ],
    },
    "zoom_lento": {
        "nombre": "Zoom lento",
        "categoria": "video",
        "descripcion": "Acerca o aleja la imagen poco a poco durante el clip (el efecto de las fotos animadas de los documentales).",
        "neutro": {"zoom": 1.0},
        "params": [
            {"id": "direccion", "nombre": "Dirección", "tipo": "opcion", "defecto": "acercar",
             "opciones": [{"valor": "acercar", "nombre": "Acercar"}, {"valor": "alejar", "nombre": "Alejar"}]},
            {"id": "zoom", "nombre": "Cuánto", "tipo": "num", "min": 1.0, "max": 2.5, "paso": 0.05, "defecto": 1.3, "unidad": "×"},
            {"id": "centro_x", "nombre": "Centro: horizontal", "tipo": "num", "min": 0.0, "max": 1.0, "paso": 0.05, "defecto": 0.5, "unidad": ""},
            {"id": "centro_y", "nombre": "Centro: vertical", "tipo": "num", "min": 0.0, "max": 1.0, "paso": 0.05, "defecto": 0.5, "unidad": ""},
        ],
    },
    # ------------------------------------------------------------------ audio
    "pasa_altos": {
        "nombre": "Quitar graves",
        "categoria": "audio",
        "descripcion": "Corta los sonidos más graves que la frecuencia elegida (golpes de micrófono, rumor de fondo).",
        "params": [
            {"id": "frecuencia", "nombre": "Cortar por debajo de", "tipo": "num", "min": 20, "max": 500, "paso": 1, "defecto": 80, "unidad": "Hz"},
        ],
    },
    "pasa_bajos": {
        "nombre": "Quitar agudos",
        "categoria": "audio",
        "descripcion": "Corta los sonidos más agudos que la frecuencia elegida (silbidos, siseo).",
        "params": [
            {"id": "frecuencia", "nombre": "Cortar por encima de", "tipo": "num", "min": 1000, "max": 20000, "paso": 100, "defecto": 8000, "unidad": "Hz"},
        ],
    },
    "graves_agudos": {
        "nombre": "Graves y agudos",
        "categoria": "audio",
        "descripcion": "Sube o baja los graves y los agudos, como el control de tono de un equipo de música.",
        "neutro": {"graves": 0.0, "agudos": 0.0},
        "params": [
            {"id": "graves", "nombre": "Graves", "tipo": "num", "min": -15.0, "max": 15.0, "paso": 0.5, "defecto": 0.0, "unidad": "dB"},
            {"id": "agudos", "nombre": "Agudos", "tipo": "num", "min": -15.0, "max": 15.0, "paso": 0.5, "defecto": 0.0, "unidad": "dB"},
        ],
    },
    "ecualizador": {
        "nombre": "Ecualizador",
        "categoria": "audio",
        "descripcion": "Sube o baja siete zonas del sonido por separado, de las más graves a las más agudas.",
        "neutro": {b: 0.0 for b in ("b60", "b150", "b400", "b1000", "b2400", "b6000", "b12000")},
        "params": [
            {"id": "b%d" % hz, "nombre": nombre, "tipo": "num", "min": -12.0, "max": 12.0, "paso": 0.5, "defecto": 0.0, "unidad": "dB"}
            for hz, nombre in ((60, "60 Hz (retumbe)"), (150, "150 Hz (graves)"), (400, "400 Hz (cuerpo)"), (1000, "1 kHz (medios)"),
                               (2400, "2,4 kHz (claridad)"), (6000, "6 kHz (brillo)"), (12000, "12 kHz (aire)"))
        ],
    },
    "quitar_ruido": {
        "nombre": "Quitar ruido de fondo",
        "categoria": "audio",
        "descripcion": "Baja el ruido parejo de fondo (soplido, ventilador, zumbido). Si se exagera, la voz suena metálica.",
        "params": [
            {"id": "reduccion", "nombre": "Cuánto bajarlo", "tipo": "num", "min": 1, "max": 40, "paso": 1, "defecto": 12, "unidad": "dB"},
            {"id": "piso", "nombre": "Nivel del ruido", "tipo": "num", "min": -80, "max": -20, "paso": 1, "defecto": -50, "unidad": "dB"},
        ],
    },
    "limpiar_voz": {
        "nombre": "Limpiar la voz (IA)",
        "categoria": "audio",
        "descripcion": "Saca el ruido de fondo y deja la voz, con una red neuronal (DeepFilterNet). Sirve también con ruidos que cambian: tránsito, gente, viento. Tarda un poco más al exportar.",
        "requiere": "deep-filter",
        "params": [
            {"id": "cuanto", "nombre": "Cuánto ruido sacar", "tipo": "num", "min": 6, "max": 100, "paso": 1, "defecto": 100, "unidad": "dB"},
        ],
    },
    "separar_voz": {
        "nombre": "Separar voz y música (IA)",
        "categoria": "audio",
        "descripcion": "Separa la voz de la música con una red neuronal (Demucs): dejá solo la voz, solo la música, o bajá una de las dos. Tarda un poco al exportar.",
        "requiere": "demucs",
        "params": [
            {"id": "voz", "nombre": "Volumen de la voz", "tipo": "num", "min": 0, "max": 200, "paso": 5, "defecto": 100, "unidad": "%"},
            {"id": "musica", "nombre": "Volumen de la música", "tipo": "num", "min": 0, "max": 200, "paso": 5, "defecto": 0, "unidad": "%"},
        ],
    },
    "quitar_clics": {
        "nombre": "Quitar clics",
        "categoria": "audio",
        "descripcion": "Repara los chasquidos cortos (clics de grabación, golpecitos). Un valor más bajo detecta más.",
        "params": [
            {"id": "umbral", "nombre": "Umbral de detección", "tipo": "num", "min": 1.0, "max": 10.0, "paso": 0.5, "defecto": 2.0, "unidad": ""},
        ],
    },
    "nivelar_voz": {
        "nombre": "Nivelar la voz",
        "categoria": "audio",
        "descripcion": "Sube las partes bajas de una voz hasta emparejarlas con las fuertes.",
        "params": [
            {"id": "fuerza", "nombre": "Fuerza", "tipo": "num", "min": 1, "max": 30, "paso": 1, "defecto": 6, "unidad": ""},
        ],
    },
    "compresor": {
        "nombre": "Compresor",
        "categoria": "audio",
        "descripcion": "Achica la diferencia entre lo fuerte y lo suave. Con «Ganancia» se recupera el volumen perdido.",
        "params": [
            {"id": "umbral", "nombre": "Desde qué nivel actúa", "tipo": "num", "min": -60, "max": 0, "paso": 1, "defecto": -20, "unidad": "dB"},
            {"id": "razon", "nombre": "Fuerza (razón)", "tipo": "num", "min": 1.0, "max": 20.0, "paso": 0.5, "defecto": 3.0, "unidad": ": 1"},
            {"id": "ataque", "nombre": "Ataque", "tipo": "num", "min": 1, "max": 500, "paso": 1, "defecto": 20, "unidad": "ms"},
            {"id": "liberacion", "nombre": "Liberación", "tipo": "num", "min": 10, "max": 2000, "paso": 10, "defecto": 250, "unidad": "ms"},
            {"id": "ganancia", "nombre": "Ganancia", "tipo": "num", "min": 0, "max": 24, "paso": 1, "defecto": 0, "unidad": "dB"},
        ],
    },
    "puerta": {
        "nombre": "Puerta de ruido",
        "categoria": "audio",
        "descripcion": "Silencia lo que suena por debajo del umbral (el ruido entre frases).",
        "params": [
            {"id": "umbral", "nombre": "Silenciar por debajo de", "tipo": "num", "min": -80, "max": -10, "paso": 1, "defecto": -45, "unidad": "dB"},
            {"id": "liberacion", "nombre": "Liberación", "tipo": "num", "min": 10, "max": 2000, "paso": 10, "defecto": 250, "unidad": "ms"},
        ],
    },
    "limitador": {
        "nombre": "Limitador",
        "categoria": "audio",
        "descripcion": "Impide que el sonido pase de un tope (evita que sature).",
        "params": [
            {"id": "tope", "nombre": "Tope", "tipo": "num", "min": -24, "max": 0, "paso": 1, "defecto": -1, "unidad": "dB"},
        ],
    },
    "eco": {
        "nombre": "Eco",
        "categoria": "audio",
        "descripcion": "Repite el sonido con un retraso. El eco termina con el clip.",
        "params": [
            {"id": "retardo", "nombre": "Retraso", "tipo": "num", "min": 20, "max": 1500, "paso": 10, "defecto": 300, "unidad": "ms"},
            {"id": "nivel", "nombre": "Nivel del eco", "tipo": "num", "min": 0.05, "max": 0.9, "paso": 0.05, "defecto": 0.4, "unidad": ""},
        ],
    },
    "reverb": {
        "nombre": "Reverberación",
        "categoria": "audio",
        "descripcion": "Como si sonara adentro de un lugar: una pieza, un salón o una iglesia, según cuánto dure. Termina con el clip.",
        "neutro": {"cantidad": 0},
        "params": [
            {"id": "cantidad", "nombre": "Cantidad", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 30, "unidad": "%"},
            {"id": "duracion", "nombre": "Cuánto dura", "tipo": "num", "min": 0.3, "max": 6.0, "paso": 0.1, "defecto": 1.8, "unidad": "s"},
            {"id": "brillo", "nombre": "Brillo", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 50, "unidad": "%"},
        ],
    },
    "vinilo": {
        "nombre": "Disco de vinilo",
        "categoria": "audio",
        "descripcion": "Suena a disco viejo: fritura y un golpe en cada vuelta, soplido, menos graves y agudos y el tono que flota apenas.",
        "neutro": {"fritura": 0, "soplido": 0, "antiguedad": 0},
        "params": [
            {"id": "fritura", "nombre": "Fritura", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 40, "unidad": "%"},
            {"id": "soplido", "nombre": "Soplido", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 20, "unidad": "%"},
            {"id": "antiguedad", "nombre": "Antigüedad", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 50, "unidad": "%"},
        ],
    },
    "radio_am": {
        "nombre": "Radio AM",
        "categoria": "audio",
        "descripcion": "Suena a radio de onda media: finito, en mono, apretado, con estática y la señal que va y viene.",
        "params": [
            {"id": "estatica", "nombre": "Estática", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 30, "unidad": "%"},
            {"id": "senal", "nombre": "Señal que va y viene", "tipo": "num", "min": 0, "max": 100, "paso": 5, "defecto": 30, "unidad": "%"},
        ],
    },
    "tono": {
        "nombre": "Cambiar el tono",
        "categoria": "audio",
        "descripcion": "Sube o baja el tono sin cambiar la velocidad ni la duración (12 semitonos = una octava).",
        "neutro": {"semitonos": 0.0},
        "params": [
            {"id": "semitonos", "nombre": "Semitonos", "tipo": "num", "min": -12.0, "max": 12.0, "paso": 0.5, "defecto": 0.0, "unidad": "st"},
        ],
    },
    "voz": {
        "nombre": "Efectos de voz",
        "categoria": "audio",
        "descripcion": "Cambia cómo suena una voz. Para eco o para sonar adentro de un salón están «Eco» y «Reverberación».",
        "params": [
            {"id": "cual", "nombre": "Voz", "tipo": "opcion", "defecto": "robot",
             "opciones": [{"valor": "robot", "nombre": "Robot"}, {"valor": "alien", "nombre": "Extraterrestre"},
                          {"valor": "nino", "nombre": "Niño"}, {"valor": "ardilla", "nombre": "Ardilla"},
                          {"valor": "monstruo", "nombre": "Monstruo"}, {"valor": "tunel", "nombre": "Túnel"},
                          {"valor": "telefono", "nombre": "Teléfono"}]},
        ],
    },
    "invertir_audio": {
        "nombre": "Al revés",
        "categoria": "audio",
        "descripcion": "Reproduce el audio de este clip de atrás para adelante. No cambia la duración.",
        "params": [],
    },
}


# El LUGAR EN LA IMAGEN de un clip de una pista de video de arriba (V2, V3): el bloque «capa» del clip (motor/proyecto.py).
# Tiene la forma de un efecto (params y claves, con los nombres y rangos del logo) para que sirvan sin cambios la validación, las
# claves y la tarjeta de ajustes de la página. Pero NO es un efecto: no está en EFECTOS, así que no se agrega, no se apaga, no se
# borra, no cambia de orden ni viaja con los presets; cada clip de arriba tiene exactamente uno.
#   modo «completa»: el clip se encuadra como los de la pista principal y tapa todo (del resto solo cuenta la opacidad).
#   modo «recuadro»: el clip, con su propia proporción, en un lugar de la imagen (como el logo).
TIPO_CAPA = "capa"
CAPA = {
    "nombre": "Lugar en la imagen",
    "params": [
        {"id": "modo", "nombre": "Cómo se ve", "tipo": "opcion", "defecto": "completa",
         "opciones": [{"valor": "completa", "nombre": "A pantalla completa"}, {"valor": "recuadro", "nombre": "En un recuadro"}]},
        {"id": "posicion", "nombre": "Posición", "tipo": "opcion", "defecto": "abajo_derecha", "opciones": POSICIONES_LOGO,
         "solo_si": {"modo": "recuadro"}},
        {"id": "x", "nombre": "Lugar: de izquierda a derecha", "tipo": "num", "min": 0.0, "max": 100.0, "paso": 0.5, "defecto": 50.0, "unidad": "%",
         "solo_si": {"modo": "recuadro", "posicion": "libre"}, "animable": True},
        {"id": "y", "nombre": "Lugar: de arriba a abajo", "tipo": "num", "min": 0.0, "max": 100.0, "paso": 0.5, "defecto": 50.0, "unidad": "%",
         "solo_si": {"modo": "recuadro", "posicion": "libre"}, "animable": True},
        {"id": "tamano", "nombre": "Tamaño (del ancho)", "tipo": "num", "min": 5, "max": 100, "paso": 1, "defecto": 30, "unidad": "%",
         "solo_si": {"modo": "recuadro"}, "animable": True},
        {"id": "opacidad", "nombre": "Opacidad", "tipo": "num", "min": 0.05, "max": 1.0, "paso": 0.05, "defecto": 1.0, "unidad": "", "animable": True},
        {"id": "margen", "nombre": "Margen", "tipo": "num", "min": 0, "max": 20, "paso": 1, "defecto": 3, "unidad": "%", "solo_si": {"modo": "recuadro"}},
    ],
}


# Transiciones entre dos clips pegados: id -> nombre para la persona y nombre del filtro xfade de ffmpeg.
# Una transicion esta CENTRADA en el corte: usa un poco de imagen y sonido que sobran a cada lado, asi que la
# duracion total del proyecto no cambia (ver motor/proyecto.py: transicion_maxima).
TRANSICIONES = {
    "disolver": {"nombre": "Disolvencia", "xfade": "fade"},
    "fundido_negro": {"nombre": "Fundido por negro", "xfade": "fadeblack"},
    "fundido_blanco": {"nombre": "Fundido por blanco", "xfade": "fadewhite"},
    "granulado": {"nombre": "Disolvencia granulada", "xfade": "dissolve"},
    "deslizar_izquierda": {"nombre": "Deslizar a la izquierda", "xfade": "slideleft"},
    "deslizar_derecha": {"nombre": "Deslizar a la derecha", "xfade": "slideright"},
    "cortina_izquierda": {"nombre": "Cortina hacia la izquierda", "xfade": "wipeleft"},
    "circulo": {"nombre": "Círculo que se abre", "xfade": "circleopen"},
    "pixelar": {"nombre": "Pixelar", "xfade": "pixelize"},
    "zoom": {"nombre": "Acercarse", "xfade": "zoomin"},
}
DURACION_TRANSICION = (0.1, 3.0)
# Las que se pueden poner a un video de encima (V2, V3), contra lo que se vea debajo: se hacen con su transparencia, sin mirar lo de
# abajo. Las otras dos deforman las dos imagenes, así que son solo de la pista principal.
TRANSICIONES_ENCIMA = tuple(k for k in TRANSICIONES if k not in ("pixelar", "zoom"))


def catalogo_transiciones():
    return {k: {"nombre": v["nombre"], "encima": k in TRANSICIONES_ENCIMA} for k, v in TRANSICIONES.items()}


class ErrorEfecto(ValueError):
    """Un pedido de efecto que no se puede cumplir; el mensaje se le muestra a la persona."""


def _coma(n):
    """Un numero como se escribe en castellano: coma decimal."""
    return str(n).replace(".", ",")


def catalogo():
    """El catálogo completo, listo para mandar a la interfaz (JSON)."""
    return {tipo: {"nombre": d["nombre"], "categoria": d["categoria"], "descripcion": d["descripcion"],
                   "aviso": d.get("aviso", ""), "vista_previa": bool(d.get("vista_previa")),
                   "en_la_muestra": not es_preparado_video(tipo),       # si «Vista previa» (motor/previa.py) lo incluye
                   "etapa": d.get("etapa", "despues"), "requiere": d.get("requiere", ""),
                   "params": [dict(p) for p in d["params"]]} for tipo, d in EFECTOS.items()}


def definicion(tipo):
    d = EFECTOS.get(tipo)
    if d is None:
        raise ErrorEfecto("Ese efecto no existe.")
    return d


def _ajustes(tipo):
    """Los ajustes (la lista `params`) de un efecto o del lugar de una capa (TIPO_CAPA), que se validan y se animan igual."""
    return CAPA["params"] if tipo == TIPO_CAPA else definicion(tipo)["params"]


def capa():
    """La definición del lugar en la imagen, lista para mandar a la interfaz (JSON): como una entrada de `catalogo()`."""
    return {"nombre": CAPA["nombre"], "params": [dict(p) for p in CAPA["params"]]}


def fraccion_capa(tamano, aspecto, forma):
    """(ancho, alto) del recuadro de un clip de arriba, como fracción de la imagen: `tamano` % del ancho, con la forma del clip.
    aspecto: ancho/alto de la imagen; forma: ancho/alto del clip. Si así quedara más alto que la imagen (un video parado, grande,
    sobre uno acostado), se achica hasta que entre: el recuadro nunca se sale. La misma cuenta la hacen el exportador, «Pegar a
    un objeto» (motor/proyecto.py) y el visor de la página."""
    wf = float(tamano) / 100.0
    hf = wf * aspecto / forma
    if hf > 1.0:
        wf, hf = forma / aspecto, 1.0
    return wf, hf


def tamano_capa(tamano, ancho, alto, forma):
    """Lo mismo en píxeles pares, para una imagen de ancho x alto."""
    wf, hf = fraccion_capa(tamano, ancho / float(alto), forma)
    return _par(ancho * wf), min(_par(alto), max(2, int(round(alto * hf / 2.0)) * 2))


def claves_capa(capa):
    """Las claves del lugar en la imagen que CUENTAN: la opacidad, siempre; el tamaño, solo en un recuadro; el lugar (x, y), solo
    en un recuadro ubicado a mano. Las otras pueden haber quedado de antes de cambiarle el modo o la posición: no se borran (si
    se vuelve atrás, siguen ahí), pero no se usan."""
    params = capa["params"]
    cuentan = {"opacidad"}
    if params["modo"] == "recuadro":
        cuentan.add("tamano")
        if params["posicion"] == "libre":
            cuentan |= {"x", "y"}
    return {k: v for k, v in (capa.get("claves") or {}).items() if k in cuentan and v}


def lugar_capa(capa, ancho, alto, forma, reloj):
    """Dónde va un clip de arriba sobre una imagen de ancho x alto: (w, h, x, y). w y h: el tamaño en píxeles con que se arma
    el clip (con claves de tamaño, el más grande: después se achica cuadro por cuadro). x e y: expresiones del filtro overlay
    (W, H: la imagen de abajo; w, h: el clip), con las mismas cuentas que el logo. `forma`: ancho/alto de la imagen del clip.
    `reloj(var)`: la expresión del segundo del archivo del clip según la variable de tiempo del filtro (para las claves)."""
    params, claves = capa["params"], claves_capa(capa)
    if params["modo"] != "recuadro":
        return ancho, alto, "0", "0"
    tam = max(k[1] for k in claves["tamano"]) if claves.get("tamano") else params["tamano"]
    w, h = tamano_capa(tam, ancho, alto, forma)
    if params["posicion"] == "libre":
        def anim(pid):
            spec = animables(TIPO_CAPA)[pid]
            return _cl.expresion(claves[pid], reloj("t"), spec["min"], spec["max"]) if claves.get(pid) else None
        ax, ay = anim("x"), anim("y")
        x = "(W-w)*(%s)/100" % ax if ax else "(W-w)*%.4f" % (float(params["x"]) / 100.0)
        y = "(H-h)*(%s)/100" % ay if ay else "(H-h)*%.4f" % (float(params["y"]) / 100.0)
    else:
        x, y = _xy(params["posicion"], int(round(ancho * params["margen"] / 100.0)), ("W", "w"), ("H", "h"))
    return w, h, x, y


def categoria(tipo):
    return definicion(tipo)["categoria"]


def defectos(tipo):
    """Los parámetros con sus valores por defecto."""
    return {p["id"]: p["defecto"] for p in _ajustes(tipo)}


def limpiar_params(tipo, nuevos, base=None, comprobar_archivos=False):
    """Valida `nuevos` (un dict parcial) y los mezcla sobre `base` (o sobre los valores por defecto).
    Devuelve el dict completo. Un parámetro desconocido, de otro tipo o fuera de rango es un error:
    no se recorta en silencio, porque entonces lo que se ve y lo que se exporta pueden no coincidir.
    comprobar_archivos: además, un parámetro de tipo archivo tiene que existir y no estar en una carpeta de red (se pide al
    ELEGIR el archivo; al abrir un proyecto no, porque el archivo pudo haberse movido: eso lo avisa el exportador, que
    tampoco abre uno de red: ver `aviso_de_red`)."""
    if not isinstance(nuevos, dict):
        raise ErrorEfecto("Los valores del efecto no son válidos.")
    specs = {p["id"]: p for p in _ajustes(tipo)}
    out = dict(defectos(tipo) if base is None else base)
    for k, v in nuevos.items():
        s = specs.get(k)
        if s is None:
            raise ErrorEfecto("Ese efecto no tiene el ajuste «%s»." % k)
        if s["tipo"] == "bool":
            if not isinstance(v, bool):
                raise ErrorEfecto("«%s» es de sí o no." % s["nombre"])
            out[k] = v
        elif s["tipo"] == "opcion":
            if not isinstance(v, str) or v not in [o["valor"] for o in s["opciones"]]:
                raise ErrorEfecto("«%s» no tiene esa opción." % s["nombre"])
            out[k] = v
        elif s["tipo"] == "texto":
            if not isinstance(v, str) or len(v) > s["max"] or "\x00" in v:
                raise ErrorEfecto("«%s» tiene que ser un texto de hasta %d letras." % (s["nombre"], s["max"]))
            out[k] = v
        elif s["tipo"] == "objeto":
            # el id de un objeto seguido del proyecto ("" = ninguno); que exista lo revisa el proyecto
            if not isinstance(v, str) or len(v) > 20 or (v and not (v[0] == "o" and v[1:].isdigit())):
                raise ErrorEfecto("«%s» no es un objeto válido." % s["nombre"])
            out[k] = v
        elif s["tipo"] == "archivo":
            if not isinstance(v, str):
                raise ErrorEfecto("«%s» tiene que ser un archivo." % s["nombre"])
            if v:
                if os.path.splitext(v)[1].lower() not in s["extensiones"]:
                    raise ErrorEfecto("«%s» tiene que ser un archivo %s." % (s["nombre"], " o ".join(s["extensiones"])))
                if comprobar_archivos and aviso_de_red(v):
                    raise ErrorEfecto(RED_AL_ELEGIR)                # antes de preguntar si existe: ver `aviso_de_red`
                if comprobar_archivos and s.get("contenido") == "lottie":
                    # una animación se revisa entera al elegirla (motor/lottie.py): la que no pasa no entra al proyecto.
                    # Ahí mismo se mira si existe y que no esté en una carpeta de red, antes de tocar el disco
                    from motor import animaciones as _an
                    try:
                        _an.leer(v)
                    except _an.ErrorLottie as e:
                        raise ErrorEfecto(str(e))
                elif comprobar_archivos and not os.path.isfile(v):
                    raise ErrorEfecto("No encuentro el archivo: %s" % v)
            out[k] = v
        else:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ErrorEfecto("«%s» tiene que ser un número." % s["nombre"])
            if not s["min"] <= v <= s["max"]:
                raise ErrorEfecto("«%s» va de %s a %s." % (s["nombre"], _coma(s["min"]), _coma(s["max"])))
            out[k] = round(float(v), 4) if isinstance(s["defecto"], float) else int(round(v))
    return out


def etapa(tipo):
    """'antes' si el efecto cambia el tamaño de la imagen (va antes de encuadrar), 'despues' si no."""
    return definicion(tipo).get("etapa", "despues")


def es_complejo(tipo):
    return tipo in COMPLEJOS


# Los efectos que solo cambian el COLOR de cada punto, sin mover ni deformar la imagen. Si la imagen trae transparencia (un clip
# de arriba con la pantalla verde quitada y el video de abajo atrás), esa transparencia tiene que pasar por ellos sin cambios;
# pero no todos sus filtros de FFmpeg entienden una imagen con transparencia (el de reducir ruido la descarta, y el color que se
# había quitado vuelve a aparecer). Por eso el exportador la aparta antes de estos efectos y la repone después (motor/exportar.py).
# Los demás efectos simples (voltear, estabilizar, corregir la lente, enderezar, el texto, el zoom lento) mueven la imagen o
# dibujan sobre ella: su transparencia tiene que moverse con ella, y sus filtros la llevan (lo comprueba pruebas/prueba_pistas_exportar.py
# con el FFmpeg de cada sistema).
SOLO_COLOR = frozenset(("color_basico", "temperatura", "curvas_luz", "lut", "reducir_ruido_imagen", "enfocar"))


def solo_color(tipo):
    return tipo in SOLO_COLOR


def animables(tipo):
    """Los parámetros del efecto que se pueden animar con claves (keyframes): {id: spec}."""
    return {p["id"]: p for p in _ajustes(tipo) if p.get("animable")}


def limpiar_claves(tipo, claves):
    """Valida el dict de claves de un efecto ({id: [[s, valor], ...]}) y lo devuelve limpio (sin listas vacías)."""
    if claves is None:
        return {}
    if not isinstance(claves, dict):
        raise ErrorEfecto("Las claves del efecto no son válidas.")
    specs = animables(tipo)
    out = {}
    for k, lista in claves.items():
        s = specs.get(k)
        if s is None:
            raise ErrorEfecto("«%s» no se puede animar." % k)
        try:
            lista = _cl.limpiar(lista, s["min"], s["max"], entero=not isinstance(s["defecto"], float), curvas=True)
        except _cl.ErrorClaves as e:
            raise ErrorEfecto(str(e))
        if lista:
            out[k] = lista
    return out


def _anim(ctx, tipo, pid, var="t"):
    """La expresión de FFmpeg del parámetro animado `pid` del efecto `tipo` (o None si no tiene claves). `var`: la variable de
    tiempo del filtro. El rango del ajuste va para recortar la curva de resorte, que se pasa del valor de la clave."""
    lista = ((ctx or {}).get("claves") or {}).get(pid)
    if not lista:
        return None
    spec = animables(tipo)[pid]
    return _cl.expresion(lista, ctx["fuente_t"](var), spec["min"], spec["max"])


def _xy(posicion, margen, ancho_txt, alto_txt):
    """Expresiones x, y de ffmpeg para un ancla de las 9 posiciones. Con (W,w,H,h) del overlay o (w,text_w,h,text_h) del texto."""
    vert, _, horiz = posicion.partition("_")
    if posicion == "centro":
        vert, horiz = "centro", "centro"
    x = {"izquierda": "%d" % margen, "centro": "(%s-%s)/2" % ancho_txt, "derecha": "%s-%s-%d" % (ancho_txt[0], ancho_txt[1], margen)}[horiz]
    y = {"arriba": "%d" % margen, "centro": "(%s-%s)/2" % alto_txt, "abajo": "%s-%s-%d" % (alto_txt[0], alto_txt[1], margen)}[vert]
    return x, y


def _tramo(params, t0):
    """La opcion `enable` de ffmpeg para que el efecto actue solo entre «desde» y «hasta» (segundos del clip; hasta 0 = al final),
    o "" si actua todo el clip. t0: los segundos que la transicion agrega antes del clip. Los proyectos de antes de la 1.2
    no tienen desde/hasta en el logo: valen 0 (todo el clip)."""
    desde, hasta = float(params.get("desde", 0.0)), float(params.get("hasta", 0.0))
    if hasta > 0:
        return "enable='between(t,%.3f,%.3f)'" % (desde + t0, max(hasta, desde + 0.1) + t0)
    if desde > 0:
        return "enable='gte(t,%.3f)'" % (desde + t0)
    return ""


def subgrafo(tipo, params, ctx, entrada, etiqueta):
    """Para los efectos COMPLEJOS: (lineas del grafo, etiqueta de la salida). `entrada` es la etiqueta de la imagen que llega;
    `etiqueta(prefijo)` da etiquetas nuevas. Las capas externas (imagen, fondo) se leen con `movie=` desde la carpeta de trabajo."""
    ancho, alto = ctx["ancho"], ctx["alto"]
    if tipo in ("superponer", "animacion"):
        mx = int(round(ancho * params["margen"] / 100.0))
        w = max(2, int(ancho * params["tamano"] / 100.0 / 2) * 2)
        logo, salida = etiqueta("lg"), etiqueta("vo")
        if params["posicion"] == "libre":
            # x, y en % del lugar que sobra: 0 = pegado al borde izquierdo (o de arriba), 100 = al otro; la imagen nunca se sale
            ax, ay = _anim(ctx, tipo, "x"), _anim(ctx, tipo, "y")
            x = "(W-w)*(%s)/100" % ax if ax else "(W-w)*%.4f" % (float(params.get("x", 50.0)) / 100.0)
            y = "(H-h)*(%s)/100" % ay if ay else "(H-h)*%.4f" % (float(params.get("y", 50.0)) / 100.0)
        else:
            x, y = _xy(params["posicion"], mx, ("W", "w"), ("H", "h"))
        at, ao = _anim(ctx, tipo, "tamano"), _anim(ctx, tipo, "opacidad", "T")
        t0 = ctx.get("t0", 0.0) - ctx.get("antes", 0.0)
        if tipo == "animacion" or at or ao:
            if tipo == "animacion":
                # Los cuadros ya dibujados de la animación (motor/animaciones.py), cada uno en su momento: el primero cuando el
                # efecto aparece («desde»), los demás al ritmo de la animación, que no es el del video. Un milésimo antes: un
                # cuadro que cae justo sobre uno del video no tiene que quedar para el siguiente por un redondeo.
                # loop=0 la repite sin fin; con loop=1 pasa una vez y el overlay deja quieto el último cuadro.
                from motor import animaciones as _an
                serie = ctx["animacion"](params["archivo"], _an.ancho_en((ctx.get("claves") or {}).get("tamano"), params, ancho))
                empieza = float(params.get("desde", 0.0)) + t0 - 0.001
                reloj = "N/(%.6f*TB)+(%.6f)/TB" % (serie["fps"], empieza)
                if float(params.get("desde", 0.0)) <= 0.0 and empieza > 0.001:
                    # el clip entra con una transición, que lo hace empezar un rato antes: en ese rato se ve el primer cuadro
                    # quieto (entra con el clip, como un logo) en vez de aparecer de golpe a mitad de la transición
                    reloj = "'if(eq(N,0),0,%s)'" % reloj
                cad = "movie=%s:f=image2:loop=%d,settb=AVTB,setpts=%s" % (serie["patron"], 0 if params["repetir"] else 1, reloj)
                if at or ao:
                    # con claves, la imagen tiene que llegar en cada cuadro del VIDEO para que el tamaño y la opacidad cambien parejo
                    cad += (",tpad=stop=-1:stop_mode=clone" if not params["repetir"] else "") + ",fps=%s" % ctx["fps"]
                cad += ",format=rgba"
                fin = ":shortest=1" if (params["repetir"] or at or ao) else ""
            else:
                # con claves de tamaño u opacidad la imagen se repite en cada cuadro (loop=0), con el mismo reloj que el video,
                # y se escala (eval=frame) o se le baja el alfa (geq) cuadro por cuadro
                cad = "movie=%s:loop=0,setpts=N/((%s)*TB),format=rgba" % (ctx["copiar"](params["archivo"]), ctx["fps"])
                fin = ":shortest=1"
            if at:
                cad += ",scale=w='max(2,trunc(%d*(%s)/200)*2)':h=-2:eval=frame" % (ancho, at)
            else:
                cad += ",scale=%d:-2" % w
            if ao:
                cad += ",geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*clip(%s,0,1)'" % ao
            elif params["opacidad"] < 0.999:
                cad += ",colorchannelmixer=aa=%.3f" % params["opacidad"]
        else:
            alfa = ",colorchannelmixer=aa=%.3f" % params["opacidad"] if params["opacidad"] < 0.999 else ""
            cad = "movie=%s,scale=%d:-2,format=rgba%s" % (ctx["copiar"](params["archivo"]), w, alfa)
            fin = ""
        tramo = _tramo(params, t0)
        return ["%s[%s]" % (cad, logo),
                "[%s][%s]overlay=x='%s':y='%s':format=auto%s%s[%s]" % (entrada, logo, x, y, fin, ":" + tramo if tramo else "", salida)], salida
    if tipo == "quitar_fondo":
        color = {"verde": "0x00FF00", "azul": "0x0000FF"}[params["color"]]
        if params["fondo"] == "transparente" and ctx.get("encima"):
            # un clip puesto encima de otro video: no se le pone nada atrás. La imagen sale con transparencia y el exportador la
            # compone sobre lo de abajo
            salida = etiqueta("vq")
            return ["[%s]chromakey=color=%s:similarity=%.3f:blend=%.3f,format=yuva420p[%s]" % (entrada, color, params["similitud"], params["mezcla"], salida)], salida
        fg, bg, salida = etiqueta("fg"), etiqueta("bg"), etiqueta("vq")
        lineas = ["[%s]chromakey=color=%s:similarity=%.3f:blend=%.3f,format=yuva420p[%s]" % (entrada, color, params["similitud"], params["mezcla"], fg)]
        if params["fondo"] == "imagen":
            if not params["imagen"]:
                raise ErrorEfecto("Elegí la imagen de fondo.")
            # un lienzo del largo del clip con la imagen encima (la imagen es un solo cuadro: el overlay lo repite hasta el final)
            lienzo, img = etiqueta("lz"), etiqueta("im")
            lineas.append("color=c=black:s=%dx%d:r=%s:d=%.6f,format=yuv420p[%s]" % (ancho, alto, ctx["fps"], ctx["largo"] + 1.0, lienzo))
            lineas.append("movie=%s,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1,format=rgba[%s]"
                          % (ctx["copiar"](params["imagen"]), ancho, alto, ancho, alto, img))
            lineas.append("[%s][%s]overlay=format=auto[%s]" % (lienzo, img, bg))
        else:
            # «transparente» en un clip de la pista principal: abajo no hay nada, queda negro
            lineas.append("color=c=%s:s=%dx%d:r=%s:d=%.6f,format=yuv420p[%s]"
                          % ({"negro": "black", "blanco": "white", "gris": "gray", "transparente": "black"}[params["fondo"]], ancho, alto, ctx["fps"],
                             ctx["largo"] + 1.0, bg))
        lineas.append("[%s][%s]overlay=format=auto:shortest=1[%s]" % (bg, fg, salida))
        return lineas, salida
    raise ErrorEfecto("Ese efecto no arma un subgrafo.")


def es_preparado(tipo):
    """True si el efecto de AUDIO no es un filtro: cambia la entrada del clip por un archivo preparado antes de exportar."""
    return tipo in ("limpiar_voz", "separar_voz")


def es_preparado_video(tipo):
    """True si el efecto de VIDEO no es un filtro: cambia la entrada del clip por un video preparado antes de exportar (IA)."""
    return tipo == "mejorar_resolucion"


def es_caras(tipo):
    """True si el efecto de VIDEO lo hace la pasada cuadro a cuadro de motor/caras.py (caras, fondo y objetos), no un filtro."""
    return tipo in ("difuminar_caras", "quitar_fondo_ia", "difuminar_objeto")


def _par(n):
    return max(2, int(n / 2) * 2)


def dims_tras(tipo, params, ancho, alto):
    """Tamaño de la imagen después de un efecto 'antes' (los demás no la cambian)."""
    if es_neutro(tipo, params):
        return ancho, alto
    if tipo == "mejorar_resolucion":
        s = int(params.get("escala", "2"))
        return _par(ancho * s), _par(alto * s)
    if tipo == "rotar" and params.get("grados") in ("90", "270"):
        return alto, ancho
    if tipo == "recortar_bordes":
        return (_par(ancho * (1 - (params["izquierda"] + params["derecha"]) / 100.0)),
                _par(alto * (1 - (params["arriba"] + params["abajo"]) / 100.0)))
    return ancho, alto


def caja_tras(tipo, params, caja):
    """Una caja [x0, y0, x1, y1] en fracciones de la imagen, después de un efecto 'antes' (rotar, recortar bordes); los demás
    no la mueven. Sirve para llevar la pista de un objeto (marcada sobre la fuente) a la imagen que llega a la pasada."""
    if es_neutro(tipo, params):
        return caja
    x0, y0, x1, y1 = caja
    if tipo == "rotar":
        g = params.get("grados")
        if g == "90":                       # transpose=1: a la derecha
            return [1 - y1, x0, 1 - y0, x1]
        if g == "270":                      # transpose=2: a la izquierda
            return [y0, 1 - x1, y1, 1 - x0]
        if g == "180":
            return [1 - x1, 1 - y1, 1 - x0, 1 - y0]
    if tipo == "recortar_bordes":
        iz, de, ar, ab = (params["izquierda"] / 100.0, params["derecha"] / 100.0, params["arriba"] / 100.0, params["abajo"] / 100.0)
        aw, ah = max(1e-6, 1 - iz - de), max(1e-6, 1 - ar - ab)
        f = lambda v, a, b: min(1.0, max(0.0, (v - a) / b))
        return [f(x0, iz, aw), f(y0, ar, ah), f(x1, iz, aw), f(y1, ar, ah)]
    return caja


def es_neutro(tipo, params, claves=None):
    """True si con estos valores el efecto no cambia nada (no hace falta ponerlo en el grafo). Cada efecto declara
    en su entrada de EFECTOS los valores que lo vuelven neutro («neutro»); sin esa clave, siempre actúa.
    claves: las del efecto; si un parámetro que decide lo neutro está animado, el efecto actúa."""
    neutro = definicion(tipo).get("neutro")
    if not neutro:
        return False
    if _cl.tiene(claves) and any(claves.get(k) for k in neutro):
        return False
    def igual(k, v):
        x = params.get(k, v)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(x, (int, float)) and not isinstance(x, bool):
            return abs(float(x) - float(v)) < 1e-9
        return x == v
    return all(igual(k, v) for k, v in neutro.items())


# ----------------------------------------------------------- traducción a ffmpeg

def filtro_video(tipo, params, ctx=None):
    """Filtro de ffmpeg (texto) o None si el efecto no cambia nada o no es de video.

    ctx: lo que algunos efectos necesitan saber del grafo: {"ancho", "alto"} (el tamaño de la imagen en ese punto)
    y {"copiar": f(ruta) -> nombre} (lleva un archivo externo, como una LUT, a la carpeta de trabajo y devuelve un nombre
    sin carpetas, para no tener que escapar rutas dentro del filtro) y {"preparacion": f(tipo, params) -> nombre}
    (registra una pasada de análisis previa y devuelve el nombre del archivo que produce)."""
    ctx = ctx or {}
    if categoria(tipo) != "video" or es_neutro(tipo, params, ctx.get("claves")):
        return None
    if tipo == "color_basico":
        anim = [_anim(ctx, tipo, k) for k in ("brillo", "contraste", "saturacion")]
        if any(anim):
            v = ["'%s'" % a if a else "%.4f" % params[k] for a, k in zip(anim, ("brillo", "contraste", "saturacion"))]
            return "eq=brightness=%s:contrast=%s:saturation=%s:eval=frame" % tuple(v)
        return "eq=brightness=%.4f:contrast=%.4f:saturation=%.4f" % (params["brillo"], params["contraste"], params["saturacion"])
    if tipo == "voltear":
        partes = (["hflip"] if params.get("horizontal") else []) + (["vflip"] if params.get("vertical") else [])
        return ",".join(partes)
    if tipo == "temperatura":
        return "colortemperature=temperature=%d" % int(params["kelvin"])
    if tipo == "curvas_luz":
        return "curves=master='0/0 0.25/%.4f 0.75/%.4f 1/1'" % (0.25 + params["sombras"], 0.75 + params["luces"])
    if tipo == "lut":
        return "lut3d=file=%s" % ctx["copiar"](params["archivo"])
    if tipo == "reducir_ruido_imagen":
        f = float(params["fuerza"])
        if params["metodo"] == "fino":
            return "nlmeans=s=%.2f:p=5:r=9" % f
        return "hqdn3d=luma_spatial=%.2f:chroma_spatial=%.2f:luma_tmp=%.2f:chroma_tmp=%.2f" % (f, f * 0.75, f * 1.5, f * 1.1)
    if tipo == "enfocar":
        return "unsharp=luma_msize_x=5:luma_msize_y=5:luma_amount=%.2f" % params["cantidad"]
    if tipo in ("mejorar_resolucion", "difuminar_caras", "quitar_fondo_ia", "difuminar_objeto"):
        return None                     # no es un filtro: la entrada del clip pasa a ser un video preparado (motor/ia_video.py)
    if tipo == "estabilizar":
        return "vidstabtransform=input=%s:smoothing=%d:zoom=0:optzoom=1:interpol=bilinear" % (
            ctx["preparacion"](tipo, params), int(params["fuerza"]))
    if tipo == "rotar":
        return {"90": "transpose=1", "270": "transpose=2", "180": "hflip,vflip"}[params["grados"]]
    if tipo == "recortar_bordes":
        w = "trunc(iw*(1-%.4f)/2)*2" % ((params["izquierda"] + params["derecha"]) / 100.0)
        h = "trunc(ih*(1-%.4f)/2)*2" % ((params["arriba"] + params["abajo"]) / 100.0)
        return "crop=w='%s':h='%s':x='iw*%.4f':y='ih*%.4f'" % (w, h, params["izquierda"] / 100.0, params["arriba"] / 100.0)
    if tipo == "lente":
        return "lenscorrection=k1=%.3f:k2=%.3f" % (params["k1"], params["k2"])
    if tipo == "texto":
        alto = ctx["alto"]
        tam = max(8, int(round(alto * params["tamano"] / 100.0)))
        mx = int(round(ctx["ancho"] * params["margen"] / 100.0))
        x, y = _xy(params["posicion"], mx, ("w", "text_w"), ("h", "text_h"))
        op = ["fontfile=%s" % ctx["fuente"](params["fuente"]), "textfile=%s" % ctx["escribir_texto"](params["texto"]),
              "fontsize=%d" % tam, "fontcolor=%s" % COLORES_TEXTO[params["color"]], "x='%s'" % x, "y='%s'" % y, "text_shaping=1", "expansion=none"]
        if params["contorno"]:
            op += ["borderw=%d" % max(1, tam // 14), "bordercolor=black"]
        if params["caja"]:
            op += ["box=1", "boxcolor=black@0.55", "boxborderw=%d" % max(2, tam // 3)]
        tramo = _tramo(params, ctx.get("t0", 0.0) - ctx.get("antes", 0.0))
        if tramo:
            op.append(tramo)
        return "drawtext=" + ":".join(op)
    if tipo == "zoom_lento":
        z, n = float(params["zoom"]), max(1, int(round(ctx.get("largo_zoom", ctx["largo"]) * ctx["fps_n"])))
        hechos = int(round(ctx.get("antes_zoom", 0.0) * ctx["fps_n"]))      # vista previa: cuadros que quedaron antes del tramo
        cuadro = "(on+%d)" % hechos if hechos else "on"
        expr = ("1+(%.4f-1)*%s/%d" if params["direccion"] == "acercar" else "%.4f-(%.4f-1)*%s/%d")
        expr = (expr % (z, cuadro, n)) if params["direccion"] == "acercar" else (expr % (z, z, cuadro, n))
        # se agranda al doble antes de recortar: el recorte de zoompan es de pixeles enteros y asi no "tiembla"
        return ("scale=iw*2:ih*2,zoompan=z='%s':x='(iw-iw/zoom)*%.3f':y='(ih-ih/zoom)*%.3f':d=1:s=%dx%d:fps=%s,setsar=1"
                % (expr, params["centro_x"], params["centro_y"], ctx["ancho"], ctx["alto"], ctx["fps"]))
    if tipo == "enderezar":
        z = float(params["ampliar"])
        return ("rotate=%.6f:ow=iw:oh=ih:c=black,scale=w='trunc(iw*%.4f/2)*2':h='trunc(ih*%.4f/2)*2',crop=%d:%d"
                % (math.radians(params["angulo"]), z, z, ctx["ancho"], ctx["alto"]))
    return None


def _db_a_lineal(db):
    return 10.0 ** (float(db) / 20.0)


def _con_ruido(expresion):
    """aeval que le suma ruido a cada muestra. random(1), random(2) y random(3) guardan su semilla en esas variables: se siembran
    distintas en la primera muestra (con la misma semilla darían los mismos números). Las semillas fijas hacen que dos
    exportaciones suenen igual, y que los dos canales lleven el mismo ruido (una púa o una radio son mono)."""
    return "aeval=exprs='if(eq(n,0),st(1,11);st(2,4242);st(3,977));%s':c=same" % expresion


def _vinilo(params):
    fritura, soplido, edad = (float(params[k]) / 100.0 for k in ("fritura", "soplido", "antiguedad"))
    partes = []
    if edad > 0:
        junta = edad / 2.0                                       # hacia mono, del todo con antigüedad 100
        partes += ["pan=stereo|c0=%.3f*c0+%.3f*c1|c1=%.3f*c0+%.3f*c1" % (1 - junta, junta, junta, 1 - junta),
                   "highpass=f=%d" % (40 + 220 * edad), "lowpass=f=%d" % (14000 - 9000 * edad),
                   "vibrato=f=0.55:d=%.3f" % (0.7 * edad),        # el disco apenas descentrado: 33 vueltas por minuto
                   # vibrato arranca leyendo memoria que todavía no escribió (un chasquido fuerte y distinto cada vez): se la calla
                   "aeval=exprs='if(lt(t,0.006),0,val(ch))':c=same"]
    if fritura > 0 or soplido > 0:
        # variable 0: el chasquido que se apaga; lt(mod(t,1.8),...): el golpe de la misma raya en cada vuelta
        partes.append(_con_ruido(
            "st(0,ld(0)*0.9+lt(random(1),%.1f/s)*pow(random(2)*2-1,3)*%.3f);"
            "val(ch)+ld(0)+lt(mod(t,1.8),0.0015)*(random(2)-0.5)*%.3f+(random(3)-0.5)*%.4f"
            % (45.0 * fritura, 0.7 * min(1.0, fritura * 2), 0.3 * fritura, 0.035 * soplido)))
    return ",".join(partes) or None


def _radio_am(params):
    estatica, senal = (float(params[k]) / 100.0 for k in ("estatica", "senal"))
    partes = ["pan=stereo|c0=0.5*c0+0.5*c1|c1=0.5*c0+0.5*c1", "highpass=f=320", "highpass=f=320", "lowpass=f=3400", "lowpass=f=3400",
              "acompressor=threshold=0.1:ratio=4:attack=5:release=120:makeup=2", "asoftclip=type=tanh"]
    if estatica > 0 or senal > 0:
        # la señal baja y sube con dos ondas lentas; encima, el soplido, las descargas (variable 0) y un silbido de interferencia
        partes += [_con_ruido(
            "st(0,ld(0)*0.995+lt(random(1),%.2f/s)*(random(2)-0.5)*%.3f);"
            "val(ch)*(1-%.3f*(0.5+0.5*sin(2*PI*0.23*t)*sin(2*PI*0.071*t+1)))+ld(0)*(random(3)*2-1)+(random(3)-0.5)*%.4f+%.4f*sin(2*PI*2900*t)"
            % (2.0 * estatica, 0.5 * estatica, 0.75 * senal, 0.07 * estatica, 0.006 * estatica)), "lowpass=f=4500"]
    return ",".join(partes)


def _ecos(rnd, cuantos, desde, hasta, segundos_60db):
    """`cuantos` rebotes repartidos al azar entre `desde` y `hasta` segundos, cada vez más bajos (60 dB menos cada segundos_60db)."""
    paso = (hasta - desde) / cuantos
    tiempos = [desde + paso * (n + rnd.random()) for n in range(cuantos)]
    return [(t, 10.0 ** (-3.0 * t / segundos_60db)) for t in tiempos]


def _aecho(ecos, directo, volumen):
    """aecho con esa lista de rebotes (y el sonido directo, si va). El volumen se aplica aparte: aecho no deja pasar de 1."""
    return "aecho=in_gain=%.4f:out_gain=1:delays=%s:decays=%s,volume=%.5f" % (
        directo, "|".join("%.3f" % (s * 1000.0) for s, _ in ecos), "|".join("%.5f" % max(g, 0.0001) for _, g in ecos), volumen)


def _reverb(params, e):
    """Reverberación hecha con muchos rebotes. `e`: principio de los nombres de las conexiones de adentro, distinto en cada uso.

    Se podría hacer con `afir` y el sonido de un lugar, pero afir acomoda el volumen de otra manera según la versión de FFmpeg, y
    Moviola usa la que tenga cada sistema. aecho es una suma sin sorpresas. Primero dos tandas de rebotes muy juntos, que
    desparraman cada golpe, y después los del lugar: se multiplican y quedan miles por segundo, que ya no se oyen sueltos. Cada
    canal tiene los suyos (por eso suena ancho), siempre los mismos (dos exportaciones suenan igual). Los agudos se apagan antes,
    como en un lugar de verdad."""
    cantidad, dura, brillo = float(params["cantidad"]) / 100.0, float(params["duracion"]), float(params["brillo"]) / 100.0
    antes = 0.002 + 0.006 * dura                                  # un lugar más grande tarda más en contestar
    corte = antes + 0.3 * dura
    agudos = 2500.0 + 9500.0 * brillo
    lineas = ["asplit=2[%ss][%sw]" % (e, e), "[%sw]highpass=f=130,equalizer=f=330:t=o:w=1.8:g=7,channelsplit=channel_layout=stereo[%s0][%s1]" % (e, e, e)]
    for canal in (0, 1):
        rnd = random.Random(1950 + canal)
        juntas = []
        for cuantos, hasta in ((14, 0.0093), (20, 0.0371)):
            ecos = _ecos(rnd, cuantos, 0.0004, hasta, 4.0 * hasta)
            juntas.append(_aecho(ecos, 0.5, 1.0 / math.sqrt(0.25 + sum(g * g for _, g in ecos))))
        cerca = _ecos(rnd, max(16, int(60 * (corte - antes))), antes, corte, dura)
        lejos = _ecos(rnd, max(16, int(45 * (dura - corte))), corte, dura, dura)
        volumen = 1.0 / math.sqrt(sum(g * g for _, g in cerca + lejos))          # lo que entra sale con la misma fuerza
        x = "%s%d" % (e, canal)
        lineas += ["[%s]%s,asplit=2[%sa][%sb]" % (x, ",".join(juntas), x, x),
                   "[%sa]%s,lowpass=f=%d[%sc]" % (x, _aecho(cerca, 0.0, volumen), agudos, x),
                   "[%sb]%s,lowpass=f=%d[%sd]" % (x, _aecho(lejos, 0.0, volumen), agudos * 0.45, x),
                   "[%sc][%sd]amix=inputs=2:normalize=0:duration=longest[%se]" % (x, x, x)]
    lineas += ["[%s0e][%s1e]join=inputs=2:channel_layout=stereo[%sr]" % (e, e, e),
               "[%ss][%sr]amix=inputs=2:normalize=0:duration=longest:weights=%.4f %.4f" % (e, e, 1.0 - 0.4 * cantidad, 1.2 * cantidad)]
    return ";".join(lineas)


# «Efectos de voz»: cada uno es una cadena fija de filtros de FFmpeg (rubberband cambia el tono sin cambiar la duración)
VOCES = {
    "robot": "afftfilt=real='hypot(re,im)':imag='0':win_size=512:overlap=0.75,volume=3.5",
    "alien": "rubberband=pitch=1.18,vibrato=f=9:d=0.7,aecho=0.8:0.7:12:0.5",
    "nino": "rubberband=pitch=1.35:formant=shifted",
    "ardilla": "rubberband=pitch=1.75",
    "monstruo": "rubberband=pitch=0.68,bass=g=5",
    "tunel": "aecho=0.8:0.85:45|90|150:0.6|0.45|0.3,lowpass=f=3800",
    "telefono": "highpass=f=400,highpass=f=400,lowpass=f=3000,lowpass=f=3000,acompressor=threshold=0.1:ratio=4:makeup=2",
}


def filtro_audio(tipo, params, etiqueta="fx"):
    """Filtro de ffmpeg (texto) o None si el efecto no cambia nada o no es de audio. Va en una cadena, entre comas. `etiqueta`:
    con qué empiezan los nombres de las conexiones de un efecto que tiene ramas adentro (el exportador da una distinta a cada uno)."""
    if categoria(tipo) != "audio" or es_neutro(tipo, params):
        return None
    if tipo == "pasa_altos":
        return "highpass=f=%d" % int(params["frecuencia"])
    if tipo == "pasa_bajos":
        return "lowpass=f=%d" % int(params["frecuencia"])
    if tipo == "graves_agudos":
        partes = []
        if abs(params["graves"]) > 1e-9:
            partes.append("bass=g=%.2f" % params["graves"])
        if abs(params["agudos"]) > 1e-9:
            partes.append("treble=g=%.2f" % params["agudos"])
        return ",".join(partes) or None
    if tipo == "ecualizador":
        return ",".join("equalizer=f=%s:t=o:w=1.3:g=%.2f" % (k[1:], params[k])
                        for k in ("b60", "b150", "b400", "b1000", "b2400", "b6000", "b12000") if abs(params[k]) > 1e-9) or None
    if tipo == "voz":
        return VOCES[params["cual"]]
    if tipo == "quitar_ruido":
        return "afftdn=nr=%d:nf=%d" % (int(params["reduccion"]), int(params["piso"]))
    if tipo == "quitar_clics":
        return "adeclick=threshold=%.2f" % params["umbral"]
    if tipo == "nivelar_voz":
        return "speechnorm=e=%d" % int(params["fuerza"])
    if tipo == "compresor":
        # el umbral de acompressor es lineal (0,001 a 1) y la ganancia tambien (1 a 64)
        return "acompressor=threshold=%.5f:ratio=%.2f:attack=%d:release=%d:makeup=%.3f" % (
            max(0.001, _db_a_lineal(params["umbral"])), params["razon"], int(params["ataque"]),
            int(params["liberacion"]), _db_a_lineal(params["ganancia"]))
    if tipo == "puerta":
        return "agate=threshold=%.5f:ratio=8:attack=10:release=%d" % (_db_a_lineal(params["umbral"]), int(params["liberacion"]))
    if tipo == "limitador":
        # level=0: sin el "auto nivel" de alimiter, que subiria todo el audio hasta el tope
        return "alimiter=limit=%.4f:level=0" % max(0.0625, _db_a_lineal(params["tope"]))
    if tipo == "eco":
        return "aecho=0.8:0.6:%d:%.3f" % (int(params["retardo"]), params["nivel"])
    if tipo == "reverb":
        return _reverb(params, etiqueta)
    if tipo == "vinilo":
        return _vinilo(params)
    if tipo == "radio_am":
        return _radio_am(params)
    if tipo == "tono":
        return "rubberband=pitch=%.6f" % (2.0 ** (float(params["semitonos"]) / 12.0))
    if tipo == "invertir_audio":
        return "areverse"
    return None


def firma(efectos):
    """Lo que hace un grupo de efectos, sin los ids: dos clips con la misma firma se ven y suenan igual
    (el exportador la usa para unir clips contiguos)."""
    return tuple((e["tipo"], bool(e["activo"]), tuple(sorted(e["params"].items())), _cl.firma(e.get("claves"))) for e in efectos)
