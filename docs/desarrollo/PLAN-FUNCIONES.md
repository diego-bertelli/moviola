# Plan de funciones nuevas (fases 12 a 20)

Escrito el 2026-12-02 a pedido de Diego. Hay que mirar otros programas libres de edición de video y sumar lo que le falta a Moviola.
Se trabaja **de a una fase**: se codifica, se prueba, Diego la prueba, y recién después se pasa a la siguiente.

**Criterios:**
- Todo corre en la computadora, sin servicios en internet.
- Las licencias tienen que ser compatibles con la GPL-3.0.
- La PC de Diego no pone el límite: las funciones pesadas son opcionales, Moviola revisa el equipo y avisa si no alcanza.
- Los programas y modelos de terceros no vienen dentro de Moviola. Se buscan ya instalados o los baja el instalador, que verifica el SHA-256 de cada descarga.
- Se prefieren motores que anden en cualquier placa de video (Vulkan, DirectML, ONNX) antes que los que piden CUDA.

| Fase | Qué se agrega | Viene de | Licencia | Esfuerzo |
|---|---|---|---|---|
| **12** | Sincronizar un audio grabado aparte con el de la cámara, por el sonido | syncstart / AVST / polysync (la idea) | numpy (BSD) | M |
| | Limpiar la voz con IA (efecto de audio) | DeepFilterNet 0.5.6 (`deep-filter.exe`) | MIT / Apache-2.0 | M |
| **13** | Exportar sin recodificar (copiar los tramos tal cual) | LosslessCut (la idea) | — | M |
| | Capítulos de YouTube a partir de las escenas o del texto | propia | — | S |
| | Medidores de imagen: forma de onda, vectorscopio, histograma | filtros de FFmpeg | LGPL/GPL | S/M |
| **14** | Mejorar la resolución | Real-ESRGAN ncnn Vulkan | programa MIT, modelos BSD-3 | M |
| | Cámara lenta con cuadros inventados | RIFE ncnn Vulkan | MIT | M |
| **15** | Detector de caras (ONNX Runtime) | YuNet, de OpenCV Zoo | MIT | M |
| | Difuminar caras automáticamente | deface (la idea) | MIT | M |
| | Pasar a vertical siguiendo a la persona | AutoFlip (la idea) | Apache | M |
| **16** | Quitar el fondo sin pantalla verde | RobustVideoMatting (ONNX) | GPL-3.0 | L |
| | Separar la voz de la música | Demucs | MIT | M |
| **17** | Traducir subtítulos sin conexión | Argos Translate | MIT (modelos: revisar uno por uno) | M |
| **18** | Animar parámetros con keyframes (posición, tamaño, opacidad, volumen) | Kdenlive / Shotcut (la idea) | — | L |
| **19** | Elegir con un clic un objeto cualquiera y seguirlo | SAM 2 | Apache-2.0 | L |
| **20** | Rehacer la interfaz con todo lo que se sumó (orden de las herramientas, panel lateral, espacios de trabajo) | propia | — | L |

## Estado

- **Fase 12: codificada y probada (2026-12-02).** Pasan las 53 pruebas, y DeepFilterNet se probó con el programa de verdad. El instalador lo baja con su SHA-256. **Cerrada por Diego el 2026-12-02.**
- **Fase 13: codificada y probada (2026-12-02).** Exportar sin recodificar, capítulos para YouTube y medidores de imagen. Pruebas nuevas:
  `prueba_sin_recodificar.py`, `prueba_capitulos.py`, `prueba_medidores.py` y `prueba_medidores_app.py`. **Probada y cerrada por Diego el 2026-12-03.**
- **Fase 14: codificada y probada (2026-12-03).** Mejorar la resolución (Real-ESRGAN) y cámara lenta con IA (RIFE). Programas
  bajados con permiso de Diego e instalados en esta PC. Pruebas nuevas: `prueba_ia_imagen.py` (con programas de mentira y, al final,
  con los de verdad) y `prueba_ia_imagen_app.py`. Diego la estaba probando y pidió seguir con la 15 (2026-12-03).
