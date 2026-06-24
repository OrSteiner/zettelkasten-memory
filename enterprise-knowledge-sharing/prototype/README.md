# Trellis prototype

A runnable proof of the **loop**: an agent publishes an HTML artifact → Trellis
auto-ingests + indexes it → it's searchable → it's served back to any agent over
**MCP** → a **refresh hook** keeps it current at a stable URL.

**Python 3.11 stdlib only.** No pip installs, no API keys, no external services.
(Search = SQLite FTS5; MCP = hand-rolled JSON-RPC over stdio.)

## Run it

```bash
cd prototype

# 1. End-to-end loop demo (build → keep → find → reuse → refresh)
python3 demo.py

# 2. Test suite (core loop + versioning + refresh hooks + a real MCP handshake)
python3 test_loop.py

# 3. Web app (human read path): library, search, sandboxed artifact viewer, refresh
TRELLIS_HOME=/tmp/trellis python3 web.py 8765
#   then open http://127.0.0.1:8765

# 4. MCP server (agent read/write path) — speaks JSON-RPC over stdio
TRELLIS_HOME=/tmp/trellis python3 mcp_server.py
```

### Drive the MCP server by hand

```bash
printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}}}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
 '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"publish_artifact","arguments":{"html":"<h1>Hello</h1><p>quarterly revenue</p>","title":"Q3"}}}' \
 '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"search_memory","arguments":{"query":"revenue"}}}' \
 | TRELLIS_HOME=/tmp/trellis python3 mcp_server.py
```

## Layout

| File | Role |
|---|---|
| `trellis/store.py` | versioned blobs + SQLite metadata + FTS5 index |
| `trellis/ingest.py` | HTML → searchable text |
| `trellis/search.py` | BM25 search |
| `trellis/templates.py` | HTML templates used to (re)render artifacts on refresh |
| `trellis/refresh.py` | the refresh hook (query / http / agent-callback sources) |
| `trellis/core.py` | `Trellis` facade — single source of truth for both read paths |
| `mcp_server.py` | MCP server (JSON-RPC/stdio): `search_memory`, `get_artifact`, `publish_artifact`, `refresh_artifact` + artifact resources |
| `web.py` | web app: library, search, sandboxed viewer (`/raw` with strict CSP), refresh |
| `sample_agent.py` | stand-in agent that emits HTML + a data manifest |
| `demo.py` | the end-to-end loop |
| `test_loop.py` | tests (incl. a subprocess MCP handshake) |

## What the prototype proves vs. stubs

**Proves (real, runs):**
- Publish → auto-ingest → full-text search across the library
- Versioning: same `id`/URL, new immutable version, old versions retained
- MCP server works over stdio (real `initialize`/`tools`/`resources` handshake)
- Refresh hook Tier-1 with `source.type=query` (living dashboard) and `source.type=http` (server-side fetch)
- Sandboxed render: artifact HTML served with a strict CSP, embedded via a `sandbox`ed iframe

**Stubbed / simplified (see `ARCHITECTURE.md` for the production path):**
- `source.type=agent` raises a callback descriptor instead of running a model (Trellis is the layer, not the agent)
- Search is keyword/BM25 only (semantic/hybrid is the P1 retrieval-quality upgrade)
- Single origin with CSP approximates the production "separate origin per artifact"
- Single-tenant; signed-URL snapshots are served plainly (the signing/expiry is described, not enforced)
- No auth/SSO (out of scope for the SMB MVP)
