pluginManagement {
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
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
    versionCatalogs {
        create("libs") { from(files("../android/gradle/libs.versions.toml")) }
    }
}

rootProject.name = "GeminiWidgetGooglebook"
// 렌더러·API·저장소는 위젯 앱(android/)과 같은 코드를 쓴다.
include(":core")
project(":core").projectDir = file("../android/core")
include(":app")
