// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.graphics.Bitmap;
import android.graphics.ColorSpace;
import android.graphics.ImageDecoder;
import android.os.Build;
import android.util.Log;

import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;

/** Las fotos que el Python de la app no sabe abrir (HEIC/HEIF de iPhone y de muchos Android, y RAW: DNG y los que el teléfono
 *  entienda), decodificadas por el teléfono y pasadas a PNG para que el modo Fotos las abra. La pide Python:
 *  aerografo/fotos/formatos.py. Desde Android 9 (ImageDecoder); antes, o si algo falla, devuelve false y Python da el error.
 *  Nunca tira una excepción. */
public final class Fotos {
    private Fotos() { }

    /** Decodifica `origen` y la escribe como PNG en `destino` (los dos, rutas de archivos de la app). El teléfono ya la entrega
     *  derecha (aplica el giro que diga el archivo) y se pide en sRGB, que es lo que espera el resto del programa. */
    public static boolean aPng(String origen, String destino) {
        if (Build.VERSION.SDK_INT < 28 || origen == null || destino == null) return false;
        Bitmap imagen = null;
        File salida = new File(destino);
        try {
            File archivo = new File(origen);
            if (!archivo.isFile()) return false;
            imagen = ImageDecoder.decodeBitmap(ImageDecoder.createSource(archivo), (decodificador, datos, fuente) -> {
                decodificador.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);     // en memoria común: de una «de placa» no se leen los píxeles
                decodificador.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB));
            });
            if (imagen == null || imagen.getWidth() < 1 || imagen.getHeight() < 1) return false;
            try (OutputStream s = new BufferedOutputStream(new FileOutputStream(salida), 1 << 16)) {
                if (!imagen.compress(Bitmap.CompressFormat.PNG, 100, s)) {       // PNG: sin pérdida (el número no se usa)
                    salida.delete();
                    return false;
                }
            }
            return salida.length() > 0;
        } catch (Throwable e) {                      // también la falta de memoria con una foto enorme
            Log.w("Moviola", "no pude decodificar la foto: " + e);
            salida.delete();
            return false;
        } finally {
            if (imagen != null) imagen.recycle();
        }
    }
}
