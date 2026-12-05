# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Traducir los subtítulos sin conexión, con los modelos de Argos Translate.

Cada modelo traduce de un idioma a otro (por ejemplo español → inglés) y es una carpeta con un `metadata.json`, el modelo de
CTranslate2 (`model/`) y el de SentencePiece (`sentencepiece.model` o `bpe.model`), que corta el texto en pedazos. Moviola usa CTranslate2 y SentencePiece directo
(no el paquete argostranslate, que arrastra PyTorch). Si no hay un modelo directo, pasa por el inglés: español → inglés → francés.

Moviola NO baja los modelos: los pone el instalador, verificados con SHA-256, en %LOCALAPPDATA%\\Programs\\Argos, una carpeta
por modelo.

Los subtítulos vienen cortados en frases cortas (lo que entra en pantalla), y traducir pedazos de oración sale mal. Por eso se
juntan las frases seguidas hasta completar una oración, se traduce la oración entera y la traducción se reparte entre las frases
originales, en proporción a lo largo de cada una: así cada frase conserva sus tiempos.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
from motor import como_conseguir as _como_conseguir, ONNX_PIP as _ONNX_PIP
from motor import carpeta_programas as _carpeta_programas, EXE as _EXE      # dónde y cómo se llaman los programas en este sistema
from motor import gancho_de_prueba as _gancho      # las variables de las pruebas no valen en una copia repartida

CARPETA = "Argos"
ENV = "MOVIOLA_ARGOS"                 # solo para las pruebas: otra carpeta de modelos (o un traductor de mentira .py)
PUENTE = "en"                         # si no hay modelo directo, se pasa por este idioma
NOMBRES = {"es": "español", "en": "inglés", "pt": "portugués", "fr": "francés", "it": "italiano", "de": "alemán",
           "ca": "catalán", "gl": "gallego", "eu": "euskera", "nl": "neerlandés", "ru": "ruso", "zh": "chino",
           "ja": "japonés", "ko": "coreano", "ar": "árabe", "hi": "hindi", "pl": "polaco", "tr": "turco", "uk": "ucraniano"}
_FIN = re.compile(r"[.!?…:;»\")\]]$")
PAUSA = 1.0                           # una pausa más larga que esto corta la oración aunque no tenga punto
JUNTAR_MAX = 8                        # y tampoco se juntan más de estas frases


class ErrorTraducir(RuntimeError):
    """Algo que impide traducir; el mensaje se le muestra a la persona."""


class Cancelado(Exception):
    pass


def hay_motor():
    try:
        import ctranslate2  # noqa: F401
        import sentencepiece  # noqa: F401
        return True
    except Exception:
        return False


def carpeta():
    env = _gancho(ENV)
    if env is not None:
        return env
    local = _carpeta_programas()
    if local:
        return os.path.join(local, CARPETA)
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin", CARPETA)


def _es_falso(ruta):
    return ruta.lower().endswith(".py") and os.path.isfile(ruta)


def modelos():
    """{(de, a): carpeta del modelo} de lo que está instalado. Con un traductor de mentira, sus pares."""
    raiz = carpeta()
    if _es_falso(raiz):
        return {tuple(p): raiz for p in _cargar_falso(raiz).PARES}
    out = {}
    if not os.path.isdir(raiz):
        return out
    for nombre in sorted(os.listdir(raiz)):
        d = os.path.join(raiz, nombre)
        meta = os.path.join(d, "metadata.json")
        if not os.path.isfile(meta):
            continue
        try:
            with open(meta, encoding="utf-8") as f:
                m = json.load(f)
            par = (str(m["from_code"]), str(m["to_code"]))
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if os.path.isfile(os.path.join(d, "model", "model.bin")) and _sp(d):
            out[par] = d
    return out


def _sp(d):
    for c in ("sentencepiece.model", "bpe.model", os.path.join("model", "sentencepiece.model")):
        if os.path.isfile(os.path.join(d, c)):
            return os.path.join(d, c)
    return None


