# Sprint 12: A better start, and real people

**Status:** planned in detail on 2026-12-14, checked against the code. The goal and the place in the plan are agreed (D92). Mohit answered on 2026-12-15: **yes to every recommendation** (D104).
**Need:** must. **Size:** about 50 hours. **Ready by, at the latest:** Thursday, 31 December.
**Branch:** `sprint-12`, from `sprint-11`.
**Goal:** the company in the app looks like the real one from the first day, and its people can work in it.
**Checkpoint:** a firm of seven friends is set up in under ten minutes, each with the right job and the right boss. Two of them log in on a phone
(or a phone-wide window), get a piece of work and hand it in. One is sent back, with a reason.

**Who asked for it:** Owner 2, who could not give seven friends their jobs, and whose people cannot get work. Owner 1, whose chart showed posts
that nobody fills. Mohit, who wants better questions at the start and developers with skills.

## What you will see at the end

1. **Better questions** after the own words: cards to tap, two on a page, always with "Not sure" and "Skip".
2. **"I want to start"** leads to a list of first steps, not to a company that pretends to run.
3. **People with their job,** in the right department and under the right boss. This can be changed at any time.
4. **A link to invite somebody.** They choose their own password. They see no amounts and no phone numbers of customers.
5. **Give work to a person:** what, until when. They do it on a page **"My work"**, hand in a link or a note, and it is accepted or sent back.
6. After a client says yes, **Aditi proposes who does which part.** The owner confirms.
7. **"You do this now"** on posts that nobody fills yet.

## Questions, with my recommendation

Mohit answered on 2026-12-15: **yes to every recommendation** (D104).

| | Question | Recommendation |
| --- | --- | --- |
| 1 | **Are these the right six cards?** They stand in the next table | **Take them.** Read them once and ask yourself: would Owner 1 understand each word? |
| 2 | **Who may accept the work of a person?** | The person above, if they have a login, and always the owner. Never an AI employee |
| 3 | **May a person be the boss of an AI employee?** | **Yes, on paper.** Money and approvals still go to the owner only |
| 4 | **What does a person see of the others?** | The office without amounts, and their own work. For colleagues only "has work to do", not what it is, because you write that text yourself and it could hold something private |
| 5 | **How does the invitation reach the person?** | The app sends no e-mail. **You copy the link, or open WhatsApp with the text ready** (as in sprint 11, question 1) |

### The six cards

| | Card | Answers | What the answer changes |
| --- | --- | --- | --- |
| 1 | **Where are you today?** | I want to start · I have just started · It has been running for a while | The list of first steps. "I want to start": the employees do no planned work until you press "We have started". Only the morning brief runs |
| 2 | **What should we do first?** | Never run out of stock · Get my money in · Write quotes · See where the money goes · Share the work in my team · Plan my start | What stands on top of Home, the first step in the list, and the department for it is proposed |
| 3 | **Who works with you, and what does each one do?** | One line for each person: name, job, whom they report to. Or "I am alone" | The people stand in the right department |
| 4 | **How do customers reach you?** (several) | They come to me · Phone · WhatsApp · Instagram · My website · A marketplace | The choices when a sale or an enquiry is written down. With WhatsApp, that button stands first |
| 5 | **Where do you write things down today?** | In my head · On paper · In Excel · In another app | The first step: "Write down one sentence", or "Bring in your table" |
| 6 | **How do your customers pay?** | Before · In parts · After the work · Every month · Later, on credit | The parts of a quote, and how many days until a reminder. "Every month" is only noted, for sprint 17 |

The yes-or-no questions of today stay (at most four, dangers first). What the own words already say is not asked again.

## What to cut first

1. "You do this now" (S12-10), 2 hours.
2. The proposal of Aditi (S12-09), 4 hours. Then the owner gives the work alone.
3. Skills (part of S12-04), 2 hours.

**Never cut:** the test that goes through every route as staff, taking a login away, "work for a person never goes to an AI".

## Smaller choices

