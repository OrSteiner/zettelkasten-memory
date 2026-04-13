"""
Core data models for the Zettelkasten memory system.

All knowledge is represented as typed zettels connected by weighted, typed edges.
The graph is heterarchical — no fixed tree, multiple valid traversal orderings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


# --- Enums ---

class ZettelType(str, Enum):
    CONTENT = "content"       # Atomic knowledge note (user-approved)
    STRUCTURE = "structure"   # Development tool — organizes ideas into arguments
    HUB = "hub"               # Finding tool — points to trains of thought
    SKILL = "skill"           # Agent capability as knowledge
    VIEW = "view"             # Named graph traversal strategy


class ZettelStatus(str, Enum):
    DRAFT = "draft"           # Agent is still composing
    PROPOSED = "proposed"     # Awaiting user approval
    APPROVED = "approved"     # User-confirmed, permanent
    RETIRED = "retired"       # Outdated but preserved for provenance


class Visibility(str, Enum):
    PRIVATE = "private"       # Only this user
    TEAM = "team"             # Shared with team
    ORG = "org"               # Shared organization-wide


class EdgeType(str, Enum):
    CONCEPTUAL = "conceptual"       # Ideas that inform each other
    SEQUENTIAL = "sequential"       # One thought follows from another
    CONTRADICTS = "contradicts"     # Tension or conflict
    SUPPORTS = "supports"           # Evidence or reinforcement
    ENABLES = "enables"             # Prerequisite relationship
    INSTANCE_OF = "instance_of"     # Specific example of a general pattern


class EdgeStrength(str, Enum):
    STRONG = "strong"
    MODERATE = "moderate"
    WEAK = "weak"

    @property
    def numeric(self) -> float:
        return {"strong": 1.0, "moderate": 0.6, "weak": 0.3}[self.value]


class CardStatus(str, Enum):
    OPEN = "open"           # Negotiation in progress
    COMMITTED = "committed" # Final zettel approved and persisted
    DISCARDED = "discarded" # Dismissed, nothing persisted


# --- Core Models ---

@dataclass
class Link:
    """A directional link from this zettel to another, with context explaining why."""
    target: str                           # Target zettel ID
    context: str                          # Why this connection matters
    edge_type: EdgeType = EdgeType.CONCEPTUAL
    strength: EdgeStrength = EdgeStrength.MODERATE


@dataclass
class Zettel:
    """
    An atomic unit of knowledge in the zettelkasten.

    Content zettels hold one discrete fact/insight.
    Structure notes develop ideas into arguments.
    Hub notes point to where trains of thought begin.
    Skill zettels encode agent capabilities.
    """
    id: str                                # Unique timestamp-based ID (e.g. "20260408143022")
    title: str                             # Brief descriptive title
    body: str                              # The knowledge content
    type: ZettelType = ZettelType.CONTENT
    status: ZettelStatus = ZettelStatus.PROPOSED
    tags: list[str] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    created: datetime = field(default_factory=datetime.now)
    updated: datetime | None = None
    source: str = "conversation"           # Provenance: conversation, file, web, inference
    visibility: Visibility = Visibility.PRIVATE

    # Skill-specific fields (only used when type == SKILL)
    trigger_patterns: list[str] = field(default_factory=list)

    # View-specific fields (only used when type == VIEW)
    filter_spec: dict[str, Any] = field(default_factory=dict)
    sort_spec: str = ""

    @property
    def is_approved(self) -> bool:
        return self.status == ZettelStatus.APPROVED

    @property
    def is_navigational(self) -> bool:
        """Hub and structure notes serve navigational/organizational roles."""
        return self.type in (ZettelType.HUB, ZettelType.STRUCTURE)

    def link_ids(self) -> list[str]:
        """Return all target IDs this zettel links to."""
        return [link.target for link in self.links]


@dataclass
class Edge:
    """
    A typed, weighted, directional edge in the knowledge graph.
    Derived from zettel Link objects but stored separately for fast traversal.
    """
    source: str                            # Source zettel ID
    target: str                            # Target zettel ID
    context: str                           # Why the connection exists
    edge_type: EdgeType = EdgeType.CONCEPTUAL
    strength: float = 0.6                  # 0.0 to 1.0
    traversal_count: int = 0               # How many times this edge has been followed
    last_traversed: datetime | None = None


@dataclass
class ViewDefinition:
    """
    A named graph traversal strategy. Views don't reorganize data —
    they define how to walk the graph.
    """
    id: str
    title: str
    description: str
    filter_tags: list[str] = field(default_factory=list)
    filter_types: list[ZettelType] = field(default_factory=list)
    filter_edge_types: list[EdgeType] = field(default_factory=list)
    entry_point: str | None = None         # Hub or zettel ID to start from
    max_depth: int = 3                     # How many hops to traverse
    sort_by: str = "relevance"             # relevance | chronological | strength


@dataclass
class GraphData:
    """
    The heterarchical graph — all nodes and edges.
    No fixed tree. Multiple valid traversal orderings.
    """
    nodes: dict[str, dict[str, str]] = field(default_factory=dict)   # id -> {type, title}
    edges: list[Edge] = field(default_factory=list)

    def add_node(self, zettel: Zettel) -> None:
        self.nodes[zettel.id] = {"type": zettel.type.value, "title": zettel.title}

    def remove_node(self, zettel_id: str) -> None:
        self.nodes.pop(zettel_id, None)
        self.edges = [e for e in self.edges if e.source != zettel_id and e.target != zettel_id]

    def add_edge(self, edge: Edge) -> None:
        # Avoid duplicate edges
        for existing in self.edges:
            if existing.source == edge.source and existing.target == edge.target:
                existing.context = edge.context
                existing.edge_type = edge.edge_type
                existing.strength = edge.strength
                return
        self.edges.append(edge)

    def neighbors(self, zettel_id: str, edge_types: list[EdgeType] | None = None) -> list[str]:
        """Get all neighbors of a zettel, optionally filtered by edge type."""
        result = []
        for edge in self.edges:
            if edge_types and edge.edge_type not in edge_types:
                continue
            if edge.source == zettel_id:
                result.append(edge.target)
            elif edge.target == zettel_id:
                result.append(edge.source)
        return result

    def edges_from(self, zettel_id: str) -> list[Edge]:
        return [e for e in self.edges if e.source == zettel_id]

    def edges_to(self, zettel_id: str) -> list[Edge]:
        return [e for e in self.edges if e.target == zettel_id]

    def orphans(self) -> list[str]:
        """Find nodes with no edges."""
        connected = set()
        for edge in self.edges:
            connected.add(edge.source)
            connected.add(edge.target)
        return [nid for nid in self.nodes if nid not in connected]

    def subgraph(self, start_id: str, max_depth: int = 2,
                 edge_types: list[EdgeType] | None = None) -> set[str]:
        """BFS traversal from a starting node, returning all reachable IDs within depth."""
        visited = set()
        frontier = {start_id}
        for _ in range(max_depth):
            next_frontier = set()
            for node_id in frontier:
                if node_id in visited:
                    continue
                visited.add(node_id)
                next_frontier.update(self.neighbors(node_id, edge_types))
            frontier = next_frontier - visited
        visited.update(frontier)
        return visited


@dataclass
class IndexEntry:
    """A sparse register entry — one keyword maps to one best entry point."""
    keyword: str
    entry_id: str              # The zettel ID to start from
    note: str                  # Brief description of what you'll find


@dataclass
class Index:
    """
    The register — deliberately sparse. Each keyword maps to ONE best entry point.
    Following Luhmann's principle: even central topics had only 1-2 entries.
    """
    entries: dict[str, IndexEntry] = field(default_factory=dict)

    def add(self, keyword: str, entry_id: str, note: str) -> None:
        self.entries[keyword] = IndexEntry(keyword=keyword, entry_id=entry_id, note=note)

    def remove(self, keyword: str) -> None:
        self.entries.pop(keyword, None)

    def lookup(self, keyword: str) -> IndexEntry | None:
        return self.entries.get(keyword)

    def search(self, query: str) -> list[IndexEntry]:
        """Find entries where keyword contains the query (case-insensitive)."""
        query_lower = query.lower()
        return [
            entry for keyword, entry in self.entries.items()
            if query_lower in keyword.lower() or query_lower in entry.note.lower()
        ]
