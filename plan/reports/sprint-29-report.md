# Sprint 29 report: repairs from the stop 2 review

Built on 2026-12-17 on branch `sprint-29`.

## What was repaired

- **Chat 500 (P0):** the owner's line is saved first, the answer to a mention in its own step. A quick second question is kept and gets its sentence. The chat page shows a send error next to the text box.
- **Empty ready-made sample (P0):** a sample company now gets its team, made-up records and chat lines (`services/samples.py`), the same as `demo-fresh`.
- **Secrets (P0):** a request for card numbers, bank accounts, passwords and the like is refused before any AI call, with a clear sentence; "PIN code" (postal) is not refused by mistake.
- **Covered buttons (P0):** below 80rem the Aditi window starts closed and closes when the page changes; the page has room under it; the first Control tab can be reached on a phone. Scan at four sizes, ten owner pages: 0 covered, except the drawing of the office (left, D128).
- **Task X (P0):** not reproduced at four sizes; the two buttons both named "Close" now have their own names ("Close this task", "Close this card").
- Posts stand under the head of their department; staff see no "Open the desk" and no useless advice; people's work can be started from Home and from a person's desk; days late are counted from today everywhere; `/control/lists` goes to Lists; small words (Analyst, example lines, "Try it first" remembered, plural words).
- **Hindi:** "Who owes you" now reads "किससे पैसे लेने हैं"; dates ("18 दिसंबर") and times ("सुबह 9:10 बजे") and job titles in brackets are in Hindi; about 100 new labels. Money words are to be read first in `plan/reports/hindi-to-read.md`.

## Not reproduced
- Login pressed twice sends one request; "Throw away" removes the draft, also after reload.

## Not done
- S29-10 (the budget shown in the running app): cut first, as planned. The budget is proven by tests.

## Checks (2026-12-17)
- Backend: ruff clean, 442 files formatted, `pytest -n 4`: 2436 passed, 2 skipped (no `pg_dump` here; one scenario that does not apply).
- Frontend: lint clean, 796 tests passed, build good.
- No new database migration in this sprint.
- Real model (Claude Haiku 5.5), `check-team`: 20 of 20 goals right, $0.0038.

## For the next look
- Try again the 15 steps of the review at laptop size. The old "desktop" was a small screen (640x400 real pixels).
