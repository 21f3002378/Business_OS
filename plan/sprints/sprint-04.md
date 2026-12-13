# Sprint 4: Coordination and control

**Status:** done, waiting for Mohit's review ([report](../reports/sprint-04-report.md)). Mohit agreed to the plan on 2026-12-13 and added one rule: the owner talks to the CEO or
another top post, not to the employees below (Question 7). Decisions D35 to D43.
**Length:** one week. The tasks below add up to about 41 hours; sprint 3 was planned at about 30. So this sprint is
about 11 hours too full, and "What to cut first" says what goes.
**Branch:** `sprint-04`, from `main` after `sprint-03` was merged.
**Goal:** delegation and resume; approvals and policies; Procurement and Finance; the Restock playbook; the CEO's
summary.
**Checkpoint (design-v3 §14):** the hero flow works through the API. Low stock leads to Inventory, then Procurement,
then Finance, then one recommendation from the CEO, and the owner approves it. Also proven: a rejected or changed
request does nothing, and approving twice acts only once.
**If the checkpoint fails:** Simplified items 7 to 10 are dropped (trust levels, the CEO suggesting missing roles, the
documents module, another model adapter).

Before starting, read `plan/README.md`, `plan/conventions.md`, design-v3 sections 5, 6, 8, 9, 10 (J3) and 12, and
`plan/research/sprint-briefs/sprint-04.md` (input, not requirements: D16).

## What Mohit will see at the end

1. A material drops to its reorder level, or Mohit presses **Prepare a restock** on Aditi's profile (the CEO).
2. **Team today** shows the work moving: Isha checks the stock, Neha (Procurement) chooses suppliers, Rohan (Finance)
   checks the money, Aditi writes one recommendation.
3. **Needs you** shows one card: what to buy, from whom, for how much, when it arrives, and the cash left.
4. Mohit presses **Approve**, **Change** or **Reject**. Only Approve makes the orders.

**Nothing leaves the app.** An approved order is a record in BusinessOS: what is on order, and the money promised. The
owner still sends it to the supplier, and the card says so.

## Decisions (agreed)

Agreed on 2026-12-13, each as recommended. Question 7 is Mohit's own.

### Question 1. The five proposals from the research

| # | Proposal | Recommendation | What we build now |
| --- | --- | --- | --- |
| 1 | "Act and report": the employee acts, then tells the owner | **Yes, but switched off** | The rules know four answers: allow, act and report, ask, refuse. Every rule starts as "ask". The owner can choose "act and report" later |
| 2 | Limits on quantity, not only money | **Yes** | A rule can hold a money limit and a limit per item, for example 1,000 boxes. Above a limit the app always asks, and the card says which limit was passed |
| 3 | Separation of duties | **The main part now** | The one who asks can never approve: only a logged-in owner can, never an AI employee and never staff. The stock-count part waits until the app has stock counts |
| 4 | Customers' money left out of "cash left" | **Yes, always** | Cash left = cash − money held for customers − money already promised to suppliers − this purchase. The card shows each part |
| 5 | When a rule changes, look again at open work | **Yes, for waiting requests** | Waiting requests are checked again when a rule changes and at the moment of approving. Orders already made are never touched |

### Question 2. A task nobody wants any more

**Recommendation: both ways, each where it is safe.**

- **Dismiss button**, owner only, on tasks that need help. Dismissing one part of a restock closes the whole restock.
- **Automatic:** when a newer task of the same kind, by the same employee, succeeds, older ones that need help close
  with "Replaced by a newer one".
- **Never automatic for a request that waits for approval.** There can be only one open restock at a time, so a second
  card for the same thing cannot appear. A request nobody answers closes after 7 days and does nothing.

### Question 3. Which approval screens now, and which in sprint 5?

**Recommendation:** enough to decide in the browser now. The checkpoint only needs the API, but you cannot judge a card
you cannot see.

