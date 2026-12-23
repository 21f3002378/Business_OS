# BusinessOS

An operating system for small businesses: the owner runs the company with a team of AI
employees (a CEO and department managers) alongside the people they already have. The
approved design, roadmap and sprint boards are in [`plan/`](plan/README.md).

| Folder | What it holds |
| --- | --- |
| [`backend/`](backend/) | Flask API, database models and migrations, Celery worker, company templates |
| [`frontend/`](frontend/) | Vue 3 app (Vite, Pinia, Vue Router, PrimeVue) |
| [`infra/`](infra/) | Local database setup and [deploy steps](infra/deploy.md) |
| [`plan/`](plan/README.md) | Design, decisions, roadmap and the current sprint board |

## What it does now (group 6, December 2026)

1. A video team of AI posts and machines: the brief and the client's doubts, the edit of a talk, the client review, shorts, talks of two people, and a story in a copy of a voice that agreed.
2. Tara, the Analyst, answers questions about the numbers with a chart, a table and an Excel file; code works out every number.
3. Aditi, the CEO, looks at the company every week and proposes teams and changes as cards; HR sets a team up after the owner's press.
4. The social media team plans the month and writes the posts; the owner posts them himself (the app sends nothing).
5. An owner makes a post of his own from tested parts and tests it with his own five examples; workflows and lists get his own versions, and every change can go back.

## Run it locally on Windows

You need Python 3.13 (3.12 also works), Node 22 (22.22 or newer avoids npm "EBADENGINE"
warnings), Git, PostgreSQL (16 or newer, installed as a Windows service) and Redis inside
WSL Ubuntu. Commands are for PowerShell, with Command Prompt (cmd) versions where they
differ. Run them from the repository folder.

### 1. Database (once)

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -U postgres -f infra\init-db.sql
```

In cmd, leave out the `&` at the start. Type the `postgres` password when asked. This creates the role `businessos` (password
`businessos`, for local development only) and the databases `businessos` and
`businessos_test`. Running it again changes nothing. You don't need to create a database
yourself. The file uses `psql` commands, so run it with `psql` as above, not in pgAdmin's
Query Tool.

### 2. Redis

Redis runs in WSL Ubuntu, and WSL stops when no Ubuntu window is open. Open one and leave
it open while you work:

```powershell
wsl -d Ubuntu
```

Check from PowerShell: `wsl -d Ubuntu -- redis-cli ping` answers `PONG`. If Redis is
missing, install it in Ubuntu with `sudo apt install redis-server`.

### 3. Settings

```powershell
Copy-Item .env.example .env
```

In cmd: `copy .env.example .env`. The values match steps 1 and 2. `.env` stays on your
machine; Git ignores it.

### 4. Backend (first terminal window)

First time, in PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
flask --app wsgi db upgrade
flask --app wsgi create-user you@example.com
flask --app wsgi seed-sample you@example.com
flask --app wsgi run --debug
```

First time, in cmd:

```bat
cd backend
python -m venv .venv
.venv\Scripts\activate.bat
pip install -e ".[dev]"
flask --app wsgi db upgrade
flask --app wsgi create-user you@example.com
flask --app wsgi seed-sample you@example.com
flask --app wsgi run --debug
```

