# Sprint 6 report: Company Builder and Company View

**Sprint:** 6 of 10 (design week 8), 2026-12-13. Board: [sprints/sprint-06.md](../sprints/sprint-06.md).
**Goal:** Mohit describes a business in plain words, looks through the company it proposes, and creates it. Then he sees
live who is working on what, and who gave the work to whom.
**Checkpoint:** the Essential MVP is complete. **Met for the five capabilities,** in the tests and in the browser on
Mohit's machine with a real model. Two smaller items of the design are still open; see "Is the Essential MVP complete?".

## Result in one paragraph

All 22 sprint tasks are done and nothing was cut. The owner writes a few sentences about the business. Aditi, the CEO,
asks at most four yes-or-no questions and shows the company before anything is created: departments with the owner's own
words as the reason, the AI employees, the people, and what no AI employee may ever do there. **Create my company** makes
it once, also when pressed twice. A sample company can be filled with made-up records, and its team starts to work. The
**Company** page now lives: each card shows what that employee does, an arrow shows who asked whom, and a restock can be
followed from the start to "Waits for you" without a reload.

## The checkpoint

In the browser, with Claude Haiku 5.5, web, worker and beat running. Times are from pressing the first button, without the
time for writing the text. The design allowed 5 minutes.

| The owner did | What happened |
| --- | --- |
| Described a **pottery with weekend classes** | Two lines of business, 7 departments, 4 AI employees |
| Described a **dance school for children** | The company in 6 seconds. No stock, so no stock employees. The limit **Children** is there |
| Described a **tiffin service**, half in Hindi, in everyday spelling | The company in 12 seconds. The limit **Licence** (food) is there, although "no licence" was answered |
| A text only **in Hindi**, then **Throw away** | Read right, with quotes in Hindi. Nothing was created |
| **Fill it with made-up records** | The first reports were ready 11 to 20 seconds later, live on the page. Clay was out, "so no clay pots or gifts can be made today" |
| Asked Aditi for a restock (candle sample) | Isha, Neha, Rohan, then "Waits for you", in 18 seconds, with the arrows moving along |
| **Approve**, pressed twice quickly (pottery) | One order: 58 kg of clay, ₹6,264. ₹2,97,575 in cash − ₹3,375 held for customers − ₹6,264 = ₹2,87,936 left, as the card said |
| Hired "someone who tells me every Monday how much money came in" (dance school), pressed twice | One employee, Priya. Her job description also forbids speaking with parents about accidents and giving out photos of children |

Afterwards the check of all records agreed in all four companies.

## Is the Essential MVP complete?

| Capability (design-v3 §1) | Now |
| --- | --- |
| C1 Description to company | Yes: 12 of 12 test businesses give a valid company, in seconds |
| C2 Employee creation | Yes, since sprint 5. Also in a described company |
| C3 Real task execution | Yes, since sprint 3 |
| C4 Employee coordination | Yes, since sprint 4. Now visible while it happens |
| C5 Owner supervision | Yes: the live Company View was the missing part |

**Two items on the design's Essential list do not exist yet:**

- **The app is not on the internet.** We moved the deploy to sprint 8 (D15).
- **Notes that an employee keeps for itself, and shared company knowledge** (`memory_notes`, `knowledge_items`). Postponed
  in sprint 3 (D32). Nothing needed them so far. Recommendation: leave them out until a process needs them.

**And one limit matters more than both: a real owner cannot use the app yet.** A real company starts empty, records can
neither be typed in nor imported, and only sample companies may be sent to an AI. Three owners shall test the app in
sprint 8, so this has to be settled in sprint 7 (see the preview).

## Measured: is the small model good enough?

We agreed (D58): at least 10 of 12 test businesses have every department that must be there, none has a wrong one, and
every limit is found. Four of the 12 were kept aside until the measuring.

| Run | Complete | With a wrong department | Limits missed |
| --- | --- | --- | --- |
| 1 | 11 of 12 | **1** (the pickle maker got Scheduling) | 0 |
| 2, after a clearer description of Scheduling | **11 of 12** | 0 | 0 |
| 3, the same again | **11 of 12** | 0 | 0 |

**So Claude Haiku 5.5 stays (D65), and Claude Sonnet was not asked.** It takes 5 seconds and less than a tenth of a cent
for each text.

"Complete" includes 3 businesses where the text left something open and a question to the owner closed it.

**What it still gets wrong:**

