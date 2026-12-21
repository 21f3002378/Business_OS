# Sprint 35: An organised project

**Status:** planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit ("organise in your way", D178).
**Need:** must. **Size:** about 35 hours.
**Branch:** `sprint-35`, from `sprint-34` after its report is committed. Local commits only (D200).
**Goal:** anyone (Mohit, this agent, another AI) finds a thing by its name:
- every definition sits in one catalog folder;
- the shared engine sits in one folder;
- business features are grouped;
- tests follow the code;
- one map says where everything is.

**Nothing changes for users.**
**Checkpoint:**
- The tree of [group-6-plan.md](../group-6-plan.md) ("The new folder layout").
- `docs/structure.md` and a short `README.md` in each top folder.
- Every check is green after each move.
- The browser check of sprint 33's chain passes in the sample studio.
- `git log --follow` shows the history of moved files.
- No module computes a path to a data folder by itself.

## What Mohit will see at the end

1. In the editor: `backend/catalog/` holds all posts, workflows, forms, texts, steps and checklists. `backend/app/engine/` holds what every AI post runs on.
2. `docs/structure.md` lists every folder in one line, and the words: post, ability, tool, job, workflow, run, team, pack, catalog.
3. The app works as before.

## What was checked in the code (2026-12-21)

| Finding | Where | Task |
| --- | --- | --- |
| Eight data folders come from settings in `app/config.py`, which `.env` can change (`ROLES_DATA_DIR`, `TEMPLATES_DATA_DIR`, `BUILDER_DATA_DIR`, `HIRING_DATA_DIR`, `PLAYBOOKS_DATA_DIR`, `SCENARIOS_DATA_DIR`, `CREDITS_DATA_DIR`, `SKILLS_DATA_DIR`) | `backend/app/config.py:133-140`; `MODELS_DATA_DIR` at `:29` | S35-01 |
| About 12 modules build their own path with `Path(__file__).resolve().parents[2] / "<x>_data"`; **this breaks when a module moves deeper** | `app/abilities/checks.py:13`, `forms.py:15`, `lists.py:89-104`, `app/core/guide.py:15`, `sentences.py:13`, `app/services/list_check.py:35`, `person_words.py:16`, `posts.py:41`, `recipes.py:26`, `app/gateway/routes.py` | S35-01 |
| 15 data folders at `backend/` | `abilities_data` … `templates_data` | S35-02 |
| `app/services/` has 77 modules: the engine mixed with business features | `backend/app/services/` | S35-03, S35-04 |
| `app/core/` mixes engine contracts (`tools`, `receivers`, `employee_spec`, `playbook`, `packs`) with small helpers and security | `backend/app/core/` | S35-03, S35-05 |
| 163 test files in one flat folder | `backend/tests/` | S35-06 |
| 55 loose components next to 10 folders | `frontend/src/components/` | S35-07 |
| A queue named `background` for the tick already exists | `app/config.py:229` | (sprint 37) |

## How to move safely

- **First make paths independent of where a module sits (S35-01). Only then move anything.**
- Use `git mv`, so history stays.
- A rewrite script in the scratchpad (not committed) maps each old dotted name to its new one. It rewrites:
  - `from x import`, `import x`, and `from app.services import a, b`, split when `a` and `b` go to different folders;
  - **strings** holding a dotted name, such as `monkeypatch.setattr("app.services.triggers.x", ...)`, `mock.patch(...)`, and Celery or SpecTree names.

  After it: `ruff check --fix`, `ruff format`, then all tests.
- **One area per commit, all checks green before each commit.** A move never changes behaviour. A wanted change waits for its own task.
- `__init__.py` files of new folders stay empty, so that no import order changes.
- Database table and column names never change.

## Tasks

### S35-01 One helper for the catalog (P0, 4 h) — done 2026-12-21 (the helper finds the folders; no module builds its own path)

1. Add `backend/app/engine/catalog/paths.py`, the first file of the engine folder:
   - `CATALOG_DIR`: from the setting `CATALOG_DIR`, by default `backend/catalog`;
   - `catalog_dir(name) -> Path`: refuses names it does not know;
   - `catalog_file(name, *parts) -> Path`.
2. Replace every path built by hand. To find them, search for `_data` and `parents[` in `app/`, `tests/`, `wsgi.py`, `.github/` and the Dockerfile.

   For the eight `*_DATA_DIR` settings, either:
   - keep each setting and make its default `catalog_dir(...)`, when tests override it; or
   - replace it with `CATALOG_DIR`, changing the tests in the same commit.

   Search `tests/` for each setting name before choosing.
3. Commit with all checks green, **before any folder moves.**

### S35-02 The catalog folder (P0, 3 h) — done 2026-12-21 (15 folders in `backend/catalog/`, 2617 tests pass)

`git mv` the data folders into `backend/catalog/`, with these new names:

| Old | New |
| --- | --- |
| `roles_data` | `catalog/agents` |
| `abilities_data` | `catalog/abilities` |
| `playbooks_data` | `catalog/workflows` |
| `forms_data` | `catalog/forms` |
| `texts_data` | `catalog/texts` |
| `steps_data` | `catalog/steps` |
| `checklists_data` | `catalog/checklists` |
| `builder_data` | `catalog/company` |
| `templates_data` | `catalog/templates` |
| `skills_data` | `catalog/people_skills` (skill packs for people, not AI abilities) |
| `hiring_data` | `catalog/hiring` |
| `talk_data` | `catalog/talk` |
| `scenarios_data` | `catalog/scenarios` |
| `models_data` | `catalog/models` |
| `credits_data` | `catalog/credits` |

