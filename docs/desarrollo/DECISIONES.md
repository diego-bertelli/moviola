# Decisiones tomadas en modo autónomo + reglas

Diego no está disponible. Estas son las reglas con las que Claude trabaja solo, y la bitácora
de cada decisión para que Diego pueda revisarla y revertirla.

## Reglas duras (no negociables aunque nadie las vea)

- Solo se escribe dentro de la carpeta del proyecto, su carpeta de respaldos
  la de respaldos y el scratchpad de la sesión.
- Los videos del Escritorio son de SOLO LECTURA. No se copian, mueven, renombran ni modifican.
- NO descargar archivos ni acceder a internet. NO instalar paquetes nuevos de pip salvo que una
  etapa sea imposible sin eso; si pasa, anotarlo acá con el motivo.
- NO tocar la BIOS, configuración del sistema, seguridad, otros proyectos de la carpeta de arriba
  (otros proyectos), ni borrar nada que no haya creado Claude.
- NO enviar mensajes, publicar, ni subir nada. La app es 100% local y offline.
- Sin git: los puntos de retorno son copias en `editor-video-respaldos\`.
- Notificar al celular (PushNotification) SOLO si: quedó bloqueado sin salida, ocurre algo
  inesperado que pueda afectar archivos del usuario, o terminó todo. Nada de avisos de rutina.

## Criterios por defecto para decidir

1. Lo que el usuario ya dijo manda: todo local, interfaz actual (le gusta), formatos máximos,
   switch CPU/GPU con aviso real, audio solo + audio de video, fundidos básicos, compartible.
2. Ante dos opciones: la más simple que funcione y se pueda verificar.
3. Una etapa no se da por terminada sin pruebas que la ejerciten de verdad (ventana real cuando
   toque la interfaz). Si una prueba falla, se arregla; no se tacha igual.
4. Si algo es imposible o demasiado riesgoso, se documenta en la bitácora y se sigue con lo
   siguiente. Nunca se deja el proyecto en un estado que no arranque.
5. Pocas defensas, buenos mensajes de error en castellano rioplatense, sin telemetría.
6. Cosas que no se pueden verificar acá (otra GPU, PC limpia, antivirus) se marcan como
   "no verificado" en el README, sin afirmar que funcionan.

## Bitácora de decisiones
(una entrada por decisión: fecha · decisión · por qué · cómo revertir)

- 2026-11-08 · **Aviso al celular no disponible.** PushNotification devolvió "Remote Control
  inactive". No se activa Remote Control desde acá: da acceso remoto a la sesión y es decisión
  de Diego. Las alertas quedan escritas en `ESTADO.md > ALERTAS` y como notificación de escritorio.
  Para activarlo: abrir la sesión en la app y encender Remote Control. · Revertir: nada que revertir.
- 2026-11-08 · **Orden de etapas.** Primero formatos/índice de cuadros (base de todo), después la
  API HTTP (antes de sumar más métodos al puente viejo, para no migrarlos dos veces), luego
  proxy, GPU, modelo de proyecto y exportar. Empaquetado al final. · Revertir: reordenar ESTADO.md.
- 2026-11-08 · **Descargas diferidas.** El paquete portable con Python embebido necesita bajar
  un zip de python.org. No se descarga sin permiso: E7 deja el script listo y documenta el paso.
- 2026-11-08 · **Reanudador programado** `editor-video-reanudar` (cada 30 min, solo actúa si el
  latido tiene más de 45 min y el estado no es TERMINADO). Pedido explícito de Diego.
  · Revertir: eliminar la tarea desde la sección "Programadas" de la app.
- 2026-11-08 · **El "cuadro n" pasa a ser el n-esimo cuadro real**, no el que cae en n/fps. Medido en
  el video VFR de Diego: la grilla n/fps se corre hasta 49 s del tiempo real. Cursor y saltos de 1 s
  van por tiempo. · Revertir: no conviene; es la base de cortar y exportar.
- 2026-11-08 · **Rotacion**: frame.rotation de PyAV viene en grados ANTIHORARIOS; se verifico contra el
  autogiro de ffmpeg (la primera version giraba al reves y la prueba lo atrapo).
- 2026-11-08 · **Entrelazado**: no se desentrelaza en la vista previa (a 540 px el escalado ya promedia
  las lineas); si en proxy y exportar. · Revertir: agregar yadif en Video._a_jpeg.
- 2026-11-08 · **Solo audio**: un "cuadro" son 10 ms; sin visor, tira ni contador de cuadros. Es una base
  minima para F1; la edicion de audio real viene en E5.
- 2026-11-08 · **Bug corregido**: abrir() cerraba el video viejo antes de abrir el nuevo; si el nuevo
  fallaba, pantalla y motor quedaban desincronizados. Ahora se abre primero el nuevo.
- 2026-11-08 · **HTTP local en lugar del puente de pywebview.** Permite el modo navegador de respaldo
  (si falta WebView2 en la PC del trabajo), cuadros como imagen directa y una sola superficie para probar.
  Costo: hay un servidor escuchando en loopback, mitigado con token/Host/Origin/CSP y probado atacandolo.
  · Revertir: respaldo en editor-video-respaldos/E2-previo (usa el puente viejo).
- 2026-11-08 · **Si no hay WebView2, la app abre sola en el navegador** en vez de fallar o caer al motor
  viejo de Internet Explorer que usa pywebview por defecto (no corre JS moderno).
- 2026-11-08 · **Remote Control activado** a pedido de Diego ("claude rc") para seguir la sesion desde el celular.
- 2026-11-08 · **Proxy limitado por el lado CORTO a 720** (no por el alto): un video vertical 1080x1920 queda
  720x1280, no 406x720. Nunca agranda. · Revertir: _filtro_video en motor/proxy.py.
- 2026-11-08 · **Cache de proxies dentro del proyecto** (editor-video/cache/, tope 5 GB), no en %LOCALAPPDATA%,
  para que la app sea portable y para no escribir fuera de la carpeta. Las pruebas usan un cache temporal.
- 2026-11-08 · **Tolerancia de tabla del proxy**: < 40 ms y pocos cuadros fuera de 2 ms. El VFR real trae un cuadro
  con el tiempo 13 ms hacia atras desde el propio decoder; forzarlo a crecer es inevitable.
- 2026-11-08 · **Por defecto el modo es CPU**, no Automatico: es lo que se midio mas rapido en la PC de desarrollo
  y no depende de hardware que no se pudo probar. · Revertir: valor por defecto en API.__init__ (modo_acel).
- 2026-11-08 · **"Automatico" codifica el proxy con GPU si hay, pero decodifica con GPU solo si se midio mas rapido.**
  Para un proxy la calidad no importa y los codificadores de hardware ganan en velocidad.
- 2026-11-08 · **El aviso de GPU al abrir NO se repite en cada arranque**: solo la primera vez por equipo (huella) o
  si hay GPU util y se esta usando el procesador (hay algo que decidir). Pedido de Diego: "avisar si esta disponible".
- 2026-11-08 · **Cambiar de modo no reabre el archivo actual**; se aplica al proximo. Evita cortar lo que se esta mirando.
- 2026-11-08 · **Etapas reordenadas: modelo y exportador primero (backend), interfaz despues.** Cortar y exportar son lo que mas
  riesgo tiene (si cortan mal, nada mas sirve) y se verifican a fondo sin interfaz. E5 modelo, E6 exportador, E7 interfaz de edicion,
  E8 exportar desde la interfaz, E9 paquete. · Revertir: no aplica (solo es un orden).
- 2026-11-08 · **Alcance de edicion de la primera entrega:** un archivo de video de origen (con todas sus pistas de audio) + audios
  extra, con cortes, borrado con cierre, fundidos, volumen y silenciar. El MODELO ya admite varias fuentes (montaje), pero la
  reproduccion en pantalla de varias fuentes de VIDEO queda para despues; el exportador si las soporta. Decision de alcance: Diego
  pidio "funciones basicas que funcionen bien".
- 2026-11-08 · **Borrar = borrar rango con cierre (ripple) sobre TODAS las pistas**, como los editores comunes: no deja huecos y
  mantiene la sincronia entre video y audio. No hay "borrar dejando hueco" todavia.
- 2026-11-08 · **Los cortes siempre caen en un limite de cuadro real de la fuente** (el inicio de un cuadro o el final del
  video), tambien en VFR: se ajusta al mas cercano. Asi nunca queda un cuadro partido ni un corte "entre cuadros".
- 2026-11-08 · **Un fundido de entrada queda en la mitad izquierda de un corte y el de salida en la derecha**: cortar no
  crea fundidos en el corte, y cada mitad acota los suyos a su largo.
- 2026-11-08 · **El historial guarda copias del estado (200 como maximo), no operaciones inversas**: mas simple y a prueba
  de errores; el costo (copias chicas de pistas) es despreciable. La tabla de tiempos de cada fuente NO se copia.
- 2026-11-08 · **Exportar con modo Auto usa el procesador** (x264, CRF 18): para el archivo final la calidad importa mas que
  la velocidad. Solo el modo GPU explicito usa el codificador de hardware (con respaldo al procesador). El proxy si usa GPU en Auto.
- 2026-11-08 · **Un VFR se exporta a 24/25/30 fps constantes** (el mas cercano a su promedio): los formatos de entrega
  (redes, reproductores, editores) esperan framerate fijo. Se puede forzar con el parametro fps.
- 2026-11-08 · **Encuadre por defecto: recortar** (llena el cuadro) para vertical/horizontal/cuadrado, que es lo que se quiere
  para reels; 'barras' deja el video entero con bandas negras. El punto de foco del recorte se puede mover (0..1).
- 2026-11-08 · **El motivo de un respaldo de GPU es una frase fija**, no el volcado de ffmpeg: el usuario no puede hacer nada con
  "[out#0/mp4 @ 000002...] Nothing was written". El detalle tecnico queda para el registro.
- 2026-11-08 · **En la interfaz, el "cuadro" es el de la LINEA DE TIEMPO editada** (el contador, las flechas, el cursor), no el de
  la fuente; para pedir una imagen se traduce con fuenteDe(k). Asi la edicion se siente natural (el cuadro 30 es el que esta en el
  segundo 1 de lo que se ve) y sin ediciones todo es identico a antes.
- 2026-11-08 · **Sin zoom ni arrastre en esta entrega.** Se prioriza que cortar, borrar, fundidos y exportar sean exactos y estén
  probados; zoom y arrastrar son comodidad y se pueden sumar sobre la misma base. Se edita con el cursor, las flechas y marcas.
- 2026-11-08 · **El inspector aplica un cambio por vez que se suelta el control** (evento change), no uno por cada pixel que se
  arrastra: si no, un fundido llenaria el historial de deshacer de decenas de pasos.
- 2026-11-08 · **Borrar un audio extra NO cierra el hueco** (solo borrar un tramo de video/audio del video lo cierra): una musica
  de fondo que se saca no tiene por que mover nada mas.
- 2026-11-08 · **El dialogo de exportar es modal y bloquea los atajos.** Mientras esta abierto, Espacio/S/Supr/flechas no llegan al
  visor (captura en window + stopImmediatePropagation): apretar Espacio sobre un boton del dialogo no tiene que reproducir el video.
- 2026-11-08 · **Exportar trabaja sobre una copia de las pistas** tomada al apretar el boton, sin el historial de deshacer (hasta 200
  copias para nada). Editar durante la exportacion no cambia el archivo. Un trabajo a la vez.
- 2026-11-08 · **Exportar con el modo Automatico usa el procesador** (calidad del archivo final); solo "GPU" elegido a mano usa el
  codificador de hardware, con respaldo a CPU y aviso si falla.
- 2026-11-08 · **mostrar_en_carpeta no acepta rutas de la interfaz**: abre solo el ultimo archivo que la app exporto (no se puede usar
  la API para abrir cualquier cosa en el explorador).
- 2026-11-08 · **Esc no cierra el dialogo durante la exportacion**; se cancela con el boton (cancel + preventDefault).
- 2026-11-08 · **Version portatil = copia del Python de desarrollo + las bibliotecas que la app usa + ffmpeg.exe del PATH** (script
  construir_portatil.py). No se descarga el Python "embebido" de python.org porque descargar esta prohibido en este trabajo; copiar un
  Python ya instalado anda igual (se verifico aislado, con PYTHONPATH envenenado y sin Python ni ffmpeg en el PATH). Las dependencias
  se calculan con importlib.metadata (evaluando marcadores), no a mano. El script solo borra una carpeta que el mismo armo (marca).
- 2026-11-08 · **Los datos de la app (ajustes, registro, cache) van junto al programa si se puede escribir ahi; si no, en
  %LOCALAPPDATA%\Moviola.** La version portatil puede quedar en una carpeta de solo lectura o en red. En desarrollo no cambia nada.
- 2026-11-08 · **C11 (contador "000 / 359")**: se deja. Los cuadros se cuentan desde 0 (como el timecode de los editores) y el total
  muestra el ULTIMO indice, asi al final el contador dice 359 / 359. Cambiar solo el total a "360" dejaria el final en "359 / 360".
  **C12** ("1 s" con 29,97 fps): se deja; el salto de un segundo cae en el cuadro mas cercano, que es lo esperable.
- 2026-11-08 · **El nombre "Moviola" queda.** Diego busco y no encontro nada a mano. Verificacion de Claude (busqueda web, sin acceso a las
  bases oficiales): no hay otro software con ese nombre salvo una app de edicion para Meta Quest (SideQuest, 2024); es el nombre historico
  de la mesa de montaje de cine (Moviola Company, 1924); aparece una marca de EE. UU. MOVIOLA (reg. 3507121, 2008, Filmtools Inc.,
  Burbank) en servicios de la clase 41 y una marca VIDEOLA ya inactiva de Magnasync/Moviola Corp. En Argentina no se pudo confirmar
  nada (la base del INPI no se puede consultar desde aca). Es un chequeo de internet, NO una busqueda marcaria formal.
- 2026-11-08 · **Licencia: GPL v3 o posterior** (GPL-3.0-or-later). Motivo: el paquete incluye FFmpeg "full" (--enable-gpl --enable-version3) y
  PyAV trae libx264/libx265 (GPL); todo lo repartido tiene que ser compatible con la GPL, y la v3+ es la coherente (FFmpeg es v3).
  Autores: Diego Bertelli y Claude (Anthropic), a pedido de Diego. Aclaracion incluida en LICENCIA.md: la autoria de
  una IA no esta resuelta legalmente (EE. UU.: solo personas; Argentina: ley 11.723, sin jurisprudencia firme), asi que a efectos
  legales la licencia la otorga Diego. El texto de la licencia se copio del LICENSE que trae FFmpeg (GPLv3 completo, verificado), no se descargo.
- 2026-11-08 · **Preparado para GitHub, sin subir nada**: .gitignore, .gitattributes, CONTRIBUTING.md, CHANGELOG.md, GITHUB.md (checklist,
  textos y comandos). Antes de publicar hay que limpiar datos personales de los documentos de trabajo y de las rutas de las pruebas.
- 2026-11-08 · **Fase 0 (interfaz nueva), direccion:** punto medio entre la mesa de montaje y n8n. De n8n: lienzo con grilla de puntos, paneles
  redondeados, acento coral (#FF6D5A), botones primarios llenos. De Moviola: la pelicula perforada (solo en la tira de video), el contador
  en DIN (Bahnschrift) y los clips como "nodos" con puertos coral al elegirlos. Paleta violeta de noche (#12101C lienzo, #1B1829 panel).
  Sin fuentes web (la CSP lo impide y no se descarga nada): Segoe UI Variable del sistema. Texto sobre coral OSCURO a proposito: el blanco no llega a 3:1.
- 2026-11-08 · **Fase 0, estructura:** barra superior (marca, archivo, Abrir, Aceleracion, Exportar primario) / riel izquierdo de herramientas
  agrupadas (Marcar, Cortar, Historial, Audio) / centro con visor y transporte / panel derecho de Propiedades con secciones plegables
  (Fundidos, Audio, Clip) / linea de tiempo abajo sobre el lienzo. El riel es de FILAS (icono + etiqueta) y no de columna de iconos: la altura es
  lo escaso (la ventana minima es 900x620) y el ancho sobra. El panel de Propiedades queda como base para los efectos de las fases siguientes:
  cada funcion nueva suma una seccion. Los avisos pasan a tarjetas arriba al centro (antes empujaban el resto de la pantalla).
- 2026-11-08 · **Fase 0, lo que NO se toco:** ninguna funcion nueva; los IDs que usa el JS y las pruebas se conservaron. Se cambio solo lo minimo en
  edicion.js (la etiqueta de Borrar, mostrar/ocultar secciones del panel, colores del espectro). Las columnas del espacio de trabajo son explicitas
  (si un lado esta oculto, el centro no se corre).
- 2026-11-08 · **Paleta APROBADA por Diego** ("paleta como esta"): violeta de noche + acento coral. Valores definitivos: lienzo #12101C, panel #1B1829,
  panel alto #242038, borde #342F4E, texto #EFECFA / #AEA9C8 / #7A7599, coral #FF6D5A (hover #FF8A7A), rosa de error #FF5C80, menta de info #5FD6A6,
  espectro #B7ABFF -> #6F5FE0. Estos son los colores del logo (idea 3 de IDEAS.md) y de todo lo que se agregue en las fases siguientes.
- 2026-11-08 · **Fase 1: efectos por clip.** Cada clip tiene una lista `efectos` ({id, tipo, activo, params}). El catalogo vive en UN lugar
  (motor/efectos.py): ahi se declara cada efecto con sus ajustes (rango, valor por defecto, unidad) y su traduccion a un filtro de ffmpeg. De ese
  catalogo salen solas la validacion, los controles de la interfaz (efectos.js no conoce ningun efecto) y el grafo del exportador. Agregar un efecto
  nuevo = una entrada en EFECTOS + su traduccion.
- 2026-11-08 · **Orden de los efectos:** despues de encuadrar/escalar y antes de los fundidos (un fundido a negro tiene que oscurecer tambien el
  color ya corregido); en audio, antes del volumen y de los fundidos. El orden dentro de la lista cambia el resultado y se puede reordenar.
- 2026-11-08 · **Un valor fuera de rango se RECHAZA, no se recorta en silencio**: si no, lo que se ve y lo que se exporta pueden no coincidir.
  Un efecto de video solo entra en un clip de video y uno de audio en uno de audio. Apagar un efecto no pierde sus valores.
- 2026-11-08 · **Al cortar un clip, cada mitad lleva SU copia de los efectos (ids nuevos)**: tocar uno no toca el otro. El exportador une dos clips
  contiguos solo si tienen la misma "firma" de efectos (motor/efectos.firma), asi que un efecto en una sola mitad nunca se pierde ni se estira.
- 2026-11-08 · **Vista previa de efectos: solo los de video, y aproximada** (filtro CSS del navegador sobre el visor). Los de audio se oyen al
  exportar y el panel lo dice. Lo exportado es lo exacto. El control se mueve en vivo y se guarda UN cambio al soltarlo (no llena el historial).
- 2026-11-08 · **Efectos de ejemplo de esta fase:** Brillo/contraste/saturacion (eq), Voltear (hflip/vflip), Quitar graves (highpass). Ninguno cambia la
  duracion ni el tiempo: los que si (velocidad, reversa, cámara lenta) rompen la cuenta de cuadros exacta y van en la fase 4 con su propio diseño.
- 2026-11-08 · **Un proyecto guardado antes de los efectos se abre sin efectos** (cargar() completa `efectos` y el contador de ids).
- 2026-11-08 · **Fase 2 (audio): 11 efectos nuevos por clip** con el mismo mecanismo de la fase 1 (catalogo en motor/efectos.py): Quitar agudos, Graves y agudos,
  Quitar ruido de fondo (afftdn), Quitar clics (adeclick), Nivelar la voz (speechnorm), Compresor, Puerta de ruido (agate), Limitador, Eco, Cambiar el tono
  (rubberband, sin cambiar la duracion) y Al reves (areverse). La interfaz los muestra sin codigo nuevo.
- 2026-11-08 · **BUG de la fase 1, corregido:** el exportador trataba como "neutro" a un efecto con sus valores POR DEFECTO, asi que Quitar graves a 80 Hz
  (el valor inicial) no se aplicaba. Ahora cada efecto declara explicitamente que valores lo vuelven neutro (`neutro`); sin esa clave siempre actua.
- 2026-11-08 · **Un clip de audio con efectos se fuerza a durar EXACTAMENTE lo que dura** (apad + atrim al final de sus efectos): el eco y el cambio de tono
  agregan o quitan milisegundos y, sin esto, todo lo que viene despues se correria y el audio se desfasaria del video. El eco, por eso, termina con el clip.
- 2026-11-08 · **Se dejan para la fase 4 la velocidad (atempo) y el ducking**: la velocidad cambia la duracion del clip (necesita un modelo de tiempo
  propio, junto con la velocidad del video) y el ducking (bajar la musica cuando habla alguien) es de DOS pistas a la vez, no de un clip. "Al reves" y
  "Cambiar el tono" si entran porque no cambian la duracion. arnndn (RNNoise) no entra: necesita un archivo de modelo que no se puede descargar.
- 2026-11-08 · **Cortar silencios (motor/silencios.py):** una pasada de silencedetect por archivo sobre el audio ORIGINAL de A1 (no sobre el resultado de
  efectos), llevada a la linea de tiempo clip por clip; los silencios que se tocan o cruzan un corte se unen; se dejan 0,1 s de margen a cada lado (para no
  comerse el inicio de una palabra); un silencio que un corte dejo mas corto que la duracion minima ya no cuenta. Borrar = `borrar_rangos`: de atras para
  adelante, cerrando cada hueco en TODAS las pistas, en UN solo paso de deshacer. Buscar no cambia nada; los resultados se descartan si se mueve un control.
- 2026-11-08 · **Medir el volumen** usa la misma primera pasada de loudnorm que exportar: mide la mezcla COMO QUEDA (con efectos, volumen y fundidos).
- 2026-11-08 · Nota de medicion: pasar mono a estereo en ffmpeg baja 3 dB (ley de panorama); las pruebas comparan siempre contra la misma fuente sin efecto.
- 2026-11-08 · **Fase 3 (video-imagen): 10 efectos de video nuevos** con el mismo catalogo: Temperatura de color, Curvas de luz, LUT (.cube/.3dl), Reducir ruido de
  imagen (hqdn3d rapido / nlmeans fino), Enfocar o suavizar, Estabilizar, Rotar, Recortar bordes, Corregir distorsion de lente y Enderezar el horizonte. El catalogo ahora
  tiene parametros de tipo lista ("opcion") y archivo, y marca cuales se ven en la vista previa (`vista_previa`) y cuales llevan un aviso.
- 2026-11-08 · **Etapa de un efecto de video ("antes" / "despues" de encuadrar):** los que cambian el TAMANO de la imagen (rotar 90, recortar bordes) van antes de
  encuadrar, asi el formato de salida (9:16, 16:9, original...) trabaja con la imagen ya girada o recortada y todos los clips salen del mismo tamano; el tamano
  "original" tambien los tiene en cuenta. El resto va despues y antes de los fundidos.
- 2026-11-08 · **Archivos externos (LUT) y analisis previos van a una carpeta de trabajo temporal** y los filtros usan solo el NOMBRE del archivo (cwd = esa carpeta):
  nada de escapar rutas de Windows con espacios y dos puntos dentro del filtro. La carpeta se borra al terminar. Una LUT que ya no existe al exportar da un error claro.
- 2026-11-08 · **Estabilizar = vidstab en dos pasadas, y solo eso.** Se midio con una escena estatica con textura y un marcador, vista por una "camara" que tiembla: el temblor
  bajo de 25,8 a 0,0 px. Dos hallazgos: (1) `mincontrast` por defecto (0,25) descarta zonas de poco contraste y deja la estabilizacion en la mitad; con 0,1 funciona; (2) `deshake`
  EMPEORABA (de 27 a 29-85 px segun el rango) en esas pruebas, asi que NO se ofrece: no se vende un metodo que no se pudo demostrar. El analisis ve la imagen exactamente como llega
  al efecto (todo lo que va antes en la cadena, incluido un corte).
- 2026-11-08 · **Transiciones entre clips (xfade + acrossfade):** una transicion de ENTRADA de un clip, CENTRADA en el corte: toma la mitad de su duracion de la imagen y el sonido que
  SOBRAN a cada lado (fuera del tramo usado), asi que **la duracion del proyecto no cambia** y los cuadros fuera de la transicion siguen siendo exactos. La duracion maxima sale de lo que
  sobra a cada lado y de lo que dura cada clip (`transicion_maxima`); se redondea para abajo a cuadros PARES para que cada mitad sea de cuadros enteros. Una transicion entre dos mitades de la MISMA toma continua es invisible (muestran el mismo
  instante): sirve cuando se borro algo en el medio o son tomas distintas. Se pone en el grupo (video y audio enlazado). 10 tipos.
- 2026-11-08 · **Una transicion reemplaza a los fundidos de sus dos bordes** (el motor los pone en 0 y no deja crear uno nuevo ahi, con un aviso que lo explica). Si un corte o un borrado la deja sin
  clip pegado o sin material, el motor la saca sola (dentro del mismo paso de deshacer). Nunca se unen (en el exportador) dos clips a traves de una transicion.
- 2026-11-08 · **Lo que quedo afuera de la fase 3, y por que:** `cropdetect` (detectar barras negras solo) y `v360` (video 360): el primero necesita una accion de analisis dentro de la tarjeta
  del efecto (la arquitectura actual de tarjetas no la tiene; "Recortar bordes" se ajusta a mano) y el segundo es un caso muy de nicho (necesita fuentes equirectangulares). Sin vista previa
  en el visor: temperatura, curvas, LUT, ruido, enfoque, estabilizar, rotar, recorte, lente, enderezar y las transiciones (se ven al exportar; la interfaz lo dice en cada tarjeta).
- 2026-11-08 · Notas de medicion: el video guarda el gris en rango LIMITADO (Y 16-235), asi que lo que se VE no es el numero que se escribio; las barras de color saturadas (255,0,0...) no sirven para medir
  una curva (el recorte a 0 y 255 las deja iguales): se midieron grises planos.
- 2026-11-08 · **Orden de Diego: modo AUTONOMO otra vez** ("preparate para que se corte la sesion por tiempo y retoma de manera automatica cuando se restituya; segui sin consultarme, automatiza todo").
  Se reactivo la tarea programada `editor-video-reanudar` (cada 30 min; si .latido tiene menos de 45 min no toca nada) con un prompt que lee el "PLAN VIGENTE" de ESTADO.md y retoma desde la primera fase
  sin tachar. Quedan F4-F7 y el CIERRE. NO se hace sin Diego: el logo (gasta sus creditos de Higgsfield) ni la descarga de YouTube (riesgo legal). Reglas duras de siempre: sin internet/descargas/instalaciones,
  sin git ni publicar, escribir solo en editor-video, editor-video-respaldos y el scratchpad, paleta y nombre fijos.
- 2026-11-08 · **Fase 4a (tiempo): la REGLA DE TIEMPO del modelo cambia.** Un clip dura en la linea de tiempo `(hasta - desde) / velocidad` (0,25x a 4x). `largo`, `fin`, `a_fuente` y `a_linea`
  la incorporan, y con ellas todo lo que las usa: cortar (el corte en la linea cae en el segundo de la FUENTE que corresponde y se lleva al limite de cuadro EXACTO: ida y vuelta con la velocidad dejaba 1e-7 de error
  y `validar()` lo exige exacto), borrar tramos, fundidos, silencios (se llevan a la linea clip por clip), y las transiciones (el material sobrante se cuenta en segundos de la LINEA: a 4x una toma de 4 s dura 1 s).
- 2026-11-08 · **Cambiar la velocidad es un "ripple"**: todo lo que empieza despues del clip, en TODAS las pistas, se corre lo que el clip se acorta o se alarga (igual que borrar un tramo cierra el hueco en todas). Si eso hiciera
  que dos clips de una misma pista (por ejemplo dos musicas) se pisen, la operacion se rechaza con un mensaje que lo explica y no cambia nada. La velocidad es del GRUPO (video + su audio enlazado).
- 2026-11-08 · **Audio a otra velocidad:** por defecto conserva el tono (`atempo`, encadenado por debajo de 0,5); "como una cinta" (`asetrate`+`aresample`) lo deja subir o bajar. El clip se fuerza a durar exacto (como con los efectos).
  **Video a otra velocidad:** `setpts=PTS/v` y, ademas, la cantidad de cuadros del clip se fija EXACTA sobre el tiempo acumulado (`tpad`+`trim=end_frame`): el largo de un clip ya no es multiplo del cuadro de salida y el redondeo se acumularia,
  corriendo el video del audio. Camara lenta suave opcional (`minterpolate`, lento).
- 2026-11-08 · **Reversa (video `reverse` + audio `areverse`), solo del clip:** al reves el primer cuadro de la linea es el ultimo de la fuente; cortar un clip al reves deja a la IZQUIERDA el final de la fuente. `reverse` guarda todos los
  cuadros del clip en memoria: si eso pasa de unos 3 GB se rechaza ANTES de empezar con un mensaje claro (un clip al reves de 60 s en 1080x1920 serian 5,6 GB). Un clip al reves no admite transicion (ni se puede poner la reversa con una).
  La vista previa NO reproduce un tramo al reves (el navegador no puede): avisa y se recorre con las flechas; la velocidad si se reproduce (`playbackRate`, con o sin conservar el tono).
- 2026-11-08 · **Repetir un clip N veces (2 a 20)** es una operacion de copias con ripple (no una propiedad nueva del tiempo): el fundido de entrada queda solo en la primera y el de salida solo en la ultima.
- 2026-11-08 · **Ducking = ajuste de PISTA** (`pista.ducking = {activo, reduccion}`), no de clip, porque trabaja con dos pistas a la vez: la musica se comprime con A1 como disparador (`sidechaincompress`, A1 se duplica con `asplit`).
  Se midio: con 12 dB pedidos la musica bajo ~10 dB mientras habla la voz, volvio a su nivel al callar, y la voz no se toco. Si A1 esta silenciada no hay disparador y no se aplica.
- 2026-11-08 · **Fase 4b (composicion): efectos con ENTRADAS EXTRA.** Un logo o un fondo de reemplazo son archivos que se leen aparte, asi que no caben en la cadena lineal de filtros del clip. Esos efectos se marcan
  `COMPLEJOS` (`superponer`, `quitar_fondo`) y el exportador, al llegar a uno, cierra la cadena que lleva (`[entrada]cadena[vcN]`) y arma un SUBGRAFO (`movie=` + `scale` + `overlay`) cuya salida es la entrada de lo que siga.
  `efectos.subgrafo()` devuelve las lineas y la etiqueta de salida. Asi se pueden poner en cualquier orden con los demas efectos.
- 2026-11-08 · **Archivos externos siempre COPIADOS a la carpeta de trabajo** (la imagen del logo, la del fondo, la letra, y el texto en un `.txt` UTF-8): el filtro recibe un nombre sin carpetas ni espacios y nunca hay que escapar rutas de Windows
  ni comillas. El texto va con `textfile=` y `expansion=none`: un `%{pts}` o unas comillas escritas por la persona se dibujan tal cual, no se interpretan. Las 8 letras del catalogo son las que Windows trae seguras (`C:\Windows\Fonts`);
  si una falta, error claro que pide elegir otra.
- 2026-11-08 · **Imagen de fondo en «quitar fondo»**: un lienzo (`color=`) del largo del clip con la imagen encima por `overlay` (la imagen es UN cuadro y el overlay lo repite). Probe primero `movie=...:loop=0` y COLGO ffmpeg (los tiempos de
  la imagen en bucle no avanzan): descartado. Regla: nada de bucles infinitos de `movie`, siempre una fuente finita (`color=...:d=`).
- 2026-11-08 · **Tipo de ajuste nuevo `texto`** (hasta N letras, sin NUL) y el selector de archivos del sistema ahora acepta una lista de extensiones (solo las del catalogo: LUT e imagenes). El tiempo del texto («aparece a los / desaparece a los»)
  se cuenta desde el principio del CLIP (se le suma lo que la transicion agrega antes).
- 2026-11-08 · **Zoom lento (zoompan)**: se agranda el doble antes (`scale=iw*2`) para que el recorte de enteros no «tiemble», `d=1` y el avance por numero de cuadro de salida (`on`). Se mide: con 2x el ultimo cuadro es la mitad central ampliada
  (diferencia 3 contra 97 del video sin zoom).
- 2026-11-08 · **Estos efectos NO tienen vista previa en el visor** (como los de limpieza): la tarjeta avisa «Se ve al exportar». Es una decision de alcance, no un olvido: simular overlay/chroma/zoompan en el navegador seria otro motor para mantener.
- 2026-11-08 · **BUG de F4a hallado y arreglado al armar la prueba de 4b**: un clip con velocidad seguido de otro con transicion salia con el video de la mitad de largo (el `offset` del `xfade` usaba el largo en la fuente, no en la linea de tiempo).
  Ahora `prueba_tiempo.py` lo mide (150 cuadros, 5 s en imagen y sonido, cada cuadro de donde toca).
- 2026-11-09 · **Fase 5 (subtitulos): las frases viven en la LINEA DE TIEMPO, no en la fuente.** `proyecto.subtitulos = {frases: [{id, inicio, fin, texto}], estilo, huella}`. Se quemaban sobre el video ya armado (`[vcat]ass=...[vout]` al
  final del grafo), asi que no les importan los cortes, la velocidad ni las transiciones. Entran al historial (Deshacer) y se guardan con el proyecto.
- 2026-11-09 · **Si el montaje cambia DESPUES de transcribir, no se mueven solas**: `huella` es una firma de como esta armada la linea (clips, tramos, velocidad, reversa); si deja de coincidir el proyecto marca `subtitulos_desactualizados` y el
  dialogo avisa «pueden estar corridas» con un boton «Están bien así». Mover las frases automaticamente en cada operacion (borrar, velocidad, repetir...) era una fuente enorme de errores para poco; esto es honesto y simple.
- 2026-11-09 · **Transcripcion con el whisper que YA esta en la PC, sin descargar nada**: `whisper-cli` (en el PATH o en `%LOCALAPPDATA%\Programs\whisper.cpp`) y el mejor modelo `ggml-*.bin` que haya en `~/whisper-modelos` o `~/whisper.cpp/models`
  (o la variable `WHISPER_MODEL`). Si falta algo, el dialogo lo dice con palabras y deja escribir las frases a mano. El paquete portatil NO lo lleva (el modelo pesa 1,6 GB): usa el de la PC donde corre.
- 2026-11-09 · **Se transcribe el audio de A1 TAL COMO QUEDA en el montaje**: el exportador renderiza solo la pista A1 a un WAV (con cortes, velocidad, efectos y volumen) y whisper corre sobre ese archivo: los tiempos que devuelve ya son los de la
  linea de tiempo, sin mapear nada. Salida `-oj -ml N -sow` (frases de hasta N letras cortadas en palabra, JSON UTF-8: probe `-ml 1` y rompe las letras con tilde). Se descartan las frases que whisper inventa sobre el silencio
  (lista de muletillas conocidas) y las que caen donde no hay voz.
- 2026-11-09 · **Quemar con libass (`ass=`)**: se escribe un `.ass` en la resolucion exacta de la salida (1 unidad = 1 pixel, tamano = % del alto) y la letra elegida se copia a la carpeta de trabajo (`fontsdir=.`). Estilo: letra (las 8 del catalogo
  de efectos), tamano, color, contorno, fondo oscuro, mayusculas, posicion (abajo/centro/arriba) y distancia al borde. El texto de la persona se limpia (llaves y barras no son codigos .ass). Tambien `.srt` y `.vtt` al lado, con el mismo nombre.
- 2026-11-09 · **Vista previa en el visor**: la frase actual se dibuja sobre la IMAGEN (no sobre todo el visor, que deja bordes), con una aproximacion del estilo en CSS. Es una vista previa: el resultado exacto es el quemado.
- 2026-11-09 · **Deteccion de escenas/negros/congelados**: una sola pasada de ffmpeg por archivo con `scdet`, `blackdetect` y `freezedetect` juntos, llevada a la linea de tiempo clip por clip (igual que los silencios: con velocidad y reversa). Un cambio a menos
  de 0,12 s del borde de un clip no se ofrece (ya es un corte). Acciones: cortar en los cambios (`dividir_varios`, un solo paso de Deshacer) y sacar negros o congelados (`borrar_rangos`). Nota: `scdet` mira el brillo, asi que un cambio entre dos
  imagenes de brillo parecido (negro a azul oscuro) puede no aparecer; se baja la sensibilidad.
- 2026-11-09 · **Bug de F2 arreglado**: `blackdetect` escribe inicio, final y duracion en UNA sola linea; el analisis tomaba solo el inicio. Ahora la prueba (`prueba_escenas.py`) lo mide.
- 2026-11-09 · **Fase 6 (salida): el «formato» de video (original / vertical / horizontal / cuadrado) y el «tipo de archivo» son dos ejes distintos.** El formato dice la forma de la imagen; el tipo (`PERFILES`) dice contenedor + codec:
  MP4 H.264 (por defecto, el de siempre), MP4 H.265, MP4 AV1 (libsvtav1), WebM VP9 + Opus, MOV ProRes 422 (+ PCM), MKV H.264 y GIF. Todos aceptan cualquier formato de imagen, subtitulos quemados y los efectos.
- 2026-11-09 · **Calidad = alta / equilibrada / liviana**, traducida a CRF por codec (H.264 18/23/28, H.265 22/26/31, AV1 28/35/42, VP9 28/34/41). ProRes y GIF no tienen calidad para elegir. Se midio con VMAF (solo en pruebas, `libvmaf`): con «alta» todos pasan de 98
  sobre una fuente de prueba, y en H.264 el orden alta > equilibrada > liviana se cumple tanto en peso como en puntaje.
- 2026-11-09 · **GIF**: la paleta se arma DENTRO del grafo (`fps`, `scale` lanczos, `palettegen stats_mode=diff` + `paletteuse` con dither bayer): la mejor paleta de 256 colores de ESE video. Sin sonido (no se arma el audio). Ancho 120-1920 (par), cuadros 10/15/20/25,
  maximo 2 minutos (error claro: pesaria muchisimo). La duracion del GIF se mide en centesimas de segundo: se midio que 10, 15 y 25 cuadros/s dan 3,00 s en una fuente de 3 s (el chequeo de duracion del exportador acepta 4 % de desvio para GIF).
- 2026-11-09 · **VMAF mide mal los contenedores de tiempos en milisegundos (WebM, MKV)** si no se fija la cadencia: ahi los cuadros se emparejan corridos y el puntaje cae (80 en vez de 99). La medicion hace `fps=30` a los dos lados. No era un problema del archivo:
  el codigo de barras confirma que los 90 cuadros salen en orden.
- 2026-11-09 · **H.265 por GPU**: `gpu.py` ya probaba los codificadores HEVC; ahora `codificador_hevc_disponible` elige uno (el del mismo fabricante que el H.264) y `args_codificador` los trae. Solo se usa si la persona eligio GPU y el tipo es MP4 H.265; si falla, vuelve al procesador y lo dice,
  como con H.264. **NO se pudo verificar en hardware real**: en esta PC (AMD RX 6500 XT) ningun codificador HEVC paso la prueba de ffmpeg, asi que la prueba lo saltea y lo dice. Con GPU, la calidad es la fija del codificador (no cuenta la calidad elegida).
- 2026-11-09 · **Audio solo**: se suman Opus (`libopus` 128k, `.opus`) y OGG (`libvorbis` q5). El nombre propuesto para el archivo ahora depende del tipo (`exportar_destino` recibe el perfil).
- 2026-11-09 · **Fase 7 (medios y proyectos). Proyecto guardado = archivo `.moviola`** (el JSON de siempre: fuentes con su ruta, pistas, clips, efectos, subtitulos, contadores; sin las tablas de cuadros ni las direcciones locales, que se vuelven a armar).
  Al abrirlo, el PRIMER video es el principal (el del visor); si falta un archivo se dice cual (y se busca tambien junto al proyecto, por si se movio la carpeta entera); si un clip es imposible, «el proyecto esta dañado». Abrir algo que falla NO toca lo que ya estaba abierto.
- 2026-11-09 · **El motor lleva la cuenta de los cambios** (`_cambios` / `_cambios_guardados`): `sin_guardar` viaja en el proyecto y la interfaz marca el boton Guardar y la etiqueta del encabezado. Deshacer tambien cuenta como cambio. Los botones de abrir (y arrastrar un archivo, y los recientes)
  preguntan «guardar y seguir / seguir sin guardar / volver»; la funcion `abrir()` que usan las pruebas NO pregunta (solo lo hace la capa de botones: `pedirAbrir`).
- 2026-11-09 · **Recuperacion del trabajo sin guardar**: 1,5 s despues del ultimo cambio se escribe sola una copia (`recuperacion.moviola` junto a los ajustes); se borra al guardar o al abrir otra cosa; si se cierra con cambios sin guardar queda, y la pantalla de inicio ofrece «Recuperarlo»
  (solo si los archivos del proyecto siguen estando). Se abre como proyecto SIN nombre y sin guardar. El runner de pruebas le da a cada prueba sus propios ajustes para que ninguna toque los de verdad.
- 2026-11-09 · **Pantalla de inicio**: «Editar un video» y «Abrir un proyecto», la lista de abiertos hace poco (hasta 8; se guardan 12; un archivo que ya no existe no aparece) y el aviso de recuperacion. Recientes en `ajustes.json`.
- 2026-11-09 · **Varios videos: lo que se hizo y por que asi.** El modelo ya soportaba varias fuentes; lo nuevo es `insertar_fuente` (al final, o en el BORDE DE CLIP mas cercano al cursor, corriendo todo lo que sigue en todas las pistas), `mover_grupo` (cambia el orden: cierra el hueco y abre otro) y `quitar_fuente`
  (sin historial: no es una edicion de la linea de tiempo). Un video sin audio no deja huecos raros: solo no tiene clip en A1 (el exportador pone silencio). La salida toma el tamano y los cuadros por segundo del PRIMER clip, como ya hacia.
- 2026-11-09 · **El visor con varios archivos**: la linea de tiempo sigue siendo una lista de (cuadro de la fuente, segundo de la linea) pero ahora con UN contexto por archivo (`ctxFuente`: cuadros por segundo, tabla de cuadros si es VFR, cantidad) y una tabla paralela `L.tF` (de que archivo sale cada cuadro). `GET /frame` acepta `f=<id>`
  (validado con una expresion regular) y el motor abre cada video la primera vez que se lo piden (maximo 3 abiertos ademas del principal). Los datos de cada video nuevo se piden solos (`medio_info`: cuadros por segundo, tabla, espectro, miniaturas, como reproducirlo) y, al llegar, la linea de tiempo se rearma.
- 2026-11-09 · **Reproduccion de varios archivos**: un solo `<video>`; al pasar de un tramo a otro de OTRO archivo se le cambia el `src` (hay un instante de carga: es la vista previa, al exportar no existe). Si el archivo no se puede reproducir (su copia se esta preparando) se frena y se explica. Un formato que el navegador no abre
  recibe SU copia de reproduccion (por archivo, con avance). Bug encontrado al probarlo: cuando un tramo llega al final de SU archivo el `<video>` dispara `ended` antes de que el bucle vea el final del tramo: ahora `ended` tambien pasa al tramo siguiente.
- 2026-11-09 · **Limite conocido**: un proyecto que empezo con un AUDIO no puede sumar videos desde el panel (el visor esta en modo audio); el boton se apaga y lo explica. Reordenar con botones «Mover antes / Mover despues» (no arrastrando). No se agrego «reencontrar archivos faltantes» con un dialogo: se dice cuales faltan.
- 2026-11-09 · **Logo de Moviola (idea 3, pedido por Diego: «hacé el logo, gastá lo menos posible; una moviola estilizada con la paleta»).** Saldo en Higgsfield: 2 créditos (plan gratuito: no deja usar `gpt_image_2_6`, y Recraft vector costaba 2,5). Se gastaron **0,15 créditos** (una imagen `z_image`):
  `logo/moviola-higgsfield.png` (2048x2048, una moviola con dos carretes, visor y pantalla, en violeta y coral; el fondo salió algo mas claro que #12101C). Ademas se dibujo a mano, **gratis y con la paleta exacta**, `logo/moviola-icono.svg` (vectorial: carretes, cinta con perforaciones coral, pantalla con barras de espectro, sobre #12101C).
  El SVG es el que se usa en la app (icono de la pestaña/ventana); el PNG queda como alternativa de arte. Saldo que queda: ~1,85 créditos.
- 2026-11-09 · **Diego eligió el logo de Higgsfield** (la moviola generada, `logo/moviola-higgsfield.png`): es el que usa la app (`web/logo.png` de 512 px en la pantalla de inicio y `web/logo-256.png` como icono de la pestaña). El SVG dibujado a mano queda en `logo/` como alternativa vectorial.
- 2026-11-09 · **Fase 8: bajar de YouTube (idea 4), pedido por Diego** («no quiero hacer algo ilegal, solo voy a bajar videos de libre difusion; YouTube bloquea lo que no se puede bajar»). Claude lo implemento con estas salvaguardas, que son decision de diseño y no se sacan sin hablar con Diego:
  (1) **solo YouTube y de a UN video** (`validar_url`: https, youtube.com / youtu.be, sin usuario ni clave, se queda con el id y tira la lista, el tiempo y el rastreo; el id va despues de «--» para que nunca se tome por una opcion);
  (2) **confirmacion obligatoria** de que se tiene derecho a usar el video (casilla en la interfaz Y exigida por la API: tiene que llegar exactamente `true`); el dialogo dice «tuyos, de libre difusion o con licencia que lo permita»;
  (3) **no se saltea NADA**: ningun argumento de cookies, proxy, cambio de pais, credenciales ni formatos protegidos (la prueba lo comprueba sobre los argumentos reales); si YouTube lo bloquea, el motivo se muestra en palabras claras y termina ahi;
  (4) **Moviola no descarga ni instala yt-dlp**: usa el que ya haya en el equipo (PATH, `bin\` del programa o WinGet) y, si falta, explica como conseguirlo (`winget install yt-dlp.yt-dlp`); (5) nunca pisa archivos (`--no-overwrites`) y baja a una carpeta propia (`Videos\Moviola descargas`).
  Se prueba SIN internet con un yt-dlp de mentira (`pruebas/falso_ytdlp.py`) que habla como el verdadero. Importante: nadie probo todavia con el yt-dlp real ni contra YouTube (Claude no usa internet en este trabajo): la primera vez en la PC de Diego hay que mirar que ande; si YouTube cambia algo, se actualiza yt-dlp, no Moviola.
  Cancelar mata el proceso aunque yt-dlp este callado (un vigilante aparte; antes esperaba a la proxima linea de salida).
- 2026-11-09 · **Plan 2 (pedido de Diego: «Aplica tus 3 propuestas»): F9 = presets, lotes y linea de comandos.** `motor/lotes.py` hace TODO sin ventana (y sin tocar el proyecto abierto: trabaja sobre una copia): `proyecto_desde` (video, audio o `.moviola`, con la misma busqueda de archivos movidos), `preparar_preset` (5 recetas de fabrica: reel, youtube, podcast, whatsapp, clase; los cambios se validan y se mezclan ENCIMA, nunca se tocan las de fabrica), `procesar` (abrir → cortar silencios → transcribir y poner subtitulos → exportar, con el avance de 0 a 1 sobre todo el trabajo) y `procesar_lote` (de a un archivo; uno que falla NO detiene a los demas salvo `continuar=False`; cancelar se reporta como «cancelado», no como error). Decisiones: (1) **si falta una herramienta el paso se saltea y se avisa** (sin whisper el preset exporta igual y dice por que no hay subtitulos); (2) **un audio con una receta de video** se exporta como MP3 y lo avisa, en vez de fallar; (3) la salida por defecto es una carpeta `moviola-salida` AL LADO del original (y esa carpeta no se vuelve a procesar con «recursivo»); (4) los presets exportan siempre con el procesador (como el modo Automatico) y con la calidad de la receta.
  `moviola.py` es la misma funcion por linea de comandos (`presets`, `procesar`, `exportar`, `silencios`, `transcribir`, `medir`, `herramientas`; `--json` para otros programas; codigos de salida 0 / 1 / 2 / 130). Sin ventana, sin internet. La version portatil trae `Moviola-comandos.bat`.
  En la interfaz: «Reel en un clic» (boton del riel «Con un preset…» y «Procesar varios» en la pantalla de inicio): elegir receta, ajustar silencios / subtitulos / volumen / idioma, carpeta, avance con cancelar y lista de resultados por archivo. Mientras corre un preset no se puede exportar a mano (los dos usan ffmpeg a la vez) y el motor lo explica.
  Bug previo encontrado de paso: `silencios.js` y `exportar.js` definian la misma funcion global `mostrarError` (la ultima cargada pisaba a la otra, asi que un error de silencios se escribia en el dialogo de exportar). Ahora la de silencios es `errorSil`. REGLA: los scripts de `web/` comparten el espacio global; cada archivo nuevo usa nombres con su prefijo.
- 2026-11-09 · **F10: edicion por texto y karaoke.** (1) **Tiempos por palabra**: whisper `-ojf -dtw <modelo> -nfa` (DTW exige apagar flash attention; el nombre del preset sale del archivo del modelo, y si falla se repite sin DTW). Los tokens se unen por BYTES (se lee el JSON como latin-1 y se vuelve a UTF-8: una tilde queda partida entre dos tokens), «¿» y «¡» se pegan a la palabra que sigue. **`t_dtw` marca donde TERMINA el token** (medido: llegaba ~0,28 s tarde si se tomaba como inicio): es el ancla del final de cada palabra. (2) **Ajuste con el sonido** (`afinar_palabras`): cerca del final de cada palabra se busca el silencio entre dos tramos con voz y se corta en el MEDIO (en una pausa larga, cerca de la palabra que termina); cada palabra guarda `inicio`/`fin` (cortes, sin huecos entre palabras), `voz` (empieza a sonar) y `habla` (deja de sonar). Contra palabras sintetizadas por separado: error al empezar ≤ 20 ms. El orden del texto SIEMPRE se respeta (primer intento: ordenar por tiempo desordenaba el texto); tiempos amontonados se reparten por letras (`reparar_tiempos`). (3) **Modelo**: `subtitulos.palabras` + `frases[].palabras` (ids). `palabras_borrar` = `borrar_rangos` de lo que ocupan; `borrar_rango` corre palabras y frases SOLO si habia palabras y los subtitulos estaban al dia (sin palabras, el comportamiento viejo: queda «desactualizado»); una palabra se va si el centro de LO QUE SUENA cae en el tramo. `huella_linea` ya no cambia al dividir un clip en dos. Si el texto de una frase se edita a mano, se desengancha de las palabras. (4) **Karaoke**: estilo `karaoke` + `resaltado`; el .ass escribe la frase una vez por palabra con `{\1c&H..&}` (el texto no se mueve); sin palabras medidas, el tiempo se reparte por letras. Tambien se dibuja sobre el visor. (5) **Panel** `web/texto.js`: lateral y no modal (el video sigue a la vista), Supr borra las palabras elegidas (no el clip), muletillas (eh/em/mm, «o sea», bueno, digamos, tipo) que se MARCAN para revisar y no se borran solas, pausas largas (chip ⏸ y acortar todas), doble clic corrige, la palabra que suena se marca. Limite conocido: palabras de habla muy corrida (sin silencio entre ellas) tienen cortes menos exactos que con pausas.
- 2026-11-09 · **F11: la linea de tiempo con el mouse.** (1) **Zoom**: el lienzo `#carriles` se ensancha dentro de `#lt-desplazador` (overflow-x); como todo se dibujaba «como fraccion del ancho» (miniaturas, espectro, cursor, marcas) no hubo que tocar `edicion.js`. Tope de 14000 px de ancho (los canvas del espectro tienen limite) y 600 px por segundo; regla de tiempo con marcas adaptativas; Ctrl+rueda (el instante bajo el puntero queda quieto), + / − / 0, y el cursor se sigue solo (al reproducir pasa de «pagina»). Un archivo nuevo vuelve a «Ajustado». (2) **Nueva operacion del modelo `recortar_borde(grupo, lado, t)`**: acorta o estira un borde usando el material que sobra de la fuente (respeta velocidad y reversa, y el borde cae en un limite de cuadro); en el bloque principal (video + su audio) es un «ripple»: el clip empieza donde empezaba y lo que sigue se corre en todas las pistas, como al borrar un tramo; en un audio suelto no se mueve nada mas. Un clip nunca baja de 0,05 s (para sacarlo esta Borrar). Las transiciones que dejan de caber se sacan solas. (3) **Mover**: arrastrar un clip de video usa `mover_grupo` (el destino es el borde mas cercano al puntero; si lo mas cercano es uno de sus propios bordes no se mueve); un audio suelto, `mover_clip`. (4) **Iman**: cursor, marcas, principio, final y bordes de los demas clips, a 8 px; Alt lo apaga mientras se arrastra, el boton lo apaga del todo (se recuerda en el navegador). (5) Un clic comun sigue eligiendo y llevando el cursor: un clic sobre el cuerpo de un clip es un arrastre solo despues de 5 px; sobre un borde (8 px) empieza el recorte enseguida. Esc cancela. Todo en `web/linea-tiempo.js` (nuevo): `edicion.js` y `app.js` casi no cambiaron. Limite conocido: no se mueven clips entre pistas (arriba/abajo) ni se estira un clip de video alargando mas alla del material de la fuente. Tambien: el logo de la barra superior es ahora la moviola (antes dos puntos y una linea).
- 2026-11-09 · **Encabezado**: a pedido de Diego, el logo de la moviola (`web/logo-256.png`) reemplaza los dos puntos y la linea, y la palabra «Moviola» es una imagen generada en Higgsfield (`gpt_image_2`, 0,5 creditos: **quedan ~1,35**) con letra cursiva de movimiento y degradado lavanda → coral, sin fondo (`web/marca.png`, hecha con `logo/moviola-palabra-higgsfield.png`; el original queda en `logo/`). Se probo antes con texto CSS (Segoe UI Black cursiva) y Diego pidio una letra mejor.
- 2026-11-09 · **La palabra «Moviola» del encabezado, segunda version**: Diego dijo que la primera seguia con «lineas rectas» y pidio algo mas curvo: se genero otra en Higgsfield (`gpt_image_2`, 0,5 creditos: **quedan ~0,85**), letra manuscrita fluida con cola, degradado lavanda → coral (`logo/moviola-palabra-curva-higgsfield.png` → `web/marca.png`). La anterior queda en `logo/`.
- 2026-11-09 · **Bug real encontrado por Diego: «No pude abrir el selector de archivos»** al apretar «Editar un video». Causa: pywebview valida el NOMBRE de cada filtro de archivos y solo acepta letras, numeros y espacios; el filtro «Video, audio y proyectos» (agregado en la fase 7 al sumar los .moviola) tenia comas, asi que el cuadro real nunca abria (las pruebas reemplazan el cuadro y no lo veian; quedo anotado en `editor.log`: «is not a valid file filter»). Arreglo: «Video audio y proyectos». Nueva `pruebas/prueba_dialogos.py`: pasa cada cuadro de la API (editar, proyecto, varios videos, LUT, imagen, carpeta, guardar como) por una ventana de mentira que usa el MISMO validador de pywebview. REGLA: los nombres de filtro, sin comas ni signos.
- 2026-11-09 · **«Crear un proyecto»** (pedido de Diego): boton en la pantalla de inicio, despues de «Editar un video». Se eligen varios videos; el primero se abre, los demas se suman al panel de medios y se ponen en la linea de tiempo uno detras de otro (con su audio), y al final se abre «Guardar como…» para crear el archivo .moviola (si se cancela, el proyecto queda abierto sin guardar). Prueba: `prueba_crear_proyecto_app.py`.
- 2026-11-09 · **La ventana nativa se cortaba en la pantalla de Diego (TV de 1360x768)**: se abria siempre a 1280x860 (mas alto que el area util de 720 px) y la interfaz quedaba corrida y cortada. `app._tamano_ventana` ahora la ajusta a la pantalla principal (la que contiene el origen; 94 % del ancho y alto menos 90 px de barra y marco; en Full HD sigue 1280x860) y el minimo bajo a 480x360.
- 2026-11-09 · **Interfaz adaptable (pedido de Diego: «que sea web responsive y se adapte a las varias resoluciones y proporciones»)**. Causa raiz de los cortes: el encabezado forzaba un ancho minimo a toda la pagina (`body` era una grilla de una columna `auto`). Reglas nuevas al final de `estilo.css`: la pagina nunca se ensancha (columna `minmax(0,1fr)`, el encabezado se achica o pasa a dos filas), altura en `dvh`. Puntos de corte: ≥1700 px paneles anchos; ≤1250 se saca el detalle del archivo; ≤1000 riel de herramientas solo con iconos, atajos ocultos y encabezado en dos filas; ≤760 px (celular y tablet en vertical) y apaisado bajo (alto ≤560 y ancho ≤1000): UNA columna que se desplaza (visor, linea de tiempo, herramientas en una tira horizontal, propiedades); ventana ancha pero baja: todo mas compacto. Con el dedo (`pointer: coarse`) los blancos son mas grandes (y los bordes de recorte de la linea de tiempo, 18 px). Prueba: `pruebas/prueba_adaptable_app.py` redimensiona la ventana real por 10 tamanos (de 390x844 a 2560x1080) y verifica que nada se desborde.
- 2026-11-09 · **Pantalla de inicio**: los botones pasaron a tres columnas (Proyectos / Editar / YouTube) y el texto se reescribio («Editor de video y audio · Tu mesa de montaje.» y una descripcion de lo que hace hoy): el anterior («Abrí un video y recorrelo cuadro a cuadro…») era de cuando solo abria un video.
- 2026-11-09 · **Bajar de YouTube: «Video» o «Solo el audio (MP3)» como eleccion explicita** (pedido de Diego). Antes «solo audio» era una opcion perdida al final de la lista de calidades. Ahora el dialogo tiene un selector «Qué querés bajar» (Video MP4 / Solo el audio MP3); la lista de calidades queda solo para video y se esconde al elegir audio; el boton dice «Bajar el video» o «Bajar el audio». El motor no cambio (`calidad='audio'` = `-x --audio-format mp3 --audio-quality 0`). Un MP3 bajado se puede poner como audio en el cursor o abrir para editar.
- 2026-11-09 · **«Acerca de Moviola»** (pedido de Diego): dialogo con el logo, la **version (`app.VERSION`, hoy 1.0.0)**, quien lo hizo (Diego Bertelli y Claude, Anthropic), la licencia (GPL v3 o posterior, sin garantia), que herramientas hay en ESA computadora (FFmpeg con su version, whisper con su modelo, yt-dlp; si falta una dice como conseguirla) y los componentes libres que usa. Se abre con el boton «i» del encabezado, con el enlace de la pantalla de inicio o con F1. «Ver la licencia» abre el LICENSE del programa con el visor del sistema (`acerca_licencia` no recibe ninguna ruta: solo abre el suyo). Prueba: `prueba_acerca_app.py`. Al subir de version hay que cambiar `VERSION` en `app.py` (desde la fase D del plan de arreglos, en `api/base.py`).
- 2026-11-09 · **Instalador de consola** (pedido de Diego: «un instalador que también instale por consola todo lo que necesita Moviola»). Son scripts de
  PowerShell 5 (el que trae Windows; no hace falta instalar nada para instalar) + un `.bat` de doble clic, y `construir_instalador.py` los arma junto al paquete
  portátil en `dist\Moviola-instalador\` (+ `.zip`). Decisiones: (1) **sin administrador**: todo va a `%LOCALAPPDATA%` y `HKCU` (WebView2 y el runtime de
  Visual C++, solo si faltan, piden su propio permiso). (2) **Las rutas son las que la app ya busca** (`%LOCALAPPDATA%\Programs\whisper.cpp`, `~\whisper-modelos`,
  `<Moviola>\bin\yt-dlp.exe`): el instalador no toca el código de la app. (3) **Moviola y FFmpeg salen del paquete** (no se baja nada para lo esencial: sin internet
  igual queda andando); lo opcional (whisper, modelo, yt-dlp, WebView2) se baja y **se verifica**: los modelos con el SHA-256 que publica Hugging Face (fijado en el
  script: un modelo no cambia), whisper.cpp en una **versión fija probada** (`b5454`; la última «etiquetada» no trae programas para Windows) con su SHA-256, y
  yt-dlp la última con el `SHA2-256SUMS` de la misma versión. Si no coincide, no se instala. (4) Descarga con `curl.exe` (viene con Windows 10/11, muestra el
  avance y retoma con `-C -`) y BITS como respaldo; siempre a `.part` y se renombra recién tras verificar. (5) **No se vuelve a bajar lo que ya hay**
  (`-Forzar` lo obliga). (6) **Volver a ejecutarlo actualiza** sin tocar `ajustes.json` ni la caché; una carpeta que existe, tiene archivos y no tiene la marca
  `.moviola-instalado` **no se toca**. (7) **El desinstalador solo borra una carpeta con esa marca**, se copia a `TEMP` para poder borrar la carpeta en la que
  vive, y lo bajado aparte (whisper, modelo) se pregunta con «No» por defecto porque otros programas pueden usarlo. (8) Modelo recomendado con `-Silencioso`:
  el turbo comprimido (q5_0, 574 MB, mismo nombre de preset DTW que el completo). (9) Los `.ps1` van **UTF-8 con BOM** (sin BOM, PowerShell 5 rompe las tildes).
  (10) Una trampa encontrada al probar: en PowerShell las variables no distinguen mayúsculas, y `$MODELOS` (la tabla) pisaba al parámetro `$Modelos` (la carpeta).
- 2026-11-09 · **Revisión completa del código y versión 1.1.0** (pedido de Diego: «revisá el código completo» y después «arreglá todo»). Decisiones:
  (1) **Programas externos**: `motor/__init__.py` pone `NoDefaultCurrentDirectoryInExePath=1` (Windows y `shutil.which` dejan de mirar la carpeta actual) y
  `motor.herramienta()` nunca devuelve un nombre suelto (`CreateProcess` también miraría la carpeta actual): si el programa no está, devuelve `bin\nombre.exe`
  y falla con «no encontrado». Se eligió esto y no `os.chdir` porque la línea de comandos recibe rutas relativas. (2) **`validar` revisa primero los tipos**
  (número finito, no booleano) porque toda comparación con `NaN` da falso y lo dejaba pasar; el volumen va de 0 a 4 como en la interfaz. (3) **Los datos de cada
  archivo siguen saliendo del proyecto guardado** (volver a medir todo al abrir es lento y la duración del contenedor es aproximada en MPEG-PS): solo se ataja
  el caso grosero, un archivo que hoy dura mucho menos de lo que usan sus clips (margen: 25 % + 2 s). Una huella por archivo queda como mejora.
  (4) **Al cerrar se cancela todo y se espera hasta 6 s**; no se usó un «Job Object» de Windows porque también mataría al navegador que se abrió en modo
  navegador y al visor de la licencia. A whisper se le agregó un vigilante (puede pasar muchos segundos sin escribir). (5) **Modo navegador**: 90 s sin latido
  (una pestaña oculta late una vez por minuto) y nunca con un trabajo en curso; los diálogos de tkinter los atiende el hilo principal, que ahí solo espera.
  (6) **`ajustes.json`** se cambia con `API._cambiar_ajustes`: candado + releer en el momento de escribir. (7) **Tope del cuerpo 16 MB** (sigue acotado; una
  hora de palabras pesa ~1 MB) y las respuestas se arman con `allow_nan=False`. (8) **Instalada, los datos van al perfil** (`.moviola-instalado` junto al
  programa lo indica); la portátil sigue escribiendo al lado. (9) **`-protocol_whitelist file`** en cada entrada de FFmpeg/ffprobe y en PyAV. (10) Queda
  sabido y sin resolver: la suma de yt-dlp viene del mismo sitio que el programa (detecta una descarga rota, no una versión comprometida) y dos ventanas de
  Moviola comparten la copia de recuperación. Pruebas: `pruebas/prueba_revision.py`.
- 2026-11-26 · **Logo: tramo y lugar con el mouse (1.2.0)** (pedido de Diego: «agregale el desde-hasta y ubicarla con el mouse»). (1) El lugar libre se guarda
  como **% de lo que sobra** (`x`, `y` de 0 a 100: 0 = contra el borde izquierdo o de arriba, 100 = contra el otro), no como píxeles ni como centro: así
  la imagen nunca se sale del cuadro, vale igual con cualquier tamaño de salida y no depende del tamaño del visor. En ese modo el margen no cuenta.
  (2) La posición «libre» es una opción más de la lista; arrastrar la elige sola, y los dos controles de `x`/`y` solo se muestran con ella
  (`solo_si` en el catálogo: la interfaz sigue sin saber de ningún efecto en particular). (3) El tramo usa la misma cuenta que el texto
  (`_tramo` en `motor/efectos.py`, `enable` de ffmpeg sobre el `overlay`). (4) La vista previa dibuja la imagen con un `<img>` sobre el visor;
  el motor la sirve por `/imagen/<token>/` solo si es la imagen elegida en un efecto de logo del proyecto abierto (`API.imagen_efecto`), aparte de los
  audios para no desplazarlos. Es aproximada como el resto: el visor muestra la fuente, no el encuadre de salida. (5) Los proyectos viejos no tienen
  `x`, `y`, `desde` ni `hasta` en el logo: el exportador y la interfaz usan los valores por defecto (todo el clip). Pruebas: `prueba_composicion.py`
  (exportado medido) y `prueba_composicion_app.py` (arrastre y botón de la línea roja en la ventana real).

- 2026-12-01 · **El instalador borra la versión anterior entera** (pedido de Diego, después de que la 1.2.1 rechazara una 1.2.0 en la PC del trabajo
  con «no la creó este instalador»). Causa probable, no confirmada: la instalación 1.2.0 se cortó en el paso 6 (registro de Windows bloqueado por
  política) y la marca `.moviola-instalado` se escribía al final. (1) Se reconoce Moviola sin la marca por `app.py` + `web\index.html` + `motor\`.
  (2) La marca se escribe apenas se copian los archivos. (3) Registro y asociación de `.moviola`: si fallan, avisan y siguen. (4) Sin la marca, la app
  guarda ajustes y recuperación al lado del programa: antes de borrar se rescatan a `%LOCALAPPDATA%\Moviola` (gana el más nuevo; el otro queda como
  `.anterior`). (5) La carpeta vieja se aparta con un renombre (o sale entera o no cambia nada) y se borra recién con la nueva copiada; si robocopy
  falla, se vuelve a poner. Pruebas en `prueba_instalador.py` (3, 3b, 3c).

- 2026-12-02 · **Repaso de diseño con la guía `frontend-design` 1.1.1** (pedido de Diego). La dirección «mesa de corte» se mantiene: paleta
  violeta/coral, logo, película perforada como firma, contadores. Lo que se corrigió son rasgos de diseño genérico que la guía señala:
  (1) tres familias de letra pasan a dos: la monoespaciada (Cascadia Mono) en datos chicos sale y todo número usa la DIN de Windows
  (Bahnschrift) con cifras tabulares en toda la app (`font-variant-numeric` en `body`), como el contador de una moviola; los nombres de archivo
  van en la letra de la interfaz. (2) Los datos unidos con «·» pasan a un `<span>` cada uno, separados por aire (`ponerDatosSeparados` en
  app.js, la usan la cabecera y Medios). (3) La cabecera apila nombre y datos (`.barra__archivo`) en vez de cortarlos. (4) Bienvenida sin rótulo
  sobre el título ni rótulos en mayúsculas sobre los botones; las columnas conservan su `aria-label`. (5) Medios: la «×» va a la esquina.
  Comprobado con capturas de la ventana real y las 21 pruebas `*_app.py`.

- 2026-12-02 · **Fase 12: sincronizar por el sonido y limpiar la voz con IA.** Pedido de Diego: buscar en otros programas libres funciones
  que valga la pena sumar. El plan completo, por fases, está en `PLAN-FUNCIONES.md`.
  (1) **Sincronizar** (`motor/sincronizar.py`) usa GCC-PHAT: la correlación cruzada blanqueada se fija en cuándo pasa cada sonido y no en cuán
  fuerte suena, así coinciden dos micrófonos distintos. Hace una pasada gruesa a 1 kHz sobre todo el audio y una fina a 16 kHz en ±20 ms,
  con interpolación parabólica. La referencia es la línea de tiempo editada de A1, clip por clip: los clips con otra velocidad o al revés se
  saltean. Solo le cree a un pico que sea 2 veces más alto que el segundo mejor; si no, avisa y no mueve nada. Mover es
  `Proyecto.colocar_audio`: si cae antes del cero recorta el principio, y si pisa otro audio pasa a otra pista. Es una sola operación y se
  deshace. Hace falta numpy, que entra como dependencia nueva.
  (2) **Limpiar la voz** con DeepFilterNet 0.5.6 (`deep-filter.exe`, MIT/Apache-2.0, corre en el procesador). No es un filtro de ffmpeg: es
  una preparación de la exportación, como «estabilizar». El MISMO tramo de la entrada normal (igual `-ss` y `-t`) se pasa a mono a 48 kHz, se
  limpia con `-D` para compensar el retraso y el grafo usa ese .wav; el resto de la cadena no cambia. El nombre sale de una huella del tramo,
  así lo que se limpió para medir el volumen se reusa al exportar. «Cuánto ruido sacar» es un límite de atenuación hecho por Moviola:
  voz limpia + original × 10^(-dB/20). Moviola no baja el programa, igual que con whisper y yt-dlp: lo busca en el PATH o en
  `%LOCALAPPDATA%\Programs\DeepFilterNet`. El instalador lo pone ahí, en un paso propio ([5/7]):
  `deep-filter-0.5.6-x86_64-pc-windows-msvc.exe`, SHA-256 75e11fa16445f560cb6b021521ddb89e89270d13b83089705d98776f58fd7915, bajado y
  verificado el 2026-12-02. No va en la carpeta de Moviola, así no se vuelve a bajar en cada actualización. El manifiesto anota la carpeta
  solo si el instalador la creó, y el desinstalador pregunta antes de borrarla. Medido con el programa de verdad, con voz y ruido rosa: el
  ruido de las pausas baja 17 dB, la voz baja 1,6 dB, corrimiento 0 muestras, 2 s para 13 s de audio. Pruebas: `prueba_sincronizar.py`, `prueba_limpiar_voz.py` (con un deep-filter de mentira que
  devuelve la mitad del volumen: se comprueba muestra por muestra) y `prueba_sincronizar_app.py`.

- 2026-12-02 · **Fase 13: sin recodificar, capítulos y medidores.** Diego cerró la 12 y pidió seguir.
  (1) **Sin recodificar** (idea de LosslessCut) es un perfil más, `copia`, que delega en `motor/sin_recodificar.py`. Los cuadros clave se
  leen con PyAV (`is_keyframe`) y cada tramo se copia desde el anterior con `-ss k -c copy -avoid_negative_ts make_zero`. Se eligió correr el
  corte hacia atrás y avisar, en vez de recodificar el pedazo hasta el cuadro clave siguiente (lo que hace el «smart cut»): así es simple y
  nunca recodifica nada. Se comprueba que los paquetes copiados sean los mismos del original; solo cambian los de los cuadros clave, a los
  que ffmpeg les agrega la configuración del códec.
  (2) **Capítulos**: se arman en el motor (`motor/capitulos.py`) para poder probarlos sin ventana. Un corte se toma solo si deja un capítulo
  largo antes y después, así el último no queda corto. El texto se puede corregir en el diálogo antes de copiar.
  (3) **Medidores**: no se dibujan en la página con lo que muestra el visor, porque el visor no tiene los efectos. Se arma el cuadro con el
  mismo `_Plan` de la exportación (una copia recortada a 0,2 s, sin audio) y se agrega el filtro de ffmpeg al final del grafo. El panel no
  es modal y vuelve a medir al mover el cursor (de a un pedido por vez, como mucho 2 por segundo al reproducir).

- 2026-12-03 · **Fase 14: mejorar la resolución y cámara lenta con IA.** Diego probó y cerró la 13, autorizó bajar los dos programas.
  (1) Se eligieron las versiones ncnn con Vulkan (Real-ESRGAN y RIFE de nihui/xinntao) porque corren en cualquier placa, también AMD,
  sin CUDA ni Python extra. Son programas aparte, como whisper y DeepFilterNet: Moviola no los trae ni los baja, los pone el instalador.
  (2) Igual que «Limpiar la voz», es una PREPARACIÓN: se arma antes un video del MISMO tramo de la entrada del clip y el grafo lo usa
  en su lugar, así el resto (velocidad, efectos, fundidos, transiciones) no cambia. El entrelazado, los píxeles no cuadrados y el HDR se
  resuelven al sacar los cuadros, antes de la IA.
  (3) La cámara lenta con IA no es un efecto sino un valor más de `interpolar` («ia»), junto a la de FFmpeg (True), porque solo tiene
  sentido con la velocidad: la lista vive en la sección Velocidad. Se pide a RIFE exactamente k·N cuadros (`-n`), que caen en tiempos
  i/k del original: así cada cuadro queda en su lugar, comprobado con los códigos de barras.
  (4) «Mejorar la resolución» es un efecto de etapa «antes» que cambia el tamaño (como rotar): con «Original» la salida crece. Real-ESRGAN
  trabaja de a tandas de 48 cuadros y cada tanda entra al armado por una tubería apenas sale, para no llenar el disco.
  (5) Si la placa de video falla, se repite con el procesador en vez de cortar: es mucho más lento, pero sale, y se avisa. Pruebas con
  programas de mentira (`falso_ia_imagen.py`) y, si están instalados, con los de verdad.

- 2026-12-03 · **Fase 15: difuminar caras y seguir a la persona.** Diego pidió seguir mientras probaba la 14 y autorizó bajar
  ONNX Runtime y el modelo.
  (1) Detector: YuNet de OpenCV Zoo (MIT, 230 KB). Se descartaron SCRFD/InsightFace (modelos solo para uso no comercial) y
  CenterFace (para cambiar el tamaño de entrada hace falta el paquete `onnx`). ONNX Runtime entra al paquete de Moviola, como NumPy;
  el modelo lo baja el instalador con SHA-256, como los demás.
  (2) El detector corre en el procesador aunque el plan decía DirectML: medido, la placa es más lenta con un modelo tan chico. Se
  deja `onnxruntime-directml` (sirve igual en el procesador) para los modelos pesados de la fase 16.
  (3) Las dos funciones son una sola PREPARACIÓN por clip (una pasada, un video aparte), que va después de la IA de la fase 14 y
  aplica antes los efectos que cambian el tamaño: así las caras se buscan en la imagen derecha y el recorte se elige sobre la
  imagen final. El grafo no repite esos efectos.
  (4) «Seguir a la persona» es un encuadre de la exportación, no un efecto: es lo que reemplaza a «Recortar» cuando la
  proporción no coincide, y usa el mismo punto de foco cuando no hay nadie. Imita la idea de AutoFlip (quieta si alcanza,
  si no, suave), con código propio.
  (5) La mancha es un óvalo: tapa la cara sin parecer una caja. Un cuadrado de prueba necesita 50 % de margen para quedar tapado
  entero (las puntas salen del óvalo); una cara, que ya es ovalada, queda tapada con el 30 % de fábrica.

- 2026-12-03 · **Logo y nombre, versión 2026.** Diego pidió rehacerlos con Ideogram respetando la marca: moviola con más
  calidad y los rodillos animados, y el nombre con algún brillo. Se generaron 4 opciones de cada uno con `edit_ideogram_4_6`
  tomando como referencia `web/logo.png` y `web/marca.png`, y Diego eligió la 1 de cada una. Al nombre se le sacó el fondo en
  Ideogram (el brillo queda como transparencia). La animación es un video de 5 s de Seedance 2.5 que empieza y termina en el
  mismo cuadro (vuelta sin salto); en la app va como `web/logo-animado.webm` (VP9, 256 px, 50 KB) dentro de un `<video>` con
  `logo.png` de póster, y el servidor de la interfaz sirve `.webm`. Con «menos animaciones» queda quieto. Los originales quedan
  en `logo/` (`moviola-icono-2026.png`, `moviola-nombre-2026.png`, `moviola-nombre-2026-sinfondo.png`,
  `moviola-rodillos-2026.mp4`); los anteriores se borraron. El icono del instalador sale de `web/logo.png` al construirlo.

- 2026-12-04 · **Fase 16: quitar el fondo y separar voz y música.** Diego pidió seguir mientras probaba la 15 y autorizó bajar
  los dos modelos.
  (1) Fondo: RobustVideoMatting MobileNetV3 (GPL-3.0, igual que Moviola). Se eligió porque es un modelo con memoria hecho para
  video: el borde no tiembla de un cuadro a otro, cosa que los recortadores de imagen suelta no logran. Va en la misma pasada que
  las caras, primero, para que las caras y el recorte de «seguir» trabajen sobre la imagen ya compuesta.
  (2) Separar: HT-Demucs en el ONNX de StemSplit (MIT), con los pesos a media precisión (166 MB en vez de 330). Corre con el
  ONNX Runtime que ya está; no hace falta PyTorch. La «música» es la suma de batería, bajo y otros.
  (3) Las dos corren en el procesador por defecto. RVM se puede mandar a la placa con `MOVIOLA_FONDO_GPU=1` (falta medirlo).
  (4) El instalador baja RVM sin preguntar (15 MB, como el de caras) y pregunta por Demucs, por el tamaño.
  (5) Si el clip tiene «Separar» y «Limpiar la voz», se encadenan: el .wav separado es la entrada de la limpieza.
  (6) Pruebas con modelos de mentira (`falso_fondo.py`: la persona es lo amarillo; `falso_separar.py`: la voz es el canal
  izquierdo y la música el derecho) y, al final, con los de verdad en el procesador.

- 2026-12-04 · **Fase 17: traducir subtítulos sin conexión.** Diego pidió seguir y que se retome sola si se corta la sesión
  (se reactivó la tarea programada `editor-video-reanudar`, que mira `.latido`). Autorizó bajar CTranslate2, SentencePiece y los
  modelos español ↔ inglés de Argos Translate.
  (1) No se usa el paquete argostranslate: pide stanza y PyTorch (cientos de MB) solo para cortar oraciones. Moviola usa
  CTranslate2 directo y corta las oraciones con su propia regla, que para subtítulos alcanza.
  (2) ctranslate2 declara PyYAML, pero solo la usa para convertir modelos: se instala con `--no-deps` y el paquete portátil no la
  lleva (`NO_HACEN_FALTA` en construir_portatil.py). Así no se bajó nada fuera de lo autorizado.
  (3) El modelo español → inglés 1.9 es de OPUS-MT y viene con BPE de subword-nmt y la tokenización de Moses en vez de
  SentencePiece. Se escribió ese paso en Python (`_CortadorBPE`), con prueba de ida y vuelta.
  (4) Traducir frases sueltas de 32 letras sale mal: se juntan en oraciones, se traduce la oración y se reparte por largo. Si
  sobran frases, se quitan y la anterior se estira (antes que repetir texto o dejar una vacía).
  (5) La traducción reemplaza el texto en el proyecto, en un solo paso del historial, como cualquier edición; no se guardan dos
  idiomas a la vez. Para tener los dos, se exporta el .srt antes y después.
  (6) El instalador pregunta antes de bajar los modelos (373 MB) y saca de cada .argosmodel solo lo que usa Moviola.

- 2026-12-04 · **Fase 18: claves (keyframes).** Diego pidió «Siguiente etapa» (la 18 del plan).
  (1) Las claves se guardan en segundos DE LA FUENTE, no del clip ni de la línea de tiempo. Así no hay que tocarlas al cortar,
  recortar un borde, cambiar la velocidad o repetir el clip (cada mitad de un corte lleva una copia y usa la parte que le toca),
  y dos clips seguidos con las mismas claves se pueden exportar como uno.
  (2) Solo interpolación en línea recta; antes de la primera clave y después de la última queda el valor de la punta. Curvas
  (suavizar la entrada y la salida) quedan para más adelante si hacen falta.
  (3) Animables por ahora: lugar, tamaño y opacidad del logo; brillo, contraste y saturación; volumen del clip de audio. Son los
  que FFmpeg puede calcular cuadro por cuadro sin rearmar el grafo. El texto queda fijo (sus 9 posiciones no son un número).
  (4) Al exportar, cada lista se vuelve una expresión de FFmpeg en árbol (if/lt de profundidad log n), así 500 claves siguen
  siendo una expresión manejable. El tamaño animado repite la imagen con `loop=0` y la escala con `scale eval=frame`; la
  opacidad animada usa `geq` sobre el alfa (más lento, pero solo sobre la imagen chica). Sin claves, el grafo es el de antes.
  (5) Mover el lugar del logo con claves pide la posición «Donde la deje con el mouse»: las 9 posiciones fijas no se interpolan.
  Al soltar el logo con una sola coordenada animada, la otra arranca con su valor fijo donde empieza la animación (si no, se
  movería en todo el clip).
  (6) Un lugar propio para las claves (una línea por ajuste, como en otros editores) queda para la fase 20, cuando se rehaga la
  interfaz; por ahora van en el panel de cada efecto.

- 2026-12-04 · **Fase 19: elegir un objeto y seguirlo.** Diego pidió «Dale con la 19» y autorizó bajar SAM 2.1 Tiny int8 (74 MB).
  (1) Modelo: SAM 2.1 Hiera-Tiny en el ONNX de auiphc, cuantizado a int8. Es el más chico con la memoria de video completa
  (sigue el objeto de un cuadro a otro, no lo busca de nuevo en cada uno) y corre con el ONNX Runtime que ya está.
  (2) Los cuadros se leen con PyAV y se elige el cuadro REAL más cercano a cada tiempo. El filtro `fps` de FFmpeg tomaba uno o
  dos cuadros corridos y el error subía de 4 a 30-60 px.
  (3) En el procesador tarda unos 4 s por cuadro, así que no se analizan todos: se elige la tasa (1 a 10 por segundo, 3 por
  defecto) y entre dos cuadros analizados la caja se interpola. Si el más cercano no tiene el objeto, ahí no hay mancha.
  (4) Se difumina una CAJA (rectángulo u óvalo con margen), no la máscara exacta: es lo que pide tapar algo, se interpola
  bien entre cuadros y no hay que guardar una máscara por cuadro. Reusa la pasada cuadro por cuadro de las caras.
  (5) La pista se guarda en el proyecto, en segundos de la fuente, como las claves: cortar, recortar o cambiar la velocidad
  no obliga a seguir el objeto de nuevo. Un objeto es de un video (la fuente) y lo pueden usar varios efectos.
  (6) «Pegar a un objeto» no es un efecto nuevo: arma claves de lugar del logo (fase 18), que después se pueden retocar.
  (7) La barra de marcar va debajo del visor, no encima de la imagen, para no tapar lo que se quiere marcar.

- 2026-12-04 · **Fase 20: rehacer la interfaz.** Diego eligió «Franja + pestañas» y las claves «Bajo el clip».
  (1) Las herramientas pasan del riel izquierdo a una franja horizontal pegada arriba de la línea de tiempo, en 5 grupos
  (Marcar · Cortar · Historial · Lo que se dice · Imagen). Lo que cortan está justo debajo, y el visor gana los 150 px del riel.
  (2) Para que la franja entre en el TV de 1360×768 sin desplazarse, tres rótulos se acortaron (Recortar, Silencios…, Por
  texto…; el título de cada botón sigue diciendo todo). Diego pidió que la interfaz sea responsive «por el tema de la
  resolución»: la franja NO usa cortes fijos por ancho de pantalla, porque el ancho que ve la página cambia con la escala de
  Windows (el TV de 1360 a 125 % son 1088 px) y con la ventana sin maximizar. `web/franja.js` mide si los botones entran y,
  si no, les saca el rótulo de a tandas (primero Deshacer, Rehacer y Sacar marcas; después Marcar y Cortar; después todos).
  El panel derecho crece y se achica con la ventana (`clamp(248px, 21vw, 360px)`) en vez de saltar entre tamaños fijos.
  El rótulo se esconde visualmente, no con display:none, para los lectores de pantalla.
  (3) El panel derecho tiene tres pestañas: Clip, Efectos, Archivos. Las secciones no se movieron en el HTML ni cambiaron de
  `id`: cada una dice su pestaña con una clase y el CSS esconde las demás. Así las pruebas con ventana y los módulos que buscan
  esos `id` siguen andando. La pestaña elegida se recuerda; los números al lado dicen cuántos efectos y archivos hay.
  (4) «Con un preset…» pasa a la barra de arriba, al lado de Exportar (es otra forma de exportar). «Agregar audio…» pasa a
  Archivos, junto a Agregar videos y Bajar de YouTube.
  (5) Claves: un triángulo en el clip abre debajo de la película una fila por ajuste animado (del clip y de su audio), sobre
  el mismo eje de tiempo. Los rombos se arrastran de a cuadros (operación nueva `clave_mover`, un solo «Deshacer»); un clic
  lleva la línea roja, y con el teclado las flechas los corren y Supr los borra. El VALOR se sigue cambiando en el panel: un
  arrastre vertical cambiaría el valor sin querer al correr la clave. Los proyectos de solo audio no tienen película donde
  poner el triángulo: ahí las claves se manejan con ◀ ◆ ▶ en el panel, como en la fase 18.
  (6) No se hicieron «espacios de trabajo» (Editar, Color, Sonido…): con las pestañas el panel ya entra, y sumar modos sería
  más para aprender sin un problema concreto que resolver.
- 2026-12-04 · **Fase 21: video con fotos.** Diego preguntó si Moviola podía hacer un video con fotos y pidió arrancar.
  (1) Cada foto entra como un VIDEO de 60 s hecho con ella, no como un tipo de clip nuevo: así el visor, la línea de tiempo,
  los efectos, las claves, las transiciones y la exportación la tratan igual que a cualquier video, sin un camino aparte que
  mantener. La fuente guarda además `foto: {ruta, fondo, largo}` para mostrar el nombre de la foto y rehacer el video.
  (2) El cuadro se arma una vez con Pillow (EXIF, achicar sin deformar, fondo difuminado u oscuro) y se codifican solo 5 s,
  que se repiten con el concat de FFmpeg sin recodificar. Medido: 1,6 s por foto contra 58 s escalando y difuminando cada cuadro
  con FFmpeg.
  (3) El clip empieza 5 s adentro del video: así hay material antes del corte para una transición y para alargarlo hacia atrás.
  (4) El video vive en el caché con un nombre que sale de la foto (ruta, tamaño, fecha) y de cómo se armó: si la foto no cambió,
  se reusa. Si falta al abrir un proyecto, se rehace desde la foto (o desde la foto al lado del proyecto).
  (5) 60 s alcanza para una foto en un video de fotos; para una foto más larga se pone dos veces. · Revertir: sacar
  `motor/fotos.py`, el botón y el diálogo; los proyectos con fotos seguirían abriendo mientras exista el mp4.
- 2026-12-04 · **DirectML medido (RX 6500 XT), con ruido de prueba.** «Quitar el fondo» (RVM): 720p 0,110 → 0,056 s por
  cuadro, 1080p 0,166 → 0,096 (la placa lo hace casi al doble de rápido). «Seguir objetos» (SAM 2): 720p 4,3 → 14,8 s por cuadro
  (3,5 veces MÁS lento en la placa) y una vez falló, con un mensaje de error de Windows que no se pudo leer. Se deja todo en el
  procesador, como estaba; la placa se sigue pidiendo a mano con MOVIOLA_FONDO_GPU=1 y MOVIOLA_SAM2_GPU=1. Pasar RVM a la placa
  en el modo «GPU» queda como idea. · Revertir: nada que revertir.
- 2026-12-04 · **Batería entera con ventana, después de las fases 20 y 21.** Fallaban 5 pruebas: tres desactualizadas (la lista
  de efectos, las herramientas de «Acerca de», las columnas del inicio) y dos fallas de verdad, ya arregladas. (1) Un GIF animado
  se abría como foto fija: ahora solo es foto un GIF o WebP de un cuadro (`fotos.es_foto_fija`). (2) A 1024×600 «Exportar» quedaba
  cortado, porque la fase 20 subió «Con un preset…» al encabezado. Ahora el encabezado pasa a dos filas cuando no entra, a
  cualquier ancho, con «Con un preset…» y «Exportar» juntos a la derecha. En el celular, los rótulos escondidos de la franja
  ensanchaban la página: el botón plegado ahora los contiene (`position: relative`). Quedan las 71 en verde.
- 2026-12-04 · **Auditoría externa de la 1.2.3, aplicada entera.** Diego la pasó como artefacto y pidió «aplica todo».
  (1) La copia de recuperación pasa a ser una por proceso (`recuperacion-<pid>.moviola`) y guarda de qué proyecto viene. Se
  ofrecen las de procesos muertos; la propia nunca. Así dos ventanas no se pisan y abrir otro archivo no borra la de un cierre
  anterior. (2) Las herramientas hijas (FFmpeg, yt-dlp, los modelos) entran en un Job Object de Windows con «matar al cerrar»:
  si Moviola se cierra a la fuerza no quedan procesos sueltos escribiendo en el caché. (3) Rutas de red: se rechazan antes de
  tocar el disco, porque un `os.path.isfile` sobre `\servidor\...` ya manda la identidad NTLM de la PC. Se eligió rechazar y
  no preguntar: no hay uso real de Moviola con medios en red y una pregunta se acepta sin leer. (4) Si el exportado dura un
  poco distinto se guarda con aviso; solo falla bajo la mitad de lo esperado (borrar un archivo bueno era peor que avisar).
  (5) Guardar con temporal + fsync + `os.replace` y `.bak` del anterior. (6) Quedaron afuera los arreglos grandes de forma
  (una clase de trabajo común, historial de deshacer más liviano, respuestas parciales, partir `app.py`) y fijar la versión
  de yt-dlp, que pide bajar algo. · Prueba: `pruebas/prueba_auditoria_123.py`. · Revertir: por hallazgo, cada uno es local.
- 2026-12-04 · **Segunda pasada de la auditoría, aplicada.** Confirmó por ejecución S1, T2–T5 y C1 y sumó 18 hallazgos (N, W, B).
  (1) Ganchos de prueba (N7): no se sacaron del código (las pruebas los necesitan); `motor.gancho_de_prueba` los ignora cuando la
  carpeta tiene la marca del paquete portátil o de la instalación. (2) «Separar voz y música» (N2): el audio va a un archivo y se
  lee con `np.memmap`; la red recorre tramos y entrega lo que ya no cambia. Se comparó contra la versión anterior con un modelo de
  mentira en largos de 1 a 5 tramos: diferencia máxima 2e-7. (3) Contadores (N5): se recalculan al cargar desde los ids que
  existen; las «s» de medios y de frases de subtítulos van por separado. (4) FFmpeg 7 como mínimo (N4): se avisa, no se bloquea
  el programa entero (sin exportar igual se puede mirar y editar). (5) W1: `retomar` devuelve lo que devolvió la última apertura
  con el proyecto de ahora; no se rehace la apertura. (6) Copias de reproducción de a dos (N9): solo las de los otros videos; la
  del principal no espera. · Prueba: `pruebas/prueba_auditoria_123.py` (secciones S1 en cada campo, N4–N7, W1).
- 2026-12-04 · **yt-dlp con versión fija (mejora 20).** Diego pidió bajarlo y fijarlo. Se bajó 2026.11.23 (23,6 MB) a una carpeta
  aparte, se comprobó su SHA-256 contra el `SHA2-256SUMS` de esa versión y contra el que informa GitHub, y que responde
  `--version`. El instalador la baja de su dirección fija y la verifica con la suma escrita en el script. Se dejó `-YtdlpUltima`
  con el comportamiento anterior, para cuando YouTube rompa la versión fija y no haya tiempo de sacar otro instalador.
  · Revertir: volver `$YTDLP_FIJO` por las direcciones `latest`.
- 2026-12-04 · **Fase A del plan: una clase `Trabajo` (mejora 9).** Los siete trabajos en segundo plano usan `motor/trabajos.py`.
  La función de cada uno devuelve lo que se agrega al estado «listo»; los errores conocidos, inesperados y la cancelación se
  manejan en un solo lugar. Exportar y los presets se excluyen con `excluir_con`, que toma los dos candados siempre en el mismo
  orden. `_ultimo_export` y `_ultima_descarga` quedaron sin candado: asignar una referencia es atómico en Python y solo la lee
  «Mostrar en la carpeta». Cambio de comportamiento chico: un preset cancelado por dentro queda «cancelado» y no «error».
  · Prueba: `pruebas/prueba_trabajos.py`. · Revertir: volver a los diccionarios de estado de `app.py`.
- 2026-12-04 · **Fase B del plan: historial más liviano (mejora 13), con un cambio respecto del plan.** El plan decía marcar
  cada operación con lo que toca (`@toca("pistas")`). Se hizo distinto: al guardar un paso, cada parte grande (clips, subtítulos,
  objetos) se COMPARA con su última copia y, si no cambió, el paso nuevo comparte esa copia. Medido con la transcripción de una
  hora (9.600 palabras): copiar 67 ms, comparar 2,3 ms. Así no depende de que cada operación declare bien lo que toca (el riesgo
  que el plan marcaba) y también ve los cambios hechos por fuera de una edición. Las copias guardadas no se modifican nunca;
  deshacer copia desde ellas. Tope de 300 MB además de los 200 pasos, estimado con `marshal` × 3 (medido con tracemalloc: 2,85);
  siempre queda al menos un paso. Resultado con 200 cortes sobre el proyecto de una hora y 600 clips: 699 MB → 85 MB, cada
  corte 258 → 31 ms, deshacer 203 → 21 ms. · Prueba: `pruebas/prueba_historial.py` (500 ediciones al azar de 34 tipos contra
  copias completas, dos semillas; se corrió además con ocho semillas más). · Revertir: `_estado`/`_restaurar` con `deepcopy`.
- 2026-12-04 · **Fase C del plan: respuestas parciales (mejora 14).** Una edición devuelve siempre los clips y lo chico, y los
  subtítulos y los objetos seguidos solo si cambiaron (`parcial: true` y `versiones`). Las versiones salen de la fase B: cambian
  cuando cambia la copia guardada de esa parte, y son únicas en todo el programa (dos proyectos nunca comparten un número). La
  página las completa en `web/parcial.js`, una función sin nada de la página que se prueba con Node; si la versión no coincide,
  pide `proyecto_estado` en la misma cola que las ediciones (así no pisa una edición más nueva). Los errores, abrir, recuperar
  y retomar siguen devolviendo el proyecto entero. `a_dict` entrega las copias guardadas del historial en vez de copiar otra
  vez; por eso `cargar_dict` ahora copia lo que recibe. Medido con el proyecto de una hora: un corte devolvía 1.540 KB y ahora
  205 KB (el resto son los 600 clips, que van siempre); armar la respuesta, de 27 a 13 ms. · Prueba: `pruebas/prueba_parcial.py`.
  Mirado después con las pruebas con ventana: 75 en verde. · Revertir: `_editar` con `self._proyecto_dict()` sin partes.
- 2026-12-05 · **Fase D del plan: `app.py` partido en `api/`.** Un mixin por tema (`ProyectoAPI`, `EdicionAPI`, `MediosAPI`,
  `ExportarAPI`, `IAAPI`, `DescargasAPI`, `SistemaAPI`) que `app.API` hereda; el preámbulo (imports, registro, mensajes,
  constantes) va a `api/base.py`, que exporta también lo que empieza con «_» (`__all__` explícito) para que cada parte lo use
  con `from api.base import *`. Se hizo con un script (`ast`) que mueve los métodos sin tocarlos; antes y después hay 136
  métodos y los mismos 121 que llama la página. Lo que se cambia en marcha se lee por el módulo, no por la copia de
  `import *`: `_base._COLA_PRINCIPAL` (modo navegador) y `_base._dialogo_tkinter` (las pruebas lo reemplazan). `VERSION`
  queda en `api/base.py`; el instalador la busca ahí y, para una instalación anterior, en `app.py`. Además: un solo selector
  `_elegir()` para los siete «Elegir…» (con `_tipos_tk`, los tipos de pywebview sirven para tkinter: arregla que en modo
  navegador «Editar un video» no ofrecía fotos ni proyectos), `_opcional()` para los 16 módulos del motor que pueden faltar,
  y la carpeta del perfil calculada una vez. · Revertir: la copia de app.py previa está en `editor-video-respaldos\faseD-previo\app.py`.
- 2026-12-05 · **Moviola para Linux: un `.deb` armado a mano y un entorno de Python propio** (pedido de Diego: «armá el deb, tengo
  una con Linux Mint»). El `.deb` se arma con `tarfile` y un «ar» escrito a mano (`construir_deb.py`) para poder fijar dueño root y
  permisos desde Windows, donde no hay dpkg. Las bibliotecas de Python no van adentro (habría que bajar ruedas de Linux para cada
  Python: Mint 21 trae 3.10 y Mint 22, 3.12): `postinst` arma `/opt/moviola/venv` con `--system-site-packages` (la ventana usa
  `python3-gi` del sistema) y pip, con rangos de versiones; si pip falla, el paquete queda sin configurar y se reintenta con
  `sudo dpkg --configure -a`. FFmpeg es el del sistema: el mínimo baja a 6 en Linux y con FFmpeg 6 se usa
  `-filter_complex_script` (en el 8 ya no existe; `-/filter_complex` apareció en el 7). La ventana reproduce con GStreamer: el
  paquete depende de gstreamer1.0-plugins-good y gstreamer1.0-libav (H.264 y AAC). Los componentes de IA los instala
  `moviola-componentes` en la carpeta personal, sin sudo, con las sumas del instalador de Windows (los modelos son los mismos
  archivos), yt-dlp con la suma que publica GitHub, y whisper.cpp compilado de la etiqueta b5454 comprobando el commit.
  DeepFilterNet, Real-ESRGAN y RIFE para Linux no tienen suma publicada: se bajaron una vez (con permiso de Diego), se comprobó que
  el tamaño es el que publica GitHub y que los .zip traen lo esperado, y se escribió su SHA-256 en el script.
  Lo propio de cada sistema queda en `motor/__init__.py` (`carpeta_programas`, `carpeta_datos_usuario`, `EXE`,
  `abrir_con_el_sistema`, `como_conseguir`). Sin «Job Object» en Linux, los programas hijos se cierran al salir (atexit).
  · Prueba: `pruebas/prueba_deb.py`. Falta probarlo en un Linux de verdad (Diego, en su Mint).
- 2026-12-05 · **Aceleración por GPU para todas las placas** (pedido de Diego: «que sea multiplataforma y cubra todas las GPU
  posibles»). Se suman VA-API (Linux), Direct3D 12 (Windows), Vulkan (los dos) y H.265 con Media Foundation. Orden: primero los de
  cada marca (más probados), después los genéricos, Vulkan al final (es el más nuevo en FFmpeg: desde la 7.1). Los que necesitan
  la imagen en la placa la reciben con `hwupload` al final del filtro, armado en un solo lugar (`gpu.entrada_codificador`); la
  exportación escribe un segundo grafo con `[vout]` → `[vgpu]` solo para ese intento, así el respaldo con el procesador usa el
  grafo de siempre. La detección prueba con los argumentos reales (antes, solo con el nombre): una opción que no exista en ese
  FFmpeg deja al codificador afuera en vez de fallar al exportar. `gpu.VERSION` pasa a 2 para repetir la detección guardada.
  Sin hardware para probar un codificador real de estos (la RX 6500 XT no tiene bloque de video): el camino se probó con la placa
  de esta PC subiendo y bajando la imagen. · Pruebas: prueba_gpu 6b, prueba_exportar 11b.
- 2026-12-05 · **Primera prueba de codificación por GPU en hardware real**: notebook con Ryzen 5 7520U (Radeon 610M). AMD AMF
  detectado y exportación de 1:30 en 1080p con la GPU en segundos, sin respaldo. Salió un error de la pista de gráficos integrados:
  la 610M es la integrada, pero el nombre no decía «Radeon Graphics» y la pista sugería activarla en la BIOS. Ahora se reconoce
  la integrada de AMD por su nombre (Graphics, Vega o un modelo terminado en M) y la pista no se muestra si la GPU ya codifica.
  · Prueba: prueba_gpu (cinco nombres de placa).
- 2026-12-05 · **Modo navegador como aplicación** (pedido de Diego, al verlo con dos pestañas y la barra de favoritos: «que abra una
  instancia del navegador y que no se vean las barras»). Chrome, Edge, Brave y Chromium tienen `--app=<dirección>`: una ventana sin
  pestañas ni barras. Se usa con `--user-data-dir` en la carpeta de datos (`navegador`): así es otra instancia de verdad, que no se
  mezcla con las pestañas, favoritos ni extensiones de la persona, y cerrarla deja de mandar latidos y apaga Moviola como antes.
  Firefox no tiene un modo así: con él, o sin ninguno, sigue la pestaña común (`webbrowser`). Orden: Chrome, Edge, Brave, Chromium.
  La prueba del modo navegador ya no puede abrir un navegador de verdad (se reemplaza el arranque). · Prueba: prueba_navegador 1b.
- 2026-12-05 · **La marca «bajado de internet» (Zone.Identifier) rompía la ventana propia.** En la notebook, con el instalador
  bajado de OneDrive, el registro decía «Failed to resolve Python.Runtime.Loader.Initialize ... Python.Runtime.dll» y Moviola
  caía al navegador. Reproducido acá poniéndole la marca (ZoneId=3) a esa DLL: .NET Framework no carga ensamblados marcados así.
  En la PC de desarrollo no pasaba porque el instalador se arma acá. Dos arreglos: `instalar.ps1` hace `Unblock-File` de todo lo
  que copia, y `app._desbloquear_bibliotecas()` borra la marca de los .dll y .exe de pythonnet, clr_loader y pywebview antes de
  abrir la ventana (cubre la versión portátil y las instalaciones ya hechas). Solo las bibliotecas propias del programa, no
  cualquier archivo. · Prueba: prueba_navegador 1c.
- 2026-12-05 · **«Editá fácil.»** (Diego: «mesa de montaje no es muy argentino»; tampoco le gustó «isla de edición», y de las
  opciones en la línea de «asistente de montaje» eligió esta). Cambia el titular de inicio, el título de la ventana («Moviola —
  editá fácil») y el capítulo 3 del manual («La pantalla de edición»); los comentarios internos que hablan
  de la mesa de montaje como inspiración del diseño quedan. La bajada pasa de 44 a 64 caracteres de ancho (queda del ancho de la
  fila de botones: 3 renglones en vez de 4, sin el hueco a la derecha) y usa `text-wrap: pretty`; el titular, `balance`.
  Después, a pedido de Diego, la animación y el titular van en un mismo renglón (`.bienvenida__cabeza`), y los dos botones que no
  tenían descripción al pasar el mouse («Editar un video», «Abrir un proyecto») ahora la tienen, como los otros cuatro.
  La cinta de arriba y abajo de la bienvenida, más gruesa (pedido de Diego): de 8 a 13 px, con las perforaciones a la misma
  escala (1,6); la de la línea de tiempo y el visor queda en 8 px.
- 2026-12-05 · **El instalador apaga la «edición rápida» de su consola.** En la notebook pareció colgado en «Copiando los
  archivos»: el título decía «Seleccionar Administrador: Instalador de Moviola», o sea, un clic adentro había activado la selección
  y Windows pausa el proceso hasta que se aprieta una tecla. Al arrancar, `instalar.ps1` saca ENABLE_QUICK_EDIT_MODE (0x40) del
  modo de su entrada con SetConsoleMode (solo esa ventana; no toca la configuración de Windows). Probado en una consola real:
  modo 503 → 439. Si no hay consola (instalación silenciosa), GetConsoleMode falla y no hace nada.
  Además, el registro de la notebook terminaba en «Versión anterior borrada»: el paso que sigue prueba el Python recién copiado
  (`import av, webview, PIL, numpy`) y la primera vez el antivirus revisa cada biblioteca. `Probar-Programa` esperaba sin tope
  (Start-Process -Wait): ahora muestra «Probando que Moviola arranque…» y espera hasta 5 minutos; si pasa, avisa y sigue.
- **El manual, ordenado por tareas y no por pantallas** (después de la 1.3.0). Quien abre el manual quiere hacer algo («tapar
  una cara», «que la música baje cuando hablo»), no recorrer menús: cada capítulo es una tarea, con el nombre exacto de los
  botones tal como aparecen (se sacaron del HTML y del catálogo de efectos, no de memoria). Un capítulo «Tu primer video en cinco
  minutos» para quien nunca editó. Las capturas salen de la ventana real con un video de muestra armado para eso (degradés de
  FFmpeg y una voz de Windows): sin videos ni carpetas personales. Se toman a 1360x768, la resolución del TV de Diego.
- **El nombre del archivo en la barra crece desde 0** (`flex: 1 1 0`, mínimo 14ch). Con `flex: 1 1 auto` la barra decidía si
  pasar a dos filas midiendo el nombre y sus datos enteros, y a 1360 de ancho mandaba «Exportar…» solo a la segunda fila aunque
  el nombre podía achicarse con «…». El mínimo va con `#barra .barra__archivo` porque `#barra > * { min-width: 0 }` lo pisa.
  Lo encontró una captura del manual; `prueba_adaptable_app.py` lo cubre a 1360x768 y 1280x720.

