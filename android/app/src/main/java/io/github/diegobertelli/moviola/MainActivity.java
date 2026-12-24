// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** La ventana de Moviola en el teléfono: un WebView que carga la página que sirve el programa (en 127.0.0.1). */
public class MainActivity extends Activity {
    private static final int PERMISOS = 1;
    private static final int PEDIDO_SUBIR = 7302;
    static volatile MainActivity actual;             // la ventana abierta: Recibir.buscar() le pide el selector de Android
    private ValueCallback<Uri[]> subida;             // un <input type="file"> de la página esperando su archivo
    private String porAbrir;                         // lo que llegó de otra app, hasta que la página pueda abrirlo
    private int intentosDeAbrir;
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
        // Los <input type="file"> de la página (en el modo Fotos, sumar una imagen como capa o como fondo): sin esto el WebView no
        // hace nada al tocarlos. Se abre el selector de Android y la página recibe el archivo, como en un navegador.
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> respuesta, FileChooserParams pedido) {
                if (subida != null) subida.onReceiveValue(null);
                subida = respuesta;
                try {
                    startActivityForResult(pedido.createIntent(), PEDIDO_SUBIR);
                } catch (ActivityNotFoundException | SecurityException e) {
                    subida = null;
                    return false;
                }
                return true;
            }
        });
        actual = this;
        pedirPermisos();
        recibir(getIntent());
    }

    /** Con la app ya abierta, «Compartir» o «Abrir con» desde otra app llegan acá (la ventana es una sola: singleTask). */
    @Override
    protected void onNewIntent(Intent pedido) {
        super.onNewIntent(pedido);
        setIntent(pedido);
        recibir(pedido);
    }

    /** Un video, un audio o una foto que manda otra app: se averigua su ruta (o se copia) y la página lo abre como si se
     *  hubiera elegido con «Abrir…», preguntando antes por los cambios sin guardar. */
    @SuppressWarnings("deprecation")
    private void recibir(Intent pedido) {
        if (pedido == null) return;
        String accion = pedido.getAction();
        Uri uri = Intent.ACTION_VIEW.equals(accion) ? pedido.getData()
                : Intent.ACTION_SEND.equals(accion) ? (Uri) pedido.getParcelableExtra(Intent.EXTRA_STREAM) : null;
        if (uri == null) return;
        Context c = getApplicationContext();
        new Thread(() -> {
            String ruta = Recibir.rutaDe(c, uri);
            manejador.post(() -> {
                if (isDestroyed()) return;
                if (ruta == null) {
                    boolean es = Locale.getDefault().getLanguage().equals("es");
                    Toast.makeText(this, es ? "Moviola no pudo abrir ese archivo." : "Moviola couldn't open that file.", Toast.LENGTH_LONG).show();
                    return;
                }
                porAbrir = ruta;
                intentosDeAbrir = 0;
                abrirLoRecibido();
            });
        }, "recibir").start();
    }

    /** Le pasa a la página lo que llegó, cuando la página ya cargó (recién abierta la app puede tardar unos segundos). */
    private void abrirLoRecibido() {
        if (porAbrir == null || isDestroyed()) return;
        if (!cargada || MoviolaService.url == null) { reintentarAbrir(); return; }
        web.evaluateJavascript("typeof window.abrirDesdePython === 'function'", lista -> {
            String ruta = porAbrir;
            if (ruta == null) return;
            if (!"true".equals(lista)) { reintentarAbrir(); return; }
            porAbrir = null;
            web.evaluateJavascript("window.abrirDesdePython(" + org.json.JSONObject.quote(ruta) + ")", null);
        });
    }

    private void reintentarAbrir() {
        if (++intentosDeAbrir > 240) { porAbrir = null; return; }           // dos minutos: algo anda mal, no se insiste
        manejador.postDelayed(this::abrirLoRecibido, 500);
    }

    /** Abre el selector de Android para «Buscar en otra app…» (Recibir.buscar). La respuesta llega a onActivityResult. */
    @SuppressWarnings("deprecation")
    void pedirDocumento(boolean varios) {
        try {
            startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                    .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, varios), Recibir.PEDIDO_DOCUMENTO);
        } catch (ActivityNotFoundException | SecurityException e) {
            Recibir.avisarAPython("");
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    protected void onActivityResult(int codigo, int resultado, Intent datos) {
        super.onActivityResult(codigo, resultado, datos);
        if (codigo == PEDIDO_SUBIR) {
            ValueCallback<Uri[]> respuesta = subida;
            subida = null;
            if (respuesta != null) respuesta.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultado, datos));
        } else if (codigo == Recibir.PEDIDO_DOCUMENTO) {
            List<Uri> elegidos = new ArrayList<>();
            if (resultado == RESULT_OK && datos != null) {
                ClipData varios = datos.getClipData();               // con varios marcados vienen acá; con uno, en getData()
                if (varios != null) for (int i = 0; i < varios.getItemCount(); i++) elegidos.add(varios.getItemAt(i).getUri());
                else if (datos.getData() != null) elegidos.add(datos.getData());
            }
            Context c = getApplicationContext();
            // copiar puede tardar: fuera del hilo de la pantalla. Python espera la respuesta (también si no se eligió nada).
            new Thread(() -> {
                String[] rutas = new String[elegidos.size()];
                for (int i = 0; i < rutas.length; i++) {
                    String ruta = Recibir.rutaDe(c, elegidos.get(i));
                    rutas[i] = ruta == null ? "" : ruta;
                }
                if (rutas.length == 0) Recibir.avisarAPython(""); else Recibir.avisarAPython(rutas);
            }, "traer").start();
        }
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
        if (actual == this) actual = null;
        if (subida != null) { subida.onReceiveValue(null); subida = null; }
        if (isFinishing()) {
            Context c = getApplicationContext();
            new Thread(() -> { if (!MoviolaService.ocupada()) c.stopService(new Intent(c, MoviolaService.class)); }).start();
        }
        web.destroy();
        super.onDestroy();
    }
}
