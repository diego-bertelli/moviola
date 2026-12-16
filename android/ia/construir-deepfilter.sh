#!/usr/bin/env bash
# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
#
# Arma deep-filter (DeepFilterNet 0.5.6, la misma versión que instala la computadora: «Limpiar la voz (IA)») para Android, como
# un programa que la app EJECUTA desde su carpeta de bibliotecas nativas: libdeep-filter.so. Trae su modelo adentro.
#
#   ANDROID_NDK_HOME=/ruta/al/ndk  android/ia/construir-deepfilter.sh <abi> <carpeta-de-salida>        abi: arm64-v8a | x86_64
#
# Hace falta: git, y Rust 1.97.0 con el destino de Android (rustup target add aarch64-linux-android x86_64-linux-android).
# El código va por la suma de git de su commit; las bibliotecas de Rust, por las sumas de su Cargo.lock (cargo las comprueba).
#
# Un cambio sobre la versión 0.5.6: su Cargo.lock fija «time» 0.3.28, que no compila con Rust 1.80 o más nuevo (error E0282, un
# cambio de Rust en cómo deduce los tipos). Se sube SOLO ese paquete, a 0.3.36 (con sus dos ayudantes, time-core 0.1.2 y
# time-macros 0.2.18), con «cargo update --precise». Comprobado en Linux: así compila, y el deep-filter que sale da el mismo
# audio que el oficial (el que baja el instalador) con una diferencia máxima de 1 en 32768 (de un compilador a otro).
#
# EXPERIMENTO: compilado para Linux con estas mismas opciones, pero todavía NO para Android. El flujo de Actions lo corre aparte
# y no frena: si no sale, el APK va sin «Limpiar la voz» (como hasta ahora) y la corrida lo avisa.
set -euo pipefail

ABI="${1:?uso: construir-deepfilter.sh <arm64-v8a|x86_64> <carpeta-de-salida>}"
SALIDA="$(mkdir -p "${2:?falta la carpeta de salida}" && cd "$2" && pwd)"
NDK="${ANDROID_NDK_HOME:?falta ANDROID_NDK_HOME}"
API=24

DF_URL="https://github.com/Rikorose/DeepFilterNet.git"
DF_COMMIT="978576aa8400552a4ce9730838c635aa30db5e61"        # la etiqueta v0.5.6
TIME_VERSION="0.3.36"

case "$ABI" in
  arm64-v8a) TRIPLE=aarch64-linux-android ;;
  x86_64)    TRIPLE=x86_64-linux-android ;;
  *) echo "abi desconocida: $ABI" >&2; exit 2 ;;
esac
DESTINO="${RUST_DESTINO:-$TRIPLE}"          # (solo las pruebas de esta receta lo cambian, para armarlo en Linux)
TC="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
CC="$TC/${TRIPLE}${API}-clang"
[ -x "$CC" ] || { echo "no encuentro $CC" >&2; exit 1; }

TRABAJO="$(mktemp -d)"
trap 'rm -rf "$TRABAJO"' EXIT

traer() {   # traer <url> <commit> <carpeta>: baja EXACTAMENTE ese commit y comprueba que es el que se pidió
  git init -q "$3"
  git -C "$3" remote add origin "$1"
  git -C "$3" fetch -q --depth 1 origin "$2" || git -C "$3" fetch -q origin
  git -C "$3" checkout -q "$2"
  [ "$(git -C "$3" rev-parse HEAD)" = "$2" ] || { echo "el commit de $1 no es $2" >&2; exit 1; }
}

echo "== DeepFilterNet ($ABI)"
traer "$DF_URL" "$DF_COMMIT" "$TRABAJO/df"
cd "$TRABAJO/df"
cargo update -p time --precise "$TIME_VERSION"
grep -A1 '^name = "time"$' Cargo.lock | grep -q "version = \"$TIME_VERSION\"" || { echo "no quedó time $TIME_VERSION" >&2; exit 1; }

# El enlazador y el compilador de C del NDK para ese destino (alguna biblioteca de Rust compila un poco de C), y páginas de
# 16 KB (Android 15 las pide en los teléfonos que las usan).
VAR="$(echo "$DESTINO" | tr 'a-z-' 'A-Z_')"
export "CARGO_TARGET_${VAR}_LINKER=$CC"
export "CC_${DESTINO//-/_}=$CC" "AR_${DESTINO//-/_}=$TC/llvm-ar"
export RUSTFLAGS="-C link-arg=-Wl,-z,max-page-size=16384"
cargo build --release --locked --target "$DESTINO" -p deep_filter --bin deep-filter --features "bin tract wav-utils transforms"

cp "target/$DESTINO/release/deep-filter" "$SALIDA/libdeep-filter.so"
"$TC/llvm-strip" "$SALIDA/libdeep-filter.so"

echo "== comprobaciones"
"$TC/llvm-readelf" -h "$SALIDA/libdeep-filter.so" | grep -E "Class|Machine|Type"
pedidas="$("$TC/llvm-readelf" -d "$SALIDA/libdeep-filter.so" | sed -n 's/.*(NEEDED).*\[\(.*\)\].*/\1/p')"
echo "$pedidas"
if echo "$pedidas" | grep -vxE 'lib(c|m|dl|log)\.so' | grep .; then
  echo "deep-filter pide, para arrancar, esas bibliotecas (arriba), que el teléfono no tiene" >&2; exit 1
fi
( cd "$SALIDA" && sha256sum libdeep-filter.so | tee SHA256SUMS )
echo "DeepFilterNet $DF_COMMIT (v0.5.6), con time $TIME_VERSION; Rust $(rustc --version | cut -d' ' -f2)" > "$SALIDA/VERSIONES.txt"
cat "$SALIDA/VERSIONES.txt"
