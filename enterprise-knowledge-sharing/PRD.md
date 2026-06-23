# Trellis — Product Requirements Document

**Working name:** Trellis *(placeholder — the lattice knowledge grows on)*
**Version:** 0.1 — 2026-06-14
**Status:** Concept → MVP definition
**Grounding research:** `AGENT-MEMORY-RESEARCH.md`, `MARKET-RESEARCH.md`

---

## 1. One-liner

> **The home and memory for everything your agents build — searchable by you, and by your next agent.**

Trellis is a memory/source layer (not an agent) for SMBs and solo operators who work with AI agents. Agents publish **rich HTML artifacts** as the durable unit of memory; everything is auto-ingested into a search index; and that search is served back to *any* agent over **MCP**. Artifacts can stay current via a **refresh hook** that routes through Trellis, never through the artifact itself.

---

## 2. Problem

Coding/AI agents now let one person produce rich artifacts — dashboards, task boards, specs, mini-tools — as HTML. But that output is **orphaned**:

- **Trapped per-vendor & per-chat.** Claude Artifacts, ChatGPT Canvas, v0 each keep artifacts in their own walled garden; delete the chat and the artifact is gone ("no trash bin, no undo"). Cowork files in ephemeral dirs are "silently deleted on cleanup."
- **Not searchable.** Canvas content "cannot be searched"; Claude's artifacts space is browse-by-recency at best. You can't find the thing you made three weeks ago.
- **Not fed back to agents.** The artifact you built is invisible to your *next* agent run. Memory tools (Mem0, Zep, etc.) flatten everything to text facts — they don't keep the rendered artifact, and they don't serve it back as a first-class object.
- **Dead on publish.** Most artifacts are static snapshots; the data goes stale the moment it's generated.

**Net:** the production of knowledge has outrun the layer for keeping, finding, and reusing it.

---

## 3. Who it's for

- **The Solo Operator** — a founder/freelancer/consultant who lives in Claude/ChatGPT/Cursor, generates lots of artifacts, and loses track of them. Primary persona.
- **The Small Team (2–15)** — an agency or startup pod that wants a shared, searchable home for what everyone's agents produce, without standing up infra.
- **Explicitly NOT (v1):** 3,000-person enterprises with CISO review gauntlets and SSO mandates. That's a later motion; the SMB wedge dodges the hardest security/procurement risks (see research).

---

## 4. What it is / isn't

| Trellis IS | Trellis IS NOT |
|---|---|
| A memory + source layer | An agent / chatbot |
| A durable, searchable home for HTML artifacts | A vendor-locked artifact viewer |
| Cross-agent (any agent reads/writes via MCP) | Tied to one model provider |
| An MCP search endpoint for agents | A RAG SDK you wire up yourself |
| Owner of data access + refresh | A place you paste API keys into HTML |

---

## 5. The core loop (the product in one diagram)

```
  Agent builds HTML artifact + data manifest
                 │ publish (API / MCP tool / drop file)
                 ▼
        ┌──────────────────┐      auto-ingest      ┌─────────────┐
        │  Artifact Store  │ ───────────────────▶ │ Search Index│
        │ (HTML+meta+data) │                       │   (FTS)     │
        └──────────────────┘                       └─────────────┘
            │  view (browser)                          ▲  search (MCP tool)
            ▼                                          │
        Human reads/                          Next agent retrieves
        comments                              context + past artifacts
            │                                          │
            └──────── refresh hook (republish / live snapshot) ◀──┘
```

The same store feeds **two read paths**: the human artifact view, and the agent MCP search. That duality is the whole thesis.

---

## 6. Features

### P0 — MVP (proves the loop)