## El selector de archivos propio en la PC (1.5.3, decisiones de Diego del 18/12/2026)

- **El selector de Moviola es el de siempre en Windows y Linux; el del sistema queda detrás de un botón.** Una sola experiencia en
  todos lados y con miniaturas aun de lo que Windows no muestra (HEIC, RAW, MKV). «Usar el selector del sistema…» sigue el mismo
  pedido con el del sistema, y una casilla en **Acerca de** lo deja fijo. Si el de Moviola no se puede armar, se usa el del sistema.
- **Las unidades de red no se ven.** Se mantiene la regla de `es_ruta_de_red`: Moviola no abre archivos por la red. Quien las necesite
  usa el botón del sistema, y ahí Moviola avisa como hoy.
- **Qué se puede recorrer:** las carpetas del usuario que da el sistema (no armadas a mano: con OneDrive, «Documentos» puede estar en
  otro lado), los discos locales y extraíbles, lo montado en Linux y la carpeta del proyecto. Se vuelve a preguntar en cada pedido (un
  pendrive que se enchufa después de abrir Moviola). Todo lo que resuelva afuera, o a una ruta de red, queda afuera.
- **Mouse y teclado solo donde hacen falta.** En la PC un clic **marca** el archivo y se abre con doble clic, Enter o «Abrir» (en el
  teléfono, tocar abre, como antes: ahí no hay doble toque). Las carpetas siguen entrando con un solo clic. Mientras el selector
  está abierto ninguna tecla llega a los atajos del editor de atrás (`stopPropagation` en el diálogo): las flechas movían el
  video. Soltar un archivo sobre el selector no pasa por el motor: la página lleva a su carpeta y lo marca, y el motor lo valida
  al contestar como cualquier otra ruta; sin esto, lo soltado se abría en el editor detrás del diálogo.

