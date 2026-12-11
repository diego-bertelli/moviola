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
# Hace falta: git, make, pkg-config, curl, tar, xz, cmake, nasm (solo x86_64). Lo que se baja con git va por la SUMA DE GIT de
# un commit escrito acá, y lo que se baja como archivo, por su SHA-256 (el contenido manda: si no coincide, se aborta).
# Sale con x264 (GPL), LAME (MP3) y zlib (la del propio Android: sin ella no hay PNG), y sin red: ffmpeg solo lee archivos.
#
# CON_TEXTO=1 (lo normal) suma FreeType, HarfBuzz, FriBidi y libass: los filtros drawtext (escribir texto) y ass (quemar
# subtítulos). Con CON_TEXTO=0 sale sin ellos. Esa parte se comprobó armándola en Linux con estas mismas versiones y opciones
# (y corriendo las pruebas de texto y de subtítulos de Moviola contra el resultado), pero NO compilando para Android: si falla
# ahí, el flujo de Actions reintenta con CON_TEXTO=0 y avisa.
#
# Lo que TODAVÍA le falta para igualar al FFmpeg de la PC, y qué deja de andar sin cada cosa (motor/capacidades.py lo explica
# en pantalla): zimg (videos HDR: zscale), libopus, libvorbis, libvpx, x265, SVT-AV1 (exportar Opus, OGG, WebM, H.265, AV1),
# dav1d (leer AV1), vid.stab (estabilizar), rubberband (velocidad sin cambiar el tono).
set -euo pipefail

ABI="${1:?uso: construir.sh <arm64-v8a|x86_64> <carpeta-de-salida>}"
SALIDA="$(mkdir -p "${2:?falta la carpeta de salida}" && cd "$2" && pwd)"
NDK="${ANDROID_NDK_HOME:?falta ANDROID_NDK_HOME}"
API=24
CON_TEXTO="${CON_TEXTO:-1}"

# Versiones fijas (las que se probaron). Etiqueta de FFmpeg: n9.1.
FFMPEG_URL="https://github.com/FFmpeg/FFmpeg.git"
FFMPEG_COMMIT="74e4393595cf2b5857f0da925c4e0dd74ea306e5"
X264_URL="https://code.videolan.org/videolan/x264.git"
X264_COMMIT="b35605ace3ddf7c1a5d67a2eb553f034aef41d55"
# LAME 3.100 (MP3): no tiene repositorio git oficial; es el archivo de la publicación, por su suma. El segundo lugar es la copia
# del archivo original que guarda Ubuntu (los mismos bytes: la misma suma).
LAME_URLS="https://downloads.sourceforge.net/project/lame/lame/3.100/lame-3.100.tar.gz http://archive.ubuntu.com/ubuntu/pool/main/l/lame/lame_3.100.orig.tar.gz"
LAME_SHA256="ddfe36cab873794038ae2c1210557ad34857a4b6bdc515785d1da9e175b1da1e"
# Para el texto y los subtítulos. FreeType 2.14.3 y HarfBuzz 15.2.0, por el commit de su etiqueta (el commit, no el objeto de la
# etiqueta); FriBidi 1.0.18 y libass 0.17.5, por el archivo de su publicación en GitHub (trae el configure ya armado).
FREETYPE_URL="https://github.com/freetype/freetype.git"
FREETYPE_COMMIT="0a0221a1347e2f1e07c395263540026e9a0aa7c7"
HARFBUZZ_URL="https://github.com/harfbuzz/harfbuzz.git"
HARFBUZZ_COMMIT="ed51d202cfd0c29372d3ee056eb0dc715688a410"
FRIBIDI_URL="https://github.com/fribidi/fribidi/releases/download/v1.0.18/fribidi-1.0.18.tar.xz"
FRIBIDI_SHA256="1de5e8073d035388b71d0b2d452b1da1f8caeea8a7702997b401fe1b6250727f"
LIBASS_URL="https://github.com/libass/libass/releases/download/0.17.5/libass-0.17.5.tar.xz"
LIBASS_SHA256="2dca25c0e0c837ddf00b52011b3f82cac1e4ddd3ad018227806b0c2288864acc"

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
export PKG_CONFIG_LIBDIR="$PREFIJO/lib/pkgconfig" PKG_CONFIG_PATH=""      # solo lo que se arma acá: nada de la máquina que compila
HERRAMIENTAS=(CC="$CC" CXX="$CXX" AR="$TC/llvm-ar" RANLIB="$TC/llvm-ranlib" STRIP="$TC/llvm-strip" NM="$TC/llvm-nm")

