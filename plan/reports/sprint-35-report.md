# Sprint 35 report: One folder layout

Built on 2026-12-21 on branch `sprint-35` (from `sprint-34`). Local commits only (D200). Commits name Opus 5.5 as
co-author (D204). The map is [docs/structure.md](../../docs/structure.md).

## What was built

- **S35-01, one helper for the catalog.** `app/engine/catalog/paths.py` (`catalog_dir`, `catalog_file`) is the only file that knows where the data
  folders are. 13 modules and 17 test files that built their own path now ask the helper. The eight `*_DATA_DIR` settings keep their names (tests
  override them) and default to the helper. A new test fails if any code builds a path to an old `*_data` folder.
- **S35-02, the catalog folder.** The 15 `*_data` folders are in `backend/catalog/` with plain names (`git mv`, history kept). `backend/catalog/README.md`
  says what each holds and which module reads it. Dockerfile and `.dockerignore` needed no change (they copy `backend/`).
- **S35-03, the engine folder.** In four commits (a to d): spec, workflow doc, tools, receivers and packs; then the gateway, the agent loop and the
  abilities (`app/runtime/` is gone); then execution, delegation, workflows, dispatcher, tick, running and recipes. `triggers` is now `dispatcher`,
  `playbooks` is now `workflows` (the names inside change in sprint 36). `app/engine/README.md` has one line for each part. An Opus 5.5 helper gave
  the order of moves and the hazards (empty `__init__` files, lazy imports, strings the rewrite would miss); I followed it.
- **S35-04, services by area.** `app/services/` has five folders: `accounts/` (13 modules), `company/` (18), `work/` (16), `talk/` (13), `records/` (9),
  and a README. I changed no module's place from the map in the board.
- **S35-05, core.** Logins and guards (`auth`, `passwords`, `login_guard`, `register_guard`, `admin`, the common-passwords list) are in
  `app/core/security/`. `reading.py` was used only by the workforce and moved there. `app/core/README.md`.
- **S35-06, tests follow the code.** `tests/engine`, `tests/services/<five areas>`, `tests/packs`, `tests/api`, `tests/cli`, `tests/core`,
  `tests/workforce`; the helpers (`crew.py`, `shop.py`, ...) and `conftest.py` stay in `tests/`. A file went where its imports point most; where they
  point nowhere I chose by its name. The test folders are on pytest's path, so one test file can still import another by name.
- **S35-07, frontend.** The 55 loose components are in `components/<area>/`, with new folders `common/`, `control/`, `money/`, `stock/` (no `team/`: no
  component needed it). `frontend/src/README.md`. The component tests stay in `tests/components/` (the board did not ask to move them).
- **S35-08, scripts.** The six CI check scripts and `browser.py` are in `scripts/checks/`; `ci.yml` and their own comments are updated; `.github/` keeps
  only `workflows/`.
- **S35-09, the map.** `docs/structure.md`: the tree, the words, "where to put a new ...", and the moves old to new. README, AGENTS.md,
  `plan/conventions.md` and `plan/post-recipe.md` point to it or use the new paths.

## Checks

| Check | Result |
| --- | --- |
| Tests found by `pytest` | **2619 before, 2619 after** (2617 passed, 2 skipped, both before and after) |
| Backend `ruff check`, `ruff format --check` | clean |
| Backend `pytest -n 4` | 2617 passed, 2 skipped (last full run on `S35-06`; the commits after it change only docs, scripts and frontend files) |
| Frontend `npm run lint`, `npm test`, `npm run build` | clean; 843 tests in 90 files (the same as before); build ok |
| Migrations | none added; `test_migrations.py` (empty database, one step down and up) is in the full run and passes |
| Import of every module in `app/` | each area commit was checked by importing all modules, with no error |
| Browser (Edge, Flask on 5000, 1366x700 and 390x844) | clients, this-company, chat and office pages: all ok on the sample studio |
| Errors table | 4 rows before, 4 rows after |

## What did not go smoothly (said plainly)

- **Not every commit of S35-04 had a full test run.** The first (`accounts`) did, and it found one test that read a file path. For the other four areas
  I ran lint, an import of every module and the rules, packs and runtime tests per commit, and one full run on the last one. It found one more test with
  a hard-coded path (`test_building_blocks`), fixed in the next commit. So the history has one commit in between that is not green on that one test.
- **Two bad commits were thrown away before they were final.** My rewrite script had two faults: it moved a package into a file named `x.py`, and it
  rewrote a name twice when a module and its new folder had the same name (`talk`). I reset those local commits (nothing was pushed) and redid them.
- **Two of my own test runs overlapped** and one left a lock in `businessos_test`; 113 tests failed and 693 errored from it. I stopped my two stray test
  processes by their process id and ran the suite again alone: 2617 passed.
- **The sample studio could not be made again on this check.** `demo-fresh --template studio` stopped with "no questions to send": the check login had
  used its 300 AI calls of the day (the stand-in counts like a real model) after many sample runs today. Nothing is broken by the moves. I did not raise
  the limit (only measuring may, D75). The browser check ran on the sample that was in the database; I will make a clean one tomorrow, or after a fix
  (backlog: a stand-in call should not count against the day limit).

## Measuring cost

No post or ability was added, so nothing was measured. The cost of group 6 so far is still **$0.040 of $1**.

## Map of moves

The full old-to-new list is in [docs/structure.md](../../docs/structure.md), last section.
