# Moviola en Android: plan de trabajo y de verificación

Estado: **etapa 1 en curso**. Rama `android`. Nada de esto cambia cómo anda Moviola en Windows y Linux.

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
| Elegir archivos | Diálogo del sistema o tkinter | Selector de Android (`content://`): el archivo se copia a la carpeta de la app, o se pasa su descriptor |
| Trabajos largos | Hilos | Un servicio en primer plano con notificación, o Android los corta al apagar la pantalla |
| IA con ONNX | `onnxruntime` de Python | No hay rueda para Android: ONNX Runtime para Android (Java) llamado desde Python |
| whisper | `whisper-cli` | whisper.cpp compilado con el NDK, modelos `base` o `small` |
| Bibliotecas de Python | PyPI | El índice de Chaquopy trae NumPy, Pillow y sentencepiece; no trae `av`, `onnxruntime` ni `ctranslate2` |

## Etapas

1. **El motor sin PyAV y sin ventana** (se comprueba entero en Linux).
   - [x] Motor de cuadros con ffprobe y ffmpeg (`motor/video_cli.py`, `pruebas/prueba_video_cli.py`).
   - [ ] Un selector (`motor/cuadros.py`) que elige el motor: PyAV si está, si no el nuevo.
   - [ ] Sacar `av` del resto: `api/base.py`, `api/medios.py` (duración del audio), `motor/proxy.py`,
         `motor/sin_recodificar.py`, `motor/lotes.py`, `motor/objetos.py`, `motor/gpu.py`.
   - [ ] Arranque sin pywebview ni tkinter (`android/python/arranque.py`): solo el servidor.
   - [ ] Elegir archivos desde la página (un explorador servido por la API, limitado a las carpetas permitidas).
   - [ ] Interfaz para el dedo y pantalla angosta: línea de tiempo con arrastre y pellizco, paneles apilados.
2. **El APK** (se comprueba en GitHub Actions).
   - [ ] Proyecto Gradle con Chaquopy, `Activity` con WebView, servicio en primer plano.
   - [ ] FFmpeg para Android compilado en Actions (x264, MediaCodec; después FreeType y libass para el texto).
   - [ ] APK como descarga de cada corrida; pruebas en emulador (Android 10 y el actual).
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
  dedo, sin errores en la consola, sin desborde horizontal, botones de 48 px o más, y una captura de cada pantalla.

**Nivel 2, en GitHub Actions**
- El APK compila. En el emulador: la app abre, la página carga, importa un video de prueba, exporta 5 segundos y
  el resultado se revisa con `ffprobe`.

**Nivel 3, en un teléfono de verdad**
- Lo que ningún emulador muestra: un 4K de la cámara, exportar con la pantalla apagada, girar el teléfono, poco
  espacio libre, compartir un video hacia Moviola, la temperatura y la velocidad.

Regla: nivel 1 en verde antes de subir; nivel 2 en verde antes de pedir que alguien instale. Lo escrito y no
compilado se dice.

## Medido hasta ahora

- `motor/video_cli.py` contra `motor/video.py`, video 1080p H.264: abrir 0,10 s contra 0,04 s; un cuadro al azar
  144 ms contra 63 ms (Linux, 2 núcleos). En un teléfono va a ser más lento; el visor reproduce con `<video>`, así
  que los cuadros sueltos se usan para las miniaturas y para pararse en un cuadro exacto.
