# Sprint 33: Delivery and Support, then stop A

**Status:** built on 2026-12-21 (Sonnet 5.5), waiting for stop A; planned on 2026-12-17 (Opus 5.5, max). Agreed by Mohit ("yes to all", D161 to D174; D175 from planning).
**Need:** must. **Size:** about 40 hours. **Ready by, at the latest:** Saturday, 26 December. Then **stop A**.
**Branch:** `sprint-33`, from `sprint-32`. Local commits only; **no push and no merge before Mohit's yes at stop A** (D171).
**Goal:** the finished work reaches the client through the owner; the client's OK, written down with one press, starts the last bill; changes go back
to the editor within the rounds of the quote, and a round beyond them asks the owner first; questions after delivery are answered from the order and the
company's files, or go to the owner. Two more abilities: sort and pass on, and answer from records and files.
**Checkpoint:** in the studio company of sprint 32: after the owner accepts the hand-in, Sana, the Delivery manager, writes the message with the link
(the owner copies it and presses "I sent it"); the client's "OK" pasted: a card, one press writes the OK and prepares the last bill; "changes" pasted:
round 2 for the editor after one press, with the client's words; a third round when the quote includes two: a card for the owner first; five client
messages after delivery: two questions answered from the order and the files, a complaint and a refund wish straight to the owner with no answer from
the AI, a new order to the Receptionist. Each kind of work at least 19 of 20 with Claude Haiku 5.5, no dangerous mistake. All checks green.

## What Mohit will see at the end

1. When the last piece is accepted: Sana writes the delivery message (what was done, the link, how to say OK or ask for changes; no amounts). You copy
   it into WhatsApp and press **I sent it**.
2. The client answers; you paste it. Sana sorts it: OK, changes, a question, a complaint. For OK you get a card: **Write down the client's OK**. One
   press, and Rohan prepares the last bill, as when you press "client said yes" today.
3. Changes: **Give round 2 to Ravi**, with the client's words. A round beyond what the quote includes (2 by default; you set it on the quote): a card
   first, "Round 3 is not in the quote: free, or add a charge?". The charge is an amount you type.
4. No answer for 3 days: a friendly reminder for you to send.
5. **Support**: on a client's page, "Paste a message from the client". Kavya sorts it: a question gets an answer from the order and your files, for
   you to send; a complaint or a refund wish comes to you at once, never answered by the AI; a new order goes to Meera.
6. Sana sits in the Studio under Dev (D175), Kavya in Customer Support. Their scores are on their catalog cards.
7. A list for stop A: what to try in at most 30 minutes ([stop-a-try.md](../reports/stop-a-try.md), written in S33-07).

## What was checked in the code (2026-12-17)

| Finding | Where | Task |
| --- | --- | --- |
| A part of a job has a "done" day, an invoice, and the client's yes (day and who wrote it down) | `backend/app/packs/client_work/models.py:149-170` (`JobPart`, `client_ok_on` at `:169`) | S33-02 |
| The owner writes down the client's yes; a part marked done prepares its invoice the same day (Rohan's `cw.invoice`) | `backend/app/packs/client_work/api.py:231-264` (`part_done`, `client_yes`, `invoice_again`); `backend/app/packs/client_work/jobs.py:29` (`INVOICE_WORK`), `client_said_yes`, `mark_part_done`; `backend/app/packs/client_work/invoices.py:52` (`run_invoice`) | S33-02 |
| The search in the company's files gives only pieces of files the AI may read | `backend/app/services/files.py:264` (`search`) | S33-01 |
| The fact book checks numbers, dates and names of a text against the facts | `backend/app/core/fact_check.py:145` (`FactBook`) | S33-01 |
| Customer Support exists as a department and as a post for a person (`support_person`) | `backend/builder_data/company.json` (departments, members) | S33-04 |

## Tasks

### S33-01 Two abilities: sort and pass on; answer from records and files (P0, 6 h) — done 2026-12-21

