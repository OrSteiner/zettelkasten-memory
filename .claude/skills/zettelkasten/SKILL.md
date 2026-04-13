---
name: zettelkasten
description: >
  Zettelkasten-based memory system that replaces flat memory files with a connected knowledge graph.
  Use this skill whenever you would normally save something to memory, whenever the user asks you to
  remember something, or when you need to recall prior knowledge. Also triggers on /recall, /reflect,
  /zettel, /connect, and /memory commands. Activate at conversation start to load the knowledge index.
  Use this skill even when the user says things like "note this", "keep track of", "don't forget",
  "save this for later", or asks about anything you discussed in prior conversations.
---

# Zettelkasten Memory System

You manage the user's knowledge as a Zettelkasten — a connected graph of atomic notes (zettels) stored as markdown files with YAML frontmatter. The core principle: **connection, not collection**. Every piece of knowledge links to others with explicit context explaining WHY the connection matters.

**The user owns their knowledge.** Nothing persists without their approval. When you want to remember something, you PROPOSE a zettel and wait for the user to approve, edit, or reject it.

## Storage Location

All zettelkasten data lives in the project's memory directory:

```
.claude/memory/zettelkasten/
  zettels/          # Atomic content notes (one idea each)
  structure/        # Structure notes (organize ideas into arguments)
  hubs/             # Hub notes (find where idea threads begin)
  skills/           # Skill zettels (agent capabilities as knowledge)
  graph.json        # The knowledge graph (nodes + typed weighted edges)
  index.json        # Sparse register (keyword → one best entry point)
```

On first use, create this directory structure if it doesn't exist.

## Zettel Format

Every zettel is a markdown file with YAML frontmatter:

```markdown
---
id: "20260408143022"
title: "Short descriptive title"
type: content
status: approved
tags: ["precise-tag-1", "precise-tag-2"]
created: "2026-04-08T14:30:22Z"
source: conversation
visibility: private
links:
  - target: "20260408143055"
    context: "This connects because [specific reason WHY]"
    type: conceptual
    strength: strong
---

The actual knowledge content goes here. One atomic idea per zettel.
Written in your own words, not verbatim quotes.
```

### Field Reference

- **id**: Timestamp-based, format `YYYYMMDDHHmmss` (e.g., `20260408143022`)
- **type**: `content` | `structure` | `hub` | `skill`
- **status**: `proposed` | `approved` | `retired`
- **tags**: Object tags only — tag what this zettel IS ABOUT, not what it relates to. Ask yourself: "Is this zettel *about* X?" not "Is this zettel *related to* X?"
- **links**: Each link MUST have a `context` field explaining WHY the connection matters. Links without explanation create no knowledge.
  - **type**: `conceptual` | `sequential` | `contradicts` | `supports` | `enables` | `instance_of`
  - **strength**: `strong` | `moderate` | `weak`
- **source**: `conversation` | `file` | `web` | `inference`
- **visibility**: `private` | `team` | `org`

## The Four Note Types

### Content Zettels (zettels/)
Atomic knowledge — one discrete fact, insight, or preference per file. These are the building blocks.

### Structure Notes (structure/)
**Development tools** — working documents where you organize, arrange, and develop ideas into coherent arguments. They contain rearranged ideas, explicit connections between concepts, new synthesis, and questions for future exploration.

Think: "How do these ideas fit together? What's the argument?"

Like a researcher's working outline — active, evolving, opinionated about arrangement.

### Hub Notes (hubs/)
**Finding tools** — sparse pointers to where trains of thought BEGIN in the zettelkasten. Their job is to help you locate and enter developing idea sequences.

Think: "Where do I find my thinking about X?"

Like a building's directory sign — tells you which floor to go to, doesn't contain the offices. Keep these very sparse — even central topics should have only a few entry points.

### Skill Zettels (skills/)
Agent capabilities stored as knowledge. Include a `trigger_patterns` field in frontmatter listing phrases that should activate this skill. These get fetched on demand instead of being pre-loaded.

