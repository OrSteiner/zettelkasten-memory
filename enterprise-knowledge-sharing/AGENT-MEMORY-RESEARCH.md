# Agent Memory Layer for SMBs — Competitive & Market Research (v2)

**Date:** 2026-06-14
**Concept:** A memory/source layer (not an agent) for SMBs and solo operators who work with AI agents. Agents publish **rich HTML artifacts** ("products") as the durable unit of memory; everything (artifacts + sources, any format) is **auto-ingested into a search index**; that search is served back **to any agent over MCP**. Each artifact carries a **hook** so its creating agent keeps its data fresh.
**Thesis under test:** *Agent-built HTML artifacts are an orphaned format — produced constantly, but nothing hosts, organizes, searches, and feeds them back into the next agent run.*

> Methodology: cross-checked across 5 research streams. Vendor pricing is often unpublished (estimates flagged). Several vendor pages returned HTTP 403 to automated fetch; those claims rest on search-result extracts + secondary sources and are flagged.

---

## 1. Verdict

**The thesis holds, and the defensible wedge is sharper than the enterprise version: the bidirectional loop.** Three research streams independently converged on the same gap:

- **Memory players flatten content to text/facts/chunks** — none keep a *rich, rendered HTML artifact* as the unit of memory (agent-memory stream).
- **Artifact hosts trap artifacts per-vendor, browse-only, with no real search** and force a snapshot-vs-live tradeoff (artifact-hosting stream).
- **Managed search-over-MCP is near-commodity on the read side**, but nobody closes the loop of *auto-ingest + write-back of agent-generated artifacts, re-indexed and re-served* (MCP stream).

**No product unifies: (a) publish a rich HTML artifact as a durable, hosted object + (b) index it + (c) serve it back to any agent via MCP.** That trifecta is the whitespace. The risk is not "no gap" — it's that the gap is narrowing fast (Claude added an artifacts space; third parties like Handoff are circling the hosting slice), so speed to the *loop* (not just hosting) is everything.

---

## 2. The artifact-hosting gap is real but narrowing — own the loop, not the host

Per-chat trapping is mostly solved *inside each walled garden*; what's still weak is cross-vendor, searchable, durable, looped.

