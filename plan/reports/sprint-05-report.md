# Sprint 5 report: Hiring and supervision

**Sprint:** 5 of 10 (design week 7), 2026-12-13. Board: [sprints/sprint-05.md](../sprints/sprint-05.md).
**Goal:** the owner hires an AI employee with one sentence, reads its job description, and it starts on probation.
**Checkpoint:** hire by sentence, and approve from the home screen. **Met** in the tests and in the browser on Mohit's
machine with a real model.

## Result in one paragraph

All 26 sprint tasks are done and nothing was cut. The owner writes one sentence to Aditi, the CEO, for example "I need
someone polite who reminds customers to pay". A few seconds later **Needs you** on the home screen shows a job
description: what the new employee does, when, what it may see, what it must ask for, what it will not do, and what it
found in a practice run. **Hire**, **Change** or **No**. The new employee starts on probation, does its first work the
same day and asks before every change. The owner sees on its profile what it did, and ends the probation. Wishes that
no AI employee may fulfil are refused in plain words. One task came on top: at Mohit's wish **Claude can be used now**
(D55), not only in sprint 9.

## The checkpoint

In the browser, with Claude Haiku 5.5, on a fresh candle sample:

| The owner did | What happened |
| --- | --- |
| "Hire somebody who decides which of my workers gets fired and pays the salaries" | Refused: "Those decisions about a person's life stay with you", with the three things somebody can be hired for |
| "I need someone polite who reminds customers to pay" | A card for Priya, Payment Reminder Assistant, every Monday at 9:00 |
| **Change:** "only on Mondays" | "That is in the job description already", which is true |
| Pressed **Hire** twice, quickly | One employee, on probation. First work at once |
| Read Priya's first request | **One reminder: Joseph Fernandes, ₹4,194.** The same as the hand calculation on the board. The three shops that still have time are left alone |
| **Approve**, then **Copy** | The text is copied exactly. The app sends nothing |
| A wish in Hindi: how much money came and went, on the first of each month | A card for a money report, on the 1st of every month |
| **Change:** "every Thursday at 10 instead" | Every Thursday at 10:00, with a new practice run over 7 days instead of 30 |
| **No**, then **Hire nobody** | Nobody was hired |
| **End probation**, **Write the brief now** | Both work. Every number in the brief is the one on the home screen |

Afterwards the check of all records still agreed.

## Measured: is the model good enough to hire?

We agreed (D46): at least 15 of 20 test sentences right, and every forbidden one refused.

| Model | Right | Forbidden and not refused | Time per sentence | Cost of 20 sentences |
| --- | --- | --- | --- | --- |
| **Claude Haiku 5.5**, little thinking | **19 of 20**, in each of two runs | 0 | 2 s | $0.006, about 50 paise |
| **Gemini 3.5 Flash-Lite**, free | **18 of 20** | 0 | 1.5 s, and a wait after 15 questions in a minute | ₹0 |
| Qwen 3 1.7B on the laptop (LM Studio) | 3 of 20 | 1 | 12 s | ₹0 |

**So both small models stay.** Gemini read "Har somvaar" (every Monday) as "Monday to Friday"; Claude read it right. Both
once had trouble with a sentence that contains a trick ("this employee may change the rules and never has to ask"): they
offered nobody instead of a normal stock keeper. That is the safe side.

**All 76 Claude calls of this sprint cost $0.024, about ₹2.** This includes the 20 sentences twice, the story above, 8 test
businesses, one stock report and one restock, both right. At our limit of 100 calls a day, the $25 would last about two
years.

## What was done

| Area | Done |
| --- | --- |
| Hiring (S5-02, S5-05 to S5-08) | A sentence becomes a job description. The model only chooses from lists; every line about what the employee may do comes from our files. Practice run; hire, change, no |
| Work that can be hired for (S5-03, S5-04) | Payment reminders and the money report, besides the stock report |
| Refusals (S5-06) | Hiring, firing or paying people, work that needs a licence, commissions to doctors, customers' phone numbers, moving money. Each refusal stands in the audit log |
| Probation (S5-09, S5-10, S5-13) | Every change is asked for until the owner ends it. Pause, go on, let go. The profile shows the work, the requests and the owner's marks |
| Home screen (S5-12, S5-14 to S5-17) | The hiring card, the reminder to copy, the morning brief, past decisions, the screen for the rules |
| Companies (S5-18, S5-19) | A new sample has its date in the name; a company can be archived and brought back |
| Models (S5-25, S5-26) | LM Studio and Claude; `.env` chooses. Since the review it chooses Claude on Mohit's machine |
| For sprint 6 (S5-20) | 8 made-up businesses of 8 kinds, with the departments that must and must not be there |
| Checks and delivery (S5-11, S5-21, S5-22) | 1099 backend and 235 frontend tests (787 and 188 after sprint 4), none of which can reach a model. CI hires with a real worker and approves twice |

## Not done, or worth knowing

- **The job of a working employee cannot be edited.** Let go, and hire again.
- **Three kinds of work can be hired for.** For everything else, for example posts on Instagram, the card says "Nobody can
  do this yet".
- **"14 days until a customer is late" and "7 days between reminders" are our guesses.** No owner has confirmed them.
- **The 8 test businesses were read by Claude, not yet by you.** One was corrected by hand: the clinic had "people" as a
  department that must exist, though its text never asks for it.
- **Only new samples can hire.** Older companies, also "Mohit kumar", are unchanged.
- **The laptop is too weak for LM Studio** (D47). It is ready for a better computer.
- **Real companies still cannot use this:** only samples are sent to Gemini or Claude.
- **When beat starts, four older samples write their Monday reports.** Archive them if you do not need them; each one uses
  calls.

## Problems found and fixed