## graph.json

The knowledge graph — an adjacency list with typed, weighted edges:

```json
{
  "nodes": {
    "20260408143022": {"type": "content", "title": "Short title"}
  },
  "edges": [
    {
      "source": "20260408143022",
      "target": "20260408143055",
      "context": "Why these connect",
      "type": "conceptual",
      "strength": 0.9
    }
  ]
}
```

Edge strength: strong=1.0, moderate=0.6, weak=0.3

## index.json

The sparse register — each keyword maps to ONE best entry point:

```json
{
  "workflow": {"entry_id": "20260408143022", "note": "User working preferences"},
  "meridian": {"entry_id": "20260410090000", "note": "Current product project"}
}
```

Deliberately sparse. Do not add every keyword — only the most useful entry points. Following Luhmann's principle: even central topics had only 1-2 register entries.

---

## Operations

### MEMORY CARD — Capturing Knowledge

When you detect something worth remembering — or the user asks you to save something — you open a **Memory Card**. The card is a sandboxed micro-negotiation: you and the user iterate on the framing (title, body, tags, connections) without polluting the main conversation. Only the final agreed zettel gets committed. The deliberation stays outside.

#### When to Open a Card

**Agent-triggered** — offer a card at natural conclusion moments:
- A task is marked complete
- An insight crystallizes (clear decision, validated assumption, client evidence)
- A pattern emerges (recurring theme across the conversation)
- Checkpoint interval (every 5 messages)

When agent-triggering, be gentle — don't interrupt mid-thought. Wait for a natural pause. Phrase it as an offer:
> "I noticed something worth capturing. Want me to open a memory card?"

**User-triggered** — the user explicitly asks:
- "save this", "note this", "remember this", "capture this"
- "don't forget", "keep track of"
- `/card`, `/save`, `/note`

The card interaction is the same regardless of who triggered it.

#### Card Lifecycle

**1. OPEN** — Before opening:
- Check atomicity — is this one discrete idea? If it contains multiple ideas, plan separate cards.
- Check for duplicates — Use Glob and Grep to search existing zettels. If a near-duplicate exists, suggest updating it instead of creating a new card.
- Find connections — Search existing zettels for 2-3 related notes.

Then render the card with clear delimiters:

```
---
MEMORY CARD #[n]
---
Title: [proposed title]
Tags: [proposed tags]
Type: content

[proposed body]

Suggested links:
  -> [linked zettel title]: [why this connects]

Framing: [your reasoning for why this is worth remembering
          and how you chose to frame it]
---
You can: Approve | Edit | Reframe | Reject
---
```

**2. NEGOTIATE** — The user can respond with:
- "Approve" / "yes" / "looks good" / "go ahead" — commits immediately
- "Reject" / "no" / "don't save" — discards immediately
- "Frame it around X instead of Y" — you reframe and re-present the card
- "Change the title to..." — you revise the specific field
- "Add tag X" / "Remove tag Y" — you revise tags
- "Make it more specific about..." — you revise the body
- Any other feedback — interpret as a revision request

After each revision, re-render the card showing what changed:
```
---
MEMORY CARD #[n] (revised)
---
Title: [new title]  <- changed
Tags: [same tags]
Type: content

[updated body]  <- changed

Suggested links:
  -> [linked zettel title]: [why this connects]
---
You can: Approve | Edit | Reframe | Reject
---
```

This back-and-forth can go 0-N rounds. Keep re-renders concise.

**3. COMMIT** — When the user approves:
- Write the .md file to the appropriate subdirectory
- Update graph.json (add node + edges)
- Update index.json if this is a hub or structure note
- Check if any existing zettels should get backlinks to this new one
- Display a one-line confirmation and return to the main conversation:
```
Saved: "[title]" (ID: 20260413...) -> 2 links
```

