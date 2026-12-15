# Group 1 review: sprints 9 to 13

**Written:** 2026-12-15. Branches `sprint-09` … `sprint-13`, one on top of the other. **Nothing is in `main`.** The last branch (`sprint-13`) holds all the others.

## What can be done now

| Sprint | What you can do |
| --- | --- |
| 9 The office | Open the app and see the company as an office: a room for each department, a desk for each employee, zoom and move; click on somebody for a small card and the panel on the right |
| 10 Talk to the CEO | "Ask Aditi" next to any page. She looks up the numbers with code and writes at most six lines; a link to the page that proves it; at most two buttons that start work (you press). Talks can be deleted |
| 11 Write down what happened | Write one sentence on Home (English, Hindi, Hinglish) and get a card to check before anything is saved; 30 of 30 test sentences right |
| 12 Real people | Add a person, make a link to join, give them work; they hand it in, somebody above accepts or sends it back. Staff see no amounts and no phone numbers. First steps for a new company |
| 13 Control room and credits | A page only for the admin (login code from an authenticator app). Everything over all companies as numbers only, a red or green light, four settings, a log. Credits: price on the buttons, wallet page, work waits when credits are used up |

## Checkpoints

| Sprint | Checkpoint | Result |
| --- | --- | --- |
| 9 | Understand the office without reading a report | Done, CI green |
| 10 | Answers right or "I am not sure" | Done, CI green |
| 11 | Sentences give the right card | 30 of 30, CI green |
| 12 | Two staff logins get work, hand in, one sent back; staff see no money | Done (API tests), CI green |
| 13 | Credits cannot be spent twice; control room shows no business data | Done, tests with threads; CI see below |

Tests at the end: backend 1921 passed (1 skipped), frontend 494 passed, lint and build clean.

## What the agent decided on the way

- D103–D106: your "yes to everything" on the planning questions. D109: staff see no amounts, orders are for the owner only, a join link never checks passwords.
- The control room is the one place that counts over all companies; a sentence in `plan/conventions.md` says so and a test looks for any customer data in the answers.
- Credits are **off by default**; you switch them on in the control room under Settings. Only top-level work costs; prices live in `credits_data/prices.json` with dates.
- The control room answers 404 to everybody who is not an admin (also for wrong methods), and wrong codes lock after 5 for 15 minutes.
- Each sprint's helper (Opus 5.5) found real problems (sprint 12: 4 in join links, sprint 13: 8 in the control room and credits); all fixed with tests.

## Left out (moved to the backlog)

Sprint 11: change after a quote, page for guessed numbers, a limit for a day, WhatsApp under quotes and invoices. Sprint 12: cards in the builder, "late" on a desk, an existing login joining a second company, the CEO told about "stops". Sprint 13: inviting owners and new passwords for owners, blocking a login, six pages instead of one, settings for limits and the AI file, "does everything run" per queue, a note for the first owner who pays. See [backlog.md](../backlog.md).

## What the AI cost

Real model only for your own tries and measuring (cheapest Claude model, little thinking). Today's 300 calls of the app were used up; they come back tomorrow. Tests and CI never call a model.

## What to try

See [demo-script.md](../demo-script.md) (parts 2a to 2e). About 45 minutes in this order: office (zoom, click a desk) → Ask Aditi → write a sentence on Home → add a person and use the join link in a private window → give work, hand in, send back → run `flask --app wsgi make-admin <your e-mail>`, scan the QR code with a free authenticator app, open the control room → switch credits on, press a button with a price, watch the number at the top.

## The prompt for the next group

> Run sprints 14 and 15 of BusinessOS for me, as my scrum master. Repo: C:\vscoding\Business_OS\Business_OS. Group 1 is on the branches sprint-09 to sprint-13 (not in main). Follow plan/start-a-sprint.md. First look which are planned or finished. Plan both first, check the boards against the code, and **look up the real prices of the server and show them to me; tell me when I have to paste the keys**. Ask me everything in one message with your recommendation and stop. After my answer and "go", build without asking again: own branch, commits, green CI, report for each sprint, push, no merge into main before I say so. Stop only for money, broken rules, or when you cannot go on without me. One Opus 5.5 helper for each sprint. At the end: one short report, a list of what I should try, **everything ready for the first day with each owner**, and the prompt for the next group. Also first write down what I saw in group 1.
