# Moviola en Android: plan de trabajo y de verificación

Estado (10 de diciembre de 2026): **el APK compila en GitHub Actions y la prueba del emulador pasó en Android 10 y 14**
(x86_64; corrida del commit `53327ee`: abre, mira, edita, exporta video y audio, y guarda el proyecto por el selector). El
FFmpeg se armó con MP3, PNG, FreeType, HarfBuzz, FriBidi y libass en los dos ABI (sin el aviso del respaldo). Con las letras y
whisper-cli adentro (corrida de `0e40b27`), el emulador también **quema un subtítulo (se ve en el video) y transcribe voz sintética**.
**En un teléfono real** (Diego, 11 de diciembre de 2026; no sé qué modelo ni qué Android): abre y muestra sus carpetas con el permiso de medios, y el preset «Reel en un clic» (cortar silencios y subtitular, con voz real) anduvo. Eso
prueba que el FFmpeg y el whisper de `arm64-v8a` corren. Sin probar: `drawtext` (texto suelto), otros presets y la velocidad. Más abajo, «Qué anda y qué no», con lo que se sabe de cada cosa y cómo se supo.
Rama `android`. Nada de esto cambia cómo anda Moviola en Windows y Linux.

**Al 16 de diciembre de 2026:** el APK se publica con cada versión desde la 1.5.0 (en la 1.5.1 sale de la variante `release`, sin
`debuggable`). Lo que falta para igualar a la PC está ordenado por etapas más abajo, en «Lo que sigue».

Objetivo: la misma herramienta y la misma experiencia que en la PC, hasta donde la plataforma deje. Camino elegido:
un APK con Python adentro (Chaquopy), la interfaz `web/` en el WebView del sistema y el servidor local de siempre
(`motor/servidor.py`) en `127.0.0.1`.

## Lo que Android obliga a cambiar

| Tema | En la PC | En Android |
|---|---|---|
| Leer cuadros | PyAV (`motor/video.py`) | PyAV no tiene versión para Android: `motor/video_cli.py`, con `ffprobe` y `ffmpeg` |
| FFmpeg | Programa aparte, en una carpeta | Solo se puede ejecutar lo que viaja dentro del APK: va como `libffmpeg.so` y `libffprobe.so` en la carpeta de bibliotecas nativas, compilado con el NDK |
| Codificar | x264, NVENC, QSV, AMF, VA-API | `h264_mediacodec` (el codificador del teléfono) y x264 como respaldo |
| Ventana | pywebview (WebView2 o GTK) | Una `Activity` con un `WebView` |
| Elegir archivos | Diálogo del sistema o tkinter | El selector de Android entrega `content://`, que FFmpeg no abre: la página dibuja el suyo (`web/selector.js`, `api/selector.py`) sobre las carpetas del teléfono que la app permite, con rutas de verdad |
| Trabajos largos | Hilos | Un servicio en primer plano con notificación, o Android los corta al apagar la pantalla |
| IA con ONNX | `onnxruntime` de Python | No hay rueda para Android: ONNX Runtime para Android (Java, 1.32.0, la misma versión que Linux) por el puente de Chaquopy: `Onnx.java` y `motor/onnx.py`, que les da a los módulos los mismos nombres que el paquete de Python. Los modelos se bajan desde la app (`motor/componentes.py`). Su telemetría se saca del manifiesto y se apaga |
| whisper | `whisper-cli` | whisper.cpp compilado con el NDK, modelos `base` o `small` |
| Bibliotecas de Python | PyPI | El índice de Chaquopy trae NumPy, Pillow y sentencepiece; no trae `av`, `onnxruntime` ni `ctranslate2` |

## Etapas

