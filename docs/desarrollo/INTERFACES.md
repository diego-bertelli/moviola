# Interfaces y datos de Moviola

Moviola tiene cinco interfaces: el servidor local, la API que la página llama, el archivo de proyecto, el contrato con el modo Fotos y la línea de comandos. Este documento reemplaza a [`CONTRATO.md`](CONTRATO.md), que describe la primera etapa. Los datos salen del código de `integracion`, camino a la 1.5 (diciembre de 2026).

## El servidor local

Escucha solo en `127.0.0.1`, en un puerto libre. Toda dirección empieza con la llave: `http://127.0.0.1:<puerto>/<llave>/…`.

| Pedido | Qué entrega |
| --- | --- |
| `GET /<llave>/` y los archivos de `web/` | La página. Solo extensiones de una lista, sin salir de la carpeta |
| `GET /<llave>/idioma.js` | El idioma elegido y sus textos |
| `POST /<llave>/api/<método>` | Una llamada a la API. Entra y sale JSON. El cuerpo no pasa de 16 MB |
| `GET /<llave>/frame?n=<cuadro>&w=<ancho>&f=<fuente>` | Un cuadro en JPEG. `f` es opcional y tiene la forma `s` más un número |
| `GET /<llave>/media/…`, `extra/…`, `imagen/…` | El medio abierto, un audio agregado o una imagen de un efecto. Admite pedidos por tramos (`Range`) |
| `/<llave>/aerografo/…` | El modo Fotos, montado bajo ese prefijo |

Cada pedido pasa estos controles, en este orden:

| Control | Si falla |
| --- | --- |
| `Host` es uno de los propios | 421 |
| La llave de la ruta coincide (comparación de tiempo constante) | 404 |
| En un `GET`, `Sec-Fetch-Site` no es `cross-site` | 403 |
| En un `POST`, `Origin` es el propio | 403 |
| En un `POST`, `Content-Type` es `application/json` (lo montado juzga el suyo) | 415 |
| El cuerpo no pasa del tope | 413 |

La página viaja con esta política: `default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; font-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`.

## La API

Son 162 métodos. `app.API` hereda de nueve clases de `api/` y arma el diccionario que el servidor atiende: un método que no está ahí no existe para la página.

| Clase | Archivo | Métodos | Ejemplos |
| --- | --- | --- | --- |
| `ProyectoAPI` | `api/proyecto.py` | 15 | `abrir`, `abrir_proyecto`, `guardar_proyecto`, `recientes`, `abrir_recuperacion`, `elegir_archivo` |
| `EdicionAPI` | `api/edicion.py` | 11 | `agregar_audio`, `analizar_silencios`, `analizar_escenas`, `sincronizar_audio`, `ritmo_buscar`, `medir_volumen` |
| Operaciones de edición | `api/base.py`, `motor/proyecto.py` | 63 | `editar_dividir`, `editar_borrar_rango`, `editar_mover_clip`, `editar_poner_encima`, `editar_capa_cambiar`, `editar_deshacer`, `editar_subtitulos_poner` |
| `MediosAPI` | `api/medios.py` | 16 | `agregar_medio`, `elegir_medios`, `rutas_soltadas`, `fotos_iniciar`, `proxy_estado`, `cuadro_a_fotos` |
| `ExportarAPI` | `api/exportar.py` | 11 | `exportar_opciones`, `exportar_iniciar`, `exportar_estado`, `lote_iniciar`, `mostrar_en_carpeta` |
| `IAAPI` | `api/ia.py` | 20 | `transcribir_iniciar`, `traducir_iniciar`, `objeto_seguir_iniciar`, `objeto_pegar_capa`, `caras_cuadro`, `fondo_cuadro`, `modelos_estado`, `modelo_bajar` |
| `DescargasAPI` | `api/descargas.py` | 5 | `descargar_iniciar`, `descargar_estado`, `descargar_cancelar` |
| `SistemaAPI` | `api/sistema.py` | 10 | `acerca_de`, `gpu_estado`, `gpu_modo`, `idiomas`, `idioma_elegir`, `hay_modo_fotos` |
| `SelectorAPI` | `api/selector.py` | 5 | `selector_esperar`, `selector_listar`, `selector_miniatura`, `selector_traer`, `selector_responder` |
| `AnimacionesAPI` | `api/animaciones.py` | 3 | `animacion_efecto`, `animacion_cuadro`, `animacion_soltar` |

