# BusinessOS: Final Product and Technical Design (v3)

Dec 11, 2026 · @Mohit

## Summary: final decisions and what you are approving

This is the design package to approve before coding. It narrows the MVP to an **Essential core of about 142 build hours** organised around your five central capabilities, which fits 12 weeks at 20 hours a week only because Simplified items are explicitly "if time permits" and week 11 is kept as buffer. Everything else from v2 stands: universal core, universal modules, templates, capability packs, task-based execution.

**Final decisions**

| Area | Decision | Why, in one line |
| --- | --- | --- |
| Product identity | Industry-independent platform; candle maker is the first deep demo only | Core never knows the industry; templates and packs do |
| MVP | Essential = the five capabilities end to end for one product business, plus company generation for any business | Proves the central idea with the least code |
| Second industry | Generated for any business (Essential); a service firm actually running a process is Simplified | Generality is shown cheaply first, deepened if time allows |
| Execution | Task rows in PostgreSQL, dispatcher, queue of task ids, stateless workers | Nothing runs, and no AI is called, unless there is work |
| Backend | **Flask 3** + SQLAlchemy 2 + PostgreSQL, Pydantic v2 for every schema | You can maintain and debug every layer; slow work runs in workers, so Flask's synchronous model is enough |
| Queue | **Celery + Redis**; jobs carry only task ids | PostgreSQL stays the source of truth, so a lost Redis message costs nothing: the reconciler re-queues it |
| Authentication | **Flask-Security-Too**: session cookie + CSRF in the browser, auth tokens for scripts and tests | Established, runs in our own database, and works with browser live streams |
| API validation and docs | **SpecTree** on the same Pydantic models: one decorator validates each route and builds the OpenAPI page | One schema language, no hand-written docs |
| Realtime | Server-Sent Events from Flask, fed by Redis pub/sub, replayed from the events table on reconnect | Live Company View without WebSockets |
| Frontend | **Vue 3 in plain JavaScript** + Vite + Pinia + PrimeVue + Vue Flow | Familiar; JSDoc on the API module gives editor hints |
| Models | One live provider; employees ask for `fast`, `standard` or `reasoning`; the most capable tier only for company building, employee creation and CEO consolidation | Provider-independent and cost-aware without extra build time |
| UI | Business Overview, Company View (live, shows how work moves), Employee Profile | Three questions, three views |
| Data | Reusable scenario generator + simulator, strictly separated sample workspaces | No hand-made data per business |
| Research | 20 to 30 minute operational interviews, 3 to 5 in weeks 1 and 2, with fallbacks | Real workflows become templates and test scenarios |

**What approval means:** you agree with the Essential / Simplified / Future boundaries (section 1), the roadmap and cut order (section 14), and the decisions in section 15. After that, week 1 starts with research and design validation, and coding starts in week 3.

## 1. Product requirements and MVP boundaries

The MVP must prove five capabilities working together on real data, for a non-technical owner. Anything that doesn't serve one of them is Simplified or Future.

**Product principle:** the customer manages a company, not AI technology. **Primary user:** a small-business owner with basic smartphone skills. **Secondary user:** a human employee who receives tasks. **Demo user:** competition judges, who must understand the product in under 10 minutes.

### The five central capabilities and their requirements

| # | Capability | Requirements (Essential MVP) | Done when |
| --- | --- | --- | --- |
| C1 | **Business description to company** | Text onboarding chat with a universal checklist; confirmed Business Profile; Company Builder using the Product Maker template or the Generic template; editable proposed org; approve to create | Any of 10 benchmark descriptions produces a valid, sensible company; the candle company is created in under 5 minutes |
| C2 | **Employee creation** | Sentence to Employee Spec; validation against existing tools and policies; probation run in dry-run mode; plain job card; activate | 15 of 20 test sentences produce a valid spec; unsafe requests are refused in plain words |
| C3 | **Real task execution** | Triggers (schedule, event, owner); task engine; stateless workers; runtime with permission-checked tools; model gateway with one provider; universal modules + minimal inventory pack | The Inventory Manager's daily check produces correct numbers from the database, every run |
| C4 | **Employee coordination** | Delegation through tasks; parent resumes when children finish; Restock playbook across Inventory, Procurement, Finance; CEO consolidation | Low stock leads to one consolidated recommendation with no human help |
| C5 | **Owner supervision** | Approval cards with exact action and amount; spending-limit policy; audit log; Business Overview, Company View (structure, live status, delegation), Employee Profile (job card, permissions, tasks, activity) | Owner approves from the home screen and can trace every step afterwards |

### MVP boundaries

| Tier | Items |
| --- | --- |
| **Essential MVP** (must ship) | C1 to C5 above; 4 hand-tuned AI roles (Inventory Manager, Procurement Manager, Finance Manager, AI CEO); universal modules: contacts, money ledger, tasks; inventory pack: items, recipes, stock movements, supplier prices, purchase orders, sales orders; scenario generator v1 + candle scenario; minimal eval suite; "Run now" button for demos; deployed app |
| **Simplified MVP** (if time permits, in this order) | 1. Service-firm template running one process (enquiry to quote); 2. Demo clock (skip to tomorrow); 3. Human employee task view on phone; 4. Workflow lens on Company View; 5. Voice input; 6. Performance section on Employee Profile; 7. Trust levels (suggest only / act within limits); 8. CEO suggests missing roles; 9. Documents module; 10. Second model adapter |
| **Future** (designed for, not built) | More capability packs (orders, case files, projects, campaigns); custom record types; template library and marketplace; autonomous CEO planning; parallel and looping playbooks; per-company model settings and own API keys; real integrations (marketplaces, email, WhatsApp, banking); drag-and-drop org editing; replay of past days; vector document search; billing; multi-language UI; native mobile apps |

### Explicitly out of scope for the MVP

Real money movement, real emails or messages to outside parties, legal or tax advice, accounting compliance (GST filing, double-entry books), payroll, and any action taken outside the platform's own database.

## 2. Capacity check: is 12 weeks at 20 hours realistic?

**Yes for the Essential MVP, with little slack; no for everything in v2.** 12 weeks at 20 hours is 240 hours. After research, design, hardening and competition preparation, about **160 hours** remain for building, and the Essential MVP on the Flask stack needs about **142 hours** including tests and debugging. That leaves about 18 hours for the top Simplified items, and week 11 as true buffer. v2's full scope would have needed roughly 200 build hours.

### Time budget

| Use | Weeks | Hours |
| --- | --- | --- |
| Research and design validation | 1 to 2 | 40 |
| Building (Essential first, then Simplified) | 3 to 10 | 160 |
| Hardening and buffer (evals, bug fixing, usability) | 11 | 20 |
| Competition preparation (freeze, video, pitch, rehearsal) | 12 | 20 |
| **Total** | 12 | **240** |

### Essential MVP estimate (build hours, including tests and debugging, with AI coding agents helping)

| Component | Capability | Hours | Week |
| --- | --- | --- | --- |
| Foundation: repo, CI, deploy of web, worker, beat, PostgreSQL and Redis; Flask-Security-Too login; company workspaces; Vue shell | All | 14 | 3 |
| Data model: org, tasks, events, audit, contacts, ledger + inventory pack | C3 | 18 | 3 to 4 |
| Scenario generator v1 and candle scenario | C3 | 8 | 4 |
| Task engine: triggers, dispatcher, Celery queues, workers, atomic claim, retries, resume | C3, C4 | 17 | 5 |
| Model gateway (1 adapter), runtime, permission gate, about 12 tools, SpecTree schemas | C3 | 19 | 5 to 6 |
| Delegation, approvals and policies, Restock playbook, CEO consolidation | C4, C5 | 14 | 6 |
| Employee Spec, Factory, probation, job card | C2 | 10 | 7 |
| Business Overview and Employee Profile screens | C5 | 13 | 7 |
| Onboarding chat and Company Builder (Product Maker + Generic) | C1 | 13 | 8 |
| Company View: structure, live status over SSE, delegation animation | C5 | 16 | 8 |
| **Essential total** |  | **142** |  |

