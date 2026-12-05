# Plan: los cuatro arreglos grandes de la auditoría

Las dos pasadas de la auditoría de la 1.2.3 dejaron cuatro propuestas que no son errores: son cambios de forma, para que Moviola
siga siendo fácil de arreglar y no se ponga lenta con proyectos grandes. No están empezadas. Este documento dice qué propongo
hacer, en qué orden y cómo se comprueba cada paso, para que lo leas y decidas.

Regla para las cuatro: **la interfaz no se entera.** Los nombres de la API (`exportar_iniciar`, `exportar_estado`…) y lo que
devuelven siguen iguales, salvo en la fase C, que cambia a propósito lo que devuelve una edición. Cada fase es código → pruebas →
la siguiente, como siempre, y cada una se puede revertir sola.

## Los números de hoy

Medido con un proyecto armado a propósito: un video de una hora cortado en 300 clips, con la transcripción completa (1.200
frases, 9.000 palabras).

| Qué | Hoy |
|---|---|
| Tamaño de cada estado del historial de deshacer | 1,3 MB (como JSON) |
| Copiar ese estado en cada edición | 40 ms |
| Historial lleno (200 estados) | unos 750 MB de memoria, en el peor caso |
| Lo que devuelve cada edición a la interfaz | 1,3 MB |
| Armar y convertir esa respuesta | 53 ms (más lo que tarda la página en leerla y redibujar) |
| `app.py` | 3.080 líneas, 157 funciones en una sola clase |
| Trabajos en segundo plano | 7 (exportar, presets, transcribir, traducir, seguir un objeto, fotos, bajar de YouTube), cada uno con su candado, su estado y su cancelar escritos a mano |

Con un proyecto chico nada de esto se nota. Con uno largo y transcripto, cada corte copia la transcripción entera dos veces
aunque no la toque.

---

## Fase A · Una sola forma de hacer un trabajo en segundo plano (mejora 9)

**El problema.** Los siete trabajos repiten el mismo esquema: un diccionario de estado, un candado, un evento para cancelar, un
hilo, y tres funciones (`*_iniciar`, `*_estado`, `*_cancelar`) de unas 40 líneas cada una. Varios hallazgos de concurrencia
de la auditoría (C2 a C7) eran el mismo error repetido en uno de ellos y no en los otros: uno no marcaba «ocupado» a tiempo,
otro no se cancelaba al cerrar, otro no entraba en «¿cerrar igual?».

**Lo que propongo.** Una clase `Trabajo` en `motor/trabajos.py`:

- `iniciar(funcion, *args)`: si ya hay uno corriendo devuelve el error de siempre. Si no, marca «trabajando», arranca el hilo y
  devuelve enseguida.
- `estado()`: una copia del estado (`trabajando`, `listo`, `error`, `cancelado`, el progreso y el resultado).
- `cancelar()`: pide cancelar, y la función lo ve en el evento que recibe.
- Una lista de trabajos que no pueden ir a la vez (hoy, exportar y presets), revisada en un solo lugar.
- `trabajo_en_curso()` y «¿cerrar igual?» recorren la lista de trabajos en vez de nombrarlos uno por uno.

Las funciones de la API quedan con el mismo nombre, pero pasan a ser de dos o tres líneas cada una.

**Cómo se hace.** De a un trabajo por vez, empezando por el más simple (bajar de YouTube) y terminando por exportar, que es el
más delicado. Después de cada uno: su prueba, `prueba_concurrencia` y `prueba_fuzz_api`.

**Cómo se comprueba.**

- Una prueba nueva, `prueba_trabajos.py`, que hace lo mismo con los siete:
  - iniciar dos veces;
  - cancelar enseguida;
  - cancelar al final;
  - un error adentro;
  - cerrar Moviola en el medio.
- Hoy eso se prueba distinto en cada uno, y algunos casos no se prueban.

**Tamaño:** mediano. Unas 400 líneas menos en `app.py`.
**Riesgo:** bajo. El comportamiento es el mismo y las pruebas actuales ya cubren cada trabajo.

---

## Fase B · Un historial de deshacer más liviano (mejora 13)

**El problema.** Cada edición guarda una copia completa de todo: clips, subtítulos (con todas las palabras) y objetos
seguidos. Un corte no toca la transcripción, pero igual la copia. Con 200 pasos guardados la memoria crece sin control.

**Lo que propongo.**

1. **Copiar solo lo que cambió.** El estado se guarda por partes: clips, subtítulos, objetos y salida. Una parte que la
   edición no tocó se guarda como una referencia a la misma copia del paso anterior, sin volver a copiarla.
   - Para saber qué cambió, cada parte lleva un número de versión que sube cuando una operación la modifica.
   - Sobre esa versión, cada operación declara qué toca, por ejemplo `@toca("pistas")`. Si una operación cambia una parte sin
     declararla, una prueba lo detecta comparando contra la copia completa.
2. **Un tope por memoria además del tope de 200 pasos.** Si el historial pasa de cierto tamaño (propongo 300 MB), se borran
   los pasos más viejos.

**Lo que espero.**

- Un corte en el proyecto de la tabla copiaría solo los clips: decenas de KB en vez de 1,3 MB.
- El historial lleno pasaría de unos 750 MB a algo del orden de 10 a 50 MB.

