# Trellis — Technical Architecture

**Version:** 0.1 — 2026-06-14
**Scope:** The memory layer (store + ingest + search + MCP + refresh hook). Not the agent.
**Companion:** `PRD.md`. Implemented by `prototype/`.

---

## 1. Principles

1. **The platform owns data and identity, not the artifact.** Artifacts are untrusted HTML; they never hold credentials and never talk to data sources directly. All data access flows through Trellis with scoped, short-lived, signed grants.
2. **One substrate, two read paths.** The same store serves (a) the human artifact view and (b) the agent MCP search. They must never diverge.
3. **MCP is the contract.** Anything an agent can do (publish, search, fetch, refresh) is an MCP tool. The web API mirrors it.
4. **Cross-vendor by construction.** No dependency on a specific model provider. Plain HTML in, MCP out.
5. **Cheap to run.** SMB economics: zero-floor infra, no per-seat external services in the base path.

---

## 2. Component map

```
                         ┌─────────────────────────────────────────┐
                         │                Trellis                   │
   Coding agent ──MCP──▶ │  ┌────────────┐   ┌──────────────────┐   │
   (Claude/Cursor/…)     │  │ MCP Server │──▶│   Core library   │   │
                         │  │ (stdio /   │   │  store · ingest  │   │
   Human ──HTTP/browser▶ │  │  HTTP)     │   │  search · refresh│   │
                         │  └────────────┘   └───────┬──────────┘   │
                         │  ┌────────────┐           │              │
                         │  │ Web app    │───────────┘              │
                         │  │ (publish/  │   ┌──────────────────┐   │
                         │  │  view/     │──▶│  Artifact Store  │   │
                         │  │  refresh)  │   │  FS blobs +      │   │
                         │  └────────────┘   │  SQLite (meta +  │   │
                         │                    │  FTS5 index)    │   │
                         │                    └──────────────────┘   │
                         └─────────────────────────────────────────┘
```

Both the MCP server and the web app are thin adapters over one **core library**. That guarantees the two read paths stay consistent.

---

## 3. Data model

### Artifact
```
artifact:
  id            stable, opaque (e.g. art_<ulid>)
  title
  folder        path-like string, e.g. "Projects/Acme"
  tags          [string]
  current_ver   int
  created_at, updated_at
```

### Version (immutable; nothing is ever silently deleted)
```
version:
  artifact_id
  version       int (monotonic)
  html_path     blob on disk (the rendered artifact)
  text          extracted searchable text (title + tags + visible HTML text + manifest summary)
  manifest      JSON (see below)
  data_path     optional: the data snapshot this version rendered (for Tier-2)
  created_at
```

### Data manifest — the "hook" payload
The manifest is what makes an artifact *refreshable*. It records how to reproduce the artifact's data.
```jsonc
{
  "kind": "republish" | "live_snapshot",
  "source": {                 // how to get fresh data
    "type": "agent" | "query" | "http",
    "agent_prompt": "...",    // for type=agent: re-invoke creating agent
    "query": "...",           // for type=query: re-run against the index/store
    "url": "..."              // for type=http: platform-side fetch (never client-side)
  },
  "render": {                 // how data becomes HTML
    "template_id": "task_board_v1",
    "binding": "table"        // where data plugs into the template
  },
  "schedule": "manual" | "hourly" | "daily"
}
```

---

## 4. Storage choices (MVP → production)

| Concern | MVP | Production path |
|---|---|---|
| Blobs (HTML, snapshots) | local filesystem | S3/R2 object storage |
| Metadata + versions | SQLite | Postgres |
| Search | **SQLite FTS5** (real keyword/BM25) | + embeddings (Chroma/Turbopuffer) for hybrid |
| Queue/refresh | inline / cron | job queue (e.g. background workers) |

FTS5 gives genuine ranked full-text search at a $0 floor — the right MVP choice. Semantic/hybrid is a retrieval-quality upgrade (P1), not a prerequisite for the loop.

---

## 5. Ingestion pipeline

On `publish(html, meta, manifest)`:
1. Persist HTML blob → new version row.
2. **Extract text:** title + tags + folder + visible text from HTML (strip tags/scripts/styles) + manifest summary.
3. **Index:** upsert into FTS5 (`artifact_id`, `version`, `text`, `tags`, `folder`).
4. Update `artifact.current_ver`.

Source ingestion (P1) follows the same path: any file → Docling (OSS, any format) → text → same FTS index. **Artifacts and sources share one index**, so an agent searching "Acme pricing" finds both the source PDF and the dashboard built from it.

---

## 6. Search

- **Query:** `search_memory(query, k=5, folder=?, tags=?)`.
- **MVP ranking:** FTS5 BM25 over extracted text, optional folder/tag filters, return top-k with snippet + artifact URL + version.
- **Production:** hybrid = BM25 ∪ vector similarity, reranked. The MCP tool signature is unchanged — quality improves underneath.

