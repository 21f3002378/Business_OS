# Sprint 23: What the AI costs, and what runs by itself

**Status:** planned on 2026-12-16 (group 4, [plan](../group-4-plan.md)). Check it again against the code of `sprint-22` before building.
**Need:** must. **Size:** about 34 hours. **Ready by, at the latest:** Wednesday, 23 December.
**Branch:** `sprint-23`, from `sprint-22`. Local commits only (D146).
**Goal:** an owner sees what the AI does and costs, by day, month, department and employee, can set a budget for each company, and sees every chain of work that starts
by itself, with a switch.
**Checkpoint:** the owner of the candle sample opens Control, **Use**: today, this month, the forecast and the table by employee are equal to the records (test); with a
budget of 10 credits the sixth paid task waits and free work goes on; a chain that was switched off starts nothing at its time.

## What you will see at the end

1. **Control → Use** (owner only): one large number "Credits used this month" (or, while credits are off, "AI calls this month"), the forecast for the month, a bar for
   each of the last 30 days, and tables by employee, by department, by level (light, normal, strong) and by kind of work, with calls, words (tokens) and credits.
2. On the **Wallet** page: the same month for all companies of the login together.
3. **A budget for each company** (on the Use page): credits a month. At 80 % a line on Home and a notice; at 100 % paid work waits with the reason, free work goes on;
   raising the budget or the 1st of the month lets it start by itself.
