# -*- coding: utf-8 -*-
# Создаёт исходники тестового Android-приложения Madeit.
# Этот файл запускается на компьютере GitHub во время сборки.

from pathlib import Path

ROOT = Path("android_project")

FILES = {
    "settings.gradle.kts": r'''
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "Madeit"
include(":app")
''',

    "build.gradle.kts": r'''
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.24" apply false
}
''',

    "gradle.properties": r'''
org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
''',

    "app/build.gradle.kts": r'''
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "ru.evolfy.madeit"
    compileSdk = 34

    defaultConfig {
        applicationId = "ru.evolfy.madeit"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "0.0.4.0 Alpha"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
}
''',

    "app/src/main/AndroidManifest.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.CAMERA" />

    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.camera.autofocus"
        android:required="false" />

    <application
        android:allowBackup="false"
        android:icon="@drawable/ic_launcher"
        android:label="Madeit"
        android:theme="@style/AppTheme"
        android:usesCleartextTraffic="false">

        <activity
            android:name=".MainActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="true"
            android:windowSoftInputMode="adjustResize">

            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <provider
            android:name="androidx.core.content.FileProvider"
            android:authorities="${applicationId}.fileprovider"
            android:exported="false"
            android:grantUriPermissions="true">

            <meta-data
                android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/file_paths" />
        </provider>

    </application>
</manifest>
''',

    "app/src/main/res/values/styles.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="AppTheme" parent="android:style/Theme.Material.Light.NoActionBar">
        <item name="android:fontFamily">sans</item>
        <item name="android:windowLightStatusBar">false</item>
        <item name="android:statusBarColor">#286D2E</item>
        <item name="android:navigationBarColor">#121212</item>
    </style>
</resources>
''',

    "app/src/main/res/drawable/ic_launcher.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="48dp"
    android:height="48dp"
    android:viewportWidth="48"
    android:viewportHeight="48">

    <path
        android:fillColor="#2F7D37"
        android:pathData="M0,0h48v48h-48z" />

    <path
        android:fillColor="#FFFFFF"
        android:pathData="M6,25 L10,21 L19,30 L38,11 L42,15 L19,38 Z" />

</vector>
''',

    "app/src/main/res/xml/file_paths.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path
        name="camera_photos"
        path="camera/" />
</paths>
''',

    "app/src/main/java/ru/evolfy/madeit/MainActivity.kt": r'''
package ru.evolfy.madeit

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Color
import android.net.Uri
import android.net.http.SslError
import android.os.Bundle
import android.provider.MediaStore
import android.util.AtomicFile
import android.util.Base64
import android.view.Gravity
import android.view.View
import android.webkit.JsPromptResult
import android.webkit.JsResult
import android.webkit.SslErrorHandler
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

import androidx.core.content.FileProvider

import com.google.zxing.integration.android.IntentIntegrator

import org.json.JSONObject

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.net.URL
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLException

class MainActivity : Activity() {

    companion object {
        private const val HOME = "https://madeit.nov.ru/"
        private const val HOST = "madeit.nov.ru"

        private const val PICK_FILE = 7101
        private const val TAKE_PHOTO = 7102
        private const val PHOTO_PERMISSION = 7103

        private const val SCAN_MESSAGE = "__MADEIT_SCAN_V1__"
        private const val MAX_HTML_BYTES = 4 * 1024 * 1024
    }

    private lateinit var web: WebView
    private lateinit var errorPanel: LinearLayout
    private lateinit var errorText: TextView

    private var mainPageError = false
    private var uploadCallback: ValueCallback<Array<Uri>>? = null
    private var cameraUri: Uri? = null

    private val cacheLock = Any()

    private val htmlCache by lazy {
        AtomicFile(File(filesDir, "madeit_html_cache.json"))
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val root = FrameLayout(this)

        web = WebView(this)
        web.setBackgroundColor(Color.parseColor("#121212"))

        errorPanel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(36, 36, 36, 36)
            setBackgroundColor(Color.parseColor("#121212"))
            visibility = View.GONE
        }

        errorText = TextView(this).apply {
            setTextColor(Color.WHITE)
            textSize = 16f
            gravity = Gravity.CENTER
        }

        val retryButton = Button(this).apply {
            text = "Повторить"
            setOnClickListener {
                errorPanel.visibility = View.GONE
                web.loadUrl(HOME)
            }
        }

        errorPanel.addView(errorText)
        errorPanel.addView(retryButton)

        root.addView(
            web,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
        )

        root.addView(
            errorPanel,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
        )

        setContentView(root)

        WebView.setWebContentsDebuggingEnabled(false)

        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true

            allowFileAccess = false
            allowContentAccess = true

            javaScriptCanOpenWindowsAutomatically = false
            setSupportMultipleWindows(false)

            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
        }

        web.webViewClient = createWebViewClient()
        web.webChromeClient = createChromeClient()

        web.loadUrl(HOME)
    }

    /* Разрешён только наш HTTPS-домен. */
    private fun isTrusted(uri: Uri?): Boolean {
        if (uri == null) return false

        val schemeOk = uri.scheme?.equals("https", ignoreCase = true) == true
        val hostOk = uri.host?.equals(HOST, ignoreCase = true) == true
        val portOk = uri.port == -1 || uri.port == 443
        val userInfoOk = uri.userInfo.isNullOrEmpty()

        return schemeOk && hostOk && portOk && userInfoOk
    }

    private fun isTrustedUrl(url: String?): Boolean {
        if (url.isNullOrBlank()) return false

        return try {
            isTrusted(Uri.parse(url))
        } catch (_: Exception) {
            false
        }
    }

    private fun showPageError(message: String) {
        mainPageError = true
        errorText.text = message
        errorPanel.visibility = View.VISIBLE
    }

    private fun createWebViewClient(): WebViewClient {
        return object : WebViewClient() {

            override fun shouldOverrideUrlLoading(
                view: WebView?,
                request: WebResourceRequest?
            ): Boolean {
                if (request == null) return true

                val uri = request.url

                if (isTrusted(uri)) {
                    return false
                }

                /*
                 * Внешние ссылки открываются отдельным браузером только
                 * после действия пользователя. Внутрь WebView не пускаются.
                 */
                if (request.isForMainFrame && request.hasGesture()) {
                    val scheme = uri.scheme?.lowercase()

                    if (scheme == "https" || scheme == "http" || scheme == "mailto") {
                        try {
                            startActivity(Intent(Intent.ACTION_VIEW, uri))
                        } catch (_: Exception) {
                            Toast.makeText(
                                this@MainActivity,
                                "Не удалось открыть внешнюю ссылку",
                                Toast.LENGTH_SHORT
                            ).show()
                        }
                    }
                }

                return true
            }

            override fun onPageStarted(
                view: WebView?,
                url: String?,
                favicon: Bitmap?
            ) {
                super.onPageStarted(view, url, favicon)
                mainPageError = false
                errorPanel.visibility = View.GONE
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)

                if (!mainPageError && view != null && isTrustedUrl(url)) {
                    errorPanel.visibility = View.GONE
                    installScannerHook(view)
                }
            }

            override fun onReceivedError(
                view: WebView?,
                request: WebResourceRequest?,
                error: WebResourceError?
            ) {
                super.onReceivedError(view, request, error)

                if (request?.isForMainFrame == true) {
                    showPageError(
                        "Не удалось открыть Madeit.\n\n" +
                        "При первом запуске нужен интернет и работающий сервер. " +
                        "Если приложение уже открывалось раньше, повторите попытку.\n\n" +
                        "Не очищайте данные приложения, если на телефоне есть " +
                        "несинхронизированные изменения."
                    )
                }
            }

            override fun onReceivedSslError(
                view: WebView?,
                handler: SslErrorHandler?,
                error: SslError?
            ) {
                handler?.cancel()

                showPageError(
                    "Ошибка защищённого соединения.\n\n" +
                    "Проверьте дату и время телефона и доступность madeit.nov.ru. " +
                    "Приложение не будет обходить ошибку сертификата."
                )
            }

            /*
             * Экспериментальный офлайн-запуск:
             * последняя загруженная главная HTML-страница сохраняется
             * в личной папке приложения.
             *
             * API-запросы и фотографии этим механизмом не перехватываются.
             */
            override fun shouldInterceptRequest(
                view: WebView?,
                request: WebResourceRequest?
            ): WebResourceResponse? {
                if (request == null) return null

                val uri = request.url

                if (!request.isForMainFrame ||
                    request.method != "GET" ||
                    !isTrusted(uri) ||
                    uri.path != "/" ||
                    uri.query != null
                ) {
                    return null
                }

                return fetchHomeOrCache(uri)
            }
        }
    }

    private fun createChromeClient(): WebChromeClient {
        return object : WebChromeClient() {

            override fun onJsAlert(
                view: WebView?,
                url: String?,
                message: String?,
                result: JsResult?
            ): Boolean {
                val r = result ?: return false

                if (!isTrustedUrl(url)) {
                    r.cancel()
                    return true
                }

                AlertDialog.Builder(this@MainActivity)
                    .setMessage(message ?: "")
                    .setPositiveButton("ОК") { _, _ -> r.confirm() }
                    .setOnCancelListener { r.cancel() }
                    .show()

                return true
            }

            override fun onJsConfirm(
                view: WebView?,
                url: String?,
                message: String?,
                result: JsResult?
            ): Boolean {
                val r = result ?: return false

                if (!isTrustedUrl(url)) {
                    r.cancel()
                    return true
                }

                AlertDialog.Builder(this@MainActivity)
                    .setMessage(message ?: "")
                    .setPositiveButton("Да") { _, _ -> r.confirm() }
                    .setNegativeButton("Отмена") { _, _ -> r.cancel() }
                    .setOnCancelListener { r.cancel() }
                    .show()

                return true
            }

            override fun onJsPrompt(
                view: WebView?,
                url: String?,
                message: String?,
                defaultValue: String?,
                result: JsPromptResult?
            ): Boolean {
                val r = result ?: return false

                if (!isTrustedUrl(url)) {
                    r.cancel()
                    return true
                }

                if (message == SCAN_MESSAGE) {
                    r.confirm("")
                    launchBarcodeScanner()
                    return true
                }

                val input = EditText(this@MainActivity)
                input.setText(defaultValue ?: "")

                AlertDialog.Builder(this@MainActivity)
                    .setMessage(message ?: "")
                    .setView(input)
                    .setPositiveButton("ОК") { _, _ ->
                        r.confirm(input.text.toString())
                    }
                    .setNegativeButton("Отмена") { _, _ -> r.cancel() }
                    .setOnCancelListener { r.cancel() }
                    .show()

                return true
            }

            override fun onShowFileChooser(
                view: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?
            ): Boolean {
                if (filePathCallback == null) return false

                if (!isTrustedUrl(view?.url)) {
                    filePathCallback.onReceiveValue(null)
                    return true
                }

                finishUpload(null)
                uploadCallback = filePathCallback

                val types = fileChooserParams?.acceptTypes ?: emptyArray()
                val wantsImage = types.any {
                    it.trim().startsWith("image/", ignoreCase = true)
                }

                val multiple = fileChooserParams?.mode ==
                    FileChooserParams.MODE_OPEN_MULTIPLE

                if (wantsImage && !multiple) {
                    AlertDialog.Builder(this@MainActivity)
                        .setTitle("Фото товара")
                        .setItems(
                            arrayOf("Сфотографировать", "Выбрать файл")
                        ) { _, choice ->
                            if (choice == 0) {
                                requestCameraForPhoto()
                            } else {
                                openImagePicker()
                            }
                        }
                        .setOnCancelListener { finishUpload(null) }
                        .show()
                } else {
                    /*
                     * Для других файлов используем системный выбор.
                     * Импорт папки фото надёжнее выполнять с компьютера.
                     */
                    try {
                        val intent = fileChooserParams?.createIntent()
                            ?: Intent(Intent.ACTION_GET_CONTENT).apply {
                                addCategory(Intent.CATEGORY_OPENABLE)
                                type = "*/*"
                            }

                        startActivityForResult(intent, PICK_FILE)
                    } catch (_: Exception) {
                        Toast.makeText(
                            this@MainActivity,
                            "Не удалось открыть выбор файла",
                            Toast.LENGTH_LONG
                        ).show()

                        finishUpload(null)
                    }
                }

                return true
            }
        }
    }

    /* Подключаем встроенный сканер к существующей кнопке сайта. */
    private fun installScannerHook(view: WebView) {
        val script = """
            (function () {
                try {
                    if (window.__madeitScannerInstalled) return;
                    if (typeof window.openScanner !== "function") return;

                    var originalOpenScanner = window.openScanner;

                    window.openScanner = function (callback, auto) {
                        try {
                            if (typeof prefs === "function" &&
                                prefs().scanMode === "keyboard") {
                                return originalOpenScanner.call(this, callback, auto);
                            }
                        } catch (ignored) {}

                        if (auto === false) {
                            var useCamera = window.confirm(
                                "Открыть сканер камеры?\n\n" +
                                "Нажмите «Отмена» для ручного ввода."
                            );

                            if (!useCamera) {
                                return originalOpenScanner.call(this, callback, false);
                            }
                        }

                        window.__madeitScanCallback = callback;
                        window.prompt("__MADEIT_SCAN_V1__", "");
                    };

                    window.__madeitScannerInstalled = true;
                } catch (error) {
                    console.error("Madeit scanner hook:", error);
                }
            })();
        """.trimIndent()

        view.evaluateJavascript(script, null)
    }

    private fun launchBarcodeScanner() {
        if (!packageManager.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)) {
            Toast.makeText(
                this,
                "На устройстве не найдена камера",
                Toast.LENGTH_LONG
            ).show()
            return
        }

        try {
            val scanner = IntentIntegrator(this)
            scanner.setDesiredBarcodeFormats(IntentIntegrator.ONE_D_CODE_TYPES)
            scanner.setPrompt("Наведите камеру на штрихкод товара")
            scanner.setBeepEnabled(true)
            scanner.setOrientationLocked(false)
            scanner.initiateScan()
        } catch (_: Exception) {
            Toast.makeText(
                this,
                "Не удалось открыть сканер. Используйте ввод с клавиатуры.",
                Toast.LENGTH_LONG
            ).show()
        }
    }

    private fun deliverBarcode(raw: String) {
        val code = raw.trim()

        if (!Regex("^[0-9]{6,20}$").matches(code)) {
            Toast.makeText(
                this,
                "Ожидался цифровой штрихкод длиной от 6 до 20 знаков",
                Toast.LENGTH_LONG
            ).show()
            return
        }

        if (!isTrustedUrl(web.url)) return

        val quoted = JSONObject.quote(code)

        val script = """
            (function (code) {
                try {
                    var callback = window.__madeitScanCallback;
                    window.__madeitScanCallback = null;

                    if (typeof callback === "function") {
                        callback(code);
                    } else if (typeof window.handleBarcode === "function") {
                        window.handleBarcode(code);
                    } else {
                        window.alert(
                            "Не удалось передать штрихкод. " +
                            "Проверьте вход и повторите попытку."
                        );
                    }
                } catch (error) {
                    window.alert("Не удалось обработать штрихкод.");
                }
            })($quoted);
        """.trimIndent()

        web.evaluateJavascript(script, null)
    }

    /* Выбор существующего фото. */
    private fun openImagePicker() {
        try {
            val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "image/*"
            }

            startActivityForResult(
                Intent.createChooser(intent, "Выберите фотографию"),
                PICK_FILE
            )
        } catch (_: Exception) {
            Toast.makeText(this, "Не удалось выбрать фото", Toast.LENGTH_LONG).show()
            finishUpload(null)
        }
    }

    /* Камера вызывается только после разрешения пользователя. */
    private fun requestCameraForPhoto() {
        if (checkSelfPermission(Manifest.permission.CAMERA) ==
            PackageManager.PERMISSION_GRANTED
        ) {
            launchPhotoCamera()
        } else {
            requestPermissions(
                arrayOf(Manifest.permission.CAMERA),
                PHOTO_PERMISSION
            )
        }
    }

    private fun launchPhotoCamera() {
        try {
            val directory = File(cacheDir, "camera")
            if (!directory.exists()) {
                directory.mkdirs()
            }

            val file = File.createTempFile("madeit_", ".jpg", directory)

            val uri = FileProvider.getUriForFile(
                this,
                "$packageName.fileprovider",
                file
            )

            cameraUri = uri

            val intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE).apply {
                putExtra(MediaStore.EXTRA_OUTPUT, uri)
                clipData = ClipData.newUri(contentResolver, "photo", uri)

                addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }

            startActivityForResult(intent, TAKE_PHOTO)
        } catch (_: Exception) {
            Toast.makeText(
                this,
                "Не удалось открыть камеру",
                Toast.LENGTH_LONG
            ).show()

            finishUpload(null)
        }
    }

    private fun finishUpload(value: Array<Uri>?) {
        val callback = uploadCallback
        uploadCallback = null
        cameraUri = null
        callback?.onReceiveValue(value)
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)

        if (requestCode == PHOTO_PERMISSION) {
            if (grantResults.isNotEmpty() &&
                grantResults[0] == PackageManager.PERMISSION_GRANTED
            ) {
                launchPhotoCamera()
            } else {
                Toast.makeText(
                    this,
                    "Разрешение на камеру не предоставлено",
                    Toast.LENGTH_LONG
                ).show()

                finishUpload(null)
            }
        }
    }

    override fun onActivityResult(
        requestCode: Int,
        resultCode: Int,
        data: Intent?
    ) {
        if (requestCode == TAKE_PHOTO) {
            val uri = cameraUri

            if (resultCode == RESULT_OK && uri != null) {
                finishUpload(arrayOf(uri))
            } else {
                finishUpload(null)
            }

            return
        }

        if (requestCode == PICK_FILE) {
            val values = if (resultCode == RESULT_OK) {
                WebChromeClient.FileChooserParams.parseResult(resultCode, data)
            } else {
                null
            }

            finishUpload(values)
            return
        }

        val scanResult = IntentIntegrator.parseActivityResult(
            requestCode,
            resultCode,
            data
        )

        if (scanResult != null) {
            val contents = scanResult.contents

            if (contents == null) {
                web.evaluateJavascript(
                    "window.__madeitScanCallback = null;",
                    null
                )
            } else {
                deliverBarcode(contents)
            }

            return
        }

        super.onActivityResult(requestCode, resultCode, data)
    }

    /*
     * Загрузка HTML через HTTPS и сохранение последней успешной копии.
     * Сертификат проверяется штатно; ошибки TLS не обходятся.
     */
    private fun fetchHomeOrCache(uri: Uri): WebResourceResponse? {
        var connection: HttpsURLConnection? = null

        try {
            connection = URL(uri.toString()).openConnection() as HttpsURLConnection
            connection.requestMethod = "GET"
            connection.connectTimeout = 4000
            connection.readTimeout = 6000
            connection.instanceFollowRedirects = false
            connection.setRequestProperty("Accept", "text/html")
            connection.setRequestProperty("Accept-Encoding", "identity")

            val status = connection.responseCode

            if (status == 502 || status == 503 || status == 504) {
                return cachedResponse()
            }

            if (status != 200) return null

            val contentType = connection.contentType ?: ""

            if (!contentType.startsWith("text/html", ignoreCase = true)) {
                return null
            }

            val body = readLimited(connection.inputStream)

            val headers = HashMap<String, String>()
            val names = listOf(
                "Content-Security-Policy",
                "Referrer-Policy",
                "X-Frame-Options",
                "X-Content-Type-Options",
                "Permissions-Policy"
            )

            for (name in names) {
                val value = connection.getHeaderField(name)
                if (!value.isNullOrBlank()) {
                    headers[name] = value
                }
            }

            headers["Cache-Control"] = "no-store"

            val text = String(body, Charsets.UTF_8)

            if (text.contains("id=\"root\"") || text.contains("id='root'")) {
                saveCachedPage(body, headers)
            }

            return pageResponse(body, headers)
        } catch (_: SSLException) {
            /*
             * Если проблема в сертификате, сохранённая страница
             * не используется для обхода проверки TLS.
             */
            return null
        } catch (_: IOException) {
            return cachedResponse()
        } catch (_: Exception) {
            return null
        } finally {
            connection?.disconnect()
        }
    }

    private fun readLimited(input: InputStream): ByteArray {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(8192)

        input.use { source ->
            while (true) {
                val count = source.read(buffer)

                if (count < 0) break
                if (count == 0) continue

                if (output.size() + count > MAX_HTML_BYTES) {
                    throw IOException("HTML is too large")
                }

                output.write(buffer, 0, count)
            }
        }

        return output.toByteArray()
    }

    private fun pageResponse(
        body: ByteArray,
        headers: Map<String, String>
    ): WebResourceResponse {
        return WebResourceResponse(
            "text/html",
            "UTF-8",
            200,
            "OK",
            HashMap(headers),
            ByteArrayInputStream(body)
        )
    }

    private fun saveCachedPage(
        body: ByteArray,
        headers: Map<String, String>
    ) {
        try {
            val headerObject = JSONObject()

            for ((name, value) in headers) {
                headerObject.put(name, value)
            }

            val objectToSave = JSONObject()
            objectToSave.put(
                "html",
                Base64.encodeToString(body, Base64.NO_WRAP)
            )
            objectToSave.put("headers", headerObject)

            val bytes = objectToSave.toString().toByteArray(Charsets.UTF_8)

            synchronized(cacheLock) {
                val stream = htmlCache.startWrite()

                try {
                    stream.write(bytes)
                    htmlCache.finishWrite(stream)
                } catch (error: Exception) {
                    htmlCache.failWrite(stream)
                }
            }
        } catch (_: Exception) {
            // При ошибке сохранения сайт продолжит работать онлайн.
        }
    }

    private fun cachedResponse(): WebResourceResponse? {
        return try {
            val raw = synchronized(cacheLock) {
                htmlCache.readFully()
            }

            if (raw.size > MAX_HTML_BYTES * 2) return null

            val saved = JSONObject(String(raw, Charsets.UTF_8))
            val body = Base64.decode(saved.getString("html"), Base64.DEFAULT)

            if (body.isEmpty() || body.size > MAX_HTML_BYTES) return null

            val headers = HashMap<String, String>()
            val savedHeaders = saved.optJSONObject("headers")

            if (savedHeaders != null) {
                val keys = savedHeaders.keys()

                while (keys.hasNext()) {
                    val name = keys.next()
                    headers[name] = savedHeaders.optString(name, "")
                }
            }

            runOnUiThread {
                Toast.makeText(
                    this,
                    "Нет связи с сервером: открыта сохранённая страница",
                    Toast.LENGTH_LONG
                ).show()
            }

            pageResponse(body, headers)
        } catch (_: Exception) {
            null
        }
    }

    override fun onBackPressed() {
        if (web.canGoBack()) {
            web.goBack()
        } else {
            moveTaskToBack(true)
        }
    }

    override fun onDestroy() {
        finishUpload(null)
        web.stopLoading()
        web.destroy()
        super.onDestroy()
    }
}
'''
}


def main():
    for relative_path, content in FILES.items():
        destination = ROOT / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content.lstrip("\n"), encoding="utf-8")
        print("Создан:", destination)

    print("Исходники Android готовы к сборке.")


if __name__ == "__main__":
    main()
