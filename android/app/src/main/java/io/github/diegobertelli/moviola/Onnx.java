// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
package io.github.diegobertelli.moviola;

import android.system.Os;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

import ai.onnxruntime.NodeInfo;
import ai.onnxruntime.OnnxJavaType;
import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OnnxValue;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtException;
import ai.onnxruntime.OrtSession;
import ai.onnxruntime.TensorInfo;
import ai.onnxruntime.ValueInfo;

/** ONNX Runtime para el Python de la app. En el teléfono no existe el paquete onnxruntime de Python; existe la biblioteca de Java
 *  (onnxruntime-android). motor/onnx.py la usa por el puente de Chaquopy con los mismos métodos que el paquete de Python, así los
 *  módulos de IA no cambian.
 *
 *  Por el puente cruzan bloques de bytes y no listas: cada arreglo de numpy va como un byte[] con su forma y su tipo, y vuelve
 *  igual. Una sesión se abre una vez y se identifica con un número. Lo que se puede usar al mismo tiempo desde varios hilos
 *  (OrtSession.run lo permite).
 *
 *  Privacidad: ONNX Runtime para Android puede traer telemetría de Microsoft (desde la 1.32, un ContentProvider que arranca solo
 *  con la app y le da salida a internet). Moviola no manda nada a ningún lado: el AndroidManifest saca ese provider, acá se
 *  pone ORT_DISABLE_TELEMETRY antes de cargar la biblioteca (como motor/__init__.py en la PC) y se apaga con setTelemetry(false). */
public final class Onnx {
    private Onnx() { }

    private static final Map<Integer, OrtSession> SESIONES = new ConcurrentHashMap<>();
    private static final AtomicInteger PROXIMA = new AtomicInteger(1);

    private static volatile OrtEnvironment entorno;

    private static OrtEnvironment entorno() {
        OrtEnvironment e = entorno;
        if (e != null) return e;
        synchronized (Onnx.class) {
            if (entorno == null) {
                try {
                    Os.setenv("ORT_DISABLE_TELEMETRY", "1", true);   // la biblioteca la lee al cargarse: va antes del primer uso
                } catch (Exception ex) {
                    Log.w("Moviola", "no pude poner ORT_DISABLE_TELEMETRY: " + ex);
                }
                OrtEnvironment nuevo = OrtEnvironment.getEnvironment();
                try {
                    nuevo.setTelemetry(false);
                } catch (Exception ex) {
                    Log.w("Moviola", "no pude apagar la telemetría de ONNX Runtime: " + ex);
                }
                entorno = nuevo;
            }
            return entorno;
        }
    }

    /** Abre un modelo. optimizacion: 0 ninguna, 1 básica, 2 extendida, 99 todas (como GraphOptimizationLevel de Python).
     *  hilos: 0 = los que elija ONNX Runtime. Devuelve el número de la sesión. */
    public static int abrir(String ruta, int optimizacion, boolean secuencial, int hilos, boolean patronMemoria) throws OrtException {
        try (OrtSession.SessionOptions o = new OrtSession.SessionOptions()) {
            OrtSession.SessionOptions.OptLevel nivel;
            switch (optimizacion) {
                case 0: nivel = OrtSession.SessionOptions.OptLevel.NO_OPT; break;
                case 1: nivel = OrtSession.SessionOptions.OptLevel.BASIC_OPT; break;
                case 2: nivel = OrtSession.SessionOptions.OptLevel.EXTENDED_OPT; break;
                default: nivel = OrtSession.SessionOptions.OptLevel.ALL_OPT;
            }
            o.setOptimizationLevel(nivel);
            o.setExecutionMode(secuencial ? OrtSession.SessionOptions.ExecutionMode.SEQUENTIAL
                                          : OrtSession.SessionOptions.ExecutionMode.PARALLEL);
            if (hilos > 0) o.setIntraOpNumThreads(hilos);
            o.setMemoryPatternOptimization(patronMemoria);
            OrtSession s = entorno().createSession(ruta, o);
            int id = PROXIMA.getAndIncrement();
            SESIONES.put(id, s);
            return id;
        }
    }

    /** {"entradas": [{"nombre", "forma", "tipo"}, …], "salidas": […]}, en el orden del modelo. La forma lleva -1 donde el
     *  modelo no la fija. El tipo, como en numpy: "float32", "int64", "bool", … */
    public static String describir(int id) throws OrtException, JSONException {
        OrtSession s = sesion(id);
        JSONObject r = new JSONObject();
        r.put("entradas", nodos(s.getInputInfo()));
        r.put("salidas", nodos(s.getOutputInfo()));
        return r.toString();
    }

