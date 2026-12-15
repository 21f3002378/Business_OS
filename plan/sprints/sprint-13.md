# Sprint 13: Control room and credits

**Status:** planned in detail on 2026-12-14, checked against the code. The goal and the place in the plan are agreed (D92), the wish itself too (D91). Mohit answered on 2026-12-15: **yes to every recommendation** (D105 and D106).
**Need:** must. **Size:** about 52 hours. **Ready by, at the latest:** Tuesday, 5 January.
**Branch:** `sprint-13`, from `sprint-12`.
**Goal:** Mohit sees how the whole app is doing and what each owner uses, and an owner pays for work with credits.
**Checkpoint:** the credits of an owner run out, and the AI employees stop with a clear message. The owner asks for more. Mohit sees it in the
control room and presses "Paid, add credits". The waiting work goes on by itself.

## What you will see at the end

1. **A control room only for you,** at its own address. Your password, and a code from an app on your phone.
2. **One page for everything:** how many owners, companies (real and sample), AI employees and people; work done, failed and waiting today; AI calls,
   tokens and cost today and this month; and whether everything runs.
3. **A list of all owners:** their companies, employees, tokens, cost, credits used and left, when they were last here. There you add credits, set a
   limit or block a login.
4. **Settings for the whole app:** limits, free credits at the start, the price list, which AI works, a notice for everybody.
5. **For the owner, a wallet:** credits left, what each piece of work cost, what it will cost before it starts, and a warning when only a fifth is left.

What it would show today, from the laptop: 4 logins, 21 companies (20 of them samples), 91 AI employees, 28 people, 432 pieces of work and 503 calls
to an AI.

## Questions, with my recommendation

Mohit answered on 2026-12-15: **yes to every recommendation** (D105 and D106).

| | Question | Recommendation |
| --- | --- | --- |
| 1 | **Subscription, or by use?** | **Credits for finished work,** like recharging a phone. Small owners know that, and they only pay when something was done. A monthly package can come later, when we know how much is used |
| 2 | **What costs credits?** | Work that an AI employee finished, also the planned work that starts by itself on a Monday. **Free:** looking, approving, writing down, the morning brief, and 30 questions a day to Aditi |
| 3 | **If the owner says no to a proposal, do the credits come back?** | **Yes, while we test.** Also when the work fails, or nobody answers for seven days. That builds trust, and it costs us a few paise |
| 4 | **How much?** | **Not now.** The AI behind a piece of work costs only 2 to 17 paise ([measured](../research/other-apps.md)), so the price has to pay for the server and for your time. For trying it out, as an example and not as a decision: 1 credit is ₹1, a quote 5, a restock 10, a report 2, a hire 5, and 100 free at the start. In the demo we ask the owners |
| 5 | **A wallet for each company, or for each owner?** | One for each owner, for all own companies |
| 6 | **When are credits switched on?** | They are built but **off, until you switch them on** in the control room. For the demo: on, so that the owners see prices |
| 7 | **What may you as the admin see?** | Numbers, names of companies and kinds of business. **Never stock, money, customers or talks.** An owner must be able to trust this. It is the one exception from the rule "every query belongs to one company", so it needs your yes |
| 8 | **Do credits get old?** | No, while we test |

**What I need from you:** an app for codes on your phone, for example Google Authenticator (free), before you first open the control room.

## What to cut first

1. The notice for everybody (part of S13-06), 1 hour.
2. "Does everything run?" in its long form (part of S13-05), 2 hours. The red or green light stays.
3. Blocking a login (part of S13-07), 1 hour.

**Never cut:** the second step at the login, the test that every address answers "not found" to others, the test of two workers at the same time.

## Smaller choices

| Choice | Reason |
| --- | --- |
| **The price is booked when the work starts** and comes back if nothing came out of it | Only so nobody can start ten things with credits for one. Started work is never stopped in the middle |
| **Only the work at the top costs.** What colleagues do for it is included | "A restock costs 10" is clear. "Seven steps cost 1.4 each" is not |
| **The prices stand in the table with a date,** the first ones in a file | An old piece of work keeps its old price |
| **A mistake is corrected by one more entry,** never by changing one | The book must be believed |
| **One new package: `qrcode`** (free, small) | The library for logins needs it to show the code for the phone |
| **Costs in dollars,** as on the bill of Anthropic | The rate changes every day |