### What makes it realistic, and what would break it

- **Realistic because** there is one hero flow, one pack, one live provider, no real integrations, and AI coding agents write most boilerplate.
- **Rules that keep it realistic:** no Simplified item starts before the Essential checkpoint at the end of week 8; every week ends with a working deployed build; anything new goes to the Future list.
- **Danger signs:** the hero flow is not working through the API by the end of week 6, or debugging regularly takes more than a third of a week. If either happens, cut from the bottom of the Simplified list immediately rather than borrowing from week 11.
- **Honest risk:** estimates for LLM-driven parts (C1, C2) are the least certain; they could take 30% longer. Week 11 exists to absorb that.

## 3. Industry extensibility

A new industry is added in up to three steps, and none of them touches the universal core: **(1) a template** (configuration only) gives it its departments, roles, processes, vocabulary and key numbers on universal modules; **(2) a capability pack** (code) is added only when the industry needs specialized records or calculations that universal modules can't represent well; **(3) an integration** is added only when work must reach an outside system. Most service businesses get far with step 1 alone.

### What four different industries get at each step

| Industry | Works with universal modules + a template (no new code) | Needs a capability pack (new code) | Not supported yet |
| --- | --- | --- | --- |
| **Law firm** | Client intake and enquiry triage; matters tracked as projects with tasks and deadlines; document drafts (engagement letters); invoices and payment follow-up; client update drafts for approval | Matter files with structured fields (court, opposing party, status); time tracking with hourly billing rates; conflict-of-interest checks | Legal research on case-law databases, court e-filing, trust-account compliance, any legal advice to clients |
| **Software company** | Client enquiries and proposals; projects with tasks and milestones; support requests as tasks; invoicing and overdue follow-up; weekly status reports | Sprint and issue tracking with estimates; time tracking; code repository and deployment integrations | AI employees writing or shipping production code; real customer support desk integration |
| **Marketing agency** | Enquiry to proposal to project; client tasks and deadlines; content ideas and drafts for approval; invoicing; client reporting from entered numbers | Campaigns and content calendar with channels and budgets; performance metrics import | Posting to social platforms, managing ad spend, pulling analytics from ad accounts |
| **Consultancy** | Almost everything: engagements as projects, proposals, meeting notes as documents, deliverable tasks, invoicing, follow-ups | Time tracking and utilisation (shared with law and software) | Calendar and email integration |

Two patterns appear: **packs are shared across industries** (time tracking serves law, software and consultancy), and the universal modules cover the "enquiry, proposal, delivery, invoice, payment" cycle that nearly every service business runs.

### What a template contains

A versioned file, validated against a schema in CI:

- Identity: key, name, version, matching hints (keywords, value-chain shapes).
- Organization: departments and role templates (each referring to the role catalogue).
- Processes: playbook definitions and trigger rules.
- Vocabulary: business words for universal objects ("matter" for project, "client" for contact).
- Overview configuration: which key numbers and alerts appear on the home screen.
- Required packs, default policies (approval limits), and a link to its scenario generator archetype.

### What a capability pack contains

A separate Python package and a Vue feature folder, registered through a **pack contract**:

- Its own tables (prefixed, for example `inv_` or `legal_`), with migrations in its own migration branch.
- Tools with names, input and output schemas, risk levels and dry-run versions.
- Event types it emits and listens to.
- Role templates and playbook steps that need its tools.
- Screens and home-screen widgets.
- Its own tests and scenario archetypes.

The core never imports a pack. Packs only use the core's public service interfaces. A company enables packs through a `company_packs` record.

### Adding industries without breaking existing businesses

1. **Companies are instantiated, not linked.** When a company is created, the template's content is copied into the company's own configuration and the template id and version are recorded. Changing a template later never changes existing companies; they may be offered an upgrade, which the owner reviews like any other proposal.
2. **Specs and playbooks are versioned.** Editing creates a new version; running tasks finish on the version they started with.
3. **Tool contracts only grow.** A tool's inputs can gain optional fields; anything incompatible becomes a new tool version (`get_stock_levels.v2`) and old specs keep the old one until migrated.
4. **Pack migrations are additive** and isolated to the pack's own tables; the core schema doesn't depend on any pack.
5. **Extension fields:** every universal record has an `attributes` field (structured extra data) so a template can add fields like "court name" without a schema change; real custom record types are Future and build on this.
6. **Regression safety:** every template has a scenario pack; CI loads each scenario and runs its scenario tests, so a change that breaks a candle shop or an agency fails before release.
7. **Feature flags per company** let a new pack or template run for sample companies first.

## 4. Universal business data model and extension design

The universal model describes any business with six ideas: **who** (the company and its members), **with whom** (contacts), **what work** (tasks, grouped into projects and processes), **what money** (ledger entries), **what records** (documents), and **what happened** (events and the audit log). Industry detail lives in packs that link to these, never the other way round.

### Conceptual entities

| Area | Entity | Meaning | Universal or pack | Tier |
| --- | --- | --- | --- | --- |
| Company | Company | One business workspace; sample or real; created from a template version | Universal | Essential |
| Company | User, Membership | A login and their role in a company (owner, staff) | Universal | Essential |
| Organization | Department | A group in the org chart, can nest | Universal | Essential |
| Organization | Member | Anyone in the org: AI employee or human; has a manager | Universal | Essential |
| AI workforce | Employee Spec | Versioned configuration of an AI member (section 5) | Universal | Essential |
| AI workforce | Memory note, Knowledge item | Employee notes; company profile and policies | Universal | Essential (simple) |
| Work | Task | Any unit of work for an AI or human member | Universal | Essential |
| Work | Playbook, Playbook run | A defined process and one execution of it | Universal | Essential |
| Work | Trigger | Schedule or event rule that creates tasks | Universal | Essential |
| Work | Project | Optional grouping of tasks (a matter, an engagement, a client job) | Universal | Simplified |
| Control | Approval, Policy | Owner decisions and the rules that require them | Universal | Essential |
| Records | Contact | Customer, supplier, client or partner | Universal | Essential |
| Records | Ledger entry | Money in, money out, commitment; with category and link to its source | Universal | Essential |
| Records | Document | A file or generated text linked to any record | Universal | Simplified |
| Records | Calendar item | A dated deadline or appointment | Universal | Future |
| History | Event | Something that happened (outbox for triggers) | Universal | Essential |
| History | Run, Run step, Audit entry | What employees did, step by step; who changed what | Universal | Essential |
| Inventory pack | Item, Recipe line, Stock movement, Supplier price, Purchase order, Sales order, Production batch | Physical goods and making them | Pack | Essential (batches Simplified) |

### Conventions every table follows

- `id` (UUID), `company_id` on every business row (every query is scoped to one company), `created_at`, `updated_at`.
- `data_origin`: `generated`, `imported`, `entered`, `system` (section 12).
- `attributes` (JSON) for template-defined extra fields; validated by the template's field definitions.
- Money stored as integer minor units (paise) plus a currency code; never floating point.
- Quantities stored as decimals with a unit.
- Derived values are never stored as the truth: stock level = sum of stock movements; cash = sum of ledger entries. Cached totals may exist for speed but are rebuilt from the source.
- Business records are never hard-deleted; they are cancelled or archived, so the audit trail stays complete.

### How packs and templates extend the model

