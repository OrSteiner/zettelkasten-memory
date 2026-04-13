# Meridian
### The workspace for AI-powered work — built for people who think, not people who code.

*Phase 1: Built for Claude Code. Vision: agent-agnostic.*

---

## The Problem

Claude Code is powerful. But using it for real, sustained work is still a mess.

I've tried to build a proper working environment three times:

- **Confluence + MCP** — too cumbersome, too slow. By the time I'd surfaced the right context, momentum was gone.
- **Git as a knowledge store** — better for versioning, but I still needed 3–4 apps open simultaneously to have the full picture of what I was working on. Nothing talked to each other.
- **Ad-hoc analysis projects** — got flustered by the constant juggling: Claude writes a CSV, I open Excel. Claude builds a chart, I open Chrome. I switch projects, lose context, start over.

The real problem isn't any single tool. It's that **Claude Code is stateless**. Every session starts blank. There's no memory of last week's decisions, no place for findings to accumulate, no structure for running parallel workstreams.

**The gap**: there is no coherent workspace for non-coders to do serious, sustained work with Claude Code.

---

## The Product

**Meridian** is a native desktop app that gives non-coders a complete environment for AI-powered work.

Think: CMUX meets Obsidian — session management, knowledge accumulation, and task orchestration, in one place.

> *"The workspace for sustained AI work — where Claude Code executes tasks, but the judgment, context, and memory live with you."*

---

## Meridian + Claude CoWork + Auto Dream

Anthropic is building the execution layer. Meridian is the layer above it.

|  | Claude CoWork | Auto Dream | Meridian |
|--|---|---|---|
| **Job** | Execute a task | Clean up Claude's memory | Manage sustained work |
| **Memory** | None — stateless | Claude's operational notes | Your vault — persistent, structured, yours |
| **Scope** | Single task | Between-session hygiene | Ongoing projects + knowledge |
| **Output** | Delivered and done | Tidied memory files | Saved, connected, feeds next session |
| **Owned by** | Anthropic | Anthropic | You |

Anthropic improves the execution layer. Every improvement makes Meridian more powerful, not less.

---

## How It Works

**1. Projects + Global Task Board**

Every piece of work lives in a Project. The All Tasks panel aggregates across all projects as a simple sortable list. A floating task box stays visible during sessions — so you never lose track of what's in flight while Claude is working.

**2. Claude Sessions as Chat**

No terminal, no flags. Meridian spawns Claude Code in the background and streams the conversation into a clean chat interface. You work. Claude executes. Files open as tabs inside the app — no handoff to Excel or Chrome.

**3. The Knowledge Vault**

Everything Claude discovers, you keep. The vault is a folder of plain markdown files — Obsidian-compatible, locally stored, fully yours.

But it's not a flat folder. It's a **backlink graph**. Notes link to each other with `[[references]]`, and Meridian understands those connections. The richer the graph, the smarter the context Claude gets at the start of every session.

**4. Context That Already Knows What You're Working On**

Before every session, Meridian assembles context from your vault and hands it to Claude automatically. Claude reads your global index, figures out which project you're working on from what you say, and pulls in the relevant connected notes — without you having to paste anything or explain your history.

If it's ambiguous which project you mean, Claude asks. Otherwise, it just knows.

**5. Knowledge Checkpoints**

As you work, Claude periodically pauses and asks: *"Here's what I think is worth saving — which of these should go into your vault?"* It shows suggested notes, backlinks to create, and connections to existing knowledge. You approve, skip, or edit. Meridian writes the confirmed changes.

This is how knowledge compounds. Each session enriches the graph. Each enriched graph makes the next session smarter.

**6. Workflows** *(Phase 3)*

Pipelines of AI tasks that run end-to-end. You describe the goal in plain English; Meridian builds and runs the workflow. Example: Query DB → Build CSV → Generate chart → Save to vault → Notify.

---

## Who It's For

**The Operator** — A PM, analyst, or strategist who runs Claude sessions frequently but loses context between projects and sessions.

**The Researcher** — A writer, academic, or consultant building a second brain. They want every session to feed a growing vault of findings, not produce isolated outputs they'll never find again.

**The Indie Builder** — A solo founder running multiple workstreams. Needs task management, parallel sessions, and structured output — without stitching five tools together.

---

## Why Now

1. **Claude Code adoption is accelerating** — increasingly used by non-engineers for research and automation, not just coding
2. **CMUX validated the category** — strong developer interest; the non-coder equivalent doesn't exist
3. **Obsidian proved the market** — millions of users want a structured second brain; nobody has connected that workflow to AI agents
4. **CoWork + Auto Dream validated the audience** — Anthropic confirmed non-coders are a priority; the sustained-work layer above execution is exactly the gap Meridian fills

---

## Business Model

### B2C — Local-First Freemium

| Tier | Price | What you get |
|------|-------|--------------|
| Free | $0 | Full product, 100% local |
| Premium | ~$12/mo | Cloud sync + mobile companion app |

Free users get the real product. Premium = mobility.

### B2B — Per-Seat Team Workspaces (~$15–25/seat/mo)

Shared vault + projects. Folder-level permissions. Sessions private by default. Enterprise tier: SSO, audit logs, on-prem vault.

---

## Roadmap

| Phase | Focus | Proves |
|-------|-------|--------|
| 1 — MVP | Sessions, vault + backlink graph, tasks, file viewer | Core loop works end-to-end |
| 2 — Depth | Live file viewer, graph view, cloud sync, B2B | Knowledge compounds |
| 3 — Orchestration | Workflows, agent-agnostic, enterprise, mobile | AI does the assembly |

---

## The Vision

Today, AI tools make knowledge workers faster at individual tasks. Meridian makes them more capable over time — because context accumulates, knowledge compounds, and the workspace gets smarter with every session.

The vault is the asset. Every conversation that feeds it increases its value. A year of sessions with Meridian produces a second brain that no stateless AI tool can replicate — because it was built by you, from your work, session by session.

**Meridian becomes the team operating system for AI-powered work.** The place where your team's knowledge lives, where AI tasks are assigned and tracked, and where the output of every session feeds the next one.

---

*Built for people who think with AI — not people who code it.*
