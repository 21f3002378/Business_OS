# Deploying BusinessOS (sprint 1, task S1-15)

Planned for sprint 15 in the middle of January 2027 ([board](../plan/sprints/sprint-15.md), decision D92). Before, it was the first day of the
last sprint (decision D77). Nothing is ordered before Mohit has seen the real prices.

One project on Railway holds five services: **web**, **worker** and **beat** built from
this repository's `Dockerfile`, plus **PostgreSQL** and **Redis** (decision D5). Render
works the same way (notes at the end). Hosting dashboards change their labels from time
to time; the steps name what to set rather than exact menu paths.

## What each service runs

All three app services use the same image. Only the start command differs.

| Service | Start command | Public domain |
| --- | --- | --- |
| web | the image default: `gunicorn --config gunicorn.conf.py wsgi:app` | yes |
| worker | `celery --app wsgi.celery_app worker --loglevel INFO --queues interactive,background --concurrency 2` | no |
| beat | `celery --app wsgi.celery_app beat --loglevel INFO --schedule /tmp/celerybeat-schedule` | no |

Run exactly one beat, or every scheduled job runs twice. The web service runs database
migrations before each deploy (step 4).

## Settings (environment variables)

| Variable | Services | Value |
| --- | --- | --- |
| `SECRET_KEY` | web, worker, beat | A long random string (see below). Same value in all three. |
| `SECURITY_PASSWORD_SALT` | web, worker, beat | Another long random string. **Never change it once users exist**: every password stops working. |
| `DATABASE_URL` | web, worker, beat | Reference to the PostgreSQL service's private URL. `postgres://` and `postgresql://` URLs are accepted as they are. |
| `REDIS_URL` | web, worker, beat | Reference to the Redis service's private URL |
| `GEMINI_API_KEY` | worker | The key of the AI service (decision D24). Only the worker needs it. |
| `CLAUDE_API_KEY` | optional, worker | Only with `MODEL_ROUTES_FILE=claude_routes.json` (D55). |
| `GEMINI_DATA_POLICY`, `CLAUDE_DATA_POLICY`, `LIMIT_...` | optional, worker | See `.env.example`. Keep Gemini on `sample_only` until billing is on (D27). Claude's default `owner_agrees` sends a real company only after its owner agreed in the app (D68). |
| `LOG_LEVEL` | optional | `INFO` (default) or `DEBUG` |
| `WEB_CONCURRENCY` | optional, web | Gunicorn processes, default 2 (each has 50 threads) |

`APP_ENV` is already `production` in the image. Production refuses to start when a
required setting is missing or still starts with `change-me`. Make each secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep the secrets in the hosting dashboard (Railway: shared variables) and in your
password manager, never in the repository.

## Railway, step by step

1. **Project.** Create a project and choose *Deploy from GitHub repo*, then pick
   `Business_OS`. Railway finds the `Dockerfile` at the root. Name this first service
   `web`, and set its branch to `main` (or `sprint-01` to try the branch before merging).
2. **Databases.** Add a **PostgreSQL** service and a **Redis** service to the same project.
3. **Variables.** Create shared variables `SECRET_KEY` and `SECURITY_PASSWORD_SALT`. In the
   `web` service, add `SECRET_KEY` and `SECURITY_PASSWORD_SALT` (referencing the shared ones),
   `DATABASE_URL=${{Postgres.DATABASE_URL}}` and `REDIS_URL=${{Redis.REDIS_URL}}` (use
   the names your database services actually have).
4. **Web settings.** Pre-deploy command: `flask --app wsgi db upgrade`. Healthcheck path:
   `/api/v1/health`. Generate a public domain. Leave the start command empty (the image
   default runs Gunicorn on the port Railway gives it in `PORT`).
5. **Worker and beat.** Add two more services from the same repository and branch, named
   `worker` and `beat`. Give them the same four variables, set their start commands from
   the table above, and give them no public domain and no healthcheck.
6. **Deploy and check.** When all three are green, open
   `https://<your-domain>/api/v1/health`: it should show
   `{"status": "ok", "database": "ok", "redis": "ok"}`. The worker's log shows
   `tick: 0 schedules due, 0 events handled, ...` every minute (or other counts).
