# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los idiomas de la interfaz.

Moviola está escrita en castellano rioplatense, y ese texto es la clave: cada idioma es un archivo `web/idiomas/<código>.json`
que dice cómo se dice cada frase ({"Exportar…": "Export…"}). El código no cambia: la página (web/i18n.js) traduce todo texto
que aparece en pantalla, venga del HTML, del JavaScript o de un mensaje del motor. Una frase con datos variables se escribe con
{} en la clave («Se encontraron {} silencios») y {1}, {2}… (o {} en orden) en la traducción.

Qué idioma se usa: el que eligió la persona (ajustes.json, "idioma"), si no el que eligió el instalador (que escribe ese mismo
ajuste), si no MOVIOLA_IDIOMA, si no el del sistema. Si el del sistema no está en la lista (holandés, polaco…), inglés; si no se
puede saber cuál es, castellano rioplatense. Se cambia en la pantalla de inicio o en «Acerca de».
"""
import json
import locale
import os

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA = os.path.join(AQUI, "web", "idiomas")
BASE = "es-AR"
SIN_EL_SUYO = "en"                         # para quien usa el sistema en un idioma que no está en la lista

# código, nombre en su propio idioma (así lo encuentra quien no entiende el actual)
IDIOMAS = [
    ("es-AR", "Español (Argentina)"),
    ("es", "Español (neutro)"),
    ("en", "English"),
    ("pt-BR", "Português (Brasil)"),
    ("fr", "Français"),
    ("de", "Deutsch"),
    ("it", "Italiano"),
    ("zh-CN", "中文（简体）"),
    ("ja", "日本語"),
    ("ru", "Русский"),
]
CODIGOS = [c for c, _ in IDIOMAS]
CON_PUNTO = ("en", "zh-CN", "ja")          # los que escriben los decimales con punto (0.5 s); el resto, con coma


def normalizar(codigo):
    """'en_US.UTF-8', 'pt-br', 'es-MX' -> el código de la lista que corresponde, o None."""
    if not codigo:
        return None
    c = str(codigo).split(".")[0].replace("_", "-").strip()
    if not c:
        return None
    for propio in CODIGOS:
        if c.lower() == propio.lower():
            return propio
    principal = c.split("-")[0].lower()
    if principal == "es":
        return "es-AR" if c.lower() in ("es-ar", "es-uy", "es-py") else "es"       # el voseo es del Río de la Plata
    if principal == "pt":
        return "pt-BR"
    if principal == "zh":
        return "zh-CN"
    if principal in ("ca", "eu", "gl"):
        return "es"
    return principal if principal in CODIGOS else None


def _del_aparato():
    """Los idiomas del sistema, en el orden en que los prefiere la persona. Teléfono: MOVIOLA_IDIOMA_SISTEMA, que lo llena
    android/python/arranque.py con los que le pasa la app (en Android no hay LANG); Windows: el de la interfaz; Linux: LC_ALL / LANG."""
    if os.environ.get("MOVIOLA_IDIOMA_SISTEMA"):
        return os.environ["MOVIOLA_IDIOMA_SISTEMA"].split(",")
    if os.name == "nt":
        try:
            import ctypes
            n = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return [locale.windows_locale.get(n, "")]
        except Exception:
            return []
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(var):
            return [os.environ[var]]
    return []


def _es_un_idioma(codigo):
    """Si nombra un idioma de verdad: 'nl_NL' sí; 'C', 'C.UTF-8', 'POSIX', 'und' y '' no."""
    principal = str(codigo).split(".")[0].replace("_", "-").split("-")[0].strip().lower()
    return principal.isalpha() and len(principal) in (2, 3) and principal != "und"


def del_sistema():
    """El primero de los idiomas del sistema que está en la lista; si hay alguno pero no está, inglés; si no se sabe, None."""
    dichos = _del_aparato()
    for d in dichos:
        if normalizar(d):
            return normalizar(d)
    return SIN_EL_SUYO if any(_es_un_idioma(d) for d in dichos) else None


def actual(ajustes):
    """El idioma que va: ver el docstring del módulo."""
    return (normalizar((ajustes or {}).get("idioma")) or normalizar(os.environ.get("MOVIOLA_IDIOMA")) or del_sistema()
            or BASE)


def textos(codigo, carpeta=CARPETA):
    """El diccionario de un idioma ({} para el castellano rioplatense, que es el original). `carpeta`: otra carpeta con el mismo
    formato (la de Aerografo, el editor de fotos que viene con Moviola)."""
    if codigo == BASE:
        return {}
    try:
        with open(os.path.join(carpeta, codigo + ".json"), encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in datos.items() if isinstance(k, str) and isinstance(v, str) and v and not k.startswith("_")}


def script(codigo, carpetas_extra=()):
    """idioma.js: lo primero que carga la página. `carpetas_extra`: diccionarios que se suman a los de Moviola (los de Aerografo)."""
    todos = textos(codigo)
    for c in carpetas_extra:
        todos.update(textos(codigo, c))
    datos = {"idioma": codigo, "textos": todos, "lista": [{"codigo": c, "nombre": n} for c, n in IDIOMAS],
             "registrar": bool(os.environ.get("MOVIOLA_FALTANTES"))}
    return ("window.MOVIOLA_I18N = " + json.dumps(datos, ensure_ascii=False) + ";\n").encode("utf-8")


# --- lo que traduce el propio programa (los selectores de archivos del sistema, los cuadros nativos, la línea de comandos) ---

_elegido = {"codigo": None, "exactos": {}, "moldes": []}


def fijar(codigo):
    """El idioma de los textos que arma Python. La API lo fija al arrancar y al cambiarlo."""
    import re
    exactos, moldes = {}, []
    for k, v in textos(codigo).items():
        if "{}" in k:
            moldes.append((re.compile("^" + "(.+?)".join(re.escape(p) for p in k.split("{}")) + "$", re.S), v))
        else:
            exactos[k] = v
    moldes.sort(key=lambda m: -len(m[0].pattern))
    _elegido.update(codigo=codigo, exactos=exactos, moldes=moldes)


def tr(texto):
    """El texto en el idioma fijado (o el mismo, si no hay traducción)."""
    if not _elegido["exactos"] and not _elegido["moldes"]:
        return texto
    t = _buscar(" ".join(str(texto).split()))
    return texto if t is None else t


def _dato(d):
    """Un dato de un molde: si es una frase conocida (o encaja en otro molde) se traduce; si no, solo los decimales."""
    import re
    t = _buscar(d.strip())
    if t is not None:
        return t
    return re.sub(r"(\d),(\d)", r"\1.\2", d) if _elegido["codigo"] in CON_PUNTO else d


def _buscar(limpio):
    import re
    if not limpio:
        return None
    if limpio in _elegido["exactos"]:
        return _elegido["exactos"][limpio]
    for patron, valor in _elegido["moldes"]:
        m = patron.match(limpio)
        if m:
            datos = [_dato(d) for d in m.groups()]
            cuenta = iter(range(len(datos)))
            return re.sub(r"\{(\d*)\}", lambda x: datos[int(x.group(1)) - 1] if x.group(1) else datos[next(cuenta)], valor)
    return None
