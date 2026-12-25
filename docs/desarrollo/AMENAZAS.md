# Seguridad y privacidad de Moviola: modelo de amenazas

Moviola defiende tres cosas: que nada salga de la computadora, que ningún archivo del usuario se modifique, y que abrir un archivo ajeno no le dé a nadie control de la máquina. Este documento ordena lo que ya promete [`SECURITY.md`](../../SECURITY.md) según las cuatro preguntas del modelado de amenazas, y suma lo que encontró la auditoría del 14 de diciembre de 2026. Para avisar de un problema, sigue valiendo `SECURITY.md`.

## 1. Qué se protege

| Qué | Por qué importa |
| --- | --- |
| Los videos, audios y fotos del usuario | Son personales. El programa promete no subirlos ni modificarlos |
| La computadora | Moviola lanza programas y escribe archivos con los permisos del usuario |
| Las credenciales de la sesión de Windows | Con solo preguntar si existe un archivo en `\\servidor\…`, Windows se las manda a ese servidor |
| La promesa de no conectarse | Es la razón por la que alguien elige este programa |

## 2. De quién

| Quién | Qué puede intentar | Se defiende |
| --- | --- | --- |
| Otra página abierta en el navegador del usuario | Hablarle al servidor local para leer medios o dar órdenes | Sí |
| Quien manda un archivo preparado: un video, un proyecto, una foto, un subtítulo | Hacer que Moviola ejecute algo, lea otro archivo o se conecte | Sí, con límites |
| Quien controla un sitio de descarga o la red | Entregar una herramienta cambiada al instalador | Sí |
| Otro usuario de la misma computadora | Leer la llave para usar el servidor | Sí en Linux |
| Quien ya puede ejecutar programas con el usuario | Cualquier cosa | No. Queda fuera de lo que Moviola puede proteger |

## 3. Qué puede salir mal y qué se hace

### El servidor local

| Amenaza | Defensa | Se comprueba en |
| --- | --- | --- |
| Una página ajena llama a la API | Llave al azar en la ruta. `Origin` y `Content-Type` en cada `POST` | `prueba_servidor` |
| Una página ajena pide cuadros o medios | `Sec-Fetch-Site`, y la llave | `prueba_auditoria_123`, `prueba_fotos_montadas` |
| Un dominio que apunta a `127.0.0.1` (*DNS rebinding*) | Se comprueba `Host` | `prueba_servidor`, `prueba_fuzz_api` |
| La página carga código ajeno o manda datos afuera | Política CSP: solo el propio servidor. Además, la página no usa `innerHTML` ni `eval` | `prueba_servidor` y `prueba_app`, la política |
| La página pide la miniatura de un archivo de afuera de las carpetas del teléfono | `selector_miniatura` usa la misma cerca que `selector_listar`: ni «..» ni un enlace simbólico la saltan. FFmpeg la arma con la lista de protocolos de siempre y un tiempo máximo; el caché no guarda el nombre del archivo | `prueba_miniaturas` |
| Android: otra app le manda a Moviola una dirección para que la abra («Abrir con», «Compartir») | `Recibir.java` solo acepta por su ruta archivos de la memoria compartida que la app puede leer (nunca lo privado de las apps ni los archivos de Moviola); lo demás se copia a «Recibidos». La página lo abre con el mismo `abrir` de siempre, que valida el proyecto y pregunta por los cambios sin guardar | Sin prueba propia: es Java y no corrió |
| En la PC, el selector de Moviola recorre discos enteros: una página ajena o un proyecto ajeno lo usan para ver lo que no deben | El selector solo contesta a la propia página (la misma llave, `Origin` y `Host` que toda la API) y solo lista nombres, tamaños y fechas, más miniaturas de fotos y videos. Se comparan las rutas sin distinguir mayúsculas en Windows, se resuelven enlaces y uniones, y lo que resuelve a una ruta de red no entra. Elegir un archivo pasa por la misma cerca; abrirlo sigue pasando por la validación de siempre | `prueba_selector` (sección 10), `prueba_carpetas` |
| Android: «Buscar en otra app…» devuelve una ruta de afuera | Lo que entrega la app pasa por la misma cerca que todo el selector (`archivo_permitido`): si no está en una carpeta permitida, error | `prueba_selector`, `prueba_selector_app` |
| La página pide la ruta de archivos que nadie eligió | `rutas_soltadas` contesta solo lo que la persona soltó en la ventana en los últimos segundos, una sola vez, y solo archivos que existen. Para leer esa ruta en Linux no se afloja la política: la anota la ventana, no un `eval` en la página | `prueba_arrastre_app` |
| Otra página mete a Moviola en un marco | `frame-ancestors 'none'` | `prueba_fotos_montadas` |
| Pedir un archivo fuera de `web/` | Lista de extensiones y ruta sin salir de la carpeta | `prueba_servidor` |
| Datos raros en la API | Cada método revisa tipos y rangos. Se rechazan `NaN` e infinito | `prueba_fuzz_api`, `prueba_auditoria` |
| Pedidos enormes o que no terminan | Tope de 16 MB. Se corta la conexión que no manda nada | `prueba_servidor` y `prueba_revision`, el tope |

