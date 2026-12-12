#!/usr/bin/env bash
# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
#
# Arma qjs (QuickJS, de Fabrice Bellard, licencia MIT) para Android con el NDK, como programa que la app EJECUTA desde su carpeta
# de bibliotecas nativas (por eso se llama libqjs.so). Es el motor de JavaScript que yt-dlp necesita para YouTube. Lo corre el
# flujo de GitHub Actions; también anda en cualquier Linux con el NDK, make y gcc.
#
#   ANDROID_NDK_HOME=/ruta/al/ndk  android/quickjs/construir.sh <abi> <carpeta-de-salida>        abi: arm64-v8a | x86_64
#
# El código se baja por el commit exacto (el contenido manda: si no coincide, se aborta). Sin Intl ni Temporal: no hacen falta y
# pesan.
set -euo pipefail

ABI="${1:?uso: construir.sh <arm64-v8a|x86_64> <carpeta-de-salida>}"
SALIDA="$(mkdir -p "${2:?falta la carpeta de salida}" && cd "$2" && pwd)"
NDK="${ANDROID_NDK_HOME:?falta ANDROID_NDK_HOME}"
API=24

QUICKJS_URL="https://github.com/bellard/quickjs.git"
QUICKJS_COMMIT="1febd3c32a91a246a452428b33020a4a5ebc2c21"      # versión 2026-06-04

TC="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
case "$ABI" in
  arm64-v8a) CC="$TC/aarch64-linux-android$API-clang" ;;
  x86_64)    CC="$TC/x86_64-linux-android$API-clang" ;;
  *) echo "ABI desconocida: $ABI" >&2; exit 2 ;;
esac
[ -x "$CC" ] || { echo "no encuentro el compilador $CC" >&2; exit 2; }

TRABAJO="$(mktemp -d)"
trap 'rm -rf "$TRABAJO"' EXIT

echo "== QuickJS ($ABI)"
git init -q "$TRABAJO/quickjs"
git -C "$TRABAJO/quickjs" remote add origin "$QUICKJS_URL"
git -C "$TRABAJO/quickjs" fetch -q --depth 1 origin "$QUICKJS_COMMIT" || git -C "$TRABAJO/quickjs" fetch -q origin
git -C "$TRABAJO/quickjs" checkout -q "$QUICKJS_COMMIT"
[ "$(git -C "$TRABAJO/quickjs" rev-parse HEAD)" = "$QUICKJS_COMMIT" ] || { echo "el commit de QuickJS no es $QUICKJS_COMMIT" >&2; exit 1; }

# CROSS_PREFIX hace que el Makefile arme primero, con el gcc de la PC, la herramienta que genera repl.c
make -C "$TRABAJO/quickjs" -j"$(nproc)" qjs \
  CROSS_PREFIX="$TC/llvm-" CC="$CC" HOST_CC=gcc CONFIG_CLANG= CONFIG_TEMPORAL_INTL= \
  LIBS="-lm -ldl" LDFLAGS="-Wl,-z,max-page-size=16384"

cp "$TRABAJO/quickjs/qjs" "$SALIDA/libqjs.so"
"$TC/llvm-strip" "$SALIDA/libqjs.so"
cp "$TRABAJO/quickjs/LICENSE" "$SALIDA/LICENCIA-QuickJS.txt"

echo "== comprobaciones ($ABI)"
"$TC/llvm-readelf" -h "$SALIDA/libqjs.so" | grep -E "Type|Machine"
if "$TC/llvm-readelf" -lW "$SALIDA/libqjs.so" | awk '$1=="LOAD" {print $NF}' | grep -qE '^0x1000$'; then
  echo "libqjs.so tiene segmentos alineados a 4 KB: no sirve para páginas de 16 KB" >&2; exit 1
fi
"$TC/llvm-readelf" -d "$SALIDA/libqjs.so" | grep NEEDED | tee "$TRABAJO/necesita.txt"
if grep -qvE 'lib(c|m|dl|log|android)\.so' "$TRABAJO/necesita.txt"; then
  echo "qjs pide una biblioteca que la app no trae (arriba, cuál)" >&2; exit 1
fi
( cd "$SALIDA" && sha256sum libqjs.so | tee SHA256SUMS )
echo "QuickJS 2026-06-04 ($QUICKJS_COMMIT), $ABI, sin Intl ni Temporal" > "$SALIDA/VERSIONES.txt"
