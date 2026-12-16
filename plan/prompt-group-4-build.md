# Prompt for building group 4 (sprints 22 to 28)

**For:** Mohit. Change the model to **Sonnet 5.5, effort medium** first (D95). Paste the text below into a new chat (cheapest), or write "go" in the planning chat after your
answers. If a chat stops at a limit, write "continue" in a new chat with the same text: it finds its place from the boards and the reports.
Written on 2026-12-16 with the [plan of group 4](group-4-plan.md).

```text
You build group 4 of BusinessOS as my scrum master. Repo: C:\vscoding\Business_OS\Business_OS. The plan is on the local branch plan-group-4.
I am Mohit, the owner. Use simple, short words with me.

READ, in this order, and nothing more than needed:
1. AGENTS.md, plan/conventions.md, plan/start-a-sprint.md (part B and "Rules").
2. plan/group-4-plan.md: the plan, my answers to its questions (in plan/decisions.md D133 to D147, or in this chat), the rules.
3. The board of the sprint you build (plan/sprints/sprint-22.md first) and the files it names. The last report, if there is one.

FIRST: where are we? git status, the branches sprint-22 to sprint-28, the status on the boards, the reports in plan/reports/.
- If D133 to D147 are not in plan/decisions.md yet: write my answers there (the table "Decisions to write" in group-4-plan.md, changed where I answered
  differently), commit on plan-group-4.
- If I said yes to question 1 and self-feedback-1 is not in main yet: merge self-feedback-1 into main (no push yet), then go on.
- Go on with the first sprint that has no report.

BUILD, part 1: sprints 22, 23, 24. Then STOP.
- Each sprint on its own branch: sprint-22 from plan-group-4, each next one from the one before. Local commits only. Do not push.
- For every bug of sprint 22: write the test first, see it fail, then fix.
- Run everything yourself: PostgreSQL (database businessos), Redis in WSL, Flask from backend/ on 127.0.0.1:5000, a Celery worker and beat. Look first at what is
  running already; never start a second beat. Stop only what you started.
- The browser check: playwright-core in the scratchpad driving Edge (C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe), laptop 1366x700 and phone 390x844.
  The check login is agent-check@example.com made with demo-fresh, its password only in an environment variable of that shell (D139). Never write a password to a file.
- After each sprint: its report in plan/reports/, the board, the roadmap, the backlog, the demo script; all checks green. Three lines to me: what is new, what did not
  work, what comes next. Then the next sprint, without waiting.
- After sprint 24: all checks (backend ruff check, ruff format --check, pytest -n 4 in the background, never two runs at once; frontend from /C/vscoding/... npm run lint,
  npm test, npm run build; migrations from an empty database and one step down and up; the browser check). Write plan/reports/stop-1-review.md with a list for me to
  try (at most 60 minutes). Then ASK ME before pushing and merging. Stop.

BUILD, part 2 (only after my yes and my try): sprints 25 and 26, and 27 and 28 if I said yes to questions 14 and 15. The same way. Sprint 25 starts from main if I
merged after stop 1. After the last one: all checks, plan/reports/stop-2-review.md, then ASK ME before pushing and merging.

STOP ON THE WAY ONLY IF: something costs money; a rule below would be broken or has to change; only I have what is needed (a login, a key, an owner); records could
be lost; or a checkpoint is not reached, also not with the helper. For everything else take the recommendation of the board and write it into plan/decisions.md
("Agent, sprint NN"). You may use one helper with Opus 5.5 for each sprint, for its riskiest part (see the table below) or when two tries did not solve a problem.

RULES THAT STAY:
- No real money, orders or messages leave the app. Nothing is approved by a sentence (D81). The AI only reads, chooses from lists and writes sentences; code
  calculates every amount and date and decides (D31, D46, D58). Model names only in configuration. Tests never call a real model.
- Staff see no amounts (D109). The owner talks to the CEO or a top post (D43, D114).
- Costs stay at $0.50 a day and $5 a month; do not change the limits in .env. The strong model is not used; tell me the price first if it ever should be.
  Measuring with the real model (check-team, check-splits, check-all) waits for my word "measure".
- The office stays as it is (D128), except the goods on the counters if I said yes to question 4. Do not ask about the competition (D108).
- Never print, log or commit keys or .env. The repo is public: no owner names, recordings or transcripts; say Owner 1, 2, 3.
- Do not touch the databases Business_OS and mentoring_db, or the companies "Mohit kumar" and "xtream software". Use businessos, businessos_test and sample companies.
- Do not create outside accounts, accept prices or order anything.
- Company writes go through services in one transaction (write + audit + emit_event). Model code lives only in gateway, runtime and cli. No industry words
  (candle, wax, wick, fragrance) in Python code except default="candle_studio".
- End every commit with: Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>

THE RISKIEST PART OF EACH SPRINT (for the helper):
22: the talk card state (a saved card is never saved twice; staff never reach the talk); a person under the right boss without changing existing companies.
23: the budget in credits.hold (never blocks free work; wakes once; counts only this company); the recipes switch survives a refresh of the posts.
24: no page breaks in Hindi on a phone; no English left on the listed pages.
25: the team card adds nothing before the press and nothing twice; a person post never becomes AI; Technology never reaches the builder's model (D58).
26: every line of the desk has a saved row behind it; staff see no amounts and no desk outside their own and those below.
27: no field kind or text from the AI is used outside the closed lists; refused field words; rows always checked by code.
28: a file that is not allowed never reaches a prompt; D68 and D27 hold; nothing in a file is ever run.
```
