// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.graphics.Bitmap;
import android.media.ThumbnailUtils;
import android.os.Build;
import android.util.Base64;
import android.util.Size;

import java.io.ByteArrayOutputStream;
import java.io.File;

/** La miniatura de una foto o de un video, armada por el teléfono (sus decodificadores son más rápidos que el FFmpeg de la app
 *  y abren HEIC y AV1 donde el teléfono los tenga). La pide Python para el selector de archivos: motor/miniaturas.py.
 *  Desde Android 10; antes, o si algo falla, devuelve null y Python la arma con FFmpeg o Pillow. Nunca tira una excepción. */
public final class Miniaturas {
    private Miniaturas() { }

    /** Un JPEG de hasta `lado` píxeles de lado, en base64 (un texto cruza el puente con Python sin ambigüedad), o null. */
    public static String jpeg(String ruta, int lado, boolean esVideo) {
        if (Build.VERSION.SDK_INT < 29 || ruta == null || lado < 16 || lado > 2048) return null;
        Bitmap imagen = null;
        Bitmap chica = null;
        try {
            File archivo = new File(ruta);
            if (!archivo.isFile()) return null;
            Size tamano = new Size(lado, lado);
            imagen = esVideo ? ThumbnailUtils.createVideoThumbnail(archivo, tamano, null)
                             : ThumbnailUtils.createImageThumbnail(archivo, tamano, null);
            if (imagen == null) return null;
            int ancho = imagen.getWidth(), alto = imagen.getHeight();
            if (ancho < 1 || alto < 1) return null;
            int mayor = Math.max(ancho, alto);
            chica = imagen;
            if (mayor > lado) {                      // el teléfono puede devolverla más grande de lo pedido
                chica = Bitmap.createScaledBitmap(imagen, Math.max(1, ancho * lado / mayor), Math.max(1, alto * lado / mayor), true);
            }
            ByteArrayOutputStream salida = new ByteArrayOutputStream(16384);
            if (!chica.compress(Bitmap.CompressFormat.JPEG, 72, salida)) return null;
            return Base64.encodeToString(salida.toByteArray(), Base64.NO_WRAP);
        } catch (Throwable e) {                      // también un OutOfMemoryError: sin miniatura, pero la app sigue
            return null;
        } finally {
            if (chica != null && chica != imagen) chica.recycle();
            if (imagen != null) imagen.recycle();
        }
    }
}