## Linux y Deno (después de la 1.3.0, decisiones de Diego)

- **Los componentes se instalan solos, sin preguntar.** El `.deb` avisa cuánto va a bajar y baja todo: quien instala quiere que
  las funciones anden, no elegir de una lista ni volver a una terminal.
- **Deno viene incluido**, en Linux y en el instalador de Windows: sin un motor de JavaScript, yt-dlp ya no puede bajar de
  YouTube. Versión fija con SHA-256, como todo lo que se baja.
- **Acceso directo en el escritorio** también en Linux.

## Ritmo y corte al compás (después de la 1.6.0, 22/12/2026)

- **Código propio con numpy**, sin modelos ni bibliotecas nuevas (`motor/ritmo.py`): una curva de «golpes» (cuánto sube el sonido
  en 32 bandas, a 11 kHz y 86 mediciones por segundo), el tempo por autocorrelación con preferencia cerca de 120 por minuto, y los
  pulsos elegidos todos juntos por programación dinámica (la idea de Ellis, 2007). No se copió código de librosa, Essentia ni Mixxx.
- **Las marcas son del archivo, en segundos de la fuente** (`Proyecto.ritmo[fuente]`), no de cada clip ni de la línea de tiempo:
  así siguen al clip al moverlo, cortarlo, cambiarle la velocidad o darlo vuelta sin llevar ninguna cuenta. «Buscar el ritmo»
  analiza solo el tramo que usa el clip elegido y reemplaza las marcas de ese tramo.