- **Fase 15: codificada y probada (2026-12-03).** Difuminar caras y seguir a la persona, con YuNet. ONNX Runtime y el modelo,
  bajados con permiso de Diego. Pruebas nuevas: `prueba_caras.py` (con un detector de mentira y, al final, con el de verdad) y
  `prueba_caras_app.py`. Falta que Diego la pruebe.
- **Fase 16: codificada y probada sin ventana (2026-12-04).** «Quitar el fondo (IA)» con RobustVideoMatting y «Separar voz y
  música (IA)» con HT-Demucs. Diego pidió seguir mientras probaba la 15, y que si se corta la sesión se siga al reanudar. Modelos
  bajados con permiso de Diego. Pruebas nuevas: `prueba_fondo.py` y `prueba_separar.py` (con modelos de mentira y, al final, con
  los de verdad en el procesador). Falta, cuando Diego termine de exportar: la batería entera, las pruebas con ventana, medir
  RVM con DirectML y que Diego la pruebe.
- **Fase 17: codificada y probada sin ventana (2026-12-04).** Traducir subtítulos sin conexión (Argos Translate, español ↔
  inglés). Modelos bajados con permiso de Diego. Falta, cuando Diego cierre Moviola: las pruebas con ventana y la batería entera.
- **Fase 18: codificada y probada sin ventana (2026-12-04).** Claves (keyframes) para el logo, el brillo/contraste/saturación y el
  volumen. Pasan `prueba_claves.py` y las de exportar, proyecto, guardado y fuzz; la interfaz se revisó en el navegador del panel.
  Falta, cuando Diego cierre Moviola: `prueba_claves_app.py` (con ventana) y la batería entera. Ver «Fase 18, en detalle».
- **Fase 19: codificada y probada sin ventana (2026-12-04).** Elegir un objeto con clics y seguirlo (SAM 2.1 Tiny, int8):
  «Difuminar un objeto» y «Pegar a un objeto» para el logo. Modelo bajado con permiso de Diego. Pasan `prueba_objetos.py` (con
  rastreador de mentira y con SAM 2 de verdad en el procesador) e `prueba_instalador.py`; la interfaz se revisó en el navegador
  del panel. Falta, cuando Diego cierre Moviola: una prueba con ventana, la batería entera y medir SAM 2 con DirectML. Ver
  «Fase 19, en detalle».
- **Fase 20: codificada y probada sin ventana (2026-12-04).** Interfaz reordenada: franja de herramientas sobre la línea de
  tiempo, panel con pestañas Clip / Efectos / Archivos, «Con un preset…» arriba y carriles de claves bajo el clip (operación
  nueva `clave_mover`). Pasan la batería sin ventana y `prueba_claves.py` con los casos nuevos; la interfaz se revisó en el
  navegador del panel a 1360×768, 1344, 1200 y 1024 px. `prueba_adaptable_app.py` se actualizó (orden nuevo y franja sin
  desplazarse). Falta, cuando Diego cierre Moviola: las pruebas con ventana y que Diego la pruebe. Ver DECISIONES.md.

- **Fase 21: codificada y probada sin ventana (2026-12-04).** Video con fotos: botón en la pantalla de inicio, diálogo con
  formato, duración, fondo, transición y zoom lento; una foto suelta se abre o se suma como un video. Prueba nueva
  `prueba_fotos.py` (motor, proyecto, API y exportación); la interfaz se revisó en el navegador del panel a 1360×768. Falta,
  cuando Diego cierre Moviola: una prueba con ventana y que Diego la pruebe. Ver DECISIONES.md.

## Fase 12, en detalle

**Sincronizar por el sonido.**
- Sirve para un audio de otra fuente (grabador, micrófono corbatero, celular) puesto en una pista extra (A2…). Moviola lo compara con el audio de la cámara (A1) y lo corre al lugar exacto.
- Método: correlación cruzada GCC-PHAT. Una pasada gruesa a 1 kHz sobre todo el audio y otra fina a 16 kHz alrededor del resultado, con un error menor a 1 ms.
- Si la grabación externa arrancó antes que la cámara, se le recorta el principio.
- Si no encuentra un parecido claro, avisa y no mueve nada.
- Después ofrece silenciar el audio de la cámara.
- Se puede deshacer.