### Archivos que llegan de afuera

| Amenaza | Defensa | Se comprueba en |
| --- | --- | --- |
| Una animación Lottie (`.json`) armada a propósito pide direcciones de internet, cuelga la página o acaba con la memoria | `motor/lottie.py` la revisa antes de que la vea la página: nada de afuera, sin expresiones, sin ciclos, con tope a todo lo que multiplica, y cada propiedad con su forma exacta. La página recibe el JSON vuelto a escribir, nunca el archivo. Quien dibuja (`web/animacion.js`) ataja los errores de lottie-web, corta si un cuadro tarda demasiado y fija `Math.random` | `prueba_lottie`, `prueba_animacion_app` |
| Los cuadros de una animación, que dibuja la página y manda al programa, traen otra cosa (un archivo que no es una imagen, de otro tamaño, enorme, o con un nombre que apunta a otra carpeta) | `motor/animaciones.py` solo los recibe para una serie que pidió el programa. Abre cada PNG, comprueba el tamaño y lo vuelve a escribir: en el disco quedan imágenes hechas por Moviola, con nombres que pone el programa, y FFmpeg no lee nada que haya mandado la página. Cada cuadro se recibe una sola vez: un archivo ya escrito no se vuelve a abrir, y la serie terminada no se toca más. Hay tope por cuadro y por serie | `prueba_animacion` |
| La biblioteca que dibuja (lottie-web) llega cambiada | Va dentro del programa, en una versión fija, y se comprueba su SHA-256. La página la carga de su propia carpeta; la política de contenido sigue sin dejar pedir nada afuera ni ejecutar texto | `prueba_lottie`, `prueba_animacion_app` |
| Un proyecto ajeno apunta el archivo de un efecto (el logo, la LUT, la imagen de fondo, la animación) a una carpeta de red, para que Windows se presente ante ese servidor | El proyecto se abre, pero a ese archivo no se le pregunta nada, ni si existe: todo lo que abre el archivo de un efecto (el exportador, el visor, «Quitar el fondo», «Pegar a un objeto») pasa antes por `efectos.aviso_de_red`, y la animación por `animaciones.leer`. Elegir para un efecto un archivo de red tampoco se puede | `prueba_auditoria_123`, `prueba_animacion` |
| Un proyecto con texto que termina dentro del filtro de FFmpeg | Ningún texto del usuario se escribe en el filtro. Cada valor se revisa contra su lista | `prueba_auditoria_123` |
| Un video o un proyecto que hace que FFmpeg abra una dirección de red | Las entradas llevan `-protocol_whitelist file` | `prueba_revision`, `prueba_cuadros` |
| Un proyecto con videos, audios o fotos en rutas de red | No se abre | `prueba_auditoria_123` |
| Un proyecto dañado o a medio escribir | Se valida entero antes de abrir. No cambia lo que está abierto | `prueba_auditoria`, `prueba_guardado` |
| Nombres de archivo con caracteres raros | Los programas se lanzan con lista de argumentos, sin intérprete de comandos | `prueba_rutas_raras` |
| En Android, salir de las carpetas permitidas | El selector resuelve enlaces y compara contra las raíces | `prueba_selector` |
| En Android, que otra computadora con el teléfono conectado abra la página desde `chrome://inspect` y lea la llave | El APK que se publica es la variante `release`: sin `debuggable` y con la depuración del WebView apagada. Actions lo comprueba con `aapt2` en cada armado | Actions (`android.yml`) |
| Una foto preparada que Pillow entregue a otro programa (un PostScript llamado `foto.jpg` llegaba a Ghostscript) | Pillow abre solo con los lectores de las imágenes que Moviola admite | `prueba_imagenes` |
| Un video que explota un error de FFmpeg | Ninguna propia. Es el mismo riesgo que en cualquier reproductor | No se prueba |

### Programas y descargas

