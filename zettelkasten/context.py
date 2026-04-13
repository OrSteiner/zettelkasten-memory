"""
Context assembly engine — the core innovation for LLM usage.

Instead of:  [System prompt] + [ALL skills] + [ALL memories] + [User message]
We do:       [System prompt] + [Graph index] → parse intent → fetch relevant zettels

This keeps the agent's context window lean, focused, and topically rich.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .graph import GraphEngine
from .models import Index, Zettel, ZettelType
from .retrieve import RetrievalEngine, RetrievalResult
from .store import ZettelStore


@dataclass
class AssembledContext:
    """A context block ready to be injected into the agent's prompt."""
    sections: list[ContextSection] = field(default_factory=list)
    retrieval_results: list[RetrievalResult] = field(default_factory=list)

    @property
    def total_zettels(self) -> int:
        return sum(len(r.all_zettels) for r in self.retrieval_results)

    @property
    def token_estimate(self) -> int:
        return len(self.render()) // 4

    def render(self) -> str:
        """Render the assembled context as a string for the agent's prompt."""
        if not self.sections:
            return ""

        parts = ["# Zettelkasten Context\n"]
        for section in self.sections:
            parts.append(section.render())
        return "\n".join(parts)


@dataclass
class ContextSection:
    """A section of the assembled context."""
    heading: str
    zettels: list[Zettel] = field(default_factory=list)
    summary: str = ""

    def render(self) -> str:
        parts = [f"\n## {self.heading}\n"]
        if self.summary:
            parts.append(f"{self.summary}\n")
        for z in self.zettels:
            tags = f" [{', '.join(z.tags)}]" if z.tags else ""
            parts.append(f"### {z.title}{tags}")
            parts.append(z.body)
            if z.links:
                link_notes = [f"  - {l.context}" for l in z.links[:3]]
                parts.append("Connections: " + "; ".join(
                    l.context for l in z.links[:3]
                ))
            parts.append("")
        return "\n".join(parts)


class ContextAssembler:
    """
    Assembles context on the fly for each conversation turn.

    Flow:
    1. Start with minimal context (just the graph index for orientation)
    2. As user intent becomes clear, traverse the graph
    3. Pull in relevant zettels, skills, and structure notes
    4. Compose a focused context block

    This replaces the pattern of loading all memories into every conversation.
    """

    def __init__(self, store: ZettelStore, graph_engine: GraphEngine,
                 retrieval: RetrievalEngine) -> None:
        self.store = store
        self.graph_engine = graph_engine
        self.retrieval = retrieval

    def assemble_for_query(self, query: str,
                           max_tokens: int = 2000) -> AssembledContext:
        """
        Assemble context for a user query.

        Fetches only relevant zettels and composes them into
        a context block that fits within the token budget.
        """
        context = AssembledContext()

        # Retrieve relevant knowledge
        result = self.retrieval.recall(query, max_primary=5, max_context=3)
        context.retrieval_results.append(result)

        # Build sections from the retrieval result
        if result.structure_notes:
            context.sections.append(ContextSection(
                heading="Organized Knowledge",
                zettels=result.structure_notes,
                summary="Structure notes providing curated overviews of relevant topics.",
            ))

        if result.primary_zettels:
            context.sections.append(ContextSection(
                heading="Key Facts",
                zettels=result.primary_zettels,
            ))

        if result.context_zettels:
            context.sections.append(ContextSection(
                heading="Related Context",
                zettels=result.context_zettels,
                summary="Nearby knowledge from the graph neighborhood.",
            ))

        if result.skill_zettels:
            context.sections.append(ContextSection(
                heading="Available Capabilities",
                zettels=result.skill_zettels,
                summary="Agent skills relevant to this task.",
            ))

        # Trim to token budget
        self._trim_to_budget(context, max_tokens)

        return context

    def assemble_for_topics(self, topics: list[str],
                            max_tokens: int = 3000) -> AssembledContext:
        """
        Assemble context for multiple topics (e.g., when the conversation
        touches several areas).
        """
        context = AssembledContext()
        per_topic_budget = max_tokens // max(len(topics), 1)

        for topic in topics:
            result = self.retrieval.recall(topic, max_primary=3, max_context=2)
            context.retrieval_results.append(result)

            if result.all_zettels:
                context.sections.append(ContextSection(
                    heading=f"Topic: {topic}",
                    zettels=result.all_zettels[:5],
                ))

        self._trim_to_budget(context, max_tokens)
        return context

    def assemble_for_zettel(self, zettel_id: str,
                            max_tokens: int = 2000) -> AssembledContext:
        """Assemble context centered on a specific zettel and its neighborhood."""
        context = AssembledContext()

        result = self.retrieval.recall_neighborhood(zettel_id, hops=2)
        context.retrieval_results.append(result)

        if result.primary_zettels:
            context.sections.append(ContextSection(
                heading="Focus",
                zettels=result.primary_zettels,
            ))

        if result.context_zettels:
            context.sections.append(ContextSection(
                heading="Neighborhood",
                zettels=result.context_zettels,
            ))

        self._trim_to_budget(context, max_tokens)
        return context

    def get_index_summary(self) -> str:
        """
        Return a minimal index summary — this is all the agent starts with.
        Just enough to know what entry points exist.
        """
        index = self.store.load_index()
        if not index.entries:
            return "Zettelkasten is empty. No prior knowledge available."

        lines = ["## Knowledge Index\n"]
        lines.append("Available entry points into the knowledge graph:\n")
        for keyword, entry in sorted(index.entries.items()):
            lines.append(f"- **{keyword}**: {entry.note}")

        stats = self.graph_engine.stats()
        lines.append(f"\nGraph: {stats['total_nodes']} zettels, {stats['total_edges']} connections")

        return "\n".join(lines)

    # --- Budget Management ---

    def _trim_to_budget(self, context: AssembledContext, max_tokens: int) -> None:
        """Trim context sections to fit within the token budget."""
        while context.token_estimate > max_tokens and context.sections:
            # Remove zettels from the last section first
            last_section = context.sections[-1]
            if last_section.zettels:
                last_section.zettels.pop()
            if not last_section.zettels:
                context.sections.pop()