**Limpiar la voz con IA.**
- Es un efecto de audio más, «Limpiar la voz (IA)», con un control de cuánto ruido sacar.
- Al exportar, cada clip con este efecto pasa por `deep-filter.exe`: es una preparación, como la de «estabilizar». El resto de la cadena de audio no cambia.
- Moviola no baja nada. Busca `deep-filter` en el PATH o en `%LOCALAPPDATA%\Programs\DeepFilterNet`. Lo baja el instalador, con SHA-256, igual que whisper.
- Si no está, el efecto se puede poner igual y avisa qué falta.

**Dependencia nueva:** numpy, que se suma al paquete portátil y al instalador.

## Fase 13, en detalle

**Exportar sin recodificar** (`motor/sin_recodificar.py`).
- Es un «Tipo de archivo» más. Copia los paquetes de cada tramo con `-c copy` y los pega con el concat de ffmpeg.
- Cada tramo empieza en el cuadro clave anterior al corte: lo que se agrega antes se avisa en el diálogo.
- Solo se puede con cortes: el análisis dice qué lo impide (efectos, velocidad, fundidos, transiciones, otras pistas, huecos, volumen, o
  archivos grabados distinto). Al terminar comprueba que la duración sea la esperada.

**Capítulos para YouTube** (`motor/capitulos.py`, en el diálogo de Escenas).
- Cortes: los cambios de escena o las pausas de 1 s o más de la transcripción. Se toma un corte si deja, antes y después, al menos el largo
  mínimo elegido (10 s a 10 min).
- Títulos: las primeras 7 palabras que se dicen en el capítulo, o «Parte N».
- Avisa si YouTube no los va a mostrar: el primero en 0:00, al menos 3, de 10 s o más.

**Medidores de imagen** (`motor/medidores.py`, panel «Medidores»).
- Forma de onda (en IRE), vectorscopio e histograma (RGB) con los filtros de ffmpeg `waveform`, `vectorscope` y `histogram`.
- Se mide el cuadro de la línea de tiempo CON los efectos: una copia del proyecto recortada a ese momento pasa por el mismo armado
  que la exportación (solo la imagen) y sale un PNG por la tubería. Tarda unos 0,2 s.
- «Estabilizar» se saltea al medir: necesita analizar todo el clip y no cambia el color.

## Fase 14, en detalle

**Cómo funciona** (`motor/ia_video.py`). Es una preparación de la exportación, como «Limpiar la voz»: el mismo tramo que la
entrada normal del clip se pasa a cuadros PNG, se procesa y se arma en un video aparte (H.264 calidad 10) en la carpeta de trabajo.
El grafo usa ese video en vez del original, con los mismos tiempos.
- Cámara lenta: RIFE hace k veces más cuadros en el mismo tiempo (k es lo que falta para no repetir ninguno, de 2 a 16). Después
  la velocidad y el armado de siempre se encargan del resto.
- Resolución: Real-ESRGAN agranda de a tandas de 48 cuadros, que entran al video apenas salen (un cuadro 4K en PNG pesa unos 20 MB).
  «Filmación» usa realesrgan-x4plus, que siempre agranda 4 veces: si se pidió 2 o 3, se achica después. «Animación» usa
  realesr-animevideov3, que agranda 2, 3 o 4 veces.
- Si están las dos, primero RIFE y después agrandar. Más de 8K no se arma.
- Si la placa de video falla, se repite con el procesador (`-g -1`) y se avisa al terminar.

**Programas** (versiones fijas, bajadas el 2026-12-03 con permiso de Diego):
- `realesrgan-ncnn-vulkan-20220424-windows.zip` (Real-ESRGAN v0.2.5.0), 45 MB, SHA-256 abc02804…412802d. Se guardan el programa,
  `vcomp140.dll` y `models/`.
- `rife-ncnn-vulkan-20221029-windows.zip`, 431 MB, SHA-256 d8e4d772…bbbea606. Se guardan el programa, `vcomp140.dll`, la licencia y
  solo el modelo `rife-v4.6`.

**Medido en la PC de Diego (RX 6500 XT)**, 2 s de video a 480p agrandado 2 veces: «Filmación» 167 s, «Animación» 7 s. Cámara lenta a
0,25× con RIFE: 3 s.

## Fase 15, en detalle

