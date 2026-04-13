# Meridian — Session Handoff

Use this file to resume the product design conversation in a new Claude Code session.

---

## How to Resume

> "I'm designing a product called Meridian. Load the context from `~/projects/claude-workspace/CONTEXT.md` and let's continue."

Reference artifacts:
- **Descriptive deck**: `~/projects/claude-workspace/DECK.md`
- **Design review plan**: `~/.claude/plans/fuzzy-puzzling-hare.md`

---

## What This Is

A standalone desktop app (Tauri + React) that gives non-coders a complete environment for AI-powered work with Claude Code. Think CMUX (multi-session manager) meets Obsidian (second brain) — but designed for people who think with AI, not people who code it.

**Product name**: Meridian

---

## Competitive Context

### Claude CoWork (Anthropic)
- Autonomous task execution agent; stateless — task in, output out, no memory
- Target: non-technical knowledge workers
- Validates our market; does not compete with our core value proposition

### Auto Dream (Anthropic)
- Claude Code's background memory consolidation feature
- Runs between sessions; tidies Claude's own memory files (stale facts, contradictions, date normalization)
- **Complementary to Meridian**: Auto Dream owns Claude's operational memory; Meridian owns the user's vault graph
- They operate on separate data stores and can run sequentially (Auto Dream → Meridian background synthesis)

### Positioning
- **CoWork = session layer**: executes tasks, stateless
- **Meridian = workspace layer**: continuity, context, orchestration
- **Auto Dream** = Claude's memory hygiene (Anthropic-owned); Meridian's vault = user's knowledge graph (user-owned)

### Positioning Statement
"The workspace for sustained AI work — where Claude Code executes tasks, but the judgment, context, and memory live with you."

---

## Locked Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Form factor | Standalone desktop app (Tauri + React/TypeScript) | Full control over UX, cross-platform native binary |
| Audience | Non-coders; distributable | Not just personal use |
| Build approach | Spec first (deck → design review → PRD → build) | Align on product before writing code |
| Vault format | Plain markdown, Obsidian-compatible | Portable, readable, user-owned |
| Agent support | Phase 1: Claude Code only | Agent-agnostic is the Phase 3 vision |
| App architecture | UI + local MCP server | Meridian exposes vault tools that Claude Code calls into |
| Index ownership | Meridian auto-maintains all index files | Users never manually touch `_index.md` files |

---

## Core Features

### 1. Projects + Global Task Board
- Tasks stored as markdown checkboxes inside project files
- All Tasks view: simple sortable list, aggregated across all projects
- Floating task box (top-right) always visible during sessions
- Claude can list/filter tasks on user request
- Projects have goals, task lists, Claude sessions, linked vault folder

### 2. Claude Sessions (Chat View)
- Conversation-style UI — no terminal visible
- Sessions = Claude Code spawned as a subprocess, output streamed into chat UI
- Requires Claude Code installed on user's machine
- Context injected automatically via `CLAUDE.md` before session starts (see Context Injection below)
- Session occupies the full main panel; files open in tabs (session remains accessible)
- Sidebar shows active + recent sessions only; full session history accessed via vault
- Notifications when Claude needs input

### 3. File Viewers
- **P0 (MVP)**: Open `.csv` and `.html` files in an in-app tab — static, no live updates
- **Phase 2**: Live viewer — near-real-time updates as Claude writes files
- Replaces Excel + browser handoff

### 4. Knowledge Vault
- Local markdown files, Obsidian-compatible, with `[[backlinks]]`
- Vault is a backlink graph — the richer the links, the richer the context injection
- Claude reads vault via MCP tools; writes session outputs to vault at backlink checkpoints
- Knowledge compounds across sessions and projects

### 5. Workflows — Phase 3
- Sequences multiple Claude skills end-to-end
- User describes goal in plain English → Claude builds and runs the pipeline
- Visual step-by-step view with per-step status

---

## Context Injection Design

The mechanism that makes Meridian feel like a real workspace — Claude already knows what you're working on.

### How it works
1. Session starts → Meridian injects global `_index.md` into `CLAUDE.md`
2. User states intent → Claude reads the global index, infers the relevant project using natural language reasoning
3. If ambiguous → Claude asks the user to clarify
4. Claude requests the project index from Meridian via MCP tool
5. Meridian serves `Projects/[ProjectName]/_index.md` + its immediate backlinks
6. Claude traverses the graph further as needed, requesting notes from Meridian
7. Full context assembled → session proceeds

### Division of responsibility
- **Claude**: all natural language inference, project detection, ambiguity resolution, graph traversal decisions
- **Meridian**: vault storage, index maintenance, serving content on request, writing approved outputs

