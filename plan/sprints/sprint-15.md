# Sprint 15: Online, with real owners

**Status:** planned in detail on 2026-12-15, checked against the code of `main`. Mohit said yes to the recommendations and **put the deployment on hold** (D118): the tasks marked *on hold* are not built now, no account is opened, no price is accepted, nothing is ordered. Everything else is built as written.
**Need:** must. **Size:** about 57 hours. **Ready by, at the latest:** Wednesday, 20 January.
**Branch:** `sprint-15`, from `sprint-14`.
**Goal:** the app is on the internet, and two owners use it for their real business.
**Checkpoint:** Owner 1 writes down a real day, and Owner 2 makes a real quote, each on their own device, without us in the room.

**The time is agreed** (D92, changes D77). **It costs money every month:** about $15 to $25 for the server, best guess $18 (my estimate from the real price list, see [server-prices.md](../server-prices.md)), plus the AI. Between sprint 14 and 15 Mohit opens the accounts and pastes the keys, about 40 minutes (the list is below).

## What you will see at the end

1. An address that everybody can open, and a login for each owner, made in your control room.
2. The app on the home screen of a phone, with a **notice when something waits** for the owner.
3. **"What happens with my data"** in plain words, all own data as a file, and "delete everything".
4. Goods, stock, sellers and prices **from a table,** and one button to undo an import.
5. **"Report a problem"** on every page. It lands in your control room.
6. A message to you (e-mail from an outside watch service) when the app does not answer.

## What Mohit has to do, and when

| When | What | Where | Takes |
| --- | --- | --- | --- |
| Before sprint 15 starts | Say yes to the price ([server-prices.md](../server-prices.md)) | In this chat | 1 minute |
| Day 1 of sprint 15 | **Railway:** make an account, connect GitHub, add a card | railway.com | 10 minutes |
| Day 1 | **Claude key for the server:** a second API key, with its own monthly limit (my proposal: $20), in the Console | console.anthropic.com | 5 minutes |
| Day 1 | **Backup place:** a free Cloudflare R2 bucket (10 GB free) and an access key for it | cloudflare.com | 10 minutes |
| Day 1 | **Paste the keys** into the Railway dashboard, never into the chat: `SECRET_KEY`, `SECURITY_PASSWORD_SALT` (I write the command that makes them), `CLAUDE_API_KEY`, `BACKUP_S3_*` (4 values) and `VAPID_PRIVATE_KEY` (I make the pair, you paste the private half). I check only that the health page says ok | Railway, variables | 10 minutes |
| Day 1 | Make a watch on the health address, which sends **you** an e-mail when it fails | uptimerobot.com (free) | 5 minutes |
| Day 2 | Run `flask --app wsgi make-admin <your e-mail>` in the Railway shell and scan the QR code once | Railway shell | 5 minutes |
| Day 3 | The first owner logins: you make them in the control room and send the link yourself | App | 10 minutes |

I never see, print or commit a key (rule of the plan). If a service asks for more than this, I stop and ask.

## Questions, with my recommendation

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | **Which server?** | **Railway** (the plan, `infra/deploy.md` and the image are made for it). About $18 a month (between $15 and $25). Hetzner is cheaper (about $7) but you would keep the server safe yourself; Render is dearer (about $37 to $50) |
| 2 | **Which limits does the server get?** | Claude key: $20 a month, in the Console. In the app: `.env` 350 calls a day for all (D110), the default per owner 300 calls (control room), cost limits $0.50 a day and $5 a month stay until the first week shows what real owners use. I propose to raise the cost limits to **$1 a day and $20 a month** only after you see the first week |
| 3 | **An own address with a name?** | No. The free `...up.railway.app` address is enough for two owners. A name costs about $12 a year |
| 4 | **May the AI read the real records of the two owners?** | Each owner decides in the app (D68). Everything important also works without |
| 5 | **Speaking in real companies?** | Yes, after the owner agreed (as for the AI). Owner 1 needs it. The page says where the sound goes, also on an iPhone, where it is Apple |
| 6 | **Message when the app is down** | An outside watch (UptimeRobot, free) sends **you** an e-mail. The app sends no message itself (rule of the plan) |
| 7 | **Where do errors go?** | Into our own table and the control room, without the texts of owners. No outside error service (no new key, nothing leaves the app) |
| 8 | **E-mails for a lost password?** | Not yet. You make the link in the control room (S14-17) and send it yourself |
| 9 | **Notice on the phone** | Web push, only for "something waits for you", no amounts. iPhone needs the app added to the home screen (iOS 16.4 or newer) |
| 10 | **Docker on the laptop first?** | Not needed. CI builds and starts the same image on every push |