7. **First owner.** Open a shell in the `web` service (Railway CLI:
   `railway ssh --service web`) and run:

   ```sh
   flask --app wsgi create-user you@example.com
   flask --app wsgi seed-sample you@example.com
   ```

8. **Checkpoint.** Open `https://<your-domain>`, log in, open **Company**: the sample
   company's org chart appears. Then tick S1-15 on the sprint board.

## Render instead

Create a **PostgreSQL** database and a **Key Value** (Redis-compatible) instance, then
three services from the repository using the Dockerfile: a **web service** (health check
path `/api/v1/health`, pre-deploy command `flask --app wsgi db upgrade`), and two
**background workers** with the worker and beat start commands. Use the internal
connection URLs for `DATABASE_URL` and `REDIS_URL`, and an environment group for the
shared variables. Background workers and pre-deploy commands need a paid instance type
on Render.

## Updating

Pushing to the deployed branch rebuilds all three services. Migrations run once, before
the new web version starts. If a deploy fails its health check, the previous version
keeps serving.

## A copy of the database, and putting it back (S14-11)

```
flask --app wsgi backup-db backup-2027-01-10.dump
flask --app wsgi restore-db backup-2027-01-10.dump --into businessos_restore
flask --app wsgi restore-db backup-2027-01-10.dump --into some_empty_db --existing
```

- `backup-db` runs `pg_dump --format=custom` through `DATABASE_URL`. It never prints the
  address, and the password goes to the program in its environment, not on a command line.
  The file holds every company: keep it private, never in the repository.
- `restore-db` makes a **new** database and fills it. It refuses the database in use, and
  `Business_OS`, `mentoring_db`, `postgres` and the templates. A login that may not make
  databases (the local `businessos` login may not) uses `--existing` on an empty database
  that somebody with rights made first.
- Proof (2026-12-15, local): a copy of `businessos` was put back into an emptied
  `businessos_test`; `flask reconcile` gave the same lines (1,657 ledger entries and 1,861
  stock movements for the studio) and "All records agree" for both sample companies, before
  and after. `businessos_test` was emptied again afterwards.
- On the server the copy runs every night (S15-03, not built until the server exists) and a
  restore is tried once a month into a second database.

## When a worker dies (S14-12)

A task a worker is running holds a **lease** of 7 minutes (`services/tasks.py` `LEASE`; it was
10). The tick (once a minute) puts a task back to `ready` when its lease is over, so work
after a crash waits at most 7 minutes plus one tick, not the hour of Celery's
`visibility_timeout` (3600, left as it is: it only matters when the tick itself is down; a
second delivery is harmless because a task is claimed only once). The hard limit of a task
is 360 seconds (`task_time_limit`), above the 300 seconds a run may take and below the lease,
so a task that is cut off is never taken over while it still runs.

Measured on 2026-12-15 with `flask load-test-companies --count 20` (made-up records, one
laptop, 8 threads): one company is opened in 0.03 s; 20 at once, half within 0.24 s and the
slowest in 0.53 s. Nobody waited because of another.


## Nightly copy to a bucket (sprint 15, written, not yet tried on a server)

A fourth service `backup` uses the same image. Start command: `flask --app wsgi backup-run`.
Cron on Railway: `0 21 * * *` (02:30 in India). It runs `pg_dump`, sends the file to an S3 bucket
(for example Cloudflare R2), keeps the last 14 and deletes older ones. The file lives only in a
temporary folder of the job.

Settings of the `backup` service only (Mohit pastes them, nobody else): `BACKUP_S3_ENDPOINT`,
`BACKUP_S3_BUCKET`, `BACKUP_S3_KEY_ID`, `BACKUP_S3_SECRET`; `BACKUP_KEEP` is optional (14). The
control room shows the time of the last copy. **Test once by hand after the first night:** put the
newest copy into an empty second database with `restore-db ... --existing`, then
`flask reconcile <company id>` must say "All records agree".

A new version: `flask db upgrade` runs before the new web starts, so **a migration may only do what
the old version can still live with** (add a column or a table, never remove or rename one in the
same release). Going back: use the Railway "redeploy" of the earlier build; the worker finishes
the task it has (`SIGTERM`, drain of 60 seconds).
