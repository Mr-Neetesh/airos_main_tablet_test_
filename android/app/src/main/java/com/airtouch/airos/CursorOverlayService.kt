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
    private var windowManager: WindowManager? = null
    private var cursorView: CursorView? = null

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        cursorView = CursorView()
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        ).apply { gravity = Gravity.TOP or Gravity.START }
        windowManager?.addView(cursorView, params)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val x = intent?.getFloatExtra("x", -1f) ?: -1f
        val y = intent?.getFloatExtra("y", -1f) ?: -1f
        if (x >= 0 && y >= 0) cursorView?.setPosition(x, y)
        return START_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        cursorView?.let { windowManager?.removeView(it) }
        cursorView = null
        super.onDestroy()
    }

    private class CursorView : View(AirOsAppContext.context) {
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(0, 220, 255)
            style = Paint.Style.STROKE
            strokeWidth = 4f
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
            if (px >= 0 && py >= 0) {
                canvas.drawCircle(px, py, 22f, paint)
                paint.style = Paint.Style.FILL
                canvas.drawCircle(px, py, 5f, paint)
                paint.style = Paint.Style.STROKE
            }
        }
    }
}
