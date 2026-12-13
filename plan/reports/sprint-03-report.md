# Sprint 3 report: Engine

**Sprint:** 3 of 10 (design week 5), 2026-12-13. Board: [sprints/sprint-03.md](../sprints/sprint-03.md).
**Goal:** the task engine, the model gateway with one adapter, the agent runtime with tools, and the Inventory Manager.
**Checkpoint:** the Inventory Manager's report is correct, and a job delivered twice runs once. **Met** on Mohit's
machine with the real model, and in CI with a stand-in model.

## Result in one paragraph

All 25 sprint tasks are done and nothing was cut. The first AI employee works: Isha, the Inventory Manager, checks the
stock when the owner asks, every Monday at 8:00, and when a material drops to its reorder level. The numbers in the
report are calculated by code; the AI writes the sentences, and code compares every number in them, and the list of
items, with the calculation before anyone sees them. One thing needs a decision before sprint 4: **Google's free tier allows only 20
questions a day to each of the two better models**, which is too few for four employees working together.

## The checkpoint, as run on Mohit's machine

**The report is correct.** Ten reports with the real model, on the candle sample. All ten equal the calculated answer,
and no sentence had to be replaced. A plain database query that shares no code with the app gives the same tables:

| To reorder | Left | Lasts | Reorder at | | Can still be made | Pieces | Stopped by |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Cotton wick | 326 pcs | 7 days | 14 days | | Tealights, pack of 6 | 54 | Cotton wick |
| Soy wax | 37.93 kg | 11 days | 14 days | | Hand-painted candle | 66 | Candle colour |
| Gift box | 221 pcs | 11 days | 16 days | | Sandalwood jar candle | 99 | Sandalwood fragrance |
| Printed label | 221 pcs | 11 days | 16 days | | Rose jar candle | 122 | Glass jar |
| Glass jar | 122 pcs | 12 days | 16 days | | | | |
| Candle colour | 366 g | 14 days | 14 days | | | | |

The tests also compare the report with the simulator's own count, which never reads the database, for three different
histories; and they change a report in 19 ways (a number, a unit, an invented item, a missing one...). Each is caught.

**A job delivered many times runs once.** With the stand-in model, two worker processes got seven copies of one job, six of
them within the same moment: one did the work, the other skipped each copy. CI repeats this on every push. When the rule that protects it
was removed on purpose, the check failed with seven runs.

**Things broken on purpose** (the first two with the real model, the third with the stand-in on the test database):

| What | What happened |
| --- | --- |
| The waiting job was deleted from Redis | The app noticed after two minutes, sent it again, and the report was written once |
| The worker was killed in the middle of a report | Ten minutes later, when its claim ended, the app gave the task to the new worker, which finished it once. The first try is marked as interrupted |
| A company that is not a sample asked for a report | The AI service was not asked; the task says why and waits for the owner |

## Measured: the real model

| Model | Answered | Average time per answer | Cost of a report at paid prices |
| --- | --- | --- | --- |
| `gemini-4-hydrogen` (first choice) | 5 of 12 | 4.6 s | about $0.010 |
| `gemini-3.8-flash` (substitute) | 1 of 7 | 29 s | not measured: it never wrote a whole report |
| `gemini-3.5-flash-lite` (last substitute) | 17 of 17 | 1.5 s | about $0.0013 |

- Every call without an answer in this table was refused because of the daily limit. On planning day, before the limit,
  the reason was "high demand".
- **Nothing was paid:** billing is off. The estimate in the plan was $0.03 per report; it is a third of that or less.
- **Two reports were written by Hydrogen, one by three models in turn, and seven by Flash-Lite**, because the two
  better models had reached their limit of 20 questions a day. Hydrogen's sentences say more; Flash-Lite's are short and
  correct.
- The app now recognises that limit, uses the next model at once, and asks the better one again when Google's day
  starts (13:30 in India in winter).

## What was done

| Area | Done |
| --- | --- |
| Engine (S3-02 to S3-07) | Schedules and events create tasks; one worker claims a task; failures wait 1, 5 and 15 minutes, then ask for help; lost jobs and dead workers are found every minute |
| Model gateway (S3-08 to S3-10) | Tiers instead of model names, a substitute when a model is busy, limits per task, employee, day and month that two workers cannot pass together |
| Safety (S3-11) | Only sample companies are sent to Google; no company or contact names in any request; the key appears in no log, error or record |
| Employee, runtime, tools (S3-12 to S3-16) | A job description per employee, three read-only tools, a gate that refuses any other tool, and the checked stock report |
| API and money rule (S3-17, S3-18) | Read tasks step by step, ask for work, try again; the Money page and amounts are for the owner only |
| Screens (S3-20 to S3-22) | "Team today" and "Needs you" with real work, a task drawer with the report and every step, and an employee profile with "Check stock now" |
| Checks and delivery (S3-19, S3-23, S3-24) | 542 backend and 155 frontend tests (291 and 104 after sprint 2), none of which can reach Google; two commands that check the real model; README steps for PowerShell and cmd |

