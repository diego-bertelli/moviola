# Plan de pruebas de Moviola

Moviola se prueba con 106 programas de prueba propios y 12 del modo Fotos, que se corren solos y terminan en `TODO BIEN` o listan lo que falló. Este plan dice qué prueba cada grupo, en qué sistema se corre, qué no cubren y cuándo alcanza para publicar. La tabla de [`../DESARROLLO.md`](../DESARROLLO.md) describe 62 de esos 96 archivos, uno por uno.

## Cómo se corren

```
python -I pruebas/correr_todas.py                      # todas
python -I pruebas/correr_todas.py --solo prueba_proyecto,prueba_exportar
python -I pruebas/prueba_servidor.py                   # una sola
python -X utf8 -I aerografo/pruebas/prueba_motor.py    # las de Fotos, de a una
```

La suite completa tarda unos 40 minutos en la PC de desarrollo y 45 en una máquina de dos núcleos. Corre con la interfaz en rioplatense y con sus propios ajustes (`EDITOR_AJUSTES`), sin tocar los del usuario.

## Qué prueba cada grupo

| Grupo | Cómo prueba | Archivos |
| --- | --- | --- |
| El modelo de edición | Casos concretos y propiedades al azar: 4.000 secuencias, 62.000 operaciones | `prueba_proyecto`, `prueba_historial`, `prueba_claves`, `prueba_claves_curvas`, `prueba_claves_formato`, `prueba_lottie`, `prueba_parcial`, `prueba_guardado` |
| Proyectos guardados en disco | Cinco `.moviola` de referencia (`pruebas/proyectos_referencia/`) que se abren como lo hace la aplicación, se guardan y se exportan; lo exportado se compara con la huella guardada (qué cuadro de la fuente sale en cada cuadro). Red de seguridad para cambiar el formato | `prueba_proyectos_referencia` |
| Lo exportado, medido | Lee un código de barras en cada cuadro del archivo que sale, y mide frecuencia y nivel del audio | `prueba_exportar`, `prueba_audio`, `prueba_imagen`, `prueba_sin_recodificar`, `prueba_composicion` |
| Lectura de archivos | Formatos, cuadros por segundo variables, rotación, archivos truncados | `prueba_video`, `prueba_formatos`, `prueba_proxy`, `prueba_medios`, `prueba_rutas_raras` |
| La API por HTTP | Llama al servidor como lo hace la página: errores, concurrencia, un trabajo a la vez | `prueba_edicion_api`, `prueba_exportar_api`, `prueba_concurrencia`, `prueba_trabajos`, `prueba_recientes_mini`, `prueba_llamadas_pagina` |
| La ventana real | Abre la interfaz y la maneja con clics y teclas. Son 33 archivos `*_app` | `prueba_app`, `prueba_edicion_app`, `prueba_exportar_app`, `prueba_fotos_app`, `prueba_arrastre_app` y otros |
| Seguridad | Ataca al servidor y a la API con datos hostiles | `prueba_servidor`, `prueba_fuzz_api`, `prueba_auditoria`, `prueba_auditoria_123`, `prueba_revision`, `prueba_privacidad`, `prueba_imagenes` |
| Funciones con IA | Con modelos y programas de mentira, cambiados por variables de entorno | `prueba_caras`, `prueba_fondo`, `prueba_objetos`, `prueba_separar`, `prueba_limpiar_voz`, `prueba_ia_imagen`, `prueba_traducir` |
| Empaquetado | Arma el paquete y lo hace trabajar en un entorno hostil | `prueba_portatil`, `prueba_instalador`, `prueba_deb` |
| Android, en una PC | El motor sin PyAV comparado contra PyAV, y Moviola arrancada como en el teléfono | `prueba_video_cli`, `prueba_cuadros`, `prueba_android_simulado`, `prueba_selector`, `prueba_capacidades` |
| Idiomas y diálogos | Que no falte ninguna traducción, que toda frase que el código puede mostrar esté en la lista (leyendo el código, no lo que se mostró en una prueba) y que cada cuadro de archivos abra | `prueba_idiomas`, `prueba_frases`, `prueba_dialogos` |
| Fotos | El motor de fotos, sus formatos, capas, lote y servidor | Las 12 de `aerografo/pruebas/` |

## Dónde se corre

| Sistema | Qué se corre | Quién | Estado al 14 de diciembre de 2026 |
| --- | --- | --- | --- |
| Windows 11 | La suite completa y las de Fotos | A mano, en la PC de desarrollo | 88 de 91, y 12 de 12, con los arreglos de la auditoría. Las tres que fallan están abajo |
| Linux (Ubuntu 24.04) | La suite sin la portátil ni el instalador, y las de Fotos | A mano, en la auditoría | Al 20 de diciembre de 2026, sobre `e46f9db` (1.5.6) con el arreglo de las pruebas que dependían de Windows: 103 de 106 (fallan `prueba_edicion_app` y `prueba_imagen`, que están abajo, y una vez `prueba_selector_app`, que sola pasa siempre); `prueba_descarga_android` se saltea. Las de Fotos, 12 de 12 sobre `e46f9db` |
| Android 10 y 14 (emulador) | Armar el APK, abrir, editar, exportar, subtitular | GitHub Actions, en cada subida a `android` e `integracion` | En verde en `acc05a4` |
| Android 10 y 14 (emulador), la página | `android/probar_webview.py`: dentro del WebView de la app, con toques: el selector con sus miniaturas, elegir un video y reproducirlo; con capturas | GitHub Actions, después de la anterior | Nueva: todavía no corrió ahí, y hasta que pase una vez avisa pero no frena |
| Un teléfono de verdad | Prueba manual con la lista del plan | Diego, en un Poco X7 (Android 16) | Parcial: ver `ANDROID.md` |

