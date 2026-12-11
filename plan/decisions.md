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
| D11 | 2026-12-11 | Beyond the design-v3 §9 columns: `departments.key`, `members.role_key` and `sort_order` on both, copied from the template | Playbooks and triggers (sprints 3 and 4) can find "the inventory manager" by key, not by display name; rows created in one transaction share a timestamp, so display order needs its own column | agent, sprint 1; confirm at review |
| D12 | 2026-12-11 | Amends D10: Docker is optional locally. Mohit's machine uses its installed PostgreSQL (prepared once with `infra/init-db.sql`) and Redis inside WSL Ubuntu; `docker-compose.yml` stays the documented alternative | Docker is not installed there, while PostgreSQL 18 and a WSL Redis already are | agent, sprint 1; confirm at review |
| D13 | 2026-12-11 | Each sprint's work goes on a `sprint-NN` branch, pushed at the end of the sprint; Mohit reviews it and merges it to `main` | Review before `main`; CI runs on every push | agent, sprint 1; confirm at review |
| D14 | 2026-12-12 | Pin PrimeVue to 4.x (`primevue` ^4.5, `@primeuix/themes` ^2), both MIT | PrimeVue 5 and `@primeuix/themes` 3 moved to the commercial PrimeUI License, which needs a licence key and shows a notice without one; 4.x has every component the design needs. Revisit if Mohit buys a licence | agent, sprint 1; confirm at review |
