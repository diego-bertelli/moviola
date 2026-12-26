# Publicar una versión de Moviola

Una versión de Moviola son cuatro archivos armados desde un mismo commit, con su suma SHA-256, una etiqueta que apunta a ese commit y unas notas que dicen qué cambió. Este procedimiento junta pasos que hoy están repartidos entre [`../DESARROLLO.md`](../DESARROLLO.md), los programas `construir_*.py` y la costumbre. Es una propuesta: los pasos y los nombres de archivo salen del repositorio; el orden lo tiene que confirmar Diego.

## Qué se publica

| Archivo | Con qué se arma | Dónde queda |
| --- | --- | --- |
| Instalador de Windows (unos 300 MB) | `python construir_instalador.py` | `dist\Moviola-instalador.zip` |
| Paquete de Linux | `python construir_deb.py`, desde cualquier sistema | `dist/moviola_<versión>_amd64.deb` |
| Manual en PDF (castellano e inglés) | `python construir_manual_pdf.py` | `dist/Manual-de-Moviola-<versión>.pdf` y `dist/Moviola-Manual-<versión>-EN.pdf` |
| APK de Android | GitHub Actions | `Moviola-android.apk` (la variante `release`, sin `debuggable`); se publica como `Moviola-<versión>-android.apk`. El `Moviola-android-debug.apk` es solo para el emulador y no se publica |

La copia portátil (`python construir_portatil.py`) se arma para probar, no se publica aparte.

## Reglas que no se saltean

- La rama `main` no se toca hasta que Diego prueba la versión.
- La etiqueta apunta al commit del que salieron los instaladores. Si después se arregla algo, se arma todo de nuevo. **Si un instalador se rearma después de poner la etiqueta, va versión nueva** (con la 1.5.0 se rearmó el zip y no coincidió con la etiqueta).
- Commits chicos y sin reescribir la historia.
- Todo lo que el instalador baja lleva versión fija y suma SHA-256.
- No se afloja la seguridad para llegar a una fecha.
- **No se etiqueta sin la suite de Linux.** Windows no alcanza: hay defectos que solo se ven en Linux (con la 1.5.3 las rutas de red y los montajes los encontró la auditoría en Ubuntu, no la suite de Windows). La suite se corre en Linux sobre el commit que se va a etiquetar; si no hubo quién la corra, la versión espera.

## Paso a paso

### 1. Congelar

- [ ] Todo lo que entra en la versión está en `integracion`.
- [ ] La auditoría de la versión no tiene hallazgos graves abiertos.
- [ ] Las decisiones que quedaron para Diego están tomadas o pasadas a la versión siguiente.

### 2. Poner el número

- [ ] `api/base.py`: `VERSION = 'X.Y.Z'`. Tienen que ser tres números: Android calcula su código de versión con ellos.
- [ ] `docs/MANUAL.md`, línea 11: hoy dice «la que sigue a la 1.4.0».
- [ ] `docs/MANUAL.en.md`: que diga lo mismo que `docs/MANUAL.md`, con la versión nueva.
- [ ] `CHANGELOG.md`: «Sin publicar» pasa a ser la versión, con su fecha. Queda una sección «Sin publicar» vacía arriba.
- [ ] `README.md` y la descripción del paquete `.deb`: que digan lo que la versión hace.

### 3. Revisar lo que se baja

- [ ] yt-dlp: la versión fija todavía baja videos. YouTube cambia seguido.
- [ ] Si cambió alguna biblioteca de Python en Linux: `python docs/desarrollo/fijar_bibliotecas_linux.py`.
- [ ] Ninguna descarga nueva apunta a una rama que se mueve.

### 4. Probar

- [ ] La suite completa en Windows, sobre el commit del paso 2.
- [ ] **Obligatorio:** la suite completa en Linux (Ubuntu 24.04 o parecido), sobre **ese mismo commit**: `python -I pruebas/correr_todas.py` y, aparte, las de `aerografo/pruebas/`. Ninguna falla fuera de la lista de las que fallan siempre en Linux ([`PRUEBAS.md`](PRUEBAS.md), «Deuda de la propia suite»). Anotar el commit, el sistema, cuántas pasan y cuáles fallan. Sin ese registro no se pasa al paso 5.
- [ ] Las 12 pruebas de Fotos, en Windows y en Linux.
- [ ] GitHub Actions en verde en ese commit.
- [ ] Si se corrige algo después de la suite de Linux, esa suite se repite sobre el commit nuevo (la corrida vale para un solo commit).

El detalle está en [`PRUEBAS.md`](PRUEBAS.md).

### 5. Armar

- [ ] Los cuatro archivos, todos desde el mismo commit. El `.deb` lleva adentro la fecha de ese commit: armado dos veces en la misma computadora sale idéntico.
- [ ] La suma SHA-256 de cada uno, anotada.
- [ ] El `versiones.json` de cada paquete dice las versiones de Python, bibliotecas y FFmpeg que van adentro.

### 6. Probar lo armado

- [ ] Instalar el `.zip` en un Windows sin Moviola y hacer la prueba de humo.
- [ ] Instalar el `.deb` en un Linux sin Moviola y hacer la prueba de humo.
- [ ] Instalar encima de la versión anterior: los ajustes y los proyectos recientes siguen ahí.
- [ ] Abrir un proyecto `.moviola` guardado con la versión anterior.
- [ ] **Obligatorio: bajar un video de YouTube de verdad,** con la versión instalada (Windows, Linux y teléfono), cuyo título traiga una barra
  «|», un emoji o letras con acento. Tiene que terminar sin error y el archivo se tiene que abrir. La suite no lo cubre: usa un yt-dlp de
  mentira para no depender de internet, y no ve lo que cambian yt-dlp o YouTube (con la 1.5.5 la descarga fallaba con esos títulos y la
  suite pasaba). Anotar en las notas de la versión en qué sistemas se hizo y en cuáles no.

### 7. Publicar

Solo cuando Diego lo dice.

- [ ] Fusionar `integracion` en `main`.
- [ ] Etiqueta `vX.Y.Z` en el commit del paso 5.
- [ ] Crear la versión en GitHub con los archivos.
- [ ] Notas de la versión: qué hay de nuevo, qué se arregló, la suma SHA-256 de cada archivo, y lo que tiene que saber quien actualiza.

### 8. Después

- [ ] Bajar cada archivo publicado y comprobar su suma.
- [ ] Con el `.deb` publicado, parado en la etiqueta: `python construir_deb.py --comprobar moviola_<versión>_amd64.deb`. Tiene que decir que es el paquete que sale de ese código (compara cada archivo de adentro; no mira fechas ni compresión).
- [ ] El enlace «última versión» del README lleva a la versión nueva.
- [ ] Lo que quedó pendiente, anotado para la versión siguiente.