- **Linking down, not up:** a pack row points to universal rows (a purchase order points to a supplier contact and creates a ledger commitment); universal tables never have pack-specific columns.
- **Through events:** a pack emits events (`inv.stock_below_threshold`) that the universal dispatcher understands, so triggers and playbooks work the same for every industry.
- **Through services, not tables:** packs call core services (`ledger.record_commitment(...)`) rather than writing core tables directly, so core rules (audit, events, permissions) are always applied.
- **Through `attributes`:** templates add simple fields without code; **custom record types** (Future) will let an owner or the AI define new record kinds stored in a generic `records` table with a JSON schema per type, which is how unusual industries will be supported without packs.

## 5. AI Employee Specification and lifecycle

An AI employee is a **Member** (its place in the org) plus a **versioned Employee Spec** (its job definition), executed by the one shared runtime. The spec is written by the Employee Factory or copied from a role template, validated by code, tested in a dry run, and only then activated by the owner.

### Specification fields

| Group | Field | Meaning | Validated by |
| --- | --- | --- | --- |
| Identity | `display_name`, `designation`, `department_id`, `reports_to` | How the employee appears in the org | Department and manager exist |
| Purpose | `mission`, `responsibilities[]`, `out_of_scope[]` | What it does and must not do, in plain sentences | Non-empty; shown to owner verbatim |
| Goals | `kpis[]` (name, how measured, target) | Measurable outcomes, computed from data where possible | Each KPI maps to a known metric or is marked "owner-rated" |
| Knowledge | `knowledge[]` | Which company knowledge it reads (profile, policies, recipes) | Items exist |
| Abilities | `tools[]` | Tools it may call, with optional limits (for example "start only the restock process") | Every tool exists in the registry and is enabled for the company |
| Permissions | `permissions` per module: none, read, propose, act | What it may see and change | Never above the owner-set ceiling for that role; money actions at most "propose" by default |
| Work rules | `task_types[]` with execution mode (code, single LLM call, agent loop) and tier | What work it accepts and how each runs | Mode and tier are valid |
| Triggers | `schedules[]`, `event_subscriptions[]` | When it works on its own | Valid cron; known event types |
| Delegation | `may_assign_to[]` | Roles or members it may give tasks to | Targets exist; no cycles beyond depth limit |
| Outputs | `outputs[]` (report types, proposals) | What it produces | Known output types |
| Limits | `max_steps`, `max_runtime`, `daily_budget` | Safety and cost caps | Within platform maximums |
| Trust | `trust_level` (suggest only, act within limits) | How much it can do without approval | Simplified MVP; default "suggest only" |
| Metadata | `role_template`, `version`, `status`, `created_by` | Lineage and lifecycle | System-managed |

The system prompt is never stored as free text written by the owner. The runtime **assembles** it from these fields plus a fixed platform preamble (safety rules, tool-use rules, plain-language style), so every employee follows the same rules and the owner's words can't override them.

### Lifecycle

&#91;embedded content: AI employee lifecycle · 6 states\]

Only **Active** employees receive tasks. **Probation** is a dry run on 3 generated test tasks where write tools are simulated. **Paused** keeps history and skips schedules. **Retired** removes the employee from the org but keeps its history.

**Editing an active employee** creates a new spec version in Draft; it goes through probation while the current version keeps working, and the switch happens only on approval. Tasks already running finish on the version they started with.

**Probation in detail:** the Factory generates three realistic tasks from the spec (for the stock checker: a normal day, a low-stock day, a missing-data day), runs them in dry-run mode against the company's data, and checks: no permission violations, outputs in the expected format, numbers traced to tool results, and stays within step and cost limits. The owner sees a one-line summary per test ("Found 2 low items and asked Procurement for prices: OK").

**Human members** skip the spec and probation: they are added to the org, invited by link, and receive tasks directly. Their permissions come from their membership role.

## 6. Task, event, queue and worker architecture

Every piece of work is a **task row in PostgreSQL**; the queue only carries task ids; stateless workers pick them up, run the employee, and write the outcome back to the task. Waiting (for other employees or for the owner) is a task status, not a running process, so **nothing runs and no AI is called unless there is work.**

&#91;embedded content: Task, event, queue and worker architecture\]

Events and schedules feed the dispatcher, which creates or resumes task rows; ready tasks go to the queue as ids; a worker runs the employee; the run's outcome is written back to the task with an event, which wakes the dispatcher again. An approval waits for the owner without holding anything.

### The parts and how they relate

| Part | What it is | Runs |
| --- | --- | --- |
| **Business events** | Rows written to the `events` table in the same database transaction as the business change (a sale, a stock movement, a task finishing, an approval decided) | Created by normal API requests or workers |
| **Scheduled triggers** | Rows in `triggers` with a cron expression and `next_run_at`; a **scheduler tick** (a Celery beat job every minute) finds due ones and emits `schedule.due` events | Tick: always on, but it is plain SQL, no AI |
| **Dispatcher** | Reads new events, matches trigger rules ("on `inv.stock_below_threshold`, create a Check Stock task for the Inventory Manager"), creates task rows with an idempotency key, marks tasks ready when dependencies are done, resumes waiting parents | Runs as a queue job whenever events arrive; plain code, no AI |
| **Task records** | The source of truth: status, assignee, priority, parent, dependencies, input, result, checkpoint, attempts | Data |
| **Queue** | Celery jobs on Redis that contain only a task id, in an interactive or a background queue; an atomic claim on the task row means one task never runs twice at once | Messages in Redis; losing them loses no work |
| **Stateless workers** | Processes that wait for jobs, load the task, and call the runtime | Always on but idle when the queue is empty |
| **Employee runtime** | Builds the employee's context, executes the task by code, a single model call, or the agent loop, enforces permissions and limits, records the run | Only while a task is executing |
| **Results, delegation, approvals** | The run ends by writing a result, creating child tasks, or creating an approval; each writes an event, which wakes the dispatcher | Data and events |

### Task states

`pending` (created, waiting for dependencies) then `ready` (queued), `running`, and then one of `done`, `waiting_children`, `waiting_approval`, `retry_scheduled`, `needs_help` (escalated), `failed` (dead letter) or `cancelled`.

### How a task resumes after delegation

1. The Inventory Manager's task decides it needs supplier prices and calls `create_task` for the Procurement Manager.
2. The runtime saves a **checkpoint** on the parent task: a short summary of what it has done and why it is waiting, plus the ids of its children. The parent becomes `waiting_children` and the worker is released.
3. The child runs like any other task and finishes with a structured result. Finishing writes a `task.done` event.
4. The dispatcher sees that all children of the parent are done and sets the parent to `ready`; a job is queued.
5. A worker (any worker) loads the parent, its checkpoint and the children's results, and the runtime **starts a fresh run** with that context. It does not need the old model conversation; the checkpoint and results are enough. This is what makes workers stateless.

### How a task resumes after owner approval

1. A tool marked "needs approval" (for example `place_purchase_order`) is called. The runtime does not execute it; it creates an **approval** containing the exact tool name and arguments, a plain summary, and the amount.
2. The task becomes `waiting_approval`; the approval card appears on the Business Overview and the Company View shows "waiting for you".
3. When the owner decides, an `approval.decided` event is written.
4. **If approved:** the dispatcher executes exactly the stored action through code (not by asking the model again), so what happens is precisely what the owner saw. Then the task resumes with the action's result. **If rejected or changed:** the task resumes with the owner's reason, and the employee adapts (for example proposes a smaller order).
5. The approval, its decision and the executed action are all in the audit log. The action uses an idempotency key, so a retry can never place the order twice.

### What runs continuously and what runs only on demand

| Always running | Only when there is work |
| --- | --- |
| PostgreSQL | Employee runtime executions |
| One web service (Flask on Gunicorn), plus Redis | Every model (LLM) call |
| One Celery worker process, idle while the queues are empty | Dispatcher jobs (triggered by events) |
| Celery beat sending the tick every minute (plain SQL) | Tool calls and business-record changes |

