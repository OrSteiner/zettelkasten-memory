"""Search over the FTS5 index (BM25). MVP keyword search; the MCP tool signature
is stable so hybrid/semantic can drop in underneath later."""
from __future__ import annotations

import re
from typing import Optional

from .store import Store

_TOKEN = re.compile(r"[A-Za-z0-9]+")


def _to_match(query: str) -> str:
    """Build a safe FTS5 MATCH string: AND of quoted tokens. Avoids syntax errors
    from user punctuation and accidental FTS operators."""
    tokens = _TOKEN.findall(query or "")
    if not tokens:
        return ""
    return " AND ".join(f'"{t}"' for t in tokens)


def search(store: Store, query: str, k: int = 5,
           folder: Optional[str] = None, tags: Optional[list] = None) -> list[dict]:
    match = _to_match(query)
    if not match:
        return []
    sql = (
        "SELECT artifact_id, version, title, "
        "snippet(search, 5, '[', ']', '…', 12) AS snippet, "
        "bm25(search) AS score "
        "FROM search WHERE search MATCH ?"
    )
    params: list = [match]
    if folder:
        sql += " AND folder = ?"
        params.append(folder)
    if tags:
        # require each tag to appear in the tags column
        for t in tags:
            sql += " AND tags LIKE ?"
            params.append(f"%{t}%")
    sql += " ORDER BY score LIMIT ?"
    params.append(k)
    rows = store.db.execute(sql, params).fetchall()
    return [
        {
            "id": r["artifact_id"],
            "version": r["version"],
            "title": r["title"],
            "snippet": r["snippet"],
            "score": round(r["score"], 4),
            "url": f"/a/{r['artifact_id']}",
        }
        for r in rows
    ]
