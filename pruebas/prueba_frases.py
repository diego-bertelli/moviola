# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Que ninguna frase para la persona se quede sin traducir (web/idiomas/ y aerografo/web/idiomas/).

La lista de frases (textos.json) se arma con lo que la página mostró en las pruebas de ventana (traducciones.py juntar). Lo que
ninguna prueba llega a mostrar —un error raro, un cartel de avance, un botón que aparece un segundo— no entraba, y como la
suite corre en castellano nadie lo veía: en los otros nueve idiomas quedaba en castellano.

Esta prueba no depende de lo que se mostró. Recorre el código (api/, motor/, aerografo/, app.py y el JavaScript de las dos
páginas), arma cada texto en castellano que el programa puede mostrar —sumando los pedazos, con un hueco donde va un dato y
con cada rama cuando el texto depende de una condición— y comprueba que la página lo vaya a traducir, con la misma regla
que usa la página (web/i18n.js): la frase está en la lista tal cual, o encaja en un molde de la lista («Se sacaron {}
palabras» ← «Se sacaron 3 palabras») y los datos que lleva adentro, si son texto, también están.

Lo que no cumple tiene que estar anotado más abajo con su porqué: PEDAZOS (el código lo arma en dos tiempos y queda dentro de
una frase que sí está: se dice cuál) o NO_VAN_A_LA_LISTA (nombres propios, cosas técnicas, y los mensajes que solo salen
si la página misma manda un dato mal: un error del programa o un ataque, no algo que alguien vaya a leer). Una frase nueva
que nadie tradujo ni anotó hace fallar la prueba y dice dónde está. Las anotaciones no pueden quedar de más.

Qué mira y qué no:
  - Las frases que empiezan como una frase: con mayúscula, ¿, ¡ o «. En este código los mensajes para el registro y para quien
    programa van en minúscula y sin acentos («fuente 3: ruta de red»), y no se distinguen de un dato en minúscula que va dentro
    de otra frase («…lo instala su {}» ← «instalador»). Esos datos se anotan a mano en DATOS.
  - Las palabras solas («Detener») solo cuando van a parar a un texto de la pantalla (ver palabras_sueltas).
  - Cada página con su lista: la de Moviola usa web/idiomas/; la de Fotos, esa y además aerografo/web/idiomas/.

No reemplaza a prueba_idiomas (que cada idioma traduzca toda la lista) ni a las pruebas de ventana corridas en otro idioma.

