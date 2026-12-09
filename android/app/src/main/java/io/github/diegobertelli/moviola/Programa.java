// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.content.Context;
import android.content.res.AssetManager;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** El programa (app.py, api/, motor/ y web/) viaja como archivos del APK; el servidor lee web/ del disco, así que se copia a la
 *  carpeta de la app la primera vez y cada vez que cambia la versión instalada. */
final class Programa {
    private Programa() { }

    static File preparar(Context c) throws Exception {
        File destino = new File(c.getFilesDir(), "programa");
        File marca = new File(c.getFilesDir(), "programa.version");
        long instalado = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).lastUpdateTime;
        String actual = BuildConfig.VERSION_NAME + "/" + instalado;
        if (marca.isFile() && new File(destino, "app.py").isFile()
                && actual.equals(new String(Files.readAllBytes(marca.toPath()), StandardCharsets.UTF_8))) {
            return destino;
        }
        borrar(destino);
        copiar(c.getAssets(), "programa", destino);
        Files.write(marca.toPath(), actual.getBytes(StandardCharsets.UTF_8));
        return destino;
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