1. **El motor sin PyAV y sin ventana** (comprobado entero en Linux). Hecho.
   - [x] Motor de cuadros con ffprobe y ffmpeg (`motor/video_cli.py`, `pruebas/prueba_video_cli.py`).
   - [x] `motor/cuadros.py` elige el motor: PyAV si está, si no el nuevo. Es, con `motor/video.py`, el único módulo
         que nombra a PyAV; trae con las dos versiones lo que el resto le pedía a PyAV: datos de un audio, tabla de
         tiempos, cuadros clave y cuadros sin comprimir (`pruebas/prueba_cuadros.py` compara las dos).
   - [x] `av` afuera de `api/base.py`, `api/medios.py`, `motor/proxy.py`, `motor/sin_recodificar.py`,
         `motor/lotes.py`, `motor/objetos.py` y `motor/gpu.py`.
   - [x] Arranque sin pywebview ni tkinter (`android/python/arranque.py`): `iniciar(datos, cache, programas,
         carpetas, programa, idiomas)` devuelve la dirección para el WebView; `ocupada()` y `cerrar()`.
   - [x] Elegir archivos desde la página (`api/selector.py`, `web/selector.js`): abrir uno, abrir varios, elegir
         carpeta y guardar, sin salir de las carpetas permitidas.
   - [x] El selector con **miniaturas** (`motor/miniaturas.py`, `selector_miniatura`): cuadrícula, fecha y los más nuevos
         primero. Desde Android 10 las arma el teléfono (`Miniaturas.java`, por el puente de Chaquopy); si no, FFmpeg o Pillow.
         **La clase de Java se escribió y compila contra las clases de Android, pero no corrió en ningún teléfono ni emulador**: la
         prueba del emulador imprime quién armó la miniatura.
   - [x] Interfaz para el dedo: lo que se toca mide 44 px o más (`@media (pointer: coarse)`); la línea de tiempo ya
         usaba eventos de puntero y anda con el dedo (tocar, arrastrar). Con dos dedos se acerca y se aleja (el pellizco:
         `web/linea-tiempo.js`), además de los botones − y +.
   - [x] «Android simulado» (`pruebas/prueba_android_simulado.py`).
2. **El APK** (se comprueba en GitHub Actions). Publicado; quedan los puntos sin marcar.
   - [x] Proyecto Gradle con Chaquopy (`android/`): `MainActivity` (WebView), `MoviolaService` (servicio en primer
         plano que llama a `arranque.iniciar`) y `Programa` (copia `app.py`, `api/`, `motor/` y `web/` a la carpeta de
         la app: el servidor lee `web/` del disco). Compila: APK de prueba de 89,6 MB.
   - [x] FFmpeg 9.1 armado con el NDK (`android/ffmpeg/construir.sh`) para `arm64-v8a` y `x86_64`, con páginas de
         16 KB, como `libffmpeg.so` y `libffprobe.so`.
   - [x] La prueba del emulador en verde (`android/probar_emulador.py`, Android 10 y 14, x86_64): corrida del commit `c83595d`.
         Con los cambios de la auditoría hay que repetirla.
   - [x] Probar en un teléfono real y con el FFmpeg de `arm64-v8a` ejecutándose (el de Diego, 11 de diciembre: ver arriba).
   - [x] Lo que baja Chaquopy (numpy 1.26.2, pillow 11.0.0 y sus `chaquopy-*`) se instala de ruedas que baja `obtener-recursos.sh`, cada una por SHA-256 (17/12/2026). Gradle con `--no-index` ya armó el APK `a3fb5e0` (Actions, 17/12/2026), que Diego probó en su teléfono.
   - [ ] Que el FFmpeg de Android tenga lo que usa Moviola: ver la tabla de «Qué anda y qué no».
   - [x] Las letras: el APK trae Liberation 2.1.5 y DejaVu 2.37 (con sus licencias; `android/obtener-recursos.sh`, cada descarga por
         su SHA-256) y `Programa.java` las copia a `files/datos/fonts`, donde ya buscaba `motor/letras.py`. Comprobado en el
         emulador (Android 10 y 14): un subtítulo quemado se ve en el video. Desde el 17/12/2026 también trae Noto Sans, Gelasio,
         Anton y Oswald (commit fijo y SHA-256 cada una). Arimo y Tinos no: Arial y Times se resuelven con las Liberation antes.
   - [x] Transcribir (whisper.cpp b5454, el mismo commit que Windows y Linux, armado con el NDK: `android/whisper/construir.sh`) y el
         modelo `ggml-base.bin` (142 MB, el más liviano; el APK pasa de 90 a unos 240 MB) dentro del APK. Comprobado en el emulador
         con voz sintética en inglés (espeak-ng): salió «hello world. this is a test on the some titles on the phone» en 34 a 38 s. **No se probó
         con voz real ni en español, ni la calidad del modelo «base» (se equivoca más que los grandes), ni la velocidad en un teléfono.**
   - [x] Una firma fija para el APK (desde el 11 de diciembre de 2026): la clave sale de los secretos de GitHub y con ella cada
         versión se instala encima de la anterior. Una compilación local, o de un fork sin los secretos, sale con la firma de
         depuración, que cambia en cada máquina. **No se probó en un teléfono instalar una versión encima de otra.**
   - [x] Probar la PÁGINA dentro del WebView: `android/probar_webview.py`. Se conecta a las herramientas de depuración del
         WebView del APK de prueba (`adb forward` a `webview_devtools_remote_<pid>`) y, con toques, abre el selector, entra en
         «Cámara», mira la miniatura, elige el video y lo reproduce; saca una captura de cada pantalla, que Actions guarda. No usa
         nada fuera de la biblioteca de Python. **El recorrido se probó en una PC contra Chrome (`--chrome <puerto>`); la parte de
         `adb` y el WebView de verdad no corrieron todavía**: por eso en el flujo avisa pero no frena, hasta que pase una vez.
   - [x] Un proyecto `.moviola` traído de la PC no es un archivo «de medios»: en el selector de la página, «Buscar en otra
         app…» abre el selector de Android y la app lo copia a `Documents/Moviola` (`Recibir.java`, `selector_traer`). Sirve
         también para lo que está en la nube o en otra app. **El Java no corrió todavía.**
   - [ ] En Android todavía dice cosas de PC: el aviso de la GPU (ya dice «teléfono»; las traducciones nuevas, a revisar por quien hable cada idioma), «con un
         clic», la ruta entera del teléfono en «Guardar en». «Mostrar en la carpeta» y los enlaces de «Acerca de»
         necesitan su versión de Android (un `Intent`). MediaCodec (la placa del teléfono) no está: todo se codifica
         con x264.
   - [x] Teléfonos de 32 bits (`armeabi-v7a`): **no se hacen** (decisión del 17/12/2026). No hay FFmpeg ni Python para ellos.
         El manual (capítulo 25) y el README piden un teléfono de 64 bits; si el APK no se instala, Android ya lo dice solo.
