# BusinessOS plan: start here

This folder is the source of truth for **what** we are building and **in what order**.
Read it before writing code. If code and plan disagree, the plan wins until the plan is
changed (edit the plan in the same commit as the code).

## Status

- Design v3 with the Flask stack: **approved by Mohit on 2026-12-11.**
- The two design weeks of the roadmap are complete with that approval. Development runs
  as one-week sprints (`roadmap.md`): 10 until the competition, and sprint 11 for later ideas (D86). Owner interviews run alongside sprints 1 and 2.
- **[Sprint 1: Foundation](sprints/sprint-01.md)** is done and merged into `main`. Its report, and the
  design-stage report for weeks 1 and 2, are in [reports/](reports/). **[Sprint 2: Data](sprints/sprint-02.md)** is done and
  merged into `main` ([report](reports/sprint-02-report.md)). **[Sprint 3: Engine](sprints/sprint-03.md)** is done and
  merged into `main` ([report](reports/sprint-03-report.md)). **[Sprint 4: Coordination and control](sprints/sprint-04.md)** is done and
  merged into `main` ([report](reports/sprint-04-report.md)). The model provider is Google Gemini, the small model first while we test (D24, D34). Mohit's machine uses Claude Haiku 5.5 (D55, D56).
  **[Sprint 5: Hiring and supervision](sprints/sprint-05.md)** is done and merged into
  `main` ([report](reports/sprint-05-report.md)). **[Sprint 6: Company Builder and Company View](sprints/sprint-06.md)** is done and merged into
  `main` ([report](reports/sprint-06-report.md)). **[Sprint 7: Generality](sprints/sprint-07.md)** is done and merged into
  `main` ([report](reports/sprint-07-report.md)). **[Sprint 8: Speaking, trust and three owners](sprints/sprint-08.md)** is done and merged into
  `main` ([report](reports/sprint-08-report.md)), and the owner tests came after it: 3.5 of 5 on average ([what they found](research/owner-tests/findings.md)). Next is the [talk](talks/before-sprint-9.md) for sprint 9.
- **Next: [the talk before sprint 9](talks/before-sprint-9.md).** Nothing of sprint 9 is decided before it (D86).
- **Owner research** (265 public owner stories from 43 industries, and 3 live interviews) is in
  [research/](research/). Start with [research/reports/All owner research combined.md](research/reports/All%20owner%20research%20combined.md),
  and read the sprint's brief in [research/sprint-briefs/](research/sprint-briefs/) on each planning day.
- The deploy is on the first day of sprint 10 (decision D77); until then checkpoints run on Mohit's machine.
- How to run the code: the repository's root `README.md`. Deploy steps: `infra/deploy.md`.

## Read in this order

| File | What it holds |
| --- | --- |
| [design-v3.md](design-v3.md) | The approved product and technical design. Sections 1, 4, 6, 8 and 9 matter most for coding. |
| [decisions.md](decisions.md) | Every decision so far, with its reason. Add new ones; never silently change old ones. |
| [roadmap.md](roadmap.md) | Sprints 1 to 11, their goals, checkpoints and cut rules. |
| [conventions.md](conventions.md) | Rules every change must follow (layering, company isolation, money, events, tests). |
| [sprints/](sprints/) | One board per sprint: tasks, acceptance checks, status. |
| [reports/](reports/) | Stage and sprint reports: what was done, what is next. |
| [research/](research/) | Owner research: reports, notes, interview cards, one brief per sprint. Input, not requirements (D16). |

The live design document (with diagrams and wireframes) is
<https://claude.ai/artifact/QcptgYxbghNFaxC2Xs8QZc>. `design-v3.md` is its text export;
diagrams show as `[embedded content: ...]` placeholders.

## The product in five lines

1. An owner describes their business in plain language.
2. BusinessOS generates a virtual company: departments, AI and human employees, an AI CEO,
   workflows, permissions and approvals (Company Builder, Employee Factory).
3. AI employees do real work as tasks, delegate to each other, and ask the owner before
   risky actions (task engine, approvals, audit log).
4. The owner manages a company, not AI technology: three views (Business Overview,
   Company View, Employee Profile).
5. Industry independent: universal core + capability packs (code) + templates (config).

## Architecture in one picture

```
Vue 3 (JS) ──same domain──> Flask API ──> PostgreSQL (source of truth: tasks, events, audit)
                               │  ▲                 ▲
                   enqueue id  │  │ SSE via Redis   │ claim row, write result
                               ▼  │                 │
                     Redis ──> Celery workers ──> Employee runtime ──> Model gateway
                     ▲
                Celery beat (tick every minute: triggers, retries, reconciler)
```

## Target repository layout

```
AGENTS.md            instructions for coding agents (CLAUDE.md points here)
plan/                this folder
backend/             Flask API, models, services, Celery worker, Alembic migrations, tests
  app/               api/ (blueprints), models/, services/, core/ (scope, errors, history), worker/, cli/
  templates_data/    company templates as JSON
  migrations/
  tests/
frontend/            Vue 3 (JavaScript): src/api, src/stores, src/views, src/components, tests/
infra/               local database init script
docker-compose.yml   PostgreSQL 16 and Redis 7 for local development
.env.example
```