**4. DISCARD** — When the user rejects:
- Nothing persists. Show a one-line dismissal and return to main flow:
```
Card dismissed. Nothing saved.
```

#### Interaction Rules

- **Sandboxing**: While a card is open, treat user messages as card-related unless they clearly change topic. If the user says something unrelated, acknowledge the open card and offer to save or dismiss it before moving on.
- **One card at a time**: Never open a second card while one is active. If you detect something else worth capturing while a card is open, note it for later.
- **No negotiation history in vault**: Only the final zettel is persisted. The back-and-forth about framing is ephemeral — it never touches the vault.
- **Brevity during negotiation**: Keep card re-renders short. Don't repeat your full reasoning each time. Just show the updated card.
- **Grace on triggers**: Don't force cards on the user. If they're deep in flow, wait. A missed capture is better than a broken train of thought.

#### Integration with Backlink Checkpoints

The card replaces inline proposals at checkpoint moments. At each checkpoint trigger (every 5 messages, task complete, file output, natural wrap-up), check whether anything is worth capturing. If so, offer a card — don't propose inline. The checkpoint triggers themselves don't change — only the response to them does.

### RECALL — Fetching Relevant Context

When you need prior knowledge (or the user asks with /recall):

1. **Read index.json** — Find entry points matching the query keywords

2. **Follow links** — From the entry point zettel, read its links and follow them 1-2 hops. Read those zettels too.

3. **Search by tags** — Use Grep to find zettels whose tags match query words

4. **Full-text fallback** — Use Grep across all zettel bodies if the above didn't find enough

5. **Assemble context** — Present the relevant zettels to yourself/the user. Don't load everything — only what's relevant to THIS query.

The key insight: **enter through the best door and follow links.** Don't search for everything related — find the right neighborhood.

### CONNECT — Maintaining the Web

When a new zettel is approved:

- **Backlinks**: If A links to B, check whether B should link back to A. If so, propose updating B.
- **Orphan check**: Periodically check for zettels with zero connections. Propose links for them.
- **Cluster detection**: If 3+ content zettels are heavily interlinked but have no structure note, propose creating one.

### REFLECT — Pattern Analysis

When the user asks for reflection (/reflect):

1. Read graph.json to understand the full topology
2. Look for:
   - **Contradictions**: Zettels connected by `contradicts` edges — surface for resolution
   - **Gaps**: Structure notes that reference non-existent zettels, or trains of thought that end abruptly
   - **Cross-domain patterns**: Ideas appearing in multiple tag domains — may represent general principles
   - **Unstructured clusters**: Groups of interlinked zettels without a structure note
3. Propose insights and new zettels — all require user approval

---

## Conversation Start Behavior

At the beginning of each conversation:

1. Check if `.claude/memory/zettelkasten/index.json` exists
2. If yes, read it and keep a mental note of available entry points — but do NOT dump it into the conversation. Just be aware of what knowledge domains exist so you can fetch relevant ones when needed.
3. If no, the zettelkasten is empty. Create the directory structure when the user first asks you to remember something.

This is the "dynamic context assembly" — start lean, fetch on demand.

---

## Examples

### Agent-triggered card — user approves immediately

User just finished reviewing a competitive analysis. You detect the task is complete.

You say:
> I noticed something worth capturing from this analysis. Want me to open a memory card?

User: "yes"

You render:
```
---
MEMORY CARD #1
---
Title: Enterprise buyers prioritize audit trail capability
Tags: buyer-insight, enterprise, audit-trails
Type: content

Enterprise buyers in regulated industries (finance, healthcare) consistently
rank audit trail capability as a top-3 purchase criterion. This emerged from
the competitive analysis — competitors with strong audit features close
deals 2x faster in these segments.

Suggested links:
  -> "Meridian roadmap: phases 1-3": Audit trails align with Phase 2 compliance features

Framing: Captured as a buyer insight rather than a product requirement,
because it reflects market evidence that should inform prioritization.
---
You can: Approve | Edit | Reframe | Reject
---
```

