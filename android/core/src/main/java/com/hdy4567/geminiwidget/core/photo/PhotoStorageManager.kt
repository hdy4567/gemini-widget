package com.hdy4567.geminiwidget.core.photo

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.net.Uri
import androidx.exifinterface.media.ExifInterface
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Imports selected Android Photo Picker / SAF URIs into app-private disk cache,
 * normalizes EXIF orientation, and preserves capture date as file lastModified.
 */
class PhotoStorageManager(
    private val context: Context,
    private val cacheManager: WidgetCacheManager,
) {
    suspend fun importUris(uris: List<Uri>, replaceExisting: Boolean = true): List<File> =
        withContext(Dispatchers.IO) {
            if (uris.isEmpty()) return@withContext cacheManager.listRawPhotoFiles()
            if (replaceExisting) {
                cacheManager.clearRawPhotos()
            }

            val startIndex = if (replaceExisting) 0 else cacheManager.listRawPhotoFiles().size
            val saved = mutableListOf<File>()
            uris.forEachIndexed { offset, uri ->
                val outFile = File(
                    cacheManager.photosRawDir,
                    String.format(Locale.US, "photo_%03d.jpg", startIndex + offset),
                )
                val imported = decodeAndSaveNormalized(uri, outFile)
                if (imported != null) {
                    saved.add(imported)
                }
            }
            saved
        }

    fun listCachedPhotos(): List<File> = cacheManager.listRawPhotoFiles()

    fun readPhotoDate(file: File?): String {
        if (file == null || !file.exists()) {
            return SimpleDateFormat("yyyy.MM.dd", Locale.US).format(Date())
        }
        val exifDate = runCatching {
            ExifInterface(file.absolutePath).getAttribute(ExifInterface.TAG_DATETIME_ORIGINAL)
                ?: ExifInterface(file.absolutePath).getAttribute(ExifInterface.TAG_DATETIME)
        }.getOrNull()
        if (!exifDate.isNullOrBlank() && exifDate.length >= 10) {
            return exifDate.substring(0, 10).replace(':', '.')
        }
        return SimpleDateFormat("yyyy.MM.dd", Locale.US).format(Date(file.lastModified()))
    }

    private fun decodeAndSaveNormalized(uri: Uri, outFile: File): File? {
        val resolver = context.contentResolver
        val captureMs = runCatching {
            resolver.openInputStream(uri)?.use { input ->
                val exif = ExifInterface(input)
                val raw = exif.getAttribute(ExifInterface.TAG_DATETIME_ORIGINAL)
                    ?: exif.getAttribute(ExifInterface.TAG_DATETIME)
                parseExifDateMillis(raw)
            }
        }.getOrNull()

        val orientation = runCatching {
            resolver.openInputStream(uri)?.use { input ->
                ExifInterface(input).getAttributeInt(
                    ExifInterface.TAG_ORIENTATION,
                    ExifInterface.ORIENTATION_NORMAL,
                )
            }
        }.getOrNull() ?: ExifInterface.ORIENTATION_NORMAL

        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        resolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
        val sampleSize = calculateInSampleSize(bounds.outWidth, bounds.outHeight, 1024, 1024)

        val decoded = resolver.openInputStream(uri)?.use { input ->
            BitmapFactory.decodeStream(
                input,
                null,
                BitmapFactory.Options().apply { inSampleSize = sampleSize },
            )
        } ?: return null

        val normalized = applyExifOrientation(decoded, orientation)
        outFile.parentFile?.mkdirs()
        FileOutputStream(outFile).use { out ->
            normalized.compress(Bitmap.CompressFormat.JPEG, 92, out)
        }
        if (captureMs != null) {
            outFile.setLastModified(captureMs)
        }
        return outFile
    }

    private fun applyExifOrientation(bitmap: Bitmap, orientation: Int): Bitmap {
        val matrix = Matrix()
        when (orientation) {
            ExifInterface.ORIENTATION_ROTATE_90 -> matrix.postRotate(90f)
            ExifInterface.ORIENTATION_ROTATE_180 -> matrix.postRotate(180f)
            ExifInterface.ORIENTATION_ROTATE_270 -> matrix.postRotate(270f)
            ExifInterface.ORIENTATION_FLIP_HORIZONTAL -> matrix.postScale(-1f, 1f)
            ExifInterface.ORIENTATION_FLIP_VERTICAL -> matrix.postScale(1f, -1f)
            else -> return bitmap
        }
        return Bitmap.createBitmap(bitmap, 0, 0, bitmap.width, bitmap.height, matrix, true)
    }

    private fun calculateInSampleSize(width: Int, height: Int, reqW: Int, reqH: Int): Int {
        var inSampleSize = 1
        if (height > reqH || width > reqW) {
            val halfH = height / 2
            val halfW = width / 2
            while ((halfH / inSampleSize) >= reqH && (halfW / inSampleSize) >= reqW) {
                inSampleSize *= 2
            }
        }
        return inSampleSize
    }

    private fun parseExifDateMillis(raw: String?): Long? {
        if (raw.isNullOrBlank()) return null
        return runCatching {
            SimpleDateFormat("yyyy:MM:dd HH:mm:ss", Locale.US).parse(raw)?.time
        }.getOrNull()
    }
}
