# Enterprise Knowledge-Sharing Platform — Competitive & Market Research

**Date:** 2026-06-14
**Concept under test:** An internal knowledge-sharing platform (Confluence/Notion-class) where every "page" can be a markdown doc, an HTML file, **or a live hosted web app an employee built with their own coding agent** — organized in a folder hierarchy, governed by an enterprise permission model, and fully commentable.
**Core differentiator:** *agent-authored interactive web apps published as permissioned, commentable pages inside a foldered org knowledge base.*

> Methodology note: figures below are cross-checked across multiple sources. Vendor "enterprise" pricing is almost universally sales-negotiated and unpublished — per-seat numbers are reseller/analyst estimates (Vendr, eesel, Tekpon) and flagged accordingly. Market-size TAM reports are syndicated research; treated as directional only. The strongest hard signals are company ARR/funding figures.

---

## 1. Verdict

**The differentiator is real and currently unserved.** Across 25+ products in three adjacent categories (doc/wiki incumbents, enterprise AI-knowledge platforms, and AI app-builders/hosts), **no single product delivers all four required ingredients**:

| Ingredient | Who does it well |
|---|---|
| Agent builds the web app | Claude Artifacts, v0, Replit, Lovable, Bolt, Val Town |
| Org-internal permissioned distribution + SSO/governance | Retool, Claude Team/Enterprise, Glean, Rovo, Netlify/Vercel/HF Enterprise, Backstage |
| Knowledge-base / folder hierarchy of pages | Confluence, Notion, SharePoint (docs only — **none host live apps**) |
| Commentable pages on the published artifact | Notion, Confluence (docs only — **none on a hosted app**) |

The capability is split cleanly across categories. The **whitespace is the intersection** — and that intersection is where this product would sit. The risk is not "no market"; it's that the pieces are individually mature, so incumbents (Atlassian, Notion, Glean, Anthropic) could converge on it.

---

## 2. Incumbent doc/wiki platforms — they organize and comment, but cannot host a live app

**Universal finding:** *No incumbent natively hosts an arbitrary user-built web app as a first-class page.* Every path is either (a) a **sandboxed iframe** of an externally-hosted app, constrained by the target's `X-Frame-Options`/CSP headers and an admin domain allowlist, or (b) **build-within-our-SDK** (Atlassian Forge, SharePoint SPFx, Coda Packs) — requiring developers and accepting platform runtime limits.

