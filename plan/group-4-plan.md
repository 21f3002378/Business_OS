# Group 4: the plan (sprints 22 to 28)

**For:** Mohit. **Written:** 2026-12-16, with Opus 5.5 at max effort, from the outside review (the file `businessos_feedback_and_roadmap.md` that Mohit keeps), the
[triage](proposals/outside-review-1.md), my own [usability test](reports/usability-feedback-1.md) and the code of the branch `self-feedback-1`.
**State:** proposed. Nothing is built. The questions are at the end; "yes to all" is a possible answer. Then the building is done by Sonnet 5.5 (medium) with
[the build prompt](prompt-group-4-build.md).

## What you have at the end

1. **Nothing looks wrong** (sprint 22): the seven bugs of the review and the odd things of my own test are gone, each with a test that failed before.
2. **You see what the AI costs** (23): a "Use" page for the owner (today, this month, the forecast, by department, by employee, by level), a budget for each
   company, and a list of "what runs by itself" with a switch for each.
3. **Hindi on every page** (24), not only on the daily ones. The control room stays English.
4. **Stop 1:** you try it for 60 minutes, then one push and one merge after your yes, then the demo with the owners (6 to 8 January).
5. **Choose your team from a catalog, and the CEO plans a team** (25): every post as a card (what it does, what it may use, when it works, what it costs), the
   department Technology for software firms, and a sentence to Aditi such as "I want to sell online and answer customers" becomes a team card that you tick.
6. **A desk for each employee** (26): one page with its work, its results, the talk with its boss and with its team, its tools and its cost.
7. **If you say yes: tools you ask for** (27): the safe part of the "Tech department". The AI proposes a list (for example vendors with GST number and the next
   visit), code checks and makes it, you approve. No code written by an AI ever runs.
8. **If you say yes: what the company knows** (28): price lists, rules and how-tos as files; Aditi reads only the files you allow.
9. **Stop 2:** you try it, then one push and one merge after your yes.

## Every point of the feedback, and where it goes

**Bugs (section 3 of the review).** Each one was checked in the code.

| # | Bug | What the code shows | Sprint |
| --- | --- | --- | --- |
| 1 | "I would rather tick boxes" asks for two or three sentences | True: `DescribeForm.vue` checks 20 letters also for this button, the server too (`drafts._long_enough`, and the schema wants at least 1 letter). The danger questions are always asked when ticking, so an empty text is safe | 22 (S22-02) |
| 2 | Key numbers stay old after a save or an undo | True: only "Written down lately" listens for the change "written"; the key numbers never load again | 22 (S22-03) |
| 3 | The close button (X) of the task drawer does not close it | Not visible in the code: the X and Escape call the same function of PrimeVue. Must be played in the browser first | 22 (S22-04) |
| 4 | Finance room: no answer from Rohan, no "Give work to", "Look at it" goes to Home | "Look at it" is fixed to Home (`ChatView.vue`, a bug). No buttons and no answer are by design (D43, D131: only the CEO and the product manager answer; work goes through the CEO), but the room says nothing about it | 22 (S22-05) |
| 5 | A saved card in Ask Aditi shows Save again | True for the look. A second Save never saves twice (the server finds the first one by `group_id`), but the card does not know it was saved, and "Not right" is forgotten | 22 (S22-06) |
| 6 | A handed-in task of a person says "This was not done"; a person is drawn beside the CEO | True: the sentence function knows no states of people's work. A person added without a boss has no boss and becomes a second top of the chart | 22 (S22-07) |
| 7 | Hindi only in the menu on most pages | True: 8 of 125 screens use the words file (58 texts) | 22 says so on the switch (S22-08); 24 does every page |

**Features (section 4 of the review).**

