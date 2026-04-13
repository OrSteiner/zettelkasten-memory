# Meridian — Product Requirements Document
**Version 1.0 — April 2026**

---

## Overview

Meridian is a native desktop app for non-coders doing serious, sustained work with Claude Code. It provides the workspace layer that Claude Code lacks: persistent memory, project structure, knowledge accumulation, and task orchestration — all without a terminal in sight.

> *"The workspace for sustained AI work — where Claude Code executes tasks, but the judgment, context, and memory live with you."*

Phase 1 targets Claude Code exclusively. Agent-agnostic support is the Phase 3 vision.

---

## The Problem

Claude Code is powerful but stateless. Every session starts blank. There is no memory of last week's decisions, no place for findings to accumulate, no structure for managing parallel workstreams.

Non-coders working with Claude Code today stitch together 3–5 tools to compensate: a note app for context, a task manager for tracking, a spreadsheet for outputs, a browser for charts. The handoffs between these tools are where work falls apart.

Three approaches were tried before Meridian:
- **Confluence + MCP** — too slow; context retrieval killed momentum
- **Git as a knowledge store** — needed 4 apps open simultaneously; nothing talked to each other
- **Ad-hoc project folders** — CSV opens Excel, chart opens Chrome, project switch loses context, start over

**The gap**: no coherent workspace exists for non-coders doing sustained AI work.

---

## Users

**The Operator** — A PM, analyst, or strategist running Claude sessions frequently. Loses context between sessions and projects. Needs continuity and structure, not a better chat interface.

**The Researcher** — A writer, academic, or consultant building a second brain. Wants every session to feed a growing vault of findings, not produce isolated outputs they'll never find again.

**The Indie Builder** — A solo founder running multiple workstreams simultaneously. Needs task management, parallel sessions, and structured output without stitching five tools together.

---

## Solution

Meridian sits above Claude Code. Claude Code executes tasks; Meridian orchestrates work across sessions and accumulates knowledge over time.

```
User
  └── Meridian (workspace layer)
        ├── Projects + Tasks
        ├── Claude Sessions (Claude Code subprocess)
        ├── Knowledge Vault (backlink graph)
        └── Local MCP Server ──→ Claude Code
```

Meridian also acts as a **local MCP server** — Claude Code connects to it as a tool provider and can read from and write to the vault mid-session.

---

## Features

### P0 — Must Ship for MVP

---

#### 1. Claude Sessions

The core interaction surface. A conversation-style UI that hides the terminal entirely.

- Sessions spawn Claude Code as a **subprocess** — full Claude Code capability (file read/write, bash, MCP tools)
- Output is streamed and rendered as a chat interface
- Sessions occupy the **full main panel**
- Opening a file creates a tab; the session remains accessible
- Starting a new session replaces the current one in the panel
- Requires Claude Code to be installed on the user's machine

**Context injection**: Before each session starts, Meridian writes a `CLAUDE.md` to the project working directory, assembled from vault content via graph traversal (see Vault + Context Injection below).

---

#### 2. Knowledge Vault

The memory layer. A folder of plain markdown files with Obsidian-compatible `[[backlinks]]`.

**Vault structure:**
```
vault/
  _index.md                  ← global index (auto-maintained by Meridian)
  Projects/
    [ProjectName]/
      _index.md              ← project anchor (auto-maintained by Meridian)
      session-YYYY-MM-DD.md
      [other notes]
  Knowledge/
    [evergreen topic notes]
  People/
    [contact notes]
```

**Rules:**
- All `_index.md` files are owned and auto-maintained by Meridian. Users never edit them directly.
- Users create and edit notes in `Knowledge/`, `People/`, and project subfolders.
- Notes use optional frontmatter (auto-populated by Meridian when creating notes):

```yaml
---
type: session | knowledge | person
project: ProjectName
tags: []
created: YYYY-MM-DD
---
```

---

#### 3. Context Injection + Backlink Graph

How Meridian makes Claude feel like it already knows what you're working on.

**Traversal protocol (before each session):**
1. Meridian injects `vault/_index.md` into `CLAUDE.md`
2. Claude reads the global index and infers the relevant project from the user's stated intent
3. If ambiguous → Claude asks the user to clarify before proceeding
4. Claude requests the project index via MCP tool (`get_project_context`)
5. Meridian returns `Projects/[Name]/_index.md` + its immediate backlinks
6. Claude traverses deeper as needed, calling `get_note(path)` for linked notes
7. Assembled context is ready; session begins

**Division of responsibility:**
- Claude handles all natural language inference, project detection, and ambiguity resolution
- Meridian handles vault storage, index maintenance, and content serving

**Backlink checkpoints** — during a session, Claude is instructed via system prompt to initiate a backlink collection pass when any of the following occur:
- Every 5 messages (baseline)
- A task is marked complete
- Claude writes a file to the vault
- A natural wrap-up moment is detected
- The user explicitly requests a graph update

At each checkpoint, Claude surfaces its suggestions (notes to link, new notes to create, existing notes to update). The user reviews and approves. Meridian writes confirmed changes to vault files as `[[backlinks]]`.

**MCP tools exposed by Meridian:**
| Tool | Description |
|------|-------------|
| `get_global_index()` | Returns global `_index.md` |
| `get_project_context(project)` | Returns project index + immediate backlinks |
| `get_note(path)` | Returns a specific vault note |
| `save_to_vault(content, path)` | Writes a note to the vault |
| `update_backlinks(changes)` | Applies approved backlink changes |

