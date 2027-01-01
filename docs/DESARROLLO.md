# Moviola para desarrolladores

Cómo correr Moviola desde el código, cómo se arman los instaladores, cómo está organizado el programa, cómo se prueba y por
qué se hizo cada cosa así. Para **usar** Moviola, el lugar es el [manual](MANUAL.md).

- El diseño (requisitos, arquitectura, interfaces, amenazas, plan de pruebas y cómo publicar): [`desarrollo/README.md`](desarrollo/README.md).
- Las decisiones con su porqué, una por una: [`desarrollo/DECISIONES.md`](desarrollo/DECISIONES.md).
- La auditoría del código: [`desarrollo/AUDITORIA-F8.md`](desarrollo/AUDITORIA-F8.md).
- Los planes y las propuestas: [`desarrollo/PLAN-FUNCIONES.md`](desarrollo/PLAN-FUNCIONES.md),
  [`desarrollo/PLAN-ARREGLOS-GRANDES.md`](desarrollo/PLAN-ARREGLOS-GRANDES.md), [`desarrollo/PROPUESTAS.md`](desarrollo/PROPUESTAS.md).
- El contrato entre módulos de la primera etapa (histórico): [`desarrollo/CONTRATO.md`](desarrollo/CONTRATO.md).
- Los cambios de cada versión: [`../CHANGELOG.md`](../CHANGELOG.md). Cómo colaborar: [`../CONTRIBUTING.md`](../CONTRIBUTING.md).

## Correr desde el código

En Windows hace falta Python 3.13, las bibliotecas de [`requirements.txt`](../requirements.txt) (`pip install -r requirements.txt`;
`ctranslate2` con `--no-deps`) y FFmpeg 7 o más nuevo, con ffprobe, en el PATH (`winget install Gyan.FFmpeg`). En Linux, las de
[`linux/requirements-linux.txt`](../linux/requirements-linux.txt) y FFmpeg 6 o más nuevo. Para armar el manual en PDF, además `markdown`.

Doble clic en `Moviola.bat`. Si algo falla y querés ver el error, usá `Moviola-consola.bat`,
que deja la consola abierta y enciende las herramientas de desarrollo del WebView.

Si en esa PC falta WebView2 (Windows 11 lo trae; algunos Windows 10 no), la app lo detecta y
abre sola en el navegador. También podés forzarlo con `Moviola-navegador.bat`. Si hay Chrome, Edge, Brave o
Chromium, se abre como aplicación: una ventana propia, sin pestañas ni barras, con un perfil aparte (en la carpeta de datos,
`navegador`) que no se mezcla con el de siempre. Si no hay ninguno, se abre una pestaña del navegador común. Cerrar esa ventana
(o la pestaña) apaga el programa.

También podés pasarle un archivo: `python app.py "C:\ruta\al\video.mp4"`.

Si algo sale mal, quedan dos archivos al lado del programa: `editor.log` (avisos y errores
tecnicos, se recorta solo) y `ultimo-error.log` (si la app no pudo arrancar).

## Llevarlo a otra PC (versión portátil)

```
python construir_portatil.py
```

crea `dist\Moviola-portatil\` (unos 550 MB, casi todo FFmpeg): el programa, **su propio Python** aislado, `ffmpeg.exe` y `ffprobe.exe`, las licencias,
`LEEME.txt` (la guía corta para quien lo reciba) y los tres `.bat`. Se copia la carpeta entera a la otra PC (pendrive,
red, zip) y se hace doble clic en `Moviola.bat`: **no instala nada, no pide administrador, no usa internet**.

- **No descarga nada**: copia el Python con el que se desarrolla y las bibliotecas que la app realmente usa (las calcula
  a partir de lo que declaran `av`, `pillow` y `pywebview`), y el `ffmpeg.exe` y el `ffprobe.exe` que están en el PATH. La app
  usa los dos: `ffprobe` para sondear los archivos (proxy, miniaturas, audio).
- **Aislado**: el Python copiado trae `python313._pth`, así que ignora `PYTHONPATH`, el Python de la otra PC y sus
  paquetes. `pruebas/prueba_portatil.py` arma el paquete y lo hace abrir, preparar un proxy y exportar con `PYTHONPATH`
  envenenado y sin Python, ffmpeg ni ffprobe en el PATH. (Esa prueba encontró que la primera versión no llevaba
  `ffprobe.exe` y las miniaturas fallaban en silencio.)
- Si la carpeta es de solo lectura (Archivos de programa, un recurso de red), la app escribe sus ajustes, el registro y
  la caché en `%LOCALAPPDATA%\Moviola`.
- Pide Windows 10/11 de 64 bits. WebView2 viene con Windows 11; si falta, la app se abre sola en el navegador.
- **Licencias**: el paquete incluye FFmpeg compilado con x264 y x265 (GPL) y PyAV trae esas mismas bibliotecas. Se puede
  usar y compartir libremente, pero la carpeta `licencias\` tiene que viajar con el programa y quien lo reparta debe
  ofrecer el código fuente de FFmpeg (el enlace está en `licencias\LEEME-LICENCIAS.txt`). El código propio es software libre
  bajo GPL v3 o posterior (ver **Licencia** más abajo). El nombre "Moviola" quedó definitivo (decisión de Diego); es también el
  nombre histórico de las mesas de montaje de cine y consta como marca de EE. UU. en una clase de servicios de otro rubro, así
  que conviene una búsqueda formal en el INPI antes de venderlo o publicarlo con ese nombre (ver DECISIONES.md).
- **No se pudo probar en una PC realmente limpia** (no hay otra a mano): el aislamiento se verificó acá, no en un Windows
  sin Python ni ffmpeg. Conviene un arranque de prueba en la PC del trabajo antes de repartirlo.

## Instalarlo en otra PC (instalador)

```
python construir_instalador.py
```

crea `dist\Moviola-instalador\` y `dist\Moviola-instalador.zip` (≈ 300 MB): se lleva a otra PC con Windows 10/11 de 64 bits, se descomprime
**todo** y se hace doble clic en `Instalar-Moviola.bat`. Instala **sin permisos de administrador** (PowerShell 5, el que trae Windows) y, por
consola, todo lo que Moviola necesita:

| Qué | Dónde queda | De dónde sale |
|---|---|---|
| Moviola, con su Python, sus bibliotecas y FFmpeg | `%LOCALAPPDATA%\Programs\Moviola` | del propio paquete (no baja nada) |
| whisper.cpp (`whisper-cli`) | `%LOCALAPPDATA%\Programs\whisper.cpp` | GitHub, versión fija `b5454` (la probada), con su SHA-256 |
| un modelo de whisper a elegir (turbo, turbo comprimido, small, base) | `%USERPROFILE%\whisper-modelos` | Hugging Face, con su SHA-256 |
| yt-dlp | `<Moviola>\bin\yt-dlp.exe` | GitHub, versión fija 2026.11.23 con SHA-256 (con `-YtdlpUltima`, la última) |
| Deno (el motor de JavaScript que yt-dlp usa con YouTube) | `<Moviola>\bin\deno.exe` | GitHub, versión fija 2.9.8 con SHA-256 |
| WebView2 (la ventana) | del sistema | Microsoft, solo si Windows no lo trae |
| accesos (Inicio, Escritorio), «Aplicaciones instaladas», doble clic en `.moviola` | `HKCU` y carpetas del usuario | — |

- **Lo que ya está no se vuelve a bajar** (whisper en el PATH o en las carpetas de siempre, cualquier `ggml-*.bin`, yt-dlp de WinGet...).
  Si no hay internet se instala solo Moviola con FFmpeg, y se puede repetir después. Volver a ejecutarlo **actualiza** (conserva ajustes y caché).
- **Todo lo que se baja se verifica**: si la suma SHA-256 no coincide, no se instala. Las descargas las hace `curl.exe` (retoma si se corta).
- Sin preguntas: `Instalar-Moviola.bat -Silencioso` (modelo recomendado: el turbo comprimido, 574 MB) o `-Modelo small`, `-SinYtdlp`, `-YtdlpUltima` (yt-dlp más nuevo que el probado), `-SinWhisper`,
  `-SinWebView2`, `-SinAccesos`, `-SinEscritorio`, `-SinAsociar`, `-Destino`, `-Whisper`, `-Modelos`, `-Forzar` (todo esto está en `instalador\instalar.ps1`).
- **Desinstalar**: «Aplicaciones instaladas» de Windows, el acceso del menú Inicio, o `Desinstalar-Moviola.bat`. Solo borra una carpeta que tenga
  la marca `.moviola-instalado`; los videos y proyectos del usuario no se tocan; lo que se bajó aparte (whisper, modelo) se pregunta uno por uno.
- Los scripts se guardan como UTF-8 **con BOM** (PowerShell 5 lee un `.ps1` sin BOM como ANSI y rompe las tildes).
- El instalador no está firmado: Windows puede mostrar un aviso de SmartScreen. Es texto plano y se puede leer entero.

## Linux (Debian, Ubuntu, Linux Mint)

Hay un paquete `.deb` para Linux Mint 22, Ubuntu 24.04 y Debian 13 o más nuevos (64 bits). Se arma desde cualquier
sistema con `python construir_deb.py` (no hace falta dpkg) y queda en `dist/moviola_<versión>_amd64.deb`.

```
sudo apt install ./moviola_<versión>_amd64.deb  # con internet: FFmpeg, GTK, WebKit, bibliotecas de Python y componentes
moviola-componentes --todo                      # sin sudo, solo para reintentar: va a ~/.local/share/moviola
```

- Al instalar se bajan también los componentes (whisper, yt-dlp, Deno y los modelos de IA) para quien instala, sin preguntar:
  antes avisa cuánto es (unos 2,3 GB). Los paquetes hasta la 1.3.0 no lo hacían.
- **Aerografo** (el editor de fotos, `aerografo/`) viene en el mismo paquete: va a `/opt/moviola/aerografo`, queda en el menú como
  **Aerografo** y se abre con `aerografo`. Usa el entorno de Python y el `motor` de Moviola (que lo reconoce como copia repartida
  por la marca `.moviola-deb`) y los mismos componentes: `moviola-componentes` suma los modelos U²-Net y LaMa (unos 384 MB; LaMa
  se baja de una revisión fija del repositorio, no de «main»). rawpy y pillow-heif van fijados con sumas; pillow-heif
  queda en la 1.8 porque la 1.9 pide Pillow 13 y en Linux sigue Pillow 12 hasta que se pruebe el 13 (subir los dos juntos).

- Queda en el menú como **Moviola**, y los proyectos `.moviola` se abren con doble clic. Desde una terminal: `moviola`,
  `moviola video.mp4` o `moviola-cli` (la línea de comandos).
- El programa va a `/opt/moviola`, con su propio entorno de Python (`/opt/moviola/venv`, lo arma el paquete con pip). La ventana
  es GTK con WebKit2 (pywebview con `gui='gtk'`) en vez de WebView2; si no carga (sin pantalla, sin WebKit2), se abre en el
  navegador. Arrastrar un archivo a la ventana anda por un camino propio (`_arrastre_gtk` en `app.py`): el de pywebview
  registra un evento con `eval`, que la política de la página no permite, y GTK WebKit no le entrega el archivo a la página;
  la ventana anota lo que se suelta y la página pide la ruta con `rutas_soltadas`. FFmpeg es el del sistema: hace falta el 6 o más nuevo (Mint 22, Ubuntu 24.04 y Debian 13 lo traen; Mint 21 trae el
  4.4 y Debian 12 el 5.1, que no alcanzan para exportar; por eso el paquete pide `ffmpeg (>= 7:6.0)`).
- Las bibliotecas de Python van con versión exacta y suma SHA-256 (`linux/requirements-linux.txt`, `pip --require-hashes`); se
  regeneran con `python docs/desarrollo/fijar_bibliotecas_linux.py`.
- Las letras del catálogo (Arial, Segoe UI...) no están en Linux: `motor/letras.py` usa la misma si está instalada y si no una
  libre equivalente (Liberation, DejaVu), vía fontconfig.
- `moviola-componentes` instala las mismas versiones que el instalador de Windows, verificadas con su SHA-256. whisper.cpp no
  publica el programa para Linux: se compila desde el código (hacen falta `git`, `cmake` y `build-essential`).
- Las funciones con IA andan con el procesador (ONNX Runtime común: DirectML es solo de Windows).
- La placa de video: NVIDIA con el controlador propietario (en Mint, «Administrador de controladores»); Intel y AMD con los
  controladores libres que ya trae (el paquete recomienda `va-driver-all` y `mesa-vulkan-drivers`). Para ver qué detectó:
  el control CPU / GPU / Automático, arriba a la derecha. `vainfo` (paquete `vainfo`) muestra si VA-API anda.
- Desinstalar: `sudo apt remove moviola`. Tus proyectos, ajustes y componentes en `~/.local/share/moviola` quedan.

## Línea de comandos (`moviola.py`)

Lo mismo, sin ventana (en la versión portátil: `Moviola-comandos.bat`). Todo corre en tu PC, sin internet.

```
python moviola.py presets                                    # las recetas
python moviola.py procesar carpeta\ --preset reel -o listos\   # una carpeta entera (con -r entra a las subcarpetas)
python moviola.py procesar *.mp4 --preset youtube --sin-subtitulos --formato cuadrado
python moviola.py exportar proyecto.moviola --formato vertical --normalizar --subtitulos quemar,srt
python moviola.py silencios entrevista.mp4 --umbral -38 --minimo 0.8   # lista los silencios, no cambia nada
python moviola.py transcribir entrevista.mp4 --idioma es       # escribe .srt, .vtt y .txt
python moviola.py medir entrevista.mp4                          # LUFS, pico y rango
python moviola.py herramientas                                  # que hay instalado (ffmpeg, whisper, yt-dlp)
```

`--json` escribe el resultado como JSON en la salida estándar (el avance va a la de error). Códigos de salida: 0 todo bien, 1 algo falló
(en un lote, al menos un archivo; los demás se procesan igual), 2 pedido mal escrito, 130 cancelado con Ctrl+C. Sin `-o`, cada resultado va a una
carpeta `moviola-salida` al lado del original. Nunca pisa archivos (`-v1`, `-v2`...).

Un proyecto con el efecto «Animación encima» no se exporta desde la línea de comandos: a la animación la dibuja la página
(lottie-web) y sin ventana no hay quien la dibuje. El comando lo dice y hay que exportarlo desde la ventana.

## Cómo está armado

Este resumen quedó en la 1.4. La descripción al día, con el modo Fotos, Android y las tres plataformas, está en
[`desarrollo/ARQUITECTURA.md`](desarrollo/ARQUITECTURA.md), y las interfaces, en [`desarrollo/INTERFACES.md`](desarrollo/INTERFACES.md).

```
app.py              arranca el servidor local y la ventana (o el navegador); junta la API
api/                la API que llama la página, por tema: base (lo compartido), proyecto, edicion, medios, exportar,
                    ia, descargas y sistema