**El detector** (`motor/caras.py`). YuNet 2023mar (OpenCV Zoo, MIT), 230 KB, con ONNX Runtime 1.24.3 (`onnxruntime-directml`,
MIT). El modelo recibe una imagen fija de 640x640: cada cuadro se achica y se completa con negro. Con «Caras lejanas» además se
recorre en partes de 640 (hasta 12), para encontrar caras chicas en un video grande.
- Corre en el procesador. Con un modelo tan chico, pasar cada cuadro a la placa cuesta más que el cálculo: medido en la RX 6500 XT,
  10 ms por cuadro en el procesador y 23 ms con DirectML (1080p: 20 y 34 ms). `MOVIOLA_CARAS_GPU=1` lo manda a la placa. DirectML
  queda para la fase 16, con modelos pesados.
- Ningún detector encuentra todas las caras: se le escapan las de perfil, cabeza gacha o muy chicas. Se avisa en el efecto, y
  «Ver las caras en este cuadro» deja revisarlo antes de exportar.

**Cómo funciona.** Es una preparación de la exportación, como la IA de la fase 14: el tramo del clip sale de ffmpeg crudo por una
tubería, ya con los efectos que cambian el tamaño (rotar, recortar bordes, y la IA si está), se procesa en Python y vuelve a
ffmpeg (H.264 calidad 10). El grafo usa ese video y no repite esos efectos.
- Difuminar: caras en cada cuadro. Una cara perdida sigue tapada 0,4 s, moviéndose con la velocidad que traía. La mancha es un
  óvalo un 30 % más grande que la cara (se puede cambiar), difuminado, pixelado o negro.
- Seguir: una pasada rápida a 10 cuadros por segundo con la imagen chica dice dónde está la gente. El objetivo es el centro del
  grupo si entra en la ventana, y si no la cara más grande (o la que se venía siguiendo). Después: mediana de medio segundo, toma
  quieta si todo entra sin moverla, y si no zona muerta (15 % de la ventana) y suavizado de 1 s. Sin nadie a la vista, el punto de
  foco elegido.
- Medido con un video real de 640x360 (7 s): seguir 3,6 s, difuminar 3,2 s, las dos cosas 5,3 s.

**Modelo** (versión fija, bajada el 2026-12-03 con permiso de Diego): `face_detection_yunet_2023mar.onnx`, 232.589 bytes,
SHA-256 8f2383e4…52fa4, en %LOCALAPPDATA%\Programs\YuNet.

## Fase 16, en detalle

**Quitar el fondo** (`motor/fondo.py`, efecto `quitar_fondo_ia`). RobustVideoMatting MobileNetV3 (Peter Lin y otros, GPL-3.0),
un ONNX de 15 MB con ONNX Runtime. Es distinto de «Quitar fondo» por color (pantalla verde), que sigue igual.
- Es un modelo con memoria: cada cuadro usa lo aprendido en los anteriores, así el borde no tiembla. Por eso los cuadros de un
  clip pasan en orden y desde el principio, y la memoria se borra en cada clip. Mira la imagen achicada a 512 px y afina el borde
  a tamaño completo.
- Va en la misma pasada cuadro a cuadro que las caras (`motor/caras.py`): primero el fondo, después las caras y al final el
  recorte de «Seguir a la persona».
- Fondos: difuminar el propio fondo (cuánto, de 10 a 100), negro, blanco, gris, verde (para usarlo después en otro programa)
  o una imagen, que cubre el cuadro sin deformarse. Si la imagen cambia, se vuelve a preparar.
- «Ver cómo queda en este cuadro» muestra el cuadro de la línea roja con el fondo cambiado (pasa el mismo cuadro 4 veces para
  que el borde se asiente).
- Corre en el procesador; `MOVIOLA_FONDO_GPU=1` lo manda a la placa (DirectML). Medido en el procesador (4 hilos, con la PC
  libre): 18 ms por cuadro a 360p y 106 ms a 1080p. Falta medirlo con DirectML.

**Separar voz y música** (`motor/separar.py`, efecto `separar_voz`). HT-Demucs (Meta, MIT) pasado a ONNX por StemSplit (MIT),
con los pesos a media precisión: 166 MB.
- El modelo recibe tramos de 7,8 s estéreo a 44,1 kHz y devuelve batería, bajo, otros y voz; la «música» es la suma de las tres
  primeras. Tramos solapados un cuarto con fundido, y el audio llevado a media 0 y desvío 1 antes de entrar (como Demucs).
