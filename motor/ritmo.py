# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Buscar el ritmo de una música: dónde cae cada pulso y a cuántos pulsos por minuto va (BPM).

Sirve para cortar al compás: las marcas se dibujan en la línea de tiempo y el imán se pega a ellas.

Método (código propio, solo numpy):
  1. El audio del clip, en mono y a 11 kHz, se lee de FFmpeg de a pedazos (nunca entero en memoria).
  2. De cada instante se mide cuánto SUBE el sonido en 32 bandas de frecuencia (un bombo, un rasgueo, una nota que empieza):
     eso da una curva de «golpes» con 86 valores por segundo.
  3. El tempo sale de cada cuánto se repite esa curva (autocorrelación), prefiriendo lo que está cerca de 120 por minuto, y se
     sigue a lo largo del tema por si se acelera o se frena.
  4. Los pulsos se eligen todos juntos (programación dinámica, la idea de Ellis, «Beat Tracking by Dynamic Programming», 2007):
     la sucesión que cae sobre los golpes más fuertes manteniéndose pareja.
Un detector así se equivoca seguido de nivel: marca al doble o a la mitad de lo que una persona marcaría con el pie. Por eso el
proyecto tiene «Doble» y «Mitad», y las marcas se pueden corregir a mano (motor/proyecto.py).

