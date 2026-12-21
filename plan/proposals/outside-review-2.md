# The stop 2 review: what is true, what we do

**For:** Mohit. **Written:** 2026-12-17, with Opus 5.5 at max effort, from the review agent's report ([stop-2-feedback.md](../reports/stop-2-feedback.md)) and a check
of each point in the code. **State:** proposed, waiting for your answers.

## In short

The review is right: **do not push or merge yet.** Its five showstoppers are real; I found the cause of each in the code. Some of its other points are wrong (a
small browser window taken for a laptop) or describe what we decided on purpose. Its big architecture part is half there already: the app has one agent loop, a
gate that gives each employee only its own tools, and limits on cost. What is really missing is mostly what our rules keep out on purpose.

**My plan:** one repair sprint (29, about two days of building), then the push and the merge, then the demo with the owners (6 to 8 January). After the demo, the
next group: the server, Mohit's own list ([vision.md](../vision.md)), and from the architecture wishes the ones that fit the rules (Aditi plans work from a goal,
with agents asking each other as part of it; an AI post made from parts).

## A. Real bugs, and where they are fixed

| Review point | What the code shows | Task |
| --- | --- | --- |
| P0 1: silent 500 in the chat | When you ask Aditi again while she is still answering, she refuses; the chat catches that, but the save is already marked broken, so your line is thrown away and the server answers 500. The error shows at the top of the page, out of sight | S29-01 |
| P0 2: the ready-made sample is empty | The ready-made path copies departments and posts only. The fill button works only for a company you described. Also: "Fill it with made-up records" never writes chat lines (only `demo-fresh` does) | S29-02 |
| P0 3: covered buttons, wrong tab | Real on small screens: the Aditi window stays open across pages, and the round "Ask" button can lie over the last button | S29-04 |
| P0 4: the X of the task window | Not found in sprint 22 at our sizes. Must be found at the review's size; the window gets a bigger X and a "Close" button anyway | S29-05 |
| P0 5: card numbers not refused | The words you type are never checked; only the field names the AI proposes. The AI had removed the card fields itself, so the check passed. Also "PIN code" (postal) would be refused today | S29-03 |
| P1 6: everybody under Aditi | Every added post gets the CEO as boss; nothing in the catalog says who leads a department | S29-06 |
| P1 7: staff see desk links they cannot open; advice about buttons they do not have | True | S29-07 |
| P1 8: people's work only under This company | True | S29-08 |
| P1 10: login twice per press; "Throw away" keeps the draft | To be reproduced and fixed | S29-09 |
| P2 11: Hindi | "किसको आपको पैसे देने हैं" can be read both ways ("who must pay you" or "whom you must pay"); on a money page that is not acceptable. English words are left | S29-11 |
| P2 12: 14 days or 15 | The reminder card keeps the days of the day it was made | S29-12 |
| P2 13: small words | "1 AI calls", "Try a Analyst", "First example" in an e-mail column, no probation tag on Team, a stiff sentence | S29-13 |
| Step 1: department rooms empty | Same cause as P0 2 | S29-02 |
| Step 8: "With the team" empty | Right: nothing was split in the samples, so the tab has nothing to show. It gets a sentence now and fills for real with the planning of the next group (C2) | S29-13, C2 |

## B. Wrong in the review, or decided on purpose

| Review point | Why it is not a bug |
| --- | --- |
| "At 1280×800 a mobile shell with a bottom bar" | The bottom bar exists only below 768 pixels. The review's browser was scaled twice, so pages were about 640×400. A real laptop gets the top bar. What it saw is still fixed for small screens (S29-04) |
| "Credits are off, nothing is charged" | Decided: credits stay off until you switch them on (D105). The budget is shown working in a test (S29-10) |
| "/control has no second code, /control-room has" | Control is your own company; the control room is the admin of the whole app. Different on purpose |
| "agent-check login failed (400)" | Its password lived only in the memory of the build run (D139); the review agent did not have it. Only the double request is a bug (S29-09) |
| "Lists highlight Office"; "What runs by itself is not on Use"; "/control/lists is 404" | Our review list had the wrong places. Lists are under Office, the switches under Control, Rules. The list gets corrected, and `/control/lists` will lead to the lists (S29-09) |
| "Try it first: the result is gone on return" | It saves nothing, on purpose. It will stay on screen for the session (S29-13) |
| "Only 19 fixed posts, no blank AI employee" | Decided: an AI employee only exists if it can really work (D59, D141). See C1 for a middle way |
| "No 1-on-1 chat with each agent" | Decided: you talk to the CEO and the top posts (D43, D114); the others get work through them |

