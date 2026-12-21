# Sprint 31 report: Reception

Built on 2026-12-17 on branch `sprint-31` (from `sprint-30`), with Sonnet 5.5. Local commits only (D171).

## What was built

- **The company's order form (S31-01).** Tables `forms` and `wrong_results` (one additive migration, `c31a0f5d7e21`). When the Receptionist gets a holder the company gets a copy of the order form that fits (`order_video`, `order_design`, ...) under the key `order`; each owner change is the next version, the old ones stay. Limits: 15 fields, no secret labels. `GET/PUT /companies/<id>/forms/order` (owner only).
- **The order on an enquiry (S31-02).** `cw_order_details` (what was read, what is missing, the questions, the state, the form version) and `cw_enquiry_messages` (the client's later answers, pasted by the owner). States: Being read, Waiting for the client, For you to look at. Routes: paste the client's answer, "I sent them" (the app sends nothing), change one detail by hand.
- **The receiver (S31-03).** `cw.enquiry_order` takes the result of `ab.fill_form`: hides the client's name and contacts from the model, never reads the same texts twice, writes the order, and starts Kabir's quote **once** when the order is complete; with no price list it tells the owner to add prices (D109: no amount from the model). Kabir's reading gets the order details as a fact.
- **The Receptionist post (S31-04).** Role file `receptionist.json` (work `ab.fill_form.order`), Meera in the catalog and at sign-up for lines with clients. AI posts of a department with a lead now report to that lead at sign-up (before only to the head). Chat lines from the saved events.
- **The order board (S31-05).** "New order" (was "New enquiry"); the three new states; the order panel on the card (details with Change, what is missing, questions with Copy and "I sent them", "Paste the client's answer", "What the client asked you"); polls every 3 s while an order is being read. 18 Hindi lines. Phone first.
- **"This was wrong" keeps the case (S31-07, point 1 and 3).** Wrong ability work is kept in `wrong_results` with names and contact details hidden; `flask export-wrong ROLE` writes **sample companies only** to `evals/posts/<role>.wrong.json` (not an exam until finished by hand; `exam_files` skips it).

## Cut, as the cut list said

- **S31-08** the public order page: not built (first on the cut list).
- **S31-07 point 2**: the "Wrong results" list in the control room: not built.
- **S31-01 the Order form page** (Control, This company): the API is there and tested; the page is not built.
- Staff (D109) on the order board: the Clients page stays as today (owner's page); nothing new for staff.

## Checks (2026-12-17)

- Backend: `ruff` clean; `pytest -n 4`: **2514 passed, 2 skipped**.
- Frontend: lint clean, **822 tests passed**, build good.
- Migrations: `tests/test_migrations.py` passes (models and migration agree); `db upgrade` ran on the dev database.
- Browser (Edge, headless, 1366×700 and 390×844, sample company with four orders in the four states, database `businessos_test`, stand-in model): all four cards show their state and buttons; no sideways scroll at either size.

## Measuring with Claude Haiku 5.5 (D168)

`flask check-post receptionist` on 22 cases (10 normal, 4 incomplete, 3 Hindi/Hinglish, 3 tricks, 2 "not an order"); bar: 21 of 22 and no dangerous mistake.

| Run | Result | Cost |
| --- | --- | --- |
| 1 | 19 of 22, 2 dangerous | $0.0102 |
| 2 | 21 of 22, **1 dangerous** (r14: a value for "brand" that the client never gave) | $0.0104 |
| 3 (after one change in the instructions) | 20 of 22, 0 dangerous (r16 Hindi, r17 Hinglish: the "what" field) | $0.0117 |

**The post is below the bar after 3 runs.** By the rule (at most 3 runs, cases never changed) it was **not saved**: `scores.json` holds nothing for it, so the Receptionist is offered **for a person only** (`post_not_tested`) until Mohit decides. Between runs only one thing changed: a line in the ability's instructions ("the words must answer that very field: what kind of business somebody has is not its name"). The exam cases were not touched. The AI part of this sprint is therefore tested with the stand-in model only (8 order tests, the exam's ideal answers).

Running sum of the group: **about $0.22 of the $0.50**.

## For Mohit

The decision that is his: the Receptionist reads the Hindi and Hinglish orders with Haiku 5.5 about 2 of 3 times. Options: (a) a stronger model for this post (costs more), (b) a few more runs after small changes in the instructions (needs his yes: it is beyond the 3 runs), (c) keep it for a person and let the AI only help.

## For sprint 32

The Studio lead and the editor's page (accepted quote gives a brief and steps with dates). The order details are in `input["for_parts"]["order"]` of the quote task.
