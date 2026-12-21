# Conventions for every change

These come from design-v3 §4, §6, §8 and §9. Coding agents must follow them; reviewers
reject changes that do not.

## Layering

- **Routes** (`backend/app/api/`) parse input with Pydantic via `@spec.validate`, call a
  service, and shape the response. No business rules in routes.
- **Services** (`backend/app/services/<area>/`, five areas) hold the rules. A service writes the business
  change, its audit entry (`core.history.audit`) and its event (`core.history.emit_event`)
  in **one transaction**, then commits.
- Packs, workers and CLI commands call services. Nothing writes core tables directly.

## Company isolation

- Every business table uses the `CompanyScoped` mixin (`id` UUID, `company_id`,
  `created_at`, `updated_at`, `data_origin`, `attributes`).
- Every route with `<company_id>` in its URL is decorated with
  `@company_access(role=...)`. A test fails if one is missing.
- Inside such routes, query with `scoped(Model)`, never a bare `select(Model)`.
- A company the user does not belong to answers **404**, the same as one that does not exist.
- **One exception (sprint 13, D109):** `services/control_room.py` is the only file that may count over all
  companies, for the admin's control room. It may read names of companies, the kind of business, dates, counts,
  tokens, cost, credits and the e-mail of a login. Never a text, a customer, a stock count or an amount of a
  business. A test reads every answer of the control room and looks for such words. The wallets and the book of
  credits belong to a login, not to a company; so do `app_settings` and `admin_log`.

## Data rules

- **A migration must be safe for the old version** (sprint 15): it adds columns or tables and never
  removes or renames one in the same release, so a deploy can be taken back without losing data.

- Money is integer minor units (`amount_minor`, paise) plus a currency code. Never floats.
- Derived values (stock, cash) are computed from movements and entries, never stored as truth.
- Business records are never hard-deleted; cancel or archive them. Two exceptions: the talk with the CEO
  (D102), and the owner's own button "Delete everything" (sprint 15, S15-05, `services/data_delete.py`), which
  needs the exact company name and leaves one audit row with counts and no names.
- Sample data only in `is_sample` companies, always `data_origin = "generated"`.
- No hard-coded industry data, secrets, URLs or model names in code: use config
  (`.env`), template JSON files, or database rows (`model_routes`).

## Execution rules (from sprint 3)

- A Celery job carries only a task id. Results go to the `tasks` table.
- Enqueue only after commit. A worker claims the task row atomically before running it.
- No Celery ETA or countdown for long delays: use `tasks.next_attempt_at` and the tick.
- Model calls happen only in workers, never in web requests.

## API

- JSON under `/api/v1`. One blueprint per module. Errors are always
  `{"error": {"code": "...", "message": "..."}}` with a plain-language message.
- Validation errors from SpecTree return 422.
- Browser auth: session cookie plus `X-XSRF-Token` header on every write. Scripts and
  tests may use the `Authentication-Token` header.

## Frontend

- All HTTP goes through `frontend/src/api/client.js`. One module per resource with JSDoc
  types (`api/companies.js`, ...). Components never call `fetch` directly.
- State that several views share lives in a Pinia store.
- PrimeVue components for inputs and buttons; keep styling plain.

## Tests and quality gates

- Backend: `ruff check`, `ruff format --check`, `pytest` (real PostgreSQL, migrations applied).
- Frontend: `npm run lint`, `npm test` (Vitest), `npm run build`.
- Every new service gets a test; every new company-scoped route gets an isolation test.
- Schema changes only through Alembic migrations (`flask --app wsgi db migrate -m "..."`),
  reviewed by hand before committing.

## Commits

- Small commits, present tense: `Add company isolation decorator`.
- Update the sprint board in the same commit when a task changes status.

- Read `docs/structure.md` before adding a file. Catalog folders are asked for by name (`catalog_dir("agents")`), never by a path written by hand.
