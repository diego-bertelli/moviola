# Grafos de referencia

Lo que el exportador decide para exportar un proyecto de **una sola pista de video**, guardado para que no cambie sin querer
mientras se le agregan las pistas de video de arriba (Moviola 2.0). Y, desde que esas pistas existen, también lo que decide
para diecisiete proyectos con **un video encima de otro**.

- `casos.py` tiene 35 casos de una sola pista. En 28 arma el proyecto con las operaciones del modelo (cortes, velocidad y reversa, todas las
  transiciones, claves, 31 de los 40 efectos de imagen y de sonido, música en otras pistas, dos archivos distintos, video de
  celular, cámara vieja, cuadros por segundo variables, solo audio) y lo exporta de alguna de las maneras (original, vertical,
  horizontal, cuadrado, audio, GIF, nivelado, subtítulos quemados, vista previa). En los otros 7 abre los proyectos guardados
  de `pruebas/proyectos_referencia/`.
- De cada uno saca su **firma**: tamaño, cuadros por segundo, duración, las entradas (qué tramo de qué archivo) y el grafo de
  filtros de FFmpeg, línea por línea. **No corre FFmpeg**: arma el plan (`motor.exportar._Plan`) y lee lo que quedó.
- `grafos.json` tiene las firmas que dio el exportador de la **1.7** (el árbol del traspaso 12), el 23/12/2026. Siete se rehicieron en la
  2.1 a propósito (`casos.REHECHOS`: el motivo de cada una está ahí); las otras 28 siguen siendo aquellas.
- `pruebas/prueba_grafos_referencia.py` las compara con las de hoy. Tarda menos de un segundo. Además guarda la huella
  (SHA-256) de esas 28 firmas: si alguien las vuelve a guardar, la prueba falla aunque coincidan con lo de hoy.
- Los 17 casos `capas-…` (`casos.CON_CAPAS`) tienen video en las pistas de arriba (uno es el proyecto guardado
  `dos-pistas`, abierto como lo abre el programa): a pantalla completa y en recuadro, con
  opacidad, fundidos y claves de lugar, tamaño y opacidad, islas de varios pedazos, lo de arriba después del final de la
  principal, la principal vacía, la pantalla verde con el video de abajo atrás, un clip de arriba al revés, salida vertical,
  a 60 por segundo, GIF, vista previa, solo audio y subtítulos quemados. No existían en la 1.7: su firma se guardó con el
  exportador de la 2.0, **después** de medir en el archivo exportado lo que hace cada mecanismo (`pruebas/prueba_pistas_exportar.py`).
  `capas-voz-ecualizador` es de la 2.2.
  `capas-transiciones` es de la 2.1, medido en `prueba_transiciones_encima`.
  Sirven para que un cambio en ese exportador no pase sin que alguien lo mire.

## Por qué da igual en cualquier sistema

No hay medios de verdad. Los archivos son vacíos, y lo que FFmpeg diría de ellos está escrito a mano en `casos.py` (`MEDIOS`);
mientras dura la prueba, `proxy.sondear` contesta eso, y `capacidades.tiene_filtro` contesta que FFmpeg tiene todos sus filtros. Las cuentas son las mismas en Linux y en Windows. Lo único que depende de
la computadora es la letra de un título o de los subtítulos: en la firma queda como `letra1.LETRA`, y si la computadora no tiene
ninguna letra que sirva, esos dos casos se saltean.

## Qué no cubre

- **Que lo pedido esté bien.** Dice que el exportador pide *lo mismo* que la 1.7, no que el resultado sea correcto. Para eso
  están las pruebas que miden el archivo (`prueba_exportar`, `prueba_composicion`, `prueba_proyectos_referencia` y las demás).
- Lo que se prepara antes con un nombre que depende de la ruta del archivo: los efectos con IA (mejorar la resolución, difuminar
  caras u objetos, quitar el fondo, limpiar o separar la voz) y las animaciones, que necesitan sus cuadros ya dibujados.
- El texto de los subtítulos (`subs.ass`): se mira que el grafo lo use, no lo que dice adentro.
- La línea de comandos de FFmpeg (el codificador, la calidad): eso no está en el plan.

## Si la prueba falla

**No se vuelve a generar `grafos.json` para que pase.** La falla dice qué caso cambió y muestra la primera línea distinta.

1. Si el cambio **no era querido** (se estaba agregando algo para las pistas de arriba y cambió un proyecto que no las usa): es
   el error que esta prueba existe para atajar. Se arregla el programa.
2. Si el cambio **era querido** (un arreglo del exportador que vale para todos los proyectos): se vuelve a guardar **solo ese
   caso**, a propósito, y se dice por qué en el commit:

   ```
   python -I -X utf8 pruebas/grafos_referencia/generar.py --rehacer cortes,transiciones
   ```

   Si es uno de los 35 de una sola pista, además hay que cambiar a propósito la huella que guarda la prueba
   (`HUELLA_DE_LA_1_7`): son dos pasos para que no pase por descuido.
   También se anota en `casos.REHECHOS`, con el motivo.
3. Un caso nuevo se agrega en `casos.py` y se guarda corriendo `generar.py` sin opciones: guarda los que faltan y no toca los
   que están.

Cuando la 2.0 esté publicada, esta carpeta se puede volver a guardar entera con el exportador de ese momento, o retirar.
