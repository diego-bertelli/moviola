// Moviola para Android: proyecto de Gradle. Se arma en GitHub Actions (.github/workflows/android.yml); ver docs/desarrollo/ANDROID.md.
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "Moviola"
include(":app")
