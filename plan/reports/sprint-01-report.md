# Sprint 1 report: Foundation

**Sprint:** 1 of 10 (design week 3), 2026-12-11 to 2026-12-12. Board: [sprints/sprint-01.md](../sprints/sprint-01.md).
**Goal:** a logged-in owner sees a sample company's org chart, on a stack that runs the same way locally, in CI
and in production.
**Checkpoint:** log in; a sample company's org appears. **Met** on Mohit's machine and in CI. The "on the deployed
app" part moved to sprint 8 (decision D15).

## Result in one paragraph

Sixteen of the seventeen board tasks are done or closed: the backend (auth, company workspaces, org, tasks,
events, audit, templates, Celery tick, CLI), the Vue frontend (login, overview, company org chart, employees,
profile drawer), the tests, CI with a production image check, and the run guide. The work was merged into `main`
through PR #1. The deploy moved to sprint 8 (D15), and the 3 owner interviews were held and written up. One item is
still Mohit's: choosing the model provider and putting its key in `.env` before sprint 3 (S1-17).

## What was done

| Area | Done | Evidence |
| --- | --- | --- |
| Infra | Repo skeleton, `.env.example`, `docker-compose.yml`, `infra/init-db.sql` (S1-01) | init script run twice on PostgreSQL 18, second run changed nothing |
| Backend | Config from environment only, one error format (S1-02); Flask-Security-Too in single-page-app mode with CSRF (S1-03); models and first migration (S1-04); company isolation decorator with a test that fails if a route lacks it (S1-05); JSON templates validated by Pydantic and `create_company` (S1-06); API with SpecTree validation and Swagger (S1-07); Celery app, queues and tick (S1-08); `create-user` and `seed-sample` commands (S1-09) | 90 pytest tests on a migrated PostgreSQL database |
| Frontend | Vite, Vue 3, Pinia, Vue Router, PrimeVue 4 (D14), one API client (S1-10); Login, Overview, Company, Employees views and the sample banner (S1-11) | 62 Vitest tests; ESLint clean; production build passes |
| Tests | pytest on real PostgreSQL; Vitest for client, stores, org tree, router guards, two components (S1-12) | All green |
| Delivery | GitHub Actions: backend, frontend, production image built and its web, worker and beat started (S1-13) | CI passed on `a725efc` and `3b17f73` |
| Docs | Root `README.md` with PowerShell and Command Prompt steps and troubleshooting (S1-14) | Every step run on Mohit's machine on 2026-12-12 |
| Research | 3 owner interviews (S1-16), transcribed on Mohit's laptop; public-source research across 43 industries | [research/](../research/) |

**Checked by running it**, not only by tests: on Mohit's machine with his PostgreSQL 18 and the WSL Redis, the
agent ran the database setup, migrations, user and sample creation, Flask, Vite, the worker and beat together.
Health showed database and Redis ok, the worker ran beat's tick, and a scripted browser check of the checkpoint
passed 8 of 8 steps.

## What was not done, and why

| Item | Status | Reason | Next |
| --- | --- | --- | --- |
| S1-15 Deploy to Railway or Render | Moved to sprint 8 (D15) | No hosting account yet; Mohit asked to deploy late | Steps are ready in `infra/deploy.md`; the CI image job keeps the image working |
| S1-17 Model provider and key (D3) | To do, carried into sprint 2 | Mohit's decision | Needed before sprint 3; see the recommendation below |
| `docker compose up` | Not run | No Docker on Mohit's machine (D12) | CI runs the same services |
| Wireframe review with 2 owners | Not done | No owner has seen the design yet | Sprint 8 usability test |

## Problems found and fixed

- **Celery queues could deliver a job twice:** with one shared exchange, Redis bound both queues to the same key.
  Found in the worker's start-up banner and fixed with one exchange per queue.
