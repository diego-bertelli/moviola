# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Fase 2 (audio): los efectos de audio, detectar y cortar silencios, y medir el volumen.

Uso:  python -I pruebas/prueba_audio.py

Todo se comprueba MIDIENDO el archivo que sale (nivel, frecuencia, picos, duracion), con sonidos de
laboratorio: tonos de frecuencia conocida, ruido, silencios en lugares conocidos.
"""

import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
os.chdir(RAIZ)

import prueba_exportar as ex  # noqa: E402
from motor import efectos, silencios  # noqa: E402
from motor.proyecto import Proyecto, ErrorEdicion  # noqa: E402

TMP = ex.TMP
ok = ex.ok


def audio(nombre, expresion, dur):
    """Un wav mono de 48 kHz hecho con una expresion de ffmpeg (t es el tiempo)."""
    ruta = os.path.join(TMP, nombre)
    ex.ffmpeg("-f", "lavfi", "-i", "aevalsrc='%s':s=48000:d=%s:c=mono" % (expresion, dur), "-c:a", "pcm_s16le", ruta)
    return ruta


def ruido(nombre, nivel, dur):
    ruta = os.path.join(TMP, nombre)
    ex.ffmpeg("-f", "lavfi", "-i", "anoisesrc=a=%s:c=white:r=48000:d=%s" % (nivel, dur), "-ac", "1", "-c:a", "pcm_s16le", ruta)
    return ruta


def proyecto_de_audio(ruta):
    import av
    c = av.open(ruta)
    dur = float(c.duration) / av.time_base
    c.close()
    p = Proyecto()
    fid = p.agregar_fuente(ruta, "audio", dur, None, 1)
    p.nuevo_desde_fuente(fid)
    return p


def exportado(p, nombre, formato="wav"):
    r = ex.exportar_a(p, nombre, formato=formato)
    return ex.muestras(r["archivo"]), r


def pico(m, t0, t1, sr=48000):
    t = m[int(t0 * sr):int(t1 * sr)]
    return max((abs(x) for x in t), default=0) / 32768.0


def con_efecto(ruta, tipo, params=None):
    """Un proyecto de ese audio con un efecto en su clip de audio; devuelve (proyecto, id del clip)."""
    p = proyecto_de_audio(ruta)
    cid = p.pista("A1")["clips"][0]["id"]
    p.agregar_efecto(cid, tipo, params or {})
    return p, cid


def main():
    # ------------------------------------------------------------------ 1. el catalogo
    print("=== 1. el catalogo de efectos de audio ===")
    cat = efectos.catalogo()
    nuevos = ["pasa_bajos", "graves_agudos", "quitar_ruido", "quitar_clics", "nivelar_voz", "compresor", "puerta", "limitador", "eco", "reverb", "tono", "invertir_audio"]
    ok(all(n in cat and cat[n]["categoria"] == "audio" for n in nuevos), "los 11 efectos nuevos estan y son de audio")
    ok(all(efectos.limpiar_params(t, {}) == efectos.defectos(t) for t in cat), "todos aceptan sus valores por defecto")
    ok(efectos.filtro_audio("pasa_altos", efectos.defectos("pasa_altos")) == "highpass=f=80",
       "un efecto con sus valores por defecto SI actua (Quitar graves en 80 Hz no es 'neutro')")
    ok(efectos.filtro_audio("graves_agudos", efectos.defectos("graves_agudos")) is None and efectos.filtro_audio("tono", efectos.defectos("tono")) is None,
       "los que en su valor inicial no hacen nada (graves y agudos en 0, tono en 0) no entran al grafo")
    ok(efectos.filtro_audio("graves_agudos", {"graves": 6.0, "agudos": 0.0}) == "bass=g=6.00", "graves y agudos arma solo lo que cambia")
    for t, malo in (("compresor", {"razon": 99}), ("tono", {"semitonos": 13}), ("quitar_ruido", {"reduccion": 0}), ("eco", {"nivel": 1.5}), ("reverb", {"duracion": 60})):
        try:
            efectos.limpiar_params(t, malo)
            ok(False, "fuera de rango en %s se rechaza" % t)
        except efectos.ErrorEfecto as e:
            ok("va de" in str(e), "fuera de rango en %s: mensaje con el rango" % t, str(e))

    # ------------------------------------------------------------------ 2. efectos medidos en el archivo exportado
    print("=== 2. cada efecto, medido en el audio que sale ===")
    tono3k = audio("t3k.wav", "0.5*sin(2*PI*3000*t)", 5)
    base = ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(tono3k), "a_base3k", formato="wav")["archivo"]), 1, 4)
    p, _ = con_efecto(tono3k, "pasa_bajos", {"frecuencia": 1000})
    m, r = exportado(p, "a_pasa_bajos")
    ok(ex.rms(m, 1, 4) < 0.15 * base, "Quitar agudos (1000 Hz): un tono de 3000 Hz casi desaparece", f"{ex.rms(m, 1, 4):.4f} vs {base:.4f}")
    ok(abs(r["duracion"] - 5.0) < 0.03, "y la duracion es exacta", r["duracion"])

    tono100 = audio("t100.wav", "0.2*sin(2*PI*100*t)", 5)
    b100 = ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(tono100), "a_base100", formato="wav")["archivo"]), 1, 4)
    p, _ = con_efecto(tono100, "graves_agudos", {"graves": 12.0})
    m, _ = exportado(p, "a_graves")
    ok(ex.rms(m, 1, 4) > 1.7 * b100, "Graves +12 dB: un tono de 100 Hz suena bastante mas fuerte", f"{ex.rms(m, 1, 4):.4f} vs {b100:.4f}")
    tono6k = audio("t6k.wav", "0.4*sin(2*PI*6000*t)", 5)
    b6k = ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(tono6k), "a_base6k", formato="wav")["archivo"]), 1, 4)
    p, _ = con_efecto(tono6k, "graves_agudos", {"agudos": -12.0})
    m, _ = exportado(p, "a_agudos")
    ok(ex.rms(m, 1, 4) < 0.5 * b6k, "Agudos -12 dB: un tono de 6000 Hz suena bastante mas bajo", f"{ex.rms(m, 1, 4):.4f} vs {b6k:.4f}")

    rui = ruido("ruido.wav", 0.1, 6)
    b = ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(rui), "a_base_ruido", formato="wav")["archivo"]), 2, 5)
    p, _ = con_efecto(rui, "quitar_ruido", {"reduccion": 30, "piso": -30})
    m, r = exportado(p, "a_quitar_ruido")
    ok(ex.rms(m, 2, 5) < 0.6 * b, "Quitar ruido: un ruido parejo baja de nivel", f"{ex.rms(m, 2, 5):.4f} vs {b:.4f}")
    ok(abs(r["duracion"] - 6.0) < 0.03, "y la duracion es exacta", r["duracion"])

    # fuerte y suave: 0,8 durante 3 s, 0,05 durante 3 s
    fs = audio("fuerte_suave.wav", "sin(2*PI*440*t)*if(lt(t,3),0.8,0.05)", 6)
    bm = ex.muestras(ex.exportar_a(proyecto_de_audio(fs), "a_base_fs", formato="wav")["archivo"])
    p, _ = con_efecto(fs, "compresor", {"umbral": -30, "razon": 10.0, "ganancia": 12})
    m, _ = exportado(p, "a_compresor")
    antes = ex.rms(bm, 0.5, 2.5) / ex.rms(bm, 3.5, 5.5)
    despues = ex.rms(m, 0.5, 2.5) / ex.rms(m, 3.5, 5.5)
    ok(despues < 0.6 * antes, "Compresor: la diferencia entre lo fuerte y lo suave se achica", f"de {antes:.1f}x a {despues:.1f}x")
    p, _ = con_efecto(fs, "nivelar_voz", {"fuerza": 20})
    m, _ = exportado(p, "a_nivelar")
    ok(ex.rms(m, 3.5, 5.5) > 2.0 * ex.rms(bm, 3.5, 5.5), "Nivelar la voz: lo suave sube", f"{ex.rms(m, 3.5, 5.5):.4f} vs {ex.rms(bm, 3.5, 5.5):.4f}")

    flojo = audio("flojo.wav", "0.01*sin(2*PI*440*t)", 5)
    fuerte = audio("fuerte.wav", "0.8*sin(2*PI*440*t)", 5)
    p, _ = con_efecto(flojo, "puerta", {"umbral": -30})
    m, _ = exportado(p, "a_puerta")
    ok(ex.rms(m, 1, 4) < 0.1 * ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(flojo), "a_base_flojo", formato="wav")["archivo"]), 1, 4),
       "Puerta de ruido: lo que esta por debajo del umbral se silencia")
    p, _ = con_efecto(fuerte, "puerta", {"umbral": -30})
    m, _ = exportado(p, "a_puerta_fuerte")
    ok(ex.rms(m, 1, 4) > 0.85 * ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(fuerte), "a_base_fuerte", formato="wav")["archivo"]), 1, 4), "y lo que esta por encima pasa", f"{ex.rms(m, 1, 4):.3f}")

    p, _ = con_efecto(fuerte, "limitador", {"tope": -12})
    m, _ = exportado(p, "a_limitador")
    ok(0.2 < pico(m, 1, 4) < 0.27, "Limitador (-12 dB = 0,25): el pico no pasa del tope ni se apaga", f"pico {pico(m, 1, 4):.3f}")

    # un pulso en el segundo 1: con eco de 300 ms aparece otro a los 1,3 s
    pulso = audio("pulso.wav", "0.8*sin(2*PI*600*t)*between(t,1,1.1)", 3)
    m0 = ex.muestras(ex.exportar_a(proyecto_de_audio(pulso), "a_base_pulso", formato="wav")["archivo"])
    p, _ = con_efecto(pulso, "eco", {"retardo": 300, "nivel": 0.6})
    m, r = exportado(p, "a_eco")
    ok(pico(m0, 1.32, 1.4) < 0.01 and pico(m, 1.32, 1.4) > 0.2, "Eco: aparece una repeticion 300 ms despues", f"sin {pico(m0, 1.32, 1.4):.3f}, con {pico(m, 1.32, 1.4):.3f}")
    ok(abs(r["duracion"] - 3.0) < 0.03, "y el eco no alarga el clip (termina con el)", r["duracion"])

    # -------------------- reverb: una cola que se apaga, más larga cuanto más dura, ancha, y sin cambiar la fuerza del sonido
    golpe = audio("golpe.wav", "0.8*sin(2*PI*600*t)*between(t,1,1.05)", 6)
    p, _ = con_efecto(golpe, "reverb", {"cantidad": 100, "duracion": 3.0, "brillo": 50})
    m, r = exportado(p, "a_reverb")
    m2, _ = exportado(p, "a_reverb_2")
    r1, r2, r3 = ex.rms(m, 1.1, 1.4), ex.rms(m, 2.0, 2.3), ex.rms(m, 3.2, 3.5)
    ok(r1 > 0.005 and r1 > 3 * r2 > 9 * r3, "Reverberación: después del golpe queda una cola que se va apagando", f"{r1:.4f} {r2:.4f} {r3:.5f}")
    ok(ex.rms(m, 0, 0.95) < 1e-4 and ex.rms(m, 4.4, 6) < 1e-4, "antes del golpe no hay nada, y después de lo que dura tampoco")
    ok(list(m) == list(m2) and abs(r["duracion"] - 6.0) < 0.03, "exportar dos veces da lo mismo, y no alarga el clip", r["duracion"])
    p, _ = con_efecto(golpe, "reverb", {"cantidad": 100, "duracion": 0.5, "brillo": 50})
    m, _ = exportado(p, "a_reverb_corta")
    ok(ex.rms(m, 2.0, 2.3) < 0.02 * r2, "con 0,5 s la cola del segundo 2 ya no está", f"{ex.rms(m, 2.0, 2.3):.6f} contra {r2:.4f}")
    ok(efectos.filtro_audio("reverb", {"cantidad": 0, "duracion": 2.0, "brillo": 50}) is None, "con cantidad 0 no cambia nada")
    soplo = ruido("soplo.wav", 0.1, 6)
    seco = ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(soplo), "a_base_soplo", formato="wav")["archivo"]), 3, 5)
    for cuanto in (30, 100):
        p, _ = con_efecto(soplo, "reverb", {"cantidad": cuanto, "duracion": 1.8, "brillo": 100})
        m, _ = exportado(p, "a_reverb_soplo%d" % cuanto)
        ok(0.6 < ex.rms(m, 3, 5) / seco < 1.4, "con cantidad %d el volumen queda parecido" % cuanto, f"{ex.rms(m, 3, 5) / seco:.2f} del original")
    p, cid = con_efecto(golpe, "reverb", {"cantidad": 50, "duracion": 1.0, "brillo": 50})
    p.agregar_efecto(cid, "reverb", {"cantidad": 50, "duracion": 2.0, "brillo": 20})
    p.dividir(3.0)
    m, r = exportado(p, "a_reverb_varias")
    ok(ex.rms(m, 1.2, 1.5) > 0.002 and abs(r["duracion"] - 6.0) < 0.03, "dos reverberaciones en el mismo clip, y el clip cortado: las conexiones de adentro no se mezclan")

    a440 = audio("a440.wav", "0.5*sin(2*PI*440*t)", 5)
    p, _ = con_efecto(a440, "tono", {"semitonos": 12.0})
    m, r = exportado(p, "a_tono")
    f = ex.frecuencia(m, 1.5, 3.5)
    ok(abs(f - 880) < 40, "Cambiar el tono +12 semitonos: 440 Hz pasa a ~880 Hz", f"{f:.0f} Hz")
    ok(abs(r["duracion"] - 5.0) < 0.03, "sin cambiar la duracion", r["duracion"])

    # -------------------- ecualizador: cada banda toca su zona y no las otras
    medio = audio("t1k.wav", "0.2*sin(2*PI*1000*t)", 5)
    b1k = ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(medio), "a_base1k", formato="wav")["archivo"]), 1, 4)
    for params, minimo, maximo, que in (({"b1000": 12.0}, 2.5, 5.0, "subir 1 kHz"), ({"b1000": -12.0}, 0.15, 0.4, "bajar 1 kHz"), ({"b60": 12.0}, 0.9, 1.1, "subir 60 Hz")):
        p, _ = con_efecto(medio, "ecualizador", params)
        m, r = exportado(p, "a_eq_" + que.replace(" ", "_"))
        ok(minimo < ex.rms(m, 1, 4) / b1k < maximo and abs(r["duracion"] - 5.0) < 0.03, "Ecualizador, %s: un tono de 1000 Hz" % que, f"{ex.rms(m, 1, 4) / b1k:.2f} veces")
    ok(efectos.filtro_audio("ecualizador", efectos.defectos("ecualizador")) is None, "ecualizador con todo en 0 no cambia nada")

    # -------------------- efectos de voz: todos suenan, no alargan el clip y no saturan
    voz = audio("voz.wav", "0.15*(sin(2*PI*150*t)+sin(2*PI*450*t)+sin(2*PI*900*t)+sin(2*PI*1800*t))", 5)
    seca = ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(voz), "a_base_voz", formato="wav")["archivo"]), 1, 4)
    for cual in efectos.VOCES:
        p, _ = con_efecto(voz, "voz", {"cual": cual})
        m, r = exportado(p, "a_voz_" + cual)
        ok(0.2 < ex.rms(m, 1, 4) / seca < 2.5 and abs(r["duracion"] - 5.0) < 0.05 and pico(m, 0.5, 4.5) < 0.999,
           "Efecto de voz «%s»: suena, dura lo mismo y no satura" % cual, f"{ex.rms(m, 1, 4) / seca:.2f} veces, pico {pico(m, 0.5, 4.5):.2f}")

    barrido = audio("barrido.wav", "0.5*sin(2*PI*(400*t+50*t*t))", 5)         # sube de 400 a 900 Hz
    mb = ex.muestras(ex.exportar_a(proyecto_de_audio(barrido), "a_base_barrido", formato="wav")["archivo"])
    p, _ = con_efecto(barrido, "invertir_audio")
    m, r = exportado(p, "a_reves")
    ok(ex.frecuencia(mb, 0.3, 1.0) < ex.frecuencia(mb, 4.0, 4.7) and ex.frecuencia(m, 0.3, 1.0) > ex.frecuencia(m, 4.0, 4.7) + 200,
       "Al reves: un barrido que subia ahora baja", f"antes {ex.frecuencia(mb, 0.3, 1.0):.0f}->{ex.frecuencia(mb, 4.0, 4.7):.0f}, ahora {ex.frecuencia(m, 0.3, 1.0):.0f}->{ex.frecuencia(m, 4.0, 4.7):.0f}")
    ok(abs(r["duracion"] - 5.0) < 0.03, "y dura lo mismo", r["duracion"])

    p, _ = con_efecto(a440, "quitar_clics")
    m, r = exportado(p, "a_clics")
    ok(abs(r["duracion"] - 5.0) < 0.03 and ex.rms(m, 1, 4) > 0.2, "Quitar clics: no daña un tono limpio y la duracion es exacta", f"{ex.rms(m, 1, 4):.3f}")

    # -------------------- vintage: el ruido se suma aunque no haya sonido, y el filtro de banda se nota
    mudo = audio("mudo.wav", "0", 5)
    for tipo, nombre in (("vinilo", "Disco de vinilo"), ("radio_am", "Radio AM")):
        p, _ = con_efecto(mudo, tipo)
        m, r = exportado(p, "a_" + tipo)
        m2, _ = exportado(p, "a_%s_2" % tipo)
        ok(0.0005 < ex.rms(m, 1, 4) < 0.1 and abs(r["duracion"] - 5.0) < 0.03, nombre + ": sobre silencio se oye el ruido, bajo, y dura lo mismo", f"{ex.rms(m, 1, 4):.4f}")
        ok(list(m) == list(m2), nombre + ": exportar dos veces da el mismo sonido")
    p, _ = con_efecto(mudo, "vinilo", {"fritura": 100, "soplido": 0, "antiguedad": 0})
    m, _ = exportado(p, "a_fritura")
    ok(pico(m, 0, 5) > 10 * ex.rms(m, 0, 5), "la fritura son chasquidos sueltos, no un soplido parejo", f"pico {pico(m, 0, 5):.3f}, rms {ex.rms(m, 0, 5):.4f}")
    ok(efectos.filtro_audio("vinilo", {"fritura": 0, "soplido": 0, "antiguedad": 0}) is None, "vinilo con todo en 0 no cambia nada")
    grave = audio("grave.wav", "0.5*sin(2*PI*100*t)", 5)
    base_grave = ex.rms(ex.muestras(ex.exportar_a(proyecto_de_audio(grave), "a_base_grave", formato="wav")["archivo"]), 1, 4)
    p, _ = con_efecto(grave, "radio_am", {"estatica": 0, "senal": 0})
    m, _ = exportado(p, "a_am_grave")
    ok(ex.rms(m, 1, 4) < 0.35 * base_grave, "Radio AM saca los graves (100 Hz)", f"{ex.rms(m, 1, 4):.3f} de {base_grave:.3f}")

    # -------------------- varios efectos: en orden, y en un clip cortado (cada mitad con lo suyo)
    print("=== 3. efectos apilados, en orden, y en clips cortados ===")
    p = proyecto_de_audio(tono3k)
    cid = p.pista("A1")["clips"][0]["id"]
    p.agregar_efecto(cid, "pasa_bajos", {"frecuencia": 1000})
    p.agregar_efecto(cid, "graves_agudos", {"agudos": 6.0})
    m, _ = exportado(p, "a_apilados")
    ok(ex.rms(m, 1, 4) < 0.3 * base, "dos efectos a la vez: los dos actuan")
    p = proyecto_de_audio(tono3k)
    p.dividir(2.5)
    izq = p.pista("A1")["clips"][0]
    p.agregar_efecto(izq["id"], "pasa_bajos", {"frecuencia": 1000})
    m, r = exportado(p, "a_mitad")
    ok(ex.rms(m, 0.5, 2.0) < 0.15 * base and ex.rms(m, 3.0, 4.5) > 0.8 * base, "un efecto en la primera mitad no toca la segunda", f"{ex.rms(m, 0.5, 2.0):.3f} / {ex.rms(m, 3.0, 4.5):.3f}")
    ok(abs(r["duracion"] - 5.0) < 0.03, "y la duracion total es exacta (el corte no se desfasa)", r["duracion"])

    # --- con video: el audio con efecto sigue SINCRONIZADO con la imagen
    src = ex.crear_fuente(os.path.join(TMP, "src.mp4"))
    pv, fid, tiempos = ex.armar(src)
    pv.agregar_efecto(pv.pista("A1")["clips"][0]["id"], "eco", {"retardo": 200, "nivel": 0.5})
    pv.agregar_efecto(pv.pista("A1")["clips"][0]["id"], "tono", {"semitonos": 3.0})
    pv.dividir(5.0)
    r = ex.exportar_a(pv, "a_con_video")
    v_, a_, dur = ex.sondear(r["archivo"])
    ok(abs(float(a_["duration"]) - float(v_["duration"])) < 0.05 and abs(dur - 12.0) < 0.1, "con video: el audio y la imagen duran lo mismo (nada se desfasa)",
       f"video {v_['duration']}, audio {a_['duration']}")
    ok(ex.leer_codigos(r["archivo"]) == ex.esperados(pv, tiempos), "y los cuadros siguen exactos")

    # ------------------------------------------------------------------ 4. silencios
    print("=== 4. detectar silencios ===")
    # 12 s: tono, silencio de 3 a 5, tono, silencio de 8 a 9,5, tono
    hablado = os.path.join(TMP, "hablado.mp4")
    mudo = ex.crear_fuente(os.path.join(TMP, "mudo12.mp4"), dur=12, tono=False)           # con el codigo de barras por cuadro
    ex.ffmpeg("-i", mudo, "-f", "lavfi", "-i", "aevalsrc='0.5*sin(2*PI*440*t)*(1-between(t,3,5)-between(t,8,9.5))':s=48000:d=12:c=mono",
              "-c:v", "copy", "-c:a", "aac", "-shortest", hablado)
    p, fid, tiempos = ex.armar(hablado)
    r = silencios.analizar(p, -35.0, 0.5, 0.1)
    s = r["silencios"]
    ok(len(s) == 2 and abs(s[0]["inicio"] - 3.1) < 0.12 and abs(s[0]["fin"] - 4.9) < 0.12 and abs(s[1]["inicio"] - 8.1) < 0.12 and abs(s[1]["fin"] - 9.4) < 0.12,
       "encuentra los dos silencios (3-5 s y 8-9,5 s) y deja 0,1 s de margen", str(s))
    ok(abs(r["total"] - 3.0) < 0.2 and abs(r["duracion"] - 12.0) < 0.1, "suma lo que se sacaria", r["total"])
    r0 = silencios.analizar(p, -35.0, 0.5, 0.0)["silencios"]
    ok(abs(r0[0]["inicio"] - 3.0) < 0.12 and abs(r0[0]["fin"] - 5.0) < 0.12, "con margen 0 coincide con el silencio entero", str(r0[0]))
    ok(len(silencios.analizar(p, -35.0, 2.5, 0.0)["silencios"]) == 0, "un silencio mas corto que la duracion minima no cuenta (el de 1,5 s con minimo 2,5 s; el de 2 s tampoco)")
    ok(len(silencios.analizar(p, -35.0, 1.8, 0.0)["silencios"]) == 1, "y con minimo 1,8 s solo cuenta el de 2 s")
    for malo, kw in (("un nivel imposible", {"umbral_db": 5.0}), ("una duracion de 0", {"duracion_min": 0.0}), ("un margen negativo", {"margen": -1.0})):
        try:
            silencios.analizar(p, **{"umbral_db": -35.0, "duracion_min": 0.5, "margen": 0.1, **kw})
            ok(False, malo + " se rechaza")
        except silencios.ErrorSilencio as e:
            ok("va de" in str(e), malo + ": error claro", str(e))
    # despues de un corte, los silencios se mueven con el: se borra el primer segundo y todo se corre 1 s
    p2, _, _ = ex.armar(hablado)
    p2.borrar_rango(0.0, 1.0)
    s2 = silencios.analizar(p2, -35.0, 0.5, 0.1)["silencios"]
    ok(abs(s2[0]["inicio"] - 2.1) < 0.12 and abs(s2[1]["inicio"] - 7.1) < 0.12, "tras borrar el primer segundo, los silencios se corren 1 s", str(s2))
    # un silencio que cruza un corte es UNO solo
    p3, _, _ = ex.armar(hablado)
    p3.dividir(4.0)
    s3 = silencios.analizar(p3, -35.0, 0.5, 0.1)["silencios"]
    ok(len(s3) == 2 and abs(s3[0]["fin"] - 4.9) < 0.12, "un silencio que cruza un corte sigue siendo uno solo", str(s3))
    # un video puesto encima: donde suena no es silencio (cortarlo se lo llevaria), donde esta callado si. Silencios de abajo: 3-5 y 8-9,5
    encima = os.path.join(TMP, "encima.mp4")          # 4 s: callado, suena de 1 a 2,5, callado
    ex.ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=320x180:r=30:d=4", "-f", "lavfi", "-i", "aevalsrc='0.5*sin(2*PI*900*t)*between(t,1,2.5)':s=48000:d=4:c=mono",
              "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", encima)

    def con_encima(donde):
        p4, _, _ = ex.armar(hablado)
        otra = p4.agregar_fuente(encima, "video", 4.0, [i / 30.0 for i in range(120)], 1, ancho=320, alto=180)
        return p4, p4.poner_encima(otra, donde), otra
    p4, puesto, otra = con_encima(2.5)                 # suena de 3,5 a 5: del silencio de 3 a 5 queda de 3 a 3,5
    s4 = silencios.analizar(p4, -35.0, 0.4, 0.0)["silencios"]
    ok(len(s4) == 2 and abs(s4[0]["inicio"] - 3.0) < 0.12 and abs(s4[0]["fin"] - 3.5) < 0.12 and abs(s4[1]["inicio"] - 8.0) < 0.12,
       "donde suena un video de encima no es silencio; donde esta callado, si", str(s4))
    p4.borrar_rangos([(x["inicio"], x["fin"]) for x in s4])
    quedo = sum(p4.fin(c) - c["inicio"] for c in p4.pista("V2")["clips"])
    ok(abs(quedo - 3.5) < 0.15 and p4.validar() == [], "y al cortarlos, lo que sonaba arriba sigue entero", "quedan %.2f s de 4" % quedo)
    p4, puesto, otra = con_encima(2.5)
    p4.silenciar(next(t["id"] for t in p4.pistas if t["tipo"] == "audio" and t["id"] != "A1"), True)
    ok(len(silencios.analizar(p4, -35.0, 1.8, 0.0)["silencios"]) == 1, "si esa pista esta silenciada, no cuenta: el silencio de 3 a 5 vuelve entero")
    p4, _, _ = ex.armar(hablado)
    p4.agregar_audio(p4.agregar_fuente(encima, "video", 4.0, [i / 30.0 for i in range(120)], 1, ancho=320, alto=180), 2.5)
    ok(len(silencios.analizar(p4, -35.0, 1.8, 0.0)["silencios"]) == 1, "y un audio suelto (la musica) tampoco cuenta, como siempre")
    ok(silencios._restar([(0, 10), (12, 14)], [(2, 3), (5, 13)]) == [(0, 2), (3, 5), (13, 14)] and silencios._restar([(1, 2)], [(0, 5)]) == []
       and silencios._restar([(1, 2)], []) == [(1, 2)] and silencios._restar([(1, 4)], [(1, 2), (3, 4)]) == [(2, 3)], "restar tramos: en el medio, en los bordes y enteros")
    sin_audio = ex.crear_fuente(os.path.join(TMP, "mudo.mp4"), dur=3, tono=False)
    pm, _, _ = ex.armar(sin_audio)
    try:
        silencios.analizar(pm)
        ok(False, "un video sin audio da error")
    except silencios.ErrorSilencio as e:
        ok("audio" in str(e), "un video sin audio: error claro", str(e))

    print("=== 5. cortar los silencios (borrar varios tramos de una vez) ===")
    p, fid, tiempos = ex.armar(hablado)
    tramos = [(x["inicio"], x["fin"]) for x in silencios.analizar(p, -35.0, 0.5, 0.1)["silencios"]]
    res = p.borrar_rangos(tramos)
    ok(res["tramos"] == 2 and abs(res["duracion"] - 3.0) < 0.2, "borra los dos tramos de una vez", str(res))
    ok(abs(p.duracion() - (12.0 - res["duracion"])) < 0.02 and p.validar() == [], "la duracion es la esperada y el proyecto es valido", p.duracion())
    ok(len(p.pista("V1")["clips"]) == len(p.pista("A1")["clips"]) == 3, "queda en 3 clips de video y de audio, enlazados")
    p.deshacer()
    ok(abs(p.duracion() - 12.0) < 0.02 and len(p.pista("V1")["clips"]) == 1, "UN solo deshacer devuelve todo")
    p.rehacer()
    ok(abs(p.duracion() - (12.0 - res["duracion"])) < 0.02, "y rehacer lo vuelve")
    r = ex.exportar_a(p, "sin_silencios")
    ok(abs(r["duracion"] - p.duracion()) < 0.1 and ex.leer_codigos(r["archivo"]) == ex.esperados(p, tiempos), "exportado: los cuadros salen exactos y en orden", f"{r['duracion']:.2f} s")
    m = ex.muestras(r["archivo"])
    ok(ex.rms(m, 0.3, 2.5) > 0.2 and ex.rms(m, 3.5, p.duracion() - 0.5) > 0.2, "y el audio suena parejo, sin los huecos")
    despues = silencios.analizar(p, -35.0, 0.5, 0.0)["silencios"]
    ok(len(despues) == 0, "volver a buscar silencios en el resultado: no queda ninguno", str(despues))
    # casos raros
    p, _, _ = ex.armar(hablado)
    try:
        p.borrar_rangos([])
        ok(False, "una lista vacia se rechaza")
    except ErrorEdicion as e:
        ok("tramos" in str(e), "una lista vacia: error claro", str(e))
    antes = p.duracion()
    try:
        p.borrar_rangos([(1.0, 1.0001)])
        ok(False, "un tramo de menos de un cuadro se rechaza")
    except ErrorEdicion as e:
        ok(p.duracion() == antes, "un tramo mas corto que un cuadro: error claro y no cambia nada", str(e))
    res = p.borrar_rangos([(2.0, 3.0), (2.5, 4.0), (4.0, 4.5)])
    ok(res["tramos"] == 1 and abs(res["duracion"] - 2.5) < 0.05, "tramos que se tocan o se pisan se unen en uno", str(res))
    res = p.borrar_rangos([(0.0, 0.5), (p.duracion() - 0.5, p.duracion() + 50.0)])
    ok(res["tramos"] == 2 and p.validar() == [], "los extremos tambien (y un fin pasado de largo se acota)", str(res))

    print()
    print("TODO BIEN" if not ex.fallos else f"FALLARON {len(ex.fallos)}: " + ", ".join(ex.fallos))
    return 1 if ex.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
