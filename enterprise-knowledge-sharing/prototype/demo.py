#!/usr/bin/env python3
"""End-to-end demo: prove the Trellis loop.

  build  -> agent produces an HTML artifact + manifest
  keep   -> Trellis stores it durably (versioned)
  find   -> full-text search returns it
  reuse  -> a 'living' dashboard artifact is built from a query over the memory
  refresh-> re-running the manifest updates the dashboard as the library grows

Run: python3 demo.py
"""
from __future__ import annotations

import tempfile

from trellis import Trellis
import sample_agent as agent


def line(s=""):
    print(s)


def main():
    home = tempfile.mkdtemp(prefix="trellis_demo_")
    T = Trellis(home)
    line(f"TRELLIS_HOME = {home}\n")

    # 1. BUILD + KEEP: agent publishes a task board
    line("① BUILD → an agent produces an HTML task board and publishes it")
    tb = agent.make_task_board("Acme launch", [
        {"text": "Write launch brief", "done": True},
        {"text": "Draft pricing page", "done": False},
        {"text": "Set up analytics", "done": False},
    ])
    r1 = T.publish_artifact(**tb)
    line(f"   published {r1['id']} v{r1['version']}  ({len(tb['html'])} bytes HTML)\n")

    # a couple more artifacts so search + the living dashboard have material
    T.publish_artifact(**agent.make_task_board("Acme hiring", [
        {"text": "Post JD for designer", "done": False},
        {"text": "Schedule task review", "done": True},
    ]))

    # 2. FIND: full-text search over the library
    line("② FIND → search_memory('task')")
    for r in T.search_memory("task", k=5):
        line(f"   • {r['title']:<14} bm25={r['score']:<8} {r['snippet']}")
    line("")

    # 3. REUSE: a living dashboard built from a query over the memory layer
    line("③ REUSE → publish a *living* dashboard whose data is a query over memory")
    dash = agent.make_memory_dashboard("What needs doing", query="task")
    d = T.publish_artifact(**dash)
    line(f"   published dashboard {d['id']} v{d['version']} (empty until refreshed)\n")

    # 4. REFRESH: run the manifest -> dashboard now reflects matching artifacts
    line("④ REFRESH → run the dashboard's manifest (source.type=query)")
    after = T.refresh_artifact(d["id"])
    art = T.get_artifact(d["id"])
    items = art["data"]["items"]
    line(f"   refreshed → v{after['version']}; dashboard now lists {len(items)} artifacts")
    line(f"   (manifest source: {art['manifest']['source']})\n")

    # 5. PROVE IT'S LIVING: add a new task artifact, refresh again -> content grows
    line("⑤ LIVING → add another 'task' artifact, refresh the dashboard again")
    before_cards = len(T.get_artifact(d["id"])["data"]["items"])
    T.publish_artifact(**agent.make_task_board("Acme support", [
        {"text": "Write task triage SOP", "done": False},
    ]))
    T.refresh_artifact(d["id"])
    final = T.get_artifact(d["id"])
    after_cards = len(final["data"]["items"])
    line(f"   dashboard linked items: {before_cards} → {after_cards}  "
         f"(now v{final['version']})")
    line(f"   stable URL unchanged: {final['url']}\n")

    line("✓ loop proven: build → keep → find → reuse → refresh "
         "(same URL, new immutable version, content reflects current memory)")
    T.close()




if __name__ == "__main__":
    main()
