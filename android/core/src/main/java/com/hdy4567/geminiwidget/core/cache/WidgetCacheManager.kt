package com.hdy4567.geminiwidget.core.cache

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.io.File
import java.io.FileOutputStream

/**
 * Manages disk caches for Earth satellite/card bitmaps and Photo frame bitmaps
 * inside app-private filesDir/cacheDir so Glance widgets load rendered frames instantly.
 */
class WidgetCacheManager(context: Context) {
    private val appContext = context.applicationContext

    val rootDir: File = File(appContext.filesDir, "widget_cache").apply { mkdirs() }
    val earthDir: File = File(rootDir, "earth").apply { mkdirs() }
    val photosRawDir: File = File(rootDir, "photos_raw").apply { mkdirs() }
    val photosRenderedDir: File = File(rootDir, "photos_rendered").apply { mkdirs() }

    val earthWorldMapFile: File = File(earthDir, "earth_world.png")
    val earthCurrentCardFile: File = File(earthDir, "earth_current_card.png")
    val earthCurrentMetaFile: File = File(earthDir, "earth_current_meta.json")
    val photoCurrentRenderedFile: File = File(photosRenderedDir, "photo_current_card.png")

    fun savePng(file: File, bitmap: Bitmap): File {
        file.parentFile?.mkdirs()
        val tmp = File(file.parentFile, "${file.name}.tmp")
        FileOutputStream(tmp).use { out ->
            bitmap.compress(Bitmap.CompressFormat.PNG, 100, out)
        }
        if (file.exists()) file.delete()
        tmp.renameTo(file)
        return file
    }

    fun loadBitmap(file: File): Bitmap? {
        if (!file.exists() || !file.isFile) return null
        return BitmapFactory.decodeFile(file.absolutePath)
    }

    fun listRawPhotoFiles(): List<File> {
        val files = photosRawDir.listFiles { f ->
            f.isFile && f.name.lowercase().let {
                it.endsWith(".jpg") || it.endsWith(".jpeg") || it.endsWith(".png") || it.endsWith(".webp")
            }
        } ?: return emptyList()
        return files.sortedBy { it.name }
    }

    fun clearRawPhotos() {
        photosRawDir.listFiles()?.forEach { it.delete() }
        if (photoCurrentRenderedFile.exists()) photoCurrentRenderedFile.delete()
    }
}