| Product | Library? | Real search? | Updatable | Live data | Verdict |
|---|---|---|---|---|---|
| **Claude Artifacts** | Yes — dedicated artifacts space, browsable [support](https://support.claude.com/en/articles/9487310-what-are-artifacts-and-how-do-i-use-them) | **No** (browse-only; full-text/tags/folders unconfirmed) | Yes, versioned | **No** for standard (strict CSP blocks all fetch/XHR/WS); only Cowork "Live Artifacts" fetch via MCP [code.claude.com](https://code.claude.com/docs/en/artifacts) | Strongest single-vendor; sealed, no search-back |
| **ChatGPT Canvas** | No | **No** — "Canvas contents cannot be searched" [help.openai](https://help.openai.com/en/articles/9930697-what-is-the-canvas-feature-in-chatgpt-and-how-do-i-use-it) | Version history | Limited (Pyodide, CORS-gated) | Reportedly being sunset in GPT-5.5 (*verify*) |
| **v0 (Vercel)** | Best-in-class projects sidebar | Project-scoped | Git panel | Yes (real apps) | App platform, not a KB library |
| **Val Town** | Weak (self-admitted org/search gap) | Improving | Versioned | Yes (HTTP vals + cron) | Great host + agent-writable (MCP), weak library |
| **Replit** | Project structure | — | Yes | Yes | IDE/app platform, not artifact library |
| **GitHub Gist/Pages** | Manual | — | Commit-based | — | High friction; spawned middleware (HTML Deployer ext.) |
| **Handoff / Artifacto / static.app** | Hosting/sharing plays | Partial ("organize") | Same-URL versions | — | Closest 3rd-party, but hosting only — no search/loop |

**"Graveyard" pain is documented, not hypothetical:** Cowork files in ephemeral session dirs "silently deleted on cleanup" losing 30–45 min of work [GH #31422](https://github.com/anthropics/claude-code/issues/31422); deleted Claude chat = lost artifact, "no trash bin, no undo" [llmnesia](https://www.llmnesia.com/blog/recover-deleted-claude-conversation); Canvas "overwrites work without warning" [OpenAI community](https://community.openai.com/t/canvas-overwrites-work-without-warning-major-issue-for-creators/1231713). **The missing product:** a neutral, cross-vendor, *searchable*, durable, looped library.

---

## 3. Agent-memory players all flatten — none hold rich artifacts

| Player | Storage | MCP? | Hosts rich artifacts? | Traction |
|---|---|---|---|---|
| **Mem0** | Facts → vector (+optional graph) | Yes (OpenMemory) | No (text facts) | **$24M raised**; ~58k★; AWS Agent SDK memory partner [TechCrunch](https://techcrunch.com/2025/10/28/mem0-raises-24m-from-yc-peak-xv-and-basis-set-to-build-the-memory-layer-for-ai-apps/) |
| **Letta** (MemGPT) | Tiered core+archival (vector) | Yes | No | $10M seed [GitHub](https://github.com/letta-ai/letta) |
| **Zep** | Temporal knowledge graph (Graphiti) | — | No | ~$500k seed; enterprise-positioned [Crunchbase](https://www.crunchbase.com/organization/zep-ai) |
| **Cognee** | Graph+vector hybrid | Yes | No (ingests multimodal → triples) | $7.5M seed [cognee](https://www.cognee.ai/blog/cognee-news/cognee-raises-seven-million-five-hundred-thousand-dollars-seed) |
| **Supermemory** | Vector + connections | Yes (OSS server) | No | $2.6M seed [Crunchbase](https://www.crunchbase.com/organization/supermemory) |
| **Graphlit** | KG, multimodal, 30+ connectors | Yes (OSS server) | No | from $49/mo [graphlit](https://www.graphlit.com/#pricing) |
| **Platform memory** (OpenAI/Anthropic) | Consumer "saved memories" / CLAUDE.md | No / client-side memory tool | No | — |

**The crisp gap:** every player distills content *down* to searchable facts/chunks. None preserve, host, AND serve back a **rendered HTML artifact** as the memory unit. Memory and rich-artifact hosting are bifurcated; nobody fuses them.

---

## 4. MCP is the right rail — read-side is commoditizing, the loop is open

- **MCP is now the standard:** donated to the **Agentic AI Foundation** (Anthropic + OpenAI + Block; backed by Google/MS/AWS/Cloudflare) [Anthropic](https://www.anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation). Supported by Claude, ChatGPT, Gemini, Cursor, Copilot, Replit, etc. ~10k–17k servers published.
- **Tools vs resources:** dynamic semantic search is implemented as an MCP **tool** (query in → ranked results out); **resources** are read-only URI-addressed docs for small/known sets [Microsoft](https://techcommunity.microsoft.com/blog/azuredevcommunityblog/mcp-demystified-tools-vs-resources-vs-prompts-explained-simply/4508057). → Serve search as a tool; expose individual artifacts as resources.
- **Read-side is crowded:** Notion MCP, MintMCP, Needle, Pinecone/Chroma/Qdrant MCP servers, AWS Knowledge MCP all serve search to any agent. **But:** even RAG-as-a-service MCPs require **manual** add-to-collection (Needle), and the official Memory server is local JSONL graph with **no semantic search**.
- **The open gap:** continuous **auto-ingest of any source** + **automatic write-back/re-index of agent-generated artifacts**, all served as one semantic-search MCP endpoint. Not shipping as a packaged product.

---

## 5. SMB economics work — at ~$20–30/mo

- **Demand:** 77% of SMBs use AI in ≥1 function; **$20–30/mo** is the gen-AI price point that unlocks budget-constrained buyers; willingness to pay ~10% premium [Salesforce](https://www.salesforce.com/news/stories/smbs-ai-trends-2025/), [SMB Group](https://lauriemccabe.com/2025/08/18/how-smbs-are-adopting-ai-and-what-comes-next/).
- **Cost stack is cheap:** self-host **Docling** (free OSS, ingests any format) to avoid per-page parse fees; **Chroma Cloud** ($0 floor, $0.02/GB/mo) or **Meilisearch/Typesense** ($30/mo fixed) for search; an MCP server wrapping it (pattern proven by Context Lens, Zilliz MCP). A small KB sits at **$0–30/mo infra** — marginal cost is embeddings + query-time LLM calls, not storage.
- **Parse fees are the cost lever:** LlamaParse (~$1.25/1k credits, 10k free/mo), Unstructured (~$0.01/page), Firecrawl (web, Hobby $16/mo) — fine at low volume; mitigate with Docling.

---

## 6. Recommended "hook" design (the open question)

Research surfaced four mechanisms; the two Anthropic products literally embody the fork (Claude Code Artifacts = republish model; Cowork Live Artifacts = view-time-fetch model).

| Mechanism | Freshness | Per-update cost | Security surface | Complexity |
|---|---|---|---|---|
| **A. Agent republishes whole HTML** (snapshot baked in) | Bounded by cron (5min–1hr) | High (LLM tokens each run) | **Lowest** (fully static, strict-CSP OK) | Low |
| **B. HTML fetches live endpoint at view-time** | Fresh on open | Low/view | **High** (CORS/XSS/token-in-client) | Medium |
| **C. Scheduled snapshot + view-time fetch of signed static snapshot** | Fresh on open, data bounded by job | Medium | Medium (no live keys in client) | Med-high |
| **D. Webhook/event-triggered regen** | Lowest (event-driven) | Lowest (only on change) | Med-high (public trigger auth) | High |

**Recommendation — a two-tier hook, both routed through your MCP/data layer:**
1. **Default = Mechanism A (republish):** the artifact is self-contained static HTML with a stored **data manifest** (what query/source produced it). A "refresh" = the platform re-invokes the creating agent (or just re-runs the manifest's query) and republishes a new version to the same URL. Safest, simplest, works under strict CSP, gives clean version history. This is the right MVP default.
2. **Opt-in = Mechanism C (live snapshot)** for dashboard-style artifacts that need freshness without paying LLM tokens per refresh: the platform maintains a **signed static JSON snapshot** updated on a schedule; the artifact fetches *that* (not a live DB) at view-time. No credentials in the HTML — mint short-lived signed URLs server-side (the embedded-analytics standard: Metabase/Tableau signed JWTs). Add **D** later for event-driven freshness.

**Hard rule:** never embed long-lived API keys/tokens in artifact HTML (XSS → full credential compromise). All data access flows through your platform with scoped, short-lived, signed credentials.

**Why this fits the concept:** in both tiers the platform — not the artifact — owns data access and identity, which is exactly the "memory layer" you're selling. The same store that feeds artifact refresh is the store served over MCP. One substrate, two read paths (artifact view + agent search).

---

## 7. Top risks (this concept)

1. **Retrieval quality is the product.** If MCP search returns mediocre results, agents won't rely on it and the flywheel never spins. This is harder than hosting — invest here, not in chrome.
2. **"AI tourist" churn.** AI-native SMB products show brutal early retention (median GRR ~27%→40% in 2025; ~70% of churn in first 90 days [optif.ai](https://optif.ai/learn/questions/b2b-saas-churn-rate-benchmark/)). The loop must deliver value by week 1 or users leave. *Accumulated, searchable memory is itself the retention mechanism — lean into switching cost.*
3. **Gap is narrowing.** Claude's artifacts space + Cowork Live Artifacts + Handoff/Artifacto are converging on pieces. Defend by being **cross-vendor + searchable + looped** — none of them is all three.
4. **Safe HTML rendering still required** (smaller than enterprise, not zero): render untrusted artifacts from a **separate origin** with CSP; never let an artifact reach another tenant's data. The two-tier hook keeps credentials server-side, shrinking this surface.
5. **Parse-cost creep** on "ingest anything": uncontrolled per-page fees can erode SMB margins — default to OSS Docling, meter heavy parsing.

---

## 8. Strategic implication

- **Position:** "The home and memory for everything your agents build — searchable by you and by your next agent." Cross-vendor, MCP-native.
- **Wedge order:** (1) durable, searchable, cross-vendor **artifact library** (immediate pain, documented graveyard); (2) **MCP search** so agents read it back (the loop); (3) the **refresh hook** (living artifacts) as the differentiated magic.
- **Moat = the loop + neutrality:** Anthropic/OpenAI tie artifacts to their own agent; a neutral layer that ingests from any agent and serves any agent is a position no lab will take. Switching cost compounds as the memory grows.
- **Price:** $20–30/mo solo / small team, usage-metered above a generous free tier; control parse costs to protect margin.

---

### Verification flags
- Vendor pages frequently 403'd (Claude/OpenAI/Pinecone/AWS/Handoff/Artifacto/Supermemory/Reducto/Vectara) — affected claims rest on search extracts + secondary sources.
- Canvas deprecation in GPT-5.5, Claude artifacts-space full-text search, Cowork Live Artifacts cache/refresh cadence — all unconfirmed against primary; verify in-product before relying on them.
- Pricing for Zep/Letta/Supermemory/Reducto/Vectara and several traction figures are search-summary-sourced; SMB churn ranges are aggregated benchmarks that vary by source.
- Unit-economics figures in §5 are back-of-envelope estimates, not vendor quotes.
