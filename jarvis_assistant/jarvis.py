"""Main Jarvis 5-Step Orchestrator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from .step1_voice import AudioPreprocessor, NormalizedResult, SentenceNormalizer
from .step2_intent import Intent, IntentExtractor
from .step3_planner import ActionPlanner, PlanStep
from .step4_executor import ExecutionResult, PhoneEmulatorExecutor
from .step5_learner import Diagnosis, LearningMemory


@dataclass
class JarvisResponse:
    normalized: NormalizedResult
    intent: Intent
    plan: List[PlanStep]
    execution: ExecutionResult
    diagnosis: Optional[Diagnosis] = None


class JarvisAssistant:
    """Connects all 5 steps into a single pipeline."""

    def __init__(
        self,
        executor: Optional[PhoneEmulatorExecutor] = None,
        db_path: str = ":memory:",
    ) -> None:
        self.audio = AudioPreprocessor()
        self.memory = LearningMemory(db_path=db_path)
        self.normalizer = SentenceNormalizer(learned_aliases=self.memory.get_aliases())
        self.extractor = IntentExtractor()
        self.planner = ActionPlanner()
        self.executor = executor or PhoneEmulatorExecutor()

    def process_text(self, raw_text: str) -> JarvisResponse:
        # Step 1: Normalize & complete sentence
        normalized = self.normalizer.normalize(raw_text)

        # If we are waiting for contact disambiguation (e.g. "JNU" for "Siddharth JNU")
        if getattr(self.executor, "pending_contacts", None):
            q = normalized.corrected_text.strip().lower()
            matches = [c for c in self.executor.pending_contacts if q in c.lower()]
            if len(matches) == 1:
                intent = self.extractor.extract(f"call {matches[0]}")
                plan = self.planner.plan(intent)
                execution = self.executor.execute(plan)
                return JarvisResponse(
                    normalized=normalized,
                    intent=intent,
                    plan=plan,
                    execution=execution,
                    diagnosis=None,
                )

        # Step 2: Extract meaning / intent
        intent = self.extractor.extract(normalized.corrected_text)

        # Step 3: Plan steps
        plan = self.planner.plan(intent)

        # Step 4: Execute
        execution = self.executor.execute(plan)

        # Step 5: Diagnose if failed
        diagnosis = None
        if not execution.success:
            diagnosis = self.memory.diagnose_and_record(
                raw_text=raw_text,
                corrected_text=normalized.corrected_text,
                error_code=execution.error_code or "UNKNOWN_ERROR",
                error_detail=execution.error_detail or "",
            )

        return JarvisResponse(
            normalized=normalized,
            intent=intent,
            plan=plan,
            execution=execution,
            diagnosis=diagnosis,
        )

    def teach_correction(self, wrong_phrase: str, right_phrase: str) -> None:
        """Store a correction in Step 5 memory and apply it immediately in Step 1."""
        self.memory.learn_alias(wrong_phrase, right_phrase)
        self.normalizer.add_alias(wrong_phrase, right_phrase)
