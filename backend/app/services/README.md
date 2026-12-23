# Business services

Business rules. Routes, workers and commands call these; nothing else writes company tables
(every write goes through one transaction: write, audit, event). The shared engine that runs
the work is in `app/engine/`.

| Folder | What is in it |
| --- | --- |
| `accounts/` | Logins and the app itself: users, invitations, profile, agreement, admin access and log, app settings, control room, health, error log, data export and delete |
| `company/` | The company and its people: companies, templates, builder, posts and their specs, employees, people, hiring and job offers, org, attendance, team plan, skill packs, samples, and the owner's own versions (`definitions`, `own_posts`, `own_workflows`, `own_lists`, sprint 47) |
| `work/` | Work in progress: tasks, approvals, asking, drafts, job card, feedback, policies, trust, budgets, credits, owner limits, model level, live status |
| `talk/` | Talking with the company: chat, the CEO's talk, conversations, desk, briefs, insights, notices, overview, reports, wishes, writing |
| `records/` | The books and files: contacts, files, finance, forms, importing, ledger, receivables, lists |

A module that fits two places sits where most of its callers are.
