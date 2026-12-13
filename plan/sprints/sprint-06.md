# Sprint 6: Company Builder and Company View

**Status:** done, see [the report](../reports/sprint-06-report.md). Mohit agreed on 2026-12-13, with two changes: department names are fixed, and HR and sub-companies
come later. Decisions D58 to D64.
**Length:** one week. The tasks below add up to about 49 hours; sprint 5 was planned at 48 and nothing was cut. "What to
cut first" says what goes if it is too much.
**Branch:** `sprint-06`, from `main` after `sprint-05` was merged.
**Goal:** Mohit describes a business in plain words, looks through the company it proposes, and creates it. Then he sees
live who is working on what, and who gave the work to whom.
**Checkpoint (design-v3 §14):** the Essential MVP is complete, from the description to the approval. If it is not, sprint 7
goes on with it. Also proven: pressing "Create" twice makes one company, and a clinic or a preschool gets its hard limits
even when the AI forgets them.

Before starting, read `plan/README.md`, `plan/conventions.md`, design-v3 sections 1 (C1), 3, 8 (live updates), 10 (J1, J3)
and 11 (Company View), and `plan/research/sprint-briefs/sprint-06.md` (input, not requirements: D16).

## What Mohit will see at the end

1. **Add company** shows one box: "Tell Aditi about your business". Mohit writes a few sentences, as he would tell a
   friend.
2. A few seconds later Aditi asks **at most four yes-or-no questions**, only about what the text left open, for example
   "Do you bring things to your customers?"
