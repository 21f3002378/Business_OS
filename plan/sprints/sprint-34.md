# Sprint 34: Finish group 5, and clean out what nothing uses

**Status:** built on 2026-12-21 ([report](../reports/sprint-34-report.md)); planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (answers of 2026-12-21; D176 to D201 in [group-6-plan.md](../group-6-plan.md)).
**Need:** must. **Size:** about 35 hours.
**Branch:** `sprint-34`, from `plan-group-6`. Local commits only; no push and no merge before Mohit's yes at stop C (D200).
**Goal:**
- The two posts below the bar get their second, fair measurement.
- The small leftovers of group 5 are built.
- Code, files, folders and dependencies that nothing uses are removed. Tools find them, and a search and the tests prove each one before it goes (D179).

**Checkpoint:**
- The Studio lead (c03 and c20 corrected) and the Receptionist are measured again, and the results are written down, whatever they are.
- `flask demo-fresh --template studio` makes a sample video studio.
- The Order form page and the "Wrong results" list are in the control room.
- `plan/reports/cleanup-audit.md` lists every removal, with the line counts before and after.
- All checks are green.
- The browser check of sprint 33's chain still passes: nothing a user sees has changed except the two new pages.

## What Mohit will see at the end

1. The team page shows the new results of the Studio lead and the Receptionist. Each says "AI allowed" or "for a person", by the bar (D168).
2. In the control room:
   - **Order form**: the questions your clients are asked, for each service;
   - **Wrong results**: the cases you marked "this was wrong", samples and real, admin only.
3. `flask demo-fresh --template studio` gives a made-up video studio with clients and orders in every state. Every later sprint checks with it.
4. A report: how many files and lines there were, how many are left, and what was removed and why.

## What was checked in the code (2026-12-21)

| Finding | Where | Task |
| --- | --- | --- |
| The exams of the four posts of group 5 | `backend/evals/posts/{studio_lead,receptionist,delivery_manager,support_agent}.json` (`post`, `cases`) | S34-02 |
| Results: Receptionist 20 of 22 (bar 21), Studio lead hand-in check 18 of 20 (bar 19) | `plan/reports/sprint-33-report.md`, `plan/reports/stop-a-try.md` | S34-02 |
| The sample studio was cut from S33-06 (point 2) | `plan/sprints/sprint-33.md` S33-06; `samples.make_sample` (S29-02) | S34-03 |
| The Order form API exists and is tested, the page does not | `plan/reports/sprint-31-report.md` line 18 (S31-01) | S34-04 |
| The `wrong_results` table exists, the control room list does not | `plan/sprints/sprint-31.md` S31-07; `plan/reports/sprint-31-report.md` line 17 | S34-04 |
| Chat lines of the Delivery manager and the Support agent: not built | `plan/reports/sprint-33-report.md` line 16 | S34-05 |
| 1,135 tracked files; about 91,000 lines of product code (Python 56,700 in `app`, frontend `src` 34,200); no CSV or XLSX files tracked | measured 2026-12-21 | S34-06 |
| CI helper scripts live in `.github/` (`browser.py`, `check_*.py`) | `.github/` | S34-09 |

## Tasks

### S34-01 Mohit's findings from his own try (P0, size unknown) — done 2026-12-21 (none given)

If Mohit pasted findings under the prompt ("MY FINDINGS FROM STOP A"), each one is handled this way:
1. a test that shows it, seen failing;
2. the fix;
3. one commit each.

If he gave none, write "none given" on this task and go on.

### S34-02 The two posts below the bar (P0, 3 h) — done 2026-12-21 (both pass now)