| Now | Sprint 5 or later |
| --- | --- |
| The card in "Needs you" and in the task: lines, suppliers, amounts, arrival, cash left, warnings | A screen to change the rules |
| Approve, Change (one sentence) and Reject (with a reason) | The CEO's morning brief |
| "Why?": what each colleague found, as a simple list | A list of past decisions |
| Dismiss on tasks that need help | Arrows between employees (sprint 6, Company View) |

### Question 4. How much should a restock buy?

The app needs a rule, because code calculates the amount. **Recommendation: enough for 30 days from today**, counting
what is left and what is already on order, and at least the supplier's minimum. It is an assumption: the simulated
candle shop buys this way, but no owner has confirmed it. It is a setting in the template, and you can change it.

**Which supplier:** the cheapest one that delivers before the stock runs out. If nobody can, the fastest.

### Question 5. What happens after "Change"?

**Recommendation:** the old card closes and does nothing. Neha reads your sentence ("only half the wax"), code
calculates again, Rohan checks the money again, and Aditi sends a **new** card with the new exact amounts. You approve
that one. The AI can misread a sentence, so it never goes straight to an order. At most three rounds.

**This is also the first thing I would cut,** so it is built last. Until then "Change" closes the card with your note and
does nothing more.

### Question 6. Is the limit of 100 model calls a day enough?

**Recommendation: yes, leave it.** I plan to bring a hero flow down from about 10 calls to 5, because code looks up the
facts first and the last three employees then need one question each.

| Work | Calls when all is right | At most |
| --- | --- | --- |
| Isha, stock report (as in sprint 3) | 2 | 3 |
| Neha, Rohan and Aditi, one each | 3 | 6 |
| **One hero flow** | **5** | **9** |
| One "Change" round | 4 | 7 |

A busy model adds calls, because the next one is asked. Planned real calls this sprint: 5 hero flows by command (25),
two Change rounds (8), one run in the browser with a Change (9), one with a worker killed (about 8), and about 20 while
building. That is **about 70, spread over more than one day**. Sprint 3 already used 40 of today's 100. Our day starts
again at 5:30 in the morning in India.

Cost stays ₹0: billing stays off and is not needed in this sprint. At paid prices one flow would cost less than $0.01
(an estimate, to be measured in S4-19).

### Question 7, added by Mohit. Who does the owner talk to?

**The CEO, or another top post. Never the employees below.**

| Situation | What happens |
| --- | --- |
| The owner wants something done ("Check stock now", "Prepare a restock") | The owner asks Aditi; she passes it to the right employee. The button moves from Isha's profile to hers |
| An employee needs help | The owner hears it from Aditi: "Isha could not finish the stock report", with the reason |
| A request for approval, or a change to one | Always from and to Aditi |
| The owner wants to look | Every profile and every task can still be opened, to read |

"Top post" is the head of the company plus whoever the template marks as a contact for the owner. The candle template
marks nobody else for now; a finance head could be added with one line.

## What to cut first

In this order. The first three save about 4.5 hours, all five about 7. That does not make up the whole 11 hours, so if
all five are cut and time is still short, the sprint runs a few hours over.

| Order | Cut | Saves | What remains |
| --- | --- | --- | --- |
| 1 | The AI part of "Change" (S4-15) | 2 h | "Change" closes the card with your note and does nothing. You start a new restock by hand |
| 2 | Own result screens for Neha and Rohan (part of S4-18) | 1.5 h | Their main sentence, without tables |
| 3 | Changing rules through the API (part of S4-08) | 1 h | Rules come from the template and can be read |
| 4 | "Replaced by a newer one" (part of S4-04) | 1 h | The Dismiss button |
| 5 | "Act and report" (part of S4-05) | 1.5 h | Allow, ask and refuse |

**Never cut:** the hero flow, one card with exact amounts, Approve acting only once, Reject doing nothing, the
customers' money rule, and the audit log.

**The order of work protects the checkpoint:** the hero flow runs through the API with a stand-in model before any
screen is built.

## Smaller choices