| Amenaza | Defensa | Se comprueba en |
| --- | --- | --- |
| Una herramienta cambiada en el camino | Versión fija y suma SHA-256 de cada descarga. WebView2, con la firma de Microsoft | `prueba_instalador`, `prueba_deb` |
| Un programa con el mismo nombre en la carpeta actual | Se ejecuta por ruta completa, nunca por nombre suelto | `prueba_revision`, `prueba_auditoria_123` |
| Programas que quedan corriendo al cerrar | Se cierran con Moviola | `prueba_hijos` |
| Alguien usa las variables de prueba para cambiar un programa por otro | Una copia instalada las ignora | `prueba_auditoria_123` |
| Android: un modelo de subtítulos cambiado en el camino, o la página pide bajar otra cosa | `motor/componentes.py` solo baja lo que está en su catálogo: la dirección (con la revisión fija del repositorio), el tamaño y la suma SHA-256 están en el programa, los mismos del instalador; la página manda solo la clave. Siempre https, también después de una redirección. Lo que llega se instala solo si el tamaño y la suma coinciden; si no, se borra | `prueba_componentes` |
| Android: ONNX Runtime para Android manda telemetría a Microsoft | Desde la 1.32 la biblioteca puede traer un `ContentProvider` que arranca solo con la app y manda datos de uso. El `AndroidManifest.xml` lo saca (`tools:node="remove"`, con el permiso `ACCESS_NETWORK_STATE`), `Onnx.java` pone `ORT_DISABLE_TELEMETRY` antes de cargar la biblioteca y llama a `setTelemetry(false)`, y el flujo de Actions falla si el APK todavía la nombra | El paso del flujo; sin correr en un teléfono |
| Android: un modelo de IA cambiado en el camino | Lo mismo que los de subtítulos: catálogo fijo en el programa (`componentes.IA`), los mismos archivos, tamaños y sumas que el instalador de Linux, solo https; un componente de varios archivos (SAM 2) se comprueba archivo por archivo | `prueba_componentes` |
| Un zip que escribe fuera de su carpeta | Cada entrada se resuelve y se compara con la carpeta de destino | `prueba_deb` |
| Una biblioteca que le avisa a su fabricante por su cuenta | ONNX Runtime corre con `ORT_DISABLE_TELEMETRY`, puesta antes de cargarlo. En Linux, la 1.32.0 guardaba un identificador del equipo y buscaba un servidor de Microsoft | `prueba_privacidad` |

## 4. Qué sale de la computadora

| Cuándo | Qué se conecta | A dónde |
| --- | --- | --- |
| Al usar el programa | Nada |  |
| Al tocar «Bajar de YouTube» | yt-dlp, que ejecuta con Deno el JavaScript de YouTube | YouTube |
| Al tocar «Buscar actualizaciones», o una vez por día al abrir si la persona aceptó el aviso (arranca apagado) | Moviola (`motor/actualizaciones.py`), sin mandar ningún dato | GitHub |
| Al instalar | El instalador de Windows o `moviola-componentes` en Linux | GitHub, Hugging Face, PyPI y Microsoft (WebView2) |
| Android: al tocar «Bajar el modelo» en *Subtítulos → Cambiar el modelo…* o en *Acerca de → Bajar funciones de IA…* | Moviola (`motor/componentes.py`), sin mandar ningún dato | Hugging Face y GitHub (y los almacenes de archivos a los que redirigen) |

Moviola no guarda datos de uso, no tiene cuentas y no manda informes de errores. El registro `editor.log` queda en el disco.

## 5. Lo que queda abierto

El primero sale de la auditoría de la 1.5. Los demás ya estaban en `SECURITY.md`.

| Riesgo | Estado |
| --- | --- |
| **ONNX Runtime en Windows no se midió en marcha.** El paquete `onnxruntime-directml` 1.24.3 se revisó sin ejecutarlo y no trae una dirección a la que mandar datos | Sin comprobar. `ORT_DISABLE_TELEMETRY` se pone igual en los tres sistemas |
| La llave es la única barrera. Quien la tiene puede abrir cualquier medio y exportar a cualquier carpeta del usuario | Aceptado. La llave vive en la memoria y en la dirección de la página |
| yt-dlp ejecuta código de YouTube | Aceptado. Deno con versión fija. Solo a pedido de la persona |
| El instalador y los `.bat` no están firmados | Aceptado |
| En Linux, si Moviola muere en el instante en que lanza un programa, ese programa puede quedar vivo | Aceptado. Muy improbable |

## 6. Cuándo revisar este documento

- Cuando el servidor atiende algo nuevo: un método que recibe rutas, un prefijo montado.
- Cuando se suma una biblioteca o un programa que lee archivos del usuario.
- Cuando se suma una descarga.
- Antes de cada versión, junto con la auditoría.