1. **Publish an artifact.** Accept an HTML file (+ optional title, tags, folder, and a **data manifest** describing what produced it). Via REST API, an MCP tool (`publish_artifact`), or file drop. Returns a stable URL + artifact ID.
2. **Durable artifact store.** Versioned, decoupled from any chat. Re-publishing the same artifact ID creates a new version at the same URL; old versions retained. Nothing is silently deleted.
3. **Auto-ingest + full-text search.** On publish, extract text (title, tags, visible text from HTML, manifest summary) and index it. Search across the whole library by content, tags, folder.
4. **View artifacts.** Render an artifact in a sandboxed (separate-origin) view; list/browse the library; basic folder hierarchy.
5. **MCP server.** Expose to any MCP-capable agent:
   - tool `search_memory(query, k)` → ranked results (id, title, snippet, url)
   - tool `get_artifact(id)` → artifact HTML/text + metadata
   - tool `publish_artifact(html, title, tags, manifest)` → publishes into the store
   - resources: each artifact addressable as a resource URI
6. **Refresh hook — Tier 1 (republish).** An artifact carries a **data manifest** (the query/source/agent that produced it). `refresh_artifact(id)` re-runs the manifest and republishes a new version. Safe, static, strict-CSP-compatible.

### P1 — Fast follow

7. **Refresh hook — Tier 2 (live snapshot).** Platform maintains a signed static JSON snapshot on a schedule; artifacts fetch *that* at view-time (no credentials in HTML). For dashboard-style artifacts needing freshness without per-refresh LLM cost.
8. **Comments** on artifacts (per the original "commentable" requirement).
9. **Source ingestion (any format).** Drop PDFs/docs/markdown/URLs; ingest into the same index so agents search *sources + artifacts* together (Docling-based, OSS, to control parse cost).
10. **Semantic search** (embeddings + hybrid) layered over FTS for retrieval quality.

### P2 — Later

11. Small-team sharing + permissions; webhook-triggered refresh (Tier 3); scheduled refresh; multi-tenant; SSO when moving upmarket.

---

## 7. Key product decisions

| Decision | Choice | Why |
|---|---|---|
| Unit of memory | Rendered HTML artifact (not text chunks) | The unserved gap; what users actually make |
| Agent interface | MCP (tools + resources) | Standard rail; every major agent speaks it |
| Neutrality | Cross-agent, cross-vendor | Position no model lab will take; the moat |
| Refresh credentials | Always server-side; signed/short-lived | Never embed keys in untrusted HTML (XSS) |
| Default refresh | Tier-1 republish | Safest, simplest, strict-CSP OK |
| Search (MVP) | SQLite FTS5 | Real, zero-infra, $0 floor; embeddings later |
| Rendering | Separate-origin sandbox + CSP | Contain untrusted artifact code |

---

## 8. MVP definition (done = loop proven)

The MVP is complete when:
1. An agent (or the demo) **publishes** an HTML artifact with a data manifest.
2. It is **auto-ingested** and findable by **full-text search**.
3. A human can **open** the artifact in a sandboxed view.
4. **Any MCP client** can call `search_memory` and `get_artifact` and get useful results back.
5. `refresh_artifact` **re-runs the manifest and republishes** a new version at the same URL.

That end-to-end cycle — build → keep → find → reuse → refresh — is the product.

---

## 9. Pricing (hypothesis)

- **Free:** generous artifact count + search, single user. Retention engine (the more you store, the higher the switching cost).
- **Pro ~$20–30/mo:** unlimited artifacts, live-snapshot refresh, source ingestion, larger index. (Matches SMB gen-AI willingness-to-pay from research.)
- **Team ~$15–20/seat:** shared library, comments, permissions.
- Cost lever to watch: per-page parse fees on source ingestion → default to OSS Docling, meter heavy parsing.

---

## 10. Top risks (carried from research)

1. **Retrieval quality is the product** — mediocre search = dead flywheel. Invest here over chrome.
2. **"AI tourist" churn** (~70% in first 90 days) — deliver value week 1; accumulated memory *is* the switching cost.
3. **Narrowing gap** — defend with cross-vendor + searchable + looped (no incumbent is all three).
4. **Safe rendering of untrusted HTML** — separate origin + CSP; credentials never in the artifact.

---

## 11. Out of scope (v1)

Enterprise SSO/SCIM/SOC2, server-side execution of arbitrary app backends, real-time collaborative editing, building the agent itself, mobile apps.