    private static JSONArray nodos(Map<String, NodeInfo> mapa) throws JSONException {
        JSONArray lista = new JSONArray();
        for (NodeInfo n : mapa.values()) {
            JSONObject o = new JSONObject();
            o.put("nombre", n.getName());
            ValueInfo v = n.getInfo();
            JSONArray forma = new JSONArray();
            String tipo = "";
            if (v instanceof TensorInfo) {
                TensorInfo t = (TensorInfo) v;
                for (long d : t.getShape()) forma.put(d);
                tipo = deJava(t.type);
            }
            o.put("forma", forma);
            o.put("tipo", tipo);
            lista.put(o);
        }
        return lista;
    }

    /** Lo que devuelve correr(): un byte[] por salida, con su forma y su tipo. */
    public static final class Resultado {
        public final byte[][] datos;
        public final long[][] formas;
        public final String[] tipos;

        Resultado(int n) {
            datos = new byte[n][];
            formas = new long[n][];
            tipos = new String[n];
        }
    }

    /** Corre el modelo. nombres/datos/formas/tipos: las entradas. pedidas: los nombres de las salidas, en el orden en que se
     *  quieren (vacío = todas, en el orden del modelo). */
    public static Resultado correr(int id, String[] nombres, byte[][] datos, long[][] formas, String[] tipos, String[] pedidas)
            throws OrtException {
        OrtSession s = sesion(id);
        if (nombres.length != datos.length || nombres.length != formas.length || nombres.length != tipos.length) {
            throw new IllegalArgumentException("las listas de entradas no tienen el mismo largo");
        }
        LinkedHashSet<String> salidas = new LinkedHashSet<>();
        if (pedidas == null || pedidas.length == 0) salidas.addAll(s.getOutputNames());
        else for (String p : pedidas) salidas.add(p);

        Map<String, OnnxTensor> entradas = new LinkedHashMap<>();
        try {
            for (int i = 0; i < nombres.length; i++) {
                // un bloque «directo» en el orden de bytes de la máquina: ONNX Runtime lo usa sin copiarlo otra vez
                ByteBuffer b = ByteBuffer.allocateDirect(datos[i].length).order(ByteOrder.nativeOrder());
                b.put(datos[i]);
                b.rewind();
                entradas.put(nombres[i], OnnxTensor.createTensor(entorno(), b, formas[i], aJava(tipos[i])));
            }
            try (OrtSession.Result r = s.run(entradas, salidas)) {
                Resultado res = new Resultado(salidas.size());
                int i = 0;
                for (String nombre : salidas) {
                    OnnxValue v = r.get(nombre).orElseThrow(() -> new IllegalStateException("el modelo no devolvió " + nombre));
                    if (!(v instanceof OnnxTensor)) throw new IllegalStateException(nombre + " no es un tensor");
                    OnnxTensor t = (OnnxTensor) v;
                    ByteBuffer copia = t.getByteBuffer();
                    byte[] bytes = new byte[copia.remaining()];
                    copia.get(bytes);
                    res.datos[i] = bytes;
                    res.formas[i] = t.getInfo().getShape();
                    res.tipos[i] = deJava(t.getInfo().type);
                    i++;
                }
                return res;
            }
        } finally {
            for (OnnxTensor t : entradas.values()) t.close();
        }
    }

    /** Cierra la sesión (libera la memoria del modelo). Si ya estaba cerrada, no hace nada. */
    public static void cerrar(int id) {
        OrtSession s = SESIONES.remove(id);
        if (s != null) {
            try {
                s.close();
            } catch (OrtException e) {
                // nada que hacer: la sesión ya no se usa
            }
        }
    }

    /** La versión de ONNX Runtime (para «Acerca de»). */
    public static String version() {
        return entorno().getVersion();
    }

    private static OrtSession sesion(int id) {
        OrtSession s = SESIONES.get(id);
        if (s == null) throw new IllegalStateException("esa sesión de ONNX ya está cerrada");
        return s;
    }

    private static OnnxJavaType aJava(String tipo) {
        switch (tipo) {
            case "float32": return OnnxJavaType.FLOAT;
            case "float64": return OnnxJavaType.DOUBLE;
            case "float16": return OnnxJavaType.FLOAT16;
            case "int8": return OnnxJavaType.INT8;
            case "uint8": return OnnxJavaType.UINT8;
            case "int16": return OnnxJavaType.INT16;
            case "int32": return OnnxJavaType.INT32;
            case "int64": return OnnxJavaType.INT64;
            case "bool": return OnnxJavaType.BOOL;
            default: throw new IllegalArgumentException("tipo de dato que no se puede pasar: " + tipo);
        }
    }

    private static String deJava(OnnxJavaType t) {
        switch (t) {
            case FLOAT: return "float32";
            case DOUBLE: return "float64";
            case FLOAT16: return "float16";
            case INT8: return "int8";
            case UINT8: return "uint8";
            case INT16: return "int16";
            case INT32: return "int32";
            case INT64: return "int64";
            case BOOL: return "bool";
            default: return "";
        }
    }
}