3. **Lo que falta para igualar a la PC**: subtítulos (whisper.cpp), títulos y subtítulos quemados (letras libres que
   ya trae `motor/letras.py`), IA con ONNX, bajar videos, compartir hacia y desde otras apps.

## Lo que sigue (plan del 16 de diciembre de 2026)

En este orden, por cuánto se nota en el teléfono y cuánto riesgo tiene. Cada etapa: Linux primero, Actions después, el teléfono
al final.

| Etapa | Qué trae | Estado |
|---|---|---|
| 1 | El selector con miniaturas, fecha y los más nuevos primero | Hecha (ver la etapa 1 de arriba) |
| 2 | Probar la página dentro del WebView del emulador | Escrita; falta verla correr en Actions |
| 3 | Más carpetas, recibir archivos de otras apps, importar proyectos, pellizco, capas de imagen en Fotos | Escrita. El pellizco y «Buscar en otra app…» del lado de la página y de Python, probados en Linux; **todo el Java (carpetas, «Abrir con», el selector de Android, los `<input type="file">`), sin correr**. Falta revisar los textos de PC con el teléfono en la mano |
| 4 | FFmpeg completo: HDR, AV1, estabilizar, tono, más formatos al exportar | Escrita en `android/ffmpeg/construir.sh` (`CON_EXTRAS`) y en el flujo. Ejecutada en Linux con un NDK de mentira; **sin compilar para Android**. Mirar en la corrida qué entró (`VERSIONES.txt`) y corregir el manual y el `README` si algo quedó afuera |
| 5 | Abrir HEIC (y DNG) | Escrita: `aerografo/fotos/formatos.py` le pide la foto a `Fotos.java` (el `ImageDecoder` del teléfono, Android 9+), que la pasa a PNG. El lado de Python, probado en Linux con un decodificador de mentira (`prueba_formatos`); **el Java, sin correr** (`probar_emulador.py` abre una HEIC de 64 x 48) |
| 6 | Bajar componentes en el teléfono, y modelos de subtítulos más grandes | Hecha para los modelos de subtítulos (`motor/componentes.py`, `web/modelos.js`): todo es Python y página, y está probado en Linux con una conexión de mentira. **Sin probar: la conexión de verdad desde un teléfono** (que llegue a Hugging Face con los certificados que trae la app). El modelo `base` sigue viajando en el APK |
| 7 | IA con ONNX: caras, fondo, seguir y elegir objetos, borrar, separar voz y música | Escrita. El adaptador, probado en Linux con un `Onnx.java` de mentira que corre el onnxruntime real: un modelo con los seis tipos que cruzan, y YuNet y RobustVideoMatting por los módulos de Moviola, dan exactamente lo mismo que directo (`prueba_onnx`). Bajar los modelos, probado con una conexión de mentira. **Sin correr: `Onnx.java` y el puente de verdad**; `probar_emulador.py` baja YuNet de verdad, busca caras en un cuadro y anota cuánto tarda. **A medir en el teléfono:** la velocidad y la memoria de cada función; la que no sea usable, sacarla del catálogo |
| 8 | IA con programas aparte: traducir subtítulos, limpiar la voz, agrandar, cámara lenta | Empezada. **Limpiar la voz: escrita.** `android/ia/construir-deepfilter.sh` arma `deep-filter` (DeepFilterNet 0.5.6, el mismo commit que la PC, modelo adentro) con Rust 1.97.0 y el NDK, como `libdeep-filter.so`; la app se lo pasa a Python (`MoviolaService` → `arranque.py` → `herramienta_fijada`). Un cambio: `time` 0.3.28 → 0.3.36 en su `Cargo.lock` (la 0.3.28 no compila con Rust ≥ 1.80). Probado en Linux con el mismo guion (destino de la PC): el binario da el mismo audio que el oficial (diferencia máxima 1 en 32768). En Actions es un experimento que no frena: si no sale, el APK va sin él. **Traducir, agrandar y cámara lenta: no empezadas.** Traducir necesita CTranslate2 y sentencepiece armados con el NDK (sin MKL, con Ruy) y llamarlos sin el Python de Argos (no tiene rueda para Android); agrandar y cámara lenta, Real-ESRGAN y RIFE con ncnn y Vulkan, que hay que probar en un teléfono de verdad (el emulador no tiene una GPU que sirva). Las tres, después de medir cuánto tardan en un teléfono las de la etapa 7 |
| 9 | Exportar con el codificador del teléfono | Escrita, el camino más barato: FFmpeg armado con `--enable-jni --enable-mediacodec` (`CON_EXTRAS`: si no enlaza, queda afuera solo), y `h264_mediacodec`/`hevc_mediacodec` como «la GPU» del teléfono en `motor/gpu.py`, por la API del NDK (`-ndk_codec 1`). Se prueba en cada teléfono, a un archivo y con el PSNR contra el original (en algunos emuladores codifica basura); la huella lleva la versión de Android. Se usa al exportar si la persona elige *Aceleración → GPU*. Probado en Linux con codificadores en su lugar (`prueba_gpu_android`). **En un teléfono de verdad anda:** en el Poco X7 de Diego (Android 16, 17/12/2026) la sonda pasa y un minuto en 1080p sale en menos de 20 s (unos 40 con el procesador), también en H.265. En los emuladores de Actions (Android 10 y 14) no anda, y la sonda lo dice bien (corrida `50267082073`): `h264_mediacodec` en Android 10 se cuelga más de 30 s, en Android 14 codifica pero el PSNR rechaza la imagen; `hevc_mediacodec` no escribe nada en Android 10 y se cuelga en Android 14. En todos Moviola cae al procesador sin romper nada. El informe 11363 de FFmpeg (sin máquina de Java en el proceso, MediaCodec no entrega nada desde Android 15) no se cumple en ese teléfono: no se culpa a ninguna versión. Codificar desde Java (el camino 2 del plan) queda solo para si un teléfono real falla la sonda. `probar_emulador.py` mide 10 s de 1080p con los dos |

