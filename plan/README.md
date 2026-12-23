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
- **Group 3 (sprints 16 to 21) is built** on the branches `sprint-16` to `sprint-21` ([review](reports/group-3-review.md)): your team and the job card (16), stronger AI and skills (17),
  a software team (18), the company chat (19), Hindi screens and payments in parts (20), ready to show with `flask demo-fresh`, the control room with all companies and the models (21).
  Pushed and merged into `main` at the end (D130). The server, the real owners, payments that need a key, the video and the pitch are left for the next group (D132, [prompt](archive/prompt-group-4.md)).
- **Group 4 (sprints 22 to 28) is planned** on 2026-12-16 from an outside review and the agent's own test ([plan](group-4-plan.md), boards
  [22](sprints/sprint-22.md) to [28](sprints/sprint-28.md), [build prompt](archive/prompt-group-4-build.md)): the seven bugs first, then the Use page and budgets, Hindi on every
  page , then the catalog and the CEO's team card, a desk for each employee, and with Mohit's yes tools you ask for and files Aditi
  may read (stop 2). **Built on 2026-12-16** on local branches, not pushed; `self-feedback-1` is merged into the local `main`, not pushed.
- **Stop 2 review (2026-12-17):** not ready to merge. One repair sprint first, [sprint 29](sprints/sprint-29.md) ([what is true in the review](proposals/outside-review-2.md),
  [build prompt](archive/prompt-sprint-29-build.md)); then the push and the merge, the demo with the owners, and the next group. Sprint 29 and the repairs of review 3 are in `main`.
- **Group 5 (sprints 30 to 36) is agreed** on 2026-12-17 ("yes to all", D161 to D175) from Mohit's own try as a video editing company ([plan](group-5-plan.md)):
  Aditi knows the company; agents are made from a few tested abilities plus settings as data and a 20-case exam ([post recipe](post-recipe.md)); then
  Reception, Studio lead, Delivery manager, Support (sprints 30 to 33, then stop A), a file preparer for video, the Researcher and HR, and the catalog panel.
  **Sprints 30, 31, 32 and 33 are built** (17 to 21 Dec, branches `sprint-30` to `sprint-33`, [report 30](reports/sprint-30-report.md), [report 31](reports/sprint-31-report.md): the Receptionist is below the bar, kept for a person); [report 32](reports/sprint-32-report.md): the Studio lead's hand-in check is below the bar; [report 33](reports/sprint-33-report.md): the Delivery manager and the Support agent pass the bar. **Stop A is reached: [what to try](reports/stop-a-try.md); nothing is pushed.**
