# Arquitectura de Moviola

Moviola es un solo proceso de Python que levanta un servidor HTTP en `127.0.0.1` y muestra una página: la página es la interfaz y el servidor es la puerta al motor. Lo pesado (codificar, transcribir, bajar) lo hacen programas aparte que ese proceso lanza y cierra. Sigue el orden de arc42 y describe la rama `integracion` camino a la 1.5 (diciembre de 2026).

## 1. Objetivos

Cuatro objetivos mandan sobre todo lo demás. El detalle está en [`REQUISITOS.md`](REQUISITOS.md).

1. **Privacidad:** nada sale de la computadora, salvo «Bajar de YouTube» y, si se pide o se acepta, la consulta de versiones nuevas (no lleva datos de la persona).
2. **Los originales no se tocan:** exportar siempre crea un archivo nuevo.
3. **Exactitud de cuadro:** lo que se exporta es lo que se vio.
4. **Una sola interfaz** en Windows, Linux y Android.

## 2. Contexto

| Con quién o con qué habla | Para qué | Cómo |
| --- | --- | --- |
| La persona | Editar | La ventana, el teclado y el mouse o el dedo |
| Los archivos del usuario | Leer videos, audios y fotos. Escribir proyectos y exportados | Rutas del disco. Nunca se escribe sobre un original |
| FFmpeg y ffprobe | Exportar, miniaturas, forma de onda, análisis | Proceso hijo, con lista de argumentos y ruta completa. Solo lee archivos (`-protocol_whitelist file`) |
| whisper-cli | Transcribir | Proceso hijo |
| yt-dlp con Deno | Bajar un video de YouTube | Proceso hijo. Con `motor/actualizaciones.py`, son las únicas conexiones a internet del programa |
| Modelos de IA | Caras, fondo, objetos, separar voz y música, traducir | ONNX Runtime y CTranslate2 dentro del proceso. DeepFilterNet, Real-ESRGAN y RIFE como programas aparte |
| El instalador | Bajar las herramientas elegidas | Internet, con versión fija y suma SHA-256. No forma parte del programa en marcha |

## 3. Estrategia

- **HTTP local en vez de un puente con la ventana.** El `<video>` de un WebView rechaza `file://`. Con un servidor, la misma página corre en la ventana propia, en un navegador o en el WebView de Android.
- **Dos caminos para el video.** Para mirar cuadro por cuadro, un decodificador de PyAV que queda abierto. Para exportar, un FFmpeg con un filtro armado desde el proyecto. Nunca un proceso por cuadro.
- **El proyecto es un modelo en Python puro** (`motor/proyecto.py`): pistas, clips, efectos y un historial. No sabe nada de FFmpeg ni de la interfaz. El exportador lo traduce.
- **Un solo esquema para los trabajos largos** (`motor/trabajos.py`): un hilo, un estado que la página consulta, avance y cancelar.
- **Una página sin frameworks.** El texto en rioplatense es la clave de cada traducción.
- **Fotos es otra aplicación montada en el mismo servidor.** Se muestra en un marco de la página, comparte la llave, el proceso, el idioma y los modelos.

## 4. Bloques

```
+-- La ventana: WebView2, GTK WebKit, el WebView de Android o un navegador ---+
|                                                                             |
|   Página de Moviola                   Modo Fotos                            |
|   web/: HTML, CSS y 25 scripts        aerografo/web, en un marco            |
|                                                                             |
+-----------------------------------------------------------------------------+
                  ^
                  |   HTTP en 127.0.0.1, con una llave en la ruta
                  v
+-- Un proceso de Python -----------------------------------------------------+
|                                                                             |
|   Servidor local              ---->   Fotos, montado en el servidor         |
|   motor/servidor.py                   aerografo/servidor.py y fotos/        |
|          |                                       |                          |
|          v                                       v                          |
|   API                         ---->   Motor                                 |
|   api/: 8 clases, 156 métodos         motor/: proyecto, exportar, IA        |
|                                                                             |
+-----------------------------------------------------------------------------+
           |                                       ^
           |  los lanza y los cierra               |  lee y escribe
           v                                       v
    Programas aparte                        El disco
    FFmpeg, ffprobe, whisper-cli,           Originales (solo lectura),
    yt-dlp con Deno                         .moviola y lo exportado
```

