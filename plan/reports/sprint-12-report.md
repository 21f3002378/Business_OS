# Sprint 12 report: real people

**Sprint:** 12 of 21, 2026-12-15. Board: [sprints/sprint-12.md](../sprints/sprint-12.md). Branch `sprint-12` (from `sprint-11`), not in `main` yet.
**Goal:** people, not only AI, work in the company: they get a login by a link, are given work, hand it in, and somebody above checks it.
**Checkpoint:** two staff logins get work, hand it in, one is sent back; staff see no amounts and no phone numbers.
**Mohit tries it after sprint 13** (D94).

## Result in one paragraph

People work in the app. The owner adds a person (job, department, boss, skills), makes a **link to join** and gives it to them
(`/join#…`: it works once, for 7 days, only its scrambled form is saved, the app sends nothing). The person gets **My work**, a staff menu
(Home, Office, My work, Stock) and no money page. Work for a person is **given, started, handed in, accepted or sent back**, every step in
the history; **it never goes to an AI** (a test tries every state) and **nobody accepts their own work** except the owner. The owner can **take a login
away** and it stops at once. A new owner gets **first steps** on Home that tick themselves. A test walks **every GET route as staff** and
fails on any amount, phone number, e-mail or cost.

## What was done

| Task | Result |
| --- | --- |
| S12-01 | D104 holds the answers of Mohit |
| S12-04 people | `services/people.py`, `api/people.py`: add, change, boss without circles (also two changes at once), skills (at most 8), let go (the login goes, open work is cancelled, the name stays) |
| S12-05 links | `services/invitations.py`: hash only, once, 7 days, one answer for every wrong link, new link ends the old, password link for a person, `/join` page |
| S12-05 test | `tests/test_staff_sees.py` walks all GET routes of the company as staff. It found phone numbers and e-mails in the contact list: staff now get only name, kind and status. Purchase and sales orders are owner only |
| S12-06 work | `services/people_work.py`, `api/people_work.py`: five steps, "above" means the owner or somebody higher in the chart who has a login |
| S12-08 | `My work` page, the staff menu, buttons only for the steps that may be taken |
| S12-07 | In the office a person's desk says "2 to do · 1 handed in" (numbers only) |
| S12-03 | `builder_data/first_steps.json`, `services/first_steps.py`, a card on Home and a page: one question "Do you already sell?", then the list; "not yet" keeps the schedules off (only the morning brief runs) until "I have started". Adding a customer or a seller by hand is new |
| S12-11 | `shortened()` ends a job at a word |
| Helper (Opus 5.5) | Looked at the links: 4 real findings, **all fixed with tests**: (1) an owner could change the password of a login that opens another company; now only for a login that opens just this company, and the link is checked again when used; (2) a link let anybody guess passwords of existing e-mails: now an existing e-mail is refused without any password check; (3) two clicks at once could leave a login that cannot be taken away: the person is locked; (4) two boss changes at once could make a circle: the company is locked |

## Moved to the backlog (not done)

The new questions inside the builder (S12-02), Aditi proposing who does which part (S12-09), "You do this now" (S12-10), and "late" on the desk.
A person who already has a login cannot join a second company yet (a new e-mail is needed). All in [backlog.md](../backlog.md).
Reason: one question on Home gives the same result for the owner today, and the cards need a measurement with the real model.

## Checks

Backend 1895 tests (1869 after sprint 11), frontend 491 (479), lint, format and build clean. One old test said that staff may read the orders with prices (D29); it now says the opposite (D109).
