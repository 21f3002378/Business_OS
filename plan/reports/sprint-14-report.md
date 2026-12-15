# Sprint 14 report: she understands you, and it is right and safe

**Sprint:** 14 of 21, 2026-12-15. Board: [sprints/sprint-14.md](../sprints/sprint-14.md). Branch `sprint-14` (from `main`), not in `main` yet (Mohit decides).
**Goal:** the CEO understands free sentences and how-to questions, the app is measured and safer, and Mohit can make and block owner logins.

## Result in one paragraph

When she does not understand she no longer says "not sure": she says what she can do, with the ready questions and the pages. A "how do I..." question
is answered from a list the app owns (14 topics, three languages, no second AI call). "Add a tester and a code reviewer" gives a **card of people**; only a
press adds them, pressing twice adds nobody twice. The control room can give an owner a **limit of AI calls a day** and "more for a while" with an end date,
**make an owner login** (a link that works once for 48 hours; the owner chooses the password), give a **new password link**, and **block** a login (it cannot
log in, its sessions end, its AI employees are paused; unblocking lets exactly those go on). Wrong passwords **lock a login** for 15 minutes, passwords must be
10 or more characters and not easy, a login lasts 14 days without use, a copy of the database can be made and **really was put back**, and a lost worker
is noticed after 7 minutes (was 10).

## Tasks

| Task | Result |
| --- | --- |
| S14-02 | Repair: `_help` with the ready questions and pages; new wish `lost`, so that "help", "hello?", "what can you do?" end in help (2 of 10 became 10 of 10) |
| S14-03 | How-to: `talk_data/guide.json`, wish `how_to`, 28 of 30 right with the real model (bar 27) |
| S14-04 | The card of people and `POST /companies/<id>/people/many`; the sentence of Mohit (six roles) gives six rows |
| S14-05 | Limit for each owner and "more for a while" (migration `d7a3c91e5b20`), in the control room and shown in the wallet |
| S14-06 | 60 more questions (`lost` 10, `how_to` 30, `add_people` 10, `no_card` 10) and `check-talk --section` |
| S14-07 | The 55 stories of the research: `evals/stories.json`. **15 are tested, 40 are not built (38 need a kind of business or a feature we do not have, 2 fit later).** The bar of 30 was **not reached**: the board allowed cutting this |
| S14-08 | `flask check-all`, one table. **The clean run is not done**: the cost limit of the day stopped the second full run; see [measure-sprint-14.md](measure-sprint-14.md) |
| S14-09 | Login lock, easy passwords, 14-day session, every route called without a login (`tests/test_every_route.py`) |
| S14-10 | Tricky texts at the doors including the people card; a name with `<script>` is shown as text |
| S14-11 | `backup-db` and `restore-db`; copy of `businessos` put back, `reconcile` gave the same lines and "All records agree" for both sample companies |
| S14-12 | `load-test-companies`: 20 companies at once, slowest 0.53 s; lease of a lost worker 7 minutes, hard limit 360 s |
| S14-13 | Tests: Redis away (login and pages still answer), AI away, the five plain messages in three languages |
| S14-14 | **Not done on purpose**: it is for the repairs after the demo of 6 to 8 January, which has not happened |
| S14-15 | The new parts of the demo (part 2f) played five times in a row through the API (0.5 to 1.5 s each); by hand with the real model it is still to be played |
| S14-17 | Owner logins, block and unblock, "new password" link; a person with a login joins a second company while logged in |
| S14-18 | "You do this now" on a post nobody has; wallet tests. **(a) Hindi words of the card and (b) before and after moved to sprint 20** |

## Security: route by route

`tests/test_every_route.py` calls **every route and method** of the app without a login. All answer 401 (the control room: 404) except five open doors, each
with its reason in the test: login (locked after five wrong passwords), logout, health (shows no data), and the two join-link doors (the token is the proof, it works once).
Second look at the join link: it never checks the password of an existing login (D109); the login of an owner made in the control room cannot be used before the link is used.
Found and repaired on the way: the "first owner pays" rule used a random id to say who was first (now the time of joining).

## Numbers

Backend 2,036 tests passed, 1 skipped (before the last small changes; the talk and check tests passed again after). Frontend 505 tests, lint and build pass.
Real model, cost of the day $0.48 of $0.50. See [measure-sprint-14.md](measure-sprint-14.md) for what is solid.

## What did not work or is open

- **The measurement is not complete** (S14-08): the bar 98 of 100 is not yet shown with one clean run. It costs about $0.20; it waits for a day with room.
  Until then the answer to "does it go online" is: **not decided**. Sprint 15 is on hold anyway.
- Only 15 of 55 stories are tests (bar was 30).
- The Hindi words of the writing card and before-and-after numbers: sprint 20.
- Wrong password counting uses the address that Flask sees; behind the server's proxy this must be set right before going online (sprint 15).

## Things to try (about 15 minutes)

1. Ask Aditi: "Help" and "What can you do?". Then "How do I raise the limit of AI calls a day?".
2. Write: "add a tester and a code reviewer", change a name on the card, press the button, press it again.
3. Control room, Owners: make a login for a second e-mail, open the link in a private window, choose a password, log in.
4. Control room: "+200" for a week under an owner, then see "Today: n of m calls" in that owner's Wallet.
5. Block that owner: the private window cannot log in any more; unblock.
