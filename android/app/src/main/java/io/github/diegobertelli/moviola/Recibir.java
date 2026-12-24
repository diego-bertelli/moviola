// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.content.ContentResolver;
import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.database.Cursor;
import android.net.Uri;
import android.os.Environment;
import android.provider.OpenableColumns;
import android.util.Log;
import android.webkit.MimeTypeMap;

import com.chaquo.python.Python;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Locale;

/** Archivos que llegan de otra app: «Compartir» o «Abrir con» hacia Moviola, y lo que se elige con el selector de Android (el
 *  botón «Buscar en otra app…» del selector de la página, para lo que Moviola no ve por su ruta: la nube, otra app, un proyecto
 *  .moviola traído de la PC).
 *
 *  Android entrega una dirección content://, y FFmpeg necesita una ruta. Si la dirección corresponde a un archivo de la memoria
 *  compartida que Moviola puede leer, se usa esa ruta (sin copiar nada). Si no, el archivo se copia: un proyecto, a
 *  Documentos/Moviola; lo demás, a la carpeta «Recibidos» de la app, que el selector de la página también muestra. */
public final class Recibir {
    static final int PEDIDO_DOCUMENTO = 7301;
    private static final String TAG = "Moviola";
    private static final long MARGEN = 64L * 1024 * 1024;          // espacio que tiene que sobrar después de copiar

    private Recibir() { }

    /** La carpeta de la app donde quedan las copias. La misma que MoviolaService le pasa al selector como «Recibidos». */
    static File recibidos(Context c) {
        File d = c.getExternalFilesDir("Recibidos");
        if (d == null) d = new File(c.getFilesDir(), "Recibidos");
        d.mkdirs();
        return d;
    }

    /** Lo llama Python (api/selector.py: selector_traer) cuando se toca «Buscar en otra app…». Abre el selector de Android; la
     *  respuesta le llega a Python por arranque.traido(). Con «varios» se pueden marcar varios archivos. false si no hay ventana que
     *  pueda abrirlo. */
    public static boolean buscar(boolean varios) {
        MainActivity a = MainActivity.actual;
        if (a == null) return false;
        a.runOnUiThread(() -> a.pedirDocumento(varios));
        return true;
    }

    /** Le cuenta a Python qué se eligió: una ruta por archivo ("" = nada, o ese no se pudo). Nunca falla. */
    static void avisarAPython(String... rutas) {
        try {
            Python.getInstance().getModule("arranque").callAttr("traido", (Object[]) rutas);
        } catch (Throwable e) {
            Log.w(TAG, "no pude avisar lo recibido: " + e);
        }
    }

    /** La ruta, que FFmpeg puede abrir, de lo que hay en esa dirección; o null. Puede copiar un archivo grande: NO llamar desde
     *  el hilo de la pantalla. */
    static String rutaDe(Context c, Uri uri) {
        if (uri == null) return null;
        try {
            String esquema = uri.getScheme();
            String directa = "file".equals(esquema) ? uri.getPath() : "content".equals(esquema) ? columnaDeDatos(c, uri) : null;
            String util = enLaMemoriaCompartida(directa);
            if (util != null) return util;
            return "content".equals(esquema) ? copiar(c, uri) : null;
        } catch (Throwable e) {
            Log.w(TAG, "no pude recibir " + uri + ": " + e);
            return null;
        }
    }

    /** La ruta, si es un archivo de la memoria compartida que la app puede leer; si no, null. Lo privado de las apps
     *  (Android/data, Android/obb) y lo que no está bajo /storage no se acepta: una dirección file:// de otra app no tiene que
     *  poder hacerle abrir a Moviola sus propios archivos. */
    private static String enLaMemoriaCompartida(String ruta) throws java.io.IOException {
        if (ruta == null || ruta.isEmpty()) return null;
        File f = new File(ruta).getCanonicalFile();
        String s = f.getPath();
        String base = Environment.getExternalStorageDirectory().getCanonicalPath();
        boolean adentro = s.startsWith(base + "/") || (s.startsWith("/storage/") && !s.startsWith("/storage/emulated/"));
        if (!adentro || s.contains("/Android/data/") || s.contains("/Android/obb/")) return null;
        return f.isFile() && f.canRead() ? s : null;
    }