- **PrimeVue 5 needs a paid licence key:** pinned to the MIT-licensed 4.x (D14).
- Flask-Migrate's generated `env.py` used a deprecated call and silenced the app's loggers; fixed.
- On Mohit's machine: a second Vite started while the agent's was running ("Found another Vite dev process"); now
  in the README's troubleshooting table, with `npm audit` and `EBADENGINE` notes.

All are listed under "Known pitfalls" on the sprint board, so later sprints do not repeat them.

## Retro

**Went well.** Every task ended green before the next started. Running the whole stack on Mohit's real machine
found problems tests could not. Public CI results can be read without credentials, so the agent checks CI itself.

**Slowed us down.** Library versions newer than the agent's training (Flask-Security-Too 5.9, PrimeVue 5's licence,
Vite 8) needed checking against installed source. No Docker locally. The interviews came late, so the research
arrived after the design was frozen; it changes sprint 2 to 4 details, not the design.

**Estimate check.** design-v3 §2 budgets 14 hours for the foundation. The agent did the build; Mohit's time went
to setup, review and interviews. Keep tracking Mohit's hours from sprint 2, since the capacity plan is in his hours.

**Small item for sprint 2:** VS Code reports that `baseUrl` in `frontend/jsconfig.json` is deprecated and will stop
working in TypeScript 7. It does not affect the build; fix it when touching the frontend config.

## Recommendation for S1-17 (model provider, D3)

The design works with any provider that has tool calling and structured outputs (design-v3 §7), and the gateway
makes the choice reversible. If Mohit chooses Anthropic, today's current models are Claude Opus 5.5
(`claude-opus-5-5`, $4 / $20 per million input / output tokens), Claude Sonnet 5.5 (`claude-sonnet-5-5`, $2 / $10)
and Claude Haiku 5.5 (`claude-haiku-5-5`, $0.10 / $0.50). A natural mapping to the design's tiers is Haiku 5.5 for
`fast`, Sonnet 5.5 for `standard` and Opus 5.5 for `reasoning` (company building, employee creation, CEO
consolidation). Model names go in configuration, never in code (AGENTS.md rule 4). The decision stays Mohit's.

## Sprint 2 preview: Data (design week 4)

**Goal (roadmap):** contacts, ledger, inventory pack; Scenario Kit stages 1 to 3 with the candle scenario.
**Checkpoint:** simulated sales; stock and cash reconcile.

The agent writes the full board on sprint 2's first day. The expected tasks, informed by
[research/sprint-briefs/sprint-02.md](../research/sprint-briefs/sprint-02.md):

| Area | Expected work |
| --- | --- |
| Backend: contacts | Customers and suppliers with template-defined fields (regular customer, credit limit, backup supplier) |
| Backend: ledger | Money in, money out and commitments in paise, linked to their source; balances always derived from entries; per-customer balances for part payments and khata |
| Backend: inventory pack | Items with quantity units (kg and grams included), recipe lines, stock movements, supplier price **history**, purchase and sales orders; stock always derived from movements |
| Scenario Kit | Stage 1: the candle archetype file, written from the research cards and interview O3. Stage 2: the candle scenario spec. Stage 3: a day-by-day simulator that calls the real services |
| Frontend | Key numbers on the Overview from real data (cash, days of stock left, orders this week) |
| Tests | Reconciliation after N simulated days; weights add up; isolation for every new route |

**Decisions to settle at sprint 2 planning:**

1. **Money held for customers** (advances, prepaid fees): add it as a ledger category or entry kind now, so the
   sprint 4 rule can use it (proposal from the research; D16 applies).
2. **Lot and expiry fields** in the inventory pack: through `attributes` only, or not yet.
3. **Scenario Kit stage 2 needs a model call** (design-v3 §12), but the model provider is chosen only before
   sprint 3. Either choose the provider early in sprint 2, or write the candle scenario spec as a reviewed
   fixture for now and generate it with the model from sprint 3.

**Mohit's part in sprint 2:** say "start sprint 2"; choose the model provider (S1-17); review and merge
`sprint-02`. D11 to D16 are confirmed (D17).