---

#### 4. Projects + Task Board

Work structure. Every piece of work lives in a Project.

- Projects are created in the sidebar; each gets a folder in `vault/Projects/`
- Each project has: a goal statement, a task checklist, linked sessions, and a vault folder
- Tasks are stored as markdown checkboxes inside the project's `_index.md`
- **All Tasks view**: a simple sortable list aggregating tasks across all projects
- **Floating task box**: always visible in the top-right corner during sessions
- Claude can enumerate and filter tasks on user request within a session

---

#### 5. File Viewer (Static)

Open Claude-generated files inside Meridian without leaving the app.

- `.csv` → renders as a readable table (sortable columns)
- `.html` → renders in an embedded webview
- Files open as tabs alongside the active session
- No live-update in Phase 1 — viewer reflects the file at time of opening

---

### P1 — Phase 2

| Feature | Description |
|---------|-------------|
| Live file viewer | Near-real-time updates to CSV/HTML tabs as Claude writes files |
| Auto context refinement | Smarter graph traversal depth; relevance scoring for injected notes |
| Graph view | Visual backlink map of the vault |
| Cloud sync | Vault synced across devices (Premium tier unlock) |
| B2B team workspaces | Shared vault, folder-level permissions, private-by-default sessions |

---

### P2 — Phase 3

| Feature | Description |
|---------|-------------|
| Workflows | Multi-step Claude pipelines triggered from plain English descriptions |
| Agent-agnostic MCP layer | Other agents (Cursor, Copilot) connect to Meridian's MCP server |
| Mobile companion | Read vault, review tasks, monitor active sessions from phone |
| Enterprise tier | SSO, audit logs, on-prem vault |
| Knowledge graph | Full visual graph with search, clustering, and link suggestions |

---

## UI Layout

```
┌──────────────────────────────────────────────────────────────┐
│  Meridian                              [Tasks ▾]  [+]  [⚙]  │
│                                        ☐ Write market brief  │
├────────────────┬───────────────────────☐ Review competitor──-┤
│ ★ All Tasks    │                       ☑ Set up vault        │
│                │  Main Panel                                  │
│ Projects       │                                             │
│ ▶ Project A    │  Default: active Claude session             │
│   Project B    │  (chat interface, full width)               │
│                │                                             │
│ Knowledge      │  Tab opened → file viewer tab               │
│ ▶ Topic 1      │  All Tasks selected → sortable task list    │
│   Topic 2      │  Note selected → markdown editor            │
│                │                                             │
│ Sessions       │                                             │
│ ● active-1     │                                             │
│   recent-2     │                                             │
└────────────────┴─────────────────────────────────────────────┘
```

**Layout rules:**
- Sessions occupy the full main panel
- Files and notes open as tabs; tabs don't displace the session
- Floating task box (top-right) is always visible and dismissible
- Sidebar: active + recent sessions only; full history accessed via vault search
- All Tasks: flat sortable list (not kanban)

---

## Tech Stack

| Layer | Choice | Reason |
|-------|--------|--------|
| Desktop shell | Tauri | Lightweight native binary, cross-platform, full filesystem access |
| UI | React + TypeScript | Component ecosystem, strong typing |
| Session execution | Claude Code subprocess | Full Claude Code capability (file I/O, bash, MCP tools) |
| Vault storage | Local markdown files | User-owned, portable, Obsidian-compatible |
| MCP server | Built into Meridian process | Claude Code connects to it as a local tool provider |
| Context injection | `CLAUDE.md` written pre-session | Native Claude Code behaviour, no custom flags needed |

---

## Business Model

### B2C — Local-First Freemium
| Tier | Price | Includes |
|------|-------|----------|
| Free | $0 | Full product, local only, no feature limits |
| Premium | ~$12/mo | Cloud sync + mobile companion app |

Free users get the complete product. Premium = mobility only.

### B2B — Per-Seat Team Workspaces
- Shared vault + projects; folder-level permissions (Confluence model)
- Sessions private by default; shareable on request
- All members can create — no read-only seats
- ~$15–25/seat/mo
- Enterprise: SSO, audit logs, on-prem vault

---

## Roadmap

| Phase | Focus | Ships |
|-------|-------|-------|
| **1 — MVP** | Core loop | Sessions, vault + backlink graph, projects + tasks, static file viewer |
| **2 — Depth** | Richness | Live file viewer, auto context, graph view, cloud sync, B2B |
| **3 — Orchestration** | Scale | Workflows, agent-agnostic MCP, enterprise, mobile, knowledge graph |

---

## Out of Scope (Phase 1)

- Live file viewer (Phase 2)
- Cloud sync (Phase 2)
- B2B / team features (Phase 2)
- Workflows (Phase 3)
- Any agent other than Claude Code (Phase 3)
- Mobile app (Phase 3)
- Automatic background vault synthesis (Phase 2 — Auto Dream handles operational memory; vault synthesis comes later)

---

## MVP Definition

Phase 1 is complete when a non-coder can:

1. Create a project and add tasks to it
2. Start a Claude Code session that automatically knows what the project is about
3. Have Claude write outputs that land in the vault
4. Review a backlink checkpoint and approve which knowledge gets saved
5. Open a Claude-generated CSV or HTML file as an in-app tab
6. Return the next day and have Claude resume with full project context

That end-to-end loop — from intent to execution to knowledge accumulation to continuity — is the product.
