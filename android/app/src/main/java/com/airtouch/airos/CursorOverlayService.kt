package com.airtouch.airos

import android.app.Service
import android.content.Intent
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.PixelFormat
import android.os.IBinder
import android.view.Gravity
import android.view.View
import android.view.WindowManager

class CursorOverlayService : Service() {
    private var manager: WindowManager? = null
    private var cursor: CursorView? = null

    override fun onCreate() {
        super.onCreate()
        manager = getSystemService(WINDOW_SERVICE) as WindowManager
        cursor = CursorView(this)
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        ).apply { gravity = Gravity.TOP or Gravity.START }
        manager?.addView(cursor, params)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val x = intent?.getFloatExtra("x", -1f) ?: -1f
        val y = intent?.getFloatExtra("y", -1f) ?: -1f
        if (x >= 0f && y >= 0f) cursor?.setPosition(x, y)
        return START_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        cursor?.let { manager?.removeView(it) }
        cursor = null
        super.onDestroy()
    }

    private class CursorView(context: android.content.Context) : View(context) {
        private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(0, 220, 255)
            style = Paint.Style.STROKE
            strokeWidth = 4f
        }
        private val dot = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(0, 220, 255)
            style = Paint.Style.FILL
        }
        private var px = -100f
        private var py = -100f

        fun setPosition(x: Float, y: Float) {
            px = x
            py = y
            postInvalidate()
        }

        override fun onDraw(canvas: Canvas) {
            super.onDraw(canvas)
            if (px >= 0f && py >= 0f) {
                canvas.drawCircle(px, py, 22f, ring)
                canvas.drawCircle(px, py, 5f, dot)
            }
        }
    }
}