    private static String columnaDeDatos(Context c, Uri uri) {
        try (Cursor cur = c.getContentResolver().query(uri, new String[]{"_data"}, null, null, null)) {
            if (cur != null && cur.moveToFirst() && cur.getColumnCount() > 0 && !cur.isNull(0)) return cur.getString(0);
        } catch (RuntimeException e) {
            // no todas las apps tienen esa columna (y algunas tiran una excepción al pedirla): se copia
        }
        return null;
    }

    private static String nombreDe(Context c, Uri uri) {
        String nombre = null;
        try (Cursor cur = c.getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cur != null && cur.moveToFirst() && !cur.isNull(0)) nombre = cur.getString(0);
        } catch (RuntimeException e) {
            // sin nombre: se usa el final de la dirección
        }
        if (nombre == null || nombre.trim().isEmpty()) nombre = uri.getLastPathSegment();
        if (nombre == null) nombre = "";
        nombre = nombre.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1f]", "_").trim();
        while (nombre.startsWith(".")) nombre = nombre.substring(1);
        if (nombre.length() > 120) nombre = nombre.substring(nombre.length() - 120);
        if (nombre.isEmpty()) nombre = "recibido";
        // sin extensión Moviola no sabe qué es: se le pone la del tipo que declara la otra app
        int punto = nombre.lastIndexOf('.');
        if (punto < 1 || nombre.length() - punto > 9) {
            String ext = MimeTypeMap.getSingleton().getExtensionFromMimeType(c.getContentResolver().getType(uri));
            if (ext != null && !ext.isEmpty()) nombre = nombre + "." + ext;
        }
        return nombre;
    }

    private static String copiar(Context c, Uri uri) throws java.io.IOException {
        ContentResolver cr = c.getContentResolver();
        String nombre = nombreDe(c, uri);
        File carpeta = recibidos(c);
        if (nombre.toLowerCase(Locale.ROOT).endsWith(".moviola")) {          // un proyecto: a la vista, y no se pierde al desinstalar
            File docs = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOCUMENTS), "Moviola");
            docs.mkdirs();
            if (docs.isDirectory() && docs.canWrite()) carpeta = docs;
        }
        long largo = -1;
        try (AssetFileDescriptor d = cr.openAssetFileDescriptor(uri, "r")) {
            if (d != null) largo = d.getLength();
        } catch (Exception e) {
            // no dice cuánto pesa: se copia igual
        }
        if (largo > 0 && largo + MARGEN > carpeta.getUsableSpace()) {
            Log.w(TAG, "no hay lugar para copiar " + nombre + " (" + largo + " bytes)");
            return null;
        }
        File destino = new File(carpeta, nombre);
        if (destino.isFile() && largo > 0 && destino.length() == largo) return destino.getPath();      // ya se había traído: no se copia de nuevo
        int punto = nombre.lastIndexOf('.');
        String antes = punto > 0 ? nombre.substring(0, punto) : nombre, despues = punto > 0 ? nombre.substring(punto) : "";
        for (int n = 2; destino.exists() && n < 1000; n++) destino = new File(carpeta, antes + " (" + n + ")" + despues);
        if (destino.exists()) return null;
        boolean entero = false;
        try (InputStream entrada = cr.openInputStream(uri)) {
            if (entrada == null) return null;
            try (OutputStream salida = new FileOutputStream(destino)) {
                byte[] bloque = new byte[1 << 16];
                for (int n; (n = entrada.read(bloque)) > 0; ) salida.write(bloque, 0, n);
            }
            entero = true;
        } finally {
            if (!entero) destino.delete();                           // nada a medias
        }
        return destino.getPath();
    }
}