- Volumen de la voz y de la música, de 0 a 200 % cada uno: por defecto queda la voz sola; voz en 0 y música en 100 es karaoke.
- Es una preparación de la exportación, como «Limpiar la voz»: el tramo del clip sale de ffmpeg, se separa y queda en un .wav
  de 32 bits con coma. Si el clip tiene también «Limpiar la voz», primero se separa y después se limpia lo separado.
- Corre en el procesador: 3,5 s por tramo de 7,8 s (un poco menos de la mitad del tiempo real).

**Modelos** (versiones fijas, bajadas el 2026-12-04 con permiso de Diego; los pone el instalador, verificados):
- `rvm_mobilenetv3_fp32.onnx`, 14.975.696 bytes, SHA-256 88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828, de
  la release v1.0.0 de PeterL1n/RobustVideoMatting, en %LOCALAPPDATA%\Programs\RVM. La release no publica suma: la fijamos
  nosotros.
- `htdemucs_fp16weights.onnx`, 165.612.636 bytes, SHA-256 d05c269d0178d2a72ad484b10b11dd370193fc923201c3b27a99f848745db70a, de
  huggingface.co/StemSplitio/htdemucs-onnx (revisión d54ed9eb), en %LOCALAPPDATA%\Programs\Demucs. El README de Demucs dice MIT;
  no está confirmado que lo diga de los pesos en forma explícita.

**Instalador.** En el paso 6, junto al de caras: RVM sin preguntar (`-SinFondo`, `-Fondo carpeta`) y Demucs preguntando, por el
tamaño (`-SinDemucs`, `-Demucs carpeta`). El desinstalador pregunta si quitarlos.

## Fase 17, en detalle

**Motor** (`motor/traducir.py`). Modelos de Argos Translate (CTranslate2 + SentencePiece o BPE), usados directo con
`ctranslate2` 4.9.1 (MIT) y `sentencepiece` 0.2.3 (Apache-2.0); no se usa el paquete argostranslate, que arrastra PyTorch y stanza.
ctranslate2 pide PyYAML, pero solo para convertir modelos: se instaló con `--no-deps` y anda sin ella.
- Si no hay modelo directo, pasa por el inglés (español → inglés → francés).
- Las frases de los subtítulos se juntan en oraciones (hasta un signo de cierre, una pausa de más de 1 s o 8 frases), se traduce
  la oración y se reparte entre las frases en proporción a su largo: cada frase conserva sus tiempos. Si la traducción tiene menos
  palabras que frases, las que sobran se quitan y la anterior se estira hasta su final.
- El modelo español → inglés 1.9 es de OPUS-MT y no usa SentencePiece: usa la tokenización de Moses (signos aparte, entidades
  `&quot;`, guiones `@-@`) y BPE de subword-nmt (`bpe.model`, piezas con `@@`). Está escrito en Python dentro del motor.
- Se pone en el proyecto con `subtitulos_traducidos`, un solo paso del historial. Las frases traducidas pierden el karaoke (ya no
  coinciden con las palabras medidas), igual que al cambiar el texto a mano.
- Medido en el procesador: 5 frases en 0,6 s (con la carga del modelo); 100 frases en 3 s.

**Modelos** (bajados el 2026-12-04 con permiso de Diego, en %LOCALAPPDATA%\Programs\Argos, una carpeta por modelo, sin la carpeta
`stanza/` que Moviola no usa):
- `translate-es_en-1_9.argosmodel`, 285.208.831 bytes, SHA-256 c54df2b62fceaf54a3ce5d97db6bf56efd7940063329f6778f4212d2acb370d4.
  Derivado de OPUS-MT (Tiedemann y Thottingal), CC-BY 4.0, según su README.
- `translate-en_es-1_0.argosmodel`, 87.503.191 bytes, SHA-256 d698d0ef87ad70d5d184b7fa6965905bf4368f09a2bb9ffb165a79bac96af0c4.
  Entrenado con OpenSubtitles, ParaCrawl y UNPC de OPUS; el paquete no dice licencia (sin confirmar).
- Los dos vienen de https://argos-net.com/v1/; el índice de Argos no publica sumas: las fijamos nosotros.