Reglas que cumplen todos:

- Devuelven un diccionario. Un error es `{"error": "texto para una persona"}`. Cancelar un cuadro de archivos es `{"cancelado": true}`.
- Una operación de edición devuelve el proyecto ya cambiado. Los subtítulos y los objetos viajan solo si cambiaron.
- El proyecto que vuelve trae, además de lo guardado, lo que la página necesita y no se guarda: en cada clip, `transicion_max` (cuánto admite una transición en su entrada; 0 si no se puede) y, en los clips de las pistas de video de arriba, `forma` (ancho / alto con que el exportador va a poner su imagen: con el giro del celular, los píxeles no cuadrados y los efectos que la cambian) y `transiciones` (`{"in": {"max", "ofrece"}, "out": {…}}`: cuánto puede durar la de cada lado, y cuánto se ofrece).
- `efectos_catalogo` dice, además de los efectos, cómo es el «lugar en la imagen» de un video puesto encima (`capa`, con la misma forma que un efecto) y cuántas pistas de video se pueden armar en ese equipo (`pistas_de_video`: 3, o 2 en el teléfono). El tope lo hace cumplir `editar_poner_encima`, no la página.
- Las 58 operaciones `editar_*` se arman de una lista (`OPERACIONES_EDICION`) y llaman al método del mismo nombre del proyecto, con el candado tomado.
- Un trabajo largo tiene tres métodos: `…_iniciar`, `…_estado` y `…_cancelar`. La página consulta el estado hasta que dice `listo` o trae un error.
- `exportar_iniciar`, `previa_iniciar` y `lote_iniciar` pueden contestar `{"animaciones": […]}` en vez de arrancar: son las animaciones Lottie del proyecto que todavía no están dibujadas al tamaño de esa salida (`cid`, `eid`, `huella`, `nombre`, `ancho`, `alto`, `cuadros`, `paso`, `fps`). La página dibuja cada cuadro, lo manda con `animacion_cuadro(huella, ancho, n, png en base64)` y vuelve a pedir lo mismo (`web/animacion.js`: `animIniciar`).
- Los números que no son finitos (`NaN`, infinito) se rechazan al entrar y no se escriben al salir.

## El archivo de proyecto (`.moviola`)

Es JSON, versión 1, 2, 3 o 4. Guarda rutas y decisiones, nunca el contenido de los medios.

| Clave | Qué guarda |
| --- | --- |
| `version` | `1`; `2` si alguna clave tiene curva; `3` si algún clip tiene el efecto «Animación encima»; `4` si hay un video encima de otro (ver abajo) |
| `fuentes` | Por id: `ruta`, `ruta_relativa`, `tipo`, `duracion`, `ancho`, `alto`, `fps`, `vfr`, `rotacion`, `inicio`, `pistas_audio` |
| `pistas` | Lista de pistas: `id`, `tipo`, `nombre`, `silenciada`, `clips`. `V1` y `A1` son la pista principal y su sonido; `A2`, `A3`… los audios extra; `V2` y `V3`, las pistas de video de arriba |
| `duracion` | Duración total, en segundos |
| `salida` | Formato de salida, por ejemplo `{"formato": "original"}` |
| `n` | Contadores de ids: `clip`, `grupo`, `fuente`, `efecto`, `sub`, `pal`, `objeto`. Al abrir se recalculan |
| `subtitulos` | `frases`, `estilo`, `palabras` y `huella` |
| `objetos` | Los objetos marcados para seguir |

Cada clip lleva: `id`, `fuente`, `desde`, `hasta`, `inicio`, `grupo`, `volumen`, `fade_in`, `fade_out`, `curva_in`, `curva_out`, `color_fundido`, `efectos`, `transicion`, `velocidad`, `mantener_tono`, `interpolar` y `reversa`.

