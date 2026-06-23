"""Trellis core API facade. The MCP server and the web app are both thin adapters
over this object, which keeps the two read paths (agent search / human view)
consistent by construction."""
from __future__ import annotations

import os
from typing import Optional

from . import ingest
from . import refresh as refresh_mod
from . import search as search_mod
from .store import Store


class Trellis:
    def __init__(self, home: Optional[str] = None):
        home = home or os.environ.get("TRELLIS_HOME", os.path.join(os.getcwd(), ".trellis"))
        os.makedirs(home, exist_ok=True)
        self.home = home
        self.store = Store(home)

    # ---- write ------------------------------------------------------------
    def publish_artifact(self, html: str, title: str, tags: Optional[list] = None,
                         folder: str = "", manifest: Optional[dict] = None,
                         artifact_id: Optional[str] = None, data: Optional[dict] = None) -> dict:
        tags = tags or []
        manifest = manifest or {}
        aid = self.store.create_or_get(artifact_id, title, folder, tags)
        text = ingest.build_index_text(title, tags, folder, html, manifest)
        ver = self.store.add_version(aid, html=html, text=text, manifest=manifest, data=data)
        return {"id": aid, "version": ver, "url": f"/a/{aid}"}

    # ---- read -------------------------------------------------------------
    def search_memory(self, query: str, k: int = 5, folder: Optional[str] = None,
                      tags: Optional[list] = None) -> list:
        return search_mod.search(self.store, query, k=k, folder=folder, tags=tags)

    def get_artifact(self, artifact_id: str, version: Optional[int] = None) -> Optional[dict]:
        v = self.store.get_version(artifact_id, version)
        if not v:
            return None
        art = self.store.get_artifact(artifact_id)
        return {
            "id": artifact_id,
            "version": v.version,
            "title": art.title,
            "folder": art.folder,
            "tags": art.tags,
            "html": v.html,
            "text": v.text,
            "manifest": v.manifest,
            "data": v.data,
            "url": f"/a/{artifact_id}",
        }

    def list_artifacts(self) -> list:
        return [
            {"id": a.id, "title": a.title, "folder": a.folder, "tags": a.tags,
             "version": a.current_ver, "updated_at": a.updated_at, "url": f"/a/{a.id}"}
            for a in self.store.list_artifacts()
        ]

    # ---- refresh hook -----------------------------------------------------
    def refresh_artifact(self, artifact_id: str) -> dict:
        return refresh_mod.refresh(self, artifact_id)

    def close(self):
        self.store.close()
