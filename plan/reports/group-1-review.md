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

## What Mohit saw (his review, 2026-12-15)

The ready questions of Ask Aditi worked ("what is for today" showed the work). A free sentence ("add new persons in the roles project manager, frontend, backend developer, scrum master, tester, code reviewer") got "I am not sure about this" and a link to Office. From this Mohit wants: the CEO understands free sentences and explains where things are (limits, models for each employee); people are added from a chat as a card to press; skills with hiring; a software team; direct talk to a product manager; a Teams-like company chat with people and AI that the owner can see; the model for each role; employees as real agents. All of it is in [decisions.md](../decisions.md) D110 to D117 and in the end of [backlog.md](../backlog.md). Mohit tests on the phone at the next demo.

## The prompt for the next group

Open a new chat, choose Opus 5.5 with effort `max`, and paste:

> Plan sprints 14 and 15 of BusinessOS for me, as my scrum master. Repo: C:\vscoding\Business_OS\Business_OS, branch main (group 1 is in it). Follow plan/start-a-sprint.md, part A only: plan, do not build. First read plan/reports/group-1-review.md ("What Mohit saw"), decisions D110 to D117 and the end of plan/backlog.md. Do the repair first (the CEO says what she can do when she does not understand). Fit what Mohit asked for into the sprints 14 to 21 in a sensible order: the CEO understanding free sentences and how-to questions, owner limits and special credit, a model for each employee, skills when hiring, a software team (check D59 and D60), direct talk to a product manager, a company chat like Teams that the owner can see, and employees as real agents (D116: write a short plan with the risks and the cost, and ask Mohit to decide, do not build it). Also look up the real prices of the server and show them to me; tell me when I have to paste the keys. Check the boards against the code so exactly that a smaller model can build from them. Ask me everything in one message with your recommendation and stop. Mohit then switches to Sonnet 5.5 medium and writes "go" to build.
