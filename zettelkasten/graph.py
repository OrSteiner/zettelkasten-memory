"""
Graph traversal and view execution engine.

The graph is heterarchical — no fixed tree. Views define how to walk it.
Supports BFS/DFS traversal, cluster detection, path finding, and
weighted relevance scoring for dynamic context assembly.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime

from .models import Edge, EdgeType, GraphData, ViewDefinition, ZettelType


@dataclass
class TraversalResult:
    """Result of a graph traversal — the zettel IDs found and the paths taken."""
    zettel_ids: list[str]                  # Ordered by relevance
    edges_traversed: list[Edge]            # The edges walked
    depth_map: dict[str, int]              # zettel_id -> depth from start
    scores: dict[str, float]              # zettel_id -> relevance score


class GraphEngine:
    """
    Traversal and analysis engine over the heterarchical knowledge graph.
    """

    def __init__(self, graph: GraphData) -> None:
        self.graph = graph
        self._adjacency: dict[str, list[Edge]] = defaultdict(list)
        self._reverse: dict[str, list[Edge]] = defaultdict(list)
        self._rebuild_adjacency()

    def _rebuild_adjacency(self) -> None:
        self._adjacency.clear()
        self._reverse.clear()
        for edge in self.graph.edges:
            self._adjacency[edge.source].append(edge)
            self._reverse[edge.target].append(edge)

    def reload(self, graph: GraphData) -> None:
        self.graph = graph
        self._rebuild_adjacency()

    # --- Traversal ---

    def traverse_bfs(self, start_id: str, max_depth: int = 2,
                     edge_types: list[EdgeType] | None = None,
                     node_types: list[ZettelType] | None = None,
                     min_strength: float = 0.0) -> TraversalResult:
        """
        Breadth-first traversal from a starting node.
        Returns nodes ordered by distance, scored by edge strength and depth.
        """
        visited: dict[str, int] = {}       # node_id -> depth
        scores: dict[str, float] = {}
        edges_walked: list[Edge] = []
        queue: deque[tuple[str, int, float]] = deque()
        queue.append((start_id, 0, 1.0))

        while queue:
            node_id, depth, accumulated_score = queue.popleft()

            if node_id in visited:
                continue
            visited[node_id] = depth
            scores[node_id] = accumulated_score

            if depth >= max_depth:
                continue

            # Walk outgoing edges
            for edge in self._adjacency.get(node_id, []):
                if edge.target in visited:
                    continue
                if edge_types and edge.edge_type not in edge_types:
                    continue
                if edge.strength < min_strength:
                    continue
                if node_types:
                    target_info = self.graph.nodes.get(edge.target, {})
                    if target_info.get("type") and ZettelType(target_info["type"]) not in node_types:
                        continue

                edges_walked.append(edge)
                child_score = accumulated_score * edge.strength * (0.7 ** depth)
                queue.append((edge.target, depth + 1, child_score))

            # Also walk incoming edges (heterarchical — bidirectional)
            for edge in self._reverse.get(node_id, []):
                if edge.source in visited:
                    continue
                if edge_types and edge.edge_type not in edge_types:
                    continue
                if edge.strength < min_strength:
                    continue
                if node_types:
                    source_info = self.graph.nodes.get(edge.source, {})
                    if source_info.get("type") and ZettelType(source_info["type"]) not in node_types:
                        continue

                edges_walked.append(edge)
                child_score = accumulated_score * edge.strength * (0.7 ** depth)
                queue.append((edge.source, depth + 1, child_score))

        # Sort by score descending (most relevant first)
        sorted_ids = sorted(visited.keys(), key=lambda nid: scores.get(nid, 0), reverse=True)

        return TraversalResult(
            zettel_ids=sorted_ids,
            edges_traversed=edges_walked,
            depth_map=visited,
            scores=scores,
        )

    def neighborhood(self, zettel_id: str, hops: int = 1) -> set[str]:
        """Get all nodes within N hops (bidirectional)."""
        return self.graph.subgraph(zettel_id, max_depth=hops)

    # --- Cluster Detection ---

    def find_clusters(self, min_size: int = 3) -> list[set[str]]:
        """
        Find connected components in the graph.
        Returns clusters of min_size or larger.
        """
        visited = set()
        clusters = []

        for node_id in self.graph.nodes:
            if node_id in visited:
                continue
            cluster = set()
            queue = deque([node_id])
            while queue:
                current = queue.popleft()
                if current in visited:
                    continue
                visited.add(current)
                cluster.add(current)
                for neighbor in self.graph.neighbors(current):
                    if neighbor not in visited:
                        queue.append(neighbor)
            if len(cluster) >= min_size:
                clusters.append(cluster)

        return clusters

    def find_dense_clusters(self, min_density: float = 0.5, min_size: int = 3) -> list[set[str]]:
        """
        Find clusters where the ratio of actual edges to possible edges
        exceeds min_density. These are tightly-interconnected groups.
        """
        clusters = self.find_clusters(min_size=min_size)
        dense = []
        for cluster in clusters:
            n = len(cluster)
            if n < 2:
                continue
            max_edges = n * (n - 1)  # directed
            actual = sum(
                1 for e in self.graph.edges
                if e.source in cluster and e.target in cluster
            )
            density = actual / max_edges if max_edges > 0 else 0
            if density >= min_density:
                dense.append(cluster)
        return dense

    def clusters_without_structure_note(self) -> list[set[str]]:
        """Find clusters that have no structure note — candidates for creating one."""
        clusters = self.find_clusters()
        result = []
        for cluster in clusters:
            has_structure = any(
                self.graph.nodes.get(nid, {}).get("type") in ("structure", "hub")
                for nid in cluster
            )
            if not has_structure:
                result.append(cluster)
        return result

    # --- Path Finding ---

    def shortest_path(self, from_id: str, to_id: str) -> list[str] | None:
        """BFS shortest path between two nodes."""
        if from_id == to_id:
            return [from_id]

        visited = {from_id}
        queue: deque[list[str]] = deque([[from_id]])

        while queue:
            path = queue.popleft()
            current = path[-1]

            for neighbor in self.graph.neighbors(current):
                if neighbor == to_id:
                    return path + [neighbor]
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(path + [neighbor])

        return None

    # --- View Execution ---

    def execute_view(self, view: ViewDefinition) -> TraversalResult:
        """
        Execute a named view — a defined traversal strategy over the graph.
        """
        # Determine start point
        start = view.entry_point
        if not start:
            # If no entry point, find the first hub or structure note matching tags
            for nid, info in self.graph.nodes.items():
                if info.get("type") in ("hub", "structure"):
                    start = nid
                    break
            if not start:
                return TraversalResult([], [], {}, {})

        result = self.traverse_bfs(
            start_id=start,
            max_depth=view.max_depth,
            edge_types=view.filter_edge_types or None,
            node_types=view.filter_types or None,
        )

        # Apply tag filter if specified
        if view.filter_tags:
            tag_set = set(t.lower() for t in view.filter_tags)
            # We can't filter by tags here without loading zettels,
            # so we return the full result and let the caller filter.
            # This is intentional — the graph stores minimal node info.

        # Apply sorting
        if view.sort_by == "chronological":
            # Sort by ID (timestamp-based IDs are chronological)
            result.zettel_ids.sort()
        elif view.sort_by == "strength":
            result.zettel_ids.sort(key=lambda nid: result.scores.get(nid, 0), reverse=True)
        # "relevance" is already the default from BFS scoring

        return result

    # --- Edge Analytics ---

    def record_traversal(self, edge: Edge) -> None:
        """Record that an edge was traversed (for strength recalculation)."""
        edge.traversal_count += 1
        edge.last_traversed = datetime.now()

    def most_traversed_edges(self, top_n: int = 10) -> list[Edge]:
        """Find the most frequently traversed edges."""
        return sorted(self.graph.edges, key=lambda e: e.traversal_count, reverse=True)[:top_n]

    def weakest_edges(self, threshold: float = 0.3) -> list[Edge]:
        """Find edges below a strength threshold — candidates for pruning."""
        return [e for e in self.graph.edges if e.strength <= threshold]

    # --- Stats ---

    def stats(self) -> dict:
        """Summary statistics about the graph."""
        type_counts = defaultdict(int)
        for info in self.graph.nodes.values():
            type_counts[info.get("type", "unknown")] += 1

        edge_type_counts = defaultdict(int)
        for edge in self.graph.edges:
            edge_type_counts[edge.edge_type.value] += 1

        return {
            "total_nodes": len(self.graph.nodes),
            "total_edges": len(self.graph.edges),
            "node_types": dict(type_counts),
            "edge_types": dict(edge_type_counts),
            "orphans": len(self.graph.orphans()),
            "clusters": len(self.find_clusters()),
            "avg_edges_per_node": (
                len(self.graph.edges) / len(self.graph.nodes)
                if self.graph.nodes else 0
            ),
        }