Then:
- update the helper's names;
- update `Dockerfile` and `.dockerignore`;
- update the docs and the comments that name the old folders;
- write `backend/catalog/README.md`: what each folder holds, and which loader reads it.

All checks green; one commit.

### S35-03 The engine folder (P0, 8 h, Opus helper for the order of moves) — done 2026-12-21 (commits S35-03a to d)

Move each module to `backend/app/engine/`:

| From | To |
| --- | --- |
| `app/runtime/agent.py`, `gate.py`, `steps.py`, `data_rule.py`, `model_list.py` | `app/engine/` (same names) |
| `app/services/execution.py`, `delegation.py`, `tick.py`, `running.py`, `recipes.py` | `app/engine/` (same names) |
| `app/services/triggers.py` | `app/engine/dispatcher.py` |
| `app/services/playbooks.py` | `app/engine/workflows.py` (the names inside change in sprint 36) |
| `app/services/playbook_files.py` | `app/engine/catalog/workflow_files.py` |
| `app/core/playbook.py` | `app/engine/catalog/workflow_doc.py` |
| `app/core/employee_spec.py` | `app/engine/catalog/employee_spec.py` |
| `app/core/tools.py` | `app/engine/tools/registry.py` |
| `app/core/receivers.py` | `app/engine/tools/receivers.py` |
| `app/core/packs.py` | `app/engine/packs.py` |
| `app/abilities/` | `app/engine/abilities/` |
| `app/gateway/` | `app/engine/gateway/` |

- Each row, or a few rows together, is one commit with all checks green.
- `app/runtime/` disappears once it is empty.
- Write `app/engine/README.md`: the shared engine, every part in one line ("the universal agent": dispatcher, agent loop, workflow runner, permission gate, record of steps, abilities, tools, models).

### S35-04 Business services by area (P0, 6 h) — done 2026-12-21 (five folders, one commit each)

`app/services/` gets five folders. The starting map:

| Folder | Modules |
| --- | --- |
| `accounts/` | admin_access, admin_log, agreement, app_settings, control_room, data_delete, data_export, error_log, health, invitations, owner_logins, profile, users |
| `company/` | attendance, builder, building_blocks, companies, company_profile, employees, first_steps, hiring, job_offers, org, people, people_work, posts, samples, skill_packs, specs, team_plan, templates |
| `work/` | approvals, asking, budgets, credits, drafts, job_card, job_feedback, live_status, model_level, owner_limits, policies, ready_answers, task_history, tasks, trust, use |
| `talk/` | briefs, chat, conversations, desk, insights, notices, overview, period_report, person_words, talk, wishes, writing, writing_money |
| `records/` | contacts, files, finance, forms, importing, ledger, list_check, lists, receivables |

- **The rule for a module that fits badly:** it goes where most of its callers are. If two places are equal, it stays where the map puts it.
- Write down every change to the map in `docs/structure.md`.
- One folder per commit, all checks green.
- A `README.md` in `app/services/` with one line per folder.

### S35-05 core/ keeps only small helpers (P1, 2 h) — done 2026-12-21

- `auth.py`, `passwords.py`, `login_guard.py`, `register_guard.py` and `common_passwords.txt` move to `app/core/security/`.
- What stays in `core/` is small and shared: money, words, dates, names, sentences, writing, fact check, pagination, errors, transaction, redis, scope.
- A module that only one area uses moves to that area.
- Write `app/core/README.md`.

### S35-06 Tests follow the code (P1, 4 h) — done 2026-12-21 (2619 tests before, 2619 after)

1. Make the folders `tests/engine/`, `tests/services/` (with the five areas), `tests/packs/`, `tests/api/`, `tests/cli/`, `tests/core/` and `tests/workforce/`.
2. Move each test file next to the code it tests, judged by the main module it imports. File names stay unique. `conftest.py` stays at `tests/`, and a folder gets its own `conftest.py` only when that helps.
3. Check that `pytest -n 4` finds the same number of tests as before, and write both numbers in the report. Update the CI paths, if any.

### S35-07 Frontend components by area (P1, 4 h) — done 2026-12-21 (843 tests, build ok)

1. Each of the 55 loose components goes into the folder of the area that uses it. Use the existing folders (`builder`, `clients`, `office`, `people`, `talk` and the others) and add new ones where needed: `common/` for components used in three areas or more, `control/`, `money/`, `stock/`, `team/`.
2. Update the imports. `npm run lint`, `npm test` and `npm run build` are green before each commit.
3. Write `frontend/src/README.md`: views, components by area, api, stores, composables, lib, i18n.

### S35-08 Scripts (P2, 1 h) — done 2026-12-21

`git mv` the CI check scripts kept in S34-09 from `.github/` to `scripts/checks/`, and update `ci.yml`. `.github/` keeps only `workflows/`.

### S35-09 The map (P0, 3 h) — done 2026-12-21

1. `docs/structure.md`:
   - the tree, one line for each folder;
   - the words (copy the table of the group plan);
   - "where to put a new …": post, ability, tool, job, workflow, form, text, pack, page, test;
   - the moves of this sprint, old → new, for anyone who reads an old board.
2. `README.md` (root): a short section "Where things are", with a link to the map.
3. `AGENTS.md` and `plan/conventions.md`: one line each, "read `docs/structure.md` before adding a file". Update the paths named in `plan/conventions.md` and `plan/post-recipe.md`.

### S35-10 Checks and report (P0, 2 h) — done 2026-12-21

- The checks as in S34-12, the browser check of sprint 33's chain, and no new error row.
- `plan/reports/sprint-35-report.md` with the number of tests before and after (equal) and the final map of moves.
- Update the board, roadmap, backlog and README.