## How it is built

It uses from [sprint 12](sprint-12.md): the link that works once (`invitations`, kinds `owner` and `password`).

### What is saved (first step)

Migration `add_control_room`, models in `models/credits.py` and `models/admin.py`. None of them is `CompanyScoped`; the books belong to an owner.

| Table | Columns |
| --- | --- |
| `wallets` | `user_id` unique, `calls_a_day` null. **The row is the lock for everything in this wallet** |
| `credit_entries` | `seq`, `wallet_id`, `kind` (`start`, `added`, `correction`, `booked`, `given_back`), `credits` (with sign), `task_id` null, `company_id` null, `request_id` null unique, `note`, `by_id`. Only added. Unique: one `start` for each wallet |
| `credit_prices` | `kind_of_work`, `credits`, `valid_from`. Before the first row the file `credits_data/prices.json` counts. No price: free |
| `credit_requests` | `wallet_id`, `note`, `answered_at`, `entry_id` null. One open request for each wallet (partial unique index) |
| `app_settings` | `key` unique, `value` JSONB, `updated_by_id` |
| `admin_log` | `user_id`, `action`, `target`, `target_id`, `details` JSONB |
| `tasks` | One more state `waiting_credits` in `ck_tasks_task_status` |

### The admin (S13-02)

- **Only a command makes an admin:** `flask --app wsgi make-admin <email>`. It gives the login the role `admin` (the tables `role` and `roles_users` exist), makes the secret with `app.security.totp_factory.generate_totp_secret()`, saves it with
  `datastore.tf_set(user, "authenticator", totp_secret=...)`, and shows the QR code and the key **once, as text in your own terminal**. It runs again for a new phone. `flask remove-admin` takes it back.
- `config.py`: `SECURITY_TWO_FACTOR=True`, `SECURITY_TWO_FACTOR_REQUIRED=False` (the others log in as before), `SECURITY_TWO_FACTOR_ENABLED_METHODS=["authenticator"]`, `SECURITY_TOTP_SECRETS` from `.env` (add it to `.env.example`, to the check for production, and to the CI file with a made-up value),
  `SECURITY_TOTP_ISSUER="BusinessOS"`, `SECURITY_TWO_FACTOR_RESCUE_EMAIL=False`. The set-up pages of the library are not used; a test looks that they answer 404 or are harmless.
- Login then answers `tf_required: true` and logs nobody in. `LoginView.vue` asks for the code and sends `POST /api/v1/auth/tf-validate {code}`.
- `core/admin.py`: `@admin_only` asks for the role **and** a login with the second step. Everybody else gets the same 404 as for an address that does not exist. Blueprints below `/api/v1/admin`. **A test goes through `app.url_map`:** every address there has the decorator, and answers 404 without login, to an
  owner and to staff.
- `/me` gives `is_admin`. Page: `layouts/ControlRoomLayout.vue` with a dark head, so that nobody takes it for a company; for others `/control-room` is "page not found".
- `services/admin_log.py`: every change of an admin writes one row, in the same transaction.

### The numbers and the pages (S13-03, S13-04)

`services/control_room.py` is **the only file that may count over all companies.** `plan/conventions.md` gets this sentence, with the list of what it may read: names of companies, kind of business, dates, counts, tokens, cost, credits, the e-mail of a login.

| Function | From |
| --- | --- |
| `everything(day)` | `user`, `companies` (sample, draft, archived), `members`, `tasks` by state, `run_steps` with `kind = 'model'` |
| `by_day(days=30)`, `by_kind_of_work()`, `by_model()` | `run_steps` → `runs` → `tasks`. The day is UTC, as in the limits. Index `ix_run_steps_kind_created_at` is there |
| `owners()`, `owner(user_id)`, `companies()` | The same by `memberships.role = 'owner'`; last login from `user.current_login_at` |