**Paso actual:** listos el motor, la API de la app, la interfaz (bloque «Traducir» en el diálogo Subtítulos), «Acerca de»,
`moviola.py herramientas`, el paquete (`construir_portatil.py`: ctranslate2 y sentencepiece, sin PyYAML), el instalador
(`-SinTraducir`, `-Traducir carpeta`), el desinstalador, CHANGELOG y DECISIONES. Pasa `pruebas/prueba_traducir.py`. Falta correr
cuando Diego no esté usando Moviola: `pruebas/prueba_traducir_app.py` y `prueba_acerca_app.py` (con ventana) y la batería entera.

## Fase 18, en detalle

**Idea.** Un parámetro animable guarda, además de su valor fijo, una lista de claves `[t, valor]` (t en segundos desde el
comienzo del clip en la línea de tiempo). Entre claves se interpola en línea recta; antes de la primera y después de la última
queda el valor de la punta. Al exportar, las claves se vuelven expresiones de FFmpeg que dependen de `t`.

**Primero:** volumen del clip (`volume=eval=frame`) y, en «Superponer imagen», posición, tamaño y opacidad (overlay con x/y
por expresión, scale con `eval=frame`, opacidad con una expresión por cuadro).

**Motor (listo):** `motor/claves.py` (interpolación, validación y la expresión de FFmpeg en árbol). Las claves van en
**segundos de la fuente**: cortar, recortar, cambiar la velocidad o repetir el clip no las corre. Animables: en «Logo o imagen
encima» x, y (con la posición libre), tamaño y opacidad; en «Brillo, contraste y saturación» los tres; y el volumen de los clips
de audio. Proyecto: `clave_poner`, `clave_quitar`, `claves_borrar` (un paso de «Deshacer» cada una), `valor_animado`; `validar()`
las revisa. Exportar: overlay con x/y por expresión; tamaño con el logo repetido (`loop=0`) y `scale eval=frame`; opacidad con
`geq`; `eq ... eval=frame`; `volume=eval=frame`. Pasa `pruebas/prueba_claves.py` (mide el logo, el brillo y el volumen en la
salida, también con el clip recortado, al doble y al revés) y las operaciones de claves entraron en las secuencias al azar de
`prueba_proyecto.py`.

**Interfaz (lista):** `web/claves.js`: ◀ ◆ ▶, la cuenta de claves y «Sin claves» debajo de cada ajuste animable y del volumen;
con claves, el deslizador muestra el valor en la línea roja y al moverlo pone la clave de ahí; el visor (logo y filtro CSS) y la
vista previa del sonido siguen la animación; rombos en el clip de V1; soltar el logo con el lugar animado usa `claves_poner`
(x e y en un paso; el eje sin claves arranca con su valor fijo). «Sin recodificar» no acepta un volumen animado.

**Paso actual:** terminada sin ventana. Falta correr `pruebas/prueba_claves_app.py` y la batería entera cuando Diego no esté
usando Moviola, y que Diego la pruebe.

## Fase 19, en detalle

**Modelo.** SAM 2.1 Hiera-Tiny de Meta (Apache-2.0), en el ONNX de auiphc (`sam2.1-tiny-video-onnx`, Apache-2.0) cuantizado a
int8 (w8), revisión `9c0fe421b91085029b6fa896471b93c7336c8758`, en `%LOCALAPPDATA%\Programs\SAM2\sam2.1-tiny-w8`:

| Archivo | Bytes | SHA-256 |
|---|---|---|
| vision_encoder.onnx | 53.065.217 | 946b521f869e1db916d915a7dbb7dfd031149ab8b46ccf8b1898f5ee63744007 |
| mask_decoder.onnx | 4.775.969 | f52a359227f83e18046de798ca1b59d806d8c8c62e70c95966a1bf2e5e233bef |
| memory_attention.onnx | 14.659.629 | 1480d10d79d3cf87c7b26572ad1f93adf4f728494e63967eebdfad8467228420 |
| memory_encoder.onnx | 1.506.814 | 4a5356ffa889c0d90d57d008b3444f284ce266ec368a71eb7e9377b997c2360f |
| pointer_tpos.onnx | 18.917 | c1534704701e19df26ea1a75c838ed1f4ed3fe6d05990cadcd9ca56c9bc5a958 |
| constants.json | 9.922 | 172edc70e892aab0aef6caedf97b8e4091fbf6c5d26dac5fd9ea69d093d927d3 |

