# BusinessOS plan: start here

This folder is the source of truth for **what** we are building and **in what order**.
Read it before writing code. If code and plan disagree, the plan wins until the plan is
changed (edit the plan in the same commit as the code).

## Status

- Design v3 with the Flask stack: **approved by Mohit on 2026-12-11.**
- **Sprints 1 to 8 are done and merged into `main`.** Each has a board and a report, see the first table of the [roadmap](roadmap.md). The app turns a
  description into a company with AI employees who prepare restocks, quotes, bills, reminders and reports, and who ask before anything important.
- **Two owners tested it** on 2026-12-14 and gave 3 and 4 of 5, so 3.5 on average; the bar was 4
  ([what they found](research/owner-tests/findings.md)).
- **The target is the competition, ready by the end of February 2027** (D89, D93). Mohit agreed on 2026-12-14 to the [roadmap](roadmap.md): 13 sprints, 9 to 21, in
  four groups (D92).
- **Group 1 (sprints 9 to 13) is built and in `main`** ([review](reports/group-1-review.md)): the office, talking to Aditi, writing down, real people,
  the control room and credits.
- **Group 2 (sprints 14 and 15) is built** on the branches `sprint-14` and `sprint-15` ([review](reports/group-2-review.md), [14](reports/sprint-14-report.md),
  [15](reports/sprint-15-report.md)), not in `main`. The part of sprint 15 that needs the server waits for
  Mohit's yes to the [price of the server](server-prices.md) (on hold, D118). Mohit's wishes from his review (D110 to D117) are placed in sprints 14 to 19; employees as real agents
  wait for his decision ([proposal](proposals/real-agents.md)). How: [start-a-sprint.md](start-a-sprint.md).
- **Group 3 (sprints 16 to 21) is planned in detail** on the branch `plan-group-3` (D129): only the CEO is a must and the owner chooses the team, never a wall
  without the AI's yes, the job card the owner can change (16); stronger AI and skills (17); a software team (18); the company chat (19); Hindi screens and payments
  in parts (20); ready to show (21). Waiting for Mohit's answers. Built one sprint after the other with commits on the laptop, pushed and merged at the end (D130).
  The server, the owners and the competition are parked for the group after it.
- **The AI behind it:** Claude Haiku 5.5 on Mohit's machine (D55, D56), Google Gemini's small model as the free choice for samples (D24, D34).
- **Owner research** (265 public owner stories from 43 industries, and 3 live interviews) is in
  [research/](research/). Start with [research/reports/All owner research combined.md](research/reports/All%20owner%20research%20combined.md),
  and read the sprint's brief in [research/sprint-briefs/](research/sprint-briefs/) on each planning day.
- The app is not on the internet yet. It goes online in sprint 15, in the middle of January (D92); until then checkpoints run on Mohit's machine.
- How to run the code: the repository's root `README.md`. Deploy steps: `infra/deploy.md`.

## Read in this order

| File | What it holds |
| --- | --- |
| [design-v3.md](design-v3.md) | The approved product and technical design. Sections 1, 4, 6, 8 and 9 matter most for coding. |
| [decisions.md](decisions.md) | Every decision so far, with its reason. Add new ones; never silently change old ones. |
| [roadmap.md](roadmap.md) | All sprints until the competition: goals, checkpoints, dates, what goes first if time gets short. |
| [start-a-sprint.md](start-a-sprint.md) | How a group of sprints is planned, built and reviewed, the prompt for a new chat, and the rules that always count. |
| [backlog.md](backlog.md) | Every open wish of the owners and of Mohit, and the sprint it went to. |
| [conventions.md](conventions.md) | Rules every change must follow (layering, company isolation, money, events, tests). |
| [sprints/](sprints/) | One board per sprint: tasks, acceptance checks, status. Sprints 14 to 21 are planned in detail. |
| [drafts/](drafts/office/README.md) | Drafts to click before something is built. Not part of the app. |
| [reports/](reports/) | Stage and sprint reports: what was done, what is next. |
| [research/](research/) | Owner research: reports, notes, interview cards, one brief per sprint. Input, not requirements (D16). [other-apps.md](research/other-apps.md): questions at the start, showing AI workers, credits. |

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
