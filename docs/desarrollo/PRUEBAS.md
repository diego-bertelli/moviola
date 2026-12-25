# Plan de pruebas de Moviola

Moviola se prueba con 124 programas de prueba propios y 12 del modo Fotos, que se corren solos y terminan en `TODO BIEN` o listan lo que falló. Este plan dice qué prueba cada grupo, en qué sistema se corre, qué no cubren y cuándo alcanza para publicar. La tabla de [`../DESARROLLO.md`](../DESARROLLO.md) describe 72 de esos archivos, uno por uno.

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
| Un video encima de otro, en el modelo | Las pistas de video de arriba (V2 y V3): dónde cae cada clip, el tope de pistas de la computadora y del teléfono, la versión 4 del formato, los cortes por tiempo, que lo de arriba no empuja a nadie y que viaja con el clip principal que se reordena, el lugar en la imagen con sus claves y pegado a un objeto, lo que el proyecto rechaza, y 300 secuencias al azar con todo mezclado | `prueba_pistas` |
| Un video encima de otro, exportado | Con videos de un solo color que llevan el número de cada cuadro: el archivo que sale se mira cuadro por cuadro. El reloj común (un clip de arriba entra y sale en su cuadro exacto, a 25, 30 y 60 por segundo), el recuadro en las nueve posiciones y a mano, un video parado que no entra, uno de celular con la rotación anotada (la cara en una esquina: toma la forma con que se ve y queda derecho), el orden de las tres pistas, la opacidad fija y con claves, los fundidos hacia transparente, la pantalla verde sobre el video de abajo, el recuadro que se mueve y cambia de tamaño, el recuadro pegado a un objeto del video de abajo (medido en el archivo: queda centrado sobre el objeto), las islas (un solo `overlay` para los clips que se tocan), lo de arriba después del final de la principal, la principal vacía, transiciones y velocidad, el sonido, subtítulos quemados, GIF, la vista previa corta y los medidores | `prueba_pistas_exportar` |
| Un video encima de otro, por la API | Por HTTP y sin ventana: «Poner encima», el proyecto que vuelve, los ajustes del lugar en la imagen que la página necesita, las claves, mover y cambiar de pista con el tope que pone la API (tres pistas; dos con el teléfono simulado, que igual abre, edita y exporta un proyecto de tres), pegar el recuadro a un objeto, exportar, vista previa, medidores (compuesto o un clip solo) y 22 pedidos mal armados | `prueba_pistas_api` |
| Un video encima de otro, en la ventana | Con la ventana de verdad y el mouse: «Poner encima», los carriles, lo que se ve en el visor (el lugar del recuadro se compara con la cuenta del motor), arrastrar el recuadro, las claves, mover y recortar en la línea de tiempo, cambiar de carril, el tramo negro (en pausa y reproduciendo, con el reloj que cambia), tres pistas, lo que cambia en el teléfono, «Pegar a un objeto» y borrar | `prueba_pistas_app` |
| Montar entre pistas, en el modelo | Tramos en negro en la pista principal: dejar en negro todo o solo la imagen (un clip o un tramo), cerrar el hueco y cuándo no se puede, tirar de un borde o soltar un clip al lado del negro sin correr nada, pasar un clip a una pista de arriba y bajarlo (sobre negro, sobre un clip, con recuadro, sin lugar), la versión 5 del formato, que los subtítulos sigan al día si la voz no cambió, y 400 secuencias al azar donde un hueco aparece solo si se lo pide | `prueba_negro` |
| Montar entre pistas, exportado | El archivo que sale, cuadro por cuadro: los negros en su lugar justo (también con videos de 25, 29,97 y 30 por segundo mezclados, y al lado de una transición o un fundido), un clip que pasa arriba sin que cambien la imagen ni el sonido, un montaje hecho todo en las líneas de arriba, la música que baja con la voz de encima, qué sonido recibe el transcriptor, los silencios, la vista previa, los medidores y «sin recodificar» | `prueba_negro_exportar` |
| Montar entre pistas, en la ventana | Con la ventana de verdad y el mouse. Mientras se reproduce, la página anota cada 40 ms dónde va el cursor y qué se ve (cada video lleva dibujado su número de cuadro): el negro dura lo que dura, el video retoma en su cuadro y no se cuela otra imagen, también con dos archivos distintos. Más el cursor adentro del negro, el sonido que sigue solo, arrastrar un clip de una línea a otra, soltarlo en el negro o sobre otro clip, los bordes, los botones del panel, los avisos, cerrar el hueco mientras se reproduce y el teléfono simulado | `prueba_negro_app` |
| Transiciones entre pistas | La misma película armada de dos maneras, con la transición en la pista principal y con un video encima de otro: los dos archivos, sin pérdida, se comparan cuadro por cuadro, para las ocho transiciones, al entrar y al salir. También, contra el video original: lo que queda afuera de un fundido o de una transición sale exacto. Más el modelo (topes, fundidos, cortar, repetir, acortar, bajar), el sonido que las acompaña, un recuadro, la opacidad, las claves, el fondo quitado, la vista previa, y en la ventana el panel, las marcas y el visor | `prueba_transiciones_encima`, `prueba_transiciones_encima_app` |
| Proyectos guardados en disco | Diez `.moviola` de referencia (`pruebas/proyectos_referencia/`) que se abren como lo hace la aplicación, se guardan y se exportan; lo exportado se compara con la huella guardada (qué cuadro de la fuente sale en cada cuadro). El octavo es del formato 4 (un video encima de otro): su huella trae además lo que se lee adentro del recuadro de arriba. El noveno y el décimo, del formato 5 (tramos en negro, y transiciones en un video de encima). Red de seguridad para cambiar el formato | `prueba_proyectos_referencia` |
| Lo que el exportador decide, guardado | 35 proyectos de una sola pista de video (`pruebas/grafos_referencia/`): de cada uno se arma el plan de exportación sin correr FFmpeg y se compara su firma (tamaño, entradas y grafo de filtros) con la que dio la 1.7. Red para agregar las pistas de video de arriba sin cambiar lo que ya se exporta. Más 15 proyectos con un video encima de otro, guardados con el exportador de la 2.0. No dice que lo pedido esté bien: dice que es lo mismo | `prueba_grafos_referencia` |
| Lo que la 2.0 le va a pedir a FFmpeg | Sin Moviola: arma a mano los grafos de las pistas de video de arriba (islas, reloj común, transparencia, el recuadro que se mueve, el sobrante en negro) y mira el color de un punto en cada cuadro. Hay que correrla en cada sistema, porque prueba al FFmpeg de ese sistema | `prueba_capas_ffmpeg` |
| El ritmo de la música | Música armada golpe por golpe, con el pulso conocido (`musica_de_prueba.py`): cuánto aciertan las marcas y cuánto se corren, que lo que no tiene pulso no reciba marcas, las marcas en el proyecto (poner, «Doble», «Mitad», a mano, guardar y abrir un archivo con marcas rotas) y, en la ventana, el dibujo, el imán y el cursor | `prueba_ritmo`, `prueba_ritmo_app` |
| Las animaciones Lottie | Una animación propia de la que se sabe dónde está el dibujo en cada cuadro (`animacion_de_prueba.py`). Sin ventana, con Pillow haciendo de página: lo que se rechaza al recibir los cuadros, las series guardadas, el proyecto (formato 3), la API y **lo exportado medido cuadro por cuadro** con FFmpeg (repetir, una sola vez, un tramo, otros cuadros por segundo, salteando cuadros, claves, transición, vista previa). Con la ventana real: lo que dibuja lottie-web en el visor y lo que queda en el video, cancelar y los errores al dibujar. Además, que la biblioteca que va adentro sea la autorizada (SHA-256) | `prueba_lottie`, `prueba_animacion`, `prueba_animacion_app` |
| Lo exportado, medido | Lee un código de barras en cada cuadro del archivo que sale, y mide frecuencia y nivel del audio | `prueba_exportar`, `prueba_audio`, `prueba_imagen`, `prueba_sin_recodificar`, `prueba_composicion` |
| Lectura de archivos | Formatos, cuadros por segundo variables, rotación, archivos truncados | `prueba_video`, `prueba_formatos`, `prueba_proxy`, `prueba_medios`, `prueba_rutas_raras` |
| La API por HTTP | Llama al servidor como lo hace la página: errores, concurrencia, un trabajo a la vez | `prueba_edicion_api`, `prueba_exportar_api`, `prueba_concurrencia`, `prueba_trabajos`, `prueba_recientes_mini`, `prueba_llamadas_pagina` |
| La ventana real | Abre la interfaz y la maneja con clics y teclas. Son 33 archivos `*_app` | `prueba_app`, `prueba_edicion_app`, `prueba_exportar_app`, `prueba_fotos_app`, `prueba_arrastre_app` y otros |
| Seguridad | Ataca al servidor y a la API con datos hostiles | `prueba_servidor`, `prueba_fuzz_api`, `prueba_auditoria`, `prueba_auditoria_123`, `prueba_revision`, `prueba_privacidad`, `prueba_imagenes` |
| Funciones con IA | Con modelos y programas de mentira, cambiados por variables de entorno | `prueba_caras`, `prueba_fondo`, `prueba_objetos`, `prueba_separar`, `prueba_limpiar_voz`, `prueba_ia_imagen`, `prueba_traducir` |
| Empaquetado | Arma el paquete y lo hace trabajar en un entorno hostil | `prueba_portatil`, `prueba_instalador`, `prueba_deb` |
| Android, en una PC | El motor sin PyAV comparado contra PyAV, y Moviola arrancada como en el teléfono; ahí corre también el caso de un video encima de otro de la prueba del emulador (dos pistas en el teléfono, un recuadro quieto y uno con claves, exportados y mirados punto por punto) | `prueba_video_cli`, `prueba_cuadros`, `prueba_android_simulado`, `prueba_selector`, `prueba_capacidades` |
| Idiomas y diálogos | Que no falte ninguna traducción, que toda frase que el código puede mostrar esté en la lista (leyendo el código, no lo que se mostró en una prueba) y que cada cuadro de archivos abra | `prueba_idiomas`, `prueba_frases`, `prueba_dialogos` |
| Fotos | El motor de fotos, sus formatos, capas, lote y servidor | Las 12 de `aerografo/pruebas/` |

