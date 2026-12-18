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
# Hace falta: git, make, pkg-config, curl, tar, xz, cmake, nasm (solo x86_64) y, para lo de CON_EXTRAS, autoconf, automake,
# libtool, meson y ninja. Lo que se baja con git va por la SUMA DE GIT de un commit escrito acá, y lo que se baja como archivo,
# por su SHA-256 (el contenido manda: si no coincide, se aborta).
# Sale con x264 (GPL), LAME (MP3) y zlib (la del propio Android: sin ella no hay PNG), y sin red: ffmpeg solo lee archivos.
#
# CON_TEXTO=1 (lo normal) suma FreeType, HarfBuzz, FriBidi y libass: los filtros drawtext (escribir texto) y ass (quemar
# subtítulos). Con CON_TEXTO=0 sale sin ellos. Esa parte se comprobó armándola en Linux con estas mismas versiones y opciones
# (y corriendo las pruebas de texto y de subtítulos de Moviola contra el resultado), pero NO compilando para Android: si falla
# ahí, el flujo de Actions reintenta con CON_TEXTO=0 y avisa.
#
# CON_EXTRAS es la lista de lo que se le suma para igualar al FFmpeg de la PC (si no se dice nada, todo):
#   zimg (videos HDR: el filtro zscale) · dav1d (leer AV1) · opus, vorbis, vpx, x265, svtav1 (exportar Opus, OGG, WebM, H.265 y
#   AV1) · vidstab (estabilizar) · rubberband (cambiar el tono de un audio) · mediacodec (codificar H.264 y H.265 con el
#   codificador del teléfono: no se arma nada, es del sistema; Moviola lo prueba en cada teléfono antes de usarlo, motor/gpu.py)
# Cada una se arma por separado y después se comprueba que FFmpeg la va a poder enlazar. La que falla QUEDA AFUERA con un aviso
# y el armado sigue: siempre sale un ffmpeg, y por lo menos con lo que ya tenía. Qué deja de andar sin cada una lo explica
# motor/capacidades.py en pantalla, y qué entró queda en VERSIONES.txt. CON_EXTRAS="" arma lo de antes y nada más.
# SIN PROBAR CON EL NDK: esta parte se comprobó en Linux, con el compilador de la máquina puesto en el lugar del NDK (las
# mismas versiones y opciones, y las pruebas de Moviola contra el resultado), pero todavía no compilando para Android.
set -euo pipefail

ABI="${1:?uso: construir.sh <arm64-v8a|x86_64> <carpeta-de-salida>}"
SALIDA="$(mkdir -p "${2:?falta la carpeta de salida}" && cd "$2" && pwd)"
NDK="${ANDROID_NDK_HOME:?falta ANDROID_NDK_HOME}"
API=24
CON_TEXTO="${CON_TEXTO:-1}"
CON_EXTRAS="${CON_EXTRAS-zimg dav1d opus vorbis vidstab rubberband vpx x265 svtav1 mediacodec}"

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
# Lo de CON_EXTRAS, todo por el commit de su etiqueta en GitHub (en el repositorio oficial o en su copia oficial): zimg 3.0.6,
# dav1d 1.5.5, Opus 1.6.1, Ogg 1.3.6, Vorbis 1.3.7, vid.stab 1.1.2, Rubber Band 4.0.0, libvpx 1.17.0, SVT-AV1 4.3.1.
ZIMG_URL="https://github.com/sekrit-twc/zimg.git"
ZIMG_COMMIT="f819b14e8f39d1282400b0d9543e8ef73c1b2bbd"
DAV1D_URL="https://github.com/videolan/dav1d.git"
DAV1D_COMMIT="6c7bee685677fd997a431302be4fea8ea4017606"
OPUS_URL="https://github.com/xiph/opus.git"
OPUS_COMMIT="22244de5a79bd1d6d623c32e72bf1954b56235be"
OPUS_VERSION="1.6.1"
OGG_URL="https://github.com/xiph/ogg.git"
OGG_COMMIT="be05b13e98b048f0b5a0f5fa8ce514d56db5f822"
VORBIS_URL="https://github.com/xiph/vorbis.git"
VORBIS_COMMIT="0657aee69dec8508a0011f47f3b69d7538e9d262"
VIDSTAB_URL="https://github.com/georgmartius/vid.stab.git"
VIDSTAB_COMMIT="92bc0b0f369f2a88aaacf25eac3a10f8415308fc"
RUBBERBAND_URL="https://github.com/breakfastquay/rubberband.git"
RUBBERBAND_COMMIT="1d95888bec3ae0a17c0c4af791810d5a63f6bc35"
RUBBERBAND_VERSION="4.0.0"
VPX_URL="https://github.com/webmproject/libvpx.git"
VPX_COMMIT="6df3ec34557879fff673706f4a1d9fbd0f3a6f0e"
SVTAV1_URL="https://github.com/AOMediaCodec/SVT-AV1.git"
SVTAV1_COMMIT="462771f87694e959cc1d3f9addde23d7015662e3"
# x265 4.1. Su repositorio oficial está en Bitbucket; el segundo lugar es una copia en GitHub que conserva la historia (la
# del proyecto ShiftMediaProject). Da lo mismo de dónde venga: se pide ESE commit, y la suma de git es la del contenido.
X265_URLS="https://bitbucket.org/multicoreware/x265_git.git https://github.com/ShiftMediaProject/x265.git"
X265_COMMIT="1d117bed4747758b51bd2c124d738527e30392cb"
X265_VERSION="4.1"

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

