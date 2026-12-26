"""Minimal 2-Button Gemini-Style Voice UI for Jarvis."""

from __future__ import annotations

import json
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict

from .jarvis import JarvisAssistant
from .step4_executor import PhoneEmulatorExecutor

DB_PATH = str(Path(__file__).with_name("jarvis_memory.db"))
EMULATOR = PhoneEmulatorExecutor()
JARVIS = JarvisAssistant(executor=EMULATOR, db_path=DB_PATH)


def _init_settings() -> str:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    row = conn.execute("SELECT value FROM settings WHERE key='wake_name'").fetchone()
    if not row:
        conn.execute("INSERT INTO settings (key, value) VALUES ('wake_name', 'Jarvis')")
        conn.commit()
        name = "Jarvis"
    else:
        name = row[0]
    conn.close()
    JARVIS.normalizer.set_assistant_name(name)
    return name


def _save_wake_name(name: str) -> str:
    clean = name.strip() or "Jarvis"
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('wake_name', ?)", (clean,))
    conn.commit()
    conn.close()
    JARVIS.normalizer.set_assistant_name(clean)
    return clean


WAKE_NAME = _init_settings()

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Jarvis</title>
  <style>
    * { box-sizing: border-box; font-family: 'Segoe UI', system-ui, sans-serif; }
    body {
      margin: 0; min-height: 100vh; background: #050816; color: #f8fafc;
      display: flex; align-items: center; justify-content: center;
    }
    .app {
      width: 340px; height: 640px; background: #0b1120; border: 6px solid #1e293b;
      border-radius: 36px; padding: 28px 20px; display: flex; flex-direction: column;
      align-items: center; justify-content: center; position: relative;
      box-shadow: 0 24px 60px rgba(0,0,0,0.65);
    }
    .status {
      position: absolute; top: 28px; font-size: 13px; color: #94a3b8;
      text-align: center; padding: 0 16px;
    }
    .start-btn {
      width: 150px; height: 150px; border-radius: 50%; border: none;
      background: radial-gradient(circle at 30% 30%, #38bdf8, #0284c7);
      color: white; font-size: 20px; font-weight: 700; cursor: pointer;
      box-shadow: 0 0 30px rgba(56, 189, 248, 0.35);
      transition: transform 0.15s ease, box-shadow 0.2s ease;
    }
    .start-btn.active {
      background: radial-gradient(circle at 30% 30%, #34d399, #059669);
      box-shadow: 0 0 45px rgba(52, 211, 153, 0.6);
      transform: scale(1.04);
    }
    .settings-btn {
      position: absolute; bottom: 32px; background: transparent; border: 1px solid #334155;
      color: #cbd5e1; padding: 8px 18px; border-radius: 999px; font-size: 13px; cursor: pointer;
    }
    .settings-btn:hover { border-color: #64748b; color: #fff; }
    .modal {
      position: absolute; inset: 0; background: #0b1120; border-radius: 30px;
      padding: 28px 22px; display: none; flex-direction: column; gap: 14px;
    }
    .modal.open { display: flex; }
    .modal h3 { margin: 0; font-size: 18px; }
    .modal label { font-size: 13px; color: #94a3b8; }
    .modal input {
      padding: 10px 12px; border-radius: 10px; border: 1px solid #334155;
      background: #050816; color: #fff; font-size: 15px;
    }
    .save-btn {
      padding: 10px; border-radius: 10px; border: none; background: #0284c7;
      color: #fff; font-weight: 600; cursor: pointer;
    }
    .back-btn {
      padding: 10px; border-radius: 10px; border: 1px solid #334155;
      background: transparent; color: #cbd5e1; cursor: pointer; margin-top: auto;
    }
  </style>
</head>
<body>
  <div class="app">
    <div class="status" id="status">Tap Start to activate</div>
    <button class="start-btn" id="startBtn" onclick="toggleActive()">START</button>
    <button class="settings-btn" onclick="openSettings()">⚙️ Settings</button>

    <div class="modal" id="settingsModal">
      <h3>Settings</h3>
      <label for="wakeInput">Wake-up Name (Permanent)</label>
      <input id="wakeInput" type="text" placeholder="Jarvis" />
      <button class="save-btn" onclick="saveSettings()">Save</button>
      <button class="back-btn" onclick="closeSettings()">Back</button>
    </div>
  </div>

  <script>
    let active = false;
    let wakeName = "Jarvis";
    let recognition = null;

    function beep() {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = 880;
      gain.gain.value = 0.15;
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.15);
    }

    async function loadSettings() {
      const r = await fetch('/api/settings');
      const d = await r.json();
      wakeName = d.wake_name || "Jarvis";
      document.getElementById('wakeInput').value = wakeName;
    }

    function openSettings() { document.getElementById('settingsModal').classList.add('open'); }
    function closeSettings() { document.getElementById('settingsModal').classList.remove('open'); }

    async function saveSettings() {
      const val = document.getElementById('wakeInput').value.trim() || "Jarvis";
      const r = await fetch('/api/settings', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({wake_name: val})
      });
      const d = await r.json();
      wakeName = d.wake_name;
      closeSettings();
      if (active) {
        document.getElementById('status').textContent = `Listening for "Hey ${wakeName}"...`;
      }
    }

    function toggleActive() {
      active = !active;
      const btn = document.getElementById('startBtn');
      const status = document.getElementById('status');
      if (active) {
        btn.classList.add('active');
        btn.textContent = "ACTIVE";
        status.textContent = `Listening for "Hey ${wakeName}"...`;
        startListener();
      } else {
        btn.classList.remove('active');
        btn.textContent = "START";
        status.textContent = "Tap Start to activate";
        if (recognition) recognition.stop();
      }
    }

    function startListener() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) return;
      recognition = new SR();
      recognition.continuous = true;
      recognition.lang = 'en-US';
      recognition.onresult = async (e) => {
        const transcript = e.results[e.results.length - 1][0].transcript.trim();
        const lower = transcript.toLowerCase();
        if (lower.includes(`hey ${wakeName.toLowerCase()}`)) {
          beep();
          document.getElementById('status').textContent = `"${transcript}"`;
          const res = await fetch('/api/command', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({text: transcript})
          });
          const data = await res.json();
          if (data.reply && 'speechSynthesis' in window) {
            window.speechSynthesis.speak(new SpeechSynthesisUtterance(data.reply));
          }
        }
      };
      recognition.onend = () => { if (active) recognition.start(); };
      recognition.start();
    }

    loadSettings();
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/api/settings":
            self._send_json({"wake_name": JARVIS.normalizer.assistant_name.title()})
            return
        body = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        if self.path == "/api/settings":
            saved = _save_wake_name(data.get("wake_name", "Jarvis"))
            self._send_json({"wake_name": saved})
        elif self.path == "/api/command":
            resp = JARVIS.process_text(data.get("text", ""))
            self._send_json({"ok": resp.execution.success, "reply": resp.execution.output or "Done"})


def main(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = HTTPServer((host, port), Handler)
    print(f"Jarvis Minimal UI running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
