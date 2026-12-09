#!/usr/bin/env bash
# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
#
# Arma ffmpeg y ffprobe para Android con el NDK, como programas que la app EJECUTA desde su carpeta de bibliotecas nativas
# (por eso se llaman libffmpeg.so y libffprobe.so). Lo corre el flujo de GitHub Actions; también anda en cualquier Linux con el NDK.
#
#   ANDROID_NDK_HOME=/ruta/al/ndk  android/ffmpeg/construir.sh <abi> <carpeta-de-salida>        abi: arm64-v8a | x86_64
#
# Hace falta: git, make, pkg-config, nasm (solo x86_64). Todo lo que se baja va por la SUMA DE GIT de un commit escrito acá (el
# contenido manda: si el commit no coincide, se aborta). Sale con x264 (GPL) y sin red: ffmpeg solo lee archivos.
set -euo pipefail

ABI="${1:?uso: construir.sh <arm64-v8a|x86_64> <carpeta-de-salida>}"
SALIDA="$(mkdir -p "${2:?falta la carpeta de salida}" && cd "$2" && pwd)"
NDK="${ANDROID_NDK_HOME:?falta ANDROID_NDK_HOME}"
API=24

# Versiones fijas (las que se probaron). Etiqueta de FFmpeg: n9.1.
FFMPEG_URL="https://github.com/FFmpeg/FFmpeg.git"
FFMPEG_COMMIT="9d106a4c5a139fac2a62c349817017191217a9d8"
X264_URL="https://code.videolan.org/videolan/x264.git"
X264_COMMIT="b35605ace3ddf7c1a5d67a2eb553f034aef41d55"

TC="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
case "$ABI" in
  arm64-v8a) TRIPLE=aarch64-linux-android; ARCH=aarch64; HOST=aarch64-linux ;;
  x86_64)    TRIPLE=x86_64-linux-android;  ARCH=x86_64;  HOST=x86_64-linux ;;
  *) echo "ABI desconocida: $ABI" >&2; exit 2 ;;
esac
CC="$TC/${TRIPLE}${API}-clang"
CXX="$TC/${TRIPLE}${API}-clang++"
[ -x "$CC" ] || { echo "no encuentro $CC (¿ANDROID_NDK_HOME?)" >&2; exit 2; }

TRABAJO="$(mktemp -d)"
trap 'rm -rf "$TRABAJO"' EXIT
PREFIJO="$TRABAJO/instalado"
mkdir -p "$PREFIJO"

traer() {   # traer <url> <commit> <carpeta>: baja EXACTAMENTE ese commit y comprueba que es el que se pidió
  git init -q "$3"
  git -C "$3" remote add origin "$1"
  git -C "$3" fetch -q --depth 1 origin "$2" || git -C "$3" fetch -q origin
  git -C "$3" checkout -q "$2"
  [ "$(git -C "$3" rev-parse HEAD)" = "$2" ] || { echo "el commit de $1 no es $2" >&2; exit 1; }
}

echo "== x264 ($ABI)"
traer "$X264_URL" "$X264_COMMIT" "$TRABAJO/x264"
( cd "$TRABAJO/x264"
  CC="$CC" AR="$TC/llvm-ar" RANLIB="$TC/llvm-ranlib" STRIP="$TC/llvm-strip" \
  ./configure --host="$HOST" --prefix="$PREFIJO" --enable-static --enable-pic --disable-cli --disable-opencl \
              --disable-swscale --disable-lavf --disable-ffms --disable-gpac --disable-lsmash \
              --extra-ldflags="-Wl,-z,max-page-size=16384"
  make -j"$(nproc)"
  make install )

echo "== FFmpeg ($ABI)"
traer "$FFMPEG_URL" "$FFMPEG_COMMIT" "$TRABAJO/ffmpeg"
( cd "$TRABAJO/ffmpeg"
  export PKG_CONFIG_LIBDIR="$PREFIJO/lib/pkgconfig" PKG_CONFIG_PATH=""
  ./configure --prefix="$PREFIJO" \
    --enable-cross-compile --target-os=android --arch="$ARCH" \
    --cc="$CC" --cxx="$CXX" --ar="$TC/llvm-ar" --nm="$TC/llvm-nm" --ranlib="$TC/llvm-ranlib" --strip="$TC/llvm-strip" \
    --pkg-config=pkg-config --pkg-config-flags=--static \
    --enable-gpl --enable-version3 --enable-libx264 \
    --enable-pic --enable-static --disable-shared \
    --disable-doc --disable-debug --disable-ffplay --disable-network --disable-autodetect \
    --extra-cflags="-I$PREFIJO/include" --extra-ldflags="-L$PREFIJO/lib -Wl,-z,max-page-size=16384"
  make -j"$(nproc)"
  "$TC/llvm-strip" ffmpeg ffprobe
  cp ffmpeg "$SALIDA/libffmpeg.so"
  cp ffprobe "$SALIDA/libffprobe.so" )

echo "== comprobaciones"
for f in libffmpeg.so libffprobe.so; do
  echo "-- $f"
  "$TC/llvm-readelf" -h "$SALIDA/$f" | grep -E "Type|Machine"
  # páginas de 16 KB: ningún segmento cargable alineado a menos de 0x4000
  if "$TC/llvm-readelf" -lW "$SALIDA/$f" | awk '$1=="LOAD" {print $NF}' | grep -qE '^0x1000$'; then
    echo "$f tiene segmentos alineados a 4 KB: no sirve para páginas de 16 KB" >&2; exit 1
  fi
  "$TC/llvm-readelf" -d "$SALIDA/$f" | grep NEEDED
done
( cd "$SALIDA" && sha256sum libffmpeg.so libffprobe.so | tee SHA256SUMS )
echo "FFmpeg $FFMPEG_COMMIT, x264 $X264_COMMIT, $ABI" > "$SALIDA/VERSIONES.txt"
