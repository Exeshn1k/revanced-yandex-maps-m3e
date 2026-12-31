package app.revanced.patches.yandexmaps.m3e

import app.revanced.com.android.tools.smali.dexlib2.mutable.MutableField
import app.revanced.patcher.extensions.addInstructions
import app.revanced.patcher.extensions.toInstructions
import app.revanced.patcher.patch.BytecodePatchContext
import app.revanced.patcher.patch.PatchException
import app.revanced.patcher.patch.bytecodePatch
import app.revanced.patcher.patch.resourcePatch
import com.android.tools.smali.dexlib2.AccessFlags
import com.android.tools.smali.dexlib2.builder.MutableMethodImplementation
import com.android.tools.smali.dexlib2.immutable.ImmutableField
import java.io.FileOutputStream
import java.util.zip.ZipInputStream

private const val RESOURCE_ROOT = "yandexmaps"
private const val PACKAGE_NAME = "ru.yandex.yandexmaps"
private const val VERSION_NAME = "31.1.5"

/**
 * Resource overlay: decoded resources are patched through ReVanced Patcher's ResourcePatchContext.
 * The ZIP contains only files which differ from the stock base APK (647 files, ~17 MB):
 * palette colors, adaptive icons, splash logo, restored split drawables, modified layouts and
 * the theme/string resources. AndroidManifest.xml is the final verified manifest.
 */
@Suppress("unused")
val m3eResourcesPatch = resourcePatch(
    name = "M3 Expressive resources (internal)",
    description = "Resource overlay for the M3 Expressive Yandex Maps patch. Applied automatically as a dependency.",
    use = false,
) {
    compatibleWith(PACKAGE_NAME to setOf(VERSION_NAME))

    apply {
        val loader = object {}.javaClass.classLoader
            ?: throw PatchException("Class loader is unavailable")

        val zipStream = loader.getResourceAsStream("$RESOURCE_ROOT/m3e_resources.zip")
            ?: throw PatchException("M3 resource overlay is missing")
        zipStream.use { raw ->
            ZipInputStream(raw).use { zip ->
                while (true) {
                    val entry = zip.nextEntry ?: break
                    if (entry.isDirectory) {
                        zip.closeEntry()
                        continue
                    }
                    val target = get(entry.name)
                    target.parentFile?.mkdirs()
                    FileOutputStream(target).use { out -> zip.copyTo(out) }
                    zip.closeEntry()
                }
            }
        }

        val manifest = loader.getResourceAsStream("$RESOURCE_ROOT/AndroidManifest.xml")
            ?.bufferedReader(Charsets.UTF_8)
            ?.use { it.readText() }
            ?: throw PatchException("M3 manifest overlay is missing")
        get("AndroidManifest.xml").writeText(manifest, Charsets.UTF_8)
    }
}

@Suppress("unused")
val m3eExpressivePatch = bytecodePatch(
    name = "M3 Expressive: Яндекс Карты",
    description = "6 палитр, экран «Темы и стиль», новая иконка и splash, скруглённые плитки маршрутов, " +
        "M3-анимации нажатий; без рекламы, трекеров, VPN-блокера и Алисы; исправленный вход в аккаунт Яндекса.",
) {
    compatibleWith(PACKAGE_NAME to setOf(VERSION_NAME))
    dependsOn(m3eResourcesPatch)
    extendWith("extensions/yandexmaps-m3e.rve")

    apply {
        applyBytecodePatches()
    }
}

private fun BytecodePatchContext.applyBytecodePatches() {
    // Add helper fields first (ad callbacks used by the stubbed ad loaders).
    M3E_FIELD_PATCHES.forEach { patch ->
        val classDef = classDefs.firstOrNull { it.type == patch.classDescriptor }
            ?: throw PatchException("Class not found: ${patch.classDescriptor}")
        val mutableClass = classDefs.getOrReplaceMutable(classDef)
        val alreadyExists = mutableClass.fields.any { it.name == patch.name && it.type == patch.type }
        if (!alreadyExists) {
            val field = ImmutableField(
                patch.classDescriptor,
                patch.name,
                patch.type,
                patch.accessFlags,
                null,
                emptySet(),
                emptySet(),
            )
            mutableClass.fields.add(MutableField(field))
        }
    }

    // Replace the verified methods wholesale with their final smali instruction bodies.
    M3E_METHOD_PATCHES.forEach { patch ->
        val classDef = classDefs.firstOrNull { it.type == patch.classDescriptor }
            ?: throw PatchException("Class not found: ${patch.classDescriptor}")
        val mutableClass = classDefs.getOrReplaceMutable(classDef)
        val method = mutableClass.methods.firstOrNull { candidate ->
            candidate.name == patch.name &&
                candidate.returnType == patch.returnType &&
                candidate.parameterTypes.map { it.toString() } == patch.params
        } ?: throw PatchException(
            "Method not found: ${patch.classDescriptor}->${patch.name}(${patch.params.joinToString("")})${patch.returnType}",
        )

        val isStatic = AccessFlags.STATIC.isSet(method.accessFlags)
        val parameterRegisters = patch.params.sumOf { type ->
            if (type == "J" || type == "D") 2L else 1L
        }.toInt() + if (isStatic) 0 else 1
        val registerCount = patch.localCount + parameterRegisters

        method.setImplementation(MutableMethodImplementation(registerCount))
        val instructions = patch.smali.toInstructions(method)
        method.implementation!!.addInstructions(instructions)
    }
}
