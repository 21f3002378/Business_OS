# Sprint 2: Data

**Status:** done and reviewed by Mohit on 2026-12-13; the merge into `main` is next. S1-17: Gemini is chosen (D24), its API still has to be
switched on.
Sprint report: `plan/reports/sprint-02-report.md`. The plan was agreed on 2026-12-13 (D18 to D23).
**Length:** one week, about 22 hours of build time (design-v3 §2: the contacts, ledger and inventory part of
"Data model", plus 8 hours for the Scenario Kit).
**Branch:** `sprint-02`.
**Goal:** contacts, ledger, inventory pack, and Scenario Kit stages 1 to 3 with the candle scenario.
**Checkpoint (design-v3 §14):** simulated sales run, and stock and cash reconcile.

Before starting, read `plan/README.md`, `plan/conventions.md`, design-v3 sections 4, 9 and 12, and
`plan/research/sprint-briefs/sprint-02.md` (input, not requirements: D16).

## What Mohit will see at the end

One command creates a sample candle company with 180 days of made-up history, ending today:

```
flask --app wsgi load-scenario owner@example.com
```

- The command ends with a reconciliation table: every check says OK, or it names the record that is wrong and the
  command fails.
- The **Overview** shows real key numbers: cash (and how much of it is held for customers), days of stock left,
  orders this week, open purchase orders.
- **Money** shows cash, held for customers, owed to you, promised to suppliers, and the entries behind them.
- **Stock** shows every product and material, how much is left, how many days it lasts, and the movements behind it.

## Decisions (agreed)

Agreed on 2026-12-13 and recorded in `decisions.md`: question 1 is D18 and D19, question 2 is D20, question 3 is D21,
and the smaller choices are D22 and D23.

### Question 1. A ledger category for money held for customers (advances)

**Recommendation: yes, add it now.** Full payment before work is how O3, the one running business interviewed,
sells today, and customer advances appear in 12 of the 30 industries in the second research report. Adding it after
sprint 4 would mean changing every finance test.

How it works:

- Money received before the work is done is a normal money-in entry with the category `customer_advance`. It counts
  as cash, because it is in the bank.
- When the order is delivered, an `advance_earned` entry moves it from "held" to "yours". No cash moves.
- **Held for customers** = advances received − advances refunded − advances earned. It is always calculated, never
  stored.

| Step | Cash | Held for customers | Customer owes |
| --- | --- | --- | --- |
| Customer orders for ₹5,000 and pays ₹2,000 in advance | ₹2,000 | ₹2,000 | ₹0 |
| The order is delivered | ₹2,000 | ₹0 | ₹3,000 |
| The customer pays the rest | ₹5,000 | ₹0 | ₹0 |

**This needs one more entry kind, `receivable`** (money a customer owes), which design-v3 §9 does not list: it has
only income, expense and commitment. Without it, part payments and khata balances cannot be calculated from the
ledger, and a service firm with no inventory pack could not track unpaid invoices at all.

**Not included:** the rule that protects this money (proposed rule 27). It stays a sprint 4 proposal.

### Question 2. Lot and expiry fields for stock

**Recommendation: no lot or expiry columns this sprint.** Candles don't need them. Two empty columns would also
mislead: stock per lot is only right if every sale and every batch records which lot it used, and that picking logic
is the real work.

- This sprint builds **template-defined extra fields** anyway, for contacts. The same feature lets a food or
  pharmacy template ask for `lot_code` and `expires_on` on each stock receipt, so no facts are lost.
- **Cost of waiting:** low. Later it is one new table and one optional link on stock movements. Existing movements
  stay correct.
- **When to build it:** with the first template that needs expiry (scenario test 27, pharmacy; sprint 7 at the
  earliest).

### Question 3. Scenario Kit stage 2 without a model key

**Recommendation: yes, a reviewed candle fixture for now.**

- The fixture is a JSON file checked by the **same strict schema and sanity checks** a model's answer will have to
  pass later. When the gateway exists, the model becomes a second author of the same format, and nothing else
  changes.