### Backlink checkpoint triggers
Claude is instructed via system prompt to initiate a backlink collection pass when:
- Every 5 messages (baseline safety net)
- A task is marked complete
- Claude writes a file output to the vault
- A natural wrap-up moment is detected
- User explicitly requests a graph update

At each checkpoint, Claude surfaces suggestions (notes to link, new notes to create). User reviews and approves. Meridian writes the confirmed changes to the vault as `[[backlinks]]`.

### Auto Dream relationship
Auto Dream (Anthropic) consolidates Claude's operational memory after sessions. Meridian's background synthesis consolidates the vault graph. They run sequentially on separate data — no collision.

---

## Vault Schema

```
vault/
  _index.md                    ← global index (auto-maintained by Meridian)
  Projects/
    ProjectA/
      _index.md                ← project anchor (auto-maintained by Meridian)
      session-2026-03-15.md
      analysis-draft.md
    ProjectB/
      _index.md
  Knowledge/
    topic-market-analysis.md
    topic-competitor-x.md
  People/
    jane-smith.md
```

### Global `_index.md`
- One level deep: links to all projects + their current headline state (active tasks, last session)
- Auto-maintained by Meridian — never edited by user
- Always the starting point for context injection

### Project `_index.md`
- Project goal, key `[[backlinks]]` to Knowledge notes, task checklist
- Auto-maintained by Meridian
- Traversal entry point after project is identified

### Note frontmatter (auto-populated by Meridian)
```yaml
---
type: session | knowledge | person | index
project: ProjectA
tags: [analysis, q1]
created: 2026-03-15
---
```

---

## Meridian as MCP Server

Meridian exposes a local MCP server that Claude Code connects to. Core tools:
- `get_global_index()` — returns global `_index.md` content
- `get_project_context(project)` — returns project index + immediate backlinks
- `get_note(path)` — returns a specific vault note
- `save_to_vault(content, path)` — writes a note to the vault
- `update_backlinks(changes)` — applies approved backlink changes from a checkpoint

---

## UI Layout

```
┌─────────────────────────────────────────────────────────────┐
│  Meridian                            [Tasks ▾]  [+]  [⚙]   │
│                                      ☐ Task 1 →A            │
├───────────────┬─────────────────────-☐ Task 2 →B────────────┤
│ ★ All Tasks   │  Main panel:         ☑ Task 3 →A            │
│               │                                             │
│ Projects      │  • Default: active session (chat UI)        │
│ ▶ Project A   │  • File opened → tab (session stays open)   │
│   Project B   │  • New session → replaces current           │
│               │  • All Tasks selected → sortable task list  │
│ Knowledge     │  • Note selected → markdown editor          │
│ ▶ Topic 1     │                                             │
│               │                                             │
│ Sessions      │                                             │
│ ● active-1    │                                             │
│   recent-2    │                                             │
└───────────────┴─────────────────────────────────────────────┘
```

**UI decisions:**
- Session = full main panel; files open in tabs alongside it
- Tasks = floating box top-right, always visible; Claude can also enumerate tasks on request
- Sessions sidebar = active + recent only; historical sessions accessed via vault
- All Tasks = simple sortable list (not kanban)

---

## Pricing Model

### B2C — Local-First Freemium
| Tier | Price | What you get |
|------|-------|--------------|
| Free | $0 | Full features, local only |
| Premium | ~$12/mo | Cloud sync + mobile companion app |

### B2B — Per-Seat Team Workspaces
- Shared vault + projects; folder-level permissions
- Sessions: private by default, shareable on request
- Pricing: ~$15–25/seat/mo
- Enterprise: SSO, audit logs, on-prem vault

---

## Roadmap

| Phase | Focus | Key deliverables |
|-------|-------|-----------------|
| 1 — MVP | Core loop | Projects + tasks, Claude Code sessions, static file viewer, vault + backlink graph |
| 2 — Depth | Richness | Live file viewer, auto context refinement, graph view, cloud sync, B2B |
| 3 — Orchestration | Scale | Workflows, agent-agnostic MCP layer, enterprise, knowledge graph, mobile |

---

## What's Next

1. **Write the PRD** — full product requirements document
   - Problem statement, personas, user stories
   - Feature inventory with P0/P1/P2 priorities
   - Vault schema (full spec)
   - Tech architecture (Tauri, subprocess, MCP server)
   - UX wireframes (expanded)
   - MVP definition
   - Distribution plan

2. **After PRD**: Scaffold the Tauri app

---

## Files
| File | Purpose |
|------|---------|
| `~/projects/claude-workspace/DECK.md` | Descriptive pitch deck (shareable) |
| `~/.claude/plans/fuzzy-puzzling-hare.md` | Design review session plan |
