"""
Retrieval engine — dynamic context assembly.

Instead of loading all memories into the agent's context, this engine
fetches only relevant zettels on the fly by traversing the knowledge graph.

Retrieval strategy (ordered by precision):
1. Index lookup → follow the best entry point
2. Graph walk → traverse 1-3 hops for neighborhood context
3. Skill discovery → match trigger patterns
4. Structure note synthesis → include organized overviews
5. Tag search → find by precise object tags
6. Full-text search → fallback grep
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .graph import GraphEngine, TraversalResult
from .models import EdgeType, Index, Zettel, ZettelStatus, ZettelType
from .store import ZettelStore


@dataclass
class RetrievalResult:
    """The assembled context from a retrieval operation."""
    primary_zettels: list[Zettel]         # Directly relevant zettels
    context_zettels: list[Zettel]         # Neighborhood context (linked zettels)
    skill_zettels: list[Zettel]           # Relevant agent capabilities
    structure_notes: list[Zettel]         # Applicable structure notes
    traversal: TraversalResult | None = None
    query: str = ""
    strategy_used: str = ""               # Which strategy yielded results

    @property
    def all_zettels(self) -> list[Zettel]:
        """All retrieved zettels in priority order (no duplicates)."""
        seen = set()
        result = []
        for z in (self.primary_zettels + self.structure_notes +
                  self.context_zettels + self.skill_zettels):
            if z.id not in seen:
                seen.add(z.id)
                result.append(z)
        return result

    def to_context_block(self) -> str:
        """Format the retrieval result as a context block for the agent's prompt."""
        if not self.all_zettels:
            return ""

        parts = []
        parts.append(f"## Retrieved Knowledge (query: {self.query})\n")

        if self.structure_notes:
            parts.append("### Organized Overviews")
            for z in self.structure_notes:
                parts.append(f"\n**{z.title}**\n{z.body}\n")

        if self.primary_zettels:
            parts.append("### Key Facts")
            for z in self.primary_zettels:
                tags_str = ", ".join(z.tags) if z.tags else ""
                parts.append(f"\n**{z.title}** [{tags_str}]\n{z.body}\n")

        if self.context_zettels:
            parts.append("### Related Context")
            for z in self.context_zettels:
                parts.append(f"\n**{z.title}**: {z.body[:200]}{'...' if len(z.body) > 200 else ''}\n")

        if self.skill_zettels:
            parts.append("### Available Capabilities")
            for z in self.skill_zettels:
                parts.append(f"\n**{z.title}**: {z.body[:150]}\n")

        return "\n".join(parts)

    @property
    def token_estimate(self) -> int:
        """Rough estimate of token count for the assembled context."""
        text = self.to_context_block()
        return len(text) // 4  # Rough approximation