## Qué anda y qué no (auditoría del 10 de diciembre de 2026)

Cada renglón dice cómo se sabe: **emulador** (lo mostró una corrida de Actions), **Linux** (reproducido en una PC con
Linux), **código** (leído, no corrido) o **Android** (sale de cómo se comporta el sistema; falta verlo en un teléfono).

Lo que anda:

- El APK compila, se instala y abre; Python y el programa cargan; el servidor local arranca (emulador).
- FFmpeg corre desde la carpeta de bibliotecas nativas y lee un video por su ruta (emulador, según el mensaje del
  commit `4c521c7`: la corrida llegó hasta exportar).
- En un Chrome con forma de teléfono, contra el programa levantado como en Android: abrir, tocar y arrastrar en la
  línea de tiempo, reproducir, dividir, borrar y exportar (Linux).

Lo que no andaba y se arregló en esta auditoría:

| Qué pasaba | Cómo se supo | Arreglo |
|---|---|---|
| «Atrás» con el selector de archivos abierto: se cerraba sin contestar y no se podía abrir ningún archivo más hasta reiniciar la app. Lo mismo dejaba sin contestar el «¿Guardar los cambios?» y cerraba «Exportar» en medio de una exportación | Linux (Chrome, con el mismo guion que corre la app) | «Atrás» manda el evento `cancel`, como Esc en la PC; el selector contesta «cancelado» si lo cierran por cualquier camino |
| En Android 10 no se puede abrir ningún archivo de la memoria compartida por su ruta | Android | `requestLegacyExternalStorage` y `WRITE_EXTERNAL_STORAGE` hasta Android 10 |
| En Android 7 la app se caería al arrancar (`java.nio.file.Files` existe desde Android 8) | código | `Programa.java` sin esa clase |
| «Guardar como» proponía la carpeta del video (`DCIM/Camera`, `Movies`), donde Android 11 o más nuevo no deja crear un `.moviola` | Android | la app dice qué acepta cada carpeta y el selector, al guardar, solo ofrece las que sirven |
| Exportar audio a «Videos» pasaba la prueba de escritura y fallaba después | Android | la prueba se hace con la extensión de lo que se va a exportar |
| Con el FFmpeg recortado, los errores eran «Filter not found» y «Encoder not found», y se ofrecían tipos de archivo que no se pueden escribir | Linux | `motor/capacidades.py` |

