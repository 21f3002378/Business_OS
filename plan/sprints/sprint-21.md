# Sprint 21: Ready to show

**Status:** built locally on 2026-12-16 on branch `sprint-21` ([review of group 3](../reports/group-3-review.md)); earlier: planned in detail on 2026-12-15 (group 3); checked again on 2026-12-16 against the code of the branch `sprint-17`. It takes back the part "Models" of the
control room, which sprint 17 left out (S21-06). The old draft "The competition" needed Mohit, real owners and
rehearsals with people; those parts (the video, the pitch, five rehearsals, the rules of the competition) move to the next group (D108, D129). What stays can be done by the
agent alone. The questions below are answered (D131). Waiting for Mohit's yes to the plan of sprints 18 to 21.
**Need:** must. **Size:** about 25 hours. **Ready by, at the latest:** Thursday, 25 February.
**Branch:** `sprint-21`, from `sprint-20`. At its end everything is tested, all branches are pushed at once, and `sprint-21` goes into `main` when CI is green (D130).
**Goal:** the app of sprints 9 to 20 can be shown at any time without fear, from a fresh start, and everything is tested, pushed and in `main`.
**Checkpoint:** `flask demo-fresh` twice in a row, each under two minutes; the demo script played twice without a mistake, on a laptop and on a phone width; all checks green;
CI green on `main` after the merge.

## What you will see at the end

1. **One command for a fresh start:** sample companies with records up to today (a candle studio, a service firm, a software firm), and a login for the demo.
2. **The demo script** (about eight minutes) from a sentence to a company, the team you choose, Aditi without and with the AI, the job card, the software team, the chat, Hindi,
   payments in parts, credits and the control room.
3. **Plan B written down and tried:** no internet, the AI does not answer, the worker stops.
4. **Honest answers** to hard questions, each with the place in the app to show it.
5. In the control room, **all companies** of all owners (names and kinds only), and **the models**: which file is in use, each model with its price, and the use of the
   last 30 days by model and level.
6. The **review of group 3**, a list of what Mohit should try (60 minutes at most), and the prompt for the next group.

## Questions, with my recommendation

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | **The video, the pitch and the rehearsals with people** | Next group, with Mohit, after the deployment and the demo with the owners. They need real use to show |
| 2 | **Merge into `main`** | After all checks and green CI on `sprint-21`, as Mohit asked (D130). This also brings sprints 14 and 15 and the plan into `main` |
| 3 | **The small card that can lie over a desk in a full office** (seen on 2026-12-15) | **Leave it.** The office stays as it is (D128); it goes to the backlog for Mohit to decide |

## What was checked in the code (2026-12-15)

| Finding | Where | What it means |
| --- | --- | --- |
| Samples and histories exist as commands: `seed-sample EMAIL --template`, `load-scenario EMAIL --scenario --days --seed --until` | `backend/app/cli/__init__.py:46`, `app/cli/scenarios.py:53`, `backend/scenarios_data/` | `demo-fresh` puts them together; a software firm scenario is added in JSON |
| The control room lists owners, not all companies | `services/control_room.py:237` (`owners`) | S21-06 |
| CI runs on every push: backend (ruff, pytest), frontend (lint, test, build), the production image | `.github/workflows/ci.yml` | The pushes at the end start it for each branch |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S21-01 | Plan | Mohit's answers; what sprints 16 to 20 left open, sorted: now, backlog, no | Each point with a reason | 1 |
| S21-02 | Infra | **`flask demo-fresh EMAIL`:** archives the demo login's old **sample** companies and makes new ones with records up to today | Twice in a row within two minutes; it can never touch a real company (tests) | 4 |
| S21-03 | Review | **The demo script** in `plan/demo-script.md`, about eight minutes, played by the agent on a laptop and a phone width | Played twice without a mistake | 3 |
| S21-04 | Review | **Plan B, tried:** no internet (the AI does not answer: the work goes on in plain words), the stand-in models for a demo without any AI (`MODEL_ROUTES_FILE=fake_routes.json`), the worker or Redis stops (what the page says) | Each tried once, written in the demo script | 2 |
| S21-05 | Review | **Hard questions, honest answers** (`plan/honest-answers.md`): "What stops it from doing something stupid?", "Who pays if it is wrong?", "What does the AI see?", "How is it different from other AI employee apps?" | Short answers, each with a place in the app; only claims that stand in our documents | 2 |
| S21-06 | Full stack | **All companies and the models in the control room** (left from S15-13 and S17-04). Companies: name, kind, owner, sample or real, created; no records of the business. Models: the routes file in use, each model with its price for a million words, the levels, and `control_room.by_model(30)` with the level; never a key or an address with a key | Admin only (the test of sprint 13 covers the new routes); a test finds no key on the page | 4 |
| S21-07 | Review | **The repository in order:** root `README.md` (how to run, what is in it), `plan/README.md` status, no names of owners, no keys, no recordings (a search by hand and with `git grep`) | Looked through once | 2 |
| S21-08 | Tests | **Everything tested (D130):** backend `ruff check . && ruff format --check . && pytest -n 4`; frontend `npm run lint && npm test && npm run build`; migrations from an empty database to the newest and one step down and up; the demo played; the browser check in "smoke" mode | All green; the numbers in the report | 3 |
| S21-09 | Review | **Review of group 3** (`plan/reports/group-3-review.md`), the list of what Mohit should try (at most 60 minutes), the demo script, the prompt for the next group (`plan/prompt-group-4.md`) | Mohit can try it alone | 3 |
| S21-10 | Infra | **Push and merge (D130):** push `plan-group-3` and `sprint-16` to `sprint-21` at once; wait for CI on `sprint-21`; if green, merge `sprint-21` into `main` and push `main`; CI on `main` green | CI green on `main`. If anything is red, nothing is merged: repair, test again, push again | 1 |

## How to build the command for a fresh start (S21-02)

`app/cli/demo.py`, command `demo-fresh EMAIL` (registered like the others): makes the login if it is missing (as `create-user`, the password typed by Mohit, never printed or
saved); archives only companies of this login with `is_sample = True` (a test makes a real company for the same login and checks it is untouched); makes three samples with
records up to today through `load-scenario` (candle studio, service firm, and a new `software_firm` scenario in `scenarios_data/`, JSON only); prints the names, never a
password. Tests: twice in a row gives the same set; a real company is never touched; an unknown e-mail without a password is refused.

## What we may say, and what not

| Yes | No |
| --- | --- |
| "We read 265 stories of owners from 43 industries before we wrote code" | "Validated with hundreds of owners" |
| The result of our measurement, with the number of cases | "99 percent right", without a number of cases |
| "A quote costs us 6 paise of AI" (with Claude Haiku 5.5) | Income that nobody has paid yet |
| "Two owners tried it and gave 3 and 4 of 5" | "Two owners used it for four weeks", until it has happened |

## Order of building

S21-01, S21-02, S21-06, S21-03, S21-04, S21-05, S21-07, S21-08, S21-09, S21-10.

## Cut first

Nothing of S21-02, S21-08 and S21-10. Anything else only with Mohit's yes (D131); if he agrees: the control room list, then Plan B with the worker.

## Not in it

New features. The video, the pitch, rehearsals with people, the rules of the competition (next group). The deployment and the first days of the owners (D118, next group).