Lo voy a medir antes y después con el mismo proyecto.

**Lo que NO propongo:** guardar diferencias (parches) entre pasos. Ahorra más, pero un error ahí deja un deshacer que
reconstruye mal el proyecto. Con «copiar solo lo que cambió» cada paso sigue siendo una foto completa.

**Cómo se comprueba.**

- Una prueba que hace 500 ediciones al azar (de todos los tipos). En cada paso compara el historial nuevo contra copias
  completas hechas aparte, después deshace todo, rehace todo, y compara otra vez.
- Las pruebas de edición actuales y `prueba_fuzz_api`.

**Tamaño:** mediano. Casi todo en `motor/proyecto.py`.
**Riesgo:** medio. Si una operación toca algo sin declararlo, deshacer la dejaría a medias. Por eso la prueba de las 500
ediciones va antes que el cambio.

---

## Fase C · Respuestas parciales a la interfaz (mejora 14)

**El problema.** Cada edición devuelve el proyecto entero (1,3 MB en el ejemplo). La página lo lee y redibuja todo, aunque solo
haya cambiado un clip.

**Lo que propongo.** Usar los números de versión de la fase B:

- La respuesta de una edición trae solo las partes que cambiaron, más la versión de cada parte.
- La página guarda su copia del proyecto y reemplaza solo esas partes.
- Si la página nota que se perdió una versión (por ejemplo, una respuesta que se cruzó), pide el proyecto entero con
  `proyecto_estado`, como hace hoy al abrir.
- Abrir, recuperar y retomar siguen devolviendo el proyecto entero.

**Lo que espero.** Un corte devolvería decenas de KB en vez de 1,3 MB, y la página no rearmaría los subtítulos ni el panel de
objetos si no cambiaron.

**Cómo se comprueba.**

- Las pruebas con ventana, que miran la pantalla después de cada edición.
- Una prueba nueva: hace ediciones, junta lo que la página fue armando con las respuestas parciales y lo compara con
  `proyecto_estado`. Tienen que ser idénticos.

**Tamaño:** mediano, entre motor y página: `app.py`, `web/edicion.js` y `web/app.js`.
**Riesgo:** medio. Es el único cambio que toca lo que ve la interfaz. Depende de la fase B.

---

## Fase D · Partir `app.py` (mejora 17, y lo que quedó de M2)

**El problema.** `app.py` tiene 3.080 líneas y una sola clase con 157 funciones. Para arreglar algo de exportar hay que
pasar por al lado de las descargas, la GPU y los diálogos.

**Lo que propongo.** Una carpeta `api/` con una parte por tema:

| Archivo | Qué tiene |
|---|---|
| `api/proyecto.py` | abrir, guardar, recientes, recuperación, retomar |
| `api/edicion.py` | `_editar`, audio extra, efectos |
| `api/medios.py` | panel de medios, copias de reproducción, visor |
| `api/exportar.py` | exportar y presets |
| `api/ia.py` | transcribir, traducir, seguir objetos, caras, fondo |
| `api/descargas.py` | bajar de YouTube |
| `api/sistema.py` | «Acerca de», GPU, diálogos de archivos, registro |

- La clase `API` se arma juntando esas partes. `app.API()`, `api.metodos()` y el arranque no cambian, así que las pruebas
  siguen andando.
- `app.py` queda con el arranque: la ventana, el modo navegador y la línea de comandos.
- De paso se junta lo repetido que anotó M2: los diálogos de archivos (pywebview o tkinter, repetido en siete lugares), la carpeta de
  datos calculada dos veces y los `try: import` repetidos.

**Cómo se hace.** Es mover código sin cambiarlo: un tema por vez, con la batería entera después de cada uno.

- Va al final porque las fases A y C cambian mucho `app.py`. Partirlo antes sería moverlo dos veces.
- Algunas pruebas reemplazan cosas de `app` (por ejemplo `app.subprocess.Popen`). Esas hay que apuntarlas al módulo nuevo.

**Cómo se comprueba.** La batería entera, con y sin ventana, y el armado del paquete (`prueba_portatil`), que comprueba que el
paquete lleve la carpeta nueva.

**Tamaño:** grande en líneas movidas, chico en lógica cambiada.
**Riesgo:** bajo si se hace de a un tema. Lo más probable es que alguna prueba busque algo en el lugar viejo.

---

## Orden que propongo

1. **A (trabajos).** Es independiente y achica `app.py`. Además cierra la familia de errores de concurrencia que más apareció
   en la auditoría.
2. **B (historial).** Es la base de C y la mejora que más se nota en proyectos largos.
3. **C (respuestas parciales).**
4. **D (partir `app.py`).** Va última, cuando el resto ya no se mueve.

Si preferís empezar por lo que más se nota al usar Moviola, el orden sería B → C → A → D. Lo que no cambia es que C va
después de B y D al final.

## Lo que necesito que decidas

- El orden: A primero, o B y C primero.
- El tope de memoria del historial (propongo 300 MB) y si se mantiene el tope de 200 pasos.
- Si en la fase D preferís otros nombres para los archivos, o menos archivos.