- The sum over all owners equals the sum of `run_steps` (test). **No texts, no customers, no amounts of a business:** a test fills a shop and a studio, reads every answer of the control room, and looks for every name of a contact, every title of a piece of work and every amount of the ledger.
- Pages: `views/control-room/EverythingView.vue`, `OwnersView.vue`, `OwnerView.vue`, `CompaniesView.vue`, `SettingsView.vue`, `LogView.vue`. The 30 days as simple bars of our own, with the same numbers as a table. On a phone each row becomes a card.

### Does everything run? (S13-05)

- The tick (every minute) writes its time to Redis (`bos:tick`) and sends one tiny job into each queue, `businessos.alive`, which writes `bos:alive:<queue>`. **Older than 130 seconds is red.** So a worker that was switched off is seen within two minutes.
- `services/running.py`: the two times, database and Redis (`check_health`), work that is ready for more than 10 minutes, work whose worker disappeared, failures of today, the last error of the AI service (only its kind), the last backup ("no backup yet", until sprint 15).

### Settings for the whole app (S13-06)

`services/app_settings.py`: a list of known keys, each with type, smallest and largest value. `get(key)` reads the table, at most every 10 seconds in each process, else the value of `.env`. Used in `gateway/limits.py` (four limits), in `gateway/routes.routes_for` (one of the files in `models_data/`), in the credits. The page shows for a routes file the
models, their price, and what the last 100 calls cost. **Keys of AI services are never shown,** only "there" or "missing". The notice goes out with `/me`.

### Logins (S13-07)

- "Invite an owner" and "New password" give a link from `invitations`, shown once. Who accepts as owner gets a login and a wallet, and lands on "Add a company".
- Block: `user.active = False`. The library then refuses the login and every open session; `end_streams_of`. `tasks.is_open` also asks that the owner is active, so the employees do nothing either.
- **A limit for each owner:** `_check_owner` in `gateway/limits.py`, next to `_check_app`: calls of today over all companies of this owner, `wallets.calls_a_day` or the setting `owner_calls_a_day` (100). Reached: it goes on tomorrow. The limit for all stays.

### The book of credits (S13-08, S13-10), the riskiest part

`services/credits.py`:

| Function | When | What |
| --- | --- | --- |
| `hold(task) -> bool` | In `tasks.claim_task`, in the same transaction, after the row of the task was taken | Only for a task at the top that has a price. Locks the wallet of the first owner, and adds up. Is something booked for this task already (its sum is below zero)? Then go on. Not enough: the task becomes `waiting_credits`, there is no run. Else one entry `booked` |
| `give_back_ended(now)` | The tick, every minute. **One place for all ways in which work can end** | Tasks that are `cancelled`, `failed` or `needs_help` and whose sum is below zero get one entry `given_back`. Tried again: it is booked again |
| `add(user_id, credits, note, request_id, by)` | The admin | One entry, and the open request is answered. Pressing twice counts once |
| `wake_waiting(user_id)` | After `add`, and in the tick | `waiting_credits` → `ready`, the oldest first |
| `balance`, `price_of(kind, day)`, `entries` | Pages | The balance is the sum, nothing else |

- **The order of the locks is always: task, then wallet.** `add` commits first and wakes the tasks after that, so nobody waits in a circle.
- Switched off (`credits_on`): `hold` says yes and books nothing. All tests of before run like that.
- **Tests:** two workers, one wallet with credits for one piece of work (`threading`, as in `tests/test_tasks.py`); the same job delivered twice; a restock with three parts and two rounds costs once; "no" gives back; needs help, then tried again; the price changes in between; ten pieces wait and five can be paid.

### The wallet (S13-09, S13-11)

- `GET /companies/<id>/credits` (owner): on or off, balance, prices, low or not. Low is below a fifth of what was there after the last recharge. `GET /wallet/entries`, `POST /wallet/requests` `{note}`: for the own login only.
- `components/credits/PriceTag.vue` on every button that starts work: "Prepare a restock · 10 credits". Planned work shows its price in the job. `WalletView.vue` at `/wallet`: balance, "Ask for credits", every entry with company and work. At the top of the app: "82 credits", amber when low.
- At zero one line in "Needs you": "3 pieces of work wait for credits", in the office the state "waits for credits". Looking, approving, writing down and the talk still work.