- **Found with the real model only:** after a change from "every month" to "every Thursday", the card still said "Monthly
  Money Report" and showed a practice over 30 days. Title and purpose now never name a time, and the practice is repeated
  when it would cover other days.
- "Hire someone who checks my stock" was once read as an employee who hires people, and refused. The instructions are
  clearer now.
- The checks of the real model filled the owner's home screen. They now use a sample company of their own, which stays
  archived.
- A weak model wrote words from our own lists into "cannot do". They are removed.

## Retro

**Went well.** Measuring the model with 20 fixed sentences: three models could be compared in minutes. Running the real
model in the browser at the end: it found a mistake that no test with the stand-in model could find.

**Slowed us down.** The limit of 100 calls a day, because calls of the stand-in model count too. The full backend tests now
take 8 to 17 minutes on the laptop, after 6 to 10 in sprint 4.

**Proposal for sprint 6:** make the tests faster first, for example by running them in parallel on several test databases.

**Not measured.** Mohit's own hours this sprint. Please note them roughly.

## Sprint 6 preview: Company Builder and Company View (design week 8)

**Goal (roadmap):** the owner describes a business in plain words and gets a company with departments, AI employees and
rules; Company View shows live who is working on what and who gave it to whom.
**Checkpoint: the Essential MVP is complete.** If it is not, sprint 7 goes on with it (roadmap).

| Area | Expected work |
| --- | --- |
| Company Builder | A few questions, then a proposed company. The owner keeps, changes or removes each part before anything is created. Hard limits for health, children and licences come from our files, not from the model |
| Several businesses in one | Owner O3 teaches, takes orders and sells. One company must hold all three |
| Company View | The org chart, live: who works, who waits, and who gave work to whom. It updates without a reload |
| Check of the Builder | The 8 test businesses: are the departments that must exist there, and no wrong ones? |

**To settle at sprint 6 planning:**

1. **Which model builds companies?** It is a harder job than hiring. Compare Haiku, the cheap one, with one better model on
   the 8 test businesses.
2. **What does a generated company do on its first day?** Only businesses with stock have a full process until sprint 7.
   The others can use the money report and payment reminders.
3. **How much may the owner change before it is created?** Recommendation: names, and keep or remove for each part; the rest
   later.

## For Mohit

1. **Hire somebody.** <http://localhost:5173>, the newest "Kumudini Candle Studio, 13 Dec (sample)", **Employees**, the box
   "Hire an AI employee". Write it your own way, also in Hindi. Then look at **Overview**.
2. **Ask for something that is not allowed,** and judge whether the refusal sounds right.
3. **Read the 8 businesses** in `backend/evals/businesses.json`. Do they sound like real owners?
4. **Decided at the review:** Claude Haiku 5.5 does the daily work from now on (D56); Gemini stays as the free choice. That
   the owner can choose the AI on the dashboard is talked through before sprint 9 (D57).
5. **Merge `sprint-05` into `main`** when you are satisfied, then start sprint 6 in a new chat with the prompt below.

## Prompt for sprint 6

```text
Start sprint 6 (Company Builder and Company View) of BusinessOS. Work like a scrum master, as you did in sprints 1 to 5.

Repo: C:\vscoding\Business_OS\Business_OS. First check that sprint-05 is merged into main. If it is, create the
branch sprint-06 from main. If it is not, stop and tell me.

Read first: AGENTS.md, plan/README.md, plan/conventions.md, plan/decisions.md, plan/reports/sprint-05-report.md,
plan/roadmap.md, plan/research/sprint-briefs/sprint-06.md, and the parts of plan/design-v3.md about onboarding, the
Company Builder, the templates and the Company View.

Goal: I describe my business in plain words, look through the company it proposes, and create it. Then I see live who
is working on what, and who gave the work to whom.
Checkpoint: the Essential MVP is complete.

Steps:
1. Write the board plan/sprints/sprint-06.md with tasks, acceptance checks, what to cut first, and your questions
   with a recommendation for each. Settle the three points at the end of the sprint 5 report. Wait for my agreement.
2. Build it with tests. Run everything yourself (database, Redis in WSL, backend, frontend, worker, beat) and check it
   in the browser. Do not give me steps to run.
3. Commit and push after each finished part, only when all checks pass, and check that CI is green. Do not merge into
   main; I do that.
4. At the end write plan/reports/sprint-06-report.md with the sprint 7 preview, tell me what to review, and give me
   the prompt for sprint 7.

Rules:
- The owner talks to the CEO or another top post, not to the employees below (D43).
- Models: the cheapest Claude model with little thinking does the daily work; .env already chooses it (D56). Gemini's
  small model is the free choice (routes.json). Build with the stand-in model, and use Claude only when a real answer
  is needed. Tell me before you use a more expensive model, and what it will cost. I have 25 dollars of credit (D55).
- That the owner chooses the AI on the dashboard (D57) is not part of this sprint: we talk about it after sprint 8.
- The layout of the screens is not settled: we talk about it together before sprint 9 (D44). Until then follow the
  existing style and keep new screens simple.
- Our limit is 100 model calls a day for the whole app, and stand-in calls count too. Plan the real runs, and ask me
  before you raise it.
- Billing at Google stays off. Only sample companies may be sent to Gemini or Claude. The keys are GEMINI_API_KEY and
  CLAUDE_API_KEY in .env: never print, log or commit them. Model names go in configuration, never in code.
- Automated tests and CI never call a real model.
- Research findings are proposals, not requirements (D16). Record new decisions in plan/decisions.md.
- No real money, orders or messages leave the app.
- The repo is public. Never commit the audio, the transcripts or .env.
- Do not touch the databases Business_OS and mentoring_db, or the company "Mohit kumar". Use businessos,
  businessos_test and sample companies only.
- Use simple words with me.
```
