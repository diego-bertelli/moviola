// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.content.Context;
import android.content.res.AssetManager;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/** El programa (app.py, api/, motor/ y web/) viaja como archivos del APK; el servidor lee web/ del disco, así que se copia a la
 *  carpeta de la app la primera vez y cada vez que cambia la versión instalada. */
final class Programa {
    private Programa() { }

    static File preparar(Context c) throws Exception {
        File destino = new File(c.getFilesDir(), "programa");
        File marca = new File(c.getFilesDir(), "programa.version");
        long instalado = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).lastUpdateTime;
        String actual = BuildConfig.VERSION_NAME + "/" + instalado;
        if (marca.isFile() && new File(destino, "app.py").isFile() && actual.equals(leer(marca))) {
            return destino;
        }
        marca.delete();                 // si la copia se corta por la mitad, la próxima vez se hace entera de nuevo
        borrar(destino);
        copiar(c.getAssets(), "programa", destino);
        try (OutputStream out = new FileOutputStream(marca)) { out.write(actual.getBytes(StandardCharsets.UTF_8)); }
        return destino;
    }

    /** Las letras libres y el modelo de whisper viajan como archivos del APK y se copian donde Moviola los busca: las letras en
     *  $XDG_DATA_HOME/fonts (motor/letras.py) y el modelo en programas/whisper-modelos (motor/subtitulos.py), igual que en Linux.
     *  Se copian la primera vez y cada vez que cambia la versión instalada. */
    static void recursos(Context c) throws IOException, android.content.pm.PackageManager.NameNotFoundException {
        File marca = new File(c.getFilesDir(), "recursos.version");
        long instalado = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).lastUpdateTime;
        String actual = BuildConfig.VERSION_NAME + "/" + instalado;
        File letras = new File(c.getFilesDir(), "datos/fonts");
        File modelos = new File(c.getFilesDir(), "datos/moviola/programas/whisper-modelos");
        if (marca.isFile() && actual.equals(leer(marca))) return;
        marca.delete();                 // si la copia se corta por la mitad, la próxima vez se hace entera de nuevo
        String[] haySiNo = c.getAssets().list("letras");
        if (haySiNo != null && haySiNo.length > 0) { borrar(letras); copiar(c.getAssets(), "letras", letras); }
        haySiNo = c.getAssets().list("modelos");
        if (haySiNo != null && haySiNo.length > 0) { borrar(modelos); copiar(c.getAssets(), "modelos", modelos); }
        try (OutputStream out = new FileOutputStream(marca)) { out.write(actual.getBytes(StandardCharsets.UTF_8)); }
    }

    // Sin java.nio.file.Files: esa clase recién existe desde Android 8 (API 26) y la app declara que anda desde Android 7 (API 24).
    private static String leer(File f) throws IOException {
        try (InputStream in = new FileInputStream(f)) {
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] t = new byte[4096];
            int n;
            while ((n = in.read(t)) > 0) b.write(t, 0, n);
            return new String(b.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    private static void copiar(AssetManager am, String origen, File destino) throws IOException {
        String[] hijos = am.list(origen);
        if (hijos != null && hijos.length > 0) {
            if (!destino.isDirectory() && !destino.mkdirs()) throw new IOException("no pude crear " + destino);
            for (String h : hijos) copiar(am, origen + "/" + h, new File(destino, h));
            return;
        }
        try (InputStream in = am.open(origen); OutputStream out = new FileOutputStream(destino)) {
            byte[] b = new byte[64 * 1024];
            int n;
            while ((n = in.read(b)) > 0) out.write(b, 0, n);
        }
    }

    private static void borrar(File f) {
        File[] hijos = f.listFiles();
        if (hijos != null) for (File h : hijos) borrar(h);
        f.delete();
    }
}