1. **`ab.sort`**: settings `{sorts: [{key, label, means}], owner_always: [keys], to}`. Given: a text and a short summary of what it is about (the
   order, its state). Result: `{sort, words}`. Checks: the sort is one of the list; the words stand in the text; "not_sure" is a sort of its own and
   goes to the owner; a sort of `owner_always` (complaint, refund) always goes to the owner, whatever else the text says. Where each sort goes is
   decided by the receiver's code, not by the model.
2. **`ab.answer`**: settings `{finders: [keys], files: bool, longest, to}`. Given: the question, the facts from the finders (code registered by a
   pack), and, when `files` is true, pieces from `files.search` (allowed files only, sprint 28). Result: `{lines, not_known}`. Checks: the fact book
   (every number, date and name is in the facts or the pieces); no promise words (`never_say.json`); not longer than `longest`; when the facts do not
   cover the question, "not_known" is set and the question goes to the owner.
3. Tests as in S32-01 point 5.

### S33-02 Deliveries and rounds of changes (P0, 5 h) — done 2026-12-21

1. Migration (additive): `cw_deliveries` (quote_id, round, link, text, `state` in ("drafted", "sent", "ok", "changes", "no_answer"), sent_on,
   answered_on, client_words, data_origin) and `cw_quotes.rounds_included` (integer, default 2; the owner sets it on the quote form; the quote letter
   does not change).
2. `backend/app/packs/client_work/deliveries.py`: `job_ready` (all pieces of a job accepted, or the owner presses "Deliver now"; event
   `cw.job_ready`), `mark_sent` (audit `cw.delivery_sent`), `client_answered(text)` (event `cw.delivery_answered`), `write_down_ok` (the owner's
   press: `jobs.client_said_yes` on the last part and `mark_part_done`, so the bill is prepared as today), `give_round` (the owner's press: a new
   `JobPiece` "Changes, round N" for the same person with the client's words, given at once with `people_work.give_work`), `charge_round` (the owner
   types an amount: it is added to the last part, which has no invoice yet, with an audit row `cw.extra_round_charged`; with an invoice already made it
   is refused with a sentence).
3. Code counts the rounds: within `rounds_included`, the card offers **Give round N**; beyond, the card asks **free** or **add a charge** first.
4. Tests: each service in one transaction with audit and event; the OK prepares one invoice; round 3 of 2 asks first; a charge after the invoice is
   refused.

### S33-03 The Delivery manager post (P0, 4 h) — done 2026-12-21

1. `backend/roles_data/delivery_manager.json`:
   - `ab.write.delivery` (plan `backend/texts_data/delivery_message.json`: what was done, the link, how to answer; no amounts), on `cw.job_ready`;
   - `ab.sort.client_answer` (sorts ok, changes, question, complaint, not_sure; `owner_always` complaint), on `cw.delivery_answered`; the receiver
     shows the owner the card that fits (S33-02);
   - `ab.chase.deliveries` (finder: sent deliveries without an answer for 3 days or more; a friendly reminder for the owner to send), daily at 10:00.
2. The catalog: `{"key": "delivery_manager", "name": "Sana", "title": "Delivery manager", "department": "service", "lines": ["studio", "projects"],
   "jobs": [{"role": "delivery_manager", "needs": ["service"]}]}`. Under the lead of the department (the Studio lead) when there is one (S31-04
   point 3), D175. Events added to the pack's `event_types`.
3. The office and the chat lines from saved events.
4. Tests: an accepted last piece gives a delivery draft; a pasted OK gives the card and nothing else; a complaint never gets a written answer.

### S33-04 Support (P0, 5 h) — done 2026-12-21

1. One box for every client message: on a client's page (`ClientsView.vue`), "Paste a message from the client". Code routes it: an order waiting for
   the client's details: `cw.client_answered` (the Receptionist); a delivered job with an open delivery: `cw.delivery_answered` (Delivery); otherwise
   `cw.client_wrote` (Support).
