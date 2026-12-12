# Sprint 1: Foundation

**Status:** done and merged into `main` (PR #1, 2026-12-12). Closed on 2026-12-12: S1-15 moved to
sprint 8 (D15), S1-16 done (3 interviews, workflow cards O1 to O3). Still open, carried into sprint 2:
S1-17 (model provider and key, needed before sprint 3). Sprint report: `plan/reports/sprint-01-report.md`.
**Length:** one week, about 14 hours of build time (design-v3 §2, Foundation row).
**Goal:** a logged-in owner sees a sample company's org chart, on a stack that runs the
same way locally, in CI and in production.
**Checkpoint (design-v3 §14):** log in; a sample company's org appears.

Before starting, read `plan/README.md`, `plan/conventions.md`, and design-v3 sections 4, 6, 8 and 9.

## Sprint plan (agent, 2026-12-11)

**Order of work.** Each step ends green before the next one starts.

1. Infra skeleton: S1-01.
2. Backend: S1-02 config and errors, S1-04 models and migration, S1-03 auth, S1-05 isolation,
   S1-06 templates and `create_company`, S1-07 API, S1-08 Celery tick, S1-09 CLI. Tests are
   written with each task (backend half of S1-12).
3. Frontend: S1-10 shell and API client, S1-11 views, Vitest (frontend half of S1-12).
4. Delivery: S1-13 CI, Dockerfile and Gunicorn; S1-14 README; S1-15 deploy steps.
5. Review prep: every quality gate, an end-to-end run of the checkpoint, push `sprint-01`
   for Mohit's review (decision D13).

**Definition of done for a task:** its acceptance check passes and is covered by a test where
possible; `ruff check`, `ruff format --check`, `pytest`, `npm run lint`, `npm test` and
`npm run build` are green; its board status changes in the same commit.

**Environment on Mohit's machine:** Python 3.13, Node 22, PostgreSQL 18 as a Windows service,
Redis inside WSL Ubuntu, no Docker. The agent tested against a throwaway PostgreSQL 18 cluster
and the WSL Redis (decision D12). CI runs PostgreSQL 16 and Redis 7, as the design specifies.

**Risks watched:** library majors newer than the agent's training (checked against installed
source, not memory); no Docker locally, so `docker-compose.yml` cannot be run here.

## Board

Work top to bottom. Mark Status as To do, In progress, Done or Blocked, in the same commit as the work.

