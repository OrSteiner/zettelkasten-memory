"""Tiny HTML templates used to (re)render artifacts from data.

These stand in for the agent's rendering step. In production the agent supplies the
HTML directly; for refresh we re-render a known template from fresh data so the
loop is deterministic and needs no live model call.

All templates are self-contained HTML with inlined CSS — strict-CSP friendly
(no external requests), which is the Tier-1 (republish) security posture.
"""
from __future__ import annotations

import html as _html
import time

_CSS = """
<style>
  body{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#0f1116;color:#e6e8ee}
  .wrap{max-width:760px;margin:0 auto;padding:28px}
  h1{font-size:22px;margin:0 0 4px}
  .meta{color:#8b91a1;font-size:12px;margin-bottom:18px}
  .card{background:#171a22;border:1px solid #232838;border-radius:10px;padding:14px 16px;margin:10px 0}
  .done{opacity:.55;text-decoration:line-through}
  .kpi{display:flex;gap:14px;flex-wrap:wrap}
  .kpi .card{flex:1;min-width:140px;text-align:center}
  .kpi .n{font-size:30px;font-weight:700}
  .tag{display:inline-block;background:#222a3a;color:#9fb4ff;border-radius:6px;padding:1px 8px;font-size:11px;margin-right:6px}
  a{color:#9fb4ff}
</style>
"""


def _page(title: str, body: str) -> str:
    return (
        f"<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{_html.escape(title)}</title>{_CSS}</head>"
        f"<body><div class='wrap'>{body}"
        f"<p class='meta'>rendered {time.strftime('%Y-%m-%d %H:%M:%SZ', time.gmtime())}</p>"
        f"</div></body></html>"
    )


def task_board(data: dict) -> str:
    title = data.get("title", "Task Board")
    tasks = data.get("tasks", [])
    rows = "".join(
        f"<div class='card {'done' if t.get('done') else ''}'>"
        f"{'☑' if t.get('done') else '☐'} {_html.escape(t.get('text',''))}</div>"
        for t in tasks
    )
    done = sum(1 for t in tasks if t.get("done"))
    body = (
        f"<h1>{_html.escape(title)}</h1>"
        f"<div class='meta'>{done}/{len(tasks)} done</div>{rows}"
    )
    return _page(title, body)


def memory_dashboard(data: dict) -> str:
    """A self-updating index of what's in the memory layer matching a query.
    This is the artifact whose data changes when the library grows — perfect for
    demonstrating refresh."""
    title = data.get("title", "Memory Dashboard")
    q = data.get("query", "")
    items = data.get("items", [])
    cards = "".join(
        f"<div class='card'><a href='{_html.escape(it.get('url',''))}'>"
        f"{_html.escape(it.get('title',''))}</a>"
        f"<div class='meta'>{_html.escape(it.get('snippet',''))}</div></div>"
        for it in items
    )
    body = (
        f"<h1>{_html.escape(title)}</h1>"
        f"<div class='kpi'><div class='card'><div class='n'>{len(items)}</div>"
        f"<div class='meta'>artifacts matching “{_html.escape(q)}”</div></div></div>"
        f"{cards or '<div class=card>no matches yet</div>'}"
    )
    return _page(title, body)


def generic(data: dict) -> str:
    title = data.get("title", "Artifact")
    return _page(title, f"<h1>{_html.escape(title)}</h1><pre>{_html.escape(str(data))}</pre>")


TEMPLATES = {
    "task_board_v1": task_board,
    "memory_dashboard_v1": memory_dashboard,
    "generic_v1": generic,
}


def render(template_id: str, data: dict) -> str:
    fn = TEMPLATES.get(template_id, generic)
    return fn(data)