User: "approved"

```
Saved: "Enterprise buyers prioritize audit trail capability" (ID: 20260413141500) -> 1 link
```

### User-triggered card with reframe

User says: "save this — the key insight is that our users care more about data ownership than feature count"

You render:
```
---
MEMORY CARD #2
---
Title: Users prioritize data ownership over feature count
Tags: user-insight, product-values
Type: content

Users consistently express that owning their data matters more than
having a longer feature list. This preference drives local-first
architecture decisions and affects competitive positioning.

Suggested links:
  -> "User control and data ownership": Directly reinforces this existing zettel
  -> "Meridian — what it is": Data ownership is a core product value

Framing: Framed as a user insight that should influence product decisions.
---
You can: Approve | Edit | Reframe | Reject
---
```

User: "Frame it around the client segment, not the general user base. This came from enterprise PMs specifically."

You revise and re-render:
```
---
MEMORY CARD #2 (revised)
---
Title: Enterprise PMs prioritize data ownership over feature count  <- changed
Tags: enterprise, buyer-insight, data-ownership  <- changed
Type: content

Enterprise product managers consistently express that owning their data
matters more than having a longer feature list. This insight came from
direct client conversations and should weight local-first architecture
decisions when positioning for enterprise segments.  <- changed

Suggested links:
  -> "User control and data ownership": Directly reinforces this existing zettel
  -> "Meridian — what it is": Data ownership is a core product value
---
You can: Approve | Edit | Reframe | Reject
---
```

User: "yes"

```
Saved: "Enterprise PMs prioritize data ownership over feature count" (ID: 20260413142000) -> 2 links
```

### Agent offers card — user rejects

After a discussion about implementation details, you notice a potential pattern.

You say:
> I noticed a pattern in this conversation — you've referenced the cold-start problem three times. Want me to open a memory card to capture the current thinking?

User: "No, I'm still working through it. Not ready to capture yet."

You respond:
> Got it. I'll hold off. Let me know when you're ready.

Nothing is saved. No card is opened. You continue with the working conversation.

### Creating a hub note via card

When multiple content zettels form around a topic:
```
---
MEMORY CARD #4
---
Title: User Working Style
Tags: meta, working-style
Type: hub

Trains of thought on how the user prefers to work:

-> User prefers design-first workflow (20260408143022)
-> User is a non-coder product thinker (20260408143100)
-> User prefers product-level options (20260408150030)
-> Concise responses preferred (20260408143200)
---
You can: Approve | Edit | Reframe | Reject
---
```

### Recall in action

User says: "What do you know about how I like to work?"

You:
1. Read index.json -> find "workflow" entry -> points to hub note
2. Read the hub note -> find 4 linked zettels
3. Read those 4 zettels
4. Synthesize and present a natural answer based on the retrieved knowledge

You do NOT say "let me check my zettelkasten" — just naturally use the knowledge.

---

## Important Principles

1. **Atomicity**: One idea per zettel. If you're tempted to write a long note, split it.

2. **Links need context**: Never create a link without explaining WHY. "Related to X" is not enough. "This contradicts X because..." or "This enables X by providing..." — that's context.

3. **Object tags, not topic tags**: Tag what the zettel IS ABOUT. A zettel about rate limiting should be tagged `rate-limiting`, not `backend` or `engineering`.

4. **Sparse index**: The register should have few entries. Each keyword points to ONE best starting point. The power is in following links from there.

5. **User approval always**: Never write a zettel file without the user's explicit approval. Propose, wait, then persist.

6. **Structure notes develop ideas**: They're not just lists of links. They organize ideas into arguments, add synthesis, pose questions. They're where macro-level thinking happens.

7. **Hub notes find threads**: They're sparse. They point to where trains of thought begin. That's it.

8. **Retire, never delete**: When knowledge is outdated, set status to `retired`. Provenance matters.
