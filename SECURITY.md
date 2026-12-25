# Seguridad

## Cómo avisar de un problema

Si encontrás una vulnerabilidad, **no abras un *issue* público**. Usá «Report a vulnerability» en la pestaña *Security* del repositorio
(aviso privado de GitHub). Contá qué versión usás (está en «Acerca de Moviola»), los pasos para reproducirlo y qué puede hacer alguien con eso.
Moviola es un proyecto personal sin garantía: se responde cuando se puede.

## Qué promete el diseño

- **Todo local.** La interfaz es una página servida por un servidor HTTP que escucha solo en `127.0.0.1`, en un puerto al azar, con un
  token aleatorio en la ruta. Se validan `Host` (DNS rebinding), `Origin` y `Content-Type`; la página lleva una CSP que le impide conectarse
  a otro lado o cargar código ajeno. La interfaz nunca usa `innerHTML` ni `eval`.
- **Nunca se modifica un archivo del usuario.** Exportar crea siempre un archivo nuevo.
- **Programas externos** (FFmpeg, ffprobe, whisper-cli, yt-dlp, Deno, PowerShell, el Explorador): se ejecutan con lista de argumentos
  (sin `shell`) y con ruta completa, nunca por nombre suelto ni desde la carpeta actual. Se cierran solos si Moviola se cierra.
- **FFmpeg solo lee archivos.** Sus entradas llevan `-protocol_whitelist file`. Esa lista NO alcanza a los filtros (un filtro como
  `amovie` podría abrir una dirección de red), así que la otra mitad de la regla es que **ningún texto del usuario ni del proyecto
  se escribe dentro del filtro**: los textos y archivos van a una carpeta de trabajo con nombres fijos, y cada valor de un proyecto
  que se usa para armar el filtro se revisa contra su lista de valores. `pruebas/prueba_auditoria_123.py` pone texto hostil en
  cada campo de texto de un proyecto y comprueba que no llega nunca al filtro.
- **Variables de las pruebas.** Las pruebas cambian modelos y programas por otros de mentira con variables de entorno
  (`MOVIOLA_SEPARAR`, `MOVIOLA_DEEPFILTER`…). En la copia instalada y en la portátil esas variables se ignoran.
- **Proyectos `.moviola`**: son JSON; se validan enteros (tipos, rangos y cada valor que llega a FFmpeg, contra su lista) antes de
  abrir, y un archivo dañado no cambia nada de lo abierto. Los contadores de ids se recalculan desde lo que hay. Un proyecto con rutas de red (`\\servidor\...`) no se abre: con
  solo preguntar si el archivo existe, Windows mandaría las credenciales de la sesión a ese servidor.
- **Red**: el programa no usa internet salvo «Bajar de YouTube» (yt-dlp, pedido explícito de la persona) y la consulta de versiones nuevas
  (`motor/actualizaciones.py`), que se hace al tocar «Buscar actualizaciones» o, como mucho una vez por día, si la persona aceptó el aviso:
  va a una dirección fija de GitHub, no manda datos y de la respuesta solo usa el número de versión. El **instalador** sí baja cosas
  (whisper.cpp, un modelo, yt-dlp, Deno, WebView2) y verifica cada una con SHA-256 o con la firma de Microsoft.

## Límites conocidos

- **yt-dlp ejecuta con Deno el JavaScript de YouTube** para poder bajar. Deno tiene versión fija (2.9.8) y SHA-256; Moviola solo le
  pasa su ruta a yt-dlp (`--js-runtimes`). Si ya había un Deno en la computadora, se usa ese, con la versión que tenga.
- **yt-dlp tiene versión fija** (2026.11.23), con su SHA-256 escrito en el instalador como todo lo demás. YouTube cambia seguido y
  una versión fija puede dejar de bajar videos en semanas: entonces se actualiza la versión del instalador, o se instala con
  `-YtdlpUltima`, que baja la última y la verifica con las sumas que publica el mismo sitio (eso detecta una descarga rota, no una
  versión publicada con mala intención). Con `-SinYtdlp` no se instala («Bajar de YouTube» queda desactivado).
- Abrir archivos de video de origen dudoso expone a los errores que tenga FFmpeg, como en cualquier reproductor.
- **El token es la única barrera.** Quien tiene el token puede pedirle a la API que abra cualquier video, audio o imagen de la PC y que
  exporte a cualquier carpeta donde el usuario pueda escribir. El token vive solo en la memoria y en la dirección de la página; en modo
  navegador queda en el historial del navegador (en Linux no va en la línea de comandos del navegador, que cualquier usuario de la
  computadora puede leer en `/proc`: se le pasa una página de arranque que solo puede leer tu usuario y que se borra apenas carga).
  Quien ya puede ejecutar programas con tu usuario puede leerlo: Moviola no protege contra eso. El servidor comprueba el
  token antes de leer el cuerpo de un pedido y corta las conexiones que no mandan nada.
- El instalador y los `.bat` no están firmados.
- Corriendo desde el código, Moviola usa el FFmpeg de la PC: hace falta la 7 o más nueva («Acerca de» avisa si es más vieja). El
  paquete y el instalador traen el suyo, y `versiones.json` dice qué versiones de Python, bibliotecas y FFmpeg lleva.

El modelo de amenazas, con cada defensa y la prueba que la comprueba, está en [`docs/desarrollo/AMENAZAS.md`](docs/desarrollo/AMENAZAS.md).

Lo que se revisó y cómo está en [`docs/desarrollo/AUDITORIA-F8.md`](docs/desarrollo/AUDITORIA-F8.md) y en [`docs/desarrollo/DECISIONES.md`](docs/desarrollo/DECISIONES.md); las pruebas de regresión, en `pruebas/prueba_auditoria.py`,
`pruebas/prueba_auditoria_123.py`, `pruebas/prueba_fuzz_api.py`, `pruebas/prueba_servidor.py` y `pruebas/prueba_revision.py`.