- **No suben la versión del formato.** Son una guía para cortar: no cambian lo que se exporta. Un Moviola anterior abre el proyecto,
  no las muestra y, si lo guarda, las pierde (se vuelven a buscar con un clic). Un proyecto sin marcas se guarda igual que antes,
  sin la parte `ritmo`. Al abrir, lo que venga mal en `ritmo` se descarta sin rechazar el proyecto.
- **El error de nivel se corrige a mano**: «Doble», «Mitad» (el cursor elige cuál mitad) y una marca en el cursor (tecla M). El
  detector prefiere equivocarse de nivel, que se corrige, antes que marcar cada tres corcheas, que no: por eso cuenta también
  cuánto se repite la curva a la mitad del período.
- **Los graves pesan el triple** en la curva de golpes: el pulso lo llevan el bombo y el bajo, y sin eso una nota aguda a
  contratiempo se llevaba las marcas.
- **Lo que no tiene pulso no recibe marcas**: si la curva no se repite (fuerza menor a 0,2) o no tiene golpes (un tono parejo), se
  avisa y no se marca nada.
- **El imán**: un borde de clip, el cursor o una marca de entrada o salida le ganan a una marca de ritmo; las de ritmo valen si no
  hay otra cosa cerca. Un clip no se pega a sus propias marcas, que van con él. Con el imán prendido también el cursor se pega,
  para cortar con S justo en el pulso; Alt lo suelta.