---

## 7. MCP contract (the public surface)

Transport: **JSON-RPC 2.0 over stdio** (the MCP wire protocol). Methods implemented: `initialize`, `tools/list`, `tools/call`, `resources/list`, `resources/read`.

### Tools
| Tool | Args | Returns |
|---|---|---|
| `search_memory` | `query`, `k?`, `folder?`, `tags?` | ranked `[{id, title, snippet, url, version}]` |
| `get_artifact` | `id`, `version?` | `{id, title, html, text, manifest, url}` |
| `publish_artifact` | `html`, `title`, `tags?`, `folder?`, `manifest?` | `{id, version, url}` |
| `refresh_artifact` | `id` | `{id, version, url}` (new version) |

### Resources
- Each artifact is addressable as `trellis://artifact/<id>` (latest) and `trellis://artifact/<id>@<version>`.
- `resources/list` returns the library; `resources/read` returns artifact text/metadata for context injection.

**Tools vs resources rationale (from research):** search is a *tool* (query in → ranked results out); individual artifacts are *resources* (read-only, URI-addressed) so a client can pull a known artifact into context cheaply.

---

## 8. The refresh hook — three tiers

| Tier | Mechanism | Freshness | Cost/refresh | Security | When |
|---|---|---|---|---|---|
| **1 (default)** | Re-run manifest → **republish full HTML** | bounded by trigger | high (LLM tokens if `type=agent`) | lowest (static, strict-CSP OK) | MVP, most artifacts |
| **2** | Platform keeps **signed static JSON snapshot**; artifact fetches *that* at view-time | fresh on open | low/view | medium (no live keys; signed URL) | dashboards needing freshness |
| **3** | **Webhook/event-triggered** regen (fires Tier 1 or 2) | event-driven | lowest (only on change) | med-high (trigger auth) | later, low-latency needs |

**Invariants across all tiers:**
- The artifact never holds a long-lived credential. Tier-2 fetch targets a **signed, expiring URL** to a static snapshot the platform produced — analogous to embedded-analytics signed JWTs (Metabase/Tableau).
- Refresh always produces a **new immutable version**; the URL is stable, history is retained.
- `type=http` fetches happen **server-side** during refresh, not in the browser.

### Tier-1 flow
```
refresh_artifact(id)
  → load latest manifest
  → resolve data via manifest.source
       agent  : enqueue re-invocation of creating agent with agent_prompt   (out of scope: we don't run the agent; we call back to it)
       query  : run query against the store/index                            ← implemented in prototype
       http   : platform-side fetch of url                                   ← implemented (server-side)
  → render template(render.template_id) with data
  → publish new version (same id, version+1)
```

> Note on "we build the layer, not the agent": for `source.type = agent`, Trellis does not run the model. It exposes a **callback** (the manifest + a webhook/MCP notification) so the *creating* agent re-runs and calls `publish_artifact` again. The prototype demonstrates `query` and `http` sources directly (no external agent needed) and stubs the `agent` callback.

---

## 9. Security model (SMB-appropriate)

- **Render isolation:** artifacts served from a **separate origin** (`*.usercontent.<host>`) with a strict CSP; in the prototype, served with `sandbox` + CSP headers and `Content-Disposition` discipline. Same-origin policy is the wall; tenants never share an origin.
- **No client credentials, ever.** All data access is platform-mediated. Tier-2 uses signed expiring URLs to *static* snapshots (no DB reachable from the browser).
- **Tenant isolation:** every store query is scoped by tenant id (single-tenant in prototype; column-scoped design ready for multi-tenant).
- **Audit:** every publish/refresh is an immutable version with timestamp + actor — the natural audit log.
- Deferred to upmarket motion: SSO/SCIM/SOC2 (see `MARKET-RESEARCH.md`).

---

## 10. Prototype mapping

| Architecture piece | Prototype file |
|---|---|
| Data model + DB + FTS5 | `prototype/trellis/store.py` |
| Ingestion (extract + index) | `prototype/trellis/ingest.py` |
| Search (BM25) | `prototype/trellis/search.py` |
| Refresh hook (Tier 1: query/http; Tier 2 snapshot) | `prototype/trellis/refresh.py` |
| Core API facade | `prototype/trellis/core.py` |
| MCP server (JSON-RPC/stdio) | `prototype/mcp_server.py` |
| Web app (publish/view/refresh, sandboxed render) | `prototype/web.py` |
| Sample agent (produces HTML + manifest) | `prototype/sample_agent.py` |
| End-to-end loop demo | `prototype/demo.py` |
| Tests | `prototype/test_loop.py` |

Dependencies: **Python 3.11 stdlib only** (sqlite3 + http.server). No external services, no API keys — runs anywhere.
