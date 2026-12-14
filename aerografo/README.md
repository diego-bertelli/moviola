# Aerografo (nombre provisorio)

Editor de fotos e imágenes que corre en tu computadora, hermano de [Moviola](https://github.com/diego-bertelli/moviola). Sin cuenta, sin internet, sin
subir nada. El original nunca se modifica: el resultado se guarda siempre como un archivo nuevo (`-v1`, `-v2`…), en **JPG o PNG**
(nunca WebP).

## Qué hace hoy (0.10.5)
- Abrir (botón o arrastrando): JPG, PNG, TIFF, BMP, GIF y WebP (se convierte al guardar). Aplica el giro del EXIF.
- **Luz:** exposición, contraste, luces, sombras. **Color:** temperatura, tinte, saturación, vibración, blanco y negro.
  **Detalle:** nitidez y viñeta. Histograma en vivo. Doble clic en un control lo vuelve a cero.
- **Recortar:** marco con proporciones (1:1, 4:5, 3:2, 16:9, 9:16, 2:3, original), girar 90°, espejos y enderezar (±45°,
  sin esquinas vacías).
- **Fondo:** quita el fondo con IA local, a elección: personas (RobustVideoMatting, el modelo que instala Moviola) o un objeto,
  animal o lo principal de la foto (U²-Net, 176 MB, verificado por SHA-256). Deja transparente, un color liso o la misma foto desenfocada; con borde y suavizado ajustables.
- **Borrar objetos:** se pinta lo que sobra y LaMa (IA local, 208 MB, verificado por SHA-256) rellena lo que había detrás. Solo
  cambia lo pintado; el resto de la foto queda píxel por píxel igual. Se deshace como cualquier otro paso.
- **Mejorar resolución:** al exportar se puede agrandar ×2 o ×4 con Real-ESRGAN (el que instala Moviola), en la placa de video.
- **Formatos:** abre JPG, PNG, TIFF, HEIC (iPhone) y RAW de cámara (opcional: pillow-heif y rawpy).
- **Instalador:** viaja dentro del de Moviola (`python construir_instalador.py` en la carpeta de arriba): un acceso «Aerografo» en el Menú Inicio y los modelos U²-Net y LaMa como componentes opcionales.
- **Presets y lotes:** guardá tus ajustes con un nombre y aplicalos a toda una carpeta de fotos.
- **Capas:** texto, figuras (rectángulo, elipse) e imágenes (logos, otras fotos) encima de la foto; se mueven, giran y editan cuando quieras.
- Deshacer/rehacer (200 pasos), «Ver original» (mantener apretado o tecla B), restablecer.
- Exportar con calidad, tamaño máximo y carpeta; conserva el perfil de color; los datos de la cámara (incluida la ubicación)
  solo salen si se pide.

## Cómo está armado (igual que Moviola)
- `fotos/imagen.py`: geometría y ajustes, no destructivos. La vista previa y la exportación usan la MISMA función; la
  exportación trabaja por franjas de filas para no gastar memoria con fotos grandes.
- `fotos/proyecto.py`: foto + estado + historial + exportar sin pisar nada.
- `servidor.py`: servidor local en 127.0.0.1 con token en la ruta, validación de Host/Origin y CSP. `app.py` abre la ventana
  (pywebview) o el navegador (`--navegador`).
- `web/`: la interfaz. Se mira con `python servir_dev.py` (puerto 8793, token `dev`).

## Pruebas
```
python -X utf8 -I pruebas/prueba_motor.py
python -X utf8 -I pruebas/prueba_servidor.py
python -X utf8 -I pruebas/prueba_fondo.py
python -X utf8 -I pruebas/prueba_borrar.py
python -X utf8 -I pruebas/prueba_ampliar.py
python -X utf8 -I pruebas/prueba_capas.py
python -X utf8 -I pruebas/prueba_formatos.py
python -X utf8 -I pruebas/prueba_lote.py
python -X utf8 -I pruebas/prueba_seleccion.py
python -X utf8 -I pruebas/prueba_revision.py
```

## Lo que sigue (ver la lista de módulos libres con sus licencias verificadas)
Capas y texto · mejorar resolución
(Real-ESRGAN, BSD-3) · seleccionar tocando (SAM 2.1, Apache-2.0, el mismo que usa Moviola) · RAW (rawpy, MIT) y HEIC (pillow-heif, BSD-3) ·
lotes y presets · instalador, idiomas y web.
Descartado: CodeFormer (licencia S-Lab, no comercial) y GFPGAN (licencia sin clasificar).

## Licencia
GPL-3.0-or-later, como Moviola.