## Dónde se corre

| Sistema | Qué se corre | Quién | Último estado anotado |
| --- | --- | --- | --- |
| Windows 11 | La suite completa y las de Fotos | A mano, en la PC de desarrollo | Al 22 de diciembre de 2026, sobre `e325409` (un commit antes de la 1.6.0): 114 sin fallas y 12 de 12 de Fotos; `prueba_descarga_android` se saltea (falta `yt_dlp`). Una corrida anterior del mismo commit falló en `prueba_previa_app`. Sobre `59b0849` (1.6.0), que solo cambia el cuadro de la vista previa: por decisión de Diego solo las seis pruebas relacionadas, sin fallas |
| Linux (Ubuntu 24.04) | La suite sin la portátil ni el instalador, y las de Fotos | A mano, en la auditoría | Al 22 de diciembre de 2026, sobre `e325409` (un commit antes de la 1.6.0): 110 de 112; falló `prueba_modelos_app` (está abajo) y `prueba_descarga_android` se saltea, pero corrida aparte con el yt-dlp 2026.12.6 del APK pasa. Las de Fotos, 12 de 12 (`prueba_formatos` en un entorno con pillow-heif y rawpy). Sobre `59b0849` (1.6.0): las trece pruebas relacionadas con la vista previa, sin fallas, y armar y cancelar la vista previa 40 veces seguidas |
| Android 10 y 14 (emulador) | Armar el APK, abrir, editar, exportar, subtitular; y, para la 2.0, un video encima de otro (`dos_pistas`) | GitHub Actions, en cada subida a `android` e `integracion` | En verde en `59b0849` (1.6.0). El caso de un video encima de otro **todavía no corrió en el emulador** (la rama de la 2.0 no arma el APK): en una PC, con el teléfono simulado, pasa |
| Android 10 y 14 (emulador), la página | `android/probar_webview.py`: dentro del WebView de la app, con toques: el selector con sus miniaturas, elegir un video y reproducirlo; con capturas | GitHub Actions, después de la anterior | Nueva: todavía no corrió ahí, y hasta que pase una vez avisa pero no frena |
| Un teléfono de verdad | Prueba manual con la lista del plan | Diego, en un Poco X7 (Android 16) | Parcial: ver `ANDROID.md` |

