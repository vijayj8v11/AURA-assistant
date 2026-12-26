package com.vijay.jarvis

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.media.AudioManager
import android.media.ToneGenerator
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import java.util.Locale

class JarvisForegroundService : Service() {

    companion object {
        const val CHANNEL_ID = "jarvis_wake_channel"
        const val NOTIF_ID = 1001
        const val ACTION_STOP = "com.vijay.jarvis.STOP"
    }

    private var isRunning = false
    private lateinit var wakeName: String
    private var speechRecognizer: SpeechRecognizer? = null
    private var tts: TextToSpeech? = null
    private var pendingContacts: List<ContactMatch> = emptyList()
    private var awaitingPin = false
    private var awaitingCommand = false
    private lateinit var memory: AuraLearningMemory
    private val mainHandler = Handler(Looper.getMainLooper())

    override fun onCreate() {
        super.onCreate()
        memory = AuraLearningMemory(this)
        val prefs = getSharedPreferences("jarvis_prefs", Context.MODE_PRIVATE)
        wakeName = prefs.getString("wake_name", "Jarvis") ?: "Jarvis"
        tts = TextToSpeech(this) { status ->
            if (status == TextToSpeech.SUCCESS) tts?.language = Locale.US
        }
        createNotificationChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            isRunning = false
            mainHandler.post { speechRecognizer?.destroy() }
            stopForeground(STOP_FOREGROUND_REMOVE)
            stopSelf()
            return START_NOT_STICKY
        }

