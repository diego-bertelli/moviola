#!/usr/bin/env bash
# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
#
# Baja lo que el APK trae adentro además del programa: las letras libres (para escribir texto y quemar subtítulos) y el modelo de
# whisper (para transcribir). Cada archivo se baja de una dirección fija y se comprueba por su SHA-256: si no coincide, se aborta.
# Lo corre el flujo de GitHub Actions antes de compilar el APK; los archivos quedan en android/app/src/main/assets/ (no se suben a git).
#
#   android/obtener-recursos.sh [carpeta-de-assets]
#
# Letras: Liberation Fonts 2.1.5 (SIL Open Font License 1.1) y DejaVu Fonts 2.37 (licencia libre de Bitstream Vera y de Arev). Son
# las mismas que pide el .deb. Sus textos de licencia viajan con ellas.
# Modelo: ggml-base.bin de whisper.cpp (licencia MIT), en la revisión exacta del repositorio de Hugging Face (142 MB): el más
# liviano que sirve para voz clara.
set -euo pipefail

ASSETS="$(mkdir -p "${1:-$(dirname "$0")/app/src/main/assets}" && cd "${1:-$(dirname "$0")/app/src/main/assets}" && pwd)"

LIBERATION_URL="https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz"
LIBERATION_SHA256="7191c669bf38899f73a2094ed00f7b800553364f90e2637010a69c0e268f25d0"
DEJAVU_URL="https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.tar.bz2"
DEJAVU_SHA256="fa9ca4d13871dd122f61258a80d01751d603b4d3ee14095d65453b4e846e17d7"
MODELO_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base.bin"
MODELO_SHA256="60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe"
MODELO_BYTES=147951465

# ONNX Runtime para Android (la IA del teléfono: android/.../Onnx.java y motor/onnx.py), la misma versión que el de Linux
# (linux/requirements-linux.txt). Maven Central publica la suma SHA-1 del .aar, no la SHA-256: se comprueba esa (copiada el
# 16/12/2026 de …/onnxruntime-android-1.32.0.aar.sha1) y la SHA-256, en cuanto se anote acá. Mientras ORT_AAR_SHA256 esté
# vacía, el guion la imprime para copiarla.
ORT_AAR_URL="https://repo1.maven.org/maven2/com/microsoft/onnxruntime/onnxruntime-android/1.32.0/onnxruntime-android-1.32.0.aar"
ORT_AAR_SHA1="e66a7eab2d1ce3118eb0cfb75ef190c2f4a83024"
ORT_AAR_SHA256="8e8dbb412ed4939675a157702f0c1e3621b436a645af7f7244536ac20bfad628"
ORT_AAR_BYTES=59335382

TRABAJO="$(mktemp -d)"
trap 'rm -rf "$TRABAJO"' EXIT

bajar() {   # bajar <sha256> <destino> <url>: baja y comprueba EXACTAMENTE ese archivo
  curl -fsSL --retry 3 --max-time 900 -o "$2" "$3"
  [ "$(sha256sum "$2" | cut -d' ' -f1)" = "$1" ] || { echo "la suma de $(basename "$2") no es $1: no lo uso" >&2; exit 1; }
}

echo "== para bajar de YouTube (paquetes de Python, por versión y SHA-256)"
RUEDAS="$(dirname "$0")/app/wheels"
mkdir -p "$RUEDAS"
PYPI="https://files.pythonhosted.org/packages"
bajar 68889fa4cd4a5fc89487cd0c53bb7e33ec1ec8213df249604a6a6bb7adde1992 "$RUEDAS/yt_dlp-2026.12.6-py3-none-any.whl" \
  "$PYPI/0c/76/fe095c284a3f5e2e58d13e3df86a9b0469685e1807472d23a3e8891b7ded/yt_dlp-2026.12.6-py3-none-any.whl"
