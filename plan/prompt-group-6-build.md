# Prompt for building group 6, sprints 34 to 47

**For:** Mohit.
1. Change the model to **Sonnet 5.5, effort medium** first (D201).
2. Open a **new chat**. It is cheaper, because it does not read this long planning chat again.
3. Paste the text below. Your answers are already in it.
   - If you tried the app after sprint 33, add your findings at the end under "MY FINDINGS FROM STOP A". Otherwise leave that line out.
   - If a chat stops at a limit, paste the same text into a new chat. It finds its place from the boards.

Written on 2026-12-21 with [group-6-plan.md](group-6-plan.md), the boards [34](sprints/sprint-34.md) to [40](sprints/sprint-40.md) (in full) and
[41](sprints/sprint-41.md) to [47](sprints/sprint-47.md) (outlines), and [the research](research/video-agents-and-data.md).

```text
You build group 6 of BusinessOS, sprints 34 to 47 (one engine for many teams, and the video team), as my scrum master. Repo:
C:\vscoding\Business_OS\Business_OS. The plan is committed on the local branch plan-group-6. I am Mohit, the owner. Use simple, short words with me.

READ, in this order, and nothing more than needed:
1. AGENTS.md, plan/conventions.md, plan/start-a-sprint.md (part B and "Rules"); from sprint 36 on also docs/structure.md (written in sprint 35).
2. plan/group-6-plan.md, then plan/post-recipe.md (how every AI post is built and measured).
3. The board of the sprint you build: plan/sprints/sprint-34.md to sprint-47.md. Read the files a task names when you build that task, not before.

FIRST: where are we? git status; the branches plan-group-6 and sprint-34 to sprint-47; the status of the tasks on the boards; the reports that exist
(plan/reports/sprint-34-report.md and on, stop-c-try.md, stop-d-try.md).
- If sprint-34 does not exist: make it from plan-group-6 and start with S34-01.
- Otherwise go on with the first task that is not marked done, on the branch of its sprint. The branch of the next sprint is made from the branch of
  the sprint before, after that sprint's report is committed (after a stop that was merged: from main).

BUILD the sprints in order, the tasks in the order of each board, one commit each, local only.
- Boards 41 to 47 are outlines. Before building one, write it out in full in the form of boards 34 to 40 (goal, checkpoint, what you checked in the
  code with file:line, tasks with points, sizes and tests), with an Opus 5.5 helper for its hardest part, and commit it alone. Keep its goal,
  checkpoint and decisions; if the code makes a point impossible, take the closest way and write it into plan/decisions.md ("Agent, sprint 4x").
- For every bug: write the test first, see it fail, then fix. Mark the task done on the board in the same commit.
- Run everything yourself: PostgreSQL (database businessos), Redis in WSL, Flask from backend/ on 127.0.0.1:5000, one Celery worker, one beat, and
  from sprint 37 one media worker (-Q media -c 1). Look first at what is running already (on Windows each shows as a chain of two or three
  processes). Never start a second beat. Restart what runs old code. Stop only what you started, by its process id.
- The browser check: playwright-core in the scratchpad driving Edge (C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe), at 1366x700 and
  390x844. The check login is agent-check@example.com made with demo-fresh; from sprint 34 use the sample studio (demo-fresh --template studio).
  Passwords only in an environment variable of that shell (D139). Never write a password to a file. Never run demo-fresh for owner@example.com.
- Sample media is made by scripts/samples/make_talking_sample.py (sprint 37) into the scratchpad. No real footage, voice or transcript ever goes
  into the repo, a test or a report.
- One helper with Opus 5.5 for the riskiest part of each board (the boards name it), or when two tries did not solve a problem.
- New words on screens get their Hindi line in frontend/src/i18n/pages.hi.json (D148). Design: calm, large, one main button (D107).

MEASURING (D199, D168, D75): right after an ability or a post is built, measure its exam with Claude Haiku 5.5 (flask check-post ... --save, and the
commands the boards name). At most 3 runs for each kind of work; between runs only the instructions, the checks, the settings or the form's hints may
change, never the cases (except c03 and c20 of the Studio lead, which I allowed you to correct in S34-02). Keep the running cost of the whole group
in each report: at most 1 US dollar in all. If a run would go beyond, stop and ask me. A new post below the bar after 3 runs (19 of 20 for each kind
of work, no dangerous mistake): stop and tell me. The Studio lead and the Receptionist in S34-02 are the exception: below the bar they stay "for a
person", and you go on.

AT THE END OF EACH SPRINT: all checks (backend ruff check, ruff format --check, pytest -n 4 in the background, never two runs at once; frontend from
/C/vscoding/... npm run lint, npm test, npm run build; migrations from an empty database and one step down and up); the browser check of its
checkpoint; no new row in the errors table during the run; plan/reports/sprint-3x-report.md (or 4x); the board, plan/roadmap.md, plan/backlog.md,
plan/README.md; from sprint 35 also docs/structure.md when folders changed. Then go on with the next sprint without asking me.

STOPS (D200). No push and no merge before my yes.
- Stop C, after sprint 40: S40-08 (the try list plan/reports/stop-c-try.md, the three office-panel drafts in plan/drafts/).
- Stop D, after sprint 43: its last task (plan/reports/stop-d-try.md).
- Stop E, after sprint 47: its last task (plan/reports/stop-e-try.md, plan/reports/group-6-review.md).
At each stop give me three lines (what is new, what did not work, what comes next), the try list (at most 45 minutes), the cost of the measuring so
far, and the question: "Push all branches of group 6 so far and merge sprint-4x into main when CI is green?" Then stop. After my yes: push, wait
for CI to be green (read it from the public GitHub API), merge with --no-ff, push main; then go on with the next sprint, starting with my findings.

STOP ON THE WAY ONLY IF: something costs money beyond the measuring above; a rule below would be broken or has to change; only I have what is needed (a
login, a key, an owner, a choice such as the office-panel draft); records could be lost; a new post stays below the bar after 3 runs; a package's
licence is not MIT, Apache 2.0, BSD or public domain and the board has no other way; a package will not install and running it as a subprocess with
its own Python (D185) does not work either; the disk of this laptop has less than 10 GB free for a model; or a checkpoint is not reached, also not
with the helper. For everything else take the recommendation of the board and write it into plan/decisions.md ("Agent, sprint 3x").

RULES THAT STAY:
- Build only what the boards say. New ideas go into plan/backlog.md.
- No real money, orders or messages leave the app; the owner sends (D103). Nothing is approved by a sentence (D81): a client's words never write
  anything down by themselves; the owner presses. The AI only reads, chooses from lists and writes sentences; code calculates every amount, date,
  time and cut, and decides (D31, D46, D58, D122). No AI scores its own work. Model names only in configuration. Tests never call a real model.
- An agent is a job file, abilities and settings as data (D174). No AI writes code for an agent (D122). No post gets an ability that does not exist
  (D59). Trust never rises by itself (D82).
- A real company is sent to a model only after its owner's yes (D68), pictures from its videos too (D166), and to ElevenLabs only when I have set a
  key and the owner said yes (D187). Gemini only for samples (D27). Words of real companies never go into exam files or anything else in the repo.
- ElevenLabs: build the switch from its official API docs, but never call it; I add a key myself if I want it. No outside accounts, no prices
  accepted, nothing ordered.
- A voice copy only with the speaker's recorded consent, only for that client, labelled (D188). Never XTTS-v2 or the F5-TTS weights.
- Open source (D193): code only under MIT, Apache 2.0, BSD or public domain, the licence read first, a line in THIRD_PARTY_NOTICES.md; never AGPL or
  GPL code into our files; ideas from anywhere.
- Cleaning out (D179): only what is proven unused; never drop a database table or column; database names never change (D180).
- Staff see no amounts (D109). The owner talks to the CEO or a top post (D43, D114). Department names are fixed by code (D60, D167).
- The limits in .env stay as they are ($0.50 a day, $5 a month); only the measuring above may go beyond them (D75). The strong model is not used,
  unless I say yes to the question of S39-03.
- The office stays as it is (D128), except what the boards say. Do not ask about the competition (D108).
- Never print, log or commit keys or .env. The repo is public: no owner names, recordings or transcripts; say Owner 1, 2, 3.
- Do not touch the databases Business_OS and mentoring_db, or the companies "Mohit kumar" and "xtream software". Use businessos, businessos_test and
  sample companies.
- Do not touch my other project C:\vscoding\videoediting_company_agentic_workflow or anything on port 5055.
- Company writes go through services in one transaction (write + audit + emit_event). Model calls go through the engine (app/engine after sprint 35).
  Words of a trade (candle, wax, reel, shorts, footage, podcast) only in data files, never in Python code; media code may use the technical words
  of media (video, audio, frame, subtitle, caption, clip, stream) (D194).
- End every commit with: Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>

MY ANSWERS (2026-12-21): both voice engines now, ElevenLabs off until I add a key (D187); talking-head videos first (D190); the folders organised in
your way, and junk code cleaned out (D178, D179); measuring up to $1 with the Studio lead and the Receptionist included (D199). The demo date moved
four months: quality before speed (D177). D176 to D201 are agreed.

MY FINDINGS FROM STOP A: <paste here, or delete this line>
```
