# Sprint 15 report: your data is yours, and the app can be watched (the part that needs no server)

**Sprint:** 15 of 21, 2026-12-15. Board: [sprints/sprint-15.md](../sprints/sprint-15.md). Branch `sprint-15` (on top of `sprint-14`), not in `main` (Mohit decides).
**Goal:** the owner can take all data away or delete it, bring in goods and prices from a table and undo it, the app tells us what breaks, and the code for the nightly copy, the notice
on the phone and speaking in a real company is written.
**What was left out on purpose (D118):** everything that needs an account, a key or money: the server (S15-02), the first run of the nightly copy on a server, UptimeRobot
(S15-04), the first day with owners (S15-11). **Nothing was ordered, nothing was paid, no account was made.** S15-10 (real phones) needs your phones and is not done.

## Result in one paragraph

On **This company** the owner can **download everything** (a zip with one spreadsheet for every kind of record, without the passwords and the talks of others) and **delete everything**
by typing the exact name of the company; one audit row with counts and no names stays. Under **Import** the owner can bring in **goods, stock, sellers and prices** from a table,
sees every line first, can bring the same table twice without doubles, and can **undo an import** while nothing was used or changed after it (goods and sellers are put away, a price goes back,
stock gets the opposite movement). Everything that breaks in the server is written to a list **without any text of the business**, an owner can press **Report a problem**, and the control room
has a tab **Problems**, a page for one owner with the companies, and a filter for the log. The **health check** now says whether the worker ticked. The **nightly copy** (`flask backup-run`)
is written and tested with a fake bucket. A **notice on the phone** ("Something waits for you in <company>", no amounts) is written and **off until the server has its keys**.
**Speaking and listening** work in a real company after the owner read where the sound goes and agreed; it can be taken back.

## Tasks

| Task | Result |
| --- | --- |
| S15-01, S15-02, S15-11 | **On hold** (D118): no prices accepted, nothing ordered |
| S15-03 | **Code done, not tried on a server:** `flask backup-run` makes the copy, sends it to an S3 bucket (settings `BACKUP_S3_*`), keeps the last 14, shows the time in the control room; the rule "a migration must be safe for the old version" is in `plan/conventions.md`; the steps are in `infra/deploy.md`. The test with the real `pg_dump` is skipped on this laptop (it is not on the path of the tests); the bucket is a fake |
| S15-04 | **Done without accounts:** table `errors` (route pattern, status, number, no text), written when the server breaks; health says `worker: ok/late`; the control room shows the time of the last copy and the list of problems. **Not done:** UptimeRobot, the two small test jobs in the queues, the last error of the AI service |
| S15-05 | **Done:** export (zip of CSV, a test reads each back), delete everything with the typed name, the page `MyData`; second exception from "records are never deleted" written in `plan/conventions.md` |
| S15-06 | **Done:** four kinds, look first, no doubles, undo (table `import_batches`, migration `e5b8c2d41f07`); lives in the inventory pack (`packs/inventory/bring_in.py`) because the core may not know a pack. **Different from the board:** the batch table lists the made rows instead of a column `import_batch_id` on every table; one place, one migration |
| S15-07 | **Code done, not tried on a phone:** manifest, icons 192 and 512, `sw.js` (shows the notice, opens the app), `pywebpush`, table `push_subscriptions`, switch "Tell me when something waits" on This company, job `businessos.send_notice` after a new request for the owner. Off until `VAPID_PUBLIC_KEY` and `VAPID_PRIVATE_KEY` stand on the server (you paste them) |
| S15-08 | **Done:** `speech-agreement` (text with where the sound goes, version 1), buttons check "sample, or agreed", log rows `company.speech_agreement_given` and `_withdrawn` |
| S15-09 | **Done without the picture:** "Report a problem" in the account menu, at most 10 a day, page without query, browser, the owner's words; the picture of the screen is **not** built (it could show business data, and it needs a library) |
| S15-10 | **Not done:** needs your phones |
| S15-12 | This report, the demo script (part 2g), the roadmap lines |
| S15-13 | **Done in a small way:** tab Problems, an owner on a page of his own with the companies and kinds of business, a filter for the log. Not done: a list of all companies over all owners |

## Security and safety

- `tests/test_every_route.py` still holds with the new routes: all answer 401 without a login. New routes are owner-only (import, export, delete, speech) or any login (report, push).
- The list of errors keeps the **route pattern** (`/companies/<uuid:company_id>/...`), never the real address, never a body. A test raises an error with a customer name in the message and looks for it in the list and in the answer.
- A notice says only that something waits; a test checks that the text has no digits besides the company's own name. Approving stays in the app (D81).
- Delete everything: exact name needed; another company is untouched (test); the book of credits keeps its entries without the company.
- The keys (`BACKUP_S3_*`, `VAPID_*`) are read from the server's settings and are never printed or logged; a test shows the message for missing settings has only the names.

## Numbers

Backend: 2,079 passed, 2 skipped (full run); the one failure of that run (the shape of "me" had a new field) was repaired and its file passes. Frontend: lint clean, build ok. Real model: not used in this sprint, nothing spent.

## What did not work or is open

- The clean `check-all` run of sprint 14 (about $0.20) is still to do; it needs a day with cost room.
- `pg_dump` is not found by the tests on this laptop, so the copy through the real program is tested only in sprint 14's trial, not in `test_backup_run.py`.
- On an iPhone notices work only after "Add to Home Screen"; this cannot be tried before the app is online (it needs https).
- When the server is behind a proxy, the address that counts wrong passwords must be set right (open from sprint 14).

## Things to try (about 15 minutes, in a real company, not a sample)

1. **Import:** paste three goods, look, save, paste again (nothing new), undo.
2. **This company:** download everything, open the zip in Excel. Do **not** press "Delete all my data" unless it is a test company.
3. **Speaking and listening:** read the text, agree, see the microphone, take it back, see it go.
4. **Report a problem**, then the control room tab Problems.
