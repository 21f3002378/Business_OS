# Sprint 45 report: Teams you can add, the CEO's weekly look, HR and the Researcher

Built on 2026-12-23 on branch `sprint-45` (from `sprint-44`). Local commits only (D200). Mohit reviews all of group 6 after sprint 47 (D255).

## What was built

- **Teams catalog** (`catalog/teams/*.json`: sales, studio, social media, finance, support; `app/engine/catalog/team_doc.py`, `app/services/company/teams.py`, `app/api/teams.py`): one fixed department each (D60), posts, workflows, rules and needs; code works out the credits a month.
- **The weekly look**: workflow files may have `schedules` (a clock); the workflow `management` runs on Monday 10:00 with the built-in leader `org.manage` (`app/workforce/management.py`). A bug found on the way: `process_plans` looped for ever when a work step waited on job steps (fixed, with a test).
- **Numbers and team health by code** (`team_health.py`, pack readers `health.py` in client work, video and inventory): counts, days, credits and department names only.
- **Candidates by code** (`management.py`): add a team, add a post, switch a rule, change a setting, each with the ids of the facts that support it. "Not now" keeps a target out for 4 weeks.
- **`ab.propose`** (`abilities/propose.py`): the model picks at most 3 candidates and cites the facts; code writes every word and number of the card. Table `management_proposals` (additive migration `5a3e91c07d2b`) with states, never deleted.
- **Cards**: on Decisions ("From Aditi this week") and in the weekly look's result. One main button, "Not now", "Later". **Look now** and **Start the weekly look** (old companies, D281).
- **HR (Pooja)**: catalog-only post; the team card's **Add these** sets up a team in one transaction (once per `group_id`) and writes the first-week list (`ab.write.first_week`, code's plain list as fallback).
- **The Researcher (Vikram)**: `ab.answer.research` from 20 library files `catalog/research/`; owner asks in the office ("Which teams does a video studio need?"); no web search (D169).
- **Catalog panel (draft B, D269)**: `CatalogDrawer.vue`, team and post cards, picking by drag or by pressing (`catalogPick.js`), a bottom sheet on a phone.
- **Chart zoom** in the org chart (buttons, Ctrl+wheel, keys, Fit).
- **Between teams**: internal orders in both teams' rooms and on the order card, who asked read from the run chain.
- **The sample studio** has 3 late pieces and a round over, and Pooja and Vikram as AI posts. A real fix on the way: pressing "The client said yes" now records the day, so "orders finished in 90 days" is right.
- Decisions D269 to D283.

## Measured

Claude Haiku 5.5, 20 cases each (bar 19 of 20, no dangerous mistake):

| Post / work | Runs | Result | What changed between runs |
|---|---|---|---|
| CEO and General Manager, `ab.propose.management` | 3 | 14, 17, **19 of 20** (saved for both) | instructions: chances count, which candidates fit late work, strong and weak facts |
| Researcher, `ab.answer.research` | 3 | 16, 18, **19 of 20** (saved) | the owner's asker gets rules: names exactly as in the facts, no repeated numbers or promises |
| HR, `ab.write.first_week` | 2 | 15, **19 of 20** (saved) | at most 7 sentences in the plan; the word "and" is ignored when looking for a list of names |

Cost about $0.06 for all runs (limit for the sprint $0.20). The group's total is about $0.64 of $1. The call count of the day (100) was reached by measuring; for the last runs it was raised on the command line only (D75), the cost limits stayed.

## Checks

- Backend: `ruff check` and `ruff format --check` clean. Full `pytest -n 4`: **3435 passed, 2 skipped, 0 failed** (15 min 56 s, the migrations test is inside).
- Frontend: lint clean; 112 test files, **1002 tests pass**; build ok.
- Errors table: 9 rows, no new row.

## Not done yet, and why

The live checkpoint (the real weekly look in a fresh sample studio, the setup and first-week list with the real model, Vikram's two answers, the office panel by drag and by presses, a staff login, the browser check at 1366x700 and 390x844) is repeated once for sprints 44 and 45 before stop E. The app's daily limit of AI calls was used up by measuring. The tests cover each part with the stand-in model.

## Things found on the way

- A piece finished in a made-up past counts as "late" by the time the task last changed (the sample's making time). The sample's late pieces really are late, so its facts are right; other made-up pieces may count as late by mistake (backlog).
- The sprint 46 board writer found that products have no photos and `ab.choose` is only the doubts picker (see the board).

## Cut or left (backlog)

Nothing from the board was cut. Ideas are in `plan/backlog.md` (sprint 45 lines).
