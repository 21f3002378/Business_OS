# Sprint 3: Engine

**Status:** done on 2026-12-13, waiting for Mohit's review ([report](../reports/sprint-03-report.md)). Mohit agreed to the six recommendations on 2026-12-13 (D25 to D33).
**Length:** one week, about 30 hours of build time. design-v3 §2 gives the task engine 17 hours and the gateway, runtime
and tools 19 hours over weeks 5 and 6; resuming after delegation and the tools that change things are sprint 4's part.
**Branch:** `sprint-03`, from `main` after `sprint-02` was merged.
**Goal:** tick, dispatcher, Celery queues, workers, atomic claim, retries and reconciler; model gateway with one
adapter; agent runtime and tools; Inventory Manager.
**Checkpoint (design-v3 §14):** the Inventory Manager's report is correct, and a job delivered twice runs once.

Before starting, read `plan/README.md`, `plan/conventions.md`, design-v3 sections 5, 6, 7, 9 and 12, and
`plan/research/sprint-briefs/sprint-03.md` (input, not requirements: D16).

## What Mohit will see at the end

- **Overview, "Team today":** real work by real employees, for example "Isha checked the stock: 6 materials to
  reorder". Opening it shows the report and, under "Show details", every step: which tools ran, which model answered,
  how long it took and what it would have cost.
- **The report** has two tables and a few sentences: what to reorder (left, days left, already on order) and how many
  of each product can still be made, naming the one material that stops it.
- **A "Check stock now" button** on the Inventory Manager. The same check also runs by itself on its schedule and when
  a material drops to its reorder level.
- If Google is down or a limit is reached, the task says so in plain words, tries again later, and asks for help after
  three attempts.

## Decisions (agreed)

Agreed on 2026-12-13. Questions 1 to 6 are D25 to D30, the smaller choices D31 and D32, and Claude and LM Studio D33.

### Question 1. Which Gemini model for each tier?

**Recommendation.** All three tiers work without a Pro model and without billing.

| Tier | Used for | Model | If it is busy | Price per 1M tokens, in / out, once paid |
| --- | --- | --- | --- | --- |
| `fast` | Classify, extract (first used in sprint 4) | `gemini-3.5-flash-lite` | Retry later | $0.30 / $2.50 |
| `standard` | Stock report and most employee work | `gemini-4-hydrogen`, low thinking | `gemini-3.8-flash`, then `gemini-3.5-flash-lite` | $1.50 / $7.50 |
| `reasoning` | Employee Factory, Company Builder, CEO (sprints 4 to 6) | `gemini-4-hydrogen`, high thinking | `gemini-3.8-flash` | $1.50 / $7.50 |

Why Hydrogen, which was not on our list before:

- It came out on 2026-11-12, is marked stable, and is free on the free tier. Google's guide to choosing a model
  recommends it for agent work and says it makes up facts less than a fifth as often as 3.8 Flash.
- 3.8 Flash is half price only until 2026-12-31; from 2027-01-01 it costs the same as Hydrogen.
- The models above it (Neon at $3 / $15, Carbon at $4 / $20, and 3.1 Pro) need billing. Pro's 429 is therefore not a
  fault in the key.

**Why each tier needs a substitute.** Measured on 2026-12-13 with this key and made-up data:

| Model | Calls that succeeded | Time per call | Note |
| --- | --- | --- | --- |
| `gemini-3.5-flash-lite` | 11 of 11 | about 1 s | Once asked for the same tool again instead of answering |
| `gemini-3.8-flash` | 14 of 18 | 3 to 49 s | The other 4 were "503, high demand". Once asked for the same tool again |
| `gemini-4-hydrogen` | 7 of 14 | 2 to 11 s | The other 7 were "503, high demand" |

A small sample from one session, but it shows that free capacity comes and goes. design-v3 §7 puts automatic fallback
between *providers* in Future; this is only a second model at the same provider, and costs about an hour.

Model names, thinking levels and prices go in `backend/models_data/routes.json`, never in code.

### Question 2. What limit on calls and spending while we develop?

**Recommendation: ₹0 of real spending in this sprint** (billing stays off), and our own limits from the first day, so
they are tested before money is involved. Cost is calculated at the paid price even while it is free.

| Limit | Value | When it is reached |
| --- | --- | --- |
| One task | 8 model calls, 5 minutes | Stops and asks for help |
| One employee, per day | $0.25 | Its tasks wait until the next day |
| Whole app, per day | 100 calls or $0.50 | The same |
| Whole app, per month | $5 | The same, until Mohit raises it |