- **Beauty parlour, in all three runs:** "often I notice too late that a shade is finished" was read as "keeps no stock".
  The owner sees that Inventory is missing and can add it. I did not tune for this text, because it was one of the four
  that were kept aside.
- **People named in passing are sometimes left out:** "my sister" and "one boy on bike" were not listed under people. The
  owner can add them on the page.

**All 76 real calls of this sprint cost $0.04, about ₹3.50.** The limit of 400 calls was used for 13 December only, as
agreed. `.env` still says 100.

## What was done

| Area | Done |
| --- | --- |
| Company Builder (S6-03 to S6-09) | The model only reads; code checks every quote against the text and builds the company from our files. Questions, proposal, changes, limits that cannot be removed |
| Real companies, without AI (S6-06) | The owner ticks what is true, and the same code makes the proposal. This also works when the AI is busy |
| Made-up records (S6-10, S6-11) | 60 days of customers, sales, costs and late payers, and stock with the owner's own goods. Only in sample companies |
| Screens (S6-13, S6-14, S6-18) | Describe, questions, proposal, live Company page, also on a phone |
| Live updates (S6-15 to S6-17) | One open connection per browser tab. Without Redis the page asks by itself every few seconds |
| Checks and delivery (S6-02, S6-12, S6-19, S6-20) | 1241 backend and 270 frontend tests (1099 and 235 after sprint 5), none of which can reach a model. CI describes a business, creates it twice and listens to the live updates through the production server |
| Faster tests (S6-02) | 4 to 5 minutes, after 8 to 17 |

## Not done, or worth knowing

- **Only the CEO, Finance, Inventory and Procurement have an AI employee.** For Sales, Production, Classes and others the
  page says "No AI employee can do this work yet".
- **The departments of a company that exists cannot be changed.** Only before it is created.
- **HR and sub-companies come later** (D59, D62), as agreed. Sub-companies are on the list for the talk before sprint 9.
- **The made-up numbers are the same kind for every business.** A tiffin service with 25 days of flour in stock is not
  realistic. They are marked as made up.
- **"Gifts that companies order in bulk" counts as "makes things",** not as a line of its own. The departments are the same.
- **Ticking boxes for a real company means up to 19 boxes.** An empty box counts as "not said", and the owner sees the result.
- **Companies made before this sprint also have the live page.** "Mohit kumar" was not touched.

## Problems found and fixed

- **CI failed three times by chance** (`9aba35a`, `90f685d` and the first merge, `3ee0464`). Rows saved at the same moment
  can come back in any order: once the app relied on that (tasks handed out together), once only a test did. And a test that
  looked for the amount "404" found it in a random id. All three are fixed. All backend tests also ran three times with
  the rows shuffled on purpose. Which of them caused the first failure is not certain, because CI did not yet name the
  test that fails. Now it does.
- **The live connection hung,** because the tool that checks our API documentation read the answer to its end. A test found
  it.
- **Found in the browser only:** a chart too wide for the screen with several people; an unticked box that counted as "no";
  the line about made-up records that did not go away.
- **Found with the real model only:** the tiffin service had a product called "Our product". It now has the name of what the
  owner sells.
- **Only on a development machine:** the first visit to a new page can reload it once, when Vite prepares a library. The
  text was saved, and the page offers to continue.

## Retro

**Went well.** The faster tests paid for themselves on the first day. Giving the model a small task, reading instead of
inventing, made the cheapest model good enough, as it did for hiring.

**Slowed us down.** Testing live updates: a test that waits for "something happened" also hears things it did not expect.

**Not measured.** Mohit's own hours this sprint. Please note them roughly.

## Sprint 7 preview: Generality (design week 9)

**Goal (roadmap):** a second, different kind of business does real work, not only a product maker.
**Checkpoint:** a service business runs a whole process of its own, from the enquiry to the invoice.

| Area | Expected work |
| --- | --- |
| A process for service businesses | Enquiry, quote, the owner's approval, work, invoice, reminder. The research says the same steps fit many service firms, with other words |
| An AI employee for it | Somebody in Sales who prepares quotes from the owner's price list |
| Records of a real company | A first way to bring in customers and unpaid bills |
| A larger test of the Builder | 20 businesses instead of 12, also with the two weak spots above |
| Demo clock, tasks for people | If there is time. Both are high on the list of what to cut first |

**To settle at sprint 7 planning:**

1. **Which service business first?** The design says a marketing agency. Recommendation: build the process for the line
   "Projects for clients" and show it with an agency. A dance school and a clinic work differently (monthly fees,
   appointments) and come later.