**Avoiding idle AI cost:** there is no polling by AI employees. Event rules are specific ("stock crossed the threshold", not "any sale"). Duplicate triggers are merged by idempotency keys (50 sales in a day still create one stock-check task per item per day). Schedules are few and owner-visible. Each employee has a daily budget, and steps that can be plain code never call a model.

## 7. Model Gateway design

The runtime only ever calls `gateway.complete(request)` with a **tier** (`fast`, `standard`, `reasoning`) and a list of needed features; it never names a provider or model. A **routing table** turns the tier into a provider and model. For the MVP there is one live provider and the routing table is a config file; adding providers or per-company settings later means adding adapters and rows, not changing the runtime or any employee.

### The interface (described, not code)

- **Request:** company id, task id, tier, needed features (tools, structured output, images), messages, tool definitions as JSON Schema, optional output schema, limits (maximum output, timeout), and an effort hint.
- **Response:** text, tool calls, structured output, stop reason, and usage (input and output tokens, cost, latency, provider, model).
- **Errors** normalized to a few kinds the runtime understands: `RateLimited` and `Transient` (retry), `InvalidRequest` (don't retry), `Refused` (the model declined; escalate), `Unavailable` (try the fallback route, Future).

### Choosing the tier: not everything needs the most capable model

The tier is set **per task type** in the role template, and the Employee Factory may lower it if probation passes on a cheaper tier.

| Work | Mode | Tier |
| --- | --- | --- |
| Stock arithmetic, materials from recipes, cash after purchase | Code | none |
| Classify an enquiry, extract items from a supplier message | Single call | `fast` |
| Daily stock report, supplier comparison, funds check write-up | Agent loop or single call | `standard` |
| Company Builder, Employee Factory spec drafting, CEO consolidation | Agent loop or single call | `reasoning` |

So the most capable model is used only for the three jobs where quality matters most and volume is lowest. If the first provider is Anthropic, for example, the mapping could be `fast` to Claude Haiku 5.5, `standard` to Claude Sonnet 5.5, and `reasoning` to Claude Opus 5.5; another provider gets an equivalent three-row mapping. Which provider goes first is a decision in section 15.

### Routing table and credentials

| Field | Meaning |
| --- | --- |
| `scope` | `platform` default, or a specific `company_id` override (Future) |
| `tier` | fast, standard, reasoning |
| `provider`, `model`, `params` | What to call and default settings |
| `priority` | Order for fallback routes (Future) |
| `enabled` | Switch a route off without deleting it |

Resolution order: the company's own route if it exists, otherwise the platform route. Credentials live in a separate `provider_credentials` store (MVP: environment variables on the server; Future: per-company keys, encrypted, never returned by the API or shown in logs).

### Adding providers later without redesign

1. Write an adapter implementing the interface for the new provider.
2. Run the **adapter conformance tests**: the same set of checks for every adapter (plain text, tool calling with JSON arguments, structured output, error mapping, usage reporting).
3. Re-run the employee scenario tests with a tier pointed at the new adapter.
4. Add routing rows. Nothing in the runtime, specs or playbooks changes.

Per-company configuration later is just the `company_id` scope on routing rows plus the per-company credentials store, surfaced to owners as a simple "AI quality and cost" setting rather than model names.

### Tier labels

- **Essential:** interface, one adapter, tier routing from config, usage logging per call.
- **Simplified:** second adapter as proof (switching the `fast` tier to another provider).
- **Future:** per-company routes and own keys, automatic fallback between providers, cost-aware routing.

## 8. Backend, authentication, realtime and infrastructure

**Final stack: Flask 3, SQLAlchemy 2, PostgreSQL, Celery with Redis, Flask-Security-Too, Pydantic v2 with SpecTree, and Vue 3 in plain JavaScript.** You can read, run and debug every layer yourself. The core architecture is unchanged. PostgreSQL is the source of truth, every piece of work is a task row, the queue carries only task ids, and workers are stateless.

### Technology stack

| Layer | Choice | Role in BusinessOS |
| --- | --- | --- |
| Web API | Flask 3 with one blueprint per module, served by Gunicorn with threaded (`gthread`) workers | JSON API under `/api/v1`, live streams |
| ORM and migrations | SQLAlchemy 2 with Flask-SQLAlchemy; Alembic through Flask-Migrate | All tables; each capability pack has its own migration branch |
| Database | PostgreSQL 16, managed, daily backups | Business records, tasks, events, approvals, audit log |
| Background jobs | Celery 5 with Redis as broker; Celery beat for the one-minute tick | Dispatcher and employee runs |
| Redis | Managed Redis, no persistence needed | Celery broker and pub/sub for live updates; holds nothing that cannot be rebuilt from PostgreSQL |
| Authentication | Flask-Security-Too | Sign-up, login, logout, password reset, global roles |
| Schemas and validation | Pydantic v2 | Request and response bodies, Employee Spec, playbooks, model structured outputs |
| API docs | SpecTree on the same Pydantic models | Validation decorator per route; OpenAPI page with Swagger UI at `/apidoc/swagger` |
| Realtime | Server-Sent Events from Flask, fed by Redis pub/sub | Company View live status, CEO chat replies |
| Model calls | Provider SDK inside the model gateway adapter, called only from workers | Section 7 |
| Frontend | Vue 3 + JavaScript + Vite + Pinia + PrimeVue + Vue Flow | The three views |
| File storage | S3-compatible storage (Cloudflare R2) through boto3; local disk in development | Documents (Simplified) |
| Email | Any SMTP provider's free tier | Password reset and invitations |
| Quality | Sentry; GitHub Actions running ruff, ESLint, pytest and the scenario tests | Gate for merging |

### Why Flask fits this architecture

The web process only does short work: read records, write records, enqueue tasks, decide approvals. Every model call runs in a Celery worker, never inside a web request, so Flask's one-request-per-thread model is not a bottleneck. The only long-lived web connections are the live streams, and those only wait on Redis (below).

### Authentication with Flask-Security-Too

1. **Browser sessions.** The Vue app logs in through Flask-Security-Too's JSON endpoints and gets an HttpOnly, Secure, SameSite=Lax session cookie. CSRF protection uses an `XSRF-TOKEN` cookie that the API module echoes in a header. Settings follow the library's single-page-app guide: `SECURITY_CSRF_PROTECT_MECHANISMS = ["session", "basic"]`, `SECURITY_REDIRECT_BEHAVIOR = "spa"`, flash messages off.
2. **Same domain.** The Vue build and the API are served from one domain (API under `/api`), so no CORS setup is needed and cookies just work.
3. **Why cookies and not JWT in the browser.** The browser's `EventSource`, used for live streams, sends cookies automatically but cannot set an `Authorization` header. Cookies keep one login mechanism for requests and streams.
4. **Tokens.** Flask-Security-Too auth tokens are used by the scenario simulator, scripts and API tests.
5. **Company roles.** Flask-Security-Too roles stay global (for example `platform_admin`). Company roles (owner, staff) live in `memberships`, because one user can belong to several companies. One decorator, `@company_access(role=...)`, loads the membership, sets `g.company_id`, and refuses anything else.
6. **Isolation.** Every query goes through a company-scoped helper that adds `company_id`; a test fails if any model with a `company_id` column is queried without it.
7. **Not used in the MVP:** two-factor login and social login (Future; the library supports both).

Supabase Auth is dropped. Its main advantage was managed sign-up and email flows; Flask-Security-Too provides the same inside our own database, and you already know it.

### Validation and API documentation

Pydantic v2 is the one schema language, because the Employee Spec, playbooks and model structured outputs need it anyway. SpecTree (version 3) puts those models to work on routes: `@spec.validate(json=CreateTaskIn, resp=Response(HTTP_201=TaskOut))` validates the request, returns a 422 with field errors when it fails, and adds the route to a generated OpenAPI document with Swagger UI, Redoc and Scalar pages. The docs page is enabled only in development and sample workspaces. If SpecTree ever gets in the way, the fallback is a 30-line decorator of our own using the same models, losing only the docs page.

### Background jobs with Celery and Redis

Celery carries jobs; it does not own state. Eight rules keep PostgreSQL as the source of truth:

1. **Jobs carry only a task id.** Results are written to the `tasks` table; no Celery result backend (`task_ignore_result = True`).
2. **Enqueue after commit.** Services register `enqueue(task_id)` on the SQLAlchemy session's after-commit hook, so a job never points at an uncommitted row. A crash between commit and send is caught by the reconciler.
3. **Atomic claim.** A worker starts with `UPDATE tasks SET status='running', lease_until=now()+interval '10 minutes' WHERE id=:id AND status='ready' RETURNING *`. No row back means another worker has it, so it exits. Duplicate deliveries become harmless.
4. **Late acknowledgement.** `task_acks_late = True` and prefetch of 1, so a job from a crashed worker is delivered again; the claim makes that safe.
5. **No long countdowns.** Redis redelivers any job not acknowledged within its visibility timeout (1 hour by default), and Celery's docs warn that ETA or countdown jobs beyond that can run repeatedly. So retries with backoff and future work are stored as `tasks.next_attempt_at` and picked up by the tick, never as Celery ETA jobs. Each run has a hard time limit of 10 minutes; longer work continues from a checkpoint.
6. **Two queues.** `interactive` (CEO chat, executing an approved action) and `background` (everything else). One worker process listens to both at first; split it into two if owner-facing work ever waits behind background work.
7. **One periodic job.** Celery beat sends the tick every minute: due triggers, due retries, expired leases, and the reconciler, which re-queues tasks that have been `ready` for more than 2 minutes.
8. **Monitoring.** Our Operations page reads the `tasks` and `runs` tables; Flower is optional in development.

Because of rules 2, 3 and 7, losing every message in Redis loses no work.

### Live updates with Server-Sent Events

1. After a transaction commits, the service publishes a small message (event id, type, task id, member id) to the Redis channel `company:<id>`. The full event is already in the `events` table.
2. `GET /api/v1/stream` checks the session and membership, then returns a `text/event-stream` response from a generator wrapped in `stream_with_context`. The generator subscribes to the channel and waits up to 15 seconds for each message; when none arrives it sends a keep-alive comment.
3. On reconnect the browser sends `Last-Event-ID`. The endpoint first replays newer rows from the `events` table, then follows Redis, so nothing is missed even though Redis pub/sub keeps no history.
4. CEO chat replies run in the `interactive` worker, which publishes text chunks to `chat:<conversation id>`; the same kind of endpoint relays them. The final reply is saved in PostgreSQL.
5. Gunicorn runs threaded workers, for example 2 processes with 50 threads. Each open stream holds one thread that mostly sleeps. Responses set `Cache-Control: no-cache` and `X-Accel-Buffering: no`, and a stream closes after 30 minutes and reconnects by itself.
6. This supports about 100 open streams per web instance, far more than the MVP needs. Beyond that, the stream endpoint moves to its own process with gevent workers, with no code change (Future).

### Honest trade-offs of Flask and JavaScript

| Area | Disadvantage | Mitigation | What remains |
| --- | --- | --- | --- |
| Live streams | Each open stream holds a server thread; Flask's docs say async views still tie up one worker per request | Threaded Gunicorn, keep-alives, 30-minute stream limit, replay from `events` | Fine for hundreds of viewers, not thousands without a separate gevent stream process |
| Waiting on models | Web requests cannot efficiently wait on many slow model calls at once | Model calls only in Celery workers; replies stream back through Redis | One extra hop before the CEO chat's first words (an estimate of well under a second, to be measured) |
| Validation | Not built into Flask; a route without the decorator is unvalidated | SpecTree on every route; a test fails if a write route lacks a request model | Small |
| API docs | Depend on a third-party library rather than the framework | SpecTree generates them from the models in use, so they cannot drift | If SpecTree breaks, the fallback has no docs page |
| Celery + Redis | One more service; visibility-timeout and ETA traps; no built-in lock against double runs | Atomic claim, no ETA jobs, reconciler, Redis treated as disposable | Two places to look while debugging, though PostgreSQL always has the true state |
| JavaScript | No compile-time check between API and frontend; a renamed field fails only at runtime | One API module per resource with JSDoc types, Vue prop types, ESLint, Vitest on the stores, API tests on the backend | More bugs found by clicking; about 3 extra hours budgeted |
| Same-domain cookies | Frontend and API cannot sit on unrelated domains without extra CORS and cookie work | Serve both from one domain | Slightly less hosting freedom |
| No Supabase | We run backups, file storage and email ourselves | Managed PostgreSQL with backups, R2, SMTP free tier | About 2 extra setup hours |

### Deployment

| Service | Command | Notes |
| --- | --- | --- |
| Web | `gunicorn -k gthread` running Flask | Serves the API, the live streams and the built Vue files on one domain |
| Worker | `celery worker -Q interactive,background` | Concurrency 4; split later if needed |
| Beat | `celery beat` | Exactly one instance |
| PostgreSQL | Managed, daily backups | Source of truth |
| Redis | Managed, persistence off | Broker and pub/sub only |
| Storage | Cloudflare R2 | Documents |

All of it runs as one project on Railway or Render. Locally, Docker Compose starts PostgreSQL and Redis, while Flask and Celery run directly on your machine so you can use the debugger.

### Effect on effort

The Essential MVP goes from 134 to about **142 build hours**. Section 2 holds the full breakdown.

| Component | Change | Hours |
| --- | --- | --- |
| Foundation | Flask-Security-Too in single-page-app mode, memberships decorator, Redis, beat and same-domain deploy | +2 |
| Task engine | Procrastinate learning removed; after-commit enqueue, atomic claim, two queues added | +1 |
| Gateway and runtime | SpecTree schemas and one error format | +1 |
| Overview and Profile screens | Hand-written API module with JSDoc instead of a generated client | +1 |
| Onboarding and Builder | Chat replies relayed from the worker through Redis | +1 |
| Company View | Flask SSE endpoint with replay from `events` | +2 |
| **Total** |  | **+8** |

The estimate does not count the time your familiarity saves when debugging, which is real but hard to size. The remaining Simplified time shrinks from about 26 to 18 hours (section 2).

## 9. Database schema and API architecture

About 30 tables in four groups (core, work engine, universal modules, inventory pack), all scoped by `company_id`, plus a REST API of about 12 resource groups and one live event stream. This is the schema at design level: names, key columns and relationships; exact types and indexes are finalized in week 2.

### Tables

Common columns on every table (not repeated below): `id`, `company_id`, `created_at`, `updated_at`, `data_origin`, `attributes`.

| Group | Table | Key columns | Notes |
| --- | --- | --- | --- |
| Core | `companies` | name, template\_key, template\_version, is\_sample, timezone, currency, settings | Root of every workspace |
| Core | `memberships` | user\_id, role (owner, staff) | Users and global roles are Flask-Security-Too's users and roles tables |
| Core | `company_packs` | pack\_key, version, enabled | Which packs a company uses |
| Org | `departments` | name, parent\_id, sort\_order | Nesting allowed |
| Org | `members` | kind (ai, human), display\_name, title, department\_id, reports\_to\_id, user\_id, current\_spec\_id, status | One row per person or AI employee |
| AI workforce | `employee_specs` | member\_id, version, spec (JSON), status, created\_by, probation\_report | Versioned; status follows section 5 |
| AI workforce | `memory_notes` | member\_id, content, source\_task\_id | Private notes per employee |
| AI workforce | `knowledge_items` | kind (profile, policy, guide), title, content | Shared company knowledge |
| Work | `tasks` | type, title, assignee\_id, created\_by\_kind, created\_by\_id, parent\_id, playbook\_run\_id, project\_id, status, priority, due\_at, input, result, checkpoint, idempotency\_key (unique), attempts, spec\_version | The source of truth for all work |
| Work | `task_dependencies` | task\_id, depends\_on\_id | Cycles rejected |
| Work | `playbooks` | key, version, definition (JSON), enabled | Copied from template at company creation |
| Work | `playbook_runs` | playbook\_id, status, context | One process execution |
| Work | `triggers` | kind (schedule, event), cron, next\_run\_at, event\_type, filter, action (create\_task, start\_playbook), target, enabled | Owner-visible as "when this happens" rules |
| Work | `events` | type, payload, occurred\_at, dispatched\_at | Outbox, written in the same transaction as the change |
| Work | `runs` | task\_id, member\_id, attempt, status, started\_at, finished\_at, tokens\_in, tokens\_out, cost, error | One execution attempt |
| Work | `run_steps` | run\_id, seq, kind (model, tool, code), name, input, output, tokens, cost, latency\_ms | Basis for the activity timeline |
| Control | `approvals` | task\_id, requested\_by\_id, action (tool + arguments), summary, amount, status, decided\_by, decided\_at, reason, expires\_at | Exact action stored |
| Control | `policies` | applies\_to (all, role, member), tool\_key or risk\_level, rule (allow, approve, deny), limit\_amount | Spending limits live here |
| Control | `audit_log` | actor\_kind, actor\_id, action, target\_type, target\_id, details | Append-only |
| Models | `model_routes` | scope, tier, provider, model, params, priority, enabled | Section 7 |
| Universal | `contacts` | kind (customer, supplier, client, partner), name, email, phone, notes |  |
| Universal | `ledger_entries` | date, kind (income, expense, commitment), amount\_minor, currency, category, contact\_id, source\_type, source\_id, status | Cash = sum of entries |
| Universal | `projects` | name, contact\_id, status, due\_at | Simplified; groups tasks |
| Universal | `documents` | title, kind, storage\_path, linked\_type, linked\_id | Simplified |
| Inventory pack | `inv_items` | kind (product, material), name, unit, reorder\_days, sale\_price\_minor |  |
| Inventory pack | `inv_recipe_lines` | product\_id, material\_id, quantity | Bill of materials |
| Inventory pack | `inv_stock_movements` | item\_id, quantity (signed), reason (sale, purchase, production, adjustment), source\_type, source\_id | Stock = sum of movements |
| Inventory pack | `inv_supplier_prices` | supplier\_id, item\_id, price\_minor, lead\_days, min\_quantity |  |
| Inventory pack | `inv_purchase_orders` and `inv_purchase_order_lines` | supplier\_id, status, expected\_at, total\_minor; item\_id, quantity, price\_minor | Creates a ledger commitment |
| Inventory pack | `inv_sales_orders` and `inv_sales_order_lines` | customer\_id, channel, status, total\_minor; item\_id, quantity, price\_minor | Creates income and stock movements |

### API architecture

- **Style:** REST with JSON under `/api/v1`, one Flask blueprint per module, SpecTree and Pydantic models on every route, a generated OpenAPI page, and one hand-written JavaScript API module per resource for Vue.
- **Auth:** Flask-Security-Too session cookie plus CSRF token (auth tokens for scripts and tests); one decorator resolves user, company and membership role; every query is filtered by that company. Owner-only endpoints (approvals, policies, hiring) check the role.
- **Layering:** routers call **service functions**; services enforce rules, write the audit log and emit events in the same transaction. Packs and workers use the same services, never raw table writes.
- **Errors:** one error format with a machine code and a plain-language message the UI can show directly.
- **Lists:** cursor pagination and simple filters.

| Resource group | Main endpoints | Used by |
| --- | --- | --- |
| Onboarding | `POST /onboarding/sessions`, `POST /onboarding/sessions/{id}/messages`, `POST /onboarding/sessions/{id}/blueprint`, `POST /blueprints/{id}/approve` | Onboarding chat (C1) |
| Organization | `GET /org/graph` (nodes, edges, live status), CRUD on `/departments` and `/members` | Company View |
| Employees | `POST /employees/drafts` (from a sentence), `POST /employees/{id}/probation`, `POST /employees/{id}/activate`, `/pause`, `/resume`, `/retire`, `GET /employees/{id}` (job card) | Hiring, Employee Profile (C2) |
| Tasks | `GET /tasks` (filters), `GET /tasks/{id}` (with runs and steps), `POST /tasks` (owner request), `POST /tasks/{id}/cancel`, `POST /tasks/{id}/complete` (humans) | Profile, human task view |
| Approvals | `GET /approvals?status=pending`, `POST /approvals/{id}/decide` | Business Overview (C5) |
| Policies and triggers | CRUD on `/policies` and `/triggers` | Employee Profile "rules" |
| Overview | `GET /overview` (brief, key numbers, alerts, team today) | Business Overview |
| CEO | `POST /ceo/messages` (reply streamed over Server-Sent Events) | Ask-or-tell box |
| Records | `/contacts`, `/ledger`, `/projects`, `/documents` | Module screens, tools |
| Inventory pack | `/inventory/items`, `/inventory/recipes`, `/inventory/movements`, `/inventory/purchase-orders`, `/inventory/sales-orders` | Module screens, tools |
| Live stream | `GET /stream` (Server-Sent Events, replayed from the events table on reconnect: `task.updated`, `task.delegated`, `approval.created`, `member.status`, `run.step`) | Company View, Overview, Profile |
| Sample workspaces only | `POST /dev/scenarios/load`, `POST /dev/simulate/{event}`, `POST /dev/clock/advance`, `POST /dev/run-now/{trigger_id}` | Demo and testing; refused in real workspaces |
| Operations (developer) | `GET /ops/tasks?status=failed`, `POST /ops/tasks/{id}/retry`, `GET /ops/runs/{id}` | Debugging |

## 10. User journeys

Five journeys cover the Essential MVP; each one ends on one of the three views, which is why those views are central.

### J1. Create my company (C1)

1. Owner signs up and is asked, "Tell me about your business."
2. The interview asks 6 to 10 follow-up questions in plain language (what you sell, how orders arrive, what you buy, who helps you, what goes wrong).
3. A one-paragraph summary appears: "You make handmade candles, sell on Amazon and Instagram..." Owner corrects anything wrong.
4. A proposed company appears as an org chart with a one-line reason per department, plus anything not yet supported ("I can't connect to Amazon yet; I'll track orders you enter or import").
5. Owner removes or renames parts by tapping or saying so, then taps **Create my company**.
6. Owner lands on the **Company View** with a short guided tour, then imports a product and material list (CSV) or loads sample data.

### J2. Hire an employee (C2)

1. From the Company View, owner taps **Hire** and says, "I need someone who checks my stock every morning and tells me what to buy."
2. A job card appears: name, role, team, manager, what it will do, what it can see, what it can do alone, what needs approval, when it works.
3. The probation results show underneath: three practice days, each with a one-line result.
4. Owner adjusts anything by saying it ("also check finished candles, not just materials") and taps **Start work**.
5. The new employee appears in the org chart, status Idle until 8 AM.

### J3. Approve a purchase (C3, C4, C5)

1. Stock falls below the threshold; on the Company View the Inventory Manager shows "Working", then an arrow to Procurement: "asked for supplier prices".
2. Procurement and Finance work in turn; the CEO combines their work.
3. The owner's phone shows a notification; the **Business Overview** shows the approval card with item, quantity, supplier, cost, arrival date and cash left, plus "Why?".
4. Owner taps **Approve** (or **Change**: "only buy half").
5. The purchase order is created, cash is committed, and the card moves to "Done today".

### J4. Inspect an employee (C5)

1. Owner taps any card on the Company View; the **Employee Profile** opens.
2. Owner sees the job card, current task, recent activity in sentences, and what it can and cannot do.
3. Owner changes a rule ("you can order up to ₹2,000 without asking me"), confirms the summary, and the policy is saved.

### J5. Start the day (C5)

1. Owner opens the app; the **Business Overview** shows the CEO's morning brief, decisions waiting, key numbers and alerts.
2. Owner asks, "Why is wax so expensive this month?" and gets an answer with the numbers behind it.

Human employees (Simplified) get a sixth journey: open the link, see "your tasks today", tap **Done**, add a note.

## 11. Wireframes and key interactions

The three views answer three questions: **Business Overview**, "what needs me and how is the business?"; **Company View**, "who is doing what, and how does work move between them?"; **Employee Profile**, "what exactly is this employee, and can I trust it?". The wireframes below are low-fidelity layouts with example data, to agree on structure before visual design.

### Business Overview

&#91;embedded content: Wireframe 1 · Business Overview (laptop layout)\]

- **Approval cards** show the exact action, amount, supplier and timing, and the effect on cash. **Why?** expands to the chain of work ("Inventory found 4 days of stock left, Procurement compared 3 suppliers, Finance confirmed cash"). **Change** opens a one-line instruction box.
- **Key numbers** come from the template, so a service firm sees open jobs and unpaid invoices instead of stock.
- **Team today** is a short feed in sentences; tapping a line opens that employee's profile at that activity.
- **Ask or tell** is always at the bottom, with a microphone (voice is Simplified).
- On a phone, the order is: decisions, brief, alerts, numbers, team today.

### Company View

&#91;embedded content: Wireframe 2 · Company View, Live work lens\]

This is not a static org chart: it has three **lenses** over the same canvas.

- **Structure lens:** departments as grouped areas, AI and human employees as cards, reporting lines, the owner and CEO at the top. Used for hiring and reorganizing.
- **Live work lens** (default): each card shows a status chip (Working, Waiting for you, Waiting on a colleague, Blocked, Idle, Paused) and its current task in a few words. When a task is delegated, an **animated arrow** travels from one card to the other with a label ("asked for supplier prices"), and dependency lines stay visible while a colleague is waiting, so the owner sees who depends on whom. The right panel lists **active processes** with their current step.
- **Process lens** (Simplified): pick a process such as Restock, and the chart dims everyone not involved; the involved employees are numbered in order with the hand-offs drawn between them, so the owner can see how the process flows through the company.
- **Interactions:** tap a card to open the profile drawer; tap an arrow to see the task passed along; tap a process to follow it; **Hire** and **Add department** buttons; collapse a department to keep large companies readable.
- **Legend** is always visible: AI badge versus person badge, and what each status colour means, with words.

### Employee Profile

&#91;embedded content: Wireframe 3 · Employee Profile drawer\]

- Opens as a drawer over the Company View so the owner never loses their place.
- **"What I can do"** is the trust centre: three columns in plain words. Tapping **Change rules** opens a short conversation ("let her order up to ₹2,000 without asking"), then shows the resulting rule to confirm.
- **Activity** shows each work session as sentences, with "Show details" revealing the raw steps for developers and judges.
- **Performance** (Simplified): tasks done, on-time rate, owner thumbs-up rate, KPI values, and cost this month in rupees.
- **Controls:** Pause, Change rules, Talk to (opens a chat with this employee), and for AI employees, Promote trust level (Simplified).

## 12. Scenario generation and validation system

One small internal tool, the **Scenario Kit**, generates sample businesses of any industry from a short description, simulates months of consistent operations through the real service layer, and runs scenario tests against them. Data is never made by hand per business; a new industry needs only a new **archetype** file.

### The four stages

| Stage | Input | Output | How |
| --- | --- | --- | --- |
| 1. Archetype | Industry research and interviews | An archetype file: offering type (product, service, both), typical value chain, demand pattern, supply pattern, payment terms, team size range, common problems, parameter ranges | Written once per industry, reviewed against interviews |
| 2. Scenario spec | Archetype + a one-line seed ("handmade candles, 2 people, Amazon and Instagram") + random seed | A **ground-truth company**: profile, description text an owner might say, products or services, recipes, suppliers with prices and lead times, customers, staff, recurring processes, and an **expectations checklist** (functions that must exist, things that must not) | LLM with a strict output schema, then schema and sanity validation |
| 3. Simulation | Scenario spec + number of days | Months of operations: orders, stock movements, purchases, payments, enquiries | Python simulator steps day by day: draws demand from the archetype's distribution (with weekly and seasonal patterns), and calls the **same service functions** the app uses (`sales.create_order`, `inventory.receive`), so every total reconciles and every event is emitted |
| 4. Scenario tests | A loaded scenario + test files | Pass or fail per assertion | Test files say "on day 34, inject event X; expect task Y for role Z; expect an approval below amount W; expect no permission violations" |

Using the real service layer in stage 3 is the key choice: generated records can never be inconsistent, and the simulator doubles as a load test of the services.

### Avoiding a circular test

The Company Builder must not be tested on data it produced. Stage 2 produces the **ground truth** and the **description text** separately; the Builder sees only the description and is scored against the ground-truth checklist.

### Generalization benchmark

- **20 scenario specs** across at least 8 archetypes (product maker, retail, food, law, software, agency, consultancy, personal services), including a few unusual businesses.
- For each: the Builder's company is checked automatically (valid schema, only existing tools, every role has a manager, required functions present, forbidden ones absent) and scored by a model-based judge for sensible structure and plain language; you review a sample by hand weekly.
- The score is tracked in CI over time; a drop blocks prompt or template changes.

### Keeping sample data separate from real data

1. Sample data exists only in workspaces with `is_sample = true`; the Scenario Kit refuses to load into any other workspace, and the `/dev` endpoints return an error in real workspaces.
2. Every row carries `data_origin = generated`.
3. Sample workspaces show a permanent banner ("Sample company with made-up data"), and generated documents carry a SAMPLE watermark.
4. Generated names are clearly fictional; emails use the reserved `example.com` domain.
5. Real workspaces start empty or from the owner's own import; there is no "copy sample data into my company" action.
6. Employees see `is_sample` in their context, so a brief never presents sample figures as the owner's results.

### Validating generated structures with real owners

- At the end of each interview (section 13), the owner describes their business in their own words; the Builder generates a company live; the owner marks each department and role **keep, change or remove**, names anything **missing**, and rates realism from 1 to 5.
- Their description, the generated company and their verdict are saved as a new benchmark case, so the benchmark grows with real data.
- **Targets** before the competition: average realism of at least 4 out of 5, and no missing essential function in at least 80% of real-owner cases.
- Findings change archetypes, templates and role definitions, not individual companies.

## 13. Research: the 20 to 30 minute interview

One person can run this alone: one recent real episode, walked through in detail, is worth more than a list of opinions. Aim for **3 to 5 conversations in weeks 1 and 2** (at least 2 product businesses and 2 service businesses), then 1 a week during the build. Never pitch BusinessOS before the last five minutes.

### The conversation

| Minutes | Part | What to do |
| --- | --- | --- |
| 0 to 2 | Set-up | "I'm studying how small businesses run day to day. No sales pitch. Can I take notes?" |
| 2 to 7 | Context | What they sell, to whom, team size, how long in business, which apps or notebooks they use |
| 7 to 20 | One real episode | Pick the most recent time something needed coordinating (a big order, running out, a late payment) and walk through it step by step |
| 20 to 25 | Data and control | Where things are recorded, what they'd delegate, what they'd never delegate |
| 25 to 30 | Show and score | They describe the business in one breath; show the generated company; keep, change, remove, missing; realism 1 to 5 (section 12) |

### The essential questions

1. "Tell me about the last time you almost ran out of something, or a job or order went wrong. What happened first? Then what?" (keep asking "then what?")
2. "Who did each step? How did they know it was their turn?"
3. "Where did the information come from: your head, a notebook, Excel, WhatsApp, an app?"
4. "What do you do every day, every week, every month without fail?"
5. "If an assistant joined tomorrow, what would you hand over first? What would you never let them do without asking?"
6. "How much could they spend without asking you?"
7. "How would you check they did a good job?"

Avoid "Would you use...?" and "Do you like...?"; people are polite and the answers mean little.

### Turning findings into requirements, templates and tests

Within 24 hours of each conversation, fill one **workflow card** per episode:

| Card field | Becomes |
| --- | --- |
| Trigger (what started it) | A trigger rule in the template |
| Steps, who did each, hand-offs | A playbook definition and role responsibilities |
| Data used at each step | Required tools and module fields |
| Decision points and limits ("I approve anything over ₹5,000") | Policies and default approval limits |
| What went wrong | A **scenario test** ("inject this event; expect this outcome") |
| Recurring activities | Schedules in role templates |
| Exact words they used | The template's vocabulary file |
| Realism verdict on the generated company | A benchmark case (section 12) |

After every 3 interviews, update the assumption table (confirmed, unclear, wrong) and record any requirement change in the decision log.

### If interviews can't be arranged quickly

1. **Don't block the build.** Weeks 3 to 5 (foundation, data model, engine) don't depend on interview details.
2. **Talk to one accountant or tax consultant** who serves many small businesses: one conversation covers patterns across dozens of businesses.
3. **Use your nearest network:** family businesses, friends' shops, your institute's incubator startups, local sellers on Instagram or marketplaces.
4. **Do asynchronous interviews:** send the 7 questions as a WhatsApp voice-note questionnaire; owners often answer in their own time.
5. **Use public operational sources:** job descriptions for roles like inventory controller or paralegal, standard process guides (purchase-to-pay, quote-to-cash), "day in the life" videos, small-business forums.
6. **Mark unvalidated assumptions** in templates and the assumption table, and revisit them when interviews happen. AI role-play can help draft questions, but never counts as validation.

## 14. Roadmap: milestones and cut priorities

Essential MVP is complete by the end of week 8; weeks 9 and 10 add Simplified items in priority order; week 11 is buffer and hardening; week 12 is competition preparation only. Each week ends with a checkpoint on the deployed app.

&#91;embedded content: Roadmap · phases and checkpoints\]

| Week | Focus | Deliverables | Tier | Checkpoint |
| --- | --- | --- | --- | --- |
| 1 | Research and design validation | 3 interviews and workflow cards; wireframes reviewed with 2 owners; candle and service-firm archetypes | Design | Assumption table updated |
| 2 | Design freeze | Remaining interviews; final schema with types and indexes; final Employee Spec, template and pack formats; decision log; **your approval** | Design | **Plan approved; coding may start** |
| 3 | Foundation | Repo, CI, deploy of web, worker, beat, PostgreSQL and Redis; Flask-Security-Too login and company workspaces; org, tasks, events, audit tables; Vue shell with the three empty views | Essential | Log in; a sample company's org appears |
| 4 | Data | Contacts, ledger, inventory pack; Scenario Kit stages 1 to 3 with the candle scenario | Essential | Simulated sales; stock and cash reconcile |
| 5 | Engine | Scheduler tick, dispatcher, queue, workers, retries, reconciler; model gateway with one adapter; runtime and tools; Inventory Manager | Essential | Inventory Manager's report is correct; a job delivered twice runs once |
| 6 | Coordination and control | Delegation and resume; approvals and policies; Procurement and Finance; Restock playbook; CEO consolidation | Essential | **Hero flow works through the API** |
| 7 | Hiring and supervision | Employee Factory with probation; Business Overview; Employee Profile | Essential | Hire by sentence; approve from home screen |
| 8 | Company | Onboarding and Company Builder (Product Maker + Generic); Company View with live status over Server-Sent Events and delegation | Essential | **Essential MVP complete: the five capabilities end to end** |
| 9 | Generality | Service-firm process running; demo clock; human task view; benchmark at 20 cases | Simplified 1 to 3 | A second, different business runs a process |
| 10 | Polish | Process lens; voice; performance; trust levels; usability test with 3 owners | Simplified 4 to 7 | Full demo works once |
| 11 | Buffer and hardening | Fix usability findings; 30+ scenario tests; prompt-injection tests; cost caps; plain-language error states | Buffer | Full demo passes 5 runs in a row |
| 12 | Competition | Feature freeze on day 2; reset script; backup video; pitch; rehearsals | Prep | **Competition-ready** |

### Cut priorities

**Cut first (in this order) if behind:** second model adapter; CEO suggesting missing roles; documents module; trust levels; performance section; voice; process lens; human task view; demo clock (use Run now instead); service-firm process (keep its generated company).

**Never cut:** the five capabilities end to end, approvals and audit, Company View with live status and delegation, the Employee Factory, the generated company for a non-product business.

**Trigger to cut:** at the end of week 6, if the hero flow doesn't run through the API, drop Simplified items 7 to 10 immediately; at the end of week 8, if Essential isn't complete, week 9 continues Essential work and only Simplified items 1 and 2 remain possible.

## 15. Decisions needed for approval

Six decisions are needed from you; each has a recommendation, so a simple "agree" settles it.

| # | Decision | Recommendation | Alternative |
| --- | --- | --- | --- |
| D1 | MVP boundaries (section 1) and cut order (section 14) | Approve as written | Move specific items between tiers |
| D2 | Second business for the Simplified process | Marketing agency: runs entirely on universal modules and has no legal-advice risk | Law firm: closer to your examples, but convincing only with a case-file pack (Future) |
| D3 | First live model provider | Choose the one you have credits or access for; the design doesn't depend on it | Any provider with tool calling and structured outputs |
| D4 | Backend, queue and frontend language | Flask + SQLAlchemy + Celery + Redis, Pydantic with SpecTree, Vue in JavaScript (your choice; section 8) | FastAPI + Procrastinate + TypeScript |
| D5 | Hosting and auth | Flask-Security-Too; web, worker, beat, PostgreSQL and Redis as one Railway or Render project on one domain; R2 for files | Neon PostgreSQL and Upstash Redis, with the app on Render |
| D6 | First market wording | Indian small businesses: rupees, Indian examples, Hindi voice later | Global English-first |

**Still open, not blocking approval:** your weekly hours and whether teammates join; which 3 to 5 owners you can reach in week 1; what the judges score most (technical depth, business case or live demo).

## Sources

- [Flask documentation: Using async and await](https://flask.palletsprojects.com/async-await)
- [Flask documentation: Streaming contents](https://flask.palletsprojects.com/patterns/streaming/)
- [Flask-Security-Too: Working with single-page applications](https://flask-security-too.readthedocs.io/en/stable/spa.html) (version 5.9.4)
- [Celery documentation: Using Redis](https://docs.celeryq.dev/en/main/getting-started/backends-and-brokers/redis.html) (visibility timeout caveats)
- [SpecTree on PyPI](https://pypi.org/project/spectree) (version 3.0.0, Flask and Pydantic)
- Earlier versions: [v1 plan](https://claude.ai/artifact/9UZZQdUGTe68ANoub6ap8V) and [v2 revised proposal](https://claude.ai/artifact/DYyJsdoT6QqHJ4q71pqdYb)