Lo que usa Moviola y el FFmpeg de Android no tenía. Se armó en Linux el mismo FFmpeg (9.1, mismas opciones) y se
corrieron contra él 41 pruebas del motor: fallaron 22. Con lo que se agregó a `construir.sh`:

| Parte | Sin ella no anda | Estado en `construir.sh` |
|---|---|---|
| zlib (PNG) | fotos PNG, máscaras, recortes, quitar el fondo, seguir caras, composición | agregada (la del sistema) |
| LAME | exportar MP3 | agregada |
| FreeType + HarfBuzz | escribir texto (`drawtext`) | agregadas con `CON_TEXTO=1`; si fallan al compilar para Android, el flujo arma sin ellas y avisa |
| FriBidi + libass | quemar subtítulos (`ass`) | ídem |
| zimg | videos HDR (los que graban muchos teléfonos): `zscale` | agregada con `CON_EXTRAS` (ver abajo) |
| vid.stab | estabilizar | ídem |
| rubberband | el efecto «Cambiar el tono» | ídem |
| x265, SVT-AV1, libvpx, libopus, libvorbis | exportar H.265, AV1, WebM, Opus, OGG | ídem (Moviola no los ofrece si no están). **En la corrida de Actions del 16/12/2026 SVT-AV1 no enlazó (los dos ABI) y x265 no armó con su ensamblador en arm64-v8a** (no reconoce `armv8-a`): ahí entró sin ensamblador (más lento). El APK de la 2.2.0 exporta H.265, WebM, Opus y OGG; AV1 no lo ofrecía según este registro. **Corrección (2/1/2027):** en un Poco X7, con el APK de la 2.2.1, «Exportar…» ofrece «MP4 · AV1», así que la app lo trae. Diego exportó un video en AV1 en ese teléfono y se reproduce bien. **Causa de SVT-AV1** (registro de la corrida `49897647690`): al enlazar `libSvtAv1Enc.a`, «Error running link command: no such file or directory». El CMake de SVT-AV1, con Clang, busca `llvm-ar` y `llvm-ranlib` y guarda el nombre solo, no la ruta; sin las herramientas del NDK en el `PATH`, el enlace no las encuentra. **Arreglo escrito** (`armar_svtav1` pone `$TC` en el `PATH`, solo dentro de esa función): sin ejecutar el armado todavía (necesita el NDK; solo se corre en Actions). Hasta que una corrida lo confirme, la app no ofrece AV1 |
| dav1d | leer videos AV1 | ídem |

