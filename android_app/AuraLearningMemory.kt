package com.vijay.jarvis

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper

class AuraLearningMemory(context: Context) :
    SQLiteOpenHelper(context, "aura_memory.db", null, 1) {

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            "CREATE TABLE IF NOT EXISTS aliases (wrong_phrase TEXT PRIMARY KEY, right_phrase TEXT NOT NULL)"
        )
        db.execSQL(
            "CREATE TABLE IF NOT EXISTS failure_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, command TEXT, reason TEXT)"
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {}

    fun learnAlias(wrong: String, right: String) {
        val cv = ContentValues().apply {
            put("wrong_phrase", wrong.lowercase().trim())
            put("right_phrase", right.lowercase().trim())
        }
        writableDatabase.insertWithOnConflict("aliases", null, cv, SQLiteDatabase.CONFLICT_REPLACE)
    }

    fun resolveAlias(phrase: String): String {
        val key = phrase.lowercase().trim()
        readableDatabase.rawQuery(
            "SELECT right_phrase FROM aliases WHERE wrong_phrase = ?",
            arrayOf(key)
        ).use { cursor ->
            if (cursor.moveToFirst()) return cursor.getString(0)
        }
        return phrase
    }

    fun logFailure(command: String, reason: String) {
        val cv = ContentValues().apply {
            put("command", command)
            put("reason", reason)
        }
        writableDatabase.insert("failure_logs", null, cv)
    }
}
