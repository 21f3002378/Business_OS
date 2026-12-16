# Sprint 26 report: a desk for each employee

Built on 2026-12-16 on branch `sprint-26`. Nothing pushed.

## What is new

- Every employee, AI or person, has a page: **Open the desk**, on the employee panel and under each name in the list of the office (`/office/employee/<id>`).
- At the top: name, title, AI or person, department, boss, status, and (owner only) the AI use or credits of this month.
- **Work:** what is open, what is finished, a search by title, "Show more".
- **With {boss}:** what the employee was given, what it reported, where it got stuck, what it asked the owner. Each line opens the piece of work.
- **With the team:** what it passed on and the answers.
- **Job:** what it does, may do, does not do, and what no AI employee may ever do here.
- **What the AI did** (owner only): calls and tokens of the month, and the pieces of work, each with its steps in the task drawer.
- A staff login opens its own desk and the desks of the people below it. Any other desk answers 404.

## How it is made

- `backend/app/services/desk.py` reads tasks and requests only. No line without a saved row behind it. Nothing is written and no model is called.
- `GET /api/v1/companies/<id>/members/<member_id>/desk`; the task list got `q` (search by title, inside the company).

## Different from the board

- A finished result opens as its document in the task drawer (one click), not inline on the desk. The trace of a call is in the same drawer.
- The chart reaches the desk through the employee panel; there is no separate entry in a node menu.
- "Give work" on the desk opens the employee panel in the office, where the existing buttons are.

## Checks

- Backend: `ruff check`, `ruff format --check`, full `pytest -n 4` (see the commit).
- Frontend: lint, 758 tests, build.
- Real browser, sample company, 1366 and 390 wide: the desk opens, no page errors, no sideways scrolling (one overflow on the phone was found and fixed).
