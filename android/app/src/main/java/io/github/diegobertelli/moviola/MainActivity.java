// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** La ventana de Moviola en el teléfono: un WebView que carga la página que sirve el programa (en 127.0.0.1). */
public class MainActivity extends Activity {
    private static final int PERMISOS = 1;
    private WebView web;
    private final Handler manejador = new Handler(Looper.getMainLooper());
    private boolean cargada;
    private boolean iniciado;

    @Override
    protected void onCreate(Bundle guardado) {
        super.onCreate(guardado);
        web = new WebView(this);
        setContentView(web);
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest p) {
                Uri u = p.getUrl();
                if ("127.0.0.1".equals(u.getHost())) return false;          // la propia Moviola
                try {                                                        // un enlace de afuera se abre en el navegador, nunca acá
                    if ("https".equals(u.getScheme()) || "http".equals(u.getScheme())) startActivity(new Intent(Intent.ACTION_VIEW, u));
                } catch (Exception ignorada) { }
                return true;
            }
        });
        pedirPermisos();
    }

    /** Los permisos para abrir los videos, la música y las fotos, y el del aviso del servicio. Si se niegan, igual arranca: solo
     *  que el selector no va a ver nada. */
    private void pedirPermisos() {
        List<String> faltan = new ArrayList<>();
        if (Build.VERSION.SDK_INT >= 33) {
            faltan.add(Manifest.permission.READ_MEDIA_VIDEO);
            faltan.add(Manifest.permission.READ_MEDIA_AUDIO);
            faltan.add(Manifest.permission.READ_MEDIA_IMAGES);
            faltan.add(Manifest.permission.POST_NOTIFICATIONS);
        } else if (Build.VERSION.SDK_INT >= 23) {
            faltan.add(Manifest.permission.READ_EXTERNAL_STORAGE);
            if (Build.VERSION.SDK_INT <= 29) faltan.add(Manifest.permission.WRITE_EXTERNAL_STORAGE);
        }
        faltan.removeIf(p -> checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED);
        arrancar();                                   // el programa no espera los permisos: solo hacen falta para mirar las carpetas
        if (faltan.isEmpty()) return;
        String[] pedir = faltan.toArray(new String[0]);
        // antes de que Android pregunte se explica qué hay que contestar: con acceso a «solo algunas», las carpetas se ven vacías
        if (faltan.size() == 1 && faltan.contains(Manifest.permission.POST_NOTIFICATIONS)) requestPermissions(pedir, PERMISOS);
        else explicarPermisos(pedir);
    }

    private void explicarPermisos(String[] pedir) {
        if (isFinishing() || isDestroyed()) return;
        boolean es = Locale.getDefault().getLanguage().equals("es");
        new AlertDialog.Builder(this)
                .setTitle(es ? "Antes de empezar" : "Before you start")
                .setMessage(es
                        ? "Para abrir y editar tus archivos, Moviola necesita acceso a todas tus fotos, videos, música y audio.\n\nAhora Android te va a preguntar: elegí «Permitir» o «Permitir todo», no «Solo algunas». Si no, las carpetas se ven vacías.\n\nSe puede cambiar después en Ajustes → Aplicaciones → Moviola → Permisos."
                        : "To open and edit your files, Moviola needs access to all your photos, videos, music and audio.\n\nAndroid will ask you now: choose \"Allow\" or \"Allow all\", not \"Only selected\". Otherwise folders look empty.\n\nYou can change it later in Settings → Apps → Moviola → Permissions.")
                .setCancelable(false)
                .setPositiveButton(es ? "Continuar" : "Continue", (d, w) -> requestPermissions(pedir, PERMISOS))
                .show();
    }

    /** Si negaron el permiso de medios, Android deja ver las carpetas pero esconde los videos, el audio y las fotos: el selector
     *  mostraría «carpetas sin archivos» y no se entendería por qué. Se explica, y se ofrece ir a Ajustes (si ya lo negaron dos
     *  veces, Android no vuelve a mostrar el cuadro: solo se puede cambiar desde ahí). */
    @Override
    public void onRequestPermissionsResult(int codigo, String[] permisos, int[] resultados) {
        if (codigo != PERMISOS) return;
        for (int i = 0; i < permisos.length; i++) {
            boolean deMedios = permisos[i].startsWith("android.permission.READ_MEDIA_") || permisos[i].equals(Manifest.permission.READ_EXTERNAL_STORAGE);
            if (deMedios && i < resultados.length && resultados[i] != PackageManager.PERMISSION_GRANTED) {
                avisarPermiso();
                return;
            }
        }
    }

    private void avisarPermiso() {
        if (isFinishing() || isDestroyed()) return;
        boolean es = Locale.getDefault().getLanguage().equals("es");
        new AlertDialog.Builder(this)
                .setTitle(es ? "Moviola no puede ver tus archivos" : "Moviola can't see your files")
                .setMessage(es
                        ? "Sin el permiso de fotos y videos, y de música y audio, el selector muestra las carpetas pero no los archivos. En Ajustes, tocá Permisos y elegí «Permitir todo» (no «Solo algunas fotos»)."
                        : "Without the photos and videos and music and audio permissions, the picker shows folders but no files. In Settings, tap Permissions and choose \"Allow all\" (not \"Only selected photos\").")
                .setPositiveButton(es ? "Abrir ajustes" : "Open settings", (d, w) -> startActivity(
                        new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()))))
                .setNegativeButton(es ? "Ahora no" : "Not now", null)
                .show();
    }

    private void arrancar() {
        if (iniciado) return;
        iniciado = true;
        Intent servicio = new Intent(this, MoviolaService.class);
        if (Build.VERSION.SDK_INT >= 26) startForegroundService(servicio);
        else startService(servicio);
        esperarPagina();
    }

    private void esperarPagina() {
        if (cargada || isDestroyed()) return;
        String u = MoviolaService.url, e = MoviolaService.error;
        if (u != null) {
            cargada = true;
            web.loadUrl(u);
        } else if (e != null) {
            cargada = true;
            web.loadData("<body style='background:#0f0e17;color:#fff;font-family:sans-serif;padding:24px'><h2>Moviola no pudo arrancar</h2><pre>"
                    + android.text.TextUtils.htmlEncode(e) + "</pre>", "text/html", "UTF-8");
        } else {
            manejador.postDelayed(this::esperarPagina, 200);
        }
    }

    /** «Atrás» hace en el diálogo abierto de la página lo mismo que Esc en la PC: le avisa con el evento «cancel» y lo cierra
     *  solo si el diálogo no se opone. Cerrarlo de prepo (d.close()) deja esperando para siempre al «¿Guardar los cambios?» y al
     *  selector de archivos, y cierra «Exportar» en medio de una exportación. Si no hay ninguno, manda la app al fondo. */
    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (!cargada) { moveTaskToBack(true); return; }
        // en el modo Fotos el diálogo puede estar adentro de su marco (las de la página de arriba, como el selector, van primero)
        web.evaluateJavascript("(function(){var d=[].slice.call(document.querySelectorAll('dialog[open]')).pop(),f=document.getElementById('modo-fotos');"
                + "if(!d&&f&&!f.hidden&&f.contentDocument)d=[].slice.call(f.contentDocument.querySelectorAll('dialog[open]')).pop();"
                + "if(!d)return false;if(d.dispatchEvent(new Event('cancel',{cancelable:true})))d.close();return true;})()", r -> {
            if (!"true".equals(r)) moveTaskToBack(true);
        });
    }

    @Override
    protected void onDestroy() {
        manejador.removeCallbacksAndMessages(null);
        if (isFinishing()) {
            Context c = getApplicationContext();
            new Thread(() -> { if (!MoviolaService.ocupada()) c.stopService(new Intent(c, MoviolaService.class)); }).start();
        }
        web.destroy();
        super.onDestroy();
    }
}