traer() {   # traer <url> <commit> <carpeta>: baja EXACTAMENTE ese commit y comprueba que es el que se pidió
  git init -q "$3"
  git -C "$3" remote add origin "$1"
  git -C "$3" fetch -q --depth 1 origin "$2" || git -C "$3" fetch -q origin
  git -C "$3" checkout -q "$2"
  [ "$(git -C "$3" rev-parse HEAD)" = "$2" ] || { echo "el commit de $1 no es $2" >&2; exit 1; }
}

bajar() {   # bajar <sha256> <destino> <url>...: prueba cada dirección hasta que una entregue EXACTAMENTE ese archivo
  local suma="$1" destino="$2"; shift 2
  for url in "$@"; do
    if curl -fsSL --retry 3 --max-time 300 -o "$destino" "$url" && [ "$(sha256sum "$destino" | cut -d' ' -f1)" = "$suma" ]; then
      return 0
    fi
    echo "no sirvió $url" >&2
  done
  echo "no pude bajar $(basename "$destino") con la suma $suma" >&2; exit 1
}

echo "== LAME ($ABI)"
# shellcheck disable=SC2086
bajar "$LAME_SHA256" "$TRABAJO/lame.tar.gz" $LAME_URLS
mkdir "$TRABAJO/lame" && tar -xzf "$TRABAJO/lame.tar.gz" -C "$TRABAJO/lame" --strip-components=1
( cd "$TRABAJO/lame"
  # sin el programa (solo la biblioteca) y sin su decodificador (FFmpeg decodifica MP3 solo).
  # --host con el nombre completo de Android ($TRIPLE), no «x86_64-linux»: este configure es de autoconf, y si el destino se
  # llama igual que la máquina que compila cree que NO está compilando para otro sistema e intenta ejecutar sus pruebas.
  env "${HERRAMIENTAS[@]}" ./configure --host="$TRIPLE" --prefix="$PREFIJO" --enable-static --disable-shared --with-pic --disable-frontend --disable-decoder
  make -j"$(nproc)"
  make install )

TEXTO=()
if [ "$CON_TEXTO" = "1" ]; then
  echo "== FreeType ($ABI)"      # con CMake y el archivo de herramientas del propio NDK; sin nada de afuera (ni zlib: usa la suya)
  traer "$FREETYPE_URL" "$FREETYPE_COMMIT" "$TRABAJO/freetype"
  cmake -S "$TRABAJO/freetype" -B "$TRABAJO/freetype/armado" \
    -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" -DANDROID_ABI="$ABI" -DANDROID_PLATFORM="android-$API" \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_INSTALL_PREFIX="$PREFIJO" \
    -DFT_DISABLE_ZLIB=TRUE -DFT_DISABLE_PNG=TRUE -DFT_DISABLE_BZIP2=TRUE -DFT_DISABLE_BROTLI=TRUE -DFT_DISABLE_HARFBUZZ=TRUE
  cmake --build "$TRABAJO/freetype/armado" -j"$(nproc)"
  cmake --install "$TRABAJO/freetype/armado"

  echo "== HarfBuzz ($ABI)"      # un solo archivo (src/harfbuzz.cc), compilado a mano: así no depende de meson ni de la biblioteca de C++
  traer "$HARFBUZZ_URL" "$HARFBUZZ_COMMIT" "$TRABAJO/harfbuzz"
  ( cd "$TRABAJO/harfbuzz"
    # shellcheck disable=SC2046
    "$CXX" -c -O2 -fPIC -std=c++17 -fno-exceptions -fno-rtti -fno-threadsafe-statics -DHAVE_FREETYPE=1 -DHAVE_PTHREAD=1 \
           -DHB_NO_PRAGMA_GCC_DIAGNOSTIC_ERROR $(pkg-config --cflags freetype2) -Isrc -o harfbuzz.o src/harfbuzz.cc
    if "$TC/llvm-nm" -u harfbuzz.o | grep -E "__cxa_|__gxx_|_Zn[wa]|_ZSt|_ZNSt"; then
      echo "HarfBuzz quedó pidiendo la biblioteca de C++ (arriba, qué): FFmpeg no la enlaza" >&2; exit 1
    fi
    "$TC/llvm-ar" rcs "$PREFIJO/lib/libharfbuzz.a" harfbuzz.o
    mkdir -p "$PREFIJO/include/harfbuzz" && cp src/hb.h src/hb-*.h "$PREFIJO/include/harfbuzz/"
    version="$(sed -n 's/^#define HB_VERSION_STRING "\(.*\)"/\1/p' src/hb-version.h)"
    printf '%s\n' "prefix=$PREFIJO" 'libdir=${prefix}/lib' 'includedir=${prefix}/include' '' 'Name: harfbuzz' \
           'Description: HarfBuzz' "Version: $version" 'Requires.private: freetype2' 'Libs: -L${libdir} -lharfbuzz' \
           'Libs.private: -lm' 'Cflags: -I${includedir}/harfbuzz' > "$PREFIJO/lib/pkgconfig/harfbuzz.pc" )

  echo "== FriBidi ($ABI)"       # solo la biblioteca: sus programas y su manual no hacen falta (y el manual no se puede armar al compilar para otro sistema)
  bajar "$FRIBIDI_SHA256" "$TRABAJO/fribidi.tar.xz" "$FRIBIDI_URL"
  mkdir "$TRABAJO/fribidi" && tar -xJf "$TRABAJO/fribidi.tar.xz" -C "$TRABAJO/fribidi" --strip-components=1
  ( cd "$TRABAJO/fribidi"
    env "${HERRAMIENTAS[@]}" ./configure --host="$TRIPLE" --prefix="$PREFIJO" --enable-static --disable-shared --with-pic --disable-debug --disable-deprecated
    make -C lib -j"$(nproc)"
    make -C lib install
    make install-pkgconfigDATA )

  echo "== libass ($ABI)"        # sin fontconfig: Moviola le da la letra en la carpeta de trabajo (fontsdir)
  bajar "$LIBASS_SHA256" "$TRABAJO/libass.tar.xz" "$LIBASS_URL"
  mkdir "$TRABAJO/libass" && tar -xJf "$TRABAJO/libass.tar.xz" -C "$TRABAJO/libass" --strip-components=1
  ( cd "$TRABAJO/libass"
    env "${HERRAMIENTAS[@]}" ./configure --host="$TRIPLE" --prefix="$PREFIJO" --enable-static --disable-shared --with-pic \
        --disable-fontconfig --disable-require-system-font-provider --disable-libunibreak
    make -j"$(nproc)"
    make install )
  TEXTO=(--enable-libfreetype --enable-libharfbuzz --enable-libfribidi --enable-libass)
