// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.webkit.MimeTypeMap;
import android.widget.Toast;

import java.util.Locale;

/** «Ver»: abre un archivo recién bajado o exportado con la app que el teléfono tenga para esa clase (reproductor, galería).
 *  En Android no se puede «mostrar en la carpeta». A la otra app se le pasa la dirección que el propio sistema le da al archivo
 *  (content://), con permiso de lectura solo para eso. La llama Python: motor.abrir_con_el_sistema. */
public final class Abrir {
    static volatile Context app;                     // lo deja puesto MoviolaService al arrancar

    private Abrir() { }

    /** Le cuenta al teléfono que hay un archivo nuevo, para que aparezca enseguida en la galería y en «Archivos». */
    public static void avisar(String ruta) {
        Context c = app;
        if (c != null) MediaScannerConnection.scanFile(c, new String[]{ruta}, null, null);
    }

    public static void ver(String ruta) {
        Context c = app;
        if (c == null) return;
        String ext = ruta.substring(ruta.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
        String conocido = MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
        String tipo = conocido != null ? conocido : "*/*";
        MediaScannerConnection.scanFile(c, new String[]{ruta}, new String[]{tipo}, (p, uri) -> abrir(c, uri, tipo));
    }

    private static void abrir(Context c, Uri uri, String tipo) {
        new Handler(Looper.getMainLooper()).post(() -> {
            try {
                if (uri == null) throw new ActivityNotFoundException();
                c.startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(uri, tipo)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (ActivityNotFoundException | SecurityException e) {
                boolean es = Locale.getDefault().getLanguage().equals("es");
                Toast.makeText(c, es ? "No pude abrirlo: no hay una app para esta clase de archivo."
                        : "Couldn't open it: there is no app for this kind of file.", Toast.LENGTH_LONG).show();
            }
        });
    }
}