## Order of work

1. S13-01, the migration, S13-02. The helper looks at S13-02 and S13-08.
2. S13-08, S13-10: the book first, because the pages show it.
3. S13-03, S13-04.
4. S13-07, S13-06, S13-05.
5. S13-09, S13-11, S13-12. Then the review of the whole group ([start-a-sprint.md](../start-a-sprint.md), part C).

## Board

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S13-01 | Plan | Mohit's answers in `decisions.md`. Also: the one exception from "every query belongs to one company" | `conventions.md` says where it is allowed | 1 | Done |
| S13-02 | Backend | **The admin,** with a second step at the login, and a log of everything the admin does | Only a command on the server can make an admin. Every address of the control room answers "not found" to everybody else (test over all routes) | 5 | Done |
| S13-03 | Backend | **The numbers:** for each day, login, company, kind of work and AI model | Equal to what was saved for every AI call. No customers, no amounts of a business, no texts (a test looks at every field) | 7 | Done |
| S13-04 | Frontend | **The pages:** everything, owners, one owner, companies | Readable on a phone too (tests) | 8 | Part: one page with Everything, Owners, Settings and Log; the 30 days as bars with a table of the kinds of work and models |
| S13-05 | Full stack | **Does everything run?** Waiting and stuck work, failures of today, the AI service, the last backup | A worker that was switched off is seen within two minutes | 4 | Part: red or green light with the reasons; the long form moved |
| S13-06 | Full stack | **Settings for the whole app** | A change works without a new start, and is in the log. Keys never stand on a page | 5 | Part: four settings, the notice, the log; limits and routes files are not settings yet |
| S13-07 | Full stack | **Logins:** invitation, a link for a new password, blocking, a limit for each | One owner can no longer use up the calls of the day for everybody, as it is today | 4 | Part: a limit for each owner; invitation of owners, new password for owners and blocking moved |
| S13-08 | Backend | **The book of credits:** entries are only added, never changed, and the balance is their sum. Prices with a date | Work that failed costs nothing. Delivered twice costs once. Two workers at the same time cannot go below zero (tests) | 6 | Done |
| S13-09 | Full stack | **The wallet of the owner** | The price stands on the button before the work starts; the list shows every credit that went away (tests) | 5 | Done |
| S13-10 | Full stack | **At zero** only AI work waits | Reading, approving and writing down still work. After new credits the waiting work starts by itself (tests) | 3 | Done |
| S13-11 | Full stack | **"Ask for credits",** and "Paid, add credits" with a note how it was paid | Both are in the log (tests) | 2 | Done |
| S13-12 | Review | Demo script, CI, report | CI green | 2 | Done |

## The next demo, 6 to 8 January

Owner 1, Owner 2, and somebody who has not started a business and has never seen the app (D96). 45 minutes each, with the
[guide](../research/owner-tests/test-guide.md) brought up to date. Before them Mohit looks at sprints 9 to 13 alone, about 60 minutes (D94).

| Check | Good enough if |
| --- | --- |
| Points for "this is like my business" | 4 of 5 on average (3.5 last time) |
| Each writes down one day alone | Under five minutes |
| "Would you use it tomorrow?" | Two of three say yes |
| "What would you pay, and for what?" | We only listen. It decides the price list |

What they miss decides the order of sprints 16 to 19.

## Risks watched

- **The control room is the most valuable target in the app.** Two steps at the login, 404 for everybody else, and nothing in it that would hurt an owner.
- **Credits are booked twice, or not given back.** One place books and one gives back, and a test adds up every wallet after each of the stories above.
- **An owner feels that they pay for nothing.** So the price stands on the button before, and "no" costs nothing.

## Not in it

Real payments, and recharging in test mode (sprint 17); letting Mohit look into a company to help; a bill with tax for credits. Before the first real
payment Mohit asks a chartered accountant.