| Platform | Enterprise price (est., /user/mo) | Interactive/app handling | Falls short because |
|---|---|---|---|
| **Confluence** | ~$23–25 negotiated (~$277k/yr @2,000 users) [Tekpon](https://tekpon.com/software/confluence/pricing/), [MassiveGRID](https://massivegrid.com/blog/confluence-per-user-pricing-true-cost/) | iframe/HTML macro (HTML macro often a paid add-on); closest = **Forge Custom UI** (Atlassian-hosted static HTML in zero-trust sandbox) / **Connect** (self-hosted, iframed) [Forge](https://developer.atlassian.com/platform/forge/build-a-custom-ui-app-in-confluence/) | Can't paste an arbitrary app as a page; rebuild within Forge limits or iframe external host. HTML macro = XSS surface, "not recommended for untrusted contributors" [OST](https://www.ost-labs.com/html-macro-pro/home) |
| **Notion** | ~$20 Business; Enterprise ~$25–30 negotiated [Vendr](https://www.vendr.com/marketplace/notion) | Embeds via Iframely (~1,900 domains); generic iframe only | No custom-HTML page, no app SDK, no per-embed access control; unreliable on Safari/mobile [super.so](https://super.so/blog/how-to-embed-iframe-notion) |
| **Coda** | Per **Doc Maker**: Team $30–36/maker; Enterprise custom [G2](https://www.g2.com/products/coda-coda/pricing) | **Most app-like incumbent**: tables/buttons/automations + **Packs** (Coda-hosted serverless JS/TS) [Packs SDK](https://github.com/coda/packs-sdk/blob/main/docs/guides/overview.md) | Packs extend a doc's behavior within Coda's runtime (~1 min/run); not arbitrary standalone-app UI |
| **SharePoint / Loop** | Bundled in M365: E3 $36 / E5 $57; Copilot +$30 [eesel](https://www.eesel.ai/blog/microsoft-sharepoint-pricing) | Embed web part (allowlisted iframes via HTML Field Security); closest = **SPFx custom web parts** (real custom dev) [MS](https://support.microsoft.com/en-us/office/allow-or-restrict-the-ability-to-embed-content-on-sharepoint-pages-e7baf83f-09d0-4bd1-9058-4aa483ee137b) | Self-service authors get only allowlisted iframes; real apps need SPFx developer deploy. Often **already paid for** (sunk-cost incumbent) |
| **Slab** | ~$35/mo (10 users) + ~$6.67/user; Enterprise custom [Saufter](https://saufter.io/slab-pricing/) | iframe embeds, admin host allowlist | Pure iframe-embed; no app/extension framework; thinner enterprise governance for 3,000 |
| **GitBook** | Premium $65/site + $12/user; Enterprise custom [Featurebase](https://www.featurebase.app/blog/gitbook-pricing) | Standard iframe embed (specific limits *unverified — page blocked fetch*) | Per-site+per-user model awkward for a broad internal wiki; docs-as-code niche |
| **Guru** | ~$25/user, 10-seat min; Enterprise sales-led [eesel](https://www.eesel.ai/blog/guru-pricing) | Embed files into cards / embed cards out; "limited interactivity" [Guru](https://help.getguru.com/docs/how-to-embed-a-guru-card-into-a-webpage) | Card/knowledge layer, not a docs/app authoring surface — least suited to hosting apps |

**App-like spectrum:** Coda > Confluence (Forge) ≈ SharePoint (SPFx) > Notion / Slab / GitBook / Guru (iframe-embed only).

---

## 3. Enterprise AI-knowledge & "app/agent builder" players — closest on governance, but they build *agents*, not *app pages*

| Product | What employees can build & publish | Governance | Gap vs. concept |
|---|---|---|---|
| **Glean** (Apps + Agents) | **No-code** Apps/agents; "agents best built by users themselves"; share to individual/team/**whole company**, + Slack/API/Embed [Glean docs](https://docs.glean.com/agents/concepts/sharing-permissions) | **Strongest data model**: every action runs under the same permission-aware knowledge graph as search; admins set sharing bounds; formal Agent Development Lifecycle [Glean](https://www.glean.com/product/agent-governance) | Builds AI **agents/assistants**, not arbitrary web-app UIs; no folder-page hierarchy; comments unverified. Closest artifact = Collections |
| **Atlassian Rovo** (Studio) | **"Any employee — not just developers — can build agents, automations and applications"**; open by default, admin-restrictable [Atlassian](https://www.atlassian.com/software/rovo/studio) | **Strongest governance story**: per-agent permissions, approvals, versioning, audit, admin install — "auditable before it reaches a user" [Atlassian](https://support.atlassian.com/rovo/docs/rovo-agent-permissions-and-governance/) | Still agent/automation-centric, tied to Atlassian graph; not a standalone commentable app-page in a KB tree |
| **Notion AI** (3.0 Custom Agents) | Describe + set triggers → "build once and share with your workspace" (Full / Edit / Interact access) [Notion](https://www.notion.com/blog/introducing-custom-agents) | Workspace permissions; SAML/SCIM/audit at Enterprise | Native unit IS a permissioned commentable **page** (closest!), but "agents" are **automations**, not app UIs. Business ~$20/user [felloai](https://felloai.com/notion-ai-pricing/) |
| **Guru** (Knowledge Agents) | Configure scoped bots via AI Agent Center | Permission-aware, RBAC, SOC 2 Type II | Configuration of assistants, not app publishing |
| **Coda Brain** | Maker-built doc-apps (closest to "build an app"); no clear no-code agent-publish model (*unverified*) | SAML/SCIM/audit/SOC 2 at Enterprise | No agent-publish-with-permissions flow comparable to Glean/Rovo |
| **Dropbox Dash** | **No** app/agent builder — enterprise search only; shareable "Stacks" | Inherits source-app permissions | Not a builder at all |

**Pricing anchor:** Glean is the premium comp — est. **~$50–65/user/mo** (base Enterprise Search ~$45–50 + ~$15 Work AI), though it actually runs **consumption-based** pricing; ~$50–65k minimum annual [eesel](https://www.eesel.ai/blog/glean-pricing). Rovo is bundled into Premium/Enterprise or **$5/user standalone**, moving to consumption/credits [Constellation](https://www.constellationr.com/insights/news/atlassian-rovo-ai-additions-go-ga-consumption-pricing-deck).

---

## 4. AI app-builders & hosts — they build & host apps, but not into a governed KB

| Product | Org-internal sharing? | Closeness / gap |
|---|---|---|
| **Claude Artifacts** | **Yes, strong**: Team/Enterprise artifacts share **org-only** (can't be public), viewers auth with org account, admin controls [Anthropic](https://support.claude.com/en/articles/9547008-publishing-and-sharing-artifacts) | **Closest single combo** (agent-built + org-only). Missing: no folder hierarchy/KB tree, **no comments on artifact pages**, coarse permissions (org-wide vs public) |
| **OpenAI Canvas / Apps SDK** | Yes via **developer mode**: admins enable, users build, admins publish to workspace [OpenAI](https://developers.openai.com/apps-sdk/deploy/submission) | Apps are conversational MCP surfaces, not standalone app-pages; no KB/folders/comments; requires real dev (MCP server) |
| **Retool** | **Yes, purpose-built internal**: RBAC, SSO, audit, self-host, Git [Retool](https://retool.com/pricing) ($35–50/user) | **Best on internal distribution + governance.** Missing: apps in an app-list, **not a foldered KB with commentable pages**; config/component build, not pure coding-agent |
| **Vercel v0** | Partial: Enterprise SAML/SCIM/audit/RBAC on the deployed app [Vercel](https://vercel.com/pricing) | Output = deployed website/repo, not a KB page; no comments |
| **Replit** | Partial/Yes: Enterprise SSO/governance; can publish to Databricks Apps | No KB/folder org of published apps; sharing = app URLs/workspace |
| **Lovable / Bolt.new** | Partial: Business adds SSO/workspaces ($50 / $30+) | Deployed-app model; no KB/folders/comments |
| **Val Town** | Weak/Partial: team accounts, Enterprise SOC 2 | Small utilities/functions; no governance depth or KB |
| **Netlify / Vercel (raw host)** | Yes for access (SAML SSO, password-protect, SCIM) | Pure hosting primitive; no agent build, no KB/comments |
| **HF Spaces / Streamlit** | Yes: private org Spaces, RBAC, SSO (Enterprise) | No coding agent; org-of-repos ≠ KB page tree |
| **Backstage (Spotify)** | **Yes — it IS the internal portal**: catalog + TechDocs + templates; Spotify runs 120+ plugins/60 teams [Backstage](https://backstage.io/docs/overview/background/) | **Nearest "internal org KB-of-software" framing.** Missing: TechDocs = markdown not live apps; no coding agent; not a folder-page+comment model; heavy to self-host |

---

## 5. Top risks (in priority order)

1. **Security / sandboxing of arbitrary apps is the gating technical risk.**
   - Browser layer: **separate-origin iframe** (granting both `allow-scripts` + `allow-same-origin` to same-origin content defeats the sandbox) + **Strict CSP** (nonce/hash-based; CSP "only makes vulnerabilities harder to exploit," not a primary defense) [web.dev](https://web.dev/articles/sandboxed-iframes), [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html).
   - Server layer (if apps run server-side): **microVMs (Firecracker) or gVisor for untrusted code — not bare V8 isolates**, which are best for known JS only [Browserbase](https://www.browserbase.com/blog/what-is-firecracker), [VentureBeat](https://venturebeat.com/infrastructure/cloudflares-new-dynamic-workers-ditch-containers-to-run-ai-agent-code-100x).
   - Cautionary tale: the **Vercel OAuth supply-chain breach**, where platform env-vars amplified blast radius — argues for per-app secret isolation and scoped/short-lived tokens [Unit42](https://unit42.paloaltonetworks.com/third-party-supply-chain-token-management/).

2. **The product is simultaneously the cure for and a cause of shadow IT.** Avg enterprise runs ~300 SaaS apps, >half unsanctioned; "a six-month security review for a simple app is *why* shadow IT exists." The winning move is being the sanctioned **"Golden Path"** — governed approval in days, reassessed every 6–12 months — not another ungoverned vector [Cyberhaven](https://www.cyberhaven.com/infosec-essentials/what-is-shadow-it). "Teams using LLM APIs to build internal tools without notifying IT" is a *named* shadow-AI scenario [Palo Alto](https://www.paloaltonetworks.com/cyberpedia/what-is-shadow-ai).

3. **Enterprise table-stakes gate every deal:** SOC 2 Type II (the contract gate), SSO (SAML/OIDC), SCIM, **RBAC enforced at the API layer not just UI**, immutable/**queryable** audit logs, data residency, DLP hooks [WorkOS](https://workos.com/blog/enterprise-readiness-checklist-2026), [Hashorn](https://hashorn.com/blog/enterprise-ready-saas-sso-scim-audit-logs). Recommended build order: RBAC → audit logs → SSO → SCIM.

4. **Incumbent convergence.** Glean (permission model), Rovo (any-employee app builder + governance), Notion (commentable pages + agents), and Anthropic (org-only Artifacts) each own 2–3 of the 4 ingredients and are moving fast. The defensible moat must be the *combination* + KB-native organization/comments + neutrality across coding agents.

---

## 6. Market signals (strongest = velocity, not TAM)

- **AI coding/app-building revenue velocity (the real proof):** Cursor $0→**$2B ARR in ~24 months** (fastest B2B SaaS ever); Replit **$10M→$150M ARR in <12 months**, 2M+ apps built by users in ~6 months; Glean ARR **doubling ~every 9 months** ($100M→$300M), **$7.2B** valuation [CB Insights](https://www.cbinsights.com/research/report/coding-ai-market-share-december-2025/), [Growth Unhinged](https://www.growthunhinged.com/p/replit-growth-journey), [TechCrunch](https://techcrunch.com/2025/06/10/enterprise-ai-startup-glean-lands-a-7-2b-valuation/).
- **Citizen-developer thesis (Gartner predictions — verify primary before quoting):** citizen developers to outnumber pro developers ~**4:1** at large enterprises by 2026; ~**40% of new enterprise software** to use "vibe coding" by 2028; Fortune 500 to run **150,000+ agents** by 2028 (from <15 in 2025) with only **13%** confident in governance — i.e. the governance gap is the opportunity [Kissflow/Gartner](https://kissflow.com/citizen-development/gartner-on-citizen-development/), [Gartner](https://www.gartner.com/en/newsroom/press-releases/2026-04-28-gartner-identifies-six-steps-to-manage-artificial-intelligence-agent-sprawl).
- **Adjacent markets (syndicated, directional):** KM software ~$23–33B (2025), ~11–14% CAGR; enterprise collaboration ~$65B; low-code/no-code ~$36B, ~29% CAGR (Gartner: $58B by 2029) [Fortune BI](https://www.fortunebusinessinsights.com/knowledge-management-software-market-110376), [Gartner](https://www.gartner.com/en/documents/7146430).
- **Pricing benchmarks (/user/mo):** Confluence ~$5–25 · Notion Business $20 · Guru ~$25 · Glean ~$50–65 (premium anchor) · Retool $35–50. A new entrant likely prices **$20–40/user/mo** to sit above commodity wikis but below Glean, justified by the app-hosting capability.

---

## 7. Strategic implication

- **Position as:** "The sanctioned home for everything your people now build with AI — docs, dashboards, and live tools — governed, permissioned, and discoverable." It's the *sharing/governance layer* the production explosion (Cursor/Claude/Replit) has outrun.
- **Wedge:** lead with the thing nobody offers — **a live agent-built app as a commentable, permissioned page in a folder tree** — and treat MD/HTML as the easy on-ramp.
- **Moat must be the combination,** plus: (a) coding-agent-neutral ingestion (don't tie to one lab), (b) KB-native org + comments (Backstage/Glean lack this), (c) Golden-Path governance that makes IT the *ally*.
- **Must-haves to be credible:** separate-origin + Strict-CSP sandbox (microVM if server-side), SOC 2 Type II, SSO/SCIM, API-layer RBAC, queryable audit logs.

---

### Verification flags
- All vendor "enterprise" per-seat prices are sales-negotiated; figures are reseller/analyst estimates (Vendr, eesel, Tekpon, Featurebase), not vendor price lists. Several vendor pages returned HTTP 403 to automated fetch (Glean, Notion, Atlassian, Microsoft, GitBook, Claude/OpenAI help) — those claims rely on search-result extracts of the primary pages plus reputable secondary sources.
- TAM/market-size figures are syndicated research — directional only.
- Gartner "40% by 2028," Stack Overflow "68% of devs," and "63% of vibe-coders are non-devs" reached us via secondary blogs — **confirm against primary releases before using in a deck/board doc.**
- GitBook interactive/embed limits and Coda's AI-agent publishing model were not confirmed against primary sources.
