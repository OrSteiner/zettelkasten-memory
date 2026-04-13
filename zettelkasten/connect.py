"""
Connection management — strengthening the knowledge web.

Handles backlink creation, orphan detection, cluster detection,
link context auditing, and strength recalculation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .graph import GraphEngine
from .models import (
    Edge, EdgeStrength, EdgeType, GraphData, Link,
    Zettel, ZettelStatus, ZettelType,
)
from .store import ZettelStore


@dataclass
class ConnectionIssue:
    """An issue found during connection analysis."""
    issue_type: str          # orphan | missing_backlink | no_context | weak_cluster
    zettel_id: str
    description: str
    suggestion: str


class ConnectionEngine:
    """
    Maintains and strengthens the web of connections between zettels.

    All modifications that create new content are proposals —
    the user must approve them.
    """

    def __init__(self, store: ZettelStore, graph_engine: GraphEngine) -> None:
        self.store = store
        self.graph_engine = graph_engine

    def audit(self) -> list[ConnectionIssue]:
        """Run a full audit of the connection graph and return issues found."""
        issues = []
        issues.extend(self._find_orphans())
        issues.extend(self._find_missing_backlinks())
        issues.extend(self._find_contextless_links())
        issues.extend(self._find_unstructured_clusters())
        return issues

    # --- Backlink Management ---

    def ensure_backlinks(self) -> list[tuple[str, str]]:
        """
        For every link A→B, ensure B has some acknowledgment of A.

        Returns list of (source_id, target_id) pairs where backlinks were missing.
        Does NOT auto-create backlinks — returns what's missing so the agent can propose.
        """
        missing = []
        graph = self.graph_engine.graph

        for edge in graph.edges:
            # Check if B links back to A
            reverse_exists = any(
                e.source == edge.target and e.target == edge.source
                for e in graph.edges
            )
            if not reverse_exists:
                missing.append((edge.source, edge.target))

        return missing

    def propose_backlink(self, source_id: str, target_id: str) -> Link | None:
        """Create a proposed backlink from target back to source."""
        source = self.store.load_zettel(source_id)
        target = self.store.load_zettel(target_id)
        if not source or not target:
            return None

        # Find the forward edge to derive context
        forward_context = ""
        for edge in self.graph_engine.graph.edges:
            if edge.source == source_id and edge.target == target_id:
                forward_context = edge.context
                break

        return Link(
            target=source_id,
            context=f"Backlink: {source.title} references this — {forward_context}",
            edge_type=EdgeType.CONCEPTUAL,
            strength=EdgeStrength.WEAK,
        )

    # --- Orphan Detection ---

    def find_orphans(self) -> list[Zettel]:
        """Find zettels with no connections — isolated knowledge."""
        orphan_ids = self.graph_engine.graph.orphans()
        orphans = []
        for oid in orphan_ids:
            zettel = self.store.load_zettel(oid)
            if zettel and zettel.status == ZettelStatus.APPROVED:
                orphans.append(zettel)
        return orphans

    def _find_orphans(self) -> list[ConnectionIssue]:
        orphans = self.find_orphans()
        return [
            ConnectionIssue(
                issue_type="orphan",
                zettel_id=z.id,
                description=f'"{z.title}" has no connections to other zettels',
                suggestion="Find related zettels and create explicit links with context",
            )
            for z in orphans
        ]

    # --- Link Context Audit ---

    def _find_contextless_links(self) -> list[ConnectionIssue]:
        """Find links without meaningful context — violates core Zettelkasten principle."""
        issues = []
        for edge in self.graph_engine.graph.edges:
            if not edge.context or edge.context.strip() == "":
                source = self.graph_engine.graph.nodes.get(edge.source, {})
                target = self.graph_engine.graph.nodes.get(edge.target, {})
                issues.append(ConnectionIssue(
                    issue_type="no_context",
                    zettel_id=edge.source,
                    description=(
                        f'Link from "{source.get("title", edge.source)}" '
                        f'to "{target.get("title", edge.target)}" has no context'
                    ),
                    suggestion="Add context explaining WHY these zettels connect",
                ))
        return issues

    # --- Missing Backlinks ---

    def _find_missing_backlinks(self) -> list[ConnectionIssue]:
        missing = self.ensure_backlinks()
        issues = []
        for source_id, target_id in missing[:10]:  # Limit to avoid noise
            source_info = self.graph_engine.graph.nodes.get(source_id, {})
            target_info = self.graph_engine.graph.nodes.get(target_id, {})
            issues.append(ConnectionIssue(
                issue_type="missing_backlink",
                zettel_id=target_id,
                description=(
                    f'"{source_info.get("title", source_id)}" links to '
                    f'"{target_info.get("title", target_id)}" but not vice versa'
                ),
                suggestion="Consider adding a backlink with context",
            ))
        return issues

    # --- Cluster Detection ---

    def _find_unstructured_clusters(self) -> list[ConnectionIssue]:
        """Find clusters of content zettels that lack a structure note."""
        clusters = self.graph_engine.clusters_without_structure_note()
        issues = []
        for cluster in clusters:
            titles = []
            for nid in list(cluster)[:5]:
                info = self.graph_engine.graph.nodes.get(nid, {})
                titles.append(info.get("title", nid))

            issues.append(ConnectionIssue(
                issue_type="weak_cluster",
                zettel_id=list(cluster)[0],
                description=(
                    f"Cluster of {len(cluster)} connected zettels has no structure note: "
                    f"{', '.join(titles[:3])}{'...' if len(titles) > 3 else ''}"
                ),
                suggestion="Create a structure note to organize these ideas into a coherent argument",
            ))
        return issues

    # --- Strength Recalculation ---

    def recalculate_strengths(self, decay_factor: float = 0.95) -> None:
        """
        Recalculate edge strengths based on traversal patterns.

        Frequently traversed edges get stronger.
        Edges never traversed decay slightly over time.
        """
        for edge in self.graph_engine.graph.edges:
            if edge.traversal_count > 0:
                # Strengthen frequently-used edges (cap at 1.0)
                boost = min(edge.traversal_count * 0.05, 0.3)
                edge.strength = min(edge.strength + boost, 1.0)
            else:
                # Slight decay for unused edges
                edge.strength = max(edge.strength * decay_factor, 0.1)