        if (!isRunning) {
            isRunning = true
            startForeground(NOTIF_ID, buildNotification())
            startWakeWordLoop()
        }
        // START_STICKY keeps the service alive even if swiped from Recent Tasks
        return START_STICKY
    }

    private fun startWakeWordLoop() {
        mainHandler.post {
            if (!SpeechRecognizer.isRecognitionAvailable(this)) return@post
            speechRecognizer?.destroy()
            speechRecognizer = SpeechRecognizer.createSpeechRecognizer(this).apply {
                setRecognitionListener(object : RecognitionListener {
                    override fun onReadyForSpeech(params: Bundle?) {}
                    override fun onBeginningOfSpeech() {}
                    override fun onRmsChanged(rmsdB: Float) {}
                    override fun onBufferReceived(buffer: ByteArray?) {}
                    override fun onEndOfSpeech() {}
                    override fun onPartialResults(partialResults: Bundle?) {}
                    override fun onEvent(eventType: Int, params: Bundle?) {}

                    override fun onError(error: Int) {
                        if (isRunning) {
                            mainHandler.postDelayed({ restartListening() }, 1500)
                        }
                    }

                    override fun onResults(results: Bundle?) {
                        val matches = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                        val spoken = matches?.firstOrNull()?.trim().orEmpty()
                        handleSpokenText(spoken)
                        if (isRunning) restartListening()
                    }
                })
            }
            restartListening()
        }
    }

    private fun restartListening() {
        if (!isRunning) return
        val am = getSystemService(Context.AUDIO_SERVICE) as AudioManager
        am.adjustStreamVolume(AudioManager.STREAM_NOTIFICATION, AudioManager.ADJUST_MUTE, 0)
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
        }
        speechRecognizer?.startListening(intent)
        mainHandler.postDelayed({
            am.adjustStreamVolume(AudioManager.STREAM_NOTIFICATION, AudioManager.ADJUST_UNMUTE, 0)
        }, 400)
    }

    private fun broadcastStatus(msg: String) {
        val intent = Intent("com.vijay.jarvis.STATUS").apply {
            putExtra("status", msg)
            setPackage(packageName)
        }
        sendBroadcast(intent)
    }

    private fun handleSpokenText(spoken: String) {
        if (spoken.isBlank()) return
        broadcastStatus("Heard: \"$spoken\"")
        val lower = spoken.lowercase().trim()
        val wake = wakeName.lowercase()

        // If waiting for PIN digits (e.g. "12345")
        if (awaitingPin) {
            val digits = lower.filter { it.isDigit() }
            if (digits.isNotEmpty()) {
                awaitingPin = false
                JarvisAccessibilityService.instance?.enterPin(digits)
                speak("Unlocked. What should I do now?")
                return
            }
        }

        // If waiting for contact disambiguation (e.g. "JNU" for "Siddharth JNU")
        if (pendingContacts.isNotEmpty()) {
            val picked = pendingContacts.firstOrNull { it.name.lowercase().contains(lower) }
            if (picked != null) {
                pendingContacts = emptyList()
                speak("Calling ${picked.name}")
                JarvisContacts.callNumber(this, picked.number)
                return
            }
        }

        val hasWake = lower.contains("hey $wake") || lower.contains("ok $wake")
        if (hasWake || awaitingCommand) {
            if (hasWake) playBeep()
            val command = lower
                .replace("hey $wake", "")
                .replace("ok $wake", "")
                .replace(Regex("^(can you|could you|please|will you)\\s+"), "")
                .trim(' ', '.', ',', '?', '!')
            if (command.isEmpty()) {
                awaitingCommand = true
                broadcastStatus("Listening for command...")
                speak("Yes?")
                return
            }
            awaitingCommand = false
            if (command.startsWith("open ")) {
                val target = command.removePrefix("open ").trim()
                if (target.startsWith("the chat of ") || target.startsWith("chat of ")) {
                    val person = target.removePrefix("the chat of ").removePrefix("chat of ").trim()
                    JarvisAccessibilityService.instance?.clickByText(person)
                } else if (target == "the updates" || target == "updates") {
                    JarvisAccessibilityService.instance?.clickByText("Updates")
                } else {
                    val resolved = memory.resolveAlias(target)
                    val ok = JarvisAccessibilityService.instance?.openAppByName(resolved)
                        ?: openAppFallback(resolved)
                    if (!ok) {
                        memory.logFailure(command, "APP_NOT_FOUND: $resolved")
                        broadcastStatus("App not found: $target")
                        speak("I could not find $target")
                    } else {
                        broadcastStatus("Opened $target")
                        mainHandler.postDelayed({
                            if (JarvisAccessibilityService.instance?.hasPinScreen() == true) {
                                awaitingPin = true
                                speak("What is the password?")
                            }
                        }, 600)
                    }
                }
            } else if (command.startsWith("send a message to ") || command.startsWith("message ")) {
                val rest = command.removePrefix("send a message to ").removePrefix("message ").trim()
                val parts = rest.split(" that ", limit = 2)
                if (parts.size == 2) {
                    val person = parts[0].trim()
                    val msg = parts[1].trim()
                    val acc = JarvisAccessibilityService.instance
                    acc?.clickByText(person)
                    mainHandler.postDelayed({
                        acc?.typeText(msg)
                        acc?.clickByText("Send")
                    }, 400)
                }
            } else if (command.startsWith("tap ") || command.startsWith("click ")) {
                val target = command.removePrefix("tap ").removePrefix("click ").trim()
                JarvisAccessibilityService.instance?.clickByText(target)
            } else if (command.startsWith("type ")) {
                val text = command.removePrefix("type ").trim()
                JarvisAccessibilityService.instance?.typeText(text)
            } else if (command == "scroll down") {
                JarvisAccessibilityService.instance?.scroll(true)
            } else if (command == "scroll up") {
                JarvisAccessibilityService.instance?.scroll(false)
            } else if (command == "go back" || command == "back") {
                JarvisAccessibilityService.instance?.goBack()
            } else if (command == "go home" || command == "home") {
                JarvisAccessibilityService.instance?.goHome()
            } else if (command.startsWith("call ")) {
                val target = command.removePrefix("call ").trim()
                val matches = JarvisContacts.findContacts(this, target)
                when {
                    matches.isEmpty() -> speak("No contact found for $target")
                    matches.size == 1 -> {
                        speak("Calling ${matches[0].name}")
                        JarvisContacts.callNumber(this, matches[0].number)
                    }
                    else -> {
                        pendingContacts = matches
                        val names = matches.take(4).joinToString(", ") { it.name }
                        speak("Which $target do you want to call? $names")
                    }
                }
            }
        }
    }

    private fun speak(text: String) {
        tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "jarvis_tts")
    }

    private fun openAppFallback(appName: String): Boolean {
        val pm = packageManager
        val intent = Intent(Intent.ACTION_MAIN, null).apply { addCategory(Intent.CATEGORY_LAUNCHER) }
        val apps = pm.queryIntentActivities(intent, 0)
        val match = apps.firstOrNull {
            it.loadLabel(pm).toString().equals(appName, ignoreCase = true)
        } ?: apps.firstOrNull {
            it.loadLabel(pm).toString().contains(appName, ignoreCase = true)
        } ?: return false
        val launch = pm.getLaunchIntentForPackage(match.activityInfo.packageName) ?: return false
        launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        startActivity(launch)
        return true
    }

    private fun playBeep() {
        val tone = ToneGenerator(AudioManager.STREAM_NOTIFICATION, 80)
        tone.startTone(ToneGenerator.TONE_PROP_BEEP, 150)
    }

    private fun buildNotification(): Notification {
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        return builder
            .setContentTitle("Jarvis Active")
            .setContentText("Listening for \"Hey $wakeName\"")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setOngoing(true)
            .build()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Jarvis Wake Listener",
                NotificationManager.IMPORTANCE_LOW
            )
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
