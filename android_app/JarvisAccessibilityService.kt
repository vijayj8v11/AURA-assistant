package com.vijay.jarvis

import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.os.Bundle
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

class JarvisAccessibilityService : AccessibilityService() {

    companion object {
        var instance: JarvisAccessibilityService? = null
    }

    private val appCache = mutableMapOf<String, String>()

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        refreshAppCache()
    }

    /** Pre-cache all installed launcher apps for instant O(1) lookup. */
    fun refreshAppCache() {
        appCache.clear()
        val pm = packageManager
        val intent = Intent(Intent.ACTION_MAIN, null).apply {
            addCategory(Intent.CATEGORY_LAUNCHER)
        }
        for (info in pm.queryIntentActivities(intent, 0)) {
            val label = info.loadLabel(pm).toString().lowercase().trim()
            appCache[label] = info.activityInfo.packageName
        }
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Screen state updates can be observed here when needed
    }

    override fun onInterrupt() {}

    override fun onDestroy() {
        super.onDestroy()
        instance = null
    }

    /** Open any installed app by its display name (e.g. "YouTube Premium", "WhatsApp"). */
    fun openAppByName(appName: String): Boolean {
        val pm = packageManager
        val intent = Intent(Intent.ACTION_MAIN, null).apply {
            addCategory(Intent.CATEGORY_LAUNCHER)
        }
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

    /** Find a clickable node by its visible text OR icon contentDescription and tap it. */
    fun clickByText(text: String): Boolean {
        val root = rootInActiveWindow ?: return false
        val nodes = root.findAccessibilityNodeInfosByText(text)
        for (node in nodes) {
            if (tapClickableParent(node)) return true
        }
        val descNode = findByContentDescription(root, text)
        if (descNode != null && tapClickableParent(descNode)) return true
        return false
    }

    private fun tapClickableParent(node: AccessibilityNodeInfo): Boolean {
        var target: AccessibilityNodeInfo? = node
        while (target != null) {
            if (target.isClickable) {
                return target.performAction(AccessibilityNodeInfo.ACTION_CLICK)
            }
            target = target.parent
        }
        return false
    }

    private fun findByContentDescription(node: AccessibilityNodeInfo, query: String): AccessibilityNodeInfo? {
        val desc = node.contentDescription?.toString()
        if (desc != null && desc.contains(query, ignoreCase = true)) return node
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            val found = findByContentDescription(child, query)
            if (found != null) return found
        }
        return null
    }

    /** Type text into the currently focused or first editable input box on screen. */
    fun typeText(text: String): Boolean {
        val root = rootInActiveWindow ?: return false
        val input = findEditableNode(root) ?: return false
        val args = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        }
        return input.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
    }

    private fun findEditableNode(node: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        if (node.isEditable) return node
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            val found = findEditableNode(child)
            if (found != null) return found
        }
        return null
    }

    /** Check if a PIN / password keypad is currently visible on screen. */
    fun hasPinScreen(): Boolean {
        val root = rootInActiveWindow ?: return false
        val hasDigits = root.findAccessibilityNodeInfosByText("1").isNotEmpty() &&
            root.findAccessibilityNodeInfosByText("2").isNotEmpty()
        return hasDigits
    }

    /** Tap each digit of a PIN/password on the screen. */
    fun enterPin(pin: String): Boolean {
        for (ch in pin) {
            if (ch.isDigit()) {
                if (!clickByText(ch.toString())) return false
            }
        }
        return true
    }

    fun scroll(forward: Boolean): Boolean {
        val root = rootInActiveWindow ?: return false
        val action = if (forward) {
            AccessibilityNodeInfo.ACTION_SCROLL_FORWARD
        } else {
            AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD
        }
        return root.performAction(action)
    }

    fun goBack(): Boolean = performGlobalAction(GLOBAL_ACTION_BACK)
    fun goHome(): Boolean = performGlobalAction(GLOBAL_ACTION_HOME)
}
