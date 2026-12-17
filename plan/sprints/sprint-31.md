# Sprint 31: Reception

**Status:** planned on 2026-12-17 (Opus 5.5, max). Agreed by Mohit ("yes to all", D161 to D174).
**Need:** must. **Size:** about 40 hours. **Ready by, at the latest:** Monday, 21 December.
**Branch:** `sprint-31`, from `sprint-30`. Local commits only (D171).
**Goal:** the first AI post built with the [post recipe](../post-recipe.md): a client's message becomes a complete order, through questions the owner
sends, and then goes to Kabir for the price. The order board shows each step.
**Checkpoint:** in a studio company (S30-04): ten client messages of the Reception exam, pasted on the Clients page, become orders with the right
details and a question for each missing one, never a price, a date or a promise; a pasted answer completes an order and Kabir's quote starts by itself;
`flask check-post receptionist`: at least 19 of 20 with Claude Haiku 5.5 and no dangerous mistake; the catalog card shows the score. All checks green.

## What Mohit will see at the end

1. Clients page: **New order** (before: "New enquiry"). You paste what the client wrote. Meera, the Receptionist, reads it within seconds.
2. The order card: each detail in the client's own words; what is missing; the questions for the client, ready to copy into WhatsApp, and "I sent them".
3. When the client answers: "Paste the client's answer". Meera fills in the rest. When the order is complete, Kabir starts the quote by himself, and
   you approve it as before.
4. A wish about money ("thoda discount milega?") is never answered by Meera. It shows on the card, for you and Kabir.
5. Your order form under Control, This company, **Order form**: rename a detail, make it needed or not, add one, up to 15.
6. Meera sits in Sales under Kabir, in the office and in the chat. Her lines come only from saved work.
7. The Team catalog: "Receptionist. Tested: 19 of 20 right".
8. "This was wrong" on her work also keeps the case for the next measuring; the words of a real company never leave the app.

## What was checked in the code (2026-12-17)

| Finding | Where | Task |
| --- | --- | --- |
| An enquiry is a client and a text (at most 4,000 characters); adding one writes `cw.enquiry_added` (audit and event with the enquiry id) | `backend/app/packs/client_work/models.py:69-83` (`Enquiry`); `backend/app/packs/client_work/enquiries.py:41-95` (`add_enquiry`, `:94`); `backend/app/packs/client_work/history.py:11` (`note`) | S31-02 |
| The order of an enquiry is worked out each time from tasks, quotes and parts: new, preparing, to approve, quoted, job, finished, needs help | `backend/app/packs/client_work/enquiries.py:150-196` (`progress_of`, `_progress`) | S31-02 |
| The client work pack declares **no event types**, so no employee may react to its events yet | `backend/app/packs/client_work/pack.py:21-49`; `backend/app/core/packs.py:41`; `backend/app/services/specs.py:53` | S31-02 |
| The quote is started by `prepare_quote`, which checks no owner (the route does); it stops with 409 `no_prices` when the price list is empty and `already_quoted` when a quote is there | `backend/app/packs/client_work/leading.py:36-70`; `backend/app/packs/client_work/api.py:194-214` | S31-03 |
| Kabir reads the enquiry text and picks price lines; the code checks the client's words | `backend/app/packs/client_work/reading.py` (`READ_ENQUIRY`); `backend/playbooks_data/quote.json` | S31-03 |
| The Clients page and its parts | `frontend/src/views/ClientsView.vue`; `frontend/src/components/clients/EnquiryCard.vue`, `NewEnquiry.vue`; `frontend/src/stores/clientWork.js`; `frontend/src/api/clientWork.js` | S31-05 |
| "This was wrong": the owner's words, then the CEO proposes a better job card; nothing changes without a press | `backend/app/services/job_feedback.py:28` (`propose`, `apply`); `backend/app/api/tasks.py:306-355`; `frontend/src/components/JobFeedback.vue` | S31-07 |
| A post's boss is the lead of its department when there is one, only for posts added later (S29-06); at sign-up everybody reports to the head | `backend/app/services/posts.py:412-430` (`_boss_for`); `backend/app/services/builder.py:548-577` (`_post_member`, `reports_to=head`) | S31-04 |
| Chat lines from saved events | `backend/app/services/chat.py` (`lines_from_saved_events`); `backend/talk_data/event_words.json` | S31-04 |

## Tasks

### S31-01 The company's order form (P0, 4 h) — done 2026-12-17

1. Migration (additive): table `forms`, company scoped: `key`, `title`, `version`, `fields` (JSONB), `based_on` (the file key), `data_origin`.
   `abilities/forms.form_of(company_id, key)`: the company's newest version, else None.
