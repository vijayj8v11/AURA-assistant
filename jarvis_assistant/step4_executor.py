"""Step 4: Device Executors (Phone Emulator + Windows/ADB-ready interface)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .step3_planner import PlanStep


@dataclass
class ExecutionResult:
    success: bool
    executed_steps: List[str] = field(default_factory=list)
    failed_step: Optional[str] = None
    error_code: Optional[str] = None
    error_detail: Optional[str] = None
    output: Optional[str] = None


class PhoneEmulatorExecutor:
    """In-memory Android Phone Emulator for testing all 5 steps safely."""

    def __init__(self) -> None:
        self.installed_apps = {
            "gemini": {"has_input": True},
            "youtube": {"has_input": True},
            "youtube premium": {"has_input": True},
            "whatsapp": {"has_input": True},
            "bumble": {"has_input": False},
            "hinge": {"has_input": False},
            "chrome": {"has_input": True},
            "settings": {"has_input": False},
            "camera": {"has_input": False},
            "phone": {"has_input": False},
            "calculator": {"has_input": False},
        }
        self.contacts: List[str] = [
            "Mom",
            "Home",
            "Priyanshu",
            "Siddharth JNU",
            "Siddharth Office",
            "Siddharth Hostel",
        ]
        self.pending_contacts: List[str] = []
        self.active_chat: Optional[str] = None
        self.current_video: Optional[str] = None
        self.settings: Dict[str, bool] = {
            "wifi": False,
            "bluetooth": False,
            "flashlight": False,
            "airplane mode": False,
            "hotspot": False,
            "dnd": False,
        }
        self.current_app: Optional[str] = "home"
        self.input_focused: bool = False
        self.typed_buffer: str = ""
        self.history: List[str] = []

    def execute(self, plan: List[PlanStep]) -> ExecutionResult:
        if not plan:
            return ExecutionResult(
                success=False,
                error_code="EMPTY_PLAN",
                error_detail="No executable steps were generated for this command.",
            )

        executed: List[str] = []
        for step in plan:
            op = step.op
            args = step.args

            if op == "launch_app":
                app = str(args.get("app", "")).lower()
                if app not in self.installed_apps:
                    return ExecutionResult(
                        success=False,
                        executed_steps=executed,
                        failed_step=step.description,
                        error_code="APP_NOT_FOUND",
                        error_detail=f"App '{app}' is not installed on the phone.",
                    )
                self.current_app = app
                self.input_focused = False
                self.typed_buffer = ""
                executed.append(step.description)

            elif op == "focus_input":
                app = str(args.get("app", self.current_app or "")).lower()
                if self.current_app != app:
                    return ExecutionResult(
                        success=False,
                        executed_steps=executed,
                        failed_step=step.description,
                        error_code="APP_NOT_ACTIVE",
                        error_detail=f"Expected '{app}' to be active, but '{self.current_app}' is active.",
                    )
                if not self.installed_apps.get(app, {}).get("has_input"):
                    return ExecutionResult(
                        success=False,
                        executed_steps=executed,
                        failed_step=step.description,
                        error_code="NO_INPUT_BOX",
                        error_detail=f"App '{app}' has no text input box.",
                    )
                self.input_focused = True
                executed.append(step.description)

            elif op == "type_text":
                text = str(args.get("text", ""))
                self.typed_buffer = text
                executed.append(step.description)

            elif op == "submit":
                if self.current_app == "gemini":
                    response = f"[gemini] Answered '{self.typed_buffer}' (offline/emulator mode)"
                elif self.current_app == "youtube":
                    response = f"[youtube] Playing results for '{self.typed_buffer}'"
                elif self.current_app == "chrome":
                    response = f"[chrome] Search results for '{self.typed_buffer}'"
                else:
                    response = f"[{self.current_app}] Submitted: '{self.typed_buffer}'"
                self.history.append(response)
                executed.append(step.description)

            elif op == "calculate":
                expr = str(args.get("expr", "")).strip()
                allowed = set("0123456789+-*/(). %")
                if not expr or not all(ch in allowed for ch in expr):
                    return ExecutionResult(
                        success=False,
                        executed_steps=executed,
                        failed_step=step.description,
                        error_code="INVALID_EXPRESSION",
                        error_detail=f"Cannot safely evaluate '{expr}'.",
                    )
                try:
                    val = eval(expr, {"__builtins__": {}}, {})
                except Exception as exc:
                    return ExecutionResult(
                        success=False,
                        executed_steps=executed,
                        failed_step=step.description,
                        error_code="CALC_ERROR",
                        error_detail=str(exc),
                    )
                self.typed_buffer = f"{expr} = {val}"
                self.history.append(f"[calculator] {expr} = {val}")
                executed.append(step.description)

            elif op == "set_setting":
                setting = str(args.get("setting", "")).lower()
                enabled = bool(args.get("enabled", False))
                if setting not in self.settings:
                    return ExecutionResult(
                        success=False,
                        executed_steps=executed,
                        failed_step=step.description,
                        error_code="SETTING_NOT_FOUND",
                        error_detail=f"Unknown setting '{setting}'.",
                    )
                self.settings[setting] = enabled
                executed.append(step.description)

            elif op == "call_contact":
                contact = str(args.get("contact", "")).strip()
                matches = [c for c in self.contacts if contact.lower() in c.lower()]
                if len(matches) == 1:
                    self.pending_contacts = []
                    self.current_app = "phone"
                    self.history.append(f"Calling {matches[0]}...")
                elif len(matches) > 1:
                    self.pending_contacts = matches
                    self.current_app = "phone"
                    names = ", ".join(matches)
                    self.history.append(f"Which {contact} do you want to call? {names}")
                else:
                    self.pending_contacts = []
                    self.current_app = "phone"
                    self.history.append(f"Calling {contact}...")
                executed.append(step.description)

            elif op == "open_chat":
                contact = str(args.get("contact", "")).strip()
                self.active_chat = contact.title()
                self.history.append(f"[whatsapp] Opened chat with {self.active_chat}")
                executed.append(step.description)

            elif op == "send_message":
                if self.current_app != "whatsapp" or not self.active_chat:
                    return ExecutionResult(
                        success=False,
                        executed_steps=executed,
                        failed_step=step.description,
                        error_code="NO_ACTIVE_CHAT",
                        error_detail="Open a WhatsApp chat first before sending.",
                    )
                msg = self.typed_buffer or "(empty)"
                self.history.append(f"[whatsapp -> {self.active_chat}] Sent: '{msg}'")
                self.typed_buffer = ""
                executed.append(step.description)

            elif op == "search_video":
                query = str(args.get("query", "")).strip()
                if self.current_app not in {"youtube", "youtube premium"}:
                    self.current_app = "youtube premium"
                self.current_video = f"Latest: {query.title()}"
                self.history.append(f"[{self.current_app}] Found: {self.current_video}")
                executed.append(step.description)

            elif op == "play_current":
                if self.current_app not in {"youtube", "youtube premium"}:
                    self.current_app = "youtube premium"
                vid = self.current_video or "Selected Video"
                self.history.append(f"[{self.current_app}] Playing: {vid}")
                executed.append(step.description)

            elif op == "press_back":
                self.current_app = "home"
                executed.append(step.description)

            elif op == "press_home":
                self.current_app = "home"
                executed.append(step.description)

            elif op == "check_battery":
                self.history.append("Battery is at 84%")
                executed.append(step.description)

            elif op == "check_time":
                from datetime import datetime
                now = datetime.now().strftime("%I:%M %p")
                self.history.append(f"Current time is {now}")
                executed.append(step.description)

            elif op == "set_timer":
                mins = int(args.get("minutes", 1))
                self.history.append(f"Timer set for {mins} minutes")
                executed.append(step.description)

            elif op == "volume":
                mode = str(args.get("mode", "up"))
                self.history.append(f"Volume: {mode}")
                executed.append(step.description)

            elif op == "brightness":
                mode = str(args.get("mode", "up"))
                self.history.append(f"Brightness: {mode}")
                executed.append(step.description)

            elif op == "media_control":
                cmd = str(args.get("cmd", "pause"))
                self.history.append(f"Media: {cmd}")
                executed.append(step.description)

            elif op == "screenshot":
                self.history.append("Screenshot saved")
                executed.append(step.description)

            elif op == "set_alarm":
                t = str(args.get("time", ""))
                self.history.append(f"Alarm set for {t}")
                executed.append(step.description)

            elif op == "open_notifications":
                self.history.append("Notifications opened")
                executed.append(step.description)

            else:
                return ExecutionResult(
                    success=False,
                    executed_steps=executed,
                    failed_step=step.description,
                    error_code="UNSUPPORTED_OP",
                    error_detail=f"Unsupported operation '{op}'.",
                )

        return ExecutionResult(
            success=True,
            executed_steps=executed,
            output=self.history[-1] if self.history else "Done",
        )


class WindowsExecutor:
    """Lightweight Windows executor for launching apps."""

    APP_COMMANDS = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "chrome": "cmd /c start chrome",
        "settings": "cmd /c start ms-settings:",
    }

    def execute(self, plan: List[PlanStep]) -> ExecutionResult:
        if not plan:
            return ExecutionResult(
                success=False,
                error_code="EMPTY_PLAN",
                error_detail="No executable steps were generated.",
            )
        executed: List[str] = []
        for step in plan:
            if step.op == "launch_app":
                app = str(step.args.get("app", "")).lower()
                cmd = self.APP_COMMANDS.get(app)
                if not cmd:
                    return ExecutionResult(
                        success=False,
                        executed_steps=executed,
                        failed_step=step.description,
                        error_code="APP_NOT_FOUND",
                        error_detail=f"No Windows command mapped for '{app}'.",
                    )
                subprocess.Popen(cmd, shell=True)
                executed.append(step.description)
            else:
                return ExecutionResult(
                    success=False,
                    executed_steps=executed,
                    failed_step=step.description,
                    error_code="UNSUPPORTED_OP",
                    error_detail=f"WindowsExecutor does not support '{step.op}' yet.",
                )
        return ExecutionResult(success=True, executed_steps=executed, output="Executed on Windows")