**`CON_EXTRAS` (16 de diciembre de 2026).** Las nueve bibliotecas de abajo de la tabla se arman una por una, cada una por el
commit de su etiqueta, y después de armar cada una se enlaza un programa de prueba como lo va a enlazar FFmpeg. La que falla
queda afuera con un aviso en la corrida y el resto entra; `VERSIONES.txt` dice cuáles entraron. Si el armado completo falla,
el flujo de Actions prueba sin nada de `CON_EXTRAS` (lo de antes) y, si no, tampoco con el texto: siempre hay APK. Las de C++
(zimg, Rubber Band, x265) llevan la biblioteca de C++ del NDK adentro del programa (`-lc++_static -lc++abi`): la app no trae
`libc++_shared.so`, y al final se comprueba que `ffmpeg` y `ffprobe` no pidan, para arrancar, nada que no sea del sistema.
**x265 sin ensamblador.** En la corrida de la 1.5.2, x265 no armó para arm64 con su código en ensamblador. La receta lo intenta
primero así y, si falla, lo arma sin él (anda, más lento) y `VERSIONES.txt` lo dice. Probado forzando la falla del primer
intento (`X265_PRUEBA_FALLA`).

**Sin probar con el NDK.** Se ejecutó en Linux con el compilador de la máquina puesto en el lugar del NDK (un «NDK de
mentira»: mismos guiones, versiones y opciones). Eso prueba las direcciones, los commits, las opciones de cada biblioteca, lo
que cada una deja dicho para enlazarse y el `configure` de FFmpeg; no prueba el compilador del NDK, su biblioteca de C++ ni
el código en ensamblador de ARM. Entraron las nueve, y el `ffmpeg` que salió solo pide `libc`, `libm` y `libz`. Con él se
exportó en H.265, AV1, WebM, Opus y OGG con las opciones de `motor/exportar.py`, se leyó AV1, se convirtió un video HDR con la
cadena de `motor/proxy.py`, se estabilizó y se cambió el tono; y con Moviola atada a ese `ffmpeg` pasaron 16 de 18 pruebas del
motor (las otras dos: una prueba la placa de video, que este FFmpeg no usa, y la de estabilizar falla igual con el FFmpeg del
sistema en esa máquina).

Medido en Linux, con FFmpeg 9.1 armado tres veces con las opciones de `construir.sh` y las 41 pruebas del motor
que no abren ventana (Moviola atada a ese FFmpeg con `motor.fijar_herramienta`, como en la app):

- como estaba (solo x264): fallan 22 (dos de ellas, `prueba_cuadros` y `prueba_video_cli`, porque arman sus propios
  archivos de prueba con ese FFmpeg y necesitan MP3 y Opus: no cuentan);
- con zlib y LAME: de las otras 20 quedan 12;
- con FreeType, HarfBuzz, FriBidi y libass además: quedan 8. Texto, composición, guardado y rutas raras pasan;
  subtítulos llega al mismo punto que con el FFmpeg de la PC (su única falla en Linux es que busca PowerShell).
  Las que quedan: cambiar el tono (rubberband), estabilizar (vid.stab), HDR (zimg), H.265 (x265), leer AV1
  (dav1d), una que prueba la placa de video y una de letras que depende de fontconfig.

No apareció ninguna orden de Moviola que FFmpeg 9.1 rechace por ser más nuevo: todo lo que falló fue por una parte
que faltaba. Esto mide el FFmpeg, no el teléfono: la compilación para Android de zlib y LAME tampoco se probó acá.

Lo que todavía no se sabe:

- Por qué fallaron las dos corridas del emulador más nuevas: el registro de Actions solo se ve con la cuenta de
  GitHub.
- Si el WebView del teléfono muestra y reproduce como el Chrome de escritorio.
- Si la receta de FreeType, HarfBuzz, FriBidi y libass compila con el NDK: en Linux, con las mismas versiones y
  opciones, compila y los filtros andan.

## Cómo se comprueba cada cambio

**Nivel 1, en Linux, antes de subir nada**
- La suite completa tiene que quedar igual o mejor que antes del cambio.
- Cada pieza que reemplaza a PyAV se compara contra PyAV sobre los mismos archivos (como `prueba_video_cli.py`):
  mismos números, mismos cuadros.
- «Android simulado»: pruebas que corren el motor con `av`, `webview` y `tkinter` bloqueados, con los archivos
  llegando como los entrega Android y con FFmpeg ejecutable solo desde una carpeta. Si el motor intenta algo que
  Android prohíbe, la prueba falla.