bajar 26645e3c6ef8cf9fe1ecd99fbbc56c4e2571ee00d0e405bf042b8ceeed55659b "$RUEDAS/yt_dlp_ejs-0.9.0-py3-none-any.whl" \
  "$PYPI/96/5b/283da7401a1450e3da44781dc95c6877ffb66769094e4cccf2a3f5443a66/yt_dlp_ejs-0.9.0-py3-none-any.whl"
bajar 7422df25243767b9877031a2248cb14d09ddac9beee846f4cef3d5c9191d488f "$RUEDAS/certifi-2026.11.20-py3-none-any.whl" \
  "$PYPI/6d/39/5eec3296860b94ac20bb8ed807725b88f6adfab3f343df592afd975f5f86/certifi-2026.11.20-py3-none-any.whl"

echo "== numpy, pillow y lo que piden (ruedas de Android del índice de Chaquopy, por versión y SHA-256)"
# Chaquopy las bajaría solo, pero sin comprobar nada: se bajan acá, se comprueban y Gradle instala de esta carpeta, sin internet
# (build.gradle.kts: --no-index --find-links). Son las ruedas que resolvió la compilación del 16/12/2026 para Python 3.13, en los
# dos ABI que se arman (arm64-v8a y x86_64). El índice no publica sumas: estas las calculó quien las bajó por primera vez.
RUEDAS_ANDROID="$(dirname "$0")/app/ruedas-android"
mkdir -p "$RUEDAS_ANDROID"
while read -r SUMA PAQUETE ARCHIVO; do
  bajar "$SUMA" "$RUEDAS_ANDROID/$ARCHIVO" "https://chaquo.com/pypi-13.1/$PAQUETE/$ARCHIVO"
done <<'RUEDAS_LISTA'
7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7 chaquopy-freetype chaquopy_freetype-2.9.1-2-py3-none-android_21_arm64_v8a.whl
811547210b01eefb0fb850fd35bd27b53a00a76b9466b8c03e049b7e8175004b chaquopy-libcxx chaquopy_libcxx-180000-0-py3-none-android_24_arm64_v8a.whl
0b4caed1147f2a19707d4ba730afea57f7b8f2d8c046d8a48cf49377741c4604 chaquopy-libgfortran chaquopy_libgfortran-4.9-0-py3-none-android_21_arm64_v8a.whl
5555be57a2633fb5a3c0c810e89c8b705c471e3dabd95aa596fc7fdd48322728 chaquopy-libjpeg chaquopy_libjpeg-1.5.3-1-py3-none-android_21_arm64_v8a.whl
1e8e67a4f9e2fcde384890678bafbf7ffefe7b2cb4887e5c2996ba7607f4324c chaquopy-openblas chaquopy_openblas-0.2.20-5-py3-none-android_21_arm64_v8a.whl
05db9adc14aa49f075a5ea5c59559c361e54efd926f321eddd3b37e2fd05b721 numpy numpy-1.26.2-0-cp313-cp313-android_24_arm64_v8a.whl
0d380685ae11d55ab6ac8152b1eb79999913c458f412fa50d7cc9157558bd174 pillow pillow-11.0.0-0-cp313-cp313-android_24_arm64_v8a.whl
831e0fd721d132b7b04946399d714de9945acc56dffa34f3c037592cb17c8de1 chaquopy-freetype chaquopy_freetype-2.9.1-2-py3-none-android_21_x86_64.whl
dd56e48a66d08e352a1aacb6e3e9ff50788ae1b140b30bbd33d8bbb6854390c4 chaquopy-libcxx chaquopy_libcxx-180000-0-py3-none-android_24_x86_64.whl
375b3f8949f1826a969586fa529178f469f5e86565896be201264cf7faa35ee8 chaquopy-libgfortran chaquopy_libgfortran-4.9-0-py3-none-android_21_x86_64.whl
0ae61fe258eb17a34e66fb6b1c233eb6c5e6a8854e0900a1806422e9f5625a86 chaquopy-libjpeg chaquopy_libjpeg-1.5.3-1-py3-none-android_21_x86_64.whl
6b258351c0ce1229f71057808f51117ab96c291d3ef1887a92e1d5fb75d319be chaquopy-openblas chaquopy_openblas-0.2.20-5-py3-none-android_21_x86_64.whl
5b24863b756d2a0adc0405a7c1a74f9acfd7c3aa66b920c8760daafc12a26da7 numpy numpy-1.26.2-0-cp313-cp313-android_24_x86_64.whl
5a9a22a405d55126efa6dad46d700e118ec2ff177d9a793050336d54fc0ed55b pillow pillow-11.0.0-0-cp313-cp313-android_24_x86_64.whl
RUEDAS_LISTA