fi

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
  ./configure --prefix="$PREFIJO" \
    --enable-cross-compile --target-os=android --arch="$ARCH" \
    --cc="$CC" --cxx="$CXX" --ar="$TC/llvm-ar" --nm="$TC/llvm-nm" --ranlib="$TC/llvm-ranlib" --strip="$TC/llvm-strip" \
    --pkg-config=pkg-config --pkg-config-flags=--static \
    --enable-gpl --enable-version3 --enable-libx264 --enable-libmp3lame --enable-zlib "${TEXTO[@]}" \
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
# que lo que se pidió haya entrado de verdad (configure a veces sigue de largo sin una biblioteca)
for parte in "--enable-libx264" "--enable-libmp3lame" "--enable-zlib"; do
  grep -q -- "$parte" "$TRABAJO/ffmpeg/ffbuild/config.mak" || { echo "FFmpeg quedó sin $parte" >&2; exit 1; }
done
grep -qE "^#define CONFIG_PNG_DECODER 1" "$TRABAJO/ffmpeg/config_components.h" || { echo "FFmpeg quedó sin PNG" >&2; exit 1; }
grep -qE "^#define CONFIG_LIBMP3LAME_ENCODER 1" "$TRABAJO/ffmpeg/config_components.h" || { echo "FFmpeg quedó sin MP3" >&2; exit 1; }
if [ "$CON_TEXTO" = "1" ]; then
  grep -qE "^#define CONFIG_DRAWTEXT_FILTER 1" "$TRABAJO/ffmpeg/config_components.h" || { echo "FFmpeg quedó sin drawtext" >&2; exit 1; }
  grep -qE "^#define CONFIG_ASS_FILTER 1" "$TRABAJO/ffmpeg/config_components.h" || { echo "FFmpeg quedó sin ass" >&2; exit 1; }
fi
( cd "$SALIDA" && sha256sum libffmpeg.so libffprobe.so | tee SHA256SUMS )
{ echo "FFmpeg $FFMPEG_COMMIT, x264 $X264_COMMIT, LAME 3.100 ($LAME_SHA256), zlib del sistema, $ABI"
  if [ "$CON_TEXTO" = "1" ]; then
    echo "con texto y subtítulos: FreeType $FREETYPE_COMMIT, HarfBuzz $HARFBUZZ_COMMIT, FriBidi 1.0.18 ($FRIBIDI_SHA256), libass 0.17.5 ($LIBASS_SHA256)"
  else
    echo "SIN texto ni subtítulos (CON_TEXTO=0): faltan los filtros drawtext y ass"
  fi; } > "$SALIDA/VERSIONES.txt"
