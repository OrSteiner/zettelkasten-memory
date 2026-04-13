"""
Trigger detection for Memory Cards.

Detects moments when a Memory Card should be opened — either from
explicit user phrases or from conversation patterns. In Phase 1,
the LLM does most detection via SKILL.md prompt instructions;
this module provides programmatic helpers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .graph import GraphEngine
from .store import ZettelStore


_USER_TRIGGER_PHRASES = [
    "save this",
    "note this",
    "remember this",
    "capture this",
    "add to memory",
    "zettel this",
    "don't forget",
    "keep track of",
    "/card",
    "/save",
    "/note",
]


@dataclass
class TriggerSignal:
    """A signal that a Memory Card should be opened."""
    trigger_type: str        # "task_complete", "insight", "pattern", "user_request", "checkpoint"
    confidence: float        # 0-1
    suggested_title: str
    suggested_body: str
    suggested_tags: list[str] = field(default_factory=list)
    reason: str = ""


class TriggerDetector:
    """
    Detects moments when a Memory Card should be opened.

    In Phase 1, this is a lightweight helper. The LLM does most of the
    detection via prompt-level instructions in SKILL.md.
    """

    def __init__(self, store: ZettelStore, graph_engine: GraphEngine) -> None:
        self.store = store
        self.graph_engine = graph_engine

    def is_user_trigger(self, message: str) -> bool:
        """Check if a user message is an explicit card trigger."""
        message_lower = message.lower().strip()
        return any(phrase in message_lower for phrase in _USER_TRIGGER_PHRASES)

    def check_for_triggers(
        self, conversation_text: str, message_count: int
    ) -> list[TriggerSignal]:
        """
        Analyze conversation state for trigger signals.
        Returns signals ordered by confidence descending.
        """
        signals: list[TriggerSignal] = []

        # Checkpoint interval (every 5 messages)
        if message_count > 0 and message_count % 5 == 0:
            signals.append(TriggerSignal(
                trigger_type="checkpoint",
                confidence=0.4,
                suggested_title="",
                suggested_body="",
                reason=f"Checkpoint: {message_count} messages since session start",
            ))

        # Check for explicit user trigger phrases in the latest text
        if self.is_user_trigger(conversation_text):
            signals.append(TriggerSignal(
                trigger_type="user_request",
                confidence=1.0,
                suggested_title="",
                suggested_body="",
                reason="User explicitly requested memory capture",
            ))

        # Check for decision/conclusion language patterns
        conclusion_patterns = [
            r"\b(?:decided|decision|concluded|conclusion|takeaway)\b",
            r"\b(?:the key insight|the main point|importantly)\b",
            r"\b(?:we should|we need to|action item|next step)\b",
            r"\b(?:learned that|discovered that|found that|turns out)\b",
        ]
        for pattern in conclusion_patterns:
            if re.search(pattern, conversation_text, re.IGNORECASE):
                signals.append(TriggerSignal(
                    trigger_type="insight",
                    confidence=0.6,
                    suggested_title="",
                    suggested_body="",
                    reason=f"Conclusion language detected: {pattern}",
                ))
                break  # One insight signal is enough

        signals.sort(key=lambda s: s.confidence, reverse=True)
        return signals
