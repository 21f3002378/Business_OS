# Sprint 23: What the AI costs, and what runs by itself. Report

Built on 2026-12-16 on the branch `sprint-23`, local commits.

## Done

| What | How it is now |
| --- | --- |
| Control → Use | This month (AI calls, or credits when they are on), today, the forecast, the last 30 days, and by employee, department, kind of work and level. No dollars |
| Wallet | One line: this month for all companies of the login |
| Budget | Credits a month for each company. Paid work waits when it is used up, free work goes on, a higher budget or the 1st wakes it. A line on Home and one notice at 80 % |
| Rules → What runs by itself | Each automatic chain: what, when, who, with a switch. Off stays off when posts change |
| Control room | A company's use by employee and department, with the cost in dollars |
| This company | After how many days without an answer you are asked about a quote (1 to 60; only with the client work pack) |
| Money | This month's money by way: cash, UPI, bank, and "Not said" |

## Decided on the way (agent)

- The budget is kept in the company's settings; no new table and no migration.
- A switch that waits for a post cannot be turned on; the line says why.
- The follow-up days are served by the client work pack's own API, because the core may not import a pack.

## Checks

- Backend: ruff, the full test run (new: `test_use`, `test_budgets`, `test_recipes`, `test_small_screens`). Frontend: 610 tests, lint, build.
- `browser-check.mjs smoke`: 13 pages at 1366×700 and 390×844, all ok.
- AI cost: nothing. No real model was called.

## For the review at stop 2

- With credits off (as on this laptop) the budget stops nothing. To see it stop work, switch credits on in the control room in a test copy.
