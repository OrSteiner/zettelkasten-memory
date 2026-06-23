"""The refresh hook. Resolves a version's data manifest to fresh data, re-renders,
and the caller republishes a new version.

Implements the source types Trellis owns directly:
  - query : re-run a search against the memory layer (deterministic, no model call)
  - http  : platform-side fetch of a URL returning JSON (server-side, never in the browser)
  - agent : NOT executed here. Trellis is the layer, not the agent. We return a
            callback descriptor so the *creating* agent re-runs and calls
            publish_artifact again. Stubbed for the prototype.

Security invariants:
  - http fetch happens here (server-side), so no credentials ever live in artifact HTML.
  - every refresh produces a new immutable version at the same stable URL.
"""
from __future__ import annotations

import json
import urllib.request
from typing import TYPE_CHECKING

from . import search as search_mod
from . import templates

if TYPE_CHECKING:
    from .core import Trellis


class AgentCallbackRequired(Exception):
    """Raised for source.type == 'agent': the creating agent must re-run.
    Carries the callback descriptor an orchestrator would deliver to the agent."""

    def __init__(self, descriptor: dict):
        self.descriptor = descriptor
        super().__init__("agent re-invocation required")


def resolve_data(trellis: "Trellis", manifest: dict) -> dict:
    src = (manifest or {}).get("source", {}) or {}
    stype = src.get("type")

    if stype == "query":
        q = src.get("query", "")
        results = search_mod.search(trellis.store, q, k=src.get("k", 10))
        return {
            "title": manifest.get("title", f"Memory: {q}"),
            "query": q,
            "items": results,
        }

    if stype == "http":
        url = src.get("url")
        if not url:
            raise ValueError("http source requires a url")
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:  # nosec - platform-side, allow-listed in prod
            payload = json.loads(resp.read().decode("utf-8"))
        # payload is expected to already match the template's data shape
        payload.setdefault("title", manifest.get("title", "Artifact"))
        return payload

    if stype == "agent":
        raise AgentCallbackRequired({
            "reason": "agent_re_invocation",
            "agent_prompt": src.get("agent_prompt", ""),
            "manifest": manifest,
            "instruction": "re-run, then call publish_artifact(id=..., html=..., manifest=...)",
        })

    raise ValueError(f"unknown source.type: {stype!r}")


def refresh(trellis: "Trellis", artifact_id: str) -> dict:
    """Re-run the latest manifest and republish a new version. Returns {id,version,url}."""
    ver = trellis.store.get_version(artifact_id)
    if not ver:
        raise KeyError(artifact_id)
    manifest = ver.manifest or {}
    data = resolve_data(trellis, manifest)
    template_id = (manifest.get("render", {}) or {}).get("template_id", "generic_v1")
    html = templates.render(template_id, data)
    # Persist the resolved data snapshot alongside the version. Tier-2 (live_snapshot)
    # serves it via a signed, expiring URL; for all tiers it is a useful audit record
    # of exactly what data this version rendered.
    return trellis.publish_artifact(
        html=html,
        title=ver_title(trellis, artifact_id),
        manifest=manifest,
        artifact_id=artifact_id,
        data=data,
    )


def ver_title(trellis: "Trellis", artifact_id: str) -> str:
    art = trellis.store.get_artifact(artifact_id)
    return art.title if art else "Artifact"
