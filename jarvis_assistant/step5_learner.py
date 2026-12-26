"""Step 5: Self-Diagnosis & Learning Memory (SQLite-backed)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class Diagnosis:
    error_code: str
    root_cause: str
    suggested_fix: str
    auto_learned: bool = False


class LearningMemory:
    """Logs failures, diagnoses root causes, and stores learned aliases."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self.conn = sqlite3.connect(db_path)
        self._init_tables()

    def _init_tables(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS aliases (
                wrong_phrase TEXT PRIMARY KEY,
                right_phrase TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS failure_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                raw_text TEXT,
                corrected_text TEXT,
                error_code TEXT,
                root_cause TEXT,
                fix_applied TEXT
            )
            """
        )
        self.conn.commit()

    def get_aliases(self) -> Dict[str, str]:
        cur = self.conn.cursor()
        cur.execute("SELECT wrong_phrase, right_phrase FROM aliases")
        return {row[0]: row[1] for row in cur.fetchall()}

    def learn_alias(self, wrong_phrase: str, right_phrase: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO aliases (wrong_phrase, right_phrase) VALUES (?, ?)",
            (wrong_phrase.lower().strip(), right_phrase.lower().strip()),
        )
        self.conn.commit()

    def diagnose_and_record(
        self,
        raw_text: str,
        corrected_text: str,
        error_code: str,
        error_detail: str,
    ) -> Diagnosis:
        if error_code == "EMPTY_PLAN":
            root_cause = "The assistant did not recognize an actionable command."
            suggested_fix = "Rephrase or teach an alias (e.g. map this phrase to a known command)."
        elif error_code == "APP_NOT_FOUND":
            root_cause = f"Target app was not found ({error_detail})."
            suggested_fix = "Check app name or add a voice alias to the correct installed app."
        elif error_code == "SETTING_NOT_FOUND":
            root_cause = f"Requested setting is unknown ({error_detail})."
            suggested_fix = "Map the spoken setting name to a supported system setting."
        else:
            root_cause = error_detail or "Execution failed."
            suggested_fix = "Inspect the failed step and update the action recipe."

        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO failure_logs (raw_text, corrected_text, error_code, root_cause, fix_applied)
            VALUES (?, ?, ?, ?, ?)
            """,
            (raw_text, corrected_text, error_code, root_cause, suggested_fix),
        )
        self.conn.commit()

        return Diagnosis(
            error_code=error_code,
            root_cause=root_cause,
            suggested_fix=suggested_fix,
            auto_learned=False,
        )

    def close(self) -> None:
        self.conn.close()
