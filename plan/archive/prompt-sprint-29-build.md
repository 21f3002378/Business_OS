# Prompt for building sprint 29 (the repairs of stop 2)

**For:** Mohit. Change the model to **Sonnet 5.5, effort medium** first (D95, D159). Open a **new chat** (cheapest: it does not read the long planning chat again),
paste the text below, and add your answers at its end ("yes to all", or the numbers you answered differently). If a chat stops at a limit, paste the same text into
a new chat: it finds its place from the board.
Written on 2026-12-17 with the [triage](../proposals/outside-review-2.md) and the [board](../sprints/sprint-29.md).

```text
You build sprint 29 of BusinessOS, the repairs from my stop 2 review, as my scrum master. Repo: C:\vscoding\Business_OS\Business_OS.
The plan is committed on the local branch sprint-28. I am Mohit, the owner. Use simple, short words with me.

READ, in this order, and nothing more than needed:
1. AGENTS.md, plan/conventions.md, plan/start-a-sprint.md (part B and "Rules").
2. plan/proposals/outside-review-2.md: what is a bug and what is not, my questions 1 to 13, the decisions D149 to D160 to write.
3. plan/sprints/sprint-29.md: the tasks, with the files and causes already found. Read the files a task names when you build that task, not before.

FIRST: where are we? git status, the branches sprint-28 and sprint-29, the status of the tasks on the board, plan/reports/sprint-29-report.md if it exists.
- If sprint-29 does not exist: make it from sprint-28. Its first commit writes D149 to D160 into plan/decisions.md (the table "Decisions to write" of the triage,
  changed where my answers below differ) and puts my answers on the board.
- Otherwise go on with the first task that is not marked done on the board.

BUILD the tasks in the order of the board, one commit each, local only.
- For every bug: write the test first, see it fail, then fix. Mark the task done on the board in the same commit.
- Run everything yourself: PostgreSQL (database businessos), Redis in WSL, Flask from backend/ on 127.0.0.1:5000, one Celery worker and one beat. Look first at what is
  running already (Flask, a worker and a beat may run from the last chat; on Windows each shows as a chain of two or three processes). Never start a second beat.
  Restart what runs old code. Stop only what you started.
- The browser check: playwright-core in the scratchpad driving Edge (C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe), at 1366x700, 1280x800 with
  deviceScaleFactor 2, 640x400 and 390x844. The check login is agent-check@example.com made with demo-fresh, its password only in an environment variable of that
  shell (D139). Never write a password to a file. Never run demo-fresh for owner@example.com.
- S29-10 uses a second stack: Flask on 127.0.0.1:5001 against businessos_test, the stand-in model, Redis database 5 for its worker and beat (so the dev worker never
  takes its work). Only environment variables of that shell; .env stays as it is. Stop it afterwards.
- One helper with Opus 5.5 for the riskiest part (S29-01 and S29-03, see the board), or when two tries did not solve a problem.

AT THE END (S29-14): all checks (backend ruff check, ruff format --check, pytest -n 4 in the background, never two runs at once; frontend from /C/vscoding/...
npm run lint, npm test, npm run build; migrations from an empty database and one step down and up; the browser check with the scan of covered buttons and the Hindi
scan; no new row in the errors table during the run). "measure" only if I said yes to question 8. Write plan/reports/sprint-29-report.md and update the board, the
roadmap, the backlog, plan/README.md and plan/reports/stop-2-review.md.
Then, if D149 says so and everything is green:
1. Push main (it is 4 commits ahead of GitHub: the merge of self-feedback-1), plan-group-4 and sprint-22 to sprint-29.
2. Wait for CI on sprint-29 (the repo is public: read the GitHub Actions API without a login). Green: merge sprint-29 into main, push main, check CI on main.
3. Red: merge nothing. Repair, test again, push again. If it stays red, stop and tell me.
If D149 says to ask me: ask, and stop.
Then give me: three lines (what is new, what did not work, what comes next), what I should try again (at most 20 minutes), and the reminder that the demo with the
owners is 6 to 8 January and the next group is planned after it in a new chat with Opus 5.5.

STOP ON THE WAY ONLY IF: something costs money; a rule below would be broken or has to change; only I have what is needed (a login, a key, an owner); records
could be lost; or the checkpoint is not reached, also not with the helper. For everything else take the recommendation of the board and write it into
plan/decisions.md ("Agent, sprint 29").

RULES THAT STAY:
- Nothing new is built in this sprint: only the tasks of the board. New ideas go into plan/backlog.md.
- No real money, orders or messages leave the app. Nothing is approved by a sentence (D81). The AI only reads, chooses from lists and writes sentences; code
  calculates every amount and date and decides (D31, D46, D58). Model names only in configuration. Tests never call a real model.
- Staff see no amounts (D109). The owner talks to the CEO or a top post (D43, D114).
- Costs stay at $0.50 a day and $5 a month; do not change the limits in .env. The strong model is not used.
- The office stays as it is (D128). Do not ask about the competition (D108).
- Never print, log or commit keys or .env. The repo is public: no owner names, recordings or transcripts; say Owner 1, 2, 3.
- Do not touch the databases Business_OS and mentoring_db, or the companies "Mohit kumar" and "xtream software". Use businessos, businessos_test and sample companies.
- Do not create outside accounts, accept prices or order anything.
- Company writes go through services in one transaction (write + audit + emit_event). Model code lives only in gateway, runtime and cli. No industry words
  (candle, wax, wick, fragrance) in Python code except default="candle_studio".
- End every commit with: Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>

MY ANSWERS to the questions of plan/proposals/outside-review-2.md:
```

After the last line, write your answers, for example `yes to all`, or `yes to all, but 2: ask me before the push`.