motor/video.py      decoder PyAV persistente, indice real de cuadros, rotacion
motor/proxy.py      proxy de reproduccion: copia h264/aac liviana con la misma tabla de tiempos
motor/proyecto.py   modelo de edicion: pistas, clips, cortes, borrado con cierre, fundidos, deshacer
motor/exportar.py   exportador: 9:16 / 16:9 / 1:1 / original, audio solo, -14 LUFS, versionado
motor/lotes.py      presets y lotes: abrir, cortar silencios, subtitular, exportar, sin ventana
moviola.py          la linea de comandos (usa motor/lotes.py)
motor/gpu.py        deteccion REAL de aceleracion por GPU y politica CPU / GPU / Automatico
motor/audio.py      picos del waveform
web/edicion.js      la edicion en la interfaz: clips en los carriles, herramientas, inspector, vista previa
web/exportar.js     el dialogo Exportar: formato, encuadre, destino, progreso, cancelar, resultado
web/capas.js        un video encima de otro: lo que se ve de las pistas de arriba en el visor y el panel «Lugar en la imagen»
motor/tiras.py      tira de miniaturas de la timeline
motor/servidor.py   servidor HTTP local con token: interfaz, API, cuadros y medio (Range)
web/                interfaz: HTML, CSS y JS a mano, sin frameworks (la unica biblioteca de terceros es lottie-web,
                    en web/terceros/, que dibuja las animaciones Lottie)