Uso:  python -I pruebas/prueba_frases.py
"""
import ast
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)

fallos = []
MARCA = "\x00"       # un dato dentro de la frase

CARPETAS_PY = ("api", "motor", "aerografo", "aerografo/fotos")
SUELTOS_PY = ("app.py",)
CARPETAS_JS = ("web", "aerografo/web")
LISTA_MOVIOLA = "web/idiomas/textos.json"                # lo que traduce la página de Moviola
LISTA_FOTOS = "aerografo/web/idiomas/textos.json"        # lo que suma la de Fotos, que además usa la de Moviola

# Llamadas cuyo texto no llega a la pantalla: el registro, la consola de quien desarrolla, y las que comparan o buscan texto.
NO_MUESTRAN = {"_registrar", "registrar", "print", "compile", "getLogger", "debug", "info", "warning", "add_argument",
               "ArgumentParser", "getenv", "search", "match", "sub", "findall", "startswith", "endswith", "split", "strip",
               "replace", "index", "find", "count", "encode", "setdefault", "get", "pop"}

# Un pedazo de una frase que el código arma en dos tiempos (una variable a la que después se le suma algo): acá se dice en qué
# frase de la lista queda, y la prueba comprueba que esa frase exista y que el pedazo esté adentro.
PEDAZOS = {
    "Linux Mint 22 y Ubuntu 24.04 traen uno que sirve.":
        "El FFmpeg de esta computadora es la versión {} y Moviola necesita la {} o más nueva: con esta no se puede exportar. "
        "Linux Mint 22 y Ubuntu 24.04 traen uno que sirve.",
    "Error inesperado al exportar (": "Error inesperado al exportar ({}).",
}

# Textos que el código arma y que no van a la lista de frases. Cada grupo, con su porqué.
NO_VAN_A_LA_LISTA = {
    # El zoom de la onda grande pide los picos de un tramo (picos_rango) y, si falla, la página no muestra el error: sigue dibujando
    # la onda con los 2000 picos de siempre. Nadie lee estos dos textos.
    # Los efectos sobre un tramo se piden desde botones que mandan siempre un tramo con dos números, una acción de la lista y un nivel
    # dentro de lo permitido (la página revisa los dB antes de mandarlos). Estos salen solo si alguien le habla al servidor a mano.
    "efectos sobre un tramo (pedidos mal armados)": ("El nivel va de -30 a 0 dB.", "El tramo tiene que ser dos números.",
                                                     "Esa acción no se puede aplicar a un tramo.", "La ganancia tiene que ser un número mayor que cero."),
    "zoom de la onda (la página los ignora)": ("Esa fuente no está en el proyecto.", "No se pudo leer ese tramo del audio."),
    # Respuestas a un pedido que la página no hace nunca con sus controles: salen si el programa tiene un error o si alguien le
    # habla al servidor a mano. Lo que sí puede provocar una persona (un archivo enorme, demasiadas capas) está en la lista.
    "pedidos mal armados": (
        "No encontrado.", "Pedido de vista inválido.", "Tipo de contenido inválido.", "Pedido demasiado grande.", "JSON inválido.",
        "El cuerpo tiene que ser un objeto JSON.", "Pedido inválido: algún dato no es del tipo que se espera.", "Falta la ruta de la foto.",
        "La máscara no es una imagen válida.", "La caja no es válida.", "Los toques no son válidos.", "Los trazos no son válidos.",
        "Los datos de «mejorar resolución» no son válidos.", "Operación desconocida.", "Pedido no permitido.", "JSON invalido",
        "Ese tipo de imagen no existe: elegí «foto» o «dibujo».", "Acá se usa el selector de archivos del sistema.",
        "«silencios» es sí, no o un conjunto de ajustes.", "«subtitulos» es sí, no o un conjunto de ajustes.",
    ),
    # Lo mismo con el estado de una foto (capas, ajustes, recorte, presets): lo arma la página, no lo escribe nadie.
    "el estado de una foto mal armado": (
        "Las capas tienen que ser una lista.", "Cada capa es de tipo texto, rect o elipse.", "Dato de capa desconocido: {}.", "«img» no es válido.",
        "«id» no es válido.", "El texto tiene que ser texto.", "Esa fuente no existe.", "La alineación es izq, centro o der.",
        "El color tiene que ser como #ffffff.", "«{}» tiene que ser verdadero o falso.", "Hay capas con el mismo id.",
        "La imagen de fondo tiene que ser un número de imagen o nada.", "Dato de fondo desconocido: {}.", "«blanco_negro» tiene que ser verdadero o falso.",
        "Ajuste desconocido: {}.", "«giro» tiene que ser un entero.", "«recorte» son cuatro números: x, y, ancho y alto.",
        "Dato de geometría desconocido: {}.", "El estado tiene que ser un diccionario.", "Estado inválido.",
        "«retoques» tiene que ser un entero que no sea negativo.", "«mascara» tiene que ser un entero que no sea negativo.",
        "Ese modo de fondo no existe.", "El nombre tiene que ser texto.", "El recorte del preset no es válido.", "Cambio inválido.",
        "La zona de la muestra no es válida.",
    ),
    # Se muestran tal cual en todos los idiomas.
    "nombres propios": (
        "Español (neutro)",                # cada idioma se llama en su idioma, para que lo encuentre quien no entiende el actual
        "Moviola descargas",               # el nombre de una carpeta del disco
    ),
    # No son frases: valores de CSS y de los subtítulos .ass, y un texto de FFmpeg que se busca en su salida.
    "cosas técnicas": (
        "Arial, sans-serif", "Georgia, serif", "Impact, sans-serif", "Verdana, sans-serif", "ScaledBorderAndShadow: yes", "Invalid data found",
    ),
    # Títulos del diálogo del sistema que usa Aerografo cuando corre suelto. No pasan por la página (no los traduce esta lista) y
    # dentro de Moviola no aparecen: ahí la carpeta se elige con el selector de Moviola.
    "diálogos de Aerografo suelto": (
        "Elegí una carpeta", "Elegí la carpeta con las fotos", "Elegí dónde guardar",
    ),
}

# Datos en minúscula que se meten dentro de otra frase («…lo instala su {}»). El recolector no los ve cuando el código los
# guarda en una variable o en una lista: empiezan como los mensajes internos. Se anotan a mano; la prueba comprueba que sigan
# en el código y que estén en la lista. Al escribir una frase que lleva adentro otro texto en castellano, ese texto va acá.
DATOS = (                                  # en la lista de Moviola
    "instalá Deno (winget install DenoLand.Deno)", "corré moviola-componentes",          # «…que necesita para YouTube: {} y volvé a probar.»
    "la cámara lenta con cuadros inventados por IA",                                       # «Falta {}, el programa que hace {}.»
    "el programa whisper-cli (whisper.cpp)", "un modelo de whisper (un archivo ggml-*.bin)",   # «Para transcribir hace falta tener instalado {}…»
    "instalador (Instalar-Moviola.bat)",                                                   # «…lo instala su {}.»
    "Caras",                                                                               # «…y aceptá «{}»»: una opción del instalador
)
DATOS_FOTOS = (                            # en la de Fotos: por qué no se pudo con una foto del lote («No pude con: {}»)
    "pesa más de 400 MB", "error inesperado ({})",
)
# Los datos que el código une con « y »: la frase unida también tiene que estar, porque la página la recibe entera.
UNIDOS = (
    "el programa whisper-cli (whisper.cpp) y un modelo de whisper (un archivo ggml-*.bin)",
)

DESTINOS_JS = ("textContent", "title", "placeholder", "ariaLabel", "innerText")
FUNCIONES_JS = ("avisar", "linea", "errorPre", "errorFotos", "mostrarCargando", "tr")


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


# ------------------------------------------------------------------ qué es una frase ------------------------------------------------------------------

def parece_frase(t):
    """¿Castellano para una persona? Dos palabras o más, y arranca como arranca una frase: con mayúscula, ¿, ¡ o «. En este
    código los mensajes para el registro y para quien programa van en minúscula («fuente 3: ruta de red»): esos no cuentan."""
    limpio = " ".join(t.replace(MARCA, " ").split())
    palabras = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2,}", limpio)
    if len(palabras) < 2 or " " not in limpio or not re.match(r"[¿¡«A-ZÁÉÍÓÚÑ]", limpio):
        return False
    if re.search(r"\$\w|::|\w\[\w", limpio):         # código que va dentro de un texto (PowerShell, un tipo de Python), no una frase
        return False
    return bool(re.search(r"\b[a-záéíóúüñ]{3,}\b", limpio))


def normal(t):
    return " ".join(t.replace(MARCA, "{}").split())


# ------------------------------------------------------------------ Python ------------------------------------------------------------------

class Hueco:
    """Un dato dentro de una frase. `ramas`: si el dato es otro texto que depende de una condición, las formas que puede tomar.
    `nodo`: si no, la expresión de Python que lo arma (para buscarle textos adentro)."""
    def __init__(self, ramas=None, nodo=None):
        self.ramas = ramas
        self.nodo = nodo


def hueco_py(nodo):
    ramas = ramas_py(nodo)
    return Hueco(ramas, None if ramas else nodo)


def texto_py(nodo):
    """La frase que arma una expresión: una lista de pedazos fijos y Huecos; None si no es texto armado con literales."""
    if isinstance(nodo, ast.Constant):
        return [nodo.value] if isinstance(nodo.value, str) else None
    if isinstance(nodo, ast.JoinedStr):
        return [v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else hueco_py(getattr(v, "value", None)) for v in nodo.values]
    if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Add):
        a, b = texto_py(nodo.left), texto_py(nodo.right)
        if a is None and b is None:
            return None
        return (a if a is not None else [hueco_py(nodo.left)]) + (b if b is not None else [hueco_py(nodo.right)])
    if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Mod):
        a = texto_py(nodo.left)
        if a is None or any(isinstance(x, Hueco) for x in a):
            return None
        datos = list(nodo.right.elts) if isinstance(nodo.right, ast.Tuple) else [nodo.right]
        salida = []
        for i, pedazo in enumerate(re.split(r"%(?:\(\w+\))?[-+ #0]*\d*(?:\.\d+)?[sdifgr]", "".join(a))):
            if i:
                salida.append(hueco_py(datos[i - 1]) if i - 1 < len(datos) else Hueco())
            salida.append(pedazo.replace("%%", "%"))
        return salida
    if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and nodo.func.attr == "format":
        a = texto_py(nodo.func.value)
        if a is None or any(isinstance(x, Hueco) for x in a):
            return None
        salida = []
        for i, pedazo in enumerate(re.split(r"\{[^{}]*\}", "".join(a))):
            if i:
                salida.append(hueco_py(nodo.args[i - 1]) if i - 1 < len(nodo.args) else Hueco())
            salida.append(pedazo)
        return salida
    return None


def ramas_py(nodo):
    """Si el dato es un texto que depende de una condición (a if c else b), sus formas; si no, None (un dato cualquiera)."""
    if not isinstance(nodo, ast.IfExp):
        return None
    formas = []
    for rama in (nodo.body, nodo.orelse):
        if isinstance(rama, ast.IfExp):
            r = ramas_py(rama)
            if r is None:
                return None
            formas += r
        else:
            r = texto_py(rama)
            if r is None:
                return None
            formas.append(r)
    return formas


def _opacos(t):
    for x in t:
        if isinstance(x, Hueco):
            if x.ramas:
                for rama in x.ramas:
                    yield from _opacos(rama)
            elif x.nodo is not None:
                yield x.nodo


def frases_py(fuente):
    """[(renglón, texto)] de un archivo de Python: cada texto que se arma con literales, entero y una sola vez."""
    arbol = ast.parse(fuente)
    docs = set()
    for n in ast.walk(arbol):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            docs.add(id(n.body[0].value))
    salida = []

    def visitar(n):
        if id(n) in docs:
            return
        if isinstance(n, ast.Call) and (getattr(n.func, "id", None) or getattr(n.func, "attr", "")) in NO_MUESTRAN:
            return                                 # lo que va al registro o se usa para comparar no llega a la pantalla
        t = texto_py(n) if isinstance(n, (ast.Constant, ast.JoinedStr, ast.BinOp, ast.Call)) else None
        if t is not None:
            salida.append((n.lineno, t))
            for adentro in _opacos(t):             # un dato que se arma con otra cuenta: puede traer textos adentro
                visitar(adentro)
            return
        for h in ast.iter_child_nodes(n):
            visitar(h)

    visitar(arbol)
    return salida


# ------------------------------------------------------------------ JavaScript ------------------------------------------------------------------

ABRE, CIERRA = "([{", ")]}"
NO_SON_VALOR = ("return", "typeof", "case", "in", "of", "new", "delete", "void", "throw", "else", "do")


def piezas_js(src):
    """El JavaScript en piezas: ('s', texto) un literal; ('t', texto con MARCA) una plantilla; ('p', símbolo o palabra) lo demás.
    Sin comentarios ni expresiones regulares. No es un intérprete: alcanza para seguir las sumas de texto."""
    out, i, n = [], 0, len(src)
    valor = False                                 # ¿lo anterior es un valor? Distingue una división de una expresión regular
    palabra = re.compile(r"[A-Za-z_$][\w$]*|\d[\w.]*")
    while i < n:
        c = src[i]
        if c in " \t\r\n":
            i += 1
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c in "'\"":
            j, buf = i + 1, []
            while j < n and src[j] != c:
                if src[j] == "\\" and j + 1 < n:
                    buf.append({"n": "\n", "t": "\t"}.get(src[j + 1], src[j + 1]))
                    j += 2
                else:
                    buf.append(src[j])
                    j += 1
            out.append(("s", "".join(buf)))
            i, valor = j + 1, True
        elif c == "`":
            j, buf = i + 1, []
            while j < n and src[j] != "`":
                if src[j] == "\\" and j + 1 < n:
                    buf.append(src[j + 1])
                    j += 2
                elif src.startswith("${", j):
                    prof, j = 1, j + 2
                    while j < n and prof:
                        prof += {"{": 1, "}": -1}.get(src[j], 0)
                        j += 1
                    buf.append(MARCA)
                else:
                    buf.append(src[j])
                    j += 1
            out.append(("t", "".join(buf)))
            i, valor = j + 1, True
        elif c == "/" and not valor:
            j, en_clase = i + 1, False
            while j < n and (src[j] != "/" or en_clase) and src[j] != "\n":
                if src[j] == "\\":
                    j += 1
                elif src[j] in "[]":
                    en_clase = src[j] == "["
                j += 1
            j += 1
            while j < n and src[j].isalpha():
                j += 1
            out.append(("p", "/re/"))
            i, valor = j, True
        else:
            m = palabra.match(src, i)
            if m:
                out.append(("p", m.group(0)))
                i, valor = m.end(), m.group(0) not in NO_SON_VALOR
            else:
                out.append(("p", c))
                i, valor = i + 1, c in CIERRA
    return out


def _cierre(p, i, paso):
    """Dónde cierra (paso 1) o abre (paso -1) el paréntesis, corchete o llave de p[i]; None si no cierra."""
    abre, cierra = (ABRE, CIERRA) if paso == 1 else (CIERRA, ABRE)
    prof, j = 0, i
    while 0 <= j < len(p):
        if p[j][0] == "p" and p[j][1] in abre:
            prof += 1
        elif p[j][0] == "p" and p[j][1] in cierra:
            prof -= 1
            if prof == 0:
                return j
        j += paso
    return None


def _es_nombre(pieza):
    return pieza[0] == "p" and re.match(r"[\w$]", pieza[1]) is not None and pieza[1] != "/re/"


def operando_atras(p, j):
    """Dónde empieza el operando que termina en p[j] (un nombre, a.b, f(x), un paréntesis); None si no es un operando."""
    while True:
        if j < 0:
            return None
        if p[j][0] in "st" or _es_nombre(p[j]):
            ini = j
        elif p[j][0] == "p" and p[j][1] in CIERRA:
            ini = _cierre(p, j, -1)
            if ini is None:
                return None
        else:
            return None
        if ini > 0 and p[ini - 1] == ("p", "."):
            j = ini - 2
        elif ini > 0 and p[ini][0] == "p" and p[ini][1] in "([" and (_es_nombre(p[ini - 1]) or p[ini - 1][1] in ")]") \
                and p[ini - 1][1] not in NO_SON_VALOR + ("if", "while", "for", "switch"):
            j = ini - 1
        else:
            return ini


def operando_adelante(p, i):
    """Dónde termina el operando que empieza en p[i]; None si no es un operando."""
    if i >= len(p):
        return None
    if p[i][0] in "st" or _es_nombre(p[i]):
        fin = i
    elif p[i][0] == "p" and p[i][1] in ABRE:
        fin = _cierre(p, i, 1)
        if fin is None:
            return None
    else:
        return None
    while fin + 1 < len(p):
        if p[fin + 1] == ("p", ".") and fin + 2 < len(p):
            fin += 2
        elif p[fin + 1][0] == "p" and p[fin + 1][1] in "([":
            j = _cierre(p, fin + 1, 1)
            if j is None:
                return None
            fin = j
        else:
            break
    return fin


def _rama_js(p, a, b, usados):
    """Si p[a..b] es una suma de textos y datos entera, su texto (lista de pedazos y Huecos); si no, None."""
    salida, i, hay_texto, mios = [], a, False, set()
    while i <= b:
        f = operando_adelante(p, i)
        if f is None or f > b:
            return None
        if f == i and p[i][0] in "st":
            salida += _de_pieza(p[i])
            mios.add(i)
            hay_texto = True
        else:
            salida.append(Hueco(_ramas_js(p, i, f, mios) if p[i] == ("p", "(") and f == _cierre(p, i, 1) else None))
        i = f + 1
        if i <= b:
            if p[i] != ("p", "+"):
                return None
            i += 1
    if not hay_texto:
        return None
    usados |= mios
    return salida


def _ramas_js(p, a, b, usados):
    """p[a..b] es un paréntesis: si adentro hay  condición ? texto : texto , las dos formas; si no, None."""
    prof, pregunta, dos = 0, None, None
    for i in range(a + 1, b):
        if p[i][0] == "p" and p[i][1] in ABRE:
            prof += 1
        elif p[i][0] == "p" and p[i][1] in CIERRA:
            prof -= 1
        elif prof == 0 and p[i] == ("p", "?") and pregunta is None:
            pregunta = i
        elif prof == 0 and p[i] == ("p", ":") and pregunta is not None and dos is None:
            dos = i
    if pregunta is None or dos is None:
        return None
    mios = set()
    si, no = _rama_js(p, pregunta + 1, dos - 1, mios), _rama_js(p, dos + 1, b - 1, mios)
    if si is None or no is None:
        return None
    usados |= mios
    return [si, no]


def _de_pieza(pieza):
    if pieza[0] == "s":
        return [pieza[1]]
    salida = []
    for i, pedazo in enumerate(pieza[1].split(MARCA)):         # una plantilla: `Faltan ${n} más`
        if i:
            salida.append(Hueco())
        salida.append(pedazo)
    return salida


def frases_js(src):
    """[texto] de un archivo de JavaScript: cada texto que se arma sumando literales y datos, entero y una sola vez."""
    p = piezas_js(src)
    sumas = []
    for i, (k, v) in enumerate(p):
        if k not in "st":
            continue
        ini = fin = i
        while fin + 2 < len(p) and p[fin + 1] == ("p", "+"):           # 'a' + x + 'b'
            f2 = operando_adelante(p, fin + 2)
            if f2 is None:
                break
            fin = f2
        while ini - 2 >= 0 and p[ini - 1] == ("p", "+"):               # x + 'a'
            i2 = operando_atras(p, ini - 2)
            if i2 is None:
                break
            ini = i2
        suyos = set()
        t = _rama_js(p, ini, fin, suyos)
        if t is not None:
            sumas.append((-len(suyos), ini, t, suyos))
    usados, out = set(), []
    for _, ini, t, suyos in sorted(sumas, key=lambda s: s[:2]):         # primero la suma más larga: lleva adentro a las otras
        if not (suyos & usados):
            usados |= suyos
            out.append((ini, t))
    for i, (k, v) in enumerate(p):                 # y los literales que no entraron en ninguna, solos
        if k in "st" and i not in usados:
            out.append((i, _de_pieza(p[i])))
    return [t for _, t in sorted(out, key=lambda o: o[0])]


def palabras_sueltas(src):
    """Las palabras solas («Detener», «Tamaño») que el JavaScript pone en la pantalla: las que se asignan a un texto
    (x.textContent = cond ? 'Detener' : 'Cancelar') o se le pasan a una función que lo muestra, y las que tienen eñe o acento."""
    p = piezas_js(src)
    out = set()
    una = re.compile(r"[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]{2,}$")
    for i, (k, v) in enumerate(p):
        if k != "s" or not una.match(v):
            continue
        if re.search(r"[áéíóúñ]", v):
            out.add(v)
            continue
        j = i - 1                                  # hacia atrás hasta el = o el ( que la recibe, dentro de la misma sentencia
        prof = 0
        while j >= 0 and i - j < 40:
            if p[j][0] == "p" and p[j][1] in CIERRA:
                prof += 1
            elif p[j][0] == "p" and p[j][1] in ABRE:
                if prof == 0:
                    if j > 0 and p[j][1] == "(" and p[j - 1][0] == "p" and p[j - 1][1] in FUNCIONES_JS:
                        out.add(v)
                    break
                prof -= 1
            elif p[j] == ("p", ";") and prof == 0:
                break
            elif p[j] == ("p", "=") and prof == 0 and p[j - 1][0] == "p" and p[j - 1][1] in DESTINOS_JS and p[j + 1] != ("p", "="):
                out.add(v)
                break
            j -= 1
    return out


# ------------------------------------------------------------------ contra la lista ------------------------------------------------------------------

def cargar(ruta):
    with open(os.path.join(RAIZ, ruta), encoding="utf-8") as f:
        return set(json.load(f))


def plano(t):
    """El texto de una pieza, con MARCA en cada hueco (también en los que tienen ramas)."""
    return re.sub(MARCA + "+", MARCA, "".join(MARCA if isinstance(x, Hueco) else x for x in t))


def enteras(t, tope=48):
    """Todas las formas que puede tomar el texto, eligiendo una rama en cada hueco que las tiene. None si son demasiadas."""
    formas = [""]
    for x in t:
        if isinstance(x, Hueco) and x.ramas:
            opciones = []
            for rama in x.ramas:
                sub = enteras(rama, tope)
                if sub is None:
                    return None
                opciones += sub
        else:
            opciones = [MARCA if isinstance(x, Hueco) else x]
        formas = [a + b for a in formas for b in opciones]
        if len(formas) > tope:
            return None
    return sorted(set(re.sub(MARCA + "+", MARCA, f) for f in formas), key=formas.index) if len(formas) < 2 else \
        list(dict.fromkeys(re.sub(MARCA + "+", MARCA, f) for f in formas))


LETRAS = re.compile(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ]")


class Lista:
    """La lista de frases de una página, para preguntarle lo mismo que le pregunta la página (web/i18n.js)."""
    def __init__(self, claves):
        self.claves = set(claves)
        self.exactas = {k for k in self.claves if "{}" not in k}
        self.moldes = sorted(((re.compile("^" + "(.+?)".join(re.escape(x) for x in k.split("{}")) + "$", re.S), k) for k in self.claves if "{}" in k),
                             key=lambda m: -len(m[1]))

    def traduce(self, frase, fondo=0):
        """¿La página traduce esta frase? `frase`: texto con MARCA donde va un dato que no se sabe."""
        m = TIPO_DE_ARCHIVO.match(frase.strip())
        if m:                                      # «Video y audio (*.mp4;*.mov…)»: se traduce el nombre
            frase = m.group(1)
        limpio = " ".join(frase.split())
        if not limpio or limpio == MARCA:
            return True
        if limpio.replace(MARCA, "{}") in self.claves:
            return True
        if fondo > 3:
            return False
        for molde, clave in self.moldes:           # como la página: el primer molde en el que encaja (el más largo), y no otro
            r = molde.match(limpio)
            if r:
                if all(self._dato(d, fondo) for d in r.groups()):
                    return True
                break
        if MARCA in limpio and len(LETRAS.sub("", limpio)) >= 8:
            # o una frase de la lista que le llena los huecos al texto del código, con un dato en cada uno
            al_reves = re.compile("^" + "(.+?)".join(re.escape(x) for x in limpio.split(MARCA)) + "$", re.S)
            for clave in self.claves:
                r = al_reves.match(clave)
                if r and all("{}" in d for d in r.groups()):
                    return True
        return False

    def _dato(self, d, fondo):
        """Un dato dentro de un molde: si es texto en castellano (y no un número, un nombre o un dato que no se sabe), tiene que
        traducirse también; si no, la frase quedaría mitad traducida."""
        return not self.es_texto(d) or self.traduce(d.strip(), fondo + 1)

    @staticmethod
    def es_texto(d):
        """Dos palabras o más, y alguna común (en minúscula): «el fondo» sí; «Segoe UI», «yt-dlp» o «3 s» no."""
        palabras = [x for x in (p.strip(".,;:!?¡¿«»()[]\"'…") for p in d.replace(MARCA, " ").split()) if len(x) >= 2 and x.isalpha()]
        return len(palabras) >= 2 and any(x.islower() and len(x) >= 3 for x in palabras)

    def contiene(self, pedazo):
        """¿El pedazo (empieza o termina en un espacio: se le pega algo) está dentro de una frase más larga de la lista?"""
        nucleo = " ".join(pedazo.split()).strip(MARCA).strip()
        if len(LETRAS.sub("", nucleo)) < 8:
            return False
        adentro = re.compile("(.+?)".join(re.escape(x) for x in nucleo.split(MARCA)), re.S)
        return any(len(k) > len(nucleo) and adentro.search(k) for k in self.claves)


TIPO_DE_ARCHIVO = re.compile(r"^(.+?) \((\*\.[^)]*|" + MARCA + r")\)$")


def se_pega(t):
    """El texto empieza o termina en un espacio: el código le pega algo en otro renglón."""
    return (isinstance(t[0], str) and t[0][:1].isspace()) or (isinstance(t[-1], str) and t[-1][-1:].isspace())


def faltan_de(t, lista, dato=False):
    """Lo que la página no traduciría de este texto: [] si está todo. Devuelve las frases a sumar a la lista.
    `dato`: el texto va dentro de otra frase, así que cuenta aunque empiece en minúscula."""
    molde = plano(t)
    formas = enteras(t) or [molde]
    sin = [f for f in formas if (parece_frase(f) or (dato and lista.es_texto(f))) and not lista.traduce(f)]
    if not sin:
        return []
    if any(isinstance(x, Hueco) and x.ramas for x in t):
        if parece_frase(molde) and lista.traduce(molde):
            falta = []                             # el molde con huecos está: entonces cada rama es un dato y va por su cuenta
            for x in t:
                if isinstance(x, Hueco) and x.ramas:
                    for rama in x.ramas:
                        falta += faltan_de(rama, lista, True)
            return falta
    elif se_pega(t) and lista.contiene(sin[0]):
        return []                                  # un pedazo al que el código le pega algo en otro renglón
    return [normal(f) for f in sin]


MARCA_SUELTA = "\x01"      # señal de «palabra sola que va a la pantalla»: no pasa por parece_frase


def juntar():
    """[(dónde, texto, es de Fotos)] de todo el código. Lo de aerografo/ se ve en la página de Fotos."""
    todo = []
    rutas = [c + "/" + n for c in CARPETAS_PY for n in sorted(os.listdir(os.path.join(RAIZ, c))) if n.endswith(".py")] + list(SUELTOS_PY)
    for rel in rutas:
        with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
            for renglon, t in frases_py(f.read()):
                todo.append(("%s:%d" % (rel, renglon), t, rel.startswith("aerografo/")))
    for carpeta in CARPETAS_JS:
        for nombre in sorted(os.listdir(os.path.join(RAIZ, carpeta))):
            if nombre.endswith(".js") and nombre != "i18n.js":
                rel = carpeta + "/" + nombre
                with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
                    src = f.read()
                for t in frases_js(src):
                    todo.append((rel, t, rel.startswith("aerografo/")))
                for palabra in sorted(palabras_sueltas(src)):
                    todo.append((rel, [palabra + MARCA_SUELTA], rel.startswith("aerografo/")))
    return todo


def literales():
    """Todos los literales de texto del código, enteros: para comprobar que los DATOS anotados siguen ahí."""
    todos = set()
    rutas = [c + "/" + n for c in CARPETAS_PY for n in sorted(os.listdir(os.path.join(RAIZ, c))) if n.endswith(".py")] + list(SUELTOS_PY)
    for rel in rutas:
        with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
            todos.update(n.value for n in ast.walk(ast.parse(f.read())) if isinstance(n, ast.Constant) and isinstance(n.value, str))
    for carpeta in CARPETAS_JS:
        for nombre in sorted(os.listdir(os.path.join(RAIZ, carpeta))):
            if nombre.endswith(".js"):
                with open(os.path.join(RAIZ, carpeta, nombre), encoding="utf-8") as f:
                    todos.update(v for k, v in piezas_js(f.read()) if k == "s")
    return todos


def main():
    moviola = Lista(cargar(LISTA_MOVIOLA))
    fotos = Lista(moviola.claves | cargar(LISTA_FOTOS))
    todo = juntar()
    internas = {f for grupo in NO_VAN_A_LA_LISTA.values() for f in grupo}

    def suelta(t):
        return len(t) == 1 and isinstance(t[0], str) and t[0].endswith(MARCA_SUELTA)

    print("=== 1. el recolector ===")
    frases = [(d, t, f) for d, t, f in todo if suelta(t) or parece_frase(plano(t))]
    ok(len(frases) > 1000, "junta las frases del código", len(frases))
    faltan, en_el_codigo = {}, set()
    for donde, t, de_fotos in frases:
        lista = fotos if de_fotos else moviola
        if suelta(t):
            palabra = t[0][:-1]
            en_el_codigo.add(palabra)
            if palabra not in lista.exactas:
                faltan.setdefault(palabra, donde)
            continue
        en_el_codigo.update(normal(f) for f in (enteras(t) or []) + [plano(t)])
        pila = [t]
        while pila:
            for x in pila.pop():
                if isinstance(x, Hueco) and x.ramas:
                    en_el_codigo.update(normal(f) for r in x.ramas for f in (enteras(r) or []) + [plano(r)])
                    pila += x.ramas
        for f in faltan_de(t, lista):
            faltan.setdefault(f, donde)
    ok(len(faltan) < 0.2 * len(frases), "y casi todas se traducen (si no, el recolector se rompió)", "%d de %d no" % (len(faltan), len(frases)))

    def de_py(codigo):
        return [[normal(f) for f in (enteras(t) or [plano(t)])] for _, t in frases_py(codigo) if parece_frase(plano(t))]

    def de_js(codigo):
        return [[normal(f) for f in (enteras(t) or [plano(t)])] for t in frases_js(codigo) if parece_frase(plano(t))]

    r = de_py("def f(x):\n    '''Doc que no va.'''\n    _registrar('No va: ' + x)\n"
              "    return {'error': 'No pude abrir «%s». ' % x + ('Probá de nuevo.' if x else 'Elegí otro.')}\n")
    ok(r == [["No pude abrir «{}». Probá de nuevo.", "No pude abrir «{}». Elegí otro."]], "Python: une lo que se suma, abre las ramas, salta el registro y los docstrings", str(r))
    r = de_py("def f(x):\n    return 'Falta el archivo %s. ' % ', '.join(['El primero de la lista', x])\n")
    ok(r == [["Falta el archivo {}."], ["El primero de la lista"]], "y busca textos dentro de un dato que se arma con otra cuenta", str(r))
    r = de_js("// 'No va esto'\nconst r = /a'b/; avisar('Se cortó en ' + n + ' partes. ' + (x ? 'Listo el corte.' : `Faltan ${k} más.`)); f('Otra frase ' + g(1, 'x'));")
    ok(r == [["Se cortó en {} partes. Listo el corte.", "Se cortó en {} partes. Faltan {} más."], ["Otra frase {}"]],
       "JavaScript: lo mismo, y salta comentarios y expresiones regulares", str(r))
    ok(palabras_sueltas("b.textContent = t ? 'Detener' : 'Cancelar'; linea('Tamaño', x); if (e.key === 'Enter') f('Shift');") == {"Detener", "Cancelar", "Tamaño"},
       "y encuentra las palabras solas que van a un botón o a un rótulo")

    print("=== 2. la regla de la página, con ejemplos ===")
    ej = Lista({"No encontré el archivo: {}", "Se sacaron {} palabras ({} s).", "No pude exportar. {}", "Ya hay una exportación en curso.", "Video y audio",
                "{} negrita", "Falta {}, el programa que hace {}. {}", "Listo: {}"})
    ok(ej.traduce("No encontré el archivo: " + MARCA), "tal cual")
    ok(ej.traduce("Se sacaron 3 palabras (2,5 s)."), "encaja en un molde de la lista")
    ok(ej.traduce("Se sacaron " + MARCA + " (" + MARCA + " s)."), "o una frase de la lista le llena los huecos")
    ok(ej.traduce("No pude exportar. Ya hay una exportación en curso.") and not ej.traduce("No pude exportar. Probá con otro nombre."),
       "un dato que es texto también tiene que estar: si no, la frase queda mitad traducida")
    ok(ej.traduce("Arial negrita") and ej.traduce("Video y audio (*.mp4;*.mov)"), "un nombre propio como dato, y un tipo de archivo")
    ok(not ej.traduce("Listo: lo corrí " + MARCA + " s. Arrancó antes que la cámara."), "un molde muy abierto no tapa una frase sin traducir")
    ok(ej.contiene("Falta " + MARCA + ", el programa que hace " + MARCA + ". ") and not ej.contiene("Falta el modelo. "), "un pedazo, dentro de una frase")
    ok(not ej.traduce("No encontré la carpeta: " + MARCA) and not ej.traduce("Detener"), "y lo que no está, no")

    print("=== 3. cada frase del código se traduce, o está anotada con su porqué ===")
    sin = sorted((donde, f) for f, donde in faltan.items() if f not in PEDAZOS and f not in internas)
    ok(not sin, "ninguna frase para la persona quedó sin traducir", "%d: " % len(sin) + "; ".join("%s «%s»" % (d, f[:70]) for d, f in sin[:5]) if sin else "")
    for donde, f in sin:
        print("          %-34s %s" % (donde, f))
    if sin:
        print("          Qué hacer: sumar cada frase a textos.json y a los nueve idiomas (web/idiomas/, o aerografo/web/idiomas/ si es")
        print("          del modo Fotos), con {} donde va un dato. Si no es para la persona, anotarla en esta prueba con su porqué.")

    print("=== 4. las anotaciones siguen valiendo ===")
    mal = sorted(p for p, clave in PEDAZOS.items() if clave not in fotos.claves)
    ok(not mal, "cada pedazo anotado va dentro de una frase que está en la lista", mal[:3])
    mal = sorted(p for p, clave in PEDAZOS.items() if clave in fotos.claves and not re.search("(.+?)".join(re.escape(x) for x in p.split("{}")), clave, re.S))
    ok(not mal, "y de verdad está adentro", mal[:3])
    de_mas = sorted(p for p in list(PEDAZOS) + sorted(internas) if p not in en_el_codigo)
    ok(not de_mas, "ninguna anotación de más (frases que ya no están en el código)", de_mas[:4])
    sobran = sorted(p for p in list(PEDAZOS) + sorted(internas) if p in en_el_codigo and p not in faltan)
    ok(not sobran, "ni anotaciones de frases que la página ya traduce", sobran[:4])
    doble = sorted(set(PEDAZOS) & internas)
    ok(not doble, "ni una frase anotada dos veces", doble[:3])

    print("=== 5. los datos en minúscula que se meten en otra frase ===")
    from motor import capacidades
    sin = sorted(v for v in set(capacidades.QUE_ES.values()) if v not in moviola.claves)
    ok(not sin, "lo que le puede faltar a FFmpeg («todavía no puede {}») está en la lista", sin[:4])
    todos_los_literales = literales()
    todos_los_literales |= {re.sub(r"%[sd]", "{}", x) for x in todos_los_literales}
    sin = sorted(d for d in DATOS + UNIDOS if d not in moviola.claves) + sorted(d for d in DATOS_FOTOS if d not in fotos.claves)
    ok(not sin, "cada dato anotado está en la lista de su página", sin[:4])
    de_mas = sorted(d for d in DATOS + DATOS_FOTOS if d not in todos_los_literales)
    ok(not de_mas, "y sigue en el código", de_mas[:4])
    de_mas = sorted(u for u in UNIDOS if not all(x in DATOS for x in u.split(" y ")))
    ok(not de_mas, "y los unidos están hechos de datos anotados", de_mas[:4])

    print()
    print("TODO BIEN" if not fallos else f"FALLARON {len(fallos)}: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