| Choice | Reason |
| --- | --- |
| **An approval acts at once, in the same database transaction as the decision.** design-v3 §6 lets the dispatcher do it later | Either the decision and the orders are both saved, or neither is. No state "approved but not done" can exist. No AI model is involved |
| **An approval is never edited.** A change makes a new one | What the owner saw is what happens |
| **Before acting, code checks again:** price, supplier, rules and cash. If something changed, nothing is ordered and the owner is told what changed | A card can wait for days |
| **The next colleague starts as soon as the one before is done**, not at the next one-minute check. That check stays as the safety net | Otherwise four hand-overs could add up to four minutes |
| **The CEO's task is the parent; the colleagues' tasks are its parts.** The playbook (a JSON file in the template) says who does what, and in which order | One way of delegating, for playbooks now and for free delegation later |
| **An employee choosing by itself to ask a colleague waits** for sprint 6 | The hero flow does not need it, and a small model may do it at the wrong moment |
| **Code chooses quantities, suppliers and amounts; the AI explains them** (as D31), and every number is checked | A wrong amount on an approval is the worst mistake this app can make |
| **Suppliers are "Supplier A" and "Supplier B" for the AI.** Code puts the real names back | D27: no contact names go to Google |
| **Amounts are for the owner only:** staff see that Rohan finished, not the cash (D29) | Task results now contain money |
| **The Monday stock report stays a report.** A restock starts when a material drops to its reorder level (at most once a day), or by hand | Fewer model calls. The report is also the reminder after a rejected restock |
| **Existing companies do not change:** `product_maker` becomes version 4, and a new sample gets the new employees | design-v3 §3 |

## Order of work

Each part ends green, then is committed and pushed, and CI is checked before the next part starts.