# ---------------------------------------------------------------------------------------------------------------------------
# Lo de CON_EXTRAS. Cada parte es una función armar_<nombre>, que corre aparte (si falla, no se lleva puesto al resto).

aviso() {   # a la salida de errores y, en GitHub Actions, como aviso de la corrida
  echo "AVISO: $*" >&2
  if [ "${GITHUB_ACTIONS:-}" = "true" ]; then echo "::warning title=FFmpeg para Android ($ABI)::$*"; fi
}

# CMake, para Android. CMAKE_FIND_ROOT_PATH: con el archivo de herramientas del NDK, CMake solo busca en las carpetas de
# Android, y Ogg (que Vorbis necesita) está en la de acá. CMAKE_POLICY_VERSION_MINIMUM: Vorbis y x265 piden un CMake más viejo
# de lo que CMake 4 acepta; con esto los configura igual (CMake 3 no lo usa y avisa).
CMAKE_ANDROID=(-DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" -DANDROID_ABI="$ABI" -DANDROID_PLATFORM="android-$API"
               -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON
               -DCMAKE_INSTALL_PREFIX="$PREFIJO" -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_FIND_ROOT_PATH="$PREFIJO" -DCMAKE_PREFIX_PATH="$PREFIJO"
               -DCMAKE_POLICY_VERSION_MINIMUM=3.5)

# zimg, Rubber Band y x265 están escritas en C++ y necesitan la biblioteca de C++ del NDK. Va ADENTRO del programa (la
# estática): la app no trae libc++_shared.so, y un ffmpeg que la pidiera para arrancar no arrancaría en ningún teléfono.
CXX_ESTATICA="-lc++_static -lc++abi"
pc_privadas() {   # pc_privadas <archivo.pc> <bibliotecas...>: deja dicho en el .pc con qué más hay que enlazar (FFmpeg lo lee de ahí)
  local pc="$1"; shift
  sed -i '/^Libs\.private:/d' "$pc"
  echo "Libs.private: $*" >> "$pc"
}
pc_cxx() {        # pc_cxx <archivo.pc> [más bibliotecas]: lo mismo, para una biblioteca de C++
  local pc="$1"; shift
  # shellcheck disable=SC2086
  pc_privadas "$pc" $CXX_ESTATICA -lm "$@"
}

ajenas() {   # ajenas <programa>: falla si, para arrancar, pide una biblioteca que no es del sistema de Android
  local pedidas
  pedidas="$("$TC/llvm-readelf" -d "$1" | sed -n 's/.*(NEEDED).*\[\(.*\)\].*/\1/p')"
  if echo "$pedidas" | grep -vxE 'lib(c|m|dl|z|log|android|mediandk|camera2ndk)\.so' | grep .; then
    echo "$(basename "$1") pide, para arrancar, esas bibliotecas (arriba), que el teléfono no tiene" >&2; return 1
  fi
}

