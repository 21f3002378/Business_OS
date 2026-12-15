# Group 2 review: sprints 14 and 15

**Written:** 2026-12-15. Branches `sprint-14` and `sprint-15` (the second is on top of the first, and holds both). **Nothing is in `main`:** you say when.
The branch `sprint-14` sits on `main` (which holds group 1).

## What can be done now

| Sprint | What you can do |
| --- | --- |
| 14 She understands you, and it is right and safe | Ask Aditi anything: when she does not understand she says what she can do. "How do I ...?" is answered from a list the app owns. "Add a tester and a code reviewer" gives a card of people to check and press. In the control room: a limit of AI calls for each owner and "more for a while", make an owner login, new password link, block and unblock. Wrong passwords lock a login for 15 minutes, easy passwords are refused. A copy of the database was made and put back and the books agreed |
| 15 Your data is yours, and the app can be watched | Bring in goods, stock, sellers and prices from a table, with undo. Download all data, or delete all of it. Speak and listen in a real company after reading where the sound goes. Report a problem. The control room shows problems, one owner on a page of his own, and a filter for the log. The code for the nightly copy and the notice on the phone is written (both wait for the server and its keys) |

## Checkpoints

| Sprint | Checkpoint | Result |
| --- | --- | --- |
| 14 | 98 of 100 questions right with the real model; nothing broken when a service is away | **Not shown cleanly:** the parts were measured (lost 10 of 10, how-to 28 of 30, add people 10 of 10, no card 10 of 10, others 94 to 100 %), but one clean run of all 100 did not happen because the cost limit of the day ($0.50) stopped it. It needs about $0.20 on a day with room. Services away: tested, nothing breaks |
| 15 | Owner can take everything away; a deploy loses nothing; real owners use it | **Partly:** export and delete are tested; "a deploy loses nothing" and "real owners" **wait for the server** (on hold, D118) |

Tests at the end: see [sprint-15-report.md](sprint-15-report.md). Lint and build are clean.

## What the agent decided on the way

- D118 to D123: your "yes to everything" and the exception for the server. No account was made, nothing was ordered, no price was accepted.
- The core of the app may not know a pack (a test checks it), so the import of goods and stock lives in the inventory pack.
- An import batch is one row that lists what it made, instead of a new column on every table.
- The notice on the phone and the nightly copy read their keys from the server settings only. Without them they are off, and the tests prove it.
- A real bug found on the way: "who is the first owner" used a random id and now uses the time.
- After the measuring, the wish `lost` was added to the talk router: before it, "help" went to the model's own answer.

## Left out (moved to the backlog)

The picture of the screen with "Report a problem", the two queue probes and the last error of the AI service in the control room light, a list of all companies over all owners, the clean `check-all` run,
S14-14 (the repairs after the demo of 6 to 8 January), the Hindi words of the writing card and before-and-after numbers (sprint 20). See [backlog.md](../backlog.md).

## What the AI cost

Sprint 14: real model only for measuring (Haiku 5.5, a few dollars of the $25 credit; the day's limit of $0.50 stopped the second full run). Sprint 15: nothing. Tests and CI never call a model.

## What you need to do (only you can)

1. **Say when the deployment starts.** It needs your yes to the price (about $18 a month on Railway, see [server-prices.md](../server-prices.md)), your accounts, and you pasting the keys. Nothing was ordered.
2. **When it does:** the bucket for the copies (R2) needs its four settings on the `backup` service, and the notice on the phone needs `VAPID_PUBLIC_KEY` and `VAPID_PRIVATE_KEY` (make a pair with `npx web-push generate-vapid-keys`; I never see the private one).
3. **A day with cost room:** say "measure" and I run the clean `flask check-all` (about $0.20).
4. **Merging:** nothing is in `main`. Say "merge" when you have looked.

## What to try (about 45 minutes, best in this order)

1. (10 min) **Ask Aditi:** "Help", "What can you do?", "How do I give a person more AI calls a day?", then "add a tester and a code reviewer", change a name, press, press again.
2. (10 min) **Control room:** make a login for a second e-mail of yours (you get a link, it works once), set "more for a while" for an owner, block the login and unblock it; see the **Problems** tab and one owner on his own page.
3. (10 min) **Import** (in a real company, not a sample): three goods, then stock for one, then prices. Look first, save, save again (nothing new), undo the stock. Use a made-up company, not a real business.
4. (5 min) **This company:** download everything and open the zip in Excel. Do not delete unless it is a test company.
5. (5 min) **Speaking and listening:** read the text, agree, see the microphone, take it back.
6. (5 min) **Report a problem** and find it in the control room.
7. (Optional, 5 min) **Phone over Wi-Fi** as before, to see the new pages small.

Everything else is in [demo-script.md](../demo-script.md), parts 2f and 2g.

## The prompt for the next group

Open a new chat, choose Opus 5.5 with effort `max`, and paste:

> Plan sprints 16 to 19 of BusinessOS for me, as my scrum master. Repo: C:\vscoding\Business_OS\Business_OS, branch sprint-15 (it holds groups 1 and 2; nothing of group 2 is in main yet, so ask me before you build on main). Follow plan/start-a-sprint.md, part A only: plan, do not build. First read plan/reports/group-2-review.md and sprint-14-report.md and sprint-15-report.md, decisions D110 to D123, the drafts plan/sprints/sprint-16.md to sprint-19.md, and the end of plan/backlog.md. Check each draft against the code so exactly that a smaller model can build from it: your team and the strength of each employee's AI (16), a software team (17), the company chat (18), clients and payments (19). Fit in what is still open: the clean check-all run, S14-14 after the demo of 6 to 8 January, the deployment (S15-02 and S15-11, only when I say), the notice on the phone and the nightly copy (their keys). Employees as real agents stay a proposal until I decide (D116). Tell me the real price of anything that costs money and ask before. Ask me everything in one message with your recommendation and stop. I then switch to Sonnet 5.5 medium and write "go" to build.
