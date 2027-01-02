# Cambios

Formato: [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versionado: [SemVer](https://semver.org/lang/es/).

## [Sin publicar]

### Arreglado

- **Los textos sobre AV1 en el teléfono estaban desactualizados.** El manual decía que el teléfono no exporta en AV1; en un Poco X7 con la 2.2.1, «Exportar…» lo ofrece («MP4 · AV1»). Se exportó un video en AV1 en ese teléfono y se reproduce bien.

## [2.2.1] - 2027-01-02

### Arreglado

- **Abrir un video tarda mucho menos.** Para armar las miniaturas de la línea de tiempo se decodificaba el video entero, cada vez que se
  abría. Ahora se leen solo los cuadros clave, si están lo bastante juntos: las de cinco minutos grabados con un celular pasan de 45 s a
  menos de 6 en una máquina de dos núcleos. Los videos cortos, o con pocos cuadros clave, siguen como antes.
- **La reproducción ya no se traba con muchos cortes.** Pasaba desde la 2.2.0 en un video largo al que se le sacaron los silencios: en cada
  cuadro se comparaba el sonido de cada clip con toda la película. Ahora se hace una vez por cambio.
- **En el teléfono, los nombres de «Más» ya no se pisan** cuando son largos (en ruso, o con la letra del teléfono agrandada).
- **En Windows, lo que se baja de YouTube va a tu carpeta Videos de verdad**, aunque la hayas movido a otro disco o esté en OneDrive.

## [2.2.0] - 2026-12-31

### Agregado

- **Ecualizador de audio** de siete bandas, de 60 Hz a 12 kHz (±12 dB).
- **Efectos de voz:** robot, extraterrestre, niño, ardilla, monstruo, túnel y teléfono.
- **Elegir qué hace un audio cuando movés los clips.** En la pestaña **Clip**, con una música, una voz o un sonido separado elegido:
  **Va con el video** (acompaña a la imagen que tiene debajo, para no perder la sincronía, y sigue sonando si esa parte queda en negro) o
  **Fijo en la película** (no lo mueve ningún cambio de los clips; se ve con una chinche). Un audio nuevo arranca con la que corresponde:
  fijo si pasa por varios clips o acompaña a toda la película; con el video si entra en uno. «Sincronizar con el audio de la cámara»
  y «Separar audio» lo dejan con el video.

### Cambiado

- **Fotos guarda en la carpeta «Moviola»** de tus Imágenes (antes, «Aerografo»), igual que en el teléfono. Lo mismo la subcarpeta que se crea al procesar un lote. Las fotos que ya guardaste quedan donde estaban.
- En el teléfono, las herramientas de edición ya no van en una franja que se desliza de costado: quedan a la vista Dividir, Borrar, Deshacer y Rehacer, y el botón «Más» muestra todas las demás con su nombre. Si las dejás abiertas, la próxima vez siguen abiertas.
- **Los avisos de los efectos ya no confunden el visor con «Vista previa».** Decían «la vista previa todavía no lo muestra», y ese botón
  sí lo muestra. Ahora dicen que mientras se edita no se ve o no se oye, y mandan a «Vista previa». Donde la muestra no incluye el
  efecto («Mejorar la resolución»), no lo nombran.
- **Dos avisos nuevos.** Al agregar un efecto que no se ve ni se oye mientras se edita, manda a «Vista previa»; y al usar «Separar audio»,
  dice cómo guardar solo el audio. «Marcar uno en el visor», apagado, ahora dice por qué.
- **Los números de Fotos van con coma** («+0,60 EV»), como en el resto. En inglés, chino y japonés siguen con punto.
- **«Quitar el fondo verde o azul» saca una tela de verdad sin tocar nada.** «Cuánto se parece» venía en 0,15, que alcanza para el
  verde puro de un dibujo: de una tela común quedaba entre casi la mitad y todo. Ahora viene en 0,26. Lo que ya está puesto en un proyecto
  guardado no cambia.
- **Un audio que va con el video y cruza un corte se corta ahí** cuando esos dos clips se separan, igual que el sonido propio del video.
  Vale al cambiar clips de lugar, insertar, bajar a la principal, acortar o alargar, repetir y cambiar la velocidad. El que acompaña a un
  clip entero cambia de velocidad con él.
- **La velocidad y la repetición de un sonido separado ya no corren la película**: es un audio suelto, como la música.

### Arreglado

- En el modo Audio no había forma de escuchar los efectos antes de exportar. Ahora está «Vista previa» (y la tecla **P**): arma diez segundos desde el cursor, con los efectos como van a salir.
- En un proyecto de solo audio ya no aparece el cartel «Este video no tiene pista de audio».
- **Doble clic en una carpeta del selector ya no abre un archivo.** El primer clic entraba en la carpeta y el segundo elegía el archivo
  que había quedado debajo del mouse, y lo abría.
- **Fotos guarda en la carpeta «Imágenes» de verdad.** Usaba `Pictures`, dentro de la carpeta personal: con «Imágenes» en OneDrive, o en
  un Linux en castellano, la foto quedaba en otro lado. Lo que ya se guardó ahí no se mueve.
- **«Exportar…» no se cae a otra fila por un nombre largo.** El nombre del proyecto empujaba los botones; ahora se corta con «…». Si la
  ventana es angosta y no entra todo, los tres botones de la derecha bajan juntos y siguen a la derecha.
- **El tiempo total es el del video que se va a exportar.** Con una música más larga que el video contaba la música, y el archivo salía
  más corto que lo que decía la pantalla.
- **En el teléfono, la pantalla ya no habla de la computadora**, ni de soltar un archivo en la ventana, ni de la tecla Mayús para marcar
  un tramo de audio. Fotos invita a abrir una foto, no a soltarla.
- **Reproducir un audio invertido manda a «Vista previa»**, que es donde se oye, y no a unas flechas que en solo audio no están.
- **Exportar ya no pisa unos subtítulos que estaban** (`.srt` o `.vtt`) con el mismo nombre, tampoco si aparecen mientras se exporta.
- **Al terminar la película, un clic en otro lado ya no te devuelve el cursor al final.** Se veía en computadoras lentas.
- **El audio separado se escucha mientras editás.** Si se corría, o quedaba debajo de una foto o de otro video, el visor no lo hacía sonar (al
  exportar salía bien).
- **Reordenar clips ya no atrasa la música de fondo**, y tampoco insertar un clip al principio ni bajar uno a la principal.
- **Cambiar clips de lugar ya no falla con «se pisen» por culpa de un audio suelto**: si dos sonidos caen en el mismo momento, uno pasa a
  otra pista con los mismos ajustes (silenciada, «bajar cuando habla») y suenan los dos.
- **Un sonido puesto en el medio de un clip lo sigue** cuando ese clip cambia de lugar. Antes quedaba sobre el de al lado.

## [2.1.0] - 2026-12-25

Dejar un pedazo en negro, pasar clips de una línea a otra y transiciones entre pistas.

### Agregado

- **Saber si hay una versión nueva.** «Buscar actualizaciones», en «Acerca de», lo pregunta a GitHub y ofrece abrir la página de
  descarga. Y si se acepta, Moviola lo mira sola al abrirse, como mucho una vez por día, y avisa en la pantalla de inicio. Ese aviso
  arranca apagado. No baja ni instala nada.
- **Dejar un pedazo en negro sin correr lo que sigue.** «Borrar y dejar negro» (o Mayús+Supr) saca el clip elegido, o el tramo
  marcado, y su lugar queda negro y callado; «En negro solo la imagen» deja que el sonido siga. Ese negro se puede llenar soltando
  otro clip o tirando de un borde, sin que nada se corra, y «Cerrar el hueco» lo saca. Un proyecto que tiene uno se guarda como
  versión 5: la 2.0 dice que es de otra versión.
- **Pasar un clip de una línea a otra.** Un clip de la pista principal se lleva a «Video 2» o «Video 3» arrastrándolo, o con «Pasar
  encima»: va con su sonido y su lugar queda en negro. Y al revés, «Bajar a la principal»: entra en el negro, o en el corte más
  cercano. En el teléfono, con los botones.
- **Transiciones entre pistas.** Un video puesto encima puede entrar y salir con una transición contra lo que se ve debajo: disolvencia,
  fundido por negro o por blanco, granulado, deslizar, cortina o círculo. El sonido las acompaña, y en el visor se ven mientras pasa el
  cursor. Un proyecto que tiene una también se guarda como versión 5.

### Cambiado

- **«Borrar» ahora se llama «Borrar y juntar»** cuando corre lo que sigue, para distinguirlo de «Borrar y dejar negro».
- **La voz de un video puesto encima ahora cuenta como voz.** Donde el video de abajo no tiene sonido, los subtítulos y la edición por
  texto transcriben el de encima, y «Silencios…» busca ahí las pausas. «Bajar la música cuando habla» también baja con esa voz.

### Corregido

- **«Acortar pausas» ya no corta un video puesto encima.** Una pausa de la voz donde sonaba otro video se acortaba igual y se llevaba
  un pedazo. Ahora esas pausas quedan como están.
- **Un proyecto con el audio separado ya no puede quedar imposible de abrir.** Si se separaba el audio de un video, se lo corría
  apenas para emparejarlo y después se cortaba, las dos mitades del audio podían quedar pisadas por milésimas. Se guardaba sin
  quejas, y al abrirlo Moviola decía que estaba dañado. Los proyectos que quedaron así ahora se abren, arreglados.
- **«Bajar la música cuando habla» ya no deja la película sin música al final.** Si el sonido del video terminaba antes que la
  imagen (la película cierra con una foto o con un video sin sonido), la música se cortaba ahí al exportar. Pasaba desde la 1.1.
- **Repetir un clip ya no llena la memoria al exportar.** Con el mismo pedazo de un video en dos lugares de la película, FFmpeg lo
  leía una vez y guardaba todos sus cuadros hasta que le tocaba al segundo: 90 MB por cada segundo de video en 1080p. Un clip de
  un minuto repetido pedía más de 5 GB. Ahora cada lugar lee su pedazo. Lo exportado es idéntico. Pasaba desde la 1.1.
- **Un fundido a blanco o una transición ya no cambian el color del resto del clip.** El fundido a blanco corría un poco los colores
  del clip entero, y una transición ablandaba el color de los dos clips que une, también lejos del corte. Se notaba apenas, en bordes
  de colores fuertes. Ahora, fuera del fundido o de la transición, la imagen queda igual que en el video original. Pasaba desde la 1.1.

### Seguridad

- **El instalador de Windows se arma sin ninguna ruta de la computadora donde se hizo**, y el armado se frena si encuentra una en
  cualquier archivo.

## [2.0.0] - 2026-12-24

Un video encima de otro.

### Agregado
- **Un video encima de otro.** «Poner encima» (panel Archivos) pone un video sobre lo que hay en la línea roja, en una pista
  nueva («Video 2»; si ahí ya hay otro, «Video 3»), sin correr nada: mientras dura, tapa lo de abajo. En la pestaña Clip, «Lugar
  en la imagen» lo deja **en un recuadro** (la cara en una esquina, un detalle sobre la toma general), en una de las nueve
  posiciones o arrastrándolo en el visor, con tamaño, margen y opacidad. El lugar, el tamaño y la opacidad se animan con claves,
  y con «Pegar a un objeto» el recuadro sigue a algo que se mueve en el video de abajo. Entra con su sonido, que se suma al de
  abajo y va en una pista aparte de la música; «Silencios…» no corta donde ese video suena. Es un clip suelto, como la música:
  se mueve, se recorta y cambia de velocidad sin correr lo demás, y lleva fundidos que dejan ver lo de abajo. Si se graba
  delante de un fondo verde o azul, «Quitar el fondo verde o azul» ofrece poner atrás «El video de abajo». Si lo de arriba sigue
  después del final de la pista principal, la película se alarga y esa parte sale sobre negro. Son tres pistas de video como
  mucho (la principal y dos encima); en el teléfono se arma una encima, y un proyecto con dos se abre, se edita y se exporta
  igual. Se ve en el visor mientras se edita y sale igual al exportar, en la vista previa y en un GIF. **Un proyecto con un
  video encima de otro no se abre en Moviola 1.7 o anterior**; los demás se siguen abriendo.

### Cambiado
- **Con muchos carriles en una pantalla baja, el visor ya no se queda sin lugar.** La línea de tiempo crece con cada pista (la
  música, otra voz, un video encima) y el visor se quedaba con lo que sobraba: con seis carriles, en la ventana con que Moviola se
  abre en una portátil de 1366 × 768, le quedaban unos 50 píxeles de alto. Ahora el visor tiene un piso (unos 140 en esa
  pantalla) y, si los carriles no entran en lo que queda, se desplazan hacia abajo dentro de su panel. El piso nunca es más
  que lo que le queda al visor con un video solo: la película y su audio se ven siempre enteros, y en una ventana chica los
  carriles de más (la música, un video encima) ya no achican el visor: son los que se desplazan. Con pocos carriles o una
  pantalla más grande no cambia nada; en el teléfono y en pantallas táctiles tampoco.
- **Cambiar la velocidad de la música, o repetirla, ya no corre el resto de la línea de tiempo.** Antes, hacerle eso a un clip de
  una pista de audio extra corría todo lo que venía después, en todas las pistas, y dejaba un hueco en el video. Ahora la música
  cambia de largo en su lugar; si al alargarse pisa al clip que le sigue en su pista, Moviola avisa y no lo hace.

### Corregido
- **Una música (o cualquier audio extra) a otra velocidad se escucha a esa velocidad mientras se edita.** Antes, al reproducir en
  el visor sonaba a velocidad normal, corrida respecto de lo que salía al exportar. El archivo exportado siempre estuvo bien.
- **La barra de desplazamiento de la línea de tiempo ya no aparece sola.** Con la línea de tiempo ajustada a lo ancho
  («Ajustar»), llevar el cursor al último cuadro, tirar del borde del último clip o arrastrar un clip hasta pasarse del final
  hacía aparecer una barra debajo de los carriles, y la línea de tiempo cambiaba de alto por un momento. Pasaba donde las barras
  de desplazamiento ocupan lugar (en Windows; en Linux, con las barras superpuestas desactivadas): la cabeza del cursor, el
  cartel con los segundos o el clip que se arrastra asomaban unos píxeles por la derecha de los carriles. Lo que asoma ya no
  cuenta para desplazar.
- **En el teléfono, «Video», «Audio» y «Fotos» se tocan sin apuntar.** Esos tres botones de la barra medían 21 píxeles de alto;
  ahora miden 44, como los demás. También se agrandó el de «Acerca de», que era angosto.

### Cambios internos
- **Un video encima de otro, por dentro.** El proyecto admite dos pistas de video más (`V2` y `V3`), el exportador las compone y
  la API las ofrece. Un proyecto de una sola pista se exporta exactamente igual que antes. Cuatro pruebas nuevas (`prueba_pistas`,
  `prueba_pistas_exportar`, `prueba_pistas_api` y `prueba_pistas_app`) lo miden en el modelo, en el archivo exportado cuadro por
  cuadro, por la API y en la ventana, y los proyectos de referencia suman el primero del formato 4 (`dos-pistas`). En la página,
  la línea de tiempo puede seguir después del final de la pista principal (el «tramo negro»), y lo de las pistas de arriba se ve
  en el visor en capas aparte (`web/capas.js`).

## [1.7.0] - 2026-12-24

Cortar al compás de la música, y stickers y carteles que se mueven.

### Agregado
- **En el teléfono, «Buscar en otra app…» deja elegir varios archivos de una vez** donde se pueden sumar varios (por ejemplo,
  en «Video con fotos»). Antes entraba uno por vez.
- **El idioma se elige en la pantalla de inicio**, arriba a la derecha. Antes había que encontrarlo en «Acerca de», que sigue estando.
- **Animación encima: stickers y carteles que se mueven (Lottie).** Un efecto nuevo pone sobre el video una animación Lottie (`.json`):
  se elige el archivo y se ubica como el logo (las nueve posiciones o arrastrándola en el visor), con tamaño, opacidad, tramo en que
  aparece y claves. Con «Pegar a un objeto» sigue a algo que se mueve en el video, también como el logo. «Repetir mientras se ve» la
  vuelve a empezar cuando termina; sin eso pasa una vez y queda en su último cuadro. Se ve
  en el visor mientras se edita y sale igual al exportar, en la vista previa, en un GIF y con los presets. La primera vez que se exporta a
  un tamaño, Moviola la prepara («Preparando la animación…»): dibuja sus cuadros y los guarda para las veces siguientes. Abre las
  animaciones que traen todo adentro; las que usan expresiones, imágenes o letras de afuera, o un paquete `.lottie`, no, y dice por qué.
  Las dibuja lottie-web 5.13.0, que va dentro de Moviola (licencia MIT). **Un proyecto que usa una animación no se abre en Moviola 1.6 o
  anterior**; los demás se siguen abriendo.
- **Ritmo: cortar al compás de la música.** Con un clip con sonido elegido, «Buscar el ritmo» (pestaña Clip, sección «Ritmo») marca cada
  pulso de la música en la línea de tiempo y dice a cuántos pulsos por minuto va. Con el imán prendido, el cursor y los bordes de los clips
  se pegan a esas marcas, así que los cortes caen justo en el pulso. «Mitad» y «Doble» corrigen el error típico de un detector (marcar al
  doble o a la mitad), y con «Poner o sacar una marca en el cursor» (tecla M) se corrige una sola o se marca a mano mientras suena. Las
  marcas siguen al clip si se lo mueve o se lo corta, se guardan con el proyecto y no cambian lo que se exporta: un Moviola anterior abre
  el proyecto igual, sin mostrarlas. El análisis es código propio (numpy), sin modelos ni descargas; busca en clips de 5 segundos a 20 minutos.

### Corregido
- **Seguridad: el archivo de un efecto en una carpeta de red ya no se consulta.** Un proyecto ajeno podía traer el logo, la LUT o la
  imagen de fondo de un efecto apuntando a una carpeta de red (`\\servidor\recurso`). Al mostrar el logo en el visor, al ver cómo queda
  «Quitar el fondo» o al exportar, Moviola preguntaba si ese archivo existía, y en Windows esa sola pregunta ya presenta la sesión ante
  ese servidor. Ahora no pregunta: el proyecto se abre, el visor no muestra ese archivo y exportar avisa cuál es, para copiarlo a la PC
  y elegirlo de nuevo. Elegir para un efecto un archivo de una carpeta de red tampoco se puede. La regla ya valía para los videos, los
  audios, las fotos y las animaciones.
- La ayuda de teclas de abajo del visor decía «cómo queda» para la tecla P; ahora dice «vista previa», como el botón.
- **En el teléfono, Moviola arranca en el idioma del teléfono.** La aplicación de Android no le pasaba el idioma y arrancaba siempre en
  castellano. Lo encontró una persona que la instaló con el teléfono en alemán. Si el idioma del sistema no es uno de los diez que
  trae, ahora arranca en inglés, en el teléfono y en la computadora (antes, en castellano).
- **Los botones de la pantalla de inicio** se encimaban o se salían de la tarjeta en casi todos los idiomas. La tarjeta es un poco más
  ancha y un nombre que no entra va en dos renglones.
- **Windows: con el «Tamaño del texto» de Accesibilidad agrandado, la ventana se abre más grande.** Ese ajuste agranda todo lo de
  adentro de Moviola, y la ventana se abría igual que siempre: con el texto al 144 %, en una pantalla de 2560 × 1440, entraba la
  mitad y el visor quedaba diminuto. Ahora la ventana crece en la misma proporción, hasta donde da la pantalla. Además, con
  más de un monitor se abre en el que tiene el puntero y con un tamaño que entra en ese; antes se calculaba siempre para el principal.
- **Español (neutro).** Unas cincuenta frases trataban de «vos» en lugar de «usted», y otras tantas mezclaban «bajar» con
  «descargar», «sacar» con «quitar» o «placa» con «tarjeta de video». Ahora todas tratan de «usted» y usan una sola palabra para
  cada cosa. El español rioplatense no cambia.

### Cambios internos
- El `.deb` lleva adentro la fecha del último commit en lugar de la hora en que se arma: armado dos veces desde el mismo commit sale
  idéntico. `python construir_deb.py --comprobar archivo.deb` compara un paquete ya armado (el publicado) con el código, archivo por archivo.

## [1.6.0] - 2026-12-22

Claves con curvas, «Vista previa», reverberación y efectos de sonido vintage.

### Agregado
- **Claves con curvas.** Entre una clave y la siguiente el valor ya no va solo en línea recta: con la línea roja sobre una clave se elige
  «Suave al empezar», «Suave al terminar», «Suave en las dos puntas» o «Resorte» (se pasa un poco y vuelve, sin salirse del tope del ajuste).
  La curva se ve dibujada en la fila de claves del clip, en la vista previa y sale igual al exportar. **Un proyecto que usa curvas no se abre en
  Moviola 1.5 o anterior**; los que no las usan se siguen abriendo.
- **«Vista previa»: una muestra corta del resultado de verdad.** Un botón arriba (o la tecla P) arma unos 5 segundos desde el cursor con el exportador real,
  así que se ven los efectos, las transiciones, los fundidos y los subtítulos como van a salir, sin exportar todo. Se puede cancelar y no guarda nada.
  Si el tramo tiene efectos de inteligencia artificial, antes avisa cuánto puede tardar (se ajusta con lo que tarda cada computadora).
  «Mejorar la resolución (IA)» no va en la muestra: el cuadro lo dice y al exportar se aplica.
- **Efecto de sonido «Reverberación»**: como si sonara en una pieza, un salón o una iglesia, con cantidad, duración y brillo.
- **Dos efectos de sonido «vintage»: «Disco de vinilo»** (fritura, golpe en cada vuelta, soplido y antigüedad) **y «Radio AM»** (finito, en mono,
  con estática y la señal que va y viene). El ruido se genera al exportar, sin archivos de audio, y sale igual cada vez.

### Corregido
- **En Linux, la música agregada no sonaba al reproducir en la vista previa** (sí al exportar). Pasaba casi siempre que la reproducción
  arrancaba en un punto distinto de donde había quedado el video.
- **En Linux, al reproducir cerca del final el video corría pero el cursor quedaba quieto** y el botón seguía en «reproducir», hasta que
  terminaba y el cursor saltaba al último cuadro.

## [1.5.6] - 2026-12-20

Un arreglo en la descarga de YouTube (Windows y Linux).

### Corregido
- **La descarga de YouTube ya no falla con títulos que traen «|», emojis u otros símbolos.** El video se bajaba, pero yt-dlp borraba esos
  caracteres al informar el nombre del archivo, Moviola no lo encontraba y mostraba «No se pudo bajar el video» seguido de la ruta. Ahora se
  le pide que la escriba en UTF-8. El teléfono no tenía el problema.

### Cambios internos
- **`PUBLICAR.md`: antes de publicar hay que bajar un video de YouTube de verdad,** con un título con símbolos. La suite usa un yt-dlp de
  mentira y no ve este tipo de falla.

## [1.5.5] - 2026-12-19

Saltar de corte en corte con las flechas, y arreglos en el selector de Linux y en el teléfono.

### Corregido
- **Linux: las nubes montadas con rclone, s3fs y gcsfuse tampoco entran al selector** (se sumaron a cifs, nfs, sshfs y davfs). Abrir un
  archivo ahí lo baja entero, igual que con OneDrive en Windows.
- **Linux: un montaje de red adentro de una carpeta común ya no se puede recorrer.** El filtro solo miraba las carpetas de partida
  (`/mnt`, `/media/$USER`, `/run/media/$USER`): un montaje remoto metido adentro de una de ellas (o de la carpeta personal) se veía y se
  abría entrando por la de arriba, con miniaturas. Ahora esa carpeta no se muestra, no se entra, y lo que tiene adentro no se puede
  elegir ni pedirle la miniatura (tampoco por un atajo). La lista de montajes se lee cada 2 segundos como mucho.
- **Teléfono: «Ver la licencia» ahora se lee en el mismo cuadro de «Acerca de».** El archivo vive en la carpeta privada de la app y ninguna otra 
  app puede abrirlo, así que el botón no hacía nada útil. Un segundo toque la esconde.
- **Teléfono: el cuadro de exportar usa el alto que de verdad se ve** (`dvh` en vez de `vh`), para que el cartel no quede cortado detrás de
  la barra del navegador.

### Agregado
- **Flechas ↑ y ↓: saltar de corte en corte.** Con un proyecto abierto, ↑ lleva el cursor al principio del corte anterior (desde adentro de un clip, al principio de ese mismo clip) y ↓ al del siguiente; en el último corte, ↓ va al último cuadro. Sirve para revisar uno por uno si cada corte quedó bien. No hacen nada mientras escribís en un campo o hay un cuadro abierto (opciones, exportar). Están en la ayuda de teclas bajo el visor, en el manual y en los diez idiomas.

### Cambios internos
- **Pruebas: una colección de proyectos de referencia.** `pruebas/proyectos_referencia/` guarda cinco `.moviola` (cortes, velocidad y
  reversa, claves, transición y uno con el formato viejo) con la huella de lo que tienen que exportar, y `prueba_proyectos_referencia`
  los abre, los guarda, los vuelve a abrir y los exporta. Es la red de seguridad antes de tocar el formato (curvas en las claves, varias pistas).
- **El corredor de pruebas (`pruebas/correr_todas.py`) cuenta las pruebas que se saltean.** Una prueba que no corrió entera porque falta algo
  de esa computadora (`prueba_descarga_android` sin `yt_dlp`) ya no sale como FALLA: sale como SALTEADA, con el motivo, y el resumen dice
  «SIN FALLAS; SALTEADAS (no corrieron): …». Una que pasa saltando una parte sale como «OK (1 parte salteada)». Una que dice SALTEADA pero
  sale con error sigue siendo falla. Lo prueba `prueba_corredor`.
- **Las pruebas de la interfaz adaptable miden lo que dicen.** En una pantalla con escala del 125 %, `window.resize` daba una página de 300 px
  cuando se pedían 390: las pruebas de celular y de ventana chica probaban pantallas más angostas que las del nombre, y por eso fallaban «de
  siempre» en Windows. El ayudante `pruebas/ventana_css.py` mide y corrige hasta que la página mida lo pedido. Con eso pasan las tres
  (`prueba_adaptable_app`, `prueba_acerca_app`, `prueba_selector_app`) y la tablet de 768 px se prueba con las columnas que tiene de verdad
  (se suma una tablet chica de 744 px para el diseño apilado). `prueba_android_simulado` ya no escribe una carpeta `~` dentro del
  repositorio al correr en Windows, y `prueba_selector` prueba el atajo al montaje también en Windows (con una unión) y avisa si lo saltea.
- **`LICENCIA.md` dice la licencia de los pesos de cada modelo de inteligencia artificial**, no solo la de los programas: qué declara la
  ficha de cada uno, qué no dice y qué sigue sin confirmar (U²-Net, Real-ESRGAN y RIFE). Se sacaron además importaciones sin usar de siete
  pruebas.

## [1.5.4] - 2026-12-18

Arreglos de la auditoría de la 1.5.3 en Linux (el selector de archivos). Sin funciones nuevas.

### Corregido
- **Seguridad del selector de archivos (Windows): una ruta de red no se resuelve.** El selector preguntaba a Windows qué había detrás
  de la ruta (`realpath`) y recién después rechazaba las rutas de red (`\\servidor\recurso`). Preguntar ya hace que Windows se conecte con
  ese servidor y le mande las credenciales de la sesión, y una ruta así podía llegar escribiéndola o pegándola en la barra de la ruta, o
  soltando un archivo. Ahora se rechaza antes de consultarla.
- **Windows: abrir una carpeta de OneDrive ya no baja todo lo que tiene en la nube.** Con «Archivos a petición», un archivo que nunca se
  abrió en esa computadora está solo en la nube y leerlo lo baja entero; el selector pedía la miniatura (y la duración de los audios) de
  cada uno que se veía. Ahora, los archivos marcados como «sin conexión» (los atributos de OneDrive) no se leen: se ven con una nube y
  la aclaración «En la nube: se baja al abrirlo», y se abren igual. Lo mismo en «Abiertos hace poco».
- **Linux: lo montado por la red ya no entra al selector.** Una carpeta de `/mnt`, `/media/$USER` o `/run/media/$USER` que en
  realidad es un recurso de red (cifs, smb3, nfs, nfs4, sshfs, davfs…, según `/proc/self/mounts`) se salteaba solo en Windows. Ahora
  tampoco aparece en Linux, ni un atajo que lleve a uno: Moviola no abre archivos por la red y recorrerlos con miniaturas era lento.

### Cambios internos
- **`PUBLICAR.md`: la suite de Linux es obligatoria antes de etiquetar,** sobre el mismo commit que se etiqueta. Con la 1.5.3 los defectos de
  las rutas de red y los montajes los encontró la auditoría en Ubuntu, no la suite de Windows.

## [1.5.3] - 2026-12-18

### Agregado
- **Solo audio: efectos sobre un tramo.** Se marca un tramo (con Entrada y Salida, o con Mayús + arrastrar sobre la onda) y se le aplica
  Silencio, Fundido de entrada o de salida, Normalizar (el pico queda en −1 dB, medido a la frecuencia original), Invertir, o subirle o
  bajarle los dB. Cada efecto parte el audio en los bordes del tramo, cambia solo lo de adentro y se deshace de un solo paso.
- **Solo audio: zoom real en la forma de onda.** Con **+** y **−**, la rueda del mouse (con Mayús se desplaza) o las teclas **+**, **−**
  y **0**, la onda grande se acerca hasta ver la forma de cada ciclo. Antes se dibujaba con 2000 picos de todo el archivo (en un audio de
  una hora, cada columna resumía casi 2 segundos) y acercar no mostraba nada nuevo. Ahora, al acercarte, el programa calcula la onda
  solo de ese tramo. Con dos dedos se pellizca la onda: acerca, aleja y desplaza, y el instante que estaba entre los dedos sigue entre los dedos.
  Un audio estéreo se dibuja en dos carriles (izquierdo arriba, derecho abajo).
  Una regla de tiempo arriba (de horas a milésimas, según el zoom) y una barrita debajo, que muestra qué parte se ve y sirve para
  moverse. Al reproducir, la onda sigue al cursor.
- **Windows y Linux: el selector de archivos de Moviola.** Cada «Elegir…» (abrir, varios archivos, carpeta, guardar, exportar) abre
  el mismo selector que el teléfono, con miniaturas, en lugar del cuadro del sistema. Empieza en las carpetas de siempre (Escritorio,
  Documentos, Videos, Imágenes, Música y Descargas, con la ruta que da Windows, o las de `user-dirs.dirs` en Linux), en los discos con
  su letra y su nombre y en lo que esté montado, más la carpeta del proyecto abierto. **Usar el selector del sistema…** pasa el mismo
  pedido al del sistema, y **Acerca de** tiene una casilla para dejarlo fijo. No recorre unidades de red, ni lo oculto o de sistema, ni
  nada que se salga de esas carpetas (en Windows se comparan sin distinguir mayúsculas y se resuelven las uniones de carpetas). Avisa
  los nombres que Windows no acepta (`CON`, `NUL`, `COM1`…) y las rutas de más de 259 letras. Una carpeta con miles de archivos se
  dibuja de a tandas. Las fotos HEIC y las RAW de cámara (DNG, CR2, NEF, ARW…) también tienen miniatura, sacada de la imagen que
  traen adentro; un audio muestra su tapa o, si no tiene, una nota con lo que dura. En la PC se maneja con el mouse y el teclado: un clic marca
  y el doble clic (o Enter, o «Abrir») abre; las flechas, Inicio y Fin recorren la lista; Retroceso o Alt + flecha arriba suben;
  escribir el principio de un nombre salta a él; Mayús + clic y Ctrl + A eligen varios; la ruta de arriba se puede escribir o
  pegar; los archivos se ordenan por fecha, nombre o tamaño y se ven en cuadrícula o en lista; y un archivo que se suelta sobre el
  selector se marca en su carpeta en lugar de abrirse en el editor que está detrás.
- **«Abiertos hace poco» con miniaturas.** Cada video de la lista de la pantalla de inicio muestra un cuadro, cada proyecto el cuadro donde
  empieza su primer clip, y cada audio su tapa (o, si no trae, el dibujo de su onda). Si el video de un proyecto ya no está, la
  miniatura lo marca con un «?». En el teléfono la carpeta se lee simple («Cámara» en vez de `/storage/emulated/0/DCIM/Camera`). Solo se arma
  la miniatura de un archivo que está en esa lista.
- **Android: «Bajar ahora» donde falta un modelo de IA.** Donde una función avisa que le falta su modelo (efectos, exportar,
  marcar un objeto, y en Fotos quitar el fondo, elegir un objeto y borrar) hay un botón que lo baja ahí mismo, con su peso. Un
  puntito en **Acerca de** avisa que hay funciones sin bajar, hasta que se abre la lista una vez.
- **Android: las letras de los diseños de texto.** La app trae Noto Sans, Gelasio, Anton y Oswald, con versión y suma fijas:
  los títulos con esas letras salen igual que en la computadora.

### Cambiado
- **Android: «Quitar el fondo (IA)» solo en clips de hasta 10 segundos.** En un teléfono, un clip de 17 s tardó 4 o 5 minutos;
  uno más largo se rechaza antes de empezar, con el motivo y qué hacer. En la computadora no cambia nada.
- **Android: «Separar voz y música» avisa cuánto tarda** (en un teléfono, unas 4 veces la duración del audio).
- **Android: la barra de herramientas muestra el nombre de cada botón**, y una flecha en el borde avisa que sigue hacia la
  derecha (Subtítulos, Silencios y Por texto quedaban fuera de la vista sin que se supiera).
- **Android: el panel de Aceleración y el diálogo de Exportar entran en la pantalla** del teléfono parado, y la carpeta de
  salida se lee simple. El aviso de la IA al exportar dice «La IA trabajó con el procesador, y por eso tardó más».
- **Los teléfonos de 32 bits quedan afuera**, dicho en el manual (Android ya avisa al instalar que no es compatible).
- **Las descargas del APK, todas con suma:** numpy, pillow y sus dependencias se instalan de ruedas comprobadas por SHA-256, sin
  ir a internet, y el modelo de caras se baja de un commit fijo (ya no de la rama `main`).
- **Los autores dicen «Claude (Anthropic)»**, sin el nombre de un modelo: trabajaron varios.

### Corregido
- **El codificador del teléfono no depende de la versión de Android.** La 1.5.2 decía que desde Android 15 no anda; en un Poco X7
  con Android 16 anda (un minuto en 1080p, en menos de 20 s). El aviso, cuando un teléfono no lo deja usar, ya no culpa a
  Android 15.
- **Fotos: una foto con el EXIF roto se abre igual**, sin esos datos (una foto de la cámara de un teléfono daba
  «ZeroDivisionError»). Si una foto no se puede abrir, el aviso dice dónde falló.

## [1.5.2] - 2026-12-16

### Agregado
- **Android: las funciones de IA.** Tapar o difuminar caras, quitar el fondo de un video, seguir un objeto, separar la voz de la
  música, y en Fotos quitar el fondo, elegir un objeto y borrar. La app trae ONNX Runtime para Android (1.32.0, la misma versión
  que Linux) y cada modelo se baja aparte desde **Acerca de Moviola → Bajar funciones de IA…**, con la misma dirección, tamaño y
  suma que el instalador. La telemetría de ONNX Runtime se saca de la app y se apaga.
- **Android: exportar con el codificador del teléfono.** Con *Aceleración → GPU*, el teléfono exporta en H.264 (y en H.265 si
  puede) con su codificador (MediaCodec), mucho más rápido que con el procesador. Moviola lo prueba en cada teléfono y solo lo
  usa si anda y la imagen sale bien. Hasta Android 14: desde Android 15, Android no deja que un programa aparte lo use.
- **Android: limpiar la voz (experimento).** La app puede traer DeepFilterNet (la misma versión que la computadora, con su modelo
  adentro), armado con el NDK. Si la receta no sale en un teléfono, esa versión va sin él y la función avisa, como hasta ahora.
- **Android: H.265 en los teléfonos de 64 bits.** x265 no armaba con su ensamblador de ARM; ahora la receta lo arma sin él (más
  lento), y la corrida de Actions lo comprobó.
- **Android: el selector de archivos muestra miniaturas.** Era una lista de nombres, y en un teléfono no había forma de saber
  cuál de los «VID_2026…» era el que se buscaba. Ahora las fotos y los videos se ven en cuadrícula, con su miniatura, el peso y
  la fecha, **los más nuevos primero** (un botón los pasa a orden por nombre). Las miniaturas se piden solo para lo que se ve
  y quedan guardadas. Desde Android 10 las arma el teléfono; si no puede, el FFmpeg de la app. En el teléfono el selector usa
  todo el alto de la pantalla, y la aclaración del permiso aparece solo cuando no se ve ningún archivo.
- **Android: más formas de llegar a un archivo.** El selector suma **Memoria del teléfono** (capturas, WhatsApp, lo de otras
  apps), **Tarjeta SD** y **Recibidos**, y un botón **Buscar en otra app…** que abre el selector de Android para lo que está en
  la nube o en otra app y para traer un proyecto `.moviola` de la computadora. Desde la galería o un gestor de archivos,
  **Compartir** y **Abrir con** → Moviola abren el archivo.
- **Android: dos dedos acercan y alejan la línea de tiempo**, y en el modo Fotos ya se puede sumar una imagen como capa o como
  fondo.
- **Android: el FFmpeg de la app, casi completo.** Convierte videos HDR, lee AV1, estabiliza, cambia el tono de un audio y exporta
  en WebM, Opus y OGG (zimg, dav1d, vid.stab, Rubber Band, libvpx, Opus y Vorbis). **Todavía no exporta en AV1** (SVT-AV1 no se
  enlazó con el NDK); la app solo ofrece lo que su FFmpeg trae. Exporta en H.265 con x265 (en los teléfonos de 64 bits sin
  su ensamblador, más lento).
- **Android: se puede bajar un modelo de subtítulos mejor.** En *Subtítulos → Cambiar el modelo…*: el Mediano o el Grande (el de
  la computadora). Se bajan con la misma dirección fija y la misma suma SHA-256 que usa el instalador, la descarga se retoma si se
  corta, y se pueden borrar. El modelo chico sigue viniendo en la app.
- **Android: el modo Fotos abre HEIC y RAW.** Las decodifica el teléfono (Android 9 o más nuevo): HEIC/HEIF, DNG y los RAW que
  ese teléfono entienda. En la computadora, una HEIC sin `pillow-heif` instalado ahora dice qué falta en vez de «no pude abrir».
- **Android: una prueba que mira la página dentro de la app.** `android/probar_webview.py` se conecta al WebView del APK de
  prueba en el emulador y, con toques, abre el selector, mira la miniatura, elige un video y lo reproduce, con capturas. La
  prueba que había habla solo con el servidor. En Actions todavía avisa sin frenar, hasta verla pasar una vez.

### Arreglado
- **Las barras de avance de transcribir, traducir, editar por texto y los presets no se llenaban:** el riel se veía vacío hasta
  el final y el avance solo estaba en el texto (la regla de estilo existía solo para las de exportar, YouTube y Fotos). Ahora
  vale para cualquier riel.
- **Android con un WebView viejo: la página no cargaba.** Un teléfono sin actualizar (el emulador de Android 10 trae Chrome 74) no entiende `??` ni `?.`, y `i18n.js` y la página del modo Fotos fallaban enteros («Unexpected token ?», después `window.t is not a function`). Se escribieron de otra forma, y `prueba_sintaxis_vieja` falla si vuelven a aparecer.
- **Bajar un modelo de subtítulos y cancelar dejaba el archivo a medias en Windows**, porque se lo intentaba borrar con el
  archivo todavía abierto. Ahora se cierra y después se borra. (Hoy solo se baja desde Android; lo notó la prueba en Windows.)

## [1.5.1] - 2026-12-15

### Arreglado
- **Frases que quedaban en castellano** con Moviola en otro idioma: 109 que el programa muestra y la lista no tenía, entre
  ellas «Detener», los avisos de lo que le falta a FFmpeg, los de YouTube y los del modo Fotos. Varias eran datos dentro de
  otra frase, que quedaba mitad traducida. La lista se armaba con lo que las pruebas de ventana llegaban a mostrar;
  `prueba_frases` ahora lee el código y falla si una frase para la persona no está en la lista.
- **Linux: arrastrar un archivo a la ventana ahora lo abre.** Antes salía «Desde el navegador no puedo leer la ruta…», y en el
  modo Fotos la ventana entera se iba a mostrar el archivo. Anda sobre la ventana, sobre el panel «Archivos» y en el modo
  Fotos, sin tocar la política de seguridad de la página. Si no se puede leer la ruta, el aviso ya no habla del navegador.
- **Android: el APK que se publica ya no es de depuración.** Sale de la variante `release` de Gradle, con la misma firma fija:
  sin `debuggable` y con las herramientas de depuración del WebView apagadas, así que desde otra computadora no se puede abrir la
  página de Moviola con `chrome://inspect`. Actions lo comprueba con `aapt2` en cada armado. El APK de depuración queda solo
  para la prueba del emulador.
- **«Crear un proyecto»:** la barra de avance ahora llega al final cuando se suman fotos a un video; «Detener» apenas aparece
  el cartel ya frena (antes había que tocarlo de nuevo); y una foto HEIC o RAW elegida junto con otros archivos se deja afuera
  y se avisa, en vez de abrirla en Fotos y descartar el resto en silencio.
- Los modelos de whisper se bajan de una revisión fija del repositorio y no de «main» (cada archivo ya se comprobaba por su
  SHA-256). En el modo Fotos de Linux, los componentes ya no se llaman «Aerografo».
- **Windows: el cartel «Soltá el video acá» se quedaba puesto** después de soltar un video (también en la 1.5.0). Ahora se esconde con el primer movimiento del mouse.
- **Windows: soltar archivos sobre el panel «Archivos» los suma al proyecto**, como en Linux (antes salía «Desde acá no puedo leer
  la ruta…»). Soltarlos en cualquier otro lado abre el primero, como siempre. Se suman todos los que se sueltan.
- El instalador de Windows ya no nombra «Aerografo» (dice «modo Fotos», en los diez idiomas), y la línea de autores es la misma
  en todos lados: «Diego Bertelli y Claude (Anthropic)». En francés, la frase de «Para transcribir…» concuerda cuando faltan dos cosas.
- El `CHANGELOG` de la 1.5.0 ya no dice «en prueba» para Android.
- Código sin uso sacado (`tamano_salida`, `EXT_AUDIO` de `exportar.js`, dos reglas de estilo y una clase). La prueba de
  descargas ya no abre el gestor de archivos de verdad.

## [1.5.0] - 2026-12-14

### Agregado
- **Moviola en Android:** un APK para Android 7 o más nuevo, de 64 bits, que acompaña a la versión. Edita video, audio
  y fotos, subtitula sin internet y baja de YouTube. Las demás funciones de IA todavía no están, y tampoco abre HEIC ni RAW,
  convierte HDR o AV1 ni estabiliza (la lista completa está en el manual). El emulador de GitHub lo prueba en
  Android 10 y 14.
- **Modo Fotos.** Un editor de fotos dentro de Moviola: luz, color, detalle, recortes, capas, quitar el fondo, elegir un objeto,
  borrar, agrandar con IA y procesar carpetas enteras. Abre también HEIC (iPhone) y RAW, exporta JPG o PNG y corre en tu
  computadora. Viene en el instalador de Windows y en el `.deb`.
- **Una sola interfaz** para todo, con un selector **Fotos · Audio · Video** arriba, una sola barra, un solo «Abrir…» que elige
  según el archivo y un solo aviso al cerrar. Del video se lleva el cuadro a Fotos («Editar en Fotos») y la foto vuelve como
  clip («Usar en el video»).
- **«Crear un proyecto» con todo junto:** videos, fotos y audios elegidos de una vez.
- **La onda grande** en el visor cuando se abre solo audio.
- **Documentación de diseño** en `docs/desarrollo/`: requisitos numerados con la prueba que comprueba cada uno, arquitectura, interfaces (el servidor, la API y el archivo `.moviola`), modelo de amenazas, plan de pruebas y el procedimiento para publicar una versión. El índice es `docs/desarrollo/README.md`.
- **«Editar un audio»** en la pantalla de inicio, al lado de «Editar un video» y «Editar una foto». Abrir un audio ya andaba (onda grande, herramientas de video apagadas, exportar solo a formatos de audio), pero no había por dónde entrar: había que saber que «Editar un video» también acepta audios. El cuadro de archivos arranca mostrando solo los audios; en el teléfono, el selector lista solo audios.
- **Android, etapa 2** (rama `android`): el APK de depuración se arma en GitHub Actions (Chaquopy, FFmpeg n9.1 con x264 compilado con el NDK) y pasa la prueba en el emulador con Android 10 y 14: abre un video, muestra cuadros, edita y exporta a «Videos». Sin probar en un teléfono real. Después, desde la auditoría (corrida del commit `53327ee`: emulador en verde en Android 10 y 14; el texto y los subtítulos compilan): «atrás» ya no deja colgado al selector ni al «¿Guardar los cambios?», las carpetas aceptan solo la clase de archivo que Android 11 o más permite, Android 7 arranca, y el FFmpeg suma MP3, PNG, texto y subtítulos (el de texto se arma aparte y, si falla, el APK sale sin él con un aviso). Subtítulos en el teléfono: el APK trae las letras libres (Liberation, DejaVu) y whisper.cpp con el modelo «base» (el APK pasa de 90 a unos 240 MB); en el emulador quema un subtítulo y transcribe una voz sintética. Probado en un teléfono real: el preset «Reel en un clic» (cortar silencios y subtitular, con voz real). Estado y pendientes: `docs/desarrollo/ANDROID.md`. Visto en un teléfono real: si se niega el permiso de fotos, videos y música, el selector muestra las carpetas pero no los archivos; ahora la app lo explica y ofrece abrir Ajustes, y el aviso de la GPU habla del teléfono y no de «esta PC», y la tarjeta de bienvenida ya no se corta abajo (en pantallas angostas la escena toma el alto de su contenido). Exportar ahora prueba la escritura de la carpeta también con extensión de video, audio o imagen (Android 11 o más rechaza archivos sin extensión en `Movies`, `Music` y `Pictures`).
- **Android, etapa 1** (rama `android`). El motor anda sin PyAV, sin pywebview y sin tkinter, que en
  Android no existen: `motor/cuadros.py` elige PyAV o, si no está, `ffprobe` y `ffmpeg`; `android/python/arranque.py` levanta la
  API y el servidor para el WebView de la app; y los «Elegir…» tienen un selector de archivos dentro de la página, que solo
  recorre las carpetas del teléfono que la app permite. En Windows y Linux nada de esto actúa. Plan y mediciones:
  `docs/desarrollo/ANDROID.md`.
- **Moviola sabe qué puede su FFmpeg** (`motor/capacidades.py`): no ofrece exportar en un tipo de archivo que no sabe escribir y,
  si algo falla porque a FFmpeg le falta una parte, lo dice con palabras («todavía no puede quemar los subtítulos») en vez de
  «Filter not found». Con el FFmpeg completo de Windows y de Linux no cambia nada.

### Cambiado
- **Con el dedo, nada que se toque mide menos de 44 px** (pantallas táctiles: `@media (pointer: coarse)`).
- **El instalador de Windows deja un solo acceso, «Moviola»**, y ofrece los modelos de Fotos (U²-Net y LaMa, unos 384 MB). En
  Linux la instalación pasa a unos 2,3 GB.

### Corregido
- **Subtítulos de videos con música:** ya no sale «[MUSIC]» ni una sílaba repetida hasta el final.
- **El instalador de Windows anda también lanzado desde PowerShell 7** (fallaba con «Get-FileHash no se reconoce»).
- **Las fotos HEIC (iPhone) y RAW van al modo Fotos.** Abiertas con «Abrir…», desde el explorador o arrastradas, se tomaban como un video de un cuadro; «Abrir…» ahora también las muestra.
- **Un archivo disfrazado de foto ya no llega a otro lector.** Las imágenes se abren solo con los formatos de foto: un PostScript renombrado `.jpg` hacía que se ejecutara Ghostscript (en las computadoras que lo tienen, casi cualquier Linux de escritorio).
- **Teléfono: lo que elegís no se pierde al cambiar de carpeta**, y se ve cuántos hay elegidos.
- **«Crear un proyecto» con fotos muestra por cuál va y se puede detener.** Antes quedaba un cartel fijo hasta el final.
- **La barra de arriba en una sola fila a 1366 y 1440 px.** Con «Audio» en el selector, «Exportar…» bajaba a una segunda fila en esos anchos (en la 1.4.0 entraba).
- **«Crear un proyecto»: un archivo con nombre de video que solo tiene sonido** (una nota de voz en `.mp4` o `.3gp`) va con los audios. Antes abría un proyecto de audio y le ponía los videos y las fotos en una pista que en ese modo no se ve ni se exporta.
- **«Crear un proyecto» ya no toca el proyecto anterior si el primer archivo no se puede abrir.** Avisaba el error, pero le sumaba el resto de los archivos al proyecto que estaba abierto, decía «Proyecto creado» y ofrecía guardarlo.
- **Linux: ONNX Runtime ya no le avisa nada a Microsoft.** La versión que instala el `.deb` (1.32.0) trae telemetría: con solo usar una función de IA guardaba un identificador del equipo en `~/.cache/Microsoft/DeveloperTools/.onnxruntime/` y buscaba `mobile.events.data.microsoft.com` para mandar datos. Moviola la apaga antes de cargar la biblioteca (`ORT_DISABLE_TELEMETRY`), y `prueba_privacidad` lo comprueba.
- **«Editar un video», «Abrir…» y «Crear un proyecto» no abrían el cuadro de archivos en ocho de los diez idiomas** (todos menos los dos españoles), en la ventana de Moviola. pywebview rechaza un tipo de archivo cuyo nombre tenga una coma, y las traducciones la tienen («Video, audio, photos and projects», «動画、音声、写真»): contestaba «No pude abrir el selector de archivos». Venía desde la 1.3.0. Ahora el nombre se le pasa solo con letras, números y espacios, y `prueba_dialogos` abre los siete cuadros en cada idioma.
- **Android: «atrás» con un diálogo abierto.** Cerraba el diálogo sin avisarle: el selector de archivos quedaba sin contestar (y no
  se podía abrir nada más hasta reiniciar), el «¿Guardar los cambios?» no contestaba nunca y «Exportar» se cerraba en medio de una
  exportación. Ahora hace lo mismo que Esc en la PC.
- **Android: dónde se puede guardar.** Desde Android 11 cada carpeta acepta una sola clase de archivo; al guardar, el selector
  ofrece solo las que sirven (un proyecto, en Descargas o Documentos). En Android 10 no se podía abrir ningún archivo por su ruta.

## [1.4.0] - 2026-12-09

### Agregado
- **Deno en el instalador de Windows** (2.9.8, con su SHA-256, 41 MB): yt-dlp lo necesita para bajar de YouTube. Si ya está en la
  computadora, no se baja. Con `-SinYtdlp` tampoco.
- **Linux: se instala todo solo.** El `.deb` avisa qué va a bajar (unos 1,9 GB) y baja los componentes sin preguntar; si a quien
  abre Moviola le falta alguno, lo baja en una terminal aparte (como mucho un intento por día). `moviola-componentes --todo`
  queda para reintentar.
- **Linux: Deno** para YouTube y acceso directo en el escritorio.

### Cambiado
- **Manual rearmado por tareas** (`docs/MANUAL.md`): instalar en Windows y en Linux, un primer video en cinco minutos, y un
  capítulo por cosa que se quiere hacer (tapar caras, mejorar el sonido, animar un ajuste, que la placa de video trabaje…).
  Suma lo que faltaba de la 1.3.0 (efectos con IA, sincronizar el audio, claves, escenas y capítulos, exportar sin recodificar,
  traducir subtítulos) y problemas frecuentes nuevos (instalador que parece colgado, Moviola en el navegador, la GPU, FFmpeg
  viejo en Linux). Capturas nuevas con un video de muestra.
- **El manual en PDF**: `python construir_manual_pdf.py` arma `dist/Manual-de-Moviola-<versión>.pdf` (A4, con portada e índice
  con enlaces) imprimiéndolo con el Edge de Windows sin abrir ventanas.

- **El instalador de Windows habla 10 idiomas**: pregunta el idioma al empezar (o `-Idioma en`), recuerda el de Moviola si ya
  estaba elegido y lo deja guardado para la app. El desinstalador usa el mismo.
- **Linux, más firme** (revisión del paquete `.deb`, todavía en prueba):
  - Pide Debian 13, Ubuntu 24.04, Linux Mint 22 o más nuevos: necesita FFmpeg 6 (`ffmpeg (>= 7:6.0)`); Debian 12 trae el 5.1.
    Suma lo que faltaba para la ventana (GTK y WebKit2), los diálogos (`python3-tk`) y las letras (`fontconfig`, Liberation,
    DejaVu).
  - Las bibliotecas de Python se instalan con versión exacta y su suma SHA-256 (`pip --require-hashes`), con el Python del
    sistema, y al final se comprueba que cargan.
  - La ventana propia usa GTK sí o sí, y el arrastre de archivos anda (en Linux la página no deja usar `eval`).
  - Las letras de texto y subtítulos (Arial, Segoe UI, Georgia...) usan una libre equivalente si no están: antes no se podía
    exportar nada con texto.
  - La dirección con la llave del servidor ya no va en la línea de comandos del navegador (cualquier usuario de la computadora la
    podía leer): se abre una página de arranque que solo puede leer tu usuario y se borra apenas carga.
  - Si Moviola se cierra de golpe, FFmpeg y los demás programas se cierran con ella, y al abrirla se borran las carpetas
    temporales que quedaron.
  - Las descargas van a la carpeta de videos del sistema en tu idioma («Vídeos»), el registro a `~/.local/state/moviola` y el
    caché a `~/.cache/moviola`. Se prefieren el yt-dlp y el whisper que instaló `moviola-componentes`. «Mostrar en la carpeta»
    marca el archivo en el gestor de archivos. Con Chromium o Firefox de snap (Ubuntu) también abre.
  - En modo navegador, al cerrar la pestaña Moviola termina a los pocos segundos (antes esperaba hasta 90).

### Arreglado
- Las pruebas con ventana ya no dependen del idioma de la computadora (fijan el castellano rioplatense), y el corredor de pruebas
  acepta «TODO OK» y lee la salida en UTF-8.
- Linux: faltaba `python3-wheel` para instalar las bibliotecas, y las listas desplegables (como la de calidad) no se leían.
- En el modo navegador con Brave en Windows, la ruta del programa estaba mal escrita y no lo encontraba.
- En una pantalla de 1360 de ancho (o una ventana angosta) con un proyecto abierto, la barra de arriba se partía en dos filas y
  «Exportar…» quedaba solo abajo: el nombre del archivo medía su ancho entero antes de achicarse. Ahora toma el lugar que sobra
  y se corta con «…»; recién si ni así entra, la barra pasa a dos filas.

## [1.3.0] - 2026-12-05

### Agregado
- **La aceleración por GPU cubre todas las placas**, en Windows y en Linux: además de NVIDIA (NVENC), Intel (Quick Sync) y
  AMD (AMF), los codificadores genéricos que andan con cualquier placa: Direct3D 12 y Media Foundation en Windows, VA-API en Linux
  (Intel, AMD y controladores Mesa) y Vulkan en los dos. Para decodificar se suma Vulkan. Cada uno se prueba de verdad con los
  mismos argumentos con que se usa; si falla al exportar, se exporta con el procesador, como antes. La detección guardada se
  repite una vez para verlos.
- **Moviola para Linux** (Debian, Ubuntu, Linux Mint), en prueba: un paquete `.deb` (`python construir_deb.py`) y
  `moviola-componentes`, que instala sin sudo whisper (compilado), yt-dlp y los modelos de IA con las mismas versiones y sumas
  SHA-256 que el instalador de Windows. Ver «Linux» en el README.
  - El código ya no da por hecho Windows: la carpeta de programas y de datos de cada sistema (`~/.local/share/moviola` en
    Linux), los nombres sin `.exe`, «Mostrar en la carpeta» y «Ver la licencia» con `xdg-open`, «¿Cerrar igual?» con un cuadro
    de GTK, la placa de video con `lspci` y VA-API para decodificar.
  - Con FFmpeg 6 (el de Linux Mint 22) exporta con `-filter_complex_script`; desde el 7, con `-/filter_complex`, como antes.
  - Prueba nueva: `prueba_deb.py` (el paquete se revisa por dentro desde Windows, sin dpkg).
- **Video con fotos** (pantalla de inicio). Elegís fotos y Moviola arma un video, una foto detrás de otra.
  - Se elige el formato (horizontal 16:9, vertical 9:16, cuadrado o el de la primera foto), cuánto dura cada foto (1 a 15 s), qué
    va a los costados (la misma foto difuminada, o negro), la transición entre fotos y un zoom lento en cada una.
  - Cada foto queda como un clip más: se alarga tirando del borde, se le ponen efectos y se le suma música.
  - Se pueden mezclar videos entre las fotos: entran enteros y con su sonido. El zoom y la duración son solo para las fotos, y la
    transición va entre dos fotos seguidas (a un video entero no le sobra imagen para una transición).
  - Las fotos del celular se enderezan solas (EXIF). Lee JPG, PNG, BMP, GIF (el primer cuadro), TIFF y WebP.
  - Una foto suelta también se abre con «Editar un video» o arrastrándola, y se suma a un proyecto con «Agregar videos o fotos…».
- **Botón «Inicio»** en la barra de arriba: con un proyecto abierto, vuelve a la pantalla de inicio sin cerrarlo, para abrir otra
  cosa o un reciente. «Volver al proyecto» (o Esc) deja todo como estaba.
  - Cada foto se convierte una sola vez en un video corto que queda en el caché (1,6 s y menos de 9 MB por foto). Si el caché se
    borró, se vuelve a hacer desde la foto al abrir el proyecto.
- **Sincronizar con el audio de la cámara.** Elegís un audio grabado aparte (grabador, micrófono corbatero, celular) en una
  pista extra, y Moviola lo compara con el sonido de la cámara y lo corre al lugar exacto, con un error menor a 2 ms.
  - Funciona aunque ya hayas cortado el video.
  - Si la grabación arrancó antes que la cámara, le recorta el principio.
  - Si los dos audios no grabaron lo mismo, avisa y no mueve nada.
  - Después ofrece silenciar el audio de la cámara. Todo se deshace con Ctrl+Z.
- **Limpiar la voz (IA)**, un efecto de audio nuevo hecho con DeepFilterNet (MIT/Apache-2.0).
  - Saca el ruido de fondo y deja la voz, también con ruidos que cambian: tránsito, gente, viento.
  - «Cuánto ruido sacar» deja un poco del fondo para que suene natural.
  - Se aplica al exportar y corre en el procesador.
  - Lo instala el instalador: un paso nuevo, «[5/7] Limpiar la voz», baja DeepFilterNet 0.5.6 (27 MB) a
    `%LOCALAPPDATA%\Programs\DeepFilterNet` y lo verifica con SHA-256. Se puede omitir con `-SinVoz`.
  - Si falta, el efecto lo avisa.
  - El desinstalador pregunta si quitarlo.
- «Acerca de» y `moviola.py herramientas` muestran si está DeepFilterNet.
- **Exportar sin recodificar** («Sin recodificar (solo cortes, rápido)» en «Tipo de archivo»). Copia los tramos tal cual: no pierde
  calidad y tarda segundos.
  - Sirve para un proyecto de solo cortes: sin efectos, velocidad, fundidos, transiciones ni otras pistas, y con archivos grabados igual.
    Si no se puede, el diálogo dice por qué.
  - Cada tramo empieza en el cuadro clave anterior al corte, así que puede arrancar un poco antes: el diálogo avisa cuánto.
- **Capítulos para YouTube**, en «Escenas…». Arma el texto para pegar en la descripción del video («0:00 …», «1:23 …»).
  - Corta en los cambios de escena o en las pausas de lo que se dice (si el video está transcripto).
  - Se elige cuánto dura cada capítulo como mínimo; avisa si YouTube no los va a mostrar (pide al menos 3, de 10 s o más).
  - El título de cada capítulo sale de lo primero que se dice en él, o «Parte N». Se puede corregir antes de copiar.
- **Medidores de imagen**: forma de onda, vectorscopio e histograma del cuadro que se ve, con los efectos aplicados. Es un panel que no
  tapa el resto: se actualiza solo al mover el cursor.
- **Mejorar la resolución (IA)**, un efecto de video hecho con Real-ESRGAN (programa MIT, modelos BSD-3).
  - Agranda la imagen 2, 3 o 4 veces y recupera detalle: para un video chico o viejo. Con «Original» el video sale más grande.
  - «Filmación» da el mejor resultado y es lento (en una RX 6500 XT, unos 3 s por cuadro de 480p); «Dibujos o animación» es
    unas 25 veces más rápido.
  - Corre en la placa de video, cualquiera con Vulkan; si la placa no puede, usa el procesador y lo avisa al terminar.
- **Cámara lenta con cuadros inventados por IA** (RIFE v4.6, MIT). En «Velocidad», debajo de 1×, la lista «Cámara lenta» ofrece
  repetir cuadros, inventarlos rápido (lo de antes, con FFmpeg) o inventarlos con IA, que se ve mucho mejor en movimientos rápidos.
- El instalador tiene un paso nuevo, «[6/8] IA para la imagen»: pregunta antes de bajar Real-ESRGAN y RIFE (477 MB de descarga,
  unos 70 MB instalados), los verifica con SHA-256 y guarda solo lo necesario. Se puede omitir con `-SinIAImagen`.
- «Acerca de» y `moviola.py herramientas` muestran si están Real-ESRGAN y RIFE. Al exportar con IA, la barra de avance incluye
  la preparación, que es lo que más tarda.
- **Difuminar caras**, un efecto de video: busca las caras en cada cuadro y las tapa con un óvalo difuminado, pixelado o negro.
  - Una cara que el detector pierde un momento sigue tapada (y acompaña el movimiento que traía).
  - «Ver las caras en este cuadro» muestra, antes de exportar, qué caras encuentra en el cuadro de la línea roja.
  - Se puede pedir que busque también caras dudosas o lejanas. Si en un clip no encontró ninguna, lo avisa al terminar.
- **Seguir a la persona**: al exportar en vertical, cuadrado u horizontal, un tercer encuadre además de «Recortar» y «Dejar
  barras». El recorte se mueve suave detrás de las caras; si la persona no se mueve, la toma queda quieta, y si entran varias,
  las encuadra juntas.
- El detector es YuNet (OpenCV Zoo, MIT) con ONNX Runtime (MIT). El instalador baja el modelo (230 KB) con SHA-256 en el paso 6;
  se puede omitir con `-SinCaras`.
- **Quitar el fondo (IA)**, un efecto de video: separa a la persona del fondo sin pantalla verde, cuadro por cuadro, y pone
  atrás el mismo fondo difuminado, un color liso o una imagen.
  - «Ver cómo queda en este cuadro» lo muestra antes de exportar.
  - Se combina con «Difuminar caras» y «Seguir a la persona».
  - Usa RobustVideoMatting (GPL-3.0), 15 MB; el instalador lo baja con SHA-256 en el paso 6 (se omite con `-SinFondo`).
  - El efecto «Quitar fondo» por color, para pantalla verde, sigue igual.
- **Separar voz y música (IA)**, un efecto de audio: deja la voz, la música o las dos, cada una con su volumen. Con la voz en 0
  queda la pista para karaoke.
  - Se puede combinar con «Limpiar la voz»: primero separa y después limpia.
  - Usa HT-Demucs (MIT), 166 MB; el instalador pregunta antes de bajarlo (se omite con `-SinDemucs`). Corre en el procesador.
- «Acerca de» y `moviola.py herramientas` muestran si están los modelos de quitar el fondo y de separar la voz.
- **Traducir subtítulos**, sin internet, en el diálogo Subtítulos: cambia el texto de cada frase por la traducción y deja los
  tiempos como estaban.
  - Traduce oraciones enteras (junta las frases cortas antes de traducir) y reparte el resultado entre ellas.
  - Español ↔ inglés de fábrica; otros idiomas pasan por el inglés si se agregan sus modelos.
  - Un «Deshacer» (Ctrl+Z) vuelve al original. Las frases traducidas dejan de tener karaoke.
  - Usa modelos de Argos Translate (el de español a inglés, de OPUS-MT, CC-BY 4.0) con CTranslate2 (MIT) y SentencePiece
    (Apache-2.0). El instalador pregunta antes de bajarlos (373 MB, con SHA-256); se omite con `-SinTraducir`.
- **Claves (keyframes): ajustes que cambian con el tiempo.** Debajo de cada ajuste que se puede animar aparece ◀ ◆ ▶: ◆ pone
  una clave en la línea roja con el valor de ahora (o la quita, si ya hay una ahí). Entre dos claves el valor cambia de a poco,
  en línea recta.
  - Se animan, en «Logo o imagen encima», el lugar (con la posición «Donde la deje con el mouse»), el tamaño y la opacidad; en
    «Brillo, contraste y saturación», los tres; y el volumen de los clips de audio.
  - Con claves, el deslizador muestra el valor en la línea roja y moverlo cambia (o agrega) la clave de ahí. ◀ ▶ van de una
    clave a otra; «Sin claves» vuelve al valor fijo.
  - Arrastrar el logo en el visor con el lugar animado pone la clave de ahí. El visor y la vista previa del sonido siguen la
    animación; el clip muestra un rombo por clave en la línea de tiempo.
  - Las claves quedan pegadas a ese momento del video: si cortás el clip, le recortás un borde, le cambiás la velocidad o lo
    repetís, siguen en su lugar.
  - Cada cambio es un paso de «Deshacer» (Ctrl+Z). Se guardan con el proyecto.
- **Difuminar un objeto que se mueve**, un efecto de video nuevo hecho con SAM 2.1 (Meta, Apache-2.0).
  - «Marcar uno nuevo en el visor…»: hacés clic sobre el objeto (con Mayús, sobre lo que no es) y Moviola lo pinta para que
    veas qué va a seguir. «Seguirlo en todo el clip» lo busca cuadro por cuadro, para adelante y para atrás, en segundo plano;
    se puede cancelar.
  - Se elige cuántos cuadros por segundo se analizan (de 1 a 10; 3 por defecto). En el procesador tarda unos 4 s por cuadro;
    entre dos cuadros analizados la mancha se mueve de a poco.
  - Difumina, pixela o tapa en negro, con un rectángulo o un óvalo y un margen. El visor muestra dónde va la mancha; el
    difuminado de verdad se hace al exportar. También funciona con el clip recortado, a otra velocidad o girado.
  - El objeto queda guardado en el proyecto con su nombre y se puede usar en otros efectos del mismo video.
- **Pegar un logo a un objeto.** En «Logo o imagen encima», «Pegar a un objeto» pone una clave de lugar por cuadro analizado,
  así el logo acompaña al objeto. Las claves se pueden retocar después una por una.
- El instalador pregunta si bajar el modelo para seguir objetos (74 MB en 6 archivos, con SHA-256) a
  `%LOCALAPPDATA%\Programs\SAM2`; se omite con `-SinObjetos`. El desinstalador pregunta si quitarlo. «Acerca de» y
  `moviola.py herramientas` lo muestran.

- **Carriles de claves.** El triángulo ▸ de un clip con claves abre, debajo de la película, una fila por ajuste animado con la
  curva del valor y un rombo por clave. Los rombos se arrastran para cambiar la clave de lugar (de a cuadros, un solo Ctrl+Z);
  un clic lleva la línea roja hasta la clave, y con el teclado las flechas la corren y Supr la borra.

### Arreglado
- **El instalador parecía colgado si se hacía clic en su ventana**: Windows la pasaba a «Seleccionar» y la pausaba hasta apretar una
  tecla. Ahora el instalador apaga la «edición rápida» de su propia ventana.
- **La ventana propia no abría si el instalador se bajó de internet** (OneDrive, GitHub, un correo): Windows marca cada archivo
  como «venido de internet» y .NET no cargaba `Python.Runtime.dll`, así que Moviola se abría en el navegador. El instalador ahora
  quita esa marca de lo que copia, y Moviola la quita de sus bibliotecas al arrancar (también en la versión portátil).
- La aceleración por GPU ya no sugiere activar en la BIOS los gráficos integrados de AMD cuando son los que se están usando
  (Windows los muestra como «Radeon(TM) 610M», «780M»...), ni lo sugiere si la GPU ya codifica.
- En modo navegador, «Editar un video» no ofrecía fotos ni proyectos en el selector (la ventana sí): ahora los dos usan los
  mismos tipos de archivo.
- La licencia (y los autores y la licencia de FFmpeg) venían en archivos sin extensión, y Windows preguntaba con qué
  abrirlos. Ahora el programa armado los trae como `LICENSE.txt`, `AUTHORS.txt` y `licencias\FFmpeg-LICENSE.txt`, y
  «Ver la licencia» los abre directo.
- Desinstalar una copia de Moviola (por ejemplo, una segunda instalación en otra carpeta) borraba los accesos del menú Inicio
  y del Escritorio de la que seguía instalada. Ahora el desinstalador quita solo los accesos que abren la carpeta que está
  quitando.
- Un proyecto nuevo y el mismo proyecto guardado y vuelto a abrir no eran idénticos: al abrirlo aparecía el contador de
  objetos seguidos.
- En los lotes, un archivo dañado que se abría como un archivo vacío daba un error sin decir cuál era.
- **Revisión de seguridad y de pérdida de trabajo** (auditoría externa de la 1.2.3):
  - Un `.moviola` armado a mano podía meter órdenes en FFmpeg por campos que no se revisaban (la curva y el color de los
    fundidos, la transición, los efectos). Ahora el proyecto se rechaza como dañado.
  - Moviola ya no abre proyectos ni presets con archivos en una carpeta de red (`\\servidor\...`): con solo mirar si el
    archivo existe, Windows entrega la identidad de la PC a ese servidor. Hay que copiarlos a la PC.
  - El servidor interno rechaza los pedidos de otras páginas del navegador y los de programas sin la clave, sin leerlos.
    Con muchos medios abiertos, los primeros ya no dejaban de verse en la vista previa.
  - La copia de recuperación es una por ventana: con dos Moviola abiertas ya no se pisan, abrir otro archivo no borra la de
    un cierre anterior, y al recuperarla «Guardar» vuelve al proyecto de origen en vez de pedir dónde.
  - Cerrar la ventana con cambios sin guardar o con algo en marcha (exportar, transcribir, generar copias livianas…) pregunta
    antes de cerrar.
  - Rehacer después de sacar un archivo del proyecto podía volver a poner clips de ese archivo y dejar el proyecto dañado.
  - Exportar, los presets y las escenas trabajaban con una copia del proyecto sin los objetos seguidos.
  - Guardar escribe primero un archivo aparte y lo pone en su lugar recién cuando está entero; el guardado anterior queda como
    `.bak`. Un corte de luz a la mitad ya no deja el proyecto vacío.
  - Si se cierra Moviola a la fuerza, FFmpeg y las demás herramientas que había lanzado se cierran con ella. Cancelar una
    exportación la corta enseguida.
  - Si el video exportado dura un poco distinto de lo esperado, se guarda igual y se avisa (antes se borraba).
  - Instalador: no instala sobre una carpeta que tiene un proyecto o un repositorio sin preguntar, revisa que el paquete no
    escriba fuera de la carpeta, y el desinstalador no borra las copias de recuperación sin preguntar aparte.
  - Varios arreglos de hilos al abrir, exportar y generar copias livianas al mismo tiempo.
- **Segunda pasada de la auditoría:**
  - «Separar voz y música» y «Seguir un objeto» ya no cargan el clip entero en memoria: trabajan de a tramos (un clip de una hora
    pedía varios GB).
  - La cámara lenta y «Mejorar la resolución» con IA avisan antes de empezar si no hay lugar en el disco para sus cuadros.
  - Un video armado con fotos cuenta como «sin guardar» y tiene copia de recuperación.
  - Un proyecto con los contadores internos en cero (o editados a mano) ya no repite ids al cortar ni queda sin poder abrirse.
  - Con muchos videos que necesitan copia para reproducirse, se hacen de a dos y no todas juntas.
  - Agregar un audio largo y sumar un video al panel ya no congelan la edición ni el visor mientras se leen.
  - Cancelar una exportación con «Limpiar la voz» o «Separar voz y música» la corta enseguida.
  - En el modo navegador, recargar la página (F5) vuelve al proyecto abierto con sus cambios, en vez de la pantalla de inicio.
  - Sacar un medio del panel espera su turno detrás de las ediciones pendientes.
  - Con un FFmpeg anterior al 7 (corriendo desde el código), «Acerca de» y exportar lo dicen claro en vez de fallar con un error
    de FFmpeg.
  - El paquete lleva `versiones.json` (Python, bibliotecas y FFmpeg con su SHA-256), y el instalador se vuelve a armar si cambió
    alguna.
  - La dirección con la clave del servidor interno ya no se escribe en `editor.log`.

### Cambiado
- La pantalla de inicio dice «Editá fácil.» (antes, «Tu mesa de montaje.»), y el texto de abajo ocupa el ancho de los botones en
  vez de una columna angosta.
- En modo navegador, Moviola se abre como una aplicación aparte de Chrome, Edge, Brave o Chromium: una ventana sola, sin
  pestañas, barra de direcciones ni favoritos, con un perfil propio. Sin ninguno de esos, se abre en el navegador como antes.
- Un proyecto guarda además dónde está cada archivo respecto de él: si se mueve la carpeta entera (con subcarpetas), se
  vuelven a encontrar.
- El caché de fotos entra en la limpieza automática del caché. `editor.log` se renueva al pasar 256 KB.
- El instalador baja una versión fija de yt-dlp (2026.11.23) verificada con su SHA-256, como todo lo demás. `-YtdlpUltima`
  baja la última, como antes.
- **Interfaz reordenada.** Las herramientas dejan el riel de la izquierda y van en una franja justo arriba de la línea de
  tiempo, en cinco grupos: Marcar, Cortar, Historial, Lo que se dice e Imagen. El visor queda más ancho.
  - El panel de la derecha tiene pestañas: **Clip**, **Efectos** y **Archivos**, con la cantidad de efectos y archivos al lado.
    Recuerda la última que usaste.
  - «Con un preset…» pasa arriba, al lado de «Exportar…»; «Agregar audio…» va en Archivos, con Agregar videos y Bajar de YouTube.
  - Tres botones con rótulo más corto: «Recortar», «Silencios…» y «Por texto…».
  - «Agregar videos…» pasa a llamarse «Agregar videos o fotos…»: ya aceptaba fotos, pero el nombre no lo decía.
  - Se adapta a cualquier resolución y escala de Windows: si la franja no entra, los botones van quedando solo con el ícono
    (al pasar el mouse dicen qué hacen), y el panel de la derecha se achica o crece con la ventana.
- **Deshacer gasta mucha menos memoria con proyectos largos.** Cada paso guarda solo lo que cambió: un corte ya no vuelve a
  copiar la transcripción entera. Con un video de una hora, 600 clips y la transcripción completa, 200 pasos ocupaban unos
  700 MB y ahora unos 85 MB; cada corte tarda 31 ms en vez de 258, y deshacer 21 ms en vez de 203.
  - Además de los 200 pasos, el historial tiene un tope de 300 MB: si lo pasa, se borran los pasos más viejos.
- **Cada edición manda menos datos a la página.** Los subtítulos y los objetos seguidos van solo si cambiaron. En el mismo
  proyecto, un corte devolvía 1,5 MB y ahora 205 KB.
- Los siete trabajos en segundo plano (exportar, presets, transcribir, traducir, seguir un objeto, video con fotos y bajar de
  YouTube) usan una sola clase, `Trabajo` (`motor/trabajos.py`), en vez de repetir cada uno su estado, candado y cancelar.
  - Exportar y los presets no pueden ir a la vez; esa regla ahora está en un solo lugar.
  - «¿Cerrar igual?» y el cierre recorren la lista de trabajos: uno nuevo ya no se puede olvidar ahí.
  - Si un preset se cancela por dentro, queda «cancelado» y no «error».
  - La API y lo que devuelve no cambian. Prueba nueva: `prueba_trabajos.py`.
- `app.py` (casi 2.900 líneas) se partió por tema en `api/`: `base.py` (lo que comparten), `proyecto.py`, `edicion.py`,
  `medios.py`, `exportar.py`, `ia.py`, `descargas.py` y `sistema.py`. `app.py` queda con la clase que las junta y el arranque
  (338 líneas). El código se movió sin cambios; la versión del programa ahora está en `api/base.py`.
  - Los siete «Elegir…» (abrir, proyecto, guardar como, carpeta, videos, fotos y archivo de un efecto) usan un solo selector.
- Moviola necesita NumPy (BSD) y ONNX Runtime con DirectML (MIT), que ya vienen en el paquete y en el instalador.
- Logo y nombre retocados, con la misma marca: la moviola con más detalle y la cinta entre los rodillos, y el «Moviola»
  manuscrito con brillo. En la bienvenida y en «Acerca de» los rodillos giran (queda quieto si Windows pide menos animaciones).

## [1.2.3] - 2026-12-02

### Cambiado
- Capturas del manual de usuario rehechas con el diseño nuevo.
- Repaso del diseño de la interfaz con la guía de diseño `frontend-design` 1.1.1, sin tocar la paleta, el logo ni la película perforada.
  - Los números y datos técnicos (tiempos, resoluciones, valores de los controles) usan la letra de los contadores, Bahnschrift, con cifras de ancho fijo. Antes eran tres familias de letra; ahora son dos.
  - En la barra de arriba, los datos del archivo van debajo de su nombre y ya no se cortan.
  - Los datos van separados por espacio, sin «·».
  - La pantalla de inicio ya no tiene rótulos sobre el título ni sobre los botones: repetían lo que dice cada botón.
  - En el panel Medios, la «×» para sacar un archivo pasa a la esquina de la tarjeta, y los datos bajan de renglón enteros.

## [1.2.2] - 2026-12-01

### Cambiado
- Al instalar sobre una versión anterior, el instalador la borra entera antes de poner la nueva.
  - Primero la aparta con un renombre, así una carpeta en uso queda como estaba y no a medio borrar.
  - Antes de borrarla, rescata tus ajustes y la copia de recuperación en `%LOCALAPPDATA%\Moviola`.

### Corregido
- El instalador ya no rechaza una Moviola anterior que quedó sin su marca («no la creó este instalador»). Pasaba si la instalación previa se cortaba antes del final, por ejemplo en una PC de trabajo que no deja escribir en el registro de Windows. Ahora la reconoce y la actualiza.
- La marca se escribe apenas se copian los archivos, no al final.
- Si Windows no deja registrar Moviola en «Aplicaciones instaladas» o asociar los archivos `.moviola`, el instalador avisa y sigue en vez de cortar.
- Si igual rechaza una carpeta, el mensaje dice el motivo exacto.

## [1.2.1] - 2026-11-27

### Agregado
- **Manual de usuario** en `docs/MANUAL.md`, con capturas: de instalar a exportar, explicado para quien nunca editó un video.

### Corregido
- Con dos archivos o más en el proyecto, las tarjetas del panel **Medios** quedaban apiladas una encima de otra: compartían la clase
  `medio` con la imagen del visor y heredaban su lugar en la grilla (y los filtros de la vista previa).

## [1.2.0] - 2026-11-26

### Agregado
- **Logo o imagen encima**: ahora se ve en el visor mientras se edita y se puede **arrastrar con el mouse** adonde se quiera
  (la posición pasa a «Donde la deje con el mouse», con dos controles para afinarla con números). Lo exportado usa la misma cuenta.
- **Logo o imagen encima**: «Aparece a los» y «Desaparece a los», como el texto, para mostrarlo solo en un tramo del clip sin cortarlo.
- Los tiempos de «Aparece a los» / «Desaparece a los» (logo y texto) se pueden tomar de donde está parada la línea roja, con un botón.

### Cambiado
- Los proyectos hechos con la 1.1 se abren igual: un logo sin tramo ni lugar libre se exporta como antes (todo el clip, en su posición).

## [1.1.0] - 2026-11-09

### Seguridad
- Los programas externos (FFmpeg, ffprobe, yt-dlp, whisper) ya **no se buscan en la carpeta actual**: abrir un proyecto desde una carpeta
  que traía un `ffmpeg.exe` plantado podía ejecutarlo.
- Un proyecto `.moviola` dañado o armado a propósito (con `NaN`, `Infinity`, textos donde va un número, volúmenes absurdos) ya no pasa la
  validación; el archivo se lee rechazando `NaN` e `Infinity`.
- FFmpeg solo puede abrir archivos (`-protocol_whitelist file`): un «video» que en realidad es una lista de reproducción no puede hacerle
  pedir direcciones de internet.
- yt-dlp corre con `--ignore-config` (la configuración del usuario no cambia lo que hace Moviola).
- Instalador: los instaladores de WebView2 y de Visual C++ solo se ejecutan si traen una firma válida de Microsoft; al desinstalar no se
  borra una carpeta de whisper que ya existía con otras cosas.

### Corregido
- Cerrar la ventana durante una exportación, un preset, una transcripción o una descarga dejaba el programa externo trabajando solo y un
  archivo `.parcial`: ahora se cancela y se limpia antes de salir.
- En modo navegador, Moviola se apagaba sola si la pestaña quedaba oculta más de 30 segundos (el navegador frena los temporizadores) aunque
  estuviera exportando: ahora tolera 90 segundos y nunca se apaga con un trabajo en curso.
- Las transcripciones de más de una hora no se podían aplicar (el pedido pasaba de 1 MB): el tope es 16 MB.
- La detección de GPU del primer arranque pisaba los archivos recientes y el modo elegido que se hubieran guardado mientras tanto.
- Si al abrir un proyecto fallaba la lectura de uno de sus videos, el visor quedaba con el video nuevo y el proyecto viejo.
- Un archivo del proyecto reemplazado por otro mucho más corto se avisa en vez de abrir clips que se salen del archivo.
- Los diálogos de archivos del modo navegador (tkinter) corren en el hilo principal y de a uno.
- Al cancelar una descarga no quedan pedazos (`.part`) en la carpeta.
- Sumar música en otra pista (o mover algo en V1) después de transcribir avisaba que «el video cambió» aunque las frases
  siguieran bien: ahora solo cuenta la pista de voz (A1). Los proyectos guardados con la 1.0 se reconocen.

### Cambiado
- Instalada con el instalador, Moviola guarda ajustes, registro y caché en `%LOCALAPPDATA%\Moviola` (no dentro de la carpeta del programa).
- Los lanzadores se llaman `Moviola.bat`, `Moviola-consola.bat` y `Moviola-navegador.bat` (antes `Editor*.bat`).

### Agregado
- Instalador (`python construir_instalador.py`): `Instalar-Moviola.bat` instala Moviola sin administrador y, por consola, whisper.cpp, un modelo de
  whisper a elegir, yt-dlp y WebView2 (si falta), con accesos directos, «Aplicaciones instaladas» y doble clic en `.moviola`; verifica cada descarga con
  SHA-256, no baja lo que ya hay, actualiza sin perder ajustes y se desinstala limpio.
- Visor cuadro por cuadro exacto, también con framerate variable, con espectro de audio alineado.
- Abre casi cualquier formato de video y audio; reproducción con una copia liviana (proxy) cuando el navegador no puede.
- Aceleración por GPU con detección real, modos CPU / GPU / Automático y respaldo al procesador.
- Edición: cortar, marcar tramo, borrar cerrando el hueco, recortar, deshacer/rehacer, fundidos de entrada y salida,
  volumen, silenciar, separar audio, audios extra.
- Exportar: original, 9:16, 16:9, 1:1 o solo audio (WAV, MP3, FLAC, M4A), normalización a −14 LUFS, progreso y cancelar.
- Versión portátil (`python construir_portatil.py`): trae su propio Python y FFmpeg; no instala nada ni usa internet.
- Efectos por clip (brillo/contraste/saturación, voltear, quitar graves), apilables, reordenables, con deshacer, vista previa y exportación exacta.
- Audio: 12 efectos (ruido, compresor, puerta, limitador, eco, tono, al revés, ecualización...), cortar silencios en un paso y medir el volumen del proyecto.
- Imagen: 10 efectos nuevos (color, curvas, LUT, ruido, enfoque, estabilizar en dos pasadas, rotar, recortar bordes, lente, enderezar) y 10 transiciones entre clips que no cambian la duración.
- Tiempo: velocidad de ¼× a 4× (audio con o sin conservar el tono, cámara lenta suave), al revés, repetir clips y ducking de la música.
- Composición: logo o marca de agua, quitar fondo verde/azul (con color o imagen detrás), texto o títulos con 8 letras y zoom lento.
- Arreglo: un clip con velocidad seguido de otro con transición salía más corto de lo debido.
- Subtítulos: transcribir con el whisper instalado, editar las frases, estilo, vista sobre el visor, quemarlos y/o guardar .srt/.vtt. Escenas: cambios de escena, negros y congelados.
- Salida: MP4 H.265 y AV1, WebM VP9, MOV ProRes, MKV y GIF animado; calidad alta/equilibrada/liviana; audio Opus y OGG.
- Proyectos y medios: guardar/abrir proyectos `.moviola`, pantalla de inicio con recientes, recuperación del trabajo sin guardar, panel de Medios con varios videos (distinto tamaño y velocidad), Mover antes/después.
- Bajar un video de YouTube (con el yt-dlp instalado, con confirmación de derecho de uso y sin esquivar protecciones). Logo nuevo (la moviola).
- Interfaz nueva: riel de herramientas, panel de Propiedades, línea de tiempo sobre lienzo.
- Presets y lotes («Reel en un clic»): cortar silencios, subtitular, nivelar el volumen y exportar de una vez, sobre el proyecto abierto o sobre muchos archivos; 5 recetas (reel, youtube, podcast, whatsapp, clase). Línea de comandos `moviola.py` (`procesar`, `exportar`, `silencios`, `transcribir`, `medir`, `presets`, `herramientas`, con `--json`) y `Moviola-comandos.bat` en la versión portátil.
- Arreglo: un error de «Cortar silencios» se mostraba en el diálogo de Exportar (dos funciones globales con el mismo nombre).
- Editar por texto: transcribir con el tiempo de cada palabra, borrar palabras (corta video y audio juntos), marcar muletillas, acortar pausas largas y corregir palabras desde un panel lateral. Subtítulos karaoke (la palabra que se dice va resaltada, en el visor y al exportar) y también en el preset «reel».
- Línea de tiempo con el mouse: zoom y regla de tiempo (Ctrl + rueda, + / − / 0), arrastrar clips para reordenarlos, tirar de los bordes para recortar o estirar (con ripple), mover la música, imán a cursor, marcas y cortes. El logo de la moviola en la barra superior.
- «Crear un proyecto»: elegir varios videos y armar un proyecto con todos uno detrás de otro, y guardarlo.
- Arreglo: «Editar un video» no abría el selector de archivos (un nombre de filtro con comas que pywebview rechaza).
- Interfaz adaptable: se acomoda a pantallas de 390 a 2560 px de ancho (celular y tablet en vertical, apaisado, 1360x768, ultra ancho); la ventana se abre del tamaño de la pantalla. Pantalla de inicio en tres columnas y con texto nuevo.
- Bajar de YouTube: elegir entre video (MP4, con calidad) o solo el audio en MP3.
- «Acerca de Moviola» (botón «i», enlace en el inicio o F1): versión, autores, licencia y qué herramientas hay instaladas.
- Licencia GPL-3.0-or-later.