- **Límites**: de 5 segundos a 20 minutos por búsqueda (el audio se lee de a pedazos; quedan unos 13 MB de mediciones en memoria) y
  hasta 20.000 marcas por archivo.
- **Se escuchan hasta 2 segundos antes y después del tramo del clip**, si el archivo los tiene: lo que suena alrededor ayuda a
  ubicar el primer pulso y el último, y el corte del clip no se toma por un golpe. Antes del principio del archivo hay silencio:
  un tema que arranca con un golpe en el segundo cero recibe ahí su primera marca (sin esto, un bucle corto quedaba marcado a
  contratiempo).
- **Probado con música armada golpe por golpe** (`pruebas/musica_de_prueba.py`), que tiene el pulso conocido: 49 temas, marcas
  sobre los pulsos en todos y nivel exacto en 41 (los otros, al doble o a la mitad). Diego lo probó el 22/12/2026 en Windows con
  música suya (Serj Tankian, metal y clásico, y Charly García): bien. Falta probarlo en Android.

## Animaciones Lottie: el efecto «Animación encima» (después de la 1.6.0, 22/12/2026)

- **lottie-web va dentro de Moviola** (decisión de Diego al aprobar el plan de pendientes), en `web/terceros/lottie_light_canvas.min.js`: la versión
  5.13.0 «light» para lienzo, que no trae el motor de expresiones. Diego autorizó esa versión el 21/12/2026. Va sin cambios, con
  su licencia (MIT) al lado, y `prueba_lottie` comprueba su SHA-256. La licencia está además en `LICENCIA.md`, en el
  `copyright` del `.deb`, en la carpeta `licencias` del paquete de Windows y en la lista de «Acerca de». Cambiarla es pedirle
  otra versión a Diego, poner la suma nueva, cambiar el número en esos lugares y cambiar `PINTOR` en `motor/animaciones.py`,
  para que las series ya dibujadas dejen de valer. La página la carga recién cuando un proyecto tiene una animación.