**Every time after that**, start the backend from the repository folder:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
flask --app wsgi run --debug
```

```bat
cd backend
.venv\Scripts\activate.bat
flask --app wsgi run --debug
```

The first block is PowerShell, the second cmd. After pulling new code, run
`flask --app wsgi db upgrade` before `run`. Stop the server with Ctrl+C.

- `create-user` asks for a password. `seed-sample` is optional: it adds the sample company
  "Sitara Candles (sample)" with made-up data; you can also create one in the app.
- If PowerShell refuses to run `Activate.ps1`, run
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or call the tools directly,
  for example `.\.venv\Scripts\flask.exe`.
- Check: http://127.0.0.1:5000/api/v1/health shows `"status": "ok"`. The API reference is
  at http://127.0.0.1:5000/apidoc/swagger/.

### 5. Frontend (second window)

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and log in with the user from step 4. The dev server forwards
`/api` to Flask on port 5000, so both steps must be running.

**Office** shows the sample company: each department is a room, each employee has a desk.
Without `seed-sample`, the app first asks you to set up a company: tick "Sample company with
made-up data".

**Add company** builds a company from your own words: describe the business, answer a few
yes-or-no questions, look through the proposed team and press **Create my company**. Nothing
exists before that, and **Throw away** removes a draft. The worker must be running (step 7).
A real company starts empty; a sample company can be filled with made-up records in the **Office**.
A real company is described by ticking boxes, and no AI reads the text: its owner has not agreed
to that yet (step 8).

**Office** is live: each desk says what that employee does now, and a line shows who waits for
whom. A click on somebody opens a small card and a panel; **Show the conversation** shows who
asked whom and what they answered. **Chart** and **List** are two other ways to look at the same
people, and a phone starts with the list. Live needs Redis; without it the page still works and
looks again by itself every few seconds.

### Ready to show: a fresh demo in one command

```powershell
flask --app wsgi demo-fresh you@example.com
```

It puts the old **sample** companies of that login away (a real company is never touched) and
makes three new ones with records up to today: a candle studio, a service firm and a software
firm. If the login does not exist, set `BUSINESSOS_USER_PASSWORD` first; the password is never
printed. The script to play is [`plan/demo-script.md`](plan/demo-script.md).

### 6. A sample business with history

`seed-sample` creates an empty company. `load-scenario` creates one that has been running
for half a year: a made-up candle studio with customers, suppliers, stock, orders and
payments. It takes about a minute. In a window in `backend` with the virtual environment
active (step 4), the same in PowerShell and cmd:

```powershell
flask --app wsgi load-scenario you@example.com
```

It ends with "Stock and cash reconcile." and prints the company's id. In the app, reload the
page, choose "Kumudini Candle Studio" with today's date at the top, and open **Home**, **Money**
and **Stock**: they show the same totals. To check the records again at any time:

```powershell
flask --app wsgi reconcile COMPANY_ID
```

- Every run creates another sample company. Your other companies are not touched.
- `--days 30` is quicker, `--seed 2` gives a different history, and `--until 2026-11-30`
  ends it on an earlier day. The same three values always give the same history.

### 7. Worker and beat: the AI employees at work

The AI employees work in the worker, never in the web server. Open two more windows in
`backend` and activate the virtual environment in each (`.\.venv\Scripts\Activate.ps1`
in PowerShell, `.venv\Scripts\activate.bat` in cmd). The commands are the same in both:

```powershell
celery -A wsgi.celery_app worker -P solo -Q interactive,background -l INFO
```

```powershell
celery -A wsgi.celery_app beat -l INFO
```

On Windows the worker needs `-P solo`. Every minute, beat sends a tick and the worker
logs `tick: 0 schedules due, 0 events handled, ...` (or other counts). Without beat, schedules,
retries and reactions to low stock do not start. Restart the worker after changing code or
`.env`.

On Windows one worker does one thing at a time, so a question to the head of the company
would wait behind the work of an employee. A second worker that only does what somebody is
waiting for avoids that. It is one more window and about 130 MB of memory:

```powershell
celery -A wsgi.celery_app worker -P solo -Q interactive -n talk@%h -l INFO
```

Video work has a worker of its own, one job at a time (see [docs/media-machines.md](docs/media-machines.md)):

```powershell
celery -A wsgi.celery_app worker -P solo -Q media -c 1 -n media@%h -l INFO
```

#### A business that sells its work

Describe one under **Add company**, for example "We design logos and websites. Somebody writes to
us, we tell them a price, and when they say yes we do the work and send the bill." Its employees
prepare quotes, and the menu has a page **Clients**:

1. Write your price list. Every price in a quote comes from there; what is not in it is named and
   never priced.
2. **New enquiry**: paste what the client wrote, and press **Prepare a quote**. Or choose the lines
   yourself; then no AI reads the text.
3. The quote comes to **Needs you** with every line, the parts in which it is paid, and the letter.
   **Approve**, **Change** (for example "10 percent less") or **Reject**. After the yes you copy
   the letter and send it yourself.
4. Press **The client said yes**. The Finance Manager prepares the first invoice, and the next one
   on the day you say that a part of the work is done. An invoice gets its number with your yes. It
   is not a tax invoice: no GST is calculated.
5. Note a payment with **Money came in**. Who pays late gets a reminder, with the number of the
   invoice.

A real company can bring in its customers and unpaid bills: **Money**, **Bring in customers and
bills**, and paste the table from Excel. You see everything before it is saved.

### 8. The AI service

The employees use Google Gemini. Make a key at https://aistudio.google.com/apikey and put it
in `.env` as `GEMINI_API_KEY=...`, then restart the worker. Check it with one tiny question
per model, in `backend` with the virtual environment active (PowerShell and cmd):

```powershell
flask --app wsgi check-models
```

Now open the company from step 6, **Office**, the CEO, and select **Prepare a restock**.
The Inventory Manager looks at the stock, the Procurement Manager plans what to buy, the
Finance Manager checks the money, and the CEO puts one request under **Needs you**:

- **Approve** writes down exactly those purchase orders and the money they cost. Nothing is
  sent: you still place the orders with the suppliers yourself.
- **Change** closes the request. Say what should be less, for example "half the wax", and a
  new request comes. **Reject** closes it. Neither one orders anything.

You ask the CEO, and the CEO passes the work on (decision D43): **Check stock now** is there
too.

To hire, write one sentence in **Office**, **List**, for example "I need someone who reminds
customers to pay". The job description comes to **Needs you** with **Hire**, **Change** and
**No**. The new employee starts on probation and asks before every change until you end the
probation in their panel. Reminders are texts to copy; the app sends nothing. Companies made
before sprint 5 cannot hire: load a new sample (step 6). Put old samples away with **Archive
this company** under **Control**, **This company**; **Add company** (behind the company's name at the top) lists them, to bring them back.

#### More freedom, one step at a time

Every employee asks before every change. Open an employee in the **Office**, then **Job** (under **More** if the panel is closed), and look at
**What ... may do alone**. For each kind of work there are three steps: asks you, does it and tells
you, does it. You go up one step at a time and see the record first; down takes one click. Where
money is spent you set an amount, and above it the employee asks. On probation, and for hiring,
they always ask (decision D82). **Control**, **Rules** holds the rules for everybody; the lower amount
counts. What was done and told stands on **Home** under **Done without asking you** and in the
morning brief until you press **I have seen this**.

In **Office**, **Chart**, **Show how this goes** numbers who takes part in a process, also when none runs.

#### Speaking and listening

Boxes that need your words have a button **Speak** (Hindi or English), and a request has **Listen**.
Use Microsoft Edge: it has Hindi voices. Speaking works in sample companies only, because the
browser sends the sound to its maker to turn it into text (decision D80). You see the words and can
correct them before anything is sent, and nothing can be approved by voice (decision D81).

To compare several results with the calculation, without the app:

```powershell
flask --app wsgi check-inventory-report --runs 5
flask --app wsgi check-restock --runs 5
flask --app wsgi check-restock --runs 1 --change "half the Soy wax"
flask --app wsgi check-hiring
flask --app wsgi check-hiring --only 12 --model gemini-3.8-flash
flask --app wsgi check-builder --say
flask --app wsgi check-builder --only dance_school
flask --app wsgi check-enquiries --say
flask --app wsgi check-talk
```

`check-restock` takes about 5 model calls per run (our own limit is 300 a day), rejects its
requests and orders nothing. `check-hiring` reads 20 test sentences, about one call each, and
hires nobody. `check-builder` proposes a company for each of 16 test descriptions, about one
call each, and creates none. `check-enquiries` reads 10 test enquiries of clients, about one call
each, and makes no quote. Both keep a few texts aside that nobody looks at while the questions are
improved; `--aside` adds them (20 and 15 in all). `check-talk` asks the head of the company 25 questions about five sample businesses and 8 that
it must refuse, about two calls each. It needs the model that can answer, so the key of step 8.
`write-businesses` lets the model describe made-up businesses for later tests
(`backend/evals/`); a person reads each one before a test uses it.

- **Only sample companies are sent to Gemini** (`GEMINI_DATA_POLICY=sample_only`): on its free
  tier Google may read what it gets. Reports for other companies end in "Needs help".
- A small model does the work while we test (decision D34); the order is in
  `backend/catalog/models/routes.json`. Two better models step in when it is busy. Google's free
  tier allows about 20 questions a day to each of those two, and starts counting again at
  midnight in California (13:30 in India in winter, 12:30 in summer).
- `.env` also holds our own limits on calls and cost (`LIMIT_...`). A task that reaches one
  waits and says why.
- Without a key, `MODEL_ROUTES_FILE=fake_routes.json` in `.env` uses a stand-in model. Its
  sentences are fillers; the tables are real.

#### Claude instead

Claude has no free tier, so it is off by default (decision D55). Put the key in `.env` as
`CLAUDE_API_KEY=...`, set `MODEL_ROUTES_FILE=claude_routes.json`, restart the worker and run
`flask --app wsgi check-models`. The file names the cheapest model, with little thinking. Our own
limits (`LIMIT_...`) hold here too.

Sample companies may be sent to Claude. A real company is sent only after its owner agreed to it
under **Control**, **This company** (`CLAUDE_DATA_POLICY=owner_agrees`, decision D68), and no longer after they
took that back. Without it the company works on without AI: the figures and the records are the
same, and the sentences come from the code.

#### A model on your own computer instead

[LM Studio](https://lmstudio.ai) runs a model on the computer itself: free, without our daily
limit, and nothing leaves the machine, so it may also work for companies that are not samples
(decision D47). It is off by default and needs a strong computer: on a laptop with 8 GB of
memory the small models were too slow and made mistakes.

1. In LM Studio, download the model named in `backend/catalog/models/lm_studio_routes.json`, or
   write the name of another one there. Load it with room for at least 8,000 tokens, and start
   the server (Developer, Start server).
2. In `.env`, set `MODEL_ROUTES_FILE=lm_studio_routes.json` and `TASK_MAX_SECONDS=540`, then
   restart the worker.
3. Run `flask --app wsgi check-models`. While LM Studio is closed, tasks wait and try again.

### With Docker instead

If you have Docker Desktop, `docker compose up -d` starts PostgreSQL 16 and Redis 7 with
both databases created, replacing steps 1 and 2. If your installed PostgreSQL already uses
port 5432, set `POSTGRES_PORT=5433` in `.env` and use port 5433 in both database URLs.

## Where things are

Every folder in one line, the words we use, and where to put a new post, ability, tool,
workflow, form, pack, page or test: see [docs/structure.md](docs/structure.md). Everything that
can be added as data (posts, workflows, forms, texts) is in `backend/catalog/`.

## Checks before every commit

```powershell
cd backend
ruff check .
ruff format --check .
pytest -n 4
cd ..\frontend
npm run lint
npm test
npm run build
```

All must pass; CI runs the same checks on every push, then builds the production image
and starts it. `pytest` uses `TEST_DATABASE_URL` and rebuilds that database's tables on
every run, so never point it at a database with real data. `-n 4` runs the tests side by
side, each worker with tables of its own in a schema of that database. That takes 4 to 5
minutes; plain `pytest` runs them one after the other, which takes 6 to 17. Two tests
simulate long histories, and `-m "not slow"` skips them while you work.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `Missing required environment variables` | `.env` is missing; do step 3 in the repository folder |
| `password authentication failed for user "businessos"` | Step 1 has not run on this PostgreSQL |
| Health shows `"redis": "down"` | Open the Ubuntu window (step 2) |
| The app shows "BusinessOS cannot be reached" | Start Flask (step 4) |
| The app shows no **Stock** page | That company's type of business has no stock. Choose another company at the top |
| `No user with email ...` from `load-scenario` | Use the email you gave to `create-user` (step 4) |
| Errors about a missing table or column after pulling new code | Run `flask --app wsgi db upgrade` in `backend` |
| `Vitest failed to find the runner` | The window started in `c:\...` with a small c. Run `cd /d C:\...\frontend` in cmd, or `cd C:\...\frontend` in PowerShell, with a capital C |
| An employee stays at "Starts soon" | The worker (step 7) or Redis (step 2) is not running |
| A task "Needs help" with "settings need a look" | `GEMINI_API_KEY` in `.env` is missing or wrong; run `check-models` (step 8) |
| VS Code still warns about `baseUrl` in `jsconfig.json` | Ctrl+Shift+P, then "Developer: Reload Window" |
| `npm run dev` says "Found another Vite dev process" | A frontend dev server is already running (its PID is in the message): use it at http://localhost:5173, or stop it first |
| `npm install` prints `EBADENGINE` warnings | Harmless; they come from a test-only package. Updating Node to 22.22 or newer removes them |
| `npm audit` reports moderate vulnerabilities | They are in test-only packages (`@vue/test-utils` → `js-beautify`), not in the app. Don't run `npm audit fix --force`: it downgrades the test library |

## Production

One Docker image ([`Dockerfile`](Dockerfile)) runs as three processes: web (Gunicorn
serving the API and the built app on one domain), worker and beat, with PostgreSQL and
Redis alongside. Steps: [`infra/deploy.md`](infra/deploy.md).