def camino(de, a, pares=None):
    """La lista de pasos [(de, x), (x, a)] para traducir, o None si no se puede."""
    pares = modelos() if pares is None else pares
    if de == a:
        return []
    if (de, a) in pares:
        return [(de, a)]
    if (de, PUENTE) in pares and (PUENTE, a) in pares:
        return [(de, PUENTE), (PUENTE, a)]
    return None


def idiomas(pares=None):
    """Para la interfaz: los idiomas de origen y, para cada uno, a cuáles se puede traducir."""
    pares = modelos() if pares is None else pares
    codigos = sorted({x for p in pares for x in p})
    destinos = {}
    for de in codigos:
        ds = [a for a in codigos if a != de and camino(de, a, pares) is not None]
        if ds:
            destinos[de] = ds
    return {"nombres": {c: NOMBRES.get(c, c) for c in codigos}, "destinos": destinos}


def falta():
    """Texto para la persona si no se puede traducir nada, o None."""
    raiz = carpeta()
    if _es_falso(raiz):
        return None
    if not hay_motor():
        return ("Falta el motor de traducción (CTranslate2 y SentencePiece). Instalá la versión completa de Moviola "
                "(o, si la corrés desde el código: pip install ctranslate2 sentencepiece).")
    if not modelos():
        return ("Faltan los modelos para traducir (Argos Translate). "
                + _como_conseguir("Traducir subtítulos", "los modelos", CARPETA))
    return None


