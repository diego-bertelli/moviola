# Requisitos de Moviola

Moviola tiene que permitir que una persona sin conocimientos técnicos edite video, audio y fotos en su propia computadora, sin cuenta, sin internet y sin que se toque ningún archivo original. Este documento ordena como requisitos numerados lo que el programa hace en la rama `integracion`, camino a la 1.5 (diciembre de 2026, con los arreglos de la auditoría de esa versión). No agrega funciones: sirve para saber qué no se puede romper y con qué prueba se comprueba.

## Para quién es

| Interesado | Qué necesita de Moviola |
| --- | --- |
| Quien edita: videos para redes, clases, charlas | Resolver el trabajo sin aprender un programa profesional. Los textos se escriben para una persona, no para un programador |
| Diego Bertelli, autor y responsable | Decide el alcance, prueba cada versión antes de publicarla y firma las decisiones |
| Quien instala | Un instalador que no pida permisos de administrador en Windows, y un paquete `.deb` en Linux |
| Quien colabora con código | Reglas claras, pruebas que se corren solas y el porqué de cada decisión |

## Alcance

**Adentro:** editar video y audio, editar fotos, subtítulos, inteligencia artificial que corre en la máquina, exportar, bajar un video de YouTube a pedido, procesar muchos archivos, y una línea de comandos. En Windows 10 y 11 de 64 bits, en Linux (Debian 13, Ubuntu 24.04, Linux Mint 22 o más nuevos) y en Android (un APK).

**Afuera, por diseño:** cuentas de usuario, subir archivos a un servidor, telemetría, publicidad y marcas de agua.

## Restricciones

| Restricción | De dónde sale |
| --- | --- |
| Software libre, GPL-3.0-or-later. Todo aporte lleva la misma licencia | `LICENCIA.md`, `CONTRIBUTING.md` |
| Python con la biblioteca estándar más `requirements.txt`. JavaScript sin frameworks ni dependencias | `CONTRIBUTING.md` |
| FFmpeg 7 o más nuevo | `SECURITY.md` |
| Todo lo que el instalador baja lleva versión fija y suma SHA-256 | `SECURITY.md`, reglas de trabajo |
| Código, comentarios y textos en castellano rioplatense. La interfaz se traduce a diez idiomas | `CONTRIBUTING.md`, `motor/idiomas.py` |
| La rama `main` no se toca hasta que Diego prueba la versión | Reglas de trabajo |

## Requisitos funcionales

### Video y audio

| Id | El programa tiene que | Se comprueba en |
| --- | --- | --- |
| RF-01 | Abrir los formatos corrientes de video y de audio (la prueba recorre 19 de video y 9 de audio) | `prueba_formatos`, `prueba_video` |
| RF-02 | Cortar, dividir, borrar cerrando el hueco, mover y ordenar clips. Cada corte cae en un cuadro real, también con cuadros por segundo variables | `prueba_proyecto`, `prueba_edicion_api`, `prueba_edicion_app` |
| RF-03 | Deshacer y rehacer cualquier cambio | `prueba_historial` |
| RF-04 | Armar proyectos con varios videos, fotos y audios, guardarlos en un archivo `.moviola` y recuperar el trabajo sin guardar si el programa se cierra mal | `prueba_proyectos_app`, `prueba_guardado`, `prueba_crear_proyecto_app` |
| RF-05 | Editar por texto: transcribir, borrar palabras, sacar muletillas y acortar pausas | `prueba_texto`, `prueba_texto_app` |
| RF-06 | Detectar y cortar silencios, y medir el volumen | `prueba_audio`, `prueba_silencios_app` |
| RF-07 | Subtitular solo con whisper, con estilo y karaoke, escribir `.srt`, `.vtt` y `.ass`, y traducir sin conexión | `prueba_subtitulos`, `prueba_traducir` |
| RF-08 | Efectos de imagen y de audio por clip, transiciones, logo, texto y color, con valores que cambian en el tiempo | `prueba_imagen`, `prueba_audio`, `prueba_claves`, `prueba_composicion`, `prueba_efectos_app` |
| RF-09 | Inteligencia artificial local: limpiar la voz, separar voz y música, tapar caras, seguir objetos, quitar el fondo, mejorar la resolución y cámara lenta | `prueba_limpiar_voz`, `prueba_separar`, `prueba_caras`, `prueba_objetos`, `prueba_fondo`, `prueba_ia_imagen` |
| RF-10 | Bajar la música cuando alguien habla y sincronizar un audio grabado aparte | `prueba_sincronizar`, `prueba_tiempo` |
| RF-11 | Exportar en vertical, horizontal, cuadrado u original, solo audio, sin recodificar o GIF, con el volumen normalizado y un nombre nuevo cada vez | `prueba_exportar`, `prueba_exportar_api`, `prueba_sin_recodificar`, `prueba_salida` |
| RF-12 | Detectar de verdad si la placa de video sirve y dejar elegir CPU, GPU o Automático | `prueba_gpu`, `prueba_gpu_app` |
| RF-13 | Procesar muchos archivos con recetas, con ventana o desde la línea de comandos | `prueba_lotes`, `prueba_lotes_app` |
| RF-14 | Bajar un video de YouTube solo cuando la persona lo pide | `prueba_descargas`, `prueba_descargas_app` |
| RF-15 | Editar un audio solo: onda grande, herramientas de video apagadas y exportar a formatos de audio | `prueba_crear_proyecto_app`, `prueba_exportar_api` |

### Fotos y la interfaz única