No cambia nada del proyecto: devuelve las marcas en segundos de la FUENTE; guardarlas es Proyecto.ritmo_poner.
"""

from __future__ import annotations

import subprocess
from motor import popen as _popen          # atado a Moviola: si se cierra, se cierra

import numpy as np

from motor import exportar as _ex
from motor import proxy as _proxy
from motor import SOLO_ARCHIVOS            # FFmpeg solo abre archivos (nada de direcciones de internet)
from motor.proyecto import ritmo_bpm

_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

FRECUENCIA = 11025        # Hz a los que se escucha la música: alcanza para bombo, tambor, bajo y la mayor parte del platillo
VENTANA = 512             # muestras de cada medición (46 ms)
SALTO = 128               # muestras entre una medición y la siguiente (11,6 ms: 86 por segundo)
BANDAS = 32
GRAVES = 4                # las bandas de más abajo (hasta unos 200 Hz: el bombo y el bajo)...
PESO_GRAVES = 3.0         # ...cuentan esto: el pulso que marca el pie casi siempre lo llevan los graves, no lo que suena a contratiempo
POR_SEGUNDO = FRECUENCIA / SALTO
BPM = (55.0, 215.0)       # lo que se busca; fuera de eso, «Doble» o «Mitad»
BPM_CENTRO = 120.0        # hacia dónde se inclina la elección entre un nivel y su doble
OCTAVAS = 0.9             # cuánto se aleja de ese centro sin castigo fuerte
APRIETE = 100.0           # cuánto cuesta que un pulso no caiga donde le tocaba (más alto: más parejo y más sordo a los golpes)
SEGUNDOS_MAX = 20 * 60.0  # lo más largo que se analiza de una vez (unos 13 MB de mediciones)
SEGUNDOS_MIN = 5.0
ALREDEDOR = 2.0           # segundos que se escuchan antes y después del tramo del clip, si el archivo los tiene: lo que suena antes del
                          # primer pulso y después del último ayuda a ubicarlos (y el corte del clip no parece un golpe)
PULSOS_MIN = 8
FUERZA_MIN = 0.20         # qué tan periódica tiene que ser la curva de golpes para creerle (0 = ruido, 1 = un metrónomo)
PISO_GOLPES = 3.0         # si ni el 1 % más fuerte de la curva llega a esto, no hay golpes (un tono parejo, un zumbido): no se agranda la nada
ATRASO = 0.011            # segundos que la curva de golpes llega tarde respecto del golpe de verdad (lo mide prueba_ritmo)


class ErrorRitmo(ValueError):
    """Un audio al que no se le puede buscar el ritmo; el mensaje se le muestra a la persona."""


# ------------------------------------------------------------------ audio

def _leer(ruta, pista, ss, t, cancelar=None):
    """El audio en mono, de a pedazos de int16 a FRECUENCIA Hz. La muestra 0 es el segundo `ss` de ffmpeg: si el audio arranca
    más tarde se rellena con silencio (aresample first_pts=0), así el tiempo es exacto."""
    cmd = [_proxy._ffmpeg(), "-nostdin", "-hide_banner", "-v", "error", *SOLO_ARCHIVOS, "-ss", "%.6f" % max(0.0, ss), "-i", ruta,
           "-t", "%.6f" % t, "-map", "0:a:%d" % int(pista), "-vn", "-sn", "-dn",
           "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(FRECUENCIA), "-f", "s16le", "-"]
    proc = _popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=_SIN_VENTANA)
    resto = b""
    try:
        while True:
            if cancelar is not None and cancelar.is_set():
                raise _proxy.Cancelado()
            crudo = proc.stdout.read(1 << 18)
            if not crudo:
                break
            crudo = resto + crudo
            par = len(crudo) - len(crudo) % 2
            resto = crudo[par:]
            if par:
                yield np.frombuffer(crudo[:par], dtype="<i2")
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdout.close()


def _filtros():
    """BANDAS filtros triangulares parejos al oído (escala mel) sobre las VENTANA/2+1 frecuencias de cada medición."""
    mel = lambda f: 2595.0 * np.log10(1.0 + f / 700.0)
    hz = lambda m: 700.0 * (10.0 ** (m / 2595.0) - 1.0)
    bordes = hz(np.linspace(mel(30.0), mel(FRECUENCIA / 2.0), BANDAS + 2))
    frec = np.fft.rfftfreq(VENTANA, 1.0 / FRECUENCIA)
    f = np.zeros((BANDAS, len(frec)), np.float32)
    for b in range(BANDAS):
        izq, centro, der = bordes[b], bordes[b + 1], bordes[b + 2]
        sube = (frec - izq) / max(centro - izq, 1e-9)
        baja = (der - frec) / max(der - centro, 1e-9)
        f[b] = np.clip(np.minimum(sube, baja), 0.0, None)
        if not f[b].any():                                  # una banda más angosta que la separación entre frecuencias
            f[b, int(np.argmin(np.abs(frec - centro)))] = 1.0
    return f


def _bandas(pedazos):
    """La energía de cada banda en cada medición: matriz (mediciones, BANDAS), float32."""
    filtros = _filtros().T
    campana = np.hanning(VENTANA).astype(np.float32)
    # Antes de la primera muestra, silencio: así la primera medición termina SALTO muestras después del principio, como todas las
    # demás terminan SALTO después de la anterior, y un golpe en el segundo cero se ve igual que cualquier otro.
    cola = np.zeros(VENTANA - SALTO, np.float32)
    partes = []
    for pedazo in pedazos:
        x = np.concatenate([cola, pedazo.astype(np.float32) * (1.0 / 32768.0)])
        n = (len(x) - VENTANA) // SALTO + 1 if len(x) >= VENTANA else 0
        if n > 0:
            vistas = np.lib.stride_tricks.sliding_window_view(x, VENTANA)[::SALTO][:n]
            partes.append((np.abs(np.fft.rfft(vistas * campana, axis=1)).astype(np.float32)) @ filtros)
            cola = x[n * SALTO:]
        else:
            cola = x
    if not partes:
        return np.zeros((0, BANDAS), np.float32)
    return np.concatenate(partes)


def golpes(bandas):
    """La curva de golpes: cuánto sube el sonido en cada medición, sumado en todas las bandas, sin la parte que cambia despacio
    y con desvío 1. Vacía si no hay sonido; toda en cero si el sonido no tiene golpes."""
    if len(bandas) < 4:
        return np.zeros(0, np.float32)
    tope = float(np.percentile(bandas, 99.5))
    if tope <= 1e-7:
        return np.zeros(0, np.float32)
    nivel = np.log1p(bandas * (100.0 / tope))
    sube = np.clip(np.diff(nivel, axis=0, prepend=np.zeros((1, nivel.shape[1]), nivel.dtype)), 0.0, None)      # antes del principio no había nada
    curva = sube.sum(axis=1) + (PESO_GRAVES - 1.0) * sube[:, :GRAVES].sum(axis=1)
    if float(np.percentile(curva, 99)) < PISO_GOLPES:
        return np.zeros(len(curva), np.float32)
    ancho = int(round(POR_SEGUNDO)) | 1                     # un segundo: lo que cambia más despacio no es un golpe
    # (fuera de la curva, ceros: repetir el valor de la punta hacía que un golpe en el segundo cero se restara a sí mismo)
    lento = np.convolve(np.pad(curva, ancho // 2), np.ones(ancho, np.float32) / ancho, mode="valid")
    curva = np.clip(curva - lento, 0.0, None)
    desvio = float(curva.std())
    if desvio <= 1e-9:
        return np.zeros(0, np.float32)
    return (curva / desvio).astype(np.float32)


# ------------------------------------------------------------------ tempo

def _repeticion(x, hasta):
    """Cuánto se parece x a sí misma corrida 0..hasta lugares: la autocorrelación, sin el promedio (si no, una curva que nunca
    baja de cero se parece a sí misma en cualquier corrimiento) y sin sesgo; 1 en el corrimiento 0."""
    x = x - x.mean()
    n = len(x)
    largo = 1 << int(np.ceil(np.log2(max(2, 2 * n))))
    espectro = np.fft.rfft(x, largo)
    r = np.fft.irfft(espectro * np.conj(espectro), largo)[: hasta + 1]
    r = r / np.maximum(n - np.arange(hasta + 1), 1)
    return r / r[0] if r[0] > 0 else np.zeros(hasta + 1)


def _peso(pasos):
    """Cuánto se prefiere cada período (en mediciones): una campana en escala de octavas alrededor de BPM_CENTRO."""
    bpm = 60.0 * POR_SEGUNDO / np.maximum(pasos, 1e-9)
    return np.exp(-0.5 * (np.log2(bpm / BPM_CENTRO) / OCTAVAS) ** 2)


def tempo(curva):
    """(período en mediciones, fuerza de 0 a 1) del pulso de toda la curva. (0, 0) si no hay con qué."""
    lo = int(np.floor(60.0 * POR_SEGUNDO / BPM[1]))
    hi = int(np.ceil(60.0 * POR_SEGUNDO / BPM[0]))
    if len(curva) < 3 * hi:
        return 0.0, 0.0
    r = _repeticion(curva, 2 * hi + 2)
    pasos = np.arange(lo, hi + 1)
    dobles = 0.5 * r[2 * pasos] + 0.25 * (r[2 * pasos - 1] + r[2 * pasos + 1])       # un pulso de verdad también se repite al doble
    # ...y casi siempre a la mitad (las corcheas). Sin esto, una música de corcheas parejas se puede marcar cada tres, que no se
    # arregla con «Doble» ni «Mitad»; con esto el error que queda es de nivel (la mitad de rápido), que sí se arregla.
    mitades = np.interp(pasos / 2.0, np.arange(len(r)), r)
    puntaje = _peso(pasos) * (r[pasos] + 0.5 * dobles + 0.25 * np.clip(mitades, 0.0, None))
    k = int(np.argmax(puntaje))
    paso = float(pasos[k])
    if 0 < k < len(pasos) - 1:                              # el máximo entre dos mediciones (parábola por los tres puntos)
        a, b, c = r[pasos[k] - 1], r[pasos[k]], r[pasos[k] + 1]
        if (a - 2 * b + c) < 0:
            paso += float(np.clip(0.5 * (a - c) / (a - 2 * b + c), -0.5, 0.5))
    return paso, float(max(0.0, r[pasos[k]]))


def tempo_local(curva, paso, fuerza):
    """(el período en cada medición, la fuerza del pulso), siguiendo al tema si se acelera o se frena hasta un 20 % alrededor de
    `paso`. Se mira de a ventanas de 8 segundos cada segundo y se elige el camino más parejo (el que menos salta de una ventana
    a la siguiente). La fuerza es la del pulso dentro de cada ventana (la mediana): un tema que cambia de tempo se parece poco a
    sí mismo de punta a punta, pero mucho de a tramos."""
    n = len(curva)
    ancho, avance = int(8 * POR_SEGUNDO), int(POR_SEGUNDO)
    lo, hi = max(2, int(np.floor(paso * 0.8))), int(np.ceil(paso * 1.25))
    if n < ancho + avance or hi - lo < 2:
        return np.full(n, paso, np.float32), fuerza
    candidatos = np.arange(lo, hi + 1)
    inicios = np.arange(0, n - ancho + 1, avance)
    parecido = np.zeros((len(inicios), len(candidatos)), np.float32)
    for w, i in enumerate(inicios):
        r = _repeticion(curva[i:i + ancho], hi + 1)
        parecido[w] = r[candidatos]
    # camino: quedarse en el mismo período no cuesta; cambiar cuesta según cuánto (en escala logarítmica)
    salto = np.log(candidatos[:, None] / candidatos[None, :]) ** 2
    costo = 40.0 * salto
    cerca_del_global = -4.0 * np.log(candidatos / paso) ** 2
    acum = parecido[0] + cerca_del_global
    atras = np.zeros((len(inicios), len(candidatos)), np.int32)
    for w in range(1, len(inicios)):
        total = acum[None, :] - costo
        atras[w] = np.argmax(total, axis=1)
        acum = parecido[w] + cerca_del_global + total[np.arange(len(candidatos)), atras[w]]
    k = int(np.argmax(acum))
    elegido = np.zeros(len(inicios), np.float32)
    fuerzas = np.zeros(len(inicios), np.float32)
    for w in range(len(inicios) - 1, -1, -1):
        elegido[w] = candidatos[k]
        fuerzas[w] = parecido[w][k]
        k = int(atras[w][k])
    centros = inicios + ancho / 2.0
    return np.interp(np.arange(n), centros, elegido).astype(np.float32), float(max(0.0, np.median(fuerzas)))


# ------------------------------------------------------------------ pulsos

def _suave(curva, paso):
    """La curva de golpes ensanchada un poco (una campana de 1/32 del período): un golpe vale también para los vecinos."""
    sigma = max(0.5, paso / 32.0)
    medio = int(np.ceil(3 * sigma))
    campana = np.exp(-0.5 * (np.arange(-medio, medio + 1) / sigma) ** 2)
    return np.convolve(curva, campana / campana.sum(), mode="same").astype(np.float32)


def pulsos(curva, periodos):
    """Las mediciones donde cae cada pulso: la sucesión que suma más golpes sin dejar de ser pareja (cada pulso a un período del
    anterior, con un castigo que crece con el cuadrado del logaritmo de la diferencia)."""
    n = len(curva)
    if n == 0:
        return np.zeros(0, np.int64)
    local = _suave(curva, float(np.median(periodos)))
    acum = np.zeros(n, np.float64)
    atras = np.full(n, -1, np.int64)
    castigos = {}
    arranque = 0.01 * float(local.max())
    primero = True
    for i in range(n):
        clave = int(round(float(periodos[i]) * 4))
        hecho = castigos.get(clave)
        if hecho is None:
            p = clave / 4.0
            ventana = np.arange(int(round(-2 * p)), -int(round(p / 2)) + 1)
            hecho = castigos[clave] = (ventana, -APRIETE * np.log(-ventana / p) ** 2)
        ventana, castigo = hecho
        desde = i + ventana[0]
        if desde >= 0:
            candidatos = castigo + acum[desde:desde + len(ventana)]
        else:
            candidatos = castigo.copy()
            fuera = min(-desde, len(ventana))
            candidatos[fuera:] += acum[0:len(ventana) - fuera]
        mejor = int(np.argmax(candidatos))
        acum[i] = local[i] + candidatos[mejor]
        if primero and local[i] < arranque:
            atras[i] = -1
        else:
            atras[i] = i + ventana[mejor]
            primero = False
    # el último pulso: el último máximo local del puntaje que no quedó muy por debajo de los demás
    picos = np.flatnonzero((acum[1:-1] > acum[:-2]) & (acum[1:-1] >= acum[2:])) + 1
    if len(picos) == 0:
        return np.zeros(0, np.int64)
    buenos = picos[acum[picos] > 0.5 * np.median(acum[picos])]
    i = int(buenos[-1] if len(buenos) else picos[-1])
    lista = []
    while i >= 0:
        lista.append(i)
        i = int(atras[i])
    lista = np.array(lista[::-1], np.int64)
    # sin los del principio y del final que caen donde todavía (o ya) no hay música
    if len(lista) >= 5:
        fuerza = np.convolve(local[lista], np.hanning(5), mode="same")
        piso = 0.5 * float(np.sqrt(np.mean(fuerza ** 2)))
        vivos = np.flatnonzero(fuerza > piso)
        if len(vivos):
            lista = lista[vivos[0]:vivos[-1] + 1]
    return lista


def _afinar(curva, lugares):
    """Cada pulso corrido al golpe que tiene al lado (hasta 2 mediciones), con fracción de medición (parábola por tres puntos).
    Donde no hay un golpe claro queda donde estaba."""
    n = len(curva)
    finos = lugares.astype(np.float64)
    piso = 0.5 * float(np.sqrt(np.mean(curva ** 2))) if n else 0.0
    for k, i in enumerate(lugares):
        a, b = max(1, i - 2), min(n - 2, i + 2)
        if b < a:
            continue
        j = a + int(np.argmax(curva[a:b + 1]))
        if curva[j] < piso or curva[j] < curva[j - 1] or curva[j] < curva[j + 1]:
            continue
        izq, centro, der = float(curva[j - 1]), float(curva[j]), float(curva[j + 1])
        curvatura = izq - 2 * centro + der
        finos[k] = j + (float(np.clip(0.5 * (izq - der) / curvatura, -0.5, 0.5)) if curvatura < 0 else 0.0)
    return finos


def de_la_curva(curva):
    """Todo el análisis sobre una curva de golpes ya medida: {"bpm", "segundos": [instante de cada pulso], "fuerza"}.
    Lanza ErrorRitmo si no hay un pulso claro."""
    paso, fuerza = tempo(curva)
    if paso <= 0:
        raise ErrorRitmo("No encontré un ritmo claro en ese audio. Anda mejor con música que tenga el pulso marcado.")
    periodos, fuerza = tempo_local(curva, paso, fuerza)
    if fuerza < FUERZA_MIN:
        raise ErrorRitmo("No encontré un ritmo claro en ese audio. Anda mejor con música que tenga el pulso marcado.")
    # Un cuarto de segundo de nada antes del principio: un golpe en el segundo cero queda con lugar a los dos lados, como los
    # demás (pegado al borde, la curva ensanchada le daba la mitad del valor y ese primer pulso se perdía).
    relleno = int(round(POR_SEGUNDO / 4))
    curva = np.concatenate([np.zeros(relleno, np.float32), curva])
    periodos = np.concatenate([np.full(relleno, periodos[0], np.float32), periodos])
    lugares = pulsos(curva, periodos)
    if len(lugares) < PULSOS_MIN:
        raise ErrorRitmo("No encontré un ritmo claro en ese audio. Anda mejor con música que tenga el pulso marcado.")
    # la medición k termina (k + 1) * SALTO muestras después del principio: lo que sube en ella entró en su último tramo
    segundos = (_afinar(curva, lugares) - relleno) * (SALTO / FRECUENCIA) + (SALTO / 2.0) / FRECUENCIA - ATRASO
    segundos = [round(float(s), 4) for s in np.clip(segundos[segundos > -0.03], 0.0, None)]
    return {"bpm": ritmo_bpm(segundos), "segundos": segundos, "fuerza": round(fuerza, 3)}


# ---------------------------------------------------------------- publico

def analizar(p, cid, cancelar=None):
    """El ritmo del audio del clip `cid`, en el tramo de la fuente que el clip usa.
    Devuelve {"fuente", "desde", "hasta", "bpm", "marcas": [segundos de la FUENTE, crecientes], "fuerza"}.
    Lanza ErrorRitmo si el clip no sirve (sin sonido, muy corto, muy largo) o si no se encuentra un pulso claro."""
    pista, c = p.clip(cid)
    f = p.fuentes[c["fuente"]]
    if pista["tipo"] != "audio" or f.get("tipo") == "imagen":
        raise ErrorRitmo("Elegí un clip con sonido: la música, o el audio de un video.")
    desde, hasta = float(c["desde"]), float(c["hasta"])
    if hasta - desde < SEGUNDOS_MIN:
        raise ErrorRitmo("Ese clip es muy corto para buscarle el ritmo: hacen falta al menos %d segundos." % SEGUNDOS_MIN)
    if hasta - desde > SEGUNDOS_MAX:
        raise ErrorRitmo("Ese clip es muy largo para buscarle el ritmo de una vez (el máximo son %d minutos). Dividilo y probá con una parte."
                         % (SEGUNDOS_MAX // 60))
    corrido = _ex.desfase_de_fuente(f, _proxy.sondear(f["ruta"]))
    antes = min(ALREDEDOR, desde)
    despues = min(ALREDEDOR, max(0.0, float(f.get("duracion") or hasta) - hasta))
    bandas = _bandas(_leer(f["ruta"], c.get("pista_audio") or 0, desde - antes + corrido, hasta - desde + antes + despues, cancelar))
    curva = golpes(bandas)
    del bandas
    if len(curva) < SEGUNDOS_MIN * POR_SEGUNDO * 0.8:
        raise ErrorRitmo("Ese clip no tiene sonido para buscarle el ritmo.")
    r = de_la_curva(curva)
    marcas = [round(desde - antes + s, 4) for s in r["segundos"] if desde - 1e-3 <= desde - antes + s <= hasta + 1e-3]
    if len(marcas) < PULSOS_MIN:
        raise ErrorRitmo("No encontré un ritmo claro en ese audio. Anda mejor con música que tenga el pulso marcado.")
    return {"fuente": c["fuente"], "desde": round(desde, 4), "hasta": round(hasta, 4), "bpm": r["bpm"], "marcas": marcas,
            "fuerza": r["fuerza"]}