1. **Studio lead.**
   - Read cases `c03` and `c20` of `backend/evals/posts/studio_lead.json`. Write in the report, in two sentences each, why the expected answer was wrong.
   - Correct only these two cases (Mohit's yes, D199).
   - Measure the hand-in check again with `flask check-post studio_lead --runs N --save`, at most 3 runs. Between runs only the instructions, checks, settings or the form's hints may change.
2. **Receptionist.** Measure once more, at most 3 runs, under the same rule. The cases never change.
3. Update everything that shows the scores:
   - `backend/evals/scores.json`;
   - the catalog cards;
   - the table in `plan/reports/stop-a-try.md`.

   Add the running cost to the report. The group's measuring budget is $1 in all (D199); stop and ask if it would go beyond.
4. A post still below the bar after 3 runs stays "for a person". Write it down and go on. **This is not a reason to stop.** The prompt's stop rule applies to new posts.

### S34-03 The sample studio (P1, 4 h) — done 2026-12-21

1. Add `flask demo-fresh --template studio` through `samples.make_sample` (S29-02). It makes a made-up company of the kind "digital work to order" (D167) with:
   - the posts of group 5, as AI where their exam allows it;
   - three clients;
   - orders in every state: new, asked, quoted, accepted with steps, handed in, delivered, OK, a round of changes, a complaint;
   - sample words only.
2. Write a test: the sample is made twice without errors, and each state is there.
3. Never run it for `owner@example.com`. The check login stays `agent-check@example.com`.

### S34-04 Two pages of the control room (P1, 4 h) — done 2026-12-21 (the list shows the task number, D203)

1. **Order form** (Control, This company): for each service, the questions of its order form, in order, with the hint and whether each is required. Read only in this sprint; sprint 38 makes forms branch. Use the existing API (S31-01).
2. **Wrong results** (admin only): post, kind of work, day, sample or real, the owner's words; filter by post; a link to the task. Data from `wrong_results` (S31-07). Names are hidden as stored.
3. Hindi lines for the new words (D148). A Vitest test for each page.

### S34-05 Chat lines of Sana and Kavya (P2, 2 h) — done 2026-12-21

When the Delivery manager writes a delivery message or the Support agent sorts a message, one short line appears in the company chat. It works the same way as the other posts' chat lines (sprint 19); there are no amounts (D109). A test for each.

### S34-06 Count first (P0, 1 h) — done 2026-12-21

A script in the scratchpad (not committed) counts tracked files and lines by folder and by type. The numbers go into `plan/reports/cleanup-audit.md` as "before".

### S34-07 Unused Python (P0, 8 h) — done 2026-12-21 (10 functions)

1. Install `vulture` (MIT) and `deptry` (MIT) in the backend venv for this sprint only; they are not added to `pyproject.toml`.
2. Run `vulture app --min-confidence 80`. Then write a whitelist in the scratchpad for what frameworks call by name:
   - Flask routes and CLI commands;
   - Celery tasks;
   - pydantic and SpecTree models and validators;
   - pytest fixtures;
   - abilities, receivers, packs, tools, events and work views registered by key;
   - functions named in data files or reached through strings.
3. **Modules nobody imports:** a small import-graph script, starting from `wsgi.py`, `app/__init__.py`, the CLI and the tests.
4. **The proof for each candidate:**
   - search its name in `backend/`, `frontend/`, the data folders and `.github/`;
   - it goes only when nothing uses it;
   - a test that only tests removed code goes with it.
5. One commit per area: abilities, api, cli, core, packs, services, workforce, scenarios. `ruff check`, `ruff format --check` and `pytest -n 4` are green before each commit.
6. Never removed:
   - database models, columns and migrations;
   - anything a page calls;
   - anything named in a data file.

   If unsure, keep it and put it on the "maybe" list of the report.

### S34-08 Unused frontend (P0, 5 h) — done 2026-12-21 (3 functions)

1. `npx knip` (ISC), run without installing it permanently, or a script that lists unused items: components, views, API functions, stores, composables, CSS classes, i18n keys and npm dependencies. Route components count as used.
2. **The proof:** a search of the name.
3. Remove in small commits. `npm run lint`, `npm test` and `npm run build` are green before each.
4. i18n keys that no page uses go from `pages.hi.json` too.

### S34-09 Unused data, dependencies and files (P1, 4 h) — done 2026-12-21 (6 dependencies declared)

1. **Data:** list every file in the 15 `*_data` folders. Find which loader reads it, by path or by key. A file no loader reads goes. A key no code and no file asks for goes, carefully.
2. **Python dependencies:** `deptry .` lists packages in `pyproject.toml` that nothing imports. Remove them, and add any that are imported but missing.
3. **npm dependencies:** the same, from S34-08.
4. **`.github/*.py`:** keep each script that `ci.yml` runs and remove the others. Sprint 35 moves the kept ones.
5. **Root and `infra/`:** stray or outdated files go. `infra/deploy.md` and `init-db.sql` stay; they are for going online.

### S34-10 The database, listed only (P1, 2 h) — done 2026-12-21

List the tables and columns that no code reads or writes: compare the models against a search of the code. Write them in the report with a recommendation. **Never drop anything** (D179); a later decision, with Mohit, may.

### S34-11 The plan folder (P2, 2 h) — done 2026-12-21

1. Move finished prompts and drafts to `plan/archive/`:
   - `prompt-group-3.md`, `prompt-group-4.md`, `prompt-group-4-build.md`, `prompt-sprint-29-build.md`, `prompt-group-5-build.md`;
   - the old HTML drafts in `plan/drafts/` whose choice is made.
2. Fix every link to them: search `plan/`, `README.md` and `AGENTS.md`.
3. Boards, reports, research and decisions stay where they are.

### S34-12 Checks and report (P0, 2 h) — done 2026-12-21

- All checks:
  - backend `ruff check`, `ruff format --check`, and `pytest -n 4` in the background;
  - frontend `npm run lint`, `npm test`, `npm run build`;
  - migrations from an empty database, then one step down and up.
- The browser check of sprint 33's chain in the sample studio.
- No new row in the errors table during the run.
- `plan/reports/cleanup-audit.md`: before and after, every removal with its proof, the maybe list and the database list.
- `plan/reports/sprint-34-report.md`.
- Update the board, `plan/roadmap.md`, `plan/backlog.md` and `plan/README.md`.