## Not done, or worth knowing

- **The AI's sentences can still be wrong in ways the check cannot see.** It compares every number, and the items in the
  list. It cannot catch an item named in a sentence without a number, or two correct numbers swapped in one sentence
  that names both items. The tables are always right, because code makes them.
- **Only Isha works.** The other AI employees say "cannot work yet". Only companies created from now on have Isha's
  job; older sample companies do not.
- **Real companies get no reports yet.** Their Monday report will end in "Needs help" until Google's billing is on or
  another provider may see real data. Nobody has a real company in the app yet.
- **Reactions take up to a minute,** because the app looks for new events once a minute. "Check stock now" starts at once.
- **A task that needs help stays under "Needs you"** until someone tries it again; there is no "dismiss" yet.
- **If a worker dies in the middle of a task, the owner waits about ten minutes** for that task. Other tasks go on.
- **`check-models` is not counted in our own limits,** but Google counts it.
- If Redis is down, asking for work takes about 4 seconds on Windows. The request is saved and runs later.

## Problems found and fixed

- Google reports the daily limit with the same code as "too many requests this minute". The app first treated both the
  same and wasted two calls on every report. Only the check with the real model showed this.
- Google's own Python library repeats failed calls by itself, which would have escaped our limits. The app sends plain
  requests instead.
- The frontend tests fail with "Vitest failed to find the runner" when a window starts in `c:\` with a small c. One
  commit (`dfab50a`) was pushed before this was understood; its code was fine and its CI passed. The README has the fix.

## Retro

**Went well.** Letting code calculate and the AI explain made "correct" something a test can decide. Trying the real
model on planning day led to the substitutes, and without them eight of the ten reports would have had to wait.

**Slowed us down.** The free tier's limits: they are not published per model, so they were found by hitting them.

**Not measured.** Mohit's own hours this sprint. Please note them roughly.

## Sprint 4 preview: Coordination and control (design week 6)

**Goal (roadmap):** the Claude adapter; delegation and resume; approvals and policies; Procurement and Finance; the
Restock playbook; the CEO's summary.
**Checkpoint:** the hero flow works through the API: low stock leads to one recommendation, and the owner approves it.

| Area | Expected work |
| --- | --- |
| Claude adapter (D33) | First, so that the rest is built and tested with a dependable model |
| Delegation and resume | A task hands parts to colleagues, waits, and continues when they are done |
| Approvals and policies | Tools that change something; rules decide what is allowed, asked or refused; the exact action and amount are fixed when the owner approves |
| Procurement and Finance | Compare suppliers and prices; check cash, without the money held for customers |
| Restock playbook and CEO | Inventory, then Procurement, then Finance, then one recommendation to the owner |

**This is the fullest sprint so far, and the one with the roadmap's first trigger to cut** (the hero flow not working by
its end). Planning will propose what to leave out first.

**To settle at sprint 4 planning:**

1. **Which model does the daily work?** One hero flow needs roughly 10 questions (an estimate: four employees, two or three
   each), so the free limit allows about four good ones a day. Recommendation: use the Claude credit for
   development, and keep Gemini as the substitute. Gemini's billing can then stay off in sprint 4.
2. **The five proposals of the [research brief](../research/sprint-briefs/sprint-04.md)** for approval rules, for example
   "act and report" between allow and ask, and limits on quantity as well as money.
3. **What happens to a task nobody wants any more:** a "dismiss" button, or automatically when a newer one succeeds.

## For Mohit

1. **Look at the app** at <http://localhost:5173>: choose the newest "Kumudini Candle Studio (sample)" at the top. Open
   **Overview**, then a report under "Team today", then "Show details". Then **Employees**, Isha, **Check stock now**.
2. **Read one report as an owner would.** Is it what you would want on a Monday morning? Is anything missing?
3. **Review Isha's job description** in `backend/roles_data/inventory_manager.json`.
4. **Check the Claude credit:** is the $25 in the Claude Console (platform.claude.com), where API keys are made? Credit
   in the Claude app cannot be used by BusinessOS.
5. **Review and merge** `sprint-03` into `main`, then say "start sprint 4".
