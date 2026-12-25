# Moviola: historial y estado al 25/12/2026

Historial de las versiones y estado del proyecto, armado a partir del historial de git y del CHANGELOG. El detalle de cada versión está en [`CHANGELOG.md`](../CHANGELOG.md).

## 1. Resumen

Moviola es un editor de video, audio y fotos que corre en la computadora (Windows y Linux) y en Android, sin cuenta, sin internet obligatoria y sin subir nada. Es software libre (GPL-3.0-or-later), gratis, sin publicidad. Lema: «Moviola. Editá fácil.» Lo hacen Diego Bertelli y Claude.

- Repositorio: github.com/diego-bertelli/moviola. 327 commits entre el 10/11/2026 y el 25/12/2026, 24 etiquetas, unos 150 archivos de prueba.
- Web: moviola.ar. Vive aparte de este repositorio.
- Última versión publicada: **2.1.0**, el 25/12/2026 a las 20:13 (hora argentina). Etiqueta firmada `v2.1.0` = `main` = `9edd97d`.

## 2. La aplicación, versión por versión

| Versión | Fecha | Qué trajo |
|---|---|---|
| 1.1.0 | 09-10/11 | Primera versión etiquetada. Trabajo de seguridad |
| 1.2.0 a 1.2.3 | 26/11 a 02/12 | Logo e imágenes encima arrastrables en el visor, con tiempos de entrada y salida. Manual de usuario con capturas |
| 1.3.0 | 05/12 | **Linux** (paquete `.deb`, para Debian, Ubuntu y Mint). Aceleración por GPU para todas las placas. «Video con fotos», botón «Inicio», sincronizar con el audio de la cámara, «Limpiar la voz» (IA), exportar sin recodificar. Antes: pruebas 1 a 6 del `.deb` |
| 1.4.0 | 09/12 | Deno en el instalador de Windows (para YouTube). En Linux se instala todo solo. Manual rearmado por tareas y en PDF. Instalador de Windows en 10 idiomas |
| 1.5.0 | 14/12 | **Android** (APK). **Modo Fotos** dentro de Moviola: una sola interfaz con selector Fotos, Audio y Video. «Crear un proyecto» con todo junto. Documentación de diseño |
| 1.5.1 | 15/12 | 109 frases que quedaban sin traducir, arrastrar en Linux, APK de versión final, arreglos de arrastre en Windows |
| 1.5.2 | 16/12 | Android: funciones de IA, exportar con el codificador del teléfono, H.265, selector con miniaturas, zoom con dos dedos |
| 1.5.3 | 18/12 | Efectos sobre un tramo y zoom de onda en audio. Selector de archivos propio de Moviola. «Abiertos hace poco» con miniaturas. Android: modelos de IA y letras |
| 1.5.4 | 18/12 | Arreglos de la auditoría: selector de archivos en Windows y Linux, OneDrive «solo en la nube», montajes de red en Linux |
| 1.5.5 | 19/12 | Flechas ↑ y ↓ para saltar de corte en corte. Arreglos en Linux (nubes montadas) y en el teléfono. Proyectos de referencia para las pruebas |
| 1.5.6 | 20/12 | Descarga de YouTube con títulos con símbolos |
| 1.6.0 | 22/12 | Claves (keyframes) con curvas. «Vista previa» corta (tecla P). Reverberación, «Disco de vinilo» y «Radio AM» |
| 1.7.0 | 24/12 | Cortar al compás de la música («Ritmo»). Animaciones Lottie (stickers y carteles que se mueven). Idioma en la pantalla de inicio. Selección múltiple en Android |
| 2.0.0 | 24/12 | **Un video encima de otro**: hasta tres pistas de video (dos en el teléfono), con recuadro, posición, claves y fondo verde. Ajustes de pantalla baja |
| 2.1.0 | 25/12 | «Borrar y dejar negro». Pasar clips entre pistas. Transiciones entre pistas. «Buscar actualizaciones» (apagado por defecto). Seis correcciones de errores de larga data (memoria al repetir un clip, música cortada al final, color en fundidos, y otras) |

Detalle completo, con fechas y archivos, en `editor-video/CHANGELOG.md` (800 líneas).

### Lo que existe hoy

- **Plataformas:** Windows 10/11 (instalador `.zip`), Linux (`.deb`) y Android 7 o más nuevo (APK, 64 bits).
- **Idiomas:** diez en la interfaz y el instalador de Windows: castellano rioplatense, castellano neutro, inglés, portugués, francés, alemán, italiano, chino, japonés y ruso. El manual está solo en castellano.
- **Edición:** cortes cuadro por cuadro, deshacer, edición borrando palabras de la transcripción, silencios, subtítulos automáticos con whisper (y traducción sin internet), música que baja cuando alguien habla, sincronizar audio, ritmo, claves con curvas, Lottie, hasta tres pistas de video.
- **IA local:** limpiar la voz, separar voz y música, tapar caras u objetos, quitar el fondo, agrandar, cámara lenta suave.
- **Fotos y audio:** editor de fotos con capas, quitar fondo, borrar objetos, RAW y HEIC. Edición de audio con onda grande y efectos por tramo.
- **Exportar:** vertical, horizontal, cuadrado, liviano, solo audio o sin recodificar; GPU de NVIDIA, AMD, Intel y otras; vista previa corta; lotes con presets.
- **Archivos de lanzamiento 2.1.0:** `Moviola-2.1.0-instalador.zip`, `moviola_2.1.0_amd64.deb`, `Moviola-2.1.0-android.apk` y `Manual-de-Moviola-2.1.0.pdf`, con sumas SHA-256 en las notas. Comprobé en la API de GitHub que los cuatro están.

### Hitos de trabajo interno

- 05/12: partir `app.py` en el paquete `api/`, trabajos en segundo plano, respuestas parciales. 75 de 75 pruebas en verde.
- 05/12: sistema de traducción propio (`web/i18n.js`, claves en castellano, 1492 frases) y instalador multilingüe.
- 05/12 a 09/12: auditoría de Linux (letras, ventana GTK, hijos de procesos, dependencias fijadas con hash).
- 10/12: Android etapa 2, con FFmpeg propio armado en GitHub Actions y probado en emuladores con Android 10 y 14.
- 18/12 a 25/12: revisiones de cada versión por un auditor externo, con correcciones aplicadas por Claude.
- 24/12 y 25/12: se retiraron de GitHub los instaladores de Windows de 10 versiones porque traían rutas de la computadora donde se armaron. Quedan los de 1.1.0, 1.2.0 a 1.2.3, 1.6.0 y 2.0.0 (más el de 2.1.0, armado sin rutas).

## 3. La web (moviola.ar)

Sitio estático de HTML, CSS y JS simples, en castellano y en inglés. Se publicó el 15/12/2026 y se actualiza con cada versión: el 25/12/2026 quedó en la 2.1.0. Tiene la portada («Editá fácil»), los tres modos (Fotos, Audio y Video), las descargas de cada sistema (los botones toman siempre el último lanzamiento de GitHub), las novedades de cada versión, la lista de componentes libres con su licencia, el formulario «Escribime» para opiniones y sugerencias, y el manual en PDF.
