# Sprint 24: Hindi on every page

**Status:** planned on 2026-12-16 (group 4, [plan](../group-4-plan.md)). Check it again against the code of `sprint-23` before building.
**Need:** should. **Size:** about 42 hours. **Ready by, at the latest:** Tuesday, 29 December. Then **stop 1** (see the end).
**Branch:** `sprint-24`, from `sprint-23`. Local commits only (D146).
**Goal:** a login that chose Hindi reads every owner and staff page in Hindi: the pages, the drawers, the cards, the start of a company, the rules and the states of work.
The control room stays English (D131, D136).
**Checkpoint:** a test mounts every page of the list below in Hindi and finds no English word of `en.json` left (names, numbers and the words that stay English excepted);
the browser check opens each page in Hindi at the phone width without a broken line; Mohit or a Hindi reader has the list to read.

## What you will see at the end

1. Every page in Hindi after the switch in the account menu: Home, Office (rooms, chart, list, the card, the panel, the desk later), Chat, Money, the report, Stock,
   Clients, Control (decisions, rules, team, this company, wallet, use), My work, the start of a company, first steps, the import, login, registration and joining.
2. The names of the twelve departments, of the posts and of the states of work in Hindi (the names saved in a company stay; the page shows the Hindi name of the same key).
3. Messages of the server in Hindi where a message has a fixed code and no name inside; the others stay English.
4. The line of sprint 22 ("some pages are still in English") goes away.
5. `plan/reports/hindi-to-read.md`: page by page, the English and the Hindi side by side, for a person to read once (about 30 minutes).

## What was checked in the code (2026-12-16)

| Finding | Where | What it means |
| --- | --- | --- |
| A small `t(key, values)`; a missing Hindi key falls back to English; a test checks that every English key has a Hindi one and that no English word is in a Hindi text | `frontend/src/lib/i18n.js`, `frontend/src/i18n/en.json`, `hi.json` (58 keys), `frontend/tests/lib/i18n.test.js` | No library (sprint 20, question 3; D131); the files grow |
| 8 of 125 screens use `t()`; a first count finds about 780 fixed English texts in templates and scripts, more in `lib/*.js` (labels, states, decisions, requests, menu) | `frontend/src/views`, `components`, `lib` | Sprint 24 moves them page by page |
| A page in Hindi is tested by mounting it and looking for English words | `frontend/tests/views/MyWorkHindi.test.js` | The same test for every page |
| The server sends errors as `{"error": {"code", "message"}}`; about 135 different codes | `frontend/src/api/client.js:33-41, 116-120`; `grep -rhoE 'code="[a-z_]+"' backend/app` | A Hindi text for a code without names; the English message stays as the fallback |
| Departments, posts and rules have keys (`departments.key`, `members.role_key`, policy keys) | `backend/app/models/org.py:29-31, 43` | The page shows `departments.<key>` and `posts.<key>` from the words files |
| Sentences saved by the server (reasons of a task, cards, the talk) are written when they happen; the talk and the writing card are already in Hindi when the sentence was Hindi | `backend/app/core/sentences.py`, `backend/talk_data/sentences.json` | They stay as they were written; the page says so once |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S24-01 | Plan | Board checked against `sprint-23` | Changes written | 0.5 |
| S24-02 | Frontend | **A finder and a guard:** a script that lists every fixed English text of a page, and a test for every page in Hindi | The test fails today on every page outside the first eight | 4 |
| S24-03 | Frontend | **Office:** rooms, chart, list, the card on a desk, the employee panel (Work, Job, the job card, trust, level, skills), the task drawer, the result views | The page test passes in Hindi | 8 |
| S24-04 | Frontend | **Chat, Clients, Money, the report, Stock** | The page tests pass | 9 |
| S24-05 | Frontend | **Control:** decisions, rules (with "what runs by itself"), team, this company, wallet, use; the request cards that are not translated yet | The page tests pass | 7 |
| S24-06 | Frontend | **The start:** describe, questions, the proposal, first steps, import, login, registration, joining, the page "not found" | The page tests pass | 6 |
| S24-07 | Full stack | **What the server says:** error codes, department and post names by key, rule names by key, the states of work | A list test: every code in `hi.json` exists in the server code; names by key on the pages | 5 |
| S24-08 | Review | `plan/reports/hindi-to-read.md`; the line of sprint 22 removed; the browser check in Hindi at the phone width | Nothing breaks; the list is complete | 1.5 |
| S24-09 | Review | Report, board, demo script, backlog; all checks; **stop 1**: the review of the stop, the list to try, then ask Mohit | All green | 1.5 |