GitHub Actions no corre la suite de escritorio. Lo que pasa en Windows y en Linux se sabe solo cuando alguien la corre.

## Lo que las pruebas no cubren

| Hueco | Qué dejó pasar o puede dejar pasar |
| --- | --- |
| La suite corre en un solo idioma | Los cuadros de archivo rotos en ocho idiomas estuvieron dos versiones sin que nadie lo viera. Hoy solo `prueba_dialogos` recorre los diez |
| Los modelos de IA son de mentira | Un cambio de versión de un modelo o de ONNX Runtime no se prueba |
| La música de las pruebas de ritmo es de mentira | Se arma golpe por golpe para saber dónde cae cada pulso. Qué tan bien anda con un tema cualquiera (voz adelante, batería floja, cambios de tempo) se prueba a mano; Diego lo hizo el 22/12/2026 en Windows con tres discos suyos, y anduvo bien |
| lottie-web en WebView2 y en el WebView de Android | `prueba_animacion_app` dibuja con lottie-web de verdad, pero cada sistema tiene otro navegador adentro: lo que pasa en Linux (WebKitGTK) no dice que pase en Windows ni en el teléfono. Hay que correrla en Windows y probar a mano en Android |
| Animaciones de verdad | La suite usa una animación propia y simple. Las de terceros con que se midió (las de prueba de lottie-web, lottie-ios y lottie-android) no están en el repositorio. El 22/12/2026 las 529 que pasan la revisión se abrieron y se dibujaron en la página de Moviola, en Linux: 522 bien; 2 con un error de lottie-web, que se avisa; 4 sin nada dibujado en los cinco cuadros que se miraron (dibujos escondidos, solo efectos) y 1 con diferencias mínimas de borde entre dos aperturas |
| Soltar un archivo sobre la ventana | No hay forma de simularlo |
| Las barras de desplazamiento de Windows | En Linux (WebKitGTK) las barras flotan sobre el contenido y no ocupan lugar; en Windows sí. Lo que depende de que aparezca una barra (un panel que se angosta, algo que queda corrido) pasa en Windows y no en la corrida de Linux: así se escapó que la línea de tiempo cambiaba de ancho al tirar de un borde. Las pruebas de la línea de tiempo ahora miden lo que el panel puede desplazar (`scrollHeight` contra `clientHeight`), que no depende del tipo de barra. Para verlo a mano en Linux: `GTK_OVERLAY_SCROLLING=0` delante del comando. La suite no se corre así: con barras que ocupan lugar, WebKitGTK deja la barra de herramientas de la línea de tiempo 21 píxeles más alta y la página tira avisos «ResizeObserver loop» cada vez que cambia un tamaño (en la 1.7 también), y `prueba_pistas_app` falla en cinco comprobaciones por eso |
| La descarga de YouTube de verdad | Depende de la red y de YouTube. Se hace a mano con la versión instalada antes de publicar ([`PUBLICAR.md`](PUBLICAR.md)); con la 1.6.0 publicada se hizo en Windows, en Linux y en el teléfono, con títulos que tenían la barra «\|» y letras con acento (con emoji no se probó) |
| El instalador de Windows de punta a punta, en una PC limpia | Se prueba por partes |
| Un teléfono de verdad | El emulador es x86_64; los teléfonos son de otra arquitectura |
| Lo que el programa manda a la red | `prueba_privacidad` mira que ONNX Runtime no deje archivos. Ninguna prueba mira las conexiones del programa entero |

## Deuda de la propia suite

| Problema | Detalle |
| --- | --- |
| Ninguna prueba falla siempre en Linux | Eran doce (trece hasta que `prueba_adaptable_app` empezó a pasar); diez dependían de Windows sin decirlo (el Bloc de notas, el Explorador, PowerShell, d3d11va, Media Foundation, las letras instaladas) y ahora comparan con lo que corresponde a cada sistema o saltean esa parte diciendo por qué. Las dos comprobaciones de `prueba_edicion_app` que quedaban mostraban errores del programa en WebKitGTK, no de la prueba, y se corrigieron en la 1.6.0: el audio extra que no sonaba en la vista previa, y el cursor que quedaba quieto al reproducir cerca del final (el video corría, pero `play()` avisaba que había arrancado recién al terminar). `prueba_modelos_app` falló en las corridas completas de la 1.6.0 en la máquina de la auditoría, que no tiene placa de video: después de abrir un video la ventana pasa unos segundos casi sin dibujar, y la barra de la descarga avanza con una transición que necesita cuadros. Con `WEBKIT_DISABLE_COMPOSITING_MODE=1` pasaba; ahora la prueba espera a que la página esté dibujando antes de mirar la barra |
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
