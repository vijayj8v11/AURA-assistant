"""Step 1: Voice preprocessing (AGC/noise gate) and sentence normalization."""

from __future__ import annotations

import array
import difflib
import re
from dataclasses import dataclass
from typing import Dict, List, Optional


DEFAULT_KNOWN_APPS = [
    "gemini",
    "youtube",
    "youtube premium",
    "whatsapp",
    "bumble",
    "hinge",
    "chrome",
    "settings",
    "camera",
    "phone",
    "messages",
    "maps",
    "spotify",
    "calculator",
    "notepad",
]

DEFAULT_TYPO_MAP: Dict[str, str] = {
    "gemni": "gemini",
    "gemeni": "gemini",
    "jemini": "gemini",
    "yutube": "youtube",
    "utube": "youtube",
    "wattsapp": "whatsapp",
    "whatsap": "whatsapp",
    "wether": "weather",
    "weathr": "weather",
    "chrom": "chrome",
    "setings": "settings",
    "camra": "camera",
    "calulator": "calculator",
    "notpad": "notepad",
    "pls": "",
    "please": "",
    "kindly": "",
    "uh": "",
    "um": "",
    "ah": "",
    "oh": "",
    "er": "",
    "erm": "",
    "hmm": "",
    "hm": "",
    "a": "",
    "i": "",
    "o": "",
    "like": "",
    "basically": "",
}


@dataclass
class NormalizedResult:
    raw_text: str
    corrected_text: str
    applied_fixes: List[str]


class AudioPreprocessor:
    """Lightweight Automatic Gain Control (AGC) for low-volume microphone input."""

    def __init__(self, target_peak: int = 20000, max_gain: float = 8.0) -> None:
        self.target_peak = target_peak
        self.max_gain = max_gain

    def boost_low_voice(self, pcm_samples: List[int]) -> List[int]:
        """Boost quiet 16-bit PCM samples without clipping."""
        if not pcm_samples:
            return []
        peak = max(abs(s) for s in pcm_samples)
        if peak == 0:
            return list(pcm_samples)
        gain = min(self.max_gain, self.target_peak / peak)
        if gain <= 1.0:
            return list(pcm_samples)
        boosted: List[int] = []
        for s in pcm_samples:
            val = int(s * gain)
            val = max(-32768, min(32767, val))
            boosted.append(val)
        return boosted

    def boost_pcm_bytes(self, pcm_bytes: bytes) -> bytes:
        """Boost raw 16-bit little-endian PCM bytes."""
        arr = array.array("h")
        arr.frombytes(pcm_bytes)
        boosted = self.boost_low_voice(list(arr))
        out = array.array("h", boosted)
        return out.tobytes()


class SentenceNormalizer:
    """Fixes misheard words, broken English, and applies learned aliases."""

    def __init__(
        self,
        known_apps: Optional[List[str]] = None,
        learned_aliases: Optional[Dict[str, str]] = None,
        assistant_name: str = "jarvis",
    ) -> None:
        self.known_apps = list(known_apps or DEFAULT_KNOWN_APPS)
        self.assistant_name = assistant_name.lower().strip() or "jarvis"
        self.typo_map: Dict[str, str] = dict(DEFAULT_TYPO_MAP)
        if learned_aliases:
            self.typo_map.update({k.lower(): v.lower() for k, v in learned_aliases.items()})

    def set_assistant_name(self, name: str) -> None:
        self.assistant_name = name.lower().strip() or "jarvis"

    def add_alias(self, wrong: str, right: str) -> None:
        self.typo_map[wrong.lower().strip()] = right.lower().strip()

    def normalize(self, raw_text: str) -> NormalizedResult:
        fixes: List[str] = []
        text = raw_text.strip().lower()
        # Strip wake word prefix like "hey jarvis", "ok vijay", "jarvis"
        wake_re = rf"^(?:hey|ok|hi)?\s*{re.escape(self.assistant_name)}[\s,.:!]*"
        text = re.sub(wake_re, "", text).strip()
        text = re.sub(r"[^\w\s+\-*/().]", " ", text)
        tokens = [t for t in text.split() if t]

        cleaned_tokens: List[str] = []
        for tok in tokens:
            if tok in self.typo_map:
                replacement = self.typo_map[tok]
                if replacement != tok:
                    fixes.append(f"{tok}->{replacement or '<removed>'}")
                if replacement:
                    cleaned_tokens.append(replacement)
                continue

            # Fuzzy match against known app names if token is close (skip action verbs)
            action_verbs = {"calculate", "calc", "open", "launch", "start", "search", "play", "turn", "call", "type", "message", "sms"}
            if tok not in self.known_apps and tok not in action_verbs and len(tok) >= 4:
                matches = difflib.get_close_matches(tok, self.known_apps, n=1, cutoff=0.78)
                if matches:
                    fixes.append(f"{tok}~>{matches[0]}")
                    cleaned_tokens.append(matches[0])
                    continue

            cleaned_tokens.append(tok)

        # Remove consecutive duplicate words (e.g. "open open whatsapp" -> "open whatsapp")
        deduped: List[str] = []
        for tok in cleaned_tokens:
            if not deduped or deduped[-1] != tok:
                deduped.append(tok)

        joined = " ".join(deduped)

        # Un-jumble reversed "<app> open" -> "open <app>"
        m_rev = re.match(r"^(\w+)\s+open$", joined)
        if m_rev and m_rev.group(1) in self.known_apps:
            joined = f"open {m_rev.group(1)}"

        # Hindi / Hinglish command normalization
        # "<name> ko call karo" -> "call <name>"
        m_hcall = re.match(r"^(.+?)\s+ko\s+call\s+(?:karo|kijiye|lagao)$", joined)
        if m_hcall:
            joined = f"call {m_hcall.group(1).strip()}"

        # "<app> kholo / khol do" -> "open <app>"
        m_hopen = re.match(r"^(.+?)\s+(?:kholo|khol\s+do|chalu\s+karo)$", joined)
        if m_hopen:
            joined = f"open {m_hopen.group(1).strip()}"

        # Complete common broken-English command structures
        # e.g. "open gemini ask weather" -> "open gemini and ask weather"
        joined = re.sub(
            r"\b(open\s+\w+)\s+(ask|search|type)\b",
            r"\1 and \2",
            joined,
        )
        # e.g. "wifi on" -> "turn on wifi"
        joined = re.sub(r"^(\w+)\s+(on|off)$", r"turn \2 \1", joined)

        return NormalizedResult(
            raw_text=raw_text,
            corrected_text=joined.strip(),
            applied_fixes=fixes,
        )
