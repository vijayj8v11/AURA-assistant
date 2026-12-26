"""Step 2: Meaning / Intent extraction from normalized text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class Intent:
    action: str
    target: Optional[str] = None
    query: Optional[str] = None
    raw_text: str = ""
    confidence: float = 1.0


class IntentExtractor:
    """Deterministic intent & slot extractor (no LLM required)."""

    def extract(self, corrected_text: str) -> Intent:
        text = corrected_text.strip().lower()
        if not text:
            return Intent(action="unknown", raw_text=corrected_text, confidence=0.0)

        # 1. Compound: "open whatsapp and open chat of <name>" or "open chat of <name>"
        m = re.match(r"^(?:open\s+whatsapp\s+and\s+)?open\s+chat\s+(?:of|with)\s+(.+)$", text)
        if m:
            return Intent(
                action="open_whatsapp_chat",
                target="whatsapp",
                query=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.95,
            )

        # 1b. Hindi/Hinglish: "whatsapp khol ke <name> ko message bhej do ki <msg>"
        m = re.match(
            r"^(?:whatsapp\s+khol\s+ke\s+)?(.+?)\s+ko\s+(?:message|sms)\s+(?:bhej\s+do|daalo|karo)\s+ki\s+(.+)$",
            text,
        )
        if m:
            return Intent(
                action="open_whatsapp_chat",
                target="whatsapp",
                query=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.95,
            )

        # 2. Send message: "send it" / "send"
        if text in {"send it", "send", "send message"}:
            return Intent(action="send_message", raw_text=corrected_text, confidence=0.95)

        # 3. Play current video: "play that video" / "play it"
        if text in {"play that video", "play it", "play video", "play"}:
            return Intent(action="play_current", raw_text=corrected_text, confidence=0.95)

        # 4. Search video: "search video of <query>" / "search its video of <query>"
        m = re.match(r"^search\s+(?:its\s+)?video\s+(?:of|for)\s+(.+)$", text)
        if m:
            return Intent(
                action="search_video",
                target="youtube",
                query=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.95,
            )

        # 5. Compound: "open <app> and ask <query>"
        m = re.match(r"^open\s+(\w+)\s+and\s+ask\s+(.+)$", text)
        if m:
            return Intent(
                action="open_and_ask",
                target=m.group(1),
                query=m.group(2).strip(),
                raw_text=corrected_text,
                confidence=0.95,
            )

        # 2. Compound: "open <app> and search <query>"
        m = re.match(r"^open\s+(\w+)\s+and\s+search\s+(.+)$", text)
        if m:
            return Intent(
                action="open_and_search",
                target=m.group(1),
                query=m.group(2).strip(),
                raw_text=corrected_text,
                confidence=0.95,
            )

        # 3. Turn on/off setting: "turn on wifi" / "turn off bluetooth"
        m = re.match(r"^turn\s+(on|off)\s+(.+)$", text)
        if m:
            return Intent(
                action=f"setting_{m.group(1)}",
                target=m.group(2).strip(),
                raw_text=corrected_text,
                confidence=0.95,
            )

        # Fast O(1) exact-match shortcut table for common daily actions
        shortcut_table = {
            "airplane mode on": ("setting_on", "airplane mode", None),
            "airplane mode off": ("setting_off", "airplane mode", None),
            "bluetooth on": ("setting_on", "bluetooth", None),
            "bluetooth off": ("setting_off", "bluetooth", None),
            "wifi on": ("setting_on", "wifi", None),
            "wifi off": ("setting_off", "wifi", None),
            "unmute": ("volume", None, "unmute"),
            "lock screen": ("navigate_home", None, None),
            "recent apps": ("open_notifications", None, None),
        }
        if text in shortcut_table:
            act, tgt, qry = shortcut_table[text]
            return Intent(action=act, target=tgt, query=qry, raw_text=corrected_text, confidence=0.95)

        if text in {"open notifications", "notifications"}:
            return Intent(action="open_notifications", raw_text=corrected_text, confidence=0.95)

        # 4. Open app: "open <app>" (supports multi-word like "youtube premium")
        m = re.match(r"^(?:open|launch|start)\s+(.+)$", text)
        if m:
            return Intent(
                action="open_app",
                target=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.95,
            )

        # 5. Call contact: "call <name>"
        m = re.match(r"^call\s+(.+)$", text)
        if m:
            return Intent(
                action="call",
                target=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.9,
            )

        # 6. Calculate: "calculate <expr>" or "calc <expr>"
        m = re.match(r"^(?:calculate|calc)\s+(.+)$", text)
        if m:
            return Intent(
                action="calculate",
                target="calculator",
                query=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.95,
            )

        # 7. Play media: "play <query>"
        m = re.match(r"^play\s+(.+)$", text)
        if m:
            return Intent(
                action="open_and_search",
                target="youtube",
                query=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.9,
            )

        # 8. Search web: "search <query>"
        m = re.match(r"^search\s+(.+)$", text)
        if m:
            return Intent(
                action="open_and_search",
                target="chrome",
                query=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.9,
            )

        # 9b. Indian family shortcuts: flashlight/torch, battery, time
        if any(k in text for k in ("torch jalao", "flashlight on", "torch on")):
            return Intent(action="setting_on", target="flashlight", raw_text=corrected_text, confidence=0.95)
        if any(k in text for k in ("torch band", "flashlight off", "torch off")):
            return Intent(action="setting_off", target="flashlight", raw_text=corrected_text, confidence=0.95)
        if any(k in text for k in ("battery", "charge")):
            return Intent(action="check_battery", raw_text=corrected_text, confidence=0.95)
        if any(k in text for k in ("time kya", "what time", "time batao")):
            return Intent(action="check_time", raw_text=corrected_text, confidence=0.95)

        # 9c. Developer / Gen Z shortcuts: timer & quick dev command
        m = re.match(r"^(?:set\s+)?timer\s+(\d+)\s*(?:min|mins|minutes?)$", text)
        if m:
            return Intent(action="set_timer", query=m.group(1), raw_text=corrected_text, confidence=0.95)

        # 9d. Global daily-life shortcuts: volume, brightness, media, screenshot, alarm, selfie
        if text in {"volume up", "increase volume", "louder"}:
            return Intent(action="volume", query="up", raw_text=corrected_text, confidence=0.95)
        if text in {"volume down", "decrease volume", "quieter"}:
            return Intent(action="volume", query="down", raw_text=corrected_text, confidence=0.95)
        if text in {"mute", "silent", "silent mode"}:
            return Intent(action="volume", query="mute", raw_text=corrected_text, confidence=0.95)
        if text in {"brightness up", "increase brightness"}:
            return Intent(action="brightness", query="up", raw_text=corrected_text, confidence=0.95)
        if text in {"brightness down", "decrease brightness"}:
            return Intent(action="brightness", query="down", raw_text=corrected_text, confidence=0.95)
        if text in {"pause", "pause music", "stop music", "resume", "next song", "previous song"}:
            return Intent(action="media_control", query=text, raw_text=corrected_text, confidence=0.95)
        if text in {"take screenshot", "screenshot"}:
            return Intent(action="screenshot", raw_text=corrected_text, confidence=0.95)
        if text in {"take selfie", "take a selfie"}:
            return Intent(action="open_app", target="camera", raw_text=corrected_text, confidence=0.95)
        m = re.match(r"^(?:set\s+)?alarm\s+(?:for\s+)?(.+)$", text)
        if m:
            return Intent(action="set_alarm", query=m.group(1).strip(), raw_text=corrected_text, confidence=0.95)
        if text in {"hotspot on", "turn on hotspot"}:
            return Intent(action="setting_on", target="hotspot", raw_text=corrected_text, confidence=0.95)
        if text in {"hotspot off", "turn off hotspot"}:
            return Intent(action="setting_off", target="hotspot", raw_text=corrected_text, confidence=0.95)
        if text in {"do not disturb", "dnd on"}:
            return Intent(action="setting_on", target="dnd", raw_text=corrected_text, confidence=0.95)
        if text in {"dnd off"}:
            return Intent(action="setting_off", target="dnd", raw_text=corrected_text, confidence=0.95)
        # Fast O(1) exact-match shortcut table for common daily actions
        shortcut_table = {
            "airplane mode on": ("setting_on", "airplane mode", None),
            "airplane mode off": ("setting_off", "airplane mode", None),
            "bluetooth on": ("setting_on", "bluetooth", None),
            "bluetooth off": ("setting_off", "bluetooth", None),
            "wifi on": ("setting_on", "wifi", None),
            "wifi off": ("setting_off", "wifi", None),
            "unmute": ("volume", None, "unmute"),
            "lock screen": ("navigate_home", None, None),
            "recent apps": ("open_notifications", None, None),
        }
        if text in shortcut_table:
            act, tgt, qry = shortcut_table[text]
            return Intent(action=act, target=tgt, query=qry, raw_text=corrected_text, confidence=0.95)

        if text in {"open notifications", "notifications"}:
            return Intent(action="open_notifications", raw_text=corrected_text, confidence=0.95)

        # 10. Type text: "type <text>"
        m = re.match(r"^type\s+(.+)$", text)
        if m:
            return Intent(
                action="type_text",
                query=m.group(1).strip(),
                raw_text=corrected_text,
                confidence=0.9,
            )

        # 7. Navigation: "go back" / "go home" / "home"
        if text in {"go back", "back"}:
            return Intent(action="navigate_back", raw_text=corrected_text, confidence=0.95)
        if text in {"go home", "home"}:
            return Intent(action="navigate_home", raw_text=corrected_text, confidence=0.95)

        return Intent(action="unknown", query=text, raw_text=corrected_text, confidence=0.2)
