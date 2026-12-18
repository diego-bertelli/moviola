# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""El zoom real de la onda: motor.audio.picos_rango (los picos de un tramo, con la frecuencia que haga falta).

Arma un audio de 10 s con tres tramos de volumen conocido (0-3 s: 0,1; 3-6 s: 0,8; 6-10 s: 0,3) y comprueba que cada tramo pedido
devuelve su volumen, que un acercamiento muestra la forma de la onda (cosa que con 8 kHz no se ve), que lo que cae pasado el final se
recorta, y que se rechazan los pedidos mal hechos.

Uso:  python -I pruebas/prueba_picos_rango.py
"""

import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

TMP = tempfile.mkdtemp(prefix="prueba-picos-rango-")
for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
    os.environ[k] = TMP

import prueba_exportar as ex  # noqa: E402
from motor import audio  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def cerca(a, b, tol=0.06):
    return abs(a - b) <= tol


def alto(res):
    return max(p[1] for p in res["picos"])


def main():
    wav = os.path.join(TMP, "tres.wav")
    # 440 Hz con el volumen cambiando por tramos (sine sale a 0,125 de amplitud: el primer volume=8 la lleva a 1)
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=440:r=44100:d=10", "-af",
              "volume=8,volume='if(lt(t,3),0.1,if(lt(t,6),0.8,0.3))':eval=frame", "-ar", "44100", wav)

    ok(audio.frecuencia_para(1.0, 1000) == 8000, "un segundo en 1000 columnas se decodifica a 8 kHz", str(audio.frecuencia_para(1.0, 1000)))
    ok(audio.frecuencia_para(0.01, 400) == 48000, "un acercamiento fuerte sube a 48 kHz (el tope)")
    ok(audio.frecuencia_para(7200, 2000) == audio.FRECUENCIA_MIN, "dos horas en 2000 columnas bajan al piso (no decodifica de más)")

    a = audio.picos_rango(os.path.join(TMP, "tres.wav"), 0.5, 2.5, 200)
    ok(len(a["picos"]) == 200 and cerca(alto(a), 0.1), "el primer tramo (0,5-2,5 s) tiene 200 columnas y volumen 0,1", "%d, %.2f" % (len(a["picos"]), alto(a)))
    b = audio.picos_rango(os.path.join(TMP, "tres.wav"), 3.5, 5.5, 200)
    ok(cerca(alto(b), 0.8), "el segundo tramo (3,5-5,5 s) tiene volumen 0,8", "%.2f" % alto(b))
    c = audio.picos_rango(os.path.join(TMP, "tres.wav"), 6.5, 9.5, 300)
    ok(cerca(alto(c), 0.3), "el tercero (6,5-9,5 s) tiene volumen 0,3", "%.2f" % alto(c))
    # un tramo que cruza un cambio: la primera mitad baja, la segunda alta
    d = audio.picos_rango(os.path.join(TMP, "tres.wav"), 2.0, 4.0, 100)
    mitad = len(d["picos"]) // 2
    ok(max(p[1] for p in d["picos"][:mitad - 3]) < 0.2 and max(p[1] for p in d["picos"][mitad + 3:]) > 0.7,
       "un tramo que cruza el cambio de volumen lo muestra en su lugar (a 1 s, a mitad)")

    # el acercamiento: 440 Hz son 2,3 ms por ciclo; en 10 ms hay 4 ciclos y 400 columnas deben seguir la onda (suben y bajan)
    z = audio.picos_rango(os.path.join(TMP, "tres.wav"), 4.0, 4.01, 400)
    maximos = [p[1] for p in z["picos"]]
    cambios = sum(1 for i in range(1, len(maximos)) if (maximos[i] - maximos[i - 1]) * (maximos[i - 1] - maximos[max(i - 2, 0)]) < 0)
    ok(z["frecuencia"] == 48000 and min(maximos) < 0.3 * max(maximos) and cambios >= 6,
       "a 10 ms se ve la forma de la onda (sube y baja), no un bloque", "frecuencia %d, mínimo %.2f, máximo %.2f, cambios %d" % (z["frecuencia"], min(maximos), max(maximos), cambios))

    # pasado el final
    e = audio.picos_rango(os.path.join(TMP, "tres.wav"), 9.0, 12.0, 300)
    ok(0 < len(e["picos"]) < 300 and cerca(e["hasta"], 10.0, 0.1), "un tramo que pasa del final se recorta al archivo", "%d columnas, hasta %.2f" % (len(e["picos"]), e["hasta"]))
    f = audio.picos_rango(os.path.join(TMP, "tres.wav"), 20.0, 21.0, 100)
    ok(f["picos"] == [], "uno que cae todo pasado el final no devuelve columnas")
    g = audio.picos_rango(os.path.join(TMP, "tres.wav"), -3.0, 1.0, 100)
    ok(g["desde"] == 0.0 and len(g["picos"]) > 0, "uno que empieza antes de cero arranca en cero")

    # el pico exacto de un tramo (lo que usa «Normalizar»): 0,1 son -20 dB, 0,8 son -1,94 dB, 0,3 son -10,46 dB
    p1, p2, p3 = (audio.pico_de_tramo(os.path.join(TMP, "tres.wav"), a_, b_) for a_, b_ in ((0.2, 2.8), (3.2, 5.8), (6.2, 9.8)))
    ok(abs(p1 + 20.0) < 0.6 and abs(p2 + 1.94) < 0.6 and abs(p3 + 10.46) < 0.6, "pico_de_tramo mide cada tramo en dB (0,1 / 0,8 / 0,3)", "%s / %s / %s" % (p1, p2, p3))
    ok(audio.pico_de_tramo(os.path.join(TMP, "tres.wav"), 30.0, 31.0) is None, "y un tramo pasado el final no tiene pico")
    try:
        audio.pico_de_tramo(os.path.join(TMP, "tres.wav"), 5.0, 2.0)
        al_reves = False
    except ValueError:
        al_reves = True
    ok(al_reves, "un tramo al revés se rechaza")

    # lo que se rechaza
    def falla(*args):
        try:
            audio.picos_rango(*args)
        except (ValueError, FileNotFoundError):
            return True
        return False

    w = os.path.join(TMP, "tres.wav")
    ok(falla(w, 5, 5, 100), "un tramo vacío se rechaza")
    ok(falla(w, 6, 5, 100), "un tramo al revés se rechaza")
    ok(falla(w, 0, 10, 0), "cero columnas se rechaza")
    ok(falla(w, 0, 10, 10 ** 6), "demasiadas columnas se rechaza")
    ok(falla(w, 0, 10, True), "un booleano no vale como columnas")
    ok(falla(w, "0", 10, 100), "un texto no vale como tiempo")
    ok(falla(w, 0, float("nan"), 100), "NaN se rechaza")
    ok(falla(w, 0, float("inf"), 100), "infinito se rechaza")
    ok(falla(w, 0, 7 * 3600, 100), "un tramo de más de 6 horas se rechaza")
    ok(falla(os.path.join(TMP, "no_existe.wav"), 0, 1, 100), "un archivo que no existe se rechaza")

    # estéreo: el canal izquierdo fuerte y el derecho flojo se leen por separado
    es = os.path.join(TMP, "estereo.wav")
    ex.ffmpeg("-f", "lavfi", "-i", "sine=f=220:r=44100:d=4", "-f", "lavfi", "-i", "sine=f=440:r=44100:d=4", "-filter_complex",
              "[0]volume=8[a];[1]volume=2[b];[a][b]amerge=inputs=2", "-ar", "44100", es)
    r = audio.picos_rango(es, 0, 4, 100, 2)
    ok(len(r.get("canales", [])) == 2 and all(len(c) == 100 for c in r["canales"]), "con canales=2 trae izquierdo y derecho, 100 columnas cada uno")
    izq = max(p[1] for p in r["canales"][0])
    der = max(p[1] for p in r["canales"][1])
    ok(izq > 0.9 and 0.2 < der < 0.3, "el izquierdo llega a ~1 y el derecho a ~0,25", "%.2f %.2f" % (izq, der))
    ok(max(p[1] for p in r["picos"]) > 0.9 and len(r["picos"]) == 100, "y «picos» sigue siendo la mezcla (el más alto de los dos)")
    ok("canales" not in audio.picos_rango(es, 0, 4, 100), "sin pedirlo, la respuesta es la de siempre (sin canales)")
    ok(falla(es, 0, 4, 100, 3), "tres canales se rechaza")
    r = audio.picos_rango(es, 3.0, 9.0, 100, 2)
    ok(len(r["canales"][0]) == len(r["canales"][1]) and 0 < len(r["canales"][0]) < 100, "pasado el final, los dos canales se recortan igual", str(len(r["canales"][0])))
    mo = audio.picos_rango(w, 0, 2, 50, 2)
    ok(len(mo["canales"]) == 2 and mo["canales"][0] == mo["canales"][1], "un audio mono pedido en estéreo repite el mismo canal")

    # una carpeta con coincidencia con picos(): el reparto de todo el archivo sigue igual
    todo = audio.picos(w, 2000)
    ok(len(todo["picos"]) == 2000, "picos() sigue repartiendo todo el archivo en 2000 tramos")


try:
    main()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

if fallos:
    print("\nFALLARON %d: %s" % (len(fallos), "; ".join(fallos)))
    sys.exit(1)
print("\nTODO BIEN")
