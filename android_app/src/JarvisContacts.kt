package com.vijay.jarvis

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.ContactsContract

data class ContactMatch(val name: String, val number: String)

object JarvisContacts {

    fun findContacts(context: Context, query: String): List<ContactMatch> {
        val results = mutableListOf<ContactMatch>()
        val seen = mutableSetOf<String>()
        val cursor = context.contentResolver.query(
            ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
            arrayOf(
                ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                ContactsContract.CommonDataKinds.Phone.NUMBER
            ),
            "${ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME} LIKE ?",
            arrayOf("%$query%"),
            null
        ) ?: return results

        cursor.use {
            val nameIdx = it.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME)
            val numIdx = it.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER)
            while (it.moveToNext()) {
                val name = it.getString(nameIdx) ?: continue
                val num = it.getString(numIdx) ?: continue
                val key = name.lowercase()
                if (seen.add(key)) {
                    results.add(ContactMatch(name, num))
                }
            }
        }
        return results
    }

    fun callNumber(context: Context, number: String) {
        val intent = Intent(Intent.ACTION_CALL).apply {
            data = Uri.parse("tel:$number")
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        try {
            context.startActivity(intent)
        } catch (_: SecurityException) {
            val dial = Intent(Intent.ACTION_DIAL).apply {
                data = Uri.parse("tel:$number")
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(dial)
        }
    }
}