La página solo conoce al servidor. El servidor comprueba cada pedido y lo pasa a la API o a Fotos, que usan el motor. Solo el motor lanza programas y escribe en el disco.

| Bloque | Archivos | Qué hace |
| --- | --- | --- |
| Arranque y ventana | `app.py` | Junta la API, levanta el servidor y abre la ventana de pywebview. Si no puede, abre un navegador en modo aplicación |
| Línea de comandos | `moviola.py`, `motor/lotes.py` | Recetas y lotes sin ventana |
| Servidor | `motor/servidor.py` | Sirve la página, la API, los cuadros y el medio abierto. Deja montar otra aplicación bajo un prefijo |
| API | `api/` (9 clases que `app.API` une) | 162 métodos por tema: proyecto, edición, medios, exportar, IA, descargas, sistema, selector y animaciones |
| Modelo de edición | `motor/proyecto.py`, `efectos.py`, `claves.py`, `subtitulos.py` | El proyecto, sus operaciones, la validación de un `.moviola` y el historial |
| Lectura de video | `motor/cuadros.py`, `video.py`, `video_cli.py`, `proxy.py`, `tiras.py`, `audio.py` | Cuadros exactos, la copia liviana para reproducir, miniaturas y forma de onda. `cuadros.py` elige PyAV o ffprobe y FFmpeg |
| Exportador | `motor/exportar.py`, `sin_recodificar.py`, `gpu.py`, `capacidades.py` | Arma el filtro, elige codificador, mide lo que sabe hacer el FFmpeg instalado |
| Animaciones Lottie | `motor/lottie.py`, `motor/animaciones.py`, `api/animaciones.py`, `web/animacion.js`, `web/terceros/` (lottie-web) | `lottie.py` revisa el archivo. La página lo dibuja con lottie-web, en el visor y cuadro por cuadro antes de exportar; `animaciones.py` revisa y guarda esos cuadros, y el exportador los pone encima del video |
| Un video encima de otro | `motor/proyecto.py` (las pistas `V2` y `V3`), `motor/efectos.py` (`CAPA`: el lugar en la imagen), `motor/exportar.py` (islas y reloj común), `api/edicion.py`, `api/ia.py`, `web/capas.js`, `web/edicion.js`, `web/linea-tiempo.js` | El modelo guarda los clips de arriba y su lugar; el exportador los compone sobre la pista principal; la página los muestra en carriles aparte y, en el visor, en capas encima de la imagen. La cuenta de dónde va el recuadro está en `efectos.py` y la página la repite |
| Montar entre pistas | `motor/proyecto.py` (`dejar_en_negro`, `cerrar_hueco`, `pasar_arriba`, `bajar_a_la_principal`, `huecos`, `voz_de_arriba`), `motor/exportar.py` (reloj común), `web/app.js` (los tramos y la reproducción), `web/edicion.js`, `web/linea-tiempo.js` | Tramos en negro en la pista principal, y clips que pasan de una línea a otra. Un hueco es la falta de un clip |
| Análisis e IA | `silencios.py`, `escenas.py`, `sincronizar.py`, `ritmo.py`, `caras.py`, `fondo.py`, `objetos.py`, `separar.py`, `limpiar_voz.py`, `ia_video.py`, `traducir.py` | Cada función en su módulo, con su propio «qué falta» si el componente no está |
| Servicios | `motor/trabajos.py`, `idiomas.py`, `descargas.py`, `letras.py` | Trabajos en segundo plano, traducciones, YouTube y las letras del sistema |
| Página | `web/` (29 scripts propios, el mayor es `app.js`, y una biblioteca de terceros en `web/terceros/`) | Línea de tiempo, visor, paneles, diálogos y el selector Fotos, Audio y Video (`modo.js`) |
| Fotos | `aerografo/servidor.py`, `aerografo/fotos/`, `aerografo/web/` | El editor de fotos. Usa el `motor` de Moviola para los modelos y las rutas |
| Android | `android/python/arranque.py`, la actividad en Java, `api/selector.py`, `web/selector.js` | Arranca el mismo servidor dentro del APK y reemplaza el cuadro de archivos del sistema |

