# Sprint 4 report: Coordination and control

**Sprint:** 4 of 10 (design week 6), 2026-12-13. Board: [sprints/sprint-04.md](../sprints/sprint-04.md).
**Goal:** delegation and resume; approvals and policies; Procurement and Finance; the Restock playbook; the CEO's
summary.
**Checkpoint:** the hero flow works through the API: low stock leads to one recommendation, and the owner approves it.
A rejected or changed request does nothing, and approving twice acts once. **Met** in the tests and in the browser on
Mohit's machine with the real model.

## Result in one paragraph

All 23 sprint tasks are done and nothing was cut. Four AI employees now work together. Isha checks the stock, Neha plans
what to buy and from whom, Rohan checks the money, and Aditi, the CEO, puts **one** request in front of the owner with
the exact items, prices, delivery days and the money that is left. The owner can approve it, change it in their own
words, or reject it. Only "Approve" writes down orders. Nothing leaves the app: the owner still places the orders with
the suppliers. As Mohit asked, **the owner talks to the CEO and not to the employees below** (D43).

## The checkpoint

**The request is correct.** Five restocks with the real model on the candle sample, each compared with a new
calculation: plan, amounts, money left, and every number in the sentences of all four employees. Five of five were
right. Three ran by command and two in the browser. The plan also equals the one on the board, which was calculated
separately before the code was written: ₹24,357.40 to Saat Rang Wax Traders and ₹16,091.60 to Kaanch Ghar Jars and
Boxes, together **₹40,449**, with **₹3,50,567.65** left.

**Approve, change, reject**, in the browser with the real model:

| The owner did | What happened |
| --- | --- |
| Wrote "Please take 100 fewer gift boxes and no candle colour this time" | The old request closed. 30 seconds later a new one came: 271 gift boxes instead of 371, no candle colour, ₹38,154.60. Nothing was ordered |
| Rejected that one, on a phone-sized screen | Closed. Nothing was ordered |
| Pressed "Approve" twice, quickly, on the next one | Two orders, one per supplier, for exactly ₹40,449. The check of all records still agrees |

The tests also approve the same request four times at the same moment from four connections: one set of orders. When the
locks that protect this were removed on purpose, those tests failed.

**Things broken on purpose**, with the stand-in model on the test database:

| What | What happened |
| --- | --- |
| The worker was killed three times in one restock: during Neha's, Rohan's and Aditi's work | Another worker took over each time. One request at the end, and no finished part was done again. The ten minutes the app waits before it calls a worker lost were skipped by moving the clock |
| The waiting job was thrown out of Redis | The app sent it again after two minutes. One request, after two and a half minutes |

## Measured: the real model

| | |
| --- | --- |
| Model | `gemini-3.5-flash-lite` answered every time; the two better ones had reached Google's daily limit |
| Calls | 43, of which 41 were answered. Twice the model was busy |
| One restock | 5 calls, 18 to 29 seconds. 7 calls when an answer had to be corrected |
| One change | 4 to 5 calls, about 30 seconds |
| Cost | **₹0: billing is off.** At paid prices about $0.01 per restock; all 43 calls together $0.10 |
| Sentences that the check refused | 3 of 44. Each was right after one correction, so no sentence was replaced by the plain text from code |

**When the model is busy,** the employee waits a minute and goes on from the same place. This happened once for real;
that restock ended with a right request after a minute and a half. It is not one of the five, because the check command gave
up too early. The command now waits too.

**Our limit of 100 calls a day was enough, but only just:** 99 were used, of which 40 came from sprint 3 and 16 from
the stand-in model, which the limit counts too. No change is needed for normal work. Days with many tests need a plan.

## What was done

| Area | Done |
| --- | --- |
| Delegation (S4-02 to S4-04) | A task hands out parts in a given order, waits without a worker, and goes on when they are done. "Dismiss" closes work nobody wants |
| Rules and approvals (S4-05 to S4-09) | Four answers: allow, act and report, ask, refuse. Everything starts as "ask". Prices, money and rules are checked again at the moment of approving. Staff see the work but no amounts |
| Employees (S4-10 to S4-14) | Neha, Rohan and Aditi. Code looks up the facts and calculates; each asks the model one question. Google sees "Supplier A", never a supplier's name |
| The owner talks to the top (S4-23) | Asking Isha for work is refused and points to Aditi. Problems and requests come from Aditi |
| Change (S4-15) | The model says which item and how much less. Code checks that the owner's sentence really says so and calculates. Anything unclear, more than planned, or about something else is asked again. At most three rounds |
| Screens (S4-17, S4-18) | The request card, the purchase plan, the funds check, and who does which part |
| Checks and delivery (S4-19, S4-20) | 787 backend and 188 frontend tests (542 and 155 after sprint 3), none of which can reach Google. `check-restock` checks the real model. CI runs the whole flow with a real worker and approves twice |

## Not done, or worth knowing

- **"Change" can only make a request smaller.** Another supplier, another day or more of something is answered with "I can
  only change how much is bought". To buy more, the owner orders the rest without the app: there is no screen yet to write
  down an order by hand.
- **The card shows what changed, so read it.** The model could pick the wrong one of two similar items. The card says, for
  example, "Soy wax: 33 kg instead of 65 kg", and nothing is ordered before you approve.
- **"Enough for 30 days" is our assumption.** No owner has confirmed it. It is a setting in the playbook file.
- **Only new companies have the new team.** Existing companies keep theirs. One small thing changed in all of them,
  also in "Mohit kumar": a new column marks the head of the company as the person the owner talks to. No other data there
  was touched.