| Wish | State today | What we do | Sprint |
| --- | --- | --- | --- |
| A. Posts and departments as plug-ins, a catalog "What do you want to build?" | **Partly there.** Since sprint 16 only the CEO is a must; every other post is chosen on the Team page; departments come with their posts; names are fixed (D60) | A catalog of cards on the Team page; more posts for people; one new AI post (Analyst) where the work exists (D59); the 13th department Technology (agreed in D131, not built yet). **No "blank AI employee"** (D59: an AI employee only exists if it can really work); instead a post for a person with your own title | 25 |
| B. The CEO designs the team for a goal | **Partly there:** "add these people" gives a card for people (D119) | A sentence gives a **team card**: posts from the catalog, AI or person, the department (fixed names), the boss (by code), the price a month. You tick and press "Add these" (D81: nothing happens by a sentence) | 25 |
| C. A workspace for each employee, with a chat up and down | **Partly there:** the panel with Work and Job, the company chat (19) | A **desk page** for each employee: work, results, files, the talk with the boss and with the team (made only from saved records, never invented), tools, limits, cost, the trace of each call | 26 |
| D. A Tech department that builds apps and mounts them | **Not there.** An AI that writes and runs code is the "real agents" question (D116), decided: not before the competition (D122) | **The safe part:** "tools you ask for": lists that code builds from a closed set of field types, checked, practised and approved. **Code written by an AI is never run** in the app. A real coding agent stays after the competition, as a one-day trial outside the app (D122) | 27 (your yes) |
| E. Tokens and cost per user, day and month; budgets | **Partly there:** the control room shows each owner's calls, tokens and cost; every call is saved with tokens and cost (`run_steps`) | A **Use page** for the owner and a **budget a month** for each company (warning at 80 %, paid work waits at 100 %). By employee and department also in the control room | 23 |
| F. An admin console | **There:** `/control-room` (owners, companies, models, problems, settings, log, credits, blocking). The tester typed `/admin`, which does not exist | `/admin` opens the control room | 22 (S22-15) |

**New ideas (section 5 of the review).**

| Idea | What we do |
| --- | --- |
| 1. Plugins described by files | Already so: posts, jobs, kinds of work, processes and skills are JSON files (`builder_data/`, `roles_data/`, `hiring_data/`, `playbooks_data/`, `skills_data/`). The catalog (25) reads them. No plugins from strangers |
| 2. Chains started by events (stock low, then an order, then cash, then the owner) | Already there (events, triggers, processes such as the restock). New: **"What runs by itself"** on the Rules page, each chain in one sentence with a switch (23). No free automation builder |
| 3. Live streaming | Already there for changes (office, chat, lists). The text of a model is not streamed: no need, and it costs |
| 4. Practice before going live | Already there for hiring. New: for every AI post from the catalog (25) and every tool (27) |
| 5. A knowledge base | **New:** files per company, read by Aditi only when allowed (28, your yes) |
| 6. Company isolation and a safe for keys | Already there: every company route has its guard and a test finds a missing one; keys live only in the server's settings. New: a limit for making logins (22), because registration is open now |

**My own test** ([usability-feedback-1](reports/usability-feedback-1.md)).

| Odd thing | What we do | Sprint |
| --- | --- | --- |
| The software firm sample has candles in Sales and no product manager or scrum master | The sample gets its software team; the goods drawn in the office follow the kind of business (question 4) | 22 (S22-09) |
| The customers of the bills are not the clients of the jobs | One list of clients for both | 22 (S22-10) |
| "0 days of stock left" but "Nothing needs you" | Home says it, with a button to ask for a restock now | 22 (S22-11) |
| The chat is empty in the samples | `demo-fresh` writes the chat lines from the saved work of the last 7 days | 22 (S22-12) |
| The first screen has no example | Three example buttons that fill the text | 22 (S22-13) |
| Price list names are plain ("Small project") | Names that fit the line of business | 22 (S22-10) |
| Hindi not read by a person | A list to read (24) | 24 |
| Registration has no speed limit | 5 new logins an hour from one address, 50 a day for the app | 22 (S22-14) |

