# Sprint 13 report: control room and credits

**Sprint:** 13 of 21, 2026-12-15. Board: [sprints/sprint-13.md](../sprints/sprint-13.md). Branch `sprint-13` (from `sprint-12`), not in `main` yet.
**Goal:** Mohit sees how the whole app is doing and what each owner uses, and an owner pays for work with credits.
**Checkpoint:** the credits of an owner run out, the AI employees stop with a clear message, the owner asks for more, Mohit presses "Paid, add credits", and the waiting work goes on by itself.

## Result in one paragraph

There is a **control room** at `/control-room`, only for a login that you make an admin with a command on the server (`flask --app wsgi make-admin <email>`:
it shows a picture for your authenticator app in the terminal, once). After your password you also type the code of the app; a code works once.
Everybody else, also an owner or an admin without the code, gets **404, the same as for a page that does not exist**. It shows owners, companies (real and sample), AI employees,
people, work done and failed today, AI calls, tokens and cost (today, this month, by day, by kind of work, by model), and a red or green light "does everything run".
For each owner it shows credits used and left, and "Paid, add credits". **Credits** are built and **off until you switch them on** in Settings:
one wallet for each owner, entries only added, price booked when work at the top starts, given back when the work ends without a result, and waiting (with a clear message) when there are not enough.

## What was done

| Task | Result |
| --- | --- |
| S13-02 admin | Role `admin` by command only; `admin_only` on every address below `/api/v1/admin` (a test walks them all); an admin log row for every change |
| S13-03 numbers | `services/control_room.py`, the only file that counts over all companies (a sentence in `conventions.md`); a test looks for names of customers, stock, titles, amounts and phone numbers in every answer |
| S13-04 pages | One dark page: Everything, Owners, Settings, Log; 30 days as bars with a table; works on a phone |
| S13-05 | Red or green light with the reasons (database, Redis, the tick older than two minutes, work ready for more than 10 minutes, failures of today) |
| S13-06 | Four settings (credits on, free credits at the start, calls a day for each owner, a notice for everybody that every page shows); each change is in the log |
| S13-07 | A limit of AI calls a day for each owner (also in the wallet row), so one owner cannot use up the day for everybody |
| S13-08 | `services/credits.py`: hold, give back, add, wake; prices with a date (first ones in `credits_data/prices.json`); two workers at the same time cannot spend the same credits (test with threads), delivered twice costs once, ten waiting and credits for five |
| S13-09, S13-10, S13-11 | `/wallet`, the price on the buttons of an employee ("Prepare a restock · 10 credits"), "N credits" at the top (amber when a fifth is left), "Ask for credits", work that waits shows in "Needs you" |
| Helper (Opus 5.5) | Found 8 problems in the control room and the credits book; all fixed, each with a test: no limit on wrong codes (now 5 wrong codes lock for 15 minutes), rejected work given back in full, the "code given" mark surviving a logout or another user, no token check on writes, 405 and OPTIONS showing the room exists, refunds in one big transaction, waking work that cannot be paid, the log written outside the credits transaction |

## Moved to the backlog (not done)

Inviting owners and new passwords for owners by link, blocking a login, six pages in place of one, settings for limits and the AI file, "does everything run" per queue, (the rate limit for the code is done: 5 wrong codes lock it for 15 minutes).
All in [backlog.md](../backlog.md). Credits stay **off** after this sprint: switch them on in Settings when you want to see prices.

## Checks

Tests: backend 1921 passed (1 skipped), frontend 494 passed, lint and build clean. No browser play for this sprint; the API tests cover the credits and the control room.