| Choice | Reason |
| --- | --- |
| **No new AI call at the start.** Which cards the text has answered is found with word lists in our file, as for the limits today | Costs nothing, and can be tested without AI |
| **"Late" is worked out, not saved** | It can never be wrong |
| **The proposal who does what comes from code,** and says why: "because web design is one of the skills" | A model would guess about real people |
| **Somebody who leaves keeps their name in old work.** Open pieces go back to whoever gave them | Nothing is deleted (D52) |
| **A forgotten password:** the owner makes a new link for that person | No e-mail is needed. For owners it comes in sprint 13 |
| **Skills are words** ("web design", "video"), at most eight | The word list of the job market is not our business |

## How it is built

It uses from [sprint 9](sprint-09.md), "What the five sprints share": the right side, Home, Control with "This company". It makes the link that works once.

### What is saved (first step)

Migration `add_people_at_work`:

| Table | Change |
| --- | --- |
| `tasks` | The CHECK `ck_tasks_task_status` is dropped and made again with four more: `given`, `started`, `handed_in`, `sent_back` |
| `members` | `skills` JSONB, an empty list |
| `company_plans` | `cards` JSONB null: for each card the keys of the answers, an empty list for "skipped" |
| `invitations` (new, `models/invitation.py`) | `kind` (`staff`, `owner`, `password`), `company_id` null, `member_id` null, `user_id` null, `token_hash` unique, `expires_at`, `used_at`, `revoked_at`, `created_by_id`. Not `CompanyScoped`, because an owner's invitation has no company. Read only through `services/invitations.py` |

### The cards (S12-02)

- `builder_data/company.json` gets `cards`: `{key, question, many, answers: [{key, label, words}]}`. `services/building_blocks.py` checks the file when it is loaded, as for all other parts.
- `services/builder.py`: `open_cards(reading, text)`. A card is left out when the text has answered it: `reading.planned` → `stage: start`; "WhatsApp", "Excel", "advance", "on credit" and so on through `words.says`; people when at least one is named and all of them have a real job and a department. What was
  understood stands in the proposal under "What I understood", with "Change".
- `services/drafts.py`: the state `questions` also when a card is open. `answer(company_id, answers, cards, people)`; the same route `POST /company-drafts/<plan>/answers` gets the fields `cards` and `people`. A draft of before, with answers and without cards, goes on to the proposal.
- `create_from_draft` writes `settings["start"] = {stage, first, notes}`, `settings["business"]["channels"]`, `settings["business"]["pay"]`, and `settings["usual"]` from sprint 11 (on credit 30 days, else 7).
- **Each answer has one test for what it changes:** `stage` the list, and `Trigger.enabled = false` for everything but the morning brief; `first` the order of Home; `pay` goes into `figures.split` (before: all at the start; after: all at the end; in parts: as today).
- `QuestionsForm.vue`: two cards on a page, then the yes-or-no questions; "Not sure", "Skip", "2 of 4". A step back loses nothing.
- **S12-11:** `workforce/company_builder.py:180` cuts a job after 60 characters. New helper `shortened(text, longest)` in `core/words.py`: it ends at a word.
- **The measure:** `evals/descriptions.json` gets the expected cards for its descriptions, and `check-builder` compares them. The old bar of the Builder still holds.

### First steps (S12-03)

`builder_data/first_steps.json`: for each step `key, title, help, page, stage, pack`. `services/first_steps.py`: one check in code for each key, so a step is **marked as done by itself**.

| List | Steps |
| --- | --- |
| I want to start | Who could buy it? (three names) · What do they pay? (a price) · What do you need to begin? (own words) · What stops you today? (own words) · Your first sale |
| It runs | Your customers · Your prices · Your sellers (with stock) · Write down one sentence · May the AI read along? (real companies) · Your people |

- Routes, owner: `GET /companies/<id>/first-steps`, `PUT .../first-steps/answers` `{needs, stops}`, `POST .../first-steps/started` (switches the schedules on with `restart_schedules`), `POST .../first-steps/hide`. New `POST /companies/<id>/contacts` `{kind, name, phone}`: a customer could not be added by hand until now.
- On Home one card: "3 of 6 done. Next: your prices", with one button. Page `views/FirstStepsView.vue`. Companies that exist already have no list.
- The look `start` for the talk of sprint 10: Aditi knows what stops the owner.

### People (S12-04)

`services/people.py` and `api/people.py`, owner only:

| Route | What |
| --- | --- |
| `GET /companies/<id>/people` | Everybody who is a person: job, department, boss, skills, login (none, invited, active), open and late work |
| `POST /companies/<id>/people`, `PUT .../people/<member_id>` | `{name, title, department_id, reports_to_id, skills}` |
| `POST .../people/<member_id>/let-go` | `retired`; the login is taken away |
| `POST /companies/<id>/members/<member_id>/boss` | Also for an AI employee, not for the head |

- **No circle:** the new boss may not be the person, and not stand below them (walk up `reports_to_id`). The message says who stands where.
- At the start: `ChosenPerson` gets `reports_to` (the key of an employee, or the number of another person) and `skills`. Without a boss it is the AI manager of the department (`finance` → Rohan), else the head. `builder._members` sets the head for everybody today.
- Jobs to choose from, by kind of business: `builder_data/jobs.json`. Own words are always possible.
- `asking.contacts` walks up to the next one the owner may ask, so an AI employee under a person still has Aditi.

### Logins for staff (S12-05), the riskiest part

`services/invitations.py`: `invite(kind, ...) -> token`, `look(token)`, `accept(token, email, password | user)`, `revoke(...)`.

- `POST /companies/<id>/people/<member_id>/invitation` gives the token once. Only its SHA-256 is saved. A new one ends the old one. Valid for 7 days, once (`with_for_update` on the row).
- **The link is `/join#<token>`.** What stands behind `#` is never sent to a server, so it is in no log. The page `views/JoinView.vue` sends it in the body.
- Without login: `POST /api/v1/invitations/look` (name of the company, the job) and `/accept` `{token, email, password}`. Who is logged in already accepts with that login; then `flask_security.handle_csrf("session")` is called first.
- Accepting makes, in one transaction: the user (`services/users.py`: a part of `create_user` that does not commit), a `Membership(role="staff")`, `member.user_id`. `/me` gives `member_id` for each membership.
- `DELETE /companies/<id>/people/<member_id>/login`: the membership goes, open streams end (`live.end_streams_of`). It works at once, because `company_access` asks the database for every request. The audit log keeps it.
- The kind `password`: a new password for this one login, and `datastore.set_uniquifier` ends all its sessions.

**What staff can read today and must not:** `GET .../inventory/purchase-orders` and `/sales-orders` (amounts) become owner only. `GET .../contacts` gives staff only id, kind, name, status; today it also gives e-mail, phone and the credit limit.
**The test** `tests/test_staff_sees.py` fills a shop and a studio, takes every GET route from `app.url_map`, and looks through every answer that staff get: no key that ends in `_minor` (except `sale_price_minor`, it stands on the label), no phone, no e-mail, no cost, and no text with ₹. A new route is tested by itself.

### Work for people (S12-06)

The same table `tasks`, type `person.work`, so that lists, history and the office need nothing new. `services/people_work.py` writes it itself and not through `tasks.create_task`, because that would call a worker.

| Step | Who | From → to |
| --- | --- | --- |
| give `{title, details, until}` | the owner, or a person above | → `given` |
| start | the person | `given`, `sent_back` → `started` |
| hand in `{note, link}` | the person | `given`, `started`, `sent_back` → `handed_in` |
| accept | see question 2 | `handed_in` → `done` |
| send back `{because}` | the same | `handed_in` → `sent_back` |
| take back, change | whoever gave it, and the owner | open → `cancelled`, or only new details |

- `due_at` is the end of that day in the company. `input`: details, `given_by`, `quote_id` and `line_id` for a job. `result`: `headline` (the last note) and `rounds`. A link must begin with `https://` or `http://` and opens in a new tab with `rel="noopener noreferrer"`.
- **Never an AI:** `claim_task` takes only `ready`, the tick only wakes `retry_scheduled`, `ready` and `running`. A test gives a piece in each state to `execute_task`: "skipped". Only a member of the kind `human` can get one.
- `api/people_work.py`: `GET /companies/<id>/my-work` (own pieces, and those to accept), `POST /companies/<id>/people/<member_id>/work`, `POST /companies/<id>/person-work/<task_id>/<step>`. All with `@company_access(role="staff")`; the service then checks who the person is. Another person's piece answers 404.
- `task_history`: `given`, `started`, `sent_back` count as moving. `handed_in` is in "Needs you" of the owner when nobody above has a login. In `GET /tasks` the free text of a piece is null for colleagues (question 4), with the helper in `api/hiding.py` from sprint 9.

