"""
Zettelkasten-based LLM Agentic Memory System.

A heterarchical knowledge graph where the agent builds context on the fly
by traversing relevant zettels. User-centric: all atomic notes are user-approved.
"""

__version__ = "0.2.0"

from .agent import ZettelAgent
from .models import CardStatus
from .negotiate import CardSession, NegotiationEngine, Revision
from .triggers import TriggerDetector, TriggerSignal