enlaza() {   # enlaza <módulo de pkg-config> <cabecera> <función> [más opciones]: enlaza un programa de prueba como lo va a hacer FFmpeg
  local modulo="$1" cabecera="$2" funcion="$3"; shift 3
  printf '#include <stddef.h>\n#include <stdint.h>\n#include <%s>\nvoid *volatile p;\nint main(void) { p = (void *) %s; return p == NULL; }\n' \
         "$cabecera" "$funcion" > "$TRABAJO/enlaza.c"
  # shellcheck disable=SC2046
  "$CC" -fPIE -pie $(pkg-config --static --cflags "$modulo") -o "$TRABAJO/enlaza" "$TRABAJO/enlaza.c" \
        -L"$PREFIJO/lib" $(pkg-config --static --libs "$modulo") "$@"
  ajenas "$TRABAJO/enlaza"
}

armar_zimg() {       # los videos HDR: el filtro zscale
  traer "$ZIMG_URL" "$ZIMG_COMMIT" "$TRABAJO/zimg"
  cd "$TRABAJO/zimg"
  ./autogen.sh
  env "${HERRAMIENTAS[@]}" STL_LIBS="$CXX_ESTATICA" ./configure --host="$TRIPLE" --prefix="$PREFIJO" --enable-static --disable-shared --with-pic
  make -j"$(nproc)"
  make install
  pc_cxx "$PREFIJO/lib/pkgconfig/zimg.pc"
}

armar_dav1d() {      # leer AV1 (FFmpeg solo no sabe: su decodificador propio necesita la placa de video)
  traer "$DAV1D_URL" "$DAV1D_COMMIT" "$TRABAJO/dav1d"
  printf '%s\n' "[binaries]" "c = '$CC'" "ar = '$TC/llvm-ar'" "strip = '$TC/llvm-strip'" "nm = '$TC/llvm-nm'" "" \
         "[host_machine]" "system = 'android'" "cpu_family = '$ARCH'" "cpu = '$ARCH'" "endian = 'little'" > "$TRABAJO/dav1d-cruce.txt"
  meson setup "$TRABAJO/dav1d/armado" "$TRABAJO/dav1d" --cross-file "$TRABAJO/dav1d-cruce.txt" --prefix "$PREFIJO" --libdir lib \
        --buildtype release --default-library static -Denable_tools=false -Denable_tests=false
  ninja -C "$TRABAJO/dav1d/armado"
  ninja -C "$TRABAJO/dav1d/armado" install
}

armar_opus() {
  traer "$OPUS_URL" "$OPUS_COMMIT" "$TRABAJO/opus"
  # la versión la saca de las etiquetas de git, que acá no se bajan: se le dice (y se saca .git, que es donde mira primero)
  rm -rf "$TRABAJO/opus/.git"
  echo "PACKAGE_VERSION=\"$OPUS_VERSION\"" > "$TRABAJO/opus/package_version"
  cmake -S "$TRABAJO/opus" -B "$TRABAJO/opus/armado" "${CMAKE_ANDROID[@]}" -DOPUS_BUILD_PROGRAMS=OFF -DOPUS_BUILD_TESTING=OFF \
        -DOPUS_INSTALL_CMAKE_CONFIG_MODULE=OFF
  cmake --build "$TRABAJO/opus/armado" -j"$(nproc)"
  cmake --install "$TRABAJO/opus/armado"
}

armar_vorbis() {     # con Ogg, que necesita
  traer "$OGG_URL" "$OGG_COMMIT" "$TRABAJO/ogg"
  cmake -S "$TRABAJO/ogg" -B "$TRABAJO/ogg/armado" "${CMAKE_ANDROID[@]}" -DBUILD_TESTING=OFF -DINSTALL_DOCS=OFF
  cmake --build "$TRABAJO/ogg/armado" -j"$(nproc)"
  cmake --install "$TRABAJO/ogg/armado"
  traer "$VORBIS_URL" "$VORBIS_COMMIT" "$TRABAJO/vorbis"
  cmake -S "$TRABAJO/vorbis" -B "$TRABAJO/vorbis/armado" "${CMAKE_ANDROID[@]}" -DBUILD_TESTING=OFF
  cmake --build "$TRABAJO/vorbis/armado" -j"$(nproc)"
  cmake --install "$TRABAJO/vorbis/armado"
  # Armada con CMake, su .pc no dice que usa la biblioteca de matemática, y el configure de FFmpeg la prueba sin agregarla
  pc_privadas "$PREFIJO/lib/pkgconfig/vorbis.pc" -lm
}

