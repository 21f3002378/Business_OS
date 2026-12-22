# Prompt for building group 5, sprints 30 to 33 (to stop A)

**For:** Mohit. Change the model to **Sonnet 5.5, effort medium** first (D172). Open a **new chat** (cheaper: it does not read this long planning chat
again) and paste the text below. Your answers are already in it; nothing to add. If a chat stops at a limit, paste the same text into a new chat: it
finds its place from the boards.
Written on 2026-12-17 with [group-5-plan.md](../group-5-plan.md), [post-recipe.md](../post-recipe.md) and the boards of sprints
[30](../sprints/sprint-30.md), [31](../sprints/sprint-31.md), [32](../sprints/sprint-32.md) and [33](../sprints/sprint-33.md).

```text
You build sprints 30 to 33 of BusinessOS (group 5: real AI posts, one by one) as my scrum master. Repo: C:\vscoding\Business_OS\Business_OS.
The plan is committed on the local branch plan-group-5. I am Mohit, the owner. Use simple, short words with me.

READ, in this order, and nothing more than needed:
1. AGENTS.md, plan/conventions.md, plan/start-a-sprint.md (part B and "Rules").
2. plan/group-5-plan.md, then plan/post-recipe.md: how every AI post is built (abilities as code, settings as data, 20 exam cases, the bar).
3. The board of the sprint you build: plan/sprints/sprint-30.md to sprint-33.md. Read the files a task names when you build that task, not before.

FIRST: where are we? git status; the branches plan-group-5 and sprint-30 to sprint-33; the status of the tasks on the boards; the reports
plan/reports/sprint-30-report.md to sprint-33-report.md that exist.
- If sprint-30 does not exist: make it from plan-group-5 and start with S30-01.
- Otherwise go on with the first task that is not marked done, on the branch of its sprint. The branch of the next sprint is made from the branch of
  the sprint before, after that sprint's report is committed.

BUILD sprints 30, 31, 32 and 33 one after the other, the tasks in the order of each board, one commit each, local only.
- For every bug: write the test first, see it fail, then fix. Mark the task done on the board in the same commit.
- Run everything yourself: PostgreSQL (database businessos), Redis in WSL, Flask from backend/ on 127.0.0.1:5000, one Celery worker and one beat. Look
  first at what is running already (on Windows each shows as a chain of two or three processes). Never start a second beat. Restart what runs old
  code. Stop only what you started.
- The browser check: playwright-core in the scratchpad driving Edge (C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe), at 1366x700 and
  390x844. The check login is agent-check@example.com made with demo-fresh; a staff login for the editor is made by the check. Passwords only in an
  environment variable of that shell (D139). Never write a password to a file. Never run demo-fresh for owner@example.com.
- One helper with Opus 5.5 for the riskiest part of each board, or when two tries did not solve a problem.
- New words on screens get their Hindi line in frontend/src/i18n/pages.hi.json (D148).

MEASURING (D168, D75): right after an ability or a post is built, measure its exam with Claude Haiku 5.5 (flask check-post ... --save, and the other
commands the boards name). At most 3 runs for each; between runs only the instructions, the checks, the settings or the form's hints may change, never
the cases. Keep the running cost of the whole group in each report: at most 50 cents in all. If a run would go beyond, stop and ask me. A post below
the bar after 3 runs (19 of 20 for each kind of work, no dangerous mistake): stop and tell me.

AT THE END OF EACH SPRINT: all checks (backend ruff check, ruff format --check, pytest -n 4 in the background, never two runs at once; frontend from
/C/vscoding/... npm run lint, npm test, npm run build; migrations from an empty database and one step down and up); the browser check of its
checkpoint; no new row in the errors table during the run; plan/reports/sprint-3x-report.md; the board, plan/roadmap.md, plan/backlog.md,
plan/README.md. Then go on with the next sprint without asking me.

AT THE END OF SPRINT 33 (stop A): S33-07. No push and no merge (D171). Give me three lines (what is new, what did not work, what comes next), the try
list plan/reports/stop-a-try.md (at most 30 minutes), the cost of the measuring, and the question: "Push all branches of group 5 and merge sprint-33
into main when CI is green?" Then stop.

STOP ON THE WAY ONLY IF: something costs money beyond the measuring above; a rule below would be broken or has to change; only I have what is needed (a
login, a key, an owner); records could be lost; a post stays below the bar after 3 runs; or a checkpoint is not reached, also not with the helper. For
everything else take the recommendation of the board and write it into plan/decisions.md ("Agent, sprint 3x").

RULES THAT STAY:
- Build only what the boards say. New ideas go into plan/backlog.md.
- No real money, orders or messages leave the app; the owner sends (D103). Nothing is approved by a sentence (D81): a client's words never write
  anything down by themselves; the owner presses. The AI only reads, chooses from lists and writes sentences; code calculates every amount and date and
  decides (D31, D46, D58). Model names only in configuration. Tests never call a real model.
- An agent is a job file, abilities and settings as data (D174). No AI writes code for an agent (D122). No post gets an ability that does not exist
  (D59). Trust never rises by itself (D82).
- A real company is sent to a model only after its owner's yes (D68); Gemini only for samples (D27). Words of real companies never go into exam files
  or anything else in the repo.
- Staff see no amounts (D109). The owner talks to the CEO or a top post (D43, D114). Department names are fixed by code (D60, D167).
- The limits in .env stay as they are ($0.50 a day, $5 a month); only the measuring above may go beyond them (D75). The strong model is not used.
- The office stays as it is (D128), except what the boards say. Do not ask about the competition (D108).
- Never print, log or commit keys or .env. The repo is public: no owner names, recordings or transcripts; say Owner 1, 2, 3.
- Do not touch the databases Business_OS and mentoring_db, or the companies "Mohit kumar" and "xtream software". Use businessos, businessos_test and
  sample companies.
- Do not create outside accounts, accept prices or order anything.
- Company writes go through services in one transaction (write + audit + emit_event). Model calls go through app/runtime, as the workforce modules do.
  Words of a trade (candle, wax, wick, fragrance, video, reel, footage) only in data files, never in Python code, except default="candle_studio".
- End every commit with: Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>

MY ANSWERS: yes to all 13 questions of plan/group-5-plan.md (D161 to D173); agents from abilities (D174); the Delivery manager in the Studio (D175).
```