A stock report should cost about $0.03 at paid prices (an estimate: 3 calls; to be measured in S3-19). All limits are
settings in `.env`. Google does not publish the free tier's limits per model; they are shown only to the key's owner
at <https://aistudio.google.com/rate-limit>.

**When Mohit needs to turn on billing:** not for sprint 3 or 4. It is needed at the first of these:

1. **Before any real company's data goes to the model** (Question 3). At the latest before sprint 8, when three owners
   try the app.
2. **If Hydrogen is not good enough for the Employee Factory or the Company Builder.** Sprint 5 compares it with Neon
   on the same test sentences; that comparison itself needs billing.
3. **If free limits or "high demand" errors delay more than about one task in five** during a week. Sprint 7's 20-case
   benchmark is the likeliest moment.

It is prepaid: at least $5, not refundable, and unused credit expires after 12 months. Keep auto-reload off and set a
monthly spend cap of $5 on the project. Google marks that cap as experimental and it can overshoot by some minutes,
which is why our own limits stay.

### Question 3. Only made-up sample companies while the key is on the free tier?

**Recommendation: yes, and the code enforces it.** Google's terms say that on the free tier it uses what we send to
improve its products, that people may read it, and "Do not submit sensitive, confidential, or personal information".
On the paid tier it does not use prompts to improve its products.

- The gateway refuses a company that is not a sample, whatever calls it. Each provider has its own rule; Gemini's
  setting `GEMINI_DATA_POLICY` starts as `sample_only`, and changing it to `all` is a deliberate step after billing is on.
- Prompts leave out company names, contact names, emails and phone numbers also for samples, because people can type
  real ones there. The Inventory Manager does not need them.
- Requests are sent with `store=false`, which switches off the API's own conversation storage (1 day on the free tier).
  The terms above still apply to what we send.

### Question 4. Which schedules first?

**Recommendation: one schedule switched on, and the engine able to do the other shapes.**

| Trigger | In this sprint |
| --- | --- |
| **Weekly:** Monday 8:00 in the company's time zone, stock report | On for product makers. The candle owner in card H2 does exactly this |
| **Event:** a material drops to its reorder level | On. At most one such check per company per day, however many sales there are |
| **Fixed day of the month** (GST on the 11th and 20th, cards CA1 and CA2) | Built and tested, but no template uses it yet: the Finance Manager who would do the work arrives in sprint 4 |
| **Daily** | Built and tested; one line of configuration if you prefer it to Monday |

Alerts some days before a deadline, and "this has waited too long", need dated records we do not have yet. Proposed for
sprint 4 or 7. If the laptop was off at 8:00, the check runs once when the app is back, not once per missed week.

### Question 5. Should only the owner see the Money page?

**Recommendation: yes, now.** It is about one hour, and safer before the first invitation than after it. Staff no
longer see the Money page, its API, or key numbers that are amounts of money. Orders keep their prices, because people
who buy and sell need them. A switch to allow more comes with invitations; nobody can be invited yet.

### Question 6. The scenario generator: sprint 5 or 6?

**Recommendation: sprint 5**, at the end of it, in about 5 hours.

- Sprint 6's Company Builder must give a sensible company for 10 test descriptions (design-v3 §1, C1). The generator
  writes those, so it has to come first.
- Sprint 6 is already the fullest (about 29 hours in design-v3 §2, against 23 in sprint 5).
- Only stage 2 is needed: the description and the list of what must exist. No simulated history.
- If sprint 5 runs late, it becomes the first task of sprint 6, before the Builder.

### Added by Mohit: Claude and LM Studio as well

**Changed at the review (D34):** Claude moves to sprint 9, and the small model comes first in every tier while we test.

Mohit has $25 of Claude credit and LM Studio on his laptop. The gateway of this sprint is built for several providers:
each route names its provider, and each provider has its own key setting and its own data rule.

| Provider | When | Why then |
| --- | --- | --- |
| **Claude** | Sprint 9 (D34; first planned as the first task of sprint 4), about 3 hours | The CEO's consolidation is the first job for the `reasoning` tier. If it works well, Gemini billing may never be needed |
| **LM Studio** (runs on the laptop) | Sprint 5 (about 2 hours) | Free, and data never leaves the laptop, so it may also serve real companies. LM Studio offers a Claude-compatible address, so the Claude adapter may serve both; the conformance checks decide |

- **Limits matter more with Claude**, because that is real money. At the list prices in the sprint 1 report, one stock
  report would cost about $0.002 with Haiku 5.5, $0.04 with Sonnet 5.5 and $0.08 with Opus 5.5 (estimates).