GitHub Actions no corre la suite de escritorio. Lo que pasa en Windows y en Linux se sabe solo cuando alguien la corre.

## Lo que las pruebas no cubren

| Hueco | Qué dejó pasar o puede dejar pasar |
| --- | --- |
| La suite corre en un solo idioma | Los cuadros de archivo rotos en ocho idiomas estuvieron dos versiones sin que nadie lo viera. Hoy solo `prueba_dialogos` recorre los diez |
| Los modelos de IA son de mentira | Un cambio de versión de un modelo o de ONNX Runtime no se prueba |
| Soltar un archivo sobre la ventana | No hay forma de simularlo |
| La descarga de YouTube de verdad | Depende de la red y de YouTube |
| El instalador de Windows de punta a punta, en una PC limpia | Se prueba por partes |
| Un teléfono de verdad | El emulador es x86_64; los teléfonos son de otra arquitectura |
| Lo que el programa manda a la red | `prueba_privacidad` mira que ONNX Runtime no deje archivos. Ninguna prueba mira las conexiones del programa entero |

## Deuda de la propia suite

| Problema | Detalle |
| --- | --- |
| Dos pruebas fallan en Linux | Eran doce (trece hasta que `prueba_adaptable_app` empezó a pasar); diez dependían de Windows sin decirlo (el Bloc de notas, el Explorador, PowerShell, d3d11va, Media Foundation, las letras instaladas) y ahora comparan con lo que corresponde a cada sistema o saltean esa parte diciendo por qué. Quedan `prueba_imagen` (estabilizar deja el 27 % del temblor con FFmpeg 6.1 y el tope es 25 %: hay que decidir el tope mirando cuánto da en Windows) y `prueba_edicion_app`, con dos comprobaciones que en la máquina de la auditoría muestran algo del programa y no de la prueba: el audio extra no suena en la vista previa de WebKitGTK cuando el arranque tuvo que mover el video (el `<audio>` arranca fuera del clic y WebKit lo rechaza), y la primera reproducción después de saltar lejos se queda esperando y termina al final sin mostrarse. Falta confirmarlas en un Linux con pantalla y sonido |
| Las pruebas de ventana miden en píxeles CSS | `pruebas/ventana_css.py` (`poner`) deja la ventana de modo que la página mida lo pedido. `window.resize` de pywebview trabaja en píxeles físicos y con el marco: en una pantalla al 125 %, pedir 390 × 844 daba una página de 300 × 644 y `prueba_adaptable_app`, `prueba_acerca_app` y `prueba_selector_app` probaban pantallas más angostas de lo que decían. Toda prueba nueva que achique la ventana tiene que usar `poner` |
| Una se saltea entera cuando falta `yt_dlp` | `prueba_descarga_android`. El corredor la lista aparte como `SALTEADA` («SIN FALLAS; SALTEADAS (no corrieron): …»), no como falla; una que pasa saltando una parte sale como «OK (1 parte salteada)». Lo prueba `prueba_corredor` |
| Las que miden tiempo | `prueba_tiempo_app` y dos comprobaciones de `prueba_edicion_app` esperaban un tiempo fijo y fallaban a veces en máquinas lentas. Ahora esperan a que pase lo que tiene que pasar y comparan cursor y video tomados en el mismo instante. Una prueba de ventana nueva no tiene que usar `time.sleep` para dar por sentado dónde va la reproducción. `prueba_selector_app` falló una vez en una corrida completa de Linux (la lista de «Guardar como» vacía) y no se pudo repetir |
| La tabla de `DESARROLLO.md` está incompleta | Describe 66 de 100 archivos |

Una prueba que falla siempre esconde la que empieza a fallar. Cada una de estas tiene que pasar o saltearse sola, diciendo por qué.

## Cuándo alcanza para publicar

Propuesta, para que Diego la ajuste:

- [ ] La suite completa pasa en Windows sobre el commit que se va a etiquetar.
- [ ] En Linux no hay ninguna falla fuera de la lista conocida (obligatorio: sin esta corrida, sobre el mismo commit, no se etiqueta; ver [`PUBLICAR.md`](PUBLICAR.md)).
- [ ] Las 12 de Fotos pasan en los dos sistemas.
- [ ] GitHub Actions está en verde en ese mismo commit.
- [ ] Cada arreglo de la versión tiene una prueba que se vio fallar sin él.
- [ ] La prueba de humo de abajo se hizo a mano en Windows y en Linux.

## Prueba de humo, a mano

Diez minutos, con el programa instalado desde el paquete que se va a publicar.

1. Abrir un video con «Editar un video». Repetirlo con la interfaz en inglés.
2. Cortar, borrar un tramo, deshacer y rehacer.
3. Guardar el proyecto, cerrar, abrirlo de nuevo.
4. Soltar un archivo sobre la ventana.
5. Subtitular un minuto de voz.
6. Exportar en vertical y mirar el archivo que sale.
7. «Editar un audio», cortar y exportar a MP3.
8. «Editar una foto», ajustar la luz, exportar y «Usar en el video».
9. «Crear un proyecto» con un video, una foto y un audio.
10. Abrir «Acerca de» y comprobar la versión y las herramientas.

## Cómo se escribe una prueba

- Un archivo `pruebas/prueba_<tema>.py` que se corre solo con `python -I` y termina imprimiendo `TODO BIEN`.
- Arma sus propios videos de prueba. Si necesita uno real que no está en el repositorio, saltea esa parte.
- Usa sus propios ajustes y una carpeta temporal. No toca nada del usuario.
- Un error encontrado deja una prueba. Antes de darla por buena, se la ve fallar sacando el arreglo.