- **Solo animaciones que traen todo adentro** (decisión de Diego, del mismo plan): sin expresiones, sin imágenes, letras ni datos de afuera. Lo
  decide `motor/lottie.py`, que revisa el archivo y lo vuelve a escribir; a la página nunca le llega el archivo original.
- **Es un efecto del clip, igual que el logo**: mismo lugar, tamaño, opacidad, margen, tramo («desde» y «hasta»), claves y
  arrastre en el visor, y la misma parte del filtro (`overlay`). Lo único propio es «Repetir mientras se ve».
- **Dibuja la página, no FFmpeg.** FFmpeg no lee Lottie y lottie-web solo corre en un navegador. Antes de exportar, la página
  dibuja cada cuadro en un lienzo y lo manda como PNG con transparencia; `motor/animaciones.py` lo abre, comprueba que sea del
  tamaño pedido, lo vuelve a escribir y lo guarda en la caché. El exportador lee esa serie de imágenes como una entrada más.
  FFmpeg nunca lee bytes que mandó la página: lee PNG escritos por Moviola.
- **Se dibuja al tamaño exacto de la salida, cuando hace falta.** `exportar_iniciar`, `previa_iniciar` y `lote_iniciar` no
  arrancan si falta una serie: contestan `{animaciones: […]}`, la página las dibuja y vuelve a pedir lo mismo. Una serie guardada
  no se toca más; sirve para ese ancho y para cualquiera más chico. Cada serie es de un contenido (la huella del JSON revisado) y
  un ancho: dos archivos iguales comparten la serie. Las que no se usan en 30 días se borran al arrancar.
- **Cada cuadro se escribe una sola vez y la serie aparece entera.** Los cuadros llegan a una carpeta provisoria; el que ya
  llegó no se recibe de nuevo (un archivo escrito no se vuelve a abrir), y recién con el último la carpeta toma su nombre
  definitivo. Si ya había una igual, porque la terminó otra ventana, vale la que estaba. En Windows ese renombre puede fallar un
  momento: el antivirus abre cada archivo recién escrito y, mientras tiene uno abierto, la carpeta no se deja renombrar ni
  borrar. Por eso se insiste hasta 10 segundos al renombrar y 2 al borrar una serie a medias, como ya hace `motor/proxy.py` con
  un archivo que FFmpeg acaba de soltar. Está probado simulando la falla; en Windows, sin probar.
- **Sin la página no se puede dibujar.** Un preset aplicado desde la ventana a otros proyectos `.moviola` (no al que está
  abierto) no pasa por la página: el exportador usa la serie que haya quedado de esa animación, del tamaño que sea, y si no hay
  ninguna dice que hay que exportar ese proyecto una vez desde la ventana. La línea de comandos (`moviola.py`) no conoce la caché
  de la ventana: un proyecto con una animación se exporta desde la ventana, y lo dice.
- **El tiempo.** La animación va a sus propios cuadros por segundo, no a los del video ni a la velocidad del clip. Su cuadro 0
  cae cuando el efecto aparece. Cada cuadro se adelanta un milésimo de segundo, para que uno que cae justo sobre un cuadro del
  video no quede para el siguiente por un redondeo. La página usa la misma cuenta (`animCuadroEn`), así el visor y lo exportado
  muestran el mismo cuadro. Si el clip entra con una transición, mientras dura la entrada se ve el primer cuadro quieto.
