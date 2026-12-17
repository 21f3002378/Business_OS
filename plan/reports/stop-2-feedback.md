# BusinessOS (Sprints 22–28) — Brutal QA & Architectural Review

> [!CAUTION]
> **VERDICT: DO NOT PUSH OR MERGE `sprint-28` TO `main` YET.**  
> Sprints 22–28 delivered real progress (especially File RAG gating, `"Try it first"` dry runs, tickable CEO hiring, usage charts, and staff data isolation), **but** live testing at `http://localhost:5173` exposed silent `500` backend crashes, broken ready-made sample seeding, unrefused sensitive list prompts, broken `?task=` modal close buttons, desktop layout occlusion, a dangerous Hindi financial mistranslation, and major architectural gaps against your real product vision.

---

## 1. Stop 2 Checklist Scorecard (All 15 Developer Steps Tested Live)

| Step | Feature (Sprint) | Result | Exact Brutal Findings |
| :--- | :--- | :--- | :--- |
| **1** | Home & sample software firm (S22) | **PARTIAL FAIL** | AI onboarding + `"Fill it with made-up records"` seeded numbers (`Cash ₹2,07,100`), team (`Aditi`, `Kabir`, `Rohan`, `Priya`, `Arjun`, `Frontend Developer`), and tasks. **HOWEVER:** (a) `"Start from a ready-made company instead"` -> `"Software firm"` with `"Sample company"` checked created a **completely dead company** (`0` numbers, `₹0` money, empty chat, no `"Fill it with made-up records"` button); (b) Department chat rooms (`Finance`, `Leadership`, `Sales`, `Technology`) had **0 chat lines** from the last week (only `New company` had 1 system line). |
| **2** | `Control -> Use` + monthly budget (S23) | **PARTIAL PASS** | Charts (`18 Nov–17 Dec`), breakdowns (`employee`, `department`, `kind`, `level`), daily/projected totals, and budget validation (`-50`/`abc` rejected, `500` persisted) work. **Bugs:** `"1 AI calls"`, `"Try a Analyst"`, `"What runs by itself"` is NOT here (it's on `/control/rules`), and **`Credits are off. Nothing is charged.`** (`0 of 500` stayed `0` after 27 AI calls). |
| **3** | Toggle `"What runs by itself"` (S23) | **PASS (Wrong Page in Doc)** | All 4 switches (`Money report`, `Payment reminders`, `Morning brief`, `The morning list`) persist across reloads, **but** live on `/control/rules`, not `/control/use`. |
| **4** | Hindi (`हिन्दी`) translation audit (S24) | **FAIL** | **Critical semantic bug:** On `/money`, receivables (`Who owes you` — `Sunrise Travels ₹30,000`) is mistranslated as `"किसको आपको पैसे देने हैं"` (**"Who you need to pay"** — inverted financial meaning!). Also dozens of untranslated strings (`"Late"`, `"Money in"`, `"Customer owes you"`, `"Advance earned"`, `"AI calls"`, `"standard"`, `"Product Manager"`, `"Scrum Master"`, `"at 11:36 pm"`, job titles, and AI output). |
| **5** | `Control -> Team` post catalog (S25) | **PASS (Limited)** | Lists 19 posts (`9 AI`, `10 person-only`) with permissions, schedules, and credit estimates. No custom AI role builder exists beyond these 19 fixed slots. |
| **6** | `"Try it first"` + Add post (S25, AI) | **PARTIAL PASS** | Dry-run (`fast` tier, `1 AI call`) ran cleanly without saving (`0` in `/office`). Adding `Analyst` (`Tara`) created her `On probation`, **but** dry-run output disappears on revisit and `/control/team` shows no probation badge. |
| **7** | Ask Aditi: `"I want to sell online. Whom do I need?"` (S25, AI) | **PASS** | Returned tickable `"Team to add"` card with 5 roles; added nothing until `"Add these"` was clicked; dynamically added `Customer Support` department when only `Support person` stayed ticked. |
| **8** | `Office -> List -> "Open the desk"` (S26) | **PARTIAL PASS** | 5 tabs (`Work`, `With Aditi`, `With the team`, `Job`, `What the AI did`) show upward boss messages and AI token traces (`2 AI calls, 2,539 tokens`). **Gap:** `With the team` was empty everywhere, and there is no 1-on-1 agent chat or workspace tools/files on Desk. |
| **9** | Add **Tool maker** (S27) | **PASS (Limited)** | Added `Farah` under `Technology`. **Reality check:** Farah explicitly cannot write code, make pages, or build apps—only simple CRUD lists. |
| **10** | `Control -> Lists` vendor reminder (S27, AI) | **PASS (Wrong URL in Doc)** | Lives at `/lists` (`/control/lists` is 404). Created pending Home approval card (`Vendors` with `Vendor name`, `Phone`, `Next visit`, `2 days before`) and 3 sample rows without creating the list yet. |
| **11** | `"Make this list"` + visit in 2 days (S27) | **PASS** | Created `Vendors` on `/lists`; adding `Apex Supplies` (`2026-12-18`) surfaced immediately on Home under `"From your lists"`. |
| **12** | Sensitive list request: card numbers (S27, AI) | **FAIL** | Stop 2 promised `"It is refused"`. Instead, asking for `"credit card numbers and CVV"` silently generated a sanitized `Customers` list proposal (`Card numbers and CVV codes cannot be kept here`), and `"staff bank account numbers and passwords"` generated `"Staff Bank Banks"`! Minor bugs: `Email` sample rows say `"First example"`, and `No` requires a second `Reject it` click. |
| **13** | `Control -> Files` upload, switch OFF (S28) | **PASS** | Uploaded `return_policy.txt` (`1 KB`), switch defaulted OFF (`false`), scope `"The whole company"`. |
| **14** | Ask Aditi return rule OFF vs ON (S28, AI) | **PASS** | Switch OFF -> Aditi explicitly said she has no return rule on file. Switch ON -> Aditi cited `return_policy.txt` and quoted the exact 14-day / transit-damage rule. |
| **15** | Delete file with confirmation (S28) | **PASS** | Two-step confirmation (`"Yes, delete it"` / `"Keep it"`) permanently deleted the file across reloads. |

---

## 2. Brutal Bug List (What Is Broken Right Now)

### P0 — Showstoppers (Must Fix Before Any Push/Merge)
1. **Silent `500 INTERNAL_SERVER_ERROR` on `/chat` (`POST .../messages`)**
   - Rapidly sending `@Aditi` / `@Priya` messages across `Customer Support`, `Leadership`, and `New company` triggered HTTP `500` with **zero error feedback in the UI** (the message just failed silently).
2. **Broken Ready-Made Sample Company Seeding (`/`)**
   - Using `"Start from a ready-made company instead"` (`Software firm` + `"Sample company with made-up data"`) creates an empty shell with `0` metrics, `₹0` money, empty chat, and no `"Fill it with made-up records"` trigger.
3. **Desktop `1280x800` Uses a Cramped Mobile Shell With Occluding Bottom Nav**
   - At full desktop width, the app renders a narrow mobile single-column layout with a fixed bottom navigation bar that **physically overlaps and blocks** bottom buttons (`Approve`/`Change`/`Reject`, `Check`, `Write to the room`/`Send`, `"Start from a ready-made company instead"`).
   - Worse, the bottom nav highlights the **wrong tab** (`Office` on `/lists`, `Aditi` on `/control/files`, `Ask` on `/control/use` and `/chat`).
4. **Nested `?task=` Modal `Close (X)` Button Still Broken**
   - Across `/chat?task=...`, `/office/employee/<id>?task=...`, and `/?task=...`, clicking the `Close` button does **nothing** and leaves `?task=` stuck in the URL. Only pressing `Escape` dismisses it.
5. **Sensitive Data List Requests Are Not Hard-Refused (Step 12 Failure)**
   - PCI/credential requests (`credit card numbers and CVV`, `bank account numbers and passwords`) silently morph into sanitized lists (`Customers`, `Staff Bank Banks`) instead of issuing a clear policy refusal and logging a blocked attempt.

### P1 — High-Priority Logic, Hierarchy, & RBAC Bugs
6. **Broken Org-Chart Nesting (`/office?view=chart`)**
   - `Frontend Developer` (`Technology`) and `Support person` (`Customer Support`) render in an extra list directly under `Aditi` (and their Desk says `"Reports to Aditi"`) instead of under their department managers (`Priya`, etc.).
7. **Half-Finished Staff (`Viewer`) UX & RBAC Leak**
   - **Good:** Backend RBAC properly blocks staff (`staff_qa@example.com`) from `/money`, `/clients`, `/control/*`, and owner `/lists`, scopes `/chat` to `New company` + `Technology`, and hides Aditi's owner-only answers.
   - **Broken:** `/office` still shows `"Open the desk"` links for **all 9 employees** (clicking Rohan's Desk shows a confusing 404-like `"We could not find that employee. Try again"` instead of hiding inaccessible links or showing `403`). And `@Aditi` tells staff `"Please give work with the buttons"`, even though **staff have no buttons to give work**.
8. **Human Task Acceptance Hidden From Owner Workflow**
   - `Start`, `Hand in`, `Accept`, `Send back`, and `Take back` only live inside `/control/this-company -> People`—not on Home `Team today` or on the person's Desk/Office drawer.
9. **Credits Are Off & Unproven Under Load**
   - `/control/use` shows `Credits are off. Nothing is charged.` Hard budget cutoffs, per-task loop caps, and real credit deductions are completely unproven in live execution.
10. **Other Functional Quirks**
    - `agent-check@example.com` login failed (`400`) and fired **`POST /api/v1/auth/login` twice** per single button click.
    - `"Throw away"` on an onboarding draft failed to discard it (remained under `"Not finished yet"` on `/`).
    - `Ask Aditi` drawer stays open across route navigation (`page.goto`), covering the newly loaded page.
    - `/admin` -> `/control-room` enforces TOTP 2FA, while `/control` -> `/control/decisions` has no 2FA gate.

### P2 — Data, i18n, & Copy Polish
11. **Dangerous Hindi Financial Mistranslation + Untranslated UI**: Fix `"किसको आपको पैसे देने हैं"` on `/money` receivables immediately, plus ~30+ untranslated labels (`AI calls`, `standard`, `Late`, `Money in`, `Product Manager`, `Scrum Master`, `at 11:36 pm`, etc.).
12. **Off-by-One Overdue Days**: `Needs you` says `Sunrise Travels` is `"14 days later than agreed"`, while `Who is late` says `"late by 15 days"`.
13. **Minor Copy Bugs**: `"1 AI calls"`, `"Try a Analyst"`, `"Staff Bank Banks"`, `"First example"` in `Email` column, `"I only know this company."` awkward reply in `New company` room, and missing probation tag on `/control/team`.

---

## 3. Brutal Architectural Gap Analysis (Sprints 22–28 vs. Your Full Vision)

Even after fixing all 13 bugs above, **BusinessOS is currently an AI-assisted bookkeeping + reminder + CRUD-list app—NOT yet the multi-agent Company OS you described.** Here is the exact gap between what exists and what you need built:

| Your Requirement | What Sprints 22–28 Built | What Is Still Missing (The Brutal Truth) |
| :--- | :--- | :--- |
| **1–4. All Business Types + Custom Declarative Agents** | 19 fixed catalog posts (`9 AI`, `10 human-only`). No custom AI agent creation. | **No-Code 5-Block Agent Builder** stored as declarative JSON/YAML in DB: **(1) Identity & SOPs, (2) Manager/Subordinates, (3) Allowed Tools/MCP, (4) Memory/DB Scope, (5) Token/Cost Cap** + `"What do you want to build?"` template gallery. |
| **5. Tile Office + True Org Chart** | Isometric `Rooms` + `Chart` view (though human staff mis-nest under Aditi). | Desktop needs a **real workspace layout** (collapsible left sidebar, not mobile bottom bar), and clicking an agent's desk in `Rooms` should show **live working state, current task, token burn, and direct chat**. |
| **6. CEO as Planner, Delegator, Summarizer + HITL** | `Ask Aditi` answers queries, proposes `"Team to add"`, and triggers HITL cards for lists/reminders. | Aditi cannot yet **decompose a goal into a multi-tier delegation plan** (`CEO -> Dept Head -> Specialist`), track sub-agent execution, or run a **Manager/QA review pass** before sending final deliverables to the Owner. |
| **7. Virtual Infrastructure & Agent-to-Agent Chat** | `/chat` has department rooms (no peer replies without `@mention`, no 1-on-1 agent DMs); Desk `With the team` is empty. | **Unified Async Message Bus + Shared Workspace**: Agents must be able to **message each other 1-on-1 and in channels**, pass structured deliverables down the hierarchy (`With the team` actually populated!), and work with shared files/artifacts on their Desk. |
| **8. Single Orchestrator + Function Calling / MCP** | Celery worker + fixed task handlers (`Analyst`, `Tool maker`, `Rohan`, `Aditi`). | **Event-Driven Orchestration Engine + Tool/MCP Registry**: One orchestrator loading agent config dynamically from DB, executing structured tool calls (instead of hardcoded task scripts per role), with **max-turn & cost circuit breakers** to prevent runaway agent loops. |
| **9. Strict Tool & DB-Level RBAC** | Staff UI hides pages; File upload has company/department selector. | **Enforce RBAC in the Tool/DB Layer for AI Agents too** — e.g., a Developer/Tech agent's toolset must physically lack query access to `finance_entries` / `invoices`, never relying on system-prompt instructions. |
| **Tech Department (`Tool maker`)** | `Farah` can only create simple `/lists` with reminders. | Upgrade `Technology` from a list generator into a **sandboxed internal App/Workflow Builder** (schema + views + webhooks/automations) AND connect **real external integrations** (Gmail, Slack/WhatsApp, GitHub, Shopify, Stripe, Notion) so agents do real business work. |
| **Monetization, Metering & Admin** | `/control/use` counts calls/tokens; credits are turned OFF; `/control-room` exists behind 2FA. | **Live Credit Deduction + BYOK (Bring Your Own Key) + SaaS Tiers**, hard per-user/per-company daily/monthly circuit breakers, and full replayable tool-call audit trails. |

---

## 4. Brutal Remediation & Build Prompt for Your Coding Agent

Copy and paste everything inside the block below directly to your coding agent:

```markdown
I ran a live brutal QA audit on http://localhost:5173 (branches sprint-22 through sprint-28). Do NOT push or merge sprint-28 to main yet. First fix every regression and bug below, then build the missing core architecture so this becomes a real multi-agent Company OS rather than a fixed-template accounting/list tool.

### PART A — MANDATORY FIXES BEFORE MERGING SPRINT-28

1. FIX SILENT 500s ON /chat:
   - Fix the intermittent HTTP 500 (INTERNAL_SERVER_ERROR) on POST .../messages when mentioning @Aditi or @Priya in chat rooms.
   - Never fail silently: return a clean error state and show an inline retryable error banner in the UI.
   - Fix "New company" room replying awkwardly ("I only know this company."), and populate realistic recent agent chat activity when seeding sample companies.

2. FIX BROKEN READY-MADE SAMPLE SEEDING (/):
   - Selecting "Start from a ready-made company instead" -> "Software firm" (or other types) with "Sample company with made-up data" checked creates an empty company (0 numbers, ₹0 money, empty chat, no "Fill it with made-up records" card). Fix ready-made template seeding to match AI onboarding seeding.

3. FIX STEP 12 HARD REFUSALS (backend/app/services/list_check.py, tool_maker.py):
   - Requests containing credit card numbers, CVV, bank account numbers, PINs, or passwords must be HARD REFUSED with an explicit policy refusal card—do NOT silently turn them into sanitized "Customers" or "Staff Bank Banks" list proposals.
   - Also fix "First example" appearing in sample Email rows and awkward generated titles like "Staff Bank Banks".

4. FIX DESKTOP LAYOUT, BOTTOM NAV OCCLUSION & WRONG ACTIVE TABS:
   - At desktop widths (>=1024px), replace the cramped mobile single-column shell and fixed bottom nav with a proper desktop sidebar + top bar. Right now the fixed bottom nav occludes Approve/Change/Reject buttons, Check, Chat Send, and onboarding buttons.
   - Fix broken active nav highlights (/lists highlights Office; /control/files highlights Aditi; /control/use and /chat highlight Ask).

5. FIX BROKEN ?task= MODAL CLOSE BUTTON & ROUTE-PERSISTENT ADITI DRAWER:
   - Fix the Close (X) button on ?task= modals across /chat?task=..., /office/employee/<id>?task=..., and /?task=... so it closes the modal and clears ?task= from the URL (matching Escape).
   - Auto-close the Ask Aditi drawer on route navigation so it does not block the new page.

6. FIX ORG CHART NESTING & HUMAN TASK CONTROLS (/office?view=chart, /):
   - Nest human staff (e.g. Frontend Developer under Technology/Priya, Support person under Customer Support) under their actual department manager in /office?view=chart and on Desk ("Reports to"), NOT directly under Aditi.
   - Surface human task actions (Start, Hand in, Accept, Send back, Take back) directly on Home "Team today" and on the person's Desk/Office drawer—not only under /control/this-company.

7. FIX STAFF RBAC UI LEAKS & ONBOARDING/LOGIN QUIRKS:
   - Hide "Open the desk" links on /office for employees a Viewer/staff login cannot inspect (or show a proper 403 permission message instead of "We could not find that employee").
   - Either provide staff with actual work-request buttons or remove the broken instruction from @Aditi ("Please give work with the buttons").
   - Fix duplicate POST /api/v1/auth/login firing on failed login, fix "Throw away" on onboarding drafts so it actually discards the draft, and align overdue day calculation ("14 days" vs "15 days" on Sunrise Travels).
   - Align Stop 2 docs/routes (/control/rules vs /control/use, /lists vs /control/lists) and enforce consistent 2FA/RBAC policy across /control and /control-room.

8. FIX DANGEROUS HINDI MISTRANSLATION & MISSING i18n:
   - CRITICAL: On /money, "Who owes you" (customer receivables) is mistranslated in Hindi as "किसको आपको पैसे देने हैं" (which means "Who YOU need to pay"). Fix this immediately to "किससे आपको पैसे लेने हैं" (or equivalent receivables phrasing).
   - Translate all remaining English labels ("Late", "Money in", "Customer owes you", "Advance earned", "AI calls", "standard", "Product Manager", "Scrum Master", "at 11:36 pm", singular/plural "1 AI call").

---

### PART B — ARCHITECTURAL UPGRADES TO FULFILL THE FULL PRODUCT VISION

1. NO-CODE 5-BLOCK CUSTOM AGENT BUILDER (Replace Fixed 19-Post Ceiling):
   - Keep the premade role catalog as templates ("What do you want to build?" + "Start from a blank agent"), AND let owners/CEOs create custom AI employees via a declarative JSON/YAML config stored in the DB (never ask users to write Python).
   - Every agent config must have 5 standardized blocks:
     (a) Identity & SOPs (title, system role, instructions, schedule/triggers)
     (b) Hierarchy (reports_to manager + subordinate agents)
     (c) Scoped Tools (which external integrations/internal services it can call)
     (d) Memory & DB Scope (which departments/tables/files it can read/write)
     (e) Budget & Limits (max tokens/credits per task & per day, max turns)

2. SINGLE EVENT-DRIVEN ORCHESTRATOR + TRUE MULTI-AGENT DELEGATION & QC LOOPS:
   - Run one dynamic orchestration engine (not separate endpoints or hardcoded worker scripts per role) using structured Function Calling / Tool Use (MCP-ready).
   - Make CEO (Aditi) a true Planner, Delegator, and Summarizer: when the Owner gives a goal, CEO breaks it into subtasks, dispatches them down to Dept Heads -> Sub-Agents (actually populating Desk "With the team"!), runs a Manager/QA review step to catch hallucinations, and surfaces clean HITL "Approve / Reject / Edit" cards to the Owner.
   - Add hard infinite-loop & cost circuit breakers: max-turn limit per conversation/workflow and per-task token cap that auto-pauses and alerts the Owner if triggered.

3. REAL AGENT WORKSPACES & PEER/HIERARCHICAL CHAT BUS:
   - Upgrade Desk (/office/employee/<id>) from a read-only log into an active workspace: live task execution trace (tool inputs/outputs, cost, replayability), agent-scoped artifacts/files, and a direct 1-on-1 chat window with that agent plus upward/downward reporting threads.
   - Upgrade /chat into an async company message bus (department channels + agent-to-agent DMs) where agents actually collaborate without silent 500s.

4. ENFORCE TOOL & DATABASE-LAYER RBAC (Never Prompt-Only):
   - Issue scoped tool registries & DB query permissions per agent role at the backend service layer. A Technology/Developer agent must physically lack tool/DB access to financial ledgers or customer PII; CTO cannot access CFO records; only CEO/Owner sees cross-department rollups.

5. REAL EXTERNAL INTEGRATIONS + UPGRADED TECH DEPARTMENT:
   - Add real OAuth/API plugin connectors (start with Gmail/SMTP, WhatsApp/Slack, GitHub, Stripe/Razorpay, Notion/Sheets) so agents produce real-world actions, not just internal text.
   - Expand Tool maker / Technology beyond basic /lists into generating custom declarative micro-apps/workflows (schemas, views, webhooks, automations) mounted into department workspaces.

6. TURN ON LIVE CREDIT METERING, BYOK & SAAS MONETIZATION:
   - Turn on real credit accounting tied to every LLM + tool call (per user, per company, per agent, per day/month), test hard budget stops & automatic Light-model fallback in the running app, and support BYOK (Bring Your Own API Key) alongside SaaS subscription + credit packs.
   - Run `flask check-team` against the real model and share the measured results before asking to merge.
```
