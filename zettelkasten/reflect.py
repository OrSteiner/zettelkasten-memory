"""
Reflection engine — pattern recognition and emergent insight detection.

Analyzes the knowledge graph for:
- Cross-domain patterns (same idea appearing in multiple contexts)
- Contradictions (conflicting zettels)
- Gaps (incomplete trains of thought)
- Synthesis opportunities (multiple zettels that could be unified)

All reflections are proposed to the user, never auto-committed.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .graph import GraphEngine
from .models import EdgeType, Zettel, ZettelStatus, ZettelType
from .store import ZettelStore


@dataclass
class Insight:
    """An emergent insight discovered through graph analysis."""
    insight_type: str        # pattern | contradiction | gap | synthesis
    title: str
    description: str
    involved_zettel_ids: list[str] = field(default_factory=list)
    proposed_action: str = ""
    confidence: float = 0.0  # 0-1, how confident is the system in this insight


class ReflectionEngine:
    """
    Periodic analysis of the knowledge graph to surface emergent patterns.

    This is where the Zettelkasten becomes a "thinking partner" —
    the graph reveals connections the user hasn't explicitly noticed.
    """

    def __init__(self, store: ZettelStore, graph_engine: GraphEngine) -> None:
        self.store = store
        self.graph_engine = graph_engine

    def reflect(self) -> list[Insight]:
        """Run all reflection analyses and return discovered insights."""
        insights = []
        insights.extend(self._find_cross_domain_patterns())
        insights.extend(self._find_contradictions())
        insights.extend(self._find_gaps())
        insights.extend(self._find_synthesis_opportunities())
        # Sort by confidence
        insights.sort(key=lambda i: i.confidence, reverse=True)
        return insights

    # --- Cross-Domain Patterns ---

    def _find_cross_domain_patterns(self) -> list[Insight]:
        """
        Find ideas that appear across multiple topic domains.
        These are often the most valuable insights — they reveal
        general principles hiding behind specific instances.
        """
        insights = []

        # Group zettels by tag domains
        tag_groups: dict[str, list[Zettel]] = defaultdict(list)
        for zettel in self.store.list_zettels(status=ZettelStatus.APPROVED):
            for tag in zettel.tags:
                tag_groups[tag].append(zettel)

        # Find zettels that bridge multiple tag groups
        bridge_zettels: dict[str, set[str]] = defaultdict(set)
        for zettel in self.store.list_zettels(status=ZettelStatus.APPROVED):
            # Check neighbors across tag domains
            neighbors = self.graph_engine.neighborhood(zettel.id, hops=1)
            neighbor_tags: set[str] = set()
            for nid in neighbors:
                n = self.store.load_zettel(nid)
                if n:
                    neighbor_tags.update(n.tags)

            # This zettel's tags
            own_tags = set(zettel.tags)

            # Tags from neighbors that aren't in this zettel's tags = cross-domain
            cross_tags = neighbor_tags - own_tags
            if cross_tags and own_tags:
                bridge_zettels[zettel.id] = cross_tags

        for zid, cross_tags in bridge_zettels.items():
            if len(cross_tags) >= 2:
                zettel = self.store.load_zettel(zid)
                if not zettel:
                    continue
                insights.append(Insight(
                    insight_type="pattern",
                    title=f"Cross-domain bridge: {zettel.title}",
                    description=(
                        f'"{zettel.title}" connects across domains: '
                        f'{", ".join(list(cross_tags)[:5])}. '
                        f"This might represent a general principle."
                    ),
                    involved_zettel_ids=[zid],
                    proposed_action="Consider creating a synthesis zettel capturing the general pattern",
                    confidence=min(0.3 + 0.1 * len(cross_tags), 0.85),
                ))

        return insights

    # --- Contradiction Detection ---

    def _find_contradictions(self) -> list[Insight]:
        """Find pairs of zettels connected by 'contradicts' edges."""
        insights = []

        for edge in self.graph_engine.graph.edges:
            if edge.edge_type != EdgeType.CONTRADICTS:
                continue

            source = self.store.load_zettel(edge.source)
            target = self.store.load_zettel(edge.target)
            if not source or not target:
                continue

            insights.append(Insight(
                insight_type="contradiction",
                title=f"Tension: {source.title} vs {target.title}",
                description=(
                    f'"{source.title}" contradicts "{target.title}". '
                    f"Context: {edge.context}"
                ),
                involved_zettel_ids=[edge.source, edge.target],
                proposed_action="Review both zettels — resolve the contradiction or create a synthesis",
                confidence=0.9,
            ))

        return insights

    # --- Gap Detection ---

    def _find_gaps(self) -> list[Insight]:
        """
        Find structure notes that reference zettels which don't exist,
        or trains of thought that seem to end abruptly.
        """
        insights = []

        # Check for dangling references in structure notes
        for sn in self.store.list_zettels(zettel_type=ZettelType.STRUCTURE):
            for link in sn.links:
                target = self.store.load_zettel(link.target)
                if not target:
                    insights.append(Insight(
                        insight_type="gap",
                        title=f"Missing zettel referenced by {sn.title}",
                        description=(
                            f'Structure note "{sn.title}" links to non-existent '
                            f'zettel {link.target}: "{link.context}"'
                        ),
                        involved_zettel_ids=[sn.id],
                        proposed_action="Create the missing zettel or remove the dangling link",
                        confidence=0.95,
                    ))

        # Check for dead-end trains of thought
        # (sequential edges that lead to nodes with no outgoing sequential edges)
        for edge in self.graph_engine.graph.edges:
            if edge.edge_type != EdgeType.SEQUENTIAL:
                continue
            outgoing_sequential = [
                e for e in self.graph_engine.graph.edges_from(edge.target)
                if e.edge_type == EdgeType.SEQUENTIAL
            ]
            if not outgoing_sequential:
                target = self.store.load_zettel(edge.target)
                if target and target.type == ZettelType.CONTENT:
                    insights.append(Insight(
                        insight_type="gap",
                        title=f"Train of thought ends at: {target.title}",
                        description=(
                            f'The sequential chain ending at "{target.title}" '
                            f"has no continuation. Is this train of thought complete?"
                        ),
                        involved_zettel_ids=[edge.target],
                        proposed_action="Continue the train of thought or mark it as complete",
                        confidence=0.4,
                    ))

        return insights

    # --- Synthesis Opportunities ---

    def _find_synthesis_opportunities(self) -> list[Insight]:
        """
        Find groups of zettels that share enough in common to warrant
        a higher-level synthesis — a new zettel capturing the pattern.
        """
        insights = []

        approved = self.store.list_zettels(status=ZettelStatus.APPROVED)
        content_zettels = [z for z in approved if z.type == ZettelType.CONTENT]

        # Find pairs with high text similarity that aren't already linked
        for i, z1 in enumerate(content_zettels):
            for z2 in content_zettels[i + 1:]:
                # Check if already linked
                linked = z2.id in z1.link_ids() or z1.id in z2.link_ids()
                if linked:
                    continue

                text1 = f"{z1.title} {z1.body}".lower()
                text2 = f"{z2.title} {z2.body}".lower()
                similarity = SequenceMatcher(None, text1, text2).ratio()

                if similarity > 0.5:
                    insights.append(Insight(
                        insight_type="synthesis",
                        title=f"Potential synthesis: {z1.title} + {z2.title}",
                        description=(
                            f'"{z1.title}" and "{z2.title}" are {similarity:.0%} similar '
                            f"but not linked. They may represent the same underlying idea."
                        ),
                        involved_zettel_ids=[z1.id, z2.id],
                        proposed_action=(
                            "Link them with context, or merge into a single zettel "
                            "if they capture the same idea"
                        ),
                        confidence=similarity,
                    ))

        return insights