echo "== ONNX Runtime para Android (la IA del teléfono)"
LIBS="$(dirname "$0")/app/libs"
mkdir -p "$LIBS"
curl -fsSL --retry 3 --max-time 900 -o "$LIBS/onnxruntime-android-1.32.0.aar" "$ORT_AAR_URL"
[ "$(stat -c %s "$LIBS/onnxruntime-android-1.32.0.aar")" = "$ORT_AAR_BYTES" ] || { echo "el .aar de ONNX Runtime no pesa $ORT_AAR_BYTES bytes" >&2; exit 1; }
[ "$(sha1sum "$LIBS/onnxruntime-android-1.32.0.aar" | cut -d' ' -f1)" = "$ORT_AAR_SHA1" ] || { echo "la SHA-1 del .aar de ONNX Runtime no es la que publica Maven Central: no lo uso" >&2; exit 1; }
ORT_SHA256_BAJADO="$(sha256sum "$LIBS/onnxruntime-android-1.32.0.aar" | cut -d' ' -f1)"
if [ -n "$ORT_AAR_SHA256" ]; then
  [ "$ORT_SHA256_BAJADO" = "$ORT_AAR_SHA256" ] || { echo "la SHA-256 del .aar de ONNX Runtime no es $ORT_AAR_SHA256: no lo uso" >&2; exit 1; }
else
  echo "::warning title=Falta anotar la SHA-256 de ONNX Runtime::Comprobado por su SHA-1 de Maven Central. Anotá en android/obtener-recursos.sh ORT_AAR_SHA256=\"$ORT_SHA256_BAJADO\""
fi

echo "== letras"
mkdir -p "$ASSETS/letras" "$TRABAJO/liberation" "$TRABAJO/dejavu"
bajar "$LIBERATION_SHA256" "$TRABAJO/liberation.tar.gz" "$LIBERATION_URL"
bajar "$DEJAVU_SHA256" "$TRABAJO/dejavu.tar.bz2" "$DEJAVU_URL"
tar -xzf "$TRABAJO/liberation.tar.gz" -C "$TRABAJO/liberation" --strip-components=1
tar -xjf "$TRABAJO/dejavu.tar.bz2" -C "$TRABAJO/dejavu" --strip-components=1
# las que busca motor/letras.py (ARCHIVOS), sin las cursivas ni las monoespaciadas: pesan y no se piden
for f in LiberationSans-Regular LiberationSans-Bold LiberationSerif-Regular LiberationSerif-Bold; do
  cp "$TRABAJO/liberation/$f.ttf" "$ASSETS/letras/"
done
for f in DejaVuSans DejaVuSans-Bold DejaVuSansCondensed-Bold DejaVuSerif DejaVuSerif-Bold; do
  cp "$TRABAJO/dejavu/ttf/$f.ttf" "$ASSETS/letras/"
