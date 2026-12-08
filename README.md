# Moviola

**Editá fácil.** Moviola es un editor de video y audio que corre en tu computadora, en Windows y en Linux. No pide cuenta, no
necesita internet y no sube tus archivos a ningún lado. Es software libre y gratis, sin marcas de agua.

> *A free, offline video editor for Windows and Linux: frame-accurate cutting, edit-by-text, automatic subtitles, AI tools that
> run on your own machine, and GPU export. GPL-3.0-or-later. The interface and documentation are in Spanish for now.*

![Moviola: el visor, el panel «Editar por texto» con la transcripción y la línea de tiempo con video, voz y música](docs/captura.png)

## Descargar

| Sistema | Archivo | Cómo se instala |
|---|---|---|
| **Windows 10 y 11** (64 bits) | `Moviola-<versión>-instalador.zip` | Descomprimilo y hacé doble clic en `Instalar-Moviola.bat`. No pide permisos de administrador |
| **Linux** — Debian 13, Ubuntu 24.04, Linux Mint 22 o más nuevos (en prueba) | `moviola_<versión>_amd64.deb` | Doble clic, o `sudo apt install ./moviola_<versión>_amd64.deb` |

Los dos están en la [última versión](../../releases/latest). Cada archivo trae su suma SHA-256 en las notas de la versión.

**Linux:** el paquete más nuevo es la [prueba6](https://github.com/diego-bertelli/moviola/releases/tag/v1.3.0-prueba6) (preliminar). Al instalarse baja **todo sin preguntar**, unos
1,9 GB. Con el paquete de la 1.3.0, en cambio, después hay que correr `moviola-componentes`.

## Qué podés hacer

- **Cortar y ordenar** cuadro por cuadro, con el mouse o con el teclado, y deshacer todo con `Ctrl+Z`.
- **Editar borrando palabras:** el video se convierte en texto y lo cortás como si fuera un documento. También saca las
  muletillas y acorta las pausas.
- **Sacar los silencios** de una charla o una clase de una sola vez.
- **Subtítulos automáticos** con [whisper](https://github.com/ggml-org/whisper.cpp), con efecto karaoke, y **traducirlos** sin
  internet.
- **Inteligencia artificial que corre en tu PC:** limpiar la voz, separar la voz de la música, tapar caras u objetos que se mueven,
  quitar el fondo sin pantalla verde, mejorar la resolución y cámara lenta suave.
- **Música, voces y fotos:** que la música baje sola cuando alguien habla, sincronizar un audio grabado aparte, armar un video con
  fotos.
- **Logos, títulos, color y transiciones**, con ajustes que cambian con el tiempo (*keyframes*).
- **Exportar para cada lugar:** vertical para Reels y TikTok, horizontal para YouTube, cuadrado, liviano para WhatsApp, solo audio
  o sin recodificar. Usa la placa de video (NVIDIA, AMD, Intel y otras) si la tenés.
- **Muchos videos de una vez** con presets, y capítulos para YouTube armados solos.

## Cómo se usa

El [**manual**](docs/MANUAL.md) explica todo paso a paso, sin palabras técnicas, empezando por un primer video en cinco minutos.

## Tus archivos son tuyos

Todo se procesa en tu computadora. Moviola solo se conecta a internet si le pedís bajar un video de YouTube, y el instalador,
para bajar las herramientas que elegís. Tus videos originales nunca se modifican: el resultado siempre se guarda en un archivo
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
