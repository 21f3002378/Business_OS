# core

Small helpers that many parts share. Nothing here knows a business; nothing here calls a model.

| Part | What it is |
| --- | --- |
| `security/` | Logins and guards: `auth`, `passwords` (and the list of common passwords), `login_guard`, `register_guard`, `admin` (the control room's code) |
| `money.py`, `money_words.py`, `quantities.py`, `spoken_numbers.py`, `key_numbers.py` | Amounts and numbers, and how they are said |
| `periods.py`, `day_words.py` | Dates, days and periods |
| `names.py`, `words.py`, `sentences.py`, `writing.py`, `writing_local.py`, `looks.py`, `guide.py` | Names, words and sentences |
| `fact_check.py`, `hide.py` | Checking a sentence against facts; what a model may not see |
| `errors.py`, `transaction.py`, `history.py`, `scope.py`, `pagination.py` | Errors, one transaction (write, audit, event), the audit trail, the company a request is for, pages |
| `redis.py`, `jobs.py`, `live.py`, `local.py` | Redis, queued jobs, live updates, the local (no-model) way |
| `task_kinds.py`, `work_views.py`, `insights.py`, `checks.py`, `extra_fields.py` | Shared definitions of kinds of work and how they are shown |

A module that only one area uses belongs in that area.