Las claves (keyframes) de un efecto, y las del volumen de un clip de audio, van en `claves`: por ajuste, una lista de `[segundo de la fuente, valor]`. Desde la versión 2 una clave puede llevar un tercer dato, la curva con la que el valor va hasta la clave siguiente: `[s, valor, "suave"]`. Las curvas son `entra`, `sale`, `suave` y `resorte`; la recta no se escribe.

**La versión 2 es la 1 más ese tercer dato, y nada más.** Un proyecto se guarda como 2 solo si alguna clave tiene curva: todo lo demás sigue siendo 1 y lo abre un Moviola anterior. A un 2, un Moviola anterior le contesta «es de otra versión del programa» en lugar de abrirlo y perder las curvas sin avisar. Si a un proyecto se le sacan todas las curvas, vuelve a guardarse como 1.

**La versión 3 es la 2 más el efecto `animacion`** (una animación Lottie encima del video), con la misma regla: se guarda como 3 solo el proyecto que lo usa. El efecto guarda la ruta del `.json` y sus ajustes (lugar, tamaño, opacidad, tramo, «repetir»); los cuadros ya dibujados no van en el proyecto, quedan en la caché (`motor/animaciones.py`).

**La versión 4 es la 3 más las pistas de video de arriba** (`V2` y `V3`: un video encima de otro), con la misma regla: se guarda como 4 solo el proyecto que tiene un clip en una de esas pistas, o un «Quitar el fondo verde o azul» que pone atrás «El video de abajo». Un clip de `V2` o `V3` lleva además `capa`, su lugar en la imagen: `{"params": {"modo": "completa" o "recuadro", "posicion", "x", "y", "tamano", "opacidad", "margen"}, "claves": {…}}`, con las claves como las de un efecto (se animan `x`, `y`, `tamano` y `opacidad`). Esos clips son sueltos (no tienen que empezar donde termina el anterior), no llevan transición, y su audio enlazado va en una pista de audio extra con el mismo `grupo`. La película dura hasta donde llegue el último clip de video, de la pista que sea. A un 4, una Moviola anterior le contesta «es de otra versión del programa».

**La versión 5 es la 4 más los huecos en la pista principal** (un tramo en negro), con la misma regla: se guarda como 5 solo el proyecto que tiene uno. No agrega ningún campo: un hueco es que un clip de `V1` no empiece donde termina el anterior (o que el primero no empiece en 0). Una `V1` vacía del todo, con videos encima, es versión 4. Al cerrar el hueco, vuelve a guardarse con el número de antes. También es 5 el proyecto que tiene una **transición en un clip de `V2` o `V3`**: `transicion`, al entrar, y `transicion_salida`, al salir (este campo existe solo en el clip que la tiene). Las dos son `{"tipo", "duracion"}`, con los tipos de siempre menos `pixelar` y `zoom`.

Las cinco operaciones de montar entre pistas: `editar_dejar_en_negro(grupo, que)` y `editar_dejar_en_negro_rango(desde, hasta, que)`, con `que` en `"todo"` (lo de siempre) o `"imagen"`, contestan `{desde, hasta, duracion, al_final}`; `editar_cerrar_hueco(segundo)`; `editar_pasar_arriba(grupo, inicio, pista)`, que contesta `{clip, grupo, pista, inicio, fin}`; y `editar_bajar_a_la_principal(grupo, segundo)`, que contesta `{clip, grupo, inicio, fin, corrio, perdio_lugar, perdio_transicion}`. El tope de pistas de `editar_pasar_arriba` lo pone la API. `editar_palabras_acortar_pausas` contesta además `salteadas`. En un video de encima, `editar_poner_transicion(grupo, tipo, duracion, lado)` y `editar_quitar_transicion(grupo, lado)` llevan el `lado`: `"in"` (lo de siempre) o `"out"`. El catálogo de transiciones dice en `encima` cuáles sirven ahí.

Lo que el diseño garantiza:

