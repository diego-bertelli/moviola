// Moviola para Android: proyecto de Gradle. Se arma en GitHub Actions (.github/workflows/android.yml); ver docs/desarrollo/ANDROID.md.
pluginManagement {
    repositories {
        google()
        mavenCentral()
        maven("https://maven-central.storage-download.googleapis.com/maven2/")   // el espejo de Google de Maven Central: respaldo si Central limita al servidor
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
        maven("https://maven-central.storage-download.googleapis.com/maven2/")   // el espejo de Google de Maven Central: respaldo si Central limita al servidor
    }
}
rootProject.name = "Moviola"
include(":app")
