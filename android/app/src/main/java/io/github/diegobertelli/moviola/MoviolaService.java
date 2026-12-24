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
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.LocaleList;
import android.os.PowerManager;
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

    // Estar en primer plano no alcanza: con la pantalla apagada el procesador se duerme y la exportación queda frenada. Mientras
    // hay un trabajo en curso (y solo entonces) se le pide al teléfono que no lo duerma.
    private PowerManager.WakeLock despierto;
    private HandlerThread vigia;
    private Handler turnos;
    private final Runnable vigilar = new Runnable() {
        @Override
        public void run() {
            boolean antes = despierto.isHeld();
            if (ocupada()) {
                despierto.acquire(10 * 60 * 1000L);         // se renueva en cada vuelta; el plazo es por si algo se cuelga
                if (!antes) Log.i(TAG, "trabajo en curso: el teléfono no se duerme");
            } else if (antes) {
                despierto.release();
                Log.i(TAG, "trabajo terminado: el teléfono puede dormir");
            }
            turnos.postDelayed(this, 2000);
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        despierto = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "Moviola:trabajo");
        despierto.setReferenceCounted(false);
        vigia = new HandlerThread("moviola-vigia");
        vigia.start();
        turnos = new Handler(vigia.getLooper());
        turnos.post(vigilar);
    }

    @Override
    public int onStartCommand(Intent intencion, int banderas, int id) {
        Log.i(TAG, "servicio iniciado");
        Abrir.app = getApplicationContext();                          // para «Ver»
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
            Programa.recursos(this);
            Log.i(TAG, "programa en " + programa);
            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            Log.i(TAG, "Python arrancó");
            Python py = Python.getInstance();
            PyObject b = py.getBuiltins();

            PyObject programas = b.callAttr("dict");
            String libs = getApplicationInfo().nativeLibraryDir;
            programas.callAttr("__setitem__", "ffmpeg", libs + "/libffmpeg.so");
            programas.callAttr("__setitem__", "ffprobe", libs + "/libffprobe.so");
            File whisper = new File(libs, "libwhisper-cli.so");           // el que transcribe (si este APK lo trae)
            if (whisper.isFile()) programas.callAttr("__setitem__", "whisper-cli", whisper.getPath());
            File qjs = new File(libs, "libqjs.so");                       // QuickJS, para bajar de YouTube (si este APK lo trae)
            if (qjs.isFile()) programas.callAttr("__setitem__", "qjs", qjs.getPath());
            File deepFilter = new File(libs, "libdeep-filter.so");         // el que limpia la voz (si este APK lo trae: android/ia/)
            if (deepFilter.isFile()) programas.callAttr("__setitem__", "deep-filter", deepFilter.getPath());

            // las carpetas del teléfono donde se puede abrir y guardar, con los nombres en castellano (la página los traduce)
            // El tercer dato dice qué se puede CREAR en cada una. Desde Android 11 (API 30) el sistema solo deja crear videos en
            // Movies, audio en Music y fotos o videos en DCIM y Pictures; cualquier otra cosa (un proyecto .moviola), solo en
            // Download y Documents. Con eso el selector de la página no ofrece guardar donde el teléfono lo va a rechazar.
            boolean porClase = Build.VERSION.SDK_INT >= 30;
            PyObject carpetas = b.callAttr("list");
            agregar(carpetas, "Cámara", new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DCIM), "Camera"), porClase ? "video imagen" : "todo");
            agregar(carpetas, "Videos", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES), porClase ? "video" : "todo");
            agregar(carpetas, "Descargas", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "todo");
            agregar(carpetas, "Música", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MUSIC), porClase ? "audio" : "todo");
            agregar(carpetas, "Imágenes", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES), porClase ? "video imagen" : "todo");
            agregar(carpetas, "Documentos", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOCUMENTS), "todo");
            // Lo que sigue es solo para ABRIR («ninguna» = ahí no se guarda nada): lo que mandó otra app, y el resto de la memoria
            // del teléfono (capturas de pantalla, otras cámaras, lo de WhatsApp…) y la tarjeta SD. Van al final: al guardar, cada
            // carpeta se juzga por la primera de esta lista que la contiene, y las de arriba dicen qué acepta cada una.
            agregar(carpetas, "Recibidos", Recibir.recibidos(this), "ninguna");
            File almacen = Environment.getExternalStorageDirectory();
            agregarSiEsta(carpetas, "WhatsApp", new File(almacen, "Android/media/com.whatsapp/WhatsApp/Media"));
            agregarSiEsta(carpetas, "Memoria del teléfono", almacen);
            for (File propia : getExternalFilesDirs(null)) {         // cada memoria tiene una carpeta de la app: de ahí sale dónde está la tarjeta
                String ruta = propia == null ? "" : propia.getPath();
                int corte = ruta.indexOf("/Android/data/");
                if (corte > 0 && !ruta.startsWith(almacen.getPath() + "/")) agregarSiEsta(carpetas, "Tarjeta SD", new File(ruta.substring(0, corte)));
            }

            String direccion = py.getModule("arranque").callAttr("iniciar", getFilesDir().getPath(), getCacheDir().getPath(),
                    programas, carpetas, programa.getPath(), LocaleList.getDefault().toLanguageTags()).toString();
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

    /** Una carpeta donde solo se abre, si existe (no se crea). */
    private static void agregarSiEsta(PyObject lista, String nombre, File carpeta) {
        if (!carpeta.isDirectory()) return;
        PyObject par = Python.getInstance().getBuiltins().callAttr("list");
        par.callAttr("append", nombre);
        par.callAttr("append", carpeta.getPath());
        par.callAttr("append", "ninguna");
        lista.callAttr("append", par);
    }

    private static void agregar(PyObject lista, String nombre, File carpeta, String clases) {
        carpeta.mkdirs();                        // en un teléfono recién estrenado puede faltar alguna (Documents, DCIM/Camera)
        PyObject par = Python.getInstance().getBuiltins().callAttr("list");
        par.callAttr("append", nombre);
        par.callAttr("append", carpeta.getPath());
        par.callAttr("append", clases);
        lista.callAttr("append", par);
    }

    @Override
    public void onDestroy() {
        turnos.removeCallbacksAndMessages(null);
        vigia.quit();
        if (despierto.isHeld()) despierto.release();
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
