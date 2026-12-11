#!/usr/bin/env bash
# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
#
# Arma whisper-cli (whisper.cpp) para Android con el NDK, como programa que la app EJECUTA desde su carpeta de bibliotecas nativas
# (por eso se llama libwhisper-cli.so, igual que libffmpeg.so). Es el programa que Moviola usa para transcribir el audio y armar
# los subtítulos. Lo corre el flujo de GitHub Actions; también anda en cualquier Linux con el NDK y cmake.
#
#   ANDROID_NDK_HOME=/ruta/al/ndk  android/whisper/construir.sh <abi> <carpeta-de-salida>        abi: arm64-v8a | x86_64
#
# Es la MISMA versión de whisper.cpp que usan el instalador de Windows y «moviola-componentes» en Linux (b5454, la que se probó con
# las opciones que Moviola le pasa). El código se baja por el commit exacto (el contenido manda: si no coincide, se aborta).
# Sale sin OpenMP, sin SDL y sin red; solo CPU (en el teléfono la placa de video no se usa).
set -euo pipefail

ABI="${1:?uso: construir.sh <arm64-v8a|x86_64> <carpeta-de-salida>}"
SALIDA="$(mkdir -p "${2:?falta la carpeta de salida}" && cd "$2" && pwd)"
NDK="${ANDROID_NDK_HOME:?falta ANDROID_NDK_HOME}"
API=24

WHISPER_URL="https://github.com/ggml-org/whisper.cpp.git"
WHISPER_ETIQUETA="b5454"
WHISPER_COMMIT="d1be6fde11ac6e0407606b4e42fe72d34add8037"

TC="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
case "$ABI" in
  arm64-v8a) EXTRA=() ;;
  # Sin las extensiones de CPU que ggml activa por su cuenta (AVX2, FMA...): el emulador y las x86 viejas tienen que poder correrlo.
  x86_64)    EXTRA=(-DGGML_AVX=OFF -DGGML_AVX2=OFF -DGGML_AVX512=OFF -DGGML_FMA=OFF -DGGML_F16C=OFF -DGGML_BMI2=OFF) ;;
  *) echo "ABI desconocida: $ABI" >&2; exit 2 ;;
esac
[ -f "$NDK/build/cmake/android.toolchain.cmake" ] || { echo "no encuentro el archivo de herramientas de CMake en $NDK" >&2; exit 2; }

TRABAJO="$(mktemp -d)"
trap 'rm -rf "$TRABAJO"' EXIT

echo "== whisper.cpp $WHISPER_ETIQUETA ($ABI)"
git init -q "$TRABAJO/whisper"
git -C "$TRABAJO/whisper" remote add origin "$WHISPER_URL"
git -C "$TRABAJO/whisper" fetch -q --depth 1 origin "$WHISPER_COMMIT" || git -C "$TRABAJO/whisper" fetch -q origin
git -C "$TRABAJO/whisper" checkout -q "$WHISPER_COMMIT"
[ "$(git -C "$TRABAJO/whisper" rev-parse HEAD)" = "$WHISPER_COMMIT" ] || { echo "el commit de whisper.cpp no es $WHISPER_COMMIT" >&2; exit 1; }

cmake -S "$TRABAJO/whisper" -B "$TRABAJO/armado" \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" -DANDROID_ABI="$ABI" -DANDROID_PLATFORM="android-$API" \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
  -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=ON -DWHISPER_SDL2=OFF \
  -DGGML_OPENMP=OFF -DGGML_NATIVE=OFF \
  -DCMAKE_EXE_LINKER_FLAGS="-Wl,-z,max-page-size=16384" \
  "${EXTRA[@]}"
cmake --build "$TRABAJO/armado" --target whisper-cli -j"$(nproc)"

BIN="$(find "$TRABAJO/armado" -type f -name whisper-cli | head -1)"
[ -n "$BIN" ] || { echo "no salió whisper-cli" >&2; exit 1; }
cp "$BIN" "$SALIDA/libwhisper-cli.so"
"$TC/llvm-strip" "$SALIDA/libwhisper-cli.so"

echo "== comprobaciones ($ABI)"
"$TC/llvm-readelf" -h "$SALIDA/libwhisper-cli.so" | grep -E "Type|Machine"
# páginas de 16 KB: ningún segmento cargable alineado a menos de 0x4000
if "$TC/llvm-readelf" -lW "$SALIDA/libwhisper-cli.so" | awk '$1=="LOAD" {print $NF}' | grep -qE '^0x1000$'; then
  echo "libwhisper-cli.so tiene segmentos alineados a 4 KB: no sirve para páginas de 16 KB" >&2; exit 1
fi
# solo bibliotecas que Android trae: nada de libc++_shared.so ni de libomp.so, que no están en la app
"$TC/llvm-readelf" -d "$SALIDA/libwhisper-cli.so" | grep NEEDED | tee "$TRABAJO/necesita.txt"
if grep -qvE 'lib(c|m|dl|log|android)\.so' "$TRABAJO/necesita.txt"; then
  echo "whisper-cli pide una biblioteca que la app no trae (arriba, cuál)" >&2; exit 1
fi
( cd "$SALIDA" && sha256sum libwhisper-cli.so | tee SHA256SUMS )
echo "whisper.cpp $WHISPER_ETIQUETA ($WHISPER_COMMIT), $ABI, sin OpenMP, solo CPU" > "$SALIDA/VERSIONES.txt"