**Left from group 3:** the screen "follow up after how many days" and "money this month by way" go into 23 (S23-07). The screen for a bill that repeats is
built already (branch `self-feedback-1`). More than three parts of a quote and the small card in a full office stay in the backlog.

## The sprints

| Sprint | Name | Checkpoint | Need | Size | Ready by, at the latest |
| --- | --- | --- | --- | --- | --- |
| [22](sprints/sprint-22.md) | **Nothing looks wrong** | The browser check plays the seven steps of the review and each ends right; my five odd things are gone; all checks green | Must | about 40 h | Sat 19 Dec |
| [23](sprints/sprint-23.md) | **What the AI costs, and what runs by itself** | The owner reads today's and this month's use by employee; a budget stops paid work at 100 % and lets free work go on; a recipe switched off starts nothing | Must | about 34 h | Wed 23 Dec |
| [24](sprints/sprint-24.md) | **Hindi on every page** | A login in Hindi opens every owner and staff page without an English word from the words file, and no page breaks on a phone | Should | about 42 h | Tue 29 Dec |
| | **Stop 1** | You try it (60 minutes, the list in the review of sprint 24), then one push and one merge after your yes. Then the demo with Owner 1, Owner 2 and a newcomer, 6 to 8 January | | | Sun 3 Jan |
| [25](sprints/sprint-25.md) | **Your team from a catalog; the CEO plans a team** | "I want to sell online and answer customers on WhatsApp" gives a team card; ticked and pressed, the posts stand in the chart under the right boss; nothing happened before the press | Should | about 40 h | Wed 13 Jan |
| [26](sprints/sprint-26.md) | **A desk for each employee** | From the chart to Rohan's desk: his work, his results, what Aditi gave him and what he reported, what he may use, what he cost this month; a person sees only their own desk and those below, without amounts | Should | about 30 h | Tue 19 Jan |
| [27](sprints/sprint-27.md) | **Tools you ask for** (your yes) | "I need a list of my vendors with GST number and next visit" gives a proposed list; code checks it; after the practice and your yes the list has its page, and the reminder of a visit comes on its day | Could | about 40 h | Mon 25 Jan |
| [28](sprints/sprint-28.md) | **What the company knows** (your yes) | Aditi answers "What is our return rule?" from a file the owner allowed, with the file as the source; a file that is not allowed is never sent | Could | about 36 h | Sun 31 Jan |
| | **Stop 2** | You try it, then one push and one merge after your yes | | | |

After that, as before: the server when you say so (D118), four weeks of real use, the video, the pitch and the rehearsals, everything ready on 25 February (D93).

## Why in this order

1. **Bugs first,** as the review itself and the triage said (D133): the demo with the owners must not show a wrong number or a dead button.
2. **Cost before new modules:** owners pay for their own AI (D110). A Use page and a budget make every later module safe to try.
3. **Hindi before the demo:** two of the three interviews were mostly in Hindi (D78).
4. **Stop 1 before new modules:** you and the owners see a stable app; what they say can still change 25 to 28.
5. **Catalog and team before desks:** the desk shows the posts the catalog makes.
6. **Tools and knowledge last:** they are the largest and need your yes; both can be left out without hurting anything before them.

## What costs money

- **Building and testing: nothing.** Tests never call a real model. The limits stay: $0.50 a day and $5 a month for the app, `.env` unchanged.
- **Real use after the sprints:** the team card (25) is one call of the cheapest model (Claude Haiku 5.5, about $0.0005); the Analyst (25) one call a week;
  Aditi with files (28) about 1,500 more words in each question that uses a file (about $0.0002 more).
- **Measuring with the real model** (`check-team` in 25) waits for your word "measure", like `check-splits` and `check-all`. The strong model (Claude Sonnet 5.5,
  $2 and $10 per million words) is not used.
- **No account, no server, no price accepted** in this group.

## Rules that would change