- **Topes.** Hasta 1.200 cuadros y 1.200 millones de píxeles (sumando todos los cuadros) por serie en la computadora; 450 y 300
  millones en el teléfono. Una animación que pasa se dibuja salteando cuadros, mientras no baje de 8 por segundo; si baja, no se
  puede a ese tamaño. En la página, un cuadro que tarda más de 4 segundos corta la preparación, y también una serie que al paso
  que va llevaría más de 15 minutos: `motor/lottie.py` acota el trabajo que puede pedir un archivo, no el reloj.
- **`Math.random` con semilla fija** mientras lottie-web trabaja (al abrir y en cada cuadro): hay animaciones que hacen aparecer
  las letras en orden al azar, y el visor y lo exportado tienen que coincidir.
- **A lottie-web no se le cambia el tamaño del lienzo.** Recuerda el último color con que pintó y no lo vuelve a poner; cambiarle
  el tamaño a un lienzo le borra el color al lienzo, no a lottie-web, y el relleno siguiente sale negro. Para otro tamaño la
  animación se abre de nuevo (en el visor, cuando se ve bastante más grande o más chica).
- **Lo que a lottie-web le falta, se completa al revisar.** lottie-web da por escritos datos que otros programas omiten
  cuando valen lo de siempre: la opacidad de un relleno, un borde o un grupo (las animaciones que salen de stickers de Telegram
  no la escriben cuando es 100), los otros dos giros y la orientación cuando hay un giro en un eje, el eje de una inclinación,
  las dos partes de una posición partida. Sin ellos no arma la animación. `motor/lottie.py` los completa con el valor que no
  cambia nada.
- **Un error de lottie-web al armar una animación no se puede escuchar** (lo avisa antes de devolver el objeto) y, si la
  animación trae imágenes, salta más tarde y sin que nadie lo ataje. `web/animacion.js` envuelve dos funciones de la clase de
  lottie-web (`triggerConfigError` y `checkLoaded`) para anotar el error en el objeto: así una animación que no se puede armar
  se dice enseguida, en vez de esperar 15 segundos o quedar como un error suelto de la página. Depende de esos dos nombres de
  la versión 5.13.0; si faltan, queda la espera. `prueba_animacion_app` falla si esto deja de andar.
- **Formato 3.** Un proyecto se guarda como 3 solo si usa este efecto (la misma regla que el 2 con las curvas). Un Moviola
  anterior, que a un efecto que no conoce le contesta «el proyecto está dañado», a un 3 le contesta «es de otra versión».
- **El archivo de la animación no puede estar en una carpeta de red**, y eso se mira antes de tocar el disco, también cuando la
  ruta viene de un proyecto ajeno. Desde el 23/12/2026 la misma regla vale para el archivo de cualquier efecto (la sección
  que sigue).
- **Queda afuera, por ahora:** los paquetes `.lottie` y el sonido de una animación (se usa solo la imagen).
- **«Pegar a un objeto» también para la animación** (23/12/2026, pedido de Diego). No es código nuevo: la animación se ubica
  con el mismo lugar (`x`, `y`) y tamaño que el logo, así que `objeto_pegar_logo` acepta los dos efectos y arma las mismas
  claves de lugar. Lo único distinto es de dónde sale la forma: la del logo, de abrir la imagen; la de la animación, del
  ancho y el alto de su lienzo, que ya están en el archivo revisado (no hace falta dibujarla). El centro que sigue al objeto
  es el del **lienzo**, no el del dibujo: una animación que dibuja en un costado de su lienzo queda corrida esa distancia.
- **Probado** con una animación propia de la que se sabe dónde está el dibujo en cada cuadro (`pruebas/animacion_de_prueba.py`),
  en Linux: sin ventana contra FFmpeg y con la ventana real (WebKitGTK). Además, a mano, las 529 animaciones de prueba de
  lottie-web, lottie-ios y lottie-android que pasan la revisión se abrieron y se dibujaron en la página de Moviola: 522 bien.
  Falta WebView2 (Windows) y el WebView de Android.

## El tamaño del texto de Windows y la ventana (después de la 1.6.0, 24/12/2026)

En la PC de Diego la ventana se abría de 1280 × 860 en una pantalla de 2560 × 1440 al 100 % y la página medía 878 × 569. No era la
escala de la pantalla: era el «Tamaño del texto» de Accesibilidad, al 144 %. WebView2 lo aplica agrandando la página entera
(`devicePixelRatio` da 1,44) y pywebview, que sí se ocupa de la escala de la pantalla, no lo mira.

- **La ventana crece con el texto** (`_apertura` en `app.py`): 1280 × 860 por ese factor, hasta donde da la pantalla. No se apaga el
  agrandado: quien eligió letra más grande la quiere también acá. El factor se lee del registro (`TextScaleFactor`, de 100 a 225).
- **Se abre en la pantalla del puntero, y el tamaño se calcula para esa.** Con una ventana más grande, calcular para la principal y
  dejar que se abra en otra más chica la deja cortada (Diego tiene un segundo monitor de 1366 × 768). Se le pasa la pantalla a
  pywebview para que no pueda abrirse en otra. En Linux no cambia nada: ni se agranda ni se elige la pantalla.
- **Cambiar el ajuste con Moviola abierta** agranda la página pero no la ventana: vale desde la próxima vez que se abre.

## El idioma con que arranca (después de la 1.6.0, 24/12/2026)

Una persona que instaló la aplicación con el teléfono en alemán encontró tarde dónde cambiar el idioma. Eran dos cosas:

- **En Android no se sabía el idioma del teléfono.** `motor/idiomas.py` lo buscaba en `LANG`, que en Android no existe, y Chaquopy no lo
  define (leído en su código). La app ahora le pasa a `arranque.iniciar` la lista de idiomas del teléfono
  (`LocaleList.getDefault()`), en el orden de la persona: se usa el primero que Moviola tiene.
- **El selector estaba solo en «Acerca de»**, y quien no entiende el idioma no llega. Ahora está también en la pantalla de inicio, sobre
  el margen de la tarjeta, con cada idioma en su propio nombre y un globo que se entiende sin leer.
- **Si el idioma del sistema no está entre los diez, inglés** y no castellano. Catalán, gallego y vasco van al español neutro. Si no se
  puede saber el idioma (`LANG=C`), sigue siendo castellano rioplatense.

## El archivo de un efecto en una carpeta de red (después de la 1.6.0, 23/12/2026)

La regla de las rutas de red (la auditoría del 4/12/2026, en la bitácora) cubría los videos, los audios y las fotos de un
proyecto, pero no el archivo de un efecto: el logo, la LUT y la imagen de fondo de «Quitar el fondo». Un proyecto ajeno podía
traerlos apuntando a `\\servidor\recurso`, y al mostrar el logo en el visor, al ver cómo queda el fondo o al exportar, Moviola
preguntaba si ese archivo existía. En Windows esa sola pregunta ya presenta la sesión ante ese servidor. Diego pidió cerrarlo.

- **Nadie le pregunta nada al sistema por esa ruta.** Todo lo que abre el archivo de un efecto (el exportador, el visor,
  «Quitar el fondo», «Pegar a un objeto») llama antes a `efectos.aviso_de_red`, que mira el texto de la ruta y no toca el
  disco. La animación ya lo hacía en `animaciones.leer`.
- **Elegir un archivo de red no se puede**: «Moviola no abre archivos de una carpeta de red: copialo a esta PC.»
- **El proyecto se abre igual**, a diferencia de lo que pasa con un video de red. Un logo de una carpeta de red sí se pudo
  elegir hasta la 1.6, con «Usar el selector del sistema…», y rechazar el proyecto entero dejaría a esa persona sin poder
  abrirlo ni para cambiar el logo. Se abre, el visor no muestra ese archivo, y exportar dice cuál es y que hay que copiarlo a
  la PC y elegirlo de nuevo. Si se prefiere que no se abra, como con los videos, es sumar esos archivos a `revisar_datos`
  (`motor/proyecto.py`).
- **Para quien agregue un efecto con un archivo**, o un lugar nuevo que abra el de uno que ya existe: llamar a
  `aviso_de_red` antes de preguntar nada por esa ruta. `prueba_auditoria_123` espía cada pregunta al sistema (si existe, qué
  es, abrir, copiar) mientras se abre un proyecto así, se mira el visor y se exporta, y falla si alguna es por una ruta de red.
- **Probado** en Linux, donde una ruta así es un nombre cualquiera y no conecta con nada: lo que se comprueba es que no se
  pregunte. En Windows, con un servidor de verdad, no se probó.

## Un video encima de otro: las pistas de video de arriba (2.0, decisiones de Diego del 23/12/2026)

Lo que decidió Diego (las siete preguntas del diseño):

1. Las pistas se llaman **«Video 2» y «Video 3»** y el botón, **«Poner encima»**. Tope: tres pistas de video en la
   computadora y **dos en el teléfono**.
2. El clip de arriba **entra con su sonido**, enlazado.
3. Al reordenar un clip de la pista principal, **lo que tiene encima va con él**.
4. Lo que sigue después del final de la principal **se exporta sobre negro**: la película se alarga.
5. El recuadro con claves y «Pegar a un objeto» **entran en la 2.0**.
6. En el teléfono un proyecto de tres pistas **se abre y se exporta**; no se puede agregar una tercera.
7. Se hace **en paralelo con la 1.7**, en la rama `trabajo-2.0.0`.

Cómo quedó hecho el motor (modelo, exportador y API; la página va aparte), y por qué:

- **La pista principal no cambia.** `V1` con `A1` sigue siendo el bloque que no deja huecos. `V2` y `V3` son pistas
  SUELTAS, como la música: un clip se pone donde uno quiere y no empuja a nadie. El formato de antes es un caso
  particular del nuevo: no hay conversión, y un proyecto sin clips arriba se guarda igual que siempre.
- **Formato versión 4**, solo si el proyecto tiene un clip en `V2` o `V3`, o usa «El video de abajo» al quitar un fondo
  de color (una opción que una Moviola anterior no conoce). Con la misma regla de las versiones 2 y 3.
- **El lugar en la imagen es un bloque `capa` del clip**, con la forma de un efecto (`params` y `claves`, con los nombres
  y rangos del logo) pero fuera de la lista de efectos: no se agrega, no se apaga, no se borra ni viaja con los presets.
  Así sirven sin cambios la validación, las operaciones de claves (con `"capa"` donde iría el id del efecto) y, en la
  página, el código de la tarjeta de un efecto.
- **La grilla de cuadros es la de `V1`.** Un clip de arriba se corta en el instante exacto (por tiempo), sin llevarlo a
  un cuadro suyo: sus cuadros no tienen por qué coincidir con los de abajo, y si cada mitad se llevara a un cuadro propio
  quedarían separadas o pisadas. Costo conocido: un pedazo de un clip de arriba puede empezar hasta un cuadro de su
  archivo antes de lo exacto (menos de 42 ms a 24 por segundo). No se nota; el sonido sí es exacto.
- **Entre dos clips de arriba no hay transiciones** (en la 2.0; desde la 2.1 sí, ver más abajo): el modelo las rechaza y la interfaz no las ofrece
  (`transicion_maxima` da 0). Un clip de arriba tiene fundidos, que van hacia TRANSPARENTE (dejan ver lo de abajo): es la
  disolvencia entre pistas de cualquier editor. El color del fundido («a blanco») no cuenta en un clip de arriba.
- **Cambio de comportamiento**: cambiar la velocidad o repetir un clip SUELTO (también la música) ya no corre el resto de
  la línea de tiempo. Antes corría todas las pistas y dejaba un hueco en la principal. Ahora, si al alargarse pisa al
  clip que le sigue en su pista, la operación no se hace y lo dice.
- **El sonido de un video de arriba no comparte pista con la música** (`_pista_extra_libre`, antes de publicar la 2.0).
  Silenciar una pista, o que baje cuando habla la voz, vale para la pista entera: la voz de un video puesto encima caía en
  la primera pista de audio con lugar, que podía ser la de la música, y quedaba muda o bajaba con ella. Los sonidos de
  arriba comparten pista entre ellos; uno nuevo no entra en una pista silenciada o que baja con la voz; uno que ya estaba
  ahí se queda. Un proyecto donde ya compartían se abre igual, y al mover ese video se separan.
- **«Cortar silencios» escucha también los videos de arriba.** Borrar un tramo se lleva lo que hay encima, y con la
  principal callada proponía cortar justo donde sonaba el de arriba. No es silencio donde suena uno; donde ese también
  está callado, sí (se mide igual, con el mismo nivel, no se mira solo si hay un clip). Una pista silenciada y la música no
  cuentan. Lo mismo en «Acortar pausas» de la edición por texto, desde la 2.1 (ver «Montar entre pistas», «la voz de arriba»).
- **Componer por islas** (`motor/exportar.py`). Se midieron cinco maneras (está en el diseño y en
  `pruebas/prueba_capas_ffmpeg.py`). Correr un clip en segundos lo hace entrar un cuadro antes cuando sus cuadros por
  segundo no son los de la salida; `enable='between(n,…)'` dentro de `overlay` no sirve (no hay que usarlo nunca); una
  pista entera con relleno transparente usa 1,5 GB con 300 pedazos. Una isla (los clips que se tocan y van en el mismo
  lugar, pegados con `concat` y puestos con un solo `overlay`, corridos un número ENTERO de cuadros) es exacta y lo más
  barato: 121 MB en ese caso.
- **El reloj común.** En un proyecto con pistas de arriba, cada pieza que ocupa de `a` a `b` sale con
  `cuadro(b) - cuadro(a)` cuadros, también las de la principal. `cuadro()` es una sola función con fracciones exactas
  (`_Plan._cuadro`): con dos maneras de redondear, un borde que cae justo en medio cuadro queda corrido un cuadro.
- **Los proyectos de una sola pista arman el mismo grafo que en la 1.7, letra por letra.** No se les agrega ningún
  `overlay` ni se les fuerza ninguna cuenta. Lo vigila `pruebas/prueba_grafos_referencia.py`, con un candado (la huella
  SHA-256) sobre las 35 firmas de la 1.7.
- **Transparencia solo si hace falta.** Un clip opaco se compone sin canal alfa. La opacidad fija multiplica el alfa con
  `lutyuv` (si un FFmpeg no lo tuviera, `colorchannelmixer`, que ya se usa). La opacidad con claves sale de una imagen
  gris de 16×16 cuyo brillo es la opacidad de ese cuadro, puesta como alfa con `alphamerge`: `geq` sobre el video
  entero, como hace el logo, tardó unas 30 veces más.
- **El recuadro**: su ancho es el `tamano` % del ancho de la imagen y su alto sale de la forma del clip; si así no
  entrara de alto (un video parado, grande), se achica hasta entrar. Las posiciones y el margen son los del logo. Los
  efectos de un clip en un recuadro trabajan al tamaño del recuadro. La cuenta está en un solo lugar
  (`efectos.fraccion_capa`): la usan el exportador y «Pegar a un objeto», y la tiene que repetir el visor de la página.
- **Las claves que no cuentan no se borran.** Si un clip con claves de lugar vuelve a pantalla completa, o a una de las
  nueve posiciones, las claves quedan guardadas (si se vuelve atrás, siguen ahí) pero no se usan (`efectos.claves_capa`).
- **La pantalla verde sobre el video de abajo.** La transparencia tiene que pasar por los efectos que vienen después en
  el clip. Los que solo cambian el color (`efectos.SOLO_COLOR`) no siempre la entienden (el filtro de reducir ruido la
  descarta, y el verde vuelve): el exportador la aparta antes y la repone después. Los que mueven la imagen o dibujan
  sobre ella la llevan consigo; `prueba_pistas_exportar` lo comprueba con el FFmpeg de cada sistema, y obliga a anotar cada
  efecto nuevo en uno de los dos grupos. En un clip de la pista principal no hay nada abajo: queda negro.
- **«Pegar a un objeto»** el recuadro: el objeto es del video de ABAJO. Supone que la salida tiene la forma del video de
  abajo, como ya hace el logo.
- **El tope de pistas lo pone la API**, no la página (`api/edicion.py`: tres, o dos en el teléfono). Es un tope para
  ARMAR: abrir, editar y exportar un proyecto de tres pistas en el teléfono se puede.
- **Un clip de arriba no se pone más allá del millón de segundos** (`proyecto.LUGAR_MAX`): la película dura hasta donde
  llegue la imagen, y un número absurdo la alargaría con días de negro.
- **Los medidores miden lo que se ve** (la imagen compuesta). Para ver cómo le queda un efecto a UN clip
  (`caras_cuadro`, `fondo_cuadro`) se puede pedir ese clip solo.
- **Probado en Linux** (FFmpeg 6.1.1). `pruebas/prueba_capas_ffmpeg.py` existe para saber, antes que nada, si el FFmpeg
  de Windows y el del teléfono se portan igual con estos filtros.

### La página (los carriles, el visor y el panel)

- **Los carriles de arriba van encima de la película**, el de «Video 3» arriba de todo: como se ven en la imagen. Solo
  aparecen los que tienen algo; mientras se arrastra un clip de arriba se muestran, vacíos, los que se pueden crear.
- **«Poner encima» está en el panel Archivos**, al lado de «Al final» y «En el cursor». No hay un menú de pistas ni
  pistas vacías para administrar: la pista aparece cuando hace falta y se va cuando queda vacía.
- **El tramo negro.** La línea de tiempo de la página es una tabla de cuadros de la pista principal. Si lo de arriba sigue
  después, la tabla se alarga con cuadros «de reloj» que no salen de ningún archivo (`tN = -1`), uno cada `1/fps`, y la
  lista de tramos de reproducción suma uno al final marcado `negro`. Ahí el reloj de la reproducción deja de ser el
  `<video>` de la principal (no tiene nada que mostrar) y pasa a ser el del sistema (`S.negro`). Es un solo tramo y va al
  final, porque la principal no tiene huecos; si quedó vacía, es toda la película.
- **Las capas del visor son elementos aparte**, no un lienzo compuesto: en pausa, una imagen por pista (el cuadro que
  toca, pedido al motor igual que el de la principal); reproduciendo, un `<video>` mudo por pista que se mantiene en
  hora (se lo vuelve a llevar si se corre más de tres décimas). Su sonido no sale de ahí: sale del audio enlazado, por el
  mismo camino que la música. Así no hubo que tocar la reproducción de la principal.
- **En el teléfono, mientras se reproduce, se mueve una sola capa** (la de más arriba, que es la que tapa); la otra
  muestra una imagen quieta que se renueva. Dos decodificadores de video a la vez más el de la principal es lo que un
  teléfono mediano no aguanta. Lo decide el mismo dato del motor que pone el tope de pistas (`pistas_de_video`).
- **La forma del recuadro la dice el motor** (`forma`, en cada clip de arriba del proyecto que vuelve), con la cuenta del
  exportador sobre el mismo sondeo del archivo: el giro del celular, los píxeles no cuadrados y los efectos que cambian
  la forma (rotar, recortar los bordes). La página no la deduce de las medidas guardadas en el proyecto, que no traen
  los píxeles no cuadrados.
- **El visor muestra el archivo, no el resultado.** Como con la pista principal, los efectos de un clip de arriba y el
  encuadre final no se ven en el visor: se ven en «Vista previa» y al exportar. El recuadro (lugar, tamaño, opacidad,
  fundidos, claves) sí se ve en su lugar.