## C. The architecture wishes

| # | Wish | What the code has today | Which rule it touches | My recommendation |
| --- | --- | --- | --- | --- |
| C1 | **Make your own AI employee from 5 blocks** (job, boss, tools, data, budget) | Each post is already a file: mission, what it does not do, schedules, kinds of work, tools (`roles_data/*.json`). You can already edit the job card (D125), choose its model level (D112) and set a budget a month (sprint 23). Missing: you cannot make a **new** AI post | D59, D141: no blank AI employee | **Next group, as "an AI post from parts":** you give a title and a department and tick kinds of work from the existing list (each is real code that works); code chooses the boss; you set its credits a month. It never gets a tool that is not in the list. Changes D141 in this one point |
| C2 | **Aditi plans, gives out and sums up** a goal (CEO → heads → specialists, with a check before it reaches you) | Aditi answers, plans a team (sprint 25), splits a job for a software team (sprint 18); work already passes between employees (restock chain); numbers in her answers are checked by code | None, if the AI only chooses from lists and you press | **Next group, first:** a goal becomes a plan card (kinds of work from the list, who does it chosen by code, dates by code); you press "Start these"; the work goes down the chart, the desks fill ("With the team"), the head checks the results, Aditi sums up for you. This is what makes it feel like a company (your 2–3 of 5 on 14 December) |
| C3 | **Agents chat with each other**, 1-on-1 and in channels (also Mohit's point 7 in [vision.md](../vision.md)) | Rooms with people and AI, threads of work (sprint 19); only the CEO and the product manager answer (D131, D137) | "Never show invented conversations"; free AI-to-AI chat costs without an end | **With C2, as part of real work:** an agent asks another for what it needs (in a room or one to one), the other answers from its records; every line is real and visible to you; a hard limit of messages and credits for each job. No chat only to look busy |
| C4 | **One orchestrator with tool calls and loop limits** | **There:** one agent loop (`app/runtime/agent.py`) that asks the model, runs the tools it asks for and checks the answer; the gateway stops it at limits of calls, cost and time | | Nothing to build. Shown in the report |
| C5 | **Tool and data rights for AI enforced in code, not in the prompt** | **There:** a gate (`app/runtime/gate.py`) gives each employee only the tools of its role file and its company's packs; "the model can ask for anything by name, what it may use is decided here" | | Nothing to build. One more test that a Technology post holds no money tool |
| C6 | **Real outside connections** (Gmail, WhatsApp, Slack, GitHub, Stripe or Razorpay, Notion) | None. The app sends nothing itself; WhatsApp opens with the text ready and you press send (D103) | "No real money, orders or messages leave the app"; needs the server, accounts and your keys | **After going online,** one at a time, each message approved by you. The first: e-mail a quote or a bill |
| C7 | **Technology builds apps and workflows** that run | Tools you ask for: lists built by code from a closed set of field types (sprint 27) | D122, D135: no code written by an AI runs, before the competition | **Keep the rule.** More field types and list views are possible in the next group |
| C8 | **Credits live, BYOK (owners bring their own AI key), subscription plans** | Credits are built and off until you switch them on (D105); the budget a month is there | D105: credits only, no subscription. Owners' keys would mean keeping their secrets | **Credits:** switch them on when you want, the test shows they work (S29-10). **BYOK and plans: no** before the competition |
| C9 | **Run check-team with the real model** | Written, not run | Waits for your word "measure" | **Yes, now:** about 20 calls of Claude Haiku 5.5, about 1 cent (question 8) |

## What comes after the repairs

1. Sprint 29, the repairs ([board](../sprints/sprint-29.md)). Built by Sonnet 5.5 (medium) with [the build prompt](../archive/prompt-sprint-29-build.md).
2. All checks green → push `plan-group-4`, `sprint-22` to `sprint-29` → merge `sprint-29` into `main` (question 2).
3. The demo with Owner 1, Owner 2 and a newcomer, 6 to 8 January (your hands).
4. The next group, planned in a new chat with Opus 5.5 after the demo. It reads [vision.md](../vision.md) (Mohit's own list) first: the research step, the server
   (prices first, D118), C2 with C3, C1, and what the owners said.

## Questions, with my recommendation

"Yes to all" is a possible answer.

| # | Question | My recommendation |
| --- | --- | --- |
| 1 | Repairs first: sprint 29 before any push or merge? | **Yes** |
| 2 | After sprint 29, if every check is green: push all branches and merge `sprint-29` into `main` **without asking you again** (as in D130)? If anything is red, nothing is merged | **Yes** |
| 3 | Laptops keep the top bar, as Groww's web app does (no left sidebar)? Small screens get the fix | **Yes** (D107) |
| 4 | A list request that names card numbers, CVV, passwords, PINs, OTPs, bank account numbers or Aadhaar is refused before any AI call, even "without card numbers"? You then write it again. "PIN code" (postal) stays allowed | **Yes** |
| 5 | The ready-made sample is filled at once with made-up records, the team and a week of chat lines, like `demo-fresh` (a few seconds)? | **Yes** |
| 6 | The head of a department (a manager, the product manager, the marketing lead) becomes the boss of new posts in that department; a head added later takes over the people of the department who stand under the CEO, written in the log. Real companies change only when you add a post | **Yes** |
| 7 | The budget is shown working in the test database, with credits on and the stand-in model (no cost)? Your daily app keeps credits off | **Yes** |
| 8 | "measure": run `flask check-team` with Claude Haiku 5.5 (about 20 calls, about 1 cent, at most 5 cents)? | **Yes** |
| 9 | Lists stay under Office in the menu, and `/control/lists` leads there? | **Yes** |
| 10 | For the next group (it reads [vision.md](../vision.md) first): a research step first (kinds of business and posts from public job catalogs, and what the app can do for each); then C2 (Aditi plans work from a goal) with C3 (agents ask each other as part of that work, with limits); then C1 (an AI post from parts, changes D141 in one point); access by department for people with a login; C6 after going online; C7 and C8 (BYOK, plans) not before the competition? | **Yes** |
| 11 | Aditi answers in Hindi when your screen is in Hindi: next group (more words cost more, and the number check must be tried with it)? | **Yes, next group** |
| 12 | Building with Sonnet 5.5 (medium), in a new chat with the build prompt? Haiku is cheaper, but this sprint changes saving, safety checks and the layout, where a mistake costs more than it saves | **Yes, Sonnet** |
| 13 | At the demo, ask each owner three money questions: what would you pay for this a month, what would you stop paying for instead, which three jobs matter most? The build agent adds them to the demo script ([vision.md](../vision.md), point 10) | **Yes** |

## Decisions to write after your answers

The build agent writes them into [decisions.md](../decisions.md), changed where you answered differently.

| # | Decision |
| --- | --- |
| D149 | Sprint 29 repairs every real bug of the stop 2 review before any push or merge. After it, when every check is green, all branches of group 4 and sprint 29 are pushed and `sprint-29` is merged into `main` without asking again; if anything is red, nothing is merged (questions 1, 2) |
| D150 | Laptops keep the top bar; no left sidebar. On every screen size nothing fixed lies over a button, checked by a scan in the browser check (question 3) |
| D151 | A list request that names a secret (card numbers, CVV, passwords, PINs, OTPs, bank account numbers, Aadhaar) is refused before any AI call and any task, its words are not stored, and the refusal is in the log; "PIN code" is allowed (question 4) |
| D152 | A ready-made sample company is filled at once, as `demo-fresh` fills its samples: records, the team, a week of chat lines. A described sample gets its chat lines too (question 5) |
| D153 | The boss of a new post is the head of its department (posts marked `leads`), otherwise the CEO; a head added later takes over the people of its department who stand under the CEO, each change in the log (question 6) |
| D154 | The budget is proven in the running app on `businessos_test` with the stand-in model and its own Redis database; Mohit's daily app keeps credits off (D105) (question 7) |
| D155 | Mohit said "measure" for `flask check-team` with Claude Haiku 5.5, about 20 calls (question 8) |
| D156 | Lists stay under Office; `/control/lists` leads to them (question 9) |
| D157 | For the next group, which reads `plan/vision.md` first: a research step (kinds of business and posts from public job catalogs, with what the app can do for each); Aditi plans work from a goal (C2), and agents ask each other as part of that work, every line real and visible, with a limit of messages and credits for each job (C3); then an AI post from parts, only from kinds of work that really run, boss by code, a credit cap (C1; changes D141 in this point); access by department for people with a login; outside connections after going online, each message approved (C6); no code from an AI runs (D122), no BYOK, no subscription plans before the competition (C7, C8) (question 10) |
| D158 | Aditi answering in Hindi is planned with the next group (question 11) |
| D159 | Sprint 29 is built by Sonnet 5.5 at medium effort in a new chat (question 12) |
| D160 | At the demo with the owners, each is asked three money questions: what they would pay a month, what they would stop paying for instead, which three jobs matter most; added to `plan/demo-script.md` in S29-14 (question 13) |
