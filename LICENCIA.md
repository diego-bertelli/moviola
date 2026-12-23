# Licencia de Moviola

**Moviola** es software libre, licenciado bajo la **GNU General Public License, versión 3 o posterior**
(identificador SPDX: `GPL-3.0-or-later`).

> Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)

El texto completo y legalmente válido de la licencia está en el archivo [`LICENSE`](LICENSE), en inglés. Es el
texto oficial de la Free Software Foundation; **las traducciones no oficiales no tienen valor legal**, así que este
documento es una explicación en castellano, no un reemplazo. Cada archivo de código lleva al principio una línea
`SPDX-License-Identifier: GPL-3.0-or-later` y el aviso de copyright.

## Resumen en lenguaje común

- Podés **usarlo** para lo que quieras, en tu casa o en tu trabajo, sin pedir permiso y sin pagar.
- Podés **copiarlo y compartirlo** con quien quieras, gratis o cobrando por la copia o el servicio.
- Podés **estudiarlo y modificarlo**: el código fuente viene con el programa (son archivos de texto: `app.py`,
  `api\`, `motor\`, `web\`, `aerografo\`).
- Si lo **repartís** (con cambios o sin ellos), tenés que repartirlo **bajo esta misma licencia**, conservar los avisos de
  copyright, incluir la carpeta `licencias\` y el archivo `LICENSE`, y poner el código fuente a disposición de quien lo reciba
  (ver "Si lo compartís").
- Si lo **modificás y lo repartís**, tenés que marcar claramente que lo cambiaste y qué cambiaste.
- **No tiene garantía de ningún tipo** (ver más abajo).

## Autores

| Autor | Aporte |
|---|---|
| **Diego Bertelli** | Autor humano del proyecto: concibió el producto, definió qué hace y cómo se ve, tomó las decisiones y dirigió el trabajo. |
| **Claude** (Anthropic) | Escribió la mayor parte del código y la documentación, y lo probó, bajo la dirección de Diego. Trabajaron en él varios modelos de Claude. |

### Aclaración sobre la autoría (importante)

La ley de derecho de autor **no está resuelta** para obras hechas con inteligencia artificial, y varía según el país:

- En varios países (por ejemplo Estados Unidos, según su Oficina de Derecho de Autor) **solo una persona humana puede ser
  titular** de derechos de autor. En la Argentina, la ley 11.723 también atribuye la autoría a personas, y no hay
  jurisprudencia firme sobre obras hechas con IA.
- Por eso, **a efectos legales, quien otorga esta licencia es Diego Bertelli**, como persona responsable del proyecto.
  La mención de Claude como autor es un **reconocimiento de quién hizo el trabajo**, y se mantiene en los avisos de
  copyright por pedido expreso de Diego, pero no se puede asegurar que cree por sí sola un derecho de autor a favor de Claude
  ni de Anthropic.
- Las condiciones de uso de Anthropic vigentes al momento de escribir esto dicen, en general, que quien usa el servicio
  conserva los derechos sobre lo que genera. **Conviene verificarlas** y, si el proyecto se va a usar comercialmente o a
  publicar a gran escala, **consultar a una persona abogada** especializada en propiedad intelectual.

## Qué cubre esta licencia y qué no

**Cubre** el código y los documentos propios: los programas de la raíz (`app.py`, `moviola.py`, `traducciones.py`, los
`construir_*.py`), `api\`, `motor\`, `web\`, `aerografo\` (el modo Fotos), `android\`, `linux\`, `instalador\`, `pruebas\`,
los archivos `.md` y los `.bat`. **También el logo y las demás imágenes propias** (la carpeta `logo\`, las de la marca en
`web\` y las capturas de `docs\`), y todo lo que Diego Bertelli aporte al proyecto, sea original o derivado de software
libre: va con la misma licencia, `GPL-3.0-or-later`. Esto no alcanza al nombre (ver abajo).

**No cubre:**

- **El nombre "Moviola".** La GPL no concede derechos sobre nombres ni marcas (la GPLv3, sección 7, lo permite expresamente).
  "Moviola" es además el nombre histórico de las mesas de montaje de cine y consta como marca de EE. UU. en otro rubro
  (ver [`docs/desarrollo/DECISIONES.md`](docs/desarrollo/DECISIONES.md)). Para compartirlo gratis o usarlo en una organización no suele haber problema; antes de **vender**
  el programa o publicarlo comercialmente con ese nombre conviene una **búsqueda formal de marcas** (INPI, USPTO).
  Quien haga una versión modificada puede tener que cambiarle el nombre.
- **Tus videos y audios, ni los archivos que exportes.** El programa **nunca modifica los originales** y lo que exportás es
  tuyo: la GPL no impone nada sobre los archivos creados con un programa.
- **Los componentes de terceros** que vienen en la versión portátil: cada uno conserva su propia licencia (ver abajo).

## Por qué GPL y no otra

El paquete portátil incluye **FFmpeg compilado con codecs GPL** (la compilación "full" de gyan.dev, con
`--enable-gpl --enable-version3`, que incluye x264 y x265), y PyAV trae esas mismas bibliotecas en `av.libs`. Quien reparte
un conjunto que **enlaza o incluye** código GPL tiene que repartirlo bajo una licencia compatible con la GPL. La
**GPL versión 3 o posterior** es la opción coherente: es compatible con FFmpeg (GPLv3) y con todas las bibliotecas
permisivas que se usan (BSD, MIT, PSF, MIT-CMU). Una licencia permisiva (MIT, BSD) para el código propio sería posible,
pero el conjunto repartido igual quedaría sujeto a la GPL.

> "o posterior" significa que quien reciba el programa puede elegir aplicar la versión 3 o cualquier versión más nueva de la GPL
> que publique la Free Software Foundation.

## Componentes de terceros que vienen en la versión portátil

| Componente | Para qué se usa | Licencia |
|---|---|---|
| FFmpeg 9.0.2 (`bin\ffmpeg.exe`, `bin\ffprobe.exe`), compilación "full" de gyan.dev | proxy de reproducción, miniaturas, espectro, exportación | GPL v3 (incluye x264 y x265, GPL) |
| PyAV (`av`) 19.0.2 y las bibliotecas de `av.libs` | leer cuadros y tiempos de los videos | BSD-3-Clause (PyAV); libx264 y libx265 GPL; libvpx, libopus, libwebp, dav1d, SVT-AV1 BSD |
| Python 3.13 | el intérprete | PSF License |
| pywebview 6.2.1 | la ventana | BSD-3-Clause |
| Pillow 13.0.0 (en Linux, 12.3.0; en Android, 11.0.0) | imágenes | MIT-CMU (HPND) |
| NumPy 2.5.5 | cuentas con imágenes y audio | BSD-3-Clause |
| ONNX Runtime (`onnxruntime-directml`) 1.24.3 | correr los modelos de inteligencia artificial | MIT |
| CTranslate2 4.9.1 y SentencePiece 0.2.3 | traducir subtítulos | MIT y Apache-2.0 |
| pillow-heif 1.9.0 (en Linux, 1.8.1), con libheif, libde265 y x265 | abrir fotos HEIC | BSD-3-Clause (pillow-heif); LGPLv3 (libheif, libde265); GPL (x265) |
| rawpy 0.28.0, con LibRaw | abrir fotos RAW | MIT (rawpy); LGPL-2.1 o CDDL (LibRaw) |
| pythonnet, clr_loader | puente con WebView2 | MIT |
| cffi, pycparser, bottle, proxy_tools, typing_extensions | dependencias de la ventana | MIT-0, BSD, MIT, MIT, PSF-2.0 |
| flatbuffers, protobuf, sympy, mpmath, packaging | dependencias de ONNX Runtime | Apache-2.0, BSD-3-Clause, BSD, BSD, Apache-2.0 o BSD |

Los textos de cada licencia están en la carpeta `licencias\`. WebView2 (Microsoft Edge) **no se incluye**: lo trae
Windows 11 o se instala aparte, con su propia licencia de Microsoft.

### Lo que va dentro del programa, en todas las versiones

| Componente | Para qué se usa | Licencia |
|---|---|---|
| lottie-web 5.13.0 (`web/terceros/lottie_light_canvas.min.js`, la versión sin motor de expresiones) | dibujar las animaciones Lottie del efecto «Animación encima» | MIT |

Va sin cambios, tal como lo publicó su autor (se comprueba con SHA-256 en `pruebas/prueba_animacion.py`), y con el texto de
su licencia al lado: `web/terceros/LICENCIA-lottie-web.txt`. Como está en la carpeta de la página, viaja en la versión de
Windows, en el paquete `.deb` y en el APK.

### El APK de Android

El APK no trae FFmpeg ya compilado por otro: lo arma `android/ffmpeg/construir.sh` con el código de cada proyecto, por el
commit que el guion tiene escrito (`VERSIONES.txt`, en la corrida que armó el APK, dice cuáles entraron). Va con
`--enable-gpl --enable-version3`, así que el conjunto es GPL v3, como en la computadora:

| Componente | Licencia |
|---|---|
| FFmpeg | GPL v3 (por cómo se configura) |
| x264, x265, vid.stab, Rubber Band | GPL v2 o posterior |
| LAME, FriBidi | LGPL |
| FreeType | FTL (o GPL v2) |
| HarfBuzz, libass | MIT («Old MIT»), ISC |
| zimg | WTFPL |
| dav1d | BSD de 2 cláusulas |
| Opus, Ogg, Vorbis, libvpx | BSD de 3 cláusulas |
| SVT-AV1 | BSD de 3 cláusulas «Clear», con la licencia de patentes de la Alliance for Open Media |

Además trae ONNX Runtime para Android (MIT), whisper.cpp (MIT), QuickJS (MIT), DeepFilterNet si esa versión lo trae (MIT o
Apache-2.0, con las bibliotecas de Rust de su `Cargo.lock`: todas MIT, Apache-2.0, BSD, Zlib, Unlicense o CC0), Python con Pillow y NumPy (las licencias de la tabla de arriba) y yt-dlp
(Unlicense). Y las letras para los títulos y subtítulos: Liberation 2.1.5, Noto Sans, Gelasio, Anton y Oswald (SIL Open Font
License 1.1) y DejaVu 2.37 (su licencia libre, la de Bitstream Vera), cada una con su licencia al lado, en la carpeta de letras de
la app. El código fuente de cada uno es el del commit o del archivo que nombra su guion en `android/`.

## Los modelos de inteligencia artificial (los pesos)

Una cosa es la licencia del programa que corre un modelo y otra la de sus **pesos**, el archivo grande que se baja. Moviola no
guarda ningún modelo en el repositorio. Cada uno se baja de su sitio, con permiso de quien usa el programa, de una revisión fija y
verificado por su SHA-256. La única excepción es el APK, que trae adentro el modelo de transcripción `base`.

La columna «Qué dice la fuente» es lo que se leyó el 19 de diciembre de 2026 en la ficha pública de cada uno (U²-Net, Real-ESRGAN
y RIFE se volvieron a leer el 20, esta vez en el repositorio de sus autores). Lo que ahí no figura no se afirma: se marca como
**no confirmado** o **sin declaración propia** en lugar de suponerlo.

| Modelo | Para qué | Licencia declarada | Qué dice la fuente | Condición o duda |
|---|---|---|---|---|
| Whisper en formato ggml (`small`, `large-v3-turbo-q5_0`; el APK trae `base`), de whisper.cpp | transcribir y subtitular | MIT | La ficha lo marca MIT y dice que son los modelos de OpenAI convertidos | La ficha no repite la licencia de los pesos originales de OpenAI (su repositorio los publica bajo MIT; no se volvió a leer hoy) |
| YuNet 2023mar, de OpenCV Zoo | encontrar caras | MIT | «Todos los archivos de esta carpeta» son MIT, y ahí está el `.onnx` | No nombra «pesos» ni dice la licencia de su origen (libfacedetection) |
| RobustVideoMatting MobileNetV3 | quitar el fondo de un video | GPL-3.0 | El repositorio es GPL-3.0 (código) | **Los pesos no tienen licencia propia declarada**: se tratan como GPL-3.0, compatible con la de Moviola. No se dice nada de los datos de entrenamiento |
| SAM 2.1 Hiera-Tiny (Meta), pasado a ONNX y cuantizado por un tercero | seguir un objeto | Apache-2.0 | La ficha de la conversión marca Apache-2.0, sin el texto | La ficha no repite la licencia del modelo original de Meta (Apache-2.0 según su repositorio, no releído hoy). El conjunto de entrenamiento exige registrarse para bajarlo, pero eso es de los datos, no de los pesos |
| HT-Demucs (Meta), pasado a ONNX por un tercero | separar voz y música | MIT | «Este repositorio es MIT, igual que HT-Demucs» | Habla del repositorio, no dice «pesos» explícitamente |
| U²-Net, empaquetado por rembg | quitar el fondo de una foto | Apache-2.0 (la del repositorio de sus autores) | El [repositorio de U²-Net](https://github.com/xuebinqin/U-2-Net) es Apache-2.0 y es ahí donde los autores publican los pesos (`u2net.pth`). [rembg](https://github.com/danielgatis/rembg) es MIT, dice que cada modelo tiene su propia licencia y manda a la fuente | La página no trae una frase aparte para los pesos ni habla de uso comercial: **sin declaración propia**, se tratan como Apache-2.0. Tampoco dice con qué imágenes se entrenó el modelo general (terceros citan DUTS-TR, por el artículo). Se baja aparte y pregunta |
| LaMa (Samsung AI Center), pasado a ONNX por Carve | borrar un objeto de una foto | Apache-2.0 | La ficha marca Apache-2.0, sin el texto | Se entrenó con Places365, cuyas condiciones de descarga son de investigación y educación. Por eso se baja aparte y pregunta. No se leyó la licencia del original |
| DeepFilterNet | limpiar la voz | MIT o Apache-2.0, a elección | «Todo el código y los pesos de este repositorio» tienen esa doble licencia | No dice nada de los datos de entrenamiento |
| Real-ESRGAN (versión de programa con Vulkan) | agrandar la imagen | BSD-3-Clause (la del repositorio de sus autores); el programa es MIT | El [repositorio de Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) es BSD-3-Clause y publica los modelos en sus entregas; el [programa con Vulkan](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan) es MIT | Ninguna de las dos páginas dice bajo qué licencia están los pesos ni habla de uso comercial: **sin declaración propia**, se tratan como BSD-3-Clause. Del entrenamiento solo dice que fue «con datos sintéticos» |
| RIFE (versión de programa con Vulkan), modelo `rife-v4.6` | cámara lenta | MIT | El [programa](https://github.com/nihui/rife-ncnn-vulkan) es MIT y trae los modelos. El proyecto original, [Practical-RIFE](https://github.com/hzwer/Practical-RIFE), es MIT y dice que los modelos entrenados que enlaza están «bajo la misma licencia MIT que el proyecto» | Confirmado para los modelos del proyecto original. La lista que hoy muestra esa página no nombra el 4.6 uno por uno, y el programa no dice de dónde sacó cada archivo. No dice nada de los datos de entrenamiento |
| Modelo español → inglés de Argos Translate, derivado de OPUS-MT | traducir subtítulos | CC-BY 4.0 | Según la nota del instalador | Pide **atribución**: queda hecha acá (OPUS-MT y Argos Translate). «Acerca de» solo nombra la función, no a los autores del modelo |

«Sin declaración propia» quiere decir que los autores publican los pesos en un repositorio con licencia libre, pero no escribieron
una frase que diga «los pesos también»: es lo habitual, y la lectura corriente es que llevan la licencia del repositorio, pero no es
lo mismo que tenerlo por escrito. Así están los pesos de U²-Net y de Real-ESRGAN; los de RIFE sí lo tienen por escrito. Lo que
sigue **sin confirmar** (la licencia de origen de Whisper, SAM 2.1 y LaMa) es una tarea abierta: se confirma leyendo el repositorio
de cada autor y se actualiza esta tabla. Mientras tanto, ninguno de esos
modelos viaja dentro del instalador (el `.zip` solo trae datos de prueba de las bibliotecas) ni del paquete portátil, y quien
los baja lo hace sabiendo lo que dice esta tabla.

## Si lo compartís

1. **Conservá** `LICENSE` (`LICENSE.txt` en el programa armado), este archivo, `AUTHORS` (`AUTHORS.txt`) y la carpeta `licencias\`.
2. **Código fuente de Moviola:** ya está en el paquete (`app.py`, `api\`, `motor\`, `web\`, `aerografo\`), como texto legible, y completo en
   <https://github.com/diego-bertelli/moviola>.
   Si repartís una versión modificada, ponela a disposición de quien la reciba bajo la misma licencia.
3. **Código fuente de los componentes GPL incluidos** (oferta escrita, GPLv3 sección 6): quien reciba este paquete puede
   obtener el código fuente correspondiente de FFmpeg 9.0.2, x264 y x265 en los sitios del proyecto de cada uno
   (<https://ffmpeg.org/download.html>, <https://www.gyan.dev/ffmpeg/builds/>, <https://www.videolan.org/developers/x264.html>,
   <https://www.x265.org/>; la compilación de las bibliotecas de PyAV: <https://github.com/PyAV-Org/pyav-ffmpeg>). El número
   de versión se ve con `bin\ffmpeg.exe -version`. Quien reparta el paquete debe mantener esta oferta durante al menos tres
   años. *(Estos enlaces apuntan a los sitios de cada proyecto; conviene comprobar que sigan vigentes cuando se reparta.)*
4. **No agregues restricciones** adicionales a lo que recibe la otra persona (por ejemplo, prohibirle compartirlo).

## Patentes

La GPLv3 (sección 11) hace que quienes contribuyen al programa den licencia sobre **sus propias** patentes. No cubre patentes
de **terceros**: los formatos H.264, H.265 (HEVC) y AAC están patentados en algunos países. Para uso personal o interno no
suele haber consecuencias; **repartir o vender un producto** que codifique esos formatos puede requerir licencias de los
consorcios de patentes. Es un tema para una persona abogada, no se resuelve con este documento.

## Sin garantía

Como dice la GPL (secciones 15 y 16), el programa se ofrece **"tal cual", sin garantía de ningún tipo**, ni de que sirva
para un fin particular. En la práctica: se probó mucho (hay pruebas automáticas) pero **no se verificó a oído** el audio ni con
una GPU real, y no hay garantía de que un archivo exportado sea idóneo para una entrega profesional. **Revisá siempre lo que
exportás** y guardá copias de lo importante. Quien creó el programa no responde por pérdidas de datos ni de trabajo.

## Contribuciones

Quien aporte código, documentación o cambios a este proyecto acepta que su aporte se licencie bajo
**GPL-3.0-or-later**, igual que el resto.

## Cómo se aplica a los archivos

Cada archivo de código empieza con:

```
Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
SPDX-License-Identifier: GPL-3.0-or-later
```

Esto sigue la recomendación de la FSF ("How to Apply These Terms to Your New Programs", al final de `LICENSE`) y la
especificación REUSE.