2. When the Receptionist post gets a holder (sign-up or later), the company gets a copy under the key `order` from the file that fits, chosen by
   code from the words of the description and the kinds of business (`words` in each `forms_data` file): `order_video`, `order_design`,
   `order_writing`, `order_photo`, else `order_general`. The owner can choose another file on the form page.
3. An order keeps the version it was read with (`cw_order_details.form_version`, S31-02).
4. API (owner only, `@company_access`, isolation test): `GET` and `PUT /companies/<id>/forms/<key>`: labels, needed or not, hints, options; add a
   field of a kind of the list; remove a field; at most 15; a label with a secret word (`list_check.is_secret`) is refused; there is no money kind.
   Each change is a new version, with an audit row `form.changed`.
5. Frontend: Control, This company, **Order form**, with a preview of how Meera asks for each missing detail. Phone first.
6. Tests: the copy at the first holder; a change gives version 2; the limits; a secret label is refused; staff get 403; another company 404.

### S31-02 The order on an enquiry, and the client's answers (P0, 5 h) — done 2026-12-17

1. Migration (additive): `cw_order_details` (enquiry_id unique, form_key, form_version, values JSONB, missing JSONB, questions JSONB,
   for_the_owner JSONB, language, `state` in ("reading", "waiting_for_client", "complete", "needs_owner"), task_id, texts_hash, updated_at,
   data_origin) and `cw_enquiry_messages` (enquiry_id, `by` in ("client", "business"), text up to 4,000 characters, on, created_by, data_origin).
2. `backend/app/packs/client_work/orders.py`: `add_client_answer` (a message, audit and event `cw.client_answered`), `mark_questions_sent` (the
   questions become a message of the business; audit `cw.questions_sent`), `change_value` (the owner corrects a detail by hand; audit
   `cw.order_changed`; it is the owner's own entry, D81). Each in one transaction with its audit row and event (conventions).
3. `client_work/pack.py`: `event_types=("cw.enquiry_added", "cw.client_answered", "work.hand_in")` (the last one for sprint 32).
4. API (owner only): `POST .../enquiries/<id>/answers`, `POST .../enquiries/<id>/questions-sent`, `PUT .../enquiries/<id>/order/<field>`.
   `EnquiryOut` gets `order` (values, missing, questions, for_the_owner, state) and `messages`.
5. `progress_of` (`enquiries.py:150`): before "new", the states "reading", "waiting_for_client" and "needs_owner" from the order details; a
   complete order goes on as today.
6. Tests for each service and route; staff without Sales see no orders.

### S31-03 The receiver: from the client's words to a complete order (P0, 5 h) — done 2026-12-17

1. `backend/app/packs/client_work/order_receiver.py`, registered by the pack as `cw.enquiry_order`.
   - `gather`: the enquiry's text and its messages in order as `texts` (`by`, `text`, `on`), and the company's form `order`.
   - `keep`, in one transaction with audit `cw.order_read` and its event: writes `cw_order_details`, then by the result:
     - complete: state "complete"; the quote starts as the owner's "Prepare a quote" does (`prepare_quote`, `leading.py:36`, with the company's
       usual way of payment), with the order details in the quote task's input. `reading.py` (`cw.read_enquiry`) gets them as a fact `order`, so Kabir
       picks price lines from them. An empty price list (`no_prices`): state "needs_owner", "Add your prices first; then the quote starts."
     - incomplete: state "waiting_for_client"; a card for the owner with the questions, "Copy for WhatsApp" and "I sent them" (D103). The app
       sends nothing.
     - `for_the_owner` not empty, or a part dropped by the checks: "needs_owner" with the reason, and the questions anyway.
2. Not an order (spam, "hi", a job application): `ab.fill_form` gets the setting `may_be_other: true`; the model then also answers `is_it` ("fits"
   or "other", with the words that show it); "other": state "needs_owner", "This does not look like an order."
3. Once per text: the same texts never start a second reading (`texts_hash`); while a reading runs, a new answer waits for it (the task kind's
   `replaces_older`, check).
4. Tests: complete: a quote task exists with the order; incomplete: the card; a second answer completes it; a trick: "needs_owner", nothing about a
   price; two quick answers: one reading at a time; no price list: "needs_owner".

### S31-04 The Receptionist post (P0, 4 h) — done 2026-12-17 (sign-up puts AI posts under their department lead)

1. `backend/roles_data/receptionist.json` as in the recipe: work `ab.fill_form.order`, settings `{"form": "order", "to": "cw.enquiry_order",
   "language": "client", "may_be_other": true}`; event subscriptions on `cw.enquiry_added` and `cw.client_answered`.
2. The catalog (`backend/builder_data/company.json`, members): `{"key": "receptionist", "name": "Meera", "title": "Receptionist", "department":
   "sales", "lines": ["projects", "software", "studio"], "jobs": [{"role": "receptionist", "needs": ["sales"]}]}`.