pruebas/            pruebas automaticas (ver "Pruebas")
```

La interfaz y el motor hablan por **HTTP en 127.0.0.1**, no por el puente de pywebview. La
ventana nativa es solo un WebView apuntando a esa direccion, y la misma interfaz abre en cualquier
navegador.

Requisitos: ver [Correr desde el código](#correr-desde-el-código).

## Pruebas

Qué prueba cada grupo, en qué sistema se corre y qué no se cubre: [`desarrollo/PRUEBAS.md`](desarrollo/PRUEBAS.md).

Todas corren con `python -I pruebas/<archivo>.py` y terminan en `TODO BIEN` o listan lo que falló.
Para aislarse usan dos variables de entorno: `EDITOR_AJUSTES` (otro archivo de ajustes) y `EDITOR_SIN_GPU=1`
(no correr la detección de GPU al crear la API).

| Archivo | Qué cubre |
|---|---|
| `prueba_video.py` | motor de cuadros: índice real (VFR), acceso aleatorio, MPEG-PS, rotación, concurrencia |
| `prueba_servidor.py` | seguridad del servidor: token, Host, Origin, rutas fuera de `web/`, Range, conexión reutilizada |
| `prueba_formatos.py` | 19 formatos de video, 9 de audio, carátula de mp3 y archivo truncado, por el camino completo |
| `prueba_app.py` | la app completa con **ventana real**: teclado, mouse, reproducir/pausar, CSP, latido |
| `prueba_navegador.py` | modo navegador: apagado al cerrar la pestaña, archivo inicial, diálogo |
| `prueba_proxy.py` | el proxy: misma tabla de tiempos que el original en 14 formatos, HDR, entrelazado, rotación, caché, cancelar |
| `prueba_proyecto.py` | el modelo de edición: casos concretos + **propiedades al azar** (4000 secuencias / 62.000 operaciones) |
| `prueba_exportar.py` | el exportador, verificado **cuadro por cuadro** con códigos de barras y por frecuencia de audio; incluye los dos videos reales |
| `prueba_edicion_api.py` | la API de edición por HTTP: operaciones, errores con el proyecto actual, audio extra, concurrencia |
| `prueba_edicion_app.py` | la edición con la **ventana real**: se lee el código de barras de lo que se ve en pantalla tras cortar y borrar |
| `prueba_exportar_api.py` | la exportación por HTTP: nombres, opciones inválidas, un trabajo a la vez, cancelar, editar mientras se exporta, GPU solo si se eligió |
| `prueba_exportar_app.py` | el diálogo **Exportar…** en la ventana real: se maneja con clics y teclas, y se lee el código de barras del archivo que sale |
| `prueba_portatil.py` | arma la **versión portátil** y la hace trabajar en un entorno hostil: su propio Python, sin ffmpeg ni ffprobe del sistema |
| `prueba_auditoria.py` | regresiones de la auditoría del código: NaN/Infinity rechazados, una sola exportación a la vez, archivo dañado no queda abierto |
| `prueba_avisos_app.py` | que lo que dice la pantalla sea lo que pasa, en la **ventana real**: el tiempo total contra lo que se exporta, qué avisos mandan a «Vista previa», los números de Fotos, y en otra ventana que se presenta como un teléfono, que nada hable de la computadora |
| `prueba_tiras.py` | las miniaturas de la línea de tiempo: que alcance con leer los cuadros clave, que cada una sea de su momento (la imagen dice de qué segundo es), y los videos cortos, con pocos cuadros clave y de otros formatos |
| `prueba_objetos_app.py` | elegir un objeto con un clic y seguirlo, en la **ventana real** y con un rastreador de mentira: marcar, cancelar, que la mancha vaya con el objeto, pegar el logo y qué se ve sin el modelo |
| `prueba_efectos_app.py` | los efectos en la **ventana real**: agregar, ajustar (un cambio por vez), apagar, ordenar, quitar, deshacer y la vista previa en el visor |
| `prueba_previa.py` | la vista previa corta del motor: cada tramo sale igual que el mismo tramo del archivo exportado entero (cortes, velocidad y reversa, fundidos y transición, texto y claves, zoom) |
| `prueba_previa_app.py` | «Vista previa» en la **ventana real**: el botón, el cuadro, el tramo que se repite, la tecla P, cancelar y el proyecto de solo audio |
| `prueba_audio_suelto.py` | un audio «va con el video» o queda «fijo»: cada operación que corre clips, un micrófono sincronizado comparado con la imagen en secuencias al azar, por la API, y lo exportado sobre un tramo en negro |
| `prueba_pistas.py` | un video encima de otro, en el modelo: «Poner encima», el tope de pistas, la versión 4, cortes por tiempo, lo suelto no empuja, viaja con el clip principal, el lugar en la imagen con claves y pegado a un objeto, lo que el proyecto rechaza y 300 secuencias al azar |
| `prueba_pistas_exportar.py` | un video encima de otro, **exportado y medido cuadro por cuadro**: el reloj común, el recuadro, el orden de las pistas, opacidad y fundidos, claves de lugar y de tamaño, el recuadro pegado a un objeto, las islas, lo de arriba después del final, transiciones y velocidad, la pantalla verde sobre el video de abajo, sonido, subtítulos, GIF, vista previa y medidores |
| `prueba_pistas_api.py` | lo mismo por HTTP: lo que la página va a pedir, el tope de pistas que pone la API (dos en el teléfono), pegar el recuadro a un objeto, exportar, y pedidos mal armados |
| `prueba_pistas_app.py` | lo mismo **en la ventana**: «Poner encima», los carriles «Video 2» y «Video 3», la capa en el visor comparada con la cuenta del motor, arrastrar el recuadro (y sus claves), mover, recortar y cambiar de carril, el tramo negro en pausa y reproduciendo, tres pistas, el teléfono (una capa en movimiento, sin tercera pista), «Pegar a un objeto», borrar y deshacer |
| `prueba_negro.py` | montar entre pistas, en el modelo: dejar en negro (todo o solo la imagen), cerrar el hueco, los bordes y los clips al lado del negro, pasar un clip arriba y bajarlo, la voz de los videos de encima, y 400 secuencias al azar |
| `prueba_negro_exportar.py` | lo mismo, **exportado y medido cuadro por cuadro**: los tramos negros y su silencio, videos de 25 y 30 mezclados, un clip que cambia de línea sin que cambie la película, la música que baja con la voz de encima, lo que se transcribe, los silencios, la vista previa y los medidores |
| `prueba_negro_app.py` | lo mismo **en la ventana**: «En negro», el tramo que se dibuja y se elige, el cursor adentro, reproducir atravesándolo (el reloj, el video que retoma en su cuadro, arrancar, pausar y saltar ahí), el sonido que sigue solo, arrastrar entre líneas, los bordes, los botones, los avisos, y editar mientras se reproduce |
| `prueba_transiciones_encima.py` | las transiciones de un video de encima: el modelo (topes, fundidos, cortar, repetir, acortar, bajar, el sonido, el formato) y lo exportado, **comparado cuadro por cuadro con la misma transición en la pista principal**; en un recuadro, con opacidad, con claves y con el fondo quitado |
| `prueba_transiciones_encima_app.py` | lo mismo en la **ventana**: el panel con las dos, las marcas del clip, cómo se ve cada una en el visor (con el cursor y reproduciendo) y el aviso al bajar el clip |
| `prueba_ritmo.py` | buscar el ritmo de una música (`motor/ritmo.py`) con temas de pulso conocido (`musica_de_prueba.py`): acierto, corrimiento, tempo que cambia, lo que no tiene pulso; las marcas en el proyecto (poner, deshacer, «Doble», «Mitad», a mano, guardar, abrir un archivo con marcas rotas) y por la API, con FFmpeg de verdad |
| `prueba_ritmo_app.py` | el ritmo en la **ventana real**: el panel, «Buscar el ritmo», las marcas dibujadas y raleadas con el zoom, el imán y el cursor pegándose a ellas, la tecla M y un audio sin pulso |
| `prueba_animacion.py` | el efecto «Animación encima» sin ventana (Pillow hace de página): qué se dibuja para cada tamaño, recibir los cuadros y todo lo que se rechaza, las series guardadas y su limpieza, el proyecto (formato 3), **lo exportado medido cuadro por cuadro** (repetir, una sola vez, un tramo, otros cuadros por segundo, salteando cuadros, claves, transición, vista previa, GIF), la API y la biblioteca que va adentro (SHA-256 y licencia) |
| `prueba_animacion_app.py` | la animación en la **ventana real**, con lottie-web: elegir el archivo, el visor (lugar, tamaño, el cuadro que toca, el color después de agrandarla, «Repetir», arrastrarla, reproducir), exportar desde el cuadro («Preparando la animación…») con el dibujo donde va en cada cuadro del video, cancelar, un error al dibujar, una demasiado lenta y la vista previa |
| `prueba_audio.py` | los efectos de audio **medidos en el audio exportado** (nivel, frecuencia, picos, duración) y los silencios detectados y cortados, con el video exacto |
| `prueba_silencios_app.py` | el diálogo de silencios y la medición de volumen en la **ventana real** |
| `prueba_imagen.py` | los efectos de imagen **medidos en la imagen exportada** (color, curvas, LUT, ruido, enfoque, estabilizar con un marcador, rotar, recortar...) y las transiciones, con grises y tonos conocidos y con código de barras |
| `prueba_imagen_app.py` | los efectos de imagen y las transiciones en la **ventana real** |
| `prueba_descargas.py` | bajar de YouTube con un **yt-dlp de mentira** (sin internet): direcciones, que no se use nada para esquivar protecciones, errores en palabras claras, cancelar |
| `prueba_descargas_app.py` | el dialogo de YouTube en la **ventana real** (confirmar el derecho, errores, editar, sumar al proyecto, audio, cancelar) |
| `prueba_guardado.py` | guardar y abrir proyectos: ida y vuelta **exportando** (el archivo sale igual), archivos que faltan o se movieron, errores, recientes |
| `prueba_proyectos_app.py` | guardar, abrir, recientes, recuperación y el aviso de cambios sin guardar en la **ventana real** |
| `prueba_recientes_mini.py` | las miniaturas de «Abiertos hace poco»: que la página pueda pedirlas (`metodos()`) y que solo se arme la de un video **de esa lista** (ni otro archivo, ni un proyecto, ni uno borrado, ni una ruta con «..») |
| `prueba_picos_rango.py` | el motor del zoom de la onda (`picos_rango`): un tramo de volumen conocido da su volumen, a 10 ms se ve la forma de la onda, lo que pasa del final se recorta, y se rechazan los pedidos mal hechos (tramo vacío o al revés, NaN, columnas absurdas) |
| `prueba_tramo_audio.py` | los efectos sobre un tramo (silencio, ganancia, fundidos, invertir, normalizar) **medidos en el WAV exportado**: el tramo cambia y lo de afuera no; un fundido que cruza un corte es uno solo; subir de más (400 %) se rechaza sin dejar cortes; pedidos mal hechos |
| `prueba_tramo_audio_app.py` | el panel «Tramo marcado» en la **ventana real**: botones apagados sin tramo, Mayús + arrastrar marca el tramo sin mover el cursor, cada efecto en un solo «Deshacer», los dB fuera de rango avisan, y Normalizar lleva el pico a −1 dB |
| `prueba_zoom_onda_app.py` | el zoom de la onda grande en la **ventana real**: botones, rueda, Mayús + rueda, barrita de resumen, cursor que se queda en su lugar, clic dentro de la ventana, tecla 0, la regla de tiempo (etiquetas y marcas, de 120 s a 50 ms), el pellizco con dos dedos (zoom, desplazamiento, y que el dedo que queda no mueve el cursor), y la onda en estéreo (dos carriles de distinta altura, uno solo en un mono); y que acercado a 50 ms la onda se dibuja con su forma (que un tono parejo no sea un bloque liso) |
| `prueba_llamadas_pagina.py` | que **todo lo que la página pide a la API** (`llamar('…')` en `web/*.js`) esté en la tabla `metodos()` de `app.py`, y lo que Fotos pide en su servidor: si falta uno, la llamada da 404 y la pantalla queda vacía sin avisar (así se perdieron las miniaturas de inicio). Excepciones: `latido` y `editar_*` |
| `prueba_medios.py` | **tres videos distintos** en un proyecto: exportado medido (cada cuadro de su archivo, en orden, y el sonido), cuadros que pide el visor, reordenar, quitar, guardar/abrir, copia de reproducción de un MPEG-2 |
| `prueba_medios_app.py` | el panel de medios en la **ventana real**: el visor muestra el cuadro que corresponde de cada archivo (se lee el código de barras de lo que está en pantalla), la reproducción salta de un archivo a otro, las miniaturas, Orden |
| `prueba_salida.py` | los 7 tipos de archivo abiertos con ffprobe (contenedor, codec, pixel, sonido, 90 cuadros en orden), calidad medida con VMAF, GIF (tamano, cuadros, duracion), Opus y OGG |
| `prueba_salida_app.py` | el dialogo Exportar con los tipos, calidades y GIF en la **ventana real**, exportando de verdad |
| `prueba_subtitulos.py` | frases y estilo (modelo, 120 secuencias al azar), .srt/.vtt/.ass, el **texto quemado medido en la imagen exportada**, y la transcripcion real con whisper sobre una voz de Windows |
| `prueba_escenas.py` | cambios de escena, negros y congelados sobre un video de tramos conocidos, y en una linea de tiempo editada (cortes, velocidad, reversa) |
| `prueba_subtitulos_app.py` | subtitulos y escenas en la **ventana real** (transcribir, corregir, estilo, vista sobre el visor, exportar con subtitulos, cortar escenas) |
| `prueba_composicion.py` | logo, quitar fondo, texto y zoom lento: el **archivo exportado medido** (donde cae el logo en las 9 posiciones y en el lugar libre, en qué tramo aparece, color del fondo reemplazado, region y momento del texto, hacia donde se acerca el zoom) |
| `prueba_composicion_app.py` | los efectos de composicion en la **ventana real** (cuadro de texto, selector de imagenes) y exportados |
| `prueba_tiempo.py` | velocidad, cámara lenta, reversa, repetir y ducking: el modelo, 250 secuencias al azar y el **archivo exportado medido** (cuadros con código de barras, gris y tono de cada segundo, dB del ducking) |
| `prueba_tiempo_app.py` | velocidad, al revés, repetir y ducking en la **ventana real** |
| `prueba_gpu.py` | detección real, política CPU/GPU/Auto, decodificar por GPU, y el **respaldo** cuando un codificador falla |
| `prueba_gpu_app.py` | el control de aceleración en la **ventana real**: aviso, panel, cambio de modo, y de punta a punta con un NVENC que falla de verdad |
| `prueba_proxy_app.py` | el proxy en la **ventana real**: progreso, play antes de tiempo, pausa con el cuadro que coincide, cancelar, errores |
| `prueba_lotes.py`, `prueba_lotes_app.py` | presets («Reel en un clic»), lotes y la línea de comandos |
| `prueba_texto.py`, `prueba_texto_app.py` | editar por texto: palabras, pausas, muletillas, tiempos por palabra y karaoke |
| `prueba_linea_tiempo.py`, `prueba_linea_tiempo_app.py` | la línea de tiempo con el mouse: arrastrar, recortar bordes, zoom, imán |
| `prueba_dialogos.py`, `prueba_crear_proyecto_app.py`, `prueba_adaptable_app.py`, `prueba_acerca_app.py` | diálogos del sistema, «Crear un proyecto», la interfaz en distintas pantallas y «Acerca de» |
| `prueba_idiomas.py`, `prueba_frases.py` | los diez idiomas: que cada uno traduzca toda la lista de frases, y que toda frase que el código puede mostrar esté en la lista. La segunda recorre el código (`api/`, `motor/`, `aerografo/`, `app.py` y el JavaScript), arma cada texto como lo arma el programa y le aplica la regla de `web/i18n.js`: no depende de lo que haya mostrado una prueba de ventana |
| `prueba_arrastre_app.py` | arrastrar un archivo a la ventana en Linux: de lo que entrega GTK a las rutas, lo que contesta `rutas_soltadas` (una vez, solo lo recién soltado) y, con la **ventana real** de GTK, soltar sobre la ventana, sobre «Archivos» y en el modo Fotos. En Windows corre solo la parte de `rutas_soltadas`: ahí el arrastre lo registra pywebview |
| `prueba_miniaturas.py` | Android: las miniaturas del selector de archivos (un JPEG chico de cada foto o video, guardado en disco, solo de lo que está en las carpetas permitidas; el camino del teléfono, simulado). Cómo se ven, que se pidan solo las que están a la vista y el orden por fecha, en `prueba_selector_app.py` |
| `prueba_componentes.py`, `prueba_modelos_app.py` | Android: los modelos de subtítulos que el teléfono baja desde la app (`motor/componentes.py`, `web/modelos.js`). Sin salir a internet (una conexión de mentira: `internet_de_mentira.py`): que el catálogo sea el del instalador (los mismos archivos, tamaños y sumas), que solo se instale lo que coincide, seguir después de un corte, cancelar, la falta de lugar, solo https, y que el modelo bajado pase a ser el que se usa. En la ventana, con clics: la lista, el avance, cancelar, los errores y borrar. No prueba la conexión de verdad. |
| `prueba_onnx.py` | Android: la IA con ONNX Runtime de Java (`motor/onnx.py`). Con un `Onnx.java` de mentira (`onnx_de_mentira.py`) que cumple su contrato y corre el onnxruntime de Python: un modelo chico con los seis tipos que cruzan el puente y dimensiones libres, las salidas pedidas, arreglos no contiguos, los errores de Java y cerrar las sesiones dan lo mismo que directo; y si en la máquina están YuNet y RobustVideoMatting, `motor/caras.py` y `motor/fondo.py` dan resultados idénticos por el puente. No prueba el Java ni el teléfono. |
| `prueba_gpu_android.py` | Android: exportar con el codificador del teléfono (MediaCodec, `motor/gpu.py`). Con codificadores del FFmpeg de la máquina en su lugar (uno que anda, uno que entrega basura y uno que no existe): que en el teléfono solo se prueben esos dos, que el que codifica mal no pase (PSNR), los avisos sin hablar de «esta PC», que la huella cambie con la versión de Android, y que sin x265 se ofrezca H.265 si lo hace el teléfono. No prueba MediaCodec de verdad. |
| `prueba_instalador.py` | el instalador y el desinstalador, sin internet y sin tocar el perfil del usuario |
| `prueba_revision.py` | regresiones de la revisión de la 1.1.0: programa plantado en la carpeta actual, proyecto con `NaN`, cerrar con trabajos en curso, ajustes que se pisaban, transcripción larga |
| `prueba_video_cli.py`, `prueba_cuadros.py` | Android: el motor sin PyAV (`motor/video_cli.py`, `motor/cuadros.py`) **comparado contra PyAV** sobre los mismos archivos: datos, tabla de tiempos, cuadros clave y cuadros |
| `prueba_android_simulado.py` | Android: Moviola levantada con `android/python/arranque.py`, con PyAV, pywebview, tkinter, GTK y onnxruntime bloqueados y el PATH vacío; abre, entrega cuadros, edita y exporta por HTTP. Corre además, contra ese teléfono simulado, el caso de un video encima de otro de la prueba del emulador (`android/probar_emulador.py`, `dos_pistas`) |
| `prueba_imagenes.py` | Que un archivo disfrazado de foto no llegue a otro lector (Ghostscript) y que las HEIC y RAW vayan al modo Fotos |
| `prueba_actualizaciones.py`, `prueba_actualizaciones_app.py` | Buscar versiones nuevas, sin internet: que sin un «sí» no se consulte, qué se usa de la respuesta, el aviso y «Acerca de» |
| `prueba_privacidad.py` | Que cargar `motor` apague la telemetría de ONNX Runtime y que usar una sesión no deje ningún archivo en la carpeta personal |
| `prueba_capacidades.py` | Android: Moviola con un FFmpeg al que le faltan partes: no ofrece lo que no puede escribir, lo rechaza si llega igual y dice qué falta con palabras |
| `prueba_selector.py`, `prueba_selector_app.py` | El selector de archivos de la página (Android y PC): que no salga de las carpetas permitidas (en Windows, con otras mayúsculas, uniones, ocultos y rutas de red), los cuatro modos, los nombres que Windows no acepta, «Usar el selector del sistema…» y su ajuste, y en la **ventana real** (también en tamaño de celular) |
| `prueba_carpetas.py` | Las carpetas de partida del selector en la PC (`motor/carpetas.py`): las del usuario que da Windows, los discos sin unidades de red, y en Linux el `user-dirs.dirs` en castellano |

Las que usan dos videos reales del autor los buscan en la carpeta de la variable `MOVIOLA_VIDEOS_REALES` y, si no está, saltean esa parte. Con los dos reales
(un VFR de 15 min y un MPEG-2 entrelazado de 654 MB) se encontraron bugs que los clips
sintéticos no mostraban.

## Decisiones, y por qué

Todo lo que sigue está medido en esta máquina (Ryzen 5 5600GT, 32 GB, RX 6500 XT, NVMe),
con un clip de 60 s en 1080x1920 h264 a 30 fps. No son estimaciones.

### La GPU no se usa, a propósito

| Prueba | Resultado |
|---|---|
| `h264_amf` (codificar por GPU) | **falla**, error -22 |
| decodificar con `d3d11va` | 491 fps |
| decodificar por software (12 hilos) | **1196 fps** |

La RX 6500 XT no tiene motor de video: AMD le recortó el bloque VCN a ese modelo.
Y usar la GPU para decodificar es *más lento* que el software, porque copiar los cuadros
de la GPU a la CPU cuesta más de lo que ahorra. Todo el pipeline va por CPU, y sobra.

### Nunca un proceso ffmpeg por cuadro

Arrancar un proceso ffmpeg cuesta **70 ms**. Pedir un cuadro lanzando ffmpeg sale 230 ms,
que para arrastrar un cursor es inusable. Con PyAV y el decoder abierto en memoria:

| Operación | Medido |
|---|---|
| avanzar un cuadro (secuencial) | 0,84 ms |
| cuadro a JPEG 540x960 | 3,5 ms (32 KB) |
| cuadro a JPEG 270x480 | 1,1 ms (11 KB) |
| salto a un punto arbitrario (`seek`) | 134 ms (varía 49-212 según la distancia al keyframe) |

De ahí dos reglas en `motor/video.py`: el **seek inteligente** (si el cuadro pedido está
adelante y a 60 cuadros o menos, se decodifica secuencial en vez de hacer seek) y la **caché
LRU** de 120 cuadros. Medido: 4,1 ms por cuadro secuencial contra 134 ms por seek, y 0,016 ms
cuando el cuadro ya está en la caché.

Los 134 ms del seek no son overhead propio: con PyAV pelado, sin conversión a JPEG, los mismos
puntos dan 131,6 ms. Es el piso de lo que da PyAV en esta máquina. Por eso el frontend mantiene
**un solo pedido en vuelo** y descarta los viejos: si se disparan varios a puntos lejanos, se
encolan a 130 ms cada uno y la interfaz se siente pegajosa.

### `to_image()` sin reformatear antes cuesta 25 veces más

`frame.to_image()` convierte a RGB a resolución completa en Python: 22 ms.
`frame.reformat(width=W, height=H, format='rgb24')` hace lo mismo en C con swscale: 0,7 ms.
Siempre reformatear primero. El alto tiene que ser par o swscale falla.

### Por qué hay un servidor HTTP en una app local

Desde una página del WebView, el elemento `<video>` **rechaza** cualquier `file://`:

```
MEDIA_ELEMENT_ERROR: Media load rejected by URL safety check
```

Como la reproducción con audio sincronizado la queremos resolver con el `<video>` nativo (el
WebView sincroniza solo, y hacerlo a mano es el problema más caro de cualquier editor), hace falta
servirle el archivo por HTTP. Desde la etapa 2 ese mismo servidor sirve también **la interfaz, la
API y los cuadros**, y reemplaza al puente de pywebview. Ventajas: la misma interfaz corre en una
ventana nativa o en cualquier navegador (si falta WebView2), y los cuadros viajan como imagen
directa, no como base64.

Es lo único que queda escuchando en la máquina de otra persona, así que tiene defensas
(`motor/servidor.py`, probadas atacándolas en `prueba_servidor.py`):

- escucha **sólo** en `127.0.0.1`, con puerto efímero;
- un **token** aleatorio de 192 bits va en la ruta: sin él, todo da 404;
- valida `Host` (contra DNS rebinding), y en POST también `Origin` y `Content-Type: application/json`
  (un formulario o un `fetch` de otra página no pasa);
- sirve solo archivos de `web/` con extensión permitida y sin salirse de la carpeta;
- el medio abierto tiene su propio token, que cambia con cada archivo;
- la página lleva una política **CSP** que prohíbe cargar o enviar cualquier cosa fuera de este
  servidor. La garantía de "100% offline" la hace cumplir el navegador, y la prueba lo verifica
  intentando salir (queda bloqueado antes de tocar la red).

Nada sale de la máquina: loopback no toca la placa de red.

#### La conexión HTTP/1.1 se reutiliza: hay que leer SIEMPRE el cuerpo de un POST

Un bug real que solo apareció con un navegador de verdad: el servidor respondía `POST /api/latido`
sin leer su cuerpo de 2 bytes (`[]`). Esos bytes quedaban en la conexión y el pedido siguiente
llegaba como `[]GET /...`, que volvía con **501**. El `<video>` recibía un error, nunca pedía el
archivo, y mostraba "Format error", un mensaje que no apunta a la causa. Las pruebas no lo veían
porque abrían una conexión nueva por pedido. Regla: `_atender` consume el cuerpo de todo POST antes
de decidir nada, y la prueba `8b` mezcla pedidos en una sola conexión.

### Proxy de reproducción (`motor/proxy.py`)

El `<video>` del navegador solo reproduce h264 + aac en mp4 de 8 bits 4:2:0. Para todo lo demás
se genera un mp4 h264/aac de lado corto ≤ 720 (nunca agranda) y audio estéreo, en una carpeta
`cache/` junto al programa (tope de 5 GB, se limpia solo lo menos usado). Solo sirve para
ver y escuchar: el cuadro por cuadro, las miniaturas y el espectro siguen saliendo del original.

Lo que se aprendió al hacerlo, medido con los dos videos reales de Diego:

- **El proxy tiene que conservar la tabla de tiempos del original.** La interfaz calcula el cuadro
  de una pausa con la tabla del original. Si el proxy pasara un VFR a framerate fijo, la pausa
  mostraría otro cuadro. Por eso: `-fps_mode passthrough` (ni duplica ni descarta cuadros), base de
  tiempo fina (`-enc_time_base 1/90000`), y el desentrelazado es `yadif=mode=0` (un cuadro de salida por
  cada cuadro de entrada; con `mode=1` se duplicarían).
- **`-fflags +igndts` es imprescindible.** En un video real de 15 min (captura de pantalla / WhatsApp)
  el `pts` de cada cuadro va 1,25 s **adelantado** del `dts` del paquete. Apenas un cuadro trae el `pts`
  13 ms hacia atrás, ffmpeg concluye que los `pts` no son confiables y pasa a usar el `dts` **para todo
  el resto del archivo**: el proxy quedaba con 1,26 s de atraso (un desfase de sincronía real, no solo
  de tabla). Con `igndts` usa siempre el `pts`. Se vio con `ffprobe -show_frames`, comparando
  `pts_time`, `pkt_dts_time` y `best_effort_timestamp_time`.
- Algunos decoders entregan un cuadro con el tiempo hacia atrás; el codificador exige tiempos crecientes
  y se atasca (`dts` +1 tick por cuadro). El filtro `setpts` los fuerza a ser estrictamente crecientes
  con el mínimo desvío (13 ms en ese video).
- El HDR (`smpte2084`, `arib-std-b67`) se pasa a SDR con tonemap; sin eso sale lavado y gris.
- La rotación de celular queda aplicada (ffmpeg la aplica al transcodificar).
- **Validación del proxy:** `ffprobe` no detecta un archivo truncado, porque con `faststart` el índice
  está al principio y un proxy cortado a la mitad igual informa la duración completa. Por eso cada
  proxy lleva un archivo `.ok` con el tamaño final: sin él, o con otro tamaño, se regenera.
- En Windows, borrar un `.parcial` justo después de matar ffmpeg falla (sigue bloqueado un instante):
  `_borrar()` reintenta.
- Si se abre otro archivo mientras se prepara uno, el trabajo anterior se cancela; si dos pedidos piden
  el mismo archivo a la vez, se transcodifica una sola vez.

Tiempos medidos en esta máquina (Ryzen 5 5600GT, solo CPU): MPEG-2 1080i de 5 min 25 s en 43 s;
VFR de 15 min a 360×640 en 27 s.

### Aceleración por GPU (`motor/gpu.py`)

**No se fía de lo que dice ffmpeg.** `ffmpeg -encoders` y `-hwaccels` listan lo que la *build* soporta, no
lo que tiene la PC: en esta máquina, sin NVIDIA ni Intel, igual listan `nvenc` y `qsv`. Por eso cada
capacidad se **prueba de verdad**: se codifica 1 s con cada codificador y se decodifica un clip con cada
acelerador. Tarda ~11 s la primera vez; el resultado se guarda en `ajustes.json` y solo se repite si
cambia el equipo, el controlador o el ffmpeg (huella), o si la persona toca "Volver a comprobar".

Lo que se midió en la PC de desarrollo (Ryzen 5 5600GT + Radeon RX 6500 XT) y está en las pruebas:

- **Ningún codificador por hardware funciona** (nvenc/qsv/amf dan `-22`). La RX 6500 XT no trae el bloque
  de video de AMD.
- **`h264_mf` (Media Foundation) dice OK, pero es una mentira útil:** por defecto usa el codificador por
  **software** de Microsoft. Con `-hw_encoding 1` (obligar a hardware) falla con "could not find any MFT".
  Si se lo hubiera contado como GPU, la app habría prometido una aceleración que no existe. La detección lo
  prueba siempre con `-hw_encoding 1`.
- **Decodificar por GPU anda pero es entre 3 y 6 veces más lento** que el procesador en 1080p (d3d11va 4,1×,
  dxva2 5,7×, d3d12va 4,9× en h264). Por eso "Automático" no la usa acá.
- **PyAV informa `is_hwaccel = True` aunque caiga a software** (con MPEG-2 pidió GPU y el flag dice que sí,
  pero el cuadro sale `yuv420p` y no `nv12`). Para saber si realmente se usó la GPU se mira el formato del
  primer cuadro (`nv12`/`p010`). Es aproximado y está marcado así.
- **PyAV acepta cualquier nombre de acelerador sin quejarse y elige uno por su cuenta.** Se valida el nombre
  contra `hwdevices_available()` antes de usarlo.

**Qué placas cubre** (2026-12-05, pedido de Diego: «que cubra todas las GPU posibles»). Se prueban, en este orden, los de cada
marca y después los genéricos, que sirven con cualquier placa que tenga el controlador:

| | Windows | Linux |
|---|---|---|
| NVIDIA | NVENC | NVENC (con el controlador propietario de NVIDIA) |
| Intel | Quick Sync | Quick Sync y VA-API |
| AMD | AMF | VA-API (controlador libre Mesa) y AMF (controlador AMD PRO) |
| Cualquier placa | Direct3D 12, Media Foundation por hardware, Vulkan | VA-API, Vulkan |

VA-API, Vulkan y Direct3D 12 no toman la imagen de la memoria común: se abre la placa antes de las entradas
(`-init_hw_device`) y se le sube cada cuadro al final del filtro (`format=nv12,hwupload`; en la exportación, `[vout]` →
`[vgpu]`). Eso lo arma `entrada_codificador()`. Con dos placas en Linux (una notebook con Intel y NVIDIA) VA-API prueba cada
`/dev/dri/renderD*` y usa la primera que codifica. Para decodificar se suma Vulkan en los dos sistemas y Quick Sync en Linux.
La detección prueba cada codificador **con los mismos argumentos con que se usa**: si a ese FFmpeg no le sirve una opción,
el codificador no se ofrece. En esta PC (RX 6500 XT) D3D12 y Vulkan abren la placa y suben la imagen bien, y fallan al
abrir el codificador («Device does not support the VK_KHR_video_encode_queue extension»): la placa no tiene ese bloque.
El camino de subir la imagen está probado de punta a punta (proxy y exportación) con la placa de esta PC.

**Política:** *CPU* siempre usa el procesador. *GPU* usa la GPU donde pueda (si se la pide sin que haya
codificador, cae al procesador y lo explica). *Automático* usa la GPU solo donde le gana al procesador (se
mide): codifica el proxy con GPU si hay, y decodifica con GPU solo si es más rápido. Por defecto: CPU.

**El respaldo es la garantía:** si un codificador de GPU falla, o produce tiempos que no coinciden con los del
original, el proxy se **repite con el procesador** y se le avisa a la persona. Nunca se queda sin reproducción
por culpa de la GPU. Esto SÍ está verificado de punta a punta, usando NVENC (que acá no existe y falla de verdad).

**Verificado en hardware real (2026-12-05):** en una notebook con Ryzen 5 7520U (gráficos Radeon 610M, Windows 11) la detección
encontró AMD AMF, y un video de 1:30 en 1080p a 30 cuadros se exportó en MP4 H.264 (calidad alta) con la GPU en segundos, sin
caer al procesador (67,8 MB). Ahí decodificar con la GPU resultó 1,8 veces más lento que el procesador.

**Lo que NO se pudo verificar** (no hay el hardware): que un codificador NVENC / Quick Sync / AMF **que sí
funcione** produzca un proxy bueno. Los argumentos de cada uno (`_ARGS_CODIFICADOR` en `motor/gpu.py`) salen de la
documentación de ffmpeg y están sin probar en hardware real; ese camino se ejercitó con un codificador real
distinto de x264 (Media Foundation por software) puesto en su lugar. Tampoco hay medición de rendimiento de
ninguna GPU para codificar. Si en la PC del trabajo hay una NVIDIA o una Intel, es lo primero para probar.

**Gráficos integrados:** el procesador de esta PC trae gráficos AMD integrados que Windows no muestra, así que
probablemente están desactivados en la BIOS. La app lo dice como pista (no puede comprobarlo). Activarlos
podría habilitar la codificación por hardware. Es un cambio de BIOS y lo tiene que hacer la persona.

El cambio de modo se aplica al abrir el próximo archivo (no reabre el que está abierto).

### Modelo de edición (`motor/proyecto.py`)

Un `Proyecto` tiene **fuentes** (archivos), **pistas** (`V1` video, `A1` audio del video, `A2`... audio extra, y `V2` y
`V3`, video puesto ENCIMA del de `V1`) y **clips**: un tramo de una fuente (`desde`/`hasta`, en segundos de la fuente)
puesto en la línea de tiempo (`inicio`). Los clips del video y su audio comparten un **grupo** y se cortan y borran
juntos. Es Python puro, sin ffmpeg ni interfaz, para poder probarlo a fondo solo.

`V1` con `A1` es el **bloque principal**: borrar cierra el hueco, y cambiarle el largo a un clip corre todo lo que sigue. Un
**hueco** en `V1` se ve negro y es la falta de un clip: aparece solo si se lo pide («Dejar en negro», o pasar un clip a una
pista de arriba), y al lado de uno nada se corre. Todo lo demás es **suelto** (la música, y los videos de `V2` y `V3` con su audio, que va a una pista de audio extra): se pone
donde uno quiere y no empuja a nadie. Un clip de `V2` o `V3` lleva además su **`capa`**: cómo se ve sobre lo de abajo (a
pantalla completa o en un recuadro, con lugar, tamaño y opacidad que se animan con claves). Tiene la forma de un efecto
(`motor/efectos.CAPA`) pero no está en el catálogo. La grilla de cuadros la da `V1`: un clip de arriba se corta en el
instante exacto, sin llevarlo a un cuadro suyo. Al reordenar un clip principal, los de arriba que empiezan sobre él
viajan con él. Tope: tres pistas de video (el teléfono deja armar dos; lo decide la API). Lo prueban
`pruebas/prueba_pistas.py` (el modelo), `pruebas/prueba_pistas_api.py` (por HTTP) y `pruebas/prueba_pistas_app.py` (en la
ventana).

El archivo de proyecto se guarda con la versión más baja que alcance: 2 si alguna clave tiene curva, 3 si usa una
animación, 4 si tiene un video encima de otro, 5 si la pista principal tiene un hueco. Así un proyecto que no usa lo nuevo lo sigue abriendo una Moviola anterior.

Garantías (todas verificadas, ver `pruebas/prueba_proyecto.py`):

- **Un corte cae siempre en un límite de cuadro real** de la fuente (el inicio de un cuadro o el final), también en
  video de framerate variable: se ajusta al más cercano. Nunca queda un cuadro partido.
- **Borrar un tramo lo saca de TODAS las pistas y cierra el hueco en todas a la vez.** Así la sincronía entre video y
  audio no se pierde, y un audio de fondo que cruzaba el tramo también se corta y se corre.
- **Cada operación es una transacción:** si falla, o explota a la mitad, el proyecto vuelve exacto a como estaba.
- **Deshacer y rehacer** (hasta 200) restauran el estado exacto; el historial guarda copias del estado, no operaciones
  inversas (más simple y a prueba de errores).
- Un fundido de entrada queda en la mitad izquierda de un corte y el de salida en la derecha; cada mitad acota los
  suyos a su largo nuevo.

Las pruebas incluyen **propiedades al azar**: miles de secuencias de operaciones donde, tras cada una, el proyecto
sigue válido, el video y el audio siguen sincronizados, V1 no tiene huecos que nadie pidió, y deshacer todo vuelve al inicio. Esas
pruebas encontraron un bug real que las pruebas escritas a mano no veían: cortar un clip con un fundido de 8 s en un
punto temprano dejaba la mitad izquierda *más corta que su propio fundido*, un estado inválido.

Para la interfaz: tras un error el modelo restaura una **copia** del estado; no hay que guardar referencias a clips,
sino volver a leer el proyecto después de cada operación.

### El diálogo Exportar (`web/exportar.js` + `app.py`)

- **Se exporta una copia.** Al apretar *Exportar* el motor toma una copia de las pistas y trabaja en un hilo: si se
  sigue editando mientras tanto, el archivo no cambia (lo verifica `prueba_exportar_api.py`).
- **Un trabajo a la vez**, con progreso (se consulta cada 0,3 s) y cancelar. Cancelar borra lo que se había escrito.
- **Modo Automático = procesador.** Para el archivo final importa más la calidad que la velocidad: solo el modo *GPU*
  elegido a propósito usa el codificador de hardware, y si falla se exporta con el procesador y se avisa.
- **La interfaz no manda rutas para abrir.** *Mostrar en la carpeta* abre solo el último archivo que la app exportó;
  no acepta una ruta de afuera.
- El diálogo es un `<dialog>` modal: mientras está abierto ninguna tecla llega a los atajos del visor (Espacio no
  reproduce, `S` no corta, `Supr` no borra) y Esc no lo cierra si se está exportando. Si se abre otro archivo con el
  diálogo en el formulario, se cierra solo; una exportación en curso sigue.
- Clase CSS propia (`exp__op`): reusar `acel__op` rompía los botones del panel de aceleración, que recorre todos los
  `.acel__op` de la página.

### Efectos por clip (`motor/efectos.py`, `web/efectos.js`)

Un clip tiene una lista de efectos (`{id, tipo, activo, params}`). **El catálogo vive en un solo lugar**, `motor/efectos.py`: cada efecto
declara sus ajustes (rango, valor por defecto, unidad) y cómo se traduce a un filtro de ffmpeg. De ahí salen solos la validación, los
controles del panel de Propiedades (`efectos.js` no conoce ningún efecto) y el grafo del exportador. Para sumar un efecto: una entrada en `EFECTOS`
y su traducción. Hoy hay tres de ejemplo: **Brillo, contraste y saturación** (`eq`), **Voltear** (`hflip`/`vflip`) y **Quitar graves** (`highpass`).

- **Orden**: los efectos se aplican en el orden de la lista, después de encuadrar y escalar y antes de los fundidos; en audio, antes del volumen y los
  fundidos. Se pueden subir y bajar.
- **Un valor fuera de rango se rechaza**, no se recorta en silencio: si no, lo que se ve y lo que se exporta podrían no coincidir.
- **Al cortar un clip, cada mitad lleva su propia copia** de los efectos. El exportador solo une dos clips contiguos si sus efectos son iguales.
- **Vista previa**: los de video se ven en el visor con un filtro del navegador (aproximado); los de audio se oyen en «Vista previa» y al exportar. Lo exportado es lo exacto,
  y se verificó midiendo la imagen y el audio del archivo que sale.
- No entran acá los efectos que cambian el tiempo (velocidad): rompen la cuenta de cuadros exacta y necesitan su propio diseño.

**Efectos de audio** (fase 2): Quitar graves, Quitar agudos, Graves y agudos, Quitar ruido de fondo, Quitar clics, Nivelar la voz, Compresor, Puerta de ruido,
Limitador, Eco, Cambiar el tono (sin cambiar la duración) y Al revés. Un clip de audio con efectos se fuerza a durar exactamente lo mismo (el eco y el tono agregan o
quitan milisegundos): si no, todo lo que viene después se correría y el audio se desfasaría del video.

**Efectos de imagen** (fase 3): Temperatura de color, Curvas de luz, LUT (archivo .cube/.3dl), Reducir ruido de imagen (rápido o fino), Enfocar o suavizar, Estabilizar, Rotar, Recortar bordes,
Corregir distorsión de lente y Enderezar el horizonte. Los que cambian el **tamaño** de la imagen (rotar, recortar bordes) se aplican **antes de encuadrar**, así que el formato de salida
(9:16, 16:9...) trabaja con la imagen ya girada o recortada. Una LUT o un análisis previo se llevan a una carpeta de trabajo temporal y el filtro usa solo su nombre (sin escapar rutas de Windows).
**Estabilizar** corre en **dos pasadas** (analiza el movimiento de la cámara y después lo compensa); en las pruebas el temblor de un marcador bajó de 25,8 a 0,0 px. No hay vista previa de estos efectos: se ven al exportar (cada tarjeta lo avisa).

### Bajar un video de YouTube (fase 8)

*Bajar de YouTube* (pantalla de inicio y panel de Medios): pegás la dirección de **un** video, elegís la calidad (o solo el audio en MP3), marcás que **tenés derecho a usarlo** (es tuyo, de libre difusión o con licencia que lo permita) y lo baja a `Videos\Moviola descargas`;
después lo editás o lo sumás al proyecto. Moviola **no esquiva ninguna protección** (sin cookies, sin cambio de país): si YouTube no deja bajar un video, te explica por qué. Usa el **yt-dlp que ya tengas instalado** (`winget install yt-dlp.yt-dlp`); Moviola no lo descarga por su cuenta.

### Proyectos y varios videos (fase 7)

- **Pantalla de inicio**: *Editar un video* o *Abrir un proyecto*, con la lista de lo abierto hace poco. Si la última vez se cerró con trabajo sin guardar, ofrece **Recuperarlo** (el programa va guardando una copia solo, un par de segundos después de cada cambio).
- **Guardar** (Ctrl+S) y **Guardar como…**: el proyecto es un archivo `.moviola` con todo lo editado (cortes, efectos, velocidad, subtítulos, música…). Cuando hay cambios sin guardar, el botón lo marca y antes de abrir otra cosa pregunta qué hacer.
  Si cuando lo abrís falta algún video, dice cuál; si moviste la carpeta entera (proyecto y videos juntos), los encuentra solo.
- **Panel Medios** (arriba, en la columna de la derecha): *Agregar videos o fotos…* los suma al proyecto (también podés soltarlos sobre el panel); cada uno tiene **Al final** y **En el cursor** (cae en el borde de clip más cercano y lo que sigue se corre), y se saca con la ✕ si no se usa.
  Los videos pueden ser de distinto tamaño y de distintos cuadros por segundo: el exportado toma el tamaño y los cuadros del primero. **Mover antes / Mover después** (sección *Orden* del clip elegido) cambia el orden. La vista previa salta de un archivo a otro con una pausita (al exportar no existe).
  Los subtítulos, los silencios y las escenas funcionan igual con varios videos.

### Tipos de archivo de salida (fase 6)

En *Exportar*, además de la forma de la imagen (original, vertical, horizontal, cuadrado), elegís el **tipo de archivo**: MP4 H.264 (el más compatible), MP4 H.265 (más chico), MP4 AV1 (el más chico, tarda más), WebM VP9 (para la web), MOV ProRes 422
(para seguir editando en otro programa), MKV H.264 y **GIF animado** (con ancho y cuadros por segundo; sin sonido, hasta 2 minutos). Salvo ProRes y GIF, elegís la **calidad** (alta, equilibrada o liviana). Para solo audio se suman **Opus** y **OGG**.
El H.265 puede usar la placa de video si la elegiste en la aceleración por GPU y esta la soporta; si no, usa el procesador.

### Subtítulos y escenas (fase 5)

- **Subtítulos…** (franja de herramientas, *Lo que se dice*): *Transcribir* escribe lo que se dice en la pista de voz (A1) **tal como quedó el montaje**, con el idioma que elijas y un máximo de letras por frase. Cada frase se corrige a mano (texto, inicio,
  final), se agregan o se quitan, y se elige cómo se ven (letra, tamaño, color, contorno, fondo oscuro, mayúsculas, posición). La frase actual se ve sobre el visor. Si después cambiás el montaje, avisa que pueden estar corridas.
- Al **exportar**, si hay frases aparecen las opciones *Quemarlos sobre el video*, *.srt* y *.vtt* (los archivos quedan al lado del video con el mismo nombre).
- La transcripción usa el **whisper que ya tengas instalado** (`whisper-cli` y un modelo `ggml-*.bin`, por ejemplo en `~/whisper-modelos`); Moviola **no descarga nada**. Si falta, el dialogo lo dice y podés escribir las frases a mano. La excepción es el **teléfono**, que no tiene instalador: el APK trae el modelo `base` y en *Subtítulos → Cambiar el modelo…* se puede bajar uno mejor (`motor/componentes.py`: el mismo catálogo, con las mismas sumas, que el instalador; quedan en `programas/whisper-bajados`).
- **Escenas…**: busca cambios de escena, tramos negros y tramos congelados; podés cortar en cada cambio o sacar los tramos de una vez (un solo Deshacer).

### Composición: logo, fondo, texto y zoom (fase 4b)

Cuatro efectos nuevos en *Efectos de video* (se ven **al exportar**, la vista previa no los muestra):

- **Logo o imagen encima**: un `.png` (mejor con fondo transparente), `.jpg`, `.webp` o `.bmp` en una de 9 posiciones, con su tamaño (% del ancho), opacidad y margen.
- **Quitar el fondo verde o azul**: lo vuelve transparente y pone atrás un color (negro, blanco, gris) o una imagen.
- **Texto o título**: escribís el texto (puede tener varios renglones, acentos, comillas, lo que sea: se dibuja tal cual), elegís letra, tamaño, color, contorno, fondo oscuro, posición y entre qué segundos del clip se ve.
- **Zoom lento**: acercar o alejar de a poco durante el clip, hacia el centro que elijas.

### Velocidad, reversa, repetir y ducking (fase 4a)

- **Velocidad** (Propiedades > *Velocidad y tiempo*): de ¼× a 4×, del clip y de su audio enlazado. El audio **conserva el tono** (o suena "como una cinta" si se desmarca). A menos de 1× se puede pedir
  **cámara lenta suave** (se inventan los cuadros que faltan; tarda bastante más al exportar). Un clip dura `(tramo usado) ÷ velocidad` en la línea de tiempo y **todo lo que sigue se corre** en todas las pistas
  (si eso hiciera que dos músicas se pisen, avisa y no cambia nada). La vista previa la reproduce a su velocidad.
- **Al revés**: el clip y su audio de atrás para adelante. Se ve bien al exportar, pero la vista previa **no** lo reproduce (se recorre con las flechas). Un clip muy largo y pesado al revés se rechaza antes de empezar
  (guarda todos los cuadros en memoria).
- **Repetir este clip** de 2 a 20 veces; un solo Deshacer lo saca.
- **Música y voz (ducking)**: en una pista de música, *Bajar cuando habla el audio del video*: la música baja sola mientras suena la voz y vuelve cuando calla (3 a 24 dB). Se oye al exportar.
- La cantidad de cuadros de cada clip con otra velocidad se fija **exacta** sobre el tiempo acumulado, para que el video no se corra del audio.

### Transiciones (`motor/proyecto.py`, `motor/exportar.py`, `web/efectos.js`)

- Una **transición de entrada** por clip, entre dos clips pegados: disolvencia, fundido por negro o blanco, disolvencia granulada, deslizar, cortina, círculo, pixelar y acercarse. Se elige en
  Propiedades > *Transición de entrada* (aparece solo si el clip tiene otro pegado antes y sobra imagen y sonido a los lados del corte). Va en el video y en su audio enlazado (fundido cruzado).
- Está **centrada en el corte** y usa la mitad de su duración de la imagen y el sonido que **sobran** a cada lado (fuera del tramo que se usa): por eso **no cambia lo que dura el proyecto** y
  los cuadros fuera de la transición siguen exactos. La duración máxima sale de ese material sobrante (hasta 3 s).
- Una transición entre dos mitades de la **misma toma continua** no se nota (las dos muestran el mismo instante): sirve cuando se borró algo en el medio o cuando son tomas distintas.
- Reemplaza a los fundidos de sus bordes. Si después un corte o un borrado la deja sin clip pegado, o sin material, el motor la saca sola, dentro del mismo paso de deshacer.
- Se ve en la vista previa (P) y al exportar; en el visor, no.
- Un **video de encima** tiene dos, al entrar y al salir, contra lo que se ve debajo. Es otro camino (`_terminar_capa` en `motor/exportar.py`): se hacen con la transparencia del clip. En el visor sí se ven
  (`transicionDeCapa` en `web/capas.js`). El porqué está en `desarrollo/DECISIONES.md`.

### Cortar silencios y medir el volumen (`motor/silencios.py`, `web/silencios.js`)

- **Silencios…** (franja de herramientas, *Lo que se dice*): se elige desde qué nivel es silencio, cuánto tiene que durar y cuánto margen dejar; *Buscar silencios* muestra
  cuántos hay, dónde, cuánto sumarían y cómo quedaría el proyecto, **sin cambiar nada**; *Cortar* los borra todos cerrando cada hueco en todas las pistas, así que el video,
  el audio y la música siguen sincronizados, y **un solo Deshacer los devuelve todos**.
- Se analiza el audio **original** de la pista A1 (una pasada de ffmpeg por archivo) y los silencios se llevan a la línea de tiempo clip por clip: sirve aunque ya se hayan
  hecho cortes. Un silencio que cruza un corte cuenta como uno solo. Se deja 0,1 s de margen a cada lado para no comerse el principio de una palabra.
- **Medir el volumen del proyecto** (Propiedades > Audio): LUFS, pico y rango de todo como queda al exportar (con efectos, volumen y fundidos), con una pista para redes (−14).
- Limitación: el análisis no se puede cancelar y en un archivo de horas tarda (decodifica el audio completo).

### Exportador (`motor/exportar.py`)

Formatos de video: `original`, `vertical` (1080×1920), `horizontal` (1920×1080), `cuadrado` (1080×1080), con
encuadre `recortar` (llena el cuadro, centrado o en un punto de foco) o `barras`. De audio: `wav`, `mp3`, `flac`,
`m4a`. Opcional: normalizar a -14 LUFS (dos pasadas). Nunca pisa un archivo: numera `-v1`, `-v2`...

Decisiones que importan para que el resultado sea **exacto**, no solo plausible:

- **Cada clip es una entrada propia con `-ss`/`-t`.** Cortar 10 s de un video de una hora no decodifica la hora
  (20 s de un video de 15 min se exportan en 2 s). Se afina con `trim` y media milésima de tolerancia para que ningún
  cuadro se pierda ni sobre por redondeo.
- **`-fflags +igndts` en cada entrada**, por lo mismo que en el proxy (ver arriba).
- **El cero de la línea de tiempo es el primer cuadro de la fuente**, no el inicio del contenedor (en el `.mpg` de
  Diego difieren 0,2 s). Se compensa al recortar; por eso `Video.info()` informa `inicio`.
- **El filtro se pasa por archivo (`-/filter_complex`).** Con cientos de cortes no entra en la línea de comandos de
  Windows (32.767 caracteres): se probó con 180 clips y un filtro de 41.617 caracteres. (En ffmpeg 9
  `-filter_complex_script` ya no existe.)
- **Salida siempre a framerate constante.** Un VFR se lleva a 24/25/30 según su promedio (el de Diego, 22,4 → 24).
- El audio se arma por pista: cada clip con su volumen y fundido (curva a elección), los huecos con silencio, y las
  pistas se mezclan con `amix` sin normalizar más un limitador. Las pistas silenciadas no entran; si no queda ninguna,
  el archivo no trae audio.
- Los clips seguidos que salen de la misma fuente sin interrupción se fusionan en uno solo.
- Las fuentes con pixeles no cuadrados, rotación de celular, entrelazado o HDR se corrigen al exportar, igual que en el
  proxy.
- Si un codificador de GPU falla, se repite con el procesador y se avisa con una frase clara (el volcado técnico de
  ffmpeg no se le muestra a la persona).
- **Un video encima de otro** (clips en `V2` o `V3`): la imagen se compone. Abajo va la pista principal y encima, en
  orden, las de arriba. Los clips de arriba que se tocan y van en el mismo lugar forman una **isla**: se pegan entre sí
  y se ponen con un solo `overlay`, corrido un número ENTERO de cuadros. En los huecos no hay relleno. Todo va en un
  **reloj común**: cada pieza que ocupa de `a` a `b` sale con `cuadro(b) - cuadro(a)` cuadros, con una sola cuenta de
  fracciones exactas (`_Plan._cuadro`). La película dura hasta donde llegue la imagen: si lo de arriba sigue después del
  final de la principal, abajo va negro. Un clip de arriba lleva transparencia solo si hace falta (opacidad, fundidos,
  que van hacia transparente, o la pantalla verde quitada con «el video de abajo» atrás).
- **Un hueco en la pista principal** sale negro y va también por el reloj común, aunque no haya nada encima. Uno de menos de
  0,05 s no se pinta: sigue el último cuadro del clip que termina.
- **Un proyecto sin clips en las pistas de arriba ni huecos arma el mismo grafo que antes de que existieran**, letra por letra:
  lo vigila `pruebas/prueba_grafos_referencia.py`.

**Verificación (`pruebas/prueba_exportar.py`)**: las fuentes sintéticas llevan el número de cada cuadro escrito como
código de barras de 12 bits y un tono que sube 50 Hz por segundo. Se comprueba que los cuadros exportados son
*exactamente* los del proyecto, que el audio de cada instante sale del segundo correcto de la fuente (por frecuencia),
que los fundidos y el volumen dan lo medido, que el audio extra se mezcla entre los segundos correctos, y que en los
cuatro formatos y los dos encuadres el recuadro es el esperado (se lee el código a través del escalado y el recorte).
Con los videos reales: el VFR y el MPEG-2 entrelazado salen con la cantidad de cuadros correcta, alineados al original,
desentrelazados y con el 5.1 mezclado a estéreo.

**No verificado:** que el audio *suene* bien al oído (se mide por frecuencia y nivel, no se escucha); la calidad visual
del tonemap de HDR (solo se verifica que deje de ser HDR); un codificador de GPU que sí funcione (ver más arriba).

### Cómo está ordenada la interfaz (rehecha en la fase 20)

```
┌ barra superior: marca · archivo · [Abrir…] [Guardar] · [Con un preset…] [Exportar…] ┐
├ visor ─────────────────────────────────────────────┬ panel: [Clip|Efectos|Archivos] ┤
│                                                    │ lo del clip elegido, o los      │
├ transporte: contador · mandos · atajos ────────────┤ archivos del proyecto           │
├ franja: Marcar │ Cortar │ Historial │ Lo que se dice │ Imagen ········ zoom · imán ──┤
├ línea de tiempo: V1 (con ▸ para abrir los carriles de claves), A1, A2… ─────────────┤
```

- **Franja de herramientas** (`#edicion`, arriba de la línea de tiempo): cinco grupos. Se adapta al lugar que hay, sin cortes fijos
  por resolución: `web/franja.js` mide y, si no entra, saca rótulos de a tandas (el rótulo sigue para los lectores de pantalla y
  el título lo dice al pasar el mouse). El panel derecho mide `clamp(248px, 21vw, 360px)`.
- **Panel** (`#props`, derecha): tres pestañas (`web/pestanas.js`). Cada sección dice dónde va con `solo-clip`, `solo-efectos` o
  `solo-archivos`, y el CSS esconde las otras según `#props[data-pestana]`. La pestaña elegida se recuerda.
- **Carriles de claves** (`#kf-carriles`, en `web/claves.js`): el triángulo de un clip con claves abre una fila por ajuste animado
  del clip y de su audio, con la curva del valor y un rombo por clave. Arrastrar un rombo llama a `clave_mover`.
- **Línea de tiempo**: la película perforada es la firma de Moviola (solo la tira de video la lleva); al elegir un clip aparecen
  sus puertos, como en un editor de nodos. La grilla de puntos va en el marco y no en el contenedor de los carriles, para no mover el eje de tiempo.
- **Estilo**: violeta de noche con acento coral; tipografía del sistema (Segoe UI Variable) y DIN solo para los contadores. El texto sobre
  coral es oscuro a propósito (el blanco no llega a 3:1 de contraste). Todo en `web/estilo.css`, con los colores como variables en `:root`.
- Los avisos aparecen como tarjetas arriba al centro y no mueven el resto de la pantalla.

### La edición en la interfaz (`web/edicion.js` + el núcleo de `web/app.js`)

**Hay dos numeraciones de cuadros.** El cuadro de la *fuente* es el del archivo original (lo numera el motor). El cuadro
de la *línea de tiempo* es el de lo que se ve después de cortar. La interfaz trabaja con los de la línea de tiempo y, para
pedirle una imagen al motor, traduce con `fuenteDe(k)`. **Sin ediciones el mapeo es la identidad** (`L.tN` y `L.tT` son
`null`), por eso las suites anteriores a la edición siguieron valiendo sin tocarlas. Con ediciones, `reconstruirLinea()`
arma dos tablas (índice de cuadro de la fuente y segundo en la línea) a partir de los clips de `V1`.

**Reproducir con cortes.** El `<video>` reproduce el **archivo original**; la línea editada es una lista de tramos
(`S.segs`). Al llegar al final de un tramo se salta al principio del siguiente. Hay un instante de búsqueda en cada salto
(es la vista previa; el exportado no lo tiene).

**El proyecto vive en el motor.** La interfaz pide operaciones (`editar_dividir`, `editar_borrar_rango`...) y dibuja el
proyecto que vuelve. Tras un error el modelo restaura una copia, así que **nunca se guardan referencias a clips**: cada
respuesta, incluso la de un error, trae el proyecto completo (`prueba_edicion_api.py` lo verifica).

**Vista previa aproximada.** El fundido de video es una capa negra o blanca encima del visor; el fundido y el volumen del
audio se aplican al `<video>`; los audios extra suenan con elementos `<audio>` sincronizados al empezar. Es aproximado
(sobre todo el volumen por encima de 100 %, que el navegador no amplifica): **el resultado exportado es el exacto**.
Las curvas de fundido de la vista previa son una aproximación de las de ffmpeg.

**Un video encima de otro** (`web/capas.js`, y lo que le toca a `edicion.js`, `linea-tiempo.js`, `medios.js` y `app.js`).

- *Los carriles.* `#arriba`, encima de la película: un `.pista-arriba` por pista que tenga algo, «Video 3» arriba. Los
  bloques son los mismos de `V1` (`bloqueDeClip`). Un clip de arriba se arrastra como la música (`mover_clip`, con la
  pista de destino si se lo suelta sobre otro carril); sus bordes se recortan como los de cualquiera.
- *El tramo negro.* Si lo de arriba sigue después del final de `V1`, `reconstruirLinea()` suma a las tablas cuadros que
  no salen de ningún archivo (`L.tN[k] === -1`, `esCuadroNegro(k)`) y a `S.segs` un tramo `negro`. En pausa el visor pinta
  una imagen negra con la forma de la que venía mostrando. Al reproducir, cuando la principal termina, el reloj pasa del
  `<video>` al del sistema (`entrarAlNegro`, `S.negro`, `tiempoDeReproduccion()`): **cualquier código nuevo que necesite
  «por dónde va la reproducción» tiene que usar `tiempoDeReproduccion()`**, no `el.capaVideo.currentTime`.
- *El visor.* `#capas-visor`, encima de la imagen y de su fundido, debajo de los subtítulos. Por pista de arriba, una caja
  con una imagen (en pausa) y un `<video>` mudo (reproduciendo). Dónde va la caja sale de la misma cuenta que usa el
  exportador (`fraccionCapa`, `clavesCapa`: son `fraccion_capa` y `claves_capa` de `motor/efectos.py`, repetidas en
  JavaScript; si cambia una, cambia la otra, y `prueba_pistas_app` compara el visor con los números del motor). La forma
  del recuadro viene en el proyecto (`forma`, la calcula `api/proyecto.py` con `_dims_del_clip` del exportador).
- *El panel.* La sección «Lugar en la imagen» se arma con lo que manda `efectos_catalogo()` en `capa`, igual que la
  tarjeta de un efecto, y sus claves van con `"capa"` donde iría el id del efecto. `capas.js` no conoce ningún ajuste.
- *En el teléfono.* El tope de pistas viene en `pistas_de_video`; con 2, mientras se reproduce se mueve una sola capa.
  No se cambia de carril arrastrando: están los botones del panel.
- *El alto.* Cada carril le saca alto al visor. En el modo de columnas y con mouse, el medio de la ventana tiene un piso
  (`estilo.css`, «que los carriles no dejen al visor sin lugar») y `#lt-desplazador` se desplaza también hacia abajo. El
  piso no es un número fijo: es 250 píxeles o lo que le queda al medio con la regla, la película y su audio, lo que sea
  menos. Eso lo mide `medirPisoDelMedio` (`linea-tiempo.js`) y lo deja en `--piso-medio`; sin esa medida no hay piso.
  Lo que se agregue a los carriles mientras hay algo agarrado con el mouse tiene que cuidar que ese carril no cambie de
  altura (ver `mostrarCarrilesDestino` en `linea-tiempo.js`). Lo mide `prueba_adaptable_app` (partes 2b y 2c).
- *Lo que asoma de los carriles.* Como el panel ahora se desplaza hacia abajo, cualquier cosa que se dibuje unos píxeles
  más allá del último carril lo deja desplazable. En Windows las barras de desplazamiento ocupan lugar: aparece la barra,
  los carriles se angostan y lo que se está arrastrando queda corrido. Por eso las cajas del arrastre se recortan en su
  capa (`#lt-fantasma`) y lo que asoma por la derecha (la cabeza del cursor en el último cuadro), en `#carriles`. Algo
  nuevo que se dibuje sobre los carriles va adentro de una de esas dos, o no tiene que pasarse de su borde.
  En Linux las barras flotan sobre el contenido y esto no se ve; para verlo, correr con `GTK_OVERLAY_SCROLLING=0`
  (ver «Lo que las pruebas no cubren» en [`desarrollo/PRUEBAS.md`](desarrollo/PRUEBAS.md)).

Un bug real que se vio con los ojos y no con las pruebas: una clase CSS nueva (`.marca`) **pisó la del logo**
(`.marca`) y tapaba el borde izquierdo de toda la página. Se renombró `.marca-corte` y la prueba ahora verifica que el
logo no heredó estilos ajenos. Las clases nuevas conviene revisarlas contra las existentes.

**Todavía no (limites de esta entrega):**

- No hay **zoom** en la línea de tiempo: en un video largo los clips quedan chicos. Se corta con el cursor y los cuadros.
- No se **arrastran** clips ni sus bordes; se edita con dividir, marcar y borrar.
- No se puede **guardar ni abrir un proyecto** desde la interfaz (el motor sí: `Proyecto.guardar` y `cargar`).
- Varios archivos de **video** en la misma línea de tiempo: el modelo y el exportador lo soportan, pero la interfaz no lo
  ofrece todavía (solo audios extra).
- No se verificó **a oído** nada de la vista previa del audio.

### El visor usa dos fuentes distintas

- **Reproduciendo**: el `<video>` nativo, que sincroniza audio y video él solo.
- **Pausado**: el cuadro exacto que entrega `motor/video.py`, que permite el cuadro por cuadro.

Al pausar se calcula el cuadro con `Math.round(video.currentTime * fps)` y se cambia de uno
al otro sin salto visible.

### El bug del arranque silencioso (pythonw + start)

`Moviola.bat` lanza la app con `start "" pythonw app.py`. Eso **desacopla el proceso de la
consola**, y entonces `sys.stdout` y `sys.stderr` valen `None`. Cualquier linea que les hable
revienta antes de que se abra la ventana, y como no hay consola, **no queda ni rastro**: el
doble clic no hace nada y no hay error que leer.

Pasó de verdad: `app.py` empezaba con `sys.stdout.reconfigure(...)` y la app moria ahi. Lo
engañoso es que desde una terminal funcionaba perfecto, porque ahi si hay consola.

Dos defensas, las dos en `app.py`:

1. El `reconfigure` va dentro de un `if flujo is not None` con `try`.
2. Un `sys.excepthook` escribe cualquier excepcion no capturada en **`ultimo-error.log`**, al
   lado del `.py`. Si algun dia el doble clic no abre nada, ese archivo dice por que.
   `Moviola.bat` lo borra antes de arrancar, asi que si esta, es de esta corrida.

Regla para cualquier cosa que se agregue despues: **nunca asumir que hay stdout.**

## Formatos

9:16, 16:9 y 1:1. El visor se adapta al aspecto del material sin deformarlo ni recortarlo.

Si el archivo no es h264/aac en mp4 (por ejemplo hevc, prores o mkv), el WebView no lo puede
reproducir: `info()` devuelve `web_compatible: false` y la app avisa. El cuadro por cuadro, el
waveform y las miniaturas funcionan igual, porque esos pasan por PyAV y no por el `<video>`.

`web_compatible` exige además **4:2:0 de 8 bits**. Chromium, y por lo tanto WebView2, no
decodifica h264 High 10 ni 4:4:4: el `<video>` queda **negro** aunque el codec diga "h264".
Verificado con archivos reales de 10 bits y 4:4:4. El criterio es a propósito conservador,
porque equivocarse para un lado cuesta una pantalla negra y para el otro un proxy de más.

Detalle de PyAV 19 que cuesta una tarde si no se sabe: el transfer characteristic del stream se
llama **`color_trc` y es un entero** (16 = PQ, 18 = HLG), no `color_transfer` como lo nombra
ffprobe.