4. **Rules → What runs by itself:** every automatic chain in one sentence ("Every Monday at 8:00 Isha checks the stock", "When a material reaches its reorder level:
   Isha, then Neha, then Rohan, then Aditi asks you"), each with a switch.
5. In the **control room**, a company's use by employee and department (names and numbers only, D106).
6. Two small screens left from group 3: "Ask after a quote after how many days" (This company) and "Money this month, by way" (Money).

## Questions (answered in the [plan of group 4](../group-4-plan.md))

| # in the plan | Question | Recommendation |
| --- | --- | --- |
| 6 | What does the owner see? | Calls, tokens, credits; dollars only in the control room |
| 7 | The budget | Credits a month; 80 % warning; paid work waits at 100 %; no automatic cheaper model |
| 8 | What runs by itself | Each chain with a switch; no builder for new chains |

## What was checked in the code (2026-12-16)

| Finding | Where | What it means |
| --- | --- | --- |
| Every model call is a row with company, tier, provider, model, tokens in and out, and the cost in millionths of a dollar; a run knows its task and member | `backend/app/models/work.py:161-205` (`Run`, `RunStep`) | The Use page needs no new table: run steps → runs → members → departments |
| The control room counts calls, tokens and cost since a day, by day, kind of work and model, for all companies | `backend/app/services/control_room.py:33-180` (`_calls`, `_use`, `by_day`, `by_kind_of_work`, `by_model`) | `services/use.py` follows the same pattern for one owner's companies |
| Credits are booked when a task at the top is claimed, only when credits are on (`app_settings` `credits_on`), with company and task; "Waiting for credits" is a state | `backend/app/services/credits.py:34-35, 45-46, 136-177`; called from `backend/app/services/tasks.py:300` | The budget is checked in the same place and uses the same waiting state |
| Prices per kind of work and a factor per level (strong = 3 times) | `backend/credits_data/prices.json`; `credits.price_for` | The forecast and the budget use them |
| After a recharge, waiting work wakes up | `credits.wake_waiting`, `credits.wake_all_waiting` (`backend/app/services/credits.py:274-321`) | Raising a budget does the same for one company |
| Triggers have `enabled`, a `cron` or an `event_type`, and `target.label` / `target.member_id`; playbooks are switched by the posts (a process waits while a post is missing) | `backend/app/models/work.py:135-158`; `backend/app/services/profile.py:83-96` (`works_when`); `backend/app/services/posts.py:173` (`refresh_playbooks`) | Recipes switch **triggers** only; a playbook's own `enabled` stays with the posts |
| The follow-up days are a setting inside the quote playbook (default 7); no screen changes it | `backend/app/packs/client_work/following_up.py:28-38` | S23-07 adds one allowed setting |
| The money of this month by way exists as an API, without a screen | `backend/app/api/ledger.py:100-117` (`/money-in-ways`) | S23-07 shows it on Money |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S23-01 | Plan | Board checked against `sprint-22` | Changes written on the board | 0.5 |
| S23-02 | Backend | **The use of a company and of a login:** `services/use.py` and two routes | Every number equal to the rows (tests with made rows); staff and other owners get 404 | 6 |
| S23-03 | Frontend | **The Use page** and the month on the Wallet page | Calm page, one large number; works on a phone; Vitest | 6 |
| S23-04 | Full stack | **A budget for each company** | Tests below: waits at 100 %, free work goes on, wakes on raise and on the 1st, one notice at 80 % | 7 |
| S23-05 | Full stack | **The control room: use by employee and department** for one company | Admin only; a test finds no text of the business in the answer | 2 |
| S23-06 | Full stack | **What runs by itself** (recipes) on the Rules page | A switched-off trigger starts nothing (test); audit and event; owner only | 7 |
| S23-07 | Full stack | **Two small screens:** follow-up days, money this month by way | Tests; the setting accepts 1 to 60 only | 3 |
| S23-08 | Review | Report, board, demo script, backlog; the checkpoint in the browser; all checks | All green | 2.5 |

## How to build each task

### S23-02 The use of a company and of a login

1. `backend/app/services/use.py` (read-only, `read_only()`): `company_use(company_id, days=30, today=None) -> dict` and `login_use(user_id, today=None) -> dict`.
   Days and months in the company's time zone (`today_in(company)`). From `RunStep` (kind `model`) joined to `Run` (member) and `Member` (department):
   - `today` and `month`: calls, tokens in, tokens out, credits;
   - `forecast`: credits (or calls) of the month so far, divided by the days passed, times the days of the month, calculated by code and rounded;
   - `by_day` (the last `days` days, every day present, also with 0), `by_member` (name, title, department, AI or person), `by_department`, `by_level` (from the
     member's level of `services/model_level.py`; `tier` of the step when there is no level), `by_kind` (task type, with the title from the job).
   - **Credits**: when credits are on, from `CreditEntry` (kinds `booked` and `given_back`, with `company_id`, joined to the task's assignee); when they are off,
     `credits_on: false` and no credits (the page says so). Never a dollar amount in this answer (question 6).
2. Routes: `GET /api/v1/companies/<company_id>/use?days=30` with `@company_access(role="owner")`, and `GET /api/v1/wallet/use` (the login's companies where it is the owner).
   Schemas in `backend/app/api/schemas.py`. The every-route test and an isolation test (another owner and a staff login get 404).
3. Tests `backend/tests/test_use.py`: made runs and steps on two days and for two members, in two companies; the numbers equal; a step of another company never counts;
   with credits on, the credits equal the entries; the forecast for a fixed day.

### S23-03 The Use page and the month on the Wallet page

1. **Read the `dataviz` skill before writing the chart.** Then `frontend/src/views/UseView.vue`, route `/control/use` (name `use`, owner only, in the Control tabs after
   "This company"), `frontend/src/api/use.js`. Groww-like (D107): the large number, the forecast under it in one line, one bar chart of 30 days (plain SVG, no library),
   then the tables. Numbers in the Indian format (`lib/format.js`). On a phone the tables become lists.
2. `WalletView.vue`: one line at the top, "This month, all your companies: N credits (M AI calls)", from `/wallet/use`.
3. Vitest `frontend/tests/views/UseView.test.js`: the large number, the empty state ("No AI work this month yet"), the line "Credits are off" when they are off.

### S23-04 A budget for each company

1. A company setting `budget.monthly_credits` (empty = no budget), changed by `services/budgets.py` `set_budget(company_id, credits, *, actor)` (0 to 1,000,000 or empty;
   audit `budget.changed` with before and after; event; `announce`). `PUT /api/v1/companies/<company_id>/budget` (owner).
2. `budgets.spent_this_month(company_id)`: the credits booked minus given back for the company in this month (company time zone). `budgets.allows(company_id, price)`.
3. In `credits.hold` (`backend/app/services/credits.py:136`), after the price is known and before the wallet is checked: when the budget does not allow the price, the task
   waits like "Waiting for credits", with the reason "The budget of this month is used up. Raise it on the Use page, or the work starts again on the 1st." The budget only
   counts while credits are on; while they are off, the budget box on the Use page says "Budgets count credits. Credits are off, so nothing is stopped."
4. Wake up: after `set_budget` raises it, the waiting tasks of this company with the budget reason start (as `wake_waiting` does after a recharge); the tick does the same on
   the 1st of a month (company time zone), once.
5. 80 %: when a booking passes 80 % of the budget, one event `budget.near` and one notice to the owner (the notice service of sprint 15), once a month; Home shows a line
   "You used 8 of 10 budget credits this month" from the overview while it is above 80 %.
6. Tests `backend/tests/test_budgets.py`: budget 10, price 2: five paid tasks run, the sixth waits with the reason; a free kind of work runs; raising to 20 wakes it; a new
   month wakes it; 80 % gives one notice, not two; another company's spending never counts; no automatic change of any employee's level.

### S23-05 The control room: use by employee and department

`backend/app/services/control_room.py` `company_use(company_id, days=30)`: calls, tokens and cost (dollars are fine here) by employee name and department, from the same
join as S23-02. Route under the admin prefix (`backend/app/api/admin.py`), and a part in the company row of the control room page. The test of sprint 13 that reads every
answer of the control room for words of a business covers the new route.

### S23-06 What runs by itself

1. `backend/app/services/recipes.py`: `list_recipes(company_id)` gives one line for each trigger of the company: `key`, `enabled`, `when` in words (a schedule: the label the
   trigger already has, as on the profile, `services/profile.py:83-96`; an event: the words from a new file `backend/talk_data/event_words.json`, for example
   `"inv.reorder_level": "a material reaches its reorder level"`), `who` (the member's name), and for a trigger that starts a playbook the steps of the playbook as names
   in order ("Isha, then Neha, then Rohan, then Aditi asks you"). `switch(company_id, key, enabled, *, actor)`: sets `Trigger.enabled`, audit `trigger.switched`,
   `emit_event`, `announce`, one transaction. A trigger that a post needs (the posts refresh them) keeps its switch: check `posts.refresh_playbooks` and `triggers.install_triggers`
   so that a refresh never turns an owner's "off" back on (keep the owner's choice in `Trigger.target["off_by_owner"]` or an own column; a migration if a column).
2. Routes `GET /api/v1/companies/<company_id>/recipes` and `PUT .../recipes/<key>` (owner). Part "What runs by itself" at the top of `RulesView.vue`, one line and one switch for
   each; the sentence "Switched off, it does not start by itself. You can still ask for it." under the list.
3. Tests `backend/tests/test_recipes.py`: the list has the schedule of the stock report and the restock chain of the candle sample in words; switched off, `emit_due_schedules`
   and `dispatch_events` start nothing for it; switched on again, it starts at its next time; a refresh of the posts keeps it off; staff 404.

### S23-07 Two small screens

1. **Follow-up days:** `services/playbooks.py` `set_setting(company_id, playbook_key, name, value, *, actor)` that accepts only the names of an allowed list (now
   `quote.follow_up_after_days`, 1 to 60), audit with before and after. `PUT /api/v1/companies/<company_id>/settings/follow-up-days` (owner). A number field on This company
   in the quotes part, only for companies with the client work pack. Tests: 0 and 61 are refused; `following_up.days_of` gives the new number.
2. **Money this month by way:** `MoneyView.vue`, under "Who owes you": a short part with the totals by way from `/money-in-ways` (cash, bank, UPI, card, other, and "not
   said" for older entries). Vitest.

## Order of building

S23-01, S23-02, S23-03, S23-04, S23-05, S23-06, S23-07, S23-08.

## Cut first

Only with Mohit's yes: S23-05, then S23-07, then the 80 % notice (the Home line stays).

## Not in it

Dollars for owners (question 6). An automatic switch to a cheaper model (question 7). A builder for new chains (question 8). Budgets for each employee.
