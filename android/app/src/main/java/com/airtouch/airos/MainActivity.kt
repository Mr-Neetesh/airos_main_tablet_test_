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
import com.google.mediapipe.framework.image.MediaImageBuilder
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.core.ImageProcessingOptions
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarker
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarkerResult
import java.util.concurrent.Executors
import kotlin.math.hypot

class MainActivity : AppCompatActivity() {
    private lateinit var preview: PreviewView
    private lateinit var status: TextView
    private val cameraExecutor = Executors.newSingleThreadExecutor()
    private var landmarker: HandLandmarker? = null
    private var lastTapAt = 0L
    private var pinching = false
    private var overlayStarted = false
    private var swipeAnchorX = Float.NaN
    private var swipeAnchorY = Float.NaN
    private var swipeAnchorAt = 0L
    private var lastSwipeAt = 0L

    private val cameraPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) startCamera() else status.text = "Camera permission is required."
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildUi()
        try {
            val base = BaseOptions.builder().setModelAssetPath("hand_landmarker.task").build()
            val options = HandLandmarker.HandLandmarkerOptions.builder()
                .setBaseOptions(base)
                .setRunningMode(RunningMode.IMAGE)
                .setNumHands(1)
                .setMinHandDetectionConfidence(0.65f)
                .setMinTrackingConfidence(0.65f)
                .setMinHandPresenceConfidence(0.65f)
                .build()
            landmarker = HandLandmarker.createFromOptions(this, options)
        } catch (error: Exception) {
            status.text = "Hand model could not load: ${error.message}"
            return
        }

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
            text = "Preparing on-device hand tracking…"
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
            text = "Show one hand to the front camera. Move your index fingertip to position the cursor; pinch thumb and index finger to tap. Accessibility permission is required for touch injection."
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
                    try {
                        val mpImage = MediaImageBuilder(mediaImage).build()
                        val imageOptions = ImageProcessingOptions.builder()
                            .setRotationDegrees(proxy.imageInfo.rotationDegrees)
                            .build()
                        val result: HandLandmarkerResult? = landmarker?.detect(mpImage, imageOptions)
                        val points = result?.landmarks()?.firstOrNull()
                        if (points == null || points.size <= 8) {
                            runOnUiThread { status.text = "No hand detected — show one hand to the camera." }
                            pinching = false
                        } else {
                            val index = points[8]
                            val thumb = points[4]
                            val screenWidth = resources.displayMetrics.widthPixels.toFloat()
                            val screenHeight = resources.displayMetrics.heightPixels.toFloat()
                            val screenX = (1f - index.x()).coerceIn(0f, 1f) * screenWidth
                            val screenY = index.y().coerceIn(0f, 1f) * screenHeight

                            // Open-palm swipe: use the palm centre as a deliberate navigation gesture.
                            val openHand = listOf(8 to 6, 12 to 10, 16 to 14, 20 to 18)
                                .all { (tip, pip) -> points[tip].y() < points[pip].y() }
                            val palmX = (points[0].x() + points[5].x() + points[9].x() +
                                points[13].x() + points[17].x()) / 5f
                            val palmY = (points[0].y() + points[5].y() + points[9].y() +
                                points[13].y() + points[17].y()) / 5f
                            val now = System.currentTimeMillis()
                            if (openHand && now - lastSwipeAt > 900L) {
                                if (swipeAnchorX.isNaN() || now - swipeAnchorAt > 450L) {
                                    swipeAnchorX = palmX
                                    swipeAnchorY = palmY
                                    swipeAnchorAt = now
                                } else {
                                    val dx = palmX - swipeAnchorX
                                    val dy = palmY - swipeAnchorY
                                    if (hypot(dx, dy) > 0.22f) {
                                        val fromX = (1f - swipeAnchorX).coerceIn(0f, 1f) * screenWidth
                                        val fromY = swipeAnchorY.coerceIn(0f, 1f) * screenHeight
                                        val toX = (1f - palmX).coerceIn(0f, 1f) * screenWidth
                                        val toY = palmY.coerceIn(0f, 1f) * screenHeight
                                        AirOsAccessibilityService.instance?.swipe(fromX, fromY, toX, toY, 280L)
                                        lastSwipeAt = now
                                        swipeAnchorX = Float.NaN
                                        runOnUiThread { status.text = "Open-palm swipe detected." }
                                    }
                                }
                            } else if (!openHand) {
                                swipeAnchorX = Float.NaN
                            }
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
                            val pinchRatio = hypot(index.x() - thumb.x(), index.y() - thumb.y())
                            val isPinching = pinchRatio < 0.055f
                            if (isPinching && !pinching && now - lastTapAt > 600L) {
                                AirOsAccessibilityService.instance?.tapAt(screenX, screenY)
                                lastTapAt = now
                                runOnUiThread { status.text = "Pinch detected — tap sent if accessibility is enabled." }
                            } else {
                                runOnUiThread { status.text = "Hand tracked — move index; pinch to tap." }
                            }
                            pinching = isPinching
                        }
                    } catch (error: Exception) {
                        runOnUiThread { status.text = "Tracking error: ${error.message}" }
                    } finally {
                        proxy.close()
                    }
                }
            }
            provider.unbindAll()
            provider.bindToLifecycle(this, CameraSelector.DEFAULT_FRONT_CAMERA, previewUseCase, analysis)
        }, ContextCompat.getMainExecutor(this))
    }

    override fun onDestroy() {
        super.onDestroy()
        cameraExecutor.shutdown()
        landmarker?.close()
        if (overlayStarted) stopService(Intent(this, CursorOverlayService::class.java))
    }
}
