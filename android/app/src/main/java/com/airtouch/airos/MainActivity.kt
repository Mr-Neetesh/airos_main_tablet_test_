package com.airtouch.airos

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.handdetection.HandDetection
import com.google.mlkit.vision.handdetection.HandDetectorOptions
import com.google.mlkit.vision.handdetection.HandLandmark
import java.util.concurrent.Executors
import kotlin.math.hypot

class MainActivity : AppCompatActivity() {
    private lateinit var preview: PreviewView
    private lateinit var status: TextView
    private val cameraExecutor = Executors.newSingleThreadExecutor()
    private val detector by lazy {
        HandDetection.getClient(
            HandDetectorOptions.Builder()
                .setPerformanceMode(HandDetectorOptions.PERFORMANCE_MODE_FAST)
                .setMinHandDetectionConfidence(0.65f)
                .setMinTrackingConfidence(0.65f)
                .build()
        )
    }
    private var lastTapAt = 0L
    private var pinching = false
    private var overlayStarted = false

    private val cameraPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) startCamera() else status.text = "Camera permission is required."
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildUi()
        if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            startCamera()
        } else cameraPermission.launch(Manifest.permission.CAMERA)
    }

    private fun buildUi() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(24, 28, 24, 20)
            setBackgroundColor(android.graphics.Color.rgb(7, 17, 31))
        }
        val title = TextView(this).apply {
            text = "AirOS 2.0"
            textSize = 30f
            setTextColor(android.graphics.Color.WHITE)
        }
        status = TextView(this).apply {
            text = "Starting camera…"
            textSize = 15f
            setTextColor(android.graphics.Color.LTGRAY)
            setPadding(0, 12, 0, 12)
        }
        preview = PreviewView(this).apply {
            scaleType = PreviewView.ScaleType.FILL_CENTER
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f
            )
        }
        val accessibility = Button(this).apply {
            text = "Enable AirOS gesture accessibility"
            setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        }
        val overlay = Button(this).apply {
            text = "Allow cursor overlay"
            setOnClickListener {
                startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
            }
        }
        val instructions = TextView(this).apply {
            text = "Keep AirOS open during testing. Enable the accessibility service and overlay permission to control other apps. Move your index fingertip to position the cursor; pinch thumb and index finger to tap."
            setTextColor(android.graphics.Color.LTGRAY)
            textSize = 13f
            setPadding(0, 10, 0, 0)
        }
        root.addView(title)
        root.addView(status)
        root.addView(preview)
        root.addView(accessibility)
        root.addView(overlay)
        root.addView(instructions)
        setContentView(root)
    }

    private fun startCamera() {
        val providerFuture = ProcessCameraProvider.getInstance(this)
        providerFuture.addListener({
            val provider = providerFuture.get()
            val previewUseCase = Preview.Builder().build().also {
                it.setSurfaceProvider(preview.surfaceProvider)
            }
            val analysis = ImageAnalysis.Builder()
                .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                .build()
            analysis.setAnalyzer(cameraExecutor) { proxy ->
                val mediaImage = proxy.image
                if (mediaImage == null) {
                    proxy.close()
                } else {
                    val input = InputImage.fromMediaImage(mediaImage, proxy.imageInfo.rotationDegrees)
                    detector.process(input)
                        .addOnSuccessListener { detectedHands ->
                            if (detectedHands.isEmpty()) {
                                runOnUiThread { status.text = "No hand detected — show one hand to the camera." }
                                pinching = false
                            } else {
                                val hand = detectedHands.first()
                                val index = hand.getLandmark(HandLandmark.INDEX_FINGER_TIP)
                                val thumb = hand.getLandmark(HandLandmark.THUMB_TIP)
                                val width = proxy.width.toFloat().coerceAtLeast(1f)
                                val height = proxy.height.toFloat().coerceAtLeast(1f)
                                val screenX = (1f - index.position.x / width).coerceIn(0f, 1f) *
                                    resources.displayMetrics.widthPixels
                                val screenY = (index.position.y / height).coerceIn(0f, 1f) *
                                    resources.displayMetrics.heightPixels

                                if (Settings.canDrawOverlays(this)) {
                                    val overlayIntent = Intent(this, CursorOverlayService::class.java)
                                    if (!overlayStarted) {
                                        startService(overlayIntent)
                                        overlayStarted = true
                                    }
                                    overlayIntent.putExtra("x", screenX)
                                    overlayIntent.putExtra("y", screenY)
                                    startService(overlayIntent)
                                }

                                val pinchRatio = hypot(
                                    index.position.x - thumb.position.x,
                                    index.position.y - thumb.position.y
                                ) / width
                                val isPinching = pinchRatio < 0.055f
                                val now = System.currentTimeMillis()
                                if (isPinching && !pinching && now - lastTapAt > 600L) {
                                    AirOsAccessibilityService.instance?.tapAt(screenX, screenY)
                                    lastTapAt = now
                                    runOnUiThread { status.text = "Air Tap — pinch detected." }
                                } else {
                                    runOnUiThread { status.text = "Hand tracked — move index; pinch to tap." }
                                }
                                pinching = isPinching
                            }
                        }
                        .addOnCompleteListener { proxy.close() }
                }
            }
            provider.unbindAll()
            provider.bindToLifecycle(this, CameraSelector.DEFAULT_FRONT_CAMERA, previewUseCase, analysis)
        }, ContextCompat.getMainExecutor(this))
    }

    override fun onDestroy() {
        super.onDestroy()
        cameraExecutor.shutdown()
        if (::preview.isInitialized) stopService(Intent(this, CursorOverlayService::class.java))
        if (this::class.java.desiredAssertionStatus()) Unit
    }
}
