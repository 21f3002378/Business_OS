# Sprint 22: Nothing looks wrong. Report

Built on 2026-12-16 on the branch `sprint-22`, local commits.

## Done

| What | How it is now |
| --- | --- |
| Bug 1, tick boxes | Works with an empty description |
| Bug 2, key numbers | Load again after a save, an undo and every live change except chat and talk |
| Bug 3, the X of the task drawer | **Not reproduced** in Edge at 1366 and 390 px (X, a very fast X, Escape, after 8 seconds). One real weakness is gone: the drawer waited for the address to change before it hid. It hides at once now |
| Bug 4, department rooms | Every AI employee has its work as buttons (through its contact). The room says who answers. "@Rohan" gets a fixed line, without a model call. "Look at it" opens the task |
| Bug 5, saved cards | A saved card stays saved; "Not right" is remembered |
| Bug 6, work of people | The right sentence with the person's note; a new person stands under a boss. No existing company was changed |
| Bug 7, Hindi | The switch says that some pages are still English (all pages: sprint 24) |
| The samples | The software firm has its team and prices, the same clients in bills and jobs, screens in its office; the chat has lines from the saved events of the last week |
| Home | A material that is gone today is told, with "Ask for a restock now" |
| New owners | Three example descriptions on the first screen |
| Safety | 5 new logins an hour from one address, 50 a day for the app |
| `/admin` | Opens the control room |

## Decided on the way (agent)

- The software team of the sample is added by `demo-fresh` through the posts service. The template is unchanged, so a real software firm still starts with the posts its owner chooses (D124).
- The chat lines of a sample come from business events (an enquiry, a quote, a delivery): its history holds no tasks. They name nobody and hold no amounts.
- A person who was added without a post is not made the boss of the next person added.

## Checks

- Full backend run: 2,291 passed, 1 failure (a core file imported a pack), fixed and its tests run again. Frontend: 601 tests, lint, build.
- `frontend/scripts/browser-check.mjs smoke`: 13 pages at 1366×700 and 390×844, no error, no page wider than the screen.
- AI cost: nothing. No real model was called.
