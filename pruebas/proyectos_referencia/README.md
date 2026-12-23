# Proyectos de referencia

Proyectos `.moviola` guardados con el formato de hoy (`version: 1`). La prueba `pruebas/prueba_proyectos_referencia.py` los abre,
los guarda, los vuelve a abrir y los exporta, y compara lo exportado con `huellas.json` (qué cuadro de la fuente sale en cada cuadro).

- No traen medios: la prueba hace de nuevo el video (con el número de cada cuadro dibujado) y la música en una carpeta temporal.
- No traen rutas de ninguna computadora: los archivos se buscan como `medios/...`, junto al proyecto.
- `generar.py` los arma. **Se corre a mano, cuando se suma un proyecto.** Si la prueba falla, no se vuelve a correr para que pase:
  se arregla el programa para que siga abriendo el proyecto viejo, o se escribe cómo se migra.
- `musica.moviola` y `subtitulos.moviola` se sumaron el 23/12/2026, guardados con la 1.7, antes de empezar las pistas de video de
  arriba: el primero tiene sonido en tres pistas (música que baja cuando habla el video, otro audio, un tramo mudo, un efecto); el
  segundo, lo que el proyecto guarda además de los clips (frases con sus palabras, el estilo, un objeto seguido y el ritmo).
- `generar.py` no pisa lo guardado: solo arma los proyectos que faltan.
- `cortes-formato-viejo.moviola` es `cortes` sin los campos que se sumaron después en cada clip, como lo escribía una versión vieja.
  Cuando haya un formato nuevo (por ejemplo el de las curvas), se suman acá los proyectos del formato nuevo y estos siguen igual.