## 5. Ejecución

**Arranque.** `app.py` crea la API y el servidor en un puerto libre con una llave al azar, y abre la ventana apuntando a `http://127.0.0.1:<puerto>/<llave>/`. La página pide `idioma.js` y después `inicial`.

**Mirar un cuadro.** La página pide `GET /<llave>/frame?n=<cuadro>&w=<ancho>`. El servidor llama al decodificador abierto y devuelve un JPEG. Para reproducir usa el `<video>` del navegador sobre `/<llave>/media/…`, que entrega la copia liviana.

**Una edición.** La página manda `POST /<llave>/api/editar_dividir` con JSON. La API toma el candado del proyecto, aplica la operación, guarda un paso en el historial y devuelve el proyecto. Los subtítulos y los objetos viajan solo si cambiaron.

**Exportar.** `exportar_iniciar` arranca un trabajo (si el proyecto tiene animaciones Lottie sin dibujar a ese tamaño, antes le pide a la página que las dibuje). El exportador escribe el filtro y lanza FFmpeg. La página consulta `exportar_estado` hasta que termina. El resultado es un archivo nuevo. Hay una sola exportación a la vez.

**Entrar a Fotos.** `modo.js` crea un marco con `aerografo/?dentro=1`. La página de Fotos habla con `aerografo/servidor.py` por el mismo servidor y la misma llave.

**Cerrar.** La ventana pregunta si hay cambios sin guardar, en el video o en la foto. En modo navegador, el programa se cierra cuando pasan 90 segundos sin el latido de la página.

## 6. Dónde corre

|  | Windows 10 y 11 | Linux | Android |
| --- | --- | --- | --- |
| Ventana | pywebview sobre WebView2 | pywebview sobre GTK y WebKit | Una actividad con el WebView del sistema |
| Si no hay ventana | Edge o Chrome en modo aplicación | El navegador | No aplica |
| Arrastrar un archivo a la ventana | pywebview entrega la ruta con un evento de la página | La ventana anota del lado de GTK lo que se suelta y la página pide la ruta (`rutas_soltadas`): el camino de pywebview usa `eval`, que la política de la página no permite | No aplica |
| Python | 3.13, propio del instalador | El del sistema (3.12 o más) en un entorno aparte | El que trae el APK (Chaquopy) |
| Leer cuadros | PyAV | PyAV | `motor/video_cli.py`, con ffprobe y FFmpeg |
| FFmpeg | El que trae el instalador | El del sistema | Compilado dentro del APK |
| IA con ONNX | onnxruntime-directml 1.24.3 | onnxruntime 1.32.0, con la telemetría apagada | No está |
| Elegir archivos | Cuadro del sistema | Cuadro del sistema | Selector de la página, limitado a las carpetas permitidas |
| Datos y ajustes | `%LOCALAPPDATA%\Moviola` | `~/.local/share/moviola`, registro en `~/.local/state`, caché en `~/.cache` | La carpeta privada de la aplicación |
| Se instala con | `Instalar-Moviola.bat`, sin administrador | `moviola_<versión>_amd64.deb` | Un APK |

## 7. Conceptos que cruzan todo

