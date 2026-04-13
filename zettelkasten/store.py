"""
Persistence layer for the Zettelkasten.

Reads and writes zettels as markdown files with YAML frontmatter.
Manages the graph.json index and the sparse register (index.json).
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path

import yaml

from .models import (
    Edge, EdgeStrength, EdgeType, GraphData, Index, IndexEntry,
    Link, Visibility, Zettel, ZettelStatus, ZettelType,
)


# --- Constants ---

_TYPE_TO_DIR = {
    ZettelType.CONTENT: "zettels",
    ZettelType.STRUCTURE: "structure",
    ZettelType.HUB: "hubs",
    ZettelType.SKILL: "skills",
    ZettelType.VIEW: "views",
}


class ZettelStore:
    """
    File-based storage for zettels, the graph, and the index.

    Layout:
        root/
          zettels/        # Content zettels
          structure/      # Structure notes
          hubs/           # Hub notes
          skills/         # Skill zettels
          views/          # View definitions
          graph.json      # Heterarchical graph
          index.json      # Sparse register
          config.json     # User preferences
    """

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        for subdir in _TYPE_TO_DIR.values():
            (self.root / subdir).mkdir(parents=True, exist_ok=True)

    # --- Zettel I/O ---

    def _zettel_path(self, zettel: Zettel) -> Path:
        subdir = _TYPE_TO_DIR[zettel.type]
        return self.root / subdir / f"{zettel.id}.md"

    def _zettel_path_by_id(self, zettel_id: str) -> Path | None:
        """Find a zettel file by ID across all directories."""
        for subdir in _TYPE_TO_DIR.values():
            path = self.root / subdir / f"{zettel_id}.md"
            if path.exists():
                return path
        return None

    def save_zettel(self, zettel: Zettel) -> Path:
        """Write a zettel to disk as markdown with YAML frontmatter."""
        path = self._zettel_path(zettel)

        frontmatter = {
            "id": zettel.id,
            "title": zettel.title,
            "type": zettel.type.value,
            "status": zettel.status.value,
            "tags": zettel.tags,
            "created": zettel.created.isoformat(),
            "source": zettel.source,
            "visibility": zettel.visibility.value,
        }

        if zettel.updated:
            frontmatter["updated"] = zettel.updated.isoformat()

        if zettel.links:
            frontmatter["links"] = [
                {
                    "target": link.target,
                    "context": link.context,
                    "type": link.edge_type.value,
                    "strength": link.strength.value,
                }
                for link in zettel.links
            ]

        if zettel.type == ZettelType.SKILL and zettel.trigger_patterns:
            frontmatter["trigger_patterns"] = zettel.trigger_patterns

        if zettel.type == ZettelType.VIEW:
            if zettel.filter_spec:
                frontmatter["filter_spec"] = zettel.filter_spec
            if zettel.sort_spec:
                frontmatter["sort_spec"] = zettel.sort_spec

        content = "---\n"
        content += yaml.dump(frontmatter, default_flow_style=False, sort_keys=False, allow_unicode=True)
        content += "---\n\n"
        content += zettel.body

        path.write_text(content, encoding="utf-8")
        return path

    def load_zettel(self, zettel_id: str) -> Zettel | None:
        """Load a zettel from disk by its ID."""
        path = self._zettel_path_by_id(zettel_id)
        if path is None or not path.exists():
            return None
        return self._parse_zettel_file(path)

    def _parse_zettel_file(self, path: Path) -> Zettel:
        """Parse a markdown file with YAML frontmatter into a Zettel."""
        raw = path.read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---\n\n?(.*)", raw, re.DOTALL)
        if not match:
            raise ValueError(f"Invalid zettel format in {path}")

        fm = yaml.safe_load(match.group(1))
        body = match.group(2).strip()

        links = []
        for link_data in fm.get("links", []):
            links.append(Link(
                target=link_data["target"],
                context=link_data["context"],
                edge_type=EdgeType(link_data.get("type", "conceptual")),
                strength=EdgeStrength(link_data.get("strength", "moderate")),
            ))

        created = fm.get("created", "")
        if isinstance(created, str):
            try:
                created = datetime.fromisoformat(created)
            except ValueError:
                created = datetime.now()
        elif isinstance(created, datetime):
            pass
        else:
            created = datetime.now()

        updated = fm.get("updated")
        if isinstance(updated, str):
            try:
                updated = datetime.fromisoformat(updated)
            except ValueError:
                updated = None

        return Zettel(
            id=fm["id"],
            title=fm["title"],
            body=body,
            type=ZettelType(fm.get("type", "content")),
            status=ZettelStatus(fm.get("status", "proposed")),
            tags=fm.get("tags", []),
            links=links,
            created=created,
            updated=updated,
            source=fm.get("source", "unknown"),
            visibility=Visibility(fm.get("visibility", "private")),
            trigger_patterns=fm.get("trigger_patterns", []),
            filter_spec=fm.get("filter_spec", {}),
            sort_spec=fm.get("sort_spec", ""),
        )

    def delete_zettel(self, zettel_id: str) -> bool:
        """Delete a zettel file from disk."""
        path = self._zettel_path_by_id(zettel_id)
        if path and path.exists():
            path.unlink()
            return True
        return False

    def list_zettels(self, zettel_type: ZettelType | None = None,
                     status: ZettelStatus | None = None) -> list[Zettel]:
        """List all zettels, optionally filtered by type and/or status."""
        results = []
        dirs = [_TYPE_TO_DIR[zettel_type]] if zettel_type else _TYPE_TO_DIR.values()

        for subdir in dirs:
            dir_path = self.root / subdir
            if not dir_path.exists():
                continue
            for md_file in sorted(dir_path.glob("*.md")):
                try:
                    zettel = self._parse_zettel_file(md_file)
                    if status and zettel.status != status:
                        continue
                    results.append(zettel)
                except (ValueError, KeyError):
                    continue
        return results

    def search_by_tags(self, tags: list[str]) -> list[Zettel]:
        """Find all zettels that have ANY of the given tags."""
        tag_set = set(t.lower() for t in tags)
        results = []
        for zettel in self.list_zettels():
            if tag_set & set(t.lower() for t in zettel.tags):
                results.append(zettel)
        return results

    def search_body(self, query: str) -> list[Zettel]:
        """Full-text search across zettel bodies (case-insensitive)."""
        query_lower = query.lower()
        results = []
        for zettel in self.list_zettels():
            if query_lower in zettel.body.lower() or query_lower in zettel.title.lower():
                results.append(zettel)
        return results

    def find_skills_by_trigger(self, text: str) -> list[Zettel]:
        """Find skill zettels whose trigger patterns match the given text."""
        text_lower = text.lower()
        results = []
        for zettel in self.list_zettels(zettel_type=ZettelType.SKILL):
            for pattern in zettel.trigger_patterns:
                if pattern.lower() in text_lower:
                    results.append(zettel)
                    break
        return results

    # --- Graph I/O ---

    def save_graph(self, graph: GraphData) -> Path:
        """Persist the graph to graph.json."""
        path = self.root / "graph.json"
        data = {
            "nodes": graph.nodes,
            "edges": [
                {
                    "source": e.source,
                    "target": e.target,
                    "context": e.context,
                    "type": e.edge_type.value,
                    "strength": e.strength,
                    "traversal_count": e.traversal_count,
                    "last_traversed": e.last_traversed.isoformat() if e.last_traversed else None,
                }
                for e in graph.edges
            ],
        }
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def load_graph(self) -> GraphData:
        """Load the graph from graph.json, or return an empty graph."""
        path = self.root / "graph.json"
        if not path.exists():
            return GraphData()

        data = json.loads(path.read_text(encoding="utf-8"))
        edges = []
        for e in data.get("edges", []):
            last_traversed = None
            if e.get("last_traversed"):
                try:
                    last_traversed = datetime.fromisoformat(e["last_traversed"])
                except ValueError:
                    pass
            edges.append(Edge(
                source=e["source"],
                target=e["target"],
                context=e.get("context", ""),
                edge_type=EdgeType(e.get("type", "conceptual")),
                strength=e.get("strength", 0.6),
                traversal_count=e.get("traversal_count", 0),
                last_traversed=last_traversed,
            ))

        return GraphData(nodes=data.get("nodes", {}), edges=edges)

    # --- Index I/O ---

    def save_index(self, index: Index) -> Path:
        """Persist the sparse register to index.json."""
        path = self.root / "index.json"
        data = {
            keyword: {"entry_id": entry.entry_id, "note": entry.note}
            for keyword, entry in index.entries.items()
        }
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def load_index(self) -> Index:
        """Load the sparse register from index.json, or return empty."""
        path = self.root / "index.json"
        if not path.exists():
            return Index()

        data = json.loads(path.read_text(encoding="utf-8"))
        index = Index()
        for keyword, entry_data in data.items():
            index.entries[keyword] = IndexEntry(
                keyword=keyword,
                entry_id=entry_data["entry_id"],
                note=entry_data["note"],
            )
        return index

    # --- Graph Sync ---

    def rebuild_graph_from_zettels(self) -> GraphData:
        """Rebuild the entire graph by scanning all zettel files."""
        graph = GraphData()
        for zettel in self.list_zettels():
            graph.add_node(zettel)
            for link in zettel.links:
                graph.add_edge(Edge(
                    source=zettel.id,
                    target=link.target,
                    context=link.context,
                    edge_type=link.edge_type,
                    strength=link.strength.numeric,
                ))
        return graph

    def sync_zettel_to_graph(self, zettel: Zettel, graph: GraphData) -> None:
        """Add/update a single zettel in the graph without full rebuild."""
        graph.add_node(zettel)
        # Remove old edges from this zettel
        graph.edges = [e for e in graph.edges if e.source != zettel.id]
        # Add current edges
        for link in zettel.links:
            graph.add_edge(Edge(
                source=zettel.id,
                target=link.target,
                context=link.context,
                edge_type=link.edge_type,
                strength=link.strength.numeric,
            ))
