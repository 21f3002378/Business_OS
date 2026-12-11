# Decision log

Newest last. Each decision keeps its number forever. To change one, add a new decision
that supersedes it.

| # | Date | Decision | Reason | Source |
| --- | --- | --- | --- | --- |
| D1 | 2026-12-11 | MVP boundaries (Essential / Simplified / Future) and cut order as in design sections 1 and 14 | Fits 12 weeks at about 20 hours a week | design-v3 §1, §14 |
| D2 | 2026-12-11 | Second business for the Simplified process: marketing agency | Runs on universal modules only; no legal-advice risk | design-v3 §15 |
| D3 | open, needed by sprint 3 | First live model provider: whichever Mohit has credits or access for | The gateway makes the choice reversible | design-v3 §7, §15 |
| D4 | 2026-12-11 | Flask 3 + SQLAlchemy 2 + PostgreSQL + Celery/Redis; Pydantic v2 + SpecTree; Vue 3 in plain JavaScript | Mohit can maintain and debug every layer | design-v3 §8 |
| D5 | 2026-12-11 | Flask-Security-Too (session cookie + CSRF; tokens for scripts); one Railway or Render project, one domain; R2 for files | Cookies work for SSE; no CORS | design-v3 §8 |
| D6 | 2026-12-11 | First market wording: Indian small businesses (INR, Asia/Kolkata defaults), Hindi voice later | Mohit's market | design-v3 §15 |
| D7 | 2026-12-11 | Company-scoped API paths carry the company id: `/api/v1/companies/<company_id>/...`. Global paths: `/health`, `/me`, `/templates`, `/auth/*` | Explicit scope in every URL; one decorator enforces membership | design detail for sprint 1 |
| D8 | 2026-12-11 | Users and global roles use Flask-Security-Too's `fsqla_v3` models (integer ids, tables `user`, `role`, `roles_users`); everything else uses UUID ids | Library-managed auth tables, our own conventions elsewhere | design detail for sprint 1 |
| D9 | 2026-12-11 | Company templates are JSON files in `backend/templates_data/`, validated by Pydantic and copied into the company at creation | No industry data in code; templates never change existing companies | design-v3 §3, sprint 1 |
| D10 | 2026-12-11 | Local development on Windows: PostgreSQL and Redis in Docker; Flask with `flask run`; Celery worker with `-P solo` | Gunicorn and Celery's default pool do not run on Windows | design detail for sprint 1 |
