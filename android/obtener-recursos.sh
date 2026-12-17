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
ls -l "$ASSETS/letras"

echo "== modelo de whisper"
mkdir -p "$ASSETS/modelos"
bajar "$MODELO_SHA256" "$ASSETS/modelos/ggml-base.bin" "$MODELO_URL"
[ "$(stat -c %s "$ASSETS/modelos/ggml-base.bin")" = "$MODELO_BYTES" ] || { echo "el modelo no pesa $MODELO_BYTES bytes" >&2; exit 1; }
{ echo "Liberation Fonts 2.1.5 ($LIBERATION_SHA256)"; echo "DejaVu Fonts 2.37 ($DEJAVU_SHA256)"
  echo "whisper.cpp ggml-base.bin, revisión 5359861c739e955e79d9a303bcbc70fb988958b1 ($MODELO_SHA256)"
  echo "ONNX Runtime para Android 1.32.0 (SHA-256 $ORT_SHA256_BAJADO)"; } > "$ASSETS/recursos-versiones.txt"
cat "$ASSETS/recursos-versiones.txt"
