# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""moviola-componentes: instala en Linux los programas y modelos de IA que Moviola usa y no vienen en el paquete .deb.

Es el equivalente de los pasos 2 a 6 de instalar.ps1 en Windows: las mismas versiones fijas y las mismas sumas SHA-256 (los modelos
son los mismos archivos en los dos sistemas). Todo va a ~/.local/share/moviola/programas (motor.carpeta_programas()), sin permisos
de administrador. Lo que ya está y coincide con su suma no se vuelve a bajar.

    moviola-componentes                 pregunta qué instalar (Enter = sí)
    moviola-componentes --todo          instala todo sin preguntar, con el modelo de whisper por defecto
    moviola-componentes --modelo small  elige el modelo de whisper (turbo, turbo-q5, small, base)
    moviola-componentes --lista         muestra qué hay y qué falta, sin instalar nada

whisper.cpp no publica el programa para Linux: se compila desde el código de una versión fija (git verifica que sea ese commit).
Para eso hacen falta git, cmake y un compilador:  sudo apt install git cmake build-essential
"""
import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
# Instalado, está junto a motor/ (/opt/moviola); en el código fuente, en linux/ (motor/ está un nivel arriba).
sys.path.insert(0, AQUI if os.path.isdir(os.path.join(AQUI, "motor")) else os.path.dirname(AQUI))
from motor import carpeta_programas  # noqa: E402

DESTINO = carpeta_programas()

# ------------------------------------------------------------------ lo que se baja (las mismas versiones que en Windows)

MODELO_POR_DEFECTO = "turbo-q5"
# revisión fija del repositorio de los modelos (la del 29 de octubre de 2024); cada archivo, además, se comprueba por su SHA-256
URL_MODELOS = "https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/"
CATALOGO = {
    "turbo": ("ggml-large-v3-turbo.bin", 1624555275, "1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69",
              "large-v3-turbo completo: la mejor calidad"),
    "turbo-q5": ("ggml-large-v3-turbo-q5_0.bin", 574041195, "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2",
                 "large-v3-turbo comprimido: casi igual de bueno, ocupa un tercio"),
    "small": ("ggml-small.bin", 487601967, "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b",
              "small: más rápido, sirve para voz clara"),
    "base": ("ggml-base.bin", 147951465, "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe",
             "base: el más liviano, se equivoca más"),
}
# whisper.cpp b5454, la versión probada con Moviola. Se compila: la etiqueta tiene que apuntar a este commit.
WHISPER_GIT = "https://github.com/ggml-org/whisper.cpp.git"
WHISPER_ETIQUETA = "b5454"
WHISPER_COMMIT = "d1be6fde11ac6e0407606b4e42fe72d34add8037"
# yt-dlp 2026.11.23, la misma versión que en Windows: el «zipapp» (corre con el python3 del sistema). Suma publicada por GitHub.
YTDLP = ("https://github.com/yt-dlp/yt-dlp/releases/download/2026.11.23/yt-dlp", 3073120,
         "e8665ed64d6b9172773e812f891fb707a0cb1ee8d9ef4fc1acb00cabee4c5256")
# Deno: el motor de JavaScript que yt-dlp necesita para YouTube desde su versión 2025.11.12 (sin él, YouTube no entrega formatos:
# «Requested format is not available»). Licencia MIT. La suma es la que publica Deno junto al .zip (…zip.sha256sum), comprobada
# además al bajarlo.
DENO = ("https://github.com/denoland/deno/releases/download/v2.9.8/deno-x86_64-unknown-linux-gnu.zip", 41963064,
        "e890975bc2549807bbcc0b584ffafda72cc7c93349dd99c80483dd784f6c4609")
# Programas de IA de Linux de las mismas versiones que en Windows. Sus autores no publican sumas: se calcularon al bajarlos de la
# página de cada versión en GitHub (2026-12-05), con el tamaño que publica GitHub.
DEEPFILTER = ("https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-x86_64-unknown-linux-musl",
              36417296, "70775e251eee44c0f2451a1e833326cf8bcbbe304d3e7cd12851e6fce72ef7da")
ESRGAN = ("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip",
          46931474, "e5aa6eb131234b87c0c51f82b89390f5e3e642b7b70f2b9bbe95b6a285a40c96")
RIFE = ("https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-ubuntu.zip",
        431302796, "1e2c7ee7fa7daa326542d50622f0afedc80cf6f1858bda411d16385ffa5cdf68")
YUNET = ("https://github.com/opencv/opencv_zoo/raw/f12e12798e8314f7c074a6656816c048dcc95b7a/models/face_detection_yunet/face_detection_yunet_2023mar.onnx", 232589,
         "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4")
RVM = ("https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx", 14975696,
       "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828")
# Los dos modelos de Aerografo (el editor de fotos que viene en el mismo paquete): los mismos archivos que baja el instalador de
# Windows, con la misma suma (comprobada además contra la que publica cada sitio). U²-Net: Apache-2.0, versión fija de rembg.
# LaMa («big-lama» en ONNX, exportado por Carve): Apache-2.0, bajado de una revisión fija del repositorio (no de «main»).
U2NET = ("https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx", 175997641,
         "8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491")
LAMA = ("https://huggingface.co/Carve/LaMa-ONNX/resolve/c3c0c9e468934d62e79c329e35d82dd09ff8c444/lama_fp32.onnx", 208044816,
        "1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6")
DEMUCS = ("https://huggingface.co/StemSplitio/htdemucs-onnx/resolve/d54ed9eb60e258ea82131c6ee14578628816456a/htdemucs_fp16weights.onnx",
          165612636, "d05c269d0178d2a72ad484b10b11dd370193fc923201c3b27a99f848745db70a")
TRADUCTORES = [
    ("https://argos-net.com/v1/translate-es_en-1_9.argosmodel", 285208831,
     "c54df2b62fceaf54a3ce5d97db6bf56efd7940063329f6778f4212d2acb370d4", "translate-es_en-1_9", "translate-es_en-1_9/", "español a inglés"),
    ("https://argos-net.com/v1/translate-en_es-1_0.argosmodel", 87503191,
     "d698d0ef87ad70d5d184b7fa6965905bf4368f09a2bb9ffb165a79bac96af0c4", "translate-en_es-1_0", "en_es/", "inglés a español"),
]
ARGOS_QUEDARSE = ("metadata.json", "README.md", "model", "sentencepiece.model", "bpe.model")
SAM2_BASE = "https://huggingface.co/auiphc/sam2.1-tiny-video-onnx/resolve/9c0fe421b91085029b6fa896471b93c7336c8758/"
SAM2 = [
    ("int8/w8/vision_encoder.onnx", "vision_encoder.onnx", 53065217, "946b521f869e1db916d915a7dbb7dfd031149ab8b46ccf8b1898f5ee63744007"),
    ("int8/w8/mask_decoder.onnx", "mask_decoder.onnx", 4775969, "f52a359227f83e18046de798ca1b59d806d8c8c62e70c95966a1bf2e5e233bef"),
    ("int8/w8/memory_attention.onnx", "memory_attention.onnx", 14659629, "1480d10d79d3cf87c7b26572ad1f93adf4f728494e63967eebdfad8467228420"),
    ("int8/w8/memory_encoder.onnx", "memory_encoder.onnx", 1506814, "4a5356ffa889c0d90d57d008b3444f284ce266ec368a71eb7e9377b997c2360f"),
    ("int8/w8/pointer_tpos.onnx", "pointer_tpos.onnx", 18917, "c1534704701e19df26ea1a75c838ed1f4ed3fe6d05990cadcd9ca56c9bc5a958"),
    ("constants.json", "constants.json", 9922, "172edc70e892aab0aef6caedf97b8e4091fbf6c5d26dac5fd9ea69d093d927d3"),
]

# ------------------------------------------------------------------ ayudantes


class Falla(Exception):
    pass


def info(t):
    print("  " + t, flush=True)


def ok(t):
    print("  [ok] " + t, flush=True)


def ojo(t):
    print("  [!] " + t, flush=True)


def titulo(t):
    print("\n" + t, flush=True)


def megas(n):
    return ("%.1f" % (n / 1e6)).replace(".", ",") + " MB" if n < 1e9 else ("%.2f" % (n / 1e9)).replace(".", ",") + " GB"


def suma(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def ya_esta(ruta, sha):
    return os.path.isfile(ruta) and suma(ruta) == sha


def bajar(url, destino, bytes_, sha):
    """Baja `url` a `destino` y verifica el tamaño y la suma SHA-256 ANTES de dejarlo ahí. Sin suma, no baja nada."""
    if not sha:
        raise Falla("todavía no tiene una suma SHA-256 verificada en este script: no lo bajo.")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    parcial = destino + ".parcial"
    h = hashlib.sha256()
    hecho = 0
    try:
        pedido = urllib.request.Request(url, headers={"User-Agent": "moviola-componentes"})
        with urllib.request.urlopen(pedido, timeout=60) as r, open(parcial, "wb") as f:
            ultimo = -1
            while True:
                bloque = r.read(1 << 20)
                if not bloque:
                    break
                f.write(bloque)
                h.update(bloque)
                hecho += len(bloque)
                pct = int(hecho * 100 / bytes_) if bytes_ else 0
                if sys.stdout.isatty() and pct != ultimo:
                    print("\r    %3d %%  %s de %s" % (min(pct, 100), megas(hecho), megas(bytes_)), end="", flush=True)
                    ultimo = pct
        if sys.stdout.isatty():
            print()
        if bytes_ and hecho != bytes_:
            raise Falla("llegaron %d bytes y tenían que ser %d." % (hecho, bytes_))
        if h.hexdigest() != sha:
            raise Falla("la suma SHA-256 no coincide: el archivo no es el esperado. No lo instalo.")
        os.replace(parcial, destino)
    except OSError as e:
        raise Falla("no pude bajarlo (%s). Revisá la conexión a internet." % e)
    finally:
        if os.path.exists(parcial):
            os.remove(parcial)


def ejecutable(ruta):
    os.chmod(ruta, os.stat(ruta).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def extraer_partes(zip_ruta, carpeta, quitar, quedarse):
    """Del .zip saca solo lo que empieza (sin el prefijo `quitar`) con algo de `quedarse`. Nada fuera de `carpeta`."""
    os.makedirs(carpeta, exist_ok=True)
    base = os.path.realpath(carpeta)
    n = 0
    with zipfile.ZipFile(zip_ruta) as z:
        for e in z.infolist():
            rel = e.filename.replace("\\", "/")
            if quitar and rel.startswith(quitar):
                rel = rel[len(quitar):]
            if not rel or rel.endswith("/") or not any(rel == q or rel.startswith(q.rstrip("/") + "/") for q in quedarse):
                continue
            destino = os.path.realpath(os.path.join(carpeta, rel))
            if not destino.startswith(base + os.sep):
                raise Falla("el archivo trae una ruta sospechosa (%s): no lo instalo." % e.filename)
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            with z.open(e) as origen, open(destino, "wb") as f:
                shutil.copyfileobj(origen, f)
            n += 1
    return n


def preguntar(texto, defecto=True, todo=False):
    if todo or not sys.stdin.isatty():
        return defecto
    try:
        r = input("  %s %s " % (texto, "[S/n]" if defecto else "[s/N]")).strip().lower()
    except EOFError:
        return defecto
    return defecto if not r else r.startswith("s")


# ------------------------------------------------------------------ cada componente


def whisper_programa():
    return os.path.join(DESTINO, "whisper.cpp", "whisper-cli")


def instalar_whisper():
    destino = whisper_programa()
    if os.path.isfile(destino):
        ok("whisper.cpp ya está: " + destino)
        return
    faltan = [p for p in ("git", "cmake", "c++", "make") if not shutil.which(p)]
    if faltan:
        raise Falla("para compilar whisper.cpp faltan %s. Instalalos con:  sudo apt install git cmake build-essential"
                    % ", ".join(faltan))
    with tempfile.TemporaryDirectory(prefix="moviola-whisper-") as tmp:
        codigo = os.path.join(tmp, "whisper.cpp")
        info("Bajando el código de whisper.cpp %s..." % WHISPER_ETIQUETA)
        subprocess.run(["git", "-c", "advice.detachedHead=false", "clone", "--quiet", "--depth", "1", "--branch", WHISPER_ETIQUETA,
                        WHISPER_GIT, codigo], check=True)
        commit = subprocess.run(["git", "-C", codigo, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        if commit != WHISPER_COMMIT:
            raise Falla("la versión %s de whisper.cpp no es la esperada (commit %s): no la compilo." % (WHISPER_ETIQUETA, commit))
        info("Compilando (tarda unos minutos)...")
        build = os.path.join(tmp, "build")
        subprocess.run(["cmake", "-S", codigo, "-B", build, "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF",
                        "-DWHISPER_BUILD_TESTS=OFF", "-DWHISPER_BUILD_EXAMPLES=ON"], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["cmake", "--build", build, "--config", "Release", "--target", "whisper-cli", "-j", str(os.cpu_count() or 2)],
                       check=True, stdout=subprocess.DEVNULL)
        hecho = os.path.join(build, "bin", "whisper-cli")
        if not os.path.isfile(hecho):
            raise Falla("la compilación terminó pero no encuentro whisper-cli.")
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        shutil.copy2(hecho, destino)
        ejecutable(destino)
    r = subprocess.run([destino, "--help"], capture_output=True, text=True)
    if r.returncode != 0 and "usage" not in (r.stdout + r.stderr).lower():
        raise Falla("whisper-cli quedó instalado pero no responde.")
    ok("whisper.cpp %s compilado: %s" % (WHISPER_ETIQUETA, destino))


def instalar_modelo(clave):
    archivo, bytes_, sha, _ = CATALOGO[clave]
    destino = os.path.join(DESTINO, "whisper-modelos", archivo)
    if ya_esta(destino, sha):
        ok("El modelo %s ya está." % archivo)
        return
    info("Bajando el modelo %s (%s)..." % (archivo, megas(bytes_)))
    bajar(URL_MODELOS + archivo, destino, bytes_, sha)
    ok("Modelo de whisper: " + destino)


def instalar_ytdlp():
    url, bytes_, sha = YTDLP
    destino = os.path.join(DESTINO, "yt-dlp", "yt-dlp")
    if not ya_esta(destino, sha):
        info("Bajando yt-dlp 2026.11.23 (%s)..." % megas(bytes_))
        bajar(url, destino, bytes_, sha)
    ejecutable(destino)
    ok("yt-dlp: " + destino)


def instalar_deno():
    url, bytes_, sha = DENO
    destino = os.path.join(DESTINO, "deno", "deno")
    if os.path.isfile(destino):
        ok("Deno ya está.")
        return
    with tempfile.TemporaryDirectory(prefix="moviola-deno-") as tmp:
        zip_ruta = os.path.join(tmp, "deno.zip")
        info("Bajando Deno 2.9.8, que yt-dlp usa para YouTube (%s)..." % megas(bytes_))
        bajar(url, zip_ruta, bytes_, sha)
        with zipfile.ZipFile(zip_ruta) as z:
            if "deno" not in z.namelist():
                raise Falla("el .zip de Deno no trae el programa.")
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            with z.open("deno") as origen, open(destino + ".parcial", "wb") as salida:      # solo ese archivo, con nombre fijo
                shutil.copyfileobj(origen, salida)
        os.replace(destino + ".parcial", destino)
    ejecutable(destino)
    ok("Deno: " + destino)


def instalar_deepfilter():
    url, bytes_, sha = DEEPFILTER
    destino = os.path.join(DESTINO, "DeepFilterNet", "deep-filter")
    if sha and ya_esta(destino, sha):
        ok("DeepFilterNet ya está.")
        return
    info("Bajando DeepFilterNet 0.5.6 (%s)..." % megas(bytes_))
    bajar(url, destino, bytes_, sha)
    ejecutable(destino)
    ok("DeepFilterNet: " + destino)


def instalar_ia_imagen(nombre, datos, carpeta, programa, quedarse):
    url, bytes_, sha = datos
    destino = os.path.join(DESTINO, carpeta)
    if os.path.isfile(os.path.join(destino, programa)):
        ok("%s ya está." % nombre)
        return
    with tempfile.TemporaryDirectory(prefix="moviola-ia-") as tmp:
        zip_ruta = os.path.join(tmp, "programa.zip")
        info("Bajando %s (%s)..." % (nombre, megas(bytes_)))
        bajar(url, zip_ruta, bytes_, sha)
        with zipfile.ZipFile(zip_ruta) as z:
            dentro = [n for n in z.namelist() if n.rstrip("/").split("/")[-1] == programa]
        if not dentro:
            raise Falla("el .zip de %s no trae %s." % (nombre, programa))
        quitar = dentro[0][:-len(programa)]
        extraer_partes(zip_ruta, destino, quitar, quedarse)
    ejecutable(os.path.join(destino, programa))
    ok("%s: %s" % (nombre, destino))


def instalar_archivo(nombre, datos, carpeta, archivo):
    url, bytes_, sha = datos
    destino = os.path.join(DESTINO, carpeta, archivo)
    if ya_esta(destino, sha):
        ok("%s ya está." % nombre)
        return
    info("Bajando %s (%s)..." % (nombre, megas(bytes_)))
    bajar(url, destino, bytes_, sha)
    ok("%s: %s" % (nombre, destino))


def instalar_traductores():
    for url, bytes_, sha, carpeta, quitar, texto in TRADUCTORES:
        destino = os.path.join(DESTINO, "Argos", carpeta)
        if os.path.isfile(os.path.join(destino, "model", "model.bin")):
            ok("Ya está el traductor de %s." % texto)
            continue
        with tempfile.TemporaryDirectory(prefix="moviola-argos-") as tmp:
            zip_ruta = os.path.join(tmp, "modelo.zip")
            info("Bajando el traductor de %s (%s)..." % (texto, megas(bytes_)))
            bajar(url, zip_ruta, bytes_, sha)
            extraer_partes(zip_ruta, destino, quitar, ARGOS_QUEDARSE)
        ok("Traductor de %s: %s" % (texto, destino))


def instalar_sam2():
    carpeta = os.path.join(DESTINO, "SAM2", "sam2.1-tiny-w8")
    for ruta, archivo, bytes_, sha in SAM2:
        destino = os.path.join(carpeta, archivo)
        if ya_esta(destino, sha):
            continue
        info("Bajando %s (%s)..." % (archivo, megas(bytes_)))
        bajar(SAM2_BASE + ruta, destino, bytes_, sha)
    ok("Seguir objetos (SAM 2): " + carpeta)


# ------------------------------------------------------------------ el orden


def componentes(modelo):
    """(clave, texto para preguntar, función). El orden es el del instalador de Windows."""
    return [
        ("whisper", "Transcribir: whisper.cpp (se compila, unos minutos)", instalar_whisper),
        ("modelo", "Transcribir: el modelo de whisper %s (%s)" % (CATALOGO[modelo][0], megas(CATALOGO[modelo][1])),
         lambda: instalar_modelo(modelo)),
        ("ytdlp", "Bajar de YouTube: yt-dlp", instalar_ytdlp),
        ("deno", "Bajar de YouTube: Deno (yt-dlp lo necesita)", instalar_deno),
        ("voz", "Limpiar la voz: DeepFilterNet", instalar_deepfilter),
        ("esrgan", "Mejorar la resolución: Real-ESRGAN",
         lambda: instalar_ia_imagen("Real-ESRGAN", ESRGAN, "Real-ESRGAN", "realesrgan-ncnn-vulkan",
                                    ["realesrgan-ncnn-vulkan", "models", "README_ubuntu.md"])),
        ("rife", "Cámara lenta con IA: RIFE",
         lambda: instalar_ia_imagen("RIFE", RIFE, "RIFE", "rife-ncnn-vulkan", ["rife-ncnn-vulkan", "LICENSE", "README.md", "rife-v4.6"])),
        ("caras", "Caras: el modelo YuNet (230 KB)",
         lambda: instalar_archivo("El modelo de caras", YUNET, "YuNet", "face_detection_yunet_2023mar.onnx")),
        ("fondo", "Quitar el fondo: el modelo RobustVideoMatting (15 MB)",
         lambda: instalar_archivo("El modelo para quitar el fondo", RVM, "RVM", "rvm_mobilenetv3_fp32.onnx")),
        ("u2net", "Modo Fotos, quitar el fondo de una foto: el modelo U²-Net (176 MB)",
         lambda: instalar_archivo("El modelo para quitar el fondo de fotos", U2NET, "U2Net", "u2net.onnx")),
        ("lama", "Modo Fotos, borrar objetos de una foto: el modelo LaMa (208 MB)",
         lambda: instalar_archivo("El modelo para borrar objetos de fotos", LAMA, "LaMa", "lama_fp32.onnx")),
        ("demucs", "Separar voz y música: el modelo Demucs (166 MB)",
         lambda: instalar_archivo("El modelo para separar voz y música", DEMUCS, "Demucs", "htdemucs_fp16weights.onnx")),
        ("traducir", "Traducir subtítulos: los modelos de Argos Translate (373 MB)", instalar_traductores),
        ("objetos", "Seguir objetos: el modelo SAM 2 (74 MB)", instalar_sam2),
    ]


def descargas_previstas(modelo=MODELO_POR_DEFECTO):
    """Lo que baja cada componente: [(clave, qué es, bytes)]. Sale de las mismas constantes que usa la instalación, así el
    cartel del instalador y el de «--todo» no pueden quedar viejos. whisper.cpp se compila: baja su código, que pesa poco."""
    return [
        ("whisper", "Transcribir: whisper.cpp (se baja el código y se compila, unos minutos)", 0),
        ("modelo", "Transcribir: el modelo de whisper «%s»" % modelo, CATALOGO[modelo][1]),
        ("ytdlp", "Bajar de YouTube: yt-dlp", YTDLP[1]),
        ("deno", "Bajar de YouTube: Deno, que yt-dlp necesita", DENO[1]),
        ("voz", "Limpiar la voz: DeepFilterNet", DEEPFILTER[1]),
        ("esrgan", "Mejorar la resolución: Real-ESRGAN", ESRGAN[1]),
        ("rife", "Cámara lenta con IA: RIFE", RIFE[1]),
        ("caras", "Difuminar caras y seguir a la persona: YuNet", YUNET[1]),
        ("fondo", "Quitar el fondo: RobustVideoMatting", RVM[1]),
        ("u2net", "Modo Fotos, quitar el fondo de una foto: U²-Net", U2NET[1]),
        ("lama", "Modo Fotos, borrar objetos de una foto: LaMa", LAMA[1]),
        ("demucs", "Separar voz y música: Demucs", DEMUCS[1]),
        ("traducir", "Traducir subtítulos: Argos Translate", sum(t[1] for t in TRADUCTORES)),
        ("objetos", "Seguir objetos: SAM 2", sum(s[2] for s in SAM2)),
    ]


def cartel(modelo=MODELO_POR_DEFECTO, claves=None):
    """Los renglones del aviso: cada componente con su peso, y el total."""
    filas = [d for d in descargas_previstas(modelo) if claves is None or d[0] in claves]
    renglones = ["%s%s" % (texto, (": " + megas(n)) if n else "") for _, texto, n in filas]
    return renglones, sum(n for _, _, n in filas)


def main(argv=None):
    a = argparse.ArgumentParser(prog="moviola-componentes", description="Instala los programas y modelos de IA de Moviola.")
    a.add_argument("--todo", action="store_true", help="instalar todo sin preguntar")
    a.add_argument("--modelo", choices=sorted(CATALOGO), default=MODELO_POR_DEFECTO, help="el modelo de whisper")
    a.add_argument("--solo", help="solo estos, separados por coma: " + ",".join(c[0] for c in componentes(MODELO_POR_DEFECTO)))
    a.add_argument("--lista", action="store_true", help="mostrar qué hay, sin instalar nada")
    a.add_argument("--resumen", action="store_true", help="mostrar qué se bajaría y cuánto pesa, sin instalar nada")
    a.add_argument("--faltan", action="store_true", help="decir qué falta, sin instalar nada (termina con 1 si falta algo)")
    a.add_argument("--primera-vez", action="store_true", dest="primera_vez",
                   help="instalar todo lo que falte sin preguntar y esperar un Enter al final (lo usa Moviola la primera vez que se abre)")
    o = a.parse_args(argv)
    if os.name == "nt":
        print("moviola-componentes es para Linux. En Windows usá el instalador (Instalar-Moviola.bat).")
        return 2
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        print("No lo corras con sudo: los componentes van a tu carpeta personal (%s)." % DESTINO)
        return 2
    print("Moviola: programas y modelos de IA  ->  " + DESTINO)
    lista = componentes(o.modelo)
    if o.solo:
        pedidos = set(o.solo.split(","))
        desconocidos = pedidos - {c[0] for c in lista}
        if desconocidos:
            print("No conozco: " + ", ".join(sorted(desconocidos)))
            return 2
        lista = [c for c in lista if c[0] in pedidos]
    if o.lista:
        return mostrar_estado()
    if o.faltan:
        faltan = [nombre for nombre, ruta in estado() if not ruta]
        print("Falta: " + ", ".join(faltan) if faltan else "Están todos los componentes.")
        return 1 if faltan else 0
    renglones, total = cartel(o.modelo, {c[0] for c in lista})
    print("\nSe va a bajar de internet, verificando cada archivo con su suma SHA-256:")
    for r in renglones:
        print("  - " + r)
    print("Total: unos %s. Lo que ya esté instalado no se baja de nuevo.\n" % megas(total))
    if o.resumen:
        return 0
    if o.primera_vez:
        print("A Moviola le faltan componentes para transcribir, bajar de YouTube, limpiar la voz o las funciones con IA.")
        print("Se bajan ahora, solos. Mientras tanto podés usar Moviola; no cierres esta ventana hasta que termine.\n")
        o.todo = True
    fallas = []
    for clave, texto, funcion in lista:
        titulo(texto)
        if not o.solo and not preguntar("¿Lo instalo?", True, o.todo):
            info("Se omite.")
            continue
        try:
            funcion()
        except Falla as e:
            ojo(str(e))
            fallas.append(texto)
        except subprocess.CalledProcessError as e:
            ojo("falló un paso (%s)." % " ".join(map(str, e.cmd))[:200])
            fallas.append(texto)
    print()
    if fallas:
        print("No se pudo instalar: " + "; ".join(fallas) + ". Lo demás quedó listo; Moviola avisa qué falta en cada función.")
    else:
        print("Listo. Cerrá y volvé a abrir Moviola para que encuentre lo nuevo.")
    if o.primera_vez and sys.stdin.isatty():
        try:
            input("\n(Enter para cerrar esta ventana) ")
        except EOFError:
            pass
    return 1 if fallas else 0


def _si_existe(carpeta, archivo):
    ruta = os.path.join(DESTINO, carpeta, archivo)
    return ruta if os.path.isfile(ruta) else None


def estado():
    """Cada componente con la ruta donde quedó, o None si falta."""
    from motor import subtitulos, descargas, limpiar_voz, ia_video, caras, fondo, separar, traducir, objetos
    return [("whisper.cpp", subtitulos.buscar_whisper()), ("modelo de whisper", subtitulos.buscar_modelo()),
             ("yt-dlp", descargas.buscar_ytdlp()), ("Deno (para yt-dlp)", descargas.buscar_deno()), ("DeepFilterNet", limpiar_voz.buscar()),
             ("Real-ESRGAN", ia_video.buscar("realesrgan")), ("RIFE", ia_video.buscar("rife")),
             ("caras", caras.buscar()), ("quitar el fondo", fondo.buscar()),
             ("Modo Fotos: U²-Net", _si_existe("U2Net", "u2net.onnx")), ("Modo Fotos: LaMa", _si_existe("LaMa", "lama_fp32.onnx")),
             ("separar voz y música", separar.buscar()),
             ("traducir", traducir.carpeta() if os.path.isdir(traducir.carpeta()) else None), ("seguir objetos", objetos.buscar())]


def mostrar_estado():
    for nombre, ruta in estado():
        print("  %-22s %s" % (nombre, ruta or "falta"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
