"""Stand-in for a coding agent that produces HTML artifacts + data manifests.

Trellis does not run the agent; this just mimics the *output* an agent would
hand to `publish_artifact`: rendered HTML plus a manifest describing how to
refresh it.
"""
from __future__ import annotations

from trellis import templates


def make_task_board(title: str, tasks: list[dict]) -> dict:
    """A static task board artifact (snapshot). Manifest is republish/agent:
    refreshing it would call back to the agent (not run here)."""
    html = templates.task_board({"title": title, "tasks": tasks})
    manifest = {
        "kind": "republish",
        "title": title,
        "source": {"type": "agent", "agent_prompt": f"Update the task board '{title}'"},
        "render": {"template_id": "task_board_v1"},
        "schedule": "manual",
    }
    return {"html": html, "title": title, "tags": ["tasks", "project"],
            "folder": "Projects/Acme", "manifest": manifest}


def make_memory_dashboard(title: str, query: str) -> dict:
    """A *living* artifact: a dashboard of memory-layer items matching a query.
    Manifest source.type=query, so Trellis can refresh it itself (no model call)
    — its content changes as the library grows."""
    # initial render with empty items; refresh fills it in
    html = templates.memory_dashboard({"title": title, "query": query, "items": []})
    manifest = {
        "kind": "republish",
        "title": title,
        "source": {"type": "query", "query": query, "k": 10},
        "render": {"template_id": "memory_dashboard_v1"},
        "schedule": "hourly",
    }
    return {"html": html, "title": title, "tags": ["dashboard", "live"],
            "folder": "Dashboards", "manifest": manifest}
