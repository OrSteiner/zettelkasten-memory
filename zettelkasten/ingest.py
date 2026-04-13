"""
Ingestion layer — creating new zettels with user approval.

The agent proposes zettels; the user approves, edits, or rejects them.
Nothing persists without user consent.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher

from .models import (
    Edge, EdgeStrength, EdgeType, GraphData, Link,
    Visibility, Zettel, ZettelStatus, ZettelType,
)
from .store import ZettelStore


def generate_id() -> str:
    """Generate a timestamp-based unique ID."""
    return datetime.now().strftime("%Y%m%d%H%M%S")


@dataclass
class ProposedZettel:
    """A zettel proposed by the agent, awaiting user approval."""
    zettel: Zettel
    suggested_links: list[LinkSuggestion] = field(default_factory=list)
    reasoning: str = ""  # Why the agent thinks this should be remembered


@dataclass
class LinkSuggestion:
    """A suggested link to an existing zettel, with explanation."""
    target_id: str
    target_title: str
    context: str                     # Why this connection matters
    edge_type: EdgeType = EdgeType.CONCEPTUAL
    strength: EdgeStrength = EdgeStrength.MODERATE
    confidence: float = 0.0          # How confident the agent is in this link (0-1)


class IngestEngine:
    """
    Handles the creation and proposal of new zettels.

    Flow: compose → find links → propose → (user approves) → persist
    """

    def __init__(self, store: ZettelStore) -> None:
        self.store = store

    def compose_zettel(
        self,
        title: str,
        body: str,
        tags: list[str] | None = None,
        source: str = "conversation",
        zettel_type: ZettelType = ZettelType.CONTENT,
        visibility: Visibility = Visibility.PRIVATE,
        trigger_patterns: list[str] | None = None,
    ) -> ProposedZettel:
        """
        Create a proposed zettel and discover potential links.

        The zettel starts in PROPOSED status. It must be approved by the user
        before it becomes permanent memory.
        """
        zettel_id = generate_id()

        zettel = Zettel(
            id=zettel_id,
            title=title,
            body=body,
            type=zettel_type,
            status=ZettelStatus.PROPOSED,
            tags=tags or [],
            source=source,
            visibility=visibility,
            trigger_patterns=trigger_patterns or [],
        )

        # Discover potential links to existing zettels
        suggested_links = self._discover_links(zettel)

        return ProposedZettel(
            zettel=zettel,
            suggested_links=suggested_links,
            reasoning=f"Proposed from {source}",
        )

    def approve(self, proposal: ProposedZettel,
                accepted_link_indices: list[int] | None = None) -> Zettel:
        """
        Approve a proposed zettel — persist it and update the graph.

        accepted_link_indices: which suggested links the user accepted.
                               None = accept all.
        """
        zettel = proposal.zettel
        zettel.status = ZettelStatus.APPROVED

        # Apply accepted links
        if accepted_link_indices is None:
            accepted = proposal.suggested_links
        else:
            accepted = [proposal.suggested_links[i] for i in accepted_link_indices
                       if i < len(proposal.suggested_links)]

        zettel.links = [
            Link(
                target=s.target_id,
                context=s.context,
                edge_type=s.edge_type,
                strength=s.strength,
            )
            for s in accepted
        ]

        # Persist
        self.store.save_zettel(zettel)

        # Update graph
        graph = self.store.load_graph()
        self.store.sync_zettel_to_graph(zettel, graph)
        self.store.save_graph(graph)

        return zettel

    def reject(self, proposal: ProposedZettel) -> None:
        """Reject a proposed zettel — nothing is persisted."""
        pass  # Nothing to do; the proposal is simply discarded

    def edit_and_approve(self, proposal: ProposedZettel,
                         new_title: str | None = None,
                         new_body: str | None = None,
                         new_tags: list[str] | None = None,
                         accepted_link_indices: list[int] | None = None) -> Zettel:
        """User edits the proposal before approving."""
        if new_title:
            proposal.zettel.title = new_title
        if new_body:
            proposal.zettel.body = new_body
        if new_tags is not None:
            proposal.zettel.tags = new_tags

        return self.approve(proposal, accepted_link_indices)

    # --- Link Discovery ---

    def discover_links(self, zettel: Zettel) -> list[LinkSuggestion]:
        """Find existing zettels that might relate to the given one."""
        return self._discover_links(zettel)

    def _discover_links(self, zettel: Zettel) -> list[LinkSuggestion]:
        """
        Find existing zettels that might relate to the new one.

        Uses multiple strategies:
        1. Tag overlap — zettels sharing tags
        2. Title/body similarity — text similarity scoring
        3. Structural proximity — if related zettels already link to common nodes
        """
        suggestions: list[LinkSuggestion] = []
        seen_ids: set[str] = set()

        existing = self.store.list_zettels(status=ZettelStatus.APPROVED)
        if not existing:
            return suggestions

        # Strategy 1: Tag overlap
        if zettel.tags:
            tag_matches = self.store.search_by_tags(zettel.tags)
            for match in tag_matches:
                if match.id == zettel.id or match.id in seen_ids:
                    continue
                seen_ids.add(match.id)
                shared_tags = set(zettel.tags) & set(match.tags)
                suggestions.append(LinkSuggestion(
                    target_id=match.id,
                    target_title=match.title,
                    context=f"Shares tags: {', '.join(shared_tags)}",
                    confidence=min(0.3 + 0.2 * len(shared_tags), 0.9),
                ))

        # Strategy 2: Text similarity
        zettel_text = f"{zettel.title} {zettel.body}".lower()
        for existing_z in existing:
            if existing_z.id in seen_ids:
                continue
            existing_text = f"{existing_z.title} {existing_z.body}".lower()
            similarity = SequenceMatcher(None, zettel_text, existing_text).ratio()
            if similarity > 0.3:
                seen_ids.add(existing_z.id)
                suggestions.append(LinkSuggestion(
                    target_id=existing_z.id,
                    target_title=existing_z.title,
                    context=f"Content similarity ({similarity:.0%})",
                    confidence=similarity,
                ))

        # Sort by confidence descending, take top 5
        suggestions.sort(key=lambda s: s.confidence, reverse=True)
        return suggestions[:5]

    # --- Atomicity Helpers ---

    def check_atomicity(self, body: str) -> list[str]:
        """
        Analyze a body of text and suggest splits if it contains multiple ideas.

        Returns a list of warnings. Empty list = passes atomicity check.
        """
        warnings = []

        # Heuristic: multiple paragraphs often signal multiple ideas
        paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
        if len(paragraphs) > 3:
            warnings.append(
                f"Body has {len(paragraphs)} paragraphs — consider splitting "
                f"into {len(paragraphs)} separate zettels, one idea each."
            )

        # Heuristic: very long bodies
        word_count = len(body.split())
        if word_count > 200:
            warnings.append(
                f"Body is {word_count} words — atomic zettels should capture "
                f"one discrete idea. Consider breaking this down."
            )

        # Heuristic: enumerated lists often contain multiple ideas
        list_items = [line for line in body.split("\n")
                     if line.strip().startswith(("- ", "* ", "1.", "2.", "3."))]
        if len(list_items) > 5:
            warnings.append(
                f"Body has {len(list_items)} list items — each might be its own zettel."
            )

        return warnings

    def check_duplicate(self, title: str, body: str) -> Zettel | None:
        """Check if a substantially similar zettel already exists."""
        existing = self.store.list_zettels(status=ZettelStatus.APPROVED)
        best_match = None
        best_score = 0.0

        text = f"{title} {body}".lower()
        for z in existing:
            existing_text = f"{z.title} {z.body}".lower()
            score = SequenceMatcher(None, text, existing_text).ratio()
            if score > best_score:
                best_score = score
                best_match = z

        if best_score > 0.8 and best_match:
            return best_match
        return None
