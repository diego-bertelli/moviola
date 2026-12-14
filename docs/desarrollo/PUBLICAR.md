# Publicar una versión de Moviola

Una versión de Moviola son cuatro archivos armados desde un mismo commit, con su suma SHA-256, una etiqueta que apunta a ese commit y unas notas que dicen qué cambió. Este procedimiento junta pasos que hoy están repartidos entre [`../DESARROLLO.md`](../DESARROLLO.md), los programas `construir_*.py` y la costumbre. Es una propuesta: los pasos y los nombres de archivo salen del repositorio; el orden lo tiene que confirmar Diego.

## Qué se publica

| Archivo | Con qué se arma | Dónde queda |
| --- | --- | --- |
| Instalador de Windows (unos 300 MB) | `python construir_instalador.py` | `dist\Moviola-instalador.zip` |
| Paquete de Linux | `python construir_deb.py`, desde cualquier sistema | `dist/moviola_<versión>_amd64.deb` |
| Manual en PDF | `python construir_manual_pdf.py` | `dist/Manual-de-Moviola-<versión>.pdf` |
| APK de Android, en prueba | GitHub Actions | `Moviola-android-debug.apk`; se publica como `Moviola-<versión>-android-prueba.apk` |

La copia portátil (`python construir_portatil.py`) se arma para probar, no se publica aparte.

## Reglas que no se saltean

- La rama `main` no se toca hasta que Diego prueba la versión.
- La etiqueta apunta al commit del que salieron los instaladores. Si después se arregla algo, se arma todo de nuevo.
- Commits chicos y sin reescribir la historia.
- Todo lo que el instalador baja lleva versión fija y suma SHA-256.
- No se afloja la seguridad para llegar a una fecha.

## Paso a paso

### 1. Congelar

- [ ] Todo lo que entra en la versión está en `integracion`.
- [ ] La auditoría de la versión no tiene hallazgos graves abiertos.
- [ ] Las decisiones que quedaron para Diego están tomadas o pasadas a la versión siguiente.

### 2. Poner el número

- [ ] `api/base.py`: `VERSION = 'X.Y.Z'`. Tienen que ser tres números: Android calcula su código de versión con ellos.
- [ ] `docs/MANUAL.md`, línea 11: hoy dice «la que sigue a la 1.4.0».
- [ ] `CHANGELOG.md`: «Sin publicar» pasa a ser la versión, con su fecha. Queda una sección «Sin publicar» vacía arriba.
- [ ] `README.md` y la descripción del paquete `.deb`: que digan lo que la versión hace.

### 3. Revisar lo que se baja

- [ ] yt-dlp: la versión fija todavía baja videos. YouTube cambia seguido.
- [ ] Si cambió alguna biblioteca de Python en Linux: `python docs/desarrollo/fijar_bibliotecas_linux.py`.
- [ ] Ninguna descarga nueva apunta a una rama que se mueve.

### 4. Probar

- [ ] La suite completa en Windows, sobre el commit del paso 2.
- [ ] La suite en Linux: ninguna falla fuera de la lista conocida.
- [ ] Las 12 pruebas de Fotos.
- [ ] GitHub Actions en verde en ese commit.

El detalle está en [`PRUEBAS.md`](PRUEBAS.md).

### 5. Armar

- [ ] Los cuatro archivos, todos desde el mismo commit.
- [ ] La suma SHA-256 de cada uno, anotada.
- [ ] El `versiones.json` de cada paquete dice las versiones de Python, bibliotecas y FFmpeg que van adentro.

### 6. Probar lo armado

- [ ] Instalar el `.zip` en un Windows sin Moviola y hacer la prueba de humo.
- [ ] Instalar el `.deb` en un Linux sin Moviola y hacer la prueba de humo.
- [ ] Instalar encima de la versión anterior: los ajustes y los proyectos recientes siguen ahí.
- [ ] Abrir un proyecto `.moviola` guardado con la versión anterior.

### 7. Publicar

Solo cuando Diego lo dice.

- [ ] Fusionar `integracion` en `main`.
- [ ] Etiqueta `vX.Y.Z` en el commit del paso 5.
- [ ] Crear la versión en GitHub con los archivos.
- [ ] Notas de la versión: qué hay de nuevo, qué se arregló, la suma SHA-256 de cada archivo, y lo que tiene que saber quien actualiza.

### 8. Después

- [ ] Bajar cada archivo publicado y comprobar su suma.
- [ ] El enlace «última versión» del README lleva a la versión nueva.
- [ ] Lo que quedó pendiente, anotado para la versión siguiente.

## Para la 1.5 en particular

Esta sección se borra cuando sale la 1.5.

| Punto | Estado al 14 de diciembre de 2026 |
| --- | --- |
| Parche de la auditoría: cuadros de archivo en ocho idiomas y telemetría de ONNX Runtime en Linux | Aplicado, y la suite corrida en Windows. Falta abrir un video en la ventana real con la interfaz en inglés |
| `CHANGELOG.md` | Falta el modo Fotos, la interfaz única, el selector Fotos, Audio y Video, y «Crear un proyecto» con todo |
| `README.md` | No habla de fotos ni de Android. Su resumen en inglés dice que la interfaz está solo en castellano, y hay diez idiomas |
| Descripción del `.deb` | «Editor de video local, simple y libre» |
| Notas de la versión | Decirle a quien usa Linux que la 1.4.0 dejó un identificador en `~/.cache/Microsoft/DeveloperTools/.onnxruntime/`, y que se puede borrar |
| APK | Se publica con la 1.5. Es de depuración: que las notas lo digan |
