import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import java.net.URI

plugins {
    kotlin("jvm") version "2.3.10"
}

group = "app.revanced"
version = "1.2.0"

val cliVersion = "6.0.0"
val cliUrl = "https://github.com/ReVanced/revanced-cli/releases/download/v$cliVersion/revanced-cli-$cliVersion-all.jar"
val cliJar = rootProject.layout.projectDirectory.file("libs/revanced-cli-$cliVersion-all.jar")

val downloadCliJar by tasks.registering {
    description = "Downloads the ReVanced CLI fat JAR used as compile-only API dependency."
    outputs.file(cliJar)
    doLast {
        val file = cliJar.asFile
        if (!file.exists()) {
            file.parentFile.mkdirs()
            URI(cliUrl).toURL().openStream().use { input ->
                file.outputStream().use { output -> input.copyTo(output) }
            }
        }
    }
}

val d8 by configurations.creating

dependencies {
    compileOnly(files(cliJar))
    d8("com.android.tools:r8:9.6.3")
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
        freeCompilerArgs.addAll("-Xcontext-parameters", "-Xexplicit-backing-fields")
    }
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

tasks.named("compileKotlin") {
    dependsOn(downloadCliJar)
}

val patchManifestAttributes = mapOf(
    "Name" to "M3 Expressive Yandex Maps",
    "Description" to "Material 3 Expressive redesign for Yandex Maps 31.1.5: six palettes, theme screen, new icon and splash, rounded route tabs, spring interactions, ad/tracker/VPN/Alice removal and Yandex Passport login fix.",
    "Version" to project.version.toString(),
    "Timestamp" to System.currentTimeMillis().toString(),
    "Source" to "https://github.com/Exeshn1k/revanced-yandex-maps-m3e",
    "Author" to "Exeshn1k",
    "Contact" to "https://github.com/Exeshn1k",
    "Website" to "https://github.com/Exeshn1k/revanced-yandex-maps-m3e",
    "License" to "GNU General Public License v3.0",
)

// Intermediate JVM-only jar.
val jvmJar by tasks.registering(Jar::class) {
    dependsOn(tasks.classes)
    archiveFileName.set("yandex-maps-m3e-jvm.jar")
    destinationDirectory.set(layout.buildDirectory.dir("intermediate"))
    manifest {
        attributes(patchManifestAttributes)
    }
    from(sourceSets.main.get().output)
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
}

val d8OutputDir = layout.buildDirectory.dir("revanced/dex")

val buildDex by tasks.registering(JavaExec::class) {
    description = "Dexes patch classes into classes.dex for ReVanced Manager (Android)."
    dependsOn(jvmJar)
    classpath = d8
    mainClass.set("com.android.tools.r8.D8")
    args(
        "--release",
        "--min-api", "26",
        "--output", d8OutputDir.get().asFile.absolutePath,
        jvmJar.get().archiveFile.get().asFile.absolutePath,
    )
    outputs.dir(d8OutputDir)
    outputs.upToDateWhen { false }
    doFirst {
        val dir = d8OutputDir.get().asFile
        if (dir.exists()) dir.deleteRecursively()
        dir.mkdirs()
    }
}

// Final ReVanced patch bundle: JVM classes (for CLI/desktop), classes.dex (for Manager/Android),
// extension .rve and resource overlay.
val buildAndroid by tasks.registering(Jar::class) {
    description = "Builds the final .rvp patch bundle."
    group = "build"
    dependsOn(jvmJar, buildDex)
    archiveExtension.set("rvp")
    archiveFileName.set("yandex-maps-m3e.rvp")
    destinationDirectory.set(layout.buildDirectory.dir("libs"))
    manifest {
        attributes(patchManifestAttributes)
    }
    from(zipTree(jvmJar.get().archiveFile)) {
        exclude("META-INF/MANIFEST.MF")
    }
    from(d8OutputDir)
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
}

tasks.named("build") {
    dependsOn(buildAndroid)
}
