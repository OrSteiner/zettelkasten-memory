"""Trellis artifact store: versioned blobs + SQLite metadata + FTS5 search index.

One substrate, two read paths (human view + agent MCP search) both go through here.
Stdlib only.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _new_id() -> str:
    # opaque, stable id; ULID-ish (time-sortable prefix + random)
    return "art_" + format(int(time.time() * 1000), "x") + uuid.uuid4().hex[:8]


@dataclass
class Version:
    artifact_id: str
    version: int
    html: str
    text: str
    manifest: dict = field(default_factory=dict)
    data: Optional[dict] = None
    created_at: str = ""


@dataclass
class Artifact:
    id: str
    title: str
    folder: str
    tags: list
    current_ver: int
    created_at: str
    updated_at: str


SCHEMA = """
CREATE TABLE IF NOT EXISTS artifacts(
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    folder TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '[]',
    current_ver INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS versions(
    artifact_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    html_path TEXT NOT NULL,
    text TEXT NOT NULL,
    manifest TEXT NOT NULL DEFAULT '{}',
    data_path TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY(artifact_id, version)
);
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(
    artifact_id UNINDEXED,
    version UNINDEXED,
    title, tags, folder, text,
    tokenize='porter'
);
"""


class Store:
    """Filesystem blobs + SQLite metadata/index. Single tenant in the prototype;
    every method is scoped so a tenant_id column drops in cleanly for multi-tenant."""

    def __init__(self, home: str):
        self.home = home
        self.blobs = os.path.join(home, "blobs")
        os.makedirs(self.blobs, exist_ok=True)
        # check_same_thread=False + an RLock lets the threaded web server share one
        # connection; the RLock serializes access and allows reentrant calls
        # (e.g. add_version -> get_artifact).
        self._lock = threading.RLock()
        self.db = sqlite3.connect(os.path.join(home, "trellis.db"), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self._lock:
            self.db.executescript(SCHEMA)
            self.db.commit()

    # ---- write path -------------------------------------------------------
    def create_or_get(self, artifact_id: Optional[str], title: str, folder: str, tags: list) -> str:
      with self._lock:
        if artifact_id:
            row = self.db.execute("SELECT id FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
            if row:
                self.db.execute(
                    "UPDATE artifacts SET title=?, folder=?, tags=?, updated_at=? WHERE id=?",
                    (title, folder, json.dumps(tags), _now(), artifact_id),
                )
                self.db.commit()
                return artifact_id
        aid = artifact_id or _new_id()
        now = _now()
        self.db.execute(
            "INSERT INTO artifacts(id,title,folder,tags,current_ver,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
            (aid, title, folder, json.dumps(tags), 0, now, now),
        )
        self.db.commit()
        return aid

    def add_version(self, artifact_id: str, html: str, text: str,
                    manifest: dict, data: Optional[dict]) -> int:
      with self._lock:
        cur = self.db.execute(
            "SELECT COALESCE(MAX(version),0) AS v FROM versions WHERE artifact_id=?",
            (artifact_id,),
        ).fetchone()
        ver = int(cur["v"]) + 1
        html_path = os.path.join(self.blobs, f"{artifact_id}.v{ver}.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        data_path = None
        if data is not None:
            data_path = os.path.join(self.blobs, f"{artifact_id}.v{ver}.data.json")
            with open(data_path, "w", encoding="utf-8") as f:
                json.dump(data, f)
        self.db.execute(
            "INSERT INTO versions(artifact_id,version,html_path,text,manifest,data_path,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (artifact_id, ver, html_path, text, json.dumps(manifest), data_path, _now()),
        )
        # refresh the FTS row: keep one searchable row per artifact (the current version)
        art = self.get_artifact(artifact_id)
        self.db.execute("DELETE FROM search WHERE artifact_id=?", (artifact_id,))
        self.db.execute(
            "INSERT INTO search(artifact_id,version,title,tags,folder,text) VALUES(?,?,?,?,?,?)",
            (artifact_id, ver, art.title, " ".join(art.tags), art.folder, text),
        )
        self.db.execute(
            "UPDATE artifacts SET current_ver=?, updated_at=? WHERE id=?",
            (ver, _now(), artifact_id),
        )
        self.db.commit()
        return ver

    # ---- read path --------------------------------------------------------
    def get_artifact(self, artifact_id: str) -> Optional[Artifact]:
        r = self.db.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
        if not r:
            return None
        return Artifact(
            id=r["id"], title=r["title"], folder=r["folder"],
            tags=json.loads(r["tags"]), current_ver=r["current_ver"],
            created_at=r["created_at"], updated_at=r["updated_at"],
        )

    def get_version(self, artifact_id: str, version: Optional[int] = None) -> Optional[Version]:
        art = self.get_artifact(artifact_id)
        if not art:
            return None
        ver = version or art.current_ver
        r = self.db.execute(
            "SELECT * FROM versions WHERE artifact_id=? AND version=?", (artifact_id, ver)
        ).fetchone()
        if not r:
            return None
        with open(r["html_path"], encoding="utf-8") as f:
            html = f.read()
        data = None
        if r["data_path"] and os.path.exists(r["data_path"]):
            with open(r["data_path"], encoding="utf-8") as f:
                data = json.load(f)
        return Version(
            artifact_id=artifact_id, version=ver, html=html, text=r["text"],
            manifest=json.loads(r["manifest"]), data=data, created_at=r["created_at"],
        )

    def list_artifacts(self) -> list:
        rows = self.db.execute(
            "SELECT * FROM artifacts ORDER BY updated_at DESC"
        ).fetchall()
        return [
            Artifact(id=r["id"], title=r["title"], folder=r["folder"],
                     tags=json.loads(r["tags"]), current_ver=r["current_ver"],
                     created_at=r["created_at"], updated_at=r["updated_at"])
            for r in rows
        ]

    def close(self):
        self.db.close()
