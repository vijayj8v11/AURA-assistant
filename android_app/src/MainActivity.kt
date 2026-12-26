package com.vijay.jarvis

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView

class MainActivity : Activity() {

    private lateinit var statusText: TextView
    private lateinit var startBtn: Button
    private var isActive = false

    private val statusReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            val msg = intent?.getStringExtra("status") ?: return
            statusText.text = msg
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val prefs = getSharedPreferences("jarvis_prefs", Context.MODE_PRIVATE)
        isActive = prefs.getBoolean("is_active", false)
        val wakeName = prefs.getString("wake_name", "Jarvis") ?: "Jarvis"

        val density = resources.displayMetrics.density
        val orbSize = (170 * density).toInt()

        val root = FrameLayout(this).apply {
            setBackgroundColor(Color.parseColor("#050816"))
            setPadding((24 * density).toInt(), (48 * density).toInt(), (24 * density).toInt(), (40 * density).toInt())
        }

        statusText = TextView(this).apply {
            textSize = 15f
            setTextColor(Color.parseColor("#94A3B8"))
            gravity = Gravity.CENTER
        }
        val statusParams = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.WRAP_CONTENT,
            Gravity.TOP or Gravity.CENTER_HORIZONTAL
        )
        root.addView(statusText, statusParams)

        startBtn = Button(this).apply {
            textSize = 20f
            isAllCaps = true
            setTextColor(Color.WHITE)
            setOnClickListener { toggleService() }
        }
        val orbParams = FrameLayout.LayoutParams(orbSize, orbSize, Gravity.CENTER)
        root.addView(startBtn, orbParams)

        val settingsBg = GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            cornerRadius = 999f
            setColor(Color.TRANSPARENT)
            setStroke((1.5f * density).toInt(), Color.parseColor("#334155"))
        }
        val settingsBtn = Button(this).apply {
            text = "Settings"
            textSize = 14f
            isAllCaps = false
            setTextColor(Color.parseColor("#CBD5E1"))
            background = settingsBg
            setPadding((24 * density).toInt(), (10 * density).toInt(), (24 * density).toInt(), (10 * density).toInt())
            setOnClickListener { showSettingsDialog() }
        }
        val settingsParams = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT,
            FrameLayout.LayoutParams.WRAP_CONTENT,
            Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL
        )
        root.addView(settingsBtn, settingsParams)

        setContentView(root)
        updateUi(wakeName)
        requestPermissionsIfNeeded()
        val filter = IntentFilter("com.vijay.jarvis.STATUS")
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(statusReceiver, filter, RECEIVER_NOT_EXPORTED)
        } else {
            registerReceiver(statusReceiver, filter)
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        unregisterReceiver(statusReceiver)
    }

    private fun toggleService() {
        val prefs = getSharedPreferences("jarvis_prefs", Context.MODE_PRIVATE)
        val wakeName = prefs.getString("wake_name", "Jarvis") ?: "Jarvis"
        isActive = !isActive
        prefs.edit().putBoolean("is_active", isActive).apply()

        val intent = Intent(this, JarvisForegroundService::class.java)
        if (isActive) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(intent)
            } else {
                startService(intent)
            }
        } else {
            intent.action = JarvisForegroundService.ACTION_STOP
            startService(intent)
        }
        updateUi(wakeName)
    }

    private fun updateUi(wakeName: String) {
        val orbDrawable = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            if (isActive) {
                colors = intArrayOf(Color.parseColor("#34D399"), Color.parseColor("#059669"))
            } else {
                colors = intArrayOf(Color.parseColor("#38BDF8"), Color.parseColor("#0284C7"))
            }
            gradientType = GradientDrawable.RADIAL_GRADIENT
            gradientRadius = 220f
        }
        startBtn.background = orbDrawable
        if (isActive) {
            startBtn.text = "ACTIVE"
            statusText.text = "Listening for \"Hey $wakeName\"..."
        } else {
            startBtn.text = "START"
            statusText.text = "Tap Start to activate"
        }
    }

    private fun showSettingsDialog() {
        val prefs = getSharedPreferences("jarvis_prefs", Context.MODE_PRIVATE)
        val current = prefs.getString("wake_name", "Jarvis") ?: "Jarvis"
        val input = EditText(this).apply { setText(current) }

        AlertDialog.Builder(this)
            .setTitle("Wake-up Name")
            .setView(input)
            .setPositiveButton("Save") { _, _ ->
                val newName = input.text.toString().trim().ifEmpty { "Jarvis" }
                prefs.edit().putString("wake_name", newName).apply()
                updateUi(newName)
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun requestPermissionsIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            val needed = mutableListOf<String>()
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.RECORD_AUDIO)
            }
            if (checkSelfPermission(Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.READ_CONTACTS)
            }
            if (checkSelfPermission(Manifest.permission.CALL_PHONE) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.CALL_PHONE)
            }
            if (Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
            ) {
                needed.add(Manifest.permission.POST_NOTIFICATIONS)
            }
            if (needed.isNotEmpty()) {
                requestPermissions(needed.toTypedArray(), 101)
            }
        }
    }
}
