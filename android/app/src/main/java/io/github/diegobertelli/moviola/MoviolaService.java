// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Environment;
import android.os.IBinder;
import android.util.Log;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.File;
import java.io.FileWriter;

/** Levanta Moviola (la API y el servidor local, en Python) y la mantiene viva en primer plano, para que Android no la corte con la
 *  pantalla apagada en medio de una exportación. La dirección que tiene que cargar el WebView queda en {@link #url}. */
public class MoviolaService extends Service {
    private static final String TAG = "Moviola";
    private static final String CANAL = "moviola";

    /** La dirección de la página (lleva la llave de la API: no se registra). Nula hasta que el programa arranca. */
    static volatile String url;
    static volatile String error;
    private static boolean arrancando;

    @Override
    public int onStartCommand(Intent intencion, int banderas, int id) {
        Log.i(TAG, "servicio iniciado");
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel(CANAL, "Moviola", NotificationManager.IMPORTANCE_LOW));
        }
        Notification.Builder n = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, CANAL) : new Notification.Builder(this);
        n.setSmallIcon(R.mipmap.ic_launcher).setContentTitle("Moviola").setContentText("Moviola está funcionando").setOngoing(true);
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(1, n.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        } else {
            startForeground(1, n.build());
        }
        synchronized (MoviolaService.class) {
            if (!arrancando && url == null) {
                arrancando = true;
                new Thread(this::arrancar, "moviola-arranque").start();
            }
        }
        return START_NOT_STICKY;
    }

    private void arrancar() {
        try {
            Log.i(TAG, "preparando el programa");
            File programa = Programa.preparar(this);
            Log.i(TAG, "programa en " + programa);
            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            Log.i(TAG, "Python arrancó");
            Python py = Python.getInstance();
            PyObject b = py.getBuiltins();

            PyObject programas = b.callAttr("dict");
            String libs = getApplicationInfo().nativeLibraryDir;
            programas.callAttr("__setitem__", "ffmpeg", libs + "/libffmpeg.so");
            programas.callAttr("__setitem__", "ffprobe", libs + "/libffprobe.so");

            // las carpetas del teléfono donde se puede abrir y guardar, con los nombres en castellano (la página los traduce)
            PyObject carpetas = b.callAttr("list");
            agregar(carpetas, "Cámara", new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DCIM), "Camera"));
            agregar(carpetas, "Videos", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES));
            agregar(carpetas, "Descargas", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS));
            agregar(carpetas, "Música", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MUSIC));
            agregar(carpetas, "Imágenes", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES));
            agregar(carpetas, "Documentos", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOCUMENTS));

            String direccion = py.getModule("arranque").callAttr("iniciar", getFilesDir().getPath(), getCacheDir().getPath(),
                    programas, carpetas, programa.getPath()).toString();
            Log.i(TAG, "arranque.iniciar terminó");
            if (BuildConfig.DEBUG) {
                // Solo en el APK de prueba: la prueba del emulador lee la dirección con «run-as» (en el de verdad no existe)
                try (FileWriter w = new FileWriter(new File(getFilesDir(), "url-debug.txt"))) { w.write(direccion); }
            }
            url = direccion;
        } catch (Throwable t) {
            Log.e(TAG, "no arrancó", t);
            error = t.toString();
        }
    }

    private static void agregar(PyObject lista, String nombre, File carpeta) {
        PyObject par = Python.getInstance().getBuiltins().callAttr("list");
        par.callAttr("append", nombre);
        par.callAttr("append", carpeta.getPath());
        lista.callAttr("append", par);
    }

    @Override
    public void onDestroy() {
        try {
            if (Python.isStarted() && url != null) Python.getInstance().getModule("arranque").callAttr("cerrar");
        } catch (Throwable t) {
            Log.e(TAG, "al cerrar", t);
        }
        synchronized (MoviolaService.class) { url = null; arrancando = false; }
        super.onDestroy();
    }

    /** ¿Hay una exportación u otro trabajo largo en curso? (la app no tiene que cortar el servicio) */
    static boolean ocupada() {
        try {
            return Python.isStarted() && url != null && Python.getInstance().getModule("arranque").callAttr("ocupada").toBoolean();
        } catch (Throwable t) {
            return false;
        }
    }

    @Override
    public IBinder onBind(Intent intencion) { return null; }
}