done
cp "$TRABAJO/liberation/LICENSE" "$ASSETS/letras/LICENCIA-Liberation.txt"
cp "$TRABAJO/dejavu/LICENSE" "$ASSETS/letras/LICENCIA-DejaVu.txt"
# Las que Windows trae y Linux no: motor/letras.py las busca después de las de Windows y de las Liberation (que ya están). Arial y
# Times se resuelven con las Liberation antes de llegar a Arimo y Tinos, por eso esas dos no se traen. Todas con licencia OFL 1.1,
# de un commit fijo de cada repositorio. Las sumas las calculó quien las bajó por primera vez (17/12/2026).
RAW_NOTO="https://raw.githubusercontent.com/googlefonts/noto-fonts/ffebf8c1ee449e544955a7e813c54f9b73848eac"
RAW_GELASIO="https://raw.githubusercontent.com/SorkinType/Gelasio/7ab20e7e5c42791e603b9ee3201a0b49849cfdb2"
RAW_ANTON="https://raw.githubusercontent.com/google/fonts/ff5f6bca9517e1875f133deba6cc680c1212a936/ofl/anton"
RAW_OSWALD="https://raw.githubusercontent.com/googlefonts/OswaldFont/89795261ac9eeb9aa8cd99f43982c4e4b0e53261"
bajar b85c38ecea8a7cfb39c24e395a4007474fa5a4fc864f6ee33309eb4948d232d5 "$ASSETS/letras/NotoSans-Regular.ttf" "$RAW_NOTO/hinted/ttf/NotoSans/NotoSans-Regular.ttf"
bajar c976e4b1b99edc88775377fcc21692ca4bfa46b6d6ca6522bfda505b28ff9d6a "$ASSETS/letras/NotoSans-Bold.ttf" "$RAW_NOTO/hinted/ttf/NotoSans/NotoSans-Bold.ttf"
bajar 48c797fbe0e07c48a18cb962e7bdfa23f19618327dddf54093265328dc9eb39d "$ASSETS/letras/Gelasio-Regular.ttf" "$RAW_GELASIO/fonts/ttf/Gelasio-Regular.ttf"
bajar a4ba3a92350ebb031da0cb47630ac49eb265082ca1bc0450442f4a83ab947cab "$ASSETS/letras/Anton-Regular.ttf" "$RAW_ANTON/Anton-Regular.ttf"
bajar eb7d46f856dd57f18a8c03d033c57802692bf127f01dbd95ba8984338e6b5135 "$ASSETS/letras/Oswald-Bold.ttf" "$RAW_OSWALD/fonts/ttf/Oswald-Bold.ttf"
bajar 0dab92d0544f7b233403f14b84a663bdbfa746982eda629e7f4f9ffe1b036feb "$ASSETS/letras/LICENCIA-NotoSans.txt" "$RAW_NOTO/LICENSE"
bajar b393cb01867c919b44381512120dc3e4c954c7b47e2035c405f3a324799a4d29 "$ASSETS/letras/LICENCIA-Gelasio.txt" "$RAW_GELASIO/OFL.txt"
bajar ee67e6ee22790b7929f1a3769ca2801d565c64b5a9096942c1adf5596de9c9e4 "$ASSETS/letras/LICENCIA-Anton.txt" "$RAW_ANTON/OFL.txt"
bajar 0fd731a904b729a4e02eaf5e8ebd06783edd9abe400e8882760160230675b652 "$ASSETS/letras/LICENCIA-Oswald.txt" "$RAW_OSWALD/OFL.txt"
ls -l "$ASSETS/letras"

echo "== modelo de whisper"
mkdir -p "$ASSETS/modelos"
bajar "$MODELO_SHA256" "$ASSETS/modelos/ggml-base.bin" "$MODELO_URL"
[ "$(stat -c %s "$ASSETS/modelos/ggml-base.bin")" = "$MODELO_BYTES" ] || { echo "el modelo no pesa $MODELO_BYTES bytes" >&2; exit 1; }
{ echo "Liberation Fonts 2.1.5 ($LIBERATION_SHA256)"; echo "DejaVu Fonts 2.37 ($DEJAVU_SHA256)"
  echo "whisper.cpp ggml-base.bin, revisión 5359861c739e955e79d9a303bcbc70fb988958b1 ($MODELO_SHA256)"
  echo "ONNX Runtime para Android 1.32.0 (SHA-256 $ORT_SHA256_BAJADO)"; } > "$ASSETS/recursos-versiones.txt"
cat "$ASSETS/recursos-versiones.txt"
