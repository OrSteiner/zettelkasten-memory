"""
High-level agent API — the interface the LLM agent uses to interact with
the Zettelkasten memory system.

Four core operations:
  propose()  — suggest a new zettel for user approval
  recall()   — fetch relevant context on the fly
  reflect()  — analyze the graph for emergent patterns
  retire()   — mark a zettel as outdated
"""

from __future__ import annotations

from pathlib import Path

from .connect import ConnectionEngine, ConnectionIssue
from .context import AssembledContext, ContextAssembler
from .graph import GraphEngine
from .ingest import IngestEngine, LinkSuggestion, ProposedZettel
from .models import (
    EdgeStrength, EdgeType, Index, Link, Visibility,
    Zettel, ZettelStatus, ZettelType,
)
from .negotiate import CardSession, NegotiationEngine
from .prune import PruneEngine, PruneProposal
from .reflect import Insight, ReflectionEngine
from .retrieve import RetrievalEngine, RetrievalResult
from .store import ZettelStore
from .triggers import TriggerDetector, TriggerSignal


class ZettelAgent:
    """
    The main interface between the LLM agent and the Zettelkasten.

    Designed to be user-centric: every write operation produces a proposal
    that must be approved before it persists.
    """

    def __init__(self, root: str | Path) -> None:
        self.store = ZettelStore(root)

        # Load persistent state
        graph_data = self.store.load_graph()
        self.graph_engine = GraphEngine(graph_data)
        self.index = self.store.load_index()

        # Initialize engines
        self.ingest = IngestEngine(self.store)
        self.retrieval = RetrievalEngine(self.store, self.graph_engine, self.index)
        self.connection = ConnectionEngine(self.store, self.graph_engine)
        self.reflection = ReflectionEngine(self.store, self.graph_engine)
        self.pruning = PruneEngine(self.store)
        self.context = ContextAssembler(
            self.store, self.graph_engine, self.retrieval
        )

        # Memory Card negotiation engine
        self.negotiation = NegotiationEngine(self.ingest, self.store)
        self.triggers = TriggerDetector(self.store, self.graph_engine)

        # Track pending proposals for the current session (legacy inline flow)
        self._pending_proposals: list[ProposedZettel] = []

    # --- Core Operations ---

    def propose(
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
        Propose a new zettel for user approval.

        The agent composes the zettel and discovers potential links,
        but nothing persists until the user approves.

        Returns the proposal for the user to review.
        """
        # Check for duplicates first
        existing = self.ingest.check_duplicate(title, body)
        if existing:
            proposal = ProposedZettel(
                zettel=existing,
                reasoning=f"Similar zettel already exists: \"{existing.title}\" ({existing.id})",
            )
            return proposal

        # Check atomicity
        warnings = self.ingest.check_atomicity(body)

        proposal = self.ingest.compose_zettel(
            title=title,
            body=body,
            tags=tags,
            source=source,
            zettel_type=zettel_type,
            visibility=visibility,
            trigger_patterns=trigger_patterns,
        )

        if warnings:
            proposal.reasoning += "\n\nAtomicity warnings:\n" + "\n".join(
                f"  - {w}" for w in warnings
            )

        self._pending_proposals.append(proposal)
        return proposal

    def approve_proposal(self, proposal: ProposedZettel,
                         accepted_link_indices: list[int] | None = None) -> Zettel:
        """Approve a pending proposal — persist it to the zettelkasten."""
        zettel = self.ingest.approve(proposal, accepted_link_indices)

        # Refresh graph engine with updated data
        self._reload_graph()

        # Update index if this is a hub or structure note
        if zettel.type in (ZettelType.HUB, ZettelType.STRUCTURE):
            self._update_index_for_zettel(zettel)

        # Remove from pending
        if proposal in self._pending_proposals:
            self._pending_proposals.remove(proposal)

        return zettel

    def edit_and_approve(self, proposal: ProposedZettel,
                         new_title: str | None = None,
                         new_body: str | None = None,
                         new_tags: list[str] | None = None,
                         accepted_link_indices: list[int] | None = None) -> Zettel:
        """User edits a proposal before approving."""
        zettel = self.ingest.edit_and_approve(
            proposal, new_title, new_body, new_tags, accepted_link_indices
        )
        self._reload_graph()

        if zettel.type in (ZettelType.HUB, ZettelType.STRUCTURE):
            self._update_index_for_zettel(zettel)

        if proposal in self._pending_proposals:
            self._pending_proposals.remove(proposal)

        return zettel

    def reject_proposal(self, proposal: ProposedZettel) -> None:
        """Reject a pending proposal — nothing persists."""
        self.ingest.reject(proposal)
        if proposal in self._pending_proposals:
            self._pending_proposals.remove(proposal)

    def recall(self, query: str, max_tokens: int = 2000) -> AssembledContext:
        """
        Fetch relevant context for a query — the dynamic context assembly.

        This is the primary retrieval method. Instead of loading everything,
        it traverses the graph and returns a focused context block.
        """
        return self.context.assemble_for_query(query, max_tokens)

    def recall_raw(self, query: str) -> RetrievalResult:
        """Raw retrieval without context formatting — for programmatic use."""
        return self.retrieval.recall(query)

    def recall_neighborhood(self, zettel_id: str) -> AssembledContext:
        """Fetch context centered on a specific zettel and its neighbors."""
        return self.context.assemble_for_zettel(zettel_id)

    def reflect(self) -> list[Insight]:
        """
        Analyze the graph for emergent patterns, contradictions, and gaps.

        Returns insights that should be presented to the user for review.
        Nothing is auto-committed.
        """
        return self.reflection.reflect()

    def audit_connections(self) -> list[ConnectionIssue]:
        """Check for orphans, missing backlinks, contextless links, etc."""
        return self.connection.audit()

    def analyze_pruning(self) -> list[PruneProposal]:
        """Find near-duplicates and stale zettels."""
        return self.pruning.analyze()

    def retire(self, zettel_id: str, reason: str = "") -> Zettel | None:
        """Retire a zettel — mark as outdated but preserve for provenance."""
        result = self.pruning.retire_zettel(zettel_id, reason)
        if result:
            self._reload_graph()
        return result

    # --- Context & Index ---

    def get_index_summary(self) -> str:
        """
        Get the minimal index summary — this is the starting context
        for a new conversation. Just entry points, not content.
        """
        return self.context.get_index_summary()

    def update_index(self, keyword: str, entry_id: str, note: str) -> None:
        """Add or update an index entry."""
        self.index.add(keyword, entry_id, note)
        self.store.save_index(self.index)

    def remove_from_index(self, keyword: str) -> None:
        """Remove an index entry."""
        self.index.remove(keyword)
        self.store.save_index(self.index)

    # --- Queries ---

    def get_zettel(self, zettel_id: str) -> Zettel | None:
        """Load a specific zettel by ID."""
        return self.store.load_zettel(zettel_id)

    def list_zettels(self, zettel_type: ZettelType | None = None,
                     status: ZettelStatus | None = None) -> list[Zettel]:
        """List zettels with optional filters."""
        return self.store.list_zettels(zettel_type, status)

    def search(self, query: str) -> list[Zettel]:
        """Full-text search across all zettels."""
        return self.store.search_body(query)

    def graph_stats(self) -> dict:
        """Get summary statistics about the knowledge graph."""
        return self.graph_engine.stats()

    @property
    def pending_proposals(self) -> list[ProposedZettel]:
        """Get all proposals awaiting user approval."""
        return list(self._pending_proposals)

    # --- Memory Card Operations ---

    def open_card(
        self,
        title: str,
        body: str,
        tags: list[str] | None = None,
        source: str = "conversation",
        trigger: str = "agent",
        trigger_reason: str = "",
        zettel_type: ZettelType = ZettelType.CONTENT,
        visibility: Visibility = Visibility.PRIVATE,
    ) -> CardSession:
        """Open a Memory Card for negotiation."""
        return self.negotiation.open_card(
            title=title, body=body, tags=tags, source=source,
            trigger=trigger, trigger_reason=trigger_reason,
            zettel_type=zettel_type, visibility=visibility,
        )

    def revise_card(
        self,
        field: str,
        new_value: str | list,
        author: str = "user",
        rationale: str = "",
    ) -> CardSession:
        """Revise the active Memory Card."""
        return self.negotiation.revise(field, new_value, author, rationale)

    def reframe_card(
        self,
        new_title: str,
        new_body: str,
        new_tags: list[str] | None = None,
        author: str = "agent",
        rationale: str = "",
    ) -> CardSession:
        """Reframe the entire active card."""
        return self.negotiation.reframe(new_title, new_body, new_tags, author, rationale)

    def commit_card(self, accepted_link_indices: list[int] | None = None) -> Zettel:
        """Commit the active Memory Card to the vault."""
        zettel = self.negotiation.commit(accepted_link_indices)
        self._reload_graph()
        if zettel.type in (ZettelType.HUB, ZettelType.STRUCTURE):
            self._update_index_for_zettel(zettel)
        return zettel

    def discard_card(self) -> None:
        """Discard the active Memory Card. Nothing persists."""
        self.negotiation.discard()

    def render_card(self) -> str:
        """Render the active Memory Card for display."""
        return self.negotiation.render_card()

    @property
    def has_active_card(self) -> bool:
        """Whether a Memory Card is currently open."""
        return self.negotiation.has_active_card

    @property
    def active_card(self) -> CardSession | None:
        """The currently active card, or None."""
        return self.negotiation.active_card

    def check_triggers(self, conversation_text: str, message_count: int) -> list[TriggerSignal]:
        """Check for Memory Card trigger signals."""
        return self.triggers.check_for_triggers(conversation_text, message_count)

    # --- Manual Link Management ---

    def add_link(self, source_id: str, target_id: str, context: str,
                 edge_type: EdgeType = EdgeType.CONCEPTUAL,
                 strength: EdgeStrength = EdgeStrength.MODERATE) -> bool:
        """Manually add a link between two existing zettels."""
        source = self.store.load_zettel(source_id)
        if not source:
            return False

        source.links.append(Link(
            target=target_id,
            context=context,
            edge_type=edge_type,
            strength=strength,
        ))
        self.store.save_zettel(source)
        self.store.sync_zettel_to_graph(source, self.graph_engine.graph)
        self.store.save_graph(self.graph_engine.graph)
        return True

    # --- Internal ---

    def _reload_graph(self) -> None:
        """Reload graph data from disk."""
        self.graph_engine.reload(self.store.load_graph())

    def _update_index_for_zettel(self, zettel: Zettel) -> None:
        """Auto-add index entries for navigational zettels."""
        for tag in zettel.tags:
            if not self.index.lookup(tag):
                self.index.add(tag, zettel.id, zettel.title)
        self.store.save_index(self.index)