- **Se valida entero antes de abrir:** tipos, rangos y cada valor que llega a FFmpeg, contra su lista. Un archivo dañado no cambia lo que está abierto.
- **No acepta rutas de red** (`\\servidor\…`) en los videos, audios y fotos: ese proyecto no se abre. En el archivo de un efecto (logo, LUT, imagen de fondo, animación) el proyecto se abre, pero ese archivo no se consulta ni se usa.
- **Se escribe sin estados a medias:** primero a un temporal con el número de proceso, después se reemplaza. El guardado anterior queda como `.bak`.
- **Se puede mudar:** `ruta_relativa` permite mover la carpeta entera a otro disco.
- **Recuperación:** cada Moviola abierta escribe su `recuperacion-<proceso>.moviola` junto a los ajustes.

La tabla de tiempos de cada fuente no se guarda: se vuelve a leer del archivo.

## El contrato con el modo Fotos

Fotos es una página aparte dentro de un marco. Las dos se entienden por cuatro puntos:

| Punto | Detalle |
| --- | --- |
| Dirección | `aerografo/?dentro=1`. Con `dentro=1`, Fotos esconde su barra y usa la de Moviola |
| Lo que Moviola le pide | `window.Fotos`: `abrir()`, `abrirRuta(ruta)`, `exportar()`, `exportarPara(…)` y `estado()`, que devuelve si hay foto, su nombre y si tiene cambios |
| Lo que Fotos avisa | Mensajes entre ventanas. Moviola comprueba el origen y que vengan de su propio marco |
| El servidor de Fotos | `aerografo/servidor.py`, con 28 operaciones: `subir`, `abrir_ruta`, `cambiar`, `vista`, `deshacer`, `quitar_fondo`, `seleccionar`, `borrar`, `exportar`, `lote_iniciar` y otras |

Moviola tiene además dos métodos para el camino entre los dos: `cuadro_a_fotos` manda el cuadro que se ve al modo Fotos, y `agregar_medio` trae la foto exportada como clip.

## La línea de comandos

`moviola.py` hace sin ventana lo mismo que las recetas. No usa internet.

| Comando | Qué hace |
| --- | --- |
| `presets` | Muestra las recetas disponibles |
| `procesar` | Aplica una receta a uno o muchos archivos, carpetas o `*.mp4` |
| `exportar` | Exporta un video, un audio o un `.moviola` tal cual está |
| `silencios` | Lista los silencios de un archivo, sin cambiar nada |
| `transcribir` | Escribe `.srt`, `.vtt` y `.txt` con lo que se dice |
| `medir` | Mide el volumen: LUFS, pico y rango |
| `herramientas` | Dice qué herramientas están instaladas |

## Variables de entorno

| Variable | Para qué |
| --- | --- |
| `MOVIOLA_IDIOMA` | Fuerza el idioma de la interfaz. Los ajustes del usuario mandan sobre ella |
| `MOVIOLA_IDIOMA_SISTEMA` | Los idiomas del teléfono, en orden («de-DE,en-US»). La llena `android/python/arranque.py`; en la PC no se usa |
| `EDITOR_AJUSTES` | Otro archivo de ajustes. Lo usan las pruebas para no tocar los del usuario |
| `EDITOR_SIN_GPU` | No corre la detección de la placa de video al crear la API |
| `MOVIOLA_SIN_PYAV`, `MOVIOLA_ANDROID` | Prueban en una PC el motor sin PyAV y el comportamiento del teléfono |
| `MOVIOLA_DEEPFILTER`, `MOVIOLA_SEPARAR`, `MOVIOLA_YTDLP` y otras | Ganchos de prueba: cambian un programa o un modelo por otro de mentira. Una copia instalada los ignora |
| `ORT_DISABLE_TELEMETRY` | La pone Moviola al arrancar, si nadie la definió, para que ONNX Runtime no mande telemetría |

## Dónde guarda cada cosa

| Qué | Windows | Linux |
| --- | --- | --- |
| Ajustes y recuperación | `%LOCALAPPDATA%\Moviola` | `~/.local/share/moviola` |
| Registro (`editor.log`) | Junto al programa o en `%LOCALAPPDATA%\Moviola` | `~/.local/state/moviola` |
| Caché de copias livianas | `%LOCALAPPDATA%\Moviola\cache` | `~/.cache/moviola` |
| Herramientas y modelos | `%LOCALAPPDATA%\Programs` | `~/.local/share/moviola/programas` |
