# Proyectos de referencia

Proyectos `.moviola` guardados con el formato de cada momento (`version: 1`, uno de `version: 4` y dos de `version: 5`). La prueba `pruebas/prueba_proyectos_referencia.py` los abre,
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
- `dos-pistas.moviola` es el primero del **formato 4** (un video encima de otro), guardado el 23/12/2026 con el motor de la 2.0:
  la pista principal en dos clips, un clip en `V2` en un recuadro arriba a la izquierda con un fundido de salida, otro en `V3`
  con claves de opacidad y de lugar, sus dos audios enlazados y una música. Su huella trae además lo que se lee ADENTRO del
  recuadro de `V2` (`recuadro`): qué cuadro del clip de arriba se ve en cada cuadro exportado. Los siete anteriores no cambiaron.
- `en-negro.moviola` es el primero del **formato 5** (tramos en negro en la pista principal), guardado el 25/12/2026 con el motor de
  la 2.1: un clip que pasó a `V2` y dejó negro abajo, un hueco donde no se ve ni se oye nada, otro donde sigue el sonido, y una música
  que baja con la voz de las dos líneas. En su huella, un cuadro negro da el número 0. Los ocho anteriores no cambiaron.
- `entre-pistas.moviola` también es del formato 5, sin huecos: un video de encima, en un recuadro, que entra con un círculo y sale con un
  fundido por negro. Su huella trae lo que se lee adentro del recuadro entre una y otra. Los nueve anteriores no cambiaron.