def _cargar_falso(ruta):
    spec = importlib.util.spec_from_file_location("traductor_falso", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Traductor:
    """`traducir(textos, de, a)` devuelve la lista traducida. Carga cada modelo una vez y lo guarda."""

    def __init__(self, hilos=None):
        self._raiz = carpeta()
        self._falso = _cargar_falso(self._raiz) if _es_falso(self._raiz) else None
        self._pares = modelos()
        self._hilos = int(hilos) if hilos else max(1, min(8, (os.cpu_count() or 4) // 2))
        self._cargados = {}

    def _modelo(self, par):
        if par not in self._cargados:
            try:
                import ctranslate2
            except Exception:
                raise ErrorTraducir(falta() or "Falta el motor de traducción.")
            d = self._pares[par]
            try:
                tr = ctranslate2.Translator(os.path.join(d, "model"), device="cpu", inter_threads=1, intra_threads=self._hilos)
                cortador = _abrir_cortador(d, par)
            except Exception as e:
                raise ErrorTraducir("No pude abrir el modelo para traducir de %s a %s: %s" % (NOMBRES.get(par[0], par[0]),
                                                                                         NOMBRES.get(par[1], par[1]), e))
            self._cargados[par] = (tr, cortador)
        return self._cargados[par]

    def traducir(self, textos, de, a, cancelar=None, al_avanzar=None):
        pasos = camino(de, a, self._pares)
        if pasos is None:
            raise ErrorTraducir("No hay un modelo para traducir de %s a %s." % (NOMBRES.get(de, de), NOMBRES.get(a, a)))
        textos = list(textos)
        total = max(1, len(pasos) * len(textos))
        hechos = 0
        for par in pasos:
            if self._falso is not None:
                textos = [self._falso.traducir(t, par[0], par[1]) for t in textos]
                hechos += len(textos)
                if al_avanzar:
                    al_avanzar(hechos / float(total))
                continue
            tr, cortador = self._modelo(par)
            nuevos = []
            for i in range(0, len(textos), 16):                 # de a tandas: así se puede cancelar y mostrar el avance
                if cancelar is not None and cancelar.is_set():
                    raise Cancelado()
                tanda = textos[i:i + 16]
                piezas = [cortador.cortar(t) for t in tanda]
                r = tr.translate_batch(piezas, beam_size=4, max_decoding_length=256)
                nuevos += [cortador.unir(x.hypotheses[0]) for x in r]
                hechos += len(tanda)
                if al_avanzar:
                    al_avanzar(hechos / float(total))
            textos = nuevos
        return textos


# ----------------------------------------------------------------- cortar el texto en las piezas que entiende el modelo

def _abrir_cortador(d, par):
    sp = _sp(d)
    if sp and os.path.basename(sp) == "bpe.model":
        return _CortadorBPE(sp, par[1])
    return _CortadorSP(sp)


class _CortadorSP:
    """SentencePiece: el texto tal cual entra y sale."""

    def __init__(self, ruta):
        import sentencepiece
        self._sp = sentencepiece.SentencePieceProcessor(model_file=ruta)

    def cortar(self, texto):
        return self._sp.encode(texto, out_type=str) or ["\u2581"]

    def unir(self, piezas):
        return self._sp.decode(piezas).strip()


_ENTIDADES = (("&", "&amp;"), ("|", "&#124;"), ("<", "&lt;"), (">", "&gt;"), ("'", "&apos;"), ('"', "&quot;"),
              ("[", "&#91;"), ("]", "&#93;"))
_APOSTROFOS_EN = ("s", "t", "m", "re", "ll", "ve", "d", "S", "T", "M", "RE", "LL", "VE", "D")


class _CortadorBPE:
    """Los modelos de OPUS-MT que empaqueta Argos 1.9: el texto se separa como lo hace el tokenizador de Moses (signos aparte,
    comillas y apóstrofos como entidades, guiones como «@-@») y cada palabra se corta con las uniones BPE de `bpe.model`
    (formato de subword-nmt 0.2: las piezas que siguen llevan «@@»). A la salida se deshace todo eso."""

    def __init__(self, ruta, destino):
        self._rango = {}
        with open(ruta, encoding="utf-8") as f:
            for i, linea in enumerate(f):
                if i == 0 and linea.startswith("#version"):
                    continue
                partes = linea.rstrip("\n").split(" ")
                if len(partes) == 2 and tuple(partes) not in self._rango:
                    self._rango[tuple(partes)] = len(self._rango)
        self._cache = {}
        self._destino = destino

    # --- entrada
    def _moses(self, texto):
        t = " ".join(texto.split())
        t = re.sub(r"([^\w\s.',\-])", r" \1 ", t)                       # signos aparte (no punto, coma, apóstrofo, guion)
        t = re.sub(r"(\D),|,(\D)|,$", lambda m: (m.group(1) or "") + " , " + (m.group(2) or ""), t)
        t = re.sub(r"(\w)-(?=\w)", r"\1 @-@ ", t)
        t = re.sub(r"\.\.+", lambda m: " " + m.group(0) + " ", t)
        t = re.sub(r"(\S)\.(\s*)$", r"\1 .", t)                         # el punto final
        t = re.sub(r"(\w)'(\w)", r"\1 '\2", t)                          # it's -> it 's
        out = []
        for tok in t.split():
            for a, b in _ENTIDADES:                                     # el & primero: no se escapa dos veces
                tok = tok.replace(a, b)
            out.append(tok)
        return out

    def _bpe(self, palabra):
        if palabra in self._cache:
            return self._cache[palabra]
        if palabra == "@-@" or re.fullmatch(r"&[#\w]+;", palabra):
            return [palabra]                                            # están enteras en el vocabulario
        w = list(palabra[:-1]) + [palabra[-1] + "</w>"]
        while len(w) > 1:
            pares = [(self._rango.get((w[i], w[i + 1]), 1 << 30), i) for i in range(len(w) - 1)]
            r, _ = min(pares)
            if r == 1 << 30:
                break
            a, b = None, None
            for rr, i in pares:
                if rr == r:
                    a, b = w[i], w[i + 1]
                    break
            nuevo, i = [], 0
            while i < len(w):
                if i < len(w) - 1 and w[i] == a and w[i + 1] == b:
                    nuevo.append(a + b)
                    i += 2
                else:
                    nuevo.append(w[i])
                    i += 1
            w = nuevo
        w[-1] = w[-1][:-4] if w[-1].endswith("</w>") else w[-1]
        piezas = [x + "@@" for x in w[:-1]] + [w[-1]]
        piezas = [x for x in piezas if x not in ("", "@@")]
        self._cache[palabra] = piezas
        return piezas

    def cortar(self, texto):
        out = []
        for tok in self._moses(texto):
            out += self._bpe(tok)
        return out or ["."]

    # --- salida
    def unir(self, piezas):
        t = " ".join(piezas).replace("@@ ", "")
        if t.endswith("@@"):
            t = t[:-2]
        t = t.replace(" @-@ ", "-")
        toks = t.split()
        out = []
        abierta = False
        for tok in toks:
            for a, b in _ENTIDADES[1:] + _ENTIDADES[:1]:
                tok = tok.replace(b, a)
            pegar = False
            if re.fullmatch(r"[.,!?;:%)\]}»…]+", tok) or re.fullmatch(r"\.\.+", tok):
                pegar = True
            elif tok.startswith("'") and tok[1:] in _APOSTROFOS_EN or tok == "n't":
                pegar = True
            elif tok == '"':
                pegar = abierta
                abierta = not abierta
            if out and (pegar or re.fullmatch(r"[(\[{¿¡«]", out[-1]) or (out[-1] == '"' and abierta and not pegar)):
                out[-1] += tok
            else:
                out.append(tok)
        return " ".join(out).strip()


# ----------------------------------------------------------------- frases → oraciones → frases

def oraciones(frases):
    """Junta las frases seguidas que forman una oración. Devuelve listas de índices de `frases` (que vienen en orden)."""
    grupos, actual = [], []
    for i, f in enumerate(frases):
        if actual:
            ant = frases[actual[-1]]
            if (_FIN.search(ant["texto"].strip()) or f["inicio"] - ant["fin"] > PAUSA or len(actual) >= JUNTAR_MAX):
                grupos.append(actual)
                actual = []
        actual.append(i)
    if actual:
        grupos.append(actual)
    return grupos


def repartir(texto, largos):
    """Corta `texto` en len(largos) partes, en proporción a `largos` y sin cortar palabras. Si hay menos palabras que
    partes, las últimas quedan vacías (y después se juntan con la anterior)."""
    palabras = texto.split()
    n = len(largos)
    if n == 1:
        return [" ".join(palabras)]
    total = float(sum(max(1, x) for x in largos))
    letras = sum(len(w) + 1 for w in palabras) or 1
    partes, k, acum, hecho = [], 0, 0.0, 0
    for j in range(n):
        acum += max(1, largos[j])
        meta = letras * acum / total
        reserva = min(n - j - 1, max(0, len(palabras) - k - 1))     # una palabra para cada parte que sigue, si alcanzan
        fin = k
        while fin < len(palabras) - reserva and (hecho + len(palabras[fin]) / 2.0 < meta or fin == k):
            hecho += len(palabras[fin]) + 1
            fin += 1
        if j == n - 1:
            fin = len(palabras)
        partes.append(" ".join(palabras[k:fin]))
        k = fin
    return partes


def traducir_frases(frases, de, a, traductor=None, cancelar=None, al_avanzar=None):
    """frases = [{id, inicio, fin, texto}] en orden. Devuelve los cambios: [{id, texto}] para cada frase, y si una oración
    traducida tiene menos palabras que frases, las que sobran salen como {id, quitar: True} y la anterior trae su nuevo `fin`
    (mejor una frase más larga que una vacía o repetida)."""
    if not frases:
        return []
    tr = traductor or Traductor()
    grupos = oraciones(frases)
    juntas = [" ".join(frases[i]["texto"].strip() for i in g) for g in grupos]
    hechas = tr.traducir(juntas, de, a, cancelar, al_avanzar)
    out = []
    for g, t in zip(grupos, hechas):
        partes = repartir(t, [len(frases[i]["texto"].strip()) for i in g])
        if not any(partes):
            partes[0] = frases[g[0]]["texto"]          # el modelo no devolvió nada: queda como estaba
        ultimo = None
        for i, p in zip(g, partes):
            if p:
                ultimo = {"id": frases[i]["id"], "texto": p}
                out.append(ultimo)
            else:
                out.append({"id": frases[i]["id"], "quitar": True})
                if ultimo is not None:
                    ultimo["fin"] = frases[i]["fin"]
    return out