- The other choice, adding a key now, would pull the model gateway from sprint 3 into this sprint.
- **The price:** until the generator exists there is one scenario, written by the agent and reviewed by Mohit. The
  generator is needed before sprint 7's 20-case benchmark; the agent will propose it for sprint 3 or later.

### Smaller choices

| Choice | Reason |
| --- | --- |
| The pack lives in `backend/app/packs/inventory/` with its own `inv_` tables, but shares **one migration history** with the core. design-v3 §3 wants a separate migration branch per pack | Branches change every `db upgrade` command (README, CI, deploy) for no gain with one pack. Revisit when a second pack appears |
| The new API is **read-only**; all changes go through services | No screen writes these records yet. Write routes arrive with the screen that needs them, and sprint 3's tools call services, not routes |
| The scenario loads from the **command line**, not from `POST /dev/scenarios/load` | The `/dev` endpoints belong with the demo clock (sprint 7) |
| Events created by simulated history are marked as already handled | Otherwise sprint 3's dispatcher would react to 180 days of old news at once |

## Order of work

Each step ends green, then is committed and pushed, and CI is checked before the next step starts.

1. Decisions and status: S2-01.
2. Core records: S2-02 to S2-04.
3. Inventory pack: S2-05 to S2-08.
4. Scenario Kit: S2-09 to S2-12.
5. API: S2-13, S2-14.
6. Frontend: S2-15 to S2-18.
7. Delivery and checkpoint: S2-19 to S2-21.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible;
`ruff check`, `ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board
status changes in the same commit.

**If time runs short, cut in this order:** the movement history drawer (part of S2-17), then the held-payout and
paused-supplier incidents (part of S2-11). Reconciliation, money held for customers and company isolation are never
cut.

## Board

Work top to bottom. Mark Status as To do, In progress, Done or Blocked, in the same commit as the work.

| ID | Area | Task | Acceptance check | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| S2-01 | Plan | Record the agreed decisions in `decisions.md`; update the status in `plan/README.md` | Decisions numbered from D18; no open question left on this board | Agent, after Mohit agrees | Done (D18 to D23) |
| S2-02 | Backend | **Contacts** (core): kind (customer, supplier, client, partner), name, email, phone, notes, status (active, paused, archived). **Template-defined extra fields:** a template lists fields per record type (text, whole number, money, date, yes/no); they are copied into the company at creation and checked by the service. `product_maker` becomes version 2 with: regular customer, credit limit, approved backup supplier | A wrong type or an unknown extra field is refused in plain words; a company created from version 1 still works; a contact can be archived but not deleted (tests) | Agent | Done (`test_contacts.py`) |
| S2-03 | Backend | **Ledger** (core), append-only. Kinds: income, expense, commitment, receivable, advance_earned. Amounts are positive whole paise. A payment points at the commitment or receivable it settles. Calculated, never stored: cash, held for customers, owed by each customer, promised to suppliers | The worked example under Question 1 gives exactly those numbers; paying more than is owed is refused; a refunded advance leaves cash and held at 0; money in another currency is refused (tests) | Agent | Done (`test_ledger.py`) |
| S2-04 | Backend | Services can be combined in one transaction: the outermost one commits. Sample companies always get `data_origin = generated` | If the last step of a delivery fails, no movement, entry, audit row or event remains (test) | Agent | Done (`test_transaction.py`) |
| S2-05 | Backend | **Inventory pack skeleton:** `app/packs/inventory/` with models, services and API; a small registry so a pack can add tables, routes, events and key numbers. One migration each for the core and pack tables, reviewed by hand | A test fails if any core module imports a pack; inventory routes answer 404 for a company without the pack; migrations go down and up cleanly | Agent | Done (`test_packs.py`; the migrations share one history, D22) |
| S2-06 | Backend | **Items, recipes, stock movements:** exact decimal quantities with a unit; kg and g, and l and ml, convert exactly. Stock = sum of movements. Making a product uses its materials and adds the product in one step. Stock can never go below zero, even with two sales at once. Supplier prices are a history: a new price adds a row | 1,000 movements of 0.1 g make exactly 0.1 kg; making 10 candles uses exactly 10 recipes; two simultaneous sales of the last item: one succeeds, one is refused; an old price is still readable after a new one (tests) | Agent | Done (`test_inventory_stock.py`) |
| S2-07 | Backend | **Purchase orders:** place (creates a commitment, no cash moves), receive in full or in part (adds stock), pay in full or in part, cancel if nothing was received | After placing: cash unchanged, commitment = total. Ordered 100, received 60: stock +60, order still open for 40. Paid in full: commitment 0, cash down by the total (tests) | Agent | Done (`test_inventory_purchasing.py`) |
| S2-08 | Backend | **Sales orders:** create with channel and, if different, who pays (a marketplace); take an advance; deliver (stock out, receivable for the total, advance earned); take part payments; record a marketplace payout with its fee as a separate entry; cancel with refund | Half paid, then delivered: the customer owes exactly half. Payout of ₹1,000 with a ₹150 fee: cash +₹850, fee visible, marketplace owes 0 (tests) | Agent | Done (`test_inventory_sales.py`) |
| S2-09 | Scenario Kit | **Stage 1:** archetype format and the candle archetype, a JSON file in `backend/scenarios_data/`. Every number carries its source: a card (H1, H2, H5, H6, H8, O3) or "assumption" | The file passes its schema; a test fails if a number has no source; no industry data in Python code | Agent; Mohit reviews | Done (Mohit to review the numbers) |
| S2-10 | Scenario Kit | **Stage 2:** scenario format and the reviewed candle fixture: profile, the owner's description in their own words, products, recipes, suppliers, customers, staff, incidents, and the expectations checklist (kept apart from the description, so the Company Builder is never tested on its own answer) | Schema and sanity checks refuse: a recipe using an unknown material, a product sold below its material cost, an email outside `example.com`, a value outside the archetype's range (tests) | Agent; Mohit reviews | Done (Mohit to review the candle fixture) |
| S2-11 | Scenario Kit | **Stage 3:** day-by-day simulator that only calls services: orders by season and weekday, production, restocking, receipts, payments, monthly costs. Same seed, same result. Incidents: price jump, paused supplier, held payout, half payment, advance, low stock, seasonal peak | Same seed gives identical totals; a 365-day run has a peak month 3 to 5 times the summer average (H1); each incident can be found in the records; loading into a real company is refused (tests) | Agent | Done |
| S2-12 | Scenario Kit | **Reconciliation** and the two commands `load-scenario EMAIL [--days] [--seed] [--until]` and `reconcile COMPANY_ID`. Checks: the simulator's own separate count of cash and stock against the services; every delivered order against its movements and receivable; every purchase order against its receipts, commitment and payments; materials used against products made; no item ever below zero | All checks pass for 30, 180 and 365 days and for three seeds; **changing one movement or one entry directly in the database makes it fail and names the record** (tests) | Agent | Done |
| S2-13 | Backend | **Read API:** `/contacts`, `/ledger`, `/ledger/summary`, `/inventory/items`, `/inventory/items/<id>/movements`, `/inventory/purchase-orders`, `/inventory/sales-orders`; lists use cursor pagination | Each route has an isolation test (another company gets 404); paging through all entries gives each one exactly once (tests) | Agent | Done |
| S2-14 | Backend | **`GET /overview`:** the key numbers the company's template asks for, each calculated by the core or by a pack | Every key number named in every template has a calculation (test); an empty company shows zeros or "no data yet", never an error | Agent | Done |
| S2-15 | Frontend | API modules and stores for overview, ledger and inventory; one helper for money (₹1,23,456.50), quantities and dates. Fix the deprecated `baseUrl` in `jsconfig.json` | Indian digit grouping and paise are tested; VS Code's warning is gone; `@/` imports still work | Agent | Done |
| S2-16 | Frontend | **Overview:** the Key numbers panel shows real numbers; the other three panels stay as they are | Numbers match the API; loading, error with retry, and "no data yet" states work (tests) | Agent | Done |
| S2-17 | Frontend | **Money** and **Stock** pages, read-only. Money: four totals, who owes you, the entries. Stock: items, quantity, days left, a "reorder" mark, and a drawer with the movements. Stock appears only when the company has the inventory pack | Both work on a laptop and a phone; a service company shows no Stock link (tests) | Agent | Done |
| S2-18 | Tests | Cross-cutting tests that belong to no single task: the new tables carry the company scope; no service deletes a business record; weights in g and kg reconcile over a full simulated run | All green locally and in CI | Agent | Done |
| S2-19 | Infra | The CI image job also loads the candle scenario and runs `reconcile` inside the production image | CI fails if the scenario files are missing from the image or a check fails | Agent | Done |
| S2-20 | Infra | Root `README.md`: the new commands, for Command Prompt and PowerShell; troubleshooting if anything new comes up | Every new step run on Mohit's machine | Agent | Done |
| S2-21 | Review | Run the database, backend, frontend, worker and beat on Mohit's machine and check the checkpoint in a real browser; write `plan/reports/sprint-02-report.md` | Screens match the `reconcile` output; CI green on the last commit | Agent, then Mohit | Done (Mohit to review) |
| S1-17 | Decision | Carried over: D3, the AI provider and its key in `.env`. **Not needed in this sprint; sprint 3 cannot finish without it** | Key in `.env` before sprint 3 starts | Mohit | In progress: Gemini chosen, key in `.env` (D24). Google refuses the key (403) until the Gemini API is enabled in the key's Google project |

## Data model

Every table has the common columns (`id`, `company_id`, `created_at`, `updated_at`, `data_origin`, `attributes`).
Tables listed by date also have `seq`, the order in which rows were written.

| Table | Key columns | Different from design-v3 §9 |
| --- | --- | --- |
| `contacts` | kind, name, email, phone, notes, status | `status` is new: records are archived, never deleted, and a supplier can be paused |
| `ledger_entries` | seq, entry_date, kind, amount_minor, currency, category, description, contact_id, source_type, source_id, settles_id, status | Two new kinds (Question 1); `settles_id` links a payment to what it pays; `seq` keeps the order entries were written in; `description` is the line an owner reads |
| `inv_items` | kind, name, unit, reorder_days, sale_price_minor, status | `status` is new |
| `inv_recipe_lines` | product_id, material_id, quantity | |
| `inv_stock_movements` | seq, item_id, moved_on, quantity (+ or −), reason, note, source_type, source_id | `moved_on` is new: the business date differs from the date the row was written; `note` says why stock was corrected |
| `inv_supplier_prices` | supplier_id, item_id, price_minor, lead_days, min_quantity, valid_from | `valid_from` makes it a history |
| `inv_purchase_orders`, `inv_purchase_order_lines` | supplier_id, status, ordered_on, expected_at, total_minor; item_id, quantity, price_minor | `ordered_on` is new |
| `inv_sales_orders`, `inv_sales_order_lines` | customer_id, payer_id, channel, status, ordered_on, total_minor; item_id, quantity, price_minor | `payer_id` is new: a marketplace pays, not the buyer |

## Risks watched

- **A reconciliation that cannot fail.** Stock is calculated from movements, so comparing it with itself proves
  nothing. S2-12 therefore compares with the simulator's own separate count and between record types, and has tests
  that break a record on purpose.
- **Rounding.** Quantities are exact decimals; money is rounded once per order line, to whole paise.
- **Thin evidence for an Indian candle business.** H1, H2 and H5 are US businesses and O3 is one very small shop.
  Numbers without a source are marked as assumptions in the archetype, and none becomes a default or a rule (D16).
- **Slow simulation.** Every step uses the real services and commits. If 180 days take more than about a minute,
  speed up the services, not the simulator.

## Out of scope for this sprint

The AI parts and the dispatcher (sprint 3); reorder-point and buildable-quantity reports (sprint 3); approval rules,
limits and protecting held money (sprint 4); forms to enter records by hand; a Contacts page; production batches as
records; lots and expiry (Question 2); imports from Tally, marketplaces or bank statements.