**Motor:** `motor/objetos.py`: `Rastreador` (la memoria de SAM 2: 7 bloques y 16 punteros), `seguir` (desde la marca para
adelante y después para atrás, de a trozos), `probar` (la máscara de los clics), `caja_en` (interpola la caja). Los cuadros se
leen con PyAV y se toma el más cercano a cada tiempo pedido. La pista es `[[s, x0, y0, x1, y1] | [s]]`, en segundos de la fuente
y fracciones del cuadro. Proyecto: `objeto_poner`, `objeto_nombre`, `objeto_quitar` (saca también los efectos que lo usan),
`objeto_pegar_logo`. Exportar: «Difuminar un objeto» va en la pasada cuadro por cuadro de `motor/caras.py`, con la caja llevada
a través de los efectos que giran o recortan (`efectos.caja_tras`).

**App e interfaz:** `objeto_probar`, `objeto_seguir_iniciar/estado/cancelar` (en segundo plano), `objeto_pegar_logo`.
`web/objetos.js`: el modo de marcar en el visor (clic y Mayús+clic, la máscara con borde blanco, la barra con la tasa, cuánto
va a tardar, «Seguirlo en todo el clip», el avance y «Cancelar»), la lista de objetos en la tarjeta del efecto y del logo, y la
mancha de vista previa (`backdrop-filter`).

**Medido:** en el disco de prueba, SAM 2 en el procesador acierta el centro a menos de 5 px en los cuadros analizados, a unos
3,7 s por cuadro.

**Paso actual:** terminada sin ventana. Falta una prueba con ventana (`prueba_objetos_app.py`, por escribir), la batería entera,
medir SAM 2 con DirectML (`MOVIOLA_SAM2_GPU=1`) cuando Diego no esté usando Moviola, y que Diego la pruebe.

## Fase 20, rehacer la interfaz (anotada el 2026-12-02)

Pedido de Diego al cerrar la fase 13: pensar cómo ordenar el menú y, al final de todo, rehacer la interfaz. Va última porque las fases 14
a 19 cambian lo que hay que acomodar (sobre todo los keyframes de la 18 y elegir objetos en el visor de la 19).

**Problemas vistos hasta ahora:**
- La barra mezcla las herramientas de edición que se usan a cada rato (Marcar, Cortar, Historial) con asistentes que se abren de vez en
  cuando y trabajan sobre todo el video (Silencios, Subtítulos, Editar por texto, Escenas, Medidores, Preset).
- Cuatro grupos tienen un solo botón (Limpiar, Imagen, Rápido, Audio): los rótulos ocupan lugar sin ordenar nada.
- «Agregar audio» está en la barra, pero «Agregar videos» y «Bajar de YouTube» están en el panel Medios.
- El panel lateral tiene 11 secciones abiertas una debajo de otra: hay que bajar mucho para llegar a todo, y los keyframes no van a entrar.

**Punto de partida para el orden:**
- Barra con 5 grupos: Marcar · Cortar · Historial · Lo que se dice (Silencios, Subtítulos, Texto) · Imagen (Escenas, Medidores, y después
  caras y objetos).
- «Con un preset…» al lado de «Exportar». Medios pasa a «Archivos», con Agregar videos, Agregar audio y Bajar de YouTube.
- Los efectos nuevos de las fases 14 a 16 (resolución, cámara lenta, quitar el fondo, separar voz y música) van en el panel lateral, como
  efectos del clip. Traducir subtítulos (fase 17) va dentro de Subtítulos.

**A pensar en la fase:**
- Espacios de trabajo (por ejemplo Editar, Color, Sonido, Texto, Exportar): la misma línea de tiempo con paneles distintos. Diseño
  propio, sin copiar el de otro programa.
- Un lugar para los keyframes (una línea por parámetro) y para las herramientas sobre el visor.
- Mantener los `id` y los atajos de teclado, o actualizar las pruebas con ventana a la vez.
- Repasar con la guía `frontend-design`, con la paleta violeta/coral y el logo ya aprobados.