| ID | Area | Task | Acceptance check | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| S1-01 | Infra | Repo skeleton per the layout in `plan/README.md`; `.gitignore`; `.env.example`; `docker-compose.yml` with PostgreSQL 16 (databases `businessos` and `businessos_test`) and Redis 7 | `docker compose up -d` starts both | Agent | Done (compose not run: no Docker here; `infra/init-db.sql` verified on PostgreSQL 18) |
| S1-02 | Backend | `backend/pyproject.toml` (Flask 3, Flask-SQLAlchemy, SQLAlchemy 2, Flask-Migrate, Flask-Security-Too, Flask-WTF, psycopg 3, Pydantic 2, SpecTree 3, Celery with Redis, python-dotenv; dev: pytest, ruff); Flask app factory; config read only from environment variables; one error format `{"error": {"code", "message"}}` | App starts; production config refuses to start without `SECRET_KEY`, `SECURITY_PASSWORD_SALT`, `DATABASE_URL` (test) | Agent | Done (`test_config.py`) |
| S1-03 | Backend | Flask-Security-Too in single-page-app mode under `/api/v1/auth`: JSON login and logout, session cookie (HttpOnly, SameSite=Lax), CSRF via `XSRF-TOKEN` cookie and `X-XSRF-Token` header, auth tokens for scripts; unauthenticated API calls answer JSON 401, never a redirect | Login works; a write without the CSRF header is refused; `/api/v1/me` without login is 401 (tests) | Agent | Done (`test_auth.py`) |
| S1-04 | Backend | Models and the first Alembic migration: Flask-Security `user`, `role`, `roles_users`; `companies`, `memberships` (role owner or staff), `company_packs`, `departments`, `members`, `tasks`, `events` (with a monotonic `seq` for SSE replay), `audit_log`. Business tables use a `CompanyScoped` mixin (UUID `id`, `company_id`, `created_at`, `updated_at`, `data_origin`, `attributes` JSONB). Columns per design-v3 §9; tasks also get `next_attempt_at` and `lease_until` | `flask --app wsgi db upgrade` builds the schema; tests run against the migrated schema | Agent | Done (`test_migrations.py`: models match migrations; downgrade and upgrade) |
| S1-05 | Backend | Company isolation: `@company_access(role=...)` decorator (loads membership, sets `g.company_id`, a non-member gets 404) and `scoped(Model)` query helper | Other company answers 404; a test fails if any route containing `<company_id>` lacks the decorator | Agent | Done (`test_isolation.py`) |
| S1-06 | Backend | Company templates as JSON in `backend/templates_data/` (`product_maker`: candle-style business with AI CEO, Inventory, Procurement, Sales, Finance and one human production lead; `generic_business`), validated by Pydantic (references exist, exactly one head). Service `create_company` copies the template into the company and writes the audit entry and `company.created` event in the same transaction | Created org has one head and the template's departments; event and audit rows exist; sample rows have `data_origin = generated` (tests) | Agent | Done (`test_companies.py`, `test_templates.py`) |
| S1-07 | Backend | API with SpecTree validation: `GET /api/v1/health` (database and Redis), `GET /me` (user and memberships), `GET /templates`, `POST /companies`, `GET /companies/<id>`, `GET /companies/<id>/org/graph`; Swagger at `/apidoc/swagger` outside production | Endpoints tested; invalid body gives 422 | Agent | Done |
| S1-08 | Backend | Celery app: jobs carry ids only, `task_ignore_result`, `task_acks_late`, prefetch 1, queues `interactive` and `background`, beat runs `businessos.tick` every 60 s; tick is a stub that counts undispatched events | A worker runs the tick from Redis and reads PostgreSQL | Agent | Done (worker `-P solo` and beat ran locally; queue bindings fixed, see review notes) |
| S1-09 | Backend | CLI: `flask --app wsgi create-user EMAIL` and `seed-sample EMAIL` (sample company from a template) | Both commands work | Agent | Done (`test_cli.py`) |
| S1-10 | Frontend | Vite + Vue 3 (JavaScript) + Pinia + Vue Router + PrimeVue (Aura theme); dev server proxies `/api` and `/apidoc` to Flask on port 5000 so the app runs on one origin; `src/api/client.js` is the only `fetch` caller (sends the CSRF header on writes, turns error bodies into `ApiError`); JSDoc-typed modules `api/auth.js`, `api/companies.js`; session store | ESLint clean; build passes | Agent | Done (PrimeVue pinned to 4.x, decision D14) |
| S1-11 | Frontend | Views: Login; Overview (create-company form when the user has none, otherwise four empty panels: Needs you, Today's brief, Key numbers, Team today); Company (org tree from `/org/graph`, AI or Human tag, department); Employees (list plus placeholder profile); sample banner "Sample company with made-up data" | Creating a sample company shows its org | Agent | Done (checked in headless Edge through Vite and through Flask serving the build) |
| S1-12 | Tests | pytest on a real PostgreSQL test database built by the migrations; Vitest for the API client, session store and org tree | All green | Agent | Done (pytest: 90; Vitest: 62, including router guards and two components) |
| S1-13 | Infra | GitHub Actions: backend (ruff check, ruff format check, pytest with PostgreSQL and Redis services) and frontend (lint, test, build); Dockerfile (Node build stage, Python image serving the built Vue files through Flask; web, worker and beat use different start commands); `gunicorn.conf.py` with `gthread` workers | CI green on `main` | Agent | Done (CI also builds the image and starts web, worker and beat from it; start commands checked on Linux in WSL) |
| S1-14 | Infra | Root `README.md` with Windows PowerShell run steps | Mohit runs the app locally by following it | Agent, then Mohit | Done (2026-12-12: the agent ran every step on Mohit's machine with his PostgreSQL 18 and WSL Redis; Mohit to log in and look) |
| S1-15 | Infra | Deploy to Railway or Render: web, worker, beat, PostgreSQL, Redis, secrets | Checkpoint works on the deployed URL | Mohit (account), agent (steps) | Moved to sprint 8 (D15; steps ready in `infra/deploy.md`) |
| S1-16 | Research | Book 3 owner interviews (design-v3 §13) | 3 dates booked | Mohit | Done (3 held and recorded by 2026-12-12; transcribed on Mohit's laptop; anonymous cards in `plan/research/interviews/owner-interviews.md`; public-source research in `plan/research/`) |
| S1-17 | Decision | D3: first model provider and API key | Key in `.env` before sprint 3 | Mohit | To do (carried into sprint 2; recommendation in the sprint 1 report) |

## Known pitfalls (found while prototyping this sprint)

- **Windows:** Gunicorn does not run on Windows; use `flask --app wsgi run --debug` locally.
  Celery's worker needs `-P solo` on Windows. PostgreSQL and Redis: the installed
  PostgreSQL plus Redis in WSL, or Docker (D12). WSL Redis is reachable from Windows only
  while an Ubuntu window is open.
- **Flask-Security models:** use `flask_security.models.fsqla_v3` with
  `FsModels.set_db_info(db)`. Its columns use `flask_security.datastore.AsaList`, so add
  `import flask_security` to `migrations/script.py.mako`, or generated migrations fail.
- **Unauthenticated requests:** register `security.unauthn_handler` (and
  `unauthz_handler`) to return the JSON error body; the default redirects to a login page.
- **SpecTree:** with `annotations` off, read validated bodies from `request.context.json`.
  Put `@spec.validate` closest to the function, under `@auth_required` and `@company_access`.
- **Event sequence:** use `BigInteger` with `Identity()` for `events.seq`;
  `autoincrement=True` on a non-primary-key column creates no sequence in PostgreSQL.
- **pytest imports:** set `pythonpath = ["."]` under `[tool.pytest.ini_options]`, and load
  `.env` in `tests/conftest.py`.
- **Ruff:** exclude `migrations/` (generated code has long lines).
- **Library versions move fast** (December 2026: Flask 3.1, Flask-Security-Too 5.9,
  SpecTree 3.0, Celery 5.7, Pydantic 2.14, Vue 3.5, Vue Router 5, Pinia 4, PrimeVue 4,
  Vite 8, Vitest 5). Check each library's current docs before using an API from memory.
- **PrimeVue 5 needs a paid licence key** (PrimeUI License); stay on 4.x, which is MIT (D14).
- **Celery queues:** give each queue its own `Exchange` and routing key. With one shared
  default exchange, Redis bound both queues to the `background` key, so a job could be
  delivered twice. Check the queue lines in the worker's start-up banner.
- **Flask-Migrate's generated `env.py`** calls the deprecated `get_engine()` and its
  `fileConfig()` silences the app's loggers; both are fixed in `backend/migrations/env.py`.
- **Vite templates:** `<img src="/file.svg">` becomes a module import in builds and in
  Vitest; import assets from `src/` or inline the SVG (`BrandMark.vue`).
- **Vitest with PrimeVue:** jsdom has no `matchMedia`; `frontend/tests/setup.js` adds one.

## Review notes (agent, 2026-12-12)

**How it was checked**

- Backend: 90 pytest tests on PostgreSQL 18 (CI uses 16), `ruff check` and `ruff format --check` clean.
- Frontend: 62 Vitest tests (API client, session and org stores, org tree, route guards,
  `OrgTree`, `CreateCompanyForm`), ESLint clean, production build passes.
- Checkpoint in a real browser (installed Edge, headless, scripted): logged out goes to
  login; a wrong password gets a plain message; login returns to the requested page; the
  sample org appears with AI and Human tags; the profile drawer opens; the employees list,
  the four overview panels, a reload, creating a sample company through the form (its org
  appears), the phone layout, logout, and a new owner's set-up form all work. Run twice:
  through the Vite dev server and through Flask serving the production build.
- Linux check in WSL (no Docker here): Gunicorn 27 with `gunicorn.conf.py` (2 gthread
  workers) served the API and the app; a Celery worker (prefork, 2 processes) received a
  tick; beat started.
- `infra/init-db.sql` ran twice on PostgreSQL 18; the second run changed nothing.
- On Mohit's machine (2026-12-12), following the root `README.md`: `infra/init-db.sql` on
  his PostgreSQL 18, Redis in WSL, `.env` with random secrets. The 90 tests pass against
  `businessos_test`; `db upgrade`, `create-user` and `seed-sample` work; Flask, Vite, the
  worker (`-P solo`) and beat run together; health shows database and Redis ok; the
  checkpoint passes in the browser; the worker runs beat's tick.
- CI passed on GitHub for `a725efc`: backend, frontend, and the image job (builds the
  image, then starts web, worker and beat from it).

**Not checked here:** `docker compose` (no Docker on this machine) and the deploy (needs
an account).

**Found and fixed:** the Celery queue binding problem (see Known pitfalls), found in the
worker's start-up banner; it would have delivered jobs twice.

**Beyond the board, for review:**

- An **Add company** page and a company switcher: the API already lets a user belong to
  several companies, and an owner may want a sample and a real company side by side.
- The profile drawer keeps the open employee in the URL (`?member=<id>`), so the back
  button closes it and a link can open it (Team today will link to it later).
- If the server cannot be reached, the app shows a "cannot be reached" page with a retry
  button instead of a blank screen; if a session ends, the next request returns to login.
- Decisions D11 to D14 were made by the agent and need Mohit's confirmation.

## For Mohit

Done on 2026-12-12: the database script, `.env` and the README steps on your machine (S1-14);
`sprint-01` merged into `main` (PR #1); 3 interviews recorded (S1-16).

1. Log in at http://localhost:5173 and look around. To make your own login, run
   `flask --app wsgi create-user <your email>` (root `README.md`, step 4).
2. Choose the model provider and put its key in `.env` before sprint 3 (S1-17, decision D3).
3. Install Docker before sprint 8 (D17). D11 to D16 were confirmed on 2026-12-13, with the deploy in sprint 8.

## Out of scope for this sprint

SSE stream, the task engine logic, employee specs, model calls, contacts, ledger and
inventory (later sprints; see `roadmap.md`).