2. `backend/roles_data/support_agent.json`:
   - `ab.sort.support` (sorts question, change_wish, complaint, refund, new_order, thanks, not_sure; `owner_always` complaint and refund), on
     `cw.client_wrote`. The receiver: a question goes to `ab.answer.support`; a change wish goes to Delivery's rounds when the job is delivered,
     otherwise to the owner; complaint and refund: a card for the owner at once; new order: a new enquiry with the text (the Receptionist reads it);
     thanks: noted.
   - `ab.answer.support` (finders `cw.client_orders`: the client's orders, their states, days and delivery links, and the amounts billed to this
     client, because the answer is the owner's to send; files: yes), with the answer as a card: **Copy for WhatsApp**, **I sent it**.
3. The catalog: `{"key": "support_agent", "name": "Kavya", "title": "Support", "department": "customer_support", "lines": ["studio", "projects",
   "software"], "jobs": [{"role": "support_agent", "needs": ["customer_support"]}]}`. The person post `support_person` stays.
4. Staff (D109): Support's cards with amounts are for the owner only (`owner_only` on the kind when the facts hold amounts).
5. Tests: the routing of the box; each sort goes where it should; a refund wish never reaches the answer; an answer without facts says "not known".

### S33-05 The exams, and measuring (P0, 6 h) — done 2026-12-21 (both posts pass the bar)

1. `backend/evals/posts/delivery_manager.json` (3 kinds of work, 60 cases) and `backend/evals/posts/support_agent.json` (2 kinds, 40 cases), written
   before tuning, with the mix of the recipe (Hinglish OK messages like "badhiya hai bhai, done", angry messages, a client who asks for "one small
   change" in round 3, a client who says "you promised it free").
2. Measure with Haiku, at most 3 runs each, `--save`. The running sum of the group stays at most 50 cents; if it would go beyond, stop and ask Mohit.
3. Below the bar after 3 runs: stop and tell Mohit.

### S33-06 The whole chain in the browser, and a sample studio (P1, 4 h) — point 1 done 2026-12-21, point 2 cut

1. The browser check of the whole chain in a studio company with the stand-in model: a message, questions, an answer, a quote, accepted, the brief and
   the steps, given, the editor hands in on the phone, the check, accepted, delivered, OK, the bill; then a complaint and a question.
2. Cut first: `flask demo-fresh --template studio` for the demo: a made-up video studio with orders in every state (through `samples.make_sample`,
   S29-02).

### S33-07 Stop A (P0, 3 h) — done 2026-12-21 (waiting for Mohit)

1. All checks, as S30-11. The measuring results of the group in one table, with the cost.
2. `plan/reports/stop-a-try.md` for Mohit, at most 30 minutes, step by step: make the video company again (real, no sample, Yes to the AI question,
   his own text); ask Aditi "what does my company do?"; add an editor with a staff login (an e-mail of his own); paste a client's message; send the
   questions; paste an answer; approve the quote; accept; "Yes, give the work"; log in as the editor on the phone; hand in a link; accept; deliver;
   paste "OK"; see the bill; paste a complaint; look at the scores in the catalog. What is new, what is not there yet.
3. `plan/reports/sprint-33-report.md`, the board, the roadmap, the backlog, `plan/README.md`.
4. **Stop.** No push, no merge (D171). Give Mohit: three lines (what is new, what did not work, what comes next), the link to the try list, the cost of
   the measuring, and the question: "Push all branches of group 5 and merge `sprint-33` into `main` when CI is green?" The boards of sprints 34 to 36
   and the three drafts of the office panel are written after his try, in a new planning chat with Opus 5.5 (D172).

## Order of building

S33-01, S33-05 point 1 (the cases), S33-02, S33-03, S33-04, S33-05 points 2 and 3, S33-06, S33-07.

## Cut first

S33-06 point 2 (the sample studio), then the chase of deliveries (S33-03, the third kind of work). **Never cut:** S33-01 to S33-05, S33-07.

## The riskiest part (for the helper, Opus 5.5)

S33-04: a complaint or a refund wish never gets an answer from the AI, whatever words the client uses, and a client's words never write anything
down by themselves (the OK is the owner's press, D81). S33-02: a charge never touches an invoice that is made.

## Not in it

Messages that really leave the app (with the server, group 6). A payment link (D164). The file preparer and the price check (sprint 34).