- La interfaz en tamaño teléfono: Chrome simulando un teléfono táctil contra el servidor real; recorridos con el
  dedo, sin errores en la consola, sin desborde horizontal, botones de 44 px o más, y una captura de cada pantalla.
- La suite completa corrida también con `MOVIOLA_SIN_PYAV=1`: toda la aplicación, ventana incluida, leyendo con el
  motor sin PyAV. Así apareció un aviso de error que salía distinto.

**Nivel 2, en GitHub Actions**
- El APK compila. En el emulador: la app abre, la página carga, importa un video de prueba, exporta 5 segundos y
  el resultado se revisa con `ffprobe`.

**Nivel 3, en un teléfono de verdad**
- Lo que ningún emulador muestra: un 4K de la cámara, exportar con la pantalla apagada, girar el teléfono, poco
  espacio libre, compartir un video hacia Moviola, la temperatura y la velocidad.

Regla: nivel 1 en verde antes de subir; nivel 2 en verde antes de pedir que alguien instale. Lo escrito y no
compilado se dice.

## Cómo probar en una PC lo que va a correr en el teléfono

- `python -I pruebas/prueba_android_simulado.py`: arranca con `android/python/arranque.py`, con PyAV, pywebview,
  tkinter, GTK, onnxruntime y ctranslate2 bloqueados (sin la clase de Java, `motor/onnx.py` dice que no hay ONNX Runtime) y el PATH vacío (FFmpeg solo como `libffmpeg.so`), y hace por
  HTTP lo que haría el WebView: abrir, pedir cuadros, editar, exportar.
- `MOVIOLA_SIN_PYAV=1` delante de cualquier prueba o de `python app.py`: usa el motor sin PyAV.
- `MOVIOLA_ANDROID=1`: los datos van al perfil y no hay `setpriv`, como en el teléfono.
- Las dos variables solo valen en la copia de desarrollo (`motor.gancho_de_prueba`); en el teléfono Android se
  detecta solo (`sys.getandroidapilevel`).

## Medido hasta ahora

- `motor/video_cli.py` contra `motor/video.py`, video 1080p H.264: abrir 0,10 s contra 0,04 s; un cuadro al azar
  144 ms contra 63 ms (Linux, 2 núcleos). En un teléfono va a ser más lento; el visor reproduce con `<video>`, así
  que los cuadros sueltos se usan para las miniaturas y para pararse en un cuadro exacto.
- `motor/cuadros.py`, las dos versiones sobre 13 archivos (mp4, mp4 de velocidad variable, mkv, con dos pistas de
  audio, con el video que empieza después del audio, mp3, wav, flac, m4a, ogg, opus, un video mudo y uno que no es un
  video): mismos datos de audio, misma tabla de tiempos y mismos cuadros clave (diferencia menor a un microsegundo), y
  el mismo error con el archivo que no sirve. Una diferencia que no es del camino sino de la versión de FFmpeg: la
  duración de un mp3 de 4 s da 4,049 s con el ffprobe 6.1 de Linux Mint (cuenta el relleno del codificador) y 4,000 s
  con el FFmpeg más nuevo que trae PyAV. Con `MOVIOLA_SIN_PYAV=1` eso hace fallar un control de
  `prueba_linea_tiempo_app.py` (tirar del final de una música: el borde está 46 ms más allá). Para el APK: compilar
  un FFmpeg actual y correr `prueba_cuadros.py` con ese `ffprobe` para confirmar que la duración coincide.
- Los cuadros sin comprimir, sobre 6 videos (mp4, velocidad variable, mkv, girado como los de un celular, corrido y
  MPEG sin índice): cada camino entrega el mismo cuadro (diferencia media 1,1 de 255, contra 11,1 del cuadro de al lado).
- En un Chrome con forma de teléfono (412 × 915, táctil) contra Moviola levantada con `arranque.py`: abrir un video
  de «Cámara» con el selector, tocar y arrastrar en la línea de tiempo, reproducir, dividir, borrar un clip, elegir la
  carpeta y exportar (6 s, 1280 × 720, MP4). Sin errores en la consola y sin desborde hacia los costados. Antes del
  cambio de tamaños, 24 de los 35 controles del editor medían menos de 40 px de lado; ahora ninguno menos de 44.
  Chrome de escritorio no es el WebView de un teléfono: es lo más parecido que se puede correr sin el APK.
