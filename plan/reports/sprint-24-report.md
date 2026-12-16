# Sprint 24: Hindi on every page. Report

Built on 2026-12-16 on the branch `sprint-24`, local commits.

## Done

| What | How it is now |
| --- | --- |
| The switch to Hindi | All owner and staff pages show their fixed words in Hindi, also drawers, cards and what appears later. Switching back puts every word back |
| How | One file, `frontend/src/i18n/pages.hi.json`, about 900 texts, applied by `frontend/src/lib/pageWords.js` (D148) |
| What is not touched | Names, records, what a person wrote, the control room |
| For a reader | [hindi-to-read.md](hindi-to-read.md): English and Hindi side by side |
| The line "some pages are still English" | Gone |

## Still English

- Sentences the server writes with data inside (reasons on a task, some headlines and job descriptions), and most error messages.
- A new English sentence on a page stays English until it has a line in the file. `HindiPages.test.js` fails for a new fixed sentence without one.
- The Hindi was written by the agent. A person should read the list once (about 30 minutes).

## Checks

- Frontend: 742 tests, lint, build. No backend change.
- `browser-check.mjs hindi`: 13 pages at 1366×700 and 390×844, no error, no page wider than the screen.
- AI cost in the app: nothing.