## How to build each task

### S24-02 A finder and a guard

1. `frontend/scripts/find-texts.mjs` (not part of `npm test`): for a `.vue` or `.js` file it lists the fixed English texts outside `t()` (text between tags, `label`,
   `placeholder`, `aria-label`, `title`, `header` attributes, strings in scripts that start with a capital letter and have a space). It helps; it does not decide.
2. `frontend/tests/views/HindiPages.test.js`: for each page of a list (one entry per view and per drawer), mount it with the session's language `hi`, the stores filled with
   the fixtures of `frontend/tests/plans.js` and `helpers.js`, and look for any English word of `en.json` in the rendered text (the way `MyWorkHindi.test.js` does). A small
   list of words that stay English (BusinessOS, AI, UPI, GST, PDF, CSV, WhatsApp, the names of people and companies, numbers) is allowed.
3. The keys: one block per page in both files (`office.*`, `chat.*`, `money.*`, ...); shared words in `common.*` (Save, Cancel, Close, Back, Yes, No, Loading).

### S24-03 to S24-06 The pages

For each page: run the finder, move every fixed text into `en.json` with a key, write the Hindi in `hi.json`, use `t()` in the template and the script, run the page test.
Keep the Hindi plain and short, as a shop owner speaks (the words of the talk in `backend/talk_data/sentences.json` show the tone). Long words must wrap (`overflow-wrap:
anywhere` where a word does not fit at 390 px). Numbers and money stay in the Indian format. `lib/*.js` labels (`tasks.js` states and sentences, `peopleWork.js`,
`decisions.js`, `requests.js`, `labels.js`, `menu.js`) also go through `t()`; their tests get a Hindi case each.

### S24-07 What the server says

1. `frontend/src/api/client.js`: when an `ApiError` is made and the login's language is Hindi, the message is `t('errors.<code>')` if `hi.json` has that key, else the English
   message. Only codes whose English message has no name or number inside get a Hindi text (the finder lists the `code=` and the message of each raise:
   `grep -rn 'code="' backend/app`).
2. Departments and posts: the pages show `t('departments.<key>')` and `t('posts.<role_key>')` when the key is known, else the saved name. A company's own names (a post for
   a person with an own title, the company name, employee names) stay as they are.
3. Rules: the names of the rules by policy key; an owner's own lines on a job card stay as written.
4. A test: every `errors.<code>` key in `hi.json` exists as a code in the backend (a list made by a small script in the test, reading the Python files).

### S24-08 The list for a reader

`plan/reports/hindi-to-read.md`: one table for each page (key, English, Hindi), and the words that stay English with the reason. **No name of an owner, no business record**:
only the texts of the pages.

### S24-09 Stop 1

1. All checks (backend `ruff check . && ruff format --check . && pytest -n 4` in the background; frontend `npm run lint && npm test && npm run build`; migrations from an empty
   database to the newest and one step down and up; the browser check `smoke` and `bugs` at both widths).
2. `plan/reports/stop-1-review.md`: what sprints 22 to 24 brought, each checkpoint with its result, what the agent decided on the way, what was left out, what the AI cost,
   and **a list for Mohit to try (at most 60 minutes)**: where to click and what should happen.
3. **Ask Mohit** before anything is pushed (D146): "Everything is green. May I push `plan-group-4` and `sprint-22` to `sprint-24` and, when CI is green on `sprint-24`,
   merge it into `main`?" Nothing is pushed or merged before his yes. Then the demo with the owners (6 to 8 January) runs on `main`.

## Order of building

S24-01, S24-02, S24-03, S24-04, S24-05, S24-06, S24-07, S24-08, S24-09.

## Cut first

Only with Mohit's yes: S24-06 (the start pages, then the import first), then the error messages of S24-07.

## Not in it

The control room in Hindi. Sentences saved before the switch. A third language. A person's reading of the list (Mohit's step, about 30 minutes).