2. **How do real records get in, before three owners test in sprint 8?** Recommendation: a small import from a table file for
   customers and unpaid bills, and leave the demo clock for later.
3. **May a real company be sent to Claude, if its owner agrees?** Today only samples may (D27, D55). Recommendation: read
   Anthropic's current terms together, then decide. Without a yes, the owners test with a sample of their business.

## For Mohit

1. **Describe a business of your own.** <http://localhost:5173>, **Add company**. Write as you speak, also in Hindi. Is the
   proposed company right? Which question was silly?
2. **Watch a restock live.** Choose the candle sample that is not archived and has the date in its name, open **Company**,
   select Aditi and press **Prepare a restock**. There is one restock at a time, so first answer the one that waits in
   **Overview**.
3. **Look at the three companies** "Mitti Studio", "Nritya Dance School" and "Ghar Ka Khana". Some requests still wait for
   you. Archive the companies you do not need: each one writes reports on Mondays and a brief every morning, and uses calls.
4. **Read the limits** for children, health and licences in the proposal. Do they say what an owner would expect?
5. **Merge `sprint-06` into `main`** when you are satisfied, then start sprint 7 in a new chat with the prompt below.

## Prompt for sprint 7

```text
Start sprint 7 (Generality: a service business runs a process of its own) of BusinessOS. Work like a scrum master, as you
did in sprints 1 to 6.

Repo: C:\vscoding\Business_OS\Business_OS. First check that sprint-06 is merged into main. If it is, create the
branch sprint-07 from main. If it is not, stop and tell me.

Read first: AGENTS.md, plan/README.md, plan/conventions.md, plan/decisions.md, plan/reports/sprint-06-report.md,
plan/roadmap.md, plan/research/sprint-briefs/sprint-07.md, and the parts of plan/design-v3.md about playbooks, the
templates, the service firm, the demo clock and the benchmark.

Goal: a business that sells its work, not goods, runs a whole process: an enquiry comes in, an AI employee prepares a
quote from my price list, I approve it, and later the invoice and the reminder follow.
Checkpoint: a second, different business runs a process.

Steps:
1. Write the board plan/sprints/sprint-07.md with tasks, acceptance checks, what to cut first, and your questions
   with a recommendation for each. Settle the three points at the end of the sprint 6 report. Wait for my agreement.
2. Build it with tests. Run everything yourself (database, Redis in WSL, backend, frontend, worker, beat) and check it
   in the browser. Do not give me steps to run.
3. Commit and push after each finished part, only when all checks pass, and check that CI is green. Do not merge into
   main; I do that.
4. At the end write plan/reports/sprint-07-report.md with the sprint 8 preview, tell me what to review, and give me
   the prompt for sprint 8. Sprint 8 starts with the deploy: say what I have to prepare for it (Docker, accounts).

Rules:
- The owner talks to the CEO or another top post, not to the employees below (D43).
- Models: the cheapest Claude model with little thinking does the daily work; .env already chooses it (D56). Gemini's
  small model is the free choice (routes.json). Build with the stand-in model, and use Claude only when a real answer
  is needed. Tell me before you use a more expensive model, and what it will cost. I have 25 dollars of credit (D55).
- The model only reads, chooses from lists and writes sentences. Code calculates every amount and date, and decides what
  an employee may do (D31, D46, D58).
- Names of departments are fixed (D60). An AI employee only exists if it can really work (D59).
- Not part of this sprint: sub-companies (D62), the owner choosing the AI on the dashboard (D57), HR. We talk about the
  first two before sprint 9.
- The layout of the screens is not settled: we talk about it together before sprint 9 (D44). Until then follow the
  existing style and keep new screens simple.
- Our limit is 100 model calls a day for the whole app, and stand-in calls count too. Plan the real runs, and ask me
  before you raise it.
- Billing at Google stays off. Only sample companies may be sent to Gemini or Claude, unless we decide otherwise at the
  planning. The keys are GEMINI_API_KEY and CLAUDE_API_KEY in .env: never print, log or commit them. Model names go in
  configuration, never in code.
- Automated tests and CI never call a real model.
- Research findings are proposals, not requirements (D16). Record new decisions in plan/decisions.md.
- No real money, orders or messages leave the app.
- The repo is public. Never commit the audio, the transcripts or .env.
- Do not touch the databases Business_OS and mentoring_db, or the company "Mohit kumar". Use businessos,
  businessos_test and sample companies only.
- Use simple words with me.
```
