"""
Memory Card negotiation engine — sandboxed micro-conversations about memory capture.

The PM and agent iterate on framing (title, body, tags, connections) without
polluting the main conversation. Only the final agreed zettel is committed.
The deliberation stays ephemeral.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime

from .ingest import IngestEngine, LinkSuggestion, ProposedZettel
from .models import (
    CardStatus, Visibility, Zettel, ZettelType,
)
from .store import ZettelStore


def _generate_card_id() -> str:
    """Generate a timestamp-based card ID."""
    return datetime.now().strftime("card-%Y%m%d%H%M%S")


@dataclass
class Revision:
    """A single edit in the negotiation history."""
    author: str              # "agent" or "user"
    action: str              # "initial", "reframe", "retag", "rebody", "retitle", "relink", "accept", "discard"
    field_changed: str | None  # "title", "body", "tags", "links" or None for accept/discard
    old_value: str
    new_value: str
    rationale: str
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class CardSession:
    """
    A Memory Card — a sandboxed negotiation about a single zettel.

    Tracks the entire negotiation history, but only the final state of the
    zettel matters for persistence. The history is kept in-memory for the
    duration of the session and never written to the vault.
    """
    card_id: str
    card_number: int                       # Display number within the session (Card #1, #2, ...)
    status: CardStatus
    trigger: str                           # "agent" or "user"
    trigger_reason: str                    # e.g. "task_complete", "insight_detected", "user_request"
    proposal: ProposedZettel
    revisions: list[Revision] = field(default_factory=list)
    created: datetime = field(default_factory=datetime.now)
    closed: datetime | None = None
    original_snapshot: dict = field(default_factory=dict)

    @property
    def is_open(self) -> bool:
        return self.status == CardStatus.OPEN

    @property
    def revision_count(self) -> int:
        return len([r for r in self.revisions if r.action not in ("initial", "accept", "discard")])


class NegotiationEngine:
    """
    Manages the lifecycle of Memory Cards.

    Open -> negotiate (0..N revisions) -> commit or discard.
    Only one card can be open at a time.
    """

    def __init__(self, ingest: IngestEngine, store: ZettelStore) -> None:
        self.ingest = ingest
        self.store = store
        self._active_card: CardSession | None = None
        self._card_history: list[CardSession] = []
        self._card_counter: int = 0

    @property
    def active_card(self) -> CardSession | None:
        return self._active_card

    @property
    def has_active_card(self) -> bool:
        return self._active_card is not None and self._active_card.is_open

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
        """
        Open a new Memory Card. Creates the initial proposal via IngestEngine
        and wraps it in a CardSession.

        Raises ValueError if a card is already open.
        """
        if self.has_active_card:
            raise ValueError(
                "A Memory Card is already open. Commit or discard it before opening another."
            )

        proposal = self.ingest.compose_zettel(
            title=title,
            body=body,
            tags=tags,
            source=source,
            zettel_type=zettel_type,
            visibility=visibility,
        )

        # Check atomicity and add warnings to reasoning
        warnings = self.ingest.check_atomicity(body)
        if warnings:
            proposal.reasoning += "\n\nAtomicity warnings:\n" + "\n".join(
                f"  - {w}" for w in warnings
            )

        # Check for duplicates
        duplicate = self.ingest.check_duplicate(title, body)
        if duplicate:
            proposal.reasoning += (
                f"\n\nNote: Similar zettel exists: \"{duplicate.title}\" ({duplicate.id})"
            )

        self._card_counter += 1
        card = CardSession(
            card_id=_generate_card_id(),
            card_number=self._card_counter,
            status=CardStatus.OPEN,
            trigger=trigger,
            trigger_reason=trigger_reason,
            proposal=proposal,
            original_snapshot={
                "title": title,
                "body": body,
                "tags": list(tags or []),
            },
        )

        # Record the initial revision
        card.revisions.append(Revision(
            author="agent",
            action="initial",
            field_changed=None,
            old_value="",
            new_value=title,
            rationale=trigger_reason or "Initial proposal",
        ))

        self._active_card = card
        return card

    def revise(
        self,
        field_name: str,
        new_value: str | list,
        author: str = "user",
        rationale: str = "",
    ) -> CardSession:
        """
        Apply a revision to the active card. Updates the proposal's zettel
        in-place and records the revision in the history.
        """
        if not self.has_active_card:
            raise ValueError("No Memory Card is open.")

        card = self._active_card
        zettel = card.proposal.zettel

        if field_name == "title":
            old_value = zettel.title
            zettel.title = str(new_value)
            action = "retitle"
        elif field_name == "body":
            old_value = zettel.body
            zettel.body = str(new_value)
            action = "rebody"
            # Re-check atomicity
            warnings = self.ingest.check_atomicity(str(new_value))
            if warnings:
                card.proposal.reasoning = "\n\nAtomicity warnings:\n" + "\n".join(
                    f"  - {w}" for w in warnings
                )
        elif field_name == "tags":
            old_value = ", ".join(zettel.tags)
            if isinstance(new_value, list):
                zettel.tags = new_value
            else:
                zettel.tags = [t.strip() for t in str(new_value).split(",") if t.strip()]
            new_value = ", ".join(zettel.tags)
            action = "retag"
        else:
            raise ValueError(f"Unknown field: {field_name}. Use 'title', 'body', or 'tags'.")

        card.revisions.append(Revision(
            author=author,
            action=action,
            field_changed=field_name,
            old_value=str(old_value),
            new_value=str(new_value),
            rationale=rationale,
        ))

        return card

    def reframe(
        self,
        new_title: str,
        new_body: str,
        new_tags: list[str] | None = None,
        author: str = "agent",
        rationale: str = "",
    ) -> CardSession:
        """
        Reframe the entire zettel at once. Records a single "reframe" revision
        and re-discovers links on the updated content.
        """
        if not self.has_active_card:
            raise ValueError("No Memory Card is open.")

        card = self._active_card
        zettel = card.proposal.zettel

        old_summary = f"Title: {zettel.title} | Body: {zettel.body[:80]}..."
        zettel.title = new_title
        zettel.body = new_body
        if new_tags is not None:
            zettel.tags = new_tags

        # Re-discover links for the reframed content
        card.proposal.suggested_links = self.ingest.discover_links(zettel)

        new_summary = f"Title: {new_title} | Body: {new_body[:80]}..."

        card.revisions.append(Revision(
            author=author,
            action="reframe",
            field_changed="title+body+tags",
            old_value=old_summary,
            new_value=new_summary,
            rationale=rationale,
        ))

        return card

    def update_links(
        self,
        suggested_links: list[LinkSuggestion],
        author: str = "agent",
        rationale: str = "",
    ) -> CardSession:
        """Replace the suggested links on the active card."""
        if not self.has_active_card:
            raise ValueError("No Memory Card is open.")

        card = self._active_card
        old_count = len(card.proposal.suggested_links)
        card.proposal.suggested_links = suggested_links

        card.revisions.append(Revision(
            author=author,
            action="relink",
            field_changed="links",
            old_value=f"{old_count} links",
            new_value=f"{len(suggested_links)} links",
            rationale=rationale,
        ))

        return card

    def commit(self, accepted_link_indices: list[int] | None = None) -> Zettel:
        """
        Commit the active card — approve the proposal via IngestEngine.

        Returns the persisted Zettel.
        """
        if not self.has_active_card:
            raise ValueError("No Memory Card is open.")

        card = self._active_card

        card.revisions.append(Revision(
            author="user",
            action="accept",
            field_changed=None,
            old_value="",
            new_value="committed",
            rationale="User approved the memory card",
        ))

        zettel = self.ingest.approve(card.proposal, accepted_link_indices)

        card.status = CardStatus.COMMITTED
        card.closed = datetime.now()
        self._card_history.append(card)
        self._active_card = None

        return zettel

    def discard(self) -> None:
        """Discard the active card. Nothing persists."""
        if not self.has_active_card:
            raise ValueError("No Memory Card is open.")

        card = self._active_card

        card.revisions.append(Revision(
            author="user",
            action="discard",
            field_changed=None,
            old_value="",
            new_value="discarded",
            rationale="User dismissed the memory card",
        ))

        card.status = CardStatus.DISCARDED
        card.closed = datetime.now()
        self._card_history.append(card)
        self._active_card = None

    def render_card(self) -> str:
        """Render the active card as a formatted text block for display."""
        if not self.has_active_card:
            return "No Memory Card is open."

        card = self._active_card
        zettel = card.proposal.zettel
        is_revised = card.revision_count > 0

        # Track which fields changed from original
        changed_fields: set[str] = set()
        if is_revised:
            snap = card.original_snapshot
            if zettel.title != snap.get("title"):
                changed_fields.add("title")
            if zettel.body != snap.get("body"):
                changed_fields.add("body")
            if zettel.tags != snap.get("tags"):
                changed_fields.add("tags")

        header_suffix = " (revised)" if is_revised else ""
        lines = [
            "---",
            f"MEMORY CARD #{card.card_number}{header_suffix}",
            "---",
        ]

        title_marker = "  <- changed" if "title" in changed_fields else ""
        lines.append(f"Title: {zettel.title}{title_marker}")

        tags_marker = "  <- changed" if "tags" in changed_fields else ""
        tags_str = ", ".join(zettel.tags) if zettel.tags else "(none)"
        lines.append(f"Tags: {tags_str}{tags_marker}")

        lines.append(f"Type: {zettel.type.value}")
        lines.append("")

        body_marker = "  <- changed" if "body" in changed_fields else ""
        lines.append(f"{zettel.body}{body_marker}")

        if card.proposal.suggested_links:
            lines.append("")
            lines.append("Suggested links:")
            for link in card.proposal.suggested_links:
                lines.append(f"  -> {link.target_title}: {link.context}")

        if card.proposal.reasoning:
            lines.append("")
            lines.append(f"Framing: {card.proposal.reasoning}")

        lines.append("")
        lines.append("---")
        lines.append("You can: Approve | Edit | Reframe | Reject")
        lines.append("---")

        return "\n".join(lines)

    def revision_summary(self) -> str:
        """Summarize the negotiation so far."""
        if not self.has_active_card:
            return "No active card."

        card = self._active_card
        count = card.revision_count
        if count == 0:
            return "No revisions yet — this is the initial proposal."

        edits = [r for r in card.revisions if r.action not in ("initial", "accept", "discard")]
        summary_parts = [f"{count} revision(s):"]
        for r in edits:
            summary_parts.append(f"  - {r.action} by {r.author}: {r.rationale or 'no reason given'}")

        return "\n".join(summary_parts)

    @property
    def session_stats(self) -> dict:
        """Stats for the current session."""
        committed = sum(1 for c in self._card_history if c.status == CardStatus.COMMITTED)
        discarded = sum(1 for c in self._card_history if c.status == CardStatus.DISCARDED)
        return {
            "total_opened": self._card_counter,
            "committed": committed,
            "discarded": discarded,
            "active": self.has_active_card,
        }
