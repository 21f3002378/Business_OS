# Roadmap: 10 development sprints, and one for later

Sprint N = roadmap week N+2 in design-v3 §14. Each sprint ends with a checkpoint that
must work on the deployed app. Simplified items start only after the sprint 6 checkpoint.
Decision D77 moves the deploy to the first day of sprint 10, so checkpoints until then run on
Mohit's machine. Sprint 10 also checks Docker locally first, once Mohit has installed it. Each sprint's research brief is in `research/sprint-briefs/`.

| Sprint | Design week | Focus | Checkpoint | Tier |
| --- | --- | --- | --- | --- |
| 1 | 3 | Foundation: repo, CI, deploy; login; company workspaces; org, tasks, events, audit tables; Vue shell with three empty views | Log in; a sample company's org appears | Essential |
| 2 | 4 | Data: contacts, ledger, inventory pack; Scenario Kit stages 1 to 3 with the candle scenario | Simulated sales; stock and cash reconcile | Essential |
| 3 | 5 | Engine: tick, dispatcher, Celery queues, workers, atomic claim, retries, reconciler; model gateway (1 adapter); runtime and tools; Inventory Manager | Inventory Manager's report is correct; a job delivered twice runs once | Essential |
| 4 | 6 | Coordination and control: delegation and resume; approvals and policies; Procurement and Finance; Restock playbook; CEO consolidation | **Hero flow works through the API** | Essential |
| 5 | 7 | Hiring and supervision: Employee Factory with probation; Business Overview; Employee Profile; LM Studio and Claude adapters (D47, D55); scenario generator (D30) | Hire by sentence; approve from home screen | Essential |
| 6 | 8 | Company: onboarding and Company Builder; Company View with live status over SSE and delegation | **Essential MVP complete** | Essential |
| 7 | 9 | Generality: service-firm (marketing agency) process; demo clock; human task view; benchmark at 20 cases | A second, different business runs a process | Simplified 1 to 3 |
| 8 | 10 | Polish: process lens; voice; performance; trust levels; usability test with 3 owners | Full demo works once | Simplified 4 to 7 |
| 9 | 11 | Buffer and hardening: usability fixes; 30+ scenario tests; prompt-injection tests; cost caps; login, limits and backups for an open address (D77) | Full demo passes 5 runs in a row | Buffer |
| 10 | 12 | Deploy on day 1 (D77). Competition: feature freeze day 2; reset script; backup video; pitch; rehearsals | **Competition-ready** | Prep |
| 11 | after the competition | Later ideas, see below (D86) | Set at its planning | Future |

**Sprint 9 is not planned yet (D86).** Its row shows the old plan. The [talk](talks/before-sprint-9.md) comes first: the layout, a
conversation with the CEO, rooms for the employees, and whether the hardening gets a sprint of its own before the deploy.

**Layout talk (D44):** before sprint 9 starts, Mohit and Claude go through the layout of every screen together. What
comes out of it becomes tasks, and Mohit may add sprints for them. Until then, new screens follow the existing style.

## Sprint 11: later ideas

Moved here on 2026-12-14, because the competition does not need them (D86). Nothing is promised, and the list is longer than
one sprint: at its planning Mohit chooses. In the talk before sprint 9 he can still move something forward. Hours are guesses.

| Idea | What it means | Hours | From |
| --- | --- | --- | --- |
| A real software company | Several developers as people, with their skills in the chart, and one AI project manager who splits a job into tasks and says what is late | 10 | Mohit's review, sprint 8 |
| Employees team up | An employee asks for help, the CEO allows it within limits of cost | not estimated | Mohit's review, sprint 8 |
| Sub-companies | A main company with smaller ones below it, and one CEO above them all | a whole sprint | D62 |
| HR | Needs records of attendance and leave first (D59) | not estimated | D59 |
| The owner chooses the AI on the dashboard | In plain words, for each company | 6 | D57 |
| Tasks for people, and the demo clock | Left out of sprint 7 | not estimated | D71 |
| Monthly fees and appointments | Schools, gyms, clinics get a process of their own | not estimated | D66 |
| The whole app in Hindi | The request card may come earlier, if the owner tests show the need | not estimated | Talk, question G |

## Cut rules (design-v3 §14)

- **Cut first, in this order:** CEO suggesting missing roles;
  documents module; trust levels; performance section; voice; process lens; human task
  view; demo clock; service-firm process (keep its generated company).
- **Never cut:** the five capabilities end to end, approvals and audit, Company View with
  live status and delegation, the Employee Factory, the generated company for a
  non-product business.
- **Triggers:** end of sprint 4 without the hero flow through the API, drop Simplified
  items 7 to 10. End of sprint 6 without Essential complete, sprint 7 continues Essential.

## How each sprint runs (scrum)

1. **Planning (day 1):** Claude writes `sprints/sprint-NN.md` from this roadmap: tasks
   split into backend, frontend, tests and infra, each with an acceptance check.
2. **Build (days 1 to 5):** Claude implements tasks with tests; every task ends green
   (ruff, pytest, ESLint, Vitest, build).
3. **Review (day 6):** demo against the checkpoint; Mohit reviews; board updated.
4. **Retro (day 7):** what slowed us; estimate check against design-v3 §2; cut rules applied.