3. Then comes **the proposed company**: what he sells, the departments with one reason each ("Inventory, because you keep
   wet clay and finished pots"), who works there, what nobody can do yet, and the limits that always hold.
4. He changes the names of the company and its employees, removes or adds departments, and presses **Create my company**.
5. He lands on **Company**. Aditi and her team are there. With "Fill it with made-up records" there is something to do, and
   the first reports start.
6. While they work, the cards change by themselves: "Working: Stock report". An arrow goes from Aditi to Neha: "asked for
   Restock plan". Then "Waits for you", and the request is in **Needs you**, as before.

## Decisions (agreed)

Questions 1 to 3 are the three points at the end of the sprint 5 report.

### Question 1. Which model builds companies?

**Recommendation: give the model a small task again, use Haiku, and measure.** It does not invent a company. It reads the
text and answers, for each of our 12 departments: needed, not needed, or not said, with the words of the owner that show
it. It also writes down what is sold, who helps, and what is made or bought. Everything else is built by code from our
files. So a weak answer gives a missing department, which the owner sees and adds, never a dangerous company.

**The measure:** the 8 test businesses, and 4 new ones that I do not use while building (a salon, a preschool, a
laboratory, and an artist like owner O3). Haiku stays if

- at least 10 of 12 have every department that must be there,
- none of the 12 has a department that must not be there, and
- every limit for health, children and licences is there, in all 12.

**Only if Haiku misses this** do I ask the better model, Claude Sonnet 5.5, the same 12 once. It costs 20 times as much
per word: **about $0.25 for all 12, at most $0.50** (about ₹20 to ₹42). Haiku costs about 1 cent. Your yes to this question
also allows that one comparison.

### Question 2. What does a new company do on its first day?

**Recommendation: only AI employees who can really work are created. Nobody is there just for show.**

| Business | Who works from day one | With what |
| --- | --- | --- |
| Every business | Aditi (CEO) | Morning brief, hiring |
| | Rohan (Finance) | Money report every month, payment reminders every Monday |
| With stock | Isha (Inventory), Neha (Procurement) | Stock report, and the restock with Aditi and Rohan |

The other departments, such as classes, repairs or deliveries, are created too. The people from the description stand
there, or "You lead this yourself", and the page says plainly: "No AI employee can do this work yet". Until now the template
put AI employees there who could do nothing.

**HR (Mohit's idea, agreed for later):** the department "People" is one of the 12, so a business with staff can have it now. An
AI employee for HR comes in a later sprint. The app has no attendance or leave records yet, so there would be nothing for HR
to do. Hiring, firing and paying people stay with the owner (D49).

**A new company has no records, so there would be nothing to report.** Two ways:

- **Sample company:** a button **Fill it with made-up records**. Code writes customers, sales, costs and late payers for the
  last 60 days. If the business makes things, it also writes stock, with the goods and materials named in the description. Then the restock
  works in the company Mohit has just described.
- **Real company:** it starts empty. Typing in or importing records is not in this sprint. I propose it for sprint 7 or 8,
  because no real owner can use BusinessOS without it.

### Question 3. How much may the owner change before the company is created?

**Changed by Mohit:** the owner can change the name of the company and of every employee, but not the names of departments.
As recommended: keep or remove each department; add one from our list; add or remove people who help. Aditi and the hard limits stay. If removing a part has a consequence, the
page says so: "Without Procurement nobody prepares restocks".

Jobs, times and rules are not changed here. Afterwards there are **Hire**, **Let go** and **Rules**.

### Question 4. What about a real company, whose text may not be sent?

Today only sample companies may be sent to Claude or Gemini (D27, D55). **Recommendation: that stays, and a real company is
built without AI.** The owner ticks the same 12 questions himself, and the same code makes the same kind of proposal. The same
way also works when the AI is busy or the 100 calls are used up, so nobody is ever stuck.

### Question 5. How many questions does Aditi ask?

The design has a chat with 6 to 10 questions. **Recommendation: at most four, yes or no, all on one page.** They come from our
list, the most important first. Less typing, and the answers need no AI.

### Question 6. Several businesses in one?

Owner O3 teaches, takes orders and sells. **Recommendation: one company with up to five lines of business,** each of a known
kind: makes and sells things, sells bought goods, classes, visits and treatments, projects and orders. The departments of all
lines come together, each once. The proposal and the Company page name the lines.

**Sub-companies (Mohit's idea, for later):** a main company with up to five smaller ones, each with its own team and money, and
one CEO above them all. Today every company is closed to the others, so this needs its own planning, about one sprint. It is
talked through before sprint 9 (D62).

### Question 7. Which hard limits, and who sets them?

**Recommendation:** three, written by us in a file. The owner sees them and cannot remove them:

| If the business is about | Then |
| --- | --- |
| Health, medicine, laboratory | Questions about an illness, and test reports, go to the licensed person. No AI employee answers them |
| Children | Who works with children, accidents, video recordings and the police: only you |
| Another trade with a licence (law, accounts, food, driving) | Signing, filing and talking to inspectors: only you or the licensed person |

The AI and a list of words in our code both look for these. One of the two is enough to set a limit. The limits then stand in
every job description of that company, also for employees hired later.

The research also has tests about discounts, cancellations and "lock my price for ever" (tests 20, 44, 46). They need an employee
at the front desk, who does not exist yet. I propose them for sprint 7.

### Question 8. Model calls, and the old samples

- **Today's calls are used up:** 231 were made, our limit is 100. For 13 December only, you had allowed 400. The new day starts
  at 5:30 in the morning. **Agreed: that allowance may still be used tonight.** I need about 100 calls for the whole sprint; with Haiku
  that is about 3 to 5 cents.
- **Four old candle samples** write reports every Monday, so tomorrow at 8:00 as well, and use calls. **Agreed: they are archived.**
  Nothing is deleted, and you can bring them back. The newest one, "Kumudini Candle Studio, 13 Dec", stays. "Mohit kumar" is
  not touched.

## What to cut first

In this order:

| Order | Cut | Saves | What remains |
| --- | --- | --- | --- |
| 1 | Made-up stock with the goods of the description (S6-11) | 2.5 h | Made-up customers and money for every business. The restock is shown in the candle sample |
| 2 | The movement of the arrows (part of S6-18) | 1 h | Arrows that appear and stay while somebody waits |
| 3 | Adding a department that was not proposed (parts of S6-08 and S6-14) | 1 h | Keep and remove |
| 4 | Overview without the 3-second questions to the server (part of S6-17) | 0.5 h | Overview as today |

**Never cut:** the description, the proposal with keep and remove, the hard limits, a company without stock, the live status,
and who gave work to whom.

**The order of work protects the checkpoint:** describing, proposing and creating run through the API with the stand-in model
before any screen is built.

## Smaller choices

| Choice | Reason |
| --- | --- |
| **The company exists as a draft from the first sentence, with only Aditi in it.** Reading the text is her first task | The owner talks to the CEO (D43). Limits, records of every call, retries and "only in workers" then hold without new code. A draft is not in the list of companies; it can be continued or thrown away |
| **The proposal is a record of its own, not a request in "Needs you"** | The owner edits it, and a request is never edited (D39). "Create" sends exactly what is on the screen, and code checks all of it again |
| **Each reason uses the owner's own words.** Code checks that the words stand in the text; if not, our standard reason is shown | No invented reasons |
| **Phone numbers and email addresses are removed** from the text before it goes to the model | D27 |
| **What a department is called depends on the line of business:** "Classes", "Repairs and visits", "Projects" instead of "Service" | Owners speak of their work, not of functions |
| **Existing companies and samples do not change** | design-v3 §3 |
| **The live stream only says that something changed;** the page then asks for the present state | Nothing can be missed or shown twice, and staff can never read an amount in the stream (D29) |
| **One stream per browser tab, closed while the tab is hidden.** Without a stream the page asks every few seconds, as today | A browser allows only six connections; many open tabs would block the app |
| **People have no live status.** Their card shows name and job | The app does not know what they are doing; that comes with the task view for people (sprint 7) |
| **The tests share the database `businessos_test`,** each worker in its own schema | Faster tests without a new database |
| **New screens stay simple,** in the existing style. The chart of the Company page stays and becomes live | D44 |

## The plan for model calls

Our limit is 100 a day for the whole app. Stand-in checks run on `businessos_test` and cost none of these.

| When | What | Calls |
| --- | --- | --- |
| While building | Trying the question with 3 of the test businesses | 15 |
| Measuring | 12 businesses with Haiku, two runs | 30 |
| | The same with Sonnet 5.5, only if Haiku misses | 15 |
| In the browser | 3 companies: pottery with classes, dance school, and one of Mohit's kind of text | 6 |
| | Their first day: briefs, money reports, reminders, stock report | 15 |
| | A restock in a described company, and one in the candle sample | 12 |
| | One hire in a described company | 3 |
| | **Together** | **96** |

About 5 cents with Haiku. If it all has to happen after 5:30, it is spread over two days, because the employees of the open
samples also need a few calls.

## Order of work

Each part ends green, then is committed and pushed, and CI is checked before the next part starts.

1. Decisions and faster tests: S6-01, S6-02.
2. The Builder: S6-03 to S6-09, S6-12. **Describing and creating can be judged here, through the API.**
3. Made-up records: S6-10, S6-11.
4. Screens of the Builder: S6-13, S6-14.
5. Company View: S6-15 to S6-18.
6. Real model, delivery and report: S6-19 to S6-22.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible;
`ruff check`, `ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board
status changes in the same commit.

## Board

Mark Status as To do, In progress, Done or Blocked, in the same commit as the work. Hours are estimates and include tests.

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S6-01 | Plan | Record the agreed answers in `decisions.md` | Decisions numbered from D58; no open question left on this board | 0.5 | Done (D58 to D64) |
| S6-02 | Infra | **Faster tests:** the backend tests run side by side, each worker in its own schema | All tests pass, side by side and one after the other; under 6 minutes on the laptop (now 8 to 17) | 2 | Done (3 min 58 s side by side, 8 min 20 s one after the other) |
| S6-03 | Backend | **The building blocks,** as configuration: 12 departments with name, question, reason and who works there; the kinds of business; the hard limits | An unknown role, pack or department is refused when the file is loaded; no name of an industry stands in code (tests) | 2.5 | Done |
| S6-04 | Backend | **Draft company:** start with a text, see how far it is, continue, throw away | Not in the list of companies; nothing but the Builder works in it; a double click starts one draft; isolation test per route (tests) | 2.5 | Done |
| S6-05 | Backend | **Reading the description:** Aditi's task; code checks the answer | An invented department, or words the owner did not write, are caught; instructions hidden in the text change nothing; phone numbers never reach the model; too short a text is asked for again (tests) | 3 | Done |
| S6-06 | Backend | **Questions and proposal** by code, with AI or without (Questions 4, 5) | At most four questions; the same answers give the same proposal; with the AI off, and for a real company, the 12 questions lead to a complete proposal without a model call (tests) | 2.5 | Done |
| S6-07 | Backend | **Hard limits** (Question 7) | Clinic, laboratory and preschool get theirs even when the model says nothing; they cannot be removed through the API; somebody hired later has them too (tests) | 1.5 | Done |
| S6-08 | Backend | **Changes and "Create"** (Question 3) | Creating twice, also at the same moment, makes one company; only listed changes are accepted, and a new name for a department is refused; everybody has a manager; without Procurement there is no restock; the company, its employees and schedules are saved together or not at all (tests) | 3 | Done |
| S6-09 | Backend | **Who works on day one** (Question 2): a Finance Manager for every business, with money report and reminders | Every AI employee that is created can do at least one kind of work; a company without stock has no stock work (tests) | 1.5 | Done |
| S6-10 | Backend | **Made-up records, money:** customers, sales, costs and late payers of 60 days, for any business | Only in an empty sample company; the check of all records agrees; somebody is late with paying on any day; runs in the worker, and twice gives it once (tests) | 2 | Done |
| S6-11 | Backend | **Made-up records, stock:** goods and materials from the description, with the existing simulator | Names come from the text, quantities and prices from our file; at least one material runs low; the restock ends in one right request; stock and cash agree (tests) | 2.5 | Done |
| S6-12 | Backend | **The story through the API,** with the stand-in model: text, questions, changes, create, first day, approve | One test with stock, one without, one mixed; all 12 test businesses give a valid company | 1.5 | Done |
| S6-13 | Frontend | **Describe and answer:** the box, the questions, "Continue" for a draft | Works on a laptop and a phone; a reload loses nothing; "AI is busy" leads to the questions, not to a dead end (tests) | 2.5 | Done |
| S6-14 | Frontend | **The proposal:** lines, departments with reasons, people, limits, what nobody can do yet; rename the company and employees, remove or add departments, create | Consequences are said before creating; a double click creates once; limits have no remove button (tests) | 3.5 | Done |
| S6-15 | Backend | **Live status:** for each employee what they do now, for whom they wait, and who gave them the work | Equals the tasks in every state, also "waits for you" and "needs help"; staff see no amounts; isolation test (tests) | 2.5 | Done |
| S6-16 | Backend | **The stream** (Server-Sent Events): a message after each saved change, the missed ones after a break | Nothing is sent for a change that was not saved; no other company's messages; it ends when the login ends; with Redis down the app works on (tests) | 3 | Done |
| S6-17 | Frontend | **Listening:** one stream per tab, used by Company and Overview | After a break the page is right again; without a stream it asks every few seconds; a hidden tab listens to nothing (tests) | 2 | Done |
| S6-18 | Frontend | **Company View:** status on each card, arrows with "asked for ...", the running processes with their step, the lines of business | A restock can be followed from start to "Waits for you" without a reload; an arrow opens the task; readable on a phone, and without the movement for people who switched it off (tests) | 4.5 | Done |
| S6-19 | Backend | **Check of the real model,** apart from the tests: `check-builder` runs the 12 businesses and prints missing, wrong, limits, calls and cost; 4 new descriptions | Question 1 is answered with numbers. It creates no company. CI never runs it | 2 | Done (run 1 missed the bar: one wrong department; after one clearer description, runs 2 and 3 met it: 11 of 12 complete, none wrong, no limit missed) |
| S6-20 | Infra | CI's image job describes a business, creates it twice and reads the stream through the production server; README updated | CI fails if a second company appears or the stream stays silent; no key exists in CI | 1.5 | Done |
| S6-21 | Review | Run everything on Mohit's machine with the real model, in the browser: describe, change, create, first day, restock live, approve, hire | The five capabilities end to end in a company that was described in plain words; time from text to company measured (design: under 5 minutes) | 2 | Done (text to company in 6 to 12 seconds; one fix: the product is called after what the owner sells) |
| S6-22 | Review | `plan/reports/sprint-06-report.md`: done, not done, measured quality, is the Essential MVP complete, sprint 7 preview and prompt | CI green on the last commit | 0.5 | Done |

## The right answer for one test business

"Pottery" from `backend/evals/businesses.json`, read by hand, without any AI. It is the mixed one, like owner O3.

| The text says | So the proposal has |
| --- | --- |
| "We make clay pots and sell them from our small shop" | Line 1, makes and sells things: Production, Inventory, Procurement, Sales |
| "On weekends we teach pottery classes" | Line 2, classes: the department "Classes", Scheduling |
| "We also make gifts that companies order in bulk" | Line 3, projects and orders: Sales, Production (already there) |
| "keep track of who has paid" | Finance |
| "2 people working here and 1 helper who comes in the mornings" | People without names: the owner can type them |
| Nothing about bringing pots to customers, licences or children | Questions: Do you deliver? Do children come to the classes? |

AI employees: Aditi, Rohan, Isha and Neha. Classes, Production, Sales and Scheduling: "No AI employee can do this work yet".

## Data model

| Table | Change |
| --- | --- |
| `companies` | `draft`: true until the owner creates it |
| `company_plans` (new) | company_id, the owner's text, what was read, the answers, the proposal, what was created, status. Design-v3 §9 calls it "blueprint" in the API and has no table for it |
| `events`, `tasks` | Nothing: the stream and the live status read what is there |

## Risks watched

- **Too much for one sprint.** The Builder and the Company View were planned as the two largest screens. See "What to cut
  first".
- **The test businesses are few, and I know 8 of them.** So 4 new ones stay aside until the measuring. The real test is an
  owner, in sprint 8.
- **The AI misses a danger** (a clinic without limits). Two nets: the AI and our word list. A word too much only gives one limit
  too many.
- **The made-up stock does not fit the business** (a pickle shop with strange amounts). It is marked as made up, and it is the
  first thing to cut.
- **An open stream holds a place in the server.** It closes after 30 minutes, for a hidden tab, and at logout; tested with the
  production server in CI.
- **Saying "Essential MVP complete" too early.** S6-21 goes through all five capabilities in a company that was described, not
  in the candle sample only.

## Out of scope for this sprint

Importing or typing in records; sending real companies to an AI; the owner choosing the AI on the dashboard (D57); a process
for service businesses and the demo clock (sprint 7); tasks for people; the process lens; moving employees by drag and drop;
editing departments of a company that exists already; asking Aditi free questions; voice and Hindi screens (a description in
Hindi is tried once, but not promised).

**Proposals, not planned:** an AI employee for HR that keeps attendance and leave, once those records exist; importing records from a file, for the first real owner; showing a new owner what each page is for
(design J1, "short guided tour"), in the layout talk (D44); research tests 20, 44 and 46 with a front desk employee (sprint 7).
