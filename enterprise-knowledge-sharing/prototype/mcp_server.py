#!/usr/bin/env python3
"""Trellis MCP server — JSON-RPC 2.0 over stdio (the MCP wire protocol).

Newline-delimited JSON messages on stdin/stdout. Implements the MCP methods a
client needs to discover and use Trellis: initialize, tools/list, tools/call,
resources/list, resources/read.

This is a real MCP server (no SDK dependency) — any MCP-capable agent that speaks
stdio JSON-RPC can drive it. Run: TRELLIS_HOME=/path python3 mcp_server.py
"""
from __future__ import annotations

import json
import sys

from trellis import Trellis

PROTOCOL_VERSION = "2025-06-18"

T = Trellis()  # uses $TRELLIS_HOME

TOOLS = [
    {
        "name": "search_memory",
        "description": "Full-text search across the artifact/memory library. Returns ranked results with snippets and URLs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "k": {"type": "integer", "default": 5},
                "folder": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_artifact",
        "description": "Fetch a stored artifact (HTML + text + manifest) by id, optionally a specific version.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "version": {"type": "integer"},
            },
            "required": ["id"],
        },
    },
    {
        "name": "publish_artifact",
        "description": "Publish an HTML artifact into the memory layer. Re-publishing with the same id makes a new version at the same URL.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "html": {"type": "string"},
                "title": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "folder": {"type": "string"},
                "manifest": {"type": "object"},
                "id": {"type": "string"},
            },
            "required": ["html", "title"],
        },
    },
    {
        "name": "refresh_artifact",
        "description": "Re-run an artifact's data manifest and republish a new version at the same URL.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
    },
]


def _text_content(obj) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(obj, indent=2)}]}


def call_tool(name: str, args: dict) -> dict:
    if name == "search_memory":
        return _text_content(T.search_memory(
            args["query"], k=args.get("k", 5),
            folder=args.get("folder"), tags=args.get("tags")))
    if name == "get_artifact":
        art = T.get_artifact(args["id"], args.get("version"))
        if not art:
            return {"content": [{"type": "text", "text": "not found"}], "isError": True}
        # keep payload lean for context: omit raw html unless small
        slim = {k: v for k, v in art.items() if k != "html"}
        slim["html_len"] = len(art["html"])
        return _text_content(slim)
    if name == "publish_artifact":
        return _text_content(T.publish_artifact(
            html=args["html"], title=args["title"], tags=args.get("tags"),
            folder=args.get("folder", ""), manifest=args.get("manifest"),
            artifact_id=args.get("id")))
    if name == "refresh_artifact":
        return _text_content(T.refresh_artifact(args["id"]))
    return {"content": [{"type": "text", "text": f"unknown tool {name}"}], "isError": True}


def list_resources() -> dict:
    res = []
    for a in T.list_artifacts():
        res.append({
            "uri": f"trellis://artifact/{a['id']}",
            "name": a["title"],
            "description": f"folder={a['folder']} v{a['version']}",
            "mimeType": "text/html",
        })
    return {"resources": res}


def read_resource(uri: str) -> dict:
    # trellis://artifact/<id>[@<version>]
    rest = uri.split("trellis://artifact/", 1)[-1]
    version = None
    if "@" in rest:
        rest, v = rest.split("@", 1)
        version = int(v)
    art = T.get_artifact(rest, version)
    if not art:
        return {"contents": []}
    return {"contents": [{"uri": uri, "mimeType": "text/html", "text": art["html"]}]}


def handle(msg: dict):
    """Return a response dict, or None for notifications."""
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params", {}) or {}

    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "trellis", "version": "0.1.0"},
        }
    elif method == "notifications/initialized":
        return None
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        result = call_tool(params.get("name"), params.get("arguments", {}) or {})
    elif method == "resources/list":
        result = list_resources()
    elif method == "resources/read":
        result = read_resource(params.get("uri", ""))
    elif method == "ping":
        result = {}
    else:
        if mid is None:
            return None
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}

    if mid is None:  # it was a notification
        return None
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            resp = handle(msg)
        except Exception as e:  # surface as JSON-RPC error, never crash the loop
            resp = {"jsonrpc": "2.0", "id": msg.get("id"),
                    "error": {"code": -32000, "message": str(e)}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