- **Seguridad.** Ver [`AMENAZAS.md`](AMENAZAS.md) y [`SECURITY.md`](../../SECURITY.md).
- **Errores.** Un método de la API nunca tira una excepción a la página: devuelve `{"error": "…"}` con un texto para una persona. El detalle técnico va a `editor.log`.
- **Idiomas.** La frase en rioplatense es la clave. `web/idiomas/<código>.json` trae la traducción. Diez idiomas.
- **Concurrencia.** Un candado protege el proyecto. Cada tipo de trabajo largo admite uno solo a la vez.
- **Lo que se guarda.** El proyecto (`.moviola`, JSON), los ajustes, una copia de recuperación por proceso y un caché de copias livianas y fotos convertidas.
- **Lo que falta instalar.** Cada función opcional sabe decir qué componente le falta y cómo conseguirlo en cada sistema.
- **Ganchos de prueba.** Variables de entorno cambian programas y modelos por otros de mentira. En una copia instalada se ignoran.

## 8. Decisiones que le dan forma

El porqué completo de cada una está en [`../DESARROLLO.md`](../DESARROLLO.md) («Decisiones, y por qué») y en [`DECISIONES.md`](DECISIONES.md).

| Decisión | En vez de | Consecuencia |
| --- | --- | --- |
| Servidor HTTP local | El puente de pywebview | La misma página en ventana, navegador y Android. Hay que defender un puerto |
| PyAV con el decodificador abierto | Un FFmpeg por cuadro | Cuadros en milisegundos. En Android hizo falta un segundo motor |
| Copia liviana para reproducir | Reproducir el original | El `<video>` anda con cualquier formato. Ocupa caché |
| Detectar la placa de video probándola | Confiar en lo que anuncia | No falla al exportar. La primera vez tarda unos 11 segundos; después se guarda |
| JavaScript a mano | Un framework | Sin dependencias ni paso de armado. Los archivos crecen |
| APK con Python adentro | Reescribir para Android | Mismo código. Sin PyAV ni ONNX Runtime en el teléfono |
| Fotos montado y en un marco | Fundir las dos páginas | Una ventana y un proceso con poco cambio. Dos páginas que mantener |

## 9. Riesgos y deuda técnica

| Riesgo o deuda | Detalle |
| --- | --- |
| Las pruebas de escritorio no corren solas | GitHub Actions solo arma y prueba Android. La suite de Windows y Linux se corre a mano |
| Trece pruebas fallan siempre en Linux | Tapan fallas nuevas: una regla de la barra rota quedó escondida ahí |
| Módulos muy grandes | `motor/proyecto.py` (cerca de 1.950 líneas), `web/app.js` (1.450) y `motor/exportar.py` (1.100) |
| La llave es la única barrera | Quien la tiene puede abrir cualquier medio y exportar a cualquier carpeta del usuario |
| Dos páginas para una interfaz | Moviola y Fotos repiten barra, tema e idioma, y se coordinan por mensajes |

## 10. Glosario

| Término | Qué es |
| --- | --- |
| Fuente | Un archivo que el proyecto usa: un video, un audio o una foto convertida |
| Clip | Un tramo de una fuente puesto en una pista |
| Pista | Una fila de la línea de tiempo: `V1` el video, `A1` su sonido, `A2` en adelante audio aparte |
| Clave | Un valor fijado en un instante, para que un ajuste cambie con el tiempo (*keyframe*) |
| Copia liviana | Versión H.264 y AAC de un archivo, con la misma tabla de tiempos, solo para reproducir (*proxy*) |
| Receta | Una serie de pasos guardada: cortar silencios, subtitular, exportar (*preset*) |
| Trabajo | Una tarea larga en segundo plano, con estado, avance y cancelar |
| Llave | El texto al azar que va en la dirección de la página y autoriza cada pedido (*token*) |
| Montar | Colgar otra aplicación del mismo servidor bajo un prefijo de la dirección |
| Latido | El aviso periódico de la página para que el programa sepa que sigue abierta |