armar_vidstab() {    # estabilizar. Sin OpenMP: sería otra biblioteca para llevar
  traer "$VIDSTAB_URL" "$VIDSTAB_COMMIT" "$TRABAJO/vidstab"
  cmake -S "$TRABAJO/vidstab" -B "$TRABAJO/vidstab/armado" "${CMAKE_ANDROID[@]}" -DUSE_OMP=OFF
  cmake --build "$TRABAJO/vidstab/armado" -j"$(nproc)"
  cmake --install "$TRABAJO/vidstab/armado"
}

armar_rubberband() { # cambiar el tono. Un solo archivo (single/RubberBandSingle.cpp), compilado a mano como HarfBuzz: trae su propia
                     # transformada y su propio remuestreo, así que no pide nada más que la biblioteca de C++
  traer "$RUBBERBAND_URL" "$RUBBERBAND_COMMIT" "$TRABAJO/rubberband"
  cd "$TRABAJO/rubberband"
  "$CXX" -c -O2 -fPIC -std=c++14 -DNDEBUG -o rubberband.o single/RubberBandSingle.cpp
  "$TC/llvm-ar" rcs "$PREFIJO/lib/librubberband.a" rubberband.o
  mkdir -p "$PREFIJO/include/rubberband" && cp rubberband/*.h "$PREFIJO/include/rubberband/"
  printf '%s\n' "prefix=$PREFIJO" 'libdir=${prefix}/lib' 'includedir=${prefix}/include' '' 'Name: rubberband' \
         'Description: Rubber Band' "Version: $RUBBERBAND_VERSION" 'Libs: -L${libdir} -lrubberband' \
         'Cflags: -I${includedir}' > "$PREFIJO/lib/pkgconfig/rubberband.pc"
  pc_cxx "$PREFIJO/lib/pkgconfig/rubberband.pc"
  # El configure de FFmpeg le agrega por su cuenta «-lstdc++» a Rubber Band, y con eso en la lista FFmpeg enlaza TODO con el
  # compilador de C++, que en Android trae la biblioteca de C++ aparte (libc++_shared.so): la que la app no lleva. Se le saca:
  # la biblioteca de C++ ya va, estática, por el .pc, como con zimg y x265. Si esa línea del configure cambió y no se pudo
  # sacar, Rubber Band queda afuera.
  sed -i 's/ rubberband_new -lstdc++ && append librubberband_extralibs "-lstdc++"/ rubberband_new/' "$TRABAJO/ffmpeg/configure"
  if grep 'enabled librubberband ' "$TRABAJO/ffmpeg/configure" | grep -q -- '-lstdc++'; then
    echo "el configure de FFmpeg sigue agregando -lstdc++ a Rubber Band" >&2; return 1
  fi
}

armar_vpx() {        # exportar WebM (VP9). Solo el codificador de VP9: leer VP8 y VP9, FFmpeg sabe solo
  traer "$VPX_URL" "$VPX_COMMIT" "$TRABAJO/vpx"
  cd "$TRABAJO/vpx"
  local destino ensamblador=()
  case "$ABI" in
    arm64-v8a) destino=arm64-android-gcc; ensamblador=(AS="$CC") ;;      # el NDK ya no trae ensamblador aparte: lo hace clang
    x86_64)    destino=x86_64-android-gcc ;;                              # nasm: lo encuentra solo
  esac
  # --disable-realtime-only: para Android en x86, este configure deja solo el modo «en vivo», que no es el que se usa al exportar
  env CC="$CC" CXX="$CXX" LD="$CC" AR="$TC/llvm-ar" STRIP="$TC/llvm-strip" NM="$TC/llvm-nm" "${ensamblador[@]}" \
      ./configure --target="$destino" --prefix="$PREFIJO" --enable-static --disable-shared --enable-pic \
                  --disable-examples --disable-tools --disable-docs --disable-unit-tests --disable-webm-io --disable-libyuv \
                  --disable-vp8 --disable-vp9-decoder --disable-realtime-only
  make -j"$(nproc)"
  make install
}

armar_x265() {       # exportar H.265, de 8 bits (lo que exporta Moviola)
  local url
  for url in $X265_URLS; do
    rm -rf "$TRABAJO/x265"
    if ( traer "$url" "$X265_COMMIT" "$TRABAJO/x265" ); then break; fi
    echo "no sirvió $url" >&2
  done
  [ "$(git -C "$TRABAJO/x265" rev-parse HEAD)" = "$X265_COMMIT" ]
  # La versión la saca de las etiquetas de git, que acá no se bajan, y sin versión NO escribe su archivo de pkg-config. Se le
  # dice con el archivo que usan sus paquetes (y se saca .git, que es donde mira primero).
  rm -rf "$TRABAJO/x265/.git"
  printf '%s\n' "repositorychangeset: ${X265_COMMIT:0:9}" "releasetagdistance: 1" "releasetag: $X265_VERSION" > "$TRABAJO/x265/x265Version.txt"
  # CMake 4 ya no acepta que le pidan el comportamiento viejo de estas dos reglas (y da error); sin pedirlo, anda con 3 y con 4
  sed -i -e '/cmake_policy(SET CMP0025 OLD)/d' -e '/cmake_policy(SET CMP0054 OLD)/d' "$TRABAJO/x265/source/CMakeLists.txt"
  # Primero con su código en ensamblador (mucho más rápido). En la corrida de la 1.5.2 eso no armó para arm64 con el NDK: si
  # falla, se arma otra vez sin ensamblador (anda igual, más lento), y VERSIONES.txt lo dice.
  local asm
  for asm in ON OFF; do
    rm -rf "$TRABAJO/x265/armado"
    if cmake -S "$TRABAJO/x265/source" -B "$TRABAJO/x265/armado" "${CMAKE_ANDROID[@]}" -DENABLE_SHARED=OFF -DENABLE_CLI=OFF \
             -DENABLE_PIC=ON -DENABLE_LIBNUMA=OFF -DENABLE_ASSEMBLY="$asm" ${X265_PRUEBA_FALLA:+"-DCMAKE_C_FLAGS=$X265_PRUEBA_FALLA"} \
       && cmake --build "$TRABAJO/x265/armado" -j"$(nproc)"; then
      break
    fi
    [ "$asm" = ON ] || return 1
    X265_PRUEBA_FALLA=""                      # (solo las pruebas de esta receta la usan para forzar la falla del primer intento)
    aviso "x265 no armó con su código en ensamblador: se arma sin él (anda igual, más lento)."
    : > "$TRABAJO/x265-sin-asm"
  done
  cmake --install "$TRABAJO/x265/armado"
  pc_cxx "$PREFIJO/lib/pkgconfig/x265.pc" -ldl      # el suyo nombra las bibliotecas del compilador (y pthread, que en Android no existe aparte)
}

armar_svtav1() {     # exportar AV1
  traer "$SVTAV1_URL" "$SVTAV1_COMMIT" "$TRABAJO/svtav1"
  # Con Clang, el CMake de SVT-AV1 busca «llvm-ar» y «llvm-ranlib» y se queda con el NOMBRE SOLO (no la ruta). Sin las herramientas del
  # NDK en el PATH, enlazar libSvtAv1Enc.a fallaba con «Error running link command: no such file or directory» (Actions, 16/12/2026,
  # los dos ABI). Va dentro de esta función, que corre en su propio proceso: el PATH no cambia para el resto.
  export PATH="$TC:$PATH"
  cmake -S "$TRABAJO/svtav1" -B "$TRABAJO/svtav1/armado" "${CMAKE_ANDROID[@]}" -DBUILD_APPS=OFF -DBUILD_TESTING=OFF -DSVT_AV1_LTO=OFF
  cmake --build "$TRABAJO/svtav1/armado" -j"$(nproc)"
  cmake --install "$TRABAJO/svtav1/armado"
}

traer "$FFMPEG_URL" "$FFMPEG_COMMIT" "$TRABAJO/ffmpeg"      # antes que lo de CON_EXTRAS: Rubber Band le corrige una línea al configure
if [ -n "$CON_EXTRAS" ]; then
  # Algunas de estas bibliotecas dejan dicho que hay que enlazar «pthread» o «rt», que en Android no existen aparte (están
  # adentro de la biblioteca de C). Con estas dos, vacías, pedirlas no falla ni trae nada.
  for vacia in pthread rt; do
    [ -e "$PREFIJO/lib/lib$vacia.a" ] || "$TC/llvm-ar" rcs "$PREFIJO/lib/lib$vacia.a"
  done
fi

armar_mediacodec() {   # nada que armar: MediaCodec es del sistema. Se comprueba que el NDK tenga lo que FFmpeg pide (jni.h y mediandk)
  printf '%s\n' '#include <jni.h>' '#include <media/NdkMediaCodec.h>' '#include <media/NdkMediaFormat.h>' \
         'int main(void) { AMediaFormat *f = AMediaFormat_new(); AMediaCodec *c = AMediaCodec_createEncoderByType("video/avc");' \
         '  if (c) AMediaCodec_delete(c); AMediaFormat_delete(f); return 0; }' > "$TRABAJO/mediacodec.c"
  "$CC" -fPIE -pie -o "$TRABAJO/mediacodec" "$TRABAJO/mediacodec.c" -lmediandk
  ajenas "$TRABAJO/mediacodec"
}

EXTRAS=()   # las opciones para el configure de FFmpeg de lo que entró
ENTRO=()    # ...y sus nombres
FALTO=()
intentar() {   # intentar <nombre> <opción de FFmpeg> <módulo de pkg-config> <cabecera> <función> [más opciones al enlazar]
  local nombre="$1" opcion="$2" estado; shift 2
  echo "== $nombre ($ABI)"
  # «set -e» no vale adentro de un «if» ni de un «&&»: por eso va así, suelto, y se mira después cómo terminó
  set +e
  ( set -e
    "armar_$nombre"
    if [ "$#" -gt 0 ]; then enlaza "$@"; fi )
  estado=$?
  set -e
  if [ "$estado" = "0" ]; then
    # shellcheck disable=SC2206
    EXTRAS+=($opcion); ENTRO+=("$nombre")
  else
    FALTO+=("$nombre")
    aviso "No se pudo armar «$nombre» (mirar más arriba): este FFmpeg sale sin esa parte. motor/capacidades.py explica en pantalla qué deja de andar."
  fi
}
for parte in $CON_EXTRAS; do
  case "$parte" in
    zimg)       intentar zimg       --enable-libzimg       zimg         zimg.h                    zimg_get_api_version ;;
    dav1d)      intentar dav1d      --enable-libdav1d      dav1d        dav1d/dav1d.h             dav1d_version ;;
    opus)       intentar opus       --enable-libopus       opus         opus_multistream.h        opus_multistream_surround_encoder_create ;;
    vorbis)     intentar vorbis     --enable-libvorbis     vorbisenc    vorbis/vorbisenc.h        vorbis_encode_init_vbr ;;
    vidstab)    intentar vidstab    --enable-libvidstab    vidstab      vid.stab/libvidstab.h     vsMotionDetectInit ;;
    rubberband) intentar rubberband --enable-librubberband rubberband   rubberband/rubberband-c.h rubberband_new ;;
    vpx)        intentar vpx        --enable-libvpx        vpx          vpx/vp8cx.h               vpx_codec_vp9_cx ;;
    x265)       intentar x265       --enable-libx265       x265         x265.h                    x265_api_get ;;
    svtav1)     intentar svtav1     --enable-libsvtav1     SvtAv1Enc    EbSvtAv1Enc.h             svt_av1_enc_init_handle ;;
    mediacodec) intentar mediacodec "--enable-jni --enable-mediacodec" ;;
    *) echo "CON_EXTRAS: no sé qué es «$parte»" >&2; exit 2 ;;
  esac
done

echo "== FFmpeg ($ABI)"
( cd "$TRABAJO/ffmpeg"
  configurar() {   # configurar [opciones de más]
    ./configure --prefix="$PREFIJO" \
      --enable-cross-compile --target-os=android --arch="$ARCH" \
      --cc="$CC" --cxx="$CXX" --ar="$TC/llvm-ar" --nm="$TC/llvm-nm" --ranlib="$TC/llvm-ranlib" --strip="$TC/llvm-strip" \
      --pkg-config=pkg-config --pkg-config-flags=--static \
      --enable-gpl --enable-version3 --enable-libx264 --enable-libmp3lame --enable-zlib "${TEXTO[@]}" "$@" \
      --enable-pic --enable-static --disable-shared \
      --disable-doc --disable-debug --disable-ffplay --disable-network --disable-autodetect \
      --extra-cflags="-I$PREFIJO/include" --extra-ldflags="-L$PREFIJO/lib -Wl,-z,max-page-size=16384"
  }
  if ! configurar "${EXTRAS[@]}"; then
    [ "${#EXTRAS[@]}" -gt 0 ] || exit 1
    # no debería pasar (cada parte ya se probó enlazando), pero si pasa, que salga un ffmpeg igual: el de antes
    tail -n 30 ffbuild/config.log >&2 || true
    : > "$TRABAJO/sin-extras"
    configurar
  fi
  make -j"$(nproc)"
  "$TC/llvm-strip" ffmpeg ffprobe
  cp ffmpeg "$SALIDA/libffmpeg.so"
  cp ffprobe "$SALIDA/libffprobe.so" )

if [ -e "$TRABAJO/sin-extras" ]; then
  aviso "El configure de FFmpeg no aceptó lo de CON_EXTRAS (${ENTRO[*]}): este FFmpeg sale sin nada de eso, como el de antes."
  FALTO+=("${ENTRO[@]}"); ENTRO=()
fi

echo "== comprobaciones"
for f in libffmpeg.so libffprobe.so; do
  echo "-- $f"
  "$TC/llvm-readelf" -h "$SALIDA/$f" | grep -E "Type|Machine"
  # páginas de 16 KB: ningún segmento cargable alineado a menos de 0x4000
  if "$TC/llvm-readelf" -lW "$SALIDA/$f" | awk '$1=="LOAD" {print $NF}' | grep -qE '^0x1000$'; then
    echo "$f tiene segmentos alineados a 4 KB: no sirve para páginas de 16 KB" >&2; exit 1
  fi
  "$TC/llvm-readelf" -d "$SALIDA/$f" | grep NEEDED
  ajenas "$SALIDA/$f"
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
for parte in "${ENTRO[@]}"; do      # lo de CON_EXTRAS que se dio por armado, que esté de verdad adentro
  case "$parte" in
    zimg) que=ZSCALE_FILTER ;;          dav1d) que=LIBDAV1D_DECODER ;;      opus) que=LIBOPUS_ENCODER ;;
    vorbis) que=LIBVORBIS_ENCODER ;;    vidstab) que=VIDSTABTRANSFORM_FILTER ;;  rubberband) que=RUBBERBAND_FILTER ;;
    vpx) que=LIBVPX_VP9_ENCODER ;;      x265) que=LIBX265_ENCODER ;;        svtav1) que=LIBSVTAV1_ENCODER ;;
    mediacodec) que=H264_MEDIACODEC_ENCODER ;;
  esac
  grep -qE "^#define CONFIG_$que 1" "$TRABAJO/ffmpeg/config_components.h" || { echo "FFmpeg quedó sin $parte ($que)" >&2; exit 1; }
done
( cd "$SALIDA" && sha256sum libffmpeg.so libffprobe.so | tee SHA256SUMS )
{ echo "FFmpeg $FFMPEG_COMMIT, x264 $X264_COMMIT, LAME 3.100 ($LAME_SHA256), zlib del sistema, $ABI"
  if [ "$CON_TEXTO" = "1" ]; then
    echo "con texto y subtítulos: FreeType $FREETYPE_COMMIT, HarfBuzz $HARFBUZZ_COMMIT, FriBidi 1.0.18 ($FRIBIDI_SHA256), libass 0.17.5 ($LIBASS_SHA256)"
  else
    echo "SIN texto ni subtítulos (CON_TEXTO=0): faltan los filtros drawtext y ass"
  fi
  for parte in "${ENTRO[@]}"; do
    case "$parte" in
      zimg) echo "con zimg $ZIMG_COMMIT (videos HDR)" ;;
      dav1d) echo "con dav1d $DAV1D_COMMIT (leer AV1)" ;;
      opus) echo "con Opus $OPUS_COMMIT" ;;
      vorbis) echo "con Vorbis $VORBIS_COMMIT y Ogg $OGG_COMMIT" ;;
      vidstab) echo "con vid.stab $VIDSTAB_COMMIT (estabilizar)" ;;
      rubberband) echo "con Rubber Band $RUBBERBAND_COMMIT (cambiar el tono)" ;;
      vpx) echo "con libvpx $VPX_COMMIT (exportar WebM)" ;;
      x265) if [ -e "$TRABAJO/x265-sin-asm" ]; then echo "con x265 $X265_COMMIT (exportar H.265), SIN su ensamblador: más lento"
            else echo "con x265 $X265_COMMIT (exportar H.265)"; fi ;;
      mediacodec) echo "con MediaCodec (h264_mediacodec y hevc_mediacodec: el codificador del teléfono, si en ese teléfono anda)" ;;
      svtav1) echo "con SVT-AV1 $SVTAV1_COMMIT (exportar AV1)" ;;
    esac
  done
  if [ "${#FALTO[@]}" -gt 0 ]; then echo "NO ENTRARON (fallaron al armarse): ${FALTO[*]}"; fi; } > "$SALIDA/VERSIONES.txt"