1. Decisions: S4-01.
2. Engine: S4-02 to S4-04.
3. Control: S4-05 to S4-09.
4. Employees and hero flow through the API: S4-10 to S4-14, S4-23, S4-16. **The checkpoint can be judged here.**
5. Screens: S4-17, S4-18.
6. The AI part of "Change", if time is left: S4-15.
7. Real model, delivery and report: S4-19 to S4-22.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible;
`ruff check`, `ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board
status changes in the same commit.

## Board

Work in the order above. Mark Status as To do, In progress, Done or Blocked, in the same commit as the work. Hours are
estimates and include tests.

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S4-01 | Plan | Record the agreed answers in `decisions.md` | Decisions numbered from D35; no open question left on this board | 0.5 | Done (D35 to D43) |
| S4-02 | Backend | **Tables:** `task_dependencies`, `playbooks`, `playbook_runs`, `approvals`, `policies`; triggers can start a playbook | Migration goes down and up cleanly; the rules tests (company scope, no deletes) cover the new tables | 1.5 | Done |
| S4-03 | Backend | **Delegation and resume:** a task hands parts to colleagues in a given order, saves a checkpoint, frees the worker, and continues in a new run with their results | Two parts finishing at the same moment wake the parent once; after emptying Redis or losing a worker the parent still continues; a circle of tasks, or one nested too deep, is refused (tests) | 3 | Done |
| S4-04 | Backend | **Dismiss and replace** (Question 2) | Dismissing a part closes the whole restock and its open parts; a newer success closes older tasks that need help, never a waiting approval; a worker that finishes a dismissed task changes nothing (tests) | 1.5 | Done |
| S4-05 | Backend | **Tools that change something, and rules:** such a tool only describes its exact action (arguments, amount, quantities). The rules answer allow, act and report, ask or refuse | With no rule the answer is "ask"; "refuse" always wins; a purchase above the money limit or the item limit is asked for, with the reason; an employee without the tool is refused (tests, with research test 3) | 2.5 | Done |
| S4-06 | Backend | **Approvals:** created by a running task, which then waits without a worker; approve, reject, change; closes after 7 days | **Reject, change and expiry write no order and no ledger entry. Approving twice, also at the same moment from two connections, makes one set of orders.** If making one order fails, none exist and the request still waits (tests) | 3 | Done |
| S4-07 | Backend | **Check again** before acting and when a rule changes | A new price, a paused supplier, less cash or a stricter rule stops the action with a plain reason; a request that a new rule forbids is closed; orders already made do not change (tests) | 1.5 | Done |
| S4-08 | Backend | **API:** `GET /approvals`, `POST /approvals/<id>/decide`, `GET` and `PUT /policies`, `POST /tasks/<id>/dismiss` | Isolation test per route; staff get 403; rejecting after approving gives 409; the audit log names who decided and what was done (tests) | 1.5 | Done |
| S4-09 | Backend | **Amounts for the owner only** in task results, headlines and steps | Staff see the state of Rohan's and Aditi's tasks, but no amount anywhere in the answer (tests) | 0.5 | Done |
| S4-10 | Backend | **One-question work:** the runtime runs the employee's tools first, then asks the model once. The number check of sprint 3 moves to the core and learns money and dates | Facts still pass the permission gate and are recorded; a wrong rupee amount, an invented supplier and a swapped date are each caught; the stock report's tests pass unchanged | 2.5 | Done |
| S4-11 | Backend | **Procurement Manager (Neha):** what to buy, from whom, at what price, arriving when (Question 4); a price jump is shown | The plan equals a separate calculation in the tests, for three histories; with no supplier fast enough the fastest is chosen and the card says so; what is already on order is not bought twice; supplier names never reach the model (tests) | 3 | Done |
| S4-12 | Backend | **Finance Manager (Rohan):** cash left after the purchase, without customers' money and earlier promises, next to a usual month's costs | Research test 31: customers' money is never shown as available. Research test 4: with payouts held back, the warning says how much is missing. It works in a company without the inventory pack (tests) | 1.5 | Done |
| S4-13 | Backend | **Restock playbook:** JSON in the template, copied into the company; started by low stock or by the owner | An unknown role, kind of work or a circle is refused at load; 50 sales in a day start one restock; none starts while one is open (tests) | 2 | Done |
| S4-14 | Backend | **CEO (Aditi):** one recommendation from the colleagues' results, and one request for the owner | One request, however many suppliers; its action is exactly Neha's plan, also when the model writes something else; with nothing to buy there is no request and no model call (tests) | 2 | Done |
| S4-23 | Backend, frontend | **The owner talks to the top** (Question 7) | Asking an employee below for work is refused and names the CEO; asking the CEO gives the work to the right employee; every task that needs the owner names the CEO as the one who tells it; a contact marked in the template may be asked too (tests) | 1.5 | Done |
| S4-15 | Backend | **"Change"** (Question 5): the owner's sentence becomes new quantities, then a new request | "Only half the wax" gives half; an unclear sentence, an unknown item or more than the plan asks the owner again instead of guessing; a sentence with instructions for the AI cannot skip the approval (tests) | 2 | Done |
| S4-16 | Backend | **Hero flow test through the API**, with the stand-in model: a sale makes a material low, and everything follows | The checkpoint: one request; approved: orders, promised money, audit; rejected and changed: nothing; approved twice: once. Each colleague ran once | 1.5 | Done |
| S4-17 | Frontend | **Approval card** in "Needs you" and in the task, with Approve, Change, Reject and "Why?" | Works on a laptop and a phone; a double click sends one decision; "already decided" and "the price changed" read well; the card says the owner still sends the order (tests) | 3 | Done |
| S4-18 | Frontend | **Results and parts:** Neha's plan, Rohan's check, who is working on which part; Dismiss; "Prepare a restock" | Each state reads well: working, waiting for a colleague, waiting for you, approved, rejected, dismissed (tests) | 2.5 | Done |
| S4-19 | Backend | **Check of the real model**, apart from the tests: `check-restock --runs 5` compares plan, amounts and sentences with a new calculation, and prints calls, time and cost | 5 of 5 right on the candle sample. It never approves anything. CI never runs it | 1 | Done |
| S4-20 | Infra | CI's image job runs the hero flow through the real worker with the stand-in model, and approves twice; README updated | CI fails if a second approval makes a second order; no Gemini key exists in CI | 1 | Done |
| S4-21 | Review | Run everything on Mohit's machine with the real model, in the browser: approve one, change one, reject one; kill the worker during a flow; empty our Redis queues | The card equals the calculation; the killed flow ends with one request; nothing is lost or done twice | 1.5 | Done |
| S4-22 | Review | `plan/reports/sprint-04-report.md`: done, not done, measured cost and reliability, sprint 5 preview and prompt | CI green on the last commit | 0.5 | Done |

## The correct answer today

Calculated on 2026-12-13 from the records of "Kumudini Candle Studio (sample)" (180 days, seed 1), without any AI, with
the rules of Question 4. S4-21 uses a fresh sample, so its numbers will differ; they are calculated the same way.

| Supplier | Item | Left | Lasts | Buy | Price | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| Saat Rang Wax Traders, 5 days | Cotton wick | 326 pcs | 7 days | 1,021 pcs | ₹3.00 | ₹3,063.00 |
| | Soy wax | 37.93 kg | 11 days | 65 kg | ₹320.00 | ₹20,800.00 |
| | Candle colour | 366 g | 14 days | 412 g | ₹1.20 | ₹494.40 |
| Kaanch Ghar Jars and Boxes, 7 days | Gift box | 221 pcs | 11 days | 371 pcs | ₹18.00 | ₹6,678.00 |
| | Printed label | 221 pcs | 11 days | 371 pcs | ₹4.00 | ₹1,484.00 |
| | Glass jar | 122 pcs | 12 days | 177 pcs | ₹44.80 | ₹7,929.60 |
| **Total, two orders** | | | | | | **₹40,449.00** |

| Money | |
| --- | --- |
| Cash on hand | ₹4,20,786.65 |
| Held for customers | − ₹20,970.00 |
| Already promised to suppliers | − ₹8,800.00 |
| This purchase | − ₹40,449.00 |
| **Cash left** | **₹3,50,567.65** |

Worth saying on the card: the glass jar's price went up 28% in September, from ₹35.00 to ₹44.80. A usual month's costs
without supplies are about ₹32,400.

## Data model

Every table has the common columns.

| Table | Key columns | Different from design-v3 §9 |
| --- | --- | --- |
| `task_dependencies` | task_id, depends_on_id | |
| `playbooks` | key, version, definition, enabled | |
| `playbook_runs` | playbook_id, because | No `status`: it is read from the CEO's task, so the two cannot disagree |
| `approvals` | task_id, requested_by_id, round, action (tool and exact arguments), summary, amount_minor, status, decided_by, decided_at, reason, expires_at | `round` is new: 1, then 2 after a change. `status` also has "changed", "expired", "withdrawn" and "by_rule" |
| `policies` | applies_to, tool_key, rule, limit_amount_minor, limit_quantities | `limit_quantities` is new (Question 1) |

## Risks watched

- **Too full.** See "What to cut first". If the hero flow does not run through the API when part 4 ends, screens are cut
  before anything in parts 2 to 4.
- **The small model writes four texts in a row, and each may be wrong.** Every number is checked; after one correction
  the app writes a plain text itself. A bad sentence can make a card dull, but cannot change an amount.
- **A correct number with a wrong meaning** ("cash left" for "cash on hand") is the weak spot of the check. Amounts are
  therefore checked together with their name, and the card always shows the calculated table.
- **Two things at once:** two parts finishing, two clicks, a click while the request closes. Tests use real PostgreSQL
  with two connections, not one after the other.
- **Waiting tasks can get stuck,** because nothing runs while they wait. The one-minute check looks for parents whose
  parts are all finished.
- **The small model's daily limit is still not known.** If it is reached, the flow waits and continues the next day; the
  card is late, not lost.

## Out of scope for this sprint

Sending orders, messages or money; approving from a notification; a screen for rules; trust levels; hiring by sentence
and probation (sprint 5); Company View with live arrows (sprint 6); sales discounts, customer credit and refunds;
forecasts from last year's peak (research test 2, the sample has only half a year of history); the LM Studio and Claude
adapters (sprints 5 and 9, D34).

**Proposals, not planned:** the Monday report starting a restock by itself; buying before a festival from last year's
sales; "never hold more than N days of stock" (research test 11).