- **Cambiar de carril: arrastrando en la computadora, con botones en cualquier lado.** Con el dedo, arrastrar hacia
  arriba o abajo es recorrer la página: en pantallas táctiles el clip se mueve solo en el tiempo, y para pasarlo de pista
  están «Subir de pista» y «Bajar de pista».
- **El sonido de un clip suelto a otra velocidad se escucha a esa velocidad.** Antes la vista previa lo hacía sonar a
  velocidad normal (se oía corrido respecto de lo exportado).
- **El visor tiene un piso.** La línea de tiempo mide lo que miden sus carriles, y el visor se queda con el resto: con dos
  videos encima (seis carriles), en la ventana con que se abre en una portátil de 1366 × 768 le quedaban 52 píxeles de
  alto, y en una de 1024 × 600, 28 (medido; con el piso son 138 y 119). En el modo de columnas
  y con mouse, el medio de la ventana (el visor y los botones de reproducción) no baja de 250 píxeles (190 en la ventana
  ancha pero baja), y los carriles que no entran se desplazan hacia abajo dentro de su panel. **El piso nunca pide más
  que lo que le queda al medio con el proyecto más simple** (la regla, la película y su audio). Con el número fijo, en
  una ventana chica un video solo quedaba con el carril de audio cortado y una barra para desplazar esos píxeles: en
  878 × 569, la página que daba la ventana de Moviola con el texto de Windows al 144 %, eran 6 píxeles; en
  761 × 561, 14. Una hoja de estilos no puede saber cuánto miden el encabezado y la barra de herramientas (se pliegan
  solos), así que la cuenta la hace `linea-tiempo.js` y se la pasa en `--piso-medio`. La cuenta sale de la ventana y de
  esos tres carriles: no depende de cuántos carriles haya ni de si el piso está actuando, así que cambiar el piso no
  cambia la medida. En esa ventana chica, entonces, con música o con videos encima el visor mide lo mismo que con un
  video solo (113 píxeles; en la 1.7, con una pista de música, le quedaban 55) y lo que se desplaza son los carriles de
  más. Con el dedo no se hace:
  ahí los carriles no se pueden desplazar (hace falta `touch-action: none` para arrastrar clips) y quedarían carriles a
  los que no se llega; en el teléfono, además, la página entera ya se desplaza. La regla y la cabeza del cursor se van
  con los carriles al desplazar: es el precio de no tocar cómo se dibujan. Con la rueda se desplazan si el zoom está
  «Ajustado»; con zoom, la rueda sigue moviendo la línea de tiempo hacia los costados y queda la barra.
- **Lo que se dibuja sobre los carriles no agranda lo que el panel desplaza.** Mientras se tira de un borde, el borde
  nuevo se dibuja 2 píxeles más alto que su carril; la raya del destino, 6. Antes los recortaba el panel, que no se
  desplazaba hacia abajo. Con el piso, lo que asomaba por debajo del último carril dejó el panel desplazable, y en
  Windows, donde las barras de desplazamiento ocupan lugar, eso se notaba: aparecía la barra, los carriles se angostaban
  y volvían a su ancho con cada movimiento del mouse, con avisos «ResizeObserver loop completed with undelivered
  notifications». Lo encontró `prueba_pistas_app` en Windows con el texto al 144 %: el borde que tenía que quedar en
  6,5 s quedaba en 6,453 (es lo que da la cuenta si los carriles, de unos 1350 píxeles, pierden unos 10 mientras se
  arrastra). En Linux pasaba la misma prueba, porque ahí las barras flotan sobre el contenido; con
  `GTK_OVERLAY_SCROLLING=0` dio 6,399 (la barra de ahí mide 21 píxeles) y los mismos avisos. Ahora las
  cajas del arrastre se recortan en su capa, y lo que asoma por la derecha de los carriles (la cabeza del cursor en el
  último cuadro, que hacía aparecer la barra de abajo desde antes de la 2.0), en los carriles. Las pruebas miden lo que
  el panel puede desplazar mientras se arrastra, que da lo mismo con cualquier tipo de barra.
- **El carril que se arrastra no se mueve de abajo del puntero.** Al empezar a arrastrar un clip de arriba aparecen,
  vacíos, los carriles que se pueden crear, y van ARRIBA. Si los carriles están desplazándose dentro de su panel, eso
  empuja a los demás hacia abajo y el puntero queda sobre otro carril: el clip cambiaba de pista solo (lo encontró
  `prueba_pistas_app` con el puntero en coordenadas fijas). Al empezar el arrastre se anota a qué altura de la pantalla
  estaba el carril, y cada vez que se arman los carriles vacíos se desplaza el panel para dejarlo ahí.

## Montar entre pistas: tramos en negro y clips que cambian de línea (2.1, decisiones de Diego del 24/12/2026)

Lo que decidió Diego (las cuatro preguntas del diseño):

1. Va en la **2.1**, no en la 2.0.0.
2. «Dejar en negro» **se lleva también el sonido**, y hay una segunda opción, «solo la imagen», para que siga la voz.
3. Entre pistas alcanzan **ocho de las diez transiciones** (sin Pixelar ni Acercarse; Deslizar entra por encima).
4. Al bajar un clip a la principal: **sobre negro, ocupa el negro y no corre nada; sobre un clip, entra en el corte más
   cercano y corre lo que sigue.**

Cómo quedó hecho el motor (la página y las transiciones van más abajo), y por qué:

- **Un hueco es la FALTA de un clip en `V1`, no un «clip negro».** Un clip negro necesitaría un archivo que no existe, y habría
  que enseñárselo a todo lo que lee archivos (miniaturas, onda, reproducción, archivos perdidos). El modelo y el exportador ya
  aceptaban un lugar vacío. **Un hueco aparece solo si se lo pide** (`dejar_en_negro`, `dejar_en_negro_rango`, `pasar_arriba`):
  las demás operaciones, en cualquier orden, no lo crean. Lo vigila `prueba_negro` con secuencias al azar.
- **Formato versión 5**, solo si la principal tiene un hueco. Hasta la 2.0 el archivo se abría sin avisar y la página se salteaba
  el hueco: se veía una película distinta de la que se exportaba. Una principal vacía del todo, con videos arriba, sigue siendo 4.
- **Al lado del negro no se corre nada.** Tirar de un borde usa el negro o lo agranda; soltar ahí un clip (insertar, mover, bajar),
  también, y si no entra se dice cuánto sobra. Lejos del negro todo sigue como siempre: borrar cierra, la velocidad corre.
- **`cerrar_hueco` se niega si en ese tramo hay un video de encima o sigue el sonido.** Cerrar es borrar el tramo en todas las
  pistas, y se iría justo lo que se dejó a propósito. La música sí se corta, como al borrar.
- **«Solo la imagen» en el último clip se niega.** La película dura hasta donde llegue la imagen: ese sonido no saldría.
- **Un resto de menos de 0,05 s (`HUECO_MINIMO`) no es un hueco.** Aparece al llenar el negro con un video de otros cuadros por
  segundo, cuyo largo es de cuadros enteros suyos. Al exportar sigue el último cuadro del que termina: en negro sería un parpadeo.
- **Exportar un proyecto con huecos va siempre por el reloj común** (`_video_con_capas`), aunque tenga una sola pista: cuenta los
  cuadros justos aunque se mezclen videos de 25 y de 30. Sin huecos, el grafo es el de antes, letra por letra.
- **Subir un clip y bajarlo sin tocarlo lo deja como estaba.** Arriba entra a pantalla completa, con sus efectos, su velocidad y
  sus fundidos. Al bajar pierde el recuadro, la opacidad y sus claves, que la principal no tiene (`perdio_lugar`, para avisar), y
  sus bordes van a un cuadro de su archivo, siempre hacia adentro.
- **La voz de arriba** (`Proyecto.voz_de_arriba`): donde `A1` no tiene ningún clip, la voz de la película es el sonido enlazado a
  los videos de encima. De ahí salen los subtítulos, la edición por texto y los silencios. **Donde `A1` tiene un clip, manda
  `A1`**: un detalle puesto encima de alguien que habla trae ruido, no lo que se dice. «Bajar la música» sí escucha a los dos,
  porque ahí lo que importa es que algo suena.
- **Los subtítulos siguen al día si la voz no cambió.** Su firma (`huella_linea`) mira la voz, no en qué pista está: subir un clip
  sin moverlo de lugar no la cambia. Un proyecto guardado con la 2.0, con frases y videos encima, se abre con las frases al día.
- **«Acortar pausas» saltea las que tienen un video de encima sonando** y dice cuántas (`salteadas`). Las que la persona elige una
  por una no se saltean: ahí ve lo que está cortando.
- **El limitador atrasa todo el sonido 5 ms cuando hay más de una pista de audio.** No es nuevo (pasa con cualquier música desde que
  hay limitador) y no se nota. Se anota porque la prueba que compara un clip abajo y arriba tuvo que descontarlo.
- **Probado en Linux** (FFmpeg 6.1.1), en el archivo que sale: `prueba_negro_exportar`.

### La página (el cursor, la reproducción y el arrastre)

- **`S.segs` lleva los tramos negros entre los de los clips**, cada uno con sus cuadros de reloj (`SIN_CUADRO` en `L.tN`). Todo lo que
  ya recorría la línea (cursor, flechas, contador) entra en el negro sin saber que existe.
- **En un tramo negro el reloj es el del sistema**, como en la cola negra de la 2.0, y al terminar sigue el clip que viene. Mientras
  corre, el `<video>`, escondido, se deja parado en el primer cuadro de ese clip (`prepararSalidaDelNegro`): retoma en unas centésimas,
  también si es de otro archivo.
- **No se le cambia `muted` al `<video>` mientras está arrancando** (`previaSilencio`). En WebKitGTK eso lo deja esperando para siempre:
  dice que anda, y el tiempo no avanza. Se encontró al salir del negro, y se midió: con el cambio se traba siempre; sin él, nunca. Se lo
  silencia, o no, antes de darle play. `vigilarArranque` queda de resguardo.
- **Play con el cursor en el negro**: el `<video>` va a arrancar más tarde, fuera del clic, y WebKitGTK no lo dejaría. `cebarVideo` lo
  arranca mudo adentro del clic y lo frena, como ya se hacía con los audios.
- **El sonido que quedó solo sobre un negro** («solo la imagen») suena como un audio extra; en el resto, el de `A1` lo sigue dando el
  `<video>`.
- **Editar mientras se reproduce**: si el tramo que estaba andando cambió, se vuelve a encontrar el lugar en la línea nueva. Antes se
  seguía con el número de tramo viejo.
- **El hueco se elige con un clic**, y `Supr` lo cierra. Después de «En negro» queda elegido, así el panel ofrece cerrarlo.
- **Arrastrar entre líneas**: un video se agarra también moviéndolo para arriba o para abajo. Los carriles de arriba vacíos aparecen
  mientras se arrastra un clip de la principal. Lo que no entra en un negro se dibuja con línea cortada, y el motor dice cuánto sobra.
  Con el dedo no se cambia de línea arrastrando (como en la 2.0): están los botones.
- **La página repite dos cuentas del motor**: qué es un hueco (`huecosDePrincipal`, con el mismo `HUECO_MINIMO`) y en qué negro cae un
  clip que se arrastra (`negroPara`, la de `Proyecto._negro_para`). Si cambia una, cambia la otra.

### Las transiciones entre pistas

- **Van adentro del clip de arriba, contra lo que se vea debajo.** Una al entrar (`transicion`, el campo de siempre) y otra al salir
  (`transicion_salida`, que existe solo en el clip que la tiene). No usan imagen de más, así que no hay «material sobrante» que contar:
  el tope es el largo del clip, y 3 s. En la principal sigue habiendo una sola, la de entrada del clip que sigue.
- **Se hacen con la transparencia del clip, sin copiar lo de abajo.** El primer intento fue el `xfade` de siempre entre lo de abajo y lo
  de abajo con el clip puesto: hay que partir la imagen en dos, y FFmpeg guarda en memoria los cuadros de una rama hasta que llega la
  otra. Con diez clips en 1080p pasaba de 5 GB. Con transparencia, esos diez clips piden entre 0 y 280 MB más que sin transiciones (que son 850 MB), y no hay nada que
  arrastrar de una punta a la otra de la película.
- **Cada una es la misma de la pista principal**, medida cuadro por cuadro (`prueba_transiciones_encima`). Se mide exportando **sin
  pérdida**: comprimido, el granulado idéntico difería 3,2 con FFmpeg 6.1 y 4,6 con el 9.0, y eso tapaba dos
  errores de verdad (el blanco y la cortina, acá abajo). Cómo se hace cada una:
  - disolvencia, un fundido de la transparencia;
  - granulado, cortina y círculo, el mismo `xfade`, hecho entre negro y blanco: esa imagen gris es la transparencia del clip. El blanco se
    escribe con `geq` (255): pedido por su nombre sale en 235, y el clip quedaba un 8 % transparente todo el tiempo. Al entrar,
    el negro dura justo lo de la transición: si sigue, `xfade` tarda dos cuadros más en soltarlo y la cortina deja una columna sin descubrir;
  - por negro y por blanco, dos pasos: el color tapa lo de abajo y después aparece el clip. Las proporciones (0,7 y 0,18 de la duración)
    salen de seguir la curva de `fadeblack` y `fadewhite`. Se acercan sin ser idénticas: ningún punto se aparta más de 25 de 255.
    El blanco se hace a negro con la imagen en negativo: con `color=white`, el filtro `fade` pasa el clip **entero** a RGB y lo devuelve, y
    los colores cambiaban en todos sus cuadros;
  - deslizar, a pantalla completa, es mover el clip (la `x` del `overlay`); en un recuadro se corre adentro de su recuadro. No empuja lo de
    abajo, que es lo que decidió Diego.
- **Se multiplican con lo que el clip ya tenía**: la opacidad, fija o con claves, y el fondo verde quitado.
- **Reemplazan al fundido de la imagen de ese lado**, como en la principal. El del sonido queda aparte, y se cambia con el mismo control.
- **El sonido las acompaña con fundidos comunes**: el del clip, y el del clip de abajo si termina (o empieza) en ese rato. Son los de
  siempre, a la vista y editables: no hay un tipo de fundido nuevo. Uno puesto a mano no se toca; al quitar la transición se van los que
  puso ella (se reconocen por el largo).
- **El tiempo que se ofrece es lo que se pisan los dos videos**, si el de abajo termina o empieza ahí; si sigue, 1 s.
- **Al cortar el clip, la de entrada queda en la primera mitad y la de salida en la segunda.** Repetirlo, igual: entra una vez y sale una
  vez. Si se acorta y no entran las dos, primero cede la de salida. Al bajarlo a la principal se van y se avisa (`perdio_transicion`).
- **Formato versión 5** si algún clip de arriba tiene una: la 2.0 diría que el proyecto está dañado.
- **El visor las muestra** con lo que ya sabe hacer la página (transparencia, recorte, una máscara redonda, correr la imagen): no pide nada
  al motor. Granulado se ve ahí como un fundido.

### Una entrada de FFmpeg por lugar de la línea (`_entrada`, motor/exportar.py)

- **El mismo pedazo de un archivo en dos lugares se lee dos veces.** Desde la 1.1 los dos compartían la lectura. FFmpeg decodificaba para el
  primero y, como el segundo todavía no lo necesitaba, le guardaba los cuadros: 3 MB cada uno en 1080p. Se encontró midiendo las
  transiciones: tres clips de 8 s, iguales, puestos encima, pedían 2,8 GB; ahora, 0,5. Repetir un clip de 8 s: de 1 GB a 0,36.
- **Solo comparten la lectura las piezas que van a la vez**: un video y su audio enlazado. Por eso la clave lleva el segundo de la línea donde
  empieza.
- **Lo exportado no cambia**: cuadros y sonido idénticos, comparados por su huella antes y después. Costo: un decodificador más por
  repetición (unos 45 MB). Cambió la firma de dos casos de `grafos_referencia`: `tiempo`, que era de la 1.7 (anotado en `casos.REHECHOS`),
  y `capas-archivo-dos-pistas`.

### El color, exacto fuera de un fundido o de una transición (motor/exportar.py)

- **La regla**: un fundido o una transición no toca los cuadros que no son suyos. Se mide exportando sin pérdida y comparando con el video
  original, brillo y color, punto por punto (`prueba_transiciones_encima`, parte 5).
- **El fundido a blanco es uno a negro con la imagen en negativo** (`_a_blanco`). El filtro `fade`, con un color que no es negro, solo trabaja en
  RGB: pasaba el clip entero y lo devolvía, con diferencias de hasta 26 de 255. El negativo de un negativo es exacto.
- **Las transiciones agrandan y achican el color a mano** (`_COLOR_GRANDE`, `_COLOR_CHICO`). `xfade` lo necesita a tamaño completo y el video lo
  guarda a la mitad. FFmpeg hacía el ida y vuelta solo, suavizando, en los dos clips enteros. Repetir cada punto al subir y promediar los
  cuatro iguales al bajar es exacto, en FFmpeg 6.1 y en 9.0. Tarda y pesa lo mismo.
- **Seis firmas de la 1.7 se rehicieron por esto** (`casos.REHECHOS`); con `tiempo`, siete. Las otras 28 siguen con su candado.

## Versiones nuevas

2026-12-25. Diego pidió un botón para buscarlas y que Moviola avise, con el aviso apagado hasta que la persona lo acepte.

- **Sin un «sí» guardado no se consulta a nadie.** Se pregunta una vez, en la pantalla de inicio. El botón de «Acerca de» consulta
  porque se lo tocó.
- **De la respuesta de GitHub se usa solo el número**, con la forma X.Y.Z. La dirección que se consulta y la que se abre son fijas.
- **Lo hace Python**, así que la CSP de la página no cambia.
- **Una consulta por día**; si falla, no se avisa nada y se vuelve a probar al abrir otra vez.
- **No baja ni instala.** La 2.0 y las anteriores no se enteran solas.

## Un audio suelto va con el video o queda fijo (`ancla`, motor/proyecto.py)

2026-12-27. Diego pidió que sea una opción de la persona: que el sonido no se desincronice (y siga sonando sobre el negro), o que quede separado.

- **Es un campo del clip**, `ancla`: `video` o `fijo`. No cambia la versión del formato: una Moviola anterior lo ignora y abre igual.
- **Un proyecto viejo recibe la misma que tendría un audio nuevo** (`_ancla_para`). La página siempre muestra cuál es.
- **«Con el video» se corta en los cortes que se separan**, como A1. Lo que asoma menos de 1 s (`COLGADO_MAX`) no se corta: es la cola de
  un sonido, y va con el clip donde tiene la mayor parte. Salvo que debajo haya un clip entero de menos de 1 s: ahí sí.
- **La velocidad cambia solo el audio que acompaña al clip entero** (`_es_entero`): ese es su sonido. Un efecto o una frase no se deforman.
  Con la reversa no se toca ninguno.
- **Borrar un tramo corta también lo fijo.** Borrar saca tiempo de toda la película (decisión del 2026-11-08), y de ahí salen «Silencios» y
  «Por texto»: si no cortara una voz fija, la desincronizaría sin avisar.
- **Los audios nunca frenan un cambio de lugar**: si se pisan, `_despejar` pasa uno a otra pista. Entre videos de encima el error sigue.
- **En un proyecto que empezó siendo solo audio**, al poner la primera imagen el audio que ya estaba queda fijo: las imágenes se acomodan a él.