| Rule | Change |
| --- | --- |
| D60 department names fixed | None new: Technology was agreed in D131 and is still missing in the code; it comes in 25 |
| D123 Technology only for software firms | Only if you say yes to sprint 27: a business that adds the Tool maker also gets Technology (question 14) |
| D128 the office stays as it is | One small change if you say yes: the goods on the counters (candles today in every business) follow the kind of business (question 4) |
| D59, D81, D122 | None. The catalog has no blank AI employee; a card is never done by a sentence; no AI code runs |

## Questions, with my recommendation

| # | Question | My recommendation |
| --- | --- | --- |
| 1 | **Merge `self-feedback-1` into `main` now?** It holds the registration portal, the screen for repeating bills, the demo-data fix and the plan notes. CI is green on it | **Yes.** Then `plan-group-4` (this plan) goes on top of `main` |
| 2 | **The order** 22, 23, 24, stop 1, demo with the owners, 25, 26, 27, 28, stop 2 | **Yes** |
| 3 | **Bug 4: should department heads such as Rohan answer in their rooms?** Each answer is a model call, and D131 said only the CEO and the product manager | **No.** Instead: in every department room you can give work to each AI employee with buttons (it goes through the CEO, D43), the room says who answers there, and "@Rohan" gets a fixed line "Rohan answers through Aditi: write @Aditi ..." at no cost |
| 4 | **The office (10 of 10, D128): may the goods on the counters follow the kind of business?** Candles only for a candle business, boxes for others, screens for software. A setting in the template, the drawing stays | **Yes** |
| 5 | **A login for the browser check:** may the agent make its own login `agent-check@example.com` in the local `businessos` database (with `demo-fresh`), with a password that lives only in memory for the run and is never written to a file? | **Yes.** Otherwise the agent asks you for a login each time |
| 6 | **The Use page: what does the owner see?** | Calls, words (tokens) and **credits**. Dollars only in your control room: they are our cost, not the owner's price (D105) |
| 7 | **The budget of a company** | A number of credits a month, set by the owner. Warning at 80 %; at 100 % paid work waits (free work goes on, D105); the owner raises it or it starts again on the 1st. **No automatic switch to a cheaper model** (nothing changes by itself, as with trust in D82) |
| 8 | **What runs by itself** | Each automatic chain in one sentence with a switch, owner only, written in the log. No builder for new chains |
| 9 | **Hindi round 2** | Every owner and staff page, the cards, the drawers, the start. The control room stays English. Sentences the server already saved stay as they were written (the page says so). **You or a Hindi reader read one list once** (about 30 minutes) |
| 10 | **Technology, the 13th department** (agreed in D131, missing in the code) | **Build it in 25** for new software firms; existing companies stay as they are |
| 11 | **The catalog** | AI posts only where the work exists (D59). New posts for people (marketing, customer support, delivery, HR, compliance). **One new AI post, the Analyst** (a weekly numbers report from the records; code calculates, the AI writes the sentences). No blank AI employee: a post for a person with your own title instead |
| 12 | **The CEO plans a team** | A sentence becomes a card; you tick and press "Add these" (D81). Without your yes to the AI (D68) a button "Plan a team" shows the catalog instead, never a wall (D127) |
| 13 | **The desk of an employee** | Threads only from saved work (never invented). You write only to the CEO and the top posts (D43, D114); to the others you give work with a button, through their contact |
| 14 | **Sprint 27, tools you ask for** (the safe Tech department). Its AI post, the Tool maker, sits in Technology, so adding it brings Technology to any business (D123 said software firms only) | **Yes, as "could"**, after 26, with Technology for any business that adds the Tool maker. The real coding agent stays after the competition (D122) |
| 15 | **Sprint 28, files Aditi may read** | **Yes, as "could".** Files are kept in the database for now (the server's file store comes with the server); one free library to read PDFs (`pypdf`); a deleted file is really deleted, like the talk (D102) |
| 16 | **Git** | A branch for each sprint, local commits. After 24 and after 28: everything tested, then **I ask you** before the push and the merge (as you said in the prompt) |
| 17 | **Still parked** (D118, D132) | The server, Razorpay, the video, the pitch, real use, e-mail checks for new logins. They wait for your word |

## Decisions to write after your answers

The agent writes them into [decisions.md](decisions.md), changed where you answered differently.

| # | Decision |
| --- | --- |
| D133 | Sprint 22 first: the seven bugs of the outside review and the odd things of the agent's own test; for each bug a test that fails before the fix (questions 2, 3) |
| D134 | Sprint 23: the owner's Use page (calls, tokens, credits; dollars only in the control room), a budget a month for each company (80 % warning, paid work waits at 100 %, no automatic cheaper model), "what runs by itself" with switches; `/admin` opens the control room (in 22) (questions 6 to 8) |
| D135 | A Tech department that writes code waits for the decision on real agents (D116, D122): after the competition, first a one-day trial outside the app. The safe part, "tools you ask for", is sprint 27 (question 14) |
| D136 | Sprint 24: Hindi on every owner and staff page; the control room stays English; saved sentences stay as written; a person reads the list once (question 9) |
| D137 | Department heads do not answer in rooms (D131 stays). In a department room the owner gives work to each AI employee through its contact (D43); a mention of an employee who does not answer gets a fixed line from code (question 3) |
| D138 | The goods drawn in the office follow the kind of business, from a setting of the template; a small change of the office (D128) (question 4) |
| D139 | The agent may make a local login for the browser check in `businessos`; its password lives only in memory and is never written down (question 5) |
| D140 | Technology, the 13th fixed department (D123, D131), in sprint 25, for new companies only (question 10) |
| D141 | The catalog: AI posts only where the work exists (D59); new posts for people; one new AI post, the Analyst; no blank AI employee (question 11) |
| D142 | The CEO plans a team as a card from closed lists; the owner ticks and presses "Add these" (D81); without the AI's yes, a button shows the catalog (question 12) |
| D143 | A desk for each employee; its threads come only from saved work; writing as in D43 and D114 (question 13) |
| D144 | Sprint 27, tools you ask for: lists built by code from a closed set of field types; no code written by an AI runs; the Tool maker brings Technology to any business that adds it (changes D123 in this one point) (question 14) |
| D145 | Sprint 28, files Aditi may read: kept in the database for now, `pypdf` for PDFs, really deleted on delete, read only when allowed and after D68 (question 15) |
| D146 | Git for group 4: `self-feedback-1` into `main` now; a branch for each sprint, local commits; after 24 and after 28 everything tested, then push and merge only after Mohit's yes (questions 1, 16) |
| D147 | Parked until Mohit says so: the server, Razorpay, the video, the pitch, real use, e-mail checks for new logins (question 17) |

## Not in this group

The server and the first days online (D118); payments that need a key (Razorpay); the video, the pitch and the rehearsals; a coding agent that writes and runs code
(D122); plans and subscriptions (D105: credits only); e-mail checks for new logins (needs a mail service: with the server); streaming the text of a model; free chats
between AI employees; a builder for new automatic chains; more than three parts of a quote; the small card in a full office (D128).

## How it is built

[prompt-group-4-build.md](prompt-group-4-build.md) is the prompt for Sonnet. The steps are those of [start-a-sprint.md](start-a-sprint.md), part B: a branch for
each sprint (`sprint-22` from `plan-group-4`, each next one from the one before), tests with every part, the checkpoint played in Edge on a laptop and a phone
width, a report for each sprint. The rules of the prompt stay: no real money or orders leave the app; nothing is approved by a sentence (D81); the AI never calculates
or decides; model names only in configuration; tests never call a real model; staff see no amounts (D109); no owner names, recordings, keys or `.env` in the repository;
the databases `Business_OS` and `mentoring_db` and the companies "Mohit kumar" and "xtream software" are never touched.