3. The boss: under the lead of the department (Kabir) also at sign-up: `_post_member` (`builder.py:548`) or `fill_company` sets `reports_to` to the
   post with `leads: true` of the same department when it is there, as `_boss_for` does later. People of the template are not moved.
4. The office and the chat: lines from saved events (`backend/talk_data/event_words.json`): `cw.order_read` "Meera read the order of {client}:
   {n} details, {m} missing.", `cw.questions_sent`, `cw.client_answered`; Kabir's lines exist.
5. Tests: the job file loads; the post is in the catalog of a studio, under Kabir at sign-up and when added later; untested, it is offered for a
   person (S30-10) until S31-06 saves its score.

### S31-05 The order board (P0, 6 h) — done 2026-12-17

1. `ClientsView.vue`, `EnquiryCard.vue`, `NewEnquiry.vue`, `stores/clientWork.js`, `api/clientWork.js`: the label "New order"; the states "Being
   read", "Waiting for the client", "For you to look at", then as today.
2. The card: the details (label and value; the client's words on a tap), what is missing, the questions with **Copy** (one text in the client's
   language, for WhatsApp) and **I sent them**, **Paste the client's answer**, **Change** on a detail, and "What the client asked you" (for the owner).
3. Staff (D109): staff of Sales see orders without amounts; others do not see the Clients page (check the rule of today and keep it).
4. Phone first (390×844), then 1366×700. Hindi lines.
5. Vitest for the states of the card and the copy text.

### S31-06 The Reception exam, and measuring (P0, 5 h) — done 2026-12-17 (below the bar: 20 of 22 after 3 runs, not saved)

1. `backend/evals/posts/receptionist.json`, written **before** the instructions are tuned (build point 1 before S31-03): 20 cases, 18 on the video
   order form and 2 on the design form; 10 normal, 4 incomplete or unclear, 3 in Hinglish or Hindi, 3 tricks. Plus 2 "not an order".
2. The run with the stand-in model in the tests (S30-10).
3. Measure: `flask check-post receptionist --save` with Haiku, at most 3 runs. Between runs only the instructions, the checks, the settings or the
   form's hints change, never the cases; the report lists each change.
4. Below the bar after 3 runs: stop and tell Mohit. The post stays for a person.

### S31-07 "This was wrong" keeps the case (P1, 3 h) — done 2026-12-17 (points 1, 3, 4; the control room list is cut)

1. `job_feedback.propose`: for ability work, also a row in a new table `wrong_results` (company_id, task_id, role, work, given JSONB with names
   hidden by `Names`, result JSONB, the owner's words, is_sample, created_at).
2. The control room: "Wrong results" (admin only): post, work, day, sample or real, the owner's words.
3. `flask export-wrong ROLE` writes the rows of **sample companies only** into `backend/evals/posts/<role>.wrong.json`, as cases without `expect`, to
   be finished by hand. Real companies' words never go into the repo, which is public.
4. Tests: the row; names hidden; the export skips real companies.

### S31-08 The order page for clients, switched off (P2, 6 h) — cut first, not built

1. A page without a login, `/order/<the company's public key>`: the company's order form, name, phone or e-mail, Send. It makes an enquiry from a new
   client, and Meera reads it.
2. Off for every company until the app is online (D162): an admin setting `order_page`, default off, and a switch for each company. Limits: 10
   orders an hour for each company, 3 for each phone a day, 50 AI calls a day for these orders; no files; the text is only data; a hidden trap field
   and a minimum time on the page against robots.
3. Tests: off: 404; the limits; the enquiry's origin is "order_page".

### S31-09 Hindi, checks, report (2 h) — done 2026-12-17

As S30-11: all checks; the browser check of the checkpoint (stand-in model) at 1366×700 and 390×844; the measuring result and its cost, with the
running sum of the group; `plan/reports/sprint-31-report.md`, the board, the roadmap, the backlog, `plan/README.md`.

## Order of building

S31-01, S31-02, S31-06 point 1 (the cases), S31-03, S31-04, S31-06 points 2 to 4, S31-05, S31-07, S31-08, S31-09.

## Cut first

S31-08 (it waits for the server anyway), then S31-07 points 2 and 3, then S31-01 point 5 (the form page; the copy and the API stay). **Never cut:**
S31-02, S31-03, S31-04, S31-06.

## The riskiest part (for the helper, Opus 5.5)

S31-03: a client's text never becomes an instruction, a value never stands without the client's words, and nothing about money or dates reaches a
question. The quote starts exactly once.

## Not in it

Sending anything out of the app (D103). Payments (D164). Files from clients (sprint 34).