- **Every new sample looks the same in the list of companies.** There are five candle samples from our tests; only
  the newest, the last in the list, matters. Proposal for sprint 5: show the date in a sample's name, and let the owner
  archive a company.
- **Rules can be changed only through the API.** A screen for them comes in sprint 5.
- **Real companies cannot use this yet:** only samples may be sent to Google while billing is off.
- **After a rejected request,** the next one comes when stock drops again on another day, or when you ask.

## Problems found and fixed

- In the browser, the page said nothing after "Change" while the team worked for half a minute. It now says that Aditi
  is preparing a new request.
- **Found by Mohit at the review:** his restock waited for the next day because the limit of 100 calls was reached, but
  its line only said that Aditi waits for her colleagues. It now says who is held up, why, and until when.
- A long card left a tall empty box beside it, and the yellow warning text was hard to read.
- "Rs. 24,357" was read as the end of a sentence by the number check, which would have refused right answers.
- The backend tests now take 6 to 10 minutes on the laptop. CI is faster. Worth watching.

## Retro

**Went well.** Proving the flow through the API with a stand-in model before building any screen. Writing down the correct
answer on planning day, so "right" was never a matter of opinion. The plan said 11 hours too full, and still nothing had
to be cut.

**Slowed us down.** Test runs on the laptop, and one day's call limit shared by two sprints.

**Not measured.** Mohit's own hours this sprint. Please note them roughly.

## Sprint 5 preview: Hiring and supervision (design week 7)

**Goal (roadmap):** the Employee Factory with probation; Business Overview; Employee Profile; LM Studio; the scenario
generator.
**Checkpoint:** hire an employee with one sentence, and approve from the home screen.

| Area | Expected work |
| --- | --- |
| Employee Factory | "I need someone who reminds customers to pay" becomes a job description; the owner reads it and hires. It refuses what no AI employee may do, for example hiring or firing people |
| Probation | A new employee asks for everything first. The profile shows what it did right and wrong, so the owner can end probation |
| Home screen | Approving already works there. New: the CEO's morning brief, past decisions, a screen for the rules (D37) |
| LM Studio (D33) | A model on your own laptop: free, no daily limit, and the data never leaves it. First on the list to cut |
| Scenario generator (D30) | A model invents test businesses for sprint 6. At the end of the sprint |

**To settle at sprint 5 planning:**

1. **Which work a newly hired employee can really do.** The factory can only combine tools that exist. Research says
   owners would first hire a careful clerk for records and payments.
2. **Is the small model good enough to write a job description?** It should be compared with a better one; that needs a
   few of the 20 free calls a day.
3. **Can your laptop run a useful model in LM Studio?** It needs enough memory. Planning will check.

## For Mohit

1. **Look at the app** at <http://localhost:5173>. Choose the newest "Kumudini Candle Studio (sample)" at the top.
   **Employees**, Aditi, **Prepare a restock**. Then **Overview**.
2. **Press "Why?" on the card,** then try **Change** with your own words, and **Approve**. Then look at **Stock**.
3. **Judge the card as an owner.** Is something missing that you would want to know before saying yes?
4. **Confirm or change "enough for 30 days".**
5. **Start sprint 5** in a new chat with the prompt below. `sprint-04` is merged into `main`.

## Prompt for sprint 5

```text
Start sprint 5 (Hiring and supervision) of BusinessOS. Work like a scrum master, as you did in sprints 1 to 4.

Repo: C:\vscoding\Business_OS\Business_OS. First check that sprint-04 is merged into main. If it is, create the
branch sprint-05 from main. If it is not, stop and tell me.

Read first: AGENTS.md, plan/README.md, plan/conventions.md, plan/decisions.md, plan/reports/sprint-04-report.md,
plan/roadmap.md, plan/research/sprint-briefs/sprint-05.md, and the parts of plan/design-v3.md about the Employee
Factory, probation, the Business Overview and the Employee Profile.

Goal: I hire an AI employee with one sentence, read its job description, and it starts on probation.
Checkpoint: hire by sentence, and approve from the home screen.

Steps:
1. Write the board plan/sprints/sprint-05.md with tasks, acceptance checks, what to cut first, and your questions
   with a recommendation for each. Settle the three points at the end of the sprint 4 report. Wait for my agreement.
2. Build it with tests. Run everything yourself (database, Redis in WSL, backend, frontend, worker, beat) and check it
   in the browser. Do not give me steps to run.
3. Commit and push after each finished part, only when all checks pass, and check that CI is green. Do not merge into
   main; I do that.
4. At the end write plan/reports/sprint-05-report.md with the sprint 6 preview, tell me what to review, and give me
   the prompt for sprint 6.

Rules:
- The owner talks to the CEO or another top post, not to the employees below (D43).
- Google Gemini only, the small model gemini-3.5-flash-lite first (D34). LM Studio is added in this sprint (D33) and is
  the first thing to cut. Claude waits for sprint 9.
- The layout of the screens is not settled: we talk about it together before sprint 9 (D44). Until then follow the
  existing style and keep new screens simple.
- Our limit is 100 model calls a day for the whole app, and stand-in calls count too. Plan the real runs.
- Billing stays off. Only sample companies may be sent to Gemini. The key is GEMINI_API_KEY in .env: never print it,
  log it or commit it. Model names go in configuration, never in code.
- Automated tests and CI never call a real model.
- Research findings are proposals, not requirements (D16). Record new decisions in plan/decisions.md.
- No real money, orders or messages leave the app.
- The repo is public. Never commit the audio, the transcripts or .env.
- Do not touch the databases Business_OS and mentoring_db, or the company "Mohit kumar". Use businessos,
  businessos_test and sample companies only.
- Use simple words with me.
```