class RetrievalEngine:
    """
    Multi-strategy retrieval engine for dynamic context assembly.

    Enters the graph through the best door and follows links —
    don't search for everything related, find the right neighborhood.
    """

    def __init__(self, store: ZettelStore, graph_engine: GraphEngine,
                 index: Index) -> None:
        self.store = store
        self.graph_engine = graph_engine
        self.index = index

    def recall(self, query: str, max_primary: int = 5,
               max_context: int = 5, max_depth: int = 2) -> RetrievalResult:
        """
        Main retrieval method — assembles context for a given query.

        Tries strategies in order of precision until sufficient results are found.
        """
        result = RetrievalResult(
            primary_zettels=[],
            context_zettels=[],
            skill_zettels=[],
            structure_notes=[],
            query=query,
        )

        # Strategy 1: Index lookup → graph walk
        index_results = self._via_index(query, max_depth)
        if index_results:
            result.strategy_used = "index+graph"
            self._populate_from_traversal(result, index_results, max_primary, max_context)

        # Strategy 2: Skill discovery
        skills = self.store.find_skills_by_trigger(query)
        result.skill_zettels = skills[:3]

        # Strategy 3: Tag search (if index didn't yield enough)
        if len(result.primary_zettels) < max_primary:
            tag_results = self._via_tags(query)
            for z in tag_results:
                if z.id not in {p.id for p in result.primary_zettels}:
                    result.primary_zettels.append(z)
                    if len(result.primary_zettels) >= max_primary:
                        break
            if tag_results and not result.strategy_used:
                result.strategy_used = "tags"

        # Strategy 4: Full-text search (fallback)
        if len(result.primary_zettels) < 2:
            text_results = self._via_fulltext(query)
            for z in text_results:
                if z.id not in {p.id for p in result.primary_zettels}:
                    result.primary_zettels.append(z)
                    if len(result.primary_zettels) >= max_primary:
                        break
            if text_results and not result.strategy_used:
                result.strategy_used = "fulltext"

        # Strategy 5: Find applicable structure notes
        result.structure_notes = self._find_structure_notes(result.primary_zettels)

        return result

    def recall_for_topic(self, topic: str, max_results: int = 10) -> RetrievalResult:
        """Simplified recall optimized for a single topic keyword."""
        return self.recall(topic, max_primary=max_results, max_context=3)

    def recall_neighborhood(self, zettel_id: str, hops: int = 2) -> RetrievalResult:
        """Retrieve everything in the neighborhood of a specific zettel."""
        result = RetrievalResult(
            primary_zettels=[],
            context_zettels=[],
            skill_zettels=[],
            structure_notes=[],
            query=f"neighborhood:{zettel_id}",
            strategy_used="neighborhood",
        )

        traversal = self.graph_engine.traverse_bfs(zettel_id, max_depth=hops)
        result.traversal = traversal

        for nid in traversal.zettel_ids:
            zettel = self.store.load_zettel(nid)
            if not zettel:
                continue
            if nid == zettel_id:
                result.primary_zettels.append(zettel)
            elif zettel.type == ZettelType.STRUCTURE:
                result.structure_notes.append(zettel)
            elif zettel.type == ZettelType.SKILL:
                result.skill_zettels.append(zettel)
            else:
                result.context_zettels.append(zettel)

        return result

    # --- Strategy implementations ---

    def _via_index(self, query: str, max_depth: int) -> TraversalResult | None:
        """Try the sparse register first — the most precise entry point."""
        matches = self.index.search(query)
        if not matches:
            return None

        # Use the first match as entry point
        entry = matches[0]
        return self.graph_engine.traverse_bfs(
            entry.entry_id, max_depth=max_depth
        )

    def _via_tags(self, query: str) -> list[Zettel]:
        """Search by tags. Split query into potential tag words."""
        words = query.lower().split()
        return self.store.search_by_tags(words)

    def _via_fulltext(self, query: str) -> list[Zettel]:
        """Full-text search as fallback."""
        return self.store.search_body(query)

    def _populate_from_traversal(self, result: RetrievalResult,
                                  traversal: TraversalResult,
                                  max_primary: int, max_context: int) -> None:
        """Load zettels from a traversal result and categorize them."""
        result.traversal = traversal

        for nid in traversal.zettel_ids:
            zettel = self.store.load_zettel(nid)
            if not zettel:
                continue

            depth = traversal.depth_map.get(nid, 99)

            if zettel.type == ZettelType.STRUCTURE:
                result.structure_notes.append(zettel)
            elif zettel.type == ZettelType.SKILL:
                result.skill_zettels.append(zettel)
            elif depth <= 1 and len(result.primary_zettels) < max_primary:
                result.primary_zettels.append(zettel)
            elif len(result.context_zettels) < max_context:
                result.context_zettels.append(zettel)

    def _find_structure_notes(self, primary: list[Zettel]) -> list[Zettel]:
        """Find structure notes relevant to the primary results."""
        if not primary:
            return []

        structure_notes = self.store.list_zettels(zettel_type=ZettelType.STRUCTURE)
        relevant = []

        primary_ids = {z.id for z in primary}
        primary_tags = set()
        for z in primary:
            primary_tags.update(t.lower() for t in z.tags)

        for sn in structure_notes:
            # Check if the structure note links to any primary result
            sn_link_ids = set(sn.link_ids())
            if sn_link_ids & primary_ids:
                relevant.append(sn)
                continue

            # Check tag overlap
            sn_tags = set(t.lower() for t in sn.tags)
            if sn_tags & primary_tags:
                relevant.append(sn)

        return relevant[:3]
