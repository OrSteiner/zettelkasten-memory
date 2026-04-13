"""
View system — predefined + user-defined graph traversal strategies.

Views don't reorganize data. They define how to walk the graph.
Views are themselves zettels — stored in the graph, linkable, evolvable.
"""

from __future__ import annotations

from .graph import GraphEngine, TraversalResult
from .models import (
    EdgeType, ViewDefinition, Zettel, ZettelStatus, ZettelType,
)
from .store import ZettelStore


# --- Predefined Views ---

PREDEFINED_VIEWS = {
    "by_project": ViewDefinition(
        id="view_by_project",
        title="Project View",
        description="Cluster zettels by which project they relate to",
        filter_types=[ZettelType.CONTENT, ZettelType.STRUCTURE],
        sort_by="chronological",
    ),
    "by_domain": ViewDefinition(
        id="view_by_domain",
        title="Domain View",
        description="Cluster by conceptual areas (design, engineering, etc.)",
        filter_types=[ZettelType.CONTENT, ZettelType.STRUCTURE],
        sort_by="relevance",
    ),
    "decisions": ViewDefinition(
        id="view_decisions",
        title="Decisions & Tradeoffs",
        description="Follow contradicts and supports edges to map decision landscape",
        filter_edge_types=[EdgeType.CONTRADICTS, EdgeType.SUPPORTS],
        sort_by="strength",
    ),
    "trains_of_thought": ViewDefinition(
        id="view_trains",
        title="Trains of Thought",
        description="Follow sequential edges to see developing idea chains",
        filter_edge_types=[EdgeType.SEQUENTIAL],
        sort_by="chronological",
    ),
    "skills": ViewDefinition(
        id="view_skills",
        title="Agent Capabilities",
        description="All skill zettels and their connections",
        filter_types=[ZettelType.SKILL],
        sort_by="relevance",
    ),
    "chronological": ViewDefinition(
        id="view_chronological",
        title="Timeline",
        description="All knowledge in chronological order",
        sort_by="chronological",
    ),
}


class ViewEngine:
    """
    Manages predefined and user-defined views over the knowledge graph.
    """

    def __init__(self, store: ZettelStore, graph_engine: GraphEngine) -> None:
        self.store = store
        self.graph_engine = graph_engine

    def list_views(self) -> dict[str, ViewDefinition]:
        """Return all available views (predefined + user-defined)."""
        views = dict(PREDEFINED_VIEWS)

        # Load user-defined views from the views/ directory
        for zettel in self.store.list_zettels(zettel_type=ZettelType.VIEW):
            view_def = ViewDefinition(
                id=zettel.id,
                title=zettel.title,
                description=zettel.body.split("\n")[0] if zettel.body else "",
                filter_tags=zettel.filter_spec.get("tags", []),
                filter_types=[
                    ZettelType(t) for t in zettel.filter_spec.get("types", [])
                ],
                filter_edge_types=[
                    EdgeType(e) for e in zettel.filter_spec.get("edge_types", [])
                ],
                entry_point=zettel.filter_spec.get("entry_point"),
                max_depth=zettel.filter_spec.get("max_depth", 3),
                sort_by=zettel.sort_spec or "relevance",
            )
            views[zettel.id] = view_def

        return views

    def execute_view(self, view_name: str,
                     entry_override: str | None = None) -> ViewResult:
        """
        Execute a named view and return the results.

        entry_override lets the user specify a starting point different
        from the view's default.
        """
        views = self.list_views()
        view = views.get(view_name)
        if not view:
            return ViewResult(
                view_name=view_name,
                error=f"View '{view_name}' not found",
            )

        if entry_override:
            view.entry_point = entry_override

        # If no entry point, find appropriate one based on filters
        if not view.entry_point:
            view.entry_point = self._find_entry_point(view)

        if not view.entry_point:
            return ViewResult(
                view_name=view_name,
                error="No suitable entry point found for this view",
            )

        traversal = self.graph_engine.execute_view(view)

        # Load the actual zettels
        zettels = []
        for nid in traversal.zettel_ids:
            z = self.store.load_zettel(nid)
            if z:
                # Apply tag filter if specified
                if view.filter_tags:
                    tag_set = set(t.lower() for t in view.filter_tags)
                    if not (set(t.lower() for t in z.tags) & tag_set):
                        continue
                zettels.append(z)

        return ViewResult(
            view_name=view_name,
            view_title=view.title,
            zettels=zettels,
            traversal=traversal,
        )

    def create_view(self, title: str, description: str,
                    filter_tags: list[str] | None = None,
                    filter_types: list[str] | None = None,
                    filter_edge_types: list[str] | None = None,
                    entry_point: str | None = None,
                    max_depth: int = 3,
                    sort_by: str = "relevance") -> Zettel:
        """
        Create a user-defined view as a view zettel.
        """
        from .ingest import generate_id

        zettel = Zettel(
            id=generate_id(),
            title=title,
            body=description,
            type=ZettelType.VIEW,
            status=ZettelStatus.APPROVED,  # Views don't need approval workflow
            tags=["view"],
            source="user",
            filter_spec={
                "tags": filter_tags or [],
                "types": filter_types or [],
                "edge_types": filter_edge_types or [],
                "entry_point": entry_point,
                "max_depth": max_depth,
            },
            sort_spec=sort_by,
        )

        self.store.save_zettel(zettel)
        return zettel

    def _find_entry_point(self, view: ViewDefinition) -> str | None:
        """Find the best entry point for a view based on its filters."""
        # Try hubs first
        hubs = self.store.list_zettels(zettel_type=ZettelType.HUB)
        if hubs:
            if view.filter_tags:
                tag_set = set(t.lower() for t in view.filter_tags)
                for hub in hubs:
                    if set(t.lower() for t in hub.tags) & tag_set:
                        return hub.id
            return hubs[0].id

        # Try structure notes
        structures = self.store.list_zettels(zettel_type=ZettelType.STRUCTURE)
        if structures:
            return structures[0].id

        # Fall back to any node
        nodes = list(self.graph_engine.graph.nodes.keys())
        return nodes[0] if nodes else None

    def render_view(self, result: "ViewResult") -> str:
        """Render a view result as readable text."""
        if result.error:
            return f"Error: {result.error}"

        lines = [f"# {result.view_title or result.view_name}\n"]
        lines.append(f"Found {len(result.zettels)} zettels\n")

        for z in result.zettels:
            tags = f" [{', '.join(z.tags)}]" if z.tags else ""
            status = f" ({z.status.value})" if z.status != ZettelStatus.APPROVED else ""
            lines.append(f"## {z.title}{tags}{status}")
            lines.append(z.body[:300])
            if len(z.body) > 300:
                lines.append("...")
            if z.links:
                lines.append(f"  Links: {len(z.links)} connections")
            lines.append("")

        return "\n".join(lines)


class ViewResult:
    """Result of executing a view."""

    def __init__(self, view_name: str, view_title: str = "",
                 zettels: list[Zettel] | None = None,
                 traversal: TraversalResult | None = None,
                 error: str = ""):
        self.view_name = view_name
        self.view_title = view_title
        self.zettels = zettels or []
        self.traversal = traversal
        self.error = error
