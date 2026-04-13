"""
Pruning engine — maintenance and quality control.

All pruning operations are proposals — the user approves before changes persist.
Zettels are retired (never deleted) to preserve provenance.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .models import Zettel, ZettelStatus, ZettelType
from .store import ZettelStore


@dataclass
class PruneProposal:
    """A proposed maintenance action on the zettelkasten."""
    action: str                  # merge | retire | promote
    description: str
    affected_zettel_ids: list[str] = field(default_factory=list)
    proposed_content: str = ""   # For merge/promote: the proposed new zettel body


class PruneEngine:
    """
    Maintains quality by finding duplicates, retiring stale content,
    and promoting patterns into new zettels.
    """

    def __init__(self, store: ZettelStore) -> None:
        self.store = store

    def analyze(self) -> list[PruneProposal]:
        """Run all pruning analyses and return proposals."""
        proposals = []
        proposals.extend(self._find_near_duplicates())
        proposals.extend(self._find_stale_zettels())
        return proposals

    # --- Duplicate Detection ---

    def _find_near_duplicates(self, threshold: float = 0.8) -> list[PruneProposal]:
        """Find zettel pairs with high text overlap — candidates for merging."""
        proposals = []
        approved = self.store.list_zettels(status=ZettelStatus.APPROVED)
        content = [z for z in approved if z.type == ZettelType.CONTENT]

        seen_pairs: set[tuple[str, str]] = set()

        for i, z1 in enumerate(content):
            for z2 in content[i + 1:]:
                pair_key = (min(z1.id, z2.id), max(z1.id, z2.id))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                text1 = f"{z1.title} {z1.body}".lower()
                text2 = f"{z2.title} {z2.body}".lower()
                similarity = SequenceMatcher(None, text1, text2).ratio()

                if similarity >= threshold:
                    proposals.append(PruneProposal(
                        action="merge",
                        description=(
                            f'Near-duplicate ({similarity:.0%} similar):\n'
                            f'  1. "{z1.title}" ({z1.id})\n'
                            f'  2. "{z2.title}" ({z2.id})\n'
                            f'Consider merging into a single zettel.'
                        ),
                        affected_zettel_ids=[z1.id, z2.id],
                        proposed_content=self._merge_content(z1, z2),
                    ))

        return proposals

    def _merge_content(self, z1: Zettel, z2: Zettel) -> str:
        """Create a merged body from two near-duplicate zettels."""
        if len(z1.body) >= len(z2.body):
            primary, secondary = z1, z2
        else:
            primary, secondary = z2, z1

        return (
            f"{primary.body}\n\n"
            f"[Consolidated from: {secondary.title} ({secondary.id})]"
        )

    # --- Staleness Detection ---

    def _find_stale_zettels(self, staleness_days: int = 180) -> list[PruneProposal]:
        """
        Find zettels that may be outdated based on age and lack of engagement.

        A zettel is considered potentially stale if:
        - It's older than staleness_days
        - It has no incoming links (nobody references it)
        - It hasn't been updated
        """
        from datetime import datetime, timedelta

        proposals = []
        cutoff = datetime.now() - timedelta(days=staleness_days)

        approved = self.store.list_zettels(status=ZettelStatus.APPROVED)
        graph = self.store.load_graph()

        for zettel in approved:
            if zettel.type != ZettelType.CONTENT:
                continue
            if zettel.created > cutoff:
                continue
            if zettel.updated and zettel.updated > cutoff:
                continue

            # Check if anything links TO this zettel
            incoming = graph.edges_to(zettel.id)
            if incoming:
                continue

            proposals.append(PruneProposal(
                action="retire",
                description=(
                    f'Potentially stale: "{zettel.title}" ({zettel.id})\n'
                    f"  Created: {zettel.created.strftime('%Y-%m-%d')}\n"
                    f"  No incoming links, no recent updates.\n"
                    f"  Consider retiring or refreshing this zettel."
                ),
                affected_zettel_ids=[zettel.id],
            ))

        return proposals

    # --- Retirement ---

    def retire_zettel(self, zettel_id: str, reason: str = "") -> Zettel | None:
        """
        Retire a zettel — mark it as retired but don't delete it.
        Provenance matters: we never lose the record of what was known.
        """
        zettel = self.store.load_zettel(zettel_id)
        if not zettel:
            return None

        zettel.status = ZettelStatus.RETIRED
        if reason:
            zettel.body += f"\n\n[Retired: {reason}]"

        self.store.save_zettel(zettel)

        # Update graph — keep the node but could mark it
        graph = self.store.load_graph()
        if zettel.id in graph.nodes:
            graph.nodes[zettel.id]["status"] = "retired"
        self.store.save_graph(graph)

        return zettel
