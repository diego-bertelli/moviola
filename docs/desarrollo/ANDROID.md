# Moviola en Android: plan de trabajo y de verificación

Estado: **etapa 1 terminada** (el motor y la interfaz, comprobados en Linux). **Etapa 2 casi terminada**: el APK de depuración se arma en Actions y pasa la prueba en emulador (Android 10 y 14, x86_64). Falta probarlo en un teléfono real.
Rama `android`. Nada de esto cambia cómo anda Moviola en Windows y Linux.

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
| IA con ONNX | `onnxruntime` de Python | No hay rueda para Android: ONNX Runtime para Android (Java) llamado desde Python |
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
         carpetas)` devuelve la dirección para el WebView; `ocupada()` y `cerrar()`.
   - [x] Elegir archivos desde la página (`api/selector.py`, `web/selector.js`): abrir uno, abrir varios, elegir
         carpeta y guardar, sin salir de las carpetas permitidas.
   - [x] Interfaz para el dedo: lo que se toca mide 44 px o más (`@media (pointer: coarse)`); la línea de tiempo ya
         usaba eventos de puntero y anda con el dedo (tocar, arrastrar). Falta el pellizco para acercar: están los
         botones − y +.
   - [x] «Android simulado» (`pruebas/prueba_android_simulado.py`).
2. **El APK** (se comprueba en GitHub Actions). Lo que sigue.
   - [x] Proyecto Gradle con Chaquopy 17.2.0 (AGP 8.13.2, Gradle 8.14.3, Python 3.13), `Activity` con WebView, servicio en primer plano. La app llama a
         `arranque.iniciar(...)` y carga la dirección que devuelve; ver el comentario de `android/python/arranque.py`.
   - [x] `web/` tiene que quedar como archivos de verdad en el teléfono (el servidor los lee del disco con
         `os.path.join(AQUI, "web")`): con Chaquopy eso se pide con `extractPackages`, o se copian al arrancar.
         Se copian al arrancar (`Programa.java`); comprobado en el emulador.
   - [x] FFmpeg para Android compilado en Actions (FFmpeg n9.1 y x264, por commit exacto; **sin MediaCodec** —la línea de comandos no puede darle la JavaVM— y **solo con los codificadores x264 y AAC**: faltan mp3, opus, vorbis, x265 y av1; después FreeType y libass para el texto), como
         `libffmpeg.so` y `libffprobe.so` en `jniLibs/<abi>/`, con `useLegacyPackaging = true`. ABI: `arm64-v8a` para
         teléfonos y `x86_64` para el emulador. Cada descarga, con su SHA-256.
   - [x] Permisos y carpetas (`INTERNET` también hace falta, para el socket local; en Android 10, `requestLegacyExternalStorage`). Comprobado: lee por la ruta y exporta a `Movies`; **sin comprobar** escribir el proyecto en `Documents/Moviola`: `READ_MEDIA_VIDEO`, `READ_MEDIA_AUDIO` y `READ_MEDIA_IMAGES` (Android 13 o más;
         `READ_EXTERNAL_STORAGE` en los anteriores), y pasarle a `iniciar` las carpetas del teléfono: Cámara
         (`DCIM/Camera`), Videos (`Movies`), Descargas, Música, Imágenes y Documentos. Los nombres van en castellano:
         la página los traduce. A comprobar en el emulador: que con esos permisos FFmpeg lea por la ruta, y que se
         pueda escribir el video exportado en `Movies` y el proyecto en `Documents/Moviola`.
   - [ ] Un proyecto `.moviola` traído de la PC no es un archivo «de medios»: hace falta «Importar» con el selector
         de Android, que lo copie a `Documents/Moviola`.
   - [x] APK como descarga de cada corrida (artefacto `Moviola-android-debug`); pruebas en emulador (Android 10 y 14, x86_64) con `android/probar_emulador.py`.
   - [ ] Fijar con SHA-256 lo que baja Chaquopy (numpy 1.26.2 y pillow 11.0.0 ya tienen versión fija; faltan los hashes, también de sus dependencias `chaquopy-*`).
   - [ ] Probar en un teléfono real y con el FFmpeg de `arm64-v8a` ejecutándose (se compila, pero nunca corrió).
   - [ ] En Android todavía dice cosas de PC: el aviso «Aceleración por GPU no disponible en esta PC», «con un
         clic», la ruta entera del teléfono en «Guardar en». «Mostrar en la carpeta» y los enlaces de «Acerca de»
         necesitan su versión de Android (un `Intent`).
3. **Lo que falta para igualar a la PC**: subtítulos (whisper.cpp), títulos y subtítulos quemados (letras libres que
   ya trae `motor/letras.py`), IA con ONNX, bajar videos, compartir hacia y desde otras apps.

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
  tkinter, GTK, onnxruntime y ctranslate2 bloqueados y el PATH vacío (FFmpeg solo como `libffmpeg.so`), y hace por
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