- **Group 5 is merged into `main`** on 2026-12-21 (merge commit `4c00786`), after Mohit's yes at stop A.
- **Group 6 (sprints 34 to 47) is planned** on 2026-12-21 ([plan](group-6-plan.md), boards [34](sprints/sprint-34.md) to [40](sprints/sprint-40.md) in full and
  [41](sprints/sprint-41.md) (built, [report](reports/sprint-41-report.md)) and [42](sprints/sprint-42.md) (built, [report](reports/sprint-42-report.md); the measuring of chapters and notes is open) and [44](sprints/sprint-44.md) (built, [report](reports/sprint-44-report.md)) and [45](sprints/sprint-45.md) (built, [report](reports/sprint-45-report.md)) and [46](sprints/sprint-46.md) (built, [report](reports/sprint-46-report.md)) and [43](sprints/sprint-43.md) (built, [report](reports/sprint-43-report.md); measuring of Naina open; stop D passed, D255) and [47](sprints/sprint-47.md) (built, [report](reports/sprint-47-report.md); stop E waits for Mohit), [build prompt](prompt-group-6-build.md), [research](research/video-agents-and-data.md), D176 to D201).
  **Sprint 34 is built** (2026-12-21, branch `sprint-34`, [report](reports/sprint-34-report.md), [cleaning](reports/cleanup-audit.md)): the Studio lead and the Receptionist pass the bar now, `demo-fresh --template studio`, the Order form and Wrong results pages, 13 unused functions removed. Nothing is pushed.
  **Sprint 38 is built** (2026-12-22, branch `sprint-38`, [report](reports/sprint-38-report.md)): forms that branch, the video order form, the video kinds, the Video editor post with its doubts, one message of doubts to the client through Support, and code that picks the talking-head workflow. The Receptionist stayed below the bar on the video cases. Nothing is pushed.
  **Sprints 39 and 40 are built** (2026-12-22, branches `sprint-39`, `sprint-40`, reports [39](reports/sprint-39-report.md), [40](reports/sprint-40-report.md)): the AI editor for talking-head videos (parts, plan, edit list, render, checks, timeline), the client review (client view, change list, round 2, the client's OK, delivery notes, pasted comments) and three office-panel drafts in `plan/drafts/`. Measuring of the new kinds of work waits for the daily call limit. Stop C is next; nothing is pushed.
  **Sprint 35 is built** (2026-12-21, branch `sprint-35`, [report](reports/sprint-35-report.md), [the map](../docs/structure.md)): `backend/catalog/`, `app/engine/`, services in five areas, tests and frontend components in the same folders as the code; 2619 tests before and after. Nothing is pushed.
  **Sprint 36 is built** (2026-12-21, branch `sprint-36`, [report](reports/sprint-36-report.md), [guide](../docs/workflows.md)): workflows have four kinds of step (post, machine, wait, other workflow), conditions, internal orders and a registry for packs; 2662 backend tests pass. Nothing is pushed.
  **Sprint 37 is built** (2026-12-21, branch `sprint-37`, [report](reports/sprint-37-report.md), [machines](../docs/media-machines.md)): files go up in parts, a media worker does the machine jobs (probe, proxy, audio, words, pauses, phrases, pictures, shots) and the Machines page shows what each computer can do. Nothing is pushed.
  It runs in this order:
  - first clean out and organise: `backend/catalog/`, `app/engine/` and `docs/structure.md`;
  - then workflows v2;
  - then the video team, one kind at a time: the media desk, the brief, the AI editor for talking-head videos, the client review (stop C), shorts, podcasts, the voice copy and story videos (stop D);
  - then the analyst's toolbox, management that sets up teams, the social media team, and your own agent (stop E).

  The demo date moved four months: quality before speed (D177).
- **State of 2026-12-23: group 6 is built.** Sprints 34 to 43 are in `main` (merged at stop D, D255). Sprints 44 to 47 are built on the local
  branches `sprint-44` to `sprint-47` ([44](reports/sprint-44-report.md): Tara and the Numbers page; [45](reports/sprint-45-report.md): teams,
  Aditi's weekly look, HR, the Researcher, the catalog panel; [46](reports/sprint-46-report.md): the social media team and the Posts page;
  [47](reports/sprint-47-report.md): your own post with your own examples, your own versions of workflows and lists, Go back). The whole group
  is checked (3687 backend tests, 1181 frontend tests, 20 pages at two widths). The live checkpoints of sprints 44 to 47 and Nikhil's last exam
  run wait for the new AI day (24 Dec, after 05:30 IST). **Stop E waits for Mohit:** the [try list](reports/stop-e-try.md), the
  [group report](reports/group-6-report.md) (measuring cost about $0.67 of $1 before sprint 47's checkpoints), then his yes to the push and the
  merge. Nothing of 44 to 47 is pushed.
- **The AI behind it:** Claude Haiku 5.5 on Mohit's machine (D55, D56), Google Gemini's small model as the free choice for samples (D24, D34).
- **Owner research** (265 public owner stories from 43 industries, and 3 live interviews) is in
  [research/](research/). Start with [research/reports/All owner research combined.md](research/reports/All%20owner%20research%20combined.md),
  and read the sprint's brief in [research/sprint-briefs/](research/sprint-briefs/) on each planning day.
- The app is not on the internet yet. It goes online in sprint 15, in the middle of January (D92); until then checkpoints run on Mohit's machine.
- How to run the code: the repository's root `README.md`. Deploy steps: `infra/deploy.md`.

## Read in this order

| File | What it holds |
| --- | --- |
| [vision.md](vision.md) | What Mohit wants from the app, in his own points, with where each stands. Read it first when a group is planned. |
| [design-v3.md](design-v3.md) | The approved product and technical design. Sections 1, 4, 6, 8 and 9 matter most for coding. |
| [decisions.md](decisions.md) | Every decision so far, with its reason. Add new ones; never silently change old ones. |
| [roadmap.md](roadmap.md) | All sprints until the competition: goals, checkpoints, dates, what goes first if time gets short. |
| [start-a-sprint.md](start-a-sprint.md) | How a group of sprints is planned, built and reviewed, the prompt for a new chat, and the rules that always count. |
| [backlog.md](backlog.md) | Every open wish of the owners and of Mohit, and the sprint it went to. |
| [conventions.md](conventions.md) | Rules every change must follow (layering, company isolation, money, events, tests). |
| [sprints/](sprints/) | One board per sprint: tasks, acceptance checks, status. Sprints 14 to 21 are planned in detail. |
| [archive/drafts/](archive/drafts/office/README.md) | Drafts to click before something is built. Not part of the app. |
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
