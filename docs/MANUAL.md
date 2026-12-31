# Manual de Moviola

Moviola es un editor de video, audio y fotos que funciona **en tu computadora**: no necesita internet, no pide una cuenta y no sube
tus archivos a ningún lado. Sirve para cortar, ordenar clips, sumar música, poner subtítulos, un logo o un título, tapar caras,
limpiar la voz, retocar fotos y guardar el resultado en el formato que necesites: para redes, para WhatsApp, para YouTube o para
archivar.

Este manual está ordenado **por lo que querés hacer**. No hace falta saber nada de edición: cada palabra técnica se explica la
primera vez que aparece, y al final hay un [glosario](#palabras-raras-explicadas).

> **Versión:** 2.1.0 · **Licencia:** GNU GPL v3 o posterior (software libre) · **Código:** https://github.com/diego-bertelli/moviola

---

## Índice

**Empezar**

1. [Instalar Moviola](#1-instalar-moviola) (Windows y Linux)
2. [Tu primer video en cinco minutos](#2-tu-primer-video-en-cinco-minutos)
3. [Conocer la pantalla](#3-conocer-la-pantalla)

**Editar**

4. [Moverse por el video](#4-moverse-por-el-video)
5. [Cortar y ordenar](#5-cortar-y-ordenar)
6. [Sumar videos, fotos, música y voces](#6-sumar-videos-fotos-música-y-voces)
   - [Poner un video encima de otro](#poner-un-video-encima-de-otro)
7. [Sacar los silencios de una vez](#7-sacar-los-silencios-de-una-vez)
8. [Encontrar escenas y armar capítulos para YouTube](#8-encontrar-escenas-y-armar-capítulos-para-youtube)

**Lo que se dice**

9. [Poner subtítulos (y traducirlos)](#9-poner-subtítulos-y-traducirlos)
10. [Editar borrando palabras](#10-editar-borrando-palabras)

**Imagen y sonido**

11. [Corregir la luz y el color](#11-corregir-la-luz-y-el-color)
12. [Poner un logo o un título](#12-poner-un-logo-o-un-título)
13. [Hacer que un ajuste cambie con el tiempo](#13-hacer-que-un-ajuste-cambie-con-el-tiempo)
14. [Tapar caras u objetos, y cambiar el fondo](#14-tapar-caras-u-objetos-y-cambiar-el-fondo)
15. [Mejorar el sonido](#15-mejorar-el-sonido)
16. [Transiciones, velocidad y cámara lenta](#16-transiciones-velocidad-y-cámara-lenta)

**Solo audio y fotos**

17. [Editar un audio](#17-editar-un-audio)
18. [Editar una foto](#18-editar-una-foto)

**Terminar**

19. [Exportar: guardar el video terminado](#19-exportar-guardar-el-video-terminado)
20. [Hacer muchos videos de una vez](#20-hacer-muchos-videos-de-una-vez)
21. [Guardar el proyecto para seguir después](#21-guardar-el-proyecto-para-seguir-después)

**Más**

22. [Armar un video con fotos](#22-armar-un-video-con-fotos)
23. [Bajar un video de YouTube](#23-bajar-un-video-de-youtube)
24. [Que la placa de video haga el trabajo pesado](#24-que-la-placa-de-video-haga-el-trabajo-pesado)
25. [Moviola en el teléfono (Android)](#25-moviola-en-el-teléfono-android)
26. [Atajos de teclado](#26-atajos-de-teclado)
27. [Problemas frecuentes](#27-problemas-frecuentes)

[Palabras raras, explicadas](#palabras-raras-explicadas) · [Sobre Moviola](#sobre-moviola)

---

## 1. Instalar Moviola

### En Windows

Moviola funciona en **Windows 10 y 11** de 64 bits.

1. Entrá a la página de versiones: https://github.com/diego-bertelli/moviola/releases
2. Bajá `Moviola-<versión>-instalador.zip` (pesa unos 290 MB).
3. Descomprimilo (botón derecho → *Extraer todo…*).
4. Hacé doble clic en **`Instalar-Moviola.bat`**.

Se abre una ventana negra (la «consola») que cuenta lo que hace en ocho pasos. **No pide permisos de administrador**: se instala
solo para tu usuario. No hagas clic adentro de esa ventana mientras trabaja; si lo hacés, no pasa nada, pero es más prolijo
dejarla tranquila.

Además de Moviola, el instalador **pregunta** si querés bajar las herramientas que usan algunas funciones. Todas son libres y
gratis, y cualquiera se puede saltear y sumar después volviendo a correr el instalador:

| Herramienta | Para qué | Pesa |
|---|---|---|
| **whisper** y un modelo | Escuchar la voz y escribir los subtítulos | desde 148 MB (el recomendado, 574 MB) |
| **yt-dlp** y **Deno** | Bajar videos de YouTube | 23 MB y 41 MB |
| **DeepFilterNet** | Limpiar la voz | 27 MB |
| **IA para la imagen** | Mejorar la resolución y la cámara lenta con IA | 477 MB de descarga, unos 70 MB instalados |
| Caras, fondo, objetos | Tapar caras, quitar el fondo, seguir objetos | 230 KB, 15 MB y 74 MB |
| Separar voz y música | Dejar solo la voz o solo la música | 166 MB |
| Traducción | Traducir los subtítulos sin internet | 373 MB |
| **U²-Net** y **LaMa** | En el modo Fotos: sacar el fondo de objetos o animales, y borrar lo que sobra | 176 MB y 208 MB |

Todo lo que baja lo comprueba con una **suma de verificación** (una huella del archivo): si no coincide, no lo instala. Al terminar
quedan accesos en el menú Inicio y en el escritorio, y los proyectos de Moviola (`.moviola`) se abren con doble clic.

La primera vez, al final, el instalador prueba que Moviola arranque. Puede tardar un par de minutos porque el antivirus revisa los
archivos nuevos: es normal.

> Windows puede mostrar un aviso azul («Windows protegió su PC») porque el instalador no está firmado con un certificado pago. Si lo
> bajaste de la página oficial, tocá *Más información → Ejecutar de todas formas*.

### En Linux (Debian, Ubuntu, Linux Mint)

Hay un paquete `.deb` para Linux Mint 22, Ubuntu 24.04 y Debian 13 o más nuevos, de 64 bits.

1. Bajá `moviola_<versión>_amd64.deb` de la misma página de versiones.
2. Instalalo con doble clic, o desde una terminal (con internet, porque baja lo que necesita):

   ```
   sudo apt install ./moviola_<versión>_amd64.deb
   ```

Al instalarse baja **todo sin preguntar**: whisper, yt-dlp con Deno (para YouTube) y los modelos de IA, unos 2,3 GB en total, así que
conviene no instalarlo con datos limitados ni con poco espacio. Si algo no se bajó, `moviola-componentes --todo` (sin `sudo`) lo reintenta.

Moviola queda en el menú, y los proyectos `.moviola` se abren con doble clic. Las funciones con IA andan con el procesador.

> Moviola necesita **FFmpeg 6 o más nuevo**. Mint 22, Ubuntu 24.04 y Debian 13 ya lo traen; Linux Mint 21 y Debian 12
> traen uno más viejo, que no alcanza para exportar.

### Actualizar y desinstalar

**Actualizar:** se hace igual que instalar. La versión nueva reemplaza a la vieja y conserva tus ajustes.

**Saber si hay una versión nueva:** en **Acerca de**, el botón **Buscar actualizaciones** lo pregunta y, si la hay, **Ver la
descarga** abre la página. La primera vez, la pantalla de inicio también pregunta si querés que Moviola te avise sola: si aceptás,
lo mira al abrirse, como mucho una vez por día. Se prende y se apaga con **Avisarme cuando haya una versión nueva**, en «Acerca de».

Para saberlo, Moviola consulta a GitHub, donde se publican las versiones. No le manda nada tuyo; como cualquier sitio, GitHub ve
desde qué dirección de internet se lo consulta. No baja ni instala nada por su cuenta, y si no hay internet no pasa nada.

**Desinstalar en Windows:** desde *Configuración → Aplicaciones → Aplicaciones instaladas → Moviola*, o con
`Desinstalar-Moviola.bat` dentro de la carpeta del programa. Lo que se bajó aparte (whisper, los modelos) lo pregunta uno por uno.

**Desinstalar en Linux:** `sudo apt remove moviola`.

En los dos casos, **tus videos y proyectos no se tocan**.

---

## 2. Tu primer video en cinco minutos

Si nunca editaste, empezá por acá. Vas a sacarle el principio y el final a un video y guardarlo listo para mandar.

1. Abrí Moviola y tocá **Editar un video**. Elegí el archivo (o arrastralo a la ventana). Si Moviola no está en tu idioma, cambialo
   ahí mismo, arriba a la derecha.
2. Tocá **Espacio** para verlo. Cuando llegues a donde querés que empiece, pausá con **Espacio** otra vez.
3. Tocá **Dividir** (o la tecla **S**): el video queda partido en dos en ese punto.
4. Hacé clic en el pedazo de la izquierda (se marca en coral) y tocá **Borrar y juntar** (o **Supr**). El resto se corre solo al principio.
5. Repetí lo mismo con el final: llevá la línea roja hasta donde querés que termine, **Dividir**, elegí el pedazo de la derecha y
   **Borrar y juntar**.
6. Tocá **Exportar…** (arriba a la derecha), elegí la calidad **Liviana** si es para WhatsApp, y **Exportar**.
7. Al terminar, **Mostrar en la carpeta** te lleva al archivo nuevo.

Tu video original **no cambió**: Moviola siempre guarda el resultado en un archivo aparte. Si te equivocaste en cualquier paso,
**Ctrl + Z** lo deshace.

---

## 3. Conocer la pantalla

### La pantalla de inicio

![La pantalla de inicio de Moviola](manual/01-inicio.png)

Los botones están en tres columnas: a la izquierda los proyectos, al medio lo que querés editar y a la derecha lo que se arma desde
otra cosa.

| Botón | Para qué |
|---|---|
| **Crear un proyecto** | Elegís videos, fotos y audios juntos y Moviola arma el montaje con todo |
| **Abrir un proyecto** | Seguís con un trabajo guardado (archivo `.moviola`) |
| **Editar una foto** | Entrás al modo **Fotos** ([capítulo 18](#18-editar-una-foto)) |
| **Editar un audio** | Abrís un audio para cortarlo y limpiarlo ([capítulo 17](#17-editar-un-audio)) |
| **Editar un video** | Abrís un video y empezás a trabajar. También podés arrastrar el archivo a la ventana |
| **Procesar varios** | Le aplicás un preset a muchos videos de una vez ([capítulo 20](#20-hacer-muchos-videos-de-una-vez)) |
| **Video con fotos** | Armás un video con fotos ([capítulo 22](#22-armar-un-video-con-fotos)) |
| **Bajar de YouTube** | Bajás un video para editarlo ([capítulo 23](#23-bajar-un-video-de-youtube)) |

**Crear un proyecto:** en el cuadro elegí todo lo que va (con `Ctrl` o `Shift` se eligen varios). Los videos y las fotos quedan uno
detrás de otro en la pista de video, en el orden elegido; los audios, también seguidos, en una pista de audio. Si elegís solo audios,
es un proyecto de audio. Al final te ofrece guardarlo.

Abajo aparecen los últimos proyectos que abriste. Si Moviola se cerró de golpe (un corte de luz, por ejemplo) con cambios sin
guardar, acá te ofrece **Recuperarlo**.

Con un proyecto abierto, el botón **Inicio** de la barra de arriba vuelve a esta pantalla sin cerrar nada. **Volver al proyecto**
(o `Esc`) te deja donde estabas.

Moviola abre casi cualquier formato: MP4, MOV, MKV, AVI, WebM, MPG y muchos más; audios como MP3, WAV, FLAC u OGG; y fotos
(JPG, PNG, WebP y otras).

### El selector de archivos

![El selector de archivos de Moviola](manual/12-selector.png)

Cada vez que Moviola te pide un archivo (**Abrir…**, **Agregar videos…**, **Guardar como…**, la carpeta de la exportación) aparece
este selector, el mismo en Windows, Linux y el teléfono. Los videos, las fotos (también HEIC y las RAW de cámara) y los audios se
ven con su miniatura; un audio sin tapa muestra una nota y cuánto dura.

- **Dónde empieza.** Arriba están los botones de las carpetas de siempre (Escritorio, Documentos, Videos, Imágenes, Música,
  Descargas), los discos de la computadora y, si hay un proyecto abierto, su carpeta. Un pendrive que enchufes después aparece la
  próxima vez que abras el selector. Las unidades de red no se muestran (en Linux tampoco lo montado por la red, ni las nubes montadas: cifs, nfs, sshfs, rclone, s3fs, gcsfuse…; tampoco una carpeta de esas que esté adentro de una carpeta común).
- **Elegir.** Un clic marca el archivo y **Abrir** (o doble clic, o Enter) lo abre. Una carpeta se entra con un clic. Para sumar
  varios, tocá cada uno, o **Mayús + clic** para un tramo de la lista, o **Ctrl + A** para todos los de la carpeta.
- **La ruta.** El campo de arriba muestra dónde estás: podés escribir o pegar otra carpeta y apretar Enter.
- **Ordenar y ver.** El botón del orden pasa de *Más nuevos primero* a *Por nombre* y a *Más grandes primero*; el otro cambia entre
  cuadrícula con miniaturas y lista.
- **Teclado.** Las flechas, **Inicio** y **Fin** recorren la lista; **Retroceso** (o **Alt + ↑**) sube una carpeta; escribir las
  primeras letras de un nombre salta a ese archivo; **Esc** cancela.
- **Archivos que están solo en la nube.** Si usás OneDrive con «Archivos a petición», un archivo que nunca abriste en esta
  computadora no está en el disco: Windows lo baja entero apenas alguien lo lee. Por eso el selector no le saca la miniatura:
  muestra una nube y avisa «En la nube: se baja al abrirlo». Se elige y se abre igual; en ese momento se baja.
- **Soltar.** Si arrastrás un archivo sobre el selector, te lleva a su carpeta y lo deja marcado.
- **Si preferís el de Windows o Linux.** **Usar el selector del sistema…** sigue el mismo pedido con el cuadro del sistema, y en
  **Acerca de** podés dejarlo fijo.

Moviola solo muestra lo que es del usuario y no está oculto ni es del sistema, y no sale de esas carpetas.

### La pantalla de edición

![La pantalla de edición](manual/02-edicion.png)

| Zona | Para qué sirve |
|---|---|
| **Arriba** | El selector **Fotos · Audio · Video**, el nombre del archivo y sus datos, **Inicio**, **Abrir…**, **Guardar**, el control de **Aceleración** (CPU o GPU), **Con un preset…** y **Exportar…** |
| **El visor** | Lo que se ve en el cuadro actual, con los efectos, el logo y los subtítulos |
| **Debajo del visor** | El número de **cuadro** y el **tiempo**, y los botones para reproducir, avanzar y retroceder |
| **El panel de la derecha** | Tres pestañas: **Clip** (volumen, fundidos, velocidad y lo demás del clip elegido), **Efectos** (sus efectos y la transición) y **Archivos** (los videos y audios del proyecto, y los botones para sumar más). El número de cada pestaña dice cuántos efectos o archivos hay |
| **La franja de herramientas** | Justo arriba de la línea de tiempo, en cinco grupos: marcar un tramo, cortar, deshacer y rehacer, lo que se dice (silencios, subtítulos, editar por texto) e imagen (escenas, editar en Fotos, medidores). A la derecha, el imán y el zoom. En el teléfono quedan a la vista Dividir, Borrar, Deshacer y Rehacer, y el botón **Más** muestra las demás. |
| **La línea de tiempo** | El montaje. Cada pista es una fila: **V1** es el video, **A1** su sonido, y **A2**, **A3**… la música o las voces que sumes |

**El selector de arriba** marca lo que tenés abierto. Si tocás **Audio** con un video abierto (o **Video** con un audio), Moviola te
pide el archivo; antes, si hay cambios sin guardar, pregunta. Pasar a **Fotos** y volver no pierde nada.

En una pantalla chica algunas herramientas muestran solo el ícono; al pasar el mouse dicen qué hacen.

La **línea roja** que cruza la línea de tiempo es el **cursor**: marca el instante que muestra el visor. Casi todo lo que hacés pasa
«en el cursor».

En las pistas de audio se ve la **onda** del sonido: los picos altos son voz o ruido, las partes planas son silencio. Sirve para
encontrar dónde cortar sin escuchar todo.

> **Un video es una sucesión de fotos.** Cada foto se llama **cuadro** (o *frame*). Un video de «30 fps» muestra 30 cuadros por
> segundo. Moviola te deja ir cuadro por cuadro, así que podés cortar exactamente donde quieras.

---

## 4. Moverse por el video

- **Espacio**: reproducir o pausar.
- **← / →**: un cuadro atrás o adelante.
- **Shift + ← / →**: un segundo atrás o adelante.
- **Inicio / Fin**: ir al principio o al final.
- **J / K / L**: un segundo atrás, pausa, reproducir (como en los editores profesionales).
- **Un clic en la línea de tiempo** lleva el cursor ahí.
- **Ctrl + rueda del mouse** (o `+` / `−`) acerca o aleja la línea de tiempo; `0` (o **Ajustar**) vuelve a mostrar todo.

Algunos formatos (video de celulares nuevos en HEVC, archivos de cámaras profesionales) no se pueden reproducir directo en la
ventana. En ese caso Moviola prepara sola, en segundo plano, una **copia liviana** para mirar (se llama **proxy**) y muestra una
barra de avance. Mientras tanto podés recorrer el video cuadro por cuadro. El archivo exportado siempre sale del original, no de la
copia.

---

## 5. Cortar y ordenar

**Cortar en un punto:** llevá el cursor al lugar y tocá **Dividir** (o **S**). El clip queda partido en dos.

**Borrar un clip:** hacé clic en él (se marca en coral) y tocá **Borrar y juntar** (o **Supr**). El hueco se cierra solo: lo que sigue se
corre hacia la izquierda.

**Borrar un tramo:** marcá dónde empieza con **Entrada** (**I**) y dónde termina con **Salida** (**O**), y tocá **Borrar tramo y juntar**. Para
quedarte solo con ese tramo y tirar el resto, usá **Recortar**. **Sacar marcas** (o **Esc**) las quita.

**Sacar algo sin correr lo que sigue:** elegí el clip (o marcá el tramo) y tocá **Borrar y dejar negro** (o **Mayús + Supr**). Su lugar queda en
negro y todo lo demás sigue donde estaba, también la música y los videos de encima.

- El sonido de ese pedazo se va con la imagen. Si querés que siga, usá **En negro solo la imagen**, en la pestaña **Clip**.
- Ese negro se puede llenar: soltá ahí otro clip, o tirá del borde del clip de al lado. Nada se corre.
- Para cerrarlo, hacé clic en el tramo negro y tocá **Cerrar el hueco** (o **Supr**): lo que sigue se corre. Si ahí hay un video
  encima, o quedó sonando la voz, primero hay que correr o sacar eso.
- Con lo último de la película no queda negro: termina antes. Para terminar en negro, sumá una foto negra al final.

**Con el mouse:**

- **Arrastrá un clip** para ponerlo antes o después de otro. En la pestaña **Clip** también están **◀ Mover antes** y
  **Mover después ▶**. Qué hace la música o una voz lo elegís vos: ver
  [Al mover los clips](#al-mover-los-clips-qué-hace-cada-audio).
- **Tirá del borde** de un clip para acortarlo (o alargarlo, si el archivo original tiene más material).
- El **Imán** pega los bordes al cursor, a las marcas y a los otros cortes, para que no queden huecos de un cuadro. Mantené **Alt**
  mientras arrastrás para soltarlo un momento. **Esc** cancela el arrastre. Si le buscaste el ritmo a una música
  ([sección 6](#6-sumar-videos-fotos-música-y-voces)), también pega a cada pulso.

**Editar la imagen y el sonido por separado:** **Separar audio** (en la pestaña **Clip**) despega el sonido del video, para cortar
uno sin el otro. Sigue yendo con la imagen; si querés que quede quieto, elegí **Fijo en la película**.

**Si hay un video puesto encima** ([capítulo 6](#poner-un-video-encima-de-otro)): **Dividir** corta todo lo que cruza la línea
roja, también lo de arriba. Al borrar un clip o un tramo se va también lo que tenía encima, y al cambiar un clip de lugar, lo que
tiene encima viaja con él.

**Deshacer y rehacer:** **Ctrl + Z** y **Ctrl + Y**. Funciona con todo, incluso con los cortes en grupo.

---

## 6. Sumar videos, fotos, música y voces

Si ya sabés todo lo que va a llevar, **Crear un proyecto** lo arma de una sola vez desde la pantalla de inicio.

**Sumar videos o fotos:** en la pestaña **Archivos**, **Agregar videos o fotos…**, o arrastrá los archivos a ese panel. Cada foto
entra como un clip de unos segundos que podés alargar. Cada archivo aparece con sus botones **Al final** (lo pone al final del
montaje), **En el cursor** (lo mete donde está la línea roja) y **Poner encima** (lo pone sobre lo que ya hay, sin correr nada:
ver [Poner un video encima de otro](#poner-un-video-encima-de-otro)).

**Sumar música o una voz:** con **Agregar audio…**, en la misma pestaña. El audio va a una pista nueva (A2, A3…) desde el cursor, y
lo podés arrastrar adonde quieras.

### Al mover los clips: qué hace cada audio

Elegí el clip de la música, de una voz o de un sonido que separaste del video. En la pestaña **Clip**, sección **Al mover los clips**:

- **Va con el video:** acompaña a la imagen que tiene debajo. Si movés ese clip, el sonido va con él, y si cruza un corte que se separa, se
  corta ahí. Si esa parte queda en negro, sigue sonando. Es para una voz, un efecto o un micrófono aparte.
- **Fijo en la película:** no lo mueve ningún cambio de los clips. Es para la música de fondo. En la línea de tiempo lleva una **chinche**.

Un audio nuevo ya viene con una puesta: **fijo** si pasa por varios clips o acompaña a toda la película, y **con el video** si entra en uno
solo. La podés cambiar cuando quieras. **Borrar** un tramo es otra cosa: saca ese tiempo de toda la película, también de la música fija.

Si al mover un clip dos sonidos caen en el mismo momento, uno pasa a otra pista y suenan los dos.

**Volumen y fundidos:** se ajustan en la pestaña **Clip**. Un **fundido** es una entrada o salida gradual: el sonido sube o baja de a
poco, o la imagen aparece desde negro (o blanco). **Silenciar el audio** apaga una pista entera sin borrarla.

**Si la música dura más que el video**, el archivo exportado termina con la última imagen y la música se corta ahí. En la línea de
tiempo se ve entera, pero el tiempo total (al lado del tiempo actual) dice lo que va a durar el video. Para que no termine de golpe:
llevá la línea roja al final del video, tocá la música, **Dividir**, borrá lo que sobra y dale un fundido de **Salida** de 2 o 3
segundos.

**Que la música baje cuando alguien habla:** elegí un clip de la pista de música y activá **Bajar cuando habla el audio del video**.
Esta técnica se llama **ducking**: mientras suena la voz, la música baja; cuando la voz calla, vuelve. Cuenta también la voz de los
videos puestos encima.

**Sincronizar un audio grabado aparte.** Si grabaste el sonido con otro aparato (un grabador, un micrófono corbatero, el celular),
Moviola lo pone en su lugar exacto:

1. Sumalo con **Agregar audio…**, más o menos donde va.
2. Elegí ese clip y tocá **Sincronizar con el audio de la cámara** (en la pestaña **Clip**). Moviola compara los dos sonidos y lo
   corre al lugar justo, con un error menor a dos milésimas de segundo.
3. Te ofrece **Silenciar el audio de la cámara**, para que quede solo el bueno.

Funciona aunque ya hayas cortado el video. Si los dos audios no grabaron lo mismo, avisa y no mueve nada. Todo se deshace con
**Ctrl + Z**.

**Cortar al compás de la música.** Moviola puede escuchar una música y marcar cada **pulso**: cada golpe del ritmo, lo que marcarías
con el pie.

1. Elegí el clip de la música (o el audio de un video que tenga música) y, en la pestaña **Clip**, sección **Ritmo**, tocá
   **Buscar el ritmo**. Tarda unos segundos.
2. En la línea de tiempo aparece una raya amarilla en cada pulso, y el panel dice a cuántos pulsos por minuto va la música.
3. Con el **Imán** prendido, el cursor y los bordes de los clips se pegan a esas marcas: llevá el cursor cerca de una y cortá con
   **S**, o arrastrá el borde de un clip, y el corte cae justo en el pulso. Con **Alt** apretado no se pega.

Si las marcas quedaron al doble o a la mitad de lo que marcarías con el pie (le pasa a cualquier detector), tocá **Mitad** o
**Doble**. **Mitad** deja una marca de cada dos y conserva la que está más cerca del cursor: poné antes el cursor sobre un pulso
fuerte. Para corregir una sola marca, llevá el cursor ahí y tocá **Poner o sacar una marca en el cursor** (o la tecla **M**); con la
música sonando, la **M** sirve para marcar el pulso a mano.

Las marcas siguen al clip si lo movés o lo cortás, y se guardan con el proyecto. No cambian nada de lo que se exporta: son una guía
para cortar. Anda mejor con música de pulso marcado; si no encuentra un ritmo claro, avisa y no marca nada. Se puede buscar el ritmo
en clips de entre 5 segundos y 20 minutos.

**Medir el volumen del proyecto** (en la pestaña **Clip**) te dice qué tan fuerte va a sonar el video exportado.

### Poner un video encima de otro

Sirve para mostrar dos cosas a la vez: tu cara en una esquina mientras se ve otra cosa, un detalle sobre la toma general, o un
video que tapa a otro un rato sin cortar lo de abajo.

1. Sumá el video al panel **Archivos**, como siempre.
2. Llevá la línea roja adonde tiene que aparecer y tocá **Poner encima** en ese archivo.

El video va a un carril nuevo, **Video 2**, arriba de la película, y queda elegido. A diferencia de **En el cursor**, no corre
nada: lo de abajo sigue igual y, mientras dura el de arriba, lo tapa. Entra con su sonido, que va en una pista de audio aparte
(A2, A3…) y se suma al de abajo: si no lo querés, bajale el volumen o silenciá esa pista.

**En un recuadro.** Con ese clip elegido, la pestaña **Clip** muestra **Lugar en la imagen**. En **Cómo se ve** elegí
**En un recuadro**: el video se achica y lo de abajo se ve alrededor.

- **Posición**: las esquinas, los bordes o el centro. O **arrastrá el recuadro en el visor** y soltalo donde quieras.
- **Tamaño**: cuánto ocupa, como porcentaje del ancho de la imagen. **Margen**: cuánto se separa del borde.
- **Opacidad**: bajala para que se transparente lo de abajo. También sirve a pantalla completa.

**Que se mueva, crezca o aparezca de a poco.** El lugar, el tamaño y la opacidad se animan con claves
([capítulo 13](#13-hacer-que-un-ajuste-cambie-con-el-tiempo)): por ejemplo, un recuadro que arranca chico en una esquina y crece
hasta ocupar toda la imagen. Con el lugar animado, arrastrar el recuadro en el visor pone una clave ahí. Los **fundidos** de ese
clip lo hacen aparecer y desaparecer dejando ver lo de abajo (no van a negro).

**Que siga a algo del video de abajo.** En **Pegar a un objeto**, tocá **Marcar uno en el visor…** y hacé clic sobre la persona o
la cosa que se mueve en el video de abajo. Moviola la sigue y mueve el recuadro con ella. Si ese objeto ya estaba marcado, elegilo
en la lista y tocá **Pegar**. Quedan claves de lugar, que podés retocar una por una.

**Moverlo y cortarlo.** Es un clip suelto, como la música: arrastralo para cambiarlo de momento, o tirá de sus bordes para acortarlo
o alargarlo, y nada de eso corre lo demás. Cambiarle la velocidad tampoco. **Borrar** lo saca sin dejar hueco que cerrar.

**Que entre o salga con una transición.** Elegí el clip de arriba y, en la pestaña **Efectos**, en *Transiciones*, elegí una **Al
entrar**, una **Al salir**, o las dos: disolvencia, fundido por negro o por blanco, granulado, deslizar, cortina o círculo. Va contra lo
que se vea debajo en ese momento. Si el video de abajo termina mientras entra el de arriba, Moviola ofrece justo lo que se pisan. El
sonido las acompaña solo. Pixelar y acercarse son solo de la pista principal, y si bajás el clip a la principal las transiciones se
van: ahí van entre dos clips pegados ([capítulo 16](#16-transiciones-velocidad-y-cámara-lenta)).

**Un tercero.** Si ponés otro video encima donde ya hay uno, va a **Video 3**, que tapa a **Video 2**. Con **▲ Subir de pista** y
**▼ Bajar de pista** (pestaña **Clip**), o arrastrando el clip de un carril al otro, elegís cuál queda adelante. Son tres pistas de
video como mucho: la principal y dos encima. En el teléfono, la principal y una
([capítulo 25](#25-moviola-en-el-teléfono-android)).

**Pasar un clip de una línea a otra.** Un clip de la pista principal se puede llevar a **Video 2** o **Video 3**, con su sonido:
arrastralo hacia arriba hasta ese carril, o tocá **▲ Pasar encima** (pestaña **Clip**). Donde estaba queda negro, y no se corre
nada. Para bajarlo, arrastralo hasta la película o tocá **▼ Bajar a la principal**:

- si ahí hay un tramo en negro, entra sin correr nada (si no entra, Moviola dice cuánto sobra);
- si hay otro clip, entra en el corte más cercano y lo que sigue se corre.

En la pista principal un clip va siempre a pantalla completa: si estaba en un recuadro, lo pierde. Así se puede armar un montaje con
un pedazo en una línea y el que sigue en la otra, pisándose un poco: con un fundido de entrada en el de arriba, uno aparece sobre el
otro.

**Si lo de arriba sigue después de que termina lo de abajo**, la película se alarga y esa parte sale sobre negro.

**Pantalla verde.** Si el video de arriba se grabó delante de un fondo verde o azul, ponele el efecto **Quitar el fondo verde o
azul** y, en **Poner atrás**, elegí **El video de abajo**: donde estaba el color se ve lo que hay debajo.

El visor muestra el video de arriba como es el archivo. Sus efectos (el color, un recorte, el fondo quitado) y el encuadre final se
ven con **Vista previa** (tecla **P**) y al exportar.

**Un proyecto con un video encima de otro no se abre en Moviola 1.7 o anterior**, y uno con un tramo en negro en la pista principal,
en la 2.0 o anterior (avisan que es de otra versión). Los demás se siguen abriendo.

---

## 7. Sacar los silencios de una vez

![Cortar silencios](manual/06-silencios.png)

Ideal para clases, entrevistas o videos de redes: saca las pausas sin tener que buscarlas a mano.

1. Tocá **Silencios…**
2. Ajustá:
   - **Es silencio por debajo de**: qué tan bajo tiene que ser el sonido para contar como silencio, en **dB** (decibeles, la medida
     del volumen: −35 dB es bastante bajo, −50 dB es casi nada).
   - **Dura al menos**: las pausas más cortas que esto se respetan, porque son parte de hablar natural.
   - **Dejar de margen**: un poquito de aire antes y después de cada corte, para que no suene «mordido».
3. **Buscar silencios** te muestra cuántos encontró, cuánto suman y cómo quedaría el video, sin cambiar nada todavía.
4. **Cortar los N silencios** (el botón dice cuántos) los saca todos juntos. El video, el audio y la música quedan sincronizados, y un solo **Ctrl + Z** los devuelve.

Si hay un video puesto encima de otro, donde ese video suena no se corta, aunque abajo no hable nadie. La música no cuenta.

---

## 8. Encontrar escenas y armar capítulos para YouTube

Tocá **Escenas…** en la franja de herramientas. Moviola busca:

- los **cambios de escena** (donde la toma cambia de golpe),
- los **tramos negros**,
- los **tramos congelados** (la imagen no se mueve).

Con **Buscar** los encuentra; después podés **Cortar en los cambios**, **Sacar los negros** o **Sacar los congelados**. Un solo
**Deshacer** lo devuelve todo.

**Capítulos para YouTube.** En el mismo diálogo, Moviola arma el texto para pegar en la descripción del video («0:00 …»,
«1:23 …»), y YouTube divide la barra en partes con nombre.

- Corta en **los cambios de escena** o en **las pausas de lo que se dice** (esto último si el video ya tiene subtítulos).
- Elegís cuánto dura **cada capítulo como mínimo**. Si YouTube no los va a mostrar (pide al menos tres, de diez segundos o más),
  te avisa.
- El título de cada capítulo sale de lo primero que se dice en él, o «Parte N». Corregilo y tocá **Copiar los capítulos**.

---

## 9. Poner subtítulos (y traducirlos)

![Subtítulos](manual/03-subtitulos.png)

Moviola escucha la voz y escribe los subtítulos con **whisper**, un programa de reconocimiento de voz que corre **en tu
computadora**. Nada se manda a internet.

1. Tocá **Subtítulos…** (aparece cuando hay un video: con un audio solo no hay imagen donde verlos).
2. Elegí el **idioma** y cuántas **letras por frase** querés (menos letras = frases más cortas, mejor para celular).
3. Tocá **Transcribir**. La primera vez tarda un poco más porque carga el modelo. Se ve el avance.
4. Revisá la lista: cada frase tiene su tiempo de inicio y de fin. Corregí lo que haga falta, borrá con la ✕ o sumá una con
   **Agregar una frase acá** (en el cursor). El botón ▸ la reproduce.
5. Elegí **cómo se ven**: letra, tamaño, color, contorno, fondo oscuro, todo en mayúsculas, posición y distancia al borde. Con
   **Resaltar la palabra que se dice** se logra el efecto **karaoke**, muy usado en redes.

Al exportar podés **quemarlos** (quedan dibujados sobre la imagen, para redes) o guardarlos aparte como archivo **.srt** o **.vtt**
(el formato que aceptan YouTube y los reproductores, para activarlos o no).

Los subtítulos se transcriben de la pista **A1** (la voz del video), tal como quedó el montaje. Donde A1 no tiene nada, se transcribe
la voz del video que esté encima. Si después cortás algo, Moviola avisa que conviene transcribir de nuevo.

**Traducir los subtítulos, sin internet.** En el mismo diálogo, elegí de qué idioma a cuál y tocá **Traducir las frases**. Moviola
traduce oraciones enteras y deja los tiempos como estaban. De fábrica traduce entre español e inglés. **Ctrl + Z** vuelve al
original. Las frases traducidas dejan de tener karaoke.

> Si **Transcribir** o **Traducir** aparecen apagados, falta la herramienta. Volvé a correr el instalador, que la ofrece (en Linux,
> `moviola-componentes`). El botón **i** (Acerca de) muestra qué herramientas encontró Moviola.

---

## 10. Editar borrando palabras

![Editar por texto](manual/04-texto.png)

Es la forma más rápida de editar una charla: el video se convierte en texto y **lo cortás borrando palabras**.

1. Tocá **Por texto…** (si todavía no hay transcripción, te ofrece hacerla).
2. Elegí palabras: un clic, **Shift + clic** para un tramo, o arrastrando.
3. Apretá **Supr** (o **Borrar**): se corta el video, el audio, la música y los subtítulos en ese lugar. **Ctrl + Z** lo deshace.

Además:

- **Muletillas**: encuentra los «eh», «mmm», «o sea», «bueno» o «digamos». **Marcarlas en el texto** las elige todas para borrarlas
  juntas.
- **Pausas largas**: las marcas ‖ con un número muestran cuánto dura cada silencio. **Acortarlas** las achica todas de una vez,
  menos las que tienen un video de encima sonando.
- **Doble clic** en una palabra la corrige (cambia el subtítulo, no el audio).
- **Espacio** (o **▶ Escuchar**) reproduce desde la palabra elegida.

---

## 11. Corregir la luz y el color

Elegí un clip con un clic y abrí la pestaña **Efectos**. Elegí un efecto de la lista y tocá **Agregar**. Cada efecto tiene su tarjeta
con controles: la casilla lo prende o lo apaga sin perder los valores, las flechas ↑ ↓ cambian el orden y la ✕ lo quita.

| Efecto | Qué hace |
|---|---|
| Brillo, contraste y saturación | Corrige la luz y el color (se ve en el visor mientras lo movés) |
| Temperatura de color | Más cálido (anaranjado) o más frío (azulado) |
| Curvas de luz | Aclara u oscurece las sombras y las luces por separado |
| LUT de color (.cube) | Aplica un «look» de color guardado en un archivo (los traen muchos paquetes de color) |
| Reducir ruido de imagen | Limpia el grano de las tomas con poca luz |
| Enfocar o suavizar | Marca más los detalles, o los suaviza |
| **Mejorar la resolución (IA)** | Agranda la imagen dos, tres o cuatro veces y recupera detalle: para un video chico o viejo |
| Estabilizar | Calma las sacudidas de una toma hecha a mano |
| Rotar, Voltear | Gira de a 90° o da vuelta como un espejo |
| Recortar bordes | Saca barras negras o algo que se coló en el borde |
| Corregir distorsión de lente | Endereza las líneas curvas de un gran angular |
| Enderezar el horizonte | Gira un poco la imagen y la amplía para que no queden esquinas negras |
| Zoom lento | Acerca o aleja la imagen de a poco, como en los documentales |

**Mejorar la resolución (IA)** usa la placa de video. Con **Filmación** da el mejor resultado y es lento; **Dibujos o animación** es
unas 25 veces más rápido.

**Medidores.** Para corregir el color con precisión, tocá **Medidores** en la franja de herramientas. Se abre un panel con la
**forma de onda** (la luz de cada parte de la imagen), el **vectorscopio** (cuánto color hay y de qué tono) y el **histograma**
(cuántos puntos oscuros, medios y claros hay). Muestran el cuadro que se ve, con los efectos aplicados, y se actualizan al mover el
cursor.

> Lo que muestra el visor mientras editás es **aproximado** para algunos efectos, y otros no se ven ni se oyen (la tarjeta de cada uno
> lo avisa). Para verlos y escucharlos está **Vista previa**, acá abajo. El archivo exportado siempre es el resultado exacto.

**Vista previa.** Para ver el resultado de verdad sin exportar todo, tocá **Vista previa** (o la tecla **P**) arriba, junto a **Exportar…**. Moviola arma unos 5 segundos desde donde está el cursor con el mismo exportador que usa al final, así que se ven los efectos, las transiciones, los fundidos y los subtítulos como van a salir. Se ve en calidad reducida y el tramo se repite solo; con **Ver otra vez** vuelve al principio. No guarda ningún archivo y se puede cancelar mientras se arma. Si estás cerca del final, muestra los últimos 5 segundos. En un proyecto de **solo audio** también está: arma unos 10 segundos y los reproduce, para escuchar los efectos antes de exportar. Si el tramo tiene efectos de inteligencia artificial (cámara lenta con IA, difuminar caras u objetos, quitar el fondo, limpiar la voz, separar voz y música), antes de empezar te dice cuánto puede tardar y podés cancelar; el tiempo es aproximado y se ajusta con lo que tarda tu computadora. **«Mejorar la resolución (IA)» no se incluye en la muestra** (a ese tamaño casi no se nota y tardaría muchísimo): el cuadro te lo dice, el efecto sigue en tu proyecto y al exportar se aplica. La vista previa no aplica «normalizar el volumen», porque para eso hay que medir todo el video: el volumen de la muestra puede no ser el del archivo final.

---

## 12. Poner un logo o un título

![El efecto Logo o imagen encima](manual/05-logo.png)

**Un logo o una marca de agua:**

1. Elegí el clip, pestaña **Efectos**, agregá **Logo o imagen encima** y tocá **Elegir…** para buscar la imagen. Conviene un `.png`
   con **fondo transparente**: se ve solo el dibujo, sin recuadro.
2. **Ubicalo**: elegí una de las nueve posiciones de la lista, o **arrastrá el logo con el mouse en el visor** y soltalo donde
   quieras.
3. Ajustá el **tamaño** (en % del ancho del video), la **opacidad** (menos opacidad = marca de agua suave) y el **margen**.
4. Si querés que aparezca solo un rato, usá **Aparece a los** y **Desaparece a los** (en segundos desde el principio del clip;
   0 = hasta el final). **Usar donde está la línea roja** toma el tiempo del cursor.

**Un título o un texto:** agregá **Texto o título**, escribilo y elegí letra, color, posición y en qué tramo del clip aparece.

**Una animación (un sticker, una flecha, un cartel que se mueve):** agregá **Animación encima** y tocá **Elegir…** para buscar un
archivo **Lottie** (`.json`). Lottie es el formato más común de animaciones livianas; en sitios como LottieFiles hay muchísimas
para bajar (mirá la licencia de cada una): al bajarla, elegí **Lottie JSON**.

- Se ubica igual que el logo: una de las nueve posiciones o **arrastrándola en el visor**, con su **tamaño**, **opacidad**,
  **margen** y el tramo en que aparece. El lugar, el tamaño y la opacidad se pueden animar con claves
  ([capítulo 13](#13-hacer-que-un-ajuste-cambie-con-el-tiempo)).
- **Repetir mientras se ve** (viene marcado) la vuelve a empezar cada vez que termina. Sin marcar, pasa una sola vez y queda
  quieta en su último cuadro.
- Empieza cuando aparece (**Aparece a los**) y va a su propia velocidad, aunque le cambies la velocidad al clip.
- **Pegar a un objeto** hace que siga a algo que se mueve en el video (una pelota, una cara, un auto), igual que el logo: ver
  «Difuminar un objeto» en el [capítulo 14](#14-tapar-caras-u-objetos-y-cambiar-el-fondo).
- La primera vez que exportás, o que mirás la **vista previa**, Moviola la **prepara**: dibuja sus cuadros al tamaño de ese video
  («Preparando la animación…»). Son unos segundos y queda guardado para las veces siguientes.

Moviola dibuja las animaciones que traen todo adentro del archivo. No abre las que usan **expresiones** (programas de After
Effects), las que necesitan imágenes o letras que no vienen en el `.json`, ni los paquetes `.lottie`: cuando una no sirve, dice
por qué. Si trae sonido, usa solo la imagen. Las muy largas se dibujan salteando cuadros, y en el teléfono el tope es más bajo.
El proyecto guarda dónde está el `.json`, no la animación: si lo movés o lo borrás, avisa que no lo encuentra.
**Un proyecto con una animación no se abre en Moviola 1.6 o anterior** (avisa que es de otra versión).

**Otro fondo con pantalla verde:** **Quitar el fondo verde o azul** vuelve transparente un fondo de color liso y pone otro detrás
(un color, una imagen o, si el clip está [puesto encima de otro](#poner-un-video-encima-de-otro), el video de abajo). Esta técnica se
llama **chroma key**. Mirá el resultado con **Vista previa** (tecla **P**): si queda un tinte del color de la tela, subí de a poco
**Cuánto se parece**; si se empieza a borrar la ropa, bajalo. Una tela lisa y bien iluminada sale mejor, y conviene no vestirse de ese
color. Para quitar el fondo **sin** pantalla verde, ver el [capítulo 14](#14-tapar-caras-u-objetos-y-cambiar-el-fondo).

---

## 13. Hacer que un ajuste cambie con el tiempo

Algunos ajustes se pueden **animar**: que el logo cruce la pantalla, que la imagen se aclare de a poco, que la música baje en un
momento justo. Se animan el lugar, el tamaño y la opacidad del logo y de un
[video puesto encima de otro](#poner-un-video-encima-de-otro); el brillo, el contraste y la saturación; y el volumen de los clips de
audio.

Debajo de cada ajuste animable aparecen los botones **◀ ◆ ▶**:

1. Llevá la línea roja a un lugar, poné el valor que querés y tocá **◆**: eso es una **clave** (en inglés, *keyframe*).
2. Llevá la línea roja más adelante, poné otro valor y tocá **◆** de nuevo.
3. Entre las dos claves, Moviola pasa de un valor al otro de a poco.

- **◀** y **▶** saltan de una clave a la otra. Tocar **◆** sobre una clave la quita. **Sin claves** vuelve al valor fijo.
- Con el logo animado, **arrastrarlo en el visor** pone una clave en ese lugar.
- Las claves quedan pegadas a ese momento del video: si cortás o acelerás el clip, siguen en su lugar.

**Cómo pasa de una clave a la otra:** con la línea roja sobre una clave que tiene otra después, al lado de **◆** aparece una
lista para elegirlo.

| Curva | Qué hace |
|---|---|
| **Recta** | Cambia siempre al mismo ritmo. Es la de siempre |
| **Suave al empezar** | Arranca despacio y va tomando velocidad |
| **Suave al terminar** | Arranca rápido y llega despacio |
| **Suave en las dos puntas** | Despacio al arrancar y al llegar; lo más parecido a un movimiento de cámara |
| **Resorte** | Llega enseguida, se pasa un poco y vuelve. Sirve para que un logo o un texto «rebote» al aparecer |

La curva es de la clave de la que **sale** el cambio y vale hasta la clave siguiente. El resorte nunca se pasa del tope del ajuste
(una opacidad no pasa de 100 %). Con «Vista previa» (tecla **P**) se ve el movimiento de verdad.

**Un proyecto con curvas no se abre en Moviola 1.5 o anterior** (avisa que es de otra versión). Los proyectos sin curvas se
siguen abriendo en las versiones anteriores, y si a un proyecto le sacás todas las curvas, también.

**Ver y mover las claves:** tocá el **triángulo ▸** que aparece abajo a la izquierda del clip. Debajo se abre una fila por cada
ajuste animado, con la curva del valor y un rombo por clave.

- **Arrastrá un rombo** para cambiar la clave de lugar.
- **Un clic** en el rombo lleva la línea roja hasta esa clave; ahí cambiás su valor en el panel.
- Con el rombo elegido, las **flechas** lo corren de a un cuadro (con **Shift**, de a diez) y **Supr** lo borra.

---

## 14. Tapar caras u objetos, y cambiar el fondo

Estos efectos usan inteligencia artificial que corre **en tu computadora**. Si el instalador no los bajó, la tarjeta del efecto
avisa qué falta.

**Difuminar caras** (efecto de video). Busca las caras en cada cuadro y las tapa con un óvalo difuminado, pixelado o negro: para
publicar un video sin mostrar quién aparece. Una cara que el detector pierde un instante sigue tapada. **Ver las caras en este
cuadro** muestra, antes de exportar, qué caras encuentra.

**Difuminar un objeto** (efecto de video). Tapa algo que marcás vos (una patente, un cartel, una persona) y lo sigue por todo el
clip:

1. Agregá el efecto y tocá **Marcar uno nuevo en el visor…**
2. Hacé clic sobre el objeto (con **Shift**, sobre lo que **no** es). Moviola lo pinta para que veas qué va a seguir.
3. **Seguirlo en todo el clip** lo busca cuadro por cuadro, en segundo plano. Se puede cancelar.

Se elige si se difumina, se pixela o se tapa en negro, con un rectángulo o un óvalo. El objeto queda guardado en el proyecto: con
**Pegar a un objeto**, en el efecto del logo o en el de la animación, el logo o la animación lo acompañan cuando se mueve.

**Quitar el fondo (IA)** (efecto de video). Separa a la persona del fondo **sin pantalla verde** y pone atrás el mismo fondo
difuminado, un color liso o una imagen. **Ver cómo queda en este cuadro** lo muestra antes de exportar.

**Seguir a la persona** (al exportar). Si pasás un video horizontal a vertical, el recorte se mueve suave detrás de las caras en vez
de quedarse fijo en el centro. Ver el [capítulo 19](#19-exportar-guardar-el-video-terminado).

---

## 15. Mejorar el sonido

Elegí un clip de audio (o el video, para su sonido) y en la pestaña **Efectos** buscá **Efectos de audio**.

| Efecto | Qué hace |
|---|---|
| **Limpiar la voz (IA)** | Saca el ruido de fondo y deja la voz, también con ruidos que cambian: tránsito, gente, viento |
| **Separar voz y música (IA)** | Deja solo la voz, solo la música, o baja una de las dos. Con la voz en 0 queda la pista para karaoke |
| Quitar ruido de fondo | Baja el ruido parejo (soplido, ventilador, zumbido). Si se exagera, la voz suena metálica |
| Quitar graves / Quitar agudos | Corta los golpes de micrófono o el siseo |
| Graves y agudos | Como el control de tono de un equipo de música |
| Ecualizador | Siete zonas del sonido por separado, de 60 Hz a 12 kHz, para subir o bajar cada una hasta 12 dB |
| Efectos de voz | Robot, extraterrestre, niño, ardilla, monstruo, túnel o teléfono, con un solo toque. Se oyen en «Vista previa» y al exportar |
| Quitar clics | Repara chasquidos cortos |
| Reverberación | Como si sonara adentro de un lugar. **Cuánto dura** decide el tamaño: 0,5 s una pieza, 1,8 s un salón, 4 s o más una iglesia. **Cantidad**, cuánto se oye (en una voz, con 15 a 30 alcanza). **Brillo** bajo es un lugar con cortinas; alto, uno de azulejos. La cola termina con el clip: si se corta, alargá el clip |
| Disco de vinilo | Para que suene a disco viejo: **Fritura** (chasquidos y un golpe en cada vuelta), **Soplido** y **Antigüedad** (menos graves y agudos, casi mono y el tono que flota). En 0 los tres, no cambia nada |
| Radio AM | Para que suene a radio de onda media: finito, en mono y apretado, con **Estática** y **Señal que va y viene** |
| Nivelar la voz | Sube las partes bajas de una voz hasta emparejarlas con las fuertes |
| Compresor | Achica la diferencia entre lo fuerte y lo suave |
| Puerta de ruido | Silencia lo que suena por debajo de un nivel (el ruido entre frases) |
| Limitador | Impide que el sonido pase de un tope, para que no sature |
| Eco | Repite el sonido con un retraso |
| Cambiar el tono | Sube o baja el tono sin cambiar la velocidad |
| Al revés | Reproduce el audio de atrás para adelante |

Para la voz de una charla grabada con ruido, lo más efectivo suele ser **Limpiar la voz (IA)** y después **Nivelar la voz**. Los
efectos con IA tardan un poco más al exportar.

Al exportar, **Normalizar el volumen** deja el video al nivel que usan las redes ([capítulo 19](#19-exportar-guardar-el-video-terminado)).

---

## 16. Transiciones, velocidad y cámara lenta

**Transición:** elegí el clip que viene **después** de un corte; en la pestaña **Efectos**, en *Transición*, elegí el tipo
(disolvencia, fundido por negro o por blanco, deslizar, cortina, círculo que se abre, pixelar, acercarse…) y la duración. La
transición se arma con un poquito de imagen que sobra a cada lado del corte, así que **no cambia lo que dura el video**.
Un video puesto encima de otro tiene dos, al entrar y al salir ([capítulo 6](#poner-un-video-encima-de-otro)).

**Velocidad** (pestaña **Clip**): de ¼× (cuatro veces más lento) a 4× (cuatro veces más rápido).

- **Mantener el tono del audio**: que la voz no suene como ardilla ni como monstruo.
- **Cámara lenta**: debajo de 1×, elegís cómo se rellenan los cuadros que faltan:
  - **Repetir cuadros**: lo más rápido, se ve a saltitos.
  - **Inventar cuadros (rápido)**: más suave.
  - **Inventar cuadros con IA (mejor, lento)**: el más prolijo, sobre todo en movimientos rápidos.
- **Al revés**: reproduce el clip de atrás para adelante.
- **Repetir este clip**: lo copia varias veces seguidas.

En un clip de la película principal, cambiar la velocidad o repetirlo corre todo lo que sigue. En un clip suelto (la música, un
[video puesto encima](#poner-un-video-encima-de-otro)) cambia de largo en su lugar y lo demás no se mueve; si al alargarse pisa al
que le sigue en su pista, Moviola avisa y no lo hace.

---

## 17. Editar un audio

![Un audio abierto: la forma de onda grande](manual/11-audio.png)

Para recortar un tema, limpiar una grabación o armar un podcast. Entrá con **Editar un audio** (o **Audio** en el selector de
arriba). Abre MP3, WAV, FLAC, M4A, AAC, OGG, Opus y otros.

En lugar del visor vas a ver la **forma de onda** grande y el reloj. Desde ahí:

- **Acercar la onda** para ver el detalle: con **+** y **−** (debajo de la onda), con la rueda del mouse (con **Mayús** se
  desplaza hacia los lados) o con las teclas **+**, **−** y **0** (ajustar). Cuando te acercás, Moviola vuelve a calcular la onda
  de ese tramo, así que en un audio de horas podés llegar hasta ver la forma de cada ciclo. En el teléfono, **pellizcá la onda con dos dedos**:
  separarlos acerca, juntarlos aleja y moverlos juntos desplaza (lo que estaba entre tus dedos sigue entre tus dedos). Si el audio es **estéreo**, la onda se dibuja en dos carriles: el canal izquierdo arriba y el derecho abajo (uno mono, en un solo
  carril). Arriba de la onda hay una regla de
  tiempo que cambia con el zoom (minutos y segundos; milésimas cuando te acercás mucho). Una barrita debajo de la onda muestra
  qué parte estás viendo: tocarla o arrastrarla te lleva a otro lugar. Al reproducir, la onda te sigue sola.
- **Efectos sobre un tramo.** Marcá un tramo con **Entrada** y **Salida** (o arrastrá sobre la onda con **Mayús**) y, en
  **Tramo marcado**, aplicale **Silencio**, un **Fundido de entrada** o de **salida** (en todo el tramo), **Normalizar** (sube o baja
  el tramo hasta que su pico llegue a −1 dB), **Invertir** (suena de atrás para adelante) o **Subir o bajar (dB)**. Cada uno parte
  el audio en los bordes del tramo, cambia solo lo de adentro y se deshace de un solo paso. El volumen no pasa de 400 %.
- **Cortar y ordenar** igual que un video: **Dividir**, **Borrar**, marcas de **Entrada** y **Salida**, **Deshacer**
  ([capítulo 5](#5-cortar-y-ordenar)).
- **Sacar los silencios** ([capítulo 7](#7-sacar-los-silencios-de-una-vez)).
- **Cortar borrando palabras** con **Por texto…** ([capítulo 10](#10-editar-borrando-palabras)): el texto sirve para encontrar qué
  sacar.
- **Limpiar la voz** y los demás efectos de audio ([capítulo 15](#15-mejorar-el-sonido)).
- **Sumar música o voces** con **Agregar audio…** ([capítulo 6](#6-sumar-videos-fotos-música-y-voces)).

Al **Exportar** elegís WAV, MP3, FLAC, M4A, Opus u OGG. Las herramientas que son para la imagen quedan apagadas y no hay subtítulos.
A un proyecto que empezó con un audio no se le pueden sumar videos: para eso abrí primero el video, o usá **Crear un proyecto**.

---

## 18. Editar una foto

![El modo Fotos](manual/10-fotos.png)

Entrá con **Editar una foto** o con **Fotos** en el selector de arriba, y abrí o soltá una foto (JPG, PNG, TIFF, BMP, GIF, WebP, y también HEIC
de iPhone y RAW de cámara).
**El original nunca se modifica**: siempre se guarda un archivo nuevo.

| Pestaña | Qué hace |
|---|---|
| **Luz** | Exposición, contraste, luces y sombras |
| **Color** | Temperatura, tinte, saturación, vibración, blanco y negro |
| **Detalle** | Nitidez y viñeta |
| **Fondo** | Saca el fondo con IA y lo deja transparente, de un color, desenfocado o con otra imagen |
| **Objeto** | Elegís algo tocándolo (o con una caja) para dejar solo eso, o para borrarlo |
| **Borrar** | Pintás lo que sobra (una persona, un cartel, un cable) y la IA rellena lo que había detrás |
| **Capas** | Texto, rectángulos, elipses e imágenes encima de la foto |
| **Recortar** | Proporciones para redes, girar, espejar y enderezar |
| **Resolución** | Agrandar la foto al doble o al cuádruple con IA |
| **Lote** | Guardar tus ajustes como preset y aplicarlos a toda una carpeta |

Mientras probás: **Deshacer** (`Ctrl + Z`), **Ver original** (mantenelo apretado, o la tecla **B**) y **Restablecer**.

**Exportar…** guarda en **JPG** (liviano) o **PNG** (sin pérdida; es el que conserva la transparencia). Podés achicar el tamaño y
agrandar con IA, viendo antes una muestra. Los datos de la cámara (modelo, fecha y **ubicación**) no se guardan salvo que marques
**Conservar los datos de la cámara**. Si no elegís otra carpeta, la foto queda en **Aerografo**, adentro de tus Imágenes (en el
teléfono, en **Moviola**).

**Del video a la foto y vuelta.** Con un video abierto, **Editar en Fotos** lleva al modo Fotos el cuadro que se ve (sirve para una
miniatura). Y en Fotos, **Usar en el video** pone la foto retocada como un clip al final del montaje.

> Sacar fondos, borrar objetos y agrandar usan modelos de IA. Si alguno falta, en Windows volvé a correr el instalador y sumalo;
> en Linux, `moviola-componentes` en una terminal.

---

## 19. Exportar: guardar el video terminado

![Exportar](manual/07-exportar.png)

Editar en Moviola no cambia tus archivos originales: el resultado se arma recién al **exportar**. Tocá **Exportar…** (o **Ctrl + E**).

- **Video**: **Original** (como vino), **Vertical 9:16** (Reels, TikTok, historias), **Horizontal 16:9** (YouTube) o
  **Cuadrado 1:1**. Si el video no tiene esa forma, elegís **Recortar**, **Dejar barras** o **Seguir a la persona** (el recorte
  acompaña a quien habla).
- **Tipo de archivo**: **MP4 · H.264** es el más compatible y sirve para todo. También hay H.265 y AV1 (pesan menos, pero algunos
  equipos viejos no los abren), WebM, ProRes (para seguir editando en programas profesionales), MKV y GIF animado (sin sonido,
  corto). El **códec** es la forma en que se comprime el video.
- **Sin recodificar (solo cortes, rápido)**: si solo cortaste, sin efectos ni música, copia los pedazos tal cual. No pierde calidad
  y tarda segundos. Cada tramo puede arrancar un poquito antes del corte (el diálogo avisa cuánto); si no se puede usar, dice por
  qué.
- **Calidad**: **Alta**, **Equilibrada** o **Liviana** (archivo más chico: bueno para WhatsApp).
- **Solo el audio**: WAV, MP3, FLAC, M4A, Opus u OGG (para un podcast, por ejemplo).
- **Subtítulos** (si el proyecto tiene imagen): quemarlos sobre el video y/o guardarlos como `.srt` o `.vtt`.
- **Normalizar el volumen**: lleva el volumen a **−14 LUFS**, el nivel que usan las redes y las plataformas (LUFS mide el volumen
  como lo oye una persona).
- **Guardar en** y **Nombre**: dónde y cómo se llama. Moviola **nunca pisa un archivo**: si ya existe, numera (`-v1`, `-v2`…).

Durante la exportación se ve el avance y se puede **cancelar** sin que quede un archivo a medias. Al terminar, **Mostrar en la
carpeta** abre el explorador con el archivo elegido, y **Exportar otra** vuelve al diálogo.

---

## 20. Hacer muchos videos de una vez

Un **preset** (una «receta») hace varios pasos de una: cortar silencios, subtitular, nivelar el volumen y exportar.

| Preset | Para |
|---|---|
| Reel vertical | Vertical, con subtítulos quemados (Reels, TikTok, Shorts) |
| YouTube horizontal | Horizontal, con un archivo `.srt` aparte |
| Podcast (solo audio) | Solo el audio, en MP3 |
| WhatsApp liviano | Archivo chico, para mandar |
| Clase o charla | Horizontal, sin silencios largos y con subtítulos abajo: para material de formación |

- **Con un video abierto:** **Con un preset…**, arriba, al lado de *Exportar*. Se aplica sobre una copia: tu proyecto no cambia.
- **Con muchos videos:** **Procesar varios** en la pantalla de inicio. Elegís los archivos y el preset, tocás **Empezar** y Moviola
  los hace uno por uno.

---

## 21. Guardar el proyecto para seguir después

Un **proyecto** (archivo `.moviola`) guarda tus cortes, efectos, subtítulos y ajustes, **no los videos**: los videos quedan donde
estaban y el proyecto los nombra. Si movés la carpeta entera (con el proyecto y los videos adentro), los vuelve a encontrar; si
movés o borrás un video suelto, el proyecto avisa que no lo encuentra.

- **Guardar** (**Ctrl + S**) y **Guardar como…** están arriba. *Guardar •* (con el punto) indica que hay cambios sin guardar.
- Mientras trabajás, Moviola guarda una **copia de recuperación** cada tanto. Si se cierra de golpe, la pantalla de inicio te ofrece
  **Recuperarlo**.
- Cada vez que guardás, la versión anterior queda como `.bak` al lado, por las dudas.
- Si vas a cerrar o abrir otra cosa con cambios sin guardar, te pregunta antes: **Guardar y seguir**, **Seguir sin guardar** o
  **Volver**.

> Por seguridad, Moviola no abre proyectos que están en una carpeta de red (`\\servidor\...`). Copialos a tu PC primero.
> Lo mismo vale para el archivo de un efecto (un logo, una LUT, una imagen de fondo, una animación): si está en una carpeta de
> red, copialo a tu PC y elegilo de nuevo en el efecto.

---

## 22. Armar un video con fotos

Para armar un video con fotos de un viaje, un acto o un campamento, sin cortar nada.

1. En la pantalla de inicio, **Video con fotos**, y elegí las fotos (con `Ctrl` o `Shift` se eligen varias). Van en el orden en que
   las elegiste; después se pueden mover en la línea de tiempo. También podés mezclar **videos** entre las fotos: entran enteros y
   con su sonido.
2. Elegí:
   - **Formato**: horizontal 16:9 (YouTube), vertical 9:16 (reels e historias), cuadrado, o el de la primera foto.
   - **Cada foto dura**: de 1 a 15 segundos.
   - **Lo que sobra a los costados**: una foto vertical en un video horizontal deja dos franjas. Se llenan con la misma foto
     difuminada, o con negro.
   - **Entre un clip y otro**: disolvencia, fundido a negro o corte directo. Va entre dos fotos seguidas.
   - **Zoom lento en cada foto**: se acerca o se aleja de a poco, como en los documentales.
3. **Armar el video**. Moviola prepara cada foto y abre el resultado como cualquier proyecto.

Cada foto queda como un clip: se alarga tirando del borde, se le ponen efectos y se le suma música desde **Archivos**. Las fotos del
celular que vienen «acostadas» se enderezan solas.

Una foto suelta que abrís con **Abrir…** o arrastrás a la ventana va al modo **Fotos**
([capítulo 18](#18-editar-una-foto)).

---

## 23. Bajar un video de YouTube

![Bajar de YouTube](manual/08-youtube.png)

Para videos **tuyos**, de **libre difusión** o con una licencia que permita usarlos. Moviola no esquiva ninguna protección: si
YouTube no deja bajar un video, te dice por qué y no pasa nada más.

1. **Bajar de YouTube** (en la pantalla de inicio o en la pestaña **Archivos**).
2. Pegá la dirección del video.
3. Elegí **Video MP4** o **Solo el audio MP3**.
4. Elegí la **Calidad del video**, marcá **Tengo derecho a usar este video** y tocá **Bajar el video**.

Se guarda en tu carpeta de videos, en *Moviola descargas*. Al terminar podés **Editarlo**, **Agregarlo al proyecto** o
**Mostrar en la carpeta**.

---

## 24. Que la placa de video haga el trabajo pesado

Algunas placas de video (**GPU**) codifican el video mucho más rápido que el procesador (**CPU**). Moviola sabe usar las de
**NVIDIA**, **AMD** e **Intel**, y además caminos genéricos que andan con casi cualquier placa (Direct3D 12 y Media Foundation en
Windows, VA-API en Linux, Vulkan en los dos).

Arriba a la derecha, el botón **Aceleración** dice qué está usando. Al tocarlo:

- **Automático** (lo recomendado): Moviola **prueba de verdad** qué puede hacer tu PC y usa la placa solo si anda y conviene.
- **GPU** o **CPU**: para forzar uno.
- **Volver a comprobar**: repite la prueba (por ejemplo, después de actualizar el controlador de la placa).

Si la placa falla en medio de una exportación, Moviola sigue con el procesador, sin que tengas que hacer nada.

> En Linux, las placas NVIDIA necesitan el controlador propietario (en Mint, *Administrador de controladores*). Las Intel y AMD
> andan con los controladores libres que ya vienen.

---

## 25. Moviola en el teléfono (Android)

Anda en Android 7 o más nuevo, **en teléfonos de 64 bits** (casi todos los de 2019 en adelante). Los de 32 bits no están
soportados: si es uno de esos, Android avisa «no es compatible» al instalar y no hace falta hacer nada más. Es una aplicación
(APK) que se baja de la [página de la última versión](https://github.com/diego-bertelli/moviola/releases/latest) y se instala a
mano: al abrirla, Android pide permiso para instalar desde esa fuente. Algunos teléfonos piden además aflojar un ajuste de seguridad:
una vez instalada, volvé a activarlo, que Moviola anda igual. Arranca en el idioma del teléfono, y se cambia en la pantalla de inicio.

**El permiso, antes que nada.** La primera vez Android pregunta si Moviola puede ver tus fotos, videos, música y audio. Elegí
**Permitir** o **Permitir todo**, **no** «Solo algunas». Si no, al buscar un archivo se ven las carpetas **vacías**. Se cambia después
en *Ajustes → Aplicaciones → Moviola → Permisos*.

**En qué se diferencia de la computadora:**

- Los archivos se eligen con un selector propio, que recorre las carpetas del teléfono. Las fotos y los videos se ven con su
  **miniatura**, los más nuevos primero; el botón **Más nuevos primero** los pasa a orden por nombre. Además de Cámara, Videos,
  Descargas, Música, Imágenes y Documentos, **Memoria del teléfono** muestra todo lo demás (capturas de pantalla, lo de WhatsApp
  y otras apps) y, si hay, la **Tarjeta SD**. En esas se abre; para guardar, las de siempre.
- Si el archivo no aparece (está en la nube o en otra app, o es un proyecto `.moviola` que trajiste de la computadora), tocá
  **Buscar en otra app…** en el selector: se abre el de Android. Lo que haga falta copiar queda en **Recibidos** (los proyectos,
  en *Documentos/Moviola*).
- Desde la galería o un gestor de archivos, **Compartir** o **Abrir con** → Moviola abre ese video, audio o foto.
- En la línea de tiempo, **dos dedos** acercan y alejan (además de los botones − y +).
- [Un video encima de otro](#poner-un-video-encima-de-otro): en el teléfono se arma **una** pista encima de la principal, no dos.
  Un proyecto hecho en la computadora con dos pistas encima se abre, se edita y se exporta igual; mientras se reproduce, en el
  visor se mueve solo la de más arriba (la otra se ve quieta). Con el dedo no se cambia de línea arrastrando: para eso están los
  botones **▲ Pasar encima**, **▼ Bajar a la principal**, **▲ Subir de pista** y **▼ Bajar de pista**, en la pestaña **Clip**.
- Para ver lo que exportaste, tocá **Ver**: se abre con el reproductor o visor que tengas. También aparece en la galería.
- Las fotos **HEIC** y **RAW** las decodifica el propio teléfono (hace falta Android 9 o más nuevo). De RAW abre DNG y los
  formatos que ese teléfono entienda, con el revelado del teléfono. Las HEIC no conservan los datos de la cámara (fecha, modelo).
- Los subtítulos usan un modelo chico, así que **se equivoca más**: conviene revisarlos. En inglés u otro idioma, elegí el
  **idioma** antes de transcribir. En **Subtítulos → Cambiar el modelo…** podés bajar uno mejor: el **Mediano** (unos 490 MB) o
  el **Grande** (unos 570 MB, el que usa la computadora; para teléfonos con mucha memoria). Se equivocan menos y tardan más. Son
  archivos grandes: conviene bajarlos con wifi. Si la descarga se corta, **Seguir bajando** la retoma. Se usa siempre el mejor de
  los que tengas; con **Borrar** se vuelve al anterior.
- Mientras transcribe o exporta, Moviola mantiene el procesador despierto aunque apagues la pantalla. Gasta más batería.
- Exportar usa el procesador, salvo que elijas **Aceleración → GPU**: en los teléfonos que lo permiten, Moviola exporta en
  H.264 (y en H.265, si el teléfono puede) con el **codificador del teléfono**, mucho más rápido (en un Poco X7, un minuto en
  menos de 20 segundos, contra unos 40 con el procesador). Al arrancar lo prueba, y el panel *Aceleración* dice si anda en el
  tuyo. Exportar en **WebM**
  tarda bastante más que en H.264, y el teléfono todavía no exporta en **AV1**: la app solo ofrece los formatos que puede hacer.

- **Las funciones de IA se bajan aparte**, una por una, desde **Acerca de Moviola → Bajar funciones de IA…** (o tocando el
  aviso de la función que falta): tapar o difuminar caras, quitar el fondo de un video, seguir un objeto (y en Fotos, elegir un
  objeto), separar la voz de la música, y en Fotos quitar el fondo de una foto y borrar. Se bajan una vez y después andan sin
  internet. Corren en el procesador del teléfono: las más pesadas (separar la voz, borrar en Fotos, quitar el fondo de un video
  largo) pueden tardar mucho y calentarlo.

- **Limpiar la voz** viene dentro de la app (no se baja aparte), en las versiones que lo traen: si al usarla contesta «Todavía no
  viene en la versión para el teléfono», es que esa versión no lo trae.

**Lo que todavía no anda en el teléfono** (contesta «Todavía no viene en la versión para el teléfono»): traducir los subtítulos,
y mejorar la resolución, la cámara lenta con IA y agrandar en Fotos.

---

## 26. Atajos de teclado

| Tecla | Acción |
|---|---|
| Espacio | Reproducir / pausar |
| ← / → | Un cuadro atrás / adelante |
| Shift + ← / → | Un segundo atrás / adelante |
| Inicio / Fin | Principio / final |
| ↑ / ↓ | Ir al principio del corte anterior / siguiente (los clips de la línea de tiempo) |
| J / K / L | Un segundo atrás / pausa / reproducir |
| I / O | Marcar entrada / salida |
| Esc | Sacar las marcas, cancelar un arrastre o volver al proyecto |
| S | Dividir en el cursor |
| Supr | Borrar el clip elegido, el tramo marcado, las palabras elegidas o la clave elegida; cerrar el tramo en negro elegido |
| Mayús + Supr | Sacar el clip elegido, o el tramo marcado, y dejar su lugar en negro |
| Ctrl + Z / Ctrl + Y | Deshacer / rehacer |
| Ctrl + S | Guardar el proyecto |
| Ctrl + E | Exportar |
| P | Ver la vista previa: unos segundos desde el cursor, como van a salir |
| M | Poner o sacar una marca de ritmo en el cursor (con un clip con sonido elegido) |
| Ctrl + rueda, + / − / 0 | Zoom de la línea de tiempo |
| Alt (arrastrando) | Apagar el imán por un momento |
| F1 | Acerca de Moviola |

En el **selector de archivos**: flechas, Inicio y Fin para recorrer; Enter abre; Retroceso o Alt + ↑ suben una carpeta; escribir las primeras letras salta a un nombre; Ctrl + A elige todos los archivos; Esc cancela.

---

## 27. Problemas frecuentes

**¿Moviola manda algo a internet?**
No. Todo se procesa en tu computadora. Solo se conecta si le pedís bajar un video de YouTube o buscar una versión nueva (o si aceptaste
que avise cuando la haya), y el instalador, para bajar las herramientas que elegiste. En el teléfono, también si le pedís bajar un modelo.

**¿Cuesta algo? ¿Tiene marca de agua?**
No y no. Es software libre ([ver abajo](#sobre-moviola)).

**El instalador parece colgado.**
Al final prueba que Moviola arranque, y la primera vez el antivirus revisa los archivos nuevos: puede tardar un par de minutos.
Esperá. Si pasaron más de cinco, el instalador sigue solo y avisa. El registro de la instalación queda en
`%TEMP%\moviola-instalacion.log`.

**Moviola se abrió en el navegador y no en su propia ventana.**
Pasa si falta el componente de Windows que dibuja la ventana (WebView2). Moviola se abre igual, como una ventana aparte de Chrome
o Edge, y funciona igual. Para tener la ventana propia, volvé a correr el instalador: ofrece instalar WebView2.

**En el teléfono las carpetas se ven vacías.**
Falta el permiso, o se eligió «Solo algunas». Ver el [capítulo 25](#25-moviola-en-el-teléfono-android).

**El video se ve pero no se puede reproducir.**
Es un formato que la ventana no reproduce directo. Esperá a que termine la barra *Preparando la reproducción*. Mientras tanto
podés moverte cuadro por cuadro.

**Un efecto no se ve en el visor.**
Algunos efectos solo se ven en el archivo exportado (la tarjeta lo avisa). Exportá con calidad *Liviana* para probar rápido, o
usá los botones *Ver… en este cuadro* que traen los efectos con IA.

**Un botón o un efecto dice que falta algo.**
Falta la herramienta que usa (whisper, un modelo de IA). Volvé a correr el instalador y elegí sumarla (en Linux,
`moviola-componentes`). **Acerca de** (la **i** de arriba, o **F1**) muestra qué encontró Moviola.

![Acerca de Moviola: qué herramientas encontró en la computadora](manual/09-acerca.png)

**La exportación con la placa de video falló.**
Moviola sigue sola con el procesador. Si pasa siempre, elegí **CPU** en el botón **Aceleración** o tocá **Volver a comprobar**.

**En Linux, no exporta y habla de FFmpeg.**
Tu sistema tiene un FFmpeg anterior al 6 (por ejemplo, Linux Mint 21). Hace falta Mint 22, Ubuntu 24.04 o más nuevo.

**Moviola se cerró de golpe.**
Al abrirla de nuevo, la pantalla de inicio ofrece **Recuperarlo**. Si algo falla, Moviola deja un archivo `ultimo-error.log` con los
detalles: si nos lo mandás, nos ayuda a arreglarlo.

**Encontré un error o se me ocurrió una mejora.**
¡Contanos! En https://github.com/diego-bertelli/moviola/issues podés abrir un pedido (hace falta una cuenta gratis de GitHub).

---

## Palabras raras, explicadas

| Palabra | Qué quiere decir |
|---|---|
| **Clip** | Un pedazo de video o de audio en la línea de tiempo |
| **Pista** | Una fila de la línea de tiempo (V1 = video, A1 = su sonido, A2… = audios extra; Video 2 y Video 3 = videos puestos encima) |
| **Cuadro / frame / fps** | Cada foto del video / cuántas fotos por segundo |
| **Clave / keyframe** | Un valor fijado en un momento; entre dos claves, el ajuste cambia de a poco |
| **Códec** | La forma en que se comprime el video o el audio (H.264, H.265, AV1, AAC, MP3…) |
| **Exportar** | Armar el archivo final con todos los cambios |
| **Recodificar** | Volver a comprimir el video al exportar; sin recodificar, se copian los pedazos tal cual |
| **Proxy** | Una copia liviana que se usa solo para mirar mientras editás |
| **Preset** | Una receta que hace varios pasos de una |
| **dB (decibel)** | La unidad del volumen |
| **LUFS** | El volumen como lo percibe una persona; las redes piden −14 |
| **Ducking** | Bajar la música automáticamente cuando alguien habla |
| **Pulso / BPM** | Cada golpe del ritmo de una música / cuántos pulsos hay por minuto |
| **Chroma key** | Quitar un fondo verde o azul y reemplazarlo |
| **LUT** | Un archivo con un «look» de color listo para aplicar |
| **Lottie** | Un formato de animaciones livianas, hechas con dibujos y no con video: un archivo `.json` |
| **Quemar subtítulos** | Dibujarlos sobre la imagen (no se pueden apagar) |
| **.srt / .vtt** | Archivos de subtítulos aparte, que se activan o no en el reproductor |
| **GPU / CPU** | La placa de video / el procesador |
| **IA (inteligencia artificial)** | Programas entrenados con muchos ejemplos; en Moviola corren en tu PC, sin internet |
| **whisper** | El programa libre que convierte la voz en texto |
| **FFmpeg** | El motor libre que lee, procesa y graba el video; Moviola está construida sobre él |

---

## Sobre Moviola

Moviola es **software libre** bajo la licencia **GNU GPL v3 o posterior**: la podés usar para lo que quieras, ver cómo está hecha,
cambiarla y compartirla, siempre que lo que compartas siga siendo libre. Se distribuye **sin ninguna garantía**.

La hicieron Diego Bertelli y Claude (Anthropic). Por debajo trabajan otros programas libres: FFmpeg, PyAV, pywebview, Pillow, NumPy,
ONNX Runtime, Python, whisper.cpp, yt-dlp y Deno, y los modelos de IA DeepFilterNet, Real-ESRGAN, RIFE, YuNet, RobustVideoMatting,
HT-Demucs, SAM 2 y Argos Translate. **Acerca de** muestra la licencia de cada uno.
