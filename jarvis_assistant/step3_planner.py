"""Step 3: Action Planner — converts an Intent into executable steps."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from .step2_intent import Intent


@dataclass
class PlanStep:
    op: str
    args: Dict[str, Any] = field(default_factory=dict)
    description: str = ""


class ActionPlanner:
    """Builds a deterministic step-by-step execution plan."""

    def plan(self, intent: Intent) -> List[PlanStep]:
        if intent.action == "open_whatsapp_chat" and intent.query:
            return [
                PlanStep(op="launch_app", args={"app": "whatsapp"}, description="Open WhatsApp"),
                PlanStep(
                    op="open_chat",
                    args={"contact": intent.query},
                    description=f"Open chat with {intent.query}",
                ),
            ]

        if intent.action == "send_message":
            return [PlanStep(op="send_message", description="Send message")]

        if intent.action == "play_current":
            return [PlanStep(op="play_current", description="Play selected video")]

        if intent.action == "search_video" and intent.query:
            return [
                PlanStep(op="search_video", args={"query": intent.query}, description=f"Search video: {intent.query}")
            ]

        if intent.action == "open_app" and intent.target:
            return [
                PlanStep(
                    op="launch_app",
                    args={"app": intent.target},
                    description=f"Open {intent.target}",
                )
            ]

        if intent.action in {"open_and_ask", "open_and_search"} and intent.target and intent.query:
            return [
                PlanStep(
                    op="launch_app",
                    args={"app": intent.target},
                    description=f"Open {intent.target}",
                ),
                PlanStep(
                    op="focus_input",
                    args={"app": intent.target},
                    description=f"Focus input box in {intent.target}",
                ),
                PlanStep(
                    op="type_text",
                    args={"text": intent.query},
                    description=f"Type: {intent.query}",
                ),
                PlanStep(
                    op="submit",
                    args={"app": intent.target},
                    description="Submit query",
                ),
            ]

        if intent.action in {"setting_on", "setting_off"} and intent.target:
            state = intent.action.endswith("_on")
            return [
                PlanStep(
                    op="set_setting",
                    args={"setting": intent.target, "enabled": state},
                    description=f"Turn {'on' if state else 'off'} {intent.target}",
                )
            ]

        if intent.action == "call" and intent.target:
            return [
                PlanStep(
                    op="call_contact",
                    args={"contact": intent.target},
                    description=f"Call {intent.target}",
                )
            ]

        if intent.action == "calculate" and intent.query:
            return [
                PlanStep(
                    op="launch_app",
                    args={"app": "calculator"},
                    description="Open calculator",
                ),
                PlanStep(
                    op="calculate",
                    args={"expr": intent.query},
                    description=f"Calculate: {intent.query}",
                ),
            ]

        if intent.action == "check_battery":
            return [PlanStep(op="check_battery", description="Check battery level")]

        if intent.action == "check_time":
            return [PlanStep(op="check_time", description="Check current time")]

        if intent.action == "set_timer" and intent.query:
            return [PlanStep(op="set_timer", args={"minutes": int(intent.query)}, description=f"Set {intent.query} min timer")]

        if intent.action == "volume" and intent.query:
            return [PlanStep(op="volume", args={"mode": intent.query}, description=f"Volume {intent.query}")]

        if intent.action == "brightness" and intent.query:
            return [PlanStep(op="brightness", args={"mode": intent.query}, description=f"Brightness {intent.query}")]

        if intent.action == "media_control" and intent.query:
            return [PlanStep(op="media_control", args={"cmd": intent.query}, description=f"Media: {intent.query}")]

        if intent.action == "screenshot":
            return [PlanStep(op="screenshot", description="Take screenshot")]

        if intent.action == "set_alarm" and intent.query:
            return [PlanStep(op="set_alarm", args={"time": intent.query}, description=f"Set alarm for {intent.query}")]

        if intent.action == "open_notifications":
            return [PlanStep(op="open_notifications", description="Open notifications")]

        if intent.action == "type_text" and intent.query:
            return [
                PlanStep(
                    op="type_text",
                    args={"text": intent.query},
                    description=f"Type: {intent.query}",
                )
            ]

        if intent.action == "navigate_back":
            return [PlanStep(op="press_back", description="Navigate back")]

        if intent.action == "navigate_home":
            return [PlanStep(op="press_home", description="Navigate home")]

        return []
