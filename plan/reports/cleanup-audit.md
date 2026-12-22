# Cleaning out: what nothing used (sprint 34, D179)

Done on 2026-12-21. Tools: `vulture` 2.16 and `deptry` 0.25 (both MIT, installed in the venv only, not added to `pyproject.toml`), `knip` (run
with `npx`, not installed), an import graph script, and a search of every name over `backend/`, `frontend/`, the data folders, `.github/` and the
tests. Each removal needed a name that nothing else mentions. What was not proven stays.

## Before and after

| | Before (tracked files / lines) | After |
| --- | --- | --- |
| Everything | 1,159 / 192,432 | 1,159 / 192,350 |
| Python (`.py`) | 529 / 91,718 | 529 / 91,641 |
| JavaScript (`.js`) | 190 / 25,164 | 190 / 25,152 |
| Vue, markdown, JSON | 142 / 25,927; 159 / 25,142; 100 / 19,909 | the same |

"Before" was counted at S34-06, after the new code of S34-03 to S34-05 and before any removal. The group of files did not shrink much because the
code was already tidy: 89 lines of dead code went out. The plan folder only moved files (below).

## Removed

### Python: 10 functions (S34-07)

Each is defined and named nowhere else: not in the app, the tests, the data files, the frontend or `.github/`.

| Function | File |
| --- | --- |
| `all_keys` | `app/abilities/lists.py` |
| `registered_insights` | `app/core/insights.py` |
| `task_of` | `app/packs/client_work/deliveries.py` |
| `mine_today` | `app/services/attendance.py` |
| `was_deleted` | `app/services/data_delete.py` |
| `all_versions` | `app/services/forms.py` |
| `is_blocked` | `app/services/owner_logins.py` |
| `open_run` | `app/services/playbooks.py` |
| `count_notes` | `app/services/talk.py` |
| `allow_words` | `app/workforce/talk_plain.py` |

The imports that became unused went with them (ruff). No test tested a removed function.

### Frontend: 3 functions (S34-08)

`closeRoom` and `getRequests` (`src/api/admin.js`) and `changePerson` (`src/api/people.js`). No page, test or script calls them. Their routes on the
server stay: `/admin/requests` has a test, and the others belong to the API.

### Plan folder (S34-11)

Moved with `git mv` to `plan/archive/` (links fixed, none broken): `prompt-group-3.md`, `prompt-group-4.md`, `prompt-group-4-build.md`,
`prompt-sprint-29-build.md`, `prompt-group-5-build.md`, and the three drafts of the office (`plan/drafts/office`, chosen in sprint 9) as
`plan/archive/drafts/office`.

### Dependencies (S34-09)

Nothing was unused. `deptry` found six packages that our code imports but that only came in through other packages. Their entries were added to
`pyproject.toml`: `click`, `werkzeug`, `flask-login`, `alembic`, `kombu`, `pydantic-core` (all MIT or BSD). The rest of its list (`psycopg`,
`cryptography`, `tzdata`, `gunicorn`, the test tools) is used at run time or by tools, not by an import, so it stays.

## Kept, although a tool listed it (the "maybe" list)

- **At 80% confidence vulture found five things:** three signatures that a framework fixes (`instance`, `mechanisms`, `func_name`, `req`) and the
  import `api_delivery` in `packs/client_work/pack.py`, which registers its routes. All stay.
- **At 60% confidence** about 160 functions were listed. All with a decorator (routes, commands, tasks, validators) stay. The ten above were the only
  ones left that nothing names. Three stay although they look unused: `get_security_payload` (the login library calls it), the field `permanent` in
  `login_guard.py` and `create_app` (the app factory).
- **Modules:** the import graph found none that nothing imports.
- **Frontend (knip):**
  - `public/sw.js` is registered by name in `NoticeSwitch.vue`.
  - `scripts/browser-check.mjs` is a manual check that the sprint reports use.
  - Seven exports (`CSRF_COOKIE`, `CSRF_HEADER`, `request`, `floorOf`, `LANGUAGES`, `WORK_STEPS`, `installGuards`) are used inside their own file; only
    the word `export` is not needed. Not removed.
- **Hindi lines:** 29 of the 1,172 keys of `pages.hi.json` have an English text that no file holds as it stands. Most are made at run time
  (plural forms like "running job" and "running jobs", texts with a quote, a rupee sign). None is proven unused, so none went.
- **Data files:** every file in the data folders is read: by its key, or by its folder (the skill packs and the exam files are read by a glob).
  Nothing removed.
- **`.github/*.py`:** all seven are run by `ci.yml`. **Root and `infra/`:** nothing stray.

## For you: a package we use but never declared

`pywebpush` is imported in `app/services/notices.py` for the notice on the phone, but it is in no list of dependencies. A fresh install (a new
machine, the server later) would not have it, and the phone notice would not work. Its licence is **MPL-2.0**, which is not on our list (MIT,
Apache 2.0, BSD, public domain), so I did **not** add it. MPL-2.0 is weak copyleft at the file level: using the unchanged package does not put
our files under it, but the rule is yours to bend. **Question for stop C: add `pywebpush` to the dependencies, or find another way to send the
notice?** The notice only runs when the keys for it are set, so nothing breaks today.

## The database, listed only (S34-10)

Every model was compared with a search of the code. Nothing is dropped (D179).

| Table . column | What the search found | Recommendation |
| --- | --- | --- |
| `tasks.project_id` | No code outside the model names it, and no test | Leave until a later decision with you. It costs nothing |
| `user.*` and `role.*` columns of the login library (`fs_webauthn_user_handle`, `mf_recovery_codes`, `us_phone_number`, `us_totp_secrets`, `confirmed_at`, `last_login_at`, `login_count` and others) | Used by the library, not by us | Keep. They belong to the library |

No table is unused: every model class is named in code.