| Id | El programa tiene que | Se comprueba en |
| --- | --- | --- |
| RF-16 | Editar una foto: luz, color, detalle, recorte, capas, quitar el fondo, elegir un objeto, borrar, agrandar y procesar varias. Exporta JPG o PNG | Las doce pruebas de `aerografo/pruebas/`, y `prueba_imagenes` |
| RF-17 | Mostrar video, audio y fotos en una sola ventana, con un selector Fotos, Audio y Video, y llevar un cuadro del video a Fotos y traerlo de vuelta | `prueba_fotos_app`, `prueba_fotos_montadas` |
| RF-18 | Avisar antes de cerrar o de reemplazar algo con cambios sin guardar | `prueba_proyectos_app`, `prueba_fotos_app` |

### Plataforma

| Id | El programa tiene que | Se comprueba en |
| --- | --- | --- |
| RF-19 | Mostrar la interfaz en diez idiomas, sin frases sin traducir y con los cuadros de archivo abriendo en todos | `prueba_idiomas`, `prueba_frases`, `prueba_dialogos` |
| RF-20 | Instalarse en Windows sin administrador, en Linux desde un `.deb`, y correr como copia portátil | `prueba_instalador`, `prueba_deb`, `prueba_portatil` |
| RF-21 | Correr en Android con la misma interfaz y un selector de archivos propio que no salga de las carpetas permitidas | `prueba_selector`, `prueba_selector_app`, `prueba_android_simulado`, y el emulador en GitHub Actions |
| RF-22 | Abrir la ventana propia y, si no puede, la misma interfaz en el navegador | `prueba_app`, `prueba_navegador` |
| RF-23 | Marcar el pulso de una música en la línea de tiempo y que el imán y el cursor se peguen a esas marcas, con corrección a mano | `prueba_ritmo`, `prueba_ritmo_app` |
| RF-24 | Poner una animación Lottie (`.json`) encima del video, verla en el visor mientras se edita y que salga igual al exportar | `prueba_lottie`, `prueba_animacion`, `prueba_animacion_app` |
| RF-25 | Poner un video encima de otro (a pantalla completa o en un recuadro que se ubica, se anima con claves y puede seguir a un objeto del video de abajo), con su sonido, verlo en el visor mientras se edita y que salga igual al exportar. Hasta tres pistas de video (dos en el teléfono) | `prueba_pistas`, `prueba_pistas_exportar`, `prueba_pistas_api`, `prueba_pistas_app`, `prueba_capas_ffmpeg`, `prueba_grafos_referencia`, y el emulador en GitHub Actions |
| RF-26 | Sacar un clip o un tramo y dejar su lugar en negro sin correr lo que sigue (con su sonido, o solo la imagen), llenarlo o cerrarlo, y pasar un clip de una línea de video a otra | `prueba_negro`, `prueba_negro_exportar`, `prueba_negro_app`, `prueba_pistas_api` |
| RF-27 | Que un video puesto encima entre y salga con una transición contra lo que se ve debajo, con el sonido acompañando | `prueba_transiciones_encima`, `prueba_transiciones_encima_app`, `prueba_pistas_api` |

## Requisitos de calidad

| Id | Requisito | Cómo se garantiza | Se comprueba en |
| --- | --- | --- | --- |
| RC-01 | **Privacidad.** No se conecta a internet, salvo «Bajar de YouTube», el instalador y la consulta de versiones nuevas, que solo se hace al pedirla o si la persona aceptó el aviso | La página lleva una política CSP que le impide conectarse a otro lado. ONNX Runtime corre con la telemetría apagada | `prueba_app`, `prueba_servidor`, `prueba_privacidad`, `prueba_actualizaciones` |
| RC-02 | **Los archivos del usuario no se modifican.** Exportar crea siempre un archivo nuevo | Nombres versionados (`nombre-v1`, `nombre-v2`) | `prueba_exportar_api`, `prueba_salida` |
| RC-03 | **Exactitud.** Lo exportado es lo que se ve, cuadro por cuadro | Tabla real de tiempos de cada archivo | `prueba_exportar`, que lee códigos de barras en cada cuadro |
| RC-04 | **Seguridad del servidor local** | Solo `127.0.0.1`, llave en la ruta, control de `Host` y `Origin` | `prueba_servidor`, `prueba_fuzz_api`, `prueba_auditoria`, `prueba_auditoria_123` |
| RC-05 | **No perder trabajo** | Guardado sin estados a medias, copia `.bak`, recuperación por proceso. Un archivo dañado no cambia lo abierto | `prueba_guardado`, `prueba_auditoria` |
| RC-06 | **Fluidez** al mirar y al moverse por el video | Copia liviana de reproducción y un decodificador abierto: nunca un proceso por cuadro | `prueba_proxy`, `prueba_video` |
| RC-07 | **Instalación repetible** | Versiones fijas y sumas SHA-256 de cada descarga | `prueba_deb`, `prueba_instalador` |
| RC-08 | **Se adapta al tamaño de la ventana**, hasta el de un teléfono | Una sola hoja de estilos con reglas por ancho | `prueba_adaptable_app` |
| RC-09 | **Se puede mantener** | Sin frameworks. Cada error encontrado deja una prueba | `CONTRIBUTING.md` |

## Requisitos que hoy no se cumplen del todo

Salen de la auditoría del 14 de diciembre de 2026. Cuando uno se arregla, se borra de esta lista.

| Requisito | Qué falla |
| --- | --- |
| RF-09, en Android | No están: quitar el fondo, tapar caras, limpiar la voz, separar voz y música, traducir subtítulos, seguir objetos, mejorar la resolución y cámara lenta con IA. El programa lo dice con un aviso |
| RF-19 y RC-08 | En la bienvenida, los tres botones se pisan en inglés, francés, alemán, japonés y ruso. La barra de arriba ocupa dos filas a 1280 px de ancho en francés, alemán y ruso. Medido en Chrome, en Linux |