### In the office and on the phone (S12-07, S12-08, S12-10)

| File | What |
| --- | --- |
| `services/live_status.py` | `LiveStatus.people`: for each person the state (nothing, given, started, handed_in, sent_back), late, how many open |
| `components/office/OfficeDesk.vue` | People at their desks, drawn differently from the AI employees: "Says: started. Until Friday". **In the card: "The app only knows what Karan has told it"** |
| `components/PersonPanel.vue` | On the right side: **Work** (open pieces, "Give work") and **Job** (department, boss, skills, invitation) |
| `views/MyWorkView.vue` | `/my-work`. For staff it is Home. Sent back and late first, then today, next, to check, done. "Hand in" opens one field for a note or a link; the second tap sends it |
| `lib/menu.js` | Staff: Home, Office, Stock |
| `people.open_posts(company)` | Departments where nobody works, neither a person nor an AI employee with a job. In the office: "You do this now", with "Add a person" and "Hire". Nothing is saved, so it also works in old companies |

### Who does which part (S12-09)

`packs/client_work/sharing.py`: `propose_shares(company_id, quote_id)`. For each line of the accepted quote: 3 points when a skill stands in the line (`words.speaks_of`), 2 for the job, 1 for the department; the most points win, then the fewest open pieces. No points: "Nobody here has this skill yet". The reason stands next to it.
`GET` and `POST /companies/<id>/client-work/jobs/<quote_id>/shares`. Twice pressed counts once (`idempotency_key="job:<quote_id>:<line_id>"`). `components/clients/ShareOut.vue` on the card of the job; one line in "Needs you" until it is done.

## Order of work

1. S12-01, the migration, S12-11.
2. S12-04, then S12-05 with the test over all routes. The helper looks at S12-05.
3. S12-06, S12-08, S12-07. From here on the checkpoint can be played.
4. S12-02, S12-03.
5. S12-09, S12-10, repairs, S12-12.

## Board

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S12-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 | Done |
| S12-02 | Full stack | **The new questions** | They stand in a file. Every answer changes something in the proposal (a test for each). What the text says is not asked again. Ten descriptions are measured, and the old bar for the Builder still holds | 8 | Moved to the backlog (the cards in the builder) |
| S12-03 | Full stack | **First steps** for somebody who has not started, and for every new company | Customers, price, what is needed, what stops you. Each step leads to a page, and is marked as done by itself | 5 | Done, with one question on Home in place of the cards |
| S12-04 | Full stack | **People:** department, job, skills, who reports to whom | A finance person can belong to Rohan. Nobody can report to themselves, also not in a circle (tests) | 6 | Done |
| S12-05 | Full stack | **A login for staff** by invitation | The link works once and for 7 days. The owner can take the login away. A test looks at every page and every route: no amounts, no phone numbers of customers (research rule 35) | 6 | Done |
| S12-06 | Backend | **Work for people:** given, started, handed in, accepted, sent back, late | Every step is in the history. Work for a person never goes to an AI by mistake; isolation test (tests) | 7 | Done |
| S12-07 | Frontend | **The same work in the office:** people at their desks, what they do, what is late | The app only shows what a person has said, and says so | 4 | Part: counts on the desks (to do, handed in); late not shown |
| S12-08 | Frontend | **"My work"** on the phone | Today first. Done in two taps (tests) | 4 | Done |
| S12-09 | Full stack | **Aditi proposes who does which part** of a job, by department, job and skills | The owner confirms or changes. Nobody gets work without that | 4 | Moved to the backlog |
| S12-10 | Frontend | **"You do this now"** on posts without anybody | Also in companies that exist already | 2 | Moved to the backlog |
| S12-11 | Backend | The text of a job does not stop in the middle of a word any more | Test | 1 | Done |
| S12-12 | Review | Demo script, CI, report | CI green | 2 | Done |

## Risks watched

- **Staff see something they should not.** So a test goes through every route, also those that come later.
- **The start becomes a long form.** Measured: under ten minutes for seven people, at most three pages of questions.
- **It looks as if the app knew what people do.** It only repeats what they said, and says so on every card.

## Not in it

Attendance and leave, steps for helpers, the project manager (all sprint 19); e-mails from the app; a chat between people; changing departments of a company that exists (18).