## What was checked in the code (2026-12-15)

| Finding | Where | What it means |
| --- | --- | --- |
| Production refuses to start without `SECRET_KEY`, `SECURITY_PASSWORD_SALT`, a database and `REDIS_URL`, or when one still starts with `change-me` | `backend/app/config.py:95-110` | Good: a wrong paste shows at once |
| `deploy.md` has the steps for web, worker, beat, Postgres and Redis, and `CLAUDE_API_KEY`, but no backup service, no `BACKUP_S3_*`, no `VAPID_*` | `infra/deploy.md` | S15-02 and S15-03 add them |
| The image has no `postgresql-client` | `Dockerfile` | Added in S14-11 |
| Celery: `task_acks_late` on, one hour `visibility_timeout`; the worker command has `--concurrency 2` | `config.py:203-207`, `deploy.md` | A new version may stop a worker while it works: it must finish its task first (S15-03) |
| `services/importing.py` imports **customers and open bills only**, with `look_at` / `save`; there is **no undo** | `backend/app/services/importing.py` (`look_at` line 152, `save` line 157) | S15-06 adds the kinds and the undo (a batch id on every row it makes) |
| `frontend/public` holds only `favicon.svg`: no manifest, no service worker | `frontend/public/` | S15-07 makes both |
| Speaking is allowed only in sample companies | decision D80, `ListenButton.vue` / `SpeakButton.vue` | S15-08 changes the check to "sample, or the owner agreed" |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S15-01 | Plan | Mohit's answers, **his yes to the real prices**, decisions D-numbers | Nothing is ordered before | 1 |
| S15-02 (on hold, D118) | Infra | **The server, step by step as in [deploy.md](../../infra/deploy.md):** web, worker, beat, PostgreSQL, Redis. Update `deploy.md` with what Railway shows today (names of buttons change). `CLAUDE_API_KEY` of the server with its own limit. `MODEL_ROUTES_FILE=claude_routes.json`. Worker memory and CPU are read from the Railway page after one day and written into [server-prices.md](../server-prices.md) | `/api/v1/health` says `ok` for database and Redis; the worker log shows `tick:` every minute; **exactly one** beat. Only Mohit pastes the keys | 6 |
| S15-03 (code done, not tried on a server, D118) | Infra | **Copies every night, and a safe way to bring in a new version and to go back.** A fourth service `backup` (same image, start command `flask --app wsgi backup-run`, Railway cron `0 21 * * *` = 02:30 India time) runs `backup-db` of S14-11 and uploads the file to the R2 bucket with `boto3` (S3 interface; new setting names `BACKUP_S3_ENDPOINT`, `BACKUP_S3_BUCKET`, `BACKUP_S3_KEY_ID`, `BACKUP_S3_SECRET`), keeps the last 14, deletes older. A new version: `flask db upgrade` as pre-deploy (already in deploy.md), and from now on **only migrations that the old version can still run** (add columns, never drop in the same release; new rule in `plan/conventions.md`). The worker gets `SIGTERM` and finishes its task (`--without-gossip`, Railway "drain" 60 s). Going back: the Railway "redeploy" of the earlier build | A copy is **put back into a second database and `reconcile` finds no difference** (done on the server, once, by hand, written in the report). A deploy while a task runs loses nothing (test: start a slow task, deploy, it finishes once) | 6 |
| S15-04 (table, list, worker light and last copy done; UptimeRobot and the two queue probes on hold, D118) | Infra | **Watching.** `errors` table (`created_at`, `route`, `kind`, `status`, `request_id`; **no body, no text, no names**) filled by the 500 handler in `app/web.py`; shown in the control room (one list). UptimeRobot watch on `/api/v1/health` every 5 minutes with an e-mail to Mohit. `GET /api/v1/health` also says `worker: ok` when a heartbeat key in Redis (set by `tick`) is not older than 3 minutes. The control room's light (sprint 13) also shows, from the backlog of S13-05: a tiny job in each queue (`interactive`, `background`) that must come back within a minute, work whose worker disappeared, the last error of the AI service, and the time of the last backup | Both tried once on purpose (stop the worker: the e-mail arrives within 10 minutes; make a 500: it is in the list without text) | 4 |
| S15-05 (done) | Full stack | **Data of the owner.** (a) Page "What happens with my data" (plain words: what is kept, who can read it, the AI services, how long, how to leave), in `ThisCompanyView.vue`. (b) `services/data_export.py`: every model that subclasses `CompanyScoped` is written as one CSV in a zip, found through the SQLAlchemy registry; a test fails when a new model is neither exported nor in `EXPORT_SKIP` with a reason. (c) `services/data_delete.py`: "Delete everything" with the company name typed, deletes all rows of this company and its owner's talk and notes, keeps only the book of credits (money entries, without the company name) and an audit row with counts. `plan/conventions.md` names this as the second exception from "records are never deleted" (the first is the talk, D102) | The zip opens in Excel (a test reads each CSV back). After deleting, `tests/test_data_delete.py` counts the rows of every `CompanyScoped` table for this company: zero. Another company is untouched. A staff login cannot call any of it | 7 |
| S15-06 (done) | Full stack | **Import of goods, stock, sellers and prices, and undo.** `services/importing.py` gets the kinds `goods` (name, unit, price), `stock` (name, count, day), `sellers` (name, phone, what they sell; as contacts of kind supplier) and `prices` (name, unit, price for the price list of Clients). Same flow as today: `look_at` shows everything first, `save` saves all or nothing. New column `import_batch_id` on the rows it makes (migration), `POST /api/v1/companies/<id>/import/<batch_id>/undo` removes the batch if nothing was changed since (else it says which rows were changed and removes none). `ImportView.vue` gets a choice of kind and "Undo this import" | Tests for each kind, the same text twice gives no double, undo twice is fine, undo after a sale says no. Not in sample companies (D67) | 7 |
| S15-07 (done) | Full stack | **Home screen and notice.** `frontend/public/manifest.webmanifest` (name, icons 192 and 512, `display: standalone`), a service worker `sw.js` that shows a push notice and opens the app, `pywebpush` on the server (`app/services/notices.py`), table `push_subscriptions` (`user_id`, `endpoint`, keys), a switch "Tell me when something waits" in `WalletView`-like page "Settings". The notice is sent from the existing "waits for you" moment (`services/approvals`, new request) and says only "Something waits for you in <company>", no amounts. Approving still happens in the app | Tried on an Android phone and on an iPhone (added to the home screen). A test checks that the text of the notice has no digits from amounts. Off by default | 6 |
| S15-08 (done) | Full stack | **Speaking and listening in a real company,** after its owner agreed to it. A second agreement text next to the AI one (`services/agreement.py`), the check in `ListenButton.vue` / `SpeakButton.vue` becomes "sample, or agreed" | Says where the sound goes, also on an iPhone (Apple). The agreement can be withdrawn and is in the audit log | 2 |
| S15-09 (done) | Full stack | **"Report a problem"** on every page (the frame, `layouts/`). Page, time, browser and the owner's words arrive in the `errors` table of S15-04 with kind `report`; the owner may tick "include a picture of the screen" (off by default) | Arrives in the control room; no records of the business are in it (a test) | 2 |
| S15-10 | Review | **Everything once on real phones** (Android and iPhone), in Hindi and English input | A list of what was repaired | 2 |
| S15-11 (on hold, D118) | Review | **The first day with each owner:** 45 minutes together, one page of help (`plan/help-first-day.md`, without names), then alone. A short look every day in the first week (in the control room: last seen, writes, problems) | Each owner writes something down on four days of the first week | 5 |
| S15-12 | Review | Report, demo script, roadmap | CI green | 1 |
| S15-13 (done) | Full stack | **The control room in parts** (left from S13-04): one owner on a page of its own, the companies, the log with filters | Only the admin; no business data (the test of sprint 13 covers the new routes) | 4 |

## Builds on

`infra/deploy.md`, the job "Production image" in CI, `services/importing.py`, `services/agreement.py`, `services/control_room.py`, the backup command of sprint 14.

## Cut first

In this order: the control room in parts (S15-13), the notice on the phone (S15-07, keep the manifest), the import of prices (S15-06), speaking in real companies (S15-08). **Never cut:** copies every night (S15-03), the page about the data and deleting (S15-05), watching (S15-04).

## Not in it

Open sign-up for everybody: new owners come by invitation until we know that it holds. Real payments. An app from an app store. E-mails sent by the app. An own domain.
