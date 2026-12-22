package com.hdy4567.geminiwidget.core.cache

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.io.File
import java.io.FileOutputStream

/**
 * Disk cache for the Earth satellite photo, the world map and the picked photos
 * inside app-private filesDir.
 */
class WidgetCacheManager(context: Context) {
    private val appContext = context.applicationContext

    val rootDir: File = File(appContext.filesDir, "widget_cache").apply { mkdirs() }
    val earthDir: File = File(rootDir, "earth").apply { mkdirs() }
    val photosRawDir: File = File(rootDir, "photos_raw").apply { mkdirs() }

    val earthWorldMapFile: File = File(earthDir, "earth_world.png")

    /** Raw satellite photo without any artwork; cards are drawn from it at the widget's size. */
    val earthSatelliteFile: File = File(earthDir, "earth_satellite.png")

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
    }
}