- **To check before sprint 9:** whether the $25 is API credit in the Claude Console. Credit in the Claude app does not
  pay for API calls from our code.
- **The laptop has 8 GB of memory and no separate graphics card**, so only small models fit. Expect slow answers and
  weaker tool use; the number check of this sprint protects the report either way.

### Smaller choices

| Choice | Reason |
| --- | --- |
| The adapter uses Google's **Interactions API** with `store=false`, not `generateContent` | Google calls `generateContent` legacy since June 2026. With `store=false` we send the whole conversation each time, so PostgreSQL stays the only place with state. Tested: tool call and structured answer both work |
| **Code calculates every number; the model explains.** The tables come straight from the calculation. The model writes the sentences and the order of urgency, and code checks every number and item name in them | design-v3 §7: stock arithmetic is code. A wrong number is then caught, not shown |
| The table `employee_specs` arrives now, not in sprint 5. The Inventory Manager's specification is a JSON file copied into the company at creation | The runtime must read its tools and limits from somewhere, and a task must finish on the version it started with. Sprint 5 adds drafts, probation and editing |
| `model_routes` stays a file; `task_dependencies` and `memory_notes` wait | design-v3 §7 allows a file for the MVP; delegation is sprint 4 |
| **Existing companies do not change** (design-v3 §3): `product_maker` becomes version 3, and new companies get the working Inventory Manager | A fresh candle sample takes one command. It also has history up to today |
| The app asks for news every few seconds while a task runs | Live updates over SSE are sprint 6 |

## Order of work

Each part ends green, then is committed and pushed, and CI is checked before the next part starts.

