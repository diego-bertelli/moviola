// El APK de Moviola: una Activity con un WebView, un servicio en primer plano que levanta el programa de siempre (Python, con
// Chaquopy) y FFmpeg como biblioteca nativa (android/ffmpeg/construir.sh lo arma; el flujo de Actions lo deja en jniLibs/).
plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

val raiz = rootProject.projectDir.parentFile            // la raíz del repositorio: ahí están app.py, api/, motor/ y web/
val versionMoviola: String = Regex("^VERSION *= *'([^']+)'", RegexOption.MULTILINE)
    .find(File(raiz, "api/base.py").readText())!!.groupValues[1]
val numeros = versionMoviola.split(".").map { it.toInt() }

android {
    namespace = "io.github.diegobertelli.moviola"
    compileSdk = 35
    defaultConfig {
        applicationId = "io.github.diegobertelli.moviola"
        minSdk = 24
        targetSdk = 34
        versionCode = numeros[0] * 10000 + numeros[1] * 100 + numeros[2]
        versionName = versionMoviola
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }
    buildFeatures { buildConfig = true }
    // Firma fija: con la misma clave en cada compilación, Android deja instalar una versión nueva encima de la anterior. Sin la clave
    // (una compilación local, o un fork sin los secretos) queda la firma de depuración de siempre, que cambia en cada máquina.
    val firmaArchivo = System.getenv("MOVIOLA_FIRMA_ARCHIVO")
    val firmaClave = System.getenv("MOVIOLA_FIRMA_CLAVE")
    val conFirmaFija = !firmaArchivo.isNullOrEmpty() && !firmaClave.isNullOrEmpty() && file(firmaArchivo).isFile
    if (conFirmaFija) {
        signingConfigs {
            create("moviola") {
                storeFile = file(firmaArchivo)
                storePassword = firmaClave
                keyAlias = "moviola"
                keyPassword = firmaClave
            }
        }
    }
    buildTypes {
        // «debug» es el APK de prueba: el emulador lo abre con «run-as» y lee su dirección de un archivo (MoviolaService), y deja
        // el WebView abierto a la depuración. NO se publica. «release» es el que se publica: sin «debuggable», sin ese archivo y
        // con la depuración del WebView apagada (BuildConfig.DEBUG es falso). Los dos salen con la misma firma fija si hay clave.
        getByName("debug") { if (conFirmaFija) signingConfig = signingConfigs.getByName("moviola") }
        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName(if (conFirmaFija) "moviola" else "debug")      // sin clave (un fork): firma de depuración
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    // El modelo de whisper (142 MB) no se comprime: casi no se achica y así el APK se arma y se instala más rápido.
    androidResources { noCompress += listOf("bin") }
    packaging {
        // FFmpeg viaja como libffmpeg.so y se EJECUTA: tiene que quedar extraído en la carpeta de bibliotecas nativas
        jniLibs { useLegacyPackaging = true }
    }
    // El programa (Python y web/) va como archivos del APK y la app lo copia a su carpeta al arrancar: el servidor lee web/ del disco
    sourceSets { getByName("main") { assets.srcDir(layout.buildDirectory.dir("generated/programa")) } }
    lint { abortOnError = false; checkReleaseBuilds = false }
}

dependencies {
    // ONNX Runtime para Android (la IA del teléfono: Onnx.java). Lo baja android/obtener-recursos.sh, por versión y suma, a libs/.
    implementation(files("libs/onnxruntime-android-1.32.0.aar"))
}

chaquopy {
    defaultConfig {
        version = "3.13"
        pip {
            // numpy y pillow (con lo que piden) se instalan de ruedas que baja android/obtener-recursos.sh, cada una por versión y
            // SHA-256, sin ir a internet: --no-index deja afuera también el índice de Chaquopy
            options("--no-index", "--find-links", file("ruedas-android").absolutePath)
            install("numpy==1.26.2")
            install("pillow==11.0.0")
            // para bajar de YouTube: los baja android/obtener-recursos.sh, cada uno por versión y SHA-256
            install("wheels/yt_dlp-2026.12.6-py3-none-any.whl")
            install("wheels/yt_dlp_ejs-0.9.0-py3-none-any.whl")
            install("wheels/certifi-2026.11.20-py3-none-any.whl")
        }
    }
    sourceSets { getByName("main") { srcDir("../python") } }      // android/python/arranque.py
}

val copiarPrograma = tasks.register<Sync>("copiarPrograma") {
    from(raiz) {
        include("app.py", "LICENSE", "api/**", "motor/**", "web/**",
                "aerografo/servidor.py", "aerografo/fotos/**", "aerografo/web/**")      // el modo Fotos (sin sus pruebas ni app.py)
        exclude("**/__pycache__/**", "**/*.pyc")
    }
    into(layout.buildDirectory.dir("generated/programa/programa"))
}
tasks.configureEach {
    if (Regex("(merge|package|generate).*Assets").matches(name)) dependsOn(copiarPrograma)
}
