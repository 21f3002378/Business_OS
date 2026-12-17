# Stop 2: what to check before we push

Sprints 22 to 28 are built, in one go, on the laptop. **Nothing is pushed or merged.** The last branch is `sprint-28`; it contains all the others.

## Before you start (5 minutes)

1. Restart the backend and the Celery worker, so that they run the new code. An old worker does not know the new kinds of work (the Analyst, the Tool maker).
2. The database is updated already on this laptop. Anywhere else: `flask --app wsgi db upgrade` and `pip install -e ".[dev]"` in `backend/` (one new free package, `pypdf`).
3. Open the app and choose a **sample** company.

## The list to try (about 45 minutes)

Steps marked **AI** call the real model (a few calls, inside your limits of $0.50 a day).

| # | Do this | You should see | Sprint |
| --- | --- | --- | --- |
| 1 | Open Home, then the sample software firm | Numbers that fit, a full team, chat lines from the last week | 22 |
| 2 | Control, Use (credits stay off, so it counts AI calls) | What the AI did today and this month, by employee; a box for a monthly budget | 23 |
| 3 | Control, **Rules**: switch one thing under "What runs by itself" off and on again | It stays as you left it | 23 |
| 4 | Switch the language to Hindi, open Office, Money, Control | The pages are in Hindi. Read a few for words that sound wrong | 24 |
| 5 | Control, Team | A catalog of posts: what each does, what it may use, credits a month. Person-only posts are marked | 25 |
| 6 | **AI** "Try it first" on a post, then add it | It works once and saves nothing; after adding it is on probation | 25 |
| 7 | **AI** Ask Aditi: "I want to sell online. Whom do I need?" | A card with posts to tick. Nothing is added before you press | 25 |
| 8 | Office, list view, "Open the desk" under a name | Its work, what it got from its boss, what it passed on, its job | 26 |
| 9 | Control, Team: add the **Tool maker** | A new department Technology with one employee | 27 |
| 10 | **AI** Office, **Lists** (the page `/lists`): "A list of my vendors with phone and the date of the next visit, remind me two days before" | A card on Home with the fields and three made-up lines. No list exists yet | 27 |
| 11 | Press "Make this list", add a line with a visit in two days | The line is on Home under "From your lists" | 27 |
| 12 | **AI** Ask for a list with a field for card numbers | It is refused | 27 |
| 13 | Control, Files: add a small text or PDF with a return rule, leave the switch off | It is there, the switch is off | 28 |
| 14 | **AI** Ask Aditi: "What is our return rule?", then switch the file on and ask again | First she does not know it. Then she answers, with the file as her source | 28 |
| 15 | Delete the file | It is gone, after a second press | 28 |

## For the review agent

- Reports for each sprint: `plan/reports/sprint-22-report.md` to `sprint-28-report.md`. Each has a part "Different from the board".
- Diff to read: `git diff main...sprint-28`.
- The places where a mistake would hurt most:
  - what may reach a model from files: `backend/app/services/files.py` (`search`), `backend/app/workforce/talk_looks.py` (`owner_files`);
  - what a proposed list may contain: `backend/app/services/list_check.py`, `backend/app/workforce/tool_maker.py`;
  - what a staff login may see: `backend/app/services/desk.py`, `backend/app/services/lists.py` (`Viewer`);
  - real deletion: `backend/app/services/files.py` (`remove`);
  - the monthly budget: `backend/app/services/budgets.py`.
- Three new or changed rules in `backend/tests/test_rules.py` allow deleting a file (D145). Nothing else may delete.

## What is not proven yet

- **The new AI features ran only with the stand-in model in the tests**: the Tool maker's proposal, Aditi answering from a file, the team card, the Analyst. Steps 6, 7, 10, 12 and 14 above are their first real try.
- `flask check-team` (20 goals against the real model) is written and **not run**. It waits for your word "measure".
- The Hindi texts were written by the agent. A person should read them: `plan/reports/hindi-to-read.md` (the pages of sprints 26 to 28 added about 60 more).
- The monthly budget is tested in tests, not in the running app with credits switched on.

## After your yes

1. Push the branches `sprint-22` to `sprint-28` (and `plan-group-4`).
2. Merge `sprint-28` into `main` and push `main`.
3. Look at the checks on GitHub.