1. Decisions: S3-01.
2. Engine: S3-02 to S3-07.
3. Model gateway: S3-08 to S3-11.
4. Runtime, tools and Inventory Manager: S3-12 to S3-16.
5. API and frontend: S3-17, S3-18, S3-20 to S3-22.
6. Real model, delivery and checkpoint: S3-19, S3-23 to S3-25.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible;
`ruff check`, `ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board
status changes in the same commit.

**If time runs short, cut in this order:** "Show details" (part of S3-21), then the Money page rule (S3-18, moved to
sprint 4), then the e-way bill generality check (part of S3-05). Atomic claim, retries, the limits, the sample-only rule
and the number check are never cut.

## Board

Work top to bottom. Mark Status as To do, In progress, Done or Blocked, in the same commit as the work.

| ID | Area | Task | Acceptance check | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| S3-01 | Plan | Record the agreed answers in `decisions.md`; update the status in `plan/README.md` | Decisions numbered from D25; no open question left on this board | Agent, after Mohit agrees | Done (D25 to D33) |
| S3-02 | Backend | **Tables:** `employee_specs`, `triggers`, `runs`, `run_steps`, with one migration reviewed by hand | Migration goes down and up cleanly; the rules tests (company scope, no deletes) cover the new tables | Agent | Done |
| S3-03 | Backend | **Enqueue after commit:** a service asks for a job; it is sent only once the outermost transaction has committed, and carries only the task id | A rolled-back change sends nothing; with Redis down the change is still saved, and the reconciler sends the job later (tests) | Agent | Done |
| S3-04 | Backend | **Atomic claim and lease:** a worker takes a `ready` task in one statement, for 10 minutes. The result is accepted only from the attempt that holds the claim | **The same job delivered twice, also at the same moment from two workers, gives one run and one result.** A worker that comes back after its lease expired cannot overwrite the newer result (tests) | Agent | Done |
| S3-05 | Backend | **Triggers and dispatcher:** weekly, monthly, daily and event rules; the tick finds what is due, the dispatcher creates the task with an idempotency key and marks the event handled | Monday 8:00 in India fires at 02:30 UTC; the 11th and the 20th both fire; two ticks at once create one task; after three weeks switched off, one task; 50 events in a day create one task; an e-way bill rule (test 36) creates its task without any inventory pack (tests) | Agent | Done |
| S3-06 | Backend | **Retries:** temporary failures wait 1, 5 and 15 minutes in `next_attempt_at`, never as a Celery countdown. After the third retry fails too: `needs_help`, with a plain reason. Errors that cannot improve go there at once | Each kind of failure takes the right path; no Celery call uses `eta` or `countdown` (tests) | Agent | Done |
| S3-07 | Backend | **Reconciler**, in the tick: re-queues tasks `ready` for more than 2 minutes, due retries and expired leases. Replaces sprint 1's stub | After emptying Redis with tasks waiting, all of them finish (test, and by hand in S3-24) | Agent | Done |
| S3-08 | Backend | **Model gateway:** `complete(request)` with a tier, never a model name; routes, thinking levels and dated prices from `models_data/routes.json`; normalised errors; the next route when one is unavailable | No model name in Python code (test); a request for `standard` uses the second route when the first is busy; 3.8 Flash's price changes on 2027-01-01 (tests) | Agent | Done |
| S3-09 | Backend | **Gemini adapter** (Interactions API, `store=false`) and a **fake adapter** for tests, behind the same conformance checks: text, tool call, structured answer, errors, usage. Each call is one plain HTTP request, so every call is counted | Conformance passes for the fake, and for Gemini against recorded made-up answers; tests and CI cannot reach Gemini: no key is read in the testing environment, and a test proves it | Agent | Done |
| S3-10 | Backend | **Limits** of Question 2, checked before every call and counted in the database | The call after the limit is not made; the task waits and says why; two workers at once cannot pass the limit together (tests) | Agent | Done |
| S3-11 | Backend | **Data rule** of Question 3 and **key safety** | A company that is not a sample is refused before anything is sent; company and contact names never appear in a request; the key never appears in logs, errors, `run_steps` or API answers (tests) | Agent | Done |
| S3-12 | Backend | **Employee specification:** the fields of design-v3 §5 that the runtime uses, as a strict schema; `roles_data/inventory_manager.json`; copied into a new company and recorded as version 1 | An unknown tool, event or schedule in a file is refused at load; a task remembers its version (tests) | Agent | Done |
| S3-13 | Backend | **Runtime:** builds the prompt from the specification and a fixed preamble; runs the tool loop; records each step; stops at the limits; runs the first attempt and any later one from the start | A model that never stops calling tools is stopped at 8 calls and asks for help; a run can be read step by step afterwards; no model call happens in a web request (tests) | Agent | Done |
| S3-14 | Backend | **Tool registry and permission gate:** tools are typed functions that call services. An employee gets only the tools in its specification | A tool outside the specification is refused and recorded, also when the model asks for it by name; bad arguments give the model a plain error, not a crash; a tool never sees another company's data (tests) | Agent | Done |
| S3-15 | Backend | **Inventory calculations and tools** in the pack: materials to reorder (with what is already on order), buildable quantity per product with its blocking material, use and days left, open purchase orders. The pack emits `inv.stock_below_threshold` when a movement crosses the level | Test 1: use 20 a week, reorder level 3 weeks, stock falls to 58: flagged, while a slow mover at low stock is not. Test 13: the one missing part is named. Two materials tied: both named. An item already low emits nothing new (tests) | Agent | Done |
| S3-16 | Backend | **Inventory Manager:** the report, with the number check of "Smaller choices". One correction is asked for; if it is still wrong, the tables are shown with a plain summary written by code, marked as such | A fake model that changes one number, invents an item or leaves a low material out is caught each time. The report matches the **simulator's own separate count** for three seeds (tests) | Agent | Done |
| S3-17 | Backend | **API:** `GET /tasks`, `GET /tasks/<id>` with runs and steps, `POST /tasks` to ask an employee for a check, `POST /tasks/<id>/retry`; an employee's specification for the profile | Isolation test for each route; asking twice while a check is open returns the same task; only the owner may ask or retry (tests) | Agent | Done |
| S3-18 | Backend, frontend | **Money for the owner only** (Question 5) | A staff member gets 403 from the ledger routes, no amounts in the key numbers, and no Money link; the owner sees no change (tests) | Agent | Done |
| S3-19 | Backend | **Check of the real model**, apart from the tests: `flask --app wsgi check-models` (one tiny made-up call per route) and `check-inventory-report --runs 5`, which compares each report with the calculated answer and prints calls, tokens, time and cost | 5 of 5 reports correct on the candle sample with Gemini. The result goes into the sprint report. CI never runs it | Agent | Done |
| S3-20 | Frontend | **Team today** and **Needs you** on the Overview, with real tasks in sentences; loading, error and empty states | Matches the API; updates by itself while a task runs and stops asking afterwards (tests) | Agent | Done |
| S3-21 | Frontend | **Task drawer:** the report's tables and sentences, the state in plain words, "Try again" when help is needed, and "Show details" with the steps | Works on a laptop and a phone; a failed, waiting and finished task each read well (tests) | Agent | Done |
| S3-22 | Frontend | **Employee Profile:** what the employee does and may use, when it works, its recent tasks, and "Check stock now". Employees without a specification say they cannot work yet | The button shows the running task and cannot start two (tests) | Agent | Done |
| S3-23 | Infra | CI's image job runs a stock report for the candle sample through the real worker with the fake adapter, and delivers one job twice; `.env.example` and the README get the new settings and commands, for cmd and PowerShell | CI fails if the second delivery runs, or if the role, route or template files are missing from the image; no Gemini key exists in CI | Agent | Done |
| S3-24 | Review | Run PostgreSQL, Redis, Flask, Vite, worker and beat on Mohit's machine with the real model; check the report in the browser against the calculated answer; kill the worker during a task; empty our Redis queues | The report equals the calculation; the killed task finishes once; nothing is lost | Agent | Done |
| S3-25 | Review | `plan/reports/sprint-03-report.md`: done, not done, measured cost and reliability, sprint 4 preview | CI green on the last commit | Agent, then Mohit | Done |

## The correct answer today

Calculated on 2026-12-13 from the records of "Kumudini Candle Studio (sample)" (180 days, seed 1), without any AI. S3-24
uses a fresh sample, so its numbers will differ; they are calculated the same way.

| To reorder | Left | Lasts | Reorder at | | Can still be made | Pieces | Stopped by |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Cotton wick | 326 pcs | 7 days | 14 days | | Tealights, pack of 6 | 54 | Cotton wick |
| Soy wax | 37.93 kg | 11 days | 14 days | | Hand-painted candle | 66 | Candle colour |
| Gift box | 221 pcs | 11 days | 16 days | | Sandalwood jar candle | 99 | Sandalwood fragrance |
| Printed label | 221 pcs | 11 days | 16 days | | Rose jar candle | 122 | Glass jar |
| Glass jar | 122 pcs | 12 days | 16 days | | | | |
| Candle colour | 366 g | 14 days | 14 days | | | | |

Rose fragrance (19 days, reorder at 18) and sandalwood fragrance (37 days) are fine. Nothing is on order. Each "can
still be made" counts that product alone: products share wax and boxes, so the numbers cannot be added up, and the
report says so.

## Data model

Every table has the common columns. `tasks`, `events` and `audit_log` exist since sprint 1.

| Table | Key columns | Different from design-v3 §9 |
| --- | --- | --- |
| `employee_specs` | member_id, version, spec, status, created_by | `probation_report` waits for sprint 5 |
| `triggers` | key, kind (schedule, event), cron, next_run_at, event_type, filter, action, target, enabled | `key` is new: the stable name from the template. The only action is `create_task` until playbooks arrive |
| `runs` | task_id, member_id, attempt, status, started_at, finished_at, tokens_in, tokens_out, cost, error | `cost` in millionths of a US dollar, as a whole number: providers charge in dollars, and one call costs less than a paisa |
| `run_steps` | run_id, seq, kind (model, tool, code), name, input, output, tokens, cost, latency_ms | Model steps also keep the provider, the model and the tier |

## Risks watched

- **A check that cannot fail.** Comparing the report with the code that made it proves nothing. S3-16 compares with the
  simulator's own count, which never reads the database, and breaks reports on purpose.
- **Free limit, found in S3-19:** 20 requests a day each for Hydrogen and 3.8 Flash, so about 20 stock reports a day
  before Flash-Lite takes over. Sprint 4 planning decides which model does the daily work.
- **Free capacity.** Hydrogen refused half of the test calls on planning day. Substitute models, retries and S3-19's measurements
  tell us whether to turn on billing.
- **Windows.** The worker runs with `-P solo`, which handles one job at a time and ignores Celery's time limit. The
  runtime keeps its own 5-minute limit; CI covers two workers at once on Linux.
- **New API.** The Interactions API is newer than the agent's training. It is used in one file only and checked against
  Google's pages. That file sends the request itself instead of using Google's `google-genai` library: the library
  repeats failed calls on its own, and those would escape our limits.
- **Model retirement.** Models now last months. Changing one is an edit in `routes.json` followed by S3-19.

## Out of scope for this sprint

Delegation and resuming after it, approvals, policies, Procurement, Finance, the Restock playbook and the CEO (sprint 4);
any tool that changes business records; probation and editing of employees (sprint 5); live updates over SSE (sprint 6);
the demo clock (sprint 7); the LM Studio and Claude adapters (sprints 5 and 9, D34); messages to anyone outside.

## Sources

Read on 2026-12-13: Google's pages on [choosing a model](https://aistudio.google.com/docs/choosing-a-model),
[prices](https://aistudio.google.com/docs/pricing), [limits](https://aistudio.google.com/docs/rate-limits),
[billing](https://aistudio.google.com/docs/billing), [terms](https://aistudio.google.com/docs/terms),
[deprecations](https://aistudio.google.com/docs/deprecations) and the
[Interactions API](https://aistudio.google.com/docs/interactions-overview).
