# Sprint 2 report: Data

**Sprint:** 2 of 10 (design week 4), 2026-12-13. Board: [sprints/sprint-02.md](../sprints/sprint-02.md).
**Goal:** contacts, ledger, inventory pack, and Scenario Kit stages 1 to 3 with the candle scenario.
**Checkpoint:** simulated sales run, and stock and cash reconcile. **Met** on Mohit's machine and in CI.

## Result in one paragraph

All 21 sprint tasks are done and nothing was cut. One command creates a made-up candle studio with half a year of
history (627 sales orders, 39 purchase orders, 1,979 pieces made), and 12 checks confirm that its stock and money
agree. The Overview, Money and Stock pages show the same totals. One item is still open and is Mohit's: **choosing
the AI provider and putting its key in `.env` before sprint 3 (S1-17).**

## The checkpoint, as run on Mohit's machine

| | `reconcile` command | Browser |
| --- | --- | --- |
| Cash | ₹4,20,786.65 | ₹4,20,786.65 |
| Of it held for customers | ₹20,970 | ₹20,970 |
| Owed by customers | ₹97,221 | ₹97,221 |
| Promised to suppliers | ₹8,800 | ₹8,800 |

PostgreSQL, Redis, Flask, Vite, the worker and beat ran together. A scripted Edge browser went through the Overview,
Money and Stock pages and the stock history drawer, at laptop and phone size, for the sample with data and for an
empty company.

**Why the check means something.** Stock is calculated from movements, so comparing it with itself always passes.
Instead the simulator keeps its own separate count, and the checks compare different kinds of record: sales with
stock and with money owed, recipes with materials used, every entry with the audit log. A test changes or removes one
record in 13 different ways; the checks notice each one and name the record.

## What was done

| Area | Done |
| --- | --- |
| Contacts and ledger (S2-02 to S2-04) | Customers, suppliers, clients and partners with fields a template can add; a ledger where cash, money held for customers, debts and promises are always calculated; several steps saved together or not at all |
| Inventory pack (S2-05 to S2-08) | Items, recipes, exact g/kg and ml/l quantities, stock that cannot go below zero, price history, purchase orders, sales orders, advances, part payments, marketplace payouts |
| Scenario Kit (S2-09 to S2-12) | The candle archetype with a source for every number, the reviewed candle studio, the day-by-day simulator with six incidents, `load-scenario` and `reconcile` |
| API and pages (S2-13 to S2-17) | Seven read-only lists and totals, `GET /overview`, the Key numbers panel, the Money and Stock pages |
| Tests and delivery (S2-18 to S2-20) | 291 backend and 104 frontend tests (90 and 62 after sprint 1); CI loads and reconciles the sample inside the production image; README steps for PowerShell and Command Prompt |

## Not done, or worth knowing

- **S1-17, the AI provider (D3).** Update after the review: Mohit chose Google Gemini for now (D24) and the key is in
  `.env`. Flash and Flash-Lite answer; the Pro model is refused on this key (quota), so sprint 3 must plan the `reasoning` tier around that.
- **The sample ages.** Its history ends on the day it is loaded, so "Orders this week" drops to 0 a week later. Load a
  new one for a demo. The demo clock in sprint 7 solves this properly.
- **Other seeds tell other stories.** With seed 1 the wax lasts about 11 more days; with seed 2 it has run out and 18
  ordinary orders are waiting.
- **The numbers are only as good as their sources.** Most of the peak-season evidence is from US businesses, and
  Indian candle prices are assumptions, marked as such in the file.
- **Anyone who belongs to a company can read its Money page,** including a member with the role "staff". Nobody can be
  invited yet, so this affects no one today. See the proposals.

## Problems found and fixed

- The sample-data check accepted an email at `notexample.com`; now only `example.com` addresses pass.
- The "forgotten wax order" first stopped 56 orders, because the wax ran out completely. It now leaves the wax low,
  which is what sprint 3's Inventory Manager needs to notice.
- Emptying the test database had made the tests three times slower; they now use a faster way.
- `baseUrl` in `jsconfig.json` is gone (checked with TypeScript 6). VS Code may show the old warning until
  its window is reloaded.

## Retro

**Went well.** Agreeing on the three open questions first meant no rework in the ledger. Running the real
thing found two problems the tests did not: amounts not lined up in tables, and the wax running out.

**Slowed us down.** Half a year of history takes about 45 seconds to create, because every step goes through the real
services with their checks. That is within the limit set in the plan, but the full backend tests now take about 4
minutes (`pytest -m "not slow"` takes 1 to 2).

**Not measured.** Mohit's own hours this sprint. The capacity plan depends on them, so please note them roughly.

## Proposals for the board (nothing is built)

1. **Only the owner sees Money** unless they allow more, decided before the first invitation to a staff member.
2. **The scenario generator** (a model writes new sample businesses) in sprint 5 or 6, before sprint 7's 20-case
   benchmark (D21).

## Sprint 3 preview: Engine (design week 5)

**Goal (roadmap):** the tick, dispatcher, queues, workers and retries; the model gateway with one provider; the agent
runtime and its tools; the Inventory Manager.
**Checkpoint:** the Inventory Manager's report is correct; a job delivered twice runs once.

| Area | Expected work |
| --- | --- |
| Engine | Events and schedules create tasks; a task is claimed by one worker only; failed jobs retry a limited number of times, then ask for help |
| Model gateway | One interface, one provider; model names in settings; token use and cost recorded |
| Agent runtime and tools | Tools that call this sprint's services; each AI employee gets only the tools its job allows |
| Inventory Manager | Reports what to reorder, and how many of each product can still be made and which material blocks it. The candle sample is its test: the correct answer is calculated, so the report can be marked right or wrong |
| Frontend | Real tasks under "Team today" |

**To settle at sprint 3 planning:** the provider and key (S1-17); a monthly spending limit for model calls while
developing; which schedules to support first (the research suggests a weekly routine and a fixed day of the month).

## For Mohit

1. **Look at the app:** choose "Kumudini Candle Studio (sample)" at the top, then open Overview, Money and Stock.
2. **Review the made-up business** in `backend/scenarios_data/specs/candle_studio.json` and the typical numbers in
   `backend/scenarios_data/archetypes/handmade_candles.json`. Do prices, quantities and customers look believable for
   India?
3. **Review and merge** `sprint-02` into `main`.
4. **Choose the AI provider and put its key in `.env`** (S1-17). The recommendation and prices are in the
   [sprint 1 report](sprint-01-report.md).
5. Answer the two proposals above, then say "start sprint 3".
