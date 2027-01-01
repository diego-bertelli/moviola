# Moviola

**Editá fácil.** Moviola es un editor de video, audio y fotos que corre en tu computadora, en Windows y en Linux, y también en
Android. No pide cuenta, no
necesita internet y no sube tus archivos a ningún lado. Es software libre y gratis, sin marcas de agua.

> *A free, offline video, audio and photo editor for Windows and Linux: frame-accurate cutting, edit-by-text, automatic
> subtitles, AI tools that run on your own machine, and GPU export. GPL-3.0-or-later. The interface is available in ten
> languages; the documentation is in Spanish for now.*

![Moviola: el visor, el panel «Editar por texto» con la transcripción y la línea de tiempo con video, voz y música](docs/captura.png)

## Descargar

| Sistema | Archivo | Cómo se instala |
|---|---|---|
| **Windows 10 y 11** (64 bits) | `Moviola-<versión>-instalador.zip` | Descomprimilo y hacé doble clic en `Instalar-Moviola.bat`. No pide permisos de administrador |
| **Linux** — Debian 13, Ubuntu 24.04, Linux Mint 22 o más nuevos | `moviola_<versión>_amd64.deb` | Doble clic, o `sudo apt install ./moviola_<versión>_amd64.deb` |
| **Android** 7 o más nuevo, 64 bits | `Moviola-<versión>-android.apk` | Abrilo en el teléfono y permití instalar desde esa fuente |

Los tres están en la [última versión](../../releases/latest). Cada archivo trae su suma SHA-256 en las notas de la versión.

**Android:** las funciones de inteligencia artificial se bajan aparte, desde la app; limpiar la voz viene en las versiones que
lo traen. Todavía no traduce los subtítulos ni agranda con IA.
[Qué cambia en el teléfono](docs/MANUAL.md#25-moviola-en-el-teléfono-android).

**Linux:** al instalarse, el paquete baja **todo sin preguntar** (unos 2,3 GB, con Deno para YouTube).

## Qué podés hacer

- **Video, audio y fotos en una sola ventana**, con un selector arriba para pasar de uno a otro. En un proyecto podés juntar
  las tres cosas de una vez.
- **Cortar y ordenar** cuadro por cuadro, con el mouse o con el teclado, y deshacer todo con `Ctrl+Z`.
- **Un video encima de otro:** tu cara en una esquina, un detalle sobre la toma general o una imagen que tapa a otra un rato, con
  transiciones para entrar y salir. Los clips pasan de una línea a otra, y lo que se saca puede quedar en negro sin correr el resto.
  Hasta tres videos a la vez (en el teléfono, dos).
- **Editar borrando palabras:** el video se convierte en texto y lo cortás como si fuera un documento. También saca las
  muletillas y acorta las pausas.
- **Sacar los silencios** de una charla o una clase de una sola vez.
- **Subtítulos automáticos** con [whisper](https://github.com/ggml-org/whisper.cpp), con efecto karaoke, y **traducirlos** sin
  internet.
- **Inteligencia artificial que corre en tu PC:** limpiar la voz, separar la voz de la música, tapar caras u objetos que se mueven,
  quitar el fondo sin pantalla verde, mejorar la resolución y cámara lenta suave.
- **Música, voces y fotos:** que la música baje sola cuando alguien habla, sincronizar un audio grabado aparte, armar un video con
  fotos.
- **Cortar al compás:** Moviola marca los pulsos de la música en la línea de tiempo y los cortes se pegan ahí.
- **Editar fotos:** luz, color, detalle, recortes, capas, quitar el fondo, borrar objetos, agrandar y procesar carpetas enteras.
  Abre JPG, PNG, TIFF, WebP, HEIC (iPhone) y RAW, y podés llevar un cuadro del video a la foto y traerlo de vuelta.
- **Logos, títulos, color y transiciones**, con ajustes que cambian con el tiempo (*keyframes*), en línea recta o con curvas.
- **Stickers y carteles animados** (animaciones Lottie), quietos en un lugar o siguiendo a algo que se mueve en el video.
- **Efectos de sonido** como reverberación, disco de vinilo o radio AM.
- **Vista previa antes de exportar:** una muestra corta, armada con el mismo exportador, desde donde estés.
- **Exportar para cada lugar:** vertical para Reels y TikTok, horizontal para YouTube, cuadrado, liviano para WhatsApp, solo audio
  o sin recodificar. Usa la placa de video (NVIDIA, AMD, Intel y otras) si la tenés.
- **Muchos videos de una vez** con presets, y capítulos para YouTube armados solos.

## Cómo se usa

La interfaz está en diez idiomas: castellano (rioplatense y de España), inglés, portugués, francés, alemán, italiano, chino,
japonés y ruso.

El [**manual**](docs/MANUAL.md) ([in English](docs/MANUAL.en.md)) explica todo paso a paso, sin palabras técnicas, empezando por un primer video en cinco minutos.

## Tus archivos son tuyos

Todo se procesa en tu computadora. Moviola solo se conecta a internet si le pedís bajar un video de YouTube o buscar una
versión nueva (o si aceptaste que avise cuando la haya), y el instalador, para bajar las herramientas que elegís. Tus videos, audios y fotos originales nunca se modifican: el resultado siempre se guarda en un archivo
aparte.

## Colaborar

- ¿Encontraste un error o se te ocurrió una mejora? Abrí un pedido en [Issues](../../issues).
- Para tocar el código: [`CONTRIBUTING.md`](CONTRIBUTING.md) y [`docs/DESARROLLO.md`](docs/DESARROLLO.md) (cómo correrlo desde el
  código, cómo está armado, las pruebas y el porqué de cada decisión).
- Para avisar de un problema de seguridad: [`SECURITY.md`](SECURITY.md).
- Lo que cambió en cada versión: [`CHANGELOG.md`](CHANGELOG.md).

## Licencia

Moviola es software libre bajo la **GNU General Public License v3 o posterior** (`GPL-3.0-or-later`): la podés usar, estudiar,
cambiar y compartir, siempre que lo que compartas siga siendo libre. Se distribuye sin ninguna garantía. El texto oficial está en
[`LICENSE`](LICENSE) y las aclaraciones en castellano en [`LICENCIA.md`](LICENCIA.md).

La hicieron **Diego Bertelli** y **Claude** (Anthropic). Está construida sobre [FFmpeg](https://ffmpeg.org) y otros programas
libres; **Acerca de**, dentro de Moviola, muestra cada uno con su licencia.
